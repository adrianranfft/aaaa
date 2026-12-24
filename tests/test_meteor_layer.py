"""Clean meteor layer and asinh stretch (change ssss-meteor-only-master), synthetic trails, without Siril."""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import meteor_layer as ML  # noqa: E402

H = W = 320
ANG = 0.5
LEN = 200.0


def _trail(seed, peak=20.0, sig=1.5, off=0.0, grad=0.0, star=None, width=None, channels=1):
    """Synthetic difference crop: Gaussian trail + unit noise (+ offset, gradient, point star).
    -> (crop, true trail, (x0, y0, x1, y1, width), distance)"""
    r = np.random.default_rng(seed)
    cx, cy = W / 2, H / 2
    x0, y0 = cx - LEN / 2 * math.cos(ANG), cy - LEN / 2 * math.sin(ANG)
    x1, y1 = cx + LEN / 2 * math.cos(ANG), cy + LEN / 2 * math.sin(ANG)
    d = ML.segment_distance((H, W), x0, y0, x1, y1)
    tr = peak * np.exp(-d ** 2 / (2 * sig ** 2))
    yy, xx = np.mgrid[0:H, 0:W]
    planes = []
    for _c in range(channels):
        img = tr + r.normal(0, 1, (H, W)) + off + grad * (xx - cx) / W * 10 + grad * 0.5 * (yy - cy) / H * 10
        if star:
            sx, sy = star
            img = img + 10 * np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2 * 1.5 ** 2))
        planes.append(img)
    crop = np.stack(planes).astype(np.float32) if channels > 1 else planes[0].astype(np.float32)
    return crop, tr, (x0, y0, x1, y1, width if width is not None else 2 * sig + 1), d


def _beside(dist_px):
    """Point dist_px beside the trail centre (perpendicular)."""
    return W / 2 - dist_px * math.sin(ANG), H / 2 + dist_px * math.cos(ANG)


@pytest.mark.parametrize("kw", [{}, dict(off=5.0, grad=0.5), dict(peak=4.0), dict(sig=3.0, peak=10.0)])
def test_exact_black_outside_envelope(kw):
    for seed in range(5):
        crop, _tr, t, d = _trail(seed, **kw)
        out = ML.clean_layer(crop, t)
        _ri, ro = ML.radii(t[4])
        assert out.dtype == np.float32 and out.shape == crop.shape
        assert np.all(out[d >= ro] == 0.0)
        assert np.all(out >= 0.0)


@pytest.mark.parametrize("kw", [{}, dict(peak=4.0)])
def test_no_noise_band_no_hard_edge(kw):
    for seed in range(10):
        crop, _tr, t, d = _trail(seed, **kw)
        out = ML.clean_layer(crop, t)
        ri, ro = ML.radii(t[4])
        assert out[(d >= ri) & (d < ro)].mean() <= 0.2
        assert out[(d >= ro - 2) & (d < ro)].max() <= 0.5


def test_offset_and_gradient_removed():
    for seed in range(5):
        plain, _tr, t, d = _trail(seed)
        shifted, _tr2, _t2, _d2 = _trail(seed, off=5.0, grad=0.5)
        a, b = ML.clean_layer(plain, t), ML.clean_layer(shifted, t)
        ri, _ro = ML.radii(t[4])
        beside = (d >= ri - 2) & (d < ri + 2)
        assert b[beside].mean() <= a[beside].mean() + 0.05      # as without offset and gradient
        assert abs(b.sum() - a.sum()) <= 0.03 * a.sum()


def test_meteor_kept():
    for seed in range(10):
        crop, tr, t, d = _trail(seed, peak=20.0)
        out = ML.clean_layer(crop, t)
        assert abs(out.sum() / tr.sum() - 1.0) <= 0.10
        core = d < 1.0                          # gate fully open: the meteor is passed unchanged
        assert np.allclose(out[core], np.clip(crop[core], 0, None), rtol=0.05, atol=0.05)


def test_point_residue_beside_trail_suppressed():
    sx, sy = _beside(10.0)
    yy, xx = np.mgrid[0:H, 0:W]
    m = (xx - sx) ** 2 + (yy - sy) ** 2 < 25
    for seed in range(10):
        crop, _tr, t, _d = _trail(seed, star=(sx, sy), width=6.0)       # envelope out to 15 px
        base, _tr2, _t2, _d2 = _trail(seed, width=6.0)
        assert ML.radii(6.0)[1] > 12
        share = (ML.clean_layer(crop, t) - ML.clean_layer(base, t))[m].sum() / (crop - base)[m].sum()
        assert share < 0.10


def test_channels_share_gate_and_envelope():
    crop, _tr, t, d = _trail(3, channels=3)
    out = ML.clean_layer(crop, t)
    assert out.shape == crop.shape
    _ri, ro = ML.radii(t[4])
    assert np.all(out[:, d >= ro] == 0.0)
    # one weight for all channels (each channel has its own background plane, hence the tolerance)
    w = np.where(crop > 2.0, out / np.where(crop > 0, crop, 1), np.nan)
    ri, _ro = ML.radii(t[4])
    band = (d > 2.0) & (d < ri)
    assert np.nanmax(np.abs(w[0][band] - w[1][band])) < 0.02


def test_short_trail_and_tiny_crop():
    crop = np.random.default_rng(1).normal(0, 1, (30, 30)).astype(np.float32)
    out = ML.clean_layer(crop, (14.0, 14.0, 16.0, 15.0, 3.0))
    assert out.shape == crop.shape and np.all(np.isfinite(out))


def test_stretch_keeps_black_and_edge():
    crop, _tr, t, d = _trail(2)
    layer = ML.clean_layer(crop, t)
    st = ML.stretch_asinh(layer)
    assert st.dtype == np.float32 and st.shape == layer.shape
    assert np.all(st[layer == 0] == 0.0)
    assert 0.0 <= st.min() and st.max() <= 1.0
    _ri, ro = ML.radii(t[4])
    assert np.all(st[d >= ro - 2] == 0.0)          # the layer's black outer band stays black
    # continuous, rising, no black point: the smallest positive values stay small
    x = np.linspace(0, 1e-3, 50, dtype=np.float32)
    y = ML.stretch_asinh(np.concatenate([x, [1.0]]).astype(np.float32)[None])[0, :-1]
    assert y[0] == 0.0 and np.all(np.diff(y) > 0)
    assert y[1] < 0.01


def test_stretch_of_empty_layer():
    assert np.all(ML.stretch_asinh(np.zeros((3, 4, 5), np.float32)) == 0.0)
