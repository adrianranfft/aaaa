"""
Siril interface: runs the steps of a panel with Siril.

All Siril commands go through SirilRunner.run(); the commands themselves come from
siril_cmds (testable). With DryRunner the complete procedure can be run without Siril
(check the command list).
"""

from __future__ import annotations

import glob
import re
import json
import os
import shutil
import threading
import time

import numpy as np

from dataclasses import asdict

from aaaa_common import siril_cmds as C
from aaaa_common.project import Project, Panel, list_images, input_kind, STEP_IDS, step_title
from aaaa_common.imgops import (is_dummy, read_fits, as_cube, autocrop_box, crop_fits, linear_factors, apply_factors,
                     sky_mask_auto, sample_points, save_mask, load_mask, mask_array,
                     apply_channel as _apply_channel)

FITS_GLOB = ("*.fit", "*.fits", "*.fts")


class Cancelled(Exception):
    pass


# =============================================================================
# runner
# =============================================================================

class SirilRunner:
    def __init__(self, siril, log=print, progress=None):
        self.siril = siril
        self.log = log
        self.progress = progress or (lambda msg, frac: None)
        self.cancel = threading.Event()
        self.history = []

    def run(self, args, what=None):
        if self.cancel.is_set():
            raise Cancelled()
        text = C.to_text(args)
        self.history.append(text)
        self.log(f"  siril> {text}")
        t0 = time.time()
        self.siril.cmd(*args)
        if what:
            self.log(f"  {what} ({time.time() - t0:.0f} s)")

    def set_bgsamples(self, points):
        """Sample points for subsky -existing (sirilpy, Siril >= 1.4)."""
        self.log(f"  siril> set_bgsamples ({len(points)} Punkte)")
        self.history.append(f"#set_bgsamples {len(points)}")
        self.siril.set_bgsamples(points)

    def header(self):
        try:
            return self.siril.get_image_fits_header(return_as="str")
        except Exception:
            return ""


class DryRunner(SirilRunner):
    """Runs nothing, only creates empty result files so that the procedure continues."""

    def __init__(self, log=print):
        super().__init__(None, log)
        self.cwd = os.getcwd()

    def set_bgsamples(self, points):
        self.history.append(f"#set_bgsamples {len(points)}")

    def run(self, args, what=None):
        if self.cancel.is_set():
            raise Cancelled()
        text = C.to_text(args)
        self.history.append(text)
        args = [a[1:-1] if len(a) > 1 and a[0] == a[-1] == '"' and a[1] == "-" else a for a in args]
        if args[0] == "register" and "-2pass" in args:
            return
        if args[0] == "seqapplyreg":
            args = ["register", *args[1:]]
        if args[0] == "cd":
            self.cwd = args[1].strip('"')
        elif args[0] == "stack" or args[0] in ("save", "savetif"):
            out = next((a.split("=", 1)[1] for a in args if a.startswith("-out=")), None) \
                or (args[1] if args[0] in ("save", "savetif") else None)
            if out:
                out = out.strip('"')
                ext = ".tif" if args[0] == "savetif" else ".fit"
                path = out if os.path.isabs(out) else os.path.join(self.cwd, out)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path + ext, "w").close()
        elif args[0] in ("convert", "calibrate", "register", "merge"):
            # simulate sequence files
            if args[0] == "convert":
                out = next(a.split("=", 1)[1] for a in args if a.startswith("-out=")).strip('"')
                out = os.path.normpath(out if os.path.isabs(out) else os.path.join(self.cwd, out))
                os.makedirs(out, exist_ok=True)
                n = len(list_images(self.cwd))
                for i in range(1, n + 1):
                    open(os.path.join(out, f"{args[1]}{i:05d}.fit"), "w").close()
                open(os.path.join(out, f"{args[1]}.seq"), "w").close()
            elif args[0] in ("calibrate", "register"):
                pre = next(a.split("=", 1)[1] for a in args if a.startswith("-prefix="))
                for f in glob.glob(os.path.join(self.cwd, f"{args[1]}*.fit")):
                    open(os.path.join(self.cwd, pre + os.path.basename(f)), "w").close()
                open(os.path.join(self.cwd, f"{pre}{args[1]}.seq"), "w").close()
            elif args[0] == "merge":
                n = 0
                for s in args[1:-1]:
                    for f in sorted(glob.glob(os.path.join(self.cwd, f"{s}*.fit"))):
                        n += 1
                        open(os.path.join(self.cwd, f"{args[-1]}{n:05d}.fit"), "w").close()
                open(os.path.join(self.cwd, f"{args[-1]}.seq"), "w").close()


