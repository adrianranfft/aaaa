"""
False-positive measures and rules for SSSS (core without GUI, testable without Siril).

All measures work on one trail and either the difference image of its frame or the stored difference
crop (frame − reference, see meteors.save_trail_crop); the position tests work on the trail geometry of a
whole run. The thresholds live in FilterParams, NOT in meteors.Params: they only change the classification,
so they must not be part of the RAW-batch run fingerprint (a changed fingerprint discards the work folder).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from aaaa_common.imgops import as_cube, luminance, mad


@dataclass
class FilterParams:
    static_radius: float = 30.0    # px: "same place" tolerance (perpendicular / centre distance)
    static_min: int = 3            # other frames at the same place -> artefact (2 lost 3 meteors, D10)
    drift_radius: float = 60.0     # px: drifting star residue – centre distance to a trail of another frame ...
    drift_window: int = 30         # ... within ± this many frames ...
    drift_min: int = 2             # ... in at least this many other frames -> artefact (0 = rule off)
    drift_max_len: float = 60.0    # px: only trails up to this length (residues are short) ...
    drift_min_peak: float = 30.0   # ... and at least this bright (peak; residues of bright stars, faint meteors stay)
    along_base: float = 25.0       # px: neighbour-frame tolerance off the extended line ...
    along_slope: float = 0.05      # ... growing with the distance along the line (≈ tan 3°)
    along_angle: float = 4.0       # degrees: max. angle difference for a continuation
    strobe_min: int = 3            # regular peaks needed for strobes
    strobe_cv: float = 0.3         # max. coefficient of variation of the peak spacings
    red_offset: float = 0.25       # red share above the run median that counts as red
    star_share: float = 0.5        # star-residue test: share of trail pixels near reference stars ...
    fill_max: float = 0.5          # ... and fill factor below this value
    edge_sigma: float = 3.0        # σ cut for the edge measure (neg_ratio)
    contrast_min: float = 0.5      # line sharpness below this -> artefact "unscharf" (D11)
    frame_level_max: float = 2.0   # median background level of the frame's crops (noise units) -> "Bild aufgehellt"
    double_angle: float = 3.0      # degrees: double line (two parallel trails side by side) ...
    double_dist: float = 20.0      # ... centre distance perpendicular to the line at most max(this, 4·width)
    ground_max: float = 0.5        # share of the axis outside the sky mask from which a trail is foreground
    sky_min: float = 0.2           # sky mask ignored when the sky covers less of the frame


LEVEL_NAMES = ("vorsichtig", "normal", "streng")          # mild -> strict (change ssss-strictness-levels)
LEVELS = {                                                 # measured: design of ssss-strictness-levels
    "vorsichtig": FilterParams(drift_min_peak=60.0, static_min=4, contrast_min=0.4),
    "normal": FilterParams(),
    "streng": FilterParams(drift_min_peak=20.0, drift_max_len=100.0, drift_window=60, contrast_min=0.7),
}


def params_for(level):
    """FilterParams of a strictness level; unknown or missing -> "normal"."""
    return LEVELS.get(level or "normal", LEVELS["normal"])


def level_name(level):
    return level if level in LEVELS else "normal"


# =============================================================================
# geometry helpers
# =============================================================================

def _centre(t):
    return (t.x0 + t.x1) / 2.0, (t.y0 + t.y1) / 2.0


def _unit(t):
    dx, dy = t.x1 - t.x0, t.y1 - t.y0
    L = math.hypot(dx, dy)
    return (dx / L, dy / L) if L > 0 else (1.0, 0.0)


def _angle(t):
    return math.degrees(math.atan2(t.y1 - t.y0, t.x1 - t.x0)) % 180.0


def _angle_diff(a, b):
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def _line_coords(shape, t):
    """Perpendicular distance to the (infinite) trail line and position u along the segment (0..1 inside)."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = t.x1 - t.x0, t.y1 - t.y0
    L2 = max(dx * dx + dy * dy, 1e-9)
    u = ((xx - t.x0) * dx + (yy - t.y0) * dy) / L2
    return np.abs(-(xx - t.x0) * dy + (yy - t.y0) * dx) / math.sqrt(L2), u


