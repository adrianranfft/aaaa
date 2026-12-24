import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import synth  # noqa: E402
from aaaa_common.project import Project, CalibFrames  # noqa: E402
from aaaa_common.profiles import ProfileStore, Camera, Lens, Filter, combo_id  # noqa: E402
from aaaa_common.lensmodel import fit_sip  # noqa: E402
from aaaa_common import siril_cmds as C  # noqa: E402
from aaaa_common.siril_adapter import DryRunner, PanelPipeline  # noqa: E402


def _folder(tmp, name, n, ext=".NEF"):
    d = tmp / name
    d.mkdir(parents=True)
    for i in range(n):
        (d / f"DSC_{i:04d}{ext}").write_bytes(b"x")
    return str(d)


def _store(tmp):
    st = ProfileStore(str(tmp / "profiles"))
    eq = st.equipment
    eq.cameras = [Camera("z5mod", "Nikon Z5 (astromod)", 6048, 4032, 5.95, "NIKON Z 5"),
                  Camera("z7ii", "Nikon Z7 II", 8256, 5504, 4.35, "NIKON Z 7_2")]
    eq.lenses = [Lens("viltrox16", "Viltrox 16 mm", 16, "rectilinear", "VILTROX AF 16/1.8 Z"),
                 Lens("tt11", "TTArtisan 11 mm Fisheye", 11, "fisheye", "")]
    eq.filters = [Filter("ohne", "ohne Filter"), Filter("ha", "Hα 12 nm")]
    st.save_equipment()
    m = synth.truth_model()
    st.save_profile("z5mod", "viltrox16", "ohne", m, fit_sip(m, 5),
                    dict(coverage_ok=True, rms_px=0.2), sources=["a.NEF"])
    return st


def test_profile_store_overview_and_candidates(tmp_path):
    st = _store(tmp_path)
    st.add_wanted("z5mod", "viltrox16", "ha")
    st.add_wanted("z5mod", "tt11", "ohne")
    st.add_wanted("z7ii", "viltrox16", "ohne")
    st.remove_wanted("z7ii", "viltrox16", "ohne")
    ov = {g["camera"]: g["entries"] for g in st.overview()}
    z5 = {(e["lens"], e["filter"]): e["status"] for e in ov["z5mod"]}
    assert z5 == {("viltrox16", "ohne"): "ok", ("viltrox16", "ha"): "fehlt", ("tt11", "ohne"): "fehlt"}
    assert ov["z7ii"] == []                       # camera without entries stays as a group
    # existing profile without a requested entry still appears
    assert any(not e["wanted"] for e in ov["z5mod"] if e["filter"] == "ohne" and e["lens"] == "viltrox16")
    c = st.candidates("NIKON Z 5", "VILTROX AF 16/1.8 Z", 6048, 4032)
    assert c and c[0][0]["id"] == combo_id("z5mod", "viltrox16", "ohne") and c[0][1]
    # measuring again archives the old measurement
    m = synth.truth_model()
    st.save_profile("z5mod", "viltrox16", "ohne", m, fit_sip(m, 5), dict(coverage_ok=True))
    assert os.path.isdir(os.path.join(st.root, "_archive"))
    # second store on the same folder (other computer) sees everything
    st2 = ProfileStore(st.root)
    assert len(st2.list_profiles()) == 1 and len(st2.equipment.cameras) == 2


