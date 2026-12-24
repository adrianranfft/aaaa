"""Estimate one linear scale per source from common stars, independent of trail brightness."""
import os

import numpy as np
from scipy.spatial import cKDTree

from aaaa_common.i18n import _
from aaaa_common.imgops import luminance
from aaaa_common.stars import detect_stars

MIN_PAIRS = 12


def catalog(data):
    """Measure background-subtracted aperture sums instead of thresholded detector flux."""
    lum = luminance(data)
    h, w = lum.shape
    if min(h, w) < 64:
        return np.empty((0, 3))
    b = 2 if min(h, w) >= 1200 else 1
    small = lum[:h//b*b, :w//b*b].reshape(h//b, b, w//b, b).mean(axis=(1, 3))
    stars = detect_stars(small, snr=10, max_stars=2000)
    x, y = stars["x"], stars["y"]
    ix, iy = np.rint(x).astype(int), np.rint(y).astype(int)
    valid = (ix >= 7) & (iy >= 7) & (ix < small.shape[1]-7) & (iy < small.shape[0]-7)
    x, y, ix, iy = x[valid], y[valid], ix[valid], iy[valid]
    dy, dx = np.mgrid[-7:8, -7:8]
    patches = small[iy[:, None, None] + dy, ix[:, None, None] + dx]
    radius2 = dx**2 + dy**2
    sky = np.median(patches[:, radius2 >= 36], axis=1)
    flux = (patches[:, radius2 <= 16] - sky[:, None]).sum(axis=1)
    good = np.isfinite(flux) & (flux > 0) & (patches.max(axis=(1, 2)) < .95 * np.nanmax(lum))
    return np.column_stack(((x+.5)*b-.5, (y+.5)*b-.5, flux * b**2))[good]


def translation(reference, source):
    """Vote for a common pixel shift among bright stars when there is no plate solution."""
    offsets = (reference[:150, None, :2] - source[None, :150, :2]).reshape(-1, 2)
    tree = cKDTree(offsets)
    counts = tree.query_ball_point(offsets, 3, return_length=True)
    best = counts.argmax()
    if counts[best] < MIN_PAIRS:
        return np.zeros(2)
    return np.median(offsets[tree.query_ball_point(offsets[best], 3)], axis=0)


def estimate(reference, source, project=None):
    """Require unique counterparts, consistent positions and a tight majority of flux ratios."""
    if min(len(reference), len(source)) < MIN_PAIRS:
        return None
    xy = source[:, :2]
    if project:
        xy = np.column_stack(project(*xy.T))
    else:
        xy = xy + translation(reference, source)
    valid = np.isfinite(xy).all(axis=1)
    xy, source = xy[valid], source[valid]
    dist, idx = cKDTree(reference[:, :2]).query(xy, k=2)
    good = (dist[:, 0] <= 6) & (dist[:, 1] > 8)
    ids = idx[:, 0]
    counts = np.bincount(ids[good], minlength=len(reference))
    good &= counts[ids] == 1
    ids, xy, source = ids[good], xy[good], source[good]
    if len(ids) < MIN_PAIRS:
        return None
    delta = reference[ids, :2] - xy
    aligned = np.linalg.norm(delta - np.median(delta, axis=0), axis=1) < 2.5
    ratios = reference[ids, 2] / source[:, 2]
    if aligned.sum() < MIN_PAIRS:
        return None
    keep = aligned & (np.abs(np.log(ratios / np.median(ratios[aligned]))) < .18)
    if keep.sum() < max(MIN_PAIRS, .6 * len(ids)):
        return None
    factor = float(np.median(ratios[keep]))
    return (factor, int(keep.sum())) if 1/16 <= factor <= 16 else None


def factors(frames, source_of, load, log, cancel, wcs, ref_image=None, ref_wcs=None, ref_path=None):
    """Read each selected frame once for photometry. Never retain full-size source frames."""
    from aaaa_common.siril_adapter import Cancelled
    from ssss.sky_master import frame_to_ref

    result = {}
    reference = None
    if ref_image is not None:
        try:
            reference = catalog(ref_image)
        except (ValueError, FloatingPointError) as exc:
            log(_("Sternabgleich Bild {n}: unverändert ({reason})", n=ref_path, reason=exc))
            return result
    for f in sorted(set(frames)):
        if cancel.is_set():
            raise Cancelled()
        path = source_of(f)
        try:
            if ref_path and path and os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(ref_path)):
                result[f] = 1.
                continue
            data = load(path) if path and os.path.isfile(path) else None
            if data is None:
                raise ValueError(_("Bild nicht lesbar"))
            stars = catalog(data)
            del data
            if reference is None and len(stars) >= MIN_PAIRS:
                reference, ref_wcs = stars, wcs.get(f)
                log(_("Sternabgleich: Referenz {name}", name=os.path.basename(path)))
                result[f] = 1.
                continue
            wf = wcs.get(f)
            project = None
            if wf is not None and ref_wcs is not None:
                def project(x, y):
                    return frame_to_ref(wf, ref_wcs, x, y)
            match = estimate(reference, stars, project) if reference is not None else None
            if not match:
                raise ValueError(_("Zu wenige verlässliche Sternpaare"))
            result[f], count = match
            log(_("Sternabgleich Bild {n}: ×{factor:.3f} ({count} Sterne)", n=f+1, factor=result[f], count=count))
        except Cancelled:
            raise
        except Exception as exc:
            if cancel.is_set():
                raise Cancelled() from exc
            log(_("Sternabgleich Bild {n}: unverändert ({reason})", n=f+1, reason=exc))
    return result
