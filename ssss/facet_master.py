"""
Optional facet split of the registered meteor master for Hugin/PTGui (change ffff-fisheye-facets, use A).

The master's WCS serves as lens (ffff.geometry.WCSProjector), so every facet gets an exact TAN WCS without a new
plate solve. A filled master (change ssss-sky-fill) brings its sky mask: facet mask = validity AND sky mask,
written as alpha into the facet TIFF; facets without sky are skipped.
"""

from __future__ import annotations

import json
import os
import re

import numpy as np

import ffff.layout as L
import ffff.mapping as MP
from ffff.geometry import WCSProjector, facet_tan_wcs, fov_from_focal

FACET_DIR = "facets"
FOCAL_PRESETS = (14, 20, 24, 28, 35, 50)
CHECK_PX = 0.5
_WCS_KEY = re.compile(r"^(WCSAXES|CRPIX\d|CRVAL\d|CDELT\d|CTYPE\d|CUNIT\d|CD\d_\d|PC\d_\d|PV\d_\d+|LONPOLE|LATPOLE|"
                      r"RADESYS|EQUINOX|MJDREF|A_\w+|B_\w+|AP_\w+|BP_\w+|NAXIS\d*|BITPIX|SIMPLE|EXTEND|BZERO|BSCALE)$")


def angles_text(f_mm):
    h, v = fov_from_focal(f_mm)
    return f"{f_mm:g} mm ≙ {h:.1f}° × {v:.1f}°".replace(".", ",")


def _wcs_check(fw, master_wcs, mx, my, valid, step=16):
    jj, ii = np.mgrid[0:valid.shape[0]:step, 0:valid.shape[1]:step]
    ok = valid[jj, ii]
    if not ok.any():
        return 0.0
    ra, dec = fw.all_pix2world(ii[ok], jj[ok], 0)
    u, v = master_wcs.all_world2pix(ra, dec, 0, quiet=True)
    return float(np.nanmax(np.hypot(u - mx[jj, ii][ok], v - my[jj, ii][ok])))