# =============================================================================
# helpers
# =============================================================================

def seq_files(directory, seq):
    """Images of a sequence (without .seq)."""
    out = []
    for pat in FITS_GLOB:
        out += glob.glob(os.path.join(directory, f"{seq}[0-9]*{pat[1:]}"))
    return sorted(out)


def move_seq(src_dir, dst_dir, seq):
    """Move a sequence (images + .seq) into the step folder."""
    os.makedirs(dst_dir, exist_ok=True)
    n = 0
    for f in seq_files(src_dir, seq) + glob.glob(os.path.join(src_dir, f"{seq}.seq")) + \
            glob.glob(os.path.join(src_dir, f"{seq}_conversion.txt")):
        shutil.move(f, os.path.join(dst_dir, os.path.basename(f)))
        n += 1
    return n


def find_output(path_noext):
    for ext in (".fit", ".fits", ".fts", ".tif", ".tiff"):
        if os.path.exists(path_noext + ext):
            return path_noext + ext
    return None


def read_marker(project, panel, step):
    p = os.path.join(project.step_dir(panel, step), ".done.json")
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh).get("params", {})
    except (OSError, ValueError):
        return {}


# =============================================================================
# calibration masters
# =============================================================================

def build_masters(runner: SirilRunner, project: Project, calib_set):
    """Creates missing masters of a calibration set. -> dict(bias, dark, flat) paths"""
    out_dir = project.calib_dir(calib_set)
    os.makedirs(out_dir, exist_ok=True)
    res = {}
    for kind, norm in (("bias", None), ("dark", None), ("darkflat", None)):
        cf = getattr(calib_set, kind)
        if cf.kind == "master":
            res[kind] = cf.path
        elif cf.kind == "raw":
            target = os.path.join(out_dir, f"master_{kind}")
            have = find_output(target)
            if not have:
                seqdir = os.path.join(out_dir, kind)
                runner.run(C.cd(cf.path))
                runner.run(C.convert(kind, seqdir))
                runner.run(C.cd(seqdir))
                runner.run(C.stack_master(kind, target, norm), f"Master {kind}")
                have = find_output(target)
                shutil.rmtree(seqdir, ignore_errors=True)
            res[kind] = have
    cf = calib_set.flat
    if cf.kind == "master":
        res["flat"] = cf.path
    elif cf.kind == "raw":
        target = os.path.join(out_dir, "master_flat")
        have = find_output(target)
        if not have:
            seqdir = os.path.join(out_dir, "flat")
            runner.run(C.cd(cf.path))
            runner.run(C.convert("flat", seqdir))
            runner.run(C.cd(seqdir))
            offset = res.get("darkflat") or res.get("bias")
            if offset:
                runner.run(C.calibrate("flat", bias=offset, cfa=False, debayer=False, prefix="pp_"))
                runner.run(C.stack_master("pp_flat", target, norm="mul"), "Master flat")
            else:
                runner.run(C.stack_master("flat", target, norm="mul"), "Master flat")
            have = find_output(target)
            shutil.rmtree(seqdir, ignore_errors=True)
        res["flat"] = have
    return res


# =============================================================================
# panel steps
# =============================================================================

