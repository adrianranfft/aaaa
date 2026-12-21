"""Benchmark of SSSS detection against a growing reference (ssss.benchmark), synthetic projects only."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import benchmark as BM  # noqa: E402
from ssss import meteors as M  # noqa: E402
from ssss import project as SP  # noqa: E402
from ssss import review_tabs as RT  # noqa: E402


def _input(tmp_path, n=10):
    inp = tmp_path / "night"
    inp.mkdir()
    for i in range(n):
        (inp / f"DSC_{1000 + i}.NEF").write_bytes(b"raw")
    return inp


def _trail(i, file, x0, y0, x1, y1, cls="meteor", selected=None, width=3.0, **extra):
    t = M.Trail(i, file, "", x0, y0, x1, y1, ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5, width, 1.0, 1.0, cls=cls,
                selected=(cls == "meteor") if selected is None else selected, id=i, extra=dict(extra))
    return t


def _project(inp, trails, register=False, frames=None):
    frames = frames if frames is not None else sorted(str(p) for p in inp.iterdir() if p.is_file())
    d = dict(name="t", input=dict(kind="raw", folder=str(inp), wcs=""), batch=dict(register=register),
             master=dict(mode="kamera", ref=""), ref_image=None, frames=frames, trails=SP.trails_to_list(trails))
    return SP.save(SP.project_path(str(inp)), d)


def _snapshot(folder):
    return {f: (os.path.getsize(os.path.join(folder, f)), os.path.getmtime(os.path.join(folder, f)))
            for f in os.listdir(folder)}


# ----------------------------------------------------------------------------- 1. reference, picks
def test_init_picks_unknown_and_folder_unchanged(tmp_path):
    inp = _input(tmp_path)
    picks = tmp_path / "Meteore"
    picks.mkdir()
    for f in ("DSC_1002.NEF", "dsc_1005.nef", "DSC_1005.dng", "DSC_9999.NEF"):
        (picks / f).write_bytes(b"x")
    before, before_in = _snapshot(picks), _snapshot(inp)
    ref = BM.new_ref()
    added, unknown, skipped = BM.init(ref, str(inp), str(picks))
    assert added == ["DSC_1002.NEF", "DSC_1005.NEF"]               # NEF + DNG of one frame count once
    assert unknown == ["DSC_9999.NEF"] and skipped == []
    assert _snapshot(picks) == before and _snapshot(inp) == before_in
    rp = BM.save_ref(BM.ref_path(str(inp)), ref)
    assert BM.load_ref(rp)["picks"].keys() == {"DSC_1002.NEF", "DSC_1005.NEF"}
    assert BM.init(BM.load_ref(rp), str(inp), str(picks))[0] == []   # repeated init adds nothing


def test_withdraw_survives_repeated_init(tmp_path):
    inp = _input(tmp_path)
    picks = tmp_path / "meteor"
    picks.mkdir()
    (picks / "DSC_1003.NEF").write_bytes(b"x")
    ref = BM.new_ref()
    BM.init(ref, str(inp), str(picks))
    assert BM.withdraw(ref, "DSC_1003.NEF")
    added, _u, skipped = BM.init(ref, str(inp), str(picks))
    assert added == [] and skipped == ["DSC_1003.NEF"] and "DSC_1003.NEF" not in ref["picks"]


def test_newer_reference_refused(tmp_path):
    p = tmp_path / BM.REF_FILE
    p.write_text(json.dumps(dict(version=BM.VERSION + 1, picks={}, verdicts=[])), encoding="utf-8")
    with pytest.raises(BM.BenchmarkError):
        BM.load_ref(str(p))
    assert json.loads(p.read_text(encoding="utf-8"))["version"] == BM.VERSION + 1


# ----------------------------------------------------------------------------- 2. matching, scoring
def _verdict(file, x0, y0, x1, y1, v, geom="camera"):
    return dict(file=file, x0=x0, y0=y0, x1=x1, y1=y1, width=3, geometry=geom, verdict=v, source="test", date="")


def test_matching_tolerance_direction_and_segments():
    v = [_verdict("DSC_1.NEF", 100, 100, 400, 100, BM.MET)]
    assert BM.verdict_of(_trail(0, "DSC_1.NEF", 106, 104, 394, 98), v, "camera")[0] == BM.MET   # shifted by 6 px
    assert BM.verdict_of(_trail(0, "DSC_1.NEF", 400, 100, 100, 100), v, "camera")[0] == BM.MET  # reversed
    assert BM.verdict_of(_trail(0, "DSC_1.NEF", 100, 140, 400, 140), v, "camera")[0] is None    # 40 px away
    assert BM.verdict_of(_trail(0, "DSC_1.NEF", 150, 60, 350, 140), v, "camera")[0] is None     # 22° off
    assert BM.verdict_of(_trail(0, "DSC_2.NEF", 100, 100, 400, 100), v, "camera")[0] is None    # other file
    segs = [_trail(0, "DSC_1.NEF", 100, 100, 220, 100), _trail(1, "DSC_1.NEF", 260, 101, 400, 101)]
    assert [BM.verdict_of(t, v, "camera")[0] for t in segs] == [BM.MET, BM.MET]              # split meteor
    wide = _trail(0, "DSC_1.NEF", 100, 128, 400, 128, width=10)                              # 3 × width = 30 px
    assert BM.verdict_of(wide, v, "camera")[0] == BM.MET
    both = v + [_verdict("DSC_1.NEF", 100, 102, 400, 102, BM.NOT)]
    assert BM.verdict_of(_trail(0, "DSC_1.NEF", 100, 100, 400, 100), both, "camera")[0] == "conflict"


def test_other_geometry_does_not_match():
    v = [_verdict("DSC_1.NEF", 100, 100, 400, 100, BM.MET, geom="camera")]
    assert BM.verdict_of(_trail(0, "DSC_1.NEF", 100, 100, 400, 100), v, "reg:DSC_5.NEF")[0] is None


def test_geometry_from_project():
    assert BM.geometry(dict(input=dict(kind="raw"), batch=dict(register=False))) == "camera"
    assert BM.geometry(dict(input=dict(kind="raw"), batch=dict(register=True), ref_image="/x/DSC_5.fit")) == "reg:DSC_5.fit"


def test_score_example_of_the_spec(tmp_path):
    """120 meteor candidates: 30 confirmed, 10 rejected, 80 open -> 30/40 reviewed, 30/120 lower bound."""
    inp = _input(tmp_path, 2)
    trails, verdicts = [], []
    for i in range(120):
        f = "DSC_1000.NEF" if i < 60 else "DSC_1001.NEF"
        y = 50 + (i % 60) * 60
        trails.append(_trail(i, f, 100, y, 500, y))
        if i < 30:
            verdicts.append(_verdict(f, 100, y, 500, y, BM.MET))
        elif i < 40:
            verdicts.append(_verdict(f, 100, y, 500, y, BM.NOT))
    ref = BM.new_ref()
    ref["verdicts"] = verdicts
    _project(inp, trails)
    _p, proj, tr = BM.load_project(str(inp))
    fig = BM.figures(ref, proj, tr, "camera")
    assert (len(fig["confirmed"]), len(fig["rejected"]), len(fig["open"])) == (30, 10, 80)
    assert fig["precision"] == pytest.approx(0.75) and fig["precision_low"] == pytest.approx(0.25)
    text = "\n".join(BM.report_lines(fig))
    assert "30 / 40" in text and "30 / 120" in text and "80 ungeprüft" in text


def test_missed_pick_reports_class_found_and_picks_outside_run(tmp_path):
    inp = _input(tmp_path, 4)
    ref = BM.new_ref()
    ref["picks"] = {"DSC_1000.NEF": {}, "DSC_1001.NEF": {}, "DSC_1002.NEF": {}, "DSC_1003.NEF": {}}
    trails = [_trail(0, "DSC_1000.NEF", 10, 10, 200, 10),
              _trail(1, "DSC_1001.NEF", 10, 10, 200, 10, cls="satellit")]
    frames = [str(inp / f"DSC_{1000 + i}.NEF") for i in range(3)]       # DSC_1003 is not part of the run
    _project(inp, trails, frames=frames)
    _p, proj, tr = BM.load_project(str(inp))
    fig = BM.figures(ref, proj, tr, "camera")
    assert fig["found"] == ["DSC_1000.NEF"] and fig["picks_in_run"] == 3 and fig["picks_total"] == 4
    assert [(k, dict(c)) for k, c in fig["missed"]] == [("DSC_1001.NEF", {"satellit": 1}), ("DSC_1002.NEF", {})]
    assert fig["hit_rate"] == pytest.approx(1 / 3)
    text = "\n".join(BM.report_lines(fig))
    assert "DSC_1001.NEF – gefunden stattdessen: satellit 1" in text and "DSC_1002.NEF – gefunden stattdessen: keine Spur" in text


def test_lost_meteor_counted(tmp_path):
    inp = _input(tmp_path, 1)
    ref = BM.new_ref()
    ref["verdicts"] = [_verdict("DSC_1000.NEF", 10, 10, 300, 10, BM.MET)]
    _project(inp, [_trail(0, "DSC_1000.NEF", 10, 10, 300, 10, cls="flugzeug")])
    _p, proj, tr = BM.load_project(str(inp))
    assert len(BM.figures(ref, proj, tr, "camera")["lost"]) == 1


def test_score_writes_report_sheets_and_second_round_has_none(tmp_path):
    inp = _input(tmp_path, 2)
    _project(inp, [_trail(0, "DSC_1000.NEF", 10, 10, 300, 10), _trail(1, "DSC_1001.NEF", 10, 50, 300, 50)])
    ref = BM.new_ref()
    ref["picks"] = {"DSC_1000.NEF": {}}
    BM.save_ref(BM.ref_path(str(inp)), ref)
    log = []
    BM.score(str(inp), log=log.append)
    out = os.path.join(str(inp), "meteors", BM.BENCH_DIR)
    assert os.path.isfile(os.path.join(out, "report.txt")) and os.path.isfile(os.path.join(out, "history.csv"))
    assert any(f.startswith("sheet_offene_kandidaten") for f in os.listdir(out))
    # the user reviews both candidates in SSSS: M on the first, U on the second
    pfile, proj, tr = BM.load_project(str(inp))
    RT.mark_meteor(tr[0], {})
    RT.unmark(tr[1])
    BM.save_project(pfile, proj, tr)
    log.clear()
    fig = BM.score(str(inp), log=log.append)
    assert (len(fig["confirmed"]), len(fig["rejected"]), len(fig["open"])) == (1, 1, 0)
    assert not any(f.startswith("sheet_") for f in os.listdir(out))
    assert any("Nichts offen" in ln for ln in log)
    with open(os.path.join(out, "history.csv"), encoding="utf-8") as fh:
        assert len(fh.read().strip().splitlines()) == 3                 # header + two runs


# ----------------------------------------------------------------------------- 3. exchange with the review
def test_apply_collect_round_trip_and_user_change(tmp_path):
    inp = _input(tmp_path, 2)
    t_met = _trail(0, "DSC_1000.NEF", 10, 10, 300, 10, cls="satellit", selected=False)
    t_not = _trail(1, "DSC_1000.NEF", 10, 200, 300, 200)
    t_open = _trail(2, "DSC_1001.NEF", 10, 10, 300, 10)
    t_other = _trail(3, "DSC_1001.NEF", 10, 400, 300, 600, cls="artefakt", selected=False)
    pfile = _project(inp, [t_met, t_not, t_open, t_other])
    ref = BM.new_ref()
    ref["verdicts"] = [_verdict("DSC_1000.NEF", 10, 10, 300, 10, BM.MET), _verdict("DSC_1000.NEF", 10, 200, 300, 200, BM.NOT)]
    _p, proj, tr = BM.load_project(str(inp))
    n = BM.apply(ref, tr, "camera")
    assert (n[BM.MET], n[BM.NOT], n["offen"]) == (1, 1, 2)
    bak = BM.save_project(pfile, proj, tr)
    assert os.path.isfile(bak) and bak.endswith("ssss_project.json.bak")
    _p, proj, tr = BM.load_project(str(inp))
    a, b, c, d = tr
    assert (a.cls, a.selected, RT.is_confirmed(a), a.extra["ref_verdict"]) == ("meteor", True, True, BM.MET)
    assert (b.cls, b.selected, RT.is_confirmed(b), b.extra["ref_verdict"]) == ("meteor", False, False, BM.NOT)
    assert (c.selected, "ref_verdict" in c.extra) == (True, False)
    assert (d.cls, d.selected) == ("artefakt", False)                   # other trails untouched
    tabs = RT.review_tabs(M.CLASSES, {})
    assert RT.tab_counts(tr, tabs)["meteor"] == 1                       # only the open candidate is left
    # review: U on the applied meteor, M on the open candidate
    RT.unmark(a)
    RT.mark_meteor(c, {})
    ch = BM.collect(ref, tr, "camera")
    assert [t.id for t in ch["changed"]] == [0] and [t.id for t in ch["new"]] == [2] and not ch["conflicts"]
    assert BM.verdict_of(a, ref["verdicts"], "camera")[0] == BM.NOT
    assert BM.verdict_of(c, ref["verdicts"], "camera")[0] == BM.MET
    assert BM.collect(ref, tr, "camera") == dict(new=[], changed=[], conflicts=[])   # nothing asked twice


def test_collect_does_not_override_unapplied_verdict():
    ref = BM.new_ref()
    ref["verdicts"] = [_verdict("DSC_1.NEF", 10, 10, 300, 10, BM.NOT)]
    t = _trail(0, "DSC_1.NEF", 10, 10, 300, 10)
    RT.mark_meteor(t, {})                                                # old review, never applied
    ch = BM.collect(ref, [t], "camera")
    assert [x.id for x in ch["conflicts"]] == [0] and ref["verdicts"][0]["verdict"] == BM.NOT


# ----------------------------------------------------------------------------- 5. runtime
def test_runtime_per_frame_and_unknown_for_old_state(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    t = dict(convert=10.0, median=4.0, detect=6.0, total=20.0, frames=44, workers=4)
    (work / "state.json").write_text(json.dumps(dict(batches={
        "0": dict(status="done", times=t), "1": dict(status="done", times=t)})), encoding="utf-8")
    rt = BM.run_times(str(work), 80)
    assert rt["total"] == pytest.approx(0.5) and rt["convert"] == pytest.approx(0.25) and rt["workers"] == 4
    (work / "state.json").write_text(json.dumps(dict(batches={"0": dict(status="done", trails=[])})),
                                     encoding="utf-8")
    assert BM.run_times(str(work), 80) is None
    fig = dict(frames=1, trails=0, picks_total=0, picks_in_run=0, found=[], missed=[], hit_rate=None, meteor=0,
               confirmed=[], rejected=[], open=[], conflicts=[], lost=[], precision=None, precision_low=None,
               times=None)
    assert any("Laufzeit pro Bild: unbekannt" in ln for ln in BM.report_lines(fig))


# ----------------------------------------------------------------------------- 6. summary, CLI
def test_summary_roles_and_missing(tmp_path):
    sets = []
    for k, role in enumerate(("tuning", "tuning", "control", "control")):
        inp = tmp_path / f"set{k}"
        inp.mkdir()
        (inp / "DSC_1000.NEF").write_bytes(b"raw")
        if k < 3:
            _project(inp, [_trail(0, "DSC_1000.NEF", 10, 10, 300, 10)])
            ref = BM.new_ref()
            ref["picks"] = {"DSC_1000.NEF": {}}
            ref["verdicts"] = [_verdict("DSC_1000.NEF", 10, 10, 300, 10, BM.MET)]
            BM.save_ref(BM.ref_path(str(inp)), ref)
        sets.append(dict(folder=f"set{k}", label=f"Satz {k}", quality="gut", role=role))
    lst = tmp_path / "sets.json"
    lst.write_text(json.dumps(dict(sets=sets)), encoding="utf-8")
    rows, lines = BM.summary(BM.load_sets(str(lst)))
    assert len(rows) == 3
    text = "\n".join(lines)
    assert "Summe tuning" in text and "Summe control" in text and "fehlt: Satz 3" in text
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps([dict(folder="set0", role="test")]), encoding="utf-8")
    with pytest.raises(BM.BenchmarkError):
        BM.load_sets(str(bad))


def test_cli_init_apply_score(tmp_path, capsys):
    inp = _input(tmp_path, 2)
    picks = tmp_path / "Meteore"
    picks.mkdir()
    (picks / "DSC_1001.NEF").write_bytes(b"x")
    _project(inp, [_trail(0, "DSC_1001.NEF", 10, 10, 300, 10)])
    assert BM.main(["init", str(inp), str(picks)]) == 0
    assert BM.main(["apply", str(inp)]) == 0
    assert BM.main(["score", str(inp), "--no-sheets"]) == 0
    out = capsys.readouterr().out
    assert "1 Picks übernommen" in out and "Trefferquote: 100.0 %" in out
    assert BM.main(["score", str(tmp_path / "nothing")]) == 1


def test_missed_pick_sheet_with_preview(tmp_path):
    import numpy as np
    from PIL import Image
    prev = tmp_path / "prev_f00000.png"
    Image.fromarray(np.full((100, 150), 40, np.uint8)).save(prev)
    t = _trail(0, "DSC_1000.NEF", 50, 50, 500, 300, cls="satellit", selected=False,
               preview=str(prev), preview_scale=5)
    fig = dict(missed=[("DSC_1000.NEF", {"satellit": 1}), ("DSC_1001.NEF", {})], open=[])
    paths = BM.doubt_sheets(fig, [t], str(tmp_path))
    assert [os.path.basename(p) for p in paths] == ["sheet_verpasste_picks_01.png"]
    im = np.asarray(Image.open(paths[0]).convert("RGB"))
    orange = (im[..., 0] > 200) & (im[..., 1] > 100) & (im[..., 2] < 80)
    assert orange.any()                                                 # frame around the trail drawn
    # sheet cell 480 x 320 (3:2 preview), preview scaled by 3.16 and pasted at (3, 2):
    # the trail midpoint (275, 175) lies at (177, 207) and must stay uncovered
    assert not orange[204:211, 174:181].any()
    assert im.shape[0] == int(480 * 100 / 150) + 32                                     # one row, cell height follows the preview


# ----------------------------------------------------------------------------- what-if (ssss-drifting-star-residues)
def _whatif_project(tmp_path):
    inp = _input(tmp_path, n=20)
    f = lambda k: str(inp / f"DSC_{1000 + k}.NEF")              # noqa: E731
    tr = []
    for k, (x, y) in zip((0, 3, 7, 12), ((1000, 1000), (1040, 1000), (1000, 1040), (1040, 1040))):
        tr.append(_trail(len(tr), f(k), x, y, x + 25, y + 2, selected=False))            # drifting residues
        tr[-1].frame, tr[-1].peak = k, 300.0
    for k in range(6):
        tr.append(_trail(len(tr), f(k + 8), 300 + 350 * k, 400, 325 + 350 * k, 402, selected=False))  # rejected
        tr[-1].frame = k + 8
    for k in range(5):
        tr.append(_trail(len(tr), f(k + 1), 300 + 400 * k, 1500, 420 + 400 * k, 1560, confirmed=True))
        tr[-1].frame = k + 1
    _project(inp, tr)
    work = inp / "meteors" / "work"
    work.mkdir()
    (work / "state.json").write_text(json.dumps(dict(shape=[2000, 3000])), encoding="utf-8")
    return inp


def _tree(folder):
    out = {}
    for root, _d, names in os.walk(folder):
        for n in names:
            p = os.path.join(root, n)
            with open(p, "rb") as fh:
                out[p] = (fh.read(), os.path.getmtime(p))
    return out


def test_whatif_moves_rejected_residues_and_writes_nothing(tmp_path):
    inp = _whatif_project(tmp_path)
    before = _tree(inp / "meteors")
    w = BM.whatif(str(inp))
    assert w["moved"] == dict(confirmed=0, rejected=4, open=0)
    assert w["stored"]["meteor"] == 15 and w["off"]["meteor"] == 15 and w["new"]["meteor"] == 11
    assert len(w["stored"]["rejected"]) == 10 and len(w["new"]["rejected"]) == 6
    assert len(w["new"]["confirmed"]) == 5 and w["new"]["lost"] == []
    assert _tree(inp / "meteors") == before                       # project, reference, benchmark: untouched
    assert not os.path.exists(BM.ref_path(str(inp)))
    lines = BM.whatif_lines(w, "night")
    assert any("abgelehnte: 4, ungeprüfte: 0, bestätigte: 0" in ln for ln in lines)


def test_whatif_without_shape_and_cli(tmp_path, capsys):
    inp = _whatif_project(tmp_path)
    assert BM.main(["whatif", str(inp), "--min", "0"]) == 0
    assert "abgelehnte: 0" in capsys.readouterr().out             # rule switched off from the command line
    os.remove(inp / "meteors" / "work" / "state.json")
    with pytest.raises(BM.BenchmarkError):
        BM.whatif(str(inp))
    assert BM.main(["whatif", str(inp)]) == 1


def test_whatif_counts_confirmed_meteor_taken_by_rule(tmp_path):
    inp = _whatif_project(tmp_path)
    pf, proj, tr = BM.load_project(str(inp))
    extra = _trail(len(tr), str(inp / "DSC_1015.NEF"), 1032, 1060, 1057, 1062, confirmed=True)
    extra.frame, extra.peak = 15, 40.0                                              # short, next to the residues, no gap series
    _project(inp, tr + [extra])
    w = BM.whatif(str(inp))
    assert w["moved"]["confirmed"] == 1 and len(w["new"]["lost"]) == 1


# ----------------------------------------------------------------------------- levels (ssss-strictness-levels)
def test_whatif_levels_ordered_and_nothing_written(tmp_path, capsys):
    inp = _whatif_project(tmp_path)
    before = _tree(inp / "meteors")
    w = BM.whatif_levels(str(inp))
    assert list(w["levels"]) == ["vorsichtig", "normal", "streng"]
    met = [w["levels"][k]["fig"]["meteor"] for k in w["levels"]]
    assert met[0] >= met[1] >= met[2]
    assert w["levels"]["normal"]["removed"]["rejected"] == 4        # the four bright residues
    assert _tree(inp / "meteors") == before
    assert BM.main(["whatif", str(inp), "--stufen"]) == 0
    out = capsys.readouterr().out
    assert "vorsichtig" in out and "streng" in out and "aussortiert: bestätigte (verloren)" in out
    assert BM.main(["whatif", str(inp), "--stufe", "streng"]) == 0
    assert "vorsichtig" not in capsys.readouterr().out
