"""
Equipment and lens profiles – stored as portable folders.

<profilordner>/
  equipment.json                  Kameras, Objektive, Filter, "nicht benötigt"
  <kamera>__<objektiv>__<filter>/
    profile.json                  metadata, model, quality
    distortion.wcs                SIP for Siril (register -disto=file …)
  _archive/…                       older measurements of the same combination
"""

from __future__ import annotations

import json
import os
import re
import shutil
import time
from dataclasses import dataclass, field, asdict

from aaaa_common.lensmodel import LensModel, write_wcs

PROFILE_FILE = "profil.json"
WCS_FILE = "distortion.wcs"


def slug(text):
    s = re.sub(r"[^A-Za-z0-9]+", "-", text.strip().lower()).strip("-")
    return s or "x"


@dataclass
class Camera:
    id: str
    name: str
    width: int = 0               # image size after debayering (px)
    height: int = 0
    pixel_um: float = 0.0
    exif_model: str = ""         # e.g. "NIKON Z 5"
    note: str = ""               # e.g. "astro-modified"
    spcc_sensor: str = ""        # SPCC: sensor name as in Siril (spcc_list oscsensor)
    spcc_lpf: str = ""           # SPCC: DSLR blocking filter, e.g. "Full spectrum" for astro modification


@dataclass
class Lens:
    id: str
    name: str
    focal_mm: float = 0.0
    kind: str = "rectilinear"    # rectilinear | fisheye
    exif_lens: str = ""          # e.g. "VILTROX AF 16/1.8 Z"


@dataclass
class Filter:
    id: str
    name: str
    spcc_filter: str = ""        # SPCC: filter name as in Siril (spcc_list oscfilter), empty = none
    narrowband: bool = False     # narrowband (Hα, OIII …): no SPCC, only the assigned color
    color: str = ""              # assigned color for narrowband: red | teal | green | blue


@dataclass
class Equipment:
    cameras: list = field(default_factory=list)
    lenses: list = field(default_factory=list)
    filters: list = field(default_factory=lambda: [Filter("ohne", "ohne Filter")])
    wanted: list = field(default_factory=list)     # wanted combinations "camera|lens|filter"

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        def mk(k, c):
            return k(**{a: v for a, v in c.items() if a in k.__dataclass_fields__})
        return cls(cameras=[mk(Camera, c) for c in d.get("cameras", [])],
                   lenses=[mk(Lens, c) for c in d.get("lenses", [])],
                   filters=[mk(Filter, c) for c in d.get("filters", [])] or [Filter("ohne", "ohne Filter")],
                   wanted=list(d.get("wanted", [])))

    def camera(self, cid):
        return next((c for c in self.cameras if c.id == cid), None)

    def lens(self, lid):
        return next((x for x in self.lenses if x.id == lid), None)

    def filter(self, fid):
        return next((x for x in self.filters if x.id == fid), None)


def combo_id(camera_id, lens_id, filter_id):
    return f"{camera_id}__{lens_id}__{filter_id}"


