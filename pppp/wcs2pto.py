"""
wcs2pto  -  Siril-Script (sirilpy, Siril >= 1.4), auch ohne Siril per Kommandozeile
=====================================================================================

Creates control points for a Hugin project (.pto) from the plate-solve solutions
(WCS incl. SIP) of the individual panels of a Milky Way panorama.

Requirements:
  - panels stacked, saved linear as FITS (background extraction ok, NO crop)
  - each panel solved locally with Astrometry.net: "save distortion" (SIP) on,
    "downsample" off, auto-crop off
  - TIFFs for Hugin exactly the same size as the solved FITS
  - Hugin project with all panels created and saved

Assignment TIFF -> FITS via the file name (panel01.tif -> panel01.fit / .fits / .fts).

Foreground (optional, combinable):
  - mask file next to FITS or TIFF: <name>_mask.png / .tif / .jpg
    white = sky, black = foreground, in TIFF orientation (top = top)
  - sky boundary per panel as Hugin Y (pixel row from the top), e.g.
        panel01=2400, panel02=2550, *=2700        (* = alle übrigen)
  - exclude the bottom border of each panel in percent

Result (next to the .pto):
  <projekt>_wcs.pto            copy with control points (original stays unchanged)
  <projekt>_wcs.log.txt        log per image pair
  <projekt>_wcs_preview/       optional: preview PNG per image pair with numbered points

Usage:
  - in Siril: Scripts -> Python scripts -> wcs2pto  (dialog)
  - command line:  python wcs2pto.py projekt.pto [--fits-dir DIR] [--radius 5] ...
                    python wcs2pto.py --help
"""

import os
import re
import sys
import json
import argparse
import warnings

VERSION = "1.0"

try:
    import sirilpy as s
    from sirilpy import tksiril
    HAVE_SIRIL = True
except ImportError:
    s = None
    tksiril = None
    HAVE_SIRIL = False

if HAVE_SIRIL and __name__ == "__main__":
    s.ensure_installed("scipy")
    s.ensure_installed("astropy")
    s.ensure_installed("pillow")
    s.ensure_installed("tifffile")

import numpy as np  # noqa: E402
from scipy.ndimage import gaussian_filter, maximum_filter, zoom  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402
from astropy.io import fits  # noqa: E402
from astropy.wcs import WCS, FITSFixedWarning, NoConvergence  # noqa: E402
from astropy.utils.exceptions import AstropyWarning  # noqa: E402

warnings.simplefilter("ignore", FITSFixedWarning)
warnings.simplefilter("ignore", AstropyWarning)

FITS_EXT = (".fit", ".fits", ".fts")
MASK_EXT = (".png", ".tif", ".tiff", ".jpg", ".jpeg")

DEFAULTS = dict(
    radius=5.0,          # search radius when locking on (px)
    points=40,           # control points per image pair
    snr=8.0,             # minimum SNR of the stars
    max_stars=2000,      # brightest usable stars per panel
    min_sep=10.0,        # minimum distance to neighbouring stars of similar brightness (px)
    max_elong=1.8,       # max. elongation (stars at the edge with 16 mm are slightly elongated)
    sat=0.95,            # saturation: peak >= sat * image maximum -> discarded
    exclude_bottom=0.0,  # exclude the bottom border of each panel (%)
    sky_limits="",       # sky boundary per panel (Hugin Y), "name=Y, *=Y"
    flip="auto",         # row direction FITS->Hugin: auto / yes / no
    replace=False,       # remove existing control points in the copy
    preview=True,        # preview PNG per pair
)


# =============================================================================
# logging
# =============================================================================

class Logger:
    def __init__(self, siril=None):
        self.siril = siril
        self.lines = []

    def __call__(self, msg):
        self.lines.append(msg)
        if self.siril is not None:
            try:
                self.siril.log(msg)
                return
            except Exception:
                pass
        print(msg, flush=True)

    def progress(self, msg, frac):
        if self.siril is not None:
            try:
                self.siril.update_progress(msg, float(frac))
            except Exception:
                pass


# =============================================================================
# PTO
# =============================================================================

