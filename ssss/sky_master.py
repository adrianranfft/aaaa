"""
Registered meteor master: every selected trail crop is moved to its sky position in one reference frame.

Each frame with a selected trail is plate-solved through Siril (cached per frame). A frame that cannot be
solved gets the WCS of the nearest solved frame with its right ascension shifted by the sidereal rotation in
between: on a fixed tripod the mapping pixel -> (hour angle, declination) stays the same all night, only the
right ascension at a pixel grows with sidereal time. Crops are resampled frame pixel -> sky -> reference pixel
and max-combined over the reference image.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
from datetime import datetime, timezone

import numpy as np

from aaaa_common import lens_sidecar as LS
from aaaa_common import siril_cmds as C
from aaaa_common.crop_solve import (BIN, CROP_FRAC, OFFSET_FRAC, TEST_SCALE, bin_lum, crop_box,  # noqa: F401
                                    crop_to_frame, frame_to_crop, centre_solution, frame_wcs, scale_of,
                                    measure_c3, c3_label, local_frame_wcs, profile_frame_wcs, solve_crop,
                                    solve_test_crop, wcs_from_header_text, wcs_to_text, _flipped, _unflip)
from aaaa_common.imgops import read_fits, write_fits, as_cube, luminance

SIDEREAL_DEG_PER_S = 360.0 / 86164.0905
SEQ = "solve_"
SOLVE_BATCH_SIZE = 10
METHOD = 3              # cache records: centre-crop solve with stored crop solution


def _clean_wcs_header(hdr):
    """Copy of a FITS header without WCS keywords."""
    import re
    h = hdr.copy()
    pat = re.compile(r"^(CTYPE|CRVAL|CRPIX|CDELT|CUNIT|CROTA|CD\d_|PC\d_|[AB]P?_|PV\d_|LONPOLE|LATPOLE|RADESYS|"
                     r"EQUINOX|WCSAXES|PLTSOLVD)")
    for k in [k for k in h.keys() if pat.match(k)]:
        del h[k]
    return h


def parse_time(s):
    """DATE-OBS -> datetime (naive UTC) or None."""
    if not s:
        return None
    s = str(s).strip().replace("Z", "")
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s[:26], fmt)
        except ValueError:
            continue
    return None


def shifted_wcs(wcs, seconds):
    """WCS of the same fixed camera `seconds` later: right ascension + sidereal rotation."""
    w = wcs.deepcopy()
    w.wcs.crval[0] = (w.wcs.crval[0] + SIDEREAL_DEG_PER_S * seconds) % 360.0
    w.wcs.set()
    return w


# ----------------------------------------------------------------------------- warping

def _grid_map(fn, x0, y0, x1, y1, step=8):
    """Evaluate fn(xs, ys) -> (u, v) on a coarse grid over the box and interpolate it to every pixel."""
    from scipy import ndimage
    nx, ny = max(2, int(math.ceil((x1 - x0) / step)) + 1), max(2, int(math.ceil((y1 - y0) / step)) + 1)
    gx, gy = np.linspace(x0, x1 - 1, nx), np.linspace(y0, y1 - 1, ny)
    X, Y = np.meshgrid(gx, gy)
    U, V = fn(X.ravel(), Y.ravel())
    U, V = U.reshape(ny, nx), V.reshape(ny, nx)
    h, w = y1 - y0, x1 - x0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    cy = yy * (ny - 1) / max(1, h - 1)
    cx = xx * (nx - 1) / max(1, w - 1)
    return (ndimage.map_coordinates(U, [cy, cx], order=1, mode="nearest"),
            ndimage.map_coordinates(V, [cy, cx], order=1, mode="nearest"))


def frame_to_ref(wcs_f, wcs_ref, x, y):
    """Frame pixel(s) -> reference pixel(s) through the sky (0-based, numpy x = column, y = row)."""
    ra, dec = wcs_f.all_pix2world(np.atleast_1d(x), np.atleast_1d(y), 0)
    u, v = wcs_ref.all_world2pix(ra, dec, 0, quiet=True)
    return u, v


def radiant_rotation(t, wf, ref, radiant, limit):
    """Return a reference-plane rotation about the projected trail midpoint."""
    from astropy.coordinates import SkyCoord
    import astropy.units as units

    x, y = frame_to_ref(wf, ref, [t.x0, t.x1], [t.y0, t.y1])
    if not np.isfinite([x, y]).all() or math.hypot(x[1]-x[0], y[1]-y[0]) < 1e-6:
        return None
    cx, cy = x.mean(), y.mean()
    ra, dec = ref.all_pix2world([cx], [cy], 0)
    if not np.isfinite([ra, dec]).all():
        return None
    mid = SkyCoord(ra[0], dec[0], unit="deg")
    target = SkyCoord(*radiant, unit="deg")
    if abs(math.sin(mid.separation(target).rad)) < 1e-10:
        return None
    # A local tangent also works for fisheye projections and off-frame radiants.
    near = mid.directional_offset_by(mid.position_angle(target), [-1, 1] * units.arcsec)
    u, v = ref.all_world2pix(near.ra.deg, near.dec.deg, 0, quiet=True)
    if not np.isfinite([u, v]).all() or math.hypot(u[1]-u[0], v[1]-v[0]) < 1e-10:
        return None
    delta = math.atan2(v[1]-v[0], u[1]-u[0]) - math.atan2(y[1]-y[0], x[1]-x[0])
    angle = math.remainder(delta, math.pi)
    if abs(angle) < 1e-10 or abs(math.degrees(angle)) > limit + 1e-8:
        return None
    return cx, cy, angle


def _rotate(x, y, cx, cy, angle):
    c, s = math.cos(angle), math.sin(angle)
    return cx + c*(x-cx) - s*(y-cy), cy + s*(x-cx) + c*(y-cy)


def warp_crop(crop, x0, y0, wcs_f, wcs_ref, ref_shape, step=8, rotation=None):
    """
    crop: (C, h, w) values at frame pixels x0.., y0.. -> (data (C, H', W'), tx0, ty0) in reference pixels,
    or None if the crop does not land inside the reference.
    """
    from scipy import ndimage
    crop = as_cube(np.asarray(crop, np.float32))
    Cn, h, w = crop.shape
    H, W = ref_shape
    # target box: map the crop border
    bx = np.concatenate([np.linspace(x0, x0 + w - 1, 16), np.full(16, x0 + w - 1), np.linspace(x0, x0 + w - 1, 16),
                         np.full(16, x0)])
    by = np.concatenate([np.full(16, y0), np.linspace(y0, y0 + h - 1, 16), np.full(16, y0 + h - 1),
                         np.linspace(y0, y0 + h - 1, 16)])
    u, v = frame_to_ref(wcs_f, wcs_ref, bx, by)
    if rotation is not None:
        u, v = _rotate(u, v, *rotation)
    if not (np.all(np.isfinite(u)) and np.all(np.isfinite(v))):
        return None
    tx0, ty0 = max(0, int(math.floor(u.min())) - 1), max(0, int(math.floor(v.min())) - 1)
    tx1, ty1 = min(W, int(math.ceil(u.max())) + 2), min(H, int(math.ceil(v.max())) + 2)
    if tx1 <= tx0 or ty1 <= ty0:
        return None

    def inv(xs, ys):                     # reference pixel -> frame pixel
        if rotation is not None:
            cx, cy, angle = rotation
            xs, ys = _rotate(xs, ys, cx, cy, -angle)
        ra, dec = wcs_ref.all_pix2world(xs, ys, 0)
        return wcs_f.all_world2pix(ra, dec, 0, quiet=True)
    fx, fy = _grid_map(inv, tx0, ty0, tx1, ty1, step)
    cx, cy = fx - x0, fy - y0
    out = np.stack([ndimage.map_coordinates(crop[c], [cy, cx], order=1, mode="constant", cval=0.0)
                    for c in range(Cn)])
    return out, tx0, ty0


_DROP = re.compile(r"^(SIMPLE|BITPIX|NAXIS\d*|EXTEND|BZERO|BSCALE|BLANK|DATAMIN|DATAMAX|MIPS-.*|FILENAME|STACKCNT|"
                   r"PLTSOLVD|PROGRAM|DATE|REFFRAME)$")


def master_header(ref_hdr, ref_wcs, ref_name="", n_trails=None):
    """
    FITS header of a registered master (change ssss-workflow-steps): the recording data of the reference frame
    (without its WCS, array layout, scaling, display levels, FILENAME, STACKCNT), the reference WCS,
    PLTSOLVD = T, PROGRAM, DATE, REFFRAME and HISTORY lines.
    """
    from astropy.io import fits
    h = fits.Header()
    if ref_hdr is not None:
        src = _clean_wcs_header(ref_hdr)
        for card in src.cards:
            k = card.keyword
            if not k or k in ("COMMENT", "HISTORY") or _DROP.match(k):
                continue
            h.append(card, end=True)
    h.update(ref_wcs.to_header(relax=True))
    h["PLTSOLVD"] = (True, "WCS of the reference frame")
    h["PROGRAM"] = ("SSSS", "Shooting Star Streak Scanner")
    h["DATE"] = (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"), "UTC date the file was created")
    if ref_name:
        h["REFFRAME"] = (os.path.basename(ref_name)[:40], "Reference frame")
    if n_trails is not None:
        h.add_history(f"SSSS meteor master: {n_trails} trails warped into the reference geometry")
    h.add_history("WCS and DATE-OBS belong to the reference frame")
    return h


CONTENTS = ("composite", "meteors", "both")


def meteor_layer_path(out_path):
    """File of the meteor-only layer next to a master: <stem>_meteors.fit (change ssss-meteor-only-master)."""
    root, ext = os.path.splitext(out_path)
    return root + "_meteors" + (ext or ".fit")


def _channels(part, n):
    if part.shape[0] == n:
        return part
    return np.repeat(part[:1], n, axis=0) if part.shape[0] == 1 else part[:n]


def build_sky_master(trails, wcs_of, ref_image, ref_wcs, out_path, header=None, log=print, crop_dir=None,
                     ref_header=None, ref_name="", foreground="keep", sky=None, mask_path=None,
                     content="composite", meteor_path=None, alignment=None, scales=None):
    """
    Max-combine the selected trail crops, warped into the reference geometry, over the reference image.
    wcs_of: frame -> WCS or None. header: written as is (old behaviour); otherwise master_header() from
    ref_header.
    foreground (change ssss-sky-fill): "keep" as before; "clip" multiplies the trail layer by the soft reference
    sky mask sky["mask"]; "fill" uses sky["image"] as background and sky["coverage"] as mask, writes the
    coverage to mask_path.
    content (change ssss-meteor-only-master): "composite" as before; "meteors" writes only the clean meteor
    layer on black to meteor_path (default meteor_layer_path(out_path)); "both" writes both.
    -> (main written file: out_path, or meteor_path for "meteors"; skipped trails)
    """
    from ssss import meteors as M
    from ssss import meteor_layer as ML
    content = content if content in CONTENTS else "composite"
    composite = content in ("composite", "both")
    meteors = content in ("meteors", "both")
    if meteors and not meteor_path:
        meteor_path = meteor_layer_path(out_path)
    if foreground not in ("clip", "fill") or not sky:
        foreground = "keep"
    if foreground == "fill" and sky.get("image") is None:
        foreground = "clip"
    bg = as_cube(np.asarray(sky["image"] if foreground == "fill" else ref_image, np.float32))
    H, W = bg.shape[1:]
    vis = None
    if foreground == "clip":
        from ssss.sky_fill import soft
        vis = soft(sky["mask"])
    elif foreground == "fill":
        vis = np.asarray(sky["coverage"], np.float32)
    cut, outside = [], []
    Cn = bg.shape[0]
    acc = np.zeros_like(bg) if composite else None
    acc_m = np.zeros_like(bg) if meteors else None
    used, skipped = 0, []
    for t in [t for t in trails if t.selected and t.extra.get("crop")]:
        wf = wcs_of(t.frame)
        if wf is None:
            skipped.append(t)
            continue
        crop, x0, y0, _shape = M._load_crop(t, crop_dir)
        h, w = crop.shape[1:]
        local = M._shifted(t, x0, y0)
        layers = []
        if composite:
            mask = M.trail_mask(local, (h, w))
            layers.append(_channels(np.where(mask[None], np.clip(crop, 0, None), 0), Cn))
        if meteors:
            layers.append(_channels(ML.clean_layer(crop, local), Cn))
        rotation = radiant_rotation(t, wf, ref_wcs, *alignment) if alignment else None
        res = warp_crop(np.concatenate(layers), x0, y0, wf, ref_wcs, (H, W), rotation=rotation)
        if res is None:
            skipped.append(t)
            continue
        data, tx0, ty0 = res
        data = data[:, :H - ty0, :W - tx0]
        if scales:
            data *= scales.get(t.frame, 1.)
        hh, ww = data.shape[1:]
        if meteors:
            dm = data[-Cn:]
            np.maximum(acc_m[:, ty0:ty0 + hh, tx0:tx0 + ww], dm, out=acc_m[:, ty0:ty0 + hh, tx0:tx0 + ww])
        part = data[:Cn]
        if vis is not None:
            e = part.sum(axis=0)
            tot = float(e.sum())
            if tot > 0:
                seen = float((e * vis[ty0:ty0 + part.shape[1], tx0:tx0 + part.shape[2]]).sum()) / tot
                if foreground == "clip" and seen < 0.95:
                    cut.append(t)
                elif foreground == "fill" and seen < 0.5:
                    outside.append(t)
        if composite:
            np.maximum(acc[:, ty0:ty0 + hh, tx0:tx0 + ww], part, out=acc[:, ty0:ty0 + hh, tx0:tx0 + ww])
        used += 1
    if vis is not None:
        for a in (acc, acc_m):
            if a is not None:
                a *= vis[None]
    hdr = header
    if hdr is None:
        hdr = master_header(ref_header, ref_wcs, ref_name, used)
        if foreground == "fill" and composite:
            hdr["SKYFILL"] = (True, "Sky filled from other frames")
        if foreground in ("clip", "fill"):
            hdr["SKYMASK"] = (str(sky.get("source", "auto")), "Sky mask of the reference frame")
        if foreground == "fill" and sky.get("frames") and composite:
            hdr.add_history("Sky fill from: " + ", ".join(sky["frames"])[:60])
    tail = f" – {len(skipped)} ohne Ausrichtung übersprungen" if skipped else ""
    if meteors:
        mh = hdr.copy()
        mh.pop("SKYFILL", None)
        mh["LAYER"] = ("meteors", "Meteor layer only, background black")
        mh.add_history("Meteor layer only, background is black (0)")
        write_fits(meteor_path, acc_m if acc_m.shape[0] > 1 else acc_m[0], mh)
        log(f"Nur Sternschnuppen: {used} Spuren -> {meteor_path}" + tail)
    if composite:
        master = bg + acc
        write_fits(out_path, master if master.shape[0] > 1 else master[0], hdr)
        log(f"Meteor-Master (registriert): {used} Spuren -> {out_path}" + tail)
    if foreground == "clip":
        log(f"  Vordergrund: {len(cut)} Spur(en) hinter dem Vordergrund des Referenzbilds abgeschnitten"
            + (": " + ", ".join(os.path.basename(t.file or "") for t in cut[:12]) if cut else ""))
    if foreground == "fill":
        for t in outside:
            log(f"  Spur außerhalb des Himmels: {t.file} (Spur #{t.id}) – dort weder Himmel noch Füllung")
        if mask_path:
            from ssss.sky_fill import write_mask_png
            write_mask_png(mask_path, sky["coverage"])
            log(f"  Himmelsmaske: {mask_path}")
    return (out_path if composite else meteor_path), skipped


# ----------------------------------------------------------------------------- reference choice

def pick_reference(info):
    """info: {frame: dict(stars, time, wcs)} of solved frames -> frame with most stars in the middle half of
    the night (by time; without times by frame order), or None."""
    solved = {f: d for f, d in info.items() if d.get("wcs") and d.get("solved", True)}
    if not solved:
        return None
    times = {f: parse_time(d.get("time")) for f, d in solved.items()}
    if all(times.values()):
        t0, t1 = min(times.values()), max(times.values())
        span = (t1 - t0).total_seconds()
        mid = [f for f, t in times.items() if span == 0 or 0.25 <= (t - t0).total_seconds() / span <= 0.75]
    else:
        fs = sorted(solved)
        mid = fs[len(fs) // 4: max(len(fs) // 4 + 1, (3 * len(fs)) // 4)]
    mid = mid or list(solved)
    centre = sorted(solved)[len(solved) // 2]
    return max(mid, key=lambda f: (solved[f].get("stars", 0), -abs(f - centre)))


JUMP_DEG = 2.0


def _pointing(wcs, t):
    """Camera pointing independent of the sky rotation: unit vector of (RA − sidereal angle, Dec) of the
    reference pixel."""
    ra, dec = wcs.all_pix2world([wcs.wcs.crpix[0] - 1], [wcs.wcs.crpix[1] - 1], 0)
    ha = math.radians(float(ra[0]) - SIDEREAL_DEG_PER_S * (t - datetime(2000, 1, 1)).total_seconds())
    d = math.radians(float(dec[0]))
    return np.array([math.cos(d) * math.cos(ha), math.cos(d) * math.sin(ha), math.sin(d)])


def fill_by_time(info, jump_deg=JUMP_DEG):
    """Frames without a solve get the time-shifted WCS of the nearest solved frame. A frame between two solved
    frames whose camera pointing differs by more than jump_deg (camera moved) gets none. -> {frame: WCS}"""
    out = {}
    solved = {f: d for f, d in info.items() if d.get("wcs") and d.get("solved", True)}
    timed = sorted((parse_time(s.get("time")), g) for g, s in solved.items() if parse_time(s.get("time")))
    for f, d in info.items():
        if f in solved:
            out[f] = wcs_from_header_text(d["wcs"])
            continue
        t = parse_time(d.get("time"))
        cands = [(abs((ts - t).total_seconds()), g) for ts, g in timed] if t else []
        if not cands:
            out[f] = None
            continue
        before = [(ts, g) for ts, g in timed if ts <= t]
        after = [(ts, g) for ts, g in timed if ts > t]
        if before and after:
            (tb, gb), (ta, ga) = before[-1], after[0]
            vb = _pointing(wcs_from_header_text(solved[gb]["wcs"]), tb)
            va = _pointing(wcs_from_header_text(solved[ga]["wcs"]), ta)
            if math.degrees(math.acos(float(np.clip(vb @ va, -1, 1)))) > jump_deg:
                out[f] = None
                d["jump"] = (gb, ga)
                continue
        _dt_abs, g = min(cands)
        dt = (t - parse_time(solved[g]["time"])).total_seconds()
        out[f] = shifted_wcs(wcs_from_header_text(solved[g]["wcs"]), dt)
        d["derived_from"] = g
    return out


# ----------------------------------------------------------------------------- solving through Siril

def _stamp(path):
    st = os.stat(path)
    return [int(st.st_size), int(st.st_mtime)]


def _count_stars(data):
    """Stars on a 2×2-binned luminance (for the reference choice); 0 if they cannot be counted."""
    from aaaa_common.stars import detect_stars
    try:
        lum = luminance(data)
        h, w = (lum.shape[0] // 2) * 2, (lum.shape[1] // 2) * 2
        small = lum[:h, :w].reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3))
        return int(len(detect_stars(small, snr=8.0)["x"]))
    except Exception:  # noqa: BLE001
        return 0


def _camera_lens(src):
    """EXIF camera model and lens name of a RAW (FITS: INSTRUME, no lens). -> (model, lens)"""
    try:
        if src.lower().endswith((".fit", ".fits", ".fts")):
            from astropy.io import fits
            return str(fits.getheader(src).get("INSTRUME", "")).strip(), ""
        from aaaa_common.exif import read_exif
        ex = read_exif(src)
        return str(ex.get("model") or "").strip(), str(ex.get("lens") or "").strip()
    except Exception:  # noqa: BLE001 – no EXIF reader, unreadable file
        return "", ""


class SkySolver:
    """
    Plate-solves frames through Siril with a per-frame cache in sky_dir/wcs.json.

    Each frame: luminance binned 2×2, centre crop solved, the crop solution kept in the cache. The full-frame
    WCS comes from the lens geometry of the image folder:
      1. matching DDDD profile (exact ZPN of the profile),
      2. measured radial coefficient c3 (ZPN R = ψ + c3·ψ³, measured once per folder with a test crop),
      3. user projection of the lens file (fisheye: c3 = 0, normal: TAN), else TAN.
    When the geometry of a folder changes, the WCS of solved frames is rebuilt from the crop solution.
    """

    def __init__(self, runner, sky_dir, log=print, progress=None, store_root=None):
        self.r = runner
        self.dir = sky_dir
        self.cache_path = os.path.join(sky_dir, "wcs.json")
        self.log = log
        self.progress = progress or (lambda m, f: None)
        os.makedirs(sky_dir, exist_ok=True)
        try:
            with open(self.cache_path, encoding="utf-8") as fh:
                self.cache = json.load(fh)
        except (OSError, ValueError):
            self.cache = {}
        self.work = os.path.join(sky_dir, "work")
        self.store_root = store_root
        self._store = None
        self._prof = {}            # folder -> profile dict or None
        self._c3 = {}              # folder -> c3 measured in this run (also if the lens file is read-only)
        self._tries = {}           # folder -> failed test crops
        self._hint_ok = {}         # folder -> a frame was solved (no more blind retries)
        self._blind = {}           # folder -> scale found by a blind retry
        self._told = set()         # folders with the "no profile" note
        self._recorded = set()     # folders whose measured scale is recorded
        self._why = {}             # folder -> (camera, lens) without profile

    def _save(self):
        tmp = self.cache_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.cache, fh)
        os.replace(tmp, self.cache_path)

    # ------------------------------------------------------------------ lens geometry
    def _profile(self, folder, src, shape):
        """Matching DDDD profile of the folder (cached per run) or None."""
        if folder in self._prof:
            return self._prof[folder]
        prof = None
        try:
            from aaaa_common.profiles import ProfileStore, default_store_root
            if self._store is None:
                root = self.store_root or default_store_root()
                self._store = ProfileStore(root) if os.path.isdir(root) else False
            if self._store:
                model, lens = _camera_lens(src)
                h, w = shape
                prof = self._store.find(model, lens, LS.effective(folder)["lens"] or None, w, h)
                if prof is None:
                    self._why[folder] = (model or "?", LS.effective(folder)["lens"] or lens or "?")
        except Exception as e:  # noqa: BLE001 – a broken profile store must not stop the solve
            self.log(f"  DDDD-Profile nicht lesbar: {e}")
        self._prof[folder] = prof
        if prof:
            self.log(f"  Objektivprofil (DDDD): {prof['id']} ({prof.get('created', '')})")
        return prof

    def _geometry(self, folder, src, shape):
        """-> dict(key, kind 'profile' | 'zpn' | 'tan', model, c3, text)"""
        prof = self._profile(folder, src, shape)
        if prof:
            from aaaa_common.lensmodel import LensModel
            return dict(key=f"profile:{prof['id']}:{prof.get('created', '')}", kind="profile",
                        model=LensModel.from_dict(prof["model"]), text=f"Profil {prof['id']}")
        e = LS.effective(folder)
        c3 = self._c3.get(folder, e["c3"])
        if c3 is not None:
            return dict(key=f"zpn:{c3:.4f}", kind="zpn", c3=c3, text=f"gemessen c3 = {c3:.3f}")
        if e["projection_source"] == "user" and e["projection"] == "fisheye":
            return dict(key="user:fisheye", kind="zpn", c3=0.0, text="Fisheye (Vorgabe)")
        if e["projection_source"] == "user" and e["projection"] == "rectilinear":
            return dict(key="user:rectilinear", kind="tan", text="normal (Vorgabe)")
        return dict(key="tan", kind="tan", text="normal (angenommen)")

    def _frame_wcs(self, geo, crop_wcs, box, shape):
        if geo["kind"] == "profile":
            w, err = profile_frame_wcs(geo["model"], crop_wcs, box, shape)
            if err > 1.0:
                self.log(f"    Profil-WCS weicht bis {err:.1f} px vom Profil ab")
            return w
        return local_frame_wcs(crop_wcs, box, shape, geo["c3"] if geo["kind"] == "zpn" else None)

    def _cached(self, src):
        d = self.cache.get(os.path.abspath(src))
        if not d or d.get("stamp") != _stamp(src):
            return None
        if d.get("method") != METHOD:
            return None                     # earlier method (full frame / no crop solution): solve again
        if not d.get("solved"):
            return d
        geo = self._geometry(os.path.dirname(src), src, tuple(d["shape"]))
        if geo["key"] != d.get("geometry"):  # geometry changed (profile added, c3 measured): rebuild, no Siril
            w = self._frame_wcs(geo, wcs_from_header_text(d["crop_wcs"]), d["box"], tuple(d["shape"]))
            d = dict(d, wcs=wcs_to_text(w), geometry=geo["key"])
            self.cache[os.path.abspath(src)] = d
            self._save()
        return d

    # ------------------------------------------------------------------ scale hint
    def _hint(self, folder, src, hdr, shape):
        """Scale hint (″/px, full resolution) and its source."""
        if self._blind.get(folder):
            return self._blind[folder], "gemessen (blind)"
        prof = self._profile(folder, src, shape)
        if prof and (prof.get("model") or {}).get("f"):
            return 206264.806 / float(prof["model"]["f"]), "DDDD-Profil"
        pix = _num(hdr.get("XPIXSZ"))
        s, desc = LS.scale_for(folder, pix)
        if s > 0:
            return s, desc
        focal = _num(hdr.get("FOCALLEN"))
        if focal > 0 and pix > 0:
            return 206.265 * pix / focal, f"EXIF {focal:g} mm"
        return 0.0, ""

    # ------------------------------------------------------------------ c3 measurement
    def _measure_c3(self, folder, lum_b, wcs_crop, box, shape, tag, date_obs, scale):
        e = LS.effective(folder)
        if folder in self._c3 or e["c3"] is not None or self._tries.get(folder, 0) >= 2:
            return
        c3 = solve_test_crop(self.r, lum_b, wcs_crop, box, shape, self.work, tag, date_obs, scale, self.log)
        if c3 is False or c3 is None:
            self._tries[folder] = self._tries.get(folder, 0) + 1
            if self._tries[folder] >= 2:
                why = "nicht gelöst" if c3 is False else "unplausibel"
                self.log(f"  Objektivform nicht messbar (Testausschnitt {why}) – "
                         f"{self._geometry(folder, '', shape)['text']}")
            return
        self._c3[folder] = c3
        label = c3_label(c3)
        self.log(f"  Objektivform gemessen: c3 = {c3:.3f} ({'normal' if label == 'rectilinear' else 'Fisheye'})")
        try:
            LS.record_measured(folder, projection=label, c3=c3, source="Testausschnitt")
        except OSError as ex:
            self.log(f"  Objektivdatei nicht geschrieben: {ex}")

    def _note_no_profile(self, folder):
        if folder in self._told:
            return
        self._told.add(folder)
        cam, lens = self._why.get(folder, ("?", "?"))
        self.log(f"  Kein DDDD-Objektivprofil für {cam} / {lens} – Bildränder nur genähert. "
                 "Für genaue Ränder in DDDD ein Profil messen.")

    # ------------------------------------------------------------------ solving
    def solve(self, sources, keep=None):
        """
        sources: {frame: path (RAW or FITS)}. keep: frame whose solved image is kept as sky_ref.fit.
        -> {frame: dict(wcs text or None, stars, time, solved)}; only uncached frames are solved.
        """
        from aaaa_common.siril_adapter import Cancelled
        todo = {f: s for f, s in sources.items() if self._cached(s) is None}
        if todo:
            self.log(f"Plate-Solve: {len(todo)} Bild(er), {len(sources) - len(todo)} aus dem Speicher")
        frames = sorted(todo)
        for start in range(0, len(frames), SOLVE_BATCH_SIZE):
            if self.r.cancel.is_set():
                raise Cancelled()
            block = {f: todo[f] for f in frames[start:start + SOLVE_BATCH_SIZE]}
            self._solve_block(block, keep, start, len(frames))
        # Later blocks may have refined the lens geometry for earlier frames.
        return {f: self._cached(s) for f, s in sources.items()}

    def _solve_block(self, todo, keep, start, total):
        from aaaa_common.siril_adapter import Cancelled
        from ssss.meteors import fresh_dir
        work = self.work = fresh_dir(os.path.join(self.dir, "work"))
        # Windows can retain empty directories while Siril releases its working directory.
        if any(files for _, _, files in os.walk(work)):
            import errno
            raise OSError(errno.EBUSY, os.strerror(errno.EBUSY), work)
        in_dir, conv = os.path.join(work, "in"), os.path.join(work, "conv")
        os.makedirs(in_dir, exist_ok=True)
        try:
            fits_in = {f: s for f, s in todo.items() if s.lower().endswith((".fit", ".fits", ".fts"))}
            raw_in = {f: s for f, s in todo.items() if f not in fits_in}
            conv_of = dict(fits_in)
            if raw_in:
                names = {}
                for k, (f, s) in enumerate(sorted(raw_in.items()), start=1):
                    nm = f"{k:04d}_{os.path.basename(s)}"
                    _link(s, os.path.join(in_dir, nm))
                    names[nm] = f
                self.r.run(C.cd(in_dir))
                self.r.run(C.convert(SEQ, conv, debayer=True), f"Plate-Solve: {len(raw_in)} konvertiert")
                from ssss.raw_batch import read_conversion
                cmap = read_conversion(conv, SEQ) or {k + 1: nm for k, nm in enumerate(sorted(names))}
                for num, nm in cmap.items():
                    if nm in names:
                        conv_of[names[nm]] = os.path.join(conv, f"{SEQ}{num:05d}.fit")
            for k, (f, path) in enumerate(sorted(conv_of.items())):
                self.progress(f"Plate-Solve {start + k + 1}/{total}", (start + k) / total)
                src = todo[f]
                try:
                    self._solve_one(f, src, path, keep)
                except Cancelled:
                    raise
                except Exception as e:  # noqa: BLE001 – one unsolvable frame does not stop the others
                    self.log(f"  {os.path.basename(src)}: nicht gelöst ({e})")
                    self.cache[os.path.abspath(src)] = dict(stamp=_stamp(src), wcs=None, stars=0, time="",
                                                            solved=False, method=METHOD)
                    self._save()
        finally:
            self._leave()
            shutil.rmtree(work, ignore_errors=True)

    def _leave(self):
        """Move Siril's working directory out of work/, otherwise Windows cannot delete the folder."""
        try:
            self.r.run(C.cd(self.dir))
        except Exception:  # noqa: BLE001 – best effort, also after a cancel
            pass

    def _solve_one(self, f, src, path, keep):
        folder = os.path.dirname(src)
        rec = dict(stamp=_stamp(src), wcs=None, stars=0, time="", solved=False, method=METHOD)
        self.cache[os.path.abspath(src)] = rec
        data, hdr = read_fits(path)
        rec["time"] = str(hdr.get("DATE-OBS", "") or "")
        rec["stars"] = _count_stars(data)
        shape = tuple(data.shape[-2:])
        lum_b = bin_lum(data)
        tag = f"{f:05d}"
        box = crop_box(lum_b.shape)
        hint, hsrc = self._hint(folder, src, hdr, shape)
        wc = solve_crop(self.r, lum_b, box, self.work, tag, rec["time"], hint, self.log)
        if wc is None and hint and not self._hint_ok.get(folder):
            self.log(f"    Maßstab {hint:.1f}″/px ({hsrc}) passt nicht – ohne Vorgabe erneut versucht")
            wc = solve_crop(self.r, lum_b, box, self.work, tag + "b", rec["time"], 0.0, self.log)
            if wc is not None:
                self._blind[folder] = scale_of(centre_solution(wc, box[0], box[1], shape)[1])
        if wc is None:
            self.log(f"  {os.path.basename(src)}: kein Plate-Solve")
            self._save()
            return
        self._hint_ok[folder] = True         # the folder's scale is known now: no more blind retries
        crval, cd = centre_solution(wc, box[0], box[1], shape)
        if folder not in self._recorded:
            try:
                LS.record_measured(folder, scale=scale_of(cd), source=os.path.basename(src))
                self._recorded.add(folder)
            except OSError as e:
                self.log(f"  Objektivdatei nicht geschrieben: {e}")
        geo = self._geometry(folder, src, shape)
        if geo["kind"] != "profile":
            self._measure_c3(folder, lum_b, wc, box, shape, tag, rec["time"], scale_of(cd))
            geo = self._geometry(folder, src, shape)
            self._note_no_profile(folder)
        wcs = self._frame_wcs(geo, wc, box, shape)
        rec.update(wcs=wcs_to_text(wcs), solved=True, crop_wcs=wcs_to_text(wc), box=list(box), shape=list(shape),
                   geometry=geo["key"])
        self.log(f"  {os.path.basename(src)} gelöst: Mitte RA {crval[0]:.2f}°, Dec {crval[1]:.2f}°, "
                 f"{scale_of(cd):.1f}″/px – {geo['text']}")
        if f == keep:
            hh = _clean_wcs_header(hdr)
            hh.update(wcs.to_header(relax=True))
            write_fits(os.path.join(self.dir, "sky_ref.fit"), data, hh)
        self._save()

    def load_frame(self, src):
        """Image data of one frame (FITS read directly, RAW converted through Siril into work/fill and deleted
        again). -> data (C, H, W) or None (change ssss-sky-fill)"""
        if src.lower().endswith((".fit", ".fits", ".fts")):
            try:
                return read_fits(src)[0]
            except OSError:
                return None
        from ssss.meteors import fresh_dir
        work = fresh_dir(os.path.join(self.dir, "work", "fill"))
        in_dir, conv = os.path.join(work, "in"), os.path.join(work, "conv")
        os.makedirs(in_dir, exist_ok=True)
        try:
            _link(src, os.path.join(in_dir, os.path.basename(src)))
            self.r.run(C.cd(in_dir))
            self.r.run(C.convert(SEQ, conv, debayer=True))
            fits_files = sorted(f for f in os.listdir(conv) if f.lower().endswith(".fit")) if os.path.isdir(conv) else []
            if not fits_files:
                return None
            return read_fits(os.path.join(conv, fits_files[0]))[0]
        finally:
            self._leave()
            shutil.rmtree(work, ignore_errors=True)

    def reference_image(self, frame, src):
        """Solved image of the reference frame (sky_ref.fit, created by solving it again if missing). The WCS
        comes from the cache record, so a later geometry change applies to the reference too."""
        p = os.path.join(self.dir, "sky_ref.fit")
        meta = os.path.join(self.dir, "sky_ref.json")
        try:
            with open(meta, encoding="utf-8") as fh:
                ok = json.load(fh) == dict(source=os.path.abspath(src), stamp=_stamp(src))
        except (OSError, ValueError):
            ok = False
        if not (ok and os.path.isfile(p)):
            self.cache.pop(os.path.abspath(src), None)
            if os.path.isfile(p):
                os.remove(p)
            self.solve({frame: src}, keep=frame)
            if not os.path.isfile(p):
                return None, None
            with open(meta, "w", encoding="utf-8") as fh:
                json.dump(dict(source=os.path.abspath(src), stamp=_stamp(src)), fh)
        data, hdr = read_fits(p)
        self.ref_header = hdr                    # recording data for the master header (master_header)
        rec = self._cached(src)
        if rec and rec.get("wcs"):
            return data, wcs_from_header_text(rec["wcs"])
        from astropy.wcs import WCS
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return data, WCS(hdr, naxis=2, relax=True)


