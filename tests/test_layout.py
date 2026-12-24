"""Project layout rules (OpenSpec change rename-tools-pppp-ssss, capability tool-layout)."""
import ast
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

TOOL_FOLDERS = ["pppp", "ssss", "dddd", "tttt", "wwww", "ffff"]
SHARED = "aaaa_common"
# tool name (display case) -> launcher in the project root
LAUNCHERS = {"PPPP": "PPPP_Pano_Panel_Pre_Processor.py", "SSSS": "SSSS_Shooting_Star_Streak_Scanner.py",
             "TTTT": "TTTT_Tweak_The_Tiny_Twinklers.py", "DDDD": "DDDD_Distortion_Dossier_Data_Depot.py",
             "WWWW": "WWWW_Widefield_WCS_Workflow_Wizard.py", "FFFF": "FFFF_Fisheye_Facet_Flattening_Facility.py"}
# the only cross-tool imports that are allowed: PPPP opens the lens profile window; SSSS uses the FFFF core for
# the facets of the meteor master (change ffff-fisheye-facets, D1)
ALLOWED_CROSS = {("pppp", "dddd.app_dddd"), ("ssss", "ffff.geometry"), ("ssss", "ffff.mapping"),
                 ("ssss", "ffff.layout")}
PACKAGES = TOOL_FOLDERS + [SHARED]


def _py_files(folder):
    for dirpath, dirs, files in os.walk(os.path.join(ROOT, folder)):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in files:
            if f.endswith(".py"):
                yield os.path.join(dirpath, f)


def _imports(path):
    """Absolute module names imported by a file (every depth)."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                yield "." * node.level + (node.module or "")
            elif node.module:
                yield node.module


def test_no_relative_or_old_imports():
    bad = []
    for pkg in PACKAGES:
        for f in _py_files(pkg):
            for m in _imports(f):
                if m.startswith(".") or m.split(".")[0] == "wfpppp":
                    bad.append((os.path.relpath(f, ROOT), m))
    assert not bad, bad


def test_tool_folders_import_only_common_or_self():
    bad = []
    for pkg in TOOL_FOLDERS:
        for f in _py_files(pkg):
            for m in _imports(f):
                top = m.split(".")[0]
                if top in PACKAGES and top not in (pkg, SHARED) and (pkg, m) not in ALLOWED_CROSS:
                    bad.append((os.path.relpath(f, ROOT), m))
    assert not bad, bad


def test_common_does_not_import_tool_folders():
    bad = []
    for f in _py_files(SHARED):
        for m in _imports(f):
            if m.split(".")[0] in TOOL_FOLDERS:
                bad.append((os.path.relpath(f, ROOT), m))
    assert not bad, bad


def test_one_launcher_per_tool_in_root_only():
    for name, fn in LAUNCHERS.items():
        assert os.path.isfile(os.path.join(ROOT, fn)), f"missing launcher {fn} for {name}"
    root_scripts = {f for f in os.listdir(ROOT) if f.endswith(".py")}
    assert root_scripts == set(LAUNCHERS.values()), root_scripts
    for pkg in PACKAGES:
        for f in _py_files(pkg):
            assert os.path.basename(f) not in LAUNCHERS.values(), f"launcher inside {pkg}/: {f}"


def test_old_packages_gone():
    for old in ("wfpppp", "common", "lensprofiles"):
        assert not os.path.exists(os.path.join(ROOT, old)), old


def test_launcher_file_name_is_four_letters_plus_four_words():
    for name, fn in LAUNCHERS.items():
        m = re.fullmatch(r"(([A-Z])\2{3})_([A-Za-z]+(?:_[A-Za-z]+){3})\.py", fn)
        assert m, fn
        words = m.group(3).split("_")
        assert all(w[0].upper() == m.group(2) for w in words), f"{fn}: every word must start with {m.group(2)}"
        assert name == m.group(1)


def test_tool_names_are_four_identical_letters_and_unique():
    names = list(LAUNCHERS)
    letters = []
    for n in names:
        assert re.fullmatch(r"([A-Z])\1{3}", n), n
        letters.append(n[0])
    assert len(set(letters)) == len(letters), letters
