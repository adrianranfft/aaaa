"""FITS panel inputs with and without celestial coordinates."""
import numpy as np
import pytest
from astropy.io import fits

from aaaa_common.project import Panel, Project
from aaaa_common.siril_adapter import DryRunner, PanelPipeline


def test_mixed_masters(tmp_path):
    project = Project(str(tmp_path))
    lights = project.add_panel("Lights")
    source = tmp_path / "solved.fit"
    header = fits.Header(dict(CTYPE1="RA---TAN", CTYPE2="DEC--TAN", CRVAL1=20., CRVAL2=10.,
                              CRPIX1=16., CRPIX2=16., CDELT1=-0.01, CDELT2=0.01))
    fits.writeto(source, np.ones((3, 32, 32)), header)
    original = source.read_bytes()
    solved = project.add_master(source)
    raw = tmp_path / "unsolved.fits"
    header["CDELT2"] = 0.0  # Singular transformation despite celestial keywords.
    fits.writeto(raw, np.ones((32, 32)), header)
    unsolved = project.add_master(raw)
    project.save()
    project = Project.load(str(tmp_path))
    lights, solved, unsolved = project.panels
    assert lights.steps() == Panel.from_dict({"id": "P01", "name": "Lights"}).steps()
    assert "stack" in lights.steps()
    assert solved.steps() == ["background", "color", "export"]
    assert unsolved.steps() == ["solve", "background", "color", "export"]
    assert not project.plan_run(solved, None, "solve")["steps"]
    assert not [issue for issue in project.validate() if issue[1] != lights.id]
    runner = DryRunner()
    pipe = PanelPipeline(runner, project, None)
    assert pipe.latest_image(solved, "background") == str(source.resolve())
    solved.background = False
    solved.color_mode = "none"
    pipe.run_steps(solved)
    result = project.marker(solved, "export")["params"]["linear_fit"]
    assert fits.getheader(result)["CTYPE1"] == "RA---TAN"
    assert source.read_bytes() == original
    pipe.run_steps(unsolved, ["solve"])
    assert project.step_state(unsolved, "solve") == "done"
    assert any("unsolved.fits" in cmd for cmd in runner.history)
    raw.unlink()
    assert any(issue[:2] == ("fehler", unsolved.id) for issue in project.validate())


def test_invalid_and_protected_master(tmp_path):
    project = Project(str(tmp_path))
    lights = project.add_panel("Lights")
    source = tmp_path / lights.dirname / "400_stack" / "stack.fit"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"invalid")
    with pytest.raises(OSError):
        project.add_master(source)
    assert len(project.panels) == 1
    fits.writeto(source, np.ones((32, 32)), overwrite=True)
    project.add_master(source)
    with pytest.raises(ValueError):
        project.invalidate_from(lights, "stack")
    assert source.exists()
