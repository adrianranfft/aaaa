"""
Create the complete Hugin project (.pto) (step 900):
  - Images: auto-stretched TIFFs of the panels (for viewing/control points), later swap in Hugin against the
    linear TIFFs
  - Sky panels: rectified (rectilinear, a=b=c=0), field of view and start position from the plate solve
  - Foreground panels: not rectified, lens parameters a/b/c from the profile, start position from the
    sky panel at the same camera position (if given)
  - Control points between sky panels from the WCS solutions (wcs2pto)

Reference system: equatorial, viewing direction = mean of all sky panels, "up" = celestial north pole.
The horizon is aligned in Hugin (without location/time the horizon position is unknown).
"""

from __future__ import annotations

import math
import os
from aaaa_common.i18n import _

import numpy as np

from aaaa_common.project import Project
from aaaa_common.imgops import is_dummy, load_mask, mask_pixels


def _unit(ra, dec):
    ra, dec = np.radians(ra), np.radians(dec)
    return np.array([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)])


def wcs_pose(fits_path):
    """-> dict(w, h, d (viewing direction), up (direction of "image top"), right, hfov) from the WCS."""
    from astropy.io import fits
    from astropy.wcs import WCS
    with fits.open(fits_path, memmap=False) as hdul:
        hdu = next(h for h in hdul if h.data is not None)
        hdr = hdu.header
        shape = hdu.data.shape
    h, w = shape[-2], shape[-1]
    wcs = WCS(hdr, naxis=2)
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    # FITS row 0 is at the bottom (Siril, ROWORDER BOTTOM-UP) -> image top = larger y
    flip = str(hdr.get("ROWORDER", "BOTTOM-UP")).strip().upper() != "TOP-DOWN"
    dy = 50.0 if flip else -50.0
    pts = np.array([[cx, cy], [cx, cy + dy], [cx + 50.0, cy], [0.0, cy], [w - 1.0, cy]])
    ra, dec = wcs.all_pix2world(pts[:, 0], pts[:, 1], 0)
    v = [_unit(a, b) for a, b in zip(ra, dec)]
    d = v[0]
    up = v[1] - d
    up -= d * (up @ d)
    up /= np.linalg.norm(up)
    right = np.cross(d, up)          # right-handed: d × up points right if mirroring is missing
    # check parity: actual "right" direction in the image
    rr = v[2] - d
    if rr @ right < 0:
        right = -right
    hfov = math.degrees(math.acos(np.clip(v[3] @ v[4], -1, 1)))
    return dict(w=w, h=h, d=d, up=up, right=right, hfov=hfov, flip=flip)


def frame_from(dirs):
    """Common reference system: F = mean viewing direction, U = direction of the celestial north pole."""
    F = np.mean(dirs, axis=0)
    F /= np.linalg.norm(F)
    north = np.array([0.0, 0.0, 1.0])
    U = north - F * (north @ F)
    if np.linalg.norm(U) < 1e-6:
        U = np.array([1.0, 0.0, 0.0]) - F * F[0]
    U /= np.linalg.norm(U)
    # view from inside the celestial sphere: east is on the left -> right = F × U
    R = np.cross(F, U)
    return F, R, U


def ypr(pose, frame):
    """Hugin yaw/pitch/roll (degrees) of a camera in the reference system."""
    F, R, U = frame
    d = pose["d"]
    yaw = math.degrees(math.atan2(d @ R, d @ F))
    pitch = math.degrees(math.asin(np.clip(d @ U, -1, 1)))
    y, p = math.radians(yaw), math.radians(pitch)
    fwd = math.cos(p) * (math.cos(y) * F + math.sin(y) * R) + math.sin(p) * U
    right0 = math.cos(y) * R - math.sin(y) * F
    up0 = np.cross(right0, fwd)
    up0 = -up0 if up0 @ U < 0 and abs(pitch) < 89 else up0
    u = pose["up"]
    roll = math.degrees(math.atan2(u @ right0, u @ up0))
    return yaw, pitch, roll


