import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pppp import autoimport as A  # noqa: E402
from aaaa_common.project import Project  # noqa: E402


def _imgs(tmp):
    out = []
    t0 = datetime(2026, 12, 13, 22, 0, 0)
    night = tmp / "nacht"
    for sub, n, start, kind in (("lights", 10, 0, "light"), ("lights", 8, 12, "light"),
                                ("darks", 5, 60, "dark"), ("flats", 5, 70, "flat")):
        d = night / sub
        d.mkdir(parents=True, exist_ok=True)
        for i in range(n):
            p = d / f"DSC_{start:03d}_{i:03d}.NEF"
            p.write_bytes(b"x")
            out.append(A.ImageInfo(str(p), A.classify_folder(str(d), str(night)), "NIKON Z 5", "VILTROX 16",
                                   16.0, 1600, 20.0, t0 + timedelta(minutes=start, seconds=25 * i)))
    return night, out


def test_grouping_naming_and_apply(tmp_path):
    night, imgs = _imgs(tmp_path)
    groups = A.group_images(imgs, gap_minutes=3)
    lights = [g for g in groups if g.kind == "light"]
    assert [len(g.files) for g in lights] == [10, 8]
    assert {g.kind for g in groups} == {"light", "dark", "flat"}
    A.quick_solve(lights[0], lambda p: (84.0, -4.0))
    A.quick_solve(lights[1], lambda p: None)
    assert lights[0].name == "Orion-Nebel" and lights[1].mode == "foreground"
    assert A.name_for(86.5, 0.5, 60) in ("Barnard's Loop", "Pferdekopf", "Orion-Nebel")
    pr = Project(root=str(tmp_path / "proj"))
    panels, sets = A.apply(pr, groups, log=lambda *_: None)
    assert len(panels) == 2 and len(sets) == 1
    assert sets[0].dark.kind == "raw" and sets[0].flat.kind == "raw"
    # both groups are in the same folder -> subsets as link folders
    for p in panels:
        assert len(os.listdir(p.folders[0].path)) == len(lights[panels.index(p)].files)
        assert p.folders[0].calib == sets[0].id
