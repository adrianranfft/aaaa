"""
Check: does a lens profile (.wcs) match the solution of a single frame?

Both mappings are compared in the star area of the image:
  Profile: pixel -> ideal pinhole camera (SIP of the profile) -> camera direction
  Image:   pixel -> sky (WCS of the image, e.g. Astrometry.net)
A rotation (and focal length) is fitted as well as possible; the remainder is the
deviation in pixels.
"""

from __future__ import annotations

import numpy as np

from aaaa_common.lensmodel import kabsch, radec_to_vec, RAD


def profile_ideal_fn(profile_wcs_path):
    """-> (fn(x, y) -> ideal pixels, f_px, crpix0) from a SIP .wcs file."""
    from astropy.io import fits
    from astropy.wcs import WCS
    hdr = fits.getheader(profile_wcs_path)
    w = WCS(hdr)
    cd = w.wcs.cd if w.wcs.has_cd() else np.diag(w.wcs.cdelt)
    f = 1.0 / (np.sqrt(abs(np.linalg.det(cd))) * RAD)
    crpix0 = w.wcs.crpix - 1.0

    def fn(x, y):
        foc = w.sip_pix2foc(np.c_[x, y], 0) if w.sip is not None else np.c_[x, y] - crpix0 - 1
        return foc[:, 0] + crpix0[0] + 1, foc[:, 1] + crpix0[1] + 1
    return fn, float(f), crpix0, (int(hdr.get("IMAGEW", 0)), int(hdr.get("IMAGEH", 0)))


def compare(frame_wcs, profile_wcs_path, star_x, star_y, grid=12):
    """
    -> dict(max_px, rms_px, n) in the area of the detected stars (grid over their hull).
    """
    fn, f, c0, _size = profile_ideal_fn(profile_wcs_path)
    sx, sy = np.asarray(star_x, float), np.asarray(star_y, float)
    if len(sx) < 20:
        return dict(max_px=float("nan"), rms_px=float("nan"), n=int(len(sx)))
    # grid points only where there are stars (at least 3 stars per cell)
    x0, x1 = np.percentile(sx, [2, 98])
    y0, y1 = np.percentile(sy, [2, 98])
    gx, gy = np.meshgrid(np.linspace(x0, x1, grid), np.linspace(y0, y1, grid))
    gx, gy = gx.ravel(), gy.ravel()
    from scipy.spatial import cKDTree
    t = cKDTree(np.c_[sx, sy])
    rad = 0.75 * max((x1 - x0), (y1 - y0)) / grid
    keep = np.array([len(t.query_ball_point(p, rad)) >= 3 for p in zip(gx, gy)])
    gx, gy = gx[keep], gy[keep]
    if len(gx) < 6:
        return dict(max_px=float("nan"), rms_px=float("nan"), n=int(len(gx)))
    ra, dec = frame_wcs.all_pix2world(gx, gy, 0)
    s = radec_to_vec(ra, dec)
    ix, iy = fn(gx, gy)
    best = None
    f0 = f
    for parity in (1, -1):
        f = f0
        for _ in range(4):
            c = np.stack([(ix - c0[0]) / f, parity * (iy - c0[1]) / f, np.ones_like(ix)], axis=1)
            c /= np.linalg.norm(c, axis=1)[:, None]
            R = kabsch(s, c)
            v = s @ R.T
            px = c0[0] + f * v[:, 0] / v[:, 2]
            py = c0[1] + parity * f * v[:, 1] / v[:, 2]
            # adjust focal length (focus/scale), distortion stays
            r_id = np.hypot(ix - c0[0], iy - c0[1])
            r_pr = np.hypot(px - c0[0], py - c0[1])
            m = r_id > 50
            if m.any():
                f *= float(np.median(r_pr[m] / r_id[m]))
        d = np.hypot(px - ix, py - iy)
        if best is None or d.mean() < best.mean():
            best = d
    return dict(max_px=float(best.max()), rms_px=float(np.sqrt(np.mean(best ** 2))), n=int(len(best)))
