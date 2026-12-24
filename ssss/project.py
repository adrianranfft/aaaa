"""
SSSS project: one run (input, settings, trail list with the user's selection) stored as
`<input folder>/meteors/ssss_project.json`, so a review can be continued later.

No tkinter and no Siril here – the window builds the plain dict, this module stores and loads it.
Paths inside the input folder are stored relative to the project file, so the input folder can be moved.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, fields
from datetime import datetime

PROJECT_FILE = "ssss_project.json"
OUT_DIR = "meteors"
VERSION = 1
RECENT_KEY = "ssss_recent"
RECENT_MAX = 10


class ProjectError(Exception):
    """The project file cannot be used (unreadable, wrong content or newer format)."""


# ----------------------------------------------------------------------------- paths
def _norm(p):
    return os.path.normcase(os.path.normpath(os.path.abspath(p)))


def _inside(path, root):
    try:
        return os.path.commonpath([_norm(path), _norm(root)]) == _norm(root)
    except ValueError:                      # different drives
        return False


def to_rel(path, base, root):
    """Path below `root` -> relative to `base` (forward slashes); anything else stays absolute."""
    if not path:
        return path
    if _inside(path, root):
        return os.path.relpath(os.path.abspath(path), os.path.abspath(base)).replace(os.sep, "/")
    return os.path.abspath(path)


def to_abs(path, base):
    if not path:
        return path
    return path if os.path.isabs(path) else os.path.normpath(os.path.join(base, path))


def _convert(d, fn):
    """Apply fn to every stored path of the project dict (in place)."""
    inp = d.get("input", {})
    for k in ("folder", "wcs"):
        if inp.get(k):
            inp[k] = fn(inp[k])
    d["frames"] = [fn(f) for f in d.get("frames", [])]
    if d.get("ref_image"):
        d["ref_image"] = fn(d["ref_image"])
    m = d.get("master", {})
    if m.get("ref"):
        m["ref"] = fn(m["ref"])
    for t in d.get("trails", []):
        ex = t.get("extra") or {}
        for k in ("crop", "preview"):
            if isinstance(ex.get(k), str) and ex[k]:
                ex[k] = fn(ex[k])
    return d


# ----------------------------------------------------------------------------- save / load
def project_path(input_folder):
    return os.path.join(input_folder, OUT_DIR, PROJECT_FILE)


def find(path):
    """Project file for a project file, an input folder or its `meteors/` folder; None if there is none."""
    if not path:
        return None
    if os.path.isfile(path):
        return os.path.abspath(path) if os.path.basename(path) == PROJECT_FILE else None
    for cand in (os.path.join(path, PROJECT_FILE), project_path(path)):
        if os.path.isfile(cand):
            return os.path.abspath(cand)
    return None


def save(path, data):
    """Write the project atomically. `data` holds absolute paths; the input folder is data['input']['folder']."""
    base = os.path.dirname(os.path.abspath(path))
    root = data.get("input", {}).get("folder") or base
    d = json.loads(json.dumps(data, default=str))          # deep copy, plain JSON types
    d["version"] = VERSION
    d["saved"] = datetime.now().isoformat(timespec="seconds")
    _convert(d, lambda p: to_rel(p, base, root))
    os.makedirs(base, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, path)
    return path


def strictness(d):
    """Strictness level of a project (change ssss-strictness-levels); missing or unknown -> "normal"."""
    from ssss.fp_filters import level_name
    return level_name(d.get("strictness"))


def master_settings(d):
    """Shower filter and last registered master of a project (change ssss-workflow-steps).
    Older projects: filter off, no last master, automatic name.
    Format "both" (FIT + TIF) and TIF depth 16 when missing. Foreground mode (change ssss-sky-fill): "keep",
    6 fill frames and 5° horizon distance when missing or invalid. Content and TIF stretch (change
    ssss-meteor-only-master): "composite" and "linear" when missing or invalid.
    -> dict(filter=bool, last=file name or None, name=user master name or "", format, depth, foreground,
    fill_frames, horizon_deg, content, stretch)"""
    m = d.get("master") or {}
    last = m.get("last") or None
    fmt = m.get("format") if m.get("format") in ("both", "fit", "tif") else "both"
    depth = m.get("depth") if m.get("depth") in (16, 32) else 16
    fg = m.get("foreground") if m.get("foreground") in ("keep", "clip", "fill") else "keep"
    content = m.get("content") if m.get("content") in ("composite", "meteors", "both") else "composite"
    stretch = m.get("stretch") if m.get("stretch") in ("linear", "asinh") else "linear"
    nf = m.get("fill_frames")
    nf = nf if isinstance(nf, int) and not isinstance(nf, bool) and 2 <= nf <= 12 else 6
    hz = m.get("horizon_deg")
    hz = float(hz) if isinstance(hz, (int, float)) and not isinstance(hz, bool) and 0 <= hz <= 45 else 5.0
    return dict(filter=bool(m.get("filter", False)), last=os.path.basename(last) if last else None,
                name=str(m.get("name") or ""), format=fmt, depth=depth, foreground=fg, fill_frames=nf,
                horizon_deg=hz, content=content, stretch=stretch)


def facet_settings(d):
    """Facet options (change ffff-fisheye-facets): split of the master off, 24 mm, no layout, solve off when
    missing or invalid. -> dict(master, focal_mm, layout, solve)"""
    f = d.get("facets") or {}
    mm = f.get("focal_mm")
    mm = float(mm) if isinstance(mm, (int, float)) and not isinstance(mm, bool) and 4 <= mm <= 400 else 24.0
    lay = f.get("layout") if isinstance(f.get("layout"), str) and f.get("layout") else None
    return dict(master=bool(f.get("master", False)), focal_mm=mm, layout=lay, solve=bool(f.get("solve", False)))


def step(d, n_steps=5):
    """Stored step tab (0-based) or None for older projects and out-of-range values."""
    v = d.get("step")
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < n_steps else None


def load(path):
    """Read a project; returns the dict with absolute paths. Raises ProjectError."""
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError) as e:
        raise ProjectError(f"Projekt nicht lesbar: {e}") from e
    if not isinstance(d, dict) or "input" not in d:
        raise ProjectError("Keine SSSS-Projektdatei")
    v = d.get("version", 0)
    if not isinstance(v, int) or v > VERSION:
        raise ProjectError(f"Projekt-Version {v} ist neuer als diese SSSS-Version ({VERSION}).")
    return _convert(d, lambda p: to_abs(p, os.path.dirname(os.path.abspath(path))))


# ----------------------------------------------------------------------------- dataclasses
def from_fields(cls, d):
    """Dataclass from a dict, ignoring unknown keys (projects from other versions)."""
    names = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in (d or {}).items() if k in names})


def trails_to_list(trails):
    return [asdict(t) for t in trails]


# ----------------------------------------------------------------------------- recent projects
def recent(cfg):
    """Recently used project files that still exist, most recent first."""
    return [p for p in cfg.get(RECENT_KEY, []) if isinstance(p, str) and os.path.isfile(p)][:RECENT_MAX]


def add_recent(cfg, path):
    """Put `path` first in the recent list of `cfg` (in place); returns the list."""
    p = os.path.abspath(path)
    lst = [p] + [x for x in recent(cfg) if _norm(x) != _norm(p)]
    cfg[RECENT_KEY] = lst[:RECENT_MAX]
    return cfg[RECENT_KEY]
