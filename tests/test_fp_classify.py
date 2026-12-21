"""Classification with the false-positive rules (meteors.classify, change ssss-false-positive-filters)."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import meteors as M  # noqa: E402

SHAPE = (2000, 3000)


def _t(frame, x0, y0, x1, y1, width=3.0, **extra):
    t = M.Trail(frame, f"f{frame}.fit", "", x0, y0, x1, y1, math.hypot(x1 - x0, y1 - y0) + 1, width, 1.0, 1.0)
    t.extra.update(extra)
    return t


def _run(trails):
    return M.finish(trails, SHAPE, M.Params())


def test_static_artefact_deselected_with_reason():
    tr = [_t(f, 1000, 1000, 1100, 1050) for f in (0, 5, 9, 20)] + [_t(3, 500, 500, 600, 520)]
    _run(tr)
    art = [t for t in tr if t.cls == "artefakt"]
    assert len(art) == 4 and all(not t.selected and "gleiche Stelle in 3 Bildern" in t.note for t in art)
    lone = [t for t in tr if t.frame == 3][0]
    assert lone.cls == "meteor" and lone.selected


def test_two_other_frames_are_not_static():
    tr = [_t(f, 1000, 1000, 1100, 1050) for f in (0, 5, 9)]
    _run(tr)
    assert all(t.cls != "artefakt" for t in tr)


def test_confirmed_meteor_keeps_class_and_selection():
    tr = [_t(f, 1000, 1000, 1100, 1050) for f in (0, 5, 9, 20)]
    tr[0].extra["confirmed"] = True
    tr[0].cls, tr[0].note = "meteor", "vorher: Satellit"
    _run(tr)
    c = [t for t in tr if t.extra.get("confirmed")][0]
    assert (c.cls, c.selected, c.note) == ("meteor", True, "vorher: Satellit")


def test_unsharp_band_is_artefact():
    tr = [_t(0, 500, 500, 600, 520, contrast=0.2), _t(1, 1500, 800, 1600, 830, contrast=0.95)]
    _run(tr)
    assert (tr[0].cls, tr[0].note) == ("artefakt", "unscharf (Wolke/Dunst)")
    assert tr[1].cls == "meteor"


def test_double_line_is_aircraft():
    tr = [_t(0, 1000, 1000, 1300, 1100), _t(0, 1002, 992, 1302, 1092)]
    _run(tr)
    assert [(t.cls, t.note) for t in tr] == [("flugzeug", "Doppellinie")] * 2


def test_red_with_and_without_neighbour():
    base = [_t(10 + k, 100 + 40 * k, 1800, 200 + 40 * k, 1810, red_share=0.3) for k in range(5)]
    red_nb = [_t(0, 1000, 1000, 1200, 1000, red_share=0.7), _t(1, 1400, 1003, 1600, 1003, red_share=0.7)]
    red_alone = [_t(30, 500, 300, 600, 400, red_share=0.7)]
    tr = base + red_nb + red_alone
    _run(tr)
    assert all(t.cls == "flugzeug" and "rot" in t.note for t in red_nb)
    assert red_alone[0].cls == "meteor" and "rot – Flugzeug?" in red_alone[0].note


def test_strobes_alone_only_add_a_note():
    tr = [_t(0, 500, 500, 700, 600, peaks=4, peak_cv=0.1)]
    _run(tr)
    assert tr[0].cls == "meteor" and "Blinklicht?" in tr[0].note


def test_brightened_frame_gives_uncertain():
    tr = [_t(0, 500, 500, 600, 520, bg_level=4.0), _t(0, 1500, 900, 1600, 950, bg_level=3.0),
          _t(1, 500, 1500, 600, 1520, bg_level=0.1)]
    _run(tr)
    assert [(t.cls, t.note) for t in tr if t.frame == 0] == [("unsicher", "Bild aufgehellt")] * 2
    assert [t.cls for t in tr if t.frame == 1] == ["meteor"]


def test_old_state_without_measures_classifies():
    tr = [_t(0, 500, 500, 600, 520), _t(1, 1500, 800, 1600, 830)]
    _run(tr)
    assert [t.cls for t in tr] == ["meteor", "meteor"]
    assert all(t.extra["static_frames"] == 0 for t in tr)


def test_star_residue_is_artefact():
    tr = [_t(0, 1000, 1000, 1100, 1050, star_share=0.8, fill=0.3), _t(4, 400, 400, 520, 450)]
    _run(tr)
    a = tr[0] if tr[0].frame == 0 else tr[1]
    assert a.cls == "artefakt" and a.note == "Sternreste" and not a.selected


def test_meteor_through_star_field_keeps_class():
    tr = [_t(0, 1000, 1000, 1100, 1050, star_share=0.8, fill=0.9)]
    _run(tr)
    assert tr[0].cls == "meteor" and tr[0].selected


def test_star_residue_skipped_without_star_share():
    tr = [_t(0, 1000, 1000, 1100, 1050, fill=0.2)]   # unregistered reference: no star_share stored
    _run(tr)
    assert tr[0].cls == "meteor"


# ---------------------------------------------------------------- drifting star residues (ssss-drifting-star-residues)

def _residues(frames=(100, 104, 109), length=25, peak=300.0):
    tr = [_t(f, 1000 + 10 * k, 1000 + 8 * k, 1000 + 10 * k + length, 1000 + 8 * k + 3)
          for k, f in enumerate(frames)]
    for t in tr:
        t.peak = peak                                            # residues of bright stars are bright
    return tr


def _no_static():
    from ssss import fp_filters as F
    return F.FilterParams(static_min=99)                         # four trails this close are also "same place"


def test_drifting_residue_is_artefact():
    tr = _residues()
    _run(tr)
    assert all((t.cls, t.note, t.selected) == ("artefakt", "Sternreste – wandert mit dem Himmel", False) for t in tr)
    assert all(t.extra["drift_frames"] == 2 for t in tr)


def test_same_spot_much_later_is_no_residue():
    tr = _residues(frames=(100, 400))
    _run(tr)
    assert all(t.cls == "meteor" and t.extra["drift_frames"] == 0 for t in tr)


def test_meteor_alone_keeps_class():
    tr = _residues() + [_t(104, 2000, 300, 2040, 330)]
    _run(tr)
    lone = [t for t in tr if t.x0 == 2000][0]
    assert lone.cls == "meteor" and lone.selected and lone.extra["drift_frames"] == 0


def test_long_trail_not_a_drifting_residue():
    tr = _residues(frames=(100, 104, 109, 112))
    tr[1].x1, tr[1].y1 = tr[1].x0 + 70, tr[1].y0 + 3           # 71 px: longer than drift_max_len,
    tr[1].length = math.hypot(70, 3) + 1                         # centre stays within the radius
    M.classify(tr, SHAPE, M.Params(), fp=_no_static())
    assert tr[1].extra["drift_frames"] == 3 and tr[1].cls == "meteor"
    assert tr[0].cls == "artefakt"


def test_confirmed_meteor_keeps_class_among_residues():
    tr = _residues(frames=(100, 104, 109, 112))
    tr[0].extra["confirmed"] = True
    tr[0].cls = "meteor"
    M.classify(tr, SHAPE, M.Params(), fp=_no_static())
    assert tr[0].cls == "meteor" and tr[1].cls == "artefakt"


def test_faint_trail_not_a_drifting_residue():
    tr = _residues(peak=12.0)                                    # like the faint meteors DSC_4402 / DSC_2531
    _run(tr)
    assert all(t.cls == "meteor" and t.extra["drift_frames"] == 2 for t in tr)


def test_drift_rule_switched_off():
    from ssss import fp_filters as F
    tr = _residues()
    M.classify(tr, SHAPE, M.Params(), fp=F.FilterParams(drift_min=0))
    assert all(t.cls == "meteor" and t.extra["drift_frames"] == 0 for t in tr)
