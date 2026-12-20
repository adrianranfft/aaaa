"""Solve plan over a whole night (ssss/solve_plan.py) with a fake solver, without Siril."""
import math
import os
import sys
from datetime import datetime, timedelta

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import sky_master as S  # noqa: E402
from ssss import solve_plan as SP  # noqa: E402

quiet = lambda *_: None  # noqa: E731
SHAPE = (1200, 1600)
T0 = datetime(2026, 12, 14, 0, 0, 0)


def _wcs(ra, dec, rot=20.0, scale=0.0175):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return S.frame_wcs((ra, dec), np.array([[-scale * c, scale * s], [scale * s, scale * c]]), SHAPE)


class Night:
    """Frames every 20 s; setup changes at the given frames (new pointing from then on)."""

    def __init__(self, n=200, changes=(), unsolvable=(), dt=20.0):
        self.n, self.dt = n, dt
        self.unsolvable = set(unsolvable)
        self.bases = [(0, _wcs(100.0, 30.0))]
        for k, f in enumerate(changes):
            self.bases.append((f, _wcs(100.0 + 4 * (k + 1), 30.0 + (k + 1), rot=20.0 + 3 * (k + 1))))

    def time(self, f):
        return T0 + timedelta(seconds=self.dt * f)

    def truth(self, f):
        start, base = [b for b in self.bases if b[0] <= f][-1]
        return S.shifted_wcs(base, (self.time(f) - T0).total_seconds())

    def sources(self):
        return {f: f"frame_{f:04d}.NEF" for f in range(self.n)}

    def times(self):
        return {f: self.time(f).isoformat() for f in range(self.n)}


class FakeSolver:
    def __init__(self, night):
        self.night = night
        self.cache = {}
        self.order = []

    def solve(self, sources):
        for f, src in sources.items():
            self.order.append(f)
            ok = f not in self.night.unsolvable
            self.cache[src] = dict(solved=ok, wcs=S.wcs_to_text(self.night.truth(f)) if ok else None,
                                   shape=list(SHAPE), stars=100, time=self.night.time(f).isoformat())
        return {f: self.cache[s] for f, s in sources.items()}

    def _cached(self, src):
        return self.cache.get(src)


def _check(res, night, frames):
    for f in frames:
        w = S.wcs_from_header_text(res[f]["wcs"])
        a = np.array(w.all_pix2world([100, 800, 1500], [100, 600, 1100], 0))
        b = np.array(night.truth(f).all_pix2world([100, 800, 1500], [100, 600, 1100], 0))
        assert np.allclose(a, b, atol=1e-6), f


def _run(night, mode="anchors", patterns=None):
    sv = FakeSolver(night)
    res = SP.run_plan(sv, night.sources(), night.times(), patterns, mode, None, quiet)
    return sv, res


# ----------------------------------------------------------------------------- star patterns

def _patterns(n, jumps=None, cloudy=(), drift=(3.0, 1.0), seed=2):
    rng = np.random.default_rng(seed)
    x0, y0 = rng.uniform(100, 1500, 60), rng.uniform(100, 1100, 60)
    jumps = jumps or {}
    out = {}
    for f in range(n):
        jx, jy = jumps.get(f, (0.0, 0.0))
        x = x0 + drift[0] * f + jx + rng.normal(0, 0.3, 60)
        y = y0 + drift[1] * f + jy + rng.normal(0, 0.3, 60)
        k = 5 if f in cloudy else 60
        out[f] = dict(time=(T0 + timedelta(seconds=20 * f)).isoformat(), n=k, x=list(x[:k]), y=list(y[:k]))
    return out


def test_pattern_steady_drift_no_candidate():
    cands, cloudy = SP.pattern_steps(_patterns(20), list(range(20)))
    assert cands == [] and cloudy == set()


def test_pattern_bump():
    jumps = {f: (60.0, -25.0) for f in range(10, 20)}
    cands, _c = SP.pattern_steps(_patterns(20, jumps), list(range(20)))
    assert cands == [(9, 10)]


def test_pattern_bump_and_return():
    jumps = {f: (60.0, -25.0) for f in (9, 10, 11)}
    cands, _c = SP.pattern_steps(_patterns(20, jumps), list(range(20)))
    assert cands == [(8, 9), (11, 12)]


