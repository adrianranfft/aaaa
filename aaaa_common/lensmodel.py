"""
Lens model (rectilinear, radial + optional tangential) and multi-frame fitting.

Coordinates: pixels 0-based in the FITS array (x = column, y = row), as astropy
with origin=0. A lens profile applies to exactly this orientation of the images,
as Siril saves them after converting/debayering.

Camera model
    Himmelsvektor s  --R_j-->  Kameravektor v  ->  n = (vx/vz, P * vy/vz)        (rectilinear)
                                               ->  n = ψ · (vx, P * vy) / ρ      (fisheye, equidistant;
                                                   ψ = angle from the axis, ρ = √(vx² + vy²))
    n verzeichnet:  d = n * (1 + k1 r² + k2 r⁴ + k3 r⁶) + tangential(p1, p2)
    Pixel:          x = cx + f * dx ,  y = cy + f * dy
P (parity, ±1) catches a mirrored image orientation. R_j is per image,
f, cx, cy, k*, p* are shared by all images (the profile). For fisheyes the radial terms act on ψ
(Kannala–Brandt form): equisolid, stereographic … differ from equidistant mainly in k1.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

import numpy as np

RAD = math.pi / 180.0
FISHEYE_MAX_PSI = math.radians(100.0)     # fisheye rays up to this angle from the axis are projected


# =============================================================================
# model
# =============================================================================

@dataclass
class LensModel:
    width: int
    height: int
    f: float                      # focal length in pixels
    cx: float                     # image centre (principal point), 0-based
    cy: float
    k1: float = 0.0
    k2: float = 0.0
    k3: float = 0.0
    p1: float = 0.0
    p2: float = 0.0
    parity: int = 1
    projection: str = "rectilinear"   # rectilinear | fisheye

    @property
    def fisheye(self):
        return self.projection == "fisheye"

    # ------------------------------------------------------------ distortion
    def distort_norm(self, xn, yn):
        """ideal normalised coordinates -> distorted normalised coordinates"""
        r2 = xn * xn + yn * yn
        rad = 1.0 + r2 * (self.k1 + r2 * (self.k2 + r2 * self.k3))
        xd = xn * rad + 2 * self.p1 * xn * yn + self.p2 * (r2 + 2 * xn * xn)
        yd = yn * rad + self.p1 * (r2 + 2 * yn * yn) + 2 * self.p2 * xn * yn
        return xd, yd

    def undistort_norm(self, xd, yd, iters=30):
        """distorted -> ideal normalised coordinates (Newton/fixed point)."""
        xd = np.asarray(xd, float)
        yd = np.asarray(yd, float)
        xn, yn = xd.copy(), yd.copy()
        for _ in range(iters):
            ex, ey = self.distort_norm(xn, yn)
            ex -= xd
            ey -= yd
            # numerical Jacobian diagonal is enough for monotonic distortion
            h = 1e-6
            jx = (self.distort_norm(xn + h, yn)[0] - self.distort_norm(xn - h, yn)[0]) / (2 * h)
            jy = (self.distort_norm(xn, yn + h)[1] - self.distort_norm(xn, yn - h)[1]) / (2 * h)
            xn = xn - ex / np.where(np.abs(jx) > 1e-6, jx, 1.0)
            yn = yn - ey / np.where(np.abs(jy) > 1e-6, jy, 1.0)
            if max(np.max(np.abs(ex), initial=0), np.max(np.abs(ey), initial=0)) < 1e-12:
                break
        return xn, yn

    # ------------------------------------------------------------ pixel
    def norm_to_pix(self, xn, yn):
        xd, yd = self.distort_norm(xn, yn)
        return self.cx + self.f * xd, self.cy + self.f * yd

    def pix_to_norm(self, x, y):
        xd = (np.asarray(x, float) - self.cx) / self.f
        yd = (np.asarray(y, float) - self.cy) / self.f
        return self.undistort_norm(xd, yd)

    def ideal_pix(self, x, y):
        """Pixel -> pixel on the ideal pinhole camera (same f, same centre)."""
        xn, yn = self.pix_to_norm(x, y)
        return self.cx + self.f * xn, self.cy + self.f * yn

    # ------------------------------------------------------------ sky
    def vec_to_norm(self, v):
        """Camera rays (N,3) -> ideal normalised coordinates (xn, yn), visibility mask."""
        v = np.asarray(v, float)
        vx, vy, vz = v[:, 0], v[:, 1], v[:, 2]
        if self.fisheye:
            rho = np.hypot(vx, vy)
            psi = np.arctan2(rho, vz)
            ok = psi < FISHEYE_MAX_PSI
            near = rho < 1e-12
            s = np.where(near, 1.0 / np.where(np.abs(vz) > 1e-12, vz, 1.0), psi / np.where(near, 1.0, rho))
            return vx * s, self.parity * vy * s, ok
        ok = vz > 1e-6
        vz = np.where(ok, vz, 1.0)
        return vx / vz, self.parity * vy / vz, ok

    def norm_to_vec(self, xn, yn):
        """Ideal normalised coordinates -> unit camera rays (N,3)."""
        xn, yn = np.atleast_1d(np.asarray(xn, float)), np.atleast_1d(np.asarray(yn, float))
        if self.fisheye:
            psi = np.hypot(xn, yn)
            s = np.where(psi > 1e-12, np.sin(psi) / np.where(psi > 1e-12, psi, 1.0), 1.0)
            return np.stack([xn * s, self.parity * yn * s, np.cos(psi)], axis=1)
        v = np.stack([xn, self.parity * yn, np.ones_like(xn)], axis=1)
        return v / np.linalg.norm(v, axis=1)[:, None]

    def pix_to_vec(self, x, y):
        """Pixel -> unit camera ray (N,3)."""
        xn, yn = self.pix_to_norm(x, y)
        return self.norm_to_vec(xn, yn)

    def project(self, R, sky_vec):
        """Unit vectors (N,3) -> pixel (x, y), visibility mask (in front of the camera / inside the fisheye)."""
        xn, yn, ok = self.vec_to_norm(sky_vec @ R.T)
        x, y = self.norm_to_pix(xn, yn)
        return x, y, ok

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(**{k: d[k] for k in cls.__dataclass_fields__ if k in d})

    # ------------------------------------------------------------ figures of merit
    def edge_correction(self):
        """max. distance distorted <-> ideal at the edges and corners (px)."""
        W, H = self.width, self.height
        xs = np.r_[np.linspace(0, W - 1, 41), np.linspace(0, W - 1, 41),
                   np.zeros(41), np.full(41, W - 1)]
        ys = np.r_[np.zeros(41), np.full(41, H - 1),
                   np.linspace(0, H - 1, 41), np.linspace(0, H - 1, 41)]
        ix, iy = self.ideal_pix(xs, ys)
        return float(np.max(np.hypot(ix - xs, iy - ys)))

    def focal_mm(self, pixel_um):
        return self.f * pixel_um / 1000.0 if pixel_um else None


# =============================================================================
# rotations
# =============================================================================

def rotvec_to_matrix(rv):
    rv = np.asarray(rv, float)
    th = float(np.linalg.norm(rv))
    if th < 1e-12:
        return np.eye(3)
    k = rv / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * (K @ K)


def matrix_to_rotvec(R):
    c = (np.trace(R) - 1) / 2
    c = min(1.0, max(-1.0, c))
    th = math.acos(c)
    if th < 1e-9:
        return np.zeros(3)
    if abs(th - math.pi) < 1e-6:
        # 180°: axis from R + I
        M = (R + np.eye(3)) / 2
        ax = np.sqrt(np.clip(np.diag(M), 0, None))
        i = int(np.argmax(ax))
        ax[(i + 1) % 3] = math.copysign(ax[(i + 1) % 3], M[i, (i + 1) % 3])
        ax[(i + 2) % 3] = math.copysign(ax[(i + 2) % 3], M[i, (i + 2) % 3])
        return ax / np.linalg.norm(ax) * th
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    return w / (2 * math.sin(th)) * th


def kabsch(src, dst):
    """Rotation R with R @ src_i ≈ dst_i (both (N,3) unit vectors)."""
    Hm = src.T @ dst
    U, _S, Vt = np.linalg.svd(Hm)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    D = np.diag([1.0, 1.0, d])
    return Vt.T @ D @ U.T


def radec_to_vec(ra_deg, dec_deg):
    ra = np.radians(np.asarray(ra_deg, float))
    dec = np.radians(np.asarray(dec_deg, float))
    return np.stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)], axis=-1)


def init_from_wcs(wcs, width, height, f=None, cx=None, cy=None, region=None, projection="rectilinear"):
    """
    Start values from a (partial) solution of an image.
    -> (f, cx, cy, parity, R)
    region: (x0, x1, y0, y1) – only there is the solution reliable (e.g. star area)
    """
    from astropy.wcs.utils import proj_plane_pixel_scales
    cx = (width - 1) / 2.0 if cx is None else cx
    cy = (height - 1) / 2.0 if cy is None else cy
    if f is None:
        scale_deg = float(np.mean(proj_plane_pixel_scales(wcs.celestial)))
        f = 1.0 / (scale_deg * RAD)
    x0, x1, y0, y1 = region or (0, width - 1, 0, height - 1)
    gx, gy = np.meshgrid(np.linspace(x0, x1, 15), np.linspace(y0, y1, 15))
    gx, gy = gx.ravel(), gy.ravel()
    ra, dec = wcs.all_pix2world(gx, gy, 0)
    s = radec_to_vec(ra, dec)
    best = None
    for parity in (1, -1):
        m = LensModel(width=width, height=height, f=f, cx=cx, cy=cy, parity=parity, projection=projection)
        c = m.norm_to_vec((gx - cx) / f, (gy - cy) / f)
        R = kabsch(s, c)
        err = float(np.mean(np.linalg.norm(s @ R.T - c, axis=1)))
        if best is None or err < best[0]:
            best = (err, parity, R)
    return f, cx, cy, best[1], best[2]


# =============================================================================
# multi-frame fitting
# =============================================================================

@dataclass
class FrameMatches:
    """Matched stars of an image: pixel (x, y) <-> sky vector."""
    name: str
    x: np.ndarray
    y: np.ndarray
    vec: np.ndarray          # (N,3)
    R: np.ndarray            # start rotation


@dataclass
class FitResult:
    model: LensModel
    rotations: list
    rms: float
    max_err: float
    n_used: int
    per_frame: list = field(default_factory=list)   # (name, n, rms)
    used_mask: list = field(default_factory=list)   # bool array per image


FREE_SETS = {
    "k1": ("k1",),
    "k1k2": ("k1", "k2"),
    "k1k2k3": ("k1", "k2", "k3"),
}


def fit_lens(model0: LensModel, frames, terms="k1k2k3", tangential=False,
             fit_center=True, clip_px=2.0, iterations=3, log=print):
    """
    Joint fit of all images (scipy least_squares, robust).
    Outliers (> clip_px or 4×MAD) are discarded iteratively.
    """
    from scipy.optimize import least_squares

    names = ["f"] + (["cx", "cy"] if fit_center else []) + list(FREE_SETS[terms]) + \
        (["p1", "p2"] if tangential else [])
    nf = len(frames)
    masks = [np.ones(len(fr.x), bool) for fr in frames]
    m = LensModel(**model0.to_dict())
    rots = [matrix_to_rotvec(fr.R) for fr in frames]

    def unpack(p):
        mm = LensModel(**m.to_dict())
        for i, n in enumerate(names):
            setattr(mm, n, float(p[i]))
        rv = [p[len(names) + 3 * j: len(names) + 3 * j + 3] for j in range(nf)]
        return mm, rv

    def resid(p):
        mm, rv = unpack(p)
        out = []
        for j, fr in enumerate(frames):
            R = rotvec_to_matrix(rv[j])
            msk = masks[j]
            x, y, ok = mm.project(R, fr.vec[msk])
            dx = np.where(ok, x - fr.x[msk], 1e3)
            dy = np.where(ok, y - fr.y[msk], 1e3)
            out.append(dx)
            out.append(dy)
        return np.concatenate(out) if out else np.zeros(0)

    p = np.r_[[getattr(m, n) for n in names], np.concatenate(rots)]
    # scales for the optimisation
    xs = np.r_[[max(abs(m.f), 1.0) * 0.01] + [10.0] * (2 if fit_center else 0)
               + [0.05] * len(FREE_SETS[terms]) + ([0.001, 0.001] if tangential else []),
               np.full(3 * nf, 1e-3)]

    for it in range(iterations):
        n_used = sum(int(mk.sum()) for mk in masks)
        if n_used < len(p) + 10:
            raise RuntimeError(f"Zu wenige Sterne für die Anpassung ({n_used}).")
        res = least_squares(resid, p, loss="soft_l1", f_scale=1.0, x_scale=xs,
                            max_nfev=200 * len(p), method="trf")
        p = res.x
        mm, rv = unpack(p)
        # re-determine outliers (on all stars)
        changed = False
        for j, fr in enumerate(frames):
            R = rotvec_to_matrix(rv[j])
            x, y, ok = mm.project(R, fr.vec)
            d = np.where(ok, np.hypot(x - fr.x, y - fr.y), np.inf)
            med = float(np.median(d[np.isfinite(d)])) if np.isfinite(d).any() else 0.0
            lim = max(clip_px, 4.0 * 1.4826 * med)
            nm = d < lim
            if (nm != masks[j]).any():
                changed = True
            masks[j] = nm
        log(f"  Anpassung {it + 1}: {sum(int(mk.sum()) for mk in masks)} Sterne")
        if not changed:
            break

    mm, rv = unpack(p)
    errs, per = [], []
    for j, fr in enumerate(frames):
        R = rotvec_to_matrix(rv[j])
        x, y, ok = mm.project(R, fr.vec[masks[j]])
        e = np.hypot(x - fr.x[masks[j]], y - fr.y[masks[j]])
        errs.append(e)
        per.append((fr.name, int(masks[j].sum()), float(np.sqrt(np.mean(e ** 2))) if len(e) else 0.0))
    e = np.concatenate(errs) if errs else np.zeros(0)
    return FitResult(model=mm, rotations=[rotvec_to_matrix(r) for r in rv],
                     rms=float(np.sqrt(np.mean(e ** 2))) if len(e) else 0.0,
                     max_err=float(e.max()) if len(e) else 0.0,
                     n_used=int(len(e)), per_frame=per, used_mask=masks)


def coverage_grid(width, height, xs, ys, cols=6, rows=4):
    """Number of stars per grid cell (rows × cols), row 0 = image row 0."""
    g = np.zeros((rows, cols), int)
    if len(xs) == 0:
        return g
    ci = np.clip((np.asarray(xs) / width * cols).astype(int), 0, cols - 1)
    ri = np.clip((np.asarray(ys) / height * rows).astype(int), 0, rows - 1)
    np.add.at(g, (ri, ci), 1)
    return g


# =============================================================================
# FITS WCS with the zenithal polynomial projection (ZPN)
# =============================================================================

ZPN_MAX_ORDER = 19


def radial_poly(model: LensModel, psi_max=None):
    """
    Radial function of the model as polynomial in the angle from the axis: r/f = Σ c_m ψ^m.
    Exact for fisheye models; for rectilinear ones fitted with odd powers up to ψ^19 over 0 … psi_max
    (default: corner angle). -> (coefficients c_0 … c_m, max. fit error in units of f)
    """
    if model.fisheye:
        return [0.0, 1.0, 0.0, model.k1, 0.0, model.k2, 0.0, model.k3], 0.0
    if psi_max is None:
        W, H = model.width, model.height
        v = model.pix_to_vec(np.array([0, W - 1, 0, W - 1]), np.array([0, 0, H - 1, H - 1]))
        psi_max = float(np.max(np.arccos(np.clip(v[:, 2], -1, 1)))) * 1.02
    psi = np.linspace(0.0, min(psi_max, math.radians(85.0)), 600)
    t = np.tan(psi)
    t2 = t * t
    r = t * (1.0 + t2 * (model.k1 + t2 * (model.k2 + t2 * model.k3)))
    powers = list(range(1, ZPN_MAX_ORDER + 1, 2))
    sc = max(float(psi[-1]), 1e-6)                    # scaled powers keep the fit well conditioned
    A = np.stack([(psi / sc) ** m for m in powers], axis=1)
    c, *_ = np.linalg.lstsq(A, r, rcond=None)
    err = float(np.max(np.abs(A @ c - r)))
    coeffs = [0.0] * (ZPN_MAX_ORDER + 1)
    for m, v in zip(powers, c):
        coeffs[m] = float(v) / sc ** m
    return coeffs, err


def _zpn(crval, crpix, cd, coeffs):
    from astropy.wcs import WCS
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---ZPN", "DEC--ZPN"]
    w.wcs.crval = [float(crval[0]), float(crval[1])]
    w.wcs.crpix = [float(crpix[0]), float(crpix[1])]
    w.wcs.cd = np.asarray(cd, float)
    w.wcs.set_pv([(2, m, float(c)) for m, c in enumerate(coeffs) if c or m == 1])
    w.wcs.set()
    return w


def vec_to_radec(v):
    v = np.atleast_2d(np.asarray(v, float))
    ra = np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360.0
    dec = np.degrees(np.arcsin(np.clip(v[:, 2], -1, 1)))
    return ra, dec


def zpn_wcs(model: LensModel, R, grid=(17, 12)):
    """
    Full-frame FITS WCS (ZPN) of a profile for the camera rotation R (sky -> camera).
    Reference pixel = principal point, reference value = optical axis. The CD matrix (scale, rotation,
    parity) is fitted numerically near the principal point. -> (WCS, max. error vs. the model in px)
    """
    coeffs, _err = radial_poly(model)
    R = np.asarray(R, float)
    axis_ra, axis_dec = vec_to_radec(R.T @ np.array([0.0, 0.0, 1.0]))
    crval = (float(axis_ra[0]), float(axis_dec[0]))
    # sky of pixels around the principal point -> intermediate coordinates of a ZPN with CD = identity
    d = 0.03 * min(model.width, model.height)
    gx, gy = np.meshgrid(np.linspace(-d, d, 7), np.linspace(-d, d, 7))
    dx, dy = gx.ravel(), gy.ravel()
    sky = model.pix_to_vec(model.cx + dx, model.cy + dy) @ R
    ra, dec = vec_to_radec(sky)
    w0 = _zpn(crval, (1.0, 1.0), np.eye(2), coeffs)
    ix, iy = w0.wcs_world2pix(ra, dec, 0)
    A = np.stack([dx, dy], axis=1)
    mx, *_ = np.linalg.lstsq(A, ix, rcond=None)
    my, *_ = np.linalg.lstsq(A, iy, rcond=None)
    w = _zpn(crval, (model.cx + 1.0, model.cy + 1.0), np.array([mx, my]), coeffs)
    # check over the whole frame
    W, H = model.width, model.height
    px, py = np.meshgrid(np.linspace(0, W - 1, grid[0]), np.linspace(0, H - 1, grid[1]))
    px, py = px.ravel(), py.ravel()
    v = model.pix_to_vec(px, py)
    ok = np.arccos(np.clip(v[:, 2], -1, 1)) < FISHEYE_MAX_PSI
    ra, dec = vec_to_radec(v[ok] @ R)
    u, vv = w.all_world2pix(ra, dec, 0, quiet=True)
    err = float(np.nanmax(np.hypot(u - px[ok], vv - py[ok]))) if ok.any() else 0.0
    return w, err


# =============================================================================
# export: SIP (Siril) and Hugin
# =============================================================================

def _sip_terms(order, min_order=2):
    return [(p, q) for n in range(min_order, order + 1) for p in range(n + 1) for q in [n - p]]


def _poly_design(u, v, terms, scale):
    return np.stack([(u / scale) ** p * (v / scale) ** q for p, q in terms], axis=1)


def fit_sip(model: LensModel, order=5, inv_order=None, grid=(64, 48)):
    """
    SIP polynomials relative to CRPIX = principal point:
      forward   (pixel -> ideal):  U = u + A(u, v),  V = v + B(u, v)
      backward  (ideal -> pixel):  u = U + AP(U, V), v = V + BP(U, V)
    -> dict with coefficients and residual errors (px)
    """
    inv_order = inv_order or order + 1
    W, H = model.width, model.height
    gx, gy = np.meshgrid(np.linspace(0, W - 1, grid[0]), np.linspace(0, H - 1, grid[1]))
    x, y = gx.ravel(), gy.ravel()
    ix, iy = model.ideal_pix(x, y)
    u, v = x - model.cx, y - model.cy
    U, V = ix - model.cx, iy - model.cy
    s = max(W, H) / 2.0
    tf = _sip_terms(order)
    Af = _poly_design(u, v, tf, s)
    ca, *_ = np.linalg.lstsq(Af, U - u, rcond=None)
    cb, *_ = np.linalg.lstsq(Af, V - v, rcond=None)
    err_f = np.hypot(Af @ ca - (U - u), Af @ cb - (V - v))
    ti = _sip_terms(inv_order, min_order=1)
    Ai = _poly_design(U, V, ti, s)
    cap, *_ = np.linalg.lstsq(Ai, u - U, rcond=None)
    cbp, *_ = np.linalg.lstsq(Ai, v - V, rcond=None)
    err_i = np.hypot(Ai @ cap - (u - U), Ai @ cbp - (v - V))
    # back to unscaled coefficients
    A = {(p, q): float(c / s ** (p + q)) for (p, q), c in zip(tf, ca)}
    B = {(p, q): float(c / s ** (p + q)) for (p, q), c in zip(tf, cb)}
    AP = {(p, q): float(c / s ** (p + q)) for (p, q), c in zip(ti, cap)}
    BP = {(p, q): float(c / s ** (p + q)) for (p, q), c in zip(ti, cbp)}
    return dict(order=order, inv_order=inv_order, A=A, B=B, AP=AP, BP=BP,
                err_forward=float(err_f.max()), err_inverse=float(err_i.max()))


def sip_header(model: LensModel, sip: dict, crval=(0.0, 0.0)):
    """FITS header in the style of an Astrometry.net .wcs file (TAN-SIP)."""
    from astropy.io import fits
    h = fits.Header()
    scale = 1.0 / model.f / RAD          # degrees per pixel
    h["WCSAXES"] = 2
    h["CTYPE1"] = "RA---TAN-SIP"
    h["CTYPE2"] = "DEC--TAN-SIP"
    h["CUNIT1"] = "deg"
    h["CUNIT2"] = "deg"
    h["EQUINOX"] = 2000.0
    h["CRVAL1"] = float(crval[0])
    h["CRVAL2"] = float(crval[1])
    h["CRPIX1"] = model.cx + 1.0
    h["CRPIX2"] = model.cy + 1.0
    h["CD1_1"] = -scale
    h["CD1_2"] = 0.0
    h["CD2_1"] = 0.0
    h["CD2_2"] = scale * model.parity
    h["IMAGEW"] = model.width
    h["IMAGEH"] = model.height
    h["A_ORDER"] = sip["order"]
    for (p, q), c in sip["A"].items():
        h[f"A_{p}_{q}"] = c
    h["B_ORDER"] = sip["order"]
    for (p, q), c in sip["B"].items():
        h[f"B_{p}_{q}"] = c
    h["AP_ORDER"] = sip["inv_order"]
    for (p, q), c in sip["AP"].items():
        h[f"AP_{p}_{q}"] = c
    h["BP_ORDER"] = sip["inv_order"]
    for (p, q), c in sip["BP"].items():
        h[f"BP_{p}_{q}"] = c
    h["COMMENT"] = "Objektivprofil (PPPP) - nur die SIP-Verzeichnung ist relevant"
    return h


def write_wcs(path, model: LensModel, sip: dict):
    from astropy.io import fits
    hdu = fits.PrimaryHDU()
    hdu.header.update(sip_header(model, sip))
    hdu.writeto(path, overwrite=True)


def hugin_params(model: LensModel, samples=200):
    """
    PanoTools radial model:  r_src = (a r³ + b r² + c r + d) · r_dest,  d = 1 - a - b - c
    r normalised to half the shorter image side. dest = rectified, src = original image.
    -> dict(a, b, c, d, v (horizontal field of view °), shift_x, shift_y_fits, max_err_px)
    Hugin cannot represent tangential parts (they are ignored).
    """
    W, H = model.width, model.height
    R0 = min(W, H) / 2.0
    rad = lambda rn: 1.0 + rn ** 2 * (model.k1 + rn ** 2 * (model.k2 + rn ** 2 * model.k3))  # noqa: E731
    # ideal normalised radii whose distorted radius is R0
    rn0 = float(model.undistort_norm(np.array([R0 / model.f]), np.array([0.0]))[0][0])
    fh = R0 / rn0                                           # Hugin focal length (px)
    rmax_px = math.hypot(W / 2.0, H / 2.0)
    rn_max = float(model.undistort_norm(np.array([rmax_px / model.f]), np.array([0.0]))[0][0])
    t = np.linspace(1e-3, rn_max * fh / R0, samples)        # r_dest normalised
    g = (model.f / fh) * rad(t * R0 / fh)                    # r_src / r_dest
    Am = np.stack([t ** 3 - 1, t ** 2 - 1, t - 1], axis=1)
    (a, b, c), *_ = np.linalg.lstsq(Am, g - 1.0, rcond=None)
    d = 1.0 - a - b - c
    g_fit = a * t ** 3 + b * t ** 2 + c * t + d
    err = float(np.max(np.abs(g_fit - g) * t * R0))
    v = 2.0 * math.degrees(math.atan(W / 2.0 / fh))
    return dict(a=float(a), b=float(b), c=float(c), d=float(d), v=v, f_px=fh,
                shift_x=float(model.cx - (W - 1) / 2.0),
                shift_y_fits=float(model.cy - (H - 1) / 2.0),
                max_err_px=err)
