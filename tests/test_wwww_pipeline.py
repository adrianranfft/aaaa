"""WWWW pipeline with DryRunner (change wwww-widefield-stacking, capability widefield-stacking)."""
import os

import numpy as np
import pytest
from astropy.io import fits

from aaaa_common.siril_adapter import DryRunner
from wwww.pipeline import (Settings, WidefieldPipeline, check_folders, detect_variant, free_name,
                           reference_index, result_name)

FOLDERS = ("lights", "darks", "biases", "flats")


def _stack_dir(tmp_path, folders=FOLDERS, n_lights=5):
    d = tmp_path / "stack folder"
    for f in folders:
        (d / f).mkdir(parents=True)
        for i in range(n_lights if f == "lights" else 3):
            (d / f / f"{f}_{i:03d}.nef").write_bytes(b"raw")
    return str(d)


def _settings(**kw):
    base = dict(variant="dbf", focal_mm=16.5, pixel_um=5.94)
    base.update(kw)
    return Settings(**base)


def _run(stack_dir, settings, runner=None):
    runner = runner or DryRunner(log=lambda m: None)
    final = WidefieldPipeline(runner, stack_dir, settings).run()
    return runner.history, final


def _cmd(history, name):
    return [h for h in history if h.split()[0] == name]


def _index(history, prefix):
    return next(i for i, h in enumerate(history) if h.startswith(prefix))


# ---------------------------------------------------------------- folders and variants

def test_detect_variant(tmp_path):
    assert detect_variant(_stack_dir(tmp_path / "a")) == "dbf"
    assert detect_variant(_stack_dir(tmp_path / "b", ("lights", "darks"))) == "no_flat"
    assert detect_variant(_stack_dir(tmp_path / "c", ("lights", "biases", "flats"))) == "no_dark"
    assert detect_variant(_stack_dir(tmp_path / "d", ("lights",))) == "lights"


def test_missing_folder_is_named(tmp_path):
    d = _stack_dir(tmp_path, ("lights", "darks", "biases"))
    with pytest.raises(ValueError, match="flats"):
        check_folders(d, "dbf")


def test_too_few_lights(tmp_path):
    d = _stack_dir(tmp_path, ("lights",), n_lights=1)
    with pytest.raises(ValueError, match="lights"):
        check_folders(d, "lights")


def test_reference_index():
    assert reference_index(21) == 11
    assert reference_index(20) == 10
    assert reference_index(21, "first") == 1
    assert reference_index(21, "number", 30) == 21
    assert reference_index(21, "number", 4) == 4


def test_result_name_and_free_name(tmp_path):
    assert result_name(600.0) == "result_600s.fit"
    assert result_name(0) == "result.fit"
    p = tmp_path / "result_600s.fit"
    p.write_bytes(b"x")
    assert free_name(str(p)).endswith("result_600s_2.fit")


# ---------------------------------------------------------------- command sequence

def test_full_dbf_order_and_options(tmp_path):
    d = _stack_dir(tmp_path)
    hist, final = _run(d, _settings())
    order = [_index(hist, "stack bias_"), _index(hist, "calibrate flat_"), _index(hist, "stack dark_"),
             _index(hist, "calibrate light_"), _index(hist, "setref"), _index(hist, "platesolve"),
             _index(hist, "register"), _index(hist, "stack r_pp_light_")]
    assert order == sorted(order)
    cal = next(h for h in hist if h.startswith("calibrate light_"))
    assert "-dark=../masters/dark_stacked" in cal and "-flat=../masters/pp_flat_stacked" in cal
    assert "-cc=dark" in cal and "-cfa" in cal and "-equalize_cfa" in cal and "-debayer" in cal
    assert "-bias=" not in cal
    assert "-norm=mul" in next(h for h in hist if h.startswith("stack pp_flat_"))
    assert "setref pp_light_ 3" in hist
    solve = _cmd(hist, "platesolve")[0]
    assert "-focal=16.50" in solve and "-pixelsize=5.94" in solve and "-order=3" in solve
    assert "-nocrop" in solve and "-disto=distortion.wcs" in solve and "-blindres" not in solve
    reg = _cmd(hist, "register")[0]
    assert "-disto=file distortion.wcs" in reg and "-drizzle" not in reg and "-2pass" not in reg
    st = next(h for h in hist if h.startswith("stack r_pp_light_"))
    for opt in ("-norm=addscale", "-output_norm", "-rgb_equal", "-32b", "-out=result"):
        assert opt in st
    assert not _cmd(hist, "mirrorx") and "-drizzle" not in st
    assert os.path.basename(final) == "result.fit" and os.path.isfile(final)
    assert hist[-1] == f"load {final.replace(os.sep, '/')}" or hist[-1].startswith("load ")


