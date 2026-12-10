import math
import os
import shutil
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common.project import Project  # noqa: E402
from pppp import pano  # noqa: E402


def _wcs_fits(path, ra, dec, rot_deg, w=600, h=400, scale=0.05, mirror=False):
    from astropy.io import fits
    t = math.radians(rot_deg)
    sx = scale if mirror else -scale
    cd = np.array([[sx * math.cos(t), -scale * math.sin(t)], [sx * math.sin(t), scale * math.cos(t)]])
    hdr = fits.Header()
    hdr.update(CTYPE1="RA---TAN", CTYPE2="DEC--TAN", CRVAL1=ra, CRVAL2=dec, CRPIX1=(w + 1) / 2,
               CRPIX2=(h + 1) / 2, CD1_1=cd[0, 0], CD1_2=cd[0, 1], CD2_1=cd[1, 0], CD2_2=cd[1, 1],
               ROWORDER="BOTTOM-UP")
    fits.PrimaryHDU(np.zeros((h, w), np.float32), hdr).writeto(path, overwrite=True)


def _project(tmp, specs):
    from PIL import Image
    pr = Project(root=str(tmp / "proj"), name="Test")
    for name, ra, dec, rot, w, h in specs:
        p = pr.add_panel(name)
        d = pr.step_dir(p, "export")
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, f"{p.id}.fit")
        _wcs_fits(f, ra, dec, rot, w, h)
        tif = os.path.join(d, f"{p.id}_rgb_stretch.tif")
        Image.new("L", (w, h)).save(tif)
        pr.mark_done(p, "export", dict(files=[tif], src=f))
    return pr


@pytest.mark.skipif(shutil.which("pano_trafo") is None, reason="Hugin-Werkzeuge fehlen")
def test_pto_start_positions_consistent(tmp_path):
    from astropy.io import fits
    from astropy.wcs import WCS
    specs = [("a", 80.0, 5.0, 0.0, 600, 400), ("b", 95.0, 8.0, 12.0, 600, 400),
             ("c", 88.0, -8.0, 90.0, 400, 600)]
    pr = _project(tmp_path, specs)
    pto = pano.build_pto(pr, log=lambda *_: None, control_points=False)
    # same sky directions must land at the same place in the panorama
    probes = [(87.0, 2.0), (90.0, 0.0), (86.0, -3.0)]
    res = {}
    for k, p in enumerate(pr.panels):
        f = pr.marker(p, "export")["params"]["src"]
        hdr = fits.getheader(f)
        w = WCS(hdr)
        H = hdr["NAXIS2"]
        for ra, dec in probes:
            x, y = w.all_world2pix([ra], [dec], 0)
            if not (0 <= x[0] < hdr["NAXIS1"] and 0 <= y[0] < H):
                continue
            out = subprocess.run(["pano_trafo", pto, str(k)], input=f"{x[0]} {H - 1 - y[0]}\n",
                                 capture_output=True, text=True, check=True).stdout.split()
            res.setdefault((ra, dec), []).append((float(out[0]), float(out[1])))
    checked = 0
    for key, pts in res.items():
        if len(pts) >= 2:
            pts = np.array(pts)
            spread = np.max(np.hypot(*(pts - pts.mean(axis=0)).T))
            assert spread < 3.0, (key, pts)
            checked += 1
    assert checked >= 2