def segment_distance_map(shape, t):
    """Distance of every pixel (h, w) to the trail segment t (in the coordinates of that array)."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ax, ay = t.x0, t.y0
    dx, dy = t.x1 - t.x0, t.y1 - t.y0
    L2 = dx * dx + dy * dy
    if L2 <= 0:
        return np.hypot(xx - ax, yy - ay)
    u = np.clip(((xx - ax) * dx + (yy - ay) * dy) / L2, 0.0, 1.0)
    return np.hypot(xx - ax - u * dx, yy - ay - u * dy)


# =============================================================================
# per-trail measures
# =============================================================================

def neg_ratio(diff, t, edge_sigma=3.0, noise=None):
    """
    Edge measure: Σ negative / Σ positive flux of the smoothed difference in a band of ±(3·width + 3) px
    around the trail, only values beyond ±edge_sigma·noise. A shifted edge (horizon, tree) gives a bright
    band next to a dark band (ratio clearly > 0), light from a moving object gives ≈ 0.
    diff: 2-D difference image (or crop) in the coordinates of t. -> float or None
    """
    from scipy import ndimage
    d = np.asarray(diff, np.float32)
    s = noise or mad(d) or 1e-6
    sm = ndimage.gaussian_filter(d, 1.2)
    s_sm = mad(sm) or s
    band = segment_distance_map(d.shape, t) <= 3.0 * max(1.0, t.width) + 3.0
    v = sm[band]
    pos = v[v > edge_sigma * s_sm].sum()
    neg = -v[v < -edge_sigma * s_sm].sum()
    if pos <= 0:
        return None
    return float(neg / pos)


def red_share(cube, t, sigma=3.0):
    """R / (R+G+B) of the positive flux on the trail (pixels within 1.5·width of the axis and above
    sigma·noise in the smoothed luminance). cube: (C, h, w) difference in the coordinates of t.
    -> float, or None for mono data or no signal"""
    from scipy import ndimage
    c = as_cube(np.asarray(cube, np.float32))
    if c.shape[0] < 3:
        return None
    lum = ndimage.gaussian_filter(luminance(c), 1.2)
    s = mad(lum) or 1e-6
    m = (segment_distance_map(lum.shape, t) <= 1.5 * max(1.0, t.width)) & (lum > sigma * s)
    if not m.any():
        return None
    rgb = [float(np.clip(c[k][m], 0, None).sum()) for k in range(3)]
    tot = sum(rgb)
    return rgb[0] / tot if tot > 0 else None


def line_contrast(lum, t, noise=None):
    """
    Line sharpness (D11): core = median of the smoothed difference within max(1, width/2) of the axis,
    side = median in the band 2·w + 3 … 4·w + 8 px from the axis (both only beside the segment, not beyond
    its ends). A meteor is a narrow line on a dark difference (side ≈ 0, contrast ≈ 1); a thin cloud or haze
    band is about as bright beside the axis (contrast ≈ 0). lum: 2-D difference (or crop) in t's coordinates.
    -> (contrast, side level in noise units), (None, None) if the band is empty
    """
    from scipy import ndimage
    d = np.asarray(lum, np.float32)
    s = noise or mad(d) or 1e-6
    sm = ndimage.gaussian_filter(d, 1.0)
    dist, u = _line_coords(d.shape, t)
    inside = (u >= 0.0) & (u <= 1.0)
    w = max(1.0, float(t.width))
    core = sm[inside & (dist <= max(1.0, w / 2.0))]
    side = sm[inside & (dist >= 2.0 * w + 3.0) & (dist <= 4.0 * w + 8.0)]
    if core.size == 0 or side.size == 0:
        return None, None
    c, b = float(np.median(core)), float(np.median(side))
    return (float((c - b) / c) if c > 0 else 0.0), b / s


def background_level(lum, t, noise=None):
    """Median of the difference away from the trail (> 4·w + 8 px) in noise units: high in a frame that
    is brighter as a whole (offline proxy for frame_level, D12). -> float or None"""
    d = np.asarray(lum, np.float32)
    s = noise or mad(d) or 1e-6
    far = segment_distance_map(d.shape, t) > 4.0 * max(1.0, float(t.width)) + 8.0
    return float(np.median(d[far])) / s if far.any() else None


def frame_level(diff, valid=None, step=4, noise=None):
    """Median of a frame's difference image in noise units (D12); every `step`-th row/column."""
    d = np.asarray(diff, np.float32)[::step, ::step]
    v = d[valid[::step, ::step]] if valid is not None else d.ravel()
    v = v[np.isfinite(v)]
    if v.size == 0:
        return 0.0
    s = noise or mad(v) or 1e-6
    return float(np.median(v)) / s


