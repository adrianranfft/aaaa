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
import shutil
from datetime import datetime

import numpy as np

from aaaa_common import siril_cmds as C
from aaaa_common.imgops import read_fits, write_fits, as_cube, luminance

SIDEREAL_DEG_PER_S = 360.0 / 86164.0905
SEQ = "solve_"


# ----------------------------------------------------------------------------- WCS helpers

def wcs_from_header_text(text):
    from astropy.io import fits
    from astropy.wcs import WCS
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return WCS(fits.Header.fromstring(text, sep="\n"), naxis=2, relax=True)


def wcs_to_text(wcs):
    return wcs.to_header(relax=True).tostring(sep="\n")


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


def warp_crop(crop, x0, y0, wcs_f, wcs_ref, ref_shape, step=8):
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
    if not (np.all(np.isfinite(u)) and np.all(np.isfinite(v))):
        return None
    tx0, ty0 = max(0, int(math.floor(u.min())) - 1), max(0, int(math.floor(v.min())) - 1)
    tx1, ty1 = min(W, int(math.ceil(u.max())) + 2), min(H, int(math.ceil(v.max())) + 2)
    if tx1 <= tx0 or ty1 <= ty0:
        return None

    def inv(xs, ys):                     # reference pixel -> frame pixel
        ra, dec = wcs_ref.all_pix2world(xs, ys, 0)
        return wcs_f.all_world2pix(ra, dec, 0, quiet=True)
    fx, fy = _grid_map(inv, tx0, ty0, tx1, ty1, step)
    cx, cy = fx - x0, fy - y0
    out = np.stack([ndimage.map_coordinates(crop[c], [cy, cx], order=1, mode="constant", cval=0.0)
                    for c in range(Cn)])
    return out, tx0, ty0


def build_sky_master(trails, wcs_of, ref_image, ref_wcs, out_path, header=None, log=print, crop_dir=None):
    """
    Max-combine the selected trail crops, warped into the reference geometry, over the reference image.
    wcs_of: frame -> WCS or None. -> (out_path, skipped trails)
    """
    from ssss import meteors as M
    bg = as_cube(np.asarray(ref_image, np.float32))
    H, W = bg.shape[1:]
    acc = np.zeros_like(bg)
    used, skipped = 0, []
    for t in [t for t in trails if t.selected and t.extra.get("crop")]:
        wf = wcs_of(t.frame)
        if wf is None:
            skipped.append(t)
            continue
        crop, x0, y0, _shape = M._load_crop(t, crop_dir)
        h, w = crop.shape[1:]
        mask = M.trail_mask(M._shifted(t, x0, y0), (h, w))
        part = np.where(mask[None], np.clip(crop, 0, None), 0)
        if part.shape[0] != acc.shape[0]:
            part = np.repeat(part[:1], acc.shape[0], axis=0) if part.shape[0] == 1 else part[:acc.shape[0]]
        res = warp_crop(part, x0, y0, wf, ref_wcs, (H, W))
        if res is None:
            skipped.append(t)
            continue
        data, tx0, ty0 = res
        hh, ww = data.shape[1:]
        np.maximum(acc[:, ty0:ty0 + hh, tx0:tx0 + ww], data[:, :H - ty0, :W - tx0],
                   out=acc[:, ty0:ty0 + hh, tx0:tx0 + ww])
        used += 1
    master = bg + acc
    hdr = header
    if hdr is None:
        hdr = ref_wcs.to_header(relax=True)
    write_fits(out_path, master if master.shape[0] > 1 else master[0], hdr)
    log(f"Meteor-Master (registriert): {used} Spuren -> {out_path}"
        + (f" – {len(skipped)} ohne Ausrichtung übersprungen" if skipped else ""))
    return out_path, skipped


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


def fill_by_time(info):
    """Frames without a solve get the time-shifted WCS of the nearest solved frame. -> {frame: WCS}"""
    out = {}
    solved = {f: d for f, d in info.items() if d.get("wcs") and d.get("solved", True)}
    for f, d in info.items():
        if f in solved:
            out[f] = wcs_from_header_text(d["wcs"])
            continue
        t = parse_time(d.get("time"))
        cands = [(abs((parse_time(s["time"]) - t).total_seconds()), g) for g, s in solved.items()
                 if t and parse_time(s.get("time"))]
        if not cands:
            out[f] = None
            continue
        dt_abs, g = min(cands)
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


