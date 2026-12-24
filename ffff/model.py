"""Lens model choice for an image folder (D2): DDDD profile, else measured ZPN c3, else approximate equidistant."""

from __future__ import annotations

import os

from ffff.geometry import ZPNProjector, projector_for


def camera_lens(src):
    """EXIF camera model and lens of a RAW/JPEG/TIFF (FITS: INSTRUME, no lens). -> (model, lens)"""
    try:
        if src.lower().endswith((".fit", ".fits", ".fts")):
            from astropy.io import fits
            return str(fits.getheader(src).get("INSTRUME", "")).strip(), ""
        from aaaa_common.exif import read_exif
        ex = read_exif(src)
        return str(ex.get("model") or "").strip(), str(ex.get("lens") or "").strip()
    except Exception:  # noqa: BLE001
        return "", ""


def resolve(path, shape, mode="auto", store_root=None):
    """-> (projector, German description). mode "equidistant" forces the approximate model."""
    h, w = shape
    if mode == "equidistant":
        return ZPNProjector(w, h), "äquidistant (genähert)"
    folder = os.path.dirname(os.path.abspath(path))
    from aaaa_common import lens_sidecar as LS
    try:
        from aaaa_common.profiles import ProfileStore, default_store_root
        root = store_root or default_store_root()
        if os.path.isdir(root):
            model, lens = camera_lens(path)
            prof = ProfileStore(root).find(model, lens, LS.effective(folder)["lens"] or None, w, h)
            if prof:
                p = projector_for(w, h, prof)
                if p.kind == "profile":
                    return p, f"DDDD-Profil {prof['id']}"
    except Exception:  # noqa: BLE001 – a broken profile store falls back to the approximate model
        pass
    e = LS.effective(folder)
    if e["c3"] is not None and e["scale"] > 0:
        p = projector_for(w, h, None, e["c3"], e["scale"] / 3600.0)
        return p, f"ZPN c3 = {e['c3']:.3f}, {e['scale']:.1f}″/px (gemessen, genähert)"
    return ZPNProjector(w, h), "äquidistant (genähert)"
