"""
Image operations in Python (numpy/astropy), independent of Siril and testable without Siril:
autocrop, color factors (SPCC transfer), sky mask, sample points, channels, preview.

Image data is laid out as in FITS: (channels, height, width) or (height, width), row 0 = first FITS row.
"""

from __future__ import annotations

import json
import os

import numpy as np

# Siril counts y in image coordinates from the top, FITS row 0 is at the bottom.
# Therefore the sample points (set_bgsamples) are mirrored. -> check at the first real test.
SAMPLES_FLIP_Y = True


# =============================================================================
# input/output
# =============================================================================

def is_dummy(path):
    """Dry run: empty placeholder file."""
    return not path or not os.path.exists(path) or os.path.getsize(path) == 0


def read_fits(path):
    from astropy.io import fits
    with fits.open(path, memmap=False) as hdul:
        hdu = next(h for h in hdul if h.data is not None)
        return np.asarray(hdu.data, np.float32), hdu.header.copy()


def write_fits(path, data, header=None):
    from astropy.io import fits
    fits.PrimaryHDU(np.asarray(data, np.float32), header).writeto(path, overwrite=True)


def write_tiff(path, data, depth=16, alpha=None):
    """
    Write image data in FITS order ((C,) H, W; row 0 at the bottom) as TIFF, top row first like Siril shows it.
    depth 16: unsigned 16 bit, values in 0–1 scaled by 65535 (data with a maximum above 1.5 taken as already
    0–65535), clipped; depth 32: 32-bit float unchanged. One channel -> greyscale, three -> RGB.
    alpha: optional mask (H, W) in FITS order (bool or 0–1) written as unassociated alpha channel
    (change ssss-sky-fill): 0/65535 at 16 bit, 0.0/1.0 at 32 bit.
    """
    import tifffile
    d = as_cube(np.asarray(data, np.float32))
    img = np.ascontiguousarray(np.flip(d, axis=1).transpose(1, 2, 0))      # (H, W, C), top row first
    if img.shape[2] == 1:
        img = img[:, :, 0]
    elif img.shape[2] > 3:
        img = img[:, :, :3]
    if int(depth) == 32:
        out = img.astype(np.float32)
        amax = 1.0
    else:
        finite = img[np.isfinite(img)]
        top = float(finite.max()) if finite.size else 0.0
        scale = 1.0 if top > 1.5 else 65535.0
        out = np.clip(np.nan_to_num(img) * scale, 0, 65535).round().astype(np.uint16)
        amax = 65535
    rgb = out.ndim == 3
    kw = {}
    if alpha is not None:
        a = np.flip(np.clip(np.asarray(alpha, np.float32), 0, 1), axis=0)
        a = (a * amax).round().astype(out.dtype) if out.dtype == np.uint16 else a.astype(out.dtype)
        out = np.dstack([out if rgb else out[:, :, None], a])
        kw["extrasamples"] = ("unassalpha",)
    tifffile.imwrite(path, out, photometric="rgb" if rgb else "minisblack", **kw)
    return path


def as_cube(data):
    return data[None] if data.ndim == 2 else data


def luminance(data):
    d = as_cube(data)
    return d.mean(axis=0) if d.shape[0] > 1 else d[0]


def mad(a):
    a = a[np.isfinite(a)]
    if a.size == 0:
        return 0.0
    m = np.median(a)
    return float(1.4826 * np.median(np.abs(a - m)))


# =============================================================================
# autocrop
# =============================================================================

