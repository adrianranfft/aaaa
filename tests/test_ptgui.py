"""Step 900 legacy handoff and Hugin regression checks."""
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock

import numpy as np
import pytest
import tifffile

from pppp import pano, ptgui, wcs2pto


@pytest.fixture
def project(tmp_path):
    panels = [NS(id=i, mode="foreground" if i == "F" else "sky", position_of="A", profile="")
              for i in ("F", "missing", "A", "B")]
    files = {}
    for panel in panels:
        path = tmp_path / (panel.id + " ä.tif")
        tifffile.imwrite(path, np.zeros((20, 32), dtype=np.uint16))
        files[panel.id] = dict(params=dict(files=[str(path)], src=str(path)))
    settings = NS(pano_projection="equirect", pano_radius=3, pano_points=4, pano_min_sep=1,
                  pano_auto_stars=True)
    return NS(name="Test", panels=panels, settings=settings, files=files,
              step_state=lambda pn, step: "pending" if pn.id == "missing" else "done",
              marker=lambda pn, step: files[pn.id], pano_dir=lambda: str(tmp_path))


def test_hugin_and_legacy(project, monkeypatch, tmp_path):
    monkeypatch.setattr(pano, "wcs_pose", lambda path: dict(w=32, h=20, hfov=50,
                        d=np.array([1., 0., 0.])))
    monkeypatch.setattr(pano, "ypr", lambda *args: (10., 2., -3.))
    hugin = Path(pano.build_pto(project, control_points=False))
    original = hugin.read_bytes()
    assert original.count(b"i w32 h20 f0") == 3
    assert b"p f2 w51 h34 v80.000" in original
    assert original.count(b"r-3.000000 p2.000000 y10.000000") == 3

    def matches(images, *_args):
        assert [im["idx"] for im in images if im["fits"]] == [1, 2]
        return [(1, 2, 3.25, 4, 5, 6), (0, 2, 1, 1, 1, 1), (1, 2, 32, 1, 1, 1),
                (1, 2, float("nan"), 1, 1, 1), (2, 2, 1, 1, 1, 1)]

    monkeypatch.setattr(ptgui, "_matches", matches)
    text = Path(ptgui.build_pts(project)).read_text(encoding="utf-8")
    assert text.startswith("# ptGui project file\n#-fileversion 11\np w51 h34 f2")
    assert text.count("#-imgfile") == 3 and text.count("y10.00000000") == 3
    assert text.count("\nc ") == 1 and "c n1 N2 x3.250000" in text
    assert "v y0 p0 r0" in text and "v y1 p1 r1" not in text
    assert hugin.read_bytes() == original


def test_flips_preserve_subpixels(monkeypatch):
    w = wcs2pto
    monkeypatch.setattr(w, "load_fits", lambda fp: (np.zeros((20, 32)), NS(sip=None), fp))
    monkeypatch.setattr(w, "detect_stars", lambda *_: dict(x=np.ones(1), y=np.ones(1), usable=np.ones(1, bool)))
    monkeypatch.setattr(w, "decide_flip", lambda img, *_: img["idx"] == 1)
    monkeypatch.setattr(w, "sky_mask_for", lambda *_: None)
    monkeypatch.setattr(w, "pix2world", lambda _, x, y: (x, y))
    monkeypatch.setattr(w, "field", lambda *_: (np.array([1., 0., 0.]), 10))
    match = {k: np.full(4, 2.25) for k in ("xa", "ya", "xb", "yb", "d")}
    stats = dict(kand=4, mehrdeutig=0, rueck=0, ausreisser=0, korr="ok")
    monkeypatch.setattr(w, "match_pair", lambda *_: (match, stats))
    monkeypatch.setattr(w, "select_grid", lambda *_: [0])
    images = [dict(idx=i, fits=str(i) if i else None, name=str(i), path=str(i), w=32, h=20) for i in range(3)]
    result, _ = w.match_images(images, ".", dict(w.DEFAULTS, preview=False), Mock(), None, {})
    assert result == [(1, 2, 2.25, 16.75, 2.25, 2.25)]


def test_publication(project, tmp_path, monkeypatch):
    project.panels = project.panels[:1]
    files = project.files["F"]["params"]["files"]
    files.append(str(tmp_path / "bad_stretch.tif"))
    monkeypatch.setattr(ptgui.os.path, "relpath", Mock(side_effect=ValueError))
    target = Path(ptgui.build_pts(project))
    assert files[0] in target.read_text(encoding="utf-8")
    target.write_bytes(b"edited")
    with pytest.raises(FileExistsError):
        ptgui.build_pts(project)
    with pytest.raises(InterruptedError):
        ptgui.build_pts(project, overwrite=True, cancel=Mock())
    monkeypatch.setattr(ptgui.os, "replace", Mock(side_effect=OSError))
    with pytest.raises(OSError):
        ptgui.build_pts(project, overwrite=True)
    project.settings.pano_projection = "stereographic"
    with pytest.raises(ValueError):
        ptgui.build_pts(project, overwrite=True)
    assert target.read_bytes() == b"edited"
    assert not list(tmp_path.glob("tmp*"))
