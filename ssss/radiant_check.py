"""
Radiant check view of the registered meteor master (change ssss-workflow-steps).

Every trail that went into the master is drawn at its sky position in master geometry: green when it belongs to
the shower, red otherwise. Its backward extension is sampled along the great circle on the sphere and projected
into the master, so the curvature of a fisheye projection shows correctly. The summary compares the radiant
distance of frames with an own plate solve and of frames whose WCS was derived over time: if both agree, trails
off the radiant are not explained by the registration.

geometry() needs no Siril and no Tk; render() draws the picture with PIL.
"""

from __future__ import annotations

import json
import math
import os

import numpy as np

from ssss import meteors as M

EXT_DEG = 70.0          # length of the backward extension
EXT_STEP = 0.5          # sampling of the extension (degrees)
MAX_WIDTH = 2000        # width of the check image
SUFFIX = "_radiantkontrolle"


def _unit(ra, dec):
    ra, dec = np.radians(ra), np.radians(dec)
    return np.array([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)])


def _radec(v):
    v = np.atleast_2d(v)
    ra = np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360.0
    dec = np.degrees(np.arcsin(np.clip(v[:, 2], -1, 1)))
    return ra, dec


def _to_ref(ref_wcs, ra, dec, scale):
    x, y = ref_wcs.all_world2pix(np.atleast_1d(ra), np.atleast_1d(dec), 0, quiet=True)
    return np.asarray(x, float) / scale, np.asarray(y, float) / scale


def extension(a, b, radiant_v, deg=EXT_DEG, step=EXT_STEP):
    """Points (unit vectors) on the great circle through a and b, from the end nearer the radiant backwards
    (away from the other end) over `deg` degrees."""
    s, e = (a, b) if a @ radiant_v >= b @ radiant_v else (b, a)
    n = np.cross(e, s)
    n /= np.linalg.norm(n)
    t = np.radians(np.arange(0.0, deg + step / 2, step))
    m = np.cross(n, s)
    return np.cos(t)[:, None] * s[None] + np.sin(t)[:, None] * m[None]


def geometry(trails, wcs_of, ref_wcs, shower, tol, shape, scale=1.0, kinds=None):
    """
    trails: trails in the master; wcs_of: frame -> WCS or None; ref_wcs: WCS of the master; shower: name in
    meteors.SHOWERS; tol: radiant tolerance (°); shape: (H, W) of the master; scale: master px per check px;
    kinds: {frame: 'gelöst' | 'abgeleitet'}.
    -> dict(items=[...], radiant=(x, y) or None, size=(w, h), summary=dict)
    All pixel values are in check-image pixels with y counted from the FITS bottom row (as the WCS).
    """
    radec = M.SHOWERS[shower]
    rv = _unit(*radec)
    H, W = shape
    w_out, h_out = W / scale, H / scale
    items = []
    for t in trails:
        w = wcs_of(t.frame)
        if w is None:
            continue
        g = M.radiant_geometry(t, w, radec)
        if g is None:
            continue
        dist, away = g
        ra, dec = w.all_pix2world([t.x0, t.x1], [t.y0, t.y1], 0)
        a, b = _unit(ra[0], dec[0]), _unit(ra[1], dec[1])
        sx, sy = _to_ref(ref_wcs, ra, dec, scale)
        er, ed = _radec(extension(a, b, rv))
        ex, ey = _to_ref(ref_wcs, er, ed, scale)
        ok = np.isfinite(ex) & np.isfinite(ey) & (ex > -0.05 * w_out) & (ex < 1.05 * w_out) & \
            (ey > -0.05 * h_out) & (ey < 1.05 * h_out)
        items.append(dict(id=t.id, frame=t.frame, file=t.file, time=t.time, dist=float(dist),
                          member=bool(dist <= tol and away), kind=(kinds or {}).get(t.frame, ""),
                          seg=[(float(sx[0]), float(sy[0])), (float(sx[1]), float(sy[1]))],
                          ext=[(float(x), float(y)) for x, y in zip(ex[ok], ey[ok])]))
    rx, ry = _to_ref(ref_wcs, [radec[0]], [radec[1]], scale)
    radiant = (float(rx[0]), float(ry[0])) if (np.isfinite(rx[0]) and np.isfinite(ry[0])
                                                 and 0 <= rx[0] < w_out and 0 <= ry[0] < h_out) else None
    return dict(items=items, radiant=radiant, size=(int(round(w_out)), int(round(h_out))),
                summary=summary(items, radiant is not None), shower=shower, tol=tol)


def summary(items, radiant_inside=True):
    """Counts and median distance of the shower trails, per WCS kind."""
    mem = [i for i in items if i["member"]]

    def med(kind):
        d = [i["dist"] for i in mem if i["kind"] == kind]
        return (float(np.median(d)) if d else None), len(d)
    ms, ns = med("gelöst")
    md, nd = med("abgeleitet")
    return dict(n=len(items), members=len(mem), off=len(items) - len(mem),
                median=float(np.median([i["dist"] for i in mem])) if mem else None,
                median_solved=ms, n_solved=ns, median_derived=md, n_derived=nd, radiant_inside=radiant_inside)


