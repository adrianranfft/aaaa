import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pppp import calib_match  # noqa: E402
from pppp.calib_match import CalibMatcher  # noqa: E402
from aaaa_common.project import Project, CalibFrames  # noqa: E402
from aaaa_common.profiles import ProfileStore, Camera, Lens  # noqa: E402

INFO = {
    "/lights/n1": dict(model="NIKON Z 5", lens="VILTROX AF 16/1.8 Z", date="2026:12:14 22:10:00", iso=1600, exposure=15.0),
    "/lights/z7": dict(model="NIKON Z 7_2", lens="VILTROX AF 16/1.8 Z", date="2026:12:14 22:10:00", iso=1600, exposure=15.0),
    "/cal/flat14": dict(model="NIKON Z 5", date="2026:12:15 07:00:00"),
    "/cal/dark14": dict(model="NIKON Z 5", date="2026:12:15 06:00:00", iso=1600, exposure=15.0),
    "/cal/flat01": dict(model="NIKON Z 5", date="2026:12:01 07:00:00"),
    "/cal/dark01": dict(model="NIKON Z 5", date="2026:12:01 06:00:00", iso=800, exposure=20.0),
}


def test_suggest_and_check(tmp_path, monkeypatch):
    monkeypatch.setattr(calib_match, "frames_info", lambda p: INFO.get(p, {}))
    st = ProfileStore(str(tmp_path / "profiles"))
    st.equipment.cameras = [Camera("z5", "Z5", exif_model="NIKON Z 5"), Camera("z7", "Z7 II", exif_model="NIKON Z 7_2")]
    st.equipment.lenses = [Lens("v16", "Viltrox 16", 16, exif_lens="VILTROX AF 16/1.8 Z")]
    pr = Project(root=str(tmp_path / "p"))
    a = pr.add_calib_set("1.12.", camera="z5", lens="v16")
    a.flat, a.dark = CalibFrames("raw", "/cal/flat01"), CalibFrames("raw", "/cal/dark01")
    b = pr.add_calib_set("14.12.", camera="z5", lens="v16")
    b.flat, b.dark = CalibFrames("raw", "/cal/flat14"), CalibFrames("raw", "/cal/dark14")
    m = CalibMatcher(pr, st)
    cs, why = m.suggest("/lights/n1")
    assert cs is b, why
    assert m.suggest("/lights/z7")[0] is None            # andere Kamera -> kein Vorschlag
    assert m.check("/lights/n1", b) == []
    w = [t for t, _kw in m.check("/lights/n1", a)]
    assert any("ISO" in t for t in w) and any("Belichtung" in t for t in w) and any("Tage" in t for t in w)
