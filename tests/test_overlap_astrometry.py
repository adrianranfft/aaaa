import numpy as np
from astropy.io import fits
from astropy.wcs import WCS

from aaaa_common import overlap
from aaaa_common.lensmodel import LensModel, zpn_wcs, rotvec_to_matrix
from aaaa_common.meteor_astrometry import refine_master, _fit


def test_overlap_display_only(tmp_path):
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crpix = [120, 100]
    w.wcs.cdelt = [-.25, .25]
    paths = []
    for i, level in enumerate([.02, .03]):
        w.wcs.crval = [i*12., 15.]
        paths.append(tmp_path / f"{i}.fit")
        fits.writeto(paths[-1], np.full((3, 200, 240), level, np.float32), w.to_header())
    blank = tmp_path / "blank.fit"
    fits.writeto(blank, np.zeros((3, 200, 240), np.float32))
    assert not overlap.balance([blank, paths[0]])
    results = overlap.balance(paths + [blank])
    assert set(results) == {0, 1}
    values = []
    for i, path in enumerate(paths):
        copy = tmp_path / f"copy{i}.fit"
        overlap.display_copy(path, copy, results[i])
        values.append(fits.getdata(copy).mean())
    assert abs(values[0]-values[1]) < .001
    np.testing.assert_allclose(fits.getdata(paths[0]), .02)


def test_missing_catalogue(tmp_path):
    w = WCS(naxis=2)
    candidate, info = refine_master(w, np.zeros((50, 60)), tmp_path)
    assert candidate is w and not info["accepted"]


def test_fisheye_validation():
    model = LensModel(width=4000, height=3000, f=1800, cx=2000, cy=1500,
                      projection="fisheye", parity=-1)
    w, _ = zpn_wcs(model, rotvec_to_matrix(np.array([.7, .1, .2])))
    rng = np.random.default_rng(42)
    x, y = rng.uniform([0, 0], [4000, 3000], (4500, 2)).T
    ra, dec = w.all_pix2world(x, y, 0)
    w.wcs.crpix += [4, -3]
    info = {}
    _fit(w, model, ra, dec, x, y, info)
    assert info["accepted"] and info["after_px"][1] < .01
    info = {}
    _fit(w, model, ra, dec, x+4, y-3, info)
    assert not info["accepted"]
