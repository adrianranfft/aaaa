"""
Automatic import of a night: image types via folder names, panels via EXIF and time gaps,
fast solving per group with automatic naming. The result is a suggestion that the
user confirms in the preview; only then are panels and calibration sets created.
"""

from __future__ import annotations

import math
import os
from aaaa_common.i18n import _
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from aaaa_common.exif import read_exif
from aaaa_common.project import RAW_EXT, TIFF_EXT, LightFolder, CalibFrames

IMG_EXT = RAW_EXT + TIFF_EXT

KIND_PATTERNS = [
    ("darkflat", r"dark.?flat|flat.?dark|dflat"),
    ("bias", r"bias|offset"),
    ("dark", r"dark"),
    ("flat", r"flat"),
    ("light", r"light|lights"),
]

# known objects for naming (RA, Dec in degrees; radius in degrees within which the name fits)
OBJECTS = [
    ("Orion-Nebel", 83.82, -5.39, 3), ("Barnard's Loop", 86.0, -1.0, 8), ("Hexenkopf", 76.5, -7.4, 3),
    ("Pferdekopf", 85.25, -2.46, 2), ("Rosette", 98.0, 4.9, 3), ("Plejaden", 56.75, 24.12, 3),
    ("California-Nebel", 60.2, 36.4, 3), ("Herz & Seele", 38.0, 61.5, 4), ("Andromeda", 10.68, 41.27, 3),
    ("Nordamerika-Nebel", 314.7, 44.3, 3), ("Cygnus-Wall / Sadr", 305.6, 40.3, 5),
    ("Rho Ophiuchi", 246.8, -24.5, 5), ("Milchstraßenzentrum", 266.4, -29.0, 8),
    ("Lagunen-Nebel", 270.9, -24.4, 3), ("Eridanus-Schleife", 62.0, -8.0, 12), ("Kassiopeia", 14.0, 60.0, 8),
    ("Große Magellansche Wolke", 80.9, -69.8, 6), ("Carina-Nebel", 161.3, -59.9, 4),
]


@dataclass
class ImageInfo:
    path: str
    kind: str
    model: str = ""
    lens: str = ""
    focal_mm: float = 0.0
    iso: int = 0
    exposure: float = 0.0
    time: datetime | None = None


@dataclass
class Group:
    kind: str                     # light | dark | flat | bias | darkflat
    files: list = field(default_factory=list)
    name: str = ""
    mode: str = "sky"             # sky | foreground (suggestion)
    include: bool = True
    center: tuple | None = None   # (RA, Dec) from the fast solve
    note: str = ""
    panel_label: str = ""
    overlay: bool = False
    reference: str = ""

    @property
    def key(self):
        f = self.files[0]
        return (f.model, f.lens, round(f.focal_mm, 1), f.iso, round(f.exposure, 3))

    def summary(self):
        f = self.files[0]
        times = [x.time for x in self.files if x.time]
        span = f"{min(times):%d.%m. %H:%M}–{max(times):%H:%M}" if times else "–"
        return dict(n=len(self.files), camera=f.model, lens=f.lens, focal=f.focal_mm, iso=f.iso,
                    exposure=f.exposure, span=span, folders=sorted({os.path.dirname(x.path) for x in self.files}))


def classify_folder(path, root):
    rel = os.path.relpath(path, root).lower()
    for kind, pat in KIND_PATTERNS:
        if re.search(pat, rel):
            return kind
    return "light"


def scan(root, log=print):
    """All images below root with EXIF. -> list of ImageInfo"""
    out = []
    for dp, _dn, fn in os.walk(root):
        files = sorted(f for f in fn if f.lower().endswith(IMG_EXT))
        if not files:
            continue
        kind = classify_folder(dp, root)
        for f in files:
            p = os.path.join(dp, f)
            ex = read_exif(p)
            t = None
            if ex.get("date"):
                try:
                    t = datetime.strptime(ex["date"][:19], "%Y:%m:%d %H:%M:%S")
                except ValueError:
                    t = None
            out.append(ImageInfo(p, kind, ex.get("model", ""), ex.get("lens", ""), ex.get("focal_mm", 0.0),
                                 ex.get("iso", 0), ex.get("exposure", 0.0), t))
        log(_('  {a}: {b} Bilder ({c})', a=os.path.relpath(dp, root), b=len(files), c=kind))
    return out


