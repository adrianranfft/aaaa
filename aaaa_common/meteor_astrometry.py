"""Refine a registered meteor master without changing its pixels or lens profile."""
from pathlib import Path

import numpy as np

from aaaa_common.lensmodel import LensModel, FrameMatches, fit_lens, kabsch, radec_to_vec, zpn_wcs
from aaaa_common.profiles import ProfileStore, default_store_root
from aaaa_common.stars import detect_stars, match_predicted


def refine_master(w, data, root=None):
    info = {"accepted": False}
    try:
        root = Path(root or default_store_root())
        catalog = root / "_katalog" / "hipparcos_i239_j2000_v1.npy"
        if not catalog.is_file():
            raise ValueError("No cached Hipparcos catalogue")
        profiles = [p for p in ProfileStore(str(root)).list_profiles()
                    if p.get("model", {}).get("projection") == "fisheye"
                    and (p["height"], p["width"]) == data.shape[-2:]]
        if len(profiles) != 1:
            raise ValueError("No unique matching fisheye profile")
        info["profile"] = profiles[0]["id"]
        model = LensModel.from_dict(profiles[0]["model"])
        ra, dec, mag = np.load(catalog)
        stars = detect_stars(data.mean(0) if data.ndim == 3 else data, max_stars=14000)
        candidate = _fit(w, model, ra[mag < 7], dec[mag < 7], stars["x"], stars["y"], info)
        if info["accepted"]:
            info["wcs"] = dict(candidate.to_header())
            return candidate, info
    except Exception as exc:  # Optional refinement must not block a previously usable master.
        info.update(accepted=False, reason=str(exc))
    return w, info


def _fit(w, a, ra, dec, x, y, info):
    v = radec_to_vec(ra, dec)
    # Grow outwards in units of focal length. Release higher orders only
    # once enough of the field constrains them on this registered image.
    train = np.arange(len(x)) % 5 != 0
    u, t = w.all_world2pix(ra, dec, 0)
    scale = a.f
    for step, reach in enumerate((.21, .35, .50, .65, .78, .90, 1., 1.1, 1.2, 1.3, 1.4, 1.5, 1.6)):
        j = np.flatnonzero(np.hypot(u-a.cx, t-a.cy) < scale*reach)
        i, k = match_predicted(u[j], t[j], x[train], y[train], 18 if step < 3 else 10)
        if len(i) < 20:
            raise ValueError("Insufficient reference stars")
        k = np.flatnonzero(train)[k]
        if not step:
            R = kabsch(v[j[i]], a.pix_to_vec(x[k], y[k]))
            a.k2 = a.k3 = 0.
        frame = FrameMatches('master', x[k], y[k], v[j[i]], R)
        result = fit_lens(a, [frame], terms='k1' if step < 3 else 'k1k2' if step < 6 else 'k1k2k3',
                          fit_center=step >= 2, clip_px=2., log=lambda _: None)
        a, R = result.model, result.rotations[0]
        u, t, ok = a.project(R, v)
        u[~ok | ((v @ R[2]) < np.cos(min(1.74, reach+.25)))] = np.nan

    candidate, err = zpn_wcs(a, R)
    gx, gy = np.meshgrid(np.linspace(0, a.width-1, 21), np.linspace(0, a.height-1, 15))
    px, py = candidate.all_world2pix(*candidate.all_pix2world(gx, gy, 0), 0)
    if not (err < .25 and np.max(np.hypot(px-gx, py-gy)) < .25):
        raise ValueError("Invalid ZPN mapping")
    u, t = candidate.all_world2pix(ra, dec, 0)
    j = np.flatnonzero(np.isfinite(u+t))
    i, k = match_predicted(u[j], t[j], x[~train], y[~train], 8)
    k = np.flatnonzero(~train)[k]
    cells = set(zip((4*x[k]/a.width).astype(int), (3*y[k]/a.height).astype(int)))
    if len(k) < 40 or len(cells) < 8:
        raise ValueError("Insufficient validation coverage")
    old_x, old_y = w.all_world2pix(ra[j[i]], dec[j[i]], 0)
    before = np.percentile(np.hypot(old_x-x[k], old_y-y[k]), [50, 95])
    after = np.percentile(np.hypot(u[j[i]]-x[k], t[j[i]]-y[k]), [50, 95])
    if not np.isfinite(before).all():
        raise ValueError("Invalid baseline")
    info.update(training=int(sum(result.used_mask[0])), validation=len(k), cells=len(cells),
                before_px=before.tolist(), after_px=after.tolist(), model=a.to_dict(),
                accepted=bool(np.all(after < before) and after[1] < 3 and after[0] < 1))
    return candidate
