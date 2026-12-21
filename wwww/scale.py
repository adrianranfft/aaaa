"""
Image scale for the reference solve, determined automatically: focal length and pixel size from a manual
override, the DDDD profile, EXIF, the FITS header of the calibrated reference or the known sensor width.

The image size comes from the calibrated reference frame: without rawpy, the EXIF size of a NEF can belong
to an embedded 160 × 120 preview, which gives pixel sizes far off (e.g. 224 µm instead of 5.94 µm).
"""

from __future__ import annotations

import os
from dataclasses import dataclass

FOCAL_RANGE = (1.0, 5000.0)     # mm
PIXEL_RANGE = (1.0, 30.0)       # µm


@dataclass
class ScaleGuess:
    focal_mm: float = 0.0
    pixel_um: float = 0.0
    focal_source: str = ""      # "manuell" | "DDDD" | "EXIF" | "FITS" | ""
    pixel_source: str = ""      # "manuell" | "DDDD" | "FITS" | "EXIF" | "Sensorbreite" | "Kleinbild-Äquivalent" | ""
    profile: dict | None = None  # matching DDDD profile with distortion file ("_wcs")

    @property
    def known(self):
        return self.focal_mm > 0 and self.pixel_um > 0


def plausible(value, rng):
    try:
        v = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    return v if rng[0] <= v <= rng[1] else 0.0


def usable_profiles(store):
    """DDDD profiles with a distortion file (fisheye profiles have none)."""
    if store is None:
        return []
    return [p for p in store.list_profiles() if os.path.isfile(p.get("_wcs", ""))]


def _fits_header(path):
    if not path or not os.path.isfile(path) or os.path.getsize(path) == 0:
        return {}
    try:
        from astropy.io import fits
        return fits.getheader(path)
    except Exception:  # noqa: BLE001
        return {}


def resolve_scale(light_file, ref_fits=None, store=None, focal_mm=0.0, pixel_um=0.0):
    """
    -> ScaleGuess. light_file: first original light (EXIF); ref_fits: calibrated reference frame (true size,
    FOCALLEN/XPIXSZ); focal_mm/pixel_um > 0 are manual overrides. Never raises; unknown values stay 0.
    """
    from aaaa_common.exif import _exif_tags, pixel_from_tags, read_exif
    g = ScaleGuess()
    if plausible(focal_mm, FOCAL_RANGE):
        g.focal_mm, g.focal_source = float(focal_mm), "manuell"
    if plausible(pixel_um, PIXEL_RANGE):
        g.pixel_um, g.pixel_source = float(pixel_um), "manuell"

    try:
        ex = read_exif(light_file) if light_file else {}
    except Exception:  # noqa: BLE001
        ex = {}
    tags = _exif_tags(light_file) if light_file else {}
    hdr = _fits_header(ref_fits)
    width, height = int(hdr.get("NAXIS1", 0) or 0), int(hdr.get("NAXIS2", 0) or 0)
    model = ex.get("model") or str(hdr.get("INSTRUME", "") or "").strip()

    # DDDD profile (camera + lens from EXIF, size from the calibrated frame if known)
    prof = None
    if store is not None and model:
        try:
            prof = store.find(exif_model=model, exif_lens=ex.get("lens"), width=width or None,
                              height=height or None)
        except Exception:  # noqa: BLE001
            prof = None
    if prof is not None:
        if os.path.isfile(prof.get("_wcs", "")):
            g.profile = prof
        eq = store.equipment
        lens, camera = eq.lens(prof.get("lens")), eq.camera(prof.get("camera"))
        if not g.focal_mm and lens is not None and plausible(lens.focal_mm, FOCAL_RANGE):
            g.focal_mm, g.focal_source = float(lens.focal_mm), "DDDD"
        if not g.pixel_um and camera is not None and plausible(camera.pixel_um, PIXEL_RANGE):
            g.pixel_um, g.pixel_source = float(camera.pixel_um), "DDDD"

    # focal length: EXIF, then FITS
    if not g.focal_mm and plausible(ex.get("focal_mm"), FOCAL_RANGE):
        g.focal_mm, g.focal_source = float(ex["focal_mm"]), "EXIF"
    if not g.focal_mm and plausible(hdr.get("FOCALLEN"), FOCAL_RANGE):
        g.focal_mm, g.focal_source = float(hdr["FOCALLEN"]), "FITS"

    # pixel size: FITS, then EXIF rules with the true long side
    if not g.pixel_um:
        binning = max(1, int(hdr.get("XBINNING", 1) or 1))
        px = plausible(float(hdr.get("XPIXSZ", 0) or 0) * binning, PIXEL_RANGE)
        if px:
            g.pixel_um, g.pixel_source = px, "FITS"
    if not g.pixel_um and tags:
        px, src = pixel_from_tags(tags, model, max(width, height))
        if plausible(px, PIXEL_RANGE):
            g.pixel_um, g.pixel_source = float(px), src
    return g


def describe(g: ScaleGuess, pixel_unknown="Pixelgröße unbekannt"):
    """Short text for log and hint, e.g. '16 mm (EXIF) · 5,94 µm (Sensorbreite)'."""
    from aaaa_common.i18n import _
    f = f"{g.focal_mm:g} mm ({_(g.focal_source)})" if g.focal_mm else _("Brennweite unbekannt")
    p = f"{g.pixel_um:g} µm ({_(g.pixel_source)})" if g.pixel_um else _(pixel_unknown)
    return f"{f} · {p}"
