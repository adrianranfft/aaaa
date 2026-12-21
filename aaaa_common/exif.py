"""Camera, lens and focal length from EXIF (NEF/TIFF). exifread is only loaded when needed."""

from __future__ import annotations

import os
import re
from collections import Counter

from aaaa_common.project import list_images


def read_exif(path):
    try:
        import exifread
    except ImportError:
        return {}
    try:
        with open(path, "rb") as fh:
            tags = exifread.process_file(fh, details=False)
    except Exception:
        return {}

    def g(*keys):
        for k in keys:
            if k in tags:
                return str(tags[k]).strip()
        return ""
    focal = g("EXIF FocalLength")
    try:
        if "/" in focal:
            a, b = focal.split("/")
            focal = float(a) / float(b)
        else:
            focal = float(focal) if focal else 0.0
    except (ValueError, ZeroDivisionError):
        focal = 0.0
    iso = g("EXIF ISOSpeedRatings", "EXIF PhotographicSensitivity", "MakerNote ISOSetting")
    try:
        iso = int(float(iso.split(",")[0].strip("[] "))) if iso else 0
    except ValueError:
        iso = 0
    return dict(model=g("Image Model"), make=g("Image Make"),
                lens=g("EXIF LensModel", "MakerNote LensModel", "EXIF LensSpecification"),
                focal_mm=focal, exposure=_ratio(g("EXIF ExposureTime")), iso=iso,
                date=g("EXIF DateTimeOriginal", "Image DateTime"))