def wcs_kinds(out_dir, frames, source_of=None):
    """{frame: 'gelöst' | 'abgeleitet'} from the solve plan (sky/frames.json) or the solve cache (sky/wcs.json)."""
    out = {}
    pj = os.path.join(out_dir, "sky", "frames.json")
    if os.path.isfile(pj):
        try:
            with open(pj, encoding="utf-8") as fh:
                plan = json.load(fh)
            for f in frames:
                d = plan.get(str(f))
                if d and d.get("wcs"):
                    out[f] = "gelöst" if d.get("solved") else "abgeleitet"
            return out
        except (OSError, ValueError):
            pass
    cj = os.path.join(out_dir, "sky", "wcs.json")
    try:
        with open(cj, encoding="utf-8") as fh:
            cache = json.load(fh)
    except (OSError, ValueError):
        return out
    for f in frames:
        src = source_of(f) if source_of else None
        d = cache.get(os.path.abspath(src)) if src else None
        out[f] = "gelöst" if d and d.get("solved") else "abgeleitet"
    return out


# ----------------------------------------------------------------------------- picture

def _preview(master_path, max_width=MAX_WIDTH):
    """Strided read of the master FITS -> (RGB uint8 array top-down, scale master px per preview px, (H, W))."""
    from astropy.io import fits
    with fits.open(master_path, memmap=True) as hd:
        data = hd[0].data
        H, W = data.shape[-2:]
        k = max(1, int(math.ceil(W / float(max_width))))
        sub = np.asarray(data[..., ::k, ::k], np.float32)
    if sub.ndim == 3:
        sub = np.moveaxis(sub[:3], 0, -1)
        if sub.shape[-1] == 1:
            sub = np.repeat(sub, 3, axis=-1)
    else:
        sub = np.stack([sub] * 3, axis=-1)
    finite = sub[np.isfinite(sub)]
    lo, hi = (np.percentile(finite, [1.0, 99.7]) if finite.size else (0.0, 1.0))
    img = np.clip((np.nan_to_num(sub) - lo) / max(hi - lo, 1e-9), 0, 1) ** 0.6
    return (np.flipud(img) * 255).astype(np.uint8), float(k), (H, W)


def render(master_path, geo_fn, out_jpg, max_width=MAX_WIDTH):
    """
    Draw the check image. geo_fn: callable (scale, (H, W)) -> geometry dict (computed at the preview scale).
    -> geometry dict (also written as JSON beside the image by the caller).
    """
    from PIL import Image, ImageDraw, ImageFont
    img, scale, shape = _preview(master_path, max_width)
    geo = geo_fn(scale, shape)
    hh = img.shape[0]
    im = Image.fromarray(img)
    dr = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", max(12, img.shape[1] // 110))
    except OSError:
        font = ImageFont.load_default()

    def flip(pts):
        return [(x, hh - 1 - y) for x, y in pts]
    for it in sorted(geo["items"], key=lambda i: i["member"], reverse=True):   # red on top
        ext = flip(it["ext"])
        if len(ext) > 1:
            dr.line(ext, fill=(0, 140, 0) if it["member"] else (220, 40, 40), width=1)
    for it in sorted(geo["items"], key=lambda i: i["member"], reverse=True):
        seg = flip(it["seg"])
        col = (60, 255, 60) if it["member"] else (255, 50, 50)
        dr.line(seg, fill=col, width=3)
        if not it["member"]:
            x = (seg[0][0] + seg[1][0]) / 2 + 8
            y = (seg[0][1] + seg[1][1]) / 2
            name = os.path.splitext(it["file"] or "")[0]
            dr.text((x, y), f"{name[-4:] if name else it['frame'] + 1} {it['dist']:.0f}°", fill=col, font=font)
    if geo["radiant"] is not None:
        rx, ry = flip([geo["radiant"]])[0]
        r = max(8, img.shape[1] // 90)
        dr.ellipse([rx - r, ry - r, rx + r, ry + r], outline=(255, 230, 0), width=3)
        dr.text((rx + r + 4, ry - r), f"Radiant {geo['shower']}", fill=(255, 230, 0), font=font)
    im.save(out_jpg, quality=90)
    return geo


def paths(master_path):
    """-> (check image, meta JSON) beside the master."""
    stem = os.path.splitext(master_path)[0]
    return stem + SUFFIX + ".jpg", stem + SUFFIX + ".json"


def save_meta(master_path, geo, used_ids):
    _jpg, meta = paths(master_path)
    d = dict(master=os.path.basename(master_path), shower=geo["shower"], tol=geo["tol"], used=sorted(used_ids),
             summary=geo["summary"],
             items=[{k: i[k] for k in ("id", "frame", "file", "time", "dist", "member", "kind")} for i in geo["items"]])
    tmp = meta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, meta)
    return meta


def load_meta(master_path):
    _jpg, meta = paths(master_path)
    try:
        with open(meta, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None