def _partition(path):
    """Keep numbered panels distinct even across optional LIGHTS directories."""
    folder = Path(path).parent
    for parent in (folder, *folder.parents):
        match = re.search(r"(?<![a-z0-9])panel[ _-]*(?:rgb[ _-]*)?(\d+)(?!\d)", parent.name, re.I)
        if match:
            return parent, f"RGB{int(match[1]):02d}"
    return None, ""


def group_images(images, gap_minutes=3.0):
    """
    Lights: new group for another camera/lens/focal length/ISO/exposure or a time gap
    larger than gap_minutes (pan to the next panel). Calibration frames: one group per folder.
    """
    groups = []
    lights = sorted((i for i in images if i.kind == "light"), key=lambda i: (i.time or datetime.min, i.path))
    partitions = {}
    structured = any(_partition(i.path)[0] for i in lights)
    for im in lights:
        folder, label = _partition(im.path)
        parts = Path(im.path).parent.parts
        if any(re.search(r"(?<![a-z])softstart?(?![a-z])", part, re.I) for part in parts):
            groups.append(Group("light", [im], name=f"Softstar {Path(im.path).stem}",
                                include=False, overlay=True))
            continue
        meteor = (structured and im.path.lower().endswith(TIFF_EXT)
                  and any(re.match(r"meteors?\b", part, re.I) for part in parts))
        bucket = (folder, meteor)
        cur = partitions.get(bucket)
        key = (im.model, im.lens, round(im.focal_mm, 1), im.iso, round(im.exposure, 3))
        new = cur is None or key != cur.key
        if not new and im.time and cur.files[-1].time:
            gap = (im.time - cur.files[-1].time).total_seconds() / 60.0
            limit = max(gap_minutes, 3 * (im.exposure or 0) / 60.0 + 0.5)
            new = gap > limit
        if new:
            cur = Group("light", name="Meteors" if meteor else label,
                        panel_label=label, include=not meteor)
            partitions[bucket] = cur
            groups.append(cur)
        cur.files.append(im)
    by_folder = {}
    for im in images:
        if im.kind != "light":
            by_folder.setdefault((im.kind, os.path.dirname(im.path)), []).append(im)
    for (kind, folder), files in sorted(by_folder.items()):
        groups.append(Group(kind, files, name=os.path.basename(folder)))
    for k, g in enumerate([g for g in groups if g.kind == "light"], start=1):
        if not g.name:
            g.name = f"Panel {k}"
    unique_names(groups)
    return groups


def name_for(ra, dec, fov_deg=60.0):
    """Name from known objects near the image centre, otherwise constellation."""
    from math import radians, degrees, acos, sin, cos
    best = None
    for name, ora, odec, rad in OBJECTS:
        c = sin(radians(dec)) * sin(radians(odec)) + cos(radians(dec)) * cos(radians(odec)) * cos(radians(ra - ora))
        d = degrees(acos(max(-1.0, min(1.0, c))))
        if d <= max(rad, 0.25 * fov_deg) and (best is None or d < best[1]):
            best = (name, d)
    if best:
        return best[0]
    try:
        from astropy.coordinates import SkyCoord
        import astropy.units as u
        return SkyCoord(ra * u.deg, dec * u.deg).get_constellation()
    except Exception:  # noqa: BLE001
        return ""


