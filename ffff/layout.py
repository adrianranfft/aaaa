"""
Facet layout: JSON, validation, grid layout with gap fill, coverage and preview (FFFF).

A layout holds the lens model reference, facet defaults and the list of facets. It is stored separately from
the lens profile (ffff_layout.json next to the output).
"""

from __future__ import annotations

import hashlib
import json
import math
import os

import numpy as np

from ffff.geometry import Facet, Projector, fov_from_focal

LAYOUT_FILE = "ffff_layout.json"


class LayoutError(ValueError):
    pass


def new_layout(facets, model=None, defaults=None):
    return dict(version=1, model=dict(model or {}), defaults=dict(defaults or {}),
                facets=[f.to_dict() if isinstance(f, Facet) else dict(f) for f in facets])


def facets_of(layout):
    return [Facet.from_dict(d) for d in layout.get("facets", [])]


def validate(layout):
    """German messages for every problem; empty list = valid."""
    msgs = []
    seen = set()
    fl = layout.get("facets")
    if not isinstance(fl, list) or not fl:
        return ["Das Layout enthält keine Kacheln."]
    for k, d in enumerate(fl, start=1):
        fid = str(d.get("id", "")).strip()
        if not fid:
            msgs.append(f"Kachel {k}: keine Kennung.")
        elif fid in seen:
            msgs.append(f"Kachel {k}: Kennung „{fid}“ kommt doppelt vor.")
        seen.add(fid)
        try:
            w, h, fov = int(d.get("width", 0)), int(d.get("height", 0)), float(d.get("hfov", 0))
        except (TypeError, ValueError):
            msgs.append(f"Kachel {fid or k}: Größe oder Bildwinkel ist keine Zahl.")
            continue
        if w <= 0 or h <= 0:
            msgs.append(f"Kachel {fid or k}: Breite und Höhe müssen größer als 0 sein.")
        if not 0 < fov < 180:
            msgs.append(f"Kachel {fid or k}: Bildwinkel muss zwischen 0° und 180° liegen (ist {fov:g}°).")
        for a in ("yaw", "pitch", "roll"):
            try:
                float(d.get(a, 0.0))
            except (TypeError, ValueError):
                msgs.append(f"Kachel {fid or k}: {a} ist keine Zahl.")
    return msgs


def check(layout):
    msgs = validate(layout)
    if msgs:
        raise LayoutError("Layout ungültig:\n" + "\n".join(msgs))
    return layout


def load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError) as e:
        raise LayoutError(f"Layout nicht lesbar: {e}") from e
    return check(d)