class PanelPipeline:
    """Runs the steps of a panel. Steps via stable IDs (convert, calibrate, …)."""

    def __init__(self, runner: SirilRunner, project: Project, profile_store=None):
        self.r = runner
        self.p = project
        self.store = profile_store
        self.log = runner.log

    # ------------------------------------------------------------ helpers
    def _start(self, panel, sid):
        self.p.invalidate_from(panel, sid)
        d = self.p.step_dir(panel, sid)
        os.makedirs(d, exist_ok=True)
        return d

    def _m(self, panel, sid):
        m = self.p.marker(panel, sid).get("params", {})
        need = {"calibrate": "seq", "register": "seq", "stack": "file", "solve": "file"}.get(sid)
        if need and need not in m:
            raise RuntimeError(f"{panel.id}: Ergebnis von {step_title(sid)} unvollständig – bitte ab "
                               f"{step_title(sid)} neu ausführen")
        return m

    def _equipment(self, panel):
        """(camera, filter) from the profile or the equipment."""
        eq = self.store.equipment if self.store else None
        if not eq:
            return None, None
        cam_id = (panel.profile or "").split("__")[0]
        return eq.camera(cam_id), eq.filter(panel.filter)

    def _layer(self, panel):
        if self.p.settings.drizzle:
            return None
        if panel.channel.startswith("r_") or panel.filter.lower().startswith("ha"):
            return 0
        if panel.channel.startswith("gb_"):
            return 1
        return None

    def latest_image(self, panel, before):
        """Result image of the last finished image step before 'before' (stack/solve/background/color)."""
        chain = panel.steps()
        order = [s for s in ("color", "background", "solve", "stack") if s in chain
                 and STEP_IDS.index(s) < STEP_IDS.index(before)]
        for s in order:
            if self.p.step_state(panel, s) == "done":
                f = self._m(panel, s).get("file")
                if f:
                    return f
        raise RuntimeError(f"{panel.id}: kein Stack vorhanden – bitte ab {step_title('stack')} ausführen")

    # ------------------------------------------------------------ 100 convert
    def convert(self, panel: Panel):
        d = self._start(panel, "convert")
        seqs = []
        for i, fol in enumerate(panel.folders, start=1):
            base = f"f{i}_"
            n = len(list_images(fol.path))
            self.log(f"{panel.id} · 100: Ordner {i}: {n} Bilder ({input_kind(fol.path)}) – {fol.path}")
            self.r.run(C.cd(fol.path))
            self.r.run(C.convert(base, d), f"konvertiert {n}")
            seqs.append(dict(seq=base, calib=fol.calib, kind=input_kind(fol.path)))
        self.p.mark_done(panel, "convert", dict(seqs=seqs))

    # ------------------------------------------------------------ 200 calibrate
    def calibrate(self, panel: Panel):
        st = self.p.settings
        src = self.p.step_dir(panel, "convert")
        d = self._start(panel, "calibrate")
        seqs = self._m(panel, "convert").get("seqs", [])
        drizzle = st.drizzle and panel.mode == "sky"
        self.r.run(C.cd(src))
        outs = []
        for s in seqs:
            cs = self.p.calib(s["calib"]) if s["calib"] else None
            if s["kind"] == "raw":
                masters = build_masters(self.r, self.p, cs) if cs else {}
                self.r.run(C.cd(src))
                cc = (st.cc_sig_cold, st.cc_sig_hot) if st.cc_enable else None
                self.r.run(C.calibrate(s["seq"], bias=masters.get("bias") if not masters.get("dark") else None,
                                       dark=masters.get("dark"), flat=masters.get("flat"),
                                       debayer=not drizzle, prefix="pp_", cc_dark=st.cc_enable, cc_sigmas=cc),
                           f"kalibriert {s['seq']}" + (f" mit {cs.name}" if cs else "")
                           + (" (CFA für Drizzle)" if drizzle else ""))
                move_seq(src, d, "pp_" + s["seq"])
                outs.append("pp_" + s["seq"])
            else:
                if cs and not panel.tiff_linear:
                    self.log(f"  {s['seq']}: entwickelte TIFFs – Kalibrierung übersprungen")
                move_seq(src, d, s["seq"])
                outs.append(s["seq"])
        self.r.run(C.cd(d))
        if len(outs) > 1:
            self.r.run(C.merge(outs, "light_"), f"{len(outs)} Ordner zusammengeführt")
            seq = "light_"
        else:
            seq = outs[0]
        n = len(seq_files(d, seq))
        self.p.mark_done(panel, "calibrate", dict(seq=seq, n=n, cfa=drizzle))
        self._auto_delete(panel, "convert")

    # ------------------------------------------------------------ 300 register
    def register(self, panel: Panel, control=None):
        st = self.p.settings
        src = self.p.step_dir(panel, "calibrate")
        d = self._start(panel, "register")
        m = self._m(panel, "calibrate")
        seq, n = m["seq"], max(1, int(m.get("n", 1)))
        prof = self.store.get(panel.profile) if (self.store and panel.profile) else None
        if prof is None:
            raise RuntimeError(f"{panel.id}: Objektivprofil {panel.profile or '–'} nicht gefunden")
        mid = (n + 1) // 2
        self.r.run(C.cd(src))
        result = {}
        if panel.control_solve and control is not None and not m.get("cfa"):
            result["control"] = control(self, panel, src, seq, mid, prof)
        self.r.run(C.setfindstar(st.findstar_sigma, st.findstar_roundness, st.findstar_radius,
                                 st.findstar_relax))
        drz = (st.drizzle_scale, st.drizzle_pixfrac) if m.get("cfa") else None
        layer = self._layer(panel)
        common = dict(maxstars=st.reg_maxstars, minpairs=st.reg_minpairs, transf=st.reg_transf,
                      interp=st.reg_interp, disto_file=prof["_wcs"], layer=layer, prefix="r_")
        ref_mode = st.ref_mode
        ref = mid
        if ref_mode == "manual" and 0 < panel.ref_manual <= n:
            ref = panel.ref_manual
        elif ref_mode == "manual":
            ref_mode = "middle"
        done = False
        if ref_mode == "best":
            # Siril picks the best image (2 passes), then output the images with seqapplyreg
            self.r.run(C.register(seq, two_pass=True, **common), "Transformationen (bestes Referenzbild)")
            self.r.run(C.seqapplyreg(seq, st.reg_interp, "r_", drz), "registrierte Bilder ausgegeben")
            done = bool(seq_files(src, "r_" + seq)) or isinstance(self.r, DryRunner)
            if not done:
                self.log("  „Bestes Bild“ lieferte keine Bilder – Rückfall auf das mittlere Bild")
                ref = mid
            ref = "auto" if done else ref
        if not done:
            self.r.run(C.setref(seq, ref))
            self.r.run(C.register(seq, drizzle=drz, **common), "registriert" + (" (Drizzle)" if drz else ""))
        move_seq(src, d, "r_" + seq)
        result.update(seq="r_" + seq, ref=ref, ref_mode=ref_mode, profile=prof["id"], drizzle=bool(drz),
                      n=len(seq_files(d, "r_" + seq)))
        self.p.mark_done(panel, "register", result)
        self._auto_delete(panel, "calibrate")

    # ------------------------------------------------------------ 400 stack
    def stack(self, panel: Panel):
        st = self.p.settings
        prev = "register" if panel.mode == "sky" else "calibrate"
        src = self.p.step_dir(panel, prev)
        d = self._start(panel, "stack")
        seq = self._m(panel, prev)["seq"]
        out = os.path.join(d, f"{panel.id}_stack")
        self.r.run(C.cd(src))
        self.r.run(C.stack(seq, out, st.stack_rej, st.stack_sig_low, st.stack_sig_high, st.stack_norm,
                           True, st.stack_rgb_equal, st.stack_best_pct, weight=st.stack_weight), "gestackt")
        f = find_output(out)
        info = dict(file=f, weight=st.stack_weight)
        if st.autocrop and f and not is_dummy(f):
            data, _h = read_fits(f)
            box = autocrop_box(data)
            h, w = as_cube(data).shape[1:]
            if box != (0, 0, w, h):
                cropped = os.path.join(d, f"{panel.id}_stack_crop.fit")
                crop_fits(f, cropped, box)
                self.log(f"  Autocrop: {w}×{h} -> {box[2] - box[0]}×{box[3] - box[1]} px")
                info.update(file=cropped, uncropped=f, crop=list(box))
        self.p.mark_done(panel, "stack", info)
        self._auto_delete(panel, prev)

    # ------------------------------------------------------------ 500 solve
    def solve(self, panel: Panel):
        st = self.p.settings
        src = self._m(panel, "stack")["file"]
        d = self._start(panel, "solve")
        out = os.path.join(d, f"{panel.id}_solved")
        self.r.run(C.load(src))
        f_mm, px = self.scale_hint(panel)
        self.r.run(C.platesolve_blind(order=st.solve_order_stack, focal_mm=f_mm, pixel_um=px), "Stack gelöst")
        self.r.run(C.save(out))
        self.p.mark_done(panel, "solve", dict(file=find_output(out)))

    # ------------------------------------------------------------ 550 background (mild, per panel)
    def background(self, panel: Panel, params=None, out_path=None):
        """Also for the preview: with params/out_path no step is marked."""
        bp = params or self.p.bg_params(panel)
        src = self._m(panel, "solve").get("file") if params is None else self.latest_image(panel, "background")
        preview = out_path is not None
        if not preview:
            d = self._start(panel, "background")
            out_path = os.path.join(d, f"{panel.id}_bg")
        self.r.run(C.load(src))
        used_mask = False
        if bp.method == "graxpert":
            if panel.sky_mask != "none":
                self.log("  Hinweis: GraXpert nutzt keine Himmelsmaske – bei Vordergrund im Bild Ergebnis prüfen")
            self.r.run(C.graxpert_bge(bp.gx_smoothing, bp.correction), "Hintergrund (GraXpert)")
        else:
            pts = self.sky_samples(panel, src, bp) if (bp.use_mask and panel.sky_mask != "none") else None
            if pts:
                try:
                    self.r.set_bgsamples(pts)
                    used_mask = True
                except Exception as e:  # noqa: BLE001
                    self.log(f"  Stützpunkte setzen nicht möglich ({e}) – Siril wählt sie selbst")
            self.r.run(C.subsky(bp.method, bp.degree, bp.samples, bp.tolerance, bp.smooth, bp.dither,
                                existing=used_mask),
                       f"Hintergrund ({'RBF' if bp.method == 'rbf' else f'Polynom {bp.degree}'}"
                       f"{', nur Himmel' if used_mask else ''})")
        self.r.run(C.save(out_path))
        f = find_output(out_path)
        if not preview:
            self.p.mark_done(panel, "background", dict(file=f, params=asdict(bp), set=panel.bg_set, mask=used_mask))
        return f

    def mask_path(self, panel):
        return os.path.join(self.p.panel_dir(panel), "sky_mask.json")

    def sky_mask(self, panel, src=None):
        """Saved (manual) mask or automatically from the image."""
        path = self.mask_path(panel)
        mk = load_mask(path)
        if mk and (panel.sky_mask == "manual" or mk.get("source") == "manual"):
            return mk
        src = src or self.latest_image(panel, "background")
        if is_dummy(src):
            return None
        data, _h = read_fits(src)
        mk = sky_mask_auto(data)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        save_mask(path, mk)
        return mk

    def sky_samples(self, panel, src, bp):
        mk = self.sky_mask(panel, src)
        if not mk:
            return None
        pts = sample_points(mk, bp.samples)
        frac = float(np.mean(mask_array(mk)))
        self.log(f"  Himmelsmaske ({mk.get('source', 'auto')}): {frac:.0%} Himmel, {len(pts)} Stützpunkte")
        return pts if len(pts) >= 6 else None

    # ------------------------------------------------------------ 600 color (SPCC)
    def color(self, panel: Panel):
        st = self.p.settings
        d = self._start(panel, "color")
        out = os.path.join(d, f"{panel.id}_color")
        if panel.mode == "foreground":
            srcp = self.p.color_source(panel)
            if srcp is None or self.p.step_state(srcp, "color") != "done":
                raise RuntimeError(f"{panel.id}: Farbfaktoren fehlen – zuerst {step_title('color')} für das "
                                   f"passende Himmel-Panel ausführen" + (f" ({srcp.id})" if srcp else ""))
            factors = self._m(srcp, "color").get("factors")
            src = self._m(panel, "stack")["file"]
            if factors and not is_dummy(src):
                apply_factors(src, out + ".fit", factors)
            else:
                shutil.copy2(src, out + ".fit")
            self.log(f"  Farbfaktoren von {srcp.id} übernommen: " +
                     (", ".join(f"{a:.3f}" for a, _b in factors) if factors else "–"))
            self.p.mark_done(panel, "color", dict(file=out + ".fit", factors=factors, source=srcp.id))
            return
        src = self.latest_image(panel, "color")
        cam, flt = self._equipment(panel)
        sensor = cam.spcc_sensor if cam else ""
        lpf = cam.spcc_lpf if cam else ""
        oscf = flt.spcc_filter if flt else ""
        if not sensor:
            self.log("  Hinweis: kein SPCC-Sensor bei der Kamera eingetragen – Siril nutzt seine Voreinstellung")
        self.r.run(C.load(src))
        self.r.run(C.spcc(sensor, oscf, lpf, st.spcc_catalog, st.spcc_whiteref), "Farbkalibrierung (SPCC)")
        self.r.run(C.save(out))
        f = find_output(out)
        factors = None
        if f and not is_dummy(f) and not is_dummy(src):
            b, _h = read_fits(src)
            a, _h2 = read_fits(f)
            factors = linear_factors(b, a)
            self.log("  Farbfaktoren (für Vordergrund): " + ", ".join(f"{x:.3f}" for x, _y in factors))
        self.p.mark_done(panel, "color", dict(file=f, factors=factors, sensor=sensor, filter=oscf, lpf=lpf))

    # ------------------------------------------------------------ 700 export
    def export(self, panel: Panel):
        src = self.latest_image(panel, "export")
        d = self._start(panel, "export")
        base = os.path.join(d, f"{panel.id}_{panel.channel}")
        lin_fit = base + "_linear.fit"
        apply_channel(src, lin_fit, panel.channel)
        files = []
        self.r.run(C.load(lin_fit))
        if panel.out_tif_linear:
            self.r.run(C.savetif(base + "_linear"))
            files.append(base + "_linear.tif")
        if panel.out_tif_stretched:
            self.r.run(C.autostretch_linked())
            self.r.run(C.savetif(base + "_stretch"))
            files.append(base + "_stretch.tif")
        if panel.out_fit:
            files.append(lin_fit)
        self.p.mark_done(panel, "export", dict(files=files, src=src, linear_fit=lin_fit if panel.out_fit else ""))
        if not panel.out_fit and "stars" not in panel.steps() and os.path.exists(lin_fit):
            os.remove(lin_fit)

    # ------------------------------------------------------------ 800 stars (StarNet)
    def stars(self, panel: Panel):
        st = self.p.settings
        src = self._m(panel, "export").get("src") or self.latest_image(panel, "export")
        d = self._start(panel, "stars")
        self.r.run(C.cd(d))
        self.r.run(C.load(src))
        self.r.run(C.starnet(st.starnet_stretch, st.starnet_upscale), "Sterne getrennt (StarNet)")
        starless = os.path.join(d, f"{panel.id}_sternlos")
        self.r.run(C.save(starless))
        masks = [f for f in glob.glob(os.path.join(d, "starmask_*")) + glob.glob(
            os.path.join(os.path.dirname(src), "starmask_*"))]
        files = [find_output(starless)]
        for f in masks:
            dst = os.path.join(d, f"{panel.id}_stars" + os.path.splitext(f)[1])
            shutil.move(f, dst)
            files.append(dst)
        self.p.mark_done(panel, "stars", dict(files=[f for f in files if f]))

    # ------------------------------------------------------------ scale
    def scale_hint(self, panel):
        """(focal length mm, pixel size µm) from profile + camera – or (None, None)."""
        if not (self.store and panel.profile):
            return None, None
        prof = self.store.get(panel.profile)
        cam = self.store.equipment.camera(prof["camera"]) if prof else None
        if not prof or not cam or not cam.pixel_um:
            return None, None
        f_px = (prof.get("model") or {}).get("f")
        if f_px:
            return f_px * cam.pixel_um / 1000.0, cam.pixel_um
        lens = self.store.equipment.lens(prof["lens"])
        return (lens.focal_mm if lens and lens.focal_mm else None), cam.pixel_um

    # ------------------------------------------------------------ clean-up
    def _auto_delete(self, panel, sid):
        if self.p.settings.auto_delete.get(sid) and self.p.step_state(panel, sid) == "done":
            freed = self.p.delete_intermediate(panel, sid)
            self.log(f"  {step_title(sid)} gelöscht ({freed / 1e9:.1f} GB frei)")

    # ------------------------------------------------------------ procedure
    def run_steps(self, panel: Panel, steps=None, control=None):
        steps = steps or panel.steps()
        fn = {"convert": self.convert, "calibrate": self.calibrate,
              "register": lambda p: self.register(p, control), "stack": self.stack,
              "solve": self.solve, "background": self.background, "color": self.color,
              "export": self.export, "stars": self.stars}
        for s in steps:
            if s not in panel.steps():
                continue
            self.r.progress(f"{panel.id} · {step_title(s)}", None)
            self.log(f"{panel.id} · {step_title(s)}")
            try:
                fn[s](panel)
            except Cancelled:
                raise
            except Exception as e:
                self.p.mark_error(panel, s, e)
                raise


