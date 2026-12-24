"""
Sky mask and sky fill for the registered meteor master (change ssss-sky-fill).

The registered master shows the sky as it stood at the time of the reference frame. Trails from other times
can land on the reference foreground. Two remedies:
  clip – the trail layer is multiplied by the reference sky mask (single image);
  fill – the sky behind the reference foreground is taken from other frames of the night, warped through their
         WCS into the reference geometry; the foreground becomes transparent (panorama layer).

Pure numpy/scipy, no Siril: loading the fill frames is the caller's job (ssss.sky_master).
Array convention as everywhere in SSSS: FITS order, row 0 at the bottom; PNG masks are written top row first.
"""

from __future__ import annotations

import math
import os
from datetime import datetime

import numpy as np

MASK_USER = "sky_mask.png"          # user mask of the reference frame (white = sky), takes precedence
MASK_AUTO = "sky_mask_auto.png"     # automatic mask of the reference frame, written for correction
MASK_SUFFIX = "_himmelsmaske.png"   # coverage mask next to a filled master
FG_KEYS = ("keep", "clip", "fill")
FILL_FRAMES = 6
FILL_FRAMES_RANGE = (2, 12)
HORIZON_DEG = 5.0
FEATHER_DEG = 3.0
SEAM_PX = 24                        # band inside the reference sky where the fill takes over gradually
GRID_STEP = 16                      # coarse grid of the reference -> frame mapping (px)
BG_BIN = 8                          # binning of the background images for the brightness match
BLOCK = 64                          # block size of the brightness match (px)
MIN_BLOCKS = 20                     # fewer blocks: only a median offset
CLIP_SOFT = 1.5                     # px, soft edge of the clip mask
COARSE_BIN = 2                      # binning for the star-density mask
FINE_BIN = 4                        # binning for the silhouette refinement


# ----------------------------------------------------------------------------- helpers

def _bin(img, b):
    """Mean over b×b blocks (edges cut)."""
    h, w = img.shape[-2:]
    hh, ww = h // b, w // b
    a = img[..., :hh * b, :ww * b]
    return a.reshape(a.shape[:-2] + (hh, b, ww, b)).mean(axis=(-3, -1))


def _upsample(mask, b, shape):
    """Block mask -> full size (edges repeated)."""
    h, w = shape
    full = np.repeat(np.repeat(mask, b, axis=0), b, axis=1)[:h, :w]
    if full.shape != (h, w):
        out = np.zeros((h, w), full.dtype)
        out[:full.shape[0], :full.shape[1]] = full
        if full.shape[0] < h:
            out[full.shape[0]:, :full.shape[1]] = full[-1:, :]
        if full.shape[1] < w:
            out[:, full.shape[1]:] = out[:, full.shape[1] - 1:full.shape[1]]
        full = out
    return full


def _largest(mask):
    from scipy import ndimage
    lab, n = ndimage.label(mask)
    if n <= 1:
        return mask
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    return lab == (1 + int(np.argmax(sizes)))


def _lum(data):
    d = np.asarray(data, np.float32)
    return d.mean(axis=0) if d.ndim == 3 else d


def parse_time(s):
    try:
        return datetime.fromisoformat(str(s)[:19])
    except (TypeError, ValueError):
        return None


def central_scale(wcs, shape):
    """Pixel scale (deg/px) at the image centre."""
    h, w = shape
    x, y = np.array([w / 2, w / 2 + 1, w / 2]), np.array([h / 2, h / 2, h / 2 + 1])
    ra, dec = wcs.all_pix2world(x, y, 0)
    from aaaa_common.lensmodel import radec_to_vec
    v = radec_to_vec(ra, dec)
    a = math.degrees(math.acos(float(np.clip(v[0] @ v[1], -1, 1))))
    b = math.degrees(math.acos(float(np.clip(v[0] @ v[2], -1, 1))))
    return max(1e-6, (a + b) / 2)


# ----------------------------------------------------------------------------- sky mask

