import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import meteors as M  # noqa: E402
from aaaa_common.imgops import write_fits, read_fits  # noqa: E402


def _line(img, x0, y0, x1, y1, amp, width=1.2):
    H, W = img.shape[-2:]
    yy, xx = np.mgrid[0:H, 0:W]
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / L2, 0, 1)
    d = np.hypot(xx - (x0 + t * dx), yy - (y0 + t * dy))
    prof = amp * np.exp(-0.5 * (d / width) ** 2)
    img += prof[None] if img.ndim == 3 else prof


def _stars(img, rng, n, fwhm, amp=0.3):
    H, W = img.shape[-2:]
    yy, xx = np.mgrid[0:H, 0:W]
    s = fwhm / 2.3548
    for x, y in zip(rng.uniform(15, W - 15, n), rng.uniform(15, H - 15, n)):
        prof = amp * np.exp(-0.5 * ((xx - x) ** 2 + (yy - y) ** 2) / s ** 2)
        img += prof[None] if img.ndim == 3 else prof


def test_plate_scale_from_fits_header(tmp_path):
    from astropy.io import fits
    f = str(tmp_path / "a.fit")
    h = fits.Header()
    h["XPIXSZ"], h["XBINNING"], h["FOCALLEN"] = 4.34, 1, 20.0
    fits.PrimaryHDU(np.zeros((10, 10), np.float32), h).writeto(f)
    scale, src = M.plate_scale(f)
    assert abs(scale - 44.76) < 0.1 and src == "FITS"
    assert M.plate_scale(None) == (0.0, "")


def test_pixel_from_35mm():
    from aaaa_common.exif import pixel_from_35mm
    assert abs(pixel_from_35mm(20.0, 20.0, 8288) - 4.34) < 0.01
    assert abs(pixel_from_35mm(20.0, 30.0, 6000) - 4.0) < 0.01
    assert pixel_from_35mm(0, 20, 8288) == 0.0


def test_fwhm_from_seq(tmp_path):
    seq = tmp_path / "gem_.seq"
    seq.write_text("#Siril sequence file\nS 'gem_' 1 3 3 5 1 6 0 0 0\nL 3\nI 1 1\nI 2 1\nI 3 1\n"
                   "R1 2.55834 2.55834 0.712167 0 0.0173406 2000 H 1 0 0 0 1 0 0 0 1\n"
                   "R1 2.49821 6.30049 0.734022 0 0.0173579 2000 H 1 0 0 0 1 0 0 0 1\n"
                   "R1 2.46409 7.04237 0.730269 0 0.0173331 2000 H 1 0 0 0 1 0 0 0 1\n"
                   "M1-0 45749760 45749760 1138.54 1108 138.369\n", encoding="utf-8")
    assert abs(M.fwhm_from_seq(str(seq)) - 2.49821) < 1e-6
    assert M.fwhm_from_seq(str(tmp_path / "missing.seq")) == 0.0


def test_measure_fwhm_synthetic():
    rng = np.random.default_rng(5)
    img = np.full((300, 400), 0.1, np.float32) + rng.normal(0, 0.002, (300, 400)).astype(np.float32)
    _stars(img, rng, 80, 2.6)
    f = M.measure_fwhm(img)
    assert abs(f - 2.6) < 0.26, f


def test_measure_fwhm_bright_noisy_sky():
    """Regression (Z 7II full night): on a bright, noisy sky the FWHM ran to the window size (~17 px)."""
    rng = np.random.default_rng(6)
    img = (0.4 + rng.normal(0, 0.01, (300, 400))).astype(np.float32)
    _stars(img, rng, 80, 2.6)
    f = M.measure_fwhm(img)
    assert abs(f - 2.6) < 0.26, f      # the old clipped moments gave 2.98 here


def test_limits():
    lim = M.limits(M.Params(fwhm=2.46))
    assert abs(lim.max_width - 13.3) < 0.01
    assert abs(M.limits(M.Params(fwhm=1.5)).max_width - 8.5) < 0.01
    assert M.limits(M.Params(fwhm=2.46, max_width=12)).max_width == 12
    assert M.limits(M.Params()).max_width == float("inf")
    lim = M.limits(M.Params(min_length_deg=0.5, scale=44.8))
    assert abs(lim.min_length - 40.18) < 0.1
    assert M.limits(M.Params(min_length_deg=0.5)).min_length == M.Params().min_length


def _series_frame(rng, base, H, W):
    return base + rng.normal(0, 0.003, base.shape).astype(np.float32)