def order_panels(panels):
    """Sky before foreground (foreground takes the color factors of a sky panel)."""
    return sorted(panels, key=lambda p: (p.mode != "sky",))


# =============================================================================
# channel export (in Python, independent of Siril)
# =============================================================================

def apply_channel(src, dst, channel):
    _apply_channel(src, dst, channel)


# =============================================================================
# control solve (middle image against profile)
# =============================================================================

def control_solve(pipe: PanelPipeline, panel: Panel, src_dir, seq, mid, prof):  # noqa: C901
    from astropy.io import fits
    from astropy.wcs import WCS
    from aaaa_common.stars import detect_stars, luminance_from_fits
    from aaaa_common.profile_check import compare
    files = seq_files(src_dir, seq)
    if not files:
        return {}
    frame = files[min(len(files), mid) - 1]
    tmp = os.path.join(pipe.p.step_dir(panel, "register"), "kontrolle")
    os.makedirs(tmp, exist_ok=True)
    out = os.path.join(tmp, "mitte_geloest")
    pipe.r.run(C.load(frame))
    f_mm, px = pipe.scale_hint(panel)
    pipe.r.run(C.platesolve_blind(order=3, focal_mm=f_mm, pixel_um=px), "Kontroll-Solve")
    pipe.r.run(C.save(out))
    path = find_output(out)
    if not path or os.path.getsize(path) == 0:
        return {}
    lum, hdr = luminance_from_fits(path)
    st = detect_stars(lum, max_stars=3000)
    res = compare(WCS(hdr, naxis=2), prof["_wcs"], st["x"], st["y"])
    lim = pipe.p.settings.control_max_px
    ok = res["max_px"] <= lim
    pipe.log(f"  Kontrolle Bild {mid}: Abweichung zum Profil im Himmel max {res['max_px']:.2f} px, "
             f"RMS {res['rms_px']:.2f} px – {'ok' if ok else 'ZU GROSS (Fokus/Profil prüfen)'}")
    res["ok"] = ok
    _ = fits
    return res


