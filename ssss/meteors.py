"""
Meteor detection and meteor master (core without GUI, testable without Siril).

Procedure per panel or image series:
  1. Reference image: stack of the panel (or median of the registered images)
  2. per image: difference image − reference (luminance), stars and foreground masked out
  3. Trails: connected, elongated areas above the threshold (principal axis analysis)
  4. Classes: meteor · satellite · aircraft · uncertain; with WCS assignment to the radiant
  5. Meteor master: trails of the selected hits from the difference image (background already
     subtracted) combined by maximum into one image – in registered form, with the panel's WCS
"""

from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass, asdict, field

import numpy as np

from aaaa_common.imgops import read_fits, write_fits, as_cube, luminance, mad

# radiants of the major showers (RA, Dec in degrees)
SHOWERS = {
    "Geminiden": (112.0, 33.0), "Perseiden": (48.0, 58.0), "Quadrantiden": (230.0, 49.0),
    "Leoniden": (152.0, 22.0), "Orioniden": (95.0, 16.0), "Lyriden": (272.0, 33.0),
    "Eta-Aquariiden": (338.0, -1.0), "Ursiden": (217.0, 76.0), "Tauriden (Süd)": (52.0, 15.0),
}
CLASSES = ("meteor", "satellit", "flugzeug", "unsicher")


@dataclass
class Params:
    sigma: float = 5.0          # threshold in multiples of the noise in the difference image
    min_length: float = 25.0    # minimum length (px)
    min_elong: float = 6.0      # length / width
    star_level: float = 8.0     # mask bright stars in the reference image (σ) – registration residues
    edge_margin: float = 0.02   # share of the image size that counts as border
    radiant_tol: float = 8.0    # max. distance great circle–radiant (degrees)
    shower: str = "Geminiden"
    strip_rows: int = 256       # rows per strip for the median (memory)


@dataclass
class Trail:
    frame: int
    file: str
    time: str
    x0: float
    y0: float
    x1: float
    y1: float
    length: float
    width: float
    flux: float
    peak: float
    cls: str = "unsicher"
    shower: str = ""
    radiant_dist: float = -1.0
    selected: bool = True
    note: str = ""
    segments: int = 1
    id: int = 0
    extra: dict = field(default_factory=dict)


# =============================================================================
# reference image
# =============================================================================