def strobe_peaks(profile, noise, min_dist=5):
    """
    Local peaks of the brightness profile along the trail (above median + max(3·MAD, 2·noise), at least
    min_dist px apart). -> (number of peaks, coefficient of variation of their spacings; inf if < 3 peaks)
    """
    p = np.asarray(profile, float)
    if len(p) < 3:
        return 0, math.inf
    thr = float(np.median(p)) + max(3.0 * (mad(p) or 0.0), 2.0 * float(noise or 0.0))
    cand = [i for i in range(1, len(p) - 1) if p[i] > thr and p[i] >= p[i - 1] and p[i] >= p[i + 1]]
    peaks = []
    for i in sorted(cand, key=lambda k: -p[k]):           # strongest first, suppress close neighbours
        if all(abs(i - j) >= min_dist for j in peaks):
            peaks.append(i)
    peaks.sort()
    if len(peaks) < 3:
        return len(peaks), math.inf
    gaps = np.diff(peaks).astype(float)
    return len(peaks), float(gaps.std() / gaps.mean())


def is_strobe(profile, noise, fp: FilterParams):
    n, cv = strobe_peaks(profile, noise)
    return n >= fp.strobe_min and cv < fp.strobe_cv


def star_share(lum, t, stars, grow, noise=None, k=3.0):
    """
    Share of the trail's above-threshold pixels (within max(1.5, width) of the segment, above k·noise) that lie
    in the star mask of the reference grown by `grow` px (design D7: 2·FWHM). lum, stars: same crop, t in crop
    coordinates. -> float, or None if the trail has no pixel above the threshold.
    """
    from scipy import ndimage
    lum = np.asarray(lum, np.float32)
    noise = float(noise or mad(lum) or 1e-6)
    near = segment_distance_map(lum.shape, t) <= max(1.5, float(t.width))
    px = near & (lum > k * noise)
    if not px.any():
        return None
    st = np.asarray(stars, bool)
    if grow > 0 and st.any():
        st = ndimage.binary_dilation(st, iterations=int(round(grow)))
    return float(st[px].mean())


def fill_factor(profile, noise, k=3.0):
    """Share of the samples along the trail axis above k·noise (a meteor fills its line, residues don't)."""
    p = np.asarray(profile, float)
    if len(p) == 0:
        return 0.0
    return float((p > k * float(noise or 1e-6)).mean())


# =============================================================================
# position tests over a whole run
# =============================================================================

def static_frames(trails, radius=30.0):
    """
    For every trail the number of OTHER frames (adjacent ones included) that hold a trail at the same
    place: the other centre is within `radius` of this trail's line and at most half the longer trail
    away along it, or the centres are within `radius` (tested in both directions). A satellite or aircraft
    that moved on along its line is not at the same place. -> list[int] in the order of trails
    """
    n = len(trails)
    if n == 0:
        return []
    cx = np.array([(t.x0 + t.x1) / 2 for t in trails])
    cy = np.array([(t.y0 + t.y1) / 2 for t in trails])
    L = np.array([max(1.0, math.hypot(t.x1 - t.x0, t.y1 - t.y0)) for t in trails])
    u = np.array([_unit(t) for t in trails])
    fr = np.array([t.frame for t in trails])
    out = []
    for i in range(n):
        dx, dy = cx - cx[i], cy - cy[i]
        half = 0.5 * np.maximum(L, L[i])
        # along this trail's line
        al = np.abs(dx * u[i, 0] + dy * u[i, 1])
        pe = np.abs(-dx * u[i, 1] + dy * u[i, 0])
        same = (pe <= radius) & (al <= half)
        # along the other trail's line
        al2 = np.abs(dx * u[:, 0] + dy * u[:, 1])
        pe2 = np.abs(-dx * u[:, 1] + dy * u[:, 0])
        same |= (pe2 <= radius) & (al2 <= half)
        same |= np.hypot(dx, dy) <= radius
        same &= fr != fr[i]
        out.append(int(len(np.unique(fr[same]))))
    return out


