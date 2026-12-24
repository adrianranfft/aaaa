"""SSSS project file (OpenSpec change ssss-projects, capability ssss-project)."""

import json
import os
import shutil

import pytest

from ssss import meteors as M
from ssss import project as SP


def _trail(i, frame, selected, crop=None):
    t = M.Trail(frame=frame, file=f"IMG_{frame:04d}.CR3", time="2026-12-14T01:00:00", x0=1, y0=2, x1=30, y1=40,
                length=50.0, width=2.0, flux=10.0, peak=3.0, cls="meteor", selected=selected, id=i)
    if crop:
        t.extra["crop"] = crop
    return t


def _project(folder):
    meteors = os.path.join(folder, "meteors")
    crop = os.path.join(meteors, "work", "crops", "c1.npz")
    trails = [_trail(1, 3, True, crop), _trail(2, 7, False), _trail(3, 7, True)]
    return dict(
        input=dict(kind="raw", folder=folder, wcs=""),
        params=M.Params(sigma=4.5).__dict__,
        frames=[os.path.join(folder, f"IMG_{k:04d}.CR3") for k in range(10)],
        master=dict(mode="registriert", ref=os.path.join(folder, "IMG_0005.CR3")),
        trails=SP.trails_to_list(trails),
    )


def test_round_trip_keeps_selection(tmp_path):
    folder = str(tmp_path / "Geminiden")
    data = _project(folder)
    path = SP.save(SP.project_path(folder), data)
    d = SP.load(path)
    trails = [SP.from_fields(M.Trail, t) for t in d["trails"]]
    assert [t.selected for t in trails] == [True, False, True]
    assert SP.from_fields(M.Params, d["params"]).sigma == 4.5
    assert os.path.normcase(d["input"]["folder"]) == os.path.normcase(os.path.normpath(folder))
    assert d["master"]["mode"] == "registriert"
    raw = json.loads(open(path, encoding="utf-8").read())
    assert raw["input"]["folder"] == ".."
    assert raw["frames"][0] == "../IMG_0000.CR3"
    assert raw["trails"][0]["extra"]["crop"] == "work/crops/c1.npz"


def test_moved_folder(tmp_path):
    folder = str(tmp_path / "a" / "Geminiden")
    SP.save(SP.project_path(folder), _project(folder))
    new = str(tmp_path / "archiv" / "Geminiden")
    shutil.move(folder, new)
    d = SP.load(SP.find(new))
    assert os.path.normcase(d["frames"][3]) == os.path.normcase(os.path.join(new, "IMG_0003.CR3"))
    assert os.path.normcase(d["trails"][0]["extra"]["crop"]) == os.path.normcase(
        os.path.join(new, "meteors", "work", "crops", "c1.npz"))


def test_path_outside_input_stays_absolute(tmp_path):
    folder = str(tmp_path / "in")
    data = _project(folder)
    data["input"]["wcs"] = str(tmp_path / "elsewhere" / "solved.fit")
    path = SP.save(SP.project_path(folder), data)
    raw = json.loads(open(path, encoding="utf-8").read())
    assert os.path.isabs(raw["input"]["wcs"])


def test_newer_version_rejected(tmp_path):
    p = tmp_path / SP.PROJECT_FILE
    p.write_text(json.dumps({"version": SP.VERSION + 1, "input": {}}), encoding="utf-8")
    with pytest.raises(SP.ProjectError):
        SP.load(str(p))


def test_not_a_project(tmp_path):
    p = tmp_path / SP.PROJECT_FILE
    p.write_text("{ kaputt", encoding="utf-8")
    with pytest.raises(SP.ProjectError):
        SP.load(str(p))


def test_atomic_save_keeps_old_file(tmp_path, monkeypatch):
    folder = str(tmp_path / "f")
    path = SP.save(SP.project_path(folder), _project(folder))
    before = open(path, encoding="utf-8").read()

    def boom(*_a, **_k):
        raise OSError("disk full")
    monkeypatch.setattr(SP.os, "replace", boom)
    with pytest.raises(OSError):
        SP.save(path, _project(folder))
    assert open(path, encoding="utf-8").read() == before


def test_find_variants(tmp_path):
    folder = str(tmp_path / "f")
    assert SP.find(folder) is None
    path = SP.save(SP.project_path(folder), _project(folder))
    for p in (path, folder, os.path.join(folder, "meteors")):
        assert os.path.normcase(SP.find(p)) == os.path.normcase(os.path.abspath(path))
    assert SP.find(str(tmp_path / "missing")) is None