def test_lights_only(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    hist, _final = _run(d, _settings(variant="lights"))
    assert not any(h.startswith("stack bias_") or h.startswith("stack dark_") for h in hist)
    cal = next(h for h in hist if h.startswith("calibrate light_"))
    assert "-debayer" in cal and "-cfa" not in cal and "-dark=" not in cal and "-flat=" not in cal


def test_without_darks_uses_bias(tmp_path):
    d = _stack_dir(tmp_path, ("lights", "biases", "flats"))
    hist, _final = _run(d, _settings(variant="no_dark"))
    cal = next(h for h in hist if h.startswith("calibrate light_"))
    assert "-bias=../masters/bias_stacked" in cal and "-flat=" in cal and "-cc=dark" not in cal
    assert "-bias=../masters/bias_stacked" in next(h for h in hist if h.startswith("calibrate flat_"))


def test_darks_only(tmp_path):
    d = _stack_dir(tmp_path, ("lights", "darks"))
    hist, _final = _run(d, _settings(variant="no_flat"))
    cal = next(h for h in hist if h.startswith("calibrate light_"))
    assert "-dark=../masters/dark_stacked" in cal and "-cc=dark" in cal and "-cfa" in cal
    assert "-flat=" not in cal and "-equalize_cfa" not in cal
    assert not any(h.startswith("stack bias_") or "flat_" in h for h in hist)


def test_reference_first_frame(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    hist, _final = _run(d, _settings(variant="lights", ref_mode="first"))
    assert "setref pp_light_ 1" in hist


def test_profile_source_registers_with_profile(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    prof = tmp_path / "profile.wcs"
    prof.write_text("SIMPLE")
    hist, _final = _run(d, _settings(variant="lights", disto_source="profile", profile_wcs=str(prof)))
    assert "-disto=" not in _cmd(hist, "platesolve")[0]
    assert "-disto=file" in _cmd(hist, "register")[0] and "profile.wcs" in _cmd(hist, "register")[0]


def test_originals_untouched(tmp_path):
    d = _stack_dir(tmp_path)
    before = {f: sorted(os.listdir(os.path.join(d, f))) for f in FOLDERS}
    _run(d, _settings())
    assert {f: sorted(os.listdir(os.path.join(d, f))) for f in FOLDERS} == before


# ---------------------------------------------------------------- failures

class FailingSolve(DryRunner):
    """Every platesolve fails (also the blind retry)."""
    def run(self, args, what=None):
        if args[0] == "platesolve":
            self.history.append("platesolve (failed) " + " ".join(args[1:]))
            raise RuntimeError("Plate solving failed")
        super().run(args, what)


class FailingScaledSolve(DryRunner):
    """The solve with -focal fails, the blind retry works."""
    def run(self, args, what=None):
        if args[0] == "platesolve" and any(a.startswith("-focal=") for a in args):
            self.history.append("platesolve (failed) " + " ".join(args[1:]))
            raise RuntimeError("Plate solving failed")
        super().run(args, what)


def test_solve_failure_stops_before_registration(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    runner = FailingSolve(log=lambda m: None)
    with pytest.raises(RuntimeError, match="Referenzbild"):
        WidefieldPipeline(runner, d, _settings(variant="lights")).run()
    assert len([h for h in runner.history if h.startswith("platesolve")]) == 2    # scaled + blind retry
    assert not _cmd(runner.history, "register") and not _cmd(runner.history, "stack")


def test_solve_failure_with_profile_still_stacks(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    prof = tmp_path / "profile.wcs"
    prof.write_text("SIMPLE")
    logs = []
    runner = FailingSolve(log=logs.append)
    final = WidefieldPipeline(runner, d, _settings(variant="lights", disto_source="profile",
                                                   profile_wcs=str(prof))).run()
    assert _cmd(runner.history, "register") and os.path.isfile(final)
    assert any("ohne WCS" in m for m in logs)


def test_unknown_scale_solves_blind(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    logs = []
    runner = DryRunner(log=logs.append)
    WidefieldPipeline(runner, d, _settings(variant="lights", focal_mm=0, pixel_um=0)).run()
    solve = _cmd(runner.history, "platesolve")
    assert len(solve) == 1 and "-blindres" in solve[0] and "-focal=" not in solve[0]
    assert any("blind" in m for m in logs) and _cmd(runner.history, "register")


def test_failed_scaled_solve_retries_blind(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    runner = FailingScaledSolve(log=lambda m: None)
    WidefieldPipeline(runner, d, _settings(variant="lights")).run()
    solve = [h for h in runner.history if h.startswith("platesolve")]
    assert "(failed)" in solve[0] and "-focal=16.5" in solve[0]
    assert "-blindres" in solve[1] and "-disto=distortion.wcs" in solve[1]
    assert _cmd(runner.history, "register")


def test_scale_is_logged(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    logs = []
    WidefieldPipeline(DryRunner(log=logs.append), d, _settings(variant="lights"), log=logs.append).run()
    assert any(m.startswith("Maßstab: 16.5 mm (manuell)") for m in logs)


def test_profile_source_needs_profile(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    with pytest.raises(ValueError, match="DDDD"):
        WidefieldPipeline(DryRunner(log=lambda m: None), d, _settings(variant="lights", disto_source="profile")).run()


# ---------------------------------------------------------------- WCS transfer and result name

class FitsRunner(DryRunner):
    """DryRunner that writes real FITS for the solved reference and the stack."""

    def run(self, args, what=None):
        super().run(args, what)
        if args[0] == "save":
            hdr = fits.Header()
            hdr["CTYPE1"], hdr["CTYPE2"] = "RA---TAN-SIP", "DEC--TAN-SIP"
            hdr["CRVAL1"], hdr["CRVAL2"] = 10.0, 20.0
            hdr["CRPIX1"], hdr["CRPIX2"] = 4.0, 3.0
            hdr["CD1_1"], hdr["CD2_2"] = -0.01, 0.01
            hdr["A_ORDER"], hdr["A_2_0"] = 2, 1e-6
            fits.writeto(os.path.join(self.cwd, args[1] + ".fit"), np.zeros((6, 8), np.float32), hdr,
                         overwrite=True)
            open(os.path.join(self.cwd, "distortion.wcs"), "w").close()
        elif args[0] == "stack" and args[1] == "r_pp_light_":
            hdr = fits.Header()
            hdr["LIVETIME"] = 600.0
            fits.writeto(os.path.join(self.cwd, "result.fit"), np.zeros((6, 8), np.float32), hdr, overwrite=True)


def test_wcs_goes_into_result(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    _hist, final = _run(d, _settings(variant="lights"), FitsRunner(log=lambda m: None))
    assert os.path.basename(final) == "result_600s.fit"
    h = fits.getheader(final)
    assert h["CTYPE1"] == "RA---TAN" and "A_ORDER" not in h      # default: no SIP (design D5)
    assert any("WCS copied from reference_solved.fit" in str(c) for c in h["HISTORY"])


def test_wcs_with_sip_when_chosen(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    _hist, final = _run(d, _settings(variant="lights", include_sip=True), FitsRunner(log=lambda m: None))
    assert fits.getheader(final)["CTYPE1"] == "RA---TAN-SIP"


def test_second_run_keeps_first_result(tmp_path):
    d = _stack_dir(tmp_path, ("lights",))
    _h, first = _run(d, _settings(variant="lights"), FitsRunner(log=lambda m: None))
    _h, second = _run(d, _settings(variant="lights"), FitsRunner(log=lambda m: None))
    assert first != second and os.path.isfile(first) and second.endswith("result_600s_2.fit")