def test_project_roundtrip_validate_and_dryrun(tmp_path):
    st = _store(tmp_path)
    pr = Project(root=str(tmp_path / "pano"), name="Pano Teide")
    cs = pr.add_calib_set("Teneriffa 14.12.", camera="z5mod", lens="viltrox16")
    cs.dark = CalibFrames("raw", _folder(tmp_path, "darks", 5))
    cs.flat = CalibFrames("raw", _folder(tmp_path, "flats", 5))
    cs.bias = CalibFrames("raw", _folder(tmp_path, "bias", 5))
    p1 = pr.add_panel("Himmel Mitte", profile=combo_id("z5mod", "viltrox16", "ohne"))
    from aaaa_common.project import LightFolder
    p1.folders = [LightFolder(_folder(tmp_path, "n1 panel2", 6), cs.id),
                  LightFolder(_folder(tmp_path, "n2 panel2", 4), "")]
    p2 = pr.add_panel("Vordergrund", mode="foreground")
    p2.folders = [LightFolder(_folder(tmp_path, "vg", 3), cs.id)]
    p3 = pr.add_panel("Gemischt", profile="gibtsnicht")
    p3.folders = [LightFolder(_folder(tmp_path, "tifs", 2, ".tif")),
                  LightFolder(_folder(tmp_path, "nefs", 2))]
    pr.save()
    pr2 = Project.load(pr.root)
    assert [p.id for p in pr2.panels] == ["P01", "P02", "P03"]
    assert pr2.calib(cs.id).flat.kind == "raw"
    issues = pr2.validate(st)
    txt = " | ".join(f"{a}:{b}:{c}" for a, b, c in issues)
    print(txt)
    assert "P03" in txt and "gemischt" in txt and "Profil nicht gefunden" in txt
    assert not any(b in ("P01", "P02") and a == "fehler" for a, b, _ in issues)

    # dry run sky panel
    runner = DryRunner(log=lambda *_: None)
    pipe = PanelPipeline(runner, pr2, st)
    p = pr2.panel("P01")
    pipe.run_steps(p, steps=["convert", "calibrate", "register", "stack", "export"])
    cmds = runner.history
    print("\n".join(cmds))
    assert any(c.startswith("convert f1_ -out=") for c in cmds)
    assert any(c.startswith("stack master_bias") is False for c in cmds)
    assert any(c.startswith("calibrate f1_") and "-dark=" in c and "-flat=" in c and "-debayer" in c for c in cmds)
    assert any(c.startswith("calibrate f2_") and "-dark" not in c for c in cmds)
    assert any(c.startswith("merge pp_f1_ pp_f2_ light_") for c in cmds)
    reg = next(c for c in cmds if c.startswith("register"))
    assert "-maxstars=2000" in reg and "-disto=file" in reg and "distortion.wcs" in reg
    assert any(c.startswith("setref light_ 5") for c in cmds)          # 10 frames -> middle 5
    assert any(c.startswith("stack r_light_ rej w 3 3 -norm=addscale") and "-weight=noise" in c for c in cmds)
    assert any(c.startswith("calibrate f1_") and "-cc=dark 3 3" in c for c in cmds)
    # intermediate steps deleted automatically (marker stays)
    assert pr2.step_state(p, "convert") == "deleted" and pr2.step_state(p, "calibrate") == "deleted"
    assert pr2.step_state(p, "register") == "deleted" and pr2.step_state(p, "stack") == "done"
    assert os.path.isdir(os.path.join(pr2.panel_dir(p), "400_stack"))
    assert p.step_dirs["stack"] == "400_stack"
    # restart from register: calibrate was deleted -> prerequisites are included
    plan = pr2.plan_run(p, "register", None)
    assert plan["recompute"] == ["convert", "calibrate"] and plan["steps"][0] == "convert"
    assert "stack" in plan["discard"]
    # export only: input (color) still missing -> solve, background, color are included
    plan = pr2.plan_run(p, "export", "export")
    assert plan["recompute"] == ["solve", "background", "color"] and plan["steps"][-1] == "export"

    # foreground: no registration
    runner2 = DryRunner(log=lambda *_: None)
    PanelPipeline(runner2, pr2, st).run_steps(pr2.panel("P02"), ["convert", "calibrate", "stack"])
    assert not any(c.startswith("register") for c in runner2.history)
    assert any(c.startswith("stack pp_f1_ rej") for c in runner2.history)

    # full sky panel incl. solve, background, SPCC, stars
    p.stars = True
    runner3 = DryRunner(log=lambda *_: None)
    plan = pr2.plan_run(p)
    PanelPipeline(runner3, pr2, st).run_steps(p, plan["steps"])
    h = runner3.history
    assert any(c.startswith("platesolve") for c in h)
    assert any(c.startswith("subsky 1 ") for c in h)
    assert any(c.startswith("spcc") for c in h)
    assert "autostretch" not in h
    assert any(cmd.startswith("savetif ") and "_stretch" in cmd for cmd in h)
    assert any(c.startswith("starnet -stretch") for c in h)
    assert pr2.step_state(p, "stars") == "done"
    # foreground takes the color from the sky panel
    fg = pr2.panel("P02")
    fg.profile = p.profile
    assert pr2.color_source(fg).id == "P01"
    PanelPipeline(DryRunner(log=lambda *_: None), pr2, st).run_steps(fg, ["color", "export"])
    assert pr2.step_state(fg, "color") == "done" and pr2.marker(fg, "color")["params"]["source"] == "P01"


