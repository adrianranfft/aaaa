# ffff_facet_probe.py
# Siril >= 1.4 (sirilpy). Measurement for change ffff-fisheye-facets, task 6.1 (use B, facet solve).
#
# Question: do rectilinear 30° facets solve frames whose centre-crop solve failed (2026-12-14 Z7II,
# DSC_4816–DSC_4898)? Only if they do, the facet solve gets built.
#
# For each frame: convert the RAW through Siril, reproject 9 facets (30° wide, 3:2, at the frame's central
# scale, centre and ±35° / ±25° around it) with the lens shape SSSS measured (ZPN from sky/wcs.json), and
# plate-solve a square crop of each facet with local Astrometry.net. Nothing in the project is changed; the
# result goes to meteors/sky/facet_probe.json and the Siril log.
#
# Call in Siril (script editor or console):
#   pyscript ffff_facet_probe.py [<meteors folder>] [DSC_4816 DSC_4859 ...]
# Default folder: F:/Fotos/AstroProjects/2026-12 Geminids/skyframes/2026-12-14/Z7II/130NZ7_2/meteors
# Default frames: DSC_4816 DSC_4838 DSC_4860 DSC_4880 DSC_4898 and DSC_4174 as control (solves by centre crop).

import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DEFAULT_DIR = r"F:/Fotos/AstroProjects/2026-12 Geminids/skyframes/2026-12-14/Z7II/130NZ7_2/meteors"
DEFAULT_FRAMES = ["DSC_4816", "DSC_4838", "DSC_4860", "DSC_4880", "DSC_4898", "DSC_4174"]
FACET_FOV = 30.0
POSITIONS = [(0, 0), (-35, 0), (35, 0), (0, 25), (0, -25), (-35, 25), (35, 25), (-35, -25), (35, -25)]


def main():
    import numpy as np
    import sirilpy as s
    siril = s.SirilInterface()
    siril.connect()

    def log(msg):
        try:
            siril.log(msg)
        except Exception:  # noqa: BLE001
            print(msg)

    from aaaa_common.siril_adapter import SirilRunner
    from aaaa_common.crop_solve import BIN, solve_crop, wcs_from_header_text
    from ffff.geometry import Facet, ZPNProjector
    from ffff import layout as L
    from ffff import mapping as MP
    from ssss.sky_master import SkySolver

    args = sys.argv[1:]
    folder = args[0] if args and os.path.isdir(args[0]) else DEFAULT_DIR
    names = [a for a in args if a.upper().startswith("DSC_")] or DEFAULT_FRAMES
    with open(os.path.join(folder, "ssss_project.json"), encoding="utf-8") as fh:
        proj = json.load(fh)
    frames = [os.path.normpath(os.path.join(folder, f)) for f in proj.get("frames", [])]
    sky_dir = os.path.join(folder, "sky")
    with open(os.path.join(sky_dir, "wcs.json"), encoding="utf-8") as fh:
        cache = json.load(fh)
    rec = next((r for r in cache.values() if r.get("solved") and r.get("wcs")), None)
    if rec is None:
        raise SystemExit("ffff_facet_probe: keine gelöste Aufnahme in sky/wcs.json – Objektivform unbekannt")
    w = wcs_from_header_text(rec["wcs"])
    pv = {m: v for _i, m, v in w.wcs.get_pv()}
    c3 = float(pv.get(3, 0.0))
    scale = math.sqrt(abs(np.linalg.det(w.pixel_scale_matrix)))         # deg/px at the centre
    log(f"ffff_facet_probe: ZPN c3 = {c3:.4f}, Maßstab {scale * 3600:.1f}″/px, Kacheln {FACET_FOV:g}° 3:2")
    runner = SirilRunner(siril, log)
    solver = SkySolver(runner, sky_dir, log)
    vfov = math.degrees(2 * math.atan(math.tan(math.radians(FACET_FOV / 2)) * 2 / 3))
    fw, fh_ = L.facet_size(FACET_FOV, vfov, scale)
    results = []
    for name in names:
        src = next((f for f in frames if os.path.basename(f).upper().startswith(name.upper())), None)
        if not src:
            log(f"  {name}: nicht im Projekt")
            continue
        old = cache.get(os.path.abspath(src)) or {}
        t0 = time.time()
        data = solver.load_frame(src)
        if data is None:
            log(f"  {name}: nicht konvertiert")
            continue
        lum = data.mean(axis=0) if data.ndim == 3 else data
        H, W = lum.shape
        p = ZPNProjector(W, H, f=180.0 / math.pi / scale, c3=c3, approximate=True)
        row = dict(frame=os.path.basename(src), centre_crop_solved=bool(old.get("solved")), stars=old.get("stars"),
                   facets=[])
        for k, (yaw, pitch) in enumerate(POSITIONS):
            fc = Facet(f"f{k}", fw, fh_, FACET_FOV, yaw, pitch)
            mx, my, valid = MP.facet_map(p, fc, (H, W), "bilinear")
            share = float(valid.mean())
            if share < 0.9:
                row["facets"].append(dict(id=fc.id, yaw=yaw, pitch=pitch, solved=None, note="ausserhalb"))
                continue
            img = MP.resample(lum, mx, my, valid, "bilinear")
            side = fc.height
            box = ((fc.width - side) // 2, 0, side)
            wc = solve_crop(runner, img, box, os.path.join(sky_dir, "work", "probe"), f"{name}_{fc.id}",
                            str(old.get("time") or ""), scale * 3600.0 / BIN, log)
            ok = wc is not None
            row["facets"].append(dict(id=fc.id, yaw=yaw, pitch=pitch, solved=ok))
            log(f"  {name} Kachel {fc.id} (Gieren {yaw:+d}°, Nicken {pitch:+d}°): {'gelöst' if ok else 'nicht gelöst'}")
        n_ok = sum(1 for f in row["facets"] if f["solved"])
        n_try = sum(1 for f in row["facets"] if f["solved"] is not None)
        row["solved"] = n_ok
        row["tried"] = n_try
        row["seconds"] = round(time.time() - t0, 1)
        log(f"  {name}: {n_ok} von {n_try} Kacheln gelöst (Mittenausschnitt früher: "
            f"{'gelöst' if row['centre_crop_solved'] else 'nicht gelöst'}), {row['seconds']} s")
        results.append(row)
        del data, lum
    out = os.path.join(sky_dir, "facet_probe.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(dict(c3=c3, scale_arcsec=scale * 3600, facet_fov=FACET_FOV, results=results), fh, indent=2)
    log(f"ffff_facet_probe: fertig -> {out}")


if __name__ == "__main__":
    main()
