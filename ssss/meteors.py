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
CLASSES = ("meteor", "satellit", "flugzeug", "unsicher", "artefakt")


@dataclass
class Params:
    sigma: float = 5.0          # threshold in multiples of the noise in the difference image
    min_length: float = 25.0    # minimum length (px)
    min_elong: float = 6.0      # length / width
    star_level: float = 8.0     # mask bright stars in the reference image (σ) – registration residues
    edge_margin: float = 0.02   # share of the image size that counts as border
    radiant_tol: float = 5.0    # max. distance great circle–radiant (degrees)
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
    Plate scale in arcsec/px. The lens file (aaaa_lens.json) of the RAW or FITS folder wins; then FITS
    header (XPIXSZ × XBINNING, FOCALLEN) -> camera_info of the RAW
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
    from aaaa_common import lens_sidecar as LS
    for folder in dict.fromkeys(os.path.dirname(p) for p in (raw_path, fits_path) if p):
        s, lsrc = LS.scale_for(folder, pix)
        if s > 0:
            return s, lsrc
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
    blocks memmap). -> (hdulist, data, bscale, bzero); scaling is applied per strip by the caller.
    mode="denywrite" maps read-only (ACCESS_READ): astropy's default "readonly" maps copy-on-write,
    which on Windows commits the whole file size per open file and process -> MemoryError with many
    files and workers."""
    from astropy.io import fits
    hd = fits.open(path, mode="denywrite", memmap=True, do_not_scale_image_data=True)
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


def median_reference(files, strip_rows=256, log=print, min_cover=3, pool=None, budget=None, mem=None):
    """
    Median per channel over all images, strip by strip (memory). -> (C, H, W)
    Pixels that are 0 (no data, e.g. registration borders) are ignored; where fewer than `min_cover`
    images have data, the reference is 0 (= invalid, see valid_mask).
    pool: optional process pool (ssss.parallel); strips are then computed by the workers.
    budget: share of the free memory for the strips running at once (default ssss.parallel.DEFAULT_BUDGET);
    the strip height and the number of strips at once follow it. mem: optional parallel.MemWatch.
    """
    opened = [_open_unscaled(f) for f in files]
    min_cover = min(min_cover, len(files))
    try:
        shape = opened[0][1].shape
        cube_shape = shape if len(shape) == 3 else (1,) + tuple(shape)
        C, H, W = cube_shape
        ref = np.zeros(cube_shape, np.float32)
        if pool is not None:
            from ssss import parallel as P
            budget = P.DEFAULT_BUDGET if budget is None else budget
            n = max(1, getattr(pool, "_max_workers", 1))
            # several strips are in memory at once: rows per strip from the budget share of one worker
            avail = P.budget_bytes(budget)
            row_bytes = P.task_bytes("median", cube_shape, len(files), 1)
            fit_rows = int(avail // (n * row_bytes)) if avail is not None else strip_rows // n
            strip_rows = max(16, min(strip_rows, fit_rows))
            k, note = P.slots(pool, P.task_bytes("median", cube_shape, len(files), strip_rows), budget)
            if note:
                log(f"  Median: {note}")
        strips = [(y, min(H, y + strip_rows)) for y in range(0, H, strip_rows)]
        if pool is not None:
            failed = 0
            jobs = [(list(files), y, y1, min_cover) for y, y1 in strips]
            for kk, ((y, y1), fu) in enumerate(zip(strips, P.bounded(pool, P.median_task, jobs, k))):
                try:
                    ref[:, y:y1], peak = fu.result()
                    if mem is not None:
                        mem.worker(peak)
                except Exception:  # noqa: BLE001 – e.g. MemoryError in a worker: compute this strip here
                    failed += 1
                    ref[:, y:y1] = _median_rows(opened, y, y1, min_cover)
                if mem is not None:
                    mem.sample()
                log(f"  Median: Zeile {y1}/{H}") if kk % 8 == 7 else None
            if failed:
                log(f"  Median: {failed} Streifen im Hauptprozess nachgerechnet (Worker-Fehler, z. B. Speicher)")
        else:
            for kk, (y, y1) in enumerate(strips):
                ref[:, y:y1] = _median_rows(opened, y, y1, min_cover)
                log(f"  Median: Zeile {y1}/{H}") if kk % 8 == 7 else None
    finally:
        for hd, *_ in opened:
            hd.close()
    return ref


# =============================================================================
# detection
# =============================================================================

def _components(mask, weight, p: Params, lim: Limits | None = None, stats=None, scale=None):
    """Elongated connected components of mask. weight / scale (scale optional) weights the pixels; only the
    component pixels are divided, so no full-size weight array is needed."""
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
        w = weight[sl][sub]
        if scale is not None:
            w = w / scale
        w = np.clip(w, 0, None) + 1e-6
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
    v = np.isfinite(d[0])                 # channel by channel: no C × H × W temporaries
    nz = d[0] != 0
    for c in range(1, d.shape[0]):
        v &= np.isfinite(d[c])
        nz |= d[c] != 0
    v &= nz
    del nz
    if erode > 0 and not v.all():
        v = ndimage.minimum_filter(v.astype(np.uint8), size=2 * int(erode) + 1).astype(bool)
    return v


def detect_frame(frame_lum, ref_lum, p: Params, sky=None, star_mask=None, noise=None, valid=None,
                 lim: Limits | None = None, stats=None):
    from scipy import ndimage
    from aaaa_common.stars import background
    lim = lim or limits(p)
    diff = np.subtract(frame_lum, ref_lum, dtype=np.float32)
    if valid is not None:
        diff[~valid] = 0
    # large-scale background (clouds, gradients) before thresholding
    if min(diff.shape) >= 2 * lim.bg_block:
        diff -= background(diff, lim.bg_block)
    s = noise or mad(diff[::4, ::4]) or 1e-6
    sm = ndimage.gaussian_filter(diff, 1.2)
    base = 0.0
    if lim.tophat:
        # white top-hat: removes structures wider than the window (cloud detail), keeps thin trails
        sm -= ndimage.grey_opening(sm, size=(lim.tophat, lim.tophat))
        base = float(np.median(sm[::4, ::4]))
    s_sm = mad(sm[::4, ::4]) or s
    sm -= np.float32(base)
    m = sm > p.sigma * s_sm
    if star_mask is not None:
        m &= ~star_mask
    if sky is not None:
        m &= sky
    if valid is not None:
        m &= valid
    comps = _components(m, sm, p, lim, stats, scale=s_sm)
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


STAR_R_MIN, STAR_R_MAX = 3, 15     # px: dilation radius of the star halo (faint ... bright star, design D7)
STAR_CORE_R = 3                    # px: fixed dilation of the star mask used by the detection itself


def star_radius(ratio):
    """Mask radius (px) of a star whose peak is `ratio` times the mask level above the background."""
    r = STAR_R_MIN + 2.0 * math.log2(max(float(ratio), 1.0))
    return int(round(min(max(r, STAR_R_MIN), STAR_R_MAX)))


def star_core_mask(ref_lum, level):
    """Detection star mask: stars of the reference above `level`·noise, dilated by a fixed STAR_CORE_R px.
    Kept small on purpose: a wider mask cuts meteors that cross a dense star field into short pieces."""
    from scipy import ndimage
    bg = np.median(ref_lum[::4, ::4])
    s = mad(ref_lum[::4, ::4]) or 1e-6
    return ndimage.binary_dilation(ref_lum > bg + level * s, iterations=STAR_CORE_R)


def star_mask_from(ref_lum, level):
    """
    Star halo for the star-residue test (star_share): bright stars of the reference, each dilated by a radius
    growing with its peak brightness (r = clamp(3 + 2·log2(peak/level), 3, 15), design D7), so residues around
    bright stars count as near a star. Not used to mask the detection (see star_core_mask).
    One dilation pass per radius step: a star joins the growing mask when as many passes remain as its radius.
    """
    from scipy import ndimage
    bg = np.median(ref_lum[::4, ::4])
    s = mad(ref_lum[::4, ::4]) or 1e-6
    thr = level * s
    m = ref_lum > bg + thr
    lab, n = ndimage.label(m)
    if n == 0:
        return m
    peaks = np.asarray(ndimage.maximum(ref_lum, lab, index=np.arange(1, n + 1)), float) - bg
    radius = np.zeros(n + 1, np.int16)
    radius[1:] = [star_radius(pk / thr) for pk in peaks]
    rad_px = radius[lab]                       # radius per mask pixel, 0 outside
    out = np.zeros_like(m)
    for r in range(STAR_R_MAX, 0, -1):
        out |= rad_px == r
        out = ndimage.binary_dilation(out) if out.any() else out
    return out


def classify(trails, shape, p: Params, wcs=None, border=0, fp=None):
    """
    Assign classes (order of design D9, change ssss-false-positive-filters; drifting star residues right
    after the static test, change ssss-drifting-star-residues). trails: list of Trail (all
    images). border: px excluded at the image edge. fp: ssss.fp_filters.FilterParams (default values).
    Measures missing on a trail (older states) skip their rule. A confirmed meteor (key M) keeps its class.
    """
    from ssss import fp_filters as F
    fp = fp or F.FilterParams()
    H, W = shape
    mx, my = max(p.edge_margin * W, border + 5), max(p.edge_margin * H, border + 5)

    def at_edge(x, y):
        return x < mx or y < my or x > W - 1 - mx or y > H - 1 - my
    static = F.static_frames(trails, fp.static_radius)
    drift = F.drift_frames(trails, fp.drift_radius, fp.drift_window) if fp.drift_min > 0 else [0] * len(trails)
    double = F.double_lines(trails, fp)
    red_med = F.run_red_median(trails)
    levels = {}
    for t in trails:
        if t.extra.get("bg_level") is not None:
            levels.setdefault(t.frame, []).append(t.extra["bg_level"])
    flevel = {f: float(np.median(v)) for f, v in levels.items()}
    by_frame = {}
    for t, n in zip(trails, static):
        t.extra["static_frames"] = n
        if n < fp.static_min:                     # static artefacts are no neighbours
            by_frame.setdefault(t.frame, []).append(t)
    for i, t in enumerate(trails):
        x = t.extra
        n = x["static_frames"]
        x["frame_level"] = flevel.get(t.frame)
        x["drift_frames"] = drift[i]
        if x.get("confirmed"):
            continue
        e0, e1 = at_edge(t.x0, t.y0), at_edge(t.x1, t.y1)
        neighbours = [o for f in (t.frame - 1, t.frame + 1) for o in by_frame.get(f, [])
                      if F.continues_along_line(t, o, fp)]
        if not neighbours:
            # series with one missing frame in between (constant motion along the line)
            neighbours = [o for f in (t.frame - 2, t.frame + 2) for o in by_frame.get(f, [])
                          if _gap_series(t, o)]
        rs = x.get("red_share")
        red = red_med is not None and rs is not None and rs >= red_med + fp.red_offset
        strobe = x.get("peaks", 0) >= fp.strobe_min and (x.get("peak_cv") or math.inf) < fp.strobe_cv
        con = x.get("contrast")
        bright = x["frame_level"] is not None and x["frame_level"] >= fp.frame_level_max
        t.note = ""
        if n >= fp.static_min:
            t.cls, t.note = "artefakt", f"gleiche Stelle in {n} Bildern"
        elif (fp.drift_min > 0 and drift[i] >= fp.drift_min and t.length <= fp.drift_max_len
              and t.peak >= fp.drift_min_peak):
            t.cls, t.note = "artefakt", "Sternreste – wandert mit dem Himmel"
        elif con is not None and con < fp.contrast_min:
            t.cls, t.note = "artefakt", "unscharf (Wolke/Dunst)"
        elif (x.get("star_share") is not None and x.get("fill") is not None
              and x["star_share"] >= fp.star_share and x["fill"] < fp.fill_max):
            t.cls, t.note = "artefakt", "Sternreste"
        elif t.segments >= 3:
            t.cls, t.note = "flugzeug", "gestrichelt (Blinklicht)"
        elif x.get("periodic"):
            t.cls, t.note = "flugzeug", "periodische Helligkeit (Blinklicht)"
        elif i in double:
            t.cls, t.note = "flugzeug", "Doppellinie"
        elif red and (neighbours or strobe):
            t.cls, t.note = "flugzeug", "rot + " + ("Nachbarbild" if neighbours else "Blinklicht")
        elif neighbours or (e0 and e1 and t.length > 0.3 * math.hypot(W, H)):
            t.cls, t.note = "satellit", "quer durchs Bild" if not neighbours else "auch im Nachbarbild"
        elif not (e0 and e1) and not bright:
            t.cls = "meteor"
        elif not (e0 and e1):
            t.cls, t.note = "unsicher", "Bild aufgehellt"
        else:
            t.cls = "unsicher"
        if t.cls not in ("flugzeug", "artefakt"):
            if strobe:
                t.note = (t.note + "; " if t.note else "") + "Blinklicht?"
            if red:
                t.note = (t.note + "; " if t.note else "") + "rot – Flugzeug?"
    assign_radiant(trails, p, wcs, set_class=False)
    return trails


def trail_measures(cube, t, fp=None):
    """
    False-positive measures of one trail from its difference crop (change ssss-false-positive-filters):
    cube (C, h, w) frame − reference, t in crop coordinates. Same function in detection and fp_eval.
    -> dict for Trail.extra
    """
    from ssss import fp_filters as F
    fp = fp or F.FilterParams()
    lum = luminance(cube)
    noise = mad(lum) or 1e-6
    prof = trail_profile(lum, t)
    n, cv = F.strobe_peaks(prof, noise)
    con, side = F.line_contrast(lum, t, noise)
    return dict(neg_ratio=F.neg_ratio(lum, t, fp.edge_sigma, noise), red_share=F.red_share(cube, t),
                peaks=n, peak_cv=None if math.isinf(cv) else cv, fill=F.fill_factor(prof, noise),
                contrast=con, side_sigma=side, bg_level=F.background_level(lum, t, noise))


def radiant_geometry(t, w, radec):
    """Great circle of trail t (frame WCS w) against the radiant radec = (RA, Dec) in degrees.
    -> (distance of the great circle from the radiant in degrees, points away from the radiant) or None"""
    try:
        ra, dec = w.all_pix2world([t.x0, t.x1], [t.y0, t.y1], 0)
    except Exception:  # noqa: BLE001
        return None
    return _endpoint_geometry(ra, dec, radec)


def review_radiant(trails, p, enabled=False, wcs=None, *, info_only=False):
    """Keep sky endpoints in project data so changing shower needs no solver."""
    for t in trails:
        x = t.extra
        manual = x.get("manual_cls") or x.get("confirmed")
        if not info_only and x.pop("radiant_demoted", False) and not manual:
            t.cls = "meteor"
            t.selected = bool(x.get("picked") or not x.get("rejected"))
        w = wcs.get(t.frame) if isinstance(wcs, dict) else wcs
        if w is not None and getattr(w, "has_celestial", True):
            try:
                coords = np.asarray(w.all_pix2world([t.x0, t.x1], [t.y0, t.y1], 0))
                if coords.shape == (2, 2) and np.isfinite(coords).all():
                    x["sky_endpoints"] = coords.tolist()
            except Exception:
                pass  # An invalid projection must not discard an earlier solution.
        if "sky_endpoints" not in x:
            continue
        t.shower, t.radiant_dist = "", -1.0
        if p.shower not in SHOWERS:
            continue
        g = _endpoint_geometry(*x["sky_endpoints"], SHOWERS[p.shower])
        if g is None:
            continue
        t.radiant_dist, away = g
        if away and t.radiant_dist <= p.radiant_tol:
            t.shower = p.shower
        else:
            t.shower = "sporadisch" if t.cls == "meteor" else ""
            if enabled and not info_only and t.cls == "meteor" and not manual:
                if not t.selected:
                    x["rejected"] = True
                x["radiant_demoted"] = True
                t.cls = "unsicher"
                t.selected = bool(x.get("picked"))


def _endpoint_geometry(ra, dec, radec):
    rv = _unit(*radec)
    a, b = _unit(ra[0], dec[0]), _unit(ra[1], dec[1])
    n = np.cross(a, b)
    nn = np.linalg.norm(n)
    if nn < 1e-12 or not np.all(np.isfinite(n)):
        return None
    dist = abs(math.degrees(math.asin(np.clip((n / nn) @ rv, -1, 1))))
    # trail must point away from the radiant (both ends on the same side, not 'through' the radiant)
    da, db = (math.degrees(math.acos(np.clip(x @ rv, -1, 1))) for x in (a, b))
    away = abs(da - db) > 0.5 * math.degrees(math.acos(np.clip(a @ b, -1, 1)))
    return dist, away


def on_radiant(t, p: Params, w):
    """True if trail t (frame WCS w, None = unknown) belongs to the shower p.shower within p.radiant_tol."""
    if w is None or p.shower not in SHOWERS:
        return False
    g = radiant_geometry(t, w, SHOWERS[p.shower])
    return g is not None and g[0] <= p.radiant_tol and g[1]


def filter_shower(trails, p: Params, wcs_of):
    """Selected trails split for the shower filter of the master (change ssss-workflow-steps).
    wcs_of: frame -> WCS or None. -> (shower trails, off-radiant trails, trails without WCS)"""
    keep, off, nowcs = [], [], []
    for t in trails:
        if not t.selected:
            continue
        w = wcs_of(t.frame)
        if w is None:
            nowcs.append(t)
        elif on_radiant(t, p, w):
            keep.append(t)
        else:
            off.append(t)
    return keep, off, nowcs


def master_suffix(shower):
    """File-safe shower name for the file name of a filtered master: 'Tauriden (Süd)' -> 'Tauriden_Sued'."""
    import re
    s = shower.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("Ä", "Ae").replace(
        "Ö", "Oe").replace("Ü", "Ue").replace("ß", "ss")
    return re.sub(r"_+", "_", re.sub(r"[^A-Za-z0-9-]", "_", s)).strip("_")


def master_stem(user, run_name, mode, shower="", filt=False):
    """File stem of a meteor master (change ssss-workflow-steps): the cleaned name the user gave, or the
    automatic <run>_meteor_master_<mode>[_<shower>]. -> stem without extension"""
    import re
    u = (user or "").strip()
    u = re.sub(r"\.(fits?|fts|tiff?)$", "", u, flags=re.I)
    u = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", u).rstrip(" .")
    if u:
        return u
    return f"{run_name}_meteor_master_{mode}" + (("_" + master_suffix(shower)) if filt and shower else "")


def assign_radiant(trails, p: Params, wcs, set_class=True, classes=("meteor", "unsicher")):
    """
    Radiant distance and shower per trail. wcs: one WCS for all frames, or per frame (dict frame -> WCS,
    or callable frame -> WCS or None). set_class=False keeps the classes (and so the user's review).
    """
    if wcs is not None and p.shower in SHOWERS:
        wcs_of = wcs.get if isinstance(wcs, dict) else (wcs if callable(wcs) and not hasattr(wcs, "all_pix2world")
                                                        else (lambda _f: wcs))
        radec = SHOWERS[p.shower]
        for t in trails:
            if t.cls not in classes:
                continue
            may_set_cls = set_class and not t.extra.get("confirmed")   # a confirmed meteor is the user's decision
            w = wcs_of(t.frame)
            if w is None:
                continue
            g = radiant_geometry(t, w, radec)
            if g is None:
                continue
            dist, away = g
            t.radiant_dist = dist
            if dist <= p.radiant_tol and away:
                t.shower = p.shower
                if may_set_cls:
                    t.cls = "meteor"
            elif t.cls == "meteor":
                t.shower = "sporadisch"
            elif t.shower == p.shower:          # stale membership from an earlier run with other settings
                t.shower = ""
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
    has_stars: bool = True      # reference has stars (False: median of unregistered frames, star_share skipped)
    star_halo: np.ndarray | None = None   # brightness-scaled star mask for star_share (None: use stars)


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
    stars = star_core_mask(ref_lum, p.star_level)
    halo = star_mask_from(ref_lum, p.star_level)
    return Context(p, lim, ref, ref_lum, stars, valid_mask(ref, 0), has_stars=bool(stars.any()), star_halo=halo)


def detect_files(files, ctx: Context, sky=None, frames=None, names=None, crop_dir=None, log=print,
                 progress=None, cancel=None, preview_dir=None, pool=None, ctx_dir=None, budget=None, mem=None,
                 patterns=None):
    """
    Detect trails in registered frames against ctx.ref (no classification).
    patterns: optional dict, filled with the star pattern of every frame (frame number -> star_pattern).
    frames: frame numbers for the Trail objects (default 0..n-1) · names: file names to report
    crop_dir: if set, a difference crop per trail is stored there (Trail.extra["crop"]).
    preview_dir: if set, a downscaled preview of every frame with trails is stored there
    (Trail.extra["preview"], ["preview_scale"]).
    pool: optional process pool (ssss.parallel) – frames are then detected on several cores; ctx_dir is the
    folder for the shared context arrays (default: a temporary folder). With a pool, ctx.ref, ref_lum, stars
    and ref_valid are memory-mapped from ctx_dir afterwards (call release_context before deleting ctx_dir).
    budget: share of the free memory for the frames detected at once · mem: optional parallel.MemWatch.
    """
    frames = list(frames) if frames is not None else list(range(len(files)))
    names = [names[k] if names else os.path.basename(f) for k, f in enumerate(files)]
    if pool is not None and len(files) > 1:
        return _detect_files_pool(files, ctx, sky, frames, names, crop_dir, log, progress, cancel, preview_dir,
                                  pool, ctx_dir, budget, mem, patterns)
    trails = []
    for k, f in enumerate(files):
        if cancel is not None and cancel():
            break
        if progress:
            progress(f"Bild {k + 1}/{len(files)}", k / max(1, len(files)))
        trails += detect_one(f, frames[k], names[k], ctx, sky, crop_dir, preview_dir, log, patterns)
    return trails


def _detect_files_pool(files, ctx, sky, frames, names, crop_dir, log, progress, cancel, preview_dir, pool, ctx_dir,
                       budget=None, mem=None, patterns=None):
    """detect_files on worker processes: one task per frame, results in frame order (same as sequential).
    At most as many frames run at once as fit into budget × free memory."""
    import tempfile
    import shutil
    from ssss import parallel as P
    budget = P.DEFAULT_BUDGET if budget is None else budget
    own_dir = ctx_dir is None
    ctx_dir = ctx_dir or tempfile.mkdtemp(prefix="ssss_ctx_")
    try:
        desc = P.dump_context(ctx, sky, ctx_dir)
        map_context(ctx, desc)                     # the main process reads the context from disk from now on
        k, note = P.slots(pool, P.task_bytes("detect", ctx.ref.shape), budget)
        if note:
            log(f"  Erkennung: {note}")
        jobs = [(desc, f, frames[i], names[i], crop_dir, preview_dir, patterns is not None)
                for i, f in enumerate(files)]
        gen = P.bounded(pool, P.detect_task, jobs, k)
        trails = []
        try:
            for i, fu in enumerate(gen):
                if cancel is not None and cancel():
                    break
                if progress:
                    progress(f"Bild {i + 1}/{len(files)}", i / max(1, len(files)))
                try:
                    ts, lines, stats, peak, pat = fu.result()
                    if patterns is not None and pat is not None:
                        patterns[frames[i]] = pat
                    for key, v in stats.items():
                        ctx.stats[key] = ctx.stats.get(key, 0) + v
                    if mem is not None:
                        mem.worker(peak)
                except Exception as e:  # noqa: BLE001 – worker failed (e.g. memory): detect this frame here
                    lines = [f"  {names[i]}: Worker-Fehler ({type(e).__name__}) – im Hauptprozess wiederholt"]
                    ts = detect_one(files[i], frames[i], names[i], ctx, sky, crop_dir, preview_dir, lines.append,
                                    patterns)
                if mem is not None:
                    mem.sample()
                for line in lines:
                    log(line)
                trails += ts
        finally:
            gen.close()                            # cancel: no further frames are submitted
        return trails
    finally:
        if own_dir:
            release_context(ctx, keep=True)        # the caller still owns ctx: back into memory
            shutil.rmtree(ctx_dir, ignore_errors=True)


def map_context(ctx, desc):
    """Replace the large arrays of ctx by read-only memory maps of the files written by parallel.dump_context."""
    for key in ("ref", "ref_lum", "stars", "ref_valid"):
        path = desc["paths"].get(key)
        if path:
            setattr(ctx, key, np.load(path, mmap_mode="r"))


def release_context(ctx, keep=False):
    """Drop memory-mapped context arrays (Windows cannot delete files that are still mapped).
    keep=True loads them back into memory instead of dropping them."""
    import gc
    for key in ("ref", "ref_lum", "stars", "ref_valid"):
        a = getattr(ctx, key, None)
        if isinstance(a, np.memmap):
            setattr(ctx, key, np.array(a) if keep else None)
    gc.collect()


PATTERN_BIN = 4           # star pattern: luminance binning
PATTERN_STARS = 60        # star pattern: brightest stars kept


def star_pattern(lum, time=""):
    """
    Star pattern of a frame for the setup check (ssss.solve_plan): brightest stars of the 4×4-binned luminance in
    full-resolution pixels. -> dict(time, n, x, y)
    """
    from aaaa_common.stars import detect_stars
    b = PATTERN_BIN
    h, w = (lum.shape[0] // b) * b, (lum.shape[1] // b) * b
    small = np.asarray(lum[:h, :w], np.float32).reshape(h // b, b, w // b, b).mean(axis=(1, 3))
    try:
        st = detect_stars(small, snr=8.0)
        x, y, fl = np.asarray(st["x"], float), np.asarray(st["y"], float), np.asarray(st["flux"], float)
    except Exception:  # noqa: BLE001 – no stars measurable (cloud, foreground)
        x = y = fl = np.zeros(0)
    o = np.argsort(fl)[::-1][:PATTERN_STARS]
    from ssss.clear_sky import measure as clear_measure
    try:
        cs = clear_measure(small)                  # change ssss-clear-sky
    except Exception:  # noqa: BLE001 – never let the measurement break detection
        cs = {}
    return dict(time=time, n=int(len(x)), x=[round(float(v) * b + (b - 1) / 2, 1) for v in x[o]],
                y=[round(float(v) * b + (b - 1) / 2, 1) for v in y[o]],
                **{k: cs[k] for k in ("clear", "tiles") if k in cs})


def detect_one(f, frame, name, ctx: Context, sky=None, crop_dir=None, preview_dir=None, log=print, patterns=None):
    """Detect the trails of one frame file (see detect_files). patterns: optional dict, gets
    patterns[frame] = star_pattern of the frame. -> list of Trail"""
    data, _h = read_fits(f)
    valid = valid_mask(data, 0) & ctx.ref_valid
    if not valid.all():
        valid = valid_mask(valid.astype(np.float32), ctx.lim.erode)
    e = ctx.lim.erode                     # the outer image border itself never counts
    valid[:e], valid[-e:], valid[:, :e], valid[:, -e:] = False, False, False, False
    lum = luminance(data)
    if patterns is not None:
        patterns[frame] = star_pattern(lum, str(_h.get("DATE-OBS", "") or _h.get("DATE", "") or ""))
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
        cube, cx0, cy0 = diff_crop(t, data, ctx.ref)
        try:
            tc = _shifted(t, cx0, cy0)
            t.extra.update(trail_measures(cube, tc))
            if ctx.has_stars and ctx.stars is not None:
                from ssss import fp_filters as F
                h, w = cube.shape[-2:]
                halo = ctx.star_halo if ctx.star_halo is not None else ctx.stars
                ss = F.star_share(luminance(cube), tc, halo[cy0:cy0 + h, cx0:cx0 + w],
                                  2.0 * ctx.p.fwhm if ctx.p.fwhm > 0 else 2.0)
                if ss is not None:
                    t.extra["star_share"] = ss
        except (ValueError, IndexError):          # degenerate crop: rules for missing measures are skipped
            pass
        if patterns is not None and (patterns.get(frame) or {}).get("clear") is not None:
            t.extra["clear"] = patterns[frame]["clear"]          # change ssss-clear-sky
        if crop_dir:
            t.extra["crop"] = save_trail_crop(t, data, ctx.ref, crop_dir, f"crop_f{frame:05d}_{j:03d}.fit",
                                              cube=(cube, cx0, cy0))
        trails.append(t)
    if groups:
        log(f"  {name}: {len(groups)} Spur(en)")
    return trails


def classify_level(trails, shape, p: Params, level="normal", wcs=None, border=None):
    """
    Classify with a strictness level (change ssss-strictness-levels, design D2), anchored at "normal":
    "normal" is the plain classification with the default thresholds. A stricter level may only take more
    trails out of the class meteor (a trail "normal" sorted out keeps that class); a milder level may only
    keep more (a meteor of "normal" stays a meteor). The rules interact, so thresholds alone would not
    guarantee this order. -> trails
    """
    from ssss import fp_filters as F
    border = limits(p).erode if border is None else border
    level = F.level_name(level)
    classify(trails, shape, p, wcs, border=border, fp=F.params_for("normal"))
    if level == "normal":
        return trails
    anchor = [(t.cls, t.note) for t in trails]
    classify(trails, shape, p, wcs, border=border, fp=F.params_for(level))
    stricter = F.LEVEL_NAMES.index(level) > F.LEVEL_NAMES.index("normal")
    for t, (c, n) in zip(trails, anchor):
        if t.extra.get("confirmed"):
            continue
        if (c != "meteor") if stricter else (c == "meteor" and t.cls != "meteor"):
            t.cls, t.note = c, n
    return trails


def reclassify(trails, shape, p: Params, level="normal", wcs=None):
    """
    Re-classify a reviewed project with a strictness level without a new detection (design D3/D4).
    Review decisions stay: confirmed trails and manual classes keep their class, rejected trails are never
    selected, trails picked by hand stay selected. Older projects: a deselected, unconfirmed meteor-class
    trail counts as rejected. -> number of trails whose class changed
    """
    for t in trails:
        x = t.extra
        if t.cls == "meteor" and not t.selected and not x.get("confirmed"):
            x["rejected"] = True
    manual = {i: (t.cls, t.note) for i, t in enumerate(trails) if t.extra.get("manual_cls")}
    before = [t.cls for t in trails]
    classify_level(trails, shape, p, level, wcs)
    for i, (c, n) in manual.items():
        trails[i].cls, trails[i].note = c, n
    for t in trails:
        x = t.extra
        t.selected = bool(x.get("confirmed") or x.get("picked")
                          or (t.cls == "meteor" and not x.get("rejected")))
    return sum(1 for t, c in zip(trails, before) if t.cls != c)


def finish(trails, shape, p: Params, wcs=None, level="normal"):
    """Classify (with the strictness level), number and preselect trails of a whole series."""
    trails.sort(key=lambda t: (t.frame, t.x0, t.y0))
    classify_level(trails, shape, p, level, wcs)
    for i, t in enumerate(trails, start=1):
        t.id = i
        t.selected = t.cls == "meteor" or bool(t.extra.get("confirmed"))
    return trails


def detect(files, ref=None, p: Params | None = None, sky=None, wcs=None, log=print, progress=None, seq_path=None,
           preview_dir=None, workers=1, cancel=None, mem_budget=None, level="normal"):
    """
    files: registered images (FITS) · ref: reference image (C,H,W) or None (median)
    sky: bool mask (H, W) sky or None · wcs: astropy WCS in the same geometry
    seq_path: Siril .seq of the registration (star FWHM), optional
    preview_dir: folder for the full-frame previews of frames with trails, optional
    workers: worker processes (0 = auto, 1 = sequential)
    mem_budget: share of the free memory for parallel work (default ssss.parallel.DEFAULT_BUDGET)
    -> (list of Trail, ref)
    """
    import shutil
    import tempfile
    from ssss import parallel as P
    p = p or Params()
    budget = P.DEFAULT_BUDGET if mem_budget is None else mem_budget
    n = P.worker_count(workers, budget=budget)
    pool = P.make_pool(n, log) if n > 1 and len(files) > 1 else None
    if pool is not None:
        log(f"Kerne: {n} Worker-Prozesse")
    mem = P.MemWatch()
    ctx_dir = tempfile.mkdtemp(prefix="ssss_ctx_") if pool is not None else None
    try:
        if ref is None:
            log("Vergleichsbild: Median der Bilder …")
            ref = median_reference(files, p.strip_rows, log, pool=pool, budget=budget, mem=mem)
        ctx = prepare(ref, p, seq_path=seq_path, fits_path=files[0] if files else None, log=log)
        shape = ctx.ref_lum.shape
        trails = detect_files(files, ctx, sky, log=log, progress=progress, preview_dir=preview_dir, pool=pool,
                              cancel=cancel, ctx_dir=ctx_dir, budget=budget, mem=mem)
    finally:
        P.shutdown(pool)
        if ctx_dir:
            if "ctx" in locals():
                release_context(ctx)
            shutil.rmtree(ctx_dir, ignore_errors=True)
    if ctx.stats.get("width"):
        log(f"{ctx.stats['width']} Kandidaten wegen zu großer Breite verworfen")
    log(mem.report())
    finish(trails, shape, ctx.p, wcs, level=level)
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


def build_master(files, trails, ref, out_path, header=None, log=print, scales=None):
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
        if scales:
            resid *= scales.get(k, 1.)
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


def diff_crop(t: Trail, data, ref):
    """Difference (frame − reference, all channels) around the trail. -> (cube, x offset, y offset)"""
    d3, r3 = as_cube(np.asarray(data, np.float32)), as_cube(np.asarray(ref, np.float32))
    _C, H, W = d3.shape
    x0, y0, x1, y1 = _crop_box(t, H, W)
    return d3[:, y0:y1, x0:x1] - r3[:, y0:y1, x0:x1], x0, y0


def save_trail_crop(t: Trail, data, ref, out_dir, name, cube=None):
    """Difference (frame − reference, all channels) around the trail as float32 FITS with its position.
    cube: result of diff_crop if already computed."""
    from astropy.io import fits
    crop, x0, y0 = cube if cube is not None else diff_crop(t, data, ref)
    C = crop.shape[0]
    H, W = as_cube(np.asarray(data)).shape[1:]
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


def build_master_from_crops(trails, out_path, header=None, crop_dir=None, log=print, scales=None):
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
        if scales:
            part *= scales.get(t.frame, 1.)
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


def fresh_dir(path):
    """
    Empty working folder at path. rmtree may leave the folder (or locked files) behind on Windows, e.g. while
    Siril still has it as its working directory; then the folder is reused and its leftovers are removed
    one by one (best effort). -> path
    """
    import shutil
    shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path, exist_ok=True)
    for name in os.listdir(path):
        p = os.path.join(path, name)
        try:
            shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.remove(p)
        except OSError:
            pass
    return path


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
        w.writerow(keys + ["bestaetigt"] + list(CSV_MEASURES))
        for t in trails:
            d = asdict(t)
            w.writerow([f"{d[k]:.2f}" if isinstance(d[k], float) else d[k] for k in keys]
                       + [bool(t.extra.get("confirmed"))]
                       + [_csv_val(t.extra.get(k)) for k in CSV_MEASURES])


CSV_MEASURES = ("static_frames", "contrast", "frame_level", "neg_ratio", "red_share", "peaks", "fill",
                "star_share", "clear")


def _csv_val(v):
    """Measure for the CSV: empty when missing (older runs)."""
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return ""
    return f"{v:.3f}" if isinstance(v, float) else v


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
