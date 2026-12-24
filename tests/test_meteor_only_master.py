"""Meteor-only output of the registered master (change ssss-meteor-only-master), without Siril."""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common.imgops import read_fits  # noqa: E402
from ssss import meteors as M  # noqa: E402
from ssss import sky_master as S  # noqa: E402

quiet = lambda *_: None  # noqa: E731
HM, WM = 600, 800
NOISE = 0.01


def _tan(ra, dec, W, H, scale, sip=False):
    from astropy.wcs import WCS, Sip
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN-SIP", "DEC--TAN-SIP"] if sip else ["RA---TAN", "DEC--TAN"]
    w.wcs.crval = [ra, dec]
    w.wcs.crpix = [W / 2 + 0.5, H / 2 + 0.5]
    w.wcs.cd = np.array([[-scale, 0.0], [0.0, scale]])
    if sip:
        a = np.zeros((3, 3))
        b = np.zeros((3, 3))
        a[2, 0], b[0, 2] = 2e-6, -1e-6
        w.sip = Sip(a, b, None, None, w.wcs.crpix)
    w.wcs.set()
    return w


def _trail(tmp_path, k, p0, p1, seed=0):
    """Trail crop with noise and a sky offset (difference values), stored like the detection does."""
    rng = np.random.default_rng(seed + k)
    n = 200
    xs, ys = np.linspace(p0[0], p1[0], n), np.linspace(p0[1], p1[1], n)
    img = np.zeros((3, HM, WM), np.float32)
    yy, xx = np.mgrid[0:HM, 0:WM]
    x0, x1, y0, y1 = int(xs.min()) - 60, int(xs.max()) + 61, int(ys.min()) - 60, int(ys.max()) + 61
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(WM, x1), min(HM, y1)
    sub = np.zeros((y1 - y0, x1 - x0), np.float32)
    for x, y in zip(xs, ys):
        sub = np.maximum(sub, 0.5 * np.exp(-0.5 * ((xx[y0:y1, x0:x1] - x) ** 2 + (yy[y0:y1, x0:x1] - y) ** 2) / 1.44))
    for c in range(3):
        img[c, y0:y1, x0:x1] = sub + 0.03 + rng.normal(0, NOISE, sub.shape)
    t = M.Trail(k, f"DSC_{k}.NEF", "", xs[0], ys[0], xs[-1], ys[-1], math.hypot(xs[-1] - xs[0], ys[-1] - ys[0]) + 1,
                3.0, 1, 1, cls="meteor", selected=True, id=k + 1)
    t.extra["crop"] = M.save_trail_crop(t, img, np.zeros_like(img), str(tmp_path / "crops"), f"c{k}.fit")
    return t


def _wcs_keys(h):
    return {k: h[k] for k in h if k[:5] in ("CRVAL", "CRPIX", "CTYPE") or k[:3] == "CD_" or k[:2] in ("A_", "B_")}


def test_composite_default_unchanged_and_no_layer_file(tmp_path):
    ref = _tan(100.0, 60.0, WM, HM, 0.02)
    bg = np.full((3, HM, WM), 0.1, np.float32)
    trs = [_trail(tmp_path, 0, (300, 200), (450, 400))]
    old, new = str(tmp_path / "old.fit"), str(tmp_path / "new.fit")
    S.build_sky_master(trs, lambda f: ref, bg, ref, old, log=quiet)
    p, _sk = S.build_sky_master(trs, lambda f: ref, bg, ref, new, log=quiet, content="composite")
    assert p == new
    assert np.array_equal(read_fits(old)[0], read_fits(new)[0])
    assert not os.path.exists(S.meteor_layer_path(new))


def test_both_writes_two_files_with_same_wcs_and_exact_black(tmp_path):
    ref = _tan(100.0, 60.0, WM, HM, 0.02, sip=True)
    frame = S.shifted_wcs(ref, -600)                   # trail frame 10 min earlier: warped
    bg = np.full((3, HM, WM), 0.1, np.float32)
    trs = [_trail(tmp_path, 0, (300, 200), (450, 400)), _trail(tmp_path, 1, (550, 100), (600, 300))]
    out = str(tmp_path / "m.fit")
    logs = []
    p, skipped = S.build_sky_master(trs, lambda f: frame, bg, ref, out, log=logs.append, content="both")
    lay = S.meteor_layer_path(out)
    assert p == out and not skipped and os.path.isfile(lay) and lay.endswith("m_meteors.fit")
    comp, hc = read_fits(out)
    m, hm = read_fits(lay)
    assert m.shape == comp.shape
    assert hm["LAYER"] == "meteors" and "LAYER" not in hc
    assert _wcs_keys(hm) == _wcs_keys(hc) and any(k.startswith("A_") for k in hm)
    assert any("Nur Sternschnuppen: 2 Spuren" in x for x in logs)
    # same sky position: the brightest meteor pixel sits where the composite trail is
    iy, ix = np.unravel_index(np.argmax(m[0]), m[0].shape)
    assert comp[0, iy, ix] > 0.1 + 0.3
    # exact black away from the warped trails
    from scipy import ndimage
    near = ndimage.binary_dilation(comp[0] > 0.1 + 0.1, iterations=25)
    assert np.all(m[:, ~near] == 0.0)
    assert m.min() >= 0.0
    # no hard edge: pixels next to black hold only small values
    edge = ndimage.binary_dilation(m[0] == 0) & (m[0] > 0)
    assert m[0][edge].max() < 5 * NOISE


