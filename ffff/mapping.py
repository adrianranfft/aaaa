"""
Inverse maps (facet pixel -> source pixel), validity masks and resampling (FFFF core, D3).

A map is computed once per (projector, source shape, facet, interpolation) and cached in memory (and on disk
when a cache folder is given). A facet pixel is valid only if its whole interpolation neighbourhood lies on
the sensor and its ray lies inside the projection's valid angle. Invalid pixels are 0, never NaN.
"""

from __future__ import annotations

import hashlib
import json
import os

import numpy as np

from ffff.geometry import Facet, Projector

INTERP = ("bicubic", "bilinear", "nearest")
MARGIN = {"bicubic": 2, "bilinear": 1, "nearest": 0}
TILE_ROWS = 256
_CACHE = {}


def _cv2():
    try:
        import cv2  # noqa: F401
        return cv2
    except Exception:  # noqa: BLE001 – optional
        return None


def map_key(proj: Projector, src_shape, facet: Facet, interp="bicubic"):
    raw = json.dumps(dict(p=proj.key(), s=list(src_shape), f=facet.to_dict(), i=interp), sort_keys=True)
    return hashlib.sha1(raw.encode()).hexdigest()[:20]


def facet_map(proj: Projector, facet: Facet, src_shape=None, interp="bicubic", cache_dir=None):
    """-> (mx, my float32 (H, W) source pixels, valid bool (H, W)); cached."""
    src_shape = tuple(src_shape or (proj.height, proj.width))
    key = map_key(proj, src_shape, facet, interp)
    if key in _CACHE:
        return _CACHE[key]
    path = os.path.join(cache_dir, f"map_{key}.npz") if cache_dir else None
    if path and os.path.isfile(path):
        try:
            z = np.load(path)
            res = (z["mx"], z["my"], z["valid"])
            _CACHE[key] = res
            return res
        except (OSError, ValueError, KeyError):
            pass
    H, W = facet.height, facet.width
    sh, sw = src_shape
    m = MARGIN.get(interp, 2)
    mx = np.empty((H, W), np.float32)
    my = np.empty((H, W), np.float32)
    valid = np.empty((H, W), bool)
    ii = np.arange(W, dtype=float)
    for j0 in range(0, H, TILE_ROWS):
        j1 = min(H, j0 + TILE_ROWS)
        I, J = np.meshgrid(ii, np.arange(j0, j1, dtype=float))
        x, y, ok = proj.project(facet.rays(I, J))
        x, y = x.reshape(I.shape), y.reshape(I.shape)
        ok = ok.reshape(I.shape) & np.isfinite(x) & np.isfinite(y)
        ok &= (x >= m) & (y >= m) & (x <= sw - 1 - m) & (y <= sh - 1 - m)
        mx[j0:j1] = np.where(ok, x, -1.0)
        my[j0:j1] = np.where(ok, y, -1.0)
        valid[j0:j1] = ok
    res = (mx, my, valid)
    _CACHE[key] = res
    if path:
        try:
            os.makedirs(cache_dir, exist_ok=True)
            tmp = path + ".tmp.npz"
            np.savez_compressed(tmp, mx=mx, my=my, valid=valid)
            os.replace(tmp, path)
        except OSError:
            pass
    return res


def clear_cache():
    _CACHE.clear()


def _resample_plane(src, mx, my, valid, interp):
    cv2 = _cv2() if interp != "nearest" else None
    out = np.zeros(mx.shape, np.float32)
    s = np.nan_to_num(np.asarray(src, np.float32))
    if cv2 is not None:
        flag = cv2.INTER_CUBIC if interp == "bicubic" else cv2.INTER_LINEAR
        for j0 in range(0, mx.shape[0], 4096):
            j1 = min(mx.shape[0], j0 + 4096)
            out[j0:j1] = cv2.remap(s, mx[j0:j1], my[j0:j1], flag, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    else:
        from scipy.ndimage import map_coordinates, spline_filter
        order = {"bicubic": 3, "bilinear": 1, "nearest": 0}[interp]
        coeff = spline_filter(s, order=3) if order == 3 else s
        for j0 in range(0, mx.shape[0], TILE_ROWS):
            j1 = min(mx.shape[0], j0 + TILE_ROWS)
            out[j0:j1] = map_coordinates(coeff, [my[j0:j1], mx[j0:j1]], order=order, mode="constant", cval=0.0,
                                         prefilter=False)
    out[~valid] = 0.0
    return np.nan_to_num(out)


def resample(src, mx, my, valid, interp="bicubic"):
    """
    Source image ((C,) H, W, FITS order) -> facet image with the same channel count and data type.
    Colour channels are resampled with the same map; integer types are rounded and clipped to their range.
    """
    a = np.asarray(src)
    dtype = a.dtype
    planes = [a] if a.ndim == 2 else [a[c] for c in range(a.shape[0])]
    out = [_resample_plane(p, mx, my, valid, interp) for p in planes]
    res = out[0] if a.ndim == 2 else np.stack(out)
    if np.issubdtype(dtype, np.integer):
        info = np.iinfo(dtype)
        res = np.clip(np.round(res), info.min, info.max).astype(dtype)
    else:
        res = res.astype(dtype if dtype in (np.float32, np.float64) else np.float32)
    return res


def resample_mask(mask, mx, my, valid):
    """Bool source mask -> facet mask by nearest neighbour (no grey values), AND with validity."""
    m = np.asarray(mask, bool)
    h, w = m.shape
    ix = np.clip(np.rint(mx).astype(np.int64), 0, w - 1)
    iy = np.clip(np.rint(my).astype(np.int64), 0, h - 1)
    return valid & m[iy, ix]