def _num(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _link(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def sky_master(trails, source_of, runner, out_dir, out_path, log=print, progress=None, ref_frame=None,
               ref_source=None, plan=None, store_root=None, keep=None, foreground="keep", fill=None,
               mask_path=None, content="composite", meteor_path=None, alignment=None, normalize=False):
    """
    Whole registered-master flow: solve the hit frames (cached), choose the reference (or use ref_frame /
    ref_source), fill unsolved frames by sidereal time shift, warp and combine.
    plan: None / dict(mode="hits") = solve the hit frames only; dict(mode="anchors" | "all", sources={frame: path}
    of all frames, patterns={frame: star pattern}) = ssss.solve_plan over the whole night, the hit frames take
    their WCS from it (sky/frames.json).
    keep: optional callable (trails, wcs_of) -> trails to warp, called once the WCS of every hit frame is known
    and before warping (radiant assignment and shower filter, change ssss-workflow-steps).
    foreground / fill / mask_path: change ssss-sky-fill ("keep" | "clip" | "fill"; fill = dict(frames,
    horizon_deg)); see build_sky_master.
    content / meteor_path: change ssss-meteor-only-master ("composite" | "meteors" | "both"); see build_sky_master.
    -> (main written file, info dict per frame, skipped trails, reference frame)
    """
    sel_frames = sorted({t.frame for t in trails if t.selected and t.extra.get("crop")})
    if not sel_frames:
        raise RuntimeError("Keine ausgewählten Spuren mit Ausschnitt")
    solver = SkySolver(runner, os.path.join(out_dir, "sky"), log, progress, store_root=store_root)
    frames_json = os.path.join(out_dir, "sky", "frames.json")
    mode = (plan or {}).get("mode", "hits")
    times = {t.frame: t.time for t in trails}
    if mode in ("anchors", "all") and plan.get("sources"):
        from ssss import solve_plan as SP
        srcs = dict(plan["sources"])
        res = SP.run_plan(solver, srcs, SP.frame_times(srcs, plan.get("patterns")), plan.get("patterns"), mode,
                          frames_json, log, progress, candidates=times)
        rest = [f for f in sel_frames if f not in res or (res[f]["time"] == "" and not res[f]["solved"])]
        if rest:                                   # hit frames without time: solved directly
            for f, d in solver.solve({f: source_of(f) for f in rest if source_of(f)}).items():
                if d is not None:
                    res[f] = dict(time=d.get("time", ""), solved=bool(d.get("solved")), wcs=d.get("wcs"), setup=None)
        info = {}
        for f, d in res.items():
            rec = solver._cached(srcs[f]) if f in srcs else None
            info[f] = dict(wcs=d["wcs"], solved=d["solved"], time=d["time"] or times.get(f, ""),
                           stars=(rec or {}).get("stars", 0), derived_from=d.get("from"))
        wcs = {f: (wcs_from_header_text(info[f]["wcs"]) if f in info and info[f]["wcs"] else None)
               for f in sel_frames}
    else:
        if os.path.isfile(frames_json):            # a plan of an earlier run would mix with this one
            os.remove(frames_json)
        sources = {f: source_of(f) for f in sel_frames if source_of(f)}
        info = solver.solve(sources)
        for f, d in info.items():
            if d is not None and not d.get("time"):
                d["time"] = times.get(f, "")
        info = {f: d for f, d in info.items() if d is not None}
        wcs = None
    if ref_source:
        ref_frame = ref_frame if ref_frame is not None else -1
        rsrc = ref_source
    else:
        if ref_frame is None:
            ref_frame = pick_reference(info)
        if ref_frame is None:
            raise RuntimeError("Kein Trefferbild ließ sich lösen – registrierter Master nicht möglich")
        rsrc = source_of(ref_frame) or (plan or {}).get("sources", {}).get(ref_frame)
    log(f"Referenzbild: {os.path.basename(rsrc)}")
    ref_img, ref_wcs = solver.reference_image(ref_frame, rsrc)
    if ref_img is None:
        raise RuntimeError(f"Referenzbild {os.path.basename(rsrc)} ließ sich nicht lösen")
    if wcs is None:
        wcs = fill_by_time(info)
        for f, d in sorted(info.items()):
            if not d.get("solved") and wcs.get(f) is not None:
                log(f"  Bild {f + 1}: über die Zeit vom gelösten Bild {d['derived_from'] + 1} ausgerichtet")
            elif d.get("jump"):
                log(f"  Bild {f + 1}: nicht ausgerichtet – Kamera zwischen Bild {d['jump'][0] + 1} und "
                    f"{d['jump'][1] + 1} verstellt")
    else:
        for f in sel_frames:
            if wcs.get(f) is None:
                log(f"  Bild {f + 1}: keine Lösung für seine Aufstellung – nicht ausgerichtet")
    if keep is not None:
        trails = keep(trails, lambda f: wcs.get(f))
    sky = None
    if foreground in ("clip", "fill"):
        sky = _prepare_sky(solver, foreground, fill or {}, ref_img, ref_wcs, rsrc, ref_frame, info, wcs,
                           (plan or {}).get("sources") or {}, source_of, (plan or {}).get("patterns") or {},
                           log, progress)
        if sky.get("image") is None:
            foreground = "clip"
    scales = None
    if normalize:
        from ssss.star_normalization import factors
        frames = {t.frame for t in trails if t.selected and t.extra.get("crop") and wcs.get(t.frame) is not None}
        scales = factors(frames, source_of, solver.load_frame, log, runner.cancel, wcs, ref_img, ref_wcs, rsrc)
    out, skipped = build_sky_master(trails, lambda f: wcs.get(f), ref_img, ref_wcs, out_path, log=log,
                                    ref_header=getattr(solver, "ref_header", None), ref_name=rsrc,
                                    foreground=foreground, sky=sky, mask_path=mask_path, content=content,
                                    meteor_path=meteor_path, alignment=alignment, scales=scales)
    for t in skipped:
        log(f"  übersprungen: {t.file} (Spur #{t.id}) – nicht ausrichtbar")
    return out, info, skipped, ref_frame


def _prepare_sky(solver, foreground, fill, ref_img, ref_wcs, rsrc, ref_frame, info, wcs, sources, source_of,
                 patterns, log, progress):
    """Reference sky mask and, for "fill", the filled sky layer (change ssss-sky-fill).
    -> dict(mask, source[, image, coverage, frames])"""
    from ssss import sky_fill as SF
    from ssss.clear_sky import is_clouded
    log(f"Vordergrund: {'abschneiden' if foreground == 'clip' else 'Himmel füllen'}")
    mask, msrc = SF.reference_mask(solver.dir, ref_img, log)
    sky = dict(mask=mask, source=msrc)
    if foreground != "fill":
        return sky
    src_of = lambda f: sources.get(f) or source_of(f)  # noqa: E731
    cands = {}
    for f, d in (info or {}).items():
        w = wcs.get(f) if wcs is not None and f in wcs else None
        w = w if w is not None else d.get("wcs")          # WCS object or header text (parsed after the choice)
        s = src_of(f)
        if w is not None and s:
            cands[f] = dict(time=d.get("time", ""), solved=bool(d.get("solved")), wcs=w)
    ref_abs = os.path.abspath(rsrc)
    exclude = {f for f in cands if f == ref_frame or os.path.abspath(src_of(f)) == ref_abs}
    clouded = {f for f, p in (patterns or {}).items() if is_clouded(p)}
    k = int(fill.get("frames") or SF.FILL_FRAMES)
    horizon = float(fill.get("horizon_deg") if fill.get("horizon_deg") is not None else SF.HORIZON_DEG)
    pick = SF.choose_fill_frames(cands, k, exclude, clouded)
    if not pick:
        log("  Keine Füllbilder mit Himmelsausrichtung – Spuren werden nur abgeschnitten")
        return sky
    log(f"  Füllbilder ({len(pick)}): " + ", ".join(
        f"{os.path.basename(src_of(f))} {str(cands[f]['time'])[11:16]}" for f in pick)
        + f" – Mindestabstand zum Horizont {horizon:g}°")
    for f in pick:
        if isinstance(cands[f]["wcs"], str):
            cands[f]["wcs"] = wcs_from_header_text(cands[f]["wcs"])
    acc = SF.SkyFill(ref_img, ref_wcs, mask)
    names = []
    for i, f in enumerate(pick):
        (progress or (lambda m, x: None))(f"Himmel füllen {i + 1}/{len(pick)}", i / len(pick))
        src = src_of(f)
        data = solver.load_frame(src)
        if data is None:
            log(f"  {os.path.basename(src)}: nicht geladen – übersprungen")
            continue
        fm = SF.sky_mask(data)
        st = acc.add(data, cands[f]["wcs"], fm, os.path.basename(src), horizon)
        del data, fm
        names.append(os.path.basename(src))
        log(f"  {os.path.basename(src)}: deckt {st['covered']:.0%} des Vordergrunds, Helligkeit angeglichen "
            f"(Versatz {', '.join(f'{v:g}' for v in st['offset'])})")
    if not names:
        log("  Kein Füllbild geladen – Spuren werden nur abgeschnitten")
        return sky
    img, cov, stats = acc.result()
    log(f"  Himmel gefüllt: {stats['filled']:.0%} des Vordergrunds, {1 - stats['filled']:.0%} bleiben leer; "
        f"Himmel im Master {stats['sky']:.0%}")
    sky.update(image=img, coverage=cov, frames=names)
    return sky


def frame_wcs_map(out_dir, source_of, frames, times=None):
    """WCS per frame from the solve cache (with time fill) for the radiant assignment. -> {frame: WCS}"""
    pj = os.path.join(out_dir, "sky", "frames.json")
    if os.path.isfile(pj):                         # solve plan over the whole night
        try:
            with open(pj, encoding="utf-8") as fh:
                plan = json.load(fh)
            return {f: wcs_from_header_text(plan[str(f)]["wcs"]) for f in frames
                    if (plan.get(str(f)) or {}).get("wcs")}
        except (OSError, ValueError, KeyError):
            pass
    p = os.path.join(out_dir, "sky", "wcs.json")
    try:
        with open(p, encoding="utf-8") as fh:
            cache = json.load(fh)
    except (OSError, ValueError):
        return {}
    info = {}
    for f in frames:
        src = source_of(f)
        d = cache.get(os.path.abspath(src)) if src else None
        if d is not None:
            info[f] = dict(d)
        elif times and times.get(f):
            info[f] = dict(wcs=None, time=times[f], solved=False)
    if not any(d.get("solved") for d in info.values()):
        return {}
    return {f: w for f, w in fill_by_time(info).items() if w is not None}