def refine(lum_fine, coarse_fine, band_px, passes=3):
    """
    Refine a coarse sky mask at the silhouette (both at FINE_BIN resolution).
    In a band around the border the background brightness (stars removed) is compared with a local threshold
    halfway between the local sky and foreground means (window of 4 band widths); the brighter side is sky.
    Where sky and foreground differ by less than 3 noise sigmas the coarse border stays. Several passes let the
    border follow dark objects that reach into the sky (trees). -> bool mask
    """
    from scipy import ndimage
    coarse = np.asarray(coarse_fine, bool)
    if coarse.all() or not coarse.any():
        return coarse
    bg = ndimage.median_filter(np.asarray(lum_fine, np.float32), size=5)
    it = max(1, int(band_px))
    r = lum_fine - bg
    noise = 1.4826 * float(np.median(np.abs(r - np.median(r)))) + 1e-9
    win = 4 * it + 1
    out = coarse.copy()
    for _ in range(max(1, passes)):
        band = ndimage.binary_dilation(out, iterations=it) & ~ndimage.binary_erosion(out, iterations=it)
        s_w = ndimage.uniform_filter(out.astype(np.float32), win)
        f_w = 1.0 - s_w
        s_m = ndimage.uniform_filter(bg * out, win) / np.maximum(s_w, 1e-6)
        f_m = ndimage.uniform_filter(bg * ~out, win) / np.maximum(f_w, 1e-6)
        ok = band & (s_w > 0.05) & (f_w > 0.05) & (np.abs(s_m - f_m) >= 3.0 * noise)
        if not ok.any():
            break
        t = 0.5 * (s_m + f_m)
        new = np.where(s_m > f_m, bg > t, bg < t)
        prev = out
        out = out.copy()
        out[ok] = new[ok]
        out = ndimage.binary_opening(out, iterations=1)
        out = ndimage.binary_fill_holes(_largest(out))
        if np.array_equal(out, prev):
            break
    return out


def sky_mask(data):
    """Sky mask of a frame (bool, full size, FITS order): star density per block, refined at the silhouette."""
    from aaaa_common.imgops import sky_mask_auto, mask_pixels
    lum = np.nan_to_num(_lum(data))
    shape = lum.shape
    small = _bin(lum, COARSE_BIN)
    mk = sky_mask_auto(small)
    coarse_small = mask_pixels(mk, *small.shape)
    fine = _bin(lum, FINE_BIN)
    f = COARSE_BIN / FINE_BIN
    hh, ww = fine.shape
    yi = np.clip((np.arange(hh) / f).astype(int), 0, small.shape[0] - 1)
    xi = np.clip((np.arange(ww) / f).astype(int), 0, small.shape[1] - 1)
    coarse_fine = coarse_small[np.ix_(yi, xi)]
    blk = mk["block"] * COARSE_BIN / FINE_BIN                  # block size at FINE_BIN
    from scipy.ndimage import gaussian_filter                    # round the block staircase
    coarse_fine = gaussian_filter(coarse_fine.astype(np.float32), blk / 2, mode="nearest") > 0.5
    band = max(2, int(round(2 * blk)))
    m = refine(fine, coarse_fine, band)
    return _upsample(m, FINE_BIN, shape)


def write_mask_png(path, mask):
    from PIL import Image
    Image.fromarray((np.flipud(np.asarray(mask, bool)) * 255).astype(np.uint8)).save(path)
    return path


def read_mask_png(path):
    from PIL import Image
    with Image.open(path) as im:
        a = np.asarray(im.convert("L"))
    return np.flipud(a > 127)


