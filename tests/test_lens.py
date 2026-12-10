import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from aaaa_common.lensmodel import (LensModel, fit_sip, write_wcs, hugin_params,  # noqa: E402
                                  rotvec_to_matrix, matrix_to_rotvec)
from dddd.profile_fit import fit_profile, profile_quality  # noqa: E402
import synth  # noqa: E402


def test_rotvec_roundtrip():
    rng = np.random.default_rng(3)
    for _ in range(50):
        rv = rng.normal(size=3)
        rv *= rng.uniform(0, 3.1) / np.linalg.norm(rv)
        R = rotvec_to_matrix(rv)
        assert np.allclose(rotvec_to_matrix(matrix_to_rotvec(R)), R, atol=1e-9)


def test_undistort_inverse():
    m = synth.truth_model(p1=2e-4, p2=-1e-4)
    xn = np.linspace(-1.1, 1.1, 50)
    yn = np.linspace(-0.7, 0.7, 50)
    xd, yd = m.distort_norm(xn, yn)
    bx, by = m.undistort_norm(xd, yd)
    assert np.max(np.abs(bx - xn)) < 1e-9 and np.max(np.abs(by - yn)) < 1e-9


def _frames(model, cat):
    W, H = synth.W, synth.H
    specs = [
        ("quer_horizont_unten", synth.look_rotation(200, 30, 0), lambda x, y: y < 0.70 * H),
        ("quer_ueber_kopf", synth.look_rotation(205, 35, 180), lambda x, y: y > 0.30 * H),
        ("hoch_links", synth.look_rotation(210, 28, 90), lambda x, y: x > 0.28 * W),
        ("hoch_rechts", synth.look_rotation(195, 33, -90), lambda x, y: x < 0.72 * W),
    ]
    return [synth.make_frame(n, model, R, cat, sky, seed=i) for i, (n, R, sky) in enumerate(specs)]


@pytest.fixture(scope="module")
def fitted():
    truth = synth.truth_model()
    cat = synth.catalog()
    frames = _frames(truth, cat)
    res, grid = fit_profile(frames, *cat, terms="k1k2k3", log=lambda *_: None)
    return truth, res, grid, frames, cat


def test_multi_frame_fit_recovers_distortion(fitted):
    truth, res, grid, _f, _c = fitted
    err = synth.distortion_error(res.model, truth)
    print("RMS", res.rms, "Geometriefehler", err, "Abdeckung", grid.tolist())
    assert res.rms < 0.3
    assert err < 0.5           # over the WHOLE image, including the foreground of each single frame
    assert (grid >= 5).all()


def test_small_sky_parts_combine():
    """Four frames with only ~35 % sky each, in different corners, combine into a good profile."""
    truth = synth.truth_model(k3=-0.0008)
    cat = synth.catalog()
    W, H = synth.W, synth.H
    specs = [
        ("oben", synth.look_rotation(200, 30, 0), lambda x, y: y < 0.35 * H),
        ("unten", synth.look_rotation(205, 35, 180), lambda x, y: y > 0.65 * H),
        ("links", synth.look_rotation(210, 28, 90), lambda x, y: x < 0.35 * W),
        ("rechts", synth.look_rotation(195, 33, -90), lambda x, y: x > 0.65 * W),
    ]
    frames = [synth.make_frame(n, truth, R, cat, sky, seed=i) for i, (n, R, sky) in enumerate(specs)]
    res1, _g = fit_profile(frames[:1], *cat, terms="k1k2k3", log=lambda *_: None)
    resn, grid = fit_profile(frames, *cat, terms="k1k2k3", log=lambda *_: None)
    e1 = synth.distortion_error(res1.model, truth)
    en = synth.distortion_error(resn.model, truth)
    print("ein Bild (35 % Himmel):", e1, "vier Bilder:", en, grid.tolist())
    # Note: if the lens matches the model exactly, a single partial frame is already enough.
    # Several frames guard against deviations of real lenses.
    assert en < 0.5 and e1 < 2.0


def test_sip_export_matches_model(fitted, tmp_path):
    from astropy.io import fits
    from astropy.wcs import WCS
    _t, res, _g, _f, _c = fitted
    m = res.model
    sip = fit_sip(m, order=5)
    assert sip["err_forward"] < 0.5          # Order 5: corners ~0.4 px, order 7: ~0.03 px
    p = tmp_path / "distortion.wcs"
    write_wcs(str(p), m, sip)
    hdr = fits.getheader(str(p))
    w = WCS(hdr)
    assert w.sip is not None
    x = np.linspace(0, m.width - 1, 30)
    y = np.linspace(0, m.height - 1, 30)
    gx, gy = np.meshgrid(x, y)
    pix = np.c_[gx.ravel(), gy.ravel()]
    foc = w.sip_pix2foc(pix, 0)
    ix, iy = m.ideal_pix(pix[:, 0], pix[:, 1])
    # astropy (origin=0): focus relative to CRPIX, shifted by 1
    fx, fy = foc[:, 0] + m.cx + 1, foc[:, 1] + m.cy + 1
    d = np.hypot(fx - ix, fy - iy)
    print("SIP über astropy, max Abweichung", d.max())
    assert d.max() < sip["err_forward"] + 0.05


def test_hugin_params_reproduce_model():
    m = synth.truth_model()
    h = hugin_params(m)
    print(h)
    assert abs(h["a"] + h["b"] + h["c"] + h["d"] - 1) < 1e-9
    assert h["max_err_px"] < 1.0
    assert 90 < h["v"] < 120


def test_quality_dict(fitted):
    _t, res, grid, _f, _c = fitted
    q, sip = profile_quality(res, grid)
    assert q["coverage_ok"]
    assert q["edge_correction_px"] > 10