def test_pattern_cloudy_frame_bridged():
    cands, cloudy = SP.pattern_steps(_patterns(20, cloudy={7}), list(range(20)))
    assert cloudy == {7} and cands == []


# ----------------------------------------------------------------------------- plan

def test_pose_difference_roll_and_pointing():
    w = _wcs(100.0, 30.0)
    t = T0
    assert SP.same_setup(w, t, S.shifted_wcs(w, 600), t + timedelta(seconds=600), SHAPE)
    assert not SP.same_setup(w, t, _wcs(100.0, 30.0, rot=20.5), t, SHAPE)       # roll only
    assert not SP.same_setup(w, t, _wcs(100.0, 30.2), t, SHAPE)                 # pointing


def test_anchors_without_change():
    night = Night(200)
    sv, res = _run(night)
    assert len(sv.order) == 5                       # 45 frames per 15-min window -> 5 windows
    _check(res, night, range(200))
    assert sum(1 for d in res.values() if d["solved"]) == 5


def test_binary_search_finds_change():
    night = Night(200, changes=(118,))
    sv, res = _run(night)
    assert len(sv.order) <= 5 + 8
    assert res[117]["setup"] != res[118]["setup"]
    _check(res, night, range(200))


def test_candidate_tried_first():
    night = Night(200, changes=(118,))
    pats = _patterns(200, {f: (60.0, -25.0) for f in range(118, 200)}, drift=(0.0, 0.0))
    sv, res = _run(night, patterns=pats)
    assert sv.order[5:7] == [117, 118] and len(sv.order) == 7
    _check(res, night, range(200))


def test_bump_and_return_found_by_pattern():
    night = Night(200, changes=(100, 104))
    night.bases[2] = (104, night.bases[0][1])     # back to the first pointing
    pats = _patterns(200, {f: (60.0, -25.0) for f in range(100, 104)}, drift=(0.0, 0.0))
    sv, res = _run(night, patterns=pats)
    _check(res, night, [f for f in range(200)])
    assert res[101]["setup"] != res[99]["setup"]


def test_cloudy_anchor_next_best_tried():
    night = Night(45, unsolvable={22})
    pats = _patterns(45, drift=(0.0, 0.0))
    pats[22]["n"] = 60
    for f in pats:
        pats[f]["n"] = 80 if f == 22 else (70 if f == 30 else 60)
    sv, res = _run(night, patterns=pats)
    assert sv.order[:2] == [22, 30] and res[22]["wcs"] and not res[22]["solved"]


def test_all_frames_mode_derives_unsolvable():
    night = Night(100, unsolvable={50})
    sv, res = _run(night, mode="all")
    assert len(sv.order) == 100 and not res[50]["solved"] and res[50]["from"] in (49, 51)
    _check(res, night, range(100))


def test_unknown_range_without_solution():
    night = Night(90, changes=(60,), unsolvable=set(range(1, 89)) - {22})
    sv, res = _run(night)
    # windows 0–44 (anchor 22) and 45–89 (no solvable frame except none) -> only frame 22 solved
    assert res[22]["solved"]
    night2 = Night(90, changes=(60,), unsolvable=set(range(23, 67)))
    sv2, res2 = _run(night2)
    assert all(res2[f]["wcs"] is None for f in range(23, 67))
    _check(res2, night2, list(range(0, 23)) + list(range(67, 90)))


def test_frames_json_used_by_frame_wcs_map(tmp_path):
    night = Night(60)
    sky = tmp_path / "sky"
    sky.mkdir()
    SP.run_plan(FakeSolver(night), night.sources(), night.times(), None, "anchors", str(sky / "frames.json"), quiet)
    m = S.frame_wcs_map(str(tmp_path), lambda f: night.sources().get(f), [3, 40])
    assert set(m) == {3, 40}
    _check({f: dict(wcs=S.wcs_to_text(w)) for f, w in m.items()}, night, [3, 40])


def test_exif_time_format(monkeypatch):
    import aaaa_common.exif as E
    monkeypatch.setattr(E, "read_exif", lambda p: {"date": "2026:12:14 01:32:49"})
    assert SP.exif_time("x.NEF") == "2026-12-14T01:32:49"


# ----------------------------------------------------------------------------- mean pose per setup