def test_meteors_only_writes_only_the_layer(tmp_path):
    ref = _tan(100.0, 60.0, WM, HM, 0.02)
    bg = np.full((3, HM, WM), 0.1, np.float32)
    trs = [_trail(tmp_path, 0, (300, 200), (450, 400))]
    out = str(tmp_path / "m.fit")
    p, _sk = S.build_sky_master(trs, lambda f: ref, bg, ref, out, log=quiet, content="meteors")
    assert p == S.meteor_layer_path(out) and os.path.isfile(p) and not os.path.exists(out)
    m, h = read_fits(p)
    assert m[0, 300, 375] > 0.3                         # trail centre
    assert m[0, 50, 50] == 0.0 and m[0, 550, 750] == 0.0
    assert h["PLTSOLVD"] and h["LAYER"] == "meteors"


def test_clip_hides_meteor_behind_foreground(tmp_path):
    ref = _tan(100.0, 60.0, WM, HM, 0.02)
    bg = np.full((3, HM, WM), 0.1, np.float32)
    trs = [_trail(tmp_path, 0, (400, 200), (450, 450))]   # crosses the silhouette at row 300
    mask = np.zeros((HM, WM), bool)
    mask[300:] = True
    out = str(tmp_path / "m.fit")
    p, _sk = S.build_sky_master(trs, lambda f: ref, bg, ref, out, log=quiet, content="meteors", foreground="clip",
                                sky=dict(mask=mask, source="auto"))
    m, _h = read_fits(p)
    assert m[0, 240, 412].max() < 1e-6                  # over the foreground: nothing
    assert m[0, 400, 440] > 0.3                         # over the sky: kept


def test_finish_writes_layer_tif_stretched_and_keeps_fit_linear(tmp_path):
    """TIF of the meteor-only layer: asinh on request, black stays exactly 0; the FIT stays linear."""
    pytest.importorskip("tkinter")
    import tifffile
    from types import SimpleNamespace
    from ssss.app_ssss import MeteorWindow
    ref = _tan(100.0, 60.0, WM, HM, 0.02)
    bg = np.full((3, HM, WM), 0.1, np.float32)
    trs = [_trail(tmp_path, 0, (300, 200), (450, 400))]
    out = str(tmp_path / "m.fit")
    S.build_sky_master(trs, lambda f: ref, bg, ref, out, log=quiet, content="both")
    lin_before = read_fits(S.meteor_layer_path(out))[0].copy()
    me = SimpleNamespace(out_dir=str(tmp_path), _master_files=MeteorWindow._master_files)
    logs = []
    w = SimpleNamespace(log=logs.append)
    files = MeteorWindow._finish_master(me, w, out, "m", "both", 16, None, "both", "asinh")
    assert [os.path.basename(f) for f in files] == ["m.fit", "m.tif", "m_meteors.fit", "m_meteors.tif"]
    tif = tifffile.imread(str(tmp_path / "m_meteors.tif"))           # top row first, (H, W, 3)
    lin = np.flip(lin_before, axis=1).transpose(1, 2, 0)
    assert tif.dtype == np.uint16
    assert np.all(tif[lin == 0] == 0)
    assert tif.max() > 30000                                          # stretched: the trail is bright
    assert np.array_equal(read_fits(S.meteor_layer_path(out))[0], lin_before)
    assert any("asinh" in x for x in logs)
    comp = tifffile.imread(str(tmp_path / "m.tif"))
    assert comp.min() > 0                                             # composite TIF unchanged: with sky


def test_radiant_alignment_in_both_outputs(tmp_path):
    ref = _tan(100, 0, WM, HM, 0.02)
    bg = np.zeros((3, HM, WM), np.float32)
    trail = _trail(tmp_path, 0, (300, 290), (499, 309))
    out = str(tmp_path / "aligned.fit")
    S.build_sky_master([trail], lambda _: ref, bg, ref, out, log=quiet,
                       content="both", alignment=((120, 0), 6))
    for path in (out, S.meteor_layer_path(out)):
        image = read_fits(path)[0]
        for x in (315, 485):
            assert abs(image[0, :, x].argmax() - 299.5) <= 1
    assert trail.selected and trail.y0 == 290 and trail.y1 == 309
