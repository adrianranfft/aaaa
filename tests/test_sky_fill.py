"""Sky mask, foreground modes and sky fill of the registered master (change ssss-sky-fill), without Siril."""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common.imgops import read_fits, write_tiff  # noqa: E402
from ssss import meteors as M  # noqa: E402
from ssss import sky_fill as SF  # noqa: E402
from ssss import sky_master as S  # noqa: E402
from ssss import project as SP  # noqa: E402

quiet = lambda *_: None  # noqa: E731


def _tan(ra, dec, W, H, scale):
    from astropy.wcs import WCS
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crval = [ra, dec]
    w.wcs.crpix = [W / 2 + 0.5, H / 2 + 0.5]
    w.wcs.cd = np.array([[-scale, 0.0], [0.0, scale]])
    w.wcs.set()
    return w


# ----------------------------------------------------------------------------- sky mask

def _scene(H=720, W=1080, seed=3, sky_level=0.20, fg_level=0.17, stars=True):
    """Star sky above an irregular silhouette (FITS order: row 0 at the bottom). -> (image, true sky mask)"""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W]
    edge = 220 + 60 * np.sin(xx / 105.0) + 20 * np.sin(xx / 19.0)
    sky = yy > edge
    img = np.where(sky, sky_level, fg_level).astype(np.float32) + rng.normal(0, 0.004, (H, W)).astype(np.float32)
    if stars:
        n = 6000
        sx, sy = rng.uniform(4, W - 4, n), rng.uniform(4, H - 4, n)
        amp = rng.uniform(0.08, 0.4, n)
        for x, y, a in zip(sx, sy, amp):
            if sky[int(y), int(x)]:
                x0, y0 = int(x) - 3, int(y) - 3
                gy, gx = np.mgrid[y0:y0 + 7, x0:x0 + 7]
                img[y0:y0 + 7, x0:x0 + 7] += a * np.exp(-0.5 * ((gx - x) ** 2 + (gy - y) ** 2) / 1.6 ** 2)
    return np.stack([img, img, img]), sky


def test_sky_mask_follows_silhouette():
    img, truth = _scene()
    m = SF.sky_mask(img)
    assert m.shape == truth.shape
    from scipy import ndimage
    near = ndimage.binary_dilation(truth, iterations=10) & ~ndimage.binary_erosion(truth, iterations=10)
    far = ~near
    assert np.mean(m[far] == truth[far]) > 0.995          # right away from the silhouette
    assert np.mean(m == truth) > 0.97                       # and close to it, not only at block size


def test_refine_keeps_coarse_without_contrast():
    rng = np.random.default_rng(0)
    lum = 0.2 + rng.normal(0, 0.01, (120, 180)).astype(np.float32)
    coarse = np.zeros((120, 180), bool)
    coarse[60:] = True
    out = SF.refine(lum, coarse, 4)
    assert np.array_equal(out, coarse)


def test_reference_mask_manual_first_and_size_check(tmp_path):
    img, truth = _scene(H=240, W=360)
    manual = np.zeros(truth.shape, bool)
    manual[100:] = True
    SF.write_mask_png(str(tmp_path / SF.MASK_USER), manual)
    logs = []
    m, src = SF.reference_mask(str(tmp_path), img, logs.append)
    assert src == "manual" and np.array_equal(m, manual) and "manuell" in logs[0]
    SF.write_mask_png(str(tmp_path / SF.MASK_USER), manual[:-10])          # wrong size
    logs = []
    m, src = SF.reference_mask(str(tmp_path), img, logs.append)
    assert src == "auto" and m.shape == truth.shape
    assert any("ignoriert" in x for x in logs)
    assert os.path.isfile(tmp_path / SF.MASK_AUTO)


def test_mask_png_round_trip_top_row_first(tmp_path):
    m = np.zeros((20, 30), bool)
    m[15:] = True                                     # FITS rows 15.. = top of the picture
    p = str(tmp_path / "m.png")
    SF.write_mask_png(p, m)
    from PIL import Image
    a = np.asarray(Image.open(p))
    assert a[0, 0] == 255 and a[-1, 0] == 0
    assert np.array_equal(SF.read_mask_png(p), m)


# ----------------------------------------------------------------------------- fill frame choice

def test_choose_fill_frames_ends_first_solved_preferred():
    from datetime import datetime, timedelta
    t0 = datetime(2026, 12, 14, 20, 0, 0)
    cands = {f: dict(time=(t0 + timedelta(minutes=10 * f)).isoformat(), solved=(f % 3 == 0), wcs="x")
             for f in range(0, 60)}
    pick = SF.choose_fill_frames(cands, 4)
    assert pick[0] == 0 and pick[-1] in (57, 59) and len(pick) == 4
    assert all(cands[f]["solved"] for f in pick)
    pick = SF.choose_fill_frames(cands, 3, exclude={0}, clouded={59})
    assert 0 not in pick and 59 not in pick
    cands[5]["wcs"] = None
    assert 5 not in SF.choose_fill_frames(cands, 12)
    assert SF.choose_fill_frames({}, 6) == []


