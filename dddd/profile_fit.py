"""
Measure a lens profile from one or more solved images.

Input per image: detected stars + one (partial) solution (WCS, e.g. from Astrometry.net
via Siril). Procedure:
  1. start values (f, centre, parity, rotation per image) from the WCS
  2. predict catalogue stars with the WCS of the image and match them (narrow radius)
  3. joint fit -> predict with the model -> match again (whole image)
     -> fit again, several times with a shrinking radius
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np

from aaaa_common.lensmodel import (LensModel, FrameMatches, fit_lens, init_from_wcs, radec_to_vec,
                        coverage_grid, fit_sip, hugin_params)
from aaaa_common.stars import match_predicted


@dataclass
class FrameData:
    name: str
    width: int
    height: int
    wcs: object               # astropy WCS (start solution)
    det_x: np.ndarray
    det_y: np.ndarray
    det_flux: np.ndarray


def field_of(frame: FrameData):
    """Field centre (RA, Dec) and radius (°) from the start solution."""
    W, H = frame.width, frame.height
    xs = np.array([W / 2, 0, W - 1, 0, W - 1])
    ys = np.array([H / 2, 0, 0, H - 1, H - 1])
    ra, dec = frame.wcs.all_pix2world(xs, ys, 0)
    v = radec_to_vec(ra, dec)
    ang = np.degrees(np.arccos(np.clip(v[1:] @ v[0], -1, 1)))
    return float(ra[0]), float(dec[0]), float(np.nanmax(ang))


def _star_region(fr: FrameData):
    if len(fr.det_x) < 20:
        return None
    return (float(np.percentile(fr.det_x, 10)), float(np.percentile(fr.det_x, 90)),
            float(np.percentile(fr.det_y, 10)), float(np.percentile(fr.det_y, 90)))


def fit_profile(frames, cat_ra, cat_dec, cat_mag, terms="k1k2k3", tangential=False,
                radii=(8.0, 5.0, 3.0), max_det_factor=3, log=print):
    if not frames:
        raise RuntimeError("Keine Bilder.")
    W, H = frames[0].width, frames[0].height
    for fr in frames:
        if (fr.width, fr.height) != (W, H):
            raise RuntimeError(f"{fr.name}: Bildgröße {fr.width}×{fr.height} ≠ {W}×{H}")
    cat_vec = radec_to_vec(cat_ra, cat_dec)
    order = np.argsort(cat_mag)
    cat_vec, cat_ra, cat_dec = cat_vec[order], np.asarray(cat_ra)[order], np.asarray(cat_dec)[order]

    # ---- start values
    inits = [init_from_wcs(fr.wcs, W, H, region=_star_region(fr)) for fr in frames]
    f0 = float(np.median([i[0] for i in inits]))
    par = [i[3] for i in inits]
    if len(set(par)) != 1:
        raise RuntimeError("Bilder haben unterschiedliche Orientierung (gespiegelt).")
    model = LensModel(width=W, height=H, f=f0, cx=(W - 1) / 2.0, cy=(H - 1) / 2.0, parity=par[0])
    Rs = [init_from_wcs(fr.wcs, W, H, f=f0, region=_star_region(fr))[4] for fr in frames]

    def matches(use_wcs, radius):
        out = []
        for j, fr in enumerate(frames):
            ndet = len(fr.det_x)
            if use_wcs:
                with np.errstate(all="ignore"):
                    px, py = fr.wcs.all_world2pix(cat_ra, cat_dec, 0, quiet=True)
                # only catalogue stars in front of the camera
                ok = (cat_vec @ Rs[j].T)[:, 2] > 0.05
            else:
                px, py, ok = model.project(Rs[j], cat_vec)
            ok &= np.isfinite(px) & np.isfinite(py) & (px > 2) & (py > 2) & \
                (px < W - 3) & (py < H - 3)
            idx = np.nonzero(ok)[0]
            nd = min(ndet, max(50, max_det_factor * len(idx)))
            ic, idet = match_predicted(px[idx], py[idx], fr.det_x[:nd], fr.det_y[:nd], radius)
            ci = idx[ic]
            out.append(FrameMatches(name=fr.name, x=fr.det_x[:nd][idet], y=fr.det_y[:nd][idet],
                                    vec=cat_vec[ci], R=Rs[j]))
        return out

    res = None
    for k, rad in enumerate(radii):
        fm = matches(k == 0, rad)
        n = sum(len(m.x) for m in fm)
        log(f"Durchgang {k + 1}: Suchradius {rad:.0f} px, {n} Zuordnungen "
            + ", ".join(f"{m.name}: {len(m.x)}" for m in fm))
        res = fit_lens(model, fm, terms=terms, tangential=tangential, log=log)
        model, Rs = res.model, res.rotations
        log(f"  RMS {res.rms:.3f} px, max {res.max_err:.2f} px, f = {model.f:.1f} px, "
            f"Zentrum {model.cx - (W - 1) / 2:+.1f}/{model.cy - (H - 1) / 2:+.1f} px")

    # ---- coverage from the stars used
    allx = np.concatenate([m.x[u] for m, u in zip(fm, res.used_mask)])
    ally = np.concatenate([m.y[u] for m, u in zip(fm, res.used_mask)])
    grid = coverage_grid(W, H, allx, ally)
    return res, grid


def profile_quality(res, grid, sip_order=5):
    model = res.model
    sip = fit_sip(model, order=sip_order)
    hug = hugin_params(model)
    cells = grid.size
    filled = int((grid >= 5).sum())
    return dict(
        rms_px=round(res.rms, 4), max_px=round(res.max_err, 3), stars=res.n_used,
        coverage_cells=f"{filled}/{cells}", coverage=grid.tolist(),
        coverage_ok=bool(filled == cells),
        edge_correction_px=round(model.edge_correction(), 2),
        sip_order=sip_order, sip_err_px=round(sip["err_forward"], 4),
        sip_inv_err_px=round(sip["err_inverse"], 4),
        hugin={k: round(v, 6) for k, v in hug.items()},
        per_frame=[dict(name=n, stars=c, rms_px=round(r, 3)) for n, c, r in res.per_frame],
    ), sip


def frames_from_fits(paths, max_stars=4000, log=print):
    """Load solved FITS: start solution from the header, detect stars."""
    from astropy.wcs import WCS
    from aaaa_common.stars import detect_stars, luminance_from_fits
    out = []
    for p in paths:
        lum, hdr = luminance_from_fits(p)
        w = WCS(hdr, naxis=2)
        if not w.has_celestial:
            log(f"{p}: keine Lösung im Header – übersprungen")
            continue
        st = detect_stars(lum, max_stars=max_stars)
        H, W = lum.shape
        out.append(FrameData(name=os.path.basename(p), width=W, height=H, wcs=w,
                             det_x=st["x"], det_y=st["y"], det_flux=st["flux"]))
        log(f"{os.path.basename(p)}: {len(st['x'])} Sterne erkannt")
    return out


def measure_profile(paths, maglim=7.5, cache_dir=None, terms="k1k2k3", tangential=False, log=print):
    """Complete measurement from solved FITS (Hipparcos via VizieR, cached)."""
    from aaaa_common.stars import query_hipparcos
    frames = frames_from_fits(paths, log=log)
    if not frames:
        raise RuntimeError("Kein Bild mit Lösung.")
    fields = [field_of(fr) for fr in frames]
    v = radec_to_vec([f[0] for f in fields], [f[1] for f in fields]).sum(axis=0)
    v /= np.linalg.norm(v)
    ra_c = float(np.degrees(np.arctan2(v[1], v[0])) % 360)
    dec_c = float(np.degrees(np.arcsin(v[2])))
    vf = radec_to_vec([f[0] for f in fields], [f[1] for f in fields])
    rad = float(max(np.degrees(np.arccos(np.clip(vf @ v, -1, 1))) + np.array([f[2] for f in fields])) + 2)
    log(f"Katalog: Hipparcos bis {maglim} mag um RA {ra_c:.1f}°, Dec {dec_c:.1f}°, Radius {rad:.0f}°")
    cat = query_hipparcos(ra_c, dec_c, rad, maglim, cache_dir)
    log(f"{len(cat[0])} Katalogsterne")
    res, grid = fit_profile(frames, *cat, terms=terms, tangential=tangential, log=log)
    return res, grid, frames