def test_reference_modes_and_drizzle(tmp_path):
    st = _store(tmp_path)
    pr = Project(root=str(tmp_path / "pano"))
    from aaaa_common.project import LightFolder
    p = pr.add_panel("H", profile=combo_id("z5mod", "viltrox16", "ohne"))
    p.folders = [LightFolder(_folder(tmp_path, "l", 9))]
    pr.settings.ref_mode = "best"
    pr.settings.drizzle = True
    r = DryRunner(log=lambda *_: None)
    PanelPipeline(r, pr, st).run_steps(p, ["convert", "calibrate", "register"])
    h = r.history
    assert any(c.startswith("calibrate") and "-debayer" not in c for c in h)
    assert any(c.startswith("register pp_f1_ -2pass") for c in h)
    assert any(c.startswith("seqapplyreg pp_f1_") and "-drizzle -scale=1 -pixfrac=1" in c for c in h)
    pr.settings.ref_mode, pr.settings.drizzle = "manual", False
    p.ref_manual = 3
    r = DryRunner(log=lambda *_: None)
    PanelPipeline(r, pr, st).run_steps(p, ["convert", "calibrate", "register"])
    assert any(c.startswith("setref pp_f1_ 3") for c in r.history)


def test_migration_v1(tmp_path):
    import json
    from aaaa_common.project import migrate_project, MigrationNeeded, read_schema
    root = tmp_path / "alt"
    (root / "P01_himmel" / "40_stack").mkdir(parents=True)
    (root / "P01_himmel" / "10_konvertieren").mkdir(parents=True)
    (root / "00_kalibrierung" / "satz").mkdir(parents=True)
    stack_file = str(root / "P01_himmel" / "40_stack" / "P01_stack.fit")
    open(stack_file, "w").close()
    (root / "P01_himmel" / "40_stack" / ".done.json").write_text(json.dumps(
        dict(step=40, params=dict(file=stack_file), deleted=False)))
    (root / "project.json").write_text(json.dumps(dict(
        format=1, name="Alt", panels=[dict(id="P01", name="Himmel")], calib_sets=[],
        settings=dict(auto_delete={"10": True, "20": False, "30": True}))))
    try:
        Project.load(str(root))
        assert False, "Migration erwartet"
    except MigrationNeeded as e:
        assert e.found == 1
    bak = migrate_project(str(root), log=lambda *_: None)
    assert os.path.isfile(bak) and read_schema(str(root)) == 2
    pr = Project.load(str(root))
    p = pr.panel("P01")
    assert os.path.isdir(os.path.join(pr.panel_dir(p), "400_stack"))
    assert os.path.isdir(os.path.join(str(root), "000_calibration", "satz"))
    assert pr.step_state(p, "stack") == "done"
    f = pr.marker(p, "stack")["params"]["file"]
    assert f.endswith(os.path.join("400_stack", "P01_stack.fit")) and os.path.isfile(f)
    assert pr.settings.auto_delete == {"convert": True, "calibrate": False, "register": True}
    assert pr.created_with == "0.1"


def test_every_schema_has_a_migration_step():
    """Rule: each schema version below the current one has a migration step (format changes must bump the schema)."""
    from aaaa_common.project import MIGRATIONS, SCHEMA_VERSION
    assert sorted(MIGRATIONS) == list(range(1, SCHEMA_VERSION))


def test_imgops():
    import numpy as np
    from aaaa_common import imgops as I
    rng = np.random.default_rng(0)
    img = rng.normal(0.1, 0.002, (3, 200, 300)).astype(np.float32)
    img[:, :, :12] = 0           # empty border on the left (registration)
    img[:, 190:, :] *= 0.5       # dark border at the bottom
    x0, y0, x1, y1 = I.autocrop_box(img)
    assert x0 >= 12 and y1 <= 190 and x1 == 300 and y0 == 0
    after = img.copy()
    for c, (a, b) in enumerate(((1.2, 0.01), (1.0, -0.02), (0.8, 0.0))):
        after[c] = a * img[c] + b
    fac = I.linear_factors(img, after)
    assert abs(fac[0][0] - 1.2) < 1e-3 and abs(fac[1][1] + 0.02) < 1e-4
    out = I.channel_data(img, "gb_rgb")
    assert np.allclose(out[0], 0) and np.allclose(out[1], out[2])
    mask = dict(grid=[[1, 1, 1], [0, 0, 0]], block=100, width=300, height=200, source="manual")
    pts = I.sample_points(mask, samples=10)
    assert pts and all(y >= 99 for _x, y in pts)   # sky = FITS rows 0..99 -> Siril y mirrored
    pv = I.preview_rgb(img, 100, mask)
    assert pv.dtype == np.uint8 and pv.shape[2] == 3