def save(path, layout):
    check(layout)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(layout, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
    return path


def layout_hash(layout, proj: Projector = None, interp="bicubic"):
    raw = json.dumps(dict(f=layout.get("facets"), p=proj.key() if proj is not None else None, i=interp),
                     sort_keys=True)
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


# ----------------------------------------------------------------------------- start and grid layouts

def facet_size(hfov, vfov, scale_deg):
    """Facet pixel size so that the facet centre keeps the source's central scale (D5b)."""
    s = math.radians(scale_deg)
    w = 2 * math.tan(math.radians(hfov) / 2) / math.tan(s)
    h = 2 * math.tan(math.radians(vfov) / 2) / math.tan(s)
    return int(round(w)), int(round(h))


def _valid_share(proj, facet, sky=None, n=(24, 16)):
    """Share of a facet (sampled) that maps onto valid source pixels (and onto sky when a mask is given)."""
    i, j = np.meshgrid(np.linspace(0, facet.width - 1, n[0]), np.linspace(0, facet.height - 1, n[1]))
    x, y, ok = proj.project(facet.rays(i, j))
    ok &= (x >= 0) & (y >= 0) & (x <= proj.width - 1) & (y <= proj.height - 1)
    if sky is not None and ok.any():
        ix = np.clip(np.rint(x[ok]).astype(int), 0, sky.shape[1] - 1)
        iy = np.clip(np.rint(y[ok]).astype(int), 0, sky.shape[0] - 1)
        ok2 = np.zeros_like(ok)
        ok2[np.nonzero(ok)[0]] = sky[iy, ix]
        ok = ok2
    return float(ok.mean())


def grid_layout(proj: Projector, focal_mm=24.0, overlap=0.25, min_share=0.15, sky=None, fill=True):
    """
    Grid of facets for a full-frame-equivalent focal length (D5b): 3:2, size from the source's central
    scale, about `overlap` overlap, covering the valid area (or the sky mask). Rows by pitch, columns by yaw
    with the yaw step widened by 1/cos(pitch); with `fill`, gaps are then filled (`fill_gaps`). -> layout
    """
    hfov, vfov = fov_from_focal(focal_mm)
    scale = proj.centre_scale()
    w, h = facet_size(hfov, vfov, scale)
    # half field of the source along its diagonal
    corners = proj.unproject(np.array([0, proj.width - 1, 0, proj.width - 1, 0, (proj.width - 1) / 2]),
                             np.array([0, 0, proj.height - 1, proj.height - 1, (proj.height - 1) / 2, 0]))[0]
    half = max(math.degrees(math.acos(float(np.clip(c[2], -1, 1)))) for c in corners)
    sp = vfov * (1 - overlap)
    n_p = int(math.ceil(half / sp))
    facets = []
    for r in range(-n_p, n_p + 1):
        pitch = r * sp
        if abs(pitch) > half + vfov / 2:
            continue
        sy = hfov * (1 - overlap) / max(0.2, math.cos(math.radians(min(abs(pitch), 80))))
        n_y = int(math.ceil(half / sy))
        for c in range(-n_y, n_y + 1):
            f = Facet(f"r{r + n_p:02d}c{c + n_y:02d}", w, h, hfov, c * sy, pitch)
            if _valid_share(proj, f, sky) >= min_share:
                facets.append(f)
    lay = new_layout(facets, defaults=dict(width=w, height=h, hfov=round(hfov, 3), focal_mm=focal_mm,
                                           overlap=overlap))
    return fill_gaps(proj, lay, sky)[0] if fill else lay


def _inside(facet, rays):
    i, j, front = facet.to_facet(rays)
    return front & (i >= -0.5) & (j >= -0.5) & (i <= facet.width - 0.5) & (j <= facet.height - 0.5)


def fill_gaps(proj: Projector, layout, sky=None, step=32, stop_open=0.01, min_gain=0.005, max_extra=12):
    """
    Fill what a layout leaves open (D5b, gap fill): extra facets of the layout's facet size, each aimed at the
    mean ray of the largest open region of the valid area (or sky mask), kept when they cover at least
    `min_gain` of it. Stops below `stop_open` open, when nothing useful fits, or after `max_extra`.
    -> (layout, number of extra facets)
    """
    from scipy import ndimage
    facets = facets_of(layout)
    dfl = layout.get("defaults") or {}
    if all(k in dfl for k in ("width", "height", "hfov")):
        w, h, hfov = int(dfl["width"]), int(dfl["height"]), float(dfl["hfov"])
    elif facets:
        w, h, hfov = facets[0].width, facets[0].height, facets[0].hfov
    else:
        return layout, 0
    xs, ys = np.arange(0, proj.width, step, dtype=float), np.arange(0, proj.height, step, dtype=float)
    X, Y = np.meshgrid(xs, ys)
    rays, ok = proj.unproject(X.ravel(), Y.ravel())
    if sky is not None:
        ok &= sky[Y.ravel().astype(int), X.ravel().astype(int)]
    n = int(ok.sum())
    if n == 0:
        return layout, 0
    cov = np.zeros(X.size, bool)
    for f in facets:
        cov |= _inside(f, rays)
    ids = {f.id for f in facets}
    extra = []
    while len(extra) < max_extra:
        open_ = ok & ~cov
        if open_.sum() < stop_open * n:
            break
        lab, nl = ndimage.label(open_.reshape(X.shape), structure=np.ones((3, 3)))
        sizes = np.bincount(lab.ravel())[1:]
        placed = False
        for r in np.argsort(-sizes):
            m = rays[(lab.ravel() == r + 1)].sum(axis=0)
            m /= max(np.linalg.norm(m), 1e-12)
            k = len(extra) + 1
            while f"g{k:02d}" in ids:
                k += 1
            f = Facet(f"g{k:02d}", w, h, hfov, math.degrees(math.atan2(m[0], m[2])),
                      math.degrees(math.asin(float(np.clip(m[1], -1, 1)))))
            new = _inside(f, rays) & open_
            if new.sum() >= min_gain * n:
                cov |= new
                extra.append(f)
                ids.add(f.id)
                placed = True
                break
        if not placed:
            break
    if not extra:
        return layout, 0
    return new_layout(facets + extra, layout.get("model"), dfl), len(extra)


# ----------------------------------------------------------------------------- coverage and preview

def coverage(proj: Projector, layout, step=16, sky=None):
    """
    Count of facets per source pixel on a grid with `step` px. -> (counts (h, w) int, valid (h, w) bool,
    shares dict(zero, one, more) of the valid area)
    """
    xs, ys = np.arange(0, proj.width, step, dtype=float), np.arange(0, proj.height, step, dtype=float)
    X, Y = np.meshgrid(xs, ys)
    rays, ok = proj.unproject(X.ravel(), Y.ravel())
    if sky is not None:
        ok &= sky[Y.ravel().astype(int), X.ravel().astype(int)]
    cnt = np.zeros(X.size, int)
    for f in facets_of(layout):
        i, j, front = f.to_facet(rays)
        cnt += front & (i >= -0.5) & (j >= -0.5) & (i <= f.width - 0.5) & (j <= f.height - 0.5)
    cnt[~ok] = 0
    n = max(1, int(ok.sum()))
    shares = dict(zero=float(((cnt == 0) & ok).sum() / n), one=float(((cnt == 1) & ok).sum() / n),
                  more=float(((cnt >= 2) & ok).sum() / n))
    return cnt.reshape(X.shape), ok.reshape(X.shape), shares


def border(proj: Projector, facet: Facet, n=64):
    """Facet border mapped into the source (polyline of source pixels, NaN where invalid)."""
    W, H = facet.width - 1, facet.height - 1
    t = np.linspace(0, 1, n)
    i = np.concatenate([t * W, np.full(n, W), (1 - t) * W, np.zeros(n)])
    j = np.concatenate([np.zeros(n), t * H, np.full(n, H), (1 - t) * H])
    x, y, ok = proj.project(facet.rays(i, j))
    x, y = x.astype(float), y.astype(float)
    x[~ok], y[~ok] = np.nan, np.nan
    return x, y


def preview(image, proj: Projector, layout, out_png, max_width=1600, step=16, sky=None):
    """
    Preview PNG: the source image (stretched, top row first) with every facet's real border, its id at the
    centre and the coverage (red = 0, none = 1, blue = 2+ facets). -> (path, shares)
    """
    from PIL import Image, ImageDraw
    a = np.asarray(image, np.float32)
    lum = a.mean(axis=0) if a.ndim == 3 else a
    H, W = lum.shape
    f = min(1.0, max_width / W)
    k = max(1, int(1 / f))
    small = lum[::k, ::k]
    lo, hi = np.percentile(small, [1, 99.7])
    v = np.clip((small - lo) / max(hi - lo, 1e-9), 0, 1) ** 0.6
    rgb = np.stack([v, v, v], axis=-1)
    cnt, ok, shares = coverage(proj, layout, step, sky)
    cy = np.clip((np.arange(small.shape[0]) * k / step).astype(int), 0, cnt.shape[0] - 1)
    cx = np.clip((np.arange(small.shape[1]) * k / step).astype(int), 0, cnt.shape[1] - 1)
    c, o = cnt[np.ix_(cy, cx)], ok[np.ix_(cy, cx)]
    rgb[(c == 0) & o] = rgb[(c == 0) & o] * 0.6 + np.array([0.4, 0, 0])
    rgb[(c >= 2) & o] = rgb[(c >= 2) & o] * 0.75 + np.array([0, 0.05, 0.25])
    img = Image.fromarray((np.flipud(rgb) * 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    hs = small.shape[0]
    for fc in facets_of(layout):
        x, y = border(proj, fc)
        pts = [(xx / k, hs - 1 - yy / k) for xx, yy in zip(x, y) if np.isfinite(xx)]
        if len(pts) > 1:
            d.line(pts + [pts[0]], fill=(255, 210, 0), width=2)
        mx, my, okc = proj.project(fc.rays(np.array([fc.cx]), np.array([fc.cy])))
        if okc[0]:
            d.text((mx[0] / k + 3, hs - 1 - my[0] / k + 3), fc.id, fill=(255, 255, 0))
    img.save(out_png)
    return out_png, shares
