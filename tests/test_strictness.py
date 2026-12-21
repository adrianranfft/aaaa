"""Strictness levels of the classification (change ssss-strictness-levels), synthetic trails only."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import fp_filters as F  # noqa: E402
from ssss import meteors as M  # noqa: E402

SHAPE = (2000, 3000)


def _t(frame, x0, y0, x1, y1, peak=300.0, **extra):
    t = M.Trail(frame, f"f{frame}.fit", "", x0, y0, x1, y1, math.hypot(x1 - x0, y1 - y0) + 1, 3.0, 1.0, peak)
    t.extra.update(extra)
    return t


def _mixed():
    """Residues with peak 45 (normal and streng take them, vorsichtig needs 60), residues with peak 25 (only
    streng, from 20), a static spot in 4 frames (normal and streng; vorsichtig needs 4 other frames), lone meteors."""
    tr = [_t(f, 1000 + 10 * k, 1000 + 8 * k, 1025 + 10 * k, 1003 + 8 * k, peak=45.0)
          for k, f in enumerate((100, 104, 109))]                                   # peak 45: normal + streng
    tr += [_t(f, 2000 + 10 * k, 300 + 8 * k, 2025 + 10 * k, 303 + 8 * k, peak=25.0)
           for k, f in enumerate((200, 204, 209))]                                  # peak 25: streng only
    tr += [_t(f, 500, 1500, 600, 1520) for f in (300, 310, 320, 330)]               # static in 4 frames
    tr += [_t(400, 2500, 1500, 2600, 1560), _t(410, 300, 300, 420, 360)]            # lone meteors
    return tr


def _meteors(level):
    tr = _mixed()
    M.classify_level(tr, SHAPE, M.Params(), level)
    return {i for i, t in enumerate(tr) if t.cls == "meteor"}


def test_normal_equals_defaults():
    assert F.params_for("normal") == F.FilterParams() and F.params_for(None) == F.FilterParams()
    assert F.params_for("unbekannt") == F.FilterParams() and F.level_name("x") == "normal"
    a, b = _mixed(), _mixed()
    M.classify(a, SHAPE, M.Params(), border=M.limits(M.Params()).erode)
    M.classify_level(b, SHAPE, M.Params(), "normal")
    assert [(t.cls, t.note) for t in a] == [(t.cls, t.note) for t in b]


def test_levels_ordered_and_different():
    v, n, s = _meteors("vorsichtig"), _meteors("normal"), _meteors("streng")
    assert s <= n <= v
    assert len(s) < len(n) < len(v)
    assert {10, 11} <= s                                                  # the lone meteors survive everything


def test_stricter_level_never_brings_a_trail_back():
    """A trail sorted out by a milder level keeps that class even if the stricter thresholds alone would
    let it pass (here: forced by a fake level that is milder in one rule)."""
    old = dict(F.LEVELS)
    try:
        F.LEVELS["streng"] = F.FilterParams(static_min=99, drift_min=0)          # milder than normal!
        tr = _mixed()
        M.classify_level(tr, SHAPE, M.Params(), "streng")
        assert {i for i, t in enumerate(tr) if t.cls == "meteor"} <= _meteors("normal")
    finally:
        F.LEVELS.clear()
        F.LEVELS.update(old)


def test_finish_uses_level():
    tr = _mixed()
    M.finish(tr, SHAPE, M.Params(), level="streng")
    faint = [t for t in tr if t.peak == 25.0]
    assert all(t.cls == "artefakt" and not t.selected for t in faint)


# ----------------------------------------------------------------------------- review decisions survive
from ssss import benchmark as BM  # noqa: E402
from ssss import review_tabs as RT  # noqa: E402

CLS_TXT = {c: c for c in M.CLASSES}


def _reviewed():
    tr = _mixed()
    M.finish(tr, SHAPE, M.Params(), level="normal")
    return tr


def test_rejection_survives_round_trip():
    tr = _reviewed()
    faint = next(t for t in tr if t.peak == 25.0)
    assert faint.cls == "meteor" and faint.selected
    RT.unmark(faint)                                                     # key U
    M.reclassify(tr, SHAPE, M.Params(), "streng")
    assert faint.cls == "artefakt" and not faint.selected
    M.reclassify(tr, SHAPE, M.Params(), "vorsichtig")
    assert faint.cls == "meteor" and not faint.selected and RT.is_rejected(faint)
    assert faint in [t for t in tr if RT.review_tabs(M.CLASSES, CLS_TXT)[2][2](t)]   # tab "Abgelehnt"


def test_confirmed_meteor_unaffected():
    tr = _reviewed()
    faint = next(t for t in tr if t.peak == 25.0)
    RT.mark_meteor(faint, CLS_TXT)                                       # key M
    M.reclassify(tr, SHAPE, M.Params(), "streng")
    assert (faint.cls, faint.selected) == ("meteor", True)


def test_manual_class_kept():
    tr = _reviewed()
    lone = tr[-1]
    lone.cls, lone.selected = "flugzeug", False                          # what _set_cls does
    lone.extra.update(manual_cls=True, rejected=True)
    for level in ("streng", "vorsichtig", "normal"):
        M.reclassify(tr, SHAPE, M.Params(), level)
        assert lone.cls == "flugzeug" and not lone.selected


def test_new_candidate_after_milder_level():
    tr = _reviewed()
    static = [t for t in tr if t.x0 == 500]
    M.reclassify(tr, SHAPE, M.Params(), "streng")
    assert all(t.cls == "artefakt" and not t.selected for t in static)
    n = M.reclassify(tr, SHAPE, M.Params(), "vorsichtig")
    assert n >= 4 and all(t.cls == "meteor" and t.selected for t in static)   # untouched -> candidates


def test_older_project_rejections_migrated():
    tr = _reviewed()
    faint = next(t for t in tr if t.peak == 25.0)
    faint.selected = False                                               # rejected before the flag existed
    assert "rejected" not in faint.extra
    M.reclassify(tr, SHAPE, M.Params(), "vorsichtig")
    assert faint.extra.get("rejected") and not faint.selected


def test_picked_trail_stays_selected():
    tr = _reviewed()
    sat = tr[0]                                                          # an artefact, picked by "Nur Strom"
    assert sat.cls == "artefakt"
    RT.set_selected(sat, True)
    M.reclassify(tr, SHAPE, M.Params(), "streng")
    assert sat.selected and sat.extra.get("picked")
    RT.set_selected(sat, False)
    assert sat.extra.get("rejected") and "picked" not in sat.extra


def test_benchmark_reads_the_flag():
    tr = _reviewed()
    faint = next(t for t in tr if t.peak == 25.0)
    RT.unmark(faint)
    M.reclassify(tr, SHAPE, M.Params(), "streng")
    assert faint.cls == "artefakt" and BM.user_decision(faint) == BM.NOT