def test_commands():
    assert C.to_text(C.spcc("Nikon Z5", "Optolong CLS-CCD", "Full spectrum")) == \
        'spcc "-oscsensor=Nikon Z5" "-oscfilter=Optolong CLS-CCD" "-osclpf=Full spectrum" -catalog=localgaia'
    assert C.to_text(C.subsky("rbf", samples=30)).startswith("subsky -rbf -samples=30")
    assert C.to_text(C.graxpert_bge(0.3)).startswith("pyscript GraXpert-AI.py -bge -smoothing=0.3")
    assert C.q(r"D:\Astro\Mein Ordner\x.wcs") == '"D:/Astro/Mein Ordner/x.wcs"'
    assert C.to_text(C.register("pp_light", maxstars=5000)).count("-maxstars=2000") == 1
    assert C.to_text(C.stack("r", "out", best_pct=90)).endswith("-filter-wfwhm=90% -32b -out=out")
    assert C.to_text(C.platesolve_blind(order=2)) == \
        "platesolve -force -localasnet -blindpos -blindres -order=2 -nocrop"


def test_restart_releases_siril_directory_before_cleanup(tmp_path, monkeypatch):
    import pytest
    import shutil

    project = Project(root=str(tmp_path / "project with spaces"))
    panel = project.add_panel("Sky")
    runner = DryRunner(log=lambda *_: None)
    pipe = PanelPipeline(runner, project)
    old = project.step_dir(panel, "calibrate")
    os.makedirs(old)
    runner.run(C.cd(old))
    remove = shutil.rmtree

    def checked_remove(path):
        assert os.path.samefile(runner.cwd, project.root)
        remove(path)

    monkeypatch.setattr(shutil, "rmtree", checked_remove)
    pipe._start(panel, "convert")
    assert not os.path.exists(old)

    os.makedirs(old)
    project.mark_done(panel, "calibrate", {})
    project.settings.auto_delete["calibrate"] = True
    runner.run(C.cd(old))
    pipe._auto_delete(panel, "calibrate")
    assert project.step_state(panel, "calibrate") == "deleted"

    def reject_cd(args):
        assert args == C.cd(project.root)
        raise RuntimeError("cd failed")

    monkeypatch.setattr(runner, "run", reject_cd)
    with pytest.raises(RuntimeError, match="cd failed"):
        pipe._start(panel, "convert")
    assert project.step_state(panel, "calibrate") == "deleted"


def test_windows_locked_step_directory(tmp_path):
    import pytest
    if sys.platform != "win32":
        pytest.skip("Windows sharing modes")
    import ctypes
    from ctypes import wintypes

    project = Project(root=str(tmp_path))
    panel = project.add_panel("Sky")
    directory = project.step_dir(panel, "calibrate")
    os.makedirs(directory)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.restype = wintypes.HANDLE
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    # Share read and write, deny deletion. OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS.
    handle = create(directory, 0x80000000, 3, None, 3, 0x02000000, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        with pytest.raises(PermissionError) as error:
            os.rmdir(directory)
        assert error.value.winerror == 32
        project.mark_done(panel, "calibrate")
        project.invalidate_from(panel, "convert")
        assert os.listdir(directory) == []
        assert project.step_state(panel, "calibrate") == "open"
        project.mark_done(panel, "calibrate")
        project.delete_intermediate(panel, "calibrate")
        assert project.step_state(panel, "calibrate") == "deleted"
        with open(os.path.join(directory, "locked.fit"), "wb"):
            with pytest.raises(PermissionError):
                project.invalidate_from(panel, "convert")
    finally:
        kernel.CloseHandle(handle)


def test_stack_output_path_with_spaces():
    for build in (C.stack, C.stack_master):
        assert build("seq", r"F:\2026-12 Geminids\P02_stack")[-1] == '"-out=F:/2026-12 Geminids/P02_stack"'
        assert build("seq", "result")[-1] == "-out=result"
