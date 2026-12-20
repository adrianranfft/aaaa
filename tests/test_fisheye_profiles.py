"""Fisheye lens model, ZPN WCS from profiles, fisheye fit and storage (dddd-fisheye-profiles)."""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common.lensmodel import (LensModel, radec_to_vec, rotvec_to_matrix, vec_to_radec,  # noqa: E402
                                   zpn_wcs)
from aaaa_common import lens_sidecar as LS  # noqa: E402
from aaaa_common import profiles as P  # noqa: E402
from dddd.profile_fit import FrameData, fit_profile, profile_quality  # noqa: E402

quiet = lambda *_: None  # noqa: E731


def _fish(W=8256, H=5504, f=3270.0, **kw):
    return LensModel(width=W, height=H, f=f, cx=(W - 1) / 2 + kw.pop("dx", 0.0), cy=(H - 1) / 2 + kw.pop("dy", 0.0),
                     projection="fisheye", **kw)


def test_fisheye_ray_round_trip():
    m = _fish(k1=-0.04, k2=0.004)
    for deg in (0.0, 45.0, 85.0):
        a = math.radians(deg)
        v = np.array([[math.sin(a) * math.cos(0.7), math.sin(a) * math.sin(0.7), math.cos(a)]])
        x, y, ok = m.project(np.eye(3), v)
        back = m.pix_to_vec(x, y)
        assert ok[0] and np.max(np.abs(back - v)) < 1e-6, deg


def test_rectilinear_projection_unchanged():
    m = LensModel(width=6048, height=4024, f=2700.0, cx=3020.0, cy=2015.0, k1=-0.1, k2=0.02, parity=-1)
    rng = np.random.default_rng(1)
    v = rng.normal(size=(200, 3))
    v[:, 2] = np.abs(v[:, 2]) + 1.0
    v /= np.linalg.norm(v, axis=1)[:, None]
    x, y, ok = m.project(np.eye(3), v)
    ex, ey = m.norm_to_pix(v[:, 0] / v[:, 2], -v[:, 1] / v[:, 2])        # formula before the change
    assert ok.all() and np.allclose(x, ex) and np.allclose(y, ey)


def _check_zpn(m, R):
    w, err = zpn_wcs(m, R)
    W, H = m.width, m.height
    px, py = np.meshgrid(np.linspace(0, W - 1, 15), np.linspace(0, H - 1, 11))
    px, py = px.ravel(), py.ravel()
    ra, dec = vec_to_radec(m.pix_to_vec(px, py) @ R)
    u, v = w.all_world2pix(ra, dec, 0)
    return w, err, float(np.max(np.hypot(u - px, v - py)))


def test_zpn_matches_fisheye_model():
    R = rotvec_to_matrix([0.3, -1.1, 0.7])
    w, err, real = _check_zpn(_fish(k1=-0.04, dx=12.0, dy=-7.0), R)
    assert "ZPN" in w.wcs.ctype[0] and err < 0.05 and real < 0.05


def test_zpn_matches_rectilinear_model():
    m = LensModel(width=6048, height=4024, f=2689.0, cx=3030.0, cy=2005.0, k1=-0.12, k2=0.03, k3=-0.004)
    _w, err, real = _check_zpn(m, rotvec_to_matrix([1.0, 0.2, -0.4]))
    assert err < 0.2 and real < 0.2


def test_zpn_mirrored():
    _w, err, real = _check_zpn(_fish(k1=-0.04, parity=-1), rotvec_to_matrix([-0.5, 0.8, 2.0]))
    assert err < 0.05 and real < 0.05