class ProfileStore:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)
        self.equipment = self._load_equipment()

    # ---------------------------------------------------------------- equipment
    def _eq_path(self):
        return os.path.join(self.root, "equipment.json")

    def _load_equipment(self):
        try:
            with open(self._eq_path(), encoding="utf-8") as fh:
                return Equipment.from_dict(json.load(fh))
        except (OSError, ValueError):
            return Equipment()

    def save_equipment(self):
        _atomic_json(self._eq_path(), self.equipment.to_dict())

    def add_wanted(self, camera_id, lens_id, filter_id):
        key = f"{camera_id}|{lens_id}|{filter_id}"
        if key not in self.equipment.wanted:
            self.equipment.wanted.append(key)
            self.save_equipment()

    def remove_wanted(self, camera_id, lens_id, filter_id):
        key = f"{camera_id}|{lens_id}|{filter_id}"
        if key in self.equipment.wanted:
            self.equipment.wanted.remove(key)
            self.save_equipment()

    # ---------------------------------------------------------------- profiles
    def profile_dir(self, cid):
        return os.path.join(self.root, cid)

    def list_profiles(self):
        out = []
        for d in sorted(os.listdir(self.root)):
            p = os.path.join(self.root, d, PROFILE_FILE)
            if d.startswith("_") or not os.path.isfile(p):
                continue
            try:
                with open(p, encoding="utf-8") as fh:
                    meta = json.load(fh)
            except (OSError, ValueError):
                continue
            meta["_dir"] = os.path.join(self.root, d)
            meta["_wcs"] = os.path.join(self.root, d, WCS_FILE)
            out.append(meta)
        return out

    def get(self, cid):
        return next((p for p in self.list_profiles() if p.get("id") == cid), None)

    def save_profile(self, camera_id, lens_id, filter_id, model: LensModel, sip: dict,
                     quality: dict, sources=(), note=""):
        cid = combo_id(camera_id, lens_id, filter_id)
        d = self.profile_dir(cid)
        if os.path.isdir(d):  # archive the old measurement
            arch = os.path.join(self.root, "_archive", f"{cid}_{time.strftime('%Y%m%d-%H%M%S')}")
            os.makedirs(os.path.dirname(arch), exist_ok=True)
            shutil.move(d, arch)
        os.makedirs(d)
        if sip:                              # fisheye profiles have no SIP (Siril -disto cannot describe them)
            write_wcs(os.path.join(d, WCS_FILE), model, sip)
        meta = dict(id=cid, camera=camera_id, lens=lens_id, filter=filter_id,
                    width=model.width, height=model.height,
                    created=time.strftime("%Y-%m-%d %H:%M"), model=model.to_dict(),
                    quality=quality, sources=[os.path.basename(s) for s in sources], note=note,
                    format=1)
        _atomic_json(os.path.join(d, PROFILE_FILE), meta)
        return cid

    def import_wcs(self, camera_id, lens_id, filter_id, wcs_path, note="importiert"):
        """Import an existing .wcs (e.g. from Siril platesolve -disto) as a profile."""
        from astropy.io import fits
        hdr = fits.getheader(wcs_path)
        w = int(hdr.get("IMAGEW") or hdr.get("NAXIS1") or 0)
        h = int(hdr.get("IMAGEH") or hdr.get("NAXIS2") or 0)
        cid = combo_id(camera_id, lens_id, filter_id)
        d = self.profile_dir(cid)
        if os.path.isdir(d):
            arch = os.path.join(self.root, "_archive", f"{cid}_{time.strftime('%Y%m%d-%H%M%S')}")
            os.makedirs(os.path.dirname(arch), exist_ok=True)
            shutil.move(d, arch)
        os.makedirs(d)
        shutil.copy2(wcs_path, os.path.join(d, WCS_FILE))
        meta = dict(id=cid, camera=camera_id, lens=lens_id, filter=filter_id, width=w, height=h,
                    created=time.strftime("%Y-%m-%d %H:%M"), model=None,
                    quality=dict(imported=True, sip_order=int(hdr.get("A_ORDER", 0))),
                    sources=[os.path.basename(wcs_path)], note=note, format=1)
        _atomic_json(os.path.join(d, PROFILE_FILE), meta)
        return cid

    # ---------------------------------------------------------------- selection
    def candidates(self, exif_model=None, exif_lens=None, width=None, height=None):
        """
        Profiles that match the EXIF camera/lens and image size.
        -> list (profile, size_matches: bool)
        """
        eq = self.equipment
        cams = {c.id for c in eq.cameras if exif_model and _norm(c.exif_model) == _norm(exif_model)}
        lenses = {x.id for x in eq.lenses if exif_lens and _norm(x.exif_lens) == _norm(exif_lens)}
        out = []
        for p in self.list_profiles():
            if cams and p["camera"] not in cams:
                continue
            if lenses and p["lens"] not in lenses:
                continue
            size_ok = not width or (p.get("width"), p.get("height")) == (width, height)
            out.append((p, size_ok))
        out.sort(key=lambda t: (not t[1], t[0].get("filter") != "ohne", t[0]["id"]))
        return out

    def find(self, exif_model=None, exif_lens=None, lens_ref=None, width=None, height=None):
        """
        The profile for one image: camera from the EXIF model, lens from lens_ref (DDDD lens id or name, e.g.
        from the lens file) or else from the EXIF lens name; the profile must have a model and the image size.
        Camera and lens must both be identified. -> profile dict or None
        """
        eq = self.equipment
        cams = {c.id for c in eq.cameras if exif_model and _norm(c.exif_model) == _norm(exif_model)}
        if lens_ref:
            lenses = {x.id for x in eq.lenses if x.id == lens_ref or _norm(x.name) == _norm(lens_ref)}
        else:
            lenses = {x.id for x in eq.lenses if exif_lens and x.exif_lens and _norm(x.exif_lens) == _norm(exif_lens)}
        if not cams or not lenses:
            return None
        found = [p for p in self.list_profiles()
                 if p.get("camera") in cams and p.get("lens") in lenses and p.get("model")
                 and (not width or (p.get("width"), p.get("height")) == (width, height))]
        if not found:
            return None
        return max(found, key=lambda p: (p.get("filter") == "ohne", p.get("created", "")))   # no filter, newest

    # ---------------------------------------------------------------- overview
    def status(self, camera_id, lens_id, filter_id, profile=None):
        """ok | uncertain | size | missing (fisheye lenses like all others)"""
        eq = self.equipment
        cam = eq.camera(camera_id)
        p = profile if profile is not None else self.get(combo_id(camera_id, lens_id, filter_id))
        if p is None:
            return "fehlt"
        if cam is not None and cam.width and (p.get("width"), p.get("height")) != (cam.width, cam.height):
            return "groesse"
        if not (p.get("quality") or {}).get("coverage_ok", True):
            return "unsicher"
        return "ok"

    def overview(self):
        """
        List grouped by camera: wanted combinations + existing profiles.
        -> [dict(camera, entries=[dict(lens, filter, status, profile, wanted)])]
        Cameras without entries appear with an empty list; profiles of an unknown
        camera under their ID.
        """
        eq = self.equipment
        profs = {(p["camera"], p["lens"], p["filter"]): p for p in self.list_profiles()}
        keys = {tuple(k.split("|")) for k in eq.wanted if k.count("|") == 2} | set(profs)
        cams = [c.id for c in eq.cameras] + sorted({k[0] for k in keys} - {c.id for c in eq.cameras})
        lens_order = {x.id: i for i, x in enumerate(eq.lenses)}
        flt_order = {x.id: i for i, x in enumerate(eq.filters)}
        out = []
        for cid in cams:
            entries = []
            for k in sorted((k for k in keys if k[0] == cid),
                            key=lambda k: (lens_order.get(k[1], 999), k[1], flt_order.get(k[2], 999), k[2])):
                p = profs.get(k)
                entries.append(dict(lens=k[1], filter=k[2], profile=p,
                                    status=self.status(*k, profile=p) if p else self.status(*k),
                                    wanted="|".join(k) in eq.wanted))
            out.append(dict(camera=cid, entries=entries))
        return out


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").strip().upper())


def _atomic_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def default_profile_root(script_dir):
    """Default: folder 'profiles' next to the script (changeable in the settings)."""
    return os.path.join(script_dir, "profiles")


def default_store_root():
    """Profile store for every tool: the configured profile_root, else 'profiles' in the project root."""
    try:
        from aaaa_common.ui_common import load_config
        root = load_config().get("profile_root")
    except Exception:  # noqa: BLE001 – no config, no tkinter …
        root = None
    return root or default_profile_root(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