def _img_line(w, h, v, y, p, r, name, abc=(0.0, 0.0, 0.0), de=(0.0, 0.0), lens=0):
    a, b, c = abc
    return (f"i w{w} h{h} f{lens} v{v:.6f} Ra0 Rb0 Rc0 Rd0 Re0 Eev0 Er1 Eb1 r{r:.6f} p{p:.6f} y{y:.6f} "
            f"TrX0 TrY0 TrZ0 Tpy0 Tpp0 j0 a{a:.8f} b{b:.8f} c{c:.8f} d{de[0]:.4f} e{de[1]:.4f} g0 t0 "
            f"Va1 Vb0 Vc0 Vd0 Vx0 Vy0 Vm5 n\"{name}\"")


def panorama_data(project, store, panels, log, *, select_tiff=None, image_size=None):
    st = project.settings
    panels = panels or project.panels
    out_dir = project.pano_dir()
    os.makedirs(out_dir, exist_ok=True)
    entries = []
    for pn in panels:
        if project.step_state(pn, "export") != "done":
            log(_('{a}: Export fehlt – nicht im Panorama', a=pn.id))
            continue
        m = project.marker(pn, "export").get("params", {})
        files = m.get("files", [])
        if select_tiff:
            tif = select_tiff(files)
        else:
            tif = (next((f for f in files if f.endswith("_stretch.tif")), None)
                   or next((f for f in files if f.endswith(".tif")), None))
        if not tif:
            log(_('{a}: kein TIFF exportiert – nicht im Panorama', a=pn.id))
            continue
        entries.append(dict(panel=pn, tif=tif, fits=m.get("src")))
    sky = [e for e in entries if e["panel"].mode == "sky" and e["fits"] and not is_dummy(e["fits"])]
    for e in sky:
        try:
            e["pose"] = wcs_pose(e["fits"])
        except Exception as ex:  # noqa: BLE001
            log(_('{a}: kein WCS ({b}) – Startposition 0/0/0', a=e['panel'].id, b=ex))
    posed = [e for e in sky if "pose" in e]
    frame = frame_from([e["pose"]["d"] for e in posed]) if posed else None
    by_id = {e["panel"].id: e for e in entries}

    scale = None
    for e in entries:
        pn = e["panel"]
        y = p = r = 0.0
        if "pose" in e:
            y, p, r = ypr(e["pose"], frame)
            w, h, v = e["pose"]["w"], e["pose"]["h"], e["pose"]["hfov"]
            scale = scale or v / w
            abc, de = (0., 0., 0.), (0., 0.)
        else:
            ref = by_id.get(getattr(pn, "position_of", "") or "")
            if ref is not None and "pose" in ref:
                y, p, r = ypr(ref["pose"], frame)
            w, h, v, abc, de = (image_size or _image_size)(e["tif"]) + (60.0, (0.0, 0.0, 0.0), (0.0, 0.0))
            prof = store.get(pn.profile) if (store and pn.profile) else None
            if select_tiff:
                if pn.mode == "sky":
                    prof = None
                    log(f"{pn.id}: WCS? y/p/r=0, HFOV=60°")
                elif not ref or "pose" not in ref:
                    log(f"{pn.id}: Position? y/p/r=0")
                if ((prof or {}).get("model") or {}).get("projection") == "fisheye":
                    raise ValueError(f"{pn.id}: PTGui Legacy – Fisheye")
                if not (prof or {}).get("model"):
                    log(f"{pn.id}: HFOV=60°, a=b=c=d=e=0")
            if prof and (prof.get("model") or {}).get("projection") == "fisheye":
                log(_('{a}: Fisheye-Profil – keine Hugin-Objektivparameter (Fisheye in Hugin folgt mit Stufe 2)', a=pn.id))
            elif prof and prof.get("model"):
                from aaaa_common.lensmodel import LensModel, hugin_params
                hp = hugin_params(LensModel(**{k2: v2 for k2, v2 in prof["model"].items()
                                               if k2 in LensModel.__dataclass_fields__}))
                v, abc, de = hp["v"], (hp["a"], hp["b"], hp["c"]), (hp["shift_x"], -hp["shift_y_fits"])
            elif pn.mode == "foreground" and not select_tiff:
                log(_('{a}: kein Profil – Objektivparameter in Hugin optimieren', a=pn.id))
        e.update(w=w, h=h, v=v, yaw=y, pitch=p, roll=r, abc=abc, de=de)
        log(f"{pn.id}: yaw {y:+.1f}°, pitch {p:+.1f}°, roll {r:+.1f}°"
            + ("" if "pose" in e else _(" (Vordergrund)")))
    if not entries:
        raise RuntimeError(_('Keine exportierten Panels für das Panorama gefunden.'))
    pano_v = 360.0
    if scale:
        yaws = [ypr(e["pose"], frame)[0] for e in posed]
        hf = max(e["pose"]["hfov"] for e in posed)
        pano_v = min(360.0, (max(yaws) - min(yaws)) + 1.6 * hf)
    pw = int(min(40000, pano_v / (scale or 0.01)))
    ph = int(pw * min(180.0, pano_v) / pano_v / 1.5)
    proj = {"equirect": 2, "cylinder": 1, "stereographic": 10}.get(st.pano_projection, 2)
    return entries, posed, (pw, ph, pano_v, proj)


