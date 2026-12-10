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
    trails, ref = M.detect(files, None, M.Params(shower="Geminiden", strip_rows=64), wcs=w, log=lambda *_: None)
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