def folder_exif(folder, sample=5):
    """
    EXIF of a sample from the folder.
    -> dict(model, lens, focal_mm, mixed: bool, n_files)
    """
    files = list_images(folder)
    if not files:
        return dict(model="", lens="", focal_mm=0.0, mixed=False, n_files=0)
    idx = sorted({0, len(files) // 2, len(files) - 1} | set(range(0, len(files), max(1, len(files) // sample))))
    rows = [read_exif(files[i]) for i in idx[:sample + 3]]
    rows = [r for r in rows if r]
    if not rows:
        return dict(model="", lens="", focal_mm=0.0, mixed=False, n_files=len(files))
    keys = Counter((r.get("model"), r.get("lens"), round(r.get("focal_mm", 0.0), 1)) for r in rows)
    (model, lens, focal), _n = keys.most_common(1)[0]
    dates = sorted(r["date"] for r in rows if r.get("date"))
    iso = Counter(r.get("iso") for r in rows if r.get("iso")).most_common(1)
    exp = Counter(round(r.get("exposure", 0), 4) for r in rows if r.get("exposure")).most_common(1)
    return dict(model=model or "", lens=lens or "", focal_mm=focal or 0.0,
                mixed=len(keys) > 1, n_files=len(files), folder=os.path.basename(folder),
                date=dates[0] if dates else "", iso=iso[0][0] if iso else 0, exposure=exp[0][0] if exp else 0.0)


def frames_info(path):
    """
    Like folder_exif, but also for a master file (FITS header: DATE-OBS, EXPTIME, ISO).
    """
    if os.path.isdir(path):
        return folder_exif(path)
    if os.path.isfile(path) and path.lower().endswith((".fit", ".fits", ".fts")):
        try:
            from astropy.io import fits
            h = fits.getheader(path)
        except Exception:
            return {}
        date = str(h.get("DATE-OBS", "")).replace("-", ":").replace("T", " ")[:19]
        iso = h.get("ISOSPEED") or h.get("GAIN") or 0
        return dict(model=str(h.get("INSTRUME", "")).strip(), lens="", focal_mm=float(h.get("FOCALLEN", 0) or 0),
                    date=date, iso=int(float(iso)) if iso else 0, exposure=float(h.get("EXPTIME", 0) or 0),
                    mixed=False, n_files=1)
    return {}


# sensor width in mm per camera model (for the pixel size if EXIF does not provide it)
SENSOR_WIDTH_MM = {
    "NIKON Z 5": 35.9, "NIKON Z5_2": 35.9, "NIKON Z 5_2": 35.9, "NIKON Z 6": 35.9, "NIKON Z 6_2": 35.9,
    "NIKON Z6_3": 35.9, "NIKON Z 6_3": 35.9, "NIKON Z 7": 35.9, "NIKON Z 7_2": 35.9, "NIKON Z 8": 35.9,
    "NIKON Z 9": 35.9, "NIKON Z F": 35.9, "NIKON Z50": 23.5, "NIKON Z 50": 23.5, "NIKON Z FC": 23.5,
    "NIKON Z30": 23.5, "NIKON Z 30": 23.5, "NIKON D850": 35.9, "NIKON D750": 35.9, "NIKON D810": 35.9,
}


def _exif_tags(path):
    try:
        import exifread
        with open(path, "rb") as fh:
            return exifread.process_file(fh, details=False)
    except Exception:
        return {}


def _ratio(v):
    try:
        t = str(v)
        if "/" in t:
            a, b = t.split("/")
            return float(a) / float(b)
        return float(t)
    except (ValueError, ZeroDivisionError):
        return 0.0


def camera_info(path):
    """
    Camera, image size (as Siril has it after converting) and pixel size from an image.
    -> dict(model, width, height, pixel_um, size_source, pixel_source)
    FITS: size exactly from the header. TIFF: from the file. RAW: via libraw (rawpy), otherwise EXIF.
    """
    ext = os.path.splitext(path)[1].lower()
    out = dict(model="", width=0, height=0, pixel_um=0.0, size_source="", pixel_source="")
    tags = _exif_tags(path) if ext not in (".fit", ".fits", ".fts") else {}
    out["model"] = str(tags.get("Image Model", "")).strip()
    if ext in (".fit", ".fits", ".fts"):
        from astropy.io import fits
        h = fits.getheader(path)
        out["width"], out["height"] = int(h.get("NAXIS1", 0)), int(h.get("NAXIS2", 0))
        out["model"] = str(h.get("INSTRUME", "")).strip()
        out["size_source"] = "FITS"
        if h.get("XPIXSZ"):
            out["pixel_um"], out["pixel_source"] = float(h["XPIXSZ"]), "FITS"
    elif ext in (".tif", ".tiff"):
        try:
            from PIL import Image
            with Image.open(path) as im:
                out["width"], out["height"] = im.size
                out["size_source"] = "TIFF"
        except Exception:
            pass
    else:
        try:
            import rawpy
            with rawpy.imread(path) as raw:
                out["width"], out["height"] = int(raw.sizes.width), int(raw.sizes.height)
                out["size_source"] = "RAW (libraw)"
        except Exception:
            # fallback: largest image size in the EXIF data (preview images are smaller)
            best = (0, 0)
            for k, v in tags.items():
                if k.endswith(("ImageWidth", "ExifImageWidth")):
                    kh = k.replace("ImageWidth", "ImageLength").replace("ExifImageWidth", "ExifImageLength")
                    w, hh = int(_ratio(v)), int(_ratio(tags.get(kh, 0)))
                    if w * hh > best[0] * best[1]:
                        best = (w, hh)
            if best[0]:
                out["width"], out["height"] = best
                out["size_source"] = "EXIF (ungefähr)"
    if not out["pixel_um"] and out["width"]:
        out["pixel_um"], out["pixel_source"] = pixel_from_tags(tags, out["model"], max(out["width"], out["height"]))
    return out


def pixel_from_tags(tags, model, long_side_px):
    """
    Pixel size (µm) from EXIF tags and the long image side: focal-plane resolution, else the known sensor width
    of the camera model, else the 35 mm equivalent focal length. -> (pixel_um, source) or (0.0, "")
    """
    res = _ratio(tags.get("EXIF FocalPlaneXResolution", 0))
    unit = str(tags.get("EXIF FocalPlaneResolutionUnit", "")).lower()
    if res > 0:
        mm = 25.4 if ("inch" in unit or unit in ("2", "")) else 10.0 if ("cm" in unit or unit == "3") else 1.0
        return round(mm / res * 1000.0, 2), "EXIF"
    if long_side_px <= 0:
        return 0.0, ""
    sw = SENSOR_WIDTH_MM.get(re.sub(r"\s+", " ", str(model or "").upper()))
    if sw:
        return round(sw * 1000.0 / long_side_px, 2), "Sensorbreite"
    px = pixel_from_35mm(_ratio(tags.get("EXIF FocalLength", 0)), _ratio(tags.get("EXIF FocalLengthIn35mmFilm", 0)),
                         long_side_px)
    return (px, "Kleinbild-Äquivalent") if px else (0.0, "")


def pixel_from_35mm(focal_mm, focal_35mm, long_side_px):
    """Pixel size (µm) from the 35 mm equivalent focal length: crop = f35 / f, sensor = 36 mm / crop."""
    if focal_mm <= 0 or focal_35mm <= 0 or long_side_px <= 0:
        return 0.0
    return round(36.0 / (focal_35mm / focal_mm) * 1000.0 / long_side_px, 2)