# =============================================================================
# lens profile: prepare and solve images (tool A)
# =============================================================================

def prepare_profile_frames(runner: SirilRunner, files, work_dir, order=3, focal_mm=None, pixel_um=None):
    """
    Images for the profile measurement: convert + debayer, solve each one blind.
    -> list of solved FITS files (failed ones are logged and skipped)
    """
    src = os.path.join(work_dir, "quelle")
    conv = os.path.join(work_dir, "konvertiert")
    solved = os.path.join(work_dir, "geloest")
    for d in (src, conv, solved):
        os.makedirs(d, exist_ok=True)
    for f in files:
        shutil.copy2(f, os.path.join(src, os.path.basename(f)))
    runner.run(C.cd(src))
    runner.run(C.convert("img_", conv, debayer=True), f"{len(files)} Bilder konvertiert")
    out = []
    for i, f in enumerate(files, start=1):
        fr = next(iter(seq_files(conv, "img_")[i - 1:i]), None)
        if fr is None:
            runner.log(f"  {os.path.basename(f)}: nicht konvertiert")
            continue
        target = os.path.join(solved, os.path.splitext(os.path.basename(f))[0])
        try:
            runner.run(C.load(fr))
            runner.run(C.platesolve_blind(order=order, focal_mm=focal_mm, pixel_um=pixel_um),
                       f"{os.path.basename(f)} gelöst")
            runner.run(C.save(target))
            p = find_output(target)
            if p:
                out.append(p)
        except Cancelled:
            raise
        except Exception as e:  # single image not solvable -> continue
            runner.log(f"  {os.path.basename(f)}: Solving fehlgeschlagen ({e})")
    shutil.rmtree(src, ignore_errors=True)
    shutil.rmtree(conv, ignore_errors=True)
    return out