class SkySolver:
    """Plate-solves frames through Siril with a per-frame cache in sky_dir/wcs.json."""

    def __init__(self, runner, sky_dir, log=print, progress=None):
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

    def _save(self):
        tmp = self.cache_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.cache, fh)
        os.replace(tmp, self.cache_path)

    def _cached(self, src):
        d = self.cache.get(os.path.abspath(src))
        return d if d and d.get("stamp") == _stamp(src) else None

    def solve(self, sources, keep=None):
        """
        sources: {frame: path (RAW or FITS)}. keep: frame whose solved image is kept as sky_ref.fit.
        -> {frame: dict(wcs text or None, stars, time, solved)}; only uncached frames are solved.
        """
        from aaaa_common.siril_adapter import Cancelled, find_output
        todo = {f: s for f, s in sources.items() if self._cached(s) is None}
        if todo:
            self.log(f"Plate-Solve: {len(todo)} Bild(er), {len(sources) - len(todo)} aus dem Speicher")
        work = os.path.join(self.dir, "work")
        shutil.rmtree(work, ignore_errors=True)
        in_dir, conv = os.path.join(work, "in"), os.path.join(work, "conv")
        os.makedirs(in_dir)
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
                self.progress(f"Plate-Solve {k + 1}/{len(conv_of)}", k / max(1, len(conv_of)))
                src = todo[f]
                rec = dict(stamp=_stamp(src), wcs=None, stars=0, time="", solved=False)
                try:
                    data, hdr = read_fits(path)
                    rec["time"] = str(hdr.get("DATE-OBS", "") or "")
                    rec["stars"] = _count_stars(data)
                    focal, pix = hdr.get("FOCALLEN"), hdr.get("XPIXSZ")
                    out = os.path.join(work, f"solved_{f:05d}")
                    self.r.run(C.load(path))
                    self.r.run(C.platesolve_blind(order=3, focal_mm=focal, pixel_um=pix),
                               f"{os.path.basename(src)} gelöst")
                    self.r.run(C.save(out))
                    sp = find_output(out)
                    if sp and os.path.getsize(sp) > 0:
                        _d, sh = read_fits(sp)
                        if "CRVAL1" in sh and "CTYPE1" in sh:
                            from astropy.wcs import WCS
                            import warnings
                            with warnings.catch_warnings():
                                warnings.simplefilter("ignore")
                                rec["wcs"] = wcs_to_text(WCS(sh, naxis=2, relax=True))
                            rec["solved"] = True
                            if f == keep:
                                shutil.copyfile(sp, os.path.join(self.dir, "sky_ref.fit"))
                except Cancelled:
                    raise
                except Exception as e:  # noqa: BLE001 – one unsolvable frame does not stop the others
                    self.log(f"  {os.path.basename(src)}: nicht gelöst ({e})")
                if not rec["solved"]:
                    self.log(f"  {os.path.basename(src)}: kein Plate-Solve")
                self.cache[os.path.abspath(src)] = rec
                self._save()
        finally:
            shutil.rmtree(work, ignore_errors=True)
        return {f: self._cached(s) for f, s in sources.items()}

    def reference_image(self, frame, src):
        """Solved image of the reference frame (sky_ref.fit, created by solving it again if missing)."""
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
        from astropy.wcs import WCS
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return data, WCS(hdr, naxis=2, relax=True)


def _link(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def sky_master(trails, source_of, runner, out_dir, out_path, log=print, progress=None, ref_frame=None,
               ref_source=None):
    """
    Whole registered-master flow: solve the hit frames (cached), choose the reference (or use ref_frame /
    ref_source), fill unsolved frames by sidereal time shift, warp and combine.
    -> (out_path, info dict per frame, skipped trails, reference frame)
    """
    sel_frames = sorted({t.frame for t in trails if t.selected and t.extra.get("crop")})
    if not sel_frames:
        raise RuntimeError("Keine ausgewählten Spuren mit Ausschnitt")
    solver = SkySolver(runner, os.path.join(out_dir, "sky"), log, progress)
    sources = {f: source_of(f) for f in sel_frames if source_of(f)}
    info = solver.solve(sources)
    times = {t.frame: t.time for t in trails}
    for f, d in info.items():
        if d is not None and not d.get("time"):
            d["time"] = times.get(f, "")
    info = {f: d for f, d in info.items() if d is not None}
    if ref_source:
        ref_frame = ref_frame if ref_frame is not None else -1
        rsrc = ref_source
    else:
        if ref_frame is None:
            ref_frame = pick_reference(info)
        if ref_frame is None:
            raise RuntimeError("Kein Trefferbild ließ sich lösen – registrierter Master nicht möglich")
        rsrc = source_of(ref_frame)
    log(f"Referenzbild: {os.path.basename(rsrc)}")
    ref_img, ref_wcs = solver.reference_image(ref_frame, rsrc)
    if ref_img is None:
        raise RuntimeError(f"Referenzbild {os.path.basename(rsrc)} ließ sich nicht lösen")
    wcs = fill_by_time(info)
    for f, d in sorted(info.items()):
        if not d.get("solved") and wcs.get(f) is not None:
            log(f"  Bild {f + 1}: über die Zeit vom gelösten Bild {d['derived_from'] + 1} ausgerichtet")
    out, skipped = build_sky_master(trails, lambda f: wcs.get(f), ref_img, ref_wcs, out_path, log=log)
    for t in skipped:
        log(f"  übersprungen: {t.file} (Spur #{t.id}) – nicht ausrichtbar")
    return out, info, skipped, ref_frame


def frame_wcs_map(out_dir, source_of, frames, times=None):
    """WCS per frame from the solve cache (with time fill) for the radiant assignment. -> {frame: WCS}"""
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
