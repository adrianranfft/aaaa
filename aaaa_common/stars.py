"""
Star detection on FITS data and matching to catalogue stars.
Heavy libraries (astroquery) are only loaded when needed.
"""

from __future__ import annotations

import csv
import os

import numpy as np


# =============================================================================
# detection
# =============================================================================

def background(img, block=64):
    from scipy.ndimage import gaussian_filter, zoom
    H, W = img.shape
    hb, wb = max(1, H // block), max(1, W // block)
    a = img[:hb * block, :wb * block].reshape(hb, block, wb, block)
    med = np.median(a.transpose(0, 2, 1, 3).reshape(hb, wb, -1), axis=2)
    med = gaussian_filter(med, 1.0)
    bg = zoom(med, (H / hb, W / wb), order=1)
    out = np.empty((H, W), np.float32)
    h2, w2 = min(H, bg.shape[0]), min(W, bg.shape[1])
    out[:h2, :w2] = bg[:h2, :w2]
    if h2 < H:
        out[h2:, :w2] = bg[h2 - 1:h2, :w2]
    if w2 < W:
        out[:, w2:] = out[:, w2 - 1:w2]
    return out


def mad_sigma(a):
    a = a[::7, ::7].ravel() if a.ndim == 2 else a
    m = np.median(a)
    return 1.4826 * float(np.median(np.abs(a - m))) + 1e-12


def detect_stars(lum, snr=6.0, max_stars=5000, half=3, sat_frac=0.95, max_elong=2.2):
    """
    -> dict(x, y, flux) of the brightest point-like, non-saturated stars
       (sub-pixel centroid, FITS array coordinates 0-based), sorted by flux, descending.
    """
    from scipy.ndimage import gaussian_filter, maximum_filter
    lum = np.nan_to_num(np.asarray(lum, np.float32))
    H, W = lum.shape
    res = lum - background(lum)
    sig = mad_sigma(res)
    sm = gaussian_filter(res, 1.0)
    sig_sm = mad_sigma(sm)
    peaks = (sm == maximum_filter(sm, size=2 * half + 1)) & (sm > snr * sig_sm)
    b = half + 2
    peaks[:b] = peaks[-b:] = False
    peaks[:, :b] = peaks[:, -b:] = False
    ys, xs = np.nonzero(peaks)
    if len(xs) == 0:
        return dict(x=np.zeros(0), y=np.zeros(0), flux=np.zeros(0))
    order = np.argsort(sm[ys, xs])[::-1][:max_stars * 3]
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
    hot = sm[ys, xs] / (res[ys, xs] + 1e-12) < 0.3
    sat = lum[ys, xs] >= sat_frac * float(lum.max())
    ok = ~hot & ~sat & (elong < max_elong) & (np.abs(cx) < 1.5) & (np.abs(cy) < 1.5)
    x, y, fl = (xs + cx)[ok], (ys + cy)[ok], tot[ok]
    o = np.argsort(fl)[::-1][:max_stars]
    return dict(x=x[o], y=y[o], flux=fl[o])


def luminance_from_fits(path):
    from astropy.io import fits
    with fits.open(path, memmap=False) as hdul:
        hdu = next((h for h in hdul if h.data is not None), None)
        data = np.asarray(hdu.data, np.float32)
        hdr = hdu.header.copy()
    if data.ndim == 3:
        data = data.mean(axis=0)
    return data, hdr


# =============================================================================
# catalogue
# =============================================================================

def load_catalog_csv(path):
    ra, dec, mag = [], [], []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            ra.append(float(row["ra"]))
            dec.append(float(row["dec"]))
            mag.append(float(row["mag"]))
    return np.array(ra), np.array(dec), np.array(mag)


def save_catalog_csv(path, ra, dec, mag):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["ra", "dec", "mag"])
        for a, b, c in zip(ra, dec, mag):
            wr.writerow([f"{a:.7f}", f"{b:.7f}", f"{c:.2f}"])