def split_master(master_fit, out_dir, focal_mm=24.0, layout_path=None, mask_png=None, trails=(), log=print):
    """
    Split the registered master into facets in out_dir (meteors/facets).
    trails: [(name, (u0, v0), (u1, v1))] end points in master pixels, for the border check.
    -> dict(facets=[written ids], skipped=[ids], shares, crossing=[names])
    """
    from astropy.io import fits
    from astropy.wcs import WCS
    from aaaa_common.imgops import write_tiff
    from ssss.sky_fill import read_mask_png, write_mask_png
    with fits.open(master_fit, memmap=False) as hdul:
        data = np.asarray(hdul[0].data, np.float32)
        hdr = hdul[0].header.copy()
    shape = data.shape[-2:]
    mw = WCS(hdr, naxis=2)
    if mw.wcs.ctype[0].endswith("ZPN"):
        import json
        from aaaa_common.meteor_astrometry import refine_master
        mw, diagnostics = refine_master(mw, data)
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "astrometry.json"), "w", encoding="utf8") as stream:
            json.dump(diagnostics, stream, indent=2)
        log(f"ZPN: {diagnostics.get('after_px', diagnostics.get('reason'))}")
    proj = WCSProjector(mw, shape)
    sky = None
    if mask_png and os.path.isfile(mask_png):
        sky = read_mask_png(mask_png)
        if sky.shape != shape:
            log(f"  Himmelsmaske {os.path.basename(mask_png)} passt nicht zur Größe des Masters – ignoriert")
            sky = None
    if layout_path:
        lay = L.load(layout_path)
        log(f"Kacheln aus Layout {layout_path}: {len(lay['facets'])}")
    else:
        lay = L.grid_layout(proj, focal_mm, sky=sky)
        d = lay["defaults"]
        log(f"Kacheln (FFFF): {angles_text(focal_mm)}, {d['width']}×{d['height']} px, {len(lay['facets'])} Kacheln "
            f"(Maßstab Mitte {proj.centre_scale():.4f}°/px)")
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(master_fit))[0]
    base = fits.Header()
    for card in hdr.cards:
        if card.keyword and not _WCS_KEY.match(card.keyword) and card.keyword not in ("COMMENT", "HISTORY"):
            base.append(card, end=True)
    written, skipped, manifest = [], [], []
    for fc in L.facets_of(lay):
        mx, my, valid = MP.facet_map(proj, fc, shape)
        mask = MP.resample_mask(sky, mx, my, valid) if sky is not None else valid
        share = float(mask.mean())
        if sky is not None and not mask.any():
            log(f"  Kachel {fc.id}: nur Vordergrund – nicht geschrieben")
            skipped.append(fc.id)
            continue
        out = MP.resample(data, mx, my, valid)
        if sky is not None:
            out = out * mask if out.ndim == 2 else out * mask[None]
        fw = facet_tan_wcs(proj, fc)
        err = _wcs_check(fw, mw, mx, my, valid)
        h = base.copy()
        if err < CHECK_PX:
            h.update(fw.to_header(relax=True))
            h["PLTSOLVD"] = (True, "TAN WCS derived from the master WCS")
        else:
            log(f"  Kachel {fc.id}: abgeleitetes WCS weicht {err:.2f} px ab – ohne WCS geschrieben")
        h["FACETID"] = (fc.id, "FFFF facet")
        h["FACETFOV"] = (round(fc.hfov, 3), "Horizontal field of view (deg)")
        h.add_history(f"FFFF facet of {os.path.basename(master_fit)}: yaw {fc.yaw:.2f} pitch {fc.pitch:.2f} "
                      f"roll {fc.roll:.2f}")
        name = f"{stem}_{fc.id}"
        fp, tp = os.path.join(out_dir, name + ".fit"), os.path.join(out_dir, name + ".tif")
        fits.PrimaryHDU(out, h).writeto(fp + ".part", overwrite=True, output_verify="silentfix")
        os.replace(fp + ".part", fp)
        write_tiff(tp + ".part", out, 16, alpha=mask if sky is not None else None)
        os.replace(tp + ".part", tp)
        write_mask_png(os.path.join(out_dir, name + "_mask.png"), mask)
        written.append(fc.id)
        manifest.append(dict(facet=fc.id, fit=fp, tif=tp, sky_share=round(share, 4), wcs_error_px=round(err, 4),
                             yaw=fc.yaw, pitch=fc.pitch, roll=fc.roll, hfov=fc.hfov))
        log(f"  Kachel {fc.id}: {share:.0%} " + ("Himmel" if sky is not None else "gültig") + f" -> {os.path.basename(tp)}")
    L.save(os.path.join(out_dir, L.LAYOUT_FILE), lay)
    with open(os.path.join(out_dir, "ffff_manifest.jsonl"), "w", encoding="utf-8") as fh:
        for r in manifest:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    _cnt, _ok, shares = L.coverage(proj, lay, step=32, sky=sky)
    log(f"  Abdeckung: {shares['zero']:.0%} ohne Kachel, {shares['one']:.0%} einfach, {shares['more']:.0%} "
        "mehrfach")
    crossing = []
    fl = [f for f in L.facets_of(lay) if f.id in written]
    for name, p0, p1 in trails or ():
        rays, ok = proj.unproject(np.array([p0[0], p1[0]], float), np.array([p0[1], p1[1]], float))
        if not ok.all():
            continue
        inside, touch = False, []
        for fc in fl:
            i, j, front = fc.to_facet(rays)
            inn = front & (i >= 0) & (j >= 0) & (i <= fc.width - 1) & (j <= fc.height - 1)
            if inn.all():
                inside = True
                break
            if inn.any():
                touch.append(fc.id)
        if not inside:
            crossing.append(name)
            log(f"  Spur {name} liegt in keiner Kachel ganz – berührt {', '.join(touch) or 'keine'}")
    return dict(facets=written, skipped=skipped, shares=shares, crossing=crossing)
