"""
Clean meteor layer (change ssss-meteor-only-master): a trail's difference crop reduced to the meteor alone, on
exact black, with no step at the transition.

layer = max(crop - background plane, 0) * gate * envelope

- background plane: robust plane per channel, fitted outside the trail (sky glow changes between the frame and
  the reference);
- gate: a smooth function of the position along the trail and the distance from it. The trail's cross profile
  is measured per section along the trail (median, so star residues do not count); its visible half width sets
  where the gate closes, its strength how far it opens. Off the trail the gate is 0, so noise and star residues
  beside the trail cannot pass;
- envelope: 1 near the trail segment, raised cosine to exactly 0 at its outer radius.

Every factor is continuous and the envelope is exactly 0 beyond its outer radius, so the layer is exactly 0
there and falls off without a step. No Siril.
"""

from __future__ import annotations

import math

import numpy as np

from aaaa_common.imgops import as_cube, mad

SECTION = 8.0           # px, length of a section along the trail for the cross profile
PROFILE_STEP = 0.5      # px, distance step of the cross profile
WIDTH_SIGMA = 2.0       # the visible half width ends where the profile drops below this many profile sigmas
WIDTH_MARGIN = 1.0      # px added to the visible half width
RAMP = 2.0              # px, width of the gate's fall at the half width
GATE_LO = 2.0           # section strength (profile peak in profile sigmas) where the gate starts to open
GATE_HI = 5.0           # ... and where it is fully open
STRETCH_K = 30.0        # strength of the optional asinh stretch of the meteor-only TIF
STRETCH_PCT = 99.5      # normalisation percentile of the non-zero luminance


def radii(width):
    """Inner and outer envelope radius in px for a trail width. -> (r_in, r_out)"""
    r_in = max(3.0, 1.5 * float(width))
    return r_in, r_in + max(4.0, float(width))


def trail_coords(shape, x0, y0, x1, y1):
    """Per pixel: distance to the segment (round caps) and position along it (px from the start, unclamped).
    numpy x = column, y = row. -> (dist, along, length)"""
    H, W = shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    if L <= 1e-6:
        return np.hypot(xx - x0, yy - y0), np.zeros((H, W)), 0.0
    ux, uy = dx / L, dy / L
    along = (xx - x0) * ux + (yy - y0) * uy
    t = np.clip(along, 0.0, L)
    return np.hypot(xx - (x0 + t * ux), yy - (y0 + t * uy)), along, L


def segment_distance(shape, x0, y0, x1, y1):
    """Distance of every pixel to the segment (x0, y0)-(x1, y1), round caps."""
    return trail_coords(shape, x0, y0, x1, y1)[0]


def envelope(dist, r_in, r_out):
    """1 for dist <= r_in, raised cosine down to 0 at r_out, exactly 0 beyond."""
    u = np.clip((dist - r_in) / max(1e-6, r_out - r_in), 0.0, 1.0)
    e = 0.5 * (1.0 + np.cos(math.pi * u))
    e[dist >= r_out] = 0.0
    return e.astype(np.float32)


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _plane(v, ys, xs):
    """Least-squares plane a + b*x + c*y through the samples. -> (a, b, c)"""
    A = np.column_stack([np.ones_like(xs), xs, ys])
    coef, *_ = np.linalg.lstsq(A, v, rcond=None)
    return coef


def background_plane(chan, bg_mask):
    """Robust plane of one channel over the background pixels (3 sigma clip, iterated). -> (H, W) plane"""
    H, W = chan.shape
    ys, xs = np.nonzero(bg_mask)
    if ys.size < 16:
        return np.zeros_like(chan)
    v = chan[ys, xs].astype(np.float64)
    xs, ys = xs.astype(np.float64), ys.astype(np.float64)
    keep = np.isfinite(v)
    s = mad(v[keep]) or 1e-12
    keep &= np.abs(v - np.median(v[keep])) < 3 * s
    a = b = c = 0.0
    for _ in range(2):
        if keep.sum() < 16:
            break
        a, b, c = _plane(v[keep], ys[keep], xs[keep])
        r = v - (a + b * xs + c * ys)
        s = mad(r[keep]) or 1e-12
        keep = np.isfinite(r) & (np.abs(r) < 3 * s)
    yy, xx = np.mgrid[0:H, 0:W]
    return (a + b * xx + c * yy).astype(np.float32)