_HIP_ROWS = 118218  # ESA 1997, VizieR I/239/hip_main
_HIP_FILE = "hipparcos_i239_j2000_v1.npy"


def _validate_hipparcos(data):
    if (data.shape != (3, _HIP_ROWS) or data.dtype != np.float64
            or not np.isfinite(data).all(axis=0).any()):
        raise ValueError("Invalid or incomplete Hipparcos catalogue")
    return data


def _download_hipparcos():
    from astroquery.vizier import Vizier
    from requests.exceptions import ConnectionError, HTTPError, Timeout

    columns = ["_RAJ2000", "_DEJ2000", "Vmag"]

    def fetch(**server):
        client = Vizier(columns=columns, row_limit=-1, **server)
        tables = client.get_catalogs("I/239/hip_main")
        if not tables:
            raise ValueError("Empty Hipparcos catalogue")
        return _validate_hipparcos(np.stack([
            np.ma.asarray(tables[0][name], dtype=float).filled(np.nan)
            for name in columns
        ]))

    try:
        return fetch()
    except (HTTPError, ConnectionError, Timeout, ValueError, KeyError):
        return fetch(vizier_server="vizier.cfa.harvard.edu")


def _local_hipparcos(directory):
    import tempfile

    path = os.path.join(directory, _HIP_FILE)
    try:
        return _validate_hipparcos(np.load(path, allow_pickle=False))
    except (OSError, EOFError, ValueError):
        pass

    data = _download_hipparcos()
    os.makedirs(directory, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
        name = tmp.name
    try:
        with open(name, "wb") as stream:
            np.save(stream, data, allow_pickle=False)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return data


def query_hipparcos(ra_c, dec_c, radius_deg, maglim=7.5, cache_dir=None):
    """Select a J2000 cone from the full Hipparcos catalogue."""
    from astropy.coordinates import angular_separation

    try:
        data = _local_hipparcos(cache_dir) if cache_dir else _download_hipparcos()
    except (OSError, ImportError, ValueError, KeyError):
        key = f"hip_{ra_c:.1f}_{dec_c:.1f}_{radius_deg:.0f}_{maglim:.1f}.csv"
        if cache_dir and os.path.isfile(os.path.join(cache_dir, key)):
            return load_catalog_csv(os.path.join(cache_dir, key))
        raise

    ra, dec, mag = data[:, np.isfinite(data).all(axis=0) & (data[2] < maglim)]
    distance = angular_separation(*np.deg2rad([ra_c, dec_c]), np.deg2rad(ra), np.deg2rad(dec))
    inside = distance <= np.deg2rad(min(radius_deg, 180.0))
    return ra[inside], dec[inside], mag[inside]


# =============================================================================
# matching
# =============================================================================

def match_predicted(px, py, det_x, det_y, radius, iso=None):
    """
    Match predicted catalogue positions (px, py) to the detected stars.
    Unambiguous: exactly one detected star within the radius, not assigned twice,
    no second catalogue star within iso (default 2 × radius).
    -> (idx_cat, idx_det)
    """
    from scipy.spatial import cKDTree
    iso = 2.0 * radius if iso is None else iso
    if len(px) == 0 or len(det_x) == 0:
        return np.zeros(0, int), np.zeros(0, int)
    tdet = cKDTree(np.c_[det_x, det_y])
    tcat = cKDTree(np.c_[px, py])
    ic, idet = [], []
    for i, (x, y) in enumerate(zip(px, py)):
        nb = tdet.query_ball_point((x, y), radius)
        if len(nb) != 1:
            continue
        if len(tcat.query_ball_point((x, y), iso)) > 1:
            continue
        ic.append(i)
        idet.append(nb[0])
    ic, idet = np.array(ic, int), np.array(idet, int)
    if len(idet):
        cnt = np.bincount(idet, minlength=len(det_x))
        keep = cnt[idet] == 1
        ic, idet = ic[keep], idet[keep]
    return ic, idet
