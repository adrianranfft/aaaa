"""Shower filter of the meteor master (change ssss-workflow-steps), synthetic WCS, without Siril."""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import meteors as M  # noqa: E402
from ssss import sky_master as S  # noqa: E402

H, W = 1200, 1600
RAD = M.SHOWERS["Geminiden"]


def _wcs(ra=RAD[0], dec=RAD[1], scale=0.02):
    from astropy.wcs import WCS
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crval = [ra, dec]
    w.wcs.crpix = [W / 2 + 1, H / 2 + 1]
    w.wcs.cd = np.array([[-scale, 0.0], [0.0, scale]])
    w.wcs.set()
    return w


def _trail(tid, frame, p0, p1, selected=True, cls="meteor"):
    return M.Trail(id=tid, frame=frame, file=f"F{frame}.NEF", time="2026-12-14T22:00:00", x0=p0[0], y0=p0[1], x1=p1[0], y1=p1[1], length=math.dist(p0, p1),
                   width=2.0, flux=1.0, peak=1.0, cls=cls, selected=selected)


def _radiant_px(w):
    x, y = w.all_world2pix([RAD[0]], [RAD[1]], 0)
    return float(x[0]), float(y[0])


def test_on_radiant_inside_outside_and_through():
    w = _wcs(scale=0.02)
    cx, cy = _radiant_px(w)
    p = M.Params(shower="Geminiden", radiant_tol=8.0)
    away = _trail(1, 0, (cx + 200, cy + 100), (cx + 400, cy + 200))        # on a line from the radiant
    through = _trail(2, 0, (cx - 200, cy - 100), (cx + 200, cy + 100))    # crosses the radiant
    off = _trail(3, 0, (cx + 200, cy - 600), (cx + 400, cy - 600))        # far off the radiant's circle
    assert M.on_radiant(away, p, w)
    assert not M.on_radiant(through, p, w)
    assert not M.on_radiant(off, p, w)
    assert not M.on_radiant(away, p, None)


def test_tolerance_changes_membership():
    w = _wcs(scale=0.02)
    cx, cy = _radiant_px(w)
    t = _trail(1, 0, (cx + 300, cy + 150), (cx + 500, cy + 300))      # great circle passes a few ° off
    g = M.radiant_geometry(t, w, RAD)
    assert g is not None and g[1]
    d = g[0]
    assert M.on_radiant(t, M.Params(shower="Geminiden", radiant_tol=d + 0.5), w)
    assert not M.on_radiant(t, M.Params(shower="Geminiden", radiant_tol=max(0.0, d - 0.5)), w)


def test_filter_shower_split_and_selection_unchanged():
    w = _wcs(scale=0.02)
    cx, cy = _radiant_px(w)
    p = M.Params(shower="Geminiden", radiant_tol=8.0)
    trs = [_trail(1, 0, (cx + 200, cy + 100), (cx + 400, cy + 200)),
           _trail(2, 0, (cx + 200, cy - 600), (cx + 400, cy - 600)),
           _trail(3, 1, (cx + 200, cy + 100), (cx + 400, cy + 200)),            # frame 1 without WCS
           _trail(4, 0, (cx + 200, cy + 100), (cx + 400, cy + 200), selected=False)]
    keep, off, nowcs = M.filter_shower(trs, p, {0: w, 1: None}.get)
    assert [t.id for t in keep] == [1] and [t.id for t in off] == [2] and [t.id for t in nowcs] == [3]
    assert [t.selected for t in trs] == [True, True, True, False]


def test_assign_radiant_clears_stale_membership():
    w = _wcs(scale=0.02)
    cx, cy = _radiant_px(w)
    t = _trail(1, 0, (cx + 200, cy - 600), (cx + 400, cy - 600), cls="unsicher")
    t.shower = "Geminiden"                                    # from an earlier run with a wide tolerance
    M.assign_radiant([t], M.Params(shower="Geminiden", radiant_tol=8.0), {0: w}, set_class=False)
    assert t.shower == "" and t.radiant_dist > 8.0


def test_master_suffix():
    assert M.master_suffix("Geminiden") == "Geminiden"
    assert M.master_suffix("Tauriden (Süd)") == "Tauriden_Sued"
    assert M.master_suffix("Eta-Aquariiden") == "Eta-Aquariiden"


def test_sky_master_keep_hook_limits_warped_trails(tmp_path, monkeypatch):
    w = _wcs(scale=0.02)
    hdr = S.wcs_to_text(w)
    info = {0: dict(wcs=hdr, solved=True, time="2026-12-14T22:00:00", stars=100),
            1: dict(wcs=hdr, solved=True, time="2026-12-14T22:00:10", stars=90)}

    class FakeSolver:
        def __init__(self, *_a, **_k):
            pass

        def solve(self, sources, keep=None):
            return {f: info[f] for f in sources}

        def reference_image(self, frame, src):
            return np.zeros((3, H, W), np.float32), w

    monkeypatch.setattr(S, "SkySolver", FakeSolver)
    built = {}

    def fake_build(trails, wcs_of, *_a, **_k):
        built["ids"] = [t.id for t in trails]
        built["wcs"] = [wcs_of(t.frame) is not None for t in trails]
        return "out.fit", []
    monkeypatch.setattr(S, "build_sky_master", fake_build)
    trs = [_trail(1, 0, (10, 10), (50, 50)), _trail(2, 1, (10, 10), (50, 50))]
    for t in trs:
        t.extra["crop"] = "x.npz"
    seen = {}

    def keep(trails, wcs_of):
        seen["wcs"] = {t.frame: wcs_of(t.frame) is not None for t in trails}
        return [t for t in trails if t.id == 2]
    S.sky_master(trs, lambda f: f"F{f}.NEF", None, str(tmp_path), str(tmp_path / "m.fit"), log=lambda *_: None,
                 keep=keep)
    assert seen["wcs"] == {0: True, 1: True}
    assert built["ids"] == [2] and built["wcs"] == [True]


def test_master_stem_automatic_and_own_name():
    assert M.master_stem("", "Z5II", "registriert", "Geminiden", True) == "Z5II_meteor_master_registriert_Geminiden"
    assert M.master_stem("  ", "Z5II", "unregistriert", "Geminiden", False) == "Z5II_meteor_master_unregistriert"
    assert M.master_stem("Geminiden 2026 Z5II.fit", "Z5II", "registriert", "Geminiden", True) == "Geminiden 2026 Z5II"
    assert M.master_stem("a.TIF", "x", "registriert") == "a"
    assert M.master_stem('Gem:2026/Z5?"*', "x", "registriert") == "Gem_2026_Z5___"
    assert M.master_stem("name. ", "x", "registriert") == "name"
    assert M.master_stem(" ... ", "Z5II", "registriert") == "Z5II_meteor_master_registriert"