def median_reference(files, strip_rows=256, log=print):
    """Median per channel over all images, strip by strip (memory). -> (C, H, W)"""
    from astropy.io import fits
    with fits.open(files[0], memmap=True) as h0:
        shape = next(h for h in h0 if h.data is not None).data.shape
    cube_shape = shape if len(shape) == 3 else (1,) + tuple(shape)
    C, H, W = cube_shape
    ref = np.zeros(cube_shape, np.float32)
    hdus = [fits.open(f, memmap=True) for f in files]
    try:
        datas = [next(h for h in hd if h.data is not None).data for hd in hdus]
        for y in range(0, H, strip_rows):
            y1 = min(H, y + strip_rows)
            for c in range(C):
                stack = np.stack([np.asarray(d[c, y:y1] if d.ndim == 3 else d[y:y1], np.float32) for d in datas])
                ref[c, y:y1] = np.median(stack, axis=0)
            log(f"  Median: Zeile {y1}/{H}") if (y // strip_rows) % 8 == 7 else None
    finally:
        for hd in hdus:
            hd.close()
    return ref


# =============================================================================
# detection
# =============================================================================

def _components(mask, weight, p: Params):
    from scipy import ndimage
    lab, n = ndimage.label(ndimage.binary_dilation(mask, iterations=1))
    out = []
    if n == 0:
        return out
    objs = ndimage.find_objects(lab)
    for k, sl in enumerate(objs, start=1):
        sub = lab[sl] == k
        if sub.sum() < 6:
            continue
        ys, xs = np.nonzero(sub)
        w = np.clip(weight[sl][sub], 0, None) + 1e-6
        ys = ys + sl[0].start
        xs = xs + sl[1].start
        mx, my = np.average(xs, weights=w), np.average(ys, weights=w)
        cov = np.cov(np.vstack([xs - mx, ys - my]), aweights=w)
        evals, evecs = np.linalg.eigh(cov)
        l2, l1 = max(evals[0], 1e-6), max(evals[1], 1e-6)
        v = evecs[:, 1]
        proj = (xs - mx) * v[0] + (ys - my) * v[1]
        length = float(proj.max() - proj.min()) + 1.0
        width = float(2.0 * math.sqrt(l2)) + 1.0
        if length < p.min_length or length / width < p.min_elong:
            continue
        a, b = proj.min(), proj.max()
        out.append(dict(x0=mx + a * v[0], y0=my + a * v[1], x1=mx + b * v[0], y1=my + b * v[1],
                        length=length, width=width, flux=float(w.sum()), peak=float(w.max()),
                        angle=math.degrees(math.atan2(v[1], v[0])) % 180.0, cx=mx, cy=my))
    return out


def _collinear(a, b, ang_tol=3.0, dist_tol=8.0):
    da = abs(a["angle"] - b["angle"])
    da = min(da, 180 - da)
    if da > ang_tol:
        return False
    t = math.radians(a["angle"])
    nx, ny = -math.sin(t), math.cos(t)
    return abs((b["cx"] - a["cx"]) * nx + (b["cy"] - a["cy"]) * ny) < dist_tol


def detect_frame(frame_lum, ref_lum, p: Params, sky=None, star_mask=None, noise=None):
    from scipy import ndimage
    diff = frame_lum - ref_lum
    s = noise or mad(diff[::4, ::4]) or 1e-6
    sm = ndimage.gaussian_filter(diff, 1.2)
    s_sm = mad(sm[::4, ::4]) or s
    m = sm > p.sigma * s_sm
    if star_mask is not None:
        m &= ~star_mask
    if sky is not None:
        m &= sky
    comps = _components(m, sm / s_sm, p)
    # merge dashed trails (aircraft flashing lights)
    used = [False] * len(comps)
    merged = []
    for i, c in enumerate(comps):
        if used[i]:
            continue
        group = [c]
        used[i] = True
        for j in range(i + 1, len(comps)):
            if not used[j] and _collinear(c, comps[j]):
                group.append(comps[j])
                used[j] = True
        merged.append(group)
    return merged, diff


def star_mask_from(ref_lum, level):
    from scipy import ndimage
    bg = np.median(ref_lum[::4, ::4])
    s = mad(ref_lum[::4, ::4]) or 1e-6
    m = ref_lum > bg + level * s
    return ndimage.binary_dilation(m, iterations=3)


def classify(trails, shape, p: Params, wcs=None):
    """Assign classes. trails: list of Trail (all images)."""
    H, W = shape
    mx, my = p.edge_margin * W, p.edge_margin * H

    def at_edge(x, y):
        return x < mx or y < my or x > W - 1 - mx or y > H - 1 - my
    by_frame = {}
    for t in trails:
        by_frame.setdefault(t.frame, []).append(t)
    for t in trails:
        e0, e1 = at_edge(t.x0, t.y0), at_edge(t.x1, t.y1)
        neighbours = [o for f in (t.frame - 1, t.frame + 1) for o in by_frame.get(f, [])
                      if _collinear(_as_comp(t), _as_comp(o), 4.0, 25.0)]
        if t.segments >= 3:
            t.cls, t.note = "flugzeug", "gestrichelt (Blinklicht)"
        elif neighbours or (e0 and e1 and t.length > 0.3 * math.hypot(W, H)):
            t.cls, t.note = "satellit", "quer durchs Bild" if not neighbours else "auch im Nachbarbild"
        elif not (e0 and e1):
            t.cls = "meteor"
        else:
            t.cls = "unsicher"
    if wcs is not None and p.shower in SHOWERS:
        rra, rdec = SHOWERS[p.shower]
        rv = _unit(rra, rdec)
        for t in trails:
            if t.cls not in ("meteor", "unsicher"):
                continue
            try:
                ra, dec = wcs.all_pix2world([t.x0, t.x1], [t.y0, t.y1], 0)
            except Exception:  # noqa: BLE001
                continue
            a, b = _unit(ra[0], dec[0]), _unit(ra[1], dec[1])
            n = np.cross(a, b)
            nn = np.linalg.norm(n)
            if nn < 1e-12:
                continue
            dist = abs(math.degrees(math.asin(np.clip((n / nn) @ rv, -1, 1))))
            t.radiant_dist = dist
            # trail must point away from the radiant (both ends on the same side, not 'through' the radiant)
            da, db = (math.degrees(math.acos(np.clip(x @ rv, -1, 1))) for x in (a, b))
            if dist <= p.radiant_tol and abs(da - db) > 0.5 * math.degrees(math.acos(np.clip(a @ b, -1, 1))):
                t.shower = p.shower
                t.cls = "meteor"
            elif t.cls == "meteor":
                t.shower = "sporadisch"
    return trails


def _as_comp(t):
    return dict(angle=math.degrees(math.atan2(t.y1 - t.y0, t.x1 - t.x0)) % 180.0,
                cx=(t.x0 + t.x1) / 2, cy=(t.y0 + t.y1) / 2)


def _unit(ra, dec):
    ra, dec = math.radians(ra), math.radians(dec)
    return np.array([math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)])


def frame_time(path):
    try:
        from astropy.io import fits
        h = fits.getheader(path)
        return str(h.get("DATE-OBS", "") or h.get("DATE", ""))
    except Exception:  # noqa: BLE001
        return ""