def drift_frames(trails, radius=60.0, window=30):
    """
    Drifting star residues (change ssss-drifting-star-residues): for every trail the number of OTHER frames
    within ±window frames that hold a trail (any class) whose centre lies within `radius` of this trail's
    centre. Residues of bright star groups move with the sky, so they are not at a fixed image position,
    but they stay close for some minutes. -> list[int] in the order of trails
    """
    n = len(trails)
    if n == 0:
        return []
    cell = max(1.0, float(radius))
    grid = {}
    cen = [_centre(t) for t in trails]
    for i, (x, y) in enumerate(cen):
        grid.setdefault((int(x // cell), int(y // cell)), []).append(i)
    out = []
    r2 = radius * radius
    for i, (x, y) in enumerate(cen):
        fi, gx, gy = trails[i].frame, int(x // cell), int(y // cell)
        frames = set()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in grid.get((gx + dx, gy + dy), ()):
                    fj = trails[j].frame
                    if fj == fi or abs(fj - fi) > window:
                        continue
                    ox, oy = cen[j]
                    if (ox - x) ** 2 + (oy - y) ** 2 < r2:
                        frames.add(fj)
        out.append(len(frames))
    return out


def continues_along_line(a, b, fp: FilterParams | None = None):
    """True if trail b lies on the extended line of trail a: angle within fp.along_angle and b's centre
    within max(along_base, along_slope · d) of a's line, d = along-line distance of the centres."""
    fp = fp or FilterParams()
    if _angle_diff(_angle(a), _angle(b)) > fp.along_angle:
        return False
    (ax, ay), (bx, by) = _centre(a), _centre(b)
    ux, uy = _unit(a)
    d = abs((bx - ax) * ux + (by - ay) * uy)
    perp = abs(-(bx - ax) * uy + (by - ay) * ux)
    return perp <= max(fp.along_base, fp.along_slope * d)


def double_lines(trails, fp: FilterParams | None = None):
    """
    Double line (D13): two trails of the same frame, parallel within fp.double_angle, side by side (centre
    distance perpendicular to the line > 2 px and ≤ max(fp.double_dist, 4·width)) and overlapping along the
    line (offset ≤ ½·max(L)). -> set of indices into trails
    """
    fp = fp or FilterParams()
    by_frame = {}
    for i, t in enumerate(trails):
        by_frame.setdefault(t.frame, []).append(i)
    out = set()
    for idx in by_frame.values():
        for k, i in enumerate(idx):
            a = trails[i]
            (ax, ay), (ux, uy) = _centre(a), _unit(a)
            la = math.hypot(a.x1 - a.x0, a.y1 - a.y0)
            for j in idx[k + 1:]:
                b = trails[j]
                if _angle_diff(_angle(a), _angle(b)) > fp.double_angle:
                    continue
                bx, by = _centre(b)
                along = abs((bx - ax) * ux + (by - ay) * uy)
                perp = abs(-(bx - ax) * uy + (by - ay) * ux)
                lb = math.hypot(b.x1 - b.x0, b.y1 - b.y0)
                if 2.0 < perp <= max(fp.double_dist, 4.0 * max(a.width, b.width)) and along <= 0.5 * max(la, lb):
                    out.update((i, j))
    return out


# =============================================================================
# sky mask (RAW batch, D14)
# =============================================================================

def sky_mask(lum, factor=4, min_sky=0.2):
    """
    Star-density sky mask of one frame (imgops.sky_mask_auto) computed on a `factor`× block-mean copy.
    -> dict(grid, block, width, height, scale=factor, sky=share of sky) or None when the sky covers less
    than min_sky of the frame (cloudy, hazy) or no stars are found
    """
    from aaaa_common.imgops import sky_mask_auto
    a = np.asarray(lum, np.float32)
    if factor > 1:
        h, w = a.shape[0] // factor, a.shape[1] // factor
        a = a[:h * factor, :w * factor].reshape(h, factor, w, factor).mean(axis=(1, 3))
    try:
        m = sky_mask_auto(a)
    except (ValueError, IndexError):
        return None
    g = np.asarray(m["grid"], bool)
    share = float(g.mean()) if g.size else 0.0
    if share < min_sky:
        return None
    m["scale"], m["sky"] = factor, share
    return m


def ground_share(t, mask, n=20):
    """Share of n samples along the trail axis outside the sky mask (None without a mask)."""
    if not mask:
        return None
    g = np.asarray(mask["grid"], bool)
    step = mask["block"] * mask.get("scale", 1)
    gh, gw = g.shape
    k = np.linspace(0.0, 1.0, n)
    gx = np.clip(((t.x0 + k * (t.x1 - t.x0)) // step).astype(int), 0, gw - 1)
    gy = np.clip(((t.y0 + k * (t.y1 - t.y0)) // step).astype(int), 0, gh - 1)
    return float((~g[gy, gx]).mean())


def run_red_median(trails):
    v = [t.extra.get("red_share") for t in trails if t.extra.get("red_share") is not None]
    return float(np.median(v)) if v else None