# ----------------------------------------------------------------------------- sky fill

def _sky(ra, dec):
    r, d = np.radians(ra), np.radians(dec)
    return (0.2 + 0.05 * np.sin(3 * r) * np.cos(2 * d) + 0.03 * np.cos(5 * d)).astype(np.float32)


def _render(wcs, W, H, offset=0.0, fg_rows=60):
    yy, xx = np.mgrid[0:H, 0:W]
    ra, dec = wcs.all_pix2world(xx.ravel(), yy.ravel(), 0)
    img = _sky(ra, dec).reshape(H, W) + offset
    mask = yy >= fg_rows
    img = np.where(mask, img, 0.02).astype(np.float32)
    return np.stack([img, img * 0.9, img * 1.1]), mask


def test_sky_fill_fills_foreground_from_raised_sky():
    W, H, sc = 300, 200, 0.2
    ref_w = _tan(100.0, 30.0, W, H, sc)
    ref_img, ref_mask = _render(ref_w, W, H)
    fill_w = _tan(100.0, 20.0, W, H, sc)                         # camera lower: the hidden sky is raised
    fill_img, fill_mask = _render(fill_w, W, H, offset=0.05)    # and 0.05 brighter
    acc = SF.SkyFill(ref_img, ref_w, ref_mask)
    st = acc.add(fill_img, fill_w, fill_mask, "fill", horizon_deg=3.0, feather_deg=1.0)
    assert 0.3 < st["covered"] < 0.9
    assert abs(st["offset"][0] + 0.05) < 0.01                   # brightness matched
    out, cov, stats = acc.result()
    yy, xx = np.mgrid[0:H, 0:W]
    ra, dec = ref_w.all_pix2world(xx.ravel(), yy.ravel(), 0)
    truth = _sky(ra, dec).reshape(H, W)
    band = (yy >= 38) & (yy <= 55) & (xx > 10) & (xx < W - 10)
    assert cov[band].all()
    assert np.max(np.abs(out[0][band] - truth[band])) < 0.01
    assert np.max(np.abs(out[1][band] - 0.9 * truth[band])) < 0.01
    low = yy <= 12                                              # never above the fill frame's margin
    assert not cov[low].any() and np.all(out[:, low] == 0)
    deep = ref_mask & (yy > 120)                                # reference sky away from the seam unchanged
    assert np.allclose(out[:, deep], ref_img[:, deep])
    assert 0 < stats["filled"] < 1


# ----------------------------------------------------------------------------- foreground modes

HM, WM = 600, 800


def _trail(tmp_path, k, p0, p1, wcs):
    n = 200
    xs, ys = np.linspace(p0[0], p1[0], n), np.linspace(p0[1], p1[1], n)
    img = np.zeros((3, HM, WM), np.float32)
    yy, xx = np.mgrid[0:HM, 0:WM]
    x0, x1, y0, y1 = int(xs.min()) - 8, int(xs.max()) + 9, int(ys.min()) - 8, int(ys.max()) + 9
    sub = np.zeros((y1 - y0, x1 - x0), np.float32)
    for x, y in zip(xs, ys):
        sub = np.maximum(sub, 0.5 * np.exp(-0.5 * ((xx[y0:y1, x0:x1] - x) ** 2 + (yy[y0:y1, x0:x1] - y) ** 2) / 1.44))
    img[:, y0:y1, x0:x1] = sub
    t = M.Trail(k, f"DSC_{k}.NEF", "", xs[0], ys[0], xs[-1], ys[-1], math.hypot(xs[-1] - xs[0], ys[-1] - ys[0]) + 1,
                3.0, 1, 1, cls="meteor", selected=True, id=k + 1)
    t.extra["crop"] = M.save_trail_crop(t, img, np.zeros_like(img), str(tmp_path / "crops"), f"c{k}.fit")
    return t


def test_keep_unchanged_and_clip_hides_trail_behind_foreground(tmp_path):
    ref = _tan(100.0, 60.0, WM, HM, 0.02)
    bg = np.full((3, HM, WM), 0.1, np.float32)
    trs = [_trail(tmp_path, 0, (400, 200), (450, 450), ref)]   # crosses the silhouette at row 300
    mask = np.zeros((HM, WM), bool)
    mask[300:] = True
    old = str(tmp_path / "old.fit")
    S.build_sky_master(trs, lambda f: ref, bg, ref, old, log=quiet)
    keep = str(tmp_path / "keep.fit")
    S.build_sky_master(trs, lambda f: ref, bg, ref, keep, log=quiet, foreground="keep", sky=dict(mask=mask))
    assert np.array_equal(read_fits(old)[0], read_fits(keep)[0])
    logs = []
    clip = str(tmp_path / "clip.fit")
    S.build_sky_master(trs, lambda f: ref, bg, ref, clip, log=logs.append, foreground="clip",
                       sky=dict(mask=mask, source="auto"))
    m, hdr = read_fits(clip)
    assert abs(m[0, 240, 408] - 0.1) < 1e-3                    # over the foreground: background only
    assert m[0, 400, 440] > 0.4                                 # over the sky: trail kept
    assert any("1 Spur(en) hinter dem Vordergrund" in x for x in logs)
    assert hdr["SKYMASK"] == "auto" and "SKYFILL" not in hdr


