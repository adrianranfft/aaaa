"""Synthetic test data: star sky, true lens, partial frames with foreground."""

import numpy as np

from aaaa_common.lensmodel import LensModel, rotvec_to_matrix, radec_to_vec
from dddd.profile_fit import FrameData

W, H = 6048, 4032


def truth_model(k1=-0.015, k2=0.003, k3=0.0, p1=0.0, p2=0.0):
    return LensModel(width=W, height=H, f=2768.0, cx=(W - 1) / 2 + 7.3, cy=(H - 1) / 2 - 4.1,
                     k1=k1, k2=k2, k3=k3, p1=p1, p2=p2, parity=-1)


def catalog(n=20000, seed=1):
    rng = np.random.default_rng(seed)
    v = rng.normal(size=(n, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    ra = np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360
    dec = np.degrees(np.arcsin(v[:, 2]))
    mag = 7.5 - rng.exponential(1.2, n)
    return ra, dec, np.clip(mag, -1, 7.5)


def look_rotation(ra, dec, roll):
    """Rotation: camera z-axis points at (ra, dec), rotated by roll (degrees)."""
    z = radec_to_vec(ra, dec)
    up = np.array([0, 0, 1.0])
    x = np.cross(up, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    R0 = np.stack([x, y, z])               # rows = camera axes in the sky system
    Rr = rotvec_to_matrix(np.array([0, 0, np.radians(roll)]))
    return Rr @ R0


def make_frame(name, model, R, cat, sky, noise=0.15, n_fake=400, seed=0):
    """sky(x, y) -> bool: sky at this position. WCS = TAN-SIP(2) from the image centre only."""
    rng = np.random.default_rng(seed)
    ra, dec, mag = cat
    vec = radec_to_vec(ra, dec)
    x, y, ok = model.project(R, vec)
    ok &= (x > 3) & (y > 3) & (x < W - 4) & (y < H - 4)
    x, y, mag_v, ra_v, dec_v = x[ok], y[ok], mag[ok], ra[ok], dec[ok]
    s = sky(x, y)
    dx = x[s] + rng.normal(0, noise, s.sum())
    dy = y[s] + rng.normal(0, noise, s.sum())
    fl = 10 ** (-0.4 * (mag_v[s] - 8))
    # faint background stars and a few bright false detections in the foreground
    fx = rng.uniform(5, W - 5, n_fake)
    fy = rng.uniform(5, H - 5, n_fake)
    ffl = rng.uniform(0.2, 1.0, n_fake)
    det_x, det_y, det_f = np.r_[dx, fx], np.r_[dy, fy], np.r_[fl, ffl]
    o = np.argsort(det_f)[::-1]
    # start WCS: pure pinhole camera without distortion (coarser than a real partial solution)
    wcs = tan_wcs_from_camera(model, R)
    return FrameData(name=name, width=W, height=H, wcs=wcs,
                     det_x=det_x[o], det_y=det_y[o], det_flux=det_f[o])


def tan_wcs_from_camera(model, R, shift=(3.0, -2.0)):
    """TAN-WCS of an ideal pinhole camera (f, centre slightly shifted), without SIP."""
    from astropy.wcs import WCS
    cx, cy = model.cx + shift[0], model.cy + shift[1]
    axis = R.T @ np.array([0, 0, 1.0])
    ra0 = np.degrees(np.arctan2(axis[1], axis[0])) % 360
    dec0 = np.degrees(np.arcsin(axis[2]))

    def std_coords(px, py):
        xn, yn = (px - cx) / model.f, model.parity * (py - cy) / model.f
        v = R.T @ np.array([xn, yn, 1.0])
        v /= np.linalg.norm(v)
        ra, dec = np.radians(np.degrees(np.arctan2(v[1], v[0]))), np.arcsin(v[2])
        a0, d0 = np.radians(ra0), np.radians(dec0)
        cosc = np.sin(d0) * np.sin(dec) + np.cos(d0) * np.cos(dec) * np.cos(ra - a0)
        xi = np.cos(dec) * np.sin(ra - a0) / cosc
        eta = (np.cos(d0) * np.sin(dec) - np.sin(d0) * np.cos(dec) * np.cos(ra - a0)) / cosc
        return np.degrees(xi), np.degrees(eta)
    e = 1.0
    x1 = np.array(std_coords(cx + e, cy))
    y1 = np.array(std_coords(cx, cy + e))
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crpix = [cx + 1, cy + 1]
    w.wcs.crval = [ra0, dec0]
    w.wcs.cd = np.array([[x1[0], y1[0]], [x1[1], y1[1]]]) / e
    return w


def distortion_error(est: LensModel, truth: LensModel, n=40):
    """
    Max. error (px) of the rectified geometry after the best homography between
    estimate and truth (a homography balances out the registration anyway).
    """
    gx, gy = np.meshgrid(np.linspace(0, W - 1, n), np.linspace(0, H - 1, n))
    x, y = gx.ravel(), gy.ravel()
    ax, ay = est.ideal_pix(x, y)
    bx, by = truth.ideal_pix(x, y)
    from scipy.optimize import least_squares
    s = W / 2.0
    u, v = (ax - W / 2) / s, (ay - H / 2) / s
    U, V = (bx - W / 2) / s, (by - H / 2) / s

    def res(h):
        Hm = np.r_[h, 1.0].reshape(3, 3)
        p = np.c_[u, v, np.ones_like(u)] @ Hm.T
        return np.r_[p[:, 0] / p[:, 2] - U, p[:, 1] / p[:, 2] - V]
    h = least_squares(res, np.array([1, 0, 0, 0, 1, 0, 0, 0.0])).x
    r = res(h) * s
    n2 = len(u)
    return float(np.max(np.hypot(r[:n2], r[n2:])))