def build_pto(project: Project, store=None, panels=None, log=print, control_points=True):
    """-> path of the generated .pto (900_panorama/<project>.pto)"""
    entries, posed, (pw, ph, pano_v, proj) = panorama_data(project, store, panels, log)
    out_dir = project.pano_dir()
    lines = ["# hugin project file (erzeugt von PPPP)", "#hugin_ptoversion 2"]
    img_lines = [_img_line(e["w"], e["h"], e["v"], e["yaw"], e["pitch"], e["roll"],
                           os.path.relpath(e["tif"], out_dir), e["abc"], e["de"]) for e in entries]
    opt_lines = [f"v y{k} p{k} r{k}" for k in range(1, len(entries))]
    lines += [f"p f{proj} w{pw} h{ph} v{pano_v:.3f} E0 R0 n\"TIFF_m c:LZW r:CROP\"", "m i0", ""]
    lines += ["# image lines"] + img_lines + ["", "# specify variables that should be optimized"]
    lines += opt_lines + ["v", "", "# control points"]
    pto = os.path.join(out_dir, f"{_safe(project.name)}.pto")
    with open(pto, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    log(_('Hugin-Projekt: {a}', a=pto))
    if control_points and len(posed) >= 2:
        pto = add_control_points(project, pto, posed, log)
    return pto


def add_control_points(project, pto, posed, log):
    from pppp import wcs2pto as W
    st = project.settings
    mapping = {os.path.splitext(os.path.basename(e["tif"]))[0].lower(): e["fits"] for e in posed}
    orig = W.find_fits
    W.find_fits = lambda stem, _d: mapping.get(stem.lower())
    # sky masks as PNG next to the TIFFs (white = sky, TIFF orientation)
    for e in posed:
        mk = load_mask(os.path.join(project.panel_dir(e["panel"]), "sky_mask.json"))
        if mk:
            try:
                from PIL import Image
                full = mask_pixels(mk, mk["height"], mk["width"])
                if e["pose"]["flip"]:
                    full = np.flipud(full)
                Image.fromarray((full * 255).astype(np.uint8)).save(
                    os.path.splitext(e["tif"])[0] + "_mask.png")
            except Exception as ex:  # noqa: BLE001
                log(_('  Maske nicht geschrieben: {a}', a=ex))
    p = dict(radius=st.pano_radius, points=st.pano_points, min_sep=st.pano_min_sep, preview=st.pano_preview,
             replace=True)
    if not st.pano_auto_stars:
        p["max_stars"] = st.pano_stars
    out = os.path.splitext(pto)[0] + "_kontrollpunkte.pto"

    class _Log(list):
        def __call__(self, msg):
            self.append(msg)
            log(msg)

        def progress(self, *_a):
            pass

        @property
        def lines(self):
            return list(self)
    try:
        out, cps = W.run(pto, None, out, p, _Log())
        log(_('{a} Kontrollpunkte -> {b}', a=len(cps), b=out))
        return out
    except RuntimeError as ex:
        log(_('Kontrollpunkte: {a}', a=ex))
        return pto
    finally:
        W.find_fits = orig


def _image_size(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.width, im.height
    except Exception:  # noqa: BLE001
        return 6000, 4000


def _safe(name):
    import re
    return re.sub(r"[^\w\- ]+", "_", name).strip() or "panorama"