def test_filters_cloud_border_width(tmp_path):
    """Cloud band and registration border produce no trails; a thin meteor is found, a wide streak rejected."""
    rng = np.random.default_rng(11)
    H, W, N = 400, 600, 7
    base = np.full((3, H, W), 0.1, np.float32)
    _stars(base, rng, 120, 2.5)
    yy, xx = np.mgrid[0:H, 0:W]
    files = []
    for k in range(N):
        img = _series_frame(rng, base, H, W)
        if k == 3:
            # smooth cloud band, 300 px wide, only in this frame
            img += (0.03 * np.exp(-0.5 * ((xx * 0.4 + yy - 250) / 120.0) ** 2))[None].astype(np.float32)
            _line(img, 100, 300, 260, 200, 0.05)             # thin meteor across the band
            _line(img, 350, 80, 550, 120, 0.05, width=12.0)   # wide streak (not a meteor)
        if k == 5:
            img[:, :, :40] = 0                               # empty wedge after registration
            img[:, :60, :] = 0
        f = str(tmp_path / f"r_{k:03d}.fit")
        write_fits(f, img)
        files.append(f)
    logs = []
    # small test image: background block set explicitly (auto = 16 × max width is meant for full-size frames)
    trails, _ref = M.detect(files, None, M.Params(width_factor=3.0, strip_rows=64, bg_block=40), log=logs.append)
    assert any("Stern-FWHM" in s for s in logs)
    f3 = [t for t in trails if t.frame == 3]
    assert any(abs(t.x0 - 100) < 15 or abs(t.x1 - 100) < 15 for t in f3), [(t.x0, t.y0, t.x1, t.y1) for t in f3]
    assert all(t.width < 9 for t in trails), [(t.frame, t.width) for t in trails]
    assert not any(t.frame == 5 for t in trails)
    assert len(f3) == 1, [(t.x0, t.y0, t.x1, t.y1, t.width) for t in f3]


def test_master_from_crops_equals_frame_master(tmp_path):
    rng = np.random.default_rng(4)
    H, W, N = 200, 260, 6
    base = np.full((3, H, W), 0.1, np.float32)
    _stars(base, rng, 40, 2.5)
    files = []
    for k in range(N):
        img = _series_frame(rng, base, H, W)
        if k == 2:
            _line(img, 40, 50, 150, 120, 0.05)
        if k == 4:
            _line(img, 200, 30, 230, 170, 0.05)
        f = str(tmp_path / f"r_{k:03d}.fit")
        write_fits(f, img)
        files.append(f)
    ref = M.median_reference(files, 64, log=lambda *_: None)
    ctx = M.prepare(ref, M.Params(width_factor=3.0), log=lambda *_: None)
    trails = M.detect_files(files, ctx, crop_dir=str(tmp_path / "crops"), log=lambda *_: None)
    M.finish(trails, (H, W), ctx.p)
    assert {t.frame for t in trails if t.selected} == {2, 4}
    a, b = str(tmp_path / "m_frames.fit"), str(tmp_path / "m_crops.fit")
    M.build_master(files, trails, ref, a, log=lambda *_: None)
    M.build_master_from_crops(trails, b, log=lambda *_: None)
    ma, mb = read_fits(a)[0], read_fits(b)[0]
    assert ma.shape == mb.shape == (3, H, W)
    assert np.allclose(ma, mb, atol=1e-5)
    # reclassify: deselect one, include via class change -> no frames needed
    for f in files:
        os.remove(f)
    t4 = next(t for t in trails if t.frame == 4)
    t4.selected = False
    M.build_master_from_crops(trails, b, log=lambda *_: None)
    assert read_fits(b)[0][0, 100, 215] == 0
    t4.cls, t4.selected = "meteor", True
    M.build_master_from_crops(trails, b, log=lambda *_: None)
    assert read_fits(b)[0][0, 100, 215] > 0.02
    assert M.cutout_from_crop(t4).dtype == np.uint8


