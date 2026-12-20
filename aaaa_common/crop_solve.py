"""
Plate solving of wide-angle and fisheye frames on a binned centre crop, shared by SSSS and DDDD.

Siril/astrometry.net cannot fit a 100°+ field with TAN+SIP, but a 2×2-binned crop of 25 % of the width
around the image centre solves in seconds. This module cuts the crop, solves it through Siril and turns the
result into full-frame geometry:
  - local solution: sky position and CD matrix at the frame centre,
  - ZPN WCS with one radial coefficient c3 (R = ψ + c3·ψ³; 0 = equidistant fisheye, ~1/3 = rectilinear),
  - or, with a DDDD lens profile, the exact profile WCS (rotation fitted to the crop solution).
"""

from __future__ import annotations

import math
import os

import numpy as np

from aaaa_common import siril_cmds as C
from aaaa_common.imgops import read_fits, write_fits, luminance

BIN = 2                 # luminance binning before solving
CROP_FRAC = 0.25        # side of the square crop as share of the binned width
OFFSET_FRAC = 0.5       # centre of the test crop, share of the half width right of the centre
TEST_SCALE = 0.85       # scale hint factor for the test crop: off-axis a normal lens shrinks the scale (~0.8),
                        # a fisheye hardly (~0.96); Siril searches about ±18 % around the hint
C3_RANGE = (-0.3, 0.6)  # plausible radial coefficients
C3_NORMAL = 0.1         # c3 from here on: label "rectilinear" (ideal 1/3), below: fisheye


# ----------------------------------------------------------------------------- WCS text

def wcs_from_header_text(text):
    from astropy.io import fits
    from astropy.wcs import WCS
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return WCS(fits.Header.fromstring(text, sep="\n"), naxis=2, relax=True)


def wcs_to_text(wcs):
    return wcs.to_header(relax=True).tostring(sep="\n")


# ----------------------------------------------------------------------------- crop geometry