def test_fill_uses_sky_layer_writes_mask_and_logs_outside(tmp_path):
    ref = _tan(100.0, 60.0, WM, HM, 0.02)
    bg = np.full((3, HM, WM), 0.1, np.float32)
    sky_img = np.full((3, HM, WM), 0.2, np.float32)
    cov = np.zeros((HM, WM), bool)
    cov[150:] = True
    sky_img[:, ~cov] = 0
    trs = [_trail(tmp_path, 0, (400, 350), (450, 500), ref),     # inside the coverage
           _trail(tmp_path, 1, (100, 20), (120, 100), ref)]      # outside
    logs = []
    out, mpath = str(tmp_path / "fill.fit"), str(tmp_path / "fill_himmelsmaske.png")
    S.build_sky_master(trs, lambda f: ref, bg, ref, out, log=logs.append, foreground="fill",
                       sky=dict(mask=cov, coverage=cov, image=sky_img, source="manual", frames=["DSC_1.NEF"]),
                       mask_path=mpath)
    m, hdr = read_fits(out)
    assert abs(m[0, 300, 200] - 0.2) < 1e-6 and m[0, 50, 600] == 0
    assert m[0, 425, 425] > 0.5
    assert hdr["SKYFILL"] is True and hdr["SKYMASK"] == "manual"
    assert np.array_equal(SF.read_mask_png(mpath), cov)
    assert any("außerhalb des Himmels" in x and "DSC_1.NEF" in x for x in logs)


def test_fill_without_fill_frames_falls_back_to_clip(tmp_path):
    class FakeSolver:
        dir = str(tmp_path)

        def load_frame(self, src):
            raise AssertionError("no frame should be loaded")
    W, H = 360, 240
    ref = _tan(100.0, 30.0, W, H, 0.2)
    img, _truth = _scene(H=H, W=W)
    logs = []
    sky = S._prepare_sky(FakeSolver(), "fill", dict(frames=6), img, ref, "ref.fit", 0,
                         {0: dict(time="2026-12-14T23:00:00", solved=True, wcs=S.wcs_to_text(ref))}, {0: ref},
                         {0: "ref.fit"}, lambda f: None, {}, logs.append, None)
    assert sky.get("image") is None and sky["mask"].shape == (H, W)
    assert any("Keine Füllbilder" in x for x in logs)


# ----------------------------------------------------------------------------- output and settings

def test_tiff_alpha_matches_mask(tmp_path):
    tifffile = pytest.importorskip("tifffile")
    data = np.random.default_rng(1).uniform(0, 1, (3, 40, 60)).astype(np.float32)
    mask = np.zeros((40, 60), bool)
    mask[25:] = True
    p16, p32 = str(tmp_path / "a16.tif"), str(tmp_path / "a32.tif")
    write_tiff(p16, data, 16, alpha=mask)
    write_tiff(p32, data, 32, alpha=mask)
    a = tifffile.imread(p16)
    assert a.shape == (40, 60, 4) and a.dtype == np.uint16
    assert np.array_equal(a[:, :, 3] > 0, np.flipud(mask)) and a[:, :, 3].max() == 65535
    b = tifffile.imread(p32)
    assert b.shape == (40, 60, 4) and np.array_equal(b[:, :, 3] == 1.0, np.flipud(mask))
    write_tiff(str(tmp_path / "plain.tif"), data, 16)
    assert tifffile.imread(str(tmp_path / "plain.tif")).shape == (40, 60, 3)


def test_project_foreground_settings_and_fallbacks():
    ms = SP.master_settings({"master": dict(foreground="fill", fill_frames=8, horizon_deg=4)})
    assert (ms["foreground"], ms["fill_frames"], ms["horizon_deg"]) == ("fill", 8, 4.0)
    ms = SP.master_settings({})
    assert (ms["foreground"], ms["fill_frames"], ms["horizon_deg"]) == ("keep", 6, 5.0)
    ms = SP.master_settings({"master": dict(foreground="Himmel füllen", fill_frames=40, horizon_deg="x")})
    assert (ms["foreground"], ms["fill_frames"], ms["horizon_deg"]) == ("keep", 6, 5.0)