def match_overlays(groups):
    """Use spherical distance, including wraparound at RA zero."""
    def separation(a, b):
        ra, dec = map(math.radians, a)
        rb, db = map(math.radians, b)
        hav = math.sin((dec-db)/2)**2 + math.cos(dec)*math.cos(db)*math.sin((ra-rb)/2)**2
        return math.degrees(2 * math.asin(math.sqrt(min(1.0, hav))))

    def solved(g):
        return g.center is not None and all(map(math.isfinite, g.center)) and g.mode == "sky"

    refs = [g for g in groups if g.panel_label and g.include and solved(g)]
    for g in groups:
        if not g.overlay:
            continue
        g.reference = ""
        if solved(g):
            distances = sorted((separation(g.center, ref.center), ref.name) for ref in refs)
            if distances and distances[0][0] <= 3 and (
                    len(distances) == 1 or distances[1][0] - distances[0][0] >= 0.5):
                g.reference = distances[0][1]
        g.name = f"Softstar {Path(g.files[0].path).stem} -> {g.reference or '?'}"


def unique_names(groups):
    seen = {}
    for g in groups:
        if g.kind != "light":
            continue
        base = g.name
        seen[base] = seen.get(base, 0) + 1
        if seen[base] > 1:
            g.name = f"{base} {seen[base]}"
    # number the first group afterwards if there were duplicates
    for base, n in seen.items():
        if n > 1:
            first = next(g for g in groups if g.kind == "light" and g.name == base)
            first.name = f"{base} 1"


def quick_solve(group, solver, log=print):
    """solver(path) -> (ra, dec) or None. Middle image of the group."""
    mid = group.files[len(group.files) // 2]
    try:
        res = solver(mid.path)
    except Exception as e:  # noqa: BLE001
        log(_('  {a}: Solve fehlgeschlagen ({b})', a=group.name, b=e))
        res = None
    group.center = None
    if not res:
        group.mode = "foreground"
        group.note = "nicht lösbar – Vordergrund?"
        return None
    group.center = res
    group.mode = "sky"
    group.note = ""
    if group.panel_label or group.overlay:
        return res
    n = name_for(*res)
    if n:
        group.name = n
    return res


def make_link_folder(files, target, log=print):
    """Subset of a folder as its own folder (hard links, otherwise symlinks, otherwise copy)."""
    os.makedirs(target, exist_ok=True)
    how = "Hardlink"
    for im in files:
        dst = os.path.join(target, os.path.basename(im.path))
        if os.path.exists(dst):
            continue
        try:
            os.link(im.path, dst)
        except OSError:
            try:
                os.symlink(im.path, dst)
                how = "Symlink"
            except OSError:
                shutil.copy2(im.path, dst)
                how = _("Kopie")
    log(_('  {a} Bilder -> {b} ({c})', a=len(files), b=target, c=how))
    return target


def light_folders(group, project, log=print):
    """Folder for a group: whole original folders if the group covers them completely."""
    by_dir = {}
    for im in group.files:
        by_dir.setdefault(os.path.dirname(im.path), []).append(im)
    out = []
    for d, files in sorted(by_dir.items()):
        n_all = len([f for f in os.listdir(d) if f.lower().endswith(IMG_EXT)])
        if n_all == len(files):
            out.append(d)
        else:
            tgt = os.path.join(project.root, "000_import", re.sub(r"[^\w\-]+", "_", group.name),
                               os.path.basename(d))
            out.append(make_link_folder(files, tgt, log))
    return out


def apply(project, groups, log=print):
    """Create confirmed groups as panels and calibration sets. -> (new panels, new calibration sets)"""
    new_sets = []
    calib = [g for g in groups if g.kind != "light" and g.include]
    if calib:
        sets_by_cam = {}
        for g in calib:
            cam = g.files[0].model or "Kamera"
            day = min((f.time for f in g.files if f.time), default=None)
            key = (cam, day.date() if day else None)
            cs = sets_by_cam.get(key)
            if cs is None:
                cs = project.add_calib_set(f"{cam} {day:%d.%m.%Y}" if day else cam)
                sets_by_cam[key] = cs
                new_sets.append(cs)
            setattr(cs, g.kind, CalibFrames("raw", os.path.dirname(g.files[0].path)))
    new_panels = []
    for g in groups:
        if g.kind != "light" or not g.include:
            continue
        p = project.add_panel(g.name, mode=g.mode)
        p.folders = [LightFolder(d, new_sets[0].id if len(new_sets) == 1 else "") for d in
                     light_folders(g, project, log)]
        new_panels.append(p)
    return new_panels, new_sets