def autocrop_box(data, max_frac=0.25, tol=0.002):
    """
    Cut off borders without full image coverage (empty or darker after registration).
    Keeps cutting off the worst border row/column until at every border at most
    a tolerance share of bad pixels remains. -> (x0, y0, x1, y1) exclusive
    """
    lum = luminance(data)
    h, w = lum.shape
    inner = lum[h // 4: 3 * h // 4, w // 4: 3 * w // 4]
    bg, sig = float(np.median(inner)), max(mad(inner), 1e-9)
    bad = ~np.isfinite(lum) | (lum <= 0) | (lum < bg - 5 * sig)
    if as_cube(data).shape[0] > 1:
        bad |= (as_cube(data) <= 0).any(axis=0)
    x0, y0, x1, y1 = 0, 0, w, h
    lim_x, lim_y = int(w * max_frac), int(h * max_frac)
    while True:
        edges = {
            "top": bad[y0, x0:x1].mean() if y0 < lim_y else 0,
            "bottom": bad[y1 - 1, x0:x1].mean() if (h - y1) < lim_y else 0,
            "left": bad[y0:y1, x0].mean() if x0 < lim_x else 0,
            "right": bad[y0:y1, x1 - 1].mean() if (w - x1) < lim_x else 0,
        }
        side, frac = max(edges.items(), key=lambda kv: kv[1])
        if frac <= tol:
            break
        if side == "top":
            y0 += 1
        elif side == "bottom":
            y1 -= 1
        elif side == "left":
            x0 += 1
        else:
            x1 -= 1
    return x0, y0, x1, y1


def crop_fits(src, dst, box):
    data, hdr = read_fits(src)
    x0, y0, x1, y1 = box
    d = as_cube(data)[:, y0:y1, x0:x1]
    if data.ndim == 2:
        d = d[0]
    for k, off in (("CRPIX1", x0), ("CRPIX2", y0)):
        if k in hdr:
            hdr[k] = hdr[k] - off
    write_fits(dst, d, hdr)


# =============================================================================
# color factors (SPCC transferred to foreground)
# =============================================================================

def linear_factors(before, after, max_pixels=400_000, seed=1):
    """
    Per channel a, b with after ≈ a * before + b (SPCC is linear per channel). Robust over a
    sample with outlier removal. -> list [(a, b), …]
    """
    b3, a3 = as_cube(before), as_cube(after)
    if b3.shape != a3.shape:
        raise ValueError("Bildgrößen vor/nach SPCC verschieden")
    rng = np.random.default_rng(seed)
    out = []
    for c in range(b3.shape[0]):
        x, y = b3[c].ravel(), a3[c].ravel()
        ok = np.isfinite(x) & np.isfinite(y)
        idx = np.flatnonzero(ok)
        if idx.size > max_pixels:
            idx = rng.choice(idx, max_pixels, replace=False)
        x, y = x[idx].astype(np.float64), y[idx].astype(np.float64)
        keep = np.ones(x.size, bool)
        a = b = 0.0
        for _ in range(4):
            A = np.vstack([x[keep], np.ones(keep.sum())]).T
            (a, b), *_r = np.linalg.lstsq(A, y[keep], rcond=None)
            r = y - (a * x + b)
            s = mad(r[keep]) or 1e-12
            keep = np.abs(r) < 5 * s
        out.append((float(a), float(b)))
    return out


def apply_factors(src, dst, factors):
    data, hdr = read_fits(src)
    d = as_cube(data).copy()
    for c in range(min(d.shape[0], len(factors))):
        a, b = factors[c]
        d[c] = a * d[c] + b
    write_fits(dst, d if data.ndim == 3 else d[0], hdr)


# =============================================================================
# sky mask (sample points only in the sky)
# =============================================================================

def sky_mask_auto(data, block=None, star_snr=6.0):
    """
    Rough sky mask from the star density: blocks with stars count as sky; largest
    connected area, holes filled. -> dict(grid=[[0/1]], block, width, height)
    """
    from scipy import ndimage
    from aaaa_common.stars import detect_stars
    lum = luminance(data)
    h, w = lum.shape
    st = detect_stars(lum, snr=star_snr, max_stars=20000)
    if not block:
        # block size chosen so that on average a few stars per block lie in the sky
        n = max(1, len(st["x"]))
        block = int(np.clip(np.sqrt(6.0 * h * w / n), 24, max(24, min(h, w) // 8)))
    gh, gw = max(1, h // block), max(1, w // block)
    cnt = np.zeros((gh, gw), np.int32)
    gx = np.clip((np.asarray(st["x"]) // block).astype(int), 0, gw - 1)
    gy = np.clip((np.asarray(st["y"]) // block).astype(int), 0, gh - 1)
    np.add.at(cnt, (gy, gx), 1)
    sm = ndimage.uniform_filter(cnt.astype(float), size=3, mode="nearest")
    top = np.percentile(sm, 75) if sm.size else 0
    sky = sm >= max(0.3, 0.25 * top)
    lab, n = ndimage.label(sky)
    if n > 1:
        sizes = ndimage.sum(sky, lab, range(1, n + 1))
        sky = lab == (1 + int(np.argmax(sizes)))
    sky = ndimage.binary_fill_holes(sky)
    return dict(grid=sky.astype(int).tolist(), block=block, width=w, height=h, source="auto")


def mask_array(mask):
    return np.asarray(mask["grid"], bool)


def mask_pixels(mask, h, w):
    """Mask at full image size."""
    g = mask_array(mask)
    b = mask["block"]
    full = np.repeat(np.repeat(g, b, axis=0), b, axis=1)
    out = np.zeros((h, w), bool)
    hh, ww = min(h, full.shape[0]), min(w, full.shape[1])
    out[:hh, :ww] = full[:hh, :ww]
    if hh < h:
        out[hh:, :ww] = full[hh - 1:hh, :ww]
    if ww < w:
        out[:, ww:] = out[:, ww - 1:ww]
    return out


def sample_points(mask, samples=20, margin_frac=0.02):
    """Sample points in the sky (grid as in Siril: samples per row). -> list (x, y) in Siril coordinates"""
    w, h = mask["width"], mask["height"]
    full = mask_pixels(mask, h, w)
    step = w / max(2, samples)
    mx, my = int(w * margin_frac), int(h * margin_frac)
    pts = []
    y = my + step / 2
    while y < h - my:
        x = mx + step / 2
        while x < w - mx:
            if full[int(y), int(x)]:
                pts.append((float(x), float(h - 1 - y) if SAMPLES_FLIP_Y else float(y)))
            x += step
        y += step
    return pts


def save_mask(path, mask):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(mask, fh)


def load_mask(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


# =============================================================================
# channels
# =============================================================================

CHANNELS = ("rgb", "r_mono", "r_rgb", "gb_mono", "gb_rgb")


def channel_data(data, channel):
    """
    rgb: unchanged · r_mono / r_rgb: red channel (Hα) · gb_mono / gb_rgb: mean of green and blue (OIII),
    *_rgb as a colour image with the assigned colour (Hα red, OIII blue-green).
    """
    if channel == "rgb":
        return data
    if data.ndim != 3 or data.shape[0] < 3:
        raise RuntimeError("Kanal gewünscht, aber das Bild ist nicht farbig")
    mono = data[0] if channel.startswith("r_") else 0.5 * (data[1] + data[2])
    if channel.endswith("_mono"):
        return mono
    out = np.zeros_like(data)
    if channel.startswith("r_"):
        out[0] = mono
    else:
        out[1] = mono
        out[2] = mono
    return out


def apply_channel(src, dst, channel):
    """Select channel, header (WCS) is kept."""
    if is_dummy(src):
        open(dst, "w").close()
        return
    data, hdr = read_fits(src)
    out = channel_data(data, channel)
    if out.ndim == 2:
        hdr.pop("NAXIS3", None)
    write_fits(dst, out, hdr)


# =============================================================================
# preview
# =============================================================================

def preview_rgb(data, max_size=900, mask=None):
    """Auto-stretched 8-bit preview (linked), optionally with the sky mask as a tint. -> (H, W, 3) uint8"""
    d = as_cube(data)
    step = max(1, int(np.ceil(max(d.shape[1], d.shape[2]) / max_size)))
    d = d[:, ::step, ::step].astype(np.float32)
    if d.shape[0] == 1:
        d = np.repeat(d, 3, axis=0)
    lum = d.mean(axis=0)
    med, s = float(np.median(lum)), mad(lum) or 1e-6
    lo = med - 2.8 * s
    x = np.clip((d - lo) / max(float(np.percentile(lum, 99.9)) - lo, 1e-9), 0, 1)
    # midtones stretch to background 0.25
    m = float(np.clip(np.median(x), 1e-6, 0.999))
    t = 0.25
    mtf = (m * (t - 1)) / ((2 * t - 1) * m - t)
    y = ((mtf - 1) * x) / ((2 * mtf - 1) * x - mtf)
    img = np.flipud(np.clip(y, 0, 1).transpose(1, 2, 0))   # FITS row 0 at the bottom
    if mask is not None:
        full = np.flipud(mask_pixels(mask, as_cube(data).shape[1], as_cube(data).shape[2])[::step, ::step])
        img = img.copy()
        img[~full] = img[~full] * 0.45 + np.array([0.55, 0.1, 0.1]) * 0.55
    return (img * 255).astype(np.uint8)
