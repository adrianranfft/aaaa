"""Adaptive luminance GHS shared by PPPP and the comparison tool."""
import numpy as np

from aaaa_common.imgops import read_fits, mask_pixels, sky_mask_auto
from aaaa_common.i18n import _


def curve(x, pivot, strength):
    """Normalized b=1 GHS. Continue outside [0,1] without clipping."""
    delta = x - pivot
    left = pivot / (1 + strength * pivot)
    right = (1 - pivot) / (1 + strength * (1 - pivot))
    return (left + delta / (1 + strength * np.abs(delta))) / (left + right)


def fit(values):
    """Fit a base stretch, then refine contrast near the upper midtones."""
    stages = []
    for percentile, target, limit in [(12, .20, 100), (65, .25, 4), (55, .28, 2)]:
        pivot, mid = map(float, np.percentile(values, [percentile, 50]))
        pivot = min(.95, max(0., pivot))
        if mid >= target or mid <= 0:
            continue
        low, high = 0., limit
        for _ in range(24):
            d = (low + high) / 2
            if curve(mid, pivot, d) < target:
                low = d
            else:
                high = d
        values = curve(values, pivot, low)
        stages.append((pivot, low))
    return stages


def transform(x, stages):
    for pivot, strength in stages:
        x = curve(x, pivot, strength)
    return x


def stretch(rgb, sky, preserve):
    sample = rgb[:, ::6, ::6][:, sky[::6, ::6]]
    if not sample.size or not np.isfinite(rgb).all():
        raise ValueError("Expected finite RGB and a populated sky mask")
    models = [fit(sample.mean(0))] if preserve else [fit(c) for c in sample]
    return apply_models(rgb, models, preserve), models


def apply_models(rgb, models, preserve):
    out = np.empty_like(rgb)
    for start in range(0, rgb.shape[1], 128):
        tile = rgb[:, start:start+128].astype(float)
        dest = out[:, start:start+128]
        if preserve:
            lum = tile.mean(0)
            gain = np.ones_like(lum)
            np.divide(transform(lum, models[0]), lum, out=gain, where=lum > 0)
            # Bound highlight gain smoothly using the brightest component.
            peak = tile.max(0)
            cap = np.ones_like(peak)
            np.divide(transform(peak, models[0]), peak, out=cap, where=peak > 0)
            dest[:] = tile * np.minimum(gain, cap)
        else:
            for i, model in enumerate(models):
                dest[i] = transform(tile[i], model)
        outside = (tile <= 0) | (tile >= 1)
        if preserve:
            # Keep one gain even for partially negative pixels.
            outside = np.broadcast_to((tile.max(0) >= 1) | (tile.max(0) <= 0), tile.shape)
        dest[outside] = tile[outside]
    return out


def load_rgb(path):
    data, header = read_fits(path)
    if data.ndim != 3 or data.shape[0] != 3 or not np.isfinite(data).all():
        raise ValueError(_("Ungültige RGB-Daten in {path}", path=path))
    if header.get("BITPIX") == 16:
        data /= 65535
    return data, header


def sky_sample(data):
    sample = data[:, ::6, ::6].mean(0)
    h, w = data.shape[1:]
    if min(h, w) >= 64:
        mask = mask_pixels(sky_mask_auto(data), h, w)[::6, ::6]
        if mask.any():
            sample = sample[mask]
    return sample.ravel()


def panorama_ghs(paths):
    samples = []
    for path in paths:
        sample = sky_sample(load_rgb(path)[0])
        if not np.any(sample > 0):
            raise ValueError(_("Keine nutzbaren RGB-Pixel in {path}", path=path))
        samples.append(sample)
    return fit(np.concatenate(samples))