def reference_mask(sky_dir, data, log=print):
    """Sky mask of the reference frame: user PNG first (right size), else automatic (written as PNG).
    -> (mask, "manual" | "auto")"""
    shape = tuple(np.asarray(data).shape[-2:])
    user = os.path.join(sky_dir, MASK_USER)
    if os.path.isfile(user):
        try:
            m = read_mask_png(user)
        except OSError as e:
            m = None
            log(f"  Himmelsmaske {user} nicht lesbar ({e}) – automatische Maske")
        if m is not None:
            if m.shape == shape:
                log(f"  Himmelsmaske: manuell ({user}), {m.mean():.0%} Himmel")
                return m, "manual"
            log(f"  Himmelsmaske {user} hat {m.shape[1]}×{m.shape[0]} px, das Referenzbild {shape[1]}×{shape[0]} – "
                "ignoriert, automatische Maske")
    m = sky_mask(data)
    p = os.path.join(sky_dir, MASK_AUTO)
    try:
        os.makedirs(sky_dir, exist_ok=True)
        write_mask_png(p, m)
    except OSError as e:
        log(f"  Himmelsmaske nicht gespeichert: {e}")
    log(f"  Himmelsmaske: automatisch, {m.mean():.0%} Himmel – zum Korrigieren {p} als {MASK_USER} "
        "speichern und bearbeiten")
    return m, "auto"


def soft(mask, sigma=CLIP_SOFT):
    from scipy.ndimage import gaussian_filter
    return np.clip(gaussian_filter(np.asarray(mask, np.float32), sigma), 0.0, 1.0)


# ----------------------------------------------------------------------------- fill frames

def choose_fill_frames(cands, k=FILL_FRAMES, exclude=(), clouded=()):
    """
    cands: {frame: dict(time, solved, wcs)}; frames with a WCS and a time count. Ends of the night first, then
    evenly in between; near each target time a solved frame is preferred within half the spacing.
    -> list of frames (chronological)
    """
    k = int(np.clip(k, *FILL_FRAMES_RANGE))
    ok = [(parse_time(d.get("time")), f, bool(d.get("solved"))) for f, d in cands.items()
          if d.get("wcs") is not None and f not in exclude and f not in clouded]
    ok = sorted((t, f, s) for t, f, s in ok if t is not None)
    if not ok:
        return []
    t0, t1 = ok[0][0], ok[-1][0]
    span = (t1 - t0).total_seconds()
    if span <= 0 or len(ok) <= k:
        return [f for _t, f, _s in ok][:k]
    targets = [span * i / (k - 1) for i in range(k)]
    half = span / (k - 1) / 2
    secs = [((t - t0).total_seconds(), f, s) for t, f, s in ok]
    out = []
    for tt in targets:
        free = [x for x in secs if x[1] not in out]
        if not free:
            break
        solved = [x for x in free if x[2] and abs(x[0] - tt) <= half]
        pick = min(solved or free, key=lambda x: abs(x[0] - tt))
        out.append(pick[1])
    return sorted(out, key=lambda f: next(s for s, g, _ in secs if g == f))


# ----------------------------------------------------------------------------- fill

def _bg(data):
    """Star-free background images (C, h, w) at BG_BIN."""
    from scipy.ndimage import median_filter
    d = np.asarray(data, np.float32)
    d = d[None] if d.ndim == 2 else d
    return np.stack([median_filter(_bin(np.nan_to_num(c), BG_BIN), size=3) for c in d])


def _sample(img, ys, xs, order=1):
    from scipy.ndimage import map_coordinates
    return map_coordinates(img, [ys, xs], order=order, mode="nearest")