def test_unknown_fields_ignored():
    t = SP.from_fields(M.Trail, dict(frame=1, file="a", time="", x0=0, y0=0, x1=1, y1=1, length=1, width=1,
                                     flux=1, peak=1, future_field=42))
    assert t.frame == 1


def test_recent_list(tmp_path):
    files = []
    for k in range(12):
        p = tmp_path / f"p{k}.json"
        p.write_text("{}", encoding="utf-8")
        files.append(str(p))
    cfg = {}
    for p in files:
        SP.add_recent(cfg, p)
    assert len(cfg[SP.RECENT_KEY]) == SP.RECENT_MAX
    assert cfg[SP.RECENT_KEY][0] == os.path.abspath(files[-1])
    SP.add_recent(cfg, files[5])
    assert cfg[SP.RECENT_KEY][0] == os.path.abspath(files[5])
    assert len(set(cfg[SP.RECENT_KEY])) == len(cfg[SP.RECENT_KEY])
    os.remove(files[5])
    assert os.path.abspath(files[5]) not in SP.recent(cfg)


def test_strictness_stored_and_old_project_normal(tmp_path):
    """Change ssss-strictness-levels: key `strictness`, missing -> "normal", version unchanged."""
    p = SP.save(str(tmp_path / SP.PROJECT_FILE), dict(created_with="SSSS", name="t", input=dict(kind="raw", folder=str(tmp_path)), trails=[], strictness="streng"))
    d = SP.load(p)
    assert SP.strictness(d) == "streng" and d["version"] == SP.VERSION == 1
    p = SP.save(str(tmp_path / SP.PROJECT_FILE), dict(created_with="SSSS", name="t", input=dict(kind="raw", folder=str(tmp_path)), trails=[]))
    assert SP.strictness(SP.load(p)) == "normal"
    assert SP.strictness(dict(strictness="unbekannt")) == "normal"


def test_master_content_and_stretch_stored(tmp_path):
    """Change ssss-meteor-only-master: master.content and master.stretch; older or invalid -> defaults."""
    folder = str(tmp_path / "Geminiden")
    data = _project(folder)
    data["master"].update(content="both", stretch="asinh")
    ms = SP.master_settings(SP.load(SP.save(SP.project_path(folder), data)))
    assert (ms["content"], ms["stretch"]) == ("both", "asinh")
    old = SP.master_settings(SP.load(SP.save(SP.project_path(folder), _project(folder))))
    assert (old["content"], old["stretch"]) == ("composite", "linear")
    bad = SP.master_settings(dict(master=dict(content="Nur Sternschnuppen (schwarz)", stretch=True)))
    assert (bad["content"], bad["stretch"]) == ("composite", "linear")


def test_master_filter_last_and_step_stored(tmp_path):
    """Change ssss-workflow-steps: master.filter, master.last, step; older projects get defaults."""
    folder = str(tmp_path / "Geminiden")
    data = _project(folder)
    data["master"].update(filter=True, last="Geminiden_meteor_master_registriert_Geminiden.fit")
    data["step"] = 4
    d = SP.load(SP.save(SP.project_path(folder), data))
    assert SP.master_settings(d) == dict(filter=True, last="Geminiden_meteor_master_registriert_Geminiden.fit", name="", format="both", depth=16, foreground="keep", fill_frames=6, horizon_deg=5.0, content="composite", stretch="linear")
    assert SP.step(d) == 4 and d["version"] == SP.VERSION
    old = SP.load(SP.save(SP.project_path(folder), _project(folder)))
    assert SP.master_settings(old) == dict(filter=False, last=None, name="", format="both", depth=16,
                                          foreground="keep", fill_frames=6, horizon_deg=5.0, content="composite",
                                          stretch="linear")
    data["master"].update(format="tif", depth=32)
    ms = SP.master_settings(SP.load(SP.save(SP.project_path(folder), data)))
    assert (ms["format"], ms["depth"]) == ("tif", 32)
    bad = SP.master_settings(dict(master=dict(format="png", depth=8)))
    assert (bad["format"], bad["depth"]) == ("both", 16)
    data["master"]["name"] = "Geminiden 2026"
    assert SP.master_settings(SP.load(SP.save(SP.project_path(folder), data)))["name"] == "Geminiden 2026"
    assert SP.step(old) is None
    assert SP.step(dict(step=7)) is None and SP.step(dict(step=True)) is None


def test_radiant_default_and_saved_tolerance():
    assert M.Params().radiant_tol == 5.0
    assert SP.from_fields(M.Params, {}).radiant_tol == 5.0
    assert SP.from_fields(M.Params, {"radiant_tol": 2.0}).radiant_tol == 2.0
