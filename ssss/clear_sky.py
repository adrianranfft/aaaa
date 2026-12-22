"""
Clear-sky share of a frame (change ssss-clear-sky).

A star count over the whole frame does not tell clouds: lit clouds and the horizon glow give thousands of
"stars" against one global noise level. Here every tile is judged on its own:
  - stars: compact local maxima above CLEAR_SNR × the noise of that tile, after removing the background by a
    grey opening (stars are a few pixels wide, clouds much wider);
  - roughness: structure of the background inside the tile relative to the tile noise (cloud edges,
    foreground, horizon glow).
A tile is clear with at least CLEAR_DENSITY stars per 10 000 px and roughness at most CLEAR_ROUGH.
Pure numpy/scipy, no Siril; works on the binned luminance of the star pattern (ssss.meteors.star_pattern).
"""

from __future__ import annotations

import numpy as np

GRID = (12, 8)            # tiles along the long × short side
CLEAR_SNR = 6.0           # star peak above this many tile noise sigmas
CLEAR_PEAK_RING = 3.0     # star peak above this many times the local 9×9 mean (compact, not a cloud edge)
CLEAR_DENSITY = 3.0       # stars per 10 000 px of the binned image (≈ 10 per tile of an 8288 px wide frame)
CLEAR_ROUGH = 1.0         # background structure / tile noise; above: clouds, foreground or glow
CLEAR_SOLVE_MIN = 0.30    # frames below this share are not handed to the plate solver


def tile_grid(shape):
    """Grid (nx, ny) for an image shape: 12 tiles on the long side, 8 on the short side."""
    h, w = shape
    return GRID if w >= h else GRID[::-1]


def measure(small, valid=None):
    """
    Clear-sky share of a binned luminance image.
    valid: optional bool mask (image circle); tiles with less than half valid pixels do not count.
    -> dict(clear: share 0–1, tiles: str of '1'/'0'/'-' row by row (top to bottom), nx, ny)
    """
    from scipy.ndimage import gaussian_filter, grey_opening, maximum_filter, uniform_filter
    s = np.nan_to_num(np.asarray(small, np.float32))
    h, w = s.shape
    nx, ny = tile_grid(s.shape)
    bg = gaussian_filter(grey_opening(s, size=7), 2.0)
    sm = gaussian_filter(s - bg, 0.8)
    peak = sm == maximum_filter(sm, size=5)
    ring = uniform_filter(sm, 9)
    smooth = uniform_filter(bg, 15)
    cells, n_clear, n_valid = [], 0, 0
    for j in range(ny):
        for i in range(nx):
            sl = (slice(j * h // ny, (j + 1) * h // ny), slice(i * w // nx, (i + 1) * w // nx))
            if valid is not None and np.mean(valid[sl]) < 0.5:
                cells.append("-")
                continue
            r = sm[sl]
            sig = 1.4826 * float(np.median(np.abs(r - np.median(r)))) + 1e-9
            stars = int(np.sum(peak[sl] & (r > CLEAR_SNR * sig) & (r > CLEAR_PEAK_RING * ring[sl])))
            rough = float(np.std(bg[sl] - smooth[sl])) / sig
            density = stars * 1e4 / r.size
            ok = density >= CLEAR_DENSITY and rough <= CLEAR_ROUGH
            cells.append("1" if ok else "0")
            n_valid += 1
            n_clear += ok
    return dict(clear=round(n_clear / n_valid, 3) if n_valid else 0.0, tiles="".join(cells), nx=nx, ny=ny)


def is_clouded(pattern):
    """True if a star pattern carries a clear-sky share below CLEAR_SOLVE_MIN; False if clear or unknown."""
    c = (pattern or {}).get("clear")
    return c is not None and c < CLEAR_SOLVE_MIN