def prepare_fisheye_frames(runner: SirilRunner, files, work_dir, scale_hint=0.0):
    """
    Images for a fisheye profile measurement: convert + debayer, solve the 2×2-binned centre crop of each
    (scale hint in ″/px, blind retry), measure the radial coefficient once with a test crop and save each frame
    with a ZPN start WCS (R = ψ + c3·ψ³, c3 = 0 if not measurable). Full frames are not solved: astrometry.net
    cannot fit a fisheye field. -> list of FITS files with start WCS
    """
    from aaaa_common import crop_solve as CS
    from aaaa_common.imgops import write_fits
    src = os.path.join(work_dir, "quelle")
    conv = os.path.join(work_dir, "konvertiert")
    solved = os.path.join(work_dir, "geloest")
    crops = os.path.join(work_dir, "ausschnitte")
    for d in (src, conv, solved, crops):
        os.makedirs(d, exist_ok=True)
    for f in files:
        shutil.copy2(f, os.path.join(src, os.path.basename(f)))
    runner.run(C.cd(src))
    runner.run(C.convert("img_", conv, debayer=True), f"{len(files)} Bilder konvertiert")
    out, c3, scale = [], None, scale_hint
    for i, f in enumerate(files, start=1):
        fr = next(iter(seq_files(conv, "img_")[i - 1:i]), None)
        name = os.path.splitext(os.path.basename(f))[0]
        if fr is None:
            runner.log(f"  {name}: nicht konvertiert")
            continue
        data, hdr = read_fits(fr)
        shape = tuple(data.shape[-2:])
        lum_b = CS.bin_lum(data)
        box = CS.crop_box(lum_b.shape)
        date = str(hdr.get("DATE-OBS", "") or "")
        wc = CS.solve_crop(runner, lum_b, box, crops, f"{i:04d}", date, scale, runner.log)
        if wc is None and scale:
            wc = CS.solve_crop(runner, lum_b, box, crops, f"{i:04d}b", date, 0.0, runner.log)
        if wc is None:
            runner.log(f"  {name}: Bildmitte nicht gelöst – übersprungen")
            continue
        scale = CS.scale_of(CS.centre_solution(wc, box[0], box[1], shape)[1])
        if c3 is None:
            m = CS.solve_test_crop(runner, lum_b, wc, box, shape, crops, f"{i:04d}", date, scale, runner.log)
            if m not in (None, False):
                c3 = m
                runner.log(f"  Objektivform: c3 = {c3:.3f}")
        w = CS.local_frame_wcs(wc, box, shape, c3 if c3 is not None else 0.0)
        hh = hdr.copy()
        for k in [k for k in hh.keys() if re.match(r"^(CTYPE|CRVAL|CRPIX|CDELT|CD\d_|PC\d_|PV\d_|[AB]P?_)", k)]:
            del hh[k]
        hh.update(w.to_header(relax=True))
        p = os.path.join(solved, name + ".fit")
        write_fits(p, data, hh)
        runner.log(f"  {name}: Bildmitte gelöst ({scale:.1f}″/px)")
        out.append(p)
    shutil.rmtree(src, ignore_errors=True)
    shutil.rmtree(conv, ignore_errors=True)
    return out


