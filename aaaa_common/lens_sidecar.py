"""
Lens file per image folder (aaaa_lens.json).

Manual lenses store whatever the camera's non-CPU lens setting says, so EXIF focal lengths can be wrong.
The originals are never changed: the correct lens data lives in a small JSON file next to the images.

Top-level keys are user values (focal_mm, projection, lens = id or name of a DDDD equipment lens); the section
"measured" is written by tools after a plate solve (scale_arcsec_px at full resolution in the image centre,
projection, zpn_c3 = radial coefficient of R = ψ + c3·ψ³, source, date).
User values always win over measured ones.
"""

from __future__ import annotations

import json
import os
from datetime import datetime

FILE = "aaaa_lens.json"
PROJECTIONS = ("", "rectilinear", "fisheye")


def path_for(folder):
    return os.path.join(folder, FILE)


def read(folder):
    """Content of the lens file; {} if missing or invalid."""
    if not folder:
        return {}
    try:
        with open(path_for(folder), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(folder, d):
    p = path_for(folder)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, p)


def _num(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def effective(folder):
    """-> dict(focal_mm, projection, scale (measured ″/px or 0), lens, source of the projection,
    c3 (measured radial coefficient or None))."""
    d = read(folder)
    m = d.get("measured") or {}
    proj = d.get("projection") if d.get("projection") in PROJECTIONS[1:] else ""
    src = "user" if proj else ""
    if not proj and m.get("projection") in PROJECTIONS[1:]:
        proj, src = m["projection"], "measured"
    try:
        c3 = float(m["zpn_c3"]) if m.get("zpn_c3") is not None else None
    except (TypeError, ValueError):
        c3 = None
    return dict(focal_mm=_num(d.get("focal_mm")), projection=proj, projection_source=src,
                scale=_num(m.get("scale_arcsec_px")), lens=str(d.get("lens", "") or ""), c3=c3)


def scale_for(folder, pixel_um=0.0):
    """Plate scale (″/px, full resolution) from the lens file: user focal length with pixel size, else the
    measured scale. -> (scale, description) or (0.0, "")."""
    e = effective(folder)
    if e["focal_mm"] > 0 and pixel_um and float(pixel_um) > 0:
        return 206.265 * float(pixel_um) / e["focal_mm"], f"Objektivdatei, {e['focal_mm']:g} mm"
    if e["scale"] > 0:
        return e["scale"], "Objektivdatei, gemessen"
    return 0.0, ""


def set_user(folder, focal_mm=None, projection=None, lens=None):
    """Store user values (None = keep). -> True if the file changed."""
    d = read(folder)
    new = dict(d)
    vals = {}
    if focal_mm is not None:
        vals["focal_mm"] = round(max(0.0, _num(focal_mm)), 3)
    if projection is not None:
        vals["projection"] = projection if projection in PROJECTIONS else ""
    if lens is not None:
        vals["lens"] = str(lens)
    for k, v in vals.items():
        if v or k in new:                    # an empty value is not added to a file that lacks the key
            new[k] = v
    if new == d:
        return False
    new.setdefault("version", 1)
    _write(folder, new)
    return True


def record_measured(folder, scale=None, projection=None, source="", c3=None):
    """Store measured values in the section "measured"; user values stay untouched."""
    d = read(folder)
    m = dict(d.get("measured") or {})
    if scale:
        m["scale_arcsec_px"] = round(float(scale), 3)
    if projection in PROJECTIONS[1:]:
        m["projection"] = projection
    if c3 is not None:
        m["zpn_c3"] = round(float(c3), 4)
    if source:
        m["source"] = source
    m["date"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    d["measured"] = m
    d.setdefault("version", 1)
    _write(folder, d)
