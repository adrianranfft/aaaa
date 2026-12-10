"""Compatibility after the rename WFPPPP -> PPPP (OpenSpec change rename-tools-pppp-ssss)."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from aaaa_common import ui_common  # noqa: E402
from aaaa_common.project import Project  # noqa: E402


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)


def test_config_taken_over_from_wfpppp(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    old = tmp_path / "siril-wfpppp" / "config.json"
    _write(str(old), {"language": "en", "profile_root": "D:/profiles"})
    p = ui_common.config_path()
    assert p == str(tmp_path / "siril-pppp" / "config.json")
    assert ui_common.load_config() == {"language": "en", "profile_root": "D:/profiles"}
    assert old.exists(), "the old configuration folder must stay untouched"


def test_config_prefers_wfpppp_over_panelstack_and_keeps_new(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    _write(str(tmp_path / "siril-panelstack" / "config.json"), {"from": "panelstack"})
    _write(str(tmp_path / "siril-wfpppp" / "config.json"), {"from": "wfpppp"})
    assert ui_common.load_config() == {"from": "wfpppp"}
    # once the new file exists it is never overwritten
    _write(str(tmp_path / "siril-pppp" / "config.json"), {"from": "pppp"})
    assert ui_common.load_config() == {"from": "pppp"}


def test_project_saved_by_0_2_0_opens_unchanged(tmp_path):
    pr = Project(root=str(tmp_path / "pano"), name="Pano alt")
    pr.add_panel("Himmel")
    pr.save()
    f = tmp_path / "pano" / "project.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    d["created_with"] = d["saved_with"] = "0.2.0"          # as written by the WFPPPP 0.2.0 tool
    f.write_text(json.dumps(d), encoding="utf-8")
    pr2 = Project.load(str(tmp_path / "pano"))
    assert pr2.created_with == "0.2.0"
    assert [p.name for p in pr2.panels] == ["Himmel"]