def detect(files, ref=None, p: Params | None = None, sky=None, wcs=None, log=print, progress=None):
    """
    files: registered images (FITS) · ref: reference image (C,H,W) or None (median)
    sky: bool mask (H, W) sky or None · wcs: astropy WCS in the same geometry
    -> (list of Trail, ref)
    """
    p = p or Params()
    if ref is None:
        log("Vergleichsbild: Median der Bilder …")
        ref = median_reference(files, p.strip_rows, log)
    ref_lum = luminance(ref)
    stars = star_mask_from(ref_lum, p.star_level)
    trails = []
    for k, f in enumerate(files):
        if progress:
            progress(f"Bild {k + 1}/{len(files)}", k / max(1, len(files)))
        data, _h = read_fits(f)
        groups, _diff = detect_frame(luminance(data), ref_lum, p, sky, stars)
        for g in groups:
            pts = np.array([[c["x0"], c["y0"]] for c in g] + [[c["x1"], c["y1"]] for c in g])
            # end points of the merged trail along the main direction
            t0 = math.radians(g[0]["angle"])
            v = np.array([math.cos(t0), math.sin(t0)])
            pr = pts @ v
            a, b = pts[np.argmin(pr)], pts[np.argmax(pr)]
            trails.append(Trail(k, os.path.basename(f), frame_time(f), float(a[0]), float(a[1]), float(b[0]),
                                float(b[1]), float(np.hypot(*(b - a))) + 1, max(c["width"] for c in g),
                                sum(c["flux"] for c in g), max(c["peak"] for c in g), segments=len(g)))
        if groups:
            log(f"  {os.path.basename(f)}: {len(groups)} Spur(en)")
    classify(trails, ref_lum.shape, p, wcs)
    for i, t in enumerate(trails, start=1):
        t.id = i
        t.selected = t.cls == "meteor"
    return trails, ref


# =============================================================================
# meteor master
# =============================================================================

def trail_mask(t: Trail, shape, pad=None):
    from scipy import ndimage
    H, W = shape
    m = np.zeros((H, W), bool)
    n = int(max(2, t.length * 2))
    xs = np.clip(np.round(np.linspace(t.x0, t.x1, n)).astype(int), 0, W - 1)
    ys = np.clip(np.round(np.linspace(t.y0, t.y1, n)).astype(int), 0, H - 1)
    m[ys, xs] = True
    r = int(math.ceil(pad if pad is not None else max(3.0, 1.5 * t.width)))
    return ndimage.binary_dilation(m, iterations=r)


def build_master(files, trails, ref, out_path, header=None, log=print):
    """Combine selected trails from the difference images by maximum (registered form)."""
    sel = [t for t in trails if t.selected]
    ref3 = as_cube(ref)
    master = np.zeros_like(ref3)
    by_frame = {}
    for t in sel:
        by_frame.setdefault(t.frame, []).append(t)
    for k, ts in sorted(by_frame.items()):
        data, _h = read_fits(files[k])
        resid = as_cube(data) - ref3
        m = np.zeros(ref3.shape[1:], bool)
        for t in ts:
            m |= trail_mask(t, ref3.shape[1:])
        resid = np.where(m[None], np.clip(resid, 0, None), 0)
        np.maximum(master, resid, out=master)
    write_fits(out_path, master if ref.ndim == 3 else master[0], header)
    log(f"Meteor-Master: {len(sel)} Spuren aus {len(by_frame)} Bildern -> {out_path}")
    return out_path


def save_csv(path, trails):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        keys = ["id", "frame", "file", "time", "cls", "shower", "selected", "x0", "y0", "x1", "y1", "length",
                "width", "flux", "peak", "radiant_dist", "segments", "note"]
        w.writerow(keys)
        for t in trails:
            d = asdict(t)
            w.writerow([f"{d[k]:.2f}" if isinstance(d[k], float) else d[k] for k in keys])


def cutout(files, ref, t: Trail, size=160):
    """Cutout around the trail (difference image, stretched) as uint8 (h, w)."""
    data, _h = read_fits(files[t.frame])
    diff = luminance(data) - luminance(ref)
    H, W = diff.shape
    cx, cy = (t.x0 + t.x1) / 2, (t.y0 + t.y1) / 2
    half = int(max(size, t.length * 0.6 + 20)) // 1
    x0, x1 = int(max(0, cx - half)), int(min(W, cx + half))
    y0, y1 = int(max(0, cy - half)), int(min(H, cy + half))
    sub = diff[y0:y1, x0:x1]
    s = mad(sub) or 1e-6
    img = np.clip(sub / (8 * s), 0, 1) ** 0.6
    return (np.flipud(img) * 255).astype(np.uint8)