def bin_lum(data, b=BIN):
    """Luminance binned b×b (mean)."""
    lum = luminance(data)
    h, w = (lum.shape[0] // b) * b, (lum.shape[1] // b) * b
    return lum[:h, :w].reshape(h // b, b, w // b, b).mean(axis=(1, 3))


def crop_box(shape_b, frac=CROP_FRAC, offset=0.0):
    """Square crop in the binned image: centre crop, or shifted by offset × half width. -> (x0, y0, side)"""
    hb, wb = shape_b
    s = max(8, min(hb, int(round(wb * frac))))
    cx = wb / 2.0 + offset * wb / 2.0
    x0 = int(max(0, min(wb - s, round(cx - s / 2.0))))
    return x0, (hb - s) // 2, s


def crop_to_frame(x, y, x0, y0, b=BIN):
    """0-based crop pixel of the binned image -> 0-based frame pixel."""
    return b * (np.asarray(x, float) + x0) + (b - 1) / 2.0, b * (np.asarray(y, float) + y0) + (b - 1) / 2.0


def frame_to_crop(x, y, x0, y0, b=BIN):
    return (np.asarray(x, float) - (b - 1) / 2.0) / b - x0, (np.asarray(y, float) - (b - 1) / 2.0) / b - y0


def centre_solution(wcs_crop, x0, y0, frame_shape, b=BIN):
    """Solved crop WCS -> (sky position of the frame centre, CD matrix at full resolution)."""
    h, w = frame_shape
    cx, cy = frame_to_crop((w - 1) / 2.0, (h - 1) / 2.0, x0, y0, b)
    ra, dec = wcs_crop.all_pix2world([cx], [cy], 0)
    return (float(ra[0]), float(dec[0])), np.asarray(wcs_crop.pixel_scale_matrix, float) / b


def scale_of(cd):
    """Pixel scale in ″/px of a CD matrix."""
    return math.sqrt(abs(np.linalg.det(np.asarray(cd, float)))) * 3600.0


# ----------------------------------------------------------------------------- full-frame WCS

def frame_wcs(crval, cd, frame_shape, c3=None):
    """Full-frame WCS with the reference pixel in the image centre: TAN (c3 None) or ZPN with
    R = ψ + c3·ψ³ (c3 = 0: equidistant fisheye)."""
    from astropy.wcs import WCS
    h, w = frame_shape
    wcs = WCS(naxis=2)
    p = "TAN" if c3 is None else "ZPN"
    wcs.wcs.ctype = [f"RA---{p}", f"DEC--{p}"]
    wcs.wcs.crval = [float(crval[0]), float(crval[1])]
    wcs.wcs.crpix = [(w + 1) / 2.0, (h + 1) / 2.0]
    wcs.wcs.cd = np.asarray(cd, float)
    if c3 is not None:
        wcs.wcs.set_pv([(2, 1, 1.0), (2, 3, float(c3))])
    wcs.wcs.set()
    return wcs


def crop_half_angle(cd, side_b, b=BIN):
    """Half side of the crop in radians."""
    return math.radians(scale_of(cd) / 3600.0) * side_b * b / 2.0


def _psi_of(rn, c3, iters=30):
    """Inverse of R = ψ + c3·ψ³ (Newton)."""
    psi = np.asarray(rn, float).copy()
    for _ in range(iters):
        psi = psi - (psi + c3 * psi ** 3 - rn) / (1.0 + 3.0 * c3 * psi ** 2)
    return psi


def tan_fit_factor(c3, half_angle, n=41):
    """
    The crop is solved with a linear TAN model. Over a square crop of the given half side (radians at the
    true centre scale) a lens with R = ψ + c3·ψ³ is then fitted with a slightly different scale:
    f_fit / f_true (least squares over a uniform pixel grid, like the stars of the crop).
    The CD matrix of the local solution times this factor is the true CD at the centre.
    """
    if half_angle <= 0:
        return 1.0
    g = np.linspace(-half_angle, half_angle, n)
    rn = np.hypot(*np.meshgrid(g, g)).ravel()
    t = np.tan(_psi_of(rn, c3))
    return float(np.sum(rn * t) / np.sum(t * t))


def measure_c3(wcs_crop, box, frame_shape, test_wcs, test_box, n=9):
    """
    Radial coefficient c3 of R = ψ + c3·ψ³ from the solved off-centre test crop.

    Siril fits a linear solution to each crop with a free offset, so over the crop's stars the mean pixel
    residual of that solution is zero. c3 is chosen so that the model built from the centre solution puts the
    sky positions of the test crop's grid, on average, on their pixels (radial component; bisection).
    -> c3 or None (no sign change in the plausible range)
    """
    x0, y0, side = test_box
    g = np.linspace(0, side - 1, n)
    gx, gy = np.meshgrid(g, g)
    gx, gy = gx.ravel(), gy.ravel()
    ra, dec = test_wcs.all_pix2world(gx, gy, 0)
    fx, fy = crop_to_frame(gx, gy, x0, y0)
    h, w = frame_shape
    u = np.array([fx.mean() - (w - 1) / 2.0, fy.mean() - (h - 1) / 2.0])
    if np.hypot(*u) < 1e-6:
        return None
    u /= np.hypot(*u)

    def off(c3):
        m = local_frame_wcs(wcs_crop, box, frame_shape, c3)
        qx, qy = m.all_world2pix(ra, dec, 0, quiet=True)
        return float(np.mean((qx - fx) * u[0] + (qy - fy) * u[1]))

    lo, hi = C3_RANGE
    flo, fhi = off(lo), off(hi)
    if not (math.isfinite(flo) and math.isfinite(fhi)) or flo * fhi > 0:
        return None
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        fm = off(mid)
        if not math.isfinite(fm):
            return None
        if (fm > 0) == (fhi > 0):
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return 0.5 * (lo + hi)


def c3_label(c3):
    return "rectilinear" if c3 >= C3_NORMAL else "fisheye"


def local_frame_wcs(wcs_crop, box, frame_shape, c3=None):
    """Frame WCS around the centre from a crop solution: TAN, or ZPN with c3 (CD corrected for the TAN fit)."""
    crval, cd = centre_solution(wcs_crop, box[0], box[1], frame_shape)
    if c3 is not None:
        cd = cd * tan_fit_factor(c3, crop_half_angle(cd, box[2]))
    return frame_wcs(crval, cd, frame_shape, c3)


def profile_frame_wcs(model, wcs_crop, box, frame_shape):
    """
    Frame WCS from a DDDD lens profile: camera rotation fitted to the crop solution (inner half of the crop),
    then the profile's ZPN WCS. -> (WCS, max. error of the ZPN vs. the model in px)
    """
    from aaaa_common.lensmodel import kabsch, radec_to_vec, zpn_wcs
    x0, y0, side = box
    g = np.linspace(side * 0.25, side * 0.75 - 1, 9)
    gx, gy = np.meshgrid(g, g)
    gx, gy = gx.ravel(), gy.ravel()
    ra, dec = wcs_crop.all_pix2world(gx, gy, 0)
    fx, fy = crop_to_frame(gx, gy, x0, y0)
    R = kabsch(radec_to_vec(ra, dec), model.pix_to_vec(fx, fy))
    return zpn_wcs(model, R)


# ----------------------------------------------------------------------------- Siril

def _flipped(saved, crop):
    """True if Siril saved the crop with reversed row order."""
    a, b = np.asarray(saved, float), np.asarray(crop, float)
    if a.shape != b.shape:
        return False

    def corr(x, y):
        x, y = x - x.mean(), y - y.mean()
        n = math.sqrt(float((x * x).sum() * (y * y).sum()))
        return float((x * y).sum()) / n if n > 0 else 0.0
    return corr(a, b[::-1]) > corr(a, b) + 0.1


def _unflip(wcs, side):
    """WCS of a row-reversed image -> WCS of the original row order (linear part only)."""
    w = wcs.deepcopy()
    w.sip = None
    w.wcs.ctype = [c.replace("-SIP", "") for c in w.wcs.ctype]
    m = np.asarray(w.pixel_scale_matrix, float).copy()
    m[:, 1] *= -1
    crpix = list(w.wcs.crpix)
    crpix[1] = side + 1 - crpix[1]
    w.wcs.cd = m
    w.wcs.crpix = crpix
    w.wcs.set()
    return w


def solve_crop(runner, lum_b, box, work, tag, date_obs="", scale_full=0.0, log=print):
    """
    Plate solve one square crop of the binned luminance through Siril (order 1). scale_full: hint in ″/px at
    full resolution (0 = blind scale). -> WCS in 0-based crop pixels or None.
    """
    from astropy.io import fits
    from aaaa_common.siril_adapter import Cancelled, find_output
    x0, y0, side = box
    crop = np.asarray(lum_b[y0:y0 + side, x0:x0 + side], np.float32)
    lo, hi = np.percentile(crop, [1.0, 99.9]) if crop.size else (0.0, 1.0)
    img = np.clip((crop - lo) / (hi - lo), 0, 1) if hi > lo else np.zeros_like(crop)
    h = fits.Header()
    if date_obs:
        h["DATE-OBS"] = date_obs
    h["AAAABIN"], h["AAAAX0"], h["AAAAY0"] = BIN, x0, y0
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, f"crop_{tag}.fit")
    out = os.path.join(work, f"crop_{tag}_solved")
    write_fits(path, img.astype(np.float32), h)
    try:
        runner.run(C.load(path))
        if scale_full > 0:               # hint: Siril derives the scale from focal length and pixel size
            focal = 206.265 * 10.0 / (scale_full * BIN)
            runner.run(C.platesolve_blind(order=1, focal_mm=focal, pixel_um=10.0))
        else:
            runner.run(C.platesolve_blind(order=1))
        runner.run(C.save(out))
    except Cancelled:
        raise
    except Exception as e:  # noqa: BLE001
        log(f"    Ausschnitt {tag}: nicht gelöst ({e})")
        return None
    sp = find_output(out)
    if not sp or os.path.getsize(sp) == 0:
        return None
    sdata, sh = read_fits(sp)
    if "CRVAL1" not in sh or "CTYPE1" not in sh:
        return None
    from astropy.wcs import WCS
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        w = WCS(sh, naxis=2, relax=True)
    sdata = sdata[0] if sdata.ndim == 3 else sdata
    return _unflip(w, side) if _flipped(sdata, img) else w


def solve_test_crop(runner, lum_b, wcs_crop, box, frame_shape, work, tag, date_obs="", scale_full=0.0,
                    log=print):
    """Solve the off-centre test crop and measure c3. -> c3, None (implausible) or False (not solved)."""
    tbox = crop_box(lum_b.shape, offset=OFFSET_FRAC)
    w = solve_crop(runner, lum_b, tbox, work, f"{tag}_test", date_obs, scale_full * TEST_SCALE, log)
    if w is None:
        return False
    return measure_c3(wcs_crop, box, frame_shape, w, tbox)
