"""
Meteor detection and meteor master (core without GUI, testable without Siril).

Procedure per panel or image series:
  1. Reference image: stack of the panel (or median of the registered images)
  2. per image: difference image − reference (luminance), stars and foreground masked out
  3. Trails: connected, elongated areas above the threshold (principal axis analysis)
  4. Classes: meteor · satellite · aircraft · uncertain; with WCS assignment to the radiant
  5. Meteor master: trails of the selected hits from the difference image (background already
     subtracted) combined by maximum into one image – in registered form, with the panel's WCS
"""

from __future__ import annotations

import csv
import json
import math
import os
from dataclasses import dataclass, asdict, field

import numpy as np

from aaaa_common.imgops import read_fits, write_fits, as_cube, luminance, mad

# radiants of the major showers (RA, Dec in degrees)
SHOWERS = {
    "Geminiden": (112.0, 33.0), "Perseiden": (48.0, 58.0), "Quadrantiden": (230.0, 49.0),
    "Leoniden": (152.0, 22.0), "Orioniden": (95.0, 16.0), "Lyriden": (272.0, 33.0),
    "Eta-Aquariiden": (338.0, -1.0), "Ursiden": (217.0, 76.0), "Tauriden (Süd)": (52.0, 15.0),
}
CLASSES = ("meteor", "satellit", "flugzeug", "unsicher")


@dataclass
class Params:
    sigma: float = 5.0          # threshold in multiples of the noise in the difference image
    min_length: float = 25.0    # minimum length (px)
    min_elong: float = 6.0      # length / width
    star_level: float = 8.0     # mask bright stars in the reference image (σ) – registration residues
    edge_margin: float = 0.02   # share of the image size that counts as border
    radiant_tol: float = 8.0    # max. distance great circle–radiant (degrees)
    shower: str = "Geminiden"
    strip_rows: int = 256       # rows per strip for the median (memory)
    width_factor: float = 5.0  # max. trail width = 1 + width_factor × star FWHM
    max_width: float = 0.0      # manual max. trail width (px); 0 = from the FWHM
    min_length_deg: float = 0.0  # minimum length in degrees (needs the plate scale); 0 = off
    bg_block: int = 0           # block size of the background removal (px); 0 = automatic
    fwhm: float = 0.0           # star FWHM (px); 0 = measure on the reference image
    scale: float = 0.0          # plate scale (arcsec/px); 0 = unknown


@dataclass
class Limits:
    """Effective pixel limits of a detection run (derived from Params, FWHM and plate scale)."""
    min_length: float
    max_width: float            # math.inf = no width limit
    bg_block: int
    erode: int
    tophat: int = 0             # window of the top-hat filter (px); 0 = off

    def describe(self):
        w = "–" if math.isinf(self.max_width) else f"{self.max_width:.1f}"
        th = f" · Top-Hat {self.tophat} px" if self.tophat else ""
        return (f"Mindestlänge {self.min_length:.0f} px · max. Breite {w} px · Hintergrund-Block "
                f"{self.bg_block} px{th}")


def limits(p: Params) -> Limits:
    if p.max_width > 0:
        mw = float(p.max_width)
    elif p.fwhm > 0 and p.width_factor > 0:
        mw = 1.0 + p.width_factor * p.fwhm
    else:
        mw = math.inf
    ml = float(p.min_length)
    if p.min_length_deg > 0 and p.scale > 0:
        ml = p.min_length_deg * 3600.0 / p.scale
    if p.bg_block > 0:
        blk = int(p.bg_block)
    else:
        blk = 128 if math.isinf(mw) else max(64, int(16 * mw))
    er = 3 if math.isinf(mw) else int(max(3, min(50, 2 * mw)))
    th = 0 if math.isinf(mw) else int(max(9, math.ceil(2.5 * mw)))
    return Limits(ml, mw, blk, er, th)


# =============================================================================
# plate scale and star FWHM
# =============================================================================

def plate_scale(fits_path=None, raw_path=None):
    """
    Plate scale in arcsec/px. Order: FITS header (XPIXSZ × XBINNING, FOCALLEN) -> camera_info of the RAW
    (EXIF focal plane resolution / sensor table / 35 mm equivalent) with the EXIF focal length.
    -> (scale, source); (0.0, "") if unknown.
    """
    pix = focal = 0.0
    src = ""
    width = 0
    if fits_path:
        try:
            from astropy.io import fits
            h = fits.getheader(fits_path)
            focal = float(h.get("FOCALLEN", 0) or 0)
            width = int(h.get("NAXIS1", 0) or 0)
            if h.get("XPIXSZ"):
                pix = float(h["XPIXSZ"]) * float(h.get("XBINNING", 1) or 1)
                src = "FITS"
        except Exception:  # noqa: BLE001
            pass
    if raw_path and (not pix or not focal):
        from aaaa_common.exif import camera_info, read_exif
        if not focal:
            focal = float(read_exif(raw_path).get("focal_mm", 0) or 0)
        if not pix:
            ci = camera_info(raw_path)
            if ci.get("pixel_um"):
                pix, src = float(ci["pixel_um"]), ci.get("pixel_source") or "EXIF"
                # FITS after convert can be smaller than the RAW size used for the pixel size – ignore
            width = width or ci.get("width", 0)
    if pix > 0 and focal > 0:
        return 206.265 * pix / focal, src
    return 0.0, ""