def _sky_catalog(n=5000, seed=5):
    rng = np.random.default_rng(seed)
    v = rng.normal(size=(n, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    ra, dec = vec_to_radec(v)
    return ra, dec, np.clip(7.5 - rng.exponential(1.2, n), -1, 7.5)


def _fish_frame(name, truth, R, cat, seed):
    rng = np.random.default_rng(seed)
    W, H = truth.width, truth.height
    ra, dec, mag = cat
    x, y, ok = truth.project(R, radec_to_vec(ra, dec))
    ok &= (x > 3) & (y > 3) & (x < W - 4) & (y < H - 4)
    x, y, mag = x[ok] + rng.normal(0, 0.15, ok.sum()), y[ok] + rng.normal(0, 0.15, ok.sum()), mag[ok]
    o = np.argsort(mag)
    # start: centre-crop solution as SSSS/DDDD produce it – equidistant, centre of the frame, scale 1 % off
    start = LensModel(width=W, height=H, f=truth.f * 1.01, cx=(W - 1) / 2, cy=(H - 1) / 2,
                      parity=truth.parity, projection="fisheye")
    wcs, _e = zpn_wcs(start, R)
    return FrameData(name=name, width=W, height=H, wcs=wcs, det_x=x[o], det_y=y[o],
                     det_flux=10 ** (-0.4 * (mag[o] - 8)))


def test_synthetic_fisheye_fit():
    truth = _fish(W=2000, H=1300, f=800.0, k1=-0.04, dx=3.0, dy=-2.0)
    cat = _sky_catalog()
    frames = [_fish_frame(f"f{i}", truth, rotvec_to_matrix(rv), cat, i)
              for i, rv in enumerate(([0.2, -1.3, 0.4], [1.1, 0.3, -0.6], [-0.7, 0.9, 1.5]))]
    res, grid = fit_profile(frames, *cat, terms="k1k2", log=quiet, projection="fisheye")
    m = res.model
    assert m.fisheye and abs(m.f / truth.f - 1) < 0.005 and res.rms < 0.5, (m.f, res.rms)
    q, sip = profile_quality(res, grid)
    assert sip is None and q["projection"] == "fisheye" and "hugin" not in q


def test_fisheye_profile_saved_without_sip(tmp_path):
    st = P.ProfileStore(str(tmp_path))
    cid = st.save_profile("z7", "tt11", "ohne", _fish(k1=-0.04), None, {"rms_px": 0.3})
    d = st.profile_dir(cid)
    assert not os.path.exists(os.path.join(d, P.WCS_FILE))
    meta = json.load(open(os.path.join(d, P.PROFILE_FILE), encoding="utf-8"))
    assert meta["model"]["projection"] == "fisheye"
    assert st.status("z7", "tt11", "ohne") == "ok"
    assert st.status("z7", "other", "ohne") == "fehlt"


def test_default_store_root(monkeypatch):
    import aaaa_common.ui_common as U
    root = os.path.dirname(os.path.dirname(os.path.abspath(P.__file__)))
    monkeypatch.setattr(U, "load_config", lambda: {})
    assert P.default_store_root() == os.path.join(root, "profiles")
    monkeypatch.setattr(U, "load_config", lambda: {"profile_root": "X:/profile"})
    assert P.default_store_root() == "X:/profile"


def test_profile_find(tmp_path):
    st = P.ProfileStore(str(tmp_path))
    st.equipment.cameras.append(P.Camera("z7", "Z7II", exif_model="NIKON Z 7_2"))
    st.equipment.lenses += [P.Lens("tt11", "TTArtisan 11 mm", 11.0, "fisheye"),
                            P.Lens("v16", "Viltrox 16", 16.0, exif_lens="VILTROX AF 16/1.8 Z")]
    st.save_equipment()
    st.save_profile("z7", "tt11", "ohne", _fish(), None, {})
    st.save_profile("z7", "v16", "ohne", LensModel(width=8256, height=5504, f=3000, cx=4127, cy=2751), None, {})
    assert st.find("NIKON Z 7_2", "", "tt11", 8256, 5504)["lens"] == "tt11"
    assert st.find("NIKON Z 7_2", "", "TTArtisan 11 mm", 8256, 5504)["lens"] == "tt11"   # by name
    assert st.find("NIKON Z 7_2", "VILTROX AF 16/1.8 Z", None, 8256, 5504)["lens"] == "v16"
    assert st.find("NIKON Z 7_2", "", None, 8256, 5504) is None                           # lens unknown
    assert st.find("NIKON Z 5_2", "", "tt11", 8256, 5504) is None                         # camera unknown
    assert st.find("NIKON Z 7_2", "", "tt11", 6048, 4024) is None                         # other size


def test_lens_file_c3_and_no_empty_keys(tmp_path):
    d = str(tmp_path)
    assert LS.set_user(d, focal_mm=0.0, projection="", lens="") is False
    assert not os.path.exists(LS.path_for(d))
    LS.record_measured(d, projection="fisheye", c3=0.0123456)
    e = LS.effective(d)
    assert abs(e["c3"] - 0.0123) < 1e-9 and e["projection"] == "fisheye"
    assert LS.set_user(d, lens="tt11") and LS.effective(d)["lens"] == "tt11"