def test_export_frames_add_only(tmp_path):
    src = tmp_path / "raw"
    src.mkdir()
    files = []
    for k in range(4):
        f = src / f"DSC_{k}.NEF"
        f.write_bytes(b"raw%d" % k)
        files.append(str(f))
    before = {f: (os.path.getsize(f), os.path.getmtime(f)) for f in files}
    mk = lambda fr, sel: M.Trail(fr, "", "", 0, 0, 10, 10, 15, 3, 1, 1, cls="meteor", selected=sel)  # noqa: E731
    trails = [mk(1, True), mk(1, True), mk(2, False), mk(3, True)]
    dst = str(tmp_path / "meteors" / "meteor_frames")
    new = M.export_frames(trails, lambda f: files[f], dst, log=lambda *_: None)
    assert sorted(n for n in os.listdir(dst) if not n.startswith(".")) == ["DSC_1.NEF", "DSC_3.NEF"] and len(new) == 2
    (tmp_path / "meteors" / "meteor_frames" / "own.txt").write_text("x")      # a file of the user stays
    trails[2].selected = True
    new = M.export_frames(trails, lambda f: files[f], dst, log=lambda *_: None)
    assert [os.path.basename(p) for p in new] == ["DSC_2.NEF"]
    assert sorted(n for n in os.listdir(dst) if not n.startswith(".")) == ["DSC_1.NEF", "DSC_2.NEF", "DSC_3.NEF", "own.txt"]
    assert {f: (os.path.getsize(f), os.path.getmtime(f)) for f in files} == before
    assert open(os.path.join(dst, "DSC_3.NEF"), "rb").read() == b"raw3"


def test_median_reference_uint16_bzero(tmp_path):
    """Siril writes 16-bit FITS with BZERO=32768; memmap must still work and values stay physical."""
    from astropy.io import fits
    rng = np.random.default_rng(1)
    imgs = [rng.integers(1, 65535, (3, 40, 50)).astype(np.uint16) for _ in range(5)]   # 0 = no data
    files = []
    for k, img in enumerate(imgs):
        f = str(tmp_path / f"u_{k}.fit")
        fits.PrimaryHDU(img).writeto(f)
        assert fits.getheader(f).get("BZERO") == 32768
        files.append(f)
    ref = M.median_reference(files, strip_rows=16, log=lambda *_: None)
    expected = np.median(np.stack([read_fits(f)[0] for f in files]), axis=0)
    assert ref.shape == (3, 40, 50)
    assert np.allclose(ref, expected)


def test_detect_classify_master(tmp_path):
    from astropy.wcs import WCS
    rng = np.random.default_rng(3)
    H, W, N = 300, 400, 8
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crval = [100.0, 25.0]
    w.wcs.crpix = [W / 2, H / 2]
    w.wcs.cd = [[-0.05, 0], [0, 0.05]]
    base = np.full((3, H, W), 0.1, np.float32)
    sx, sy = rng.uniform(10, W - 10, 60), rng.uniform(10, H - 10, 60)
    for x, y in zip(sx, sy):
        _line(base, x, y, x + 0.01, y, 0.3, 1.0)
    # meteor away from the Geminids radiant
    rx, ry = w.all_world2pix([112.0], [33.0], 0)
    cx, cy = 150.0, 120.0
    v = np.array([cx - rx[0], cy - ry[0]])
    v /= np.linalg.norm(v)
    files = []
    for k in range(N):
        img = base + rng.normal(0, 0.003, base.shape).astype(np.float32)
        if k == 2:
            _line(img, cx, cy, cx + 70 * v[0], cy + 70 * v[1], 0.05)
        if k in (4, 5):                                       # satellite crossing the image, two frames
            x0 = 0 if k == 4 else 200
            _line(img, x0, 40 + 0.25 * x0, x0 + 199, 40 + 0.25 * (x0 + 199), 0.05)
        if k == 6:                                            # aircraft: dashed
            for s in range(5):
                a, b = 30 + s * 60, 60 + s * 60
                _line(img, a, 250 - a / 6, b, 250 - b / 6, 0.05)
        f = str(tmp_path / f"r_{k:03d}.fit")
        write_fits(f, img)
        files.append(f)
    trails, ref = M.detect(files, None, M.Params(width_factor=3.0, shower="Geminiden", strip_rows=64), wcs=w, log=lambda *_: None)
    cls = {(t.frame, t.cls) for t in trails}
    assert (2, "meteor") in cls
    met = next(t for t in trails if t.frame == 2)
    assert met.shower == "Geminiden" and met.selected and 55 < met.length < 85
    assert any(t.frame in (4, 5) and t.cls == "satellit" for t in trails)
    assert any(t.frame == 6 and t.cls == "flugzeug" for t in trails)
    assert not any(t.selected and t.cls != "meteor" for t in trails)
    out = str(tmp_path / "master.fit")
    M.build_master(files, trails, ref, out, log=lambda *_: None)
    m, _h = read_fits(out)
    assert m.shape == (3, H, W)
    assert m[0, int(cy + 30 * v[1]), int(cx + 30 * v[0])] > 0.03        # meteor in the master
    assert m[0, 35:45, 5:30].max() < 0.01                                   # satellite not
    M.save_csv(str(tmp_path / "m.csv"), trails)
    assert M.cutout(files, ref, met).dtype == np.uint8
