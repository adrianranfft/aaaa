"""
Project model: panels, folders, calibration sets, settings, steps, version/migration.

<Projekt>/
  project.json, log/
  000_calibration/<satz>/
  P01_<name>/100_convert … 800_stars
  900_panorama/

Steps have stable IDs (convert, calibrate, …). The number in the folder name is only for
display and sorting; the actual folder name of each step is stored in
project.json when it is created. This keeps old projects readable even if the layout changes.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import time
from dataclasses import dataclass, field, asdict

from aaaa_common.profiles import slug

SCHEMA_VERSION = 2          # structure of project.json and folder layout
TOOL_VERSION = "0.2.0"      # PPPP version


@dataclass(frozen=True)
class StepDef:
    id: str
    num: int
    folder: str
    label: str
    intermediate: bool = False


STEP_DEFS = [
    StepDef("convert", 100, "convert", "Konvertieren", True),
    StepDef("calibrate", 200, "calibrate", "Kalibrieren", True),
    StepDef("register", 300, "register", "Registrieren", True),
    StepDef("stack", 400, "stack", "Stacken"),
    StepDef("solve", 500, "solve", "Lösen"),
    StepDef("background", 550, "background", "Hintergrund"),
    StepDef("color", 600, "color", "Farbe (SPCC)"),
    StepDef("export", 700, "export", "Export"),
    StepDef("stars", 800, "stars", "Sterne"),
]
STEP = {d.id: d for d in STEP_DEFS}
STEP_IDS = [d.id for d in STEP_DEFS]
INTERMEDIATE = tuple(d.id for d in STEP_DEFS if d.intermediate)
PROJECT_DIRS = {"calib": "000_calibration", "pano": "900_panorama", "log": "log"}

RAW_EXT = (".nef", ".nrw", ".cr2", ".cr3", ".arw", ".raf", ".orf", ".rw2", ".dng")
TIFF_EXT = (".tif", ".tiff")
FITS_EXT = (".fit", ".fits", ".fts")


def step_title(sid):
    """e.g. "300 Registrieren" – in the active interface language."""
    from aaaa_common.i18n import _
    d = STEP[sid]
    return f"{d.num} {_(d.label)}"


# =============================================================================
# data classes
# =============================================================================

@dataclass
class CalibFrames:
    kind: str = "none"           # none | raw | master
    path: str = ""               # folder (raw) or file (master)


@dataclass
class CalibSet:
    id: str
    name: str
    camera: str = ""
    lens: str = ""
    filter: str = "ohne"
    bias: CalibFrames = field(default_factory=CalibFrames)
    dark: CalibFrames = field(default_factory=CalibFrames)
    darkflat: CalibFrames = field(default_factory=CalibFrames)
    flat: CalibFrames = field(default_factory=CalibFrames)

    @classmethod
    def from_dict(cls, d):
        d = dict(d)
        for k in ("bias", "dark", "darkflat", "flat"):
            d[k] = CalibFrames(**d.get(k, {}))
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class LightFolder:
    path: str
    calib: str = ""              # CalibSet.id or ""


@dataclass
class BgParams:
    """Parameter set for background removal per panel (default: mild)."""
    method: str = "poly"         # poly | rbf | graxpert
    degree: int = 1              # polynomial degree (1 = mild)
    samples: int = 20            # sample points per row
    tolerance: float = 1.0       # MAD units
    smooth: float = 0.5          # RBF only
    dither: bool = False
    gx_smoothing: float = 0.5    # GraXpert 0..1
    correction: str = "subtraction"   # subtraction | division
    use_mask: bool = True        # sample points only in the sky (sky mask)

    @classmethod
    def from_dict(cls, d):
        return cls(**{k: v for k, v in (d or {}).items() if k in cls.__dataclass_fields__})


DEFAULT_BG = "Standard (mild)"


def inspect_master(path):
    """Check primary image shape and celestial mapping without loading pixels."""
    from astropy.io import fits
    from astropy.wcs import NoConvergence, WCS
    import numpy as np

    with fits.open(path, lazy_load_hdus=True) as hdus:
        image = hdus[0]
        shape = image.shape
        if not (len(shape) == 2 or (len(shape) == 3 and shape[0] in (1, 3))) or min(shape) < 1:
            raise ValueError("FITS")
        info = image.fileinfo()
        if os.path.getsize(path) < info["datLoc"] + info["datSpan"]:
            raise ValueError("FITS")
        header = image.header
        if not all(key in header for key in ("CRPIX1", "CRPIX2", "CRVAL1", "CRVAL2")):
            return False
        if not (all(key in header for key in ("CDELT1", "CDELT2")) or
                all(any(f"CD{i}_{j}" in header for j in (1, 2)) for i in (1, 2))):
            return False
        try:
            wcs = WCS(header, naxis=2, fix=False)
            center = np.array([shape[-1], shape[-2]]) / 2
            world = wcs.all_pix2world([center], 0)
            return bool(wcs.is_celestial and np.isfinite(world).all() and
                        np.allclose(wcs.all_world2pix(world, 0), [center], atol=0.01, rtol=0))
        except (ValueError, RuntimeError, TypeError, NoConvergence):
            return False


@dataclass
class Panel:
    id: str                      # P01 …
    name: str
    mode: str = "sky"            # sky | foreground
    folders: list = field(default_factory=list)
    profile: str = ""            # profile ID (camera__lens__filter)
    filter: str = "ohne"
    channel: str = "rgb"         # rgb | r_mono | r_rgb
    solve: bool = True
    control_solve: bool = True
    out_fit: bool = True
    out_tif_linear: bool = True
    out_tif_stretched: bool = True
    tiff_linear: bool = False    # only for TIFF inputs
    # stage 1b
    ref_manual: int = 0          # reference image (1-based), only with ref_mode = manual
    background: bool = True      # mild background removal per panel
    bg_set: str = DEFAULT_BG     # name of the parameter set
    sky_mask: str = "auto"       # auto | manual | none (sky mask for the sample points)
    color_mode: str = "spcc"     # spcc | assign | none   (assign = only the assigned color, narrowband)
    color_from: str = ""         # foreground: panel ID whose color factors are taken over ("" = automatic)
    stars: bool = False          # star separation (StarNet)
    position_of: str = ""        # foreground: sky panel at the same camera position (Hugin start position)
    step_dirs: dict = field(default_factory=dict)   # step ID -> folder name (stored when created)

    master_path: str = ""
    master_wcs: bool = False

    @classmethod
    def from_dict(cls, d):
        d = dict(d)
        d["folders"] = [LightFolder(**f) for f in d.get("folders", [])]
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})

    @property
    def dirname(self):
        return f"{self.id}_{slug(self.name)}"

    def steps(self):
        """Step IDs that apply to this panel (fixed order)."""
        sky = self.mode == "sky"
        out = []
        if not self.master_path:
            out.extend(["convert", "calibrate"])
            if sky:
                out.append("register")
            out.append("stack")
        if sky and (self.solve or self.master_wcs):
            if not self.master_wcs:
                out.append("solve")
            if self.background:
                out.append("background")
        if self.color_mode == "spcc" and (not sky or self.solve or self.master_wcs):
            out.append("color")          # sky: SPCC; foreground: take over the factors
        out.append("export")
        if self.stars and sky:
            out.append("stars")
        return out


@dataclass
class Settings:
    # star detection
    findstar_sigma: float = 1.0
    findstar_roundness: float = 0.5
    findstar_radius: int = 10
    findstar_relax: bool = True
    # registration
    reg_maxstars: int = 2000
    reg_minpairs: int = 10
    reg_transf: str = "homography"
    reg_interp: str = "lanczos4"
    ref_mode: str = "middle"     # middle | best | manual
    drizzle: bool = False
    drizzle_scale: float = 1.0
    drizzle_pixfrac: float = 1.0
    # calibration
    cc_enable: bool = True       # cosmetic correction via the master dark
    cc_sig_cold: float = 3.0
    cc_sig_hot: float = 3.0
    # stacking
    stack_rej: str = "w"
    stack_sig_low: float = 3.0
    stack_sig_high: float = 3.0
    stack_norm: str = "addscale"
    stack_rgb_equal: bool = True
    stack_best_pct: int = 100    # 100 = all
    stack_weight: str = "noise"  # noise | wfwhm | nbstars | none
    autocrop: bool = True
    # solving
    solve_order_stack: int = 2
    control_max_px: float = 0.5
    # color (SPCC)
    spcc_catalog: str = "localgaia"    # localgaia | gaia
    spcc_whiteref: str = "Average Spiral Galaxy"
    # stars
    starnet_stretch: bool = True
    starnet_upscale: bool = False
    # panorama (Hugin control points)
    pano_points: int = 40
    pano_auto_stars: bool = True
    pano_stars: int = 800
    pano_radius: float = 5.0
    pano_min_sep: float = 10.0
    pano_preview: bool = True
    pano_projection: str = "equirect"  # equirect | cylinder | stereographic
    # clean-up: step ID -> delete after the step that follows has succeeded
    auto_delete: dict = field(default_factory=lambda: {"convert": True, "calibrate": True, "register": True})
    # paths
    profile_root: str = ""


class MigrationNeeded(Exception):
    def __init__(self, found, root):
        super().__init__(f"Projekt hat Schema {found}, aktuell {SCHEMA_VERSION}")
        self.found, self.root = found, root


class TooNew(Exception):
    pass


@dataclass
class Project:
    root: str
    name: str = "Projekt"
    panels: list = field(default_factory=list)
    calib_sets: list = field(default_factory=list)
    settings: Settings = field(default_factory=Settings)
    bg_sets: dict = field(default_factory=lambda: {DEFAULT_BG: asdict(BgParams())})
    dirs: dict = field(default_factory=lambda: dict(PROJECT_DIRS))
    created_with: str = TOOL_VERSION
    schema_version: int = SCHEMA_VERSION

    # ------------------------------------------------------------ load/save
    @property
    def path(self):
        return os.path.join(self.root, "project.json")

    def to_dict(self):
        d = asdict(self)
        d.pop("root")
        d["schema_version"] = SCHEMA_VERSION
        d["saved_with"] = TOOL_VERSION
        return d

    def save(self):
        os.makedirs(self.root, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    @classmethod
    def load(cls, root_or_file):
        p = _json_path(root_or_file)
        with open(p, encoding="utf-8") as fh:
            d = json.load(fh)
        root = os.path.dirname(os.path.abspath(p))
        ver = schema_of(d)
        if ver > SCHEMA_VERSION:
            raise TooNew(f"Projekt wurde mit einer neueren Version erstellt (Schema {ver}, "
                         f"diese Version kann {SCHEMA_VERSION}). Bitte PPPP aktualisieren.")
        if ver < SCHEMA_VERSION:
            raise MigrationNeeded(ver, root)
        st = Settings(**{k: v for k, v in d.get("settings", {}).items() if k in Settings.__dataclass_fields__})
        bg = d.get("bg_sets") or {DEFAULT_BG: asdict(BgParams())}
        return cls(root=root, name=d.get("name", "Projekt"),
                   panels=[Panel.from_dict(x) for x in d.get("panels", [])],
                   calib_sets=[CalibSet.from_dict(x) for x in d.get("calib_sets", [])],
                   settings=st, bg_sets=bg, dirs={**PROJECT_DIRS, **d.get("dirs", {})},
                   created_with=d.get("created_with", "?"), schema_version=SCHEMA_VERSION)

    # ------------------------------------------------------------ management
    def next_panel_id(self):
        nums = [int(p.id[1:]) for p in self.panels if p.id[1:].isdigit()]
        return f"P{(max(nums) + 1 if nums else 1):02d}"

    def add_panel(self, name, **kw):
        p = Panel(id=self.next_panel_id(), name=name, **kw)
        self.panels.append(p)
        return p

    def add_master(self, path):
        path = Path(path).resolve()
        solved = inspect_master(path)
        return self.add_panel(path.stem, master_path=str(path), master_wcs=solved,
                              solve=not solved, control_solve=False)

    def panel(self, pid):
        return next((p for p in self.panels if p.id == pid), None)

    def calib(self, cid):
        return next((c for c in self.calib_sets if c.id == cid), None)

    def add_calib_set(self, name, **kw):
        base = slug(name)
        cid, n = base, 2
        while self.calib(cid):
            cid, n = f"{base}-{n}", n + 1
        c = CalibSet(id=cid, name=name, **kw)
        self.calib_sets.append(c)
        return c

    def bg_params(self, panel):
        return BgParams.from_dict(self.bg_sets.get(panel.bg_set) or self.bg_sets.get(DEFAULT_BG))

    # ------------------------------------------------------------ paths
    def panel_dir(self, panel):
        return os.path.join(self.root, panel.dirname)

    def step_dir(self, panel, sid):
        """Folder of a step. The name is fixed and stored on first access."""
        name = panel.step_dirs.get(sid)
        if not name:
            d = STEP[sid]
            name = f"{d.num}_{d.folder}"
            panel.step_dirs[sid] = name
        return os.path.join(self.panel_dir(panel), name)

    def calib_dir(self, calib_set):
        return os.path.join(self.root, self.dirs["calib"], calib_set.id)

    def pano_dir(self):
        return os.path.join(self.root, self.dirs["pano"])

    def log_dir(self):
        return os.path.join(self.root, self.dirs["log"])

    # ------------------------------------------------------------ steps
    def _marker(self, panel, sid, name=".done.json"):
        return os.path.join(self.step_dir(panel, sid), name)

    def marker(self, panel, sid):
        try:
            with open(self._marker(panel, sid), encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    def step_state(self, panel, sid):
        """done | open | deleted | error | na"""
        if sid not in panel.steps():
            return "na"
        m = self._marker(panel, sid)
        if os.path.isfile(m):
            return "deleted" if self.marker(panel, sid).get("deleted") else "done"
        if os.path.isfile(self._marker(panel, sid, ".error.json")):
            return "error"
        return "open"

    def mark_done(self, panel, sid, params=None):
        d = self.step_dir(panel, sid)
        os.makedirs(d, exist_ok=True)
        err = os.path.join(d, ".error.json")
        if os.path.exists(err):
            os.remove(err)
        with open(os.path.join(d, ".done.json"), "w", encoding="utf-8") as fh:
            json.dump(dict(step=sid, num=STEP[sid].num, params=params or {}, deleted=False,
                           version=TOOL_VERSION, finished=time.strftime("%Y-%m-%d %H:%M:%S")), fh, indent=2)

    def mark_error(self, panel, sid, message):
        d = self.step_dir(panel, sid)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, ".error.json"), "w", encoding="utf-8") as fh:
            json.dump(dict(step=sid, error=str(message), version=TOOL_VERSION,
                           time=time.strftime("%Y-%m-%d %H:%M:%S")), fh, indent=2)

    def later_steps(self, panel, sid):
        chain = STEP_IDS
        return chain[chain.index(sid):]

    def _protect_masters(self, directory):
        for source in self.panels:
            if source.master_path and Path(source.master_path).resolve().is_relative_to(Path(directory).resolve()):
                raise ValueError(f"{source.id}: FITS-Master in {directory}")

    @staticmethod
    def _remove_step_dir(directory):
        try:
            shutil.rmtree(directory)
        except PermissionError as exc:
            # Another process can keep the empty folder open on Windows.
            root = Path(directory)
            if (getattr(exc, "winerror", None) != 32 or not exc.filename
                    or Path(exc.filename) != root or root.is_symlink()
                    or any(root.iterdir())):
                raise

    def invalidate_from(self, panel, sid):
        """Discard this and all later steps completely."""
        for s in self.later_steps(panel, sid):
            d = self.step_dir(panel, s)
            self._protect_masters(d)
            if os.path.isdir(d):
                self._remove_step_dir(d)

    def delete_intermediate(self, panel, sid):
        """Delete the data of an intermediate step, keep the marker as 'deleted'."""
        d = self.step_dir(panel, sid)
        if not os.path.isdir(d):
            return 0
        self._protect_masters(d)
        freed = dir_size(d)
        info = self.marker(panel, sid)
        self._remove_step_dir(d)
        os.makedirs(d, exist_ok=True)
        info["deleted"] = True
        with open(os.path.join(d, ".done.json"), "w", encoding="utf-8") as fh:
            json.dump(info, fh, indent=2)
        return freed

    def plan_run(self, panel, start=None, end=None):
        """
        Run plan for a panel: steps from start to end (step IDs, None = beginning/end).
        If the input of the first step is missing (never run or deleted automatically), the
        required prerequisites are included. Everything after the first step is discarded.
        -> dict(steps=[…], recompute=[…], discard=[…])
        """
        chain = panel.steps()
        if not chain:
            return dict(steps=[], recompute=[], discard=[])

        def idx(sid, default):
            if sid is None:
                return default
            if sid in chain:
                return chain.index(sid)
            # step does not apply to this panel -> next/last matching one
            order = STEP_IDS.index(sid)
            later = [i for i, s in enumerate(chain) if STEP_IDS.index(s) >= order]
            earlier = [i for i, s in enumerate(chain) if STEP_IDS.index(s) <= order]
            return (later[0] if later else len(chain)) if default == 0 else (earlier[-1] if earlier else -1)

        s_i = idx(start, 0)
        e_i = idx(end, len(chain) - 1)
        if s_i > e_i or s_i >= len(chain):
            return dict(steps=[], recompute=[], discard=[])
        first = s_i
        while first > 0 and self.step_state(panel, chain[first - 1]) != "done":
            first -= 1
        steps = chain[first:e_i + 1]
        discard = [s for s in chain[s_i:] if self.step_state(panel, s) in ("done", "deleted", "error")]
        return dict(steps=steps, recompute=chain[first:s_i], discard=discard)

    def cleanup_plan(self, panels=None):
        """-> list (panel_id, step_id, path, bytes) of all deletable intermediate steps."""
        out = []
        for p in panels or self.panels:
            for s in INTERMEDIATE:
                if s not in p.steps():
                    continue
                d = self.step_dir(p, s)
                if os.path.isdir(d) and self.step_state(p, s) == "done":
                    out.append((p.id, s, d, dir_size(d)))
        return out

    # ------------------------------------------------------------ color: source for foreground
    def color_source(self, panel):
        """Sky panel whose SPCC factors a foreground panel takes over."""
        if panel.color_from:
            return self.panel(panel.color_from)
        cands = [p for p in self.panels if p.mode == "sky" and p.color_mode == "spcc" and (p.solve or p.master_wcs)
                 and p.filter == panel.filter and _camera(p.profile) == _camera(panel.profile or p.profile)]
        return cands[0] if cands else None

    # ------------------------------------------------------------ check
    def validate(self, profile_store=None):
        """-> list (level, panel_id, text); level is 'fehler' (error) | 'warnung' (warning)."""
        from aaaa_common.i18n import _
        issues = []
        ids = set()
        for p in self.panels:
            if p.id in ids:
                issues.append(("fehler", p.id, _('doppelte Panel-ID')))
            ids.add(p.id)
            if p.master_path:
                try:
                    if p.folders or p.mode != "sky" or inspect_master(p.master_path) != p.master_wcs:
                        raise ValueError
                except (OSError, ValueError, TypeError, IndexError):
                    issues.append(("fehler", p.id, _("FITS-Master fehlt oder ist ungültig. Bitte neu importieren.")))
            elif not p.folders:
                issues.append(("fehler", p.id, _('kein Ordner mit Lights')))
            kinds = set()
            for f in p.folders:
                if not os.path.isdir(f.path):
                    issues.append(("fehler", p.id, _('Ordner fehlt: {value}', value=f.path)))
                    continue
                k = input_kind(f.path)
                kinds.add(k)
                if k == "leer":
                    issues.append(("fehler", p.id, _('keine Bilder in {value}', value=f.path)))
                if f.calib and not self.calib(f.calib):
                    issues.append(("fehler", p.id, _('Kalibriersatz unbekannt: {value}', value=f.calib)))
                if k == "tiff" and f.calib and not p.tiff_linear:
                    issues.append(("warnung", p.id, _('Kalibrierung auf entwickelten TIFFs wird übersprungen')))
            kinds.discard("leer")
            if len(kinds) > 1:
                issues.append(("fehler", p.id, _('NEF und TIFF in einem Panel gemischt')))
            if p.mode == "sky" and not p.profile and not p.master_path:
                issues.append(("fehler", p.id, _('kein Objektivprofil gewählt')))
            if p.channel != "rgb" and "tiff" in kinds and not p.tiff_linear:
                issues.append(("warnung", p.id, _('Rotkanal aus entwickeltem TIFF (Weißabgleich, Gamma)')))
            if profile_store and p.profile:
                prof = profile_store.get(p.profile)
                if prof is None:
                    issues.append(("fehler", p.id, _('Profil nicht gefunden: {value}', value=p.profile)))
            if p.mode == "foreground" and "color" in p.steps() and self.color_source(p) is None:
                issues.append(("warnung", p.id, _('kein passendes Himmel-Panel für die Farbfaktoren – Farbe wird übersprungen')))
            if p.bg_set not in self.bg_sets:
                issues.append(("warnung", p.id, _('Hintergrund-Satz „{value}“ fehlt – Standard wird verwendet', value=p.bg_set)))
            if self.settings.drizzle and "tiff" in kinds:
                issues.append(("warnung", p.id, _('Drizzle braucht RAW-Daten (CFA) – bei TIFF ohne Drizzle')))
            if self.settings.ref_mode == "manual" and p.mode == "sky" and p.ref_manual <= 0:
                issues.append(("warnung", p.id, _('kein manuelles Referenzbild – mittleres Bild wird verwendet')))
        return issues


def _camera(profile_id):
    return (profile_id or "").split("__")[0]


def _json_path(root_or_file):
    return root_or_file if root_or_file.endswith(".json") else os.path.join(root_or_file, "project.json")


def schema_of(d):
    return int(d.get("schema_version") or d.get("format") or 1)


def read_schema(root_or_file):
    with open(_json_path(root_or_file), encoding="utf-8") as fh:
        return schema_of(json.load(fh))


# =============================================================================
# migration
# =============================================================================

_V1_STEPS = {10: ("convert", "konvertieren"), 20: ("calibrate", "kalibrieren"), 30: ("register", "registrieren"),
             40: ("stack", "stack"), 50: ("solve", "solve"), 60: ("export", "export"), 70: ("stars", "sterne")}


def _rewrite_paths(obj, old, new):
    if isinstance(obj, str):
        o, n = os.path.normpath(old), os.path.normpath(new)
        s = os.path.normpath(obj) if obj else obj
        if s and (s == o or s.startswith(o + os.sep)):
            return n + s[len(o):]
        return obj
    if isinstance(obj, list):
        return [_rewrite_paths(x, old, new) for x in obj]
    if isinstance(obj, dict):
        return {k: _rewrite_paths(v, old, new) for k, v in obj.items()}
    return obj


def _migrate_v1_v2(d, root, log):
    """Steps numbered in 10s -> steps numbered in 100s with stable IDs; folders are renamed, nothing is recalculated."""
    moves = []
    for p in d.get("panels", []):
        pdir = os.path.join(root, f"{p['id']}_{slug(p['name'])}")
        p["step_dirs"] = {}
        for num, (sid, name) in _V1_STEPS.items():
            new_name = f"{STEP[sid].num}_{STEP[sid].folder}"
            old, new = os.path.join(pdir, f"{num}_{name}"), os.path.join(pdir, new_name)
            p["step_dirs"][sid] = new_name
            if os.path.isdir(old):
                moves.append((old, new))
    for old_name, key in (("00_kalibrierung", "calib"), ("90_panorama", "pano")):
        old, new = os.path.join(root, old_name), os.path.join(root, PROJECT_DIRS[key])
        if os.path.isdir(old):
            moves.append((old, new))
    for old, new in moves:
        if os.path.exists(new):
            raise RuntimeError(f"Migration: Zielordner existiert bereits: {new}")
        os.rename(old, new)
        log(f"  {os.path.relpath(old, root)} -> {os.path.relpath(new, root)}")
    # markers (step number -> ID, paths in parameters)
    for old, new in moves:
        mk = os.path.join(new, ".done.json")
        if os.path.isfile(mk):
            with open(mk, encoding="utf-8") as fh:
                m = json.load(fh)
            if isinstance(m.get("step"), int) and m["step"] in _V1_STEPS:
                sid = _V1_STEPS[m["step"]][0]
                m["step"], m["num"] = sid, STEP[sid].num
            m["version"] = m.get("version", "0.1")
            with open(mk, "w", encoding="utf-8") as fh:
                json.dump(m, fh, indent=2)
    for p in d.get("panels", []):
        pdir = os.path.join(root, f"{p['id']}_{slug(p['name'])}")
        for sid in p["step_dirs"]:
            mk = os.path.join(pdir, p["step_dirs"][sid], ".done.json")
            if not os.path.isfile(mk):
                continue
            with open(mk, encoding="utf-8") as fh:
                m = json.load(fh)
            for old, new in moves:
                m = _rewrite_paths(m, old, new)
            with open(mk, "w", encoding="utf-8") as fh:
                json.dump(m, fh, indent=2)
    st = d.setdefault("settings", {})
    ad = st.get("auto_delete") or {}
    st["auto_delete"] = {_V1_STEPS[int(k)][0]: bool(v) for k, v in ad.items() if str(k).isdigit()
                         and int(k) in _V1_STEPS} or {"convert": True, "calibrate": True, "register": True}
    d.setdefault("created_with", "0.1")
    d["dirs"] = dict(PROJECT_DIRS)
    d.pop("format", None)
    d["schema_version"] = 2
    return d


MIGRATIONS = {1: _migrate_v1_v2}


def migrate_project(root_or_file, log=print):
    """Bring the project up to the current schema. Backup of project.json first. -> path of the backup"""
    p = _json_path(root_or_file)
    root = os.path.dirname(os.path.abspath(p))
    with open(p, encoding="utf-8") as fh:
        d = json.load(fh)
    ver = schema_of(d)
    if ver >= SCHEMA_VERSION:
        return None
    backup = p + f".v{ver}.bak"
    shutil.copy2(p, backup)
    from aaaa_common.i18n import _
    log(_("Sicherung: {path}", path=backup))
    while ver < SCHEMA_VERSION:
        log(_("Migration Schema {old} -> {new}", old=ver, new=ver + 1))
        d = MIGRATIONS[ver](d, root, log)
        ver = schema_of(d)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=2, ensure_ascii=False)
    return backup


# =============================================================================
# files
# =============================================================================

def input_kind(folder):
    """raw | tiff | fits | gemischt (mixed) | leer (empty)  – the values are German, they are compared in code and tests"""
    kinds = set()
    for f in os.listdir(folder):
        e = os.path.splitext(f)[1].lower()
        if e in RAW_EXT:
            kinds.add("raw")
        elif e in TIFF_EXT:
            kinds.add("tiff")
        elif e in FITS_EXT:
            kinds.add("fits")
    if not kinds:
        return "leer"
    return kinds.pop() if len(kinds) == 1 else "gemischt"


def list_images(folder):
    exts = RAW_EXT + TIFF_EXT + FITS_EXT
    return sorted(os.path.join(folder, f) for f in os.listdir(folder)
                  if os.path.splitext(f)[1].lower() in exts)


def dir_size(path):
    total = 0
    for dp, _dn, fn in os.walk(path):
        for f in fn:
            try:
                total += os.path.getsize(os.path.join(dp, f))
            except OSError:
                pass
    return total


def human_size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}".replace(".", ",") if unit != "B" else f"{n} B"
        n /= 1024.0