def _rotated(w, deg, dra=0.0):
    """w turned by deg about the image centre axis (CD rotated) and moved by dra in RA."""
    m = w.deepcopy()
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    m.wcs.cd = np.array(m.wcs.cd) @ np.array([[c, -s], [s, c]])
    m.wcs.crval = [m.wcs.crval[0] + dra, m.wcs.crval[1]]
    m.wcs.set()
    return m


class NoisySolver(FakeSolver):
    """Every solve carries a roll error of up to ±0.15° and a small pointing error, like real crop solves."""

    def solve(self, sources):
        out = super().solve(sources)
        rng = np.random.default_rng(len(self.order))
        for f, src in sources.items():
            if self.cache[src]["solved"]:
                w = _rotated(self.night.truth(f), rng.uniform(-0.15, 0.15), rng.uniform(-0.02, 0.02))
                self.cache[src]["wcs"] = S.wcs_to_text(w)
        return out


def _err_deg(w, truth):
    xs, ys = [0, 1599, 0, 1599], [0, 0, 1199, 1199]
    a = np.array(w.all_pix2world(xs, ys, 0)).T
    b = np.array(truth.all_pix2world(xs, ys, 0)).T
    return max(math.degrees(math.acos(float(np.clip(SP._vec(*p) @ SP._vec(*q), -1, 1)))) for p, q in zip(a, b))


def test_noisy_solves_stay_one_setup_and_mean_is_better():
    night = Night(n=400, dt=20.0)                       # 2 h 13 min -> 9 windows, no change
    sv = NoisySolver(night)
    res = SP.run_plan(sv, night.sources(), night.times(), None, "anchors", None, quiet)
    assert {d["setup"] for d in res.values()} == {0}
    assert all(d["pose"] == "mittel" for d in res.values())
    single = [_err_deg(S.wcs_from_header_text(sv.cache[night.sources()[f]]["wcs"]), night.truth(f))
              for f in res if res[f]["solved"]]
    mean = [_err_deg(S.wcs_from_header_text(res[f]["wcs"]), night.truth(f)) for f in res]
    assert max(mean) < 0.6 * max(single)


def test_mean_pose_refuses_other_geometry():
    t = T0
    a = _wcs(100.0, 30.0)
    b = a.deepcopy()
    b.wcs.crpix = [b.wcs.crpix[0] + 5, b.wcs.crpix[1]]
    b.wcs.set()
    assert SP.mean_pose([(a, t), (a.deepcopy(), t)], t, SHAPE) is not None
    assert SP.mean_pose([(a, t), (b, t)], t, SHAPE) is None
    assert SP.mean_pose([(a, t)], t, SHAPE) is None


def test_mean_pose_refuses_member_too_far_off():
    t = T0
    a = _wcs(100.0, 30.0)
    assert SP.mean_pose([(a, t), (_rotated(a, 0.6), t)], t, SHAPE) is None


def _nearest_single_errors(sv, night, res):
    """Errors of the old way: every frame from the nearest single solution, shifted by sidereal time."""
    solved = [f for f in res if res[f]["solved"]]
    out = []
    for f in res:
        g = min(solved, key=lambda x: abs(x - f))
        w = S.shifted_wcs(S.wcs_from_header_text(sv.cache[night.sources()[g]]["wcs"]), night.dt * (f - g))
        out.append(_err_deg(w, night.truth(f)))
    return out


class CreepNight(Night):
    """Mount sags slowly: the pointing creeps by 0.06° per hour in declination."""

    def truth(self, f):
        w = super().truth(f).deepcopy()
        w.wcs.crval = [w.wcs.crval[0], w.wcs.crval[1] + 0.06 * self.dt * f / 3600.0]
        w.wcs.set()
        return w


def test_creeping_mount_uses_local_mean():
    night = CreepNight(n=600, dt=20.0)                  # 3 h 20 min -> 0.2° creep, more than the 0.05° tolerance
    sv = NoisySolver(night)
    res = SP.run_plan(sv, night.sources(), night.times(), None, "anchors", None, quiet)
    assert {d["setup"] for d in res.values()} == {0}
    assert all(d["pose"] == "mittel" for d in res.values())
    single = _nearest_single_errors(sv, night, res)
    mean = [_err_deg(S.wcs_from_header_text(res[f]["wcs"]), night.truth(f)) for f in res]
    assert max(mean) < 0.8 * max(single)
    assert np.median(mean) < 0.7 * np.median(single)
