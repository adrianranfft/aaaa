from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits
from astropy.wcs import WCS

from aaaa_common.project import Project
from aaaa_common.ghs import panorama_ghs
from aaaa_common.siril_adapter import (Cancelled, PanelPipeline, SirilRunner, 
                                       solve_boxes, solve_stack)


class Solver:
    def __init__(self, failures):
        self.failures = failures
        self.calls = 0

    def cmd(self, op, *args):
        if op == "load":
            self.path = args[0].strip('"')
        elif op == "platesolve":
            self.calls += 1
            if self.calls <= self.failures:
                raise RuntimeError("no stars")
        elif op == "save":
            data, h = fits.getdata(self.path, header=True)
            h.update(CTYPE1="RA---TAN-SIP", CTYPE2="DEC--TAN-SIP", CRPIX1=16., CRPIX2=15.,
                     CRVAL1=20., CRVAL2=10., CDELT1=-0.01, CDELT2=0.01, A_ORDER=2, B_ORDER=2,
                     A_2_0=1.e-5, B_0_2=-1.e-5)
            self.wcs = WCS(h, naxis=2)
            fits.writeto(args[0].strip('"') + ".fit", data, h)


@pytest.mark.parametrize("failures", [0, 1, 2, 3, 6])
def test_solve_transfer(tmp_path, failures):
    a = np.arange(3 * 80 * 120, dtype=np.float32).reshape(3, 80, 120)
    src = tmp_path / "source.fit"
    fits.writeto(src, a)
    before = src.read_bytes()
    solver = Solver(failures)
    result = solve_stack(SirilRunner(solver), str(src), str(tmp_path / "result"), ["platesolve"])
    x, y, w, h = result["attempts"][-1]["box"]
    assert solver.calls == failures + 1
    data, header = fits.getdata(result["file"], header=True)
    np.testing.assert_array_equal(data, a)
    assert src.read_bytes() == before
    points = np.array([[0, 0], [w / 2, h / 2], [w - 1, h - 1]])
    np.testing.assert_allclose(WCS(header, naxis=2).all_pix2world(points + [x, y], 0),
                               solver.wcs.all_pix2world(points, 0), atol=1e-10)
    assert set(tmp_path.iterdir()) == {src, Path(result["file"])}


def test_exhaustion_and_cancel(tmp_path):
    src = tmp_path / "source.fit"
    fits.writeto(src, np.ones((100, 150)))
    solver = Solver(8)
    runner = SirilRunner(solver)
    with pytest.raises(RuntimeError, match="7"):
        solve_stack(runner, str(src), str(tmp_path / "out"), ["platesolve"])
    assert solver.calls == len(set(solve_boxes(150, 100))) == 7
    runner.cancel.set()
    with pytest.raises(Cancelled):
        solve_stack(runner, str(src), str(tmp_path / "out"), ["platesolve"])
    assert solver.calls == 7 and list(tmp_path.iterdir()) == [src]


def test_batch_shared_curve(tmp_path):
    project = Project(str(tmp_path / "work"))
    for i, level in enumerate([0.01, 0.03, 0.40]):
        src = tmp_path / f"master{i}.fit"
        fits.writeto(src, np.full((3, 20, 20), level, dtype=np.float32))
        p = project.add_master(src)
        p.out_tif_stretched = True
        if i == 2:
            p.mode = "foreground"
    runner = SirilRunner(Solver(0))
    pipeline = PanelPipeline(runner, project)
    pipeline.run_batch(project.panels, {p.id: {"steps": ["export"]} for p in project.panels})
    curves = [project.marker(p, "export")["params"]["ghs_stages"] for p in project.panels]
    assert curves[0] and curves[0] == curves[1] and curves[2] is None
    assert runner.history.count("autostretch") == 1
    for p in project.panels:
        marker = project.marker(p, "export")["params"]
        np.testing.assert_array_equal(fits.getdata(marker["linear_fit"]), fits.getdata(p.master_path))
    with pytest.raises(ValueError):
        fits.writeto(tmp_path / "empty.fit", np.zeros((3, 8, 8)))
        panorama_ghs([tmp_path / "empty.fit"])


def test_single_ghs_matches_comparison(tmp_path):
    from aaaa_common.ghs import stretch
    from aaaa_common import i18n

    class Capture(Solver):
        def cmd(self, op, *args):
            super().cmd(op, *args)
            if op == "savetif" and "_stretch" in args[0]:
                self.stretched = fits.getdata(self.path).copy()

    data = np.linspace(.001, .04, 3*36*36, dtype="f").reshape(3, 36, 36)
    src = tmp_path / "input.fit"
    fits.writeto(src, data)
    project = Project(root=str(tmp_path / "project"))
    panel = project.add_master(src)
    panel.out_tif_stretched = True
    logs = []
    solver = Capture(0)
    pipe = PanelPipeline(SirilRunner(solver, logs.append), project)
    before = i18n.LANG
    try:
        for language in ("de", "en"):
            i18n.set_language(language)
            pipe.export(panel)
    finally:
        i18n.set_language(before)
    assert [m for m in logs if "GHS" in m] == ["GHS Luminanz: 3 Stufen", "Luminance GHS: 3 stages"]
    expected, _models = stretch(data, np.ones((36, 36), bool), True)
    np.testing.assert_array_equal(solver.stretched, expected)
    np.testing.assert_array_equal(fits.getdata(src), data)


def test_mono_master_keeps_autostretch(tmp_path):
    src = tmp_path / "mono.fit"
    fits.writeto(src, np.ones((24, 24), dtype="f"))
    project = Project(root=str(tmp_path / "out"))
    panel = project.add_master(src)
    panel.out_tif_stretched = True
    runner = SirilRunner(Solver(0))
    PanelPipeline(runner, project).export(panel)
    assert "autostretch" in runner.history