# =============================================================================
# fast solving for the automatic import
# =============================================================================

def solve_center(runner: SirilRunner, path, focal_mm=None, pixel_um=None):
    """Load a single image and solve it blind. -> (RA, Dec) of the image centre or None."""
    if isinstance(runner, DryRunner):
        return None
    runner.run(C.load(path))
    runner.run(C.platesolve_blind(order=1, focal_mm=focal_mm, pixel_um=pixel_um), os.path.basename(path))
    hdr = runner.header() or ""
    vals = {}
    for key in ("CRVAL1", "CRVAL2", "CRPIX1", "CRPIX2", "NAXIS1", "NAXIS2"):
        m = re.search(rf"^{key}\s*=\s*([-+0-9.Ee]+)", hdr, re.M)
        if m:
            vals[key] = float(m.group(1))
    if "CRVAL1" not in vals:
        return None
    try:
        from astropy.io.fits import Header
        from astropy.wcs import WCS
        w = WCS(Header.fromstring(hdr, sep="\n"), naxis=2)
        ra, dec = w.all_pix2world([vals.get("NAXIS1", 2) / 2], [vals.get("NAXIS2", 2) / 2], 0)
        return float(ra[0]), float(dec[0])
    except Exception:  # noqa: BLE001
        return vals["CRVAL1"], vals["CRVAL2"]
