import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import synth
from aaaa_common.lensmodel import fit_sip, write_wcs, radec_to_vec
from aaaa_common.profile_check import compare


class TruthWCS:
    """duck-typed WCS: pixel -> sky via the true lens."""
    def __init__(self, model, R):
        self.m, self.R = model, R

    def all_pix2world(self, x, y, origin):
        xn, yn = self.m.pix_to_norm(x, y)
        c = np.stack([xn, self.m.parity * yn, np.ones_like(xn)], axis=1)
        v = c @ self.R          # R^T c
        v /= np.linalg.norm(v, axis=1)[:, None]
        ra = np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360
        dec = np.degrees(np.arcsin(v[:, 2]))
        return ra, dec


def test_compare_good_and_bad(tmp_path):
    truth = synth.truth_model()
    R = synth.look_rotation(200, 30, 20)
    good = tmp_path / "good.wcs"
    write_wcs(str(good), truth, fit_sip(truth, 7))
    wrong = synth.truth_model(k1=-0.005, k2=0.0)
    bad = tmp_path / "bad.wcs"
    write_wcs(str(bad), wrong, fit_sip(wrong, 7))
    rng = np.random.default_rng(0)
    sx = rng.uniform(0, synth.W, 2000)
    sy = rng.uniform(0, 0.6 * synth.H, 2000)       # sky only at the top
    fw = TruthWCS(truth, R)
    g = compare(fw, str(good), sx, sy)
    b = compare(fw, str(bad), sx, sy)
    print(g, b)
    assert g["max_px"] < 0.2
    assert b["max_px"] > 3