def parse_pto(path):
    """-> (lines, images); images = [{idx, name, path, w, h}] in Hugin order."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    base = os.path.dirname(os.path.abspath(path))
    images = []
    for ln in lines:
        if not ln.startswith("i "):
            continue
        m_n = re.search(r'\bn"([^"]*)"', ln)
        m_w = re.search(r"\bw(\d+)", ln)
        m_h = re.search(r"\bh(\d+)", ln)
        if not (m_n and m_w and m_h):
            raise RuntimeError(f"Bildzeile in der .pto nicht lesbar: {ln[:80]}")
        name = m_n.group(1)
        p = name if os.path.isabs(name) else os.path.normpath(os.path.join(base, name))
        images.append(dict(idx=len(images), name=os.path.basename(name), path=p,
                           w=int(m_w.group(1)), h=int(m_h.group(1))))
    if len(images) < 2:
        raise RuntimeError("Die .pto enthält weniger als zwei Bilder.")
    return lines, images


def write_pto(lines, cps, out_path, replace=False):
    """Write control points after '# control points' (or at the end) of a copy."""
    out = [ln for ln in lines if not (replace and ln.startswith("c "))]
    new = [f"c n{a} N{b} x{xa:.3f} y{ya:.3f} X{xb:.3f} Y{yb:.3f} t0"
           for a, b, xa, ya, xb, yb in cps]
    pos = None
    for k, ln in enumerate(out):
        if ln.strip().lower().startswith("# control points"):
            pos = k + 1
            while pos < len(out) and out[pos].startswith("c "):
                pos += 1
            break
    if pos is None:
        out = out + ["", "# control points (wcs2pto)"] + new
    else:
        out = out[:pos] + new + out[pos:]
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")


def parse_sky_limits(text):
    """'panel01=2400, *=2700' -> {'panel01': 2400, '*': 2700}"""
    res = {}
    for part in re.split(r"[;,\n]+", text or ""):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise RuntimeError(f"Himmelsgrenze unverständlich: '{part}' (Format name=Y)")
        k, v = part.split("=", 1)
        res[os.path.splitext(k.strip())[0].lower()] = float(v)
    return res


# =============================================================================
# find / load files
# =============================================================================

def find_fits(stem, fits_dir):
    """FITS for the TIFF name: exact name, otherwise longest common-prefix match."""
    cands = [f for f in os.listdir(fits_dir) if f.lower().endswith(FITS_EXT)]
    st = stem.lower()
    for f in cands:
        if os.path.splitext(f)[0].lower() == st:
            return os.path.join(fits_dir, f)
    best, blen = None, 0
    for f in cands:
        fs = os.path.splitext(f)[0].lower()
        if st.startswith(fs) or fs.startswith(st):
            ln = min(len(fs), len(st))
            if ln > blen:
                best, blen = f, ln
    return os.path.join(fits_dir, best) if best else None


def find_mask(stem, dirs):
    for d in dirs:
        for ext in MASK_EXT:
            for nm in (f"{stem}_mask{ext}", f"{stem}-mask{ext}"):
                p = os.path.join(d, nm)
                if os.path.exists(p):
                    return p
    return None


def load_fits(path):
    """-> (lum float32 (H,W) in FITS array orientation, WCS, header)"""
    with fits.open(path, memmap=False) as hdul:
        hdu = next((h for h in hdul if h.data is not None), None)
        if hdu is None:
            raise RuntimeError(f"{os.path.basename(path)}: keine Bilddaten")
        hdr = hdu.header.copy()
        data = np.asarray(hdu.data, dtype=np.float32)
    if data.ndim == 3:
        data = data.mean(axis=0)
    data = np.nan_to_num(data)
    w = WCS(hdr, naxis=2)
    if not w.has_celestial or not w.wcs.ctype[0]:
        raise RuntimeError(f"{os.path.basename(path)}: kein WCS (nicht plate-gesolvt?)")
    return data, w, hdr


def read_image_lum(path):
    """Any TIFF/PNG (also 16-bit RGB) as luminance float32, top = top."""
    arr = None
    if path.lower().endswith((".tif", ".tiff")):
        try:
            import tifffile
            arr = tifffile.imread(path)
        except Exception:
            arr = None
    if arr is None:
        from PIL import Image
        with Image.open(path) as im:
            arr = np.asarray(im)
    arr = np.asarray(arr)
    if arr.ndim == 3:
        if arr.shape[0] in (3, 4) and arr.shape[-1] not in (3, 4):
            arr = np.moveaxis(arr, 0, -1)
        arr = arr[..., :3].astype(np.float32).mean(axis=-1)
    return arr.astype(np.float32)


# =============================================================================
# star detection
# =============================================================================

def background(img, block=64):
    """Rough background via block median, smoothly upscaled."""
    H, W = img.shape
    hb, wb = max(1, H // block), max(1, W // block)
    a = img[:hb * block, :wb * block].reshape(hb, block, wb, block)
    med = np.median(a.transpose(0, 2, 1, 3).reshape(hb, wb, -1), axis=2)
    med = gaussian_filter(med, 1.0)
    bg = zoom(med, (H / hb, W / wb), order=1)
    return bg[:H, :W] if bg.shape[0] >= H and bg.shape[1] >= W else \
        np.pad(bg, ((0, max(0, H - bg.shape[0])), (0, max(0, W - bg.shape[1]))), mode="edge")


def mad_sigma(a):
    a = a[::7, ::7].ravel() if a.ndim == 2 else a
    m = np.median(a)
    return 1.4826 * float(np.median(np.abs(a - m))) + 1e-12


def detect_stars(lum, p, sky=None, half=3):
    """
    -> dict(x, y, flux, usable, iso) ; x/y 0-based in FITS array coordinates
       (sub-pixel centroid). 'usable' = bright, not saturated, point-like, in the sky.
       'all_x/all_y/all_flux' = all candidates (for uniqueness/distance checks).
    """
    H, W = lum.shape
    res = lum - background(lum)
    sig = mad_sigma(res)
    sm = gaussian_filter(res, 1.0)
    sig_sm = mad_sigma(sm)
    peaks = (sm == maximum_filter(sm, size=2 * half + 1)) & (sm > p["snr"] * sig_sm)
    b = half + 2
    peaks[:b] = peaks[-b:] = False
    peaks[:, :b] = peaks[:, -b:] = False
    ys, xs = np.nonzero(peaks)
    if len(xs) == 0:
        return None
    order = np.argsort(sm[ys, xs])[::-1][:max(4 * p["max_stars"], 8000)]
    ys, xs = ys[order], xs[order]

    d = np.arange(-half, half + 1)
    dy, dx = np.meshgrid(d, d, indexing="ij")
    patch = res[ys[:, None, None] + dy, xs[:, None, None] + dx]
    wgt = np.clip(patch - 2.0 * sig, 0.0, None)
    tot = wgt.sum(axis=(1, 2)) + 1e-12
    cx = (wgt * dx).sum(axis=(1, 2)) / tot
    cy = (wgt * dy).sum(axis=(1, 2)) / tot
    mxx = (wgt * (dx - cx[:, None, None]) ** 2).sum(axis=(1, 2)) / tot
    myy = (wgt * (dy - cy[:, None, None]) ** 2).sum(axis=(1, 2)) / tot
    mxy = (wgt * (dx - cx[:, None, None]) * (dy - cy[:, None, None])).sum(axis=(1, 2)) / tot
    tr, det = mxx + myy, mxx * myy - mxy ** 2
    disc = np.sqrt(np.clip(tr * tr / 4 - det, 0, None))
    l1, l2 = tr / 2 + disc, np.clip(tr / 2 - disc, 1e-6, None)
    elong = np.sqrt(l1 / l2)

    peak_raw = lum[ys, xs]
    sat_level = p["sat"] * float(np.percentile(lum, 99.999) if lum.size > 1e5 else lum.max())
    sat_level = max(sat_level, p["sat"] * float(lum.max()))
    hot = sm[ys, xs] / (res[ys, xs] + 1e-12) < 0.3      # single pixel -> hot pixel
    ok = (~hot) & (peak_raw < sat_level) & (elong < p["max_elong"]) & (np.abs(cx) < 1.5) & \
        (np.abs(cy) < 1.5)
    x = xs + cx
    y = ys + cy
    if sky is not None:
        ok &= sky[ys, xs]

    # isolation: no similarly bright neighbour (>= 25 % flux) within min_sep
    tree = cKDTree(np.c_[x, y])
    iso = np.zeros(len(x), bool)
    idx_ok = np.nonzero(ok)[0][:p["max_stars"]]
    for i in idx_ok:
        nb = tree.query_ball_point((x[i], y[i]), p["min_sep"])
        iso[i] = all(j == i or tot[j] < 0.25 * tot[i] for j in nb)
    usable = np.zeros(len(x), bool)
    usable[idx_ok] = True
    usable &= iso
    return dict(x=x, y=y, flux=tot, usable=usable, tree=tree, sigma=sig)


# =============================================================================
# geometry
# =============================================================================

def pix2world(w, x, y):
    ra, dec = w.all_pix2world(np.asarray(x, float), np.asarray(y, float), 0)
    return ra, dec


def world2pix(w, ra, dec):
    try:
        x, y = w.all_world2pix(ra, dec, 0, maxiter=40, tolerance=1e-4, adaptive=True,
                               detect_divergence=True, quiet=True)
    except NoConvergence as e:
        x, y = e.best_solution.T
    return np.asarray(x, float), np.asarray(y, float)


def unit(ra, dec):
    ra, dec = np.radians(ra), np.radians(dec)
    return np.c_[np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)]


def field(w, W, H):
    """Centre (unit vector) and radius (degrees) of the image field."""
    cra, cdec = pix2world(w, [(W - 1) / 2], [(H - 1) / 2])
    xs = [0, W - 1, 0, W - 1, (W - 1) / 2, (W - 1) / 2, 0, W - 1]
    ys = [0, 0, H - 1, H - 1, 0, H - 1, (H - 1) / 2, (H - 1) / 2]
    ra, dec = pix2world(w, xs, ys)
    c = unit(cra, cdec)[0]
    ang = np.degrees(np.arccos(np.clip(unit(ra, dec) @ c, -1, 1)))
    return c, float(ang.max())


def poly_terms(x, y, W, H):
    u, v = (x - W / 2) / W, (y - H / 2) / H
    return np.c_[np.ones_like(u), u, v, u * u, u * v, v * v]


def fit_correction(px, py, ax, ay, W, H):
    """Robust correction prediction -> measured (quadratic, otherwise shift)."""
    n = len(px)
    if n == 0:
        return lambda x, y: (x, y), "keine"
    if n < 12:
        dx, dy = np.median(ax - px), np.median(ay - py)
        return lambda x, y: (x + dx, y + dy), f"Verschiebung {dx:+.2f}/{dy:+.2f} px"
    keep = np.ones(n, bool)
    for _ in range(4):
        A = poly_terms(px[keep], py[keep], W, H)
        cxs, *_r = np.linalg.lstsq(A, (ax - px)[keep], rcond=None)
        cys, *_r = np.linalg.lstsq(A, (ay - py)[keep], rcond=None)
        Af = poly_terms(px, py, W, H)
        r = np.hypot(ax - px - Af @ cxs, ay - py - Af @ cys)
        lim = max(0.7, 3.0 * 1.4826 * np.median(r[keep]))
        nk = r < lim
        if nk.sum() < 12 or (nk == keep).all():
            break
        keep = nk

    def corr(x, y, cxs=cxs, cys=cys):
        A = poly_terms(np.asarray(x, float), np.asarray(y, float), W, H)
        return x + A @ cxs, y + A @ cys
    return corr, f"quadratisch aus {int(keep.sum())} Sternen"


# =============================================================================
# core
# =============================================================================

def sky_mask_for(img, p, limits, H, W, flip, log):
    """Sky mask in FITS array orientation (True = sky) or None."""
    m = np.ones((H, W), bool)
    used = False
    stem = os.path.splitext(img["name"])[0]
    if img.get("mask"):
        mk = read_image_lum(img["mask"])
        if mk.shape != (H, W):
            raise RuntimeError(f"Maske {os.path.basename(img['mask'])} hat {mk.shape[1]}x"
                               f"{mk.shape[0]}, Bild {W}x{H}")
        mk = mk > (0.5 * float(mk.max()))
        m &= np.flipud(mk) if flip else mk
        used = True
        log(f"  Maske: {os.path.basename(img['mask'])}")
    lim = limits.get(stem.lower(), limits.get("*"))
    if p["exclude_bottom"] > 0:
        lb = H * (1.0 - p["exclude_bottom"] / 100.0)
        lim = lb if lim is None else min(lim, lb)
    if lim is not None:
        hy = np.arange(H)                     # Hugin row (from the top)
        rows_sky = hy < lim
        fits_rows = rows_sky[::-1] if flip else rows_sky
        m &= fits_rows[:, None]
        used = True
        log(f"  Himmel nur oberhalb Hugin-Y {lim:.0f}")
    return m if used else None


def decide_flip(img, hdr, lum, st, p, log):
    """Determine the row direction FITS -> Hugin and check it against the TIFF."""
    if p["flip"] in ("yes", "no"):
        return p["flip"] == "yes"
    ro = str(hdr.get("ROWORDER", "BOTTOM-UP")).strip().upper()
    flip_hdr = ro != "TOP-DOWN"
    H, W = lum.shape
    if st is None or not os.path.exists(img["path"]):
        return flip_hdr
    try:
        tif = read_image_lum(img["path"])
    except Exception as e:
        log(f"  TIFF nicht lesbar ({e}) – Zeilenrichtung aus ROWORDER: {ro}")
        return flip_hdr
    if tif.shape != (H, W):
        raise RuntimeError(f"{img['name']}: TIFF {tif.shape[1]}x{tif.shape[0]} ≠ FITS {W}x{H} "
                           "(TIFF muss exakt so groß sein wie das gelöste FITS)")
    idx = np.nonzero(st["usable"])[0][:60]
    scores = {}
    for flip in (True, False):
        sc = []
        for i in idx:
            xi = int(round(st["x"][i]))
            yi = int(round(H - 1 - st["y"][i] if flip else st["y"][i]))
            if 8 <= xi < W - 8 and 8 <= yi < H - 8:
                core = tif[yi - 1:yi + 2, xi - 1:xi + 2].max()
                ring = np.median(tif[yi - 8:yi + 9, xi - 8:xi + 9])
                sc.append(core - ring)
        scores[flip] = float(np.median(sc)) if sc else 0.0
    best = scores[True] >= scores[False]
    hi, lo = max(scores.values()), min(scores.values())
    sure = hi > 0 and (lo <= 0 or hi / max(lo, 1e-12) > 2.0)
    log(f"  Zeilenrichtung am TIFF geprüft: {'gespiegelt (bottom-up)' if best else 'gleich (top-down)'}"
        f"{'' if sure else ' – UNSICHER'} (ROWORDER {ro})")
    return best if sure else flip_hdr


def match_pair(A, B, p):
    """
    Map stars from A to B via WCS, lock on, check.
    -> dict(xa, ya, xb, yb, d) (FITS array coordinates) and statistics
    """
    stats = dict(kand=0, mehrdeutig=0, rueck=0, ausreisser=0, korr="")
    sa, sb = A["stars"], B["stars"]
    ia = np.nonzero(sa["usable"])[0]
    if len(ia) == 0:
        return None, stats
    # only stars within the field radius of B (prevents wrong projections)
    ang = np.degrees(np.arccos(np.clip(A["uvec"][ia] @ B["center"], -1, 1)))
    ia = ia[ang < B["radius"]]
    if len(ia) == 0:
        return None, stats
    px, py = world2pix(B["wcs"], A["ra"][ia], A["dec"][ia])
    H, W = B["shape"]
    r1 = max(3.0 * p["radius"], 15.0)
    inside = np.isfinite(px) & np.isfinite(py) & (px >= 2) & (py >= 2) & \
        (px < W - 3) & (py < H - 3)
    if B["sky"] is not None:
        xi = np.clip(np.round(px).astype(int), 0, W - 1)
        yi = np.clip(np.round(py).astype(int), 0, H - 1)
        inside &= np.where(inside, B["sky"][yi, xi], False)
    ia, px, py = ia[inside], px[inside], py[inside]
    stats["kand"] = len(ia)
    if len(ia) < 3:
        return None, stats

    bx, by, bflux, busable = sb["x"], sb["y"], sb["flux"], sb["usable"]
    bright = bflux >= 0.25 * np.median(bflux[busable]) if busable.any() else bflux > 0

    def snap(qx, qy, rad, isoreq):
        out = np.full(len(qx), -1)
        for k, (x, y) in enumerate(zip(qx, qy)):
            nb = [j for j in sb["tree"].query_ball_point((x, y), rad) if bright[j]]
            if len(nb) == 1 and busable[nb[0]]:
                out[k] = nb[0]
            elif len(nb) > 1 and isoreq:
                out[k] = -2
        return out

    # pass 1: large radius, only to estimate the residual deviation
    j1 = snap(px, py, r1, True)
    ok1 = j1 >= 0
    corr, stats["korr"] = fit_correction(px[ok1], py[ok1], bx[j1[ok1]], by[j1[ok1]], W, H)
    # pass 2: corrected prediction, search radius
    cx, cy = corr(px, py)
    j2 = snap(cx, cy, p["radius"], True)
    stats["mehrdeutig"] = int((j2 == -2).sum())
    ok = j2 >= 0
    ia, cx, cy, jb = ia[ok], cx[ok], cy[ok], j2[ok]
    if len(ia) == 0:
        return None, stats

    # check back B -> A: must land on the starting star again
    ra, dec = B["ra_all"](jb)
    qx, qy = world2pix(A["wcs"], ra, dec)
    back = np.full(len(jb), False)
    for k, (x, y) in enumerate(zip(qx, qy)):
        if not (np.isfinite(x) and np.isfinite(y)):
            continue
        dd, jj = sa["tree"].query((x, y), k=1, distance_upper_bound=r1)
        back[k] = np.isfinite(dd) and jj == ia[k]
    stats["rueck"] = int((~back).sum())
    ia, cx, cy, jb = ia[back], cx[back], cy[back], jb[back]

    # unique assignment of B star
    _u, first = np.unique(jb, return_index=True)
    keep = np.zeros(len(jb), bool)
    keep[first] = True
    cnt = np.bincount(jb, minlength=len(bx))
    keep &= cnt[jb] == 1
    ia, cx, cy, jb = ia[keep], cx[keep], cy[keep], jb[keep]

    d = np.hypot(bx[jb] - cx, by[jb] - cy)
    if len(d) >= 5:
        med = float(np.median(d))
        lim = max(1.0, 3.0 * med)
        good = d <= lim
        stats["ausreisser"] = int((~good).sum())
        ia, jb, d = ia[good], jb[good], d[good]
    return dict(xa=sa["x"][ia], ya=sa["y"][ia], xb=bx[jb], yb=by[jb], d=d), stats


def select_grid(m, n_target, W, H):
    """Even selection across the overlap (grid in A)."""
    n = len(m["d"])
    if n <= n_target:
        return np.arange(n)
    x, y = m["xa"], m["ya"]
    x0, x1, y0, y1 = x.min(), x.max() + 1e-3, y.min(), y.max() + 1e-3
    aspect = (x1 - x0) / max(y1 - y0, 1.0)
    cells = n_target * 1.4
    ny = max(1, int(round(np.sqrt(cells / max(aspect, 1e-3)))))
    nx = max(1, int(round(cells / ny)))
    gx = np.minimum(((x - x0) / (x1 - x0) * nx).astype(int), nx - 1)
    gy = np.minimum(((y - y0) / (y1 - y0) * ny).astype(int), ny - 1)
    cell = gy * nx + gx
    chosen = []
    for c in np.unique(cell):
        k = np.nonzero(cell == c)[0]
        chosen.append(k[np.argmin(m["d"][k])])
    chosen = np.array(chosen)
    if len(chosen) > n_target:
        sel = np.linspace(0, len(chosen) - 1, n_target).round().astype(int)
        chosen = chosen[np.argsort(cell[chosen])][sel]
    return np.sort(chosen)


def stretch8(lum):
    bg = np.median(lum[::7, ::7])
    sig = mad_sigma(lum)
    a = np.clip((lum - bg) / (40 * sig + 1e-12), 0, None)
    a = np.arcsinh(a * 10) / np.arcsinh(10)
    return (np.clip(a, 0, 1) * 255).astype(np.uint8)


def save_preview(path, A, B, pts, height=900):
    from PIL import Image, ImageDraw
    ims = []
    for P, xs, ys in ((A, pts[0], pts[1]), (B, pts[2], pts[3])):
        img8 = stretch8(P["lum"])
        if P["flip"]:
            img8 = np.flipud(img8)
        im = Image.fromarray(img8).convert("RGB")
        sc = height / im.height
        im = im.resize((max(1, int(im.width * sc)), height), Image.BILINEAR)
        dr = ImageDraw.Draw(im)
        H = P["shape"][0]
        for k, (x, y) in enumerate(zip(xs, ys)):
            hy = (H - 1 - y) if P["flip"] else y
            u, v = x * sc, hy * sc
            dr.ellipse([u - 7, v - 7, u + 7, v + 7], outline=(0, 255, 0), width=2)
            dr.text((u + 9, v - 7), str(k + 1), fill=(255, 255, 0))
        dr.text((8, 8), P["name"], fill=(255, 255, 255))
        ims.append(im)
    out = Image.new("RGB", (ims[0].width + ims[1].width + 10, height), (40, 40, 40))
    out.paste(ims[0], (0, 0))
    out.paste(ims[1], (ims[0].width + 10, 0))
    out.save(path)


def match_images(images, fits_dir, p, log, prev_dir, limits):
    """Match ordered image descriptors, preserving indices and TIFF coordinates."""
    panels = []
    for k, img in enumerate(images):
        log.progress(f"wcs2pto: Panel {k + 1}/{len(images)}", 0.05 + 0.45 * k / len(images))
        stem = os.path.splitext(img["name"])[0]
        fp = img["fits"] if "fits" in img else find_fits(stem, fits_dir)
        log(f"[{img['idx']}] {img['name']}  ->  {os.path.basename(fp) if fp else 'KEIN FITS'}")
        if not fp:
            panels.append(None)
            continue
        try:
            lum, w, hdr = load_fits(fp)
        except RuntimeError as e:
            log(f"  übersprungen: {e}")
            panels.append(None)
            continue
        H, W = lum.shape
        if (W, H) != (img["w"], img["h"]):
            raise RuntimeError(f"{img['name']}: Hugin {img['w']}x{img['h']} ≠ FITS {W}x{H} "
                               "(kein Crop, TIFF muss so groß wie das FITS sein)")
        log(f"  {W}x{H}, SIP: {'ja' if w.sip is not None else 'NEIN (Rand ungenau)'}")
        img["mask"] = find_mask(stem, [os.path.dirname(img["path"]), fits_dir])
        st0 = detect_stars(lum, dict(p, max_stars=200))
        flip = decide_flip(img, hdr, lum, st0, p, log)
        sky = sky_mask_for(img, p, limits, H, W, flip, log)
        st = detect_stars(lum, p, sky)
        if st is None or not st["usable"].any():
            log("  keine nutzbaren Sterne gefunden")
            panels.append(None)
            continue
        iu = np.nonzero(st["usable"])[0]
        ra = np.full(len(st["x"]), np.nan)
        dec = np.full(len(st["x"]), np.nan)
        ra[iu], dec[iu] = pix2world(w, st["x"][iu], st["y"][iu])
        uvec = np.zeros((len(st["x"]), 3))
        uvec[iu] = unit(ra[iu], dec[iu])
        c, rad = field(w, W, H)
        log(f"  {len(iu)} nutzbare Sterne (von {len(st['x'])} Kandidaten), Feldradius {rad:.1f}°")

        def ra_all(j, w=w, st=st):
            return pix2world(w, st["x"][j], st["y"][j])
        panels.append(dict(name=img["name"], idx=img["idx"], wcs=w, lum=lum, shape=(H, W),
                           stars=st, ra=ra, dec=dec, uvec=uvec, center=c, radius=rad,
                           sky=sky, flip=flip, ra_all=ra_all))

    cps, summary = [], []
    pairs = [(a, b) for a in range(len(panels)) for b in range(a + 1, len(panels))]
    for n, (a, b) in enumerate(pairs):
        A, B = panels[a], panels[b]
        log.progress(f"wcs2pto: Paar {n + 1}/{len(pairs)}", 0.5 + 0.45 * n / max(1, len(pairs)))
        if A is None or B is None:
            continue
        sep = np.degrees(np.arccos(np.clip(A["center"] @ B["center"], -1, 1)))
        if sep > A["radius"] + B["radius"]:
            continue
        m, stt = match_pair(A, B, p)
        if m is None or len(m["d"]) < 4:
            if stt["kand"] >= 3:
                log(f"Paar {a}–{b}: zu wenige sichere Treffer ({0 if m is None else len(m['d'])}"
                    f" von {stt['kand']} Kandidaten) – übersprungen")
            continue
        sel = select_grid(m, int(p["points"]), *A["shape"][::-1])
        HA, HB = A["shape"][0], B["shape"][0]
        xa, ya, xb, yb, d = (m[k][sel] for k in ("xa", "ya", "xb", "yb", "d"))
        hya = (HA - 1 - ya) if A["flip"] else ya
        hyb = (HB - 1 - yb) if B["flip"] else yb
        for k in range(len(sel)):
            cps.append((A["idx"], B["idx"], xa[k], hya[k], xb[k], hyb[k]))
        msg = (f"Paar {a}–{b} ({A['name']} / {B['name']}): {len(sel)} Punkte "
               f"(von {len(m['d'])} Treffern, {stt['kand']} Kandidaten) · Einrasten "
               f"Ø {d.mean():.2f} / max {d.max():.2f} px · Korrektur {stt['korr']} · verworfen: "
               f"{stt['mehrdeutig']} mehrdeutig, {stt['rueck']} Rückprüfung, "
               f"{stt['ausreisser']} Ausreißer")
        log(msg)
        summary.append(msg)
        if p["preview"]:
            os.makedirs(prev_dir, exist_ok=True)
            save_preview(os.path.join(prev_dir, f"paar_{a:02d}_{b:02d}.png"), A, B,
                         (xa, ya, xb, yb))

    if not cps:
        raise RuntimeError("Keine Kontrollpunkte gefunden – Solving, Überlappung und "
                           "Parameter prüfen.")
    return cps, summary


def run(pto_path, fits_dir=None, out_path=None, p=None, log=None):
    p = dict(DEFAULTS, **(p or {}))
    log = log or Logger()
    pto_path = os.path.abspath(pto_path)
    fits_dir = fits_dir or os.path.dirname(pto_path)
    stem_pto = os.path.splitext(pto_path)[0]
    out_path = out_path or f"{stem_pto}_wcs.pto"
    if os.path.abspath(out_path) == pto_path:
        raise RuntimeError("Ausgabe darf nicht die Original-.pto sein.")
    limits = parse_sky_limits(p["sky_limits"])

    log(f"wcs2pto {VERSION}: {os.path.basename(pto_path)}, FITS aus {fits_dir}")
    lines, images = parse_pto(pto_path)
    log(f"{len(images)} Bilder in der .pto")

    cps, summary = match_images(images, fits_dir, p, log, f"{stem_pto}_wcs_preview", limits)
    write_pto(lines, cps, out_path, p["replace"])
    connected = {i for c in cps for i in c[:2]}
    missing = [im["name"] for im in images if im["idx"] not in connected]
    log(f"Fertig: {len(cps)} Kontrollpunkte in {len(summary)} Bildpaaren -> {out_path}")
    if missing:
        log("WARNUNG: ohne Kontrollpunkte: " + ", ".join(missing))
    try:
        with open(os.path.splitext(out_path)[0] + ".log.txt", "w", encoding="utf-8") as fh:
            fh.write("\n".join(log.lines) + "\n")
    except OSError:
        pass
    log.progress("wcs2pto: fertig", 1.0)
    return out_path, cps


# =============================================================================
# settings
# =============================================================================

def settings_path():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "siril-wcs2pto", "settings.json")


def load_settings():
    try:
        with open(settings_path(), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_settings(d):
    try:
        os.makedirs(os.path.dirname(settings_path()), exist_ok=True)
        with open(settings_path(), "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=2, ensure_ascii=False)
    except OSError:
        pass


# =============================================================================
# GUI (in Siril)
# =============================================================================

FIELDS = [
    ("radius", "Suchradius (px)",
     "Wie weit um die WCS-Vorhersage nach dem Stern gesucht wird (nach Restkorrektur)."),
    ("points", "Punkte pro Bildpaar", "Zielanzahl, gleichmäßig über die Überlappung verteilt."),
    ("snr", "Mindest-SNR", "Schwächere Sterne werden ignoriert."),
    ("max_stars", "Max. Sterne je Panel", "Nur die hellsten nutzbaren Sterne werden verwendet."),
    ("min_sep", "Mindestabstand (px)",
     "Kein ähnlich heller Nachbarstern in diesem Umkreis (Eindeutigkeit)."),
    ("max_elong", "Max. Elongation", "Länglichere Sterne (Koma, Trails) werden verworfen."),
    ("exclude_bottom", "Unteren Rand ausschließen (%)",
     "Pauschal für alle Panels, z. B. Horizont-Streifen (Refraktion, Vordergrund)."),
]


def gui_main():
    from aaaa_common import desktop
    desktop.launch()
    if desktop.qt:
        from aaaa_common import qt_controls as tk
        from aaaa_common.qt_controls import ttk, filedialog, messagebox
    else:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
    root = tk.Tk()
    root.title(f"wcs2pto v{VERSION}")
    root.resizable(False, False)

    siril = None
    if HAVE_SIRIL:
        try:
            siril = s.SirilInterface()
            siril.connect()
        except Exception:
            siril = None
    log = Logger(siril)
    st = dict(DEFAULTS, **load_settings())

    frm = ttk.Frame(root, padding=10)
    frm.pack(fill=tk.BOTH, expand=True)
    v_pto = tk.StringVar(value=st.get("pto", ""))
    v_fits = tk.StringVar(value=st.get("fits_dir", ""))

    def pick_pto():
        f = filedialog.askopenfilename(title="Hugin-Projekt wählen",
                                       filetypes=[("Hugin", "*.pto"), ("Alle", "*.*")])
        if f:
            v_pto.set(f)
            if not v_fits.get():
                v_fits.set(os.path.dirname(f))

    def pick_fits():
        d = filedialog.askdirectory(title="Ordner mit den gelösten FITS")
        if d:
            v_fits.set(d)

    r = 0
    ttk.Label(frm, text="Hugin-Projekt (.pto)").grid(row=r, column=0, sticky="w", pady=2)
    ttk.Entry(frm, textvariable=v_pto, width=44).grid(row=r, column=1, pady=2)
    ttk.Button(frm, text="…", width=3, command=pick_pto).grid(row=r, column=2, padx=(4, 0))
    r += 1
    ttk.Label(frm, text="Ordner gelöste FITS").grid(row=r, column=0, sticky="w", pady=2)
    ttk.Entry(frm, textvariable=v_fits, width=44).grid(row=r, column=1, pady=2)
    ttk.Button(frm, text="…", width=3, command=pick_fits).grid(row=r, column=2, padx=(4, 0))
    r += 1
    ttk.Separator(frm).grid(row=r, column=0, columnspan=3, sticky="ew", pady=8)
    r += 1

    vars_ = {}
    for key, label, tip in FIELDS:
        ttk.Label(frm, text=label).grid(row=r, column=0, sticky="w", pady=2)
        v = tk.StringVar(value=str(st.get(key, DEFAULTS[key])))
        e = ttk.Entry(frm, textvariable=v, width=10, justify="right")
        e.grid(row=r, column=1, sticky="w", pady=2)
        if tksiril is not None:
            try:
                tksiril.create_tooltip(e, tip)
            except Exception:
                pass
        vars_[key] = v
        r += 1

    ttk.Label(frm, text="Himmelsgrenze je Panel").grid(row=r, column=0, sticky="nw", pady=2)
    v_lim = tk.StringVar(value=st.get("sky_limits", ""))
    ttk.Entry(frm, textvariable=v_lim, width=44).grid(row=r, column=1, columnspan=2,
                                                      sticky="w", pady=2)
    r += 1
    ttk.Label(frm, text="Hugin-Y von oben, z. B.  panel01=2400, panel02=2550, *=2700\n"
                        "Masken: <name>_mask.png neben FITS/TIFF (weiß = Himmel)",
              foreground="gray").grid(row=r, column=1, columnspan=2, sticky="w")
    r += 1
    ttk.Label(frm, text="Zeilenrichtung FITS→TIFF").grid(row=r, column=0, sticky="w", pady=2)
    v_flip = tk.StringVar(value=st.get("flip", "auto"))
    ttk.Combobox(frm, textvariable=v_flip, values=["auto", "yes", "no"], state="readonly",
                 width=8).grid(row=r, column=1, sticky="w", pady=2)
    r += 1
    v_rep = tk.BooleanVar(value=bool(st.get("replace", False)))
    ttk.Checkbutton(frm, text="Vorhandene Kontrollpunkte in der Kopie entfernen",
                    variable=v_rep).grid(row=r, column=0, columnspan=3, sticky="w", pady=2)
    r += 1
    v_prev = tk.BooleanVar(value=bool(st.get("preview", True)))
    ttk.Checkbutton(frm, text="Vorschau-PNG je Bildpaar speichern",
                    variable=v_prev).grid(row=r, column=0, columnspan=3, sticky="w", pady=2)
    r += 1
    bf = ttk.Frame(frm)
    bf.grid(row=r, column=0, columnspan=3, sticky="e", pady=(10, 0))

    def collect():
        p = {}
        for key, v in vars_.items():
            txt = v.get().replace(",", ".").strip()
            p[key] = int(float(txt)) if key in ("points", "max_stars") else float(txt)
        p.update(sky_limits=v_lim.get(), flip=v_flip.get(), replace=v_rep.get(),
                 preview=v_prev.get())
        return p

    def do_run():
        try:
            p = collect()
        except ValueError as e:
            messagebox.showerror("wcs2pto", f"Ungültiger Wert: {e}")
            return
        if not os.path.isfile(v_pto.get()):
            messagebox.showerror("wcs2pto", "Bitte eine .pto-Datei wählen.")
            return
        save_settings(dict(p, pto=v_pto.get(), fits_dir=v_fits.get()))
        btn.state(["disabled"])
        root.update()
        try:
            out, cps = run(v_pto.get(), v_fits.get() or None, None, p, log)
            messagebox.showinfo("wcs2pto", f"{len(cps)} Kontrollpunkte geschrieben:\n{out}")
        except Exception as e:
            log(f"wcs2pto Fehler: {e}")
            messagebox.showerror("wcs2pto", str(e))
        finally:
            if siril is not None:
                try:
                    siril.reset_progress()
                except Exception:
                    pass
            btn.state(["!disabled"])

    def close():
        if siril is not None:
            try:
                siril.disconnect()
            except Exception:
                pass
        root.quit()
        root.destroy()

    ttk.Button(bf, text="Schließen", command=close).pack(side=tk.RIGHT, padx=4)
    btn = ttk.Button(bf, text="Kontrollpunkte erzeugen", command=do_run)
    btn.pack(side=tk.RIGHT, padx=4)
    if not desktop.qt and siril is not None and tksiril is not None:
        try:
            tksiril.match_theme_to_siril(root, siril)
        except Exception:
            pass
    root.protocol("WM_DELETE_WINDOW", close)
    root.mainloop()


# =============================================================================
# command line
# =============================================================================

def cli_main(argv):
    ap = argparse.ArgumentParser(prog="wcs2pto", description="Kontrollpunkte aus WCS für Hugin")
    ap.add_argument("pto")
    ap.add_argument("--fits-dir")
    ap.add_argument("--out")
    for key, label, tip in FIELDS:
        ap.add_argument("--" + key.replace("_", "-"), type=type(DEFAULTS[key]),
                        default=DEFAULTS[key], help=f"{label}: {tip}")
    ap.add_argument("--sky-limits", default="", help="z. B. 'panel01=2400,*=2700' (Hugin-Y)")
    ap.add_argument("--flip", choices=["auto", "yes", "no"], default="auto")
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--no-preview", action="store_true")
    a = ap.parse_args(argv)
    p = {k: getattr(a, k) for k, *_ in FIELDS}
    p.update(sky_limits=a.sky_limits, flip=a.flip, replace=a.replace, preview=not a.no_preview)
    try:
        run(a.pto, a.fits_dir, a.out, p)
    except RuntimeError as e:
        print(f"Fehler: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    args = [x for x in sys.argv[1:] if x.strip()]
    if args:
        cli_main(args)
    else:
        gui_main()