def fwhm_from_seq(seq_path):
    """Median star FWHM (px) from the registration lines (R...) of a Siril .seq file; 0 if none."""
    vals = []
    try:
        with open(seq_path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if len(line) > 1 and line[0] == "R" and line[1].isdigit():
                    parts = line.split()
                    try:
                        v = float(parts[1])
                    except (IndexError, ValueError):
                        continue
                    if v > 0:
                        vals.append(v)
    except OSError:
        return 0.0
    return float(np.median(vals)) if vals else 0.0


def _gauss_minor_sigma(patch, dx, dy, bg, amp):
    """Fit amp·exp(-½ rᵀ Σ⁻¹ r) + c to a star patch; -> minor-axis sigma (px) or None."""
    from scipy.optimize import least_squares
    x, y, z = dx.ravel().astype(float), dy.ravel().astype(float), patch.ravel().astype(float)

    def model(q):
        a, cx, cy, lx, ly, rho, c = q
        sx, sy = math.exp(lx), math.exp(ly)
        rx, ry = (x - cx) / sx, (y - cy) / sy
        r = math.tanh(rho)
        return a * np.exp(-0.5 * (rx * rx - 2 * r * rx * ry + ry * ry) / (1 - r * r)) + c
    q0 = [amp, 0.0, 0.0, 0.0, 0.0, 0.0, bg]
    try:
        q = least_squares(lambda q: model(q) - z, q0, method="lm", max_nfev=200).x
    except (ValueError, FloatingPointError):
        return None
    a, cx, cy, lx, ly, rho, _c = q
    if a <= 0 or abs(cx) > 2 or abs(cy) > 2:
        return None
    sx, sy, r = math.exp(lx), math.exp(ly), math.tanh(rho)
    cov = np.array([[sx * sx, r * sx * sy], [r * sx * sy, sy * sy]])
    ev = float(np.linalg.eigvalsh(cov)[0])
    return math.sqrt(ev) if ev > 0 else None


def measure_fwhm(lum, max_stars=200):
    """
    Median star FWHM (px) from second moments of bright, non-saturated stars; 0 if no stars.
    Uses the minor axis, so stars slightly trailed by the sky rotation (fixed tripod) give the same value as
    round stars – a trail's width is measured across it, too.
    """
    from aaaa_common.stars import detect_stars, background
    lum = np.nan_to_num(np.asarray(lum, np.float32))
    st = detect_stars(lum, snr=10.0, max_stars=max_stars)
    if len(st["x"]) < 5:
        return 0.0
    res = lum - background(lum)
    H, W = res.shape

    def run(half):
        d = np.arange(-half, half + 1)
        dy, dx = np.meshgrid(d, d, indexing="ij")
        ring = np.maximum(abs(dx), abs(dy)) == half
        out = []
        sx, sy = np.asarray(st["x"], float), np.asarray(st["y"], float)
        for x, y in zip(sx, sy):
            xi, yi = int(round(x)), int(round(y))
            if xi < half or yi < half or xi >= W - half or yi >= H - half:
                continue
            # a neighbour inside the window distorts the moments: skip blended stars
            near = (np.abs(sx - x) <= half + 2) & (np.abs(sy - y) <= half + 2)
            if near.sum() > 1:
                continue
            patch = res[yi - half:yi + half + 1, xi - half:xi + half + 1]
            # Elliptical 2D Gaussian with a constant offset, fitted per star (like Siril's star fit). The
            # offset absorbs the local sky, so a bright sky (clouds, moon) does not widen the result; plain
            # moments of the clipped patch ran to the window size there (~17 px in the Z 7II night).
            bg = float(np.median(patch[ring]))
            noise = mad(patch[ring]) or 1e-6
            amp0 = float(patch[half, half]) - bg
            if amp0 < 10 * noise:
                continue
            s = _gauss_minor_sigma(patch, dx, dy, bg, amp0)
            if s is not None and 0.3 < s < half / 2.0:
                out.append(2.3548 * s)
        return float(np.median(out)) if out else 0.0
    f = run(7)
    if f > 5.0:          # defocused / large stars: wider window, still bounded
        f = run(min(12, int(math.ceil(2.5 * f))))
    return f


@dataclass
class Trail:
    frame: int
    file: str
    time: str
    x0: float
    y0: float
    x1: float
    y1: float
    length: float
    width: float
    flux: float
    peak: float
    cls: str = "unsicher"
    shower: str = ""
    radiant_dist: float = -1.0
    selected: bool = True
    note: str = ""
    segments: int = 1
    id: int = 0
    extra: dict = field(default_factory=dict)


# =============================================================================
# reference image
# =============================================================================

def _open_unscaled(path):
    """Open memory-mapped without astropy scaling (integer FITS from Siril carry BZERO, which
    blocks memmap). -> (hdulist, data, bscale, bzero); scaling is applied per strip by the caller."""
    from astropy.io import fits
    hd = fits.open(path, memmap=True, do_not_scale_image_data=True)
    hdu = next(h for h in hd if h.data is not None)
    return hd, hdu.data, float(hdu.header.get("BSCALE", 1.0)), float(hdu.header.get("BZERO", 0.0))


def _median_rows(opened, y, y1, min_cover):
    import warnings
    d0 = opened[0][1]
    C = d0.shape[0] if d0.ndim == 3 else 1
    out = np.zeros((C, y1 - y, d0.shape[-1]), np.float32)
    for c in range(C):
        stack = np.stack([np.asarray(d[c, y:y1] if d.ndim == 3 else d[y:y1], np.float32) * bs + bz
                          for _hd, d, bs, bz in opened])
        empty = stack == 0
        if empty.any():
            cover = (~empty).sum(axis=0)
            stack[empty] = np.nan
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                med = np.nanmedian(stack, axis=0)
            out[c] = np.where(cover >= min_cover, np.nan_to_num(med), 0)
        else:
            out[c] = np.median(stack, axis=0)
    return out


def median_strip(files, y, y1, min_cover=3):
    """Median of rows y..y1 over all files (opened for this strip only). -> (C, y1 − y, W)"""
    opened = [_open_unscaled(f) for f in files]
    try:
        return _median_rows(opened, y, y1, min(min_cover, len(files)))
    finally:
        for hd, *_ in opened:
            hd.close()


def median_reference(files, strip_rows=256, log=print, min_cover=3, pool=None):
    """
    Median per channel over all images, strip by strip (memory). -> (C, H, W)
    Pixels that are 0 (no data, e.g. registration borders) are ignored; where fewer than `min_cover`
    images have data, the reference is 0 (= invalid, see valid_mask).
    pool: optional process pool (ssss.parallel); strips are then computed by the workers.
    """
    opened = [_open_unscaled(f) for f in files]
    min_cover = min(min_cover, len(files))
    try:
        shape = opened[0][1].shape
        cube_shape = shape if len(shape) == 3 else (1,) + tuple(shape)
        C, H, W = cube_shape
        ref = np.zeros(cube_shape, np.float32)
        if pool is not None:
            # several strips are in memory at once: smaller strips keep the peak like the sequential run
            n = max(1, getattr(pool, "_max_workers", 1))
            strip_rows = max(16, strip_rows // n)
        strips = [(y, min(H, y + strip_rows)) for y in range(0, H, strip_rows)]
        if pool is not None:
            from ssss import parallel as P
            futs = [pool.submit(P.median_task, list(files), y, y1, min_cover) for y, y1 in strips]
            failed = 0
            for k, ((y, y1), fu) in enumerate(zip(strips, futs)):
                try:
                    ref[:, y:y1] = fu.result()
                except Exception:  # noqa: BLE001 – e.g. MemoryError in a worker: compute this strip here
                    failed += 1
                    ref[:, y:y1] = _median_rows(opened, y, y1, min_cover)
                log(f"  Median: Zeile {y1}/{H}") if k % 8 == 7 else None
            if failed:
                log(f"  Median: {failed} Streifen im Hauptprozess nachgerechnet (Worker-Fehler, z. B. Speicher)")
        else:
            for k, (y, y1) in enumerate(strips):
                ref[:, y:y1] = _median_rows(opened, y, y1, min_cover)
                log(f"  Median: Zeile {y1}/{H}") if k % 8 == 7 else None
    finally:
        for hd, *_ in opened:
            hd.close()
    return ref


# =============================================================================
# detection
# =============================================================================

def _components(mask, weight, p: Params, lim: Limits | None = None, stats=None):
    from scipy import ndimage
    lim = lim or limits(p)
    lab, n = ndimage.label(ndimage.binary_dilation(mask, iterations=1))
    out = []
    if n == 0:
        return out
    objs = ndimage.find_objects(lab)
    for k, sl in enumerate(objs, start=1):
        sub = lab[sl] == k
        if sub.sum() < 6:
            continue
        ys, xs = np.nonzero(sub)
        w = np.clip(weight[sl][sub], 0, None) + 1e-6
        ys = ys + sl[0].start
        xs = xs + sl[1].start
        mx, my = np.average(xs, weights=w), np.average(ys, weights=w)
        cov = np.cov(np.vstack([xs - mx, ys - my]), aweights=w)
        evals, evecs = np.linalg.eigh(cov)
        l2, l1 = max(evals[0], 1e-6), max(evals[1], 1e-6)
        v = evecs[:, 1]
        proj = (xs - mx) * v[0] + (ys - my) * v[1]
        length = float(proj.max() - proj.min()) + 1.0
        width = float(2.0 * math.sqrt(l2)) + 1.0
        if length < lim.min_length or length / width < p.min_elong:
            continue
        if width > lim.max_width:
            if stats is not None:
                stats["width"] = stats.get("width", 0) + 1
            continue
        a, b = proj.min(), proj.max()
        out.append(dict(x0=mx + a * v[0], y0=my + a * v[1], x1=mx + b * v[0], y1=my + b * v[1],
                        length=length, width=width, flux=float(w.sum()), peak=float(w.max()),
                        angle=math.degrees(math.atan2(v[1], v[0])) % 180.0, cx=mx, cy=my))
    return out


def _collinear(a, b, ang_tol=3.0, dist_tol=8.0):
    da = abs(a["angle"] - b["angle"])
    da = min(da, 180 - da)
    if da > ang_tol:
        return False
    t = math.radians(a["angle"])
    nx, ny = -math.sin(t), math.cos(t)
    return abs((b["cx"] - a["cx"]) * nx + (b["cy"] - a["cy"]) * ny) < dist_tol


def valid_mask(data, erode=0):
    """Pixels with data: finite in all channels and not zero in all channels (Siril fills registration
    borders with 0). Eroded by `erode` px so that the border itself does not show up. -> bool (H, W)"""
    from scipy import ndimage
    d = as_cube(np.asarray(data))
    v = np.all(np.isfinite(d), axis=0) & np.any(d != 0, axis=0)
    if erode > 0 and not v.all():
        v = ndimage.minimum_filter(v.astype(np.uint8), size=2 * int(erode) + 1).astype(bool)
    return v


def detect_frame(frame_lum, ref_lum, p: Params, sky=None, star_mask=None, noise=None, valid=None,
                 lim: Limits | None = None, stats=None):
    from scipy import ndimage
    from aaaa_common.stars import background
    lim = lim or limits(p)
    diff = frame_lum - ref_lum
    if valid is not None:
        diff = np.where(valid, diff, 0).astype(np.float32)
    # large-scale background (clouds, gradients) before thresholding
    if min(diff.shape) >= 2 * lim.bg_block:
        diff = diff - background(diff, lim.bg_block)
    s = noise or mad(diff[::4, ::4]) or 1e-6
    sm = ndimage.gaussian_filter(diff, 1.2)
    base = 0.0
    if lim.tophat:
        # white top-hat: removes structures wider than the window (cloud detail), keeps thin trails
        sm = sm - ndimage.grey_opening(sm, size=(lim.tophat, lim.tophat))
        base = float(np.median(sm[::4, ::4]))
    s_sm = mad(sm[::4, ::4]) or s
    sm = sm - base
    m = sm > p.sigma * s_sm
    if star_mask is not None:
        m &= ~star_mask
    if sky is not None:
        m &= sky
    if valid is not None:
        m &= valid
    comps = _components(m, sm / s_sm, p, lim, stats)
    # merge dashed trails (aircraft flashing lights)
    used = [False] * len(comps)
    merged = []
    for i, c in enumerate(comps):
        if used[i]:
            continue
        group = [c]
        used[i] = True
        for j in range(i + 1, len(comps)):
            if not used[j] and _collinear(c, comps[j]):
                group.append(comps[j])
                used[j] = True
        merged.append(group)
    return merged, diff


def star_mask_from(ref_lum, level):
    from scipy import ndimage
    bg = np.median(ref_lum[::4, ::4])
    s = mad(ref_lum[::4, ::4]) or 1e-6
    m = ref_lum > bg + level * s
    return ndimage.binary_dilation(m, iterations=3)


def classify(trails, shape, p: Params, wcs=None, border=0):
    """Assign classes. trails: list of Trail (all images). border: px excluded at the image edge."""
    H, W = shape
    mx, my = max(p.edge_margin * W, border + 5), max(p.edge_margin * H, border + 5)

    def at_edge(x, y):
        return x < mx or y < my or x > W - 1 - mx or y > H - 1 - my
    by_frame = {}
    for t in trails:
        by_frame.setdefault(t.frame, []).append(t)
    for t in trails:
        e0, e1 = at_edge(t.x0, t.y0), at_edge(t.x1, t.y1)
        neighbours = [o for f in (t.frame - 1, t.frame + 1) for o in by_frame.get(f, [])
                      if _collinear(_as_comp(t), _as_comp(o), 4.0, 25.0)]
        if not neighbours:
            # series with one missing frame in between (constant motion along the line)
            neighbours = [o for f in (t.frame - 2, t.frame + 2) for o in by_frame.get(f, [])
                          if _gap_series(t, o)]
        if t.segments >= 3:
            t.cls, t.note = "flugzeug", "gestrichelt (Blinklicht)"
        elif t.extra.get("periodic"):
            t.cls, t.note = "flugzeug", "periodische Helligkeit (Blinklicht)"
        elif neighbours or (e0 and e1 and t.length > 0.3 * math.hypot(W, H)):
            t.cls, t.note = "satellit", "quer durchs Bild" if not neighbours else "auch im Nachbarbild"
        elif not (e0 and e1):
            t.cls = "meteor"
        else:
            t.cls = "unsicher"
    assign_radiant(trails, p, wcs)
    return trails


def assign_radiant(trails, p: Params, wcs, set_class=True, classes=("meteor", "unsicher")):
    """
    Radiant distance and shower per trail. wcs: one WCS for all frames, or per frame (dict frame -> WCS,
    or callable frame -> WCS or None). set_class=False keeps the classes (and so the user's review).
    """
    if wcs is not None and p.shower in SHOWERS:
        wcs_of = wcs.get if isinstance(wcs, dict) else (wcs if callable(wcs) and not hasattr(wcs, "all_pix2world")
                                                        else (lambda _f: wcs))
        rra, rdec = SHOWERS[p.shower]
        rv = _unit(rra, rdec)
        for t in trails:
            if t.cls not in classes:
                continue
            w = wcs_of(t.frame)
            if w is None:
                continue
            try:
                ra, dec = w.all_pix2world([t.x0, t.x1], [t.y0, t.y1], 0)
            except Exception:  # noqa: BLE001
                continue
            a, b = _unit(ra[0], dec[0]), _unit(ra[1], dec[1])
            n = np.cross(a, b)
            nn = np.linalg.norm(n)
            if nn < 1e-12:
                continue
            dist = abs(math.degrees(math.asin(np.clip((n / nn) @ rv, -1, 1))))
            t.radiant_dist = dist
            # trail must point away from the radiant (both ends on the same side, not 'through' the radiant)
            da, db = (math.degrees(math.acos(np.clip(x @ rv, -1, 1))) for x in (a, b))
            if dist <= p.radiant_tol and abs(da - db) > 0.5 * math.degrees(math.acos(np.clip(a @ b, -1, 1))):
                t.shower = p.shower
                if set_class:
                    t.cls = "meteor"
            elif t.cls == "meteor":
                t.shower = "sporadisch"
    return trails


def _as_comp(t):
    return dict(angle=math.degrees(math.atan2(t.y1 - t.y0, t.x1 - t.x0)) % 180.0,
                cx=(t.x0 + t.x1) / 2, cy=(t.y0 + t.y1) / 2)


def _gap_series(t, o, lo=1.0, hi=4.0):
    """True if trail o (two frames away) continues t's line: collinear and shifted along it by about two
    trail lengths (a satellite moves roughly one trail length per frame)."""
    a, b = _as_comp(t), _as_comp(o)
    if not _collinear(a, b, 4.0, 25.0):
        return False
    th = math.radians(a["angle"])
    shift = abs((b["cx"] - a["cx"]) * math.cos(th) + (b["cy"] - a["cy"]) * math.sin(th))
    L = max(t.length, o.length, 1.0)
    return lo * L <= shift <= hi * L


def trail_profile(diff, t, half_width=1.5):
    """Brightness along the trail axis (1 sample per px; max over three parallel lines)."""
    from scipy import ndimage
    L = math.hypot(t.x1 - t.x0, t.y1 - t.y0)
    n = max(2, int(round(L)) + 1)
    xs, ys = np.linspace(t.x0, t.x1, n), np.linspace(t.y0, t.y1, n)
    nx, ny = (-(t.y1 - t.y0) / L, (t.x1 - t.x0) / L) if L > 0 else (0.0, 0.0)
    rows = [ndimage.map_coordinates(np.asarray(diff, np.float32), [ys + o * ny, xs + o * nx], order=1,
                                    mode="nearest") for o in (-half_width, 0.0, half_width)]
    return np.max(rows, axis=0)


def is_periodic(profile, min_period=10, max_period=200, min_cycles=3, min_corr=0.5, min_depth=0.25):
    """Blinking aircraft light: the profile repeats with a period of min..max px over >= min_cycles periods
    and the modulation is deep (std of the detrended profile >= min_depth × mean)."""
    p = np.asarray(profile, float)
    n = len(p)
    if n < min_cycles * min_period or p.mean() <= 0:
        return False
    k = np.arange(n)
    x = p - np.polyval(np.polyfit(k, p, 1), k)
    if x.std() < min_depth * p.mean():
        return False
    ac = np.correlate(x, x, "full")[n - 1:]
    ac = ac / (ac[0] or 1.0) * n / (n - k)          # unbiased: correct for the shrinking overlap
    hi = min(max_period, n // min_cycles)
    for lag in range(max(2, min_period), hi):
        if ac[lag] > min_corr and ac[lag] >= ac[lag - 1] and ac[lag] >= ac[lag + 1] \
                and ac[1:lag].min() < ac[lag] - 0.3:
            return True
    return False


def _unit(ra, dec):
    ra, dec = math.radians(ra), math.radians(dec)
    return np.array([math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)])


def frame_time(path):
    try:
        from astropy.io import fits
        h = fits.getheader(path)
        return str(h.get("DATE-OBS", "") or h.get("DATE", ""))
    except Exception:  # noqa: BLE001
        return ""


@dataclass
class Context:
    """Everything that is computed once per reference image."""
    p: Params
    lim: Limits
    ref: np.ndarray
    ref_lum: np.ndarray
    stars: np.ndarray
    ref_valid: np.ndarray
    stats: dict = field(default_factory=dict)


def prepare(ref, p: Params, seq_path=None, fits_path=None, raw_path=None, log=print):
    """Star mask, validity, FWHM, plate scale and effective limits for one reference image."""
    from dataclasses import replace
    p = replace(p)
    ref_lum = luminance(ref)
    if p.fwhm <= 0:
        f = fwhm_from_seq(seq_path) if seq_path else 0.0
        src = "Siril-Registrierung"
        if f <= 0:
            f, src = measure_fwhm(ref_lum), "Vergleichsbild"
        p.fwhm = f
        if f > 0:
            log(f"Stern-FWHM: {f:.2f} px ({src})")
        else:
            log("Stern-FWHM nicht messbar – keine Breitengrenze aus der FWHM")
    if p.scale <= 0 and (fits_path or raw_path):
        p.scale, src = plate_scale(fits_path, raw_path)
        if p.scale > 0:
            log(f"Abbildungsmaßstab: {p.scale:.1f}″/px ({src})")
    if p.min_length_deg > 0 and p.scale <= 0:
        log("Abbildungsmaßstab unbekannt – Mindestlänge in Grad ignoriert, Pixelwert gilt")
    lim = limits(p)
    log("Grenzen: " + lim.describe())
    stars = star_mask_from(ref_lum, p.star_level)
    return Context(p, lim, ref, ref_lum, stars, valid_mask(ref, 0))


def detect_files(files, ctx: Context, sky=None, frames=None, names=None, crop_dir=None, log=print,
                 progress=None, cancel=None, preview_dir=None, pool=None, ctx_dir=None):
    """
    Detect trails in registered frames against ctx.ref (no classification).
    frames: frame numbers for the Trail objects (default 0..n-1) · names: file names to report
    crop_dir: if set, a difference crop per trail is stored there (Trail.extra["crop"]).
    preview_dir: if set, a downscaled preview of every frame with trails is stored there
    (Trail.extra["preview"], ["preview_scale"]).
    pool: optional process pool (ssss.parallel) – frames are then detected on several cores; ctx_dir is the
    folder for the shared context arrays (default: a temporary folder).
    """
    frames = list(frames) if frames is not None else list(range(len(files)))
    names = [names[k] if names else os.path.basename(f) for k, f in enumerate(files)]
    if pool is not None and len(files) > 1:
        return _detect_files_pool(files, ctx, sky, frames, names, crop_dir, log, progress, cancel, preview_dir,
                                  pool, ctx_dir)
    trails = []
    for k, f in enumerate(files):
        if cancel is not None and cancel():
            break
        if progress:
            progress(f"Bild {k + 1}/{len(files)}", k / max(1, len(files)))
        trails += detect_one(f, frames[k], names[k], ctx, sky, crop_dir, preview_dir, log)
    return trails


def _detect_files_pool(files, ctx, sky, frames, names, crop_dir, log, progress, cancel, preview_dir, pool, ctx_dir):
    """detect_files on worker processes: one task per frame, results in frame order (same as sequential)."""
    import tempfile
    import shutil
    from ssss import parallel as P
    own_dir = ctx_dir is None
    ctx_dir = ctx_dir or tempfile.mkdtemp(prefix="ssss_ctx_")
    try:
        desc = P.dump_context(ctx, sky, ctx_dir)
        futs = [pool.submit(P.detect_task, desc, f, frames[k], names[k], crop_dir, preview_dir)
                for k, f in enumerate(files)]
        trails = []
        for k, fu in enumerate(futs):
            if cancel is not None and cancel():
                for o in futs:
                    o.cancel()
                break
            if progress:
                progress(f"Bild {k + 1}/{len(files)}", k / max(1, len(files)))
            try:
                ts, lines, stats = fu.result()
                for key, v in stats.items():
                    ctx.stats[key] = ctx.stats.get(key, 0) + v
            except Exception as e:  # noqa: BLE001 – worker failed (e.g. memory): detect this frame here
                lines = [f"  {names[k]}: Worker-Fehler ({type(e).__name__}) – im Hauptprozess wiederholt"]
                ts = detect_one(files[k], frames[k], names[k], ctx, sky, crop_dir, preview_dir, lines.append)
            for line in lines:
                log(line)
            trails += ts
        return trails
    finally:
        if own_dir:
            shutil.rmtree(ctx_dir, ignore_errors=True)


def detect_one(f, frame, name, ctx: Context, sky=None, crop_dir=None, preview_dir=None, log=print):
    """Detect the trails of one frame file (see detect_files). -> list of Trail"""
    data, _h = read_fits(f)
    valid = valid_mask(data, 0) & ctx.ref_valid
    if not valid.all():
        valid = valid_mask(valid.astype(np.float32), ctx.lim.erode)
    e = ctx.lim.erode                     # the outer image border itself never counts
    valid[:e], valid[-e:], valid[:, :e], valid[:, -e:] = False, False, False, False
    lum = luminance(data)
    groups, diff = detect_frame(lum, ctx.ref_lum, ctx.p, sky, ctx.stars, valid=valid,
                                lim=ctx.lim, stats=ctx.stats)
    prev = None
    if preview_dir and groups:
        pth = os.path.join(preview_dir, f"prev_f{frame:05d}.png")
        prev = (pth, save_preview(lum, pth))
    trails = []
    for j, g in enumerate(groups):
        pts = np.array([[c["x0"], c["y0"]] for c in g] + [[c["x1"], c["y1"]] for c in g])
        # end points of the merged trail along the main direction
        t0 = math.radians(g[0]["angle"])
        v = np.array([math.cos(t0), math.sin(t0)])
        pr = pts @ v
        a, b = pts[np.argmin(pr)], pts[np.argmax(pr)]
        t = Trail(frame, name, frame_time(f), float(a[0]), float(a[1]), float(b[0]),
                  float(b[1]), float(np.hypot(*(b - a))) + 1, max(c["width"] for c in g),
                  sum(c["flux"] for c in g), max(c["peak"] for c in g), segments=len(g))
        if len(g) < 3 and is_periodic(trail_profile(diff, t)):
            t.extra["periodic"] = True
        if prev:
            t.extra["preview"], t.extra["preview_scale"] = prev
        if crop_dir:
            t.extra["crop"] = save_trail_crop(t, data, ctx.ref, crop_dir, f"crop_f{frame:05d}_{j:03d}.fit")
        trails.append(t)
    if groups:
        log(f"  {name}: {len(groups)} Spur(en)")
    return trails


def finish(trails, shape, p: Params, wcs=None):
    """Classify, number and preselect trails of a whole series."""
    trails.sort(key=lambda t: (t.frame, t.x0, t.y0))
    classify(trails, shape, p, wcs, border=limits(p).erode)
    for i, t in enumerate(trails, start=1):
        t.id = i
        t.selected = t.cls == "meteor"
    return trails


def detect(files, ref=None, p: Params | None = None, sky=None, wcs=None, log=print, progress=None, seq_path=None,
           preview_dir=None, workers=1, cancel=None):
    """
    files: registered images (FITS) · ref: reference image (C,H,W) or None (median)
    sky: bool mask (H, W) sky or None · wcs: astropy WCS in the same geometry
    seq_path: Siril .seq of the registration (star FWHM), optional
    preview_dir: folder for the full-frame previews of frames with trails, optional
    workers: worker processes (0 = auto, 1 = sequential)
    -> (list of Trail, ref)
    """
    from ssss import parallel as P
    p = p or Params()
    n = P.worker_count(workers)
    pool = P.make_pool(n, log) if n > 1 and len(files) > 1 else None
    if pool is not None:
        log(f"Kerne: {n} Worker-Prozesse")
    try:
        if ref is None:
            log("Vergleichsbild: Median der Bilder …")
            ref = median_reference(files, p.strip_rows, log, pool=pool)
        ctx = prepare(ref, p, seq_path=seq_path, fits_path=files[0] if files else None, log=log)
        trails = detect_files(files, ctx, sky, log=log, progress=progress, preview_dir=preview_dir, pool=pool,
                              cancel=cancel)
    finally:
        P.shutdown(pool)
    if ctx.stats.get("width"):
        log(f"{ctx.stats['width']} Kandidaten wegen zu großer Breite verworfen")
    finish(trails, ctx.ref_lum.shape, ctx.p, wcs)
    return trails, ref


# =============================================================================
# meteor master
# =============================================================================

def trail_mask(t: Trail, shape, pad=None):
    from scipy import ndimage
    H, W = shape
    m = np.zeros((H, W), bool)
    n = int(max(2, t.length * 2))
    xs = np.clip(np.round(np.linspace(t.x0, t.x1, n)).astype(int), 0, W - 1)
    ys = np.clip(np.round(np.linspace(t.y0, t.y1, n)).astype(int), 0, H - 1)
    m[ys, xs] = True
    r = int(math.ceil(pad if pad is not None else max(3.0, 1.5 * t.width)))
    return ndimage.binary_dilation(m, iterations=r)


def build_master(files, trails, ref, out_path, header=None, log=print):
    """Combine selected trails from the difference images by maximum (registered form)."""
    sel = [t for t in trails if t.selected]
    ref3 = as_cube(ref)
    master = np.zeros_like(ref3)
    by_frame = {}
    for t in sel:
        by_frame.setdefault(t.frame, []).append(t)
    for k, ts in sorted(by_frame.items()):
        data, _h = read_fits(files[k])
        resid = as_cube(data) - ref3
        m = np.zeros(ref3.shape[1:], bool)
        for t in ts:
            m |= trail_mask(t, ref3.shape[1:])
        resid = np.where(m[None], np.clip(resid, 0, None), 0)
        np.maximum(master, resid, out=master)
    write_fits(out_path, master if ref.ndim == 3 else master[0], header)
    log(f"Meteor-Master: {len(sel)} Spuren aus {len(by_frame)} Bildern -> {out_path}")
    return out_path


def _crop_box(t: Trail, H, W, size=160):
    r = int(math.ceil(max(3.0, 1.5 * t.width)))
    half = int(max(size, t.length * 0.6 + 20, t.length / 2 + r + 4))
    cx, cy = (t.x0 + t.x1) / 2, (t.y0 + t.y1) / 2
    x0, x1 = int(max(0, math.floor(min(cx - half, min(t.x0, t.x1) - r - 4)))), \
        int(min(W, math.ceil(max(cx + half, max(t.x0, t.x1) + r + 5))))
    y0, y1 = int(max(0, math.floor(min(cy - half, min(t.y0, t.y1) - r - 4)))), \
        int(min(H, math.ceil(max(cy + half, max(t.y0, t.y1) + r + 5))))
    return x0, y0, x1, y1


def _shifted(t: Trail, dx, dy):
    from dataclasses import replace
    return replace(t, x0=t.x0 - dx, y0=t.y0 - dy, x1=t.x1 - dx, y1=t.y1 - dy, extra={})


def save_trail_crop(t: Trail, data, ref, out_dir, name):
    """Difference (frame − reference, all channels) around the trail as float32 FITS with its position."""
    from astropy.io import fits
    d3, r3 = as_cube(np.asarray(data, np.float32)), as_cube(np.asarray(ref, np.float32))
    C, H, W = d3.shape
    x0, y0, x1, y1 = _crop_box(t, H, W)
    crop = d3[:, y0:y1, x0:x1] - r3[:, y0:y1, x0:x1]
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, name)
    h = fits.Header()
    h["XOFF"], h["YOFF"], h["FULLW"], h["FULLH"], h["FULLC"] = x0, y0, W, H, C
    fits.PrimaryHDU(crop if C > 1 else crop[0], h).writeto(path, overwrite=True)
    return path


def _load_crop(t: Trail, crop_dir=None):
    path = t.extra.get("crop", "")
    if crop_dir and path and not os.path.isabs(path):
        path = os.path.join(crop_dir, path)
    data, h = read_fits(path)
    return as_cube(data), int(h["XOFF"]), int(h["YOFF"]), (int(h.get("FULLC", 1)), int(h["FULLH"]), int(h["FULLW"]))


def build_master_from_crops(trails, out_path, header=None, crop_dir=None, log=print):
    """Like build_master, but from the stored difference crops (no frames needed)."""
    sel = [t for t in trails if t.selected and t.extra.get("crop")]
    master = None
    for t in sel:
        crop, x0, y0, shape = _load_crop(t, crop_dir)
        if master is None:
            master = np.zeros(shape, np.float32)
        h, w = crop.shape[1:]
        m = trail_mask(_shifted(t, x0, y0), (h, w))
        part = np.where(m[None], np.clip(crop, 0, None), 0)
        np.maximum(master[:, y0:y0 + h, x0:x0 + w], part, out=master[:, y0:y0 + h, x0:x0 + w])
    if master is None:
        raise RuntimeError("Keine ausgewählten Spuren mit Ausschnitt")
    write_fits(out_path, master if master.shape[0] > 1 else master[0], header)
    log(f"Meteor-Master: {len(sel)} Spuren (aus Ausschnitten) -> {out_path}")
    return out_path


def cutout_from_crop(t: Trail, crop_dir=None):
    """Stretched difference cutout as uint8 (h, w) from the stored crop."""
    crop, _x0, _y0, _s = _load_crop(t, crop_dir)
    sub = luminance(crop)
    s = mad(sub) or 1e-6
    img = np.clip(sub / (8 * s), 0, 1) ** 0.6
    return (np.flipud(img) * 255).astype(np.uint8)


def link_or_copy(src, dst):
    """Hard link, copy as fallback. The source is never modified."""
    import shutil
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


MANIFEST = ".ssss_manifest.json"


def _read_manifest(dst_dir):
    try:
        with open(os.path.join(dst_dir, MANIFEST), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_manifest(dst_dir, man):
    tmp = os.path.join(dst_dir, MANIFEST + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(man, fh, indent=1)
    os.replace(tmp, os.path.join(dst_dir, MANIFEST))


def _stamp(path):
    st = os.stat(path)
    return dict(size=int(st.st_size), mtime=int(st.st_mtime))


def _wanted_frames(trails, source_of):
    want = {}
    for f in sorted({t.frame for t in trails if t.selected}):
        src = source_of(f)
        if src and os.path.isfile(src):
            want[os.path.basename(src)] = src
    return want


def _place(want, dst_dir, man):
    new = []
    for name, src in want.items():
        dst = os.path.join(dst_dir, name)
        if os.path.exists(dst):
            continue                      # already there (ours or the user's): never overwritten
        link_or_copy(src, dst)
        man[name] = dict(source=os.path.abspath(src), **_stamp(dst))
        new.append(dst)
    return new


def export_frames(trails, source_of, dst_dir, log=print):
    """
    Place the source image of every frame with a selected trail into dst_dir (hard link or copy).
    Add-only: existing files are neither removed nor overwritten; created files are recorded in the
    manifest (see sync_frames). source_of: frame -> path. -> list of newly placed paths
    """
    want = _wanted_frames(trails, source_of)
    os.makedirs(dst_dir, exist_ok=True)
    man = _read_manifest(dst_dir)
    new = _place(want, dst_dir, man)
    if new:
        _write_manifest(dst_dir, man)
    log(f"Meteor-Aufnahmen: {len(want)} Bilder in {dst_dir} ({len(new)} neu)")
    return new


def sync_frames(trails, source_of, dst_dir, log=print):
    """
    Make dst_dir hold the frames with selected trails. Adds like export_frames and removes files of
    frames that are no longer selected – but only files this tool created (listed in the manifest), that
    lie directly in dst_dir, are not the source file itself and still have the recorded size and time.
    Everything else (the user's own files, originals) is never touched. -> (added, removed)
    """
    want = _wanted_frames(trails, source_of)
    os.makedirs(dst_dir, exist_ok=True)
    man = _read_manifest(dst_dir)
    added = _place(want, dst_dir, man)
    removed, kept = [], []
    root = os.path.normcase(os.path.abspath(dst_dir))
    for name, rec in list(man.items()):
        if name in want:
            continue
        dst = os.path.join(dst_dir, name)
        if name != os.path.basename(name) or name.startswith(".") or \
                os.path.normcase(os.path.dirname(os.path.abspath(dst))) != root:
            kept.append(name)
            continue
        if not os.path.exists(dst):
            del man[name]
            continue
        src = rec.get("source", "") if isinstance(rec, dict) else ""
        same_src = src and os.path.normcase(os.path.abspath(src)) == os.path.normcase(os.path.abspath(dst))
        try:
            unchanged = isinstance(rec, dict) and _stamp(dst) == dict(size=rec.get("size"), mtime=rec.get("mtime"))
        except OSError:
            unchanged = False
        if same_src or not unchanged:
            kept.append(name)
            continue
        os.remove(dst)
        del man[name]
        removed.append(dst)
    _write_manifest(dst_dir, man)
    log(f"Meteor-Aufnahmen: {len(want)} Bilder in {dst_dir} ({len(added)} neu, {len(removed)} entfernt)"
        + (f" – {len(kept)} geänderte Datei(en) behalten" if kept else ""))
    return added, removed


def save_preview(data, path, width=2000):
    """Downscaled 8-bit preview (block mean, asinh stretch, rows flipped like the cutouts) as PNG.
    -> scale factor (full-resolution px per preview px)"""
    from PIL import Image
    lum = luminance(np.asarray(data, np.float32))
    H, W = lum.shape
    f = max(1, int(math.ceil(W / float(width))))
    h, w = H // f, W // f
    small = lum[:h * f, :w * f].reshape(h, f, w, f).mean(axis=(1, 3))
    lo, hi = np.percentile(small, [1.0, 99.9])
    x = np.clip((small - lo) / max(float(hi - lo), 1e-9), 0, 1)
    x = np.arcsinh(10 * x) / math.asinh(10)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.fromarray((np.flipud(x) * 255).astype(np.uint8)).save(path)
    return f


def save_csv(path, trails):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        keys = ["id", "frame", "file", "time", "cls", "shower", "selected", "x0", "y0", "x1", "y1", "length",
                "width", "flux", "peak", "radiant_dist", "segments", "note"]
        w.writerow(keys)
        for t in trails:
            d = asdict(t)
            w.writerow([f"{d[k]:.2f}" if isinstance(d[k], float) else d[k] for k in keys])


def cutout(files, ref, t: Trail, size=160):
    """Cutout around the trail (difference image, stretched) as uint8 (h, w)."""
    data, _h = read_fits(files[t.frame])
    diff = luminance(data) - luminance(ref)
    H, W = diff.shape
    cx, cy = (t.x0 + t.x1) / 2, (t.y0 + t.y1) / 2
    half = int(max(size, t.length * 0.6 + 20)) // 1
    x0, x1 = int(max(0, cx - half)), int(min(W, cx + half))
    y0, y1 = int(max(0, cy - half)), int(min(H, cy + half))
    sub = diff[y0:y1, x0:x1]
    s = mad(sub) or 1e-6
    img = np.clip(sub / (8 * s), 0, 1) ** 0.6
    return (np.flipud(img) * 255).astype(np.uint8)
