"""
Facet geometry and lens projection (FFFF core, no Siril, no UI).

Camera frame of the fisheye: x to the right, y up (FITS row order: row 0 at the bottom, rows grow upwards in
the shown image), z along the optical axis. A facet is a virtual rectilinear camera turned by
R = Ry(yaw) · Rx(pitch) · Rz(roll): positive yaw turns right, positive pitch turns up, positive roll turns
clockwise in the preview. Facet pixel (i, j) (column, row, 0-based, FITS order) has the facet ray
d_f = ((i − cx) / f, (j − cy) / f, 1); its fisheye ray is R · d_f.

Projectors map camera rays to source pixels and back:
  LensProjector  – DDDD profile (aaaa_common.lensmodel.LensModel), exact
  ZPNProjector   – R = ψ + c3·ψ³ (c3 measured by SSSS), or equidistant (c3 = 0, approximate)
  WCSProjector   – a full-frame WCS (e.g. the registered meteor master): ray -> sky -> pixel
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, asdict

import numpy as np

from aaaa_common.lensmodel import FISHEYE_MAX_PSI, LensModel, radec_to_vec, vec_to_radec


# ----------------------------------------------------------------------------- rotation

def rotation(yaw, pitch, roll):
    """R = Ry(yaw) · Rx(pitch) · Rz(roll), angles in degrees (facet frame -> fisheye camera frame)."""
    a, b, c = (math.radians(v) for v in (yaw, pitch, roll))
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    rx = np.array([[1, 0, 0], [0, math.cos(b), math.sin(b)], [0, -math.sin(b), math.cos(b)]])
    rz = np.array([[math.cos(c), math.sin(c), 0], [-math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return ry @ rx @ rz


# ----------------------------------------------------------------------------- facet

@dataclass
class Facet:
    id: str
    width: int
    height: int
    hfov: float           # horizontal field of view in degrees (< 180)
    yaw: float = 0.0
    pitch: float = 0.0
    roll: float = 0.0

    @property
    def f(self):
        """Focal length of the facet in pixels."""
        return (self.width / 2.0) / math.tan(math.radians(self.hfov) / 2.0)

    @property
    def vfov(self):
        return math.degrees(2.0 * math.atan((self.height / 2.0) / self.f))

    @property
    def cx(self):
        return (self.width - 1) / 2.0

    @property
    def cy(self):
        return (self.height - 1) / 2.0

    @property
    def R(self):
        return rotation(self.yaw, self.pitch, self.roll)

    def rays(self, i, j):
        """Facet pixels -> unit rays in the fisheye camera frame (N, 3)."""
        i, j = np.asarray(i, float).ravel(), np.asarray(j, float).ravel()
        d = np.stack([(i - self.cx) / self.f, (j - self.cy) / self.f, np.ones_like(i)], axis=1)
        d /= np.linalg.norm(d, axis=1)[:, None]
        return d @ self.R.T

    def to_facet(self, rays):
        """Fisheye camera rays (N, 3) -> facet pixels (i, j) and mask (in front of the facet camera)."""
        d = np.asarray(rays, float) @ self.R
        ok = d[:, 2] > 1e-9
        z = np.where(ok, d[:, 2], 1.0)
        return self.cx + self.f * d[:, 0] / z, self.cy + self.f * d[:, 1] / z, ok

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(id=str(d["id"]), width=int(d["width"]), height=int(d["height"]), hfov=float(d["hfov"]),
                   yaw=float(d.get("yaw", 0.0)), pitch=float(d.get("pitch", 0.0)), roll=float(d.get("roll", 0.0)))


def fov_from_focal(f_mm):
    """Full-frame-equivalent focal length -> (horizontal, vertical) field of view in degrees, 3:2 (D5b)."""
    f = float(f_mm)
    return math.degrees(2 * math.atan(36.0 / (2 * f))), math.degrees(2 * math.atan(24.0 / (2 * f)))


# ----------------------------------------------------------------------------- projectors

class Projector:
    """Camera ray <-> source pixel. Subclasses set width, height, approximate, kind."""
    width = 0
    height = 0
    approximate = False
    kind = ""

    def project(self, rays):           # -> (x, y, ok)
        raise NotImplementedError

    def unproject(self, x, y):         # -> rays (N, 3), ok
        raise NotImplementedError

    def describe(self):
        return dict(kind=self.kind, width=self.width, height=self.height, approximate=self.approximate)

    def key(self):
        return hashlib.sha1(json.dumps(self.describe(), sort_keys=True, default=str).encode()).hexdigest()[:16]

    def centre_scale(self):
        """Angle per pixel at the centre (deg/px)."""
        cx, cy = (self.width - 1) / 2.0, (self.height - 1) / 2.0
        r, _ok = self.unproject(np.array([cx, cx + 1.0]), np.array([cy, cy]))
        return math.degrees(math.acos(float(np.clip(r[0] @ r[1], -1, 1))))


class LensProjector(Projector):
    """DDDD profile (exact)."""
    kind = "profile"

    def __init__(self, model: LensModel, profile_id=""):
        self.m = model
        self.width, self.height = int(model.width), int(model.height)
        self.profile_id = profile_id

    def _par(self):
        return np.array([1.0, float(self.m.parity), 1.0])

    def project(self, rays):
        # camera y follows the source rows: the profile's parity is undone here, so facets are never mirrored
        xn, yn, ok = self.m.vec_to_norm(np.asarray(rays, float) * self._par())
        x, y = self.m.norm_to_pix(xn, yn)
        return x, y, ok

    def unproject(self, x, y):
        v = self.m.pix_to_vec(np.asarray(x, float).ravel(), np.asarray(y, float).ravel()) * self._par()
        ok = np.arccos(np.clip(v[:, 2], -1, 1)) < FISHEYE_MAX_PSI if self.m.fisheye else v[:, 2] > 0
        return v, ok

    def describe(self):
        d = super().describe()
        d.update(profile=self.profile_id, model=self.m.to_dict())
        return d


class ZPNProjector(Projector):
    """Radial R/f = ψ + c3·ψ³ around (cx, cy). c3 = 0 and f = hypot(W−1, H−1)/π: approximate equidistant."""

    def __init__(self, width, height, f=None, c3=0.0, cx=None, cy=None, parity=1, approximate=None,
                 max_psi=FISHEYE_MAX_PSI):
        self.width, self.height = int(width), int(height)
        self.f = float(f) if f else math.hypot(self.width - 1, self.height - 1) / math.pi
        self.c3 = float(c3 or 0.0)
        self.cx = (self.width - 1) / 2.0 if cx is None else float(cx)
        self.cy = (self.height - 1) / 2.0 if cy is None else float(cy)
        self.parity = 1 if parity >= 0 else -1
        self.max_psi = float(max_psi)
        self.approximate = (f is None and not c3) if approximate is None else bool(approximate)
        self.kind = "equidistant" if not self.c3 else "zpn"

    def project(self, rays):
        v = np.asarray(rays, float)
        vx, vy, vz = v[:, 0], v[:, 1], v[:, 2]
        rho = np.hypot(vx, vy)
        psi = np.arctan2(rho, vz)
        r = psi + self.c3 * psi ** 3
        s = np.where(rho > 1e-12, r / np.where(rho > 1e-12, rho, 1.0), 0.0)
        ok = (psi < self.max_psi) & (1.0 + 3.0 * self.c3 * psi ** 2 > 0)
        return self.cx + self.f * vx * s, self.cy + self.f * self.parity * vy * s, ok

    def unproject(self, x, y):
        dx = (np.asarray(x, float).ravel() - self.cx) / self.f
        dy = self.parity * (np.asarray(y, float).ravel() - self.cy) / self.f
        r = np.hypot(dx, dy)
        psi = r.copy()
        for _ in range(30):
            psi = psi - (psi + self.c3 * psi ** 3 - r) / (1.0 + 3.0 * self.c3 * psi ** 2)
        s = np.where(r > 1e-12, np.sin(psi) / np.where(r > 1e-12, r, 1.0), 1.0)
        v = np.stack([dx * s, dy * s, np.cos(psi)], axis=1)
        return v, psi < self.max_psi

    def describe(self):
        d = super().describe()
        d.update(f=round(self.f, 6), c3=self.c3, cx=self.cx, cy=self.cy, parity=self.parity)
        return d


class WCSProjector(Projector):
    """
    Full-frame WCS as lens: the camera frame is fixed at the image centre (z = sky direction of the centre
    pixel, x towards +column, y towards +row). Ray -> sky (matrix M) -> pixel through the WCS.
    """
    kind = "wcs"

    def __init__(self, wcs, shape):
        self.w = wcs
        self.height, self.width = int(shape[0]), int(shape[1])
        cx, cy = (self.width - 1) / 2.0, (self.height - 1) / 2.0
        ra, dec = wcs.all_pix2world(np.array([cx, cx + 1.0, cx]), np.array([cy, cy, cy + 1.0]), 0)
        v = radec_to_vec(ra, dec)
        z = v[0]
        ex = v[1] - z * (v[1] @ z)
        ex /= np.linalg.norm(ex)
        ey = np.cross(z, ex)
        if ey @ (v[2] - z) < 0:              # mirrored WCS: keep +y towards +row
            ey = -ey
        self.M = np.stack([ex, ey, z], axis=1)          # camera ray -> sky vector
        self.approximate = False

    def sky(self, rays):
        return np.asarray(rays, float) @ self.M.T

    def project(self, rays):
        import warnings
        s = self.sky(rays)
        ra, dec = vec_to_radec(s)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            x, y = self.w.all_world2pix(ra, dec, 0, quiet=True)
            ra2, dec2 = self.w.all_pix2world(x, y, 0)
        back = radec_to_vec(ra2, dec2)
        ok = np.isfinite(x) & np.isfinite(y) & (np.nan_to_num(np.sum(back * s, axis=1)) > math.cos(math.radians(0.01)))
        return np.nan_to_num(x, nan=-1e9), np.nan_to_num(y, nan=-1e9), ok

    def unproject(self, x, y):
        ra, dec = self.w.all_pix2world(np.asarray(x, float).ravel(), np.asarray(y, float).ravel(), 0)
        s = radec_to_vec(ra, dec)
        ok = np.all(np.isfinite(s), axis=1)
        return np.nan_to_num(s) @ self.M, ok

    def describe(self):
        d = super().describe()
        d.update(wcs=self.w.to_header_string(relax=True))
        return d


def facet_tan_wcs(proj: WCSProjector, facet: Facet):
    """
    TAN WCS of a facet derived from the WCS of its source (use A, D4): CRVAL = sky of the facet centre,
    CD fitted exactly (the facet is a gnomonic projection). -> astropy WCS (0-based facet pixels)
    """
    from astropy.wcs import WCS
    c = facet.rays(np.array([facet.cx]), np.array([facet.cy]))
    ra0, dec0 = vec_to_radec(proj.sky(c))
    w0 = WCS(naxis=2)
    w0.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w0.wcs.crval = [float(ra0[0]), float(dec0[0])]
    w0.wcs.crpix = [1.0, 1.0]
    w0.wcs.cd = np.eye(2)
    w0.wcs.set()
    d = 0.05 * min(facet.width, facet.height)
    gx, gy = np.meshgrid(np.linspace(-d, d, 5), np.linspace(-d, d, 5))
    dx, dy = gx.ravel(), gy.ravel()
    ra, dec = vec_to_radec(proj.sky(facet.rays(facet.cx + dx, facet.cy + dy)))
    ix, iy = w0.wcs_world2pix(ra, dec, 0)
    A = np.stack([dx, dy], axis=1)
    mx, *_ = np.linalg.lstsq(A, ix, rcond=None)
    my, *_ = np.linalg.lstsq(A, iy, rcond=None)
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crval = [float(ra0[0]), float(dec0[0])]
    w.wcs.crpix = [facet.cx + 1.0, facet.cy + 1.0]
    w.wcs.cd = np.array([mx, my])
    w.wcs.set()
    return w


# ----------------------------------------------------------------------------- model choice

def projector_for(width, height, profile=None, c3=None, scale_deg=None):
    """Lens model as in D2: DDDD profile dict (with "model", "id"), else ZPN with c3 and the central scale
    (deg/px, as measured by SSSS), else approximate equidistant. The profile must match the image size."""
    if profile and (profile.get("model") or {}).get("width") == width and profile["model"].get("height") == height:
        return LensProjector(LensModel.from_dict(profile["model"]), profile.get("id", ""))
    if c3 is not None and scale_deg:
        return ZPNProjector(width, height, f=180.0 / math.pi / float(scale_deg), c3=c3, approximate=True)
    return ZPNProjector(width, height)
