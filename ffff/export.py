"""
Export of facets (FFFF): one folder per facet, files named chronologically (usable as a Siril sequence), masks
once per facet, run config, lens model, manifest (JSONL) and log. Originals are never modified; every file is
written under a temporary name and renamed when complete. Resume skips outputs the manifest lists as complete
with the same layout hash.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime

import numpy as np

from ffff import layout as L
from ffff import mapping as MP
from ffff.geometry import Projector

IMAGE_EXT = (".fit", ".fits", ".fts", ".tif", ".tiff", ".png", ".jpg", ".jpeg")
MANIFEST = "ffff_manifest.jsonl"
RUN_FILE = "ffff_run.json"
LENS_FILE = "ffff_lens.json"
LOG_FILE = "ffff.log"


class Cancelled(Exception):
    pass


# ----------------------------------------------------------------------------- input

def read_image(path):
    """-> (data in FITS order ((C,) H, W), header dict with DATE-OBS if known)"""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".fit", ".fits", ".fts"):
        from astropy.io import fits
        with fits.open(path, memmap=False) as hdul:
            hdu = next(h for h in hdul if h.data is not None)
            return np.asarray(hdu.data), dict(hdu.header)
    if ext in (".tif", ".tiff"):
        import tifffile
        a = np.asarray(tifffile.imread(path))
    else:
        from PIL import Image
        with Image.open(path) as im:
            a = np.asarray(im.convert("RGB") if im.mode not in ("L", "I;16", "I") else im)
    a = np.flip(a, axis=0)                                  # top row first -> FITS order
    if a.ndim == 3:
        a = np.ascontiguousarray(a[:, :, :3].transpose(2, 0, 1))
    return a, {}


def image_time(path, hdr=None):
    """Recording time for the chronological order: DATE-OBS, else EXIF, else file time."""
    v = (hdr or {}).get("DATE-OBS")
    if v:
        try:
            return datetime.fromisoformat(str(v)[:19])
        except ValueError:
            pass
    try:
        from PIL import Image
        with Image.open(path) as im:
            ex = im.getexif()
            s = ex.get(36867) or ex.get(306)
            if s:
                return datetime.strptime(str(s), "%Y:%m:%d %H:%M:%S")
    except Exception:  # noqa: BLE001
        pass
    return datetime.fromtimestamp(os.path.getmtime(path))


def list_inputs(path):
    if os.path.isfile(path):
        return [path]
    return sorted(os.path.join(path, f) for f in os.listdir(path) if f.lower().endswith(IMAGE_EXT))


def _hdr_time(path):
    if path.lower().endswith((".fit", ".fits", ".fts")):
        try:
            from astropy.io import fits
            return dict(fits.getheader(path))
        except OSError:
            return {}
    return {}


def chronological(files):
    return sorted(files, key=lambda f: (image_time(f, _hdr_time(f)), os.path.basename(f)))


# ----------------------------------------------------------------------------- output

def write_facet(path, data, fmt="tif", header=None, alpha=None):
    """Write one facet (FITS order) under a temporary name and rename it. 16-bit TIFF (or float FITS)."""
    tmp = path + ".part"
    if fmt == "fits":
        from astropy.io import fits
        fits.PrimaryHDU(np.asarray(data), header).writeto(tmp, overwrite=True)
    else:
        from aaaa_common.imgops import write_tiff
        a = np.asarray(data)
        if np.issubdtype(a.dtype, np.integer) and a.dtype != np.uint16:
            a = a.astype(np.float32) * (65535.0 / np.iinfo(a.dtype).max)
        write_tiff(tmp, a.astype(np.float32), 16, alpha=alpha)
    os.replace(tmp, path)
    return path


def write_mask(path, mask):
    from PIL import Image
    tmp = path + ".part"
    Image.fromarray((np.flipud(np.asarray(mask, bool)) * 255).astype(np.uint8)).save(tmp, format="PNG")
    os.replace(tmp, path)
    return path


def read_manifest(out_dir):
    p = os.path.join(out_dir, MANIFEST)
    done = {}
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                done[(r.get("source"), r.get("facet"))] = r
    return done


def _append(out_dir, rec):
    with open(os.path.join(out_dir, MANIFEST), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _ext(fmt):
    return ".fit" if fmt == "fits" else ".tif"


def plan(files, layout, fmt="tif", src_shape=None):
    """Dry run: files, facets and estimated disk space (bytes)."""
    fl = L.facets_of(layout)
    per = sum(f.width * f.height for f in fl) * (3 * (4 if fmt == "fits" else 2))
    return dict(files=len(files), facets=len(fl), outputs=len(files) * len(fl), bytes=per * len(files))


def split(files, layout, proj: Projector, out_dir, fmt="tif", interp="bicubic", resume=False, log=print,
          progress=None, cancel=None, dry_run=False):
    """
    Split every file into the layout's facets. -> dict(ok, failed, skipped, cancelled, outputs)
    Exit code mapping (CLI): 0 complete, 1 partial failure, 130 cancelled.
    """
    L.check(layout)
    fl = L.facets_of(layout)
    files = chronological(list(files))
    if dry_run:
        p = plan(files, layout, fmt)
        log(f"Probelauf: {p['files']} Bilder × {p['facets']} Kacheln = {p['outputs']} Dateien, "
            f"etwa {p['bytes'] / 1e9:.1f} GB – nichts geschrieben")
        for f in files:
            log(f"  {os.path.basename(f)}")
        return dict(ok=0, failed=0, skipped=0, cancelled=False, outputs=[], plan=p)
    os.makedirs(out_dir, exist_ok=True)
    lh = L.layout_hash(layout, proj, interp)
    done = read_manifest(out_dir) if resume else {}
    if not resume and os.path.isfile(os.path.join(out_dir, MANIFEST)):
        os.replace(os.path.join(out_dir, MANIFEST), os.path.join(out_dir, MANIFEST + ".old"))
    run = dict(created=datetime.now().isoformat(timespec="seconds"), layout=layout, layout_hash=lh,
               interpolation=interp, resampler="cv2" if MP._cv2() else "scipy", format=fmt,
               approximate=proj.approximate, model=proj.kind)
    with open(os.path.join(out_dir, RUN_FILE), "w", encoding="utf-8") as fh:
        json.dump(run, fh, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, LENS_FILE), "w", encoding="utf-8") as fh:
        json.dump(proj.describe(), fh, indent=2, ensure_ascii=False, default=str)
    L.save(os.path.join(out_dir, L.LAYOUT_FILE), layout)
    logf = open(os.path.join(out_dir, LOG_FILE), "a", encoding="utf-8")

    def say(msg):
        log(msg)
        logf.write(time.strftime("%H:%M:%S ") + msg + "\n")
        logf.flush()
    if proj.approximate:
        say("Objektivmodell genähert (approximate) – Kachelränder nur ungefähr gerade")
    res = dict(ok=0, failed=0, skipped=0, cancelled=False, outputs=[])
    masks_written = set()
    try:
        for n, src in enumerate(files, start=1):
            stem = f"{n:05d}_{os.path.splitext(os.path.basename(src))[0]}"
            todo = []
            for fc in fl:
                outp = os.path.join(out_dir, fc.id, stem + _ext(fmt))
                r = done.get((os.path.abspath(src), fc.id))
                if resume and r and r.get("status") == "complete" and r.get("layout_hash") == lh \
                        and os.path.isfile(outp):
                    res["skipped"] += 1
                    continue
                todo.append((fc, outp))
            if not todo:
                continue
            if cancel is not None and cancel():
                raise Cancelled()
            (progress or (lambda m, f: None))(f"FFFF {n}/{len(files)}", (n - 1) / max(1, len(files)))
            try:
                data, hdr = read_image(src)
            except Exception as e:  # noqa: BLE001
                say(f"  {os.path.basename(src)}: nicht lesbar ({e})")
                for fc, outp in todo:
                    _append(out_dir, dict(source=os.path.abspath(src), facet=fc.id, output=outp, layout_hash=lh,
                                          status="failed", warnings=[str(e)]))
                    res["failed"] += 1
                continue
            shape = data.shape[-2:]
            if shape != (proj.height, proj.width):
                say(f"  {os.path.basename(src)}: {shape[1]}×{shape[0]} px passt nicht zum Objektivmodell "
                    f"({proj.width}×{proj.height}) – übersprungen")
                for fc, outp in todo:
                    _append(out_dir, dict(source=os.path.abspath(src), facet=fc.id, output=outp, layout_hash=lh,
                                          status="failed", warnings=["size"]))
                    res["failed"] += 1
                continue
            when = image_time(src, hdr).isoformat(timespec="seconds")
            for fc, outp in todo:
                if cancel is not None and cancel():
                    raise Cancelled()
                os.makedirs(os.path.dirname(outp), exist_ok=True)
                mx, my, valid = MP.facet_map(proj, fc, shape, interp, os.path.join(out_dir, ".maps"))
                if fc.id not in masks_written:
                    write_mask(os.path.join(out_dir, fc.id, "mask.png"), valid)
                    masks_written.add(fc.id)
                warn = []
                if not valid.any():
                    warn.append("Kachel außerhalb des Bildes")
                out = MP.resample(data, mx, my, valid, interp)
                write_facet(outp, out, fmt)
                _append(out_dir, dict(source=os.path.abspath(src), facet=fc.id, time=when, output=outp,
                                      layout_hash=lh, status="complete", warnings=warn))
                res["ok"] += 1
                res["outputs"].append(outp)
            say(f"  {os.path.basename(src)}: {len(todo)} Kachel(n)")
    except Cancelled:
        res["cancelled"] = True
        say("Abgebrochen – angefangene Dateien wurden nicht übernommen")
    finally:
        logf.close()
    return res