def section_profiles(lum, dist, along, length, r_max, noise):
    """
    Visible half width and strength per section along the trail, from the median cross profile.
    noise: noise sigma of one pixel of lum. -> (centres, half widths, strengths) as arrays
    """
    n = max(1, int(round(length / SECTION)))
    edges = np.linspace(0.0, max(length, 1e-6), n + 1)
    centres = 0.5 * (edges[:-1] + edges[1:])
    steps = np.arange(0.0, r_max + 1e-9, PROFILE_STEP)
    near = dist <= r_max + PROFILE_STEP
    d_n, a_n, v_n = dist[near], along[near], lum[near]
    widths, strengths = np.zeros(n), np.zeros(n)
    for i in range(n):
        lo, hi = edges[i], edges[i + 1]
        if i == 0:
            lo = -np.inf                       # the caps belong to the end sections
        if i == n - 1:
            hi = np.inf
        sel = (a_n >= lo) & (a_n < hi)
        d_s, v_s = d_n[sel], v_n[sel]
        prof, sig = [], []
        for d in steps:
            m = np.abs(d_s - d) < PROFILE_STEP
            k = int(m.sum())
            prof.append(float(np.median(v_s[m])) if k else 0.0)
            sig.append(1.2533 * noise / math.sqrt(max(k, 1)))     # sigma of a median
        prof, sig = np.array(prof), np.array(sig)
        z = prof / sig
        strengths[i] = float(z[:max(1, int(round(1.0 / PROFILE_STEP)) + 1)].max())
        below = np.nonzero(z < WIDTH_SIGMA)[0]
        widths[i] = float(steps[below[0]]) if below.size else float(steps[-1])
    if n > 2:                                  # a flare widens its neighbours a little, never narrows them
        widths = np.maximum(widths, 0.5 * (np.r_[widths[0], widths[:-1]] + np.r_[widths[1:], widths[-1]]))
    return centres, widths, strengths


def profile_gate(dist, along, length, centres, widths, strengths):
    """Gate from the section profiles, interpolated linearly along the trail. -> (H, W) float32 in [0, 1]"""
    t = np.clip(along, 0.0, length)
    w = np.interp(t, centres, widths) + WIDTH_MARGIN
    s = np.interp(t, centres, strengths)
    across = smoothstep((w - dist) / RAMP + 0.5)
    amp = smoothstep((s - GATE_LO) / (GATE_HI - GATE_LO))
    return (across * amp).astype(np.float32)


def _xy(trail):
    if hasattr(trail, "x0"):
        return float(trail.x0), float(trail.y0), float(trail.x1), float(trail.y1), float(trail.width)
    x0, y0, x1, y1, width = trail[:5]
    return float(x0), float(y0), float(x1), float(y1), float(width)


def clean_layer(crop, trail):
    """
    Clean layer of one trail on its crop grid. crop: (C, h, w) or (h, w) difference values; trail: Trail in crop
    coordinates or (x0, y0, x1, y1, width). -> float32 array of the crop's shape, exactly 0 outside the envelope.
    """
    arr = np.asarray(crop, np.float32)
    cube = as_cube(np.nan_to_num(arr))
    C, H, W = cube.shape
    x0, y0, x1, y1, width = _xy(trail)
    r_in, r_out = radii(width)
    dist, along, length = trail_coords((H, W), x0, y0, x1, y1)
    env = envelope(dist, r_in, r_out)
    bg = dist > r_out + 4
    if bg.sum() < 16:                         # tiny crop: everything outside the envelope
        bg = dist > r_out
    flat = np.stack([cube[c] - background_plane(cube[c], bg) for c in range(C)])
    lum = flat.mean(axis=0)
    noise = mad(lum[bg]) or 1e-12
    centres, widths, strengths = section_profiles(lum, dist, along, length, r_out, noise)
    gate = profile_gate(dist, along, length, centres, widths, strengths)
    w = gate * env
    out = np.clip(flat, 0.0, None) * w[None]
    out[:, env <= 0] = 0.0
    return out if arr.ndim == 3 else out[0]


def stretch_asinh(data, k=STRETCH_K, pct=STRETCH_PCT):
    """
    asinh stretch for the meteor-only TIF: f(0) = 0, continuous and rising, no black point.
    Normalised by the pct percentile of the luminance over non-zero pixels; one scale for all channels.
    -> float32 in [0, 1], same shape
    """
    d = np.asarray(data, np.float32)
    cube = as_cube(np.clip(np.nan_to_num(d), 0.0, None))
    lum = cube.mean(axis=0)
    nz = lum[lum > 0]
    if nz.size == 0:
        return np.zeros_like(d)
    s = float(np.percentile(nz, pct)) or float(nz.max())
    out = np.clip(np.arcsinh(k * cube / s) / math.asinh(k), 0.0, 1.0).astype(np.float32)
    return out if d.ndim == 3 else out[0]