class SkyFill:
    """
    Accumulates fill frames over the reference foreground (plus a seam band) and composites the sky layer.
    All pixel positions are reference pixels (0-based, FITS order).
    """

    def __init__(self, ref_data, ref_wcs, ref_mask, seam=SEAM_PX, step=GRID_STEP):
        from scipy.ndimage import distance_transform_edt
        ref = np.asarray(ref_data, np.float32)
        self.cube = ref[None] if ref.ndim == 2 else ref
        self.C, self.H, self.W = self.cube.shape
        self.mask = np.asarray(ref_mask, bool)
        self.seam = int(seam)
        # distance from the silhouette inside the reference sky (2× binned is precise enough)
        b2 = _bin(self.mask.astype(np.float32), 2) > 0.5
        d2 = distance_transform_edt(b2) * 2.0
        dfull = _upsample(d2.astype(np.float32), 2, (self.H, self.W))
        target = ~self.mask | (dfull <= self.seam)
        self.ty, self.tx = np.nonzero(target)
        self.ty = self.ty.astype(np.int32)
        self.tx = self.tx.astype(np.int32)
        fg = ~self.mask[self.ty, self.tx]
        self.fg = fg
        self.a = np.where(fg, 1.0, np.clip(1.0 - dfull[self.ty, self.tx] / max(1, self.seam), 0.0, 1.0)
                          ).astype(np.float32)
        del dfull
        # coarse grid of the reference -> sky
        self.nx = max(2, int(math.ceil((self.W - 1) / step)) + 1)
        self.ny = max(2, int(math.ceil((self.H - 1) / step)) + 1)
        gx, gy = np.linspace(0, self.W - 1, self.nx), np.linspace(0, self.H - 1, self.ny)
        X, Y = np.meshgrid(gx, gy)
        self.gra, self.gdec = ref_wcs.all_pix2world(X.ravel(), Y.ravel(), 0)
        self.gyi = self.ty * (self.ny - 1) / max(1, self.H - 1)
        self.gxi = self.tx * (self.nx - 1) / max(1, self.W - 1)
        self.sum = np.zeros((self.C, self.ty.size), np.float32)
        self.wsum = np.zeros(self.ty.size, np.float32)
        self.bg_ref = _bg(self.cube)
        self.frames = []

    # .................................................................. mapping
    def _grid(self, wcs):
        """Frame pixel of every grid point (NaN where the frame does not see it; round trip checked)."""
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fx, fy = wcs.all_world2pix(self.gra, self.gdec, 0, quiet=True)
            ra2, dec2 = wcs.all_pix2world(fx, fy, 0)
        from aaaa_common.lensmodel import radec_to_vec
        v1, v2 = radec_to_vec(self.gra, self.gdec), radec_to_vec(ra2, dec2)
        bad = ~np.isfinite(fx) | ~np.isfinite(fy) | ~(np.nan_to_num(np.sum(v1 * v2, axis=-1)) > math.cos(math.radians(0.1)))
        fx, fy = fx.copy(), fy.copy()
        fx[bad] = -1e9
        fy[bad] = -1e9
        return fx.reshape(self.ny, self.nx), fy.reshape(self.ny, self.nx)

    def _at(self, FX, FY, gyi, gxi):
        return _sample(FX, gyi, gxi), _sample(FY, gyi, gxi)

    # .................................................................. add
    def add(self, data, wcs, mask, name="", horizon_deg=HORIZON_DEG, feather_deg=FEATHER_DEG):
        """Add one fill frame (data (C,) H, W in FITS order, its WCS, its own sky mask). -> dict of stats"""
        from scipy.ndimage import distance_transform_edt
        d = np.asarray(data, np.float32)
        d = d[None] if d.ndim == 2 else d
        if d.shape[0] != self.C:
            d = np.repeat(d[:1], self.C, axis=0) if d.shape[0] == 1 else d[:self.C]
        Hf, Wf = d.shape[1:]
        scale = central_scale(wcs, (Hf, Wf))
        margin, feather = horizon_deg / scale, max(1.0, feather_deg / scale)
        fmask = np.asarray(mask, bool)
        mb = _bin(fmask.astype(np.float32), FINE_BIN) > 0.5
        dist = distance_transform_edt(mb).astype(np.float32) * FINE_BIN
        FX, FY = self._grid(wcs)

        def weight(fx, fy):
            inside = (fx >= 0) & (fy >= 0) & (fx <= Wf - 1) & (fy <= Hf - 1)
            iy = np.clip((fy / FINE_BIN).astype(np.int64), 0, dist.shape[0] - 1)
            ix = np.clip((fx / FINE_BIN).astype(np.int64), 0, dist.shape[1] - 1)
            dd = np.where(inside, dist[iy, ix], 0.0)
            return np.where(inside, np.clip((dd - margin) / feather, 0.0, 1.0), 0.0).astype(np.float32)

        # brightness plane from the overlap with the reference sky
        corr = self._match(d, FX, FY, weight, Hf, Wf)
        fx, fy = self._at(FX, FY, self.gyi, self.gxi)
        w = weight(fx, fy)
        sel = np.nonzero(w > 0)[0]
        if sel.size:
            xs, ys = self.tx[sel].astype(np.float64), self.ty[sel].astype(np.float64)
            for c in range(self.C):
                v = _sample(d[c], fy[sel], fx[sel])
                a0, a1, a2 = corr[c]
                v = v + (a0 + a1 * (xs / self.W) + a2 * (ys / self.H)).astype(np.float32)
                self.sum[c, sel] += w[sel] * v
            self.wsum[sel] += w[sel]
        st = dict(name=name, covered=float(np.mean(w[self.fg] > 0)) if self.fg.any() else 0.0,
                  offset=[round(float(c[0]), 4) for c in corr])
        self.frames.append(st)
        return st

    def _match(self, d, FX, FY, weight, Hf, Wf):
        """Per channel (a0, a1, a2): reference − frame ≈ a0 + a1·x/W + a2·y/H, from 64 px block medians."""
        step = BLOCK // 2
        gy, gx = np.mgrid[step // 2:self.H:step, step // 2:self.W:step]
        gy, gx = gy.ravel(), gx.ravel()
        sky = self.mask[gy, gx]
        gy, gx = gy[sky], gx[sky]
        zero = [(0.0, 0.0, 0.0)] * self.C
        if gy.size == 0:
            return zero
        gyi = gy * (self.ny - 1) / max(1, self.H - 1)
        gxi = gx * (self.nx - 1) / max(1, self.W - 1)
        fx, fy = self._at(FX, FY, gyi, gxi)
        ok = weight(fx, fy) > 0
        if not ok.any():
            return zero
        gy, gx, fx, fy = gy[ok], gx[ok], fx[ok], fy[ok]
        bgf = _bg(d)
        blk = (gy // BLOCK) * (self.W // BLOCK + 1) + gx // BLOCK
        ub, inv = np.unique(blk, return_inverse=True)
        out = []
        for c in range(self.C):
            r = _sample(self.bg_ref[c], gy / BG_BIN, gx / BG_BIN)
            f = _sample(bgf[c], fy / BG_BIN, fx / BG_BIN)
            diff = r - f
            med = np.array([np.median(diff[inv == i]) for i in range(ub.size)])
            if ub.size < MIN_BLOCKS:
                out.append((float(np.median(diff)), 0.0, 0.0))
                continue
            cx = np.array([np.mean(gx[inv == i]) for i in range(ub.size)]) / self.W
            cy = np.array([np.mean(gy[inv == i]) for i in range(ub.size)]) / self.H
            A = np.stack([np.ones_like(cx), cx, cy], axis=1)
            coef, *_ = np.linalg.lstsq(A, med, rcond=None)
            res = med - A @ coef                               # one robust pass: drop outlier blocks
            keep = np.abs(res) <= 3 * (1.4826 * np.median(np.abs(res)) + 1e-12)
            if keep.sum() >= MIN_BLOCKS:
                coef, *_ = np.linalg.lstsq(A[keep], med[keep], rcond=None)
            out.append(tuple(float(v) for v in coef))
        return out

    # .................................................................. result
    def result(self):
        """-> (image (C, H, W) float32, coverage mask (H, W) bool, stats dict)"""
        out = self.cube.copy()
        filled = self.wsum > 0
        fill = np.zeros_like(self.sum)
        fill[:, filled] = self.sum[:, filled] / self.wsum[filled]
        fg, a = self.fg, self.a
        ty, tx = self.ty, self.tx
        for c in range(self.C):
            cur = out[c, ty, tx]
            v = np.where(fg, np.where(filled, fill[c], 0.0), np.where(filled, cur * (1 - a) + fill[c] * a, cur))
            out[c, ty, tx] = v
        cov = self.mask.copy()
        cov[ty[fg & filled], tx[fg & filled]] = True
        n_fg = int(fg.sum())
        stats = dict(fg_px=n_fg, filled=float((fg & filled).sum() / n_fg) if n_fg else 1.0,
                     sky=float(cov.mean()), frames=list(self.frames))
        return out, cov, stats
