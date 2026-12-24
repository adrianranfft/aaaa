"""
Siril interface: runs the steps of a panel with Siril.

All Siril commands go through SirilRunner.run(); the commands themselves come from
siril_cmds (testable). With DryRunner the complete procedure can be run without Siril
(check the command list).
"""

from __future__ import annotations

from contextlib import contextmanager
import tempfile
import glob
from pathlib import Path
import re
import json
import os
import shutil
import threading
import time

import numpy as np

from dataclasses import asdict

from aaaa_common import siril_cmds as C, ghs
from aaaa_common.i18n import _
from aaaa_common.project import inspect_master
from aaaa_common.wcs_transfer import WCS_KEY, wcs_cards
from aaaa_common.project import Project, Panel, list_images, input_kind, STEP_IDS, step_title
from aaaa_common.imgops import (is_dummy, read_fits, as_cube, autocrop_box, crop_fits, linear_factors, apply_factors,
                     sky_mask_auto, sample_points, save_mask, load_mask, mask_array,
                     apply_channel as _apply_channel)

FITS_GLOB = ("*.fit", "*.fits", "*.fts")


def osc_filter_names():
    """Read Siril's local OSC catalog, excluding camera low-pass filters."""
    base = os.getenv("LOCALAPPDATA" if os.name == "nt" else "XDG_DATA_HOME")
    root = Path(base) if base else Path.home() / ".local" / "share"
    names = set()
    for path in (root / "siril-spcc-database" / "osc_filters").glob("*.json"):
        try:
            records = json.loads(path.read_bytes())
        except (OSError, ValueError):
            continue
        if isinstance(records, list):
            for record in records:
                if isinstance(record, dict) and record.get("type") == "OSC_FILTER":
                    name = record.get("name")
                    if isinstance(name, str) and name.strip():
                        names.add(name)
    return sorted(names, key=str.casefold)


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
            if callable(what):
                what = what()
            self.log(f"  {what} ({time.time() - t0:.0f} s)")

    def set_bgsamples(self, points):
        """Sample points for subsky -existing (sirilpy, Siril >= 1.4)."""
        self.log(_('  siril> set_bgsamples ({a} Punkte)', a=len(points)))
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

def solve_boxes(width, height):
    """FITS array coordinates, ordered from full frame to offset squares."""
    yield (0, 0, width, height)
    short = min(width, height)
    for frac in (0.70, 0.47):
        size = max(1, round(short * frac))
        x, y = (width - size) // 2, (height - size) // 2
        yield (x, y, size, size)
    for dx, dy in ((0, 1), (-1, 0), (1, 0), (0, -1)):
        yield (x + dx * x, y + dy * y, size, size)


def solve_stack(runner, src, out, command):
    """Solve working copies. Replace only the astrometric metadata of the full image."""
    from astropy.io import fits

    if isinstance(runner, DryRunner):
        runner.run(C.load(src))
        runner.run(command)
        runner.run(C.save(out))
        return dict(file=find_output(out))

    header = fits.getheader(src)
    width, height = header["NAXIS1"], header["NAXIS2"]
    for key in list(header):
        if WCS_KEY.match(key) or key in ("CHECKSUM", "DATASUM"):
            del header[key]
    attempts = []
    with tempfile.TemporaryDirectory(dir=os.path.dirname(out)) as work:
        for box in dict.fromkeys(solve_boxes(width, height)):
            if runner.cancel.is_set():
                raise Cancelled()
            x, y, w, h = box
            runner.log(f"  FITS: {w} × {h}, x={x}, y={y}")
            attempt = dict(box=box)
            attempts.append(attempt)
            path = os.path.join(work, f"field_{len(attempts)}.fit")
            with fits.open(src, memmap=False) as hdus:
                fits.writeto(path, hdus[0].data[..., y:y+h, x:x+w], header.copy())
            runner.run(C.load(path))
            try:
                runner.run(command)
            except Cancelled:
                raise
            except Exception as exc:
                attempt["error"] = str(exc)
                runner.log(str(exc))
                continue
            solved = path[:-4] + "_solved"
            runner.run(C.save(solved))
            result = find_output(solved)
            if not result or not inspect_master(result):
                attempt["error"] = "WCS"
                continue
            wh = fits.getheader(result)
            if (wh["NAXIS1"], wh["NAXIS2"]) != (w, h) or (
                    wh.get("ROWORDER", "BOTTOM-UP") != header.get("ROWORDER", "BOTTOM-UP")):
                attempt["error"] = "geometry"
                continue
            target = os.path.join(work, "full.fit")
            shutil.copyfile(src, target)
            with fits.open(target, mode="update", do_not_scale_image_data=True) as hdus:
                dest = hdus[0].header
                for key in list(dest):
                    if WCS_KEY.match(key):
                        del dest[key]
                for key, value, comment in wcs_cards(wh):
                    dest[key] = (value, comment)
                dest["CRPIX1"] += x
                dest["CRPIX2"] += y
                dest["PLTSOLVD"] = True
            if inspect_master(target):
                os.replace(target, out + ".fit")
                return dict(file=out + ".fit", attempts=attempts)
            attempt["error"] = "full WCS"
    if runner.cancel.is_set():
        raise Cancelled()
    raise RuntimeError(_("Keine gültige Himmelslösung nach {n} Versuchen.", n=len(attempts))
                       + " " + json.dumps(attempts, ensure_ascii=False))


class PanelPipeline:
    """Runs the steps of a panel. Steps via stable IDs (convert, calibrate, …)."""

    def __init__(self, runner: SirilRunner, project: Project, profile_store=None):
        self.r = runner
        self.p = project
        self.store = profile_store
        self.log = runner.log

    # ------------------------------------------------------------ helpers
    def _start(self, panel, sid):
        # Windows locks Siril's working directory even after a failed command.
        if any(os.path.isdir(self.p.step_dir(panel, step)) for step in self.p.later_steps(panel, sid)):
            self.r.run(C.cd(self.p.root))
        self.p.invalidate_from(panel, sid)
        d = self.p.step_dir(panel, sid)
        os.makedirs(d, exist_ok=True)
        return d

    def _m(self, panel, sid):
        m = self.p.marker(panel, sid).get("params", {})
        need = {"calibrate": "seq", "register": "seq", "stack": "file", "solve": "file"}.get(sid)
        if need and need not in m:
            raise RuntimeError(_('{a}: Ergebnis von {b} unvollständig – bitte ab {c} neu ausführen', a=panel.id, b=step_title(sid), c=step_title(sid)))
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
        if panel.master_path:
            return panel.master_path
        raise RuntimeError(_('{a}: kein Stack vorhanden – bitte ab {b} ausführen', a=panel.id, b=step_title('stack')))

    # ------------------------------------------------------------ 100 convert
    def convert(self, panel: Panel):
        d = self._start(panel, "convert")
        seqs = []
        for i, fol in enumerate(panel.folders, start=1):
            base = f"f{i}_"
            n = len(list_images(fol.path))
            self.log(_('{a} · 100: Ordner {b}: {c} Bilder ({d}) – {e}', a=panel.id, b=i, c=n, d=input_kind(fol.path), e=fol.path))
            self.r.run(C.cd(fol.path))
            self.r.run(C.convert(base, d), lambda: _('konvertiert {a}', a=n))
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
                           lambda: _('kalibriert {a}', a=s['seq']) + (_(" mit {name}", name=cs.name) if cs else "")
                           + (_(" (CFA für Drizzle)") if drizzle else ""))
                move_seq(src, d, "pp_" + s["seq"])
                outs.append("pp_" + s["seq"])
            else:
                if cs and not panel.tiff_linear:
                    self.log(_('  {a}: entwickelte TIFFs – Kalibrierung übersprungen', a=s['seq']))
                move_seq(src, d, s["seq"])
                outs.append(s["seq"])
        self.r.run(C.cd(d))
        if len(outs) > 1:
            self.r.run(C.merge(outs, "light_"), lambda: _('{a} Ordner zusammengeführt', a=len(outs)))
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
            raise RuntimeError(_('{a}: Objektivprofil {b} nicht gefunden', a=panel.id, b=panel.profile or '–'))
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
            self.r.run(C.register(seq, two_pass=True, **common), lambda: _('Transformationen (bestes Referenzbild)'))
            self.r.run(C.seqapplyreg(seq, st.reg_interp, "r_", drz), lambda: _('registrierte Bilder ausgegeben'))
            done = bool(seq_files(src, "r_" + seq)) or isinstance(self.r, DryRunner)
            if not done:
                self.log(_('  „Bestes Bild“ lieferte keine Bilder – Rückfall auf das mittlere Bild'))
                ref = mid
            ref = "auto" if done else ref
        if not done:
            self.r.run(C.setref(seq, ref))
            self.r.run(C.register(seq, drizzle=drz, **common), lambda: _('registriert') + (" (Drizzle)" if drz else ""))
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
                           True, st.stack_rgb_equal, st.stack_best_pct, weight=st.stack_weight), lambda: _('gestackt'))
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
        src = panel.master_path or self._m(panel, "stack")["file"]
        d = self._start(panel, "solve")
        out = os.path.join(d, f"{panel.id}_solved")
        f_mm, px = self.scale_hint(panel)
        command = C.platesolve_blind(order=st.solve_order_stack, focal_mm=f_mm, pixel_um=px)
        self.p.mark_done(panel, "solve", solve_stack(self.r, src, out, command))

    # ------------------------------------------------------------ 550 background (mild, per panel)
    def background(self, panel: Panel, params=None, out_path=None):
        """Also for the preview: with params/out_path no step is marked."""
        bp = params or self.p.bg_params(panel)
        if params is not None or panel.master_wcs:
            src = self.latest_image(panel, "background")
        else:
            src = self._m(panel, "solve")["file"]
        preview = out_path is not None
        if not preview:
            d = self._start(panel, "background")
            out_path = os.path.join(d, f"{panel.id}_bg")
        self.r.run(C.load(src))
        used_mask = False
        if bp.method == "graxpert":
            if panel.sky_mask != "none":
                self.log(_('  Hinweis: GraXpert nutzt keine Himmelsmaske – bei Vordergrund im Bild Ergebnis prüfen'))
            self.r.run(C.graxpert_bge(bp.gx_smoothing, bp.correction), lambda: _('Hintergrund (GraXpert)'))
        else:
            pts = self.sky_samples(panel, src, bp) if (bp.use_mask and panel.sky_mask != "none") else None
            if pts:
                try:
                    self.r.set_bgsamples(pts)
                    used_mask = True
                except Exception as e:  # noqa: BLE001
                    self.log(_('  Stützpunkte setzen nicht möglich ({a}) – Siril wählt sie selbst', a=e))
            self.r.run(C.subsky(bp.method, bp.degree, bp.samples, bp.tolerance, bp.smooth, bp.dither,
                                existing=used_mask),
                       lambda: _('Hintergrund ({a}{b})', a='RBF' if bp.method == 'rbf' else _('Polynom {degree}', degree=bp.degree), b=_(', nur Himmel') if used_mask else ''))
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
        self.log(_('  Himmelsmaske ({a}): {b:.0%} Himmel, {c} Stützpunkte', a=mk.get('source', 'auto'), b=frac, c=len(pts)))
        return pts if len(pts) >= 6 else None

    # ------------------------------------------------------------ 600 color (SPCC)
    def color(self, panel: Panel):
        st = self.p.settings
        d = self._start(panel, "color")
        out = os.path.join(d, f"{panel.id}_color")
        if panel.mode == "foreground":
            srcp = self.p.color_source(panel)
            if srcp is None or self.p.step_state(srcp, "color") != "done":
                raise RuntimeError(_('{a}: Farbfaktoren fehlen – zuerst {b} für das passende Himmel-Panel ausführen', a=panel.id, b=step_title('color')) + (f" ({srcp.id})" if srcp else ""))
            factors = self._m(srcp, "color").get("factors")
            src = self._m(panel, "stack")["file"]
            if factors and not is_dummy(src):
                apply_factors(src, out + ".fit", factors)
            else:
                shutil.copy2(src, out + ".fit")
            self.log(_('  Farbfaktoren von {a} übernommen: ', a=srcp.id) +
                     (", ".join(f"{a:.3f}" for a, _b in factors) if factors else "–"))
            self.p.mark_done(panel, "color", dict(file=out + ".fit", factors=factors, source=srcp.id))
            return
        src = self.latest_image(panel, "color")
        cam, flt = self._equipment(panel)
        sensor = cam.spcc_sensor if cam else ""
        lpf = cam.spcc_lpf if cam else ""
        oscf = flt.spcc_filter if flt else ""
        if not sensor:
            self.log(_('  Hinweis: kein SPCC-Sensor bei der Kamera eingetragen – Siril nutzt seine Voreinstellung'))
        self.r.run(C.load(src))
        self.r.run(C.spcc(sensor, oscf, lpf, st.spcc_catalog, st.spcc_whiteref), lambda: _('Farbkalibrierung (SPCC)'))
        self.r.run(C.save(out))
        f = find_output(out)
        factors = None
        if f and not is_dummy(f) and not is_dummy(src):
            b, _h = read_fits(src)
            a, _h2 = read_fits(f)
            factors = linear_factors(b, a)
            self.log(_('  Farbfaktoren (für Vordergrund): ') + ", ".join(f"{x:.3f}" for x, _y in factors))
        self.p.mark_done(panel, "color", dict(file=f, factors=factors, sensor=sensor, filter=oscf, lpf=lpf))

    # ------------------------------------------------------------ 700 export
    @staticmethod
    def _rgb_sky(panel):
        if panel.mode != "sky" or panel.channel != "rgb":
            return False
        if panel.master_path:
            from astropy.io import fits
            return fits.getheader(panel.master_path).get("NAXIS3") == 3
        return True

    def export(self, panel: Panel, stages=None, correction=None):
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
            if self._rgb_sky(panel):
                from tempfile import TemporaryDirectory
                from aaaa_common.imgops import write_fits
                from aaaa_common.overlap import display_copy

                with TemporaryDirectory(dir=d) as tmp:
                    display = os.path.join(tmp, "display.fit")
                    if not isinstance(self.r, DryRunner):
                        if correction:
                            display_copy(lin_fit, display, correction)
                        data, hdr = ghs.load_rgb(display if correction else lin_fit)
                        if stages is None:
                            stages = ghs.fit(ghs.sky_sample(data))
                        write_fits(display, ghs.apply_models(data, [stages], True), hdr)
                        del data
                        self.r.run(C.load(display))
                    self.log(_("GHS Luminanz: {n} Stufen", n=len(stages or [])))
                    self.r.run(C.savetif(base + "_stretch"))
            else:
                self.r.run(C.autostretch_unlinked())
                self.r.run(C.savetif(base + "_stretch"))
            files.append(base + "_stretch.tif")
        if panel.out_fit:
            files.append(lin_fit)
        self.p.mark_done(panel, "export", dict(files=files, src=src, linear_fit=lin_fit if panel.out_fit else "",
                                               ghs_stages=stages, correction=correction))
        if not panel.out_fit and "stars" not in panel.steps() and os.path.exists(lin_fit):
            os.remove(lin_fit)

    # ------------------------------------------------------------ 800 stars (StarNet)
    def stars(self, panel: Panel):
        st = self.p.settings
        src = self._m(panel, "export").get("src") or self.latest_image(panel, "export")
        d = self._start(panel, "stars")
        self.r.run(C.cd(d))
        self.r.run(C.load(src))
        self.r.run(C.starnet(st.starnet_stretch, st.starnet_upscale), lambda: _('Sterne getrennt (StarNet)'))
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
            self.r.run(C.cd(self.p.root))
            freed = self.p.delete_intermediate(panel, sid)
            self.log(_('  {a} gelöscht ({b:.1f} GB frei)', a=step_title(sid), b=freed / 1000000000.0))

    # ------------------------------------------------------------ procedure
    def run_batch(self, panels, plans, control=None):
        """Complete shared export inputs before deriving the panorama curve."""
        shared = [p for p in panels if p.out_tif_stretched and "export" in plans[p.id]["steps"]
                  and self._rgb_sky(p)]
        pending = []
        for i, panel in enumerate(panels):
            self.r.progress(f"{panel.id} · {panel.name}", i / len(panels))
            steps = plans[panel.id]["steps"]
            if len(shared) > 1 and panel in shared:
                split = steps.index("export")
                pending.append((panel, steps[split:]))
                steps = steps[:split]
            if steps:
                self.run_steps(panel, steps, control)
        if pending:
            self.log(_("Gemeinsamer RGB-Stretch für {ids}", ids=", ".join(p.id for p in shared)))
            def sources():
                for p in shared:
                    if self.r.cancel.is_set():
                        raise Cancelled()
                    yield self.latest_image(p, "export")

            stages = [] if isinstance(self.r, DryRunner) else ghs.panorama_ghs(sources())
            from aaaa_common.overlap import balance
            corrections = {} if isinstance(self.r, DryRunner) else balance(sources())
            for index, (panel, steps) in enumerate(pending):
                self.run_steps(panel, steps, control, stages=stages, correction=corrections.get(index))

    def run_steps(self, panel: Panel, steps=None, control=None, stages=None, correction=None):
        steps = steps or panel.steps()
        fn = {"convert": self.convert, "calibrate": self.calibrate,
              "register": lambda p: self.register(p, control), "stack": self.stack,
              "solve": self.solve, "background": self.background, "color": self.color,
              "export": lambda p: self.export(p, stages, correction), "stars": self.stars}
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
    pipe.r.run(C.platesolve_blind(order=3, focal_mm=f_mm, pixel_um=px), lambda: _('Kontroll-Solve'))
    pipe.r.run(C.save(out))
    path = find_output(out)
    if not path or os.path.getsize(path) == 0:
        return {}
    lum, hdr = luminance_from_fits(path)
    st = detect_stars(lum, max_stars=3000)
    res = compare(WCS(hdr, naxis=2), prof["_wcs"], st["x"], st["y"])
    lim = pipe.p.settings.control_max_px
    ok = res["max_px"] <= lim
    pipe.log(_('  Kontrolle Bild {a}: Abweichung zum Profil im Himmel max {b:.2f} px, RMS {c:.2f} px – {d}', a=mid, b=res['max_px'], c=res['rms_px'], d='ok' if ok else _('ZU GROSS (Fokus/Profil prüfen)')))
    res["ok"] = ok
    return res


# =============================================================================
# lens profile: prepare and solve images (tool A)
# =============================================================================

@contextmanager
def profile_workspace(runner, root, keep=False):
    """Own only this run's files, including on cancellation."""
    from aaaa_common.i18n import _

    try:
        previous = runner.siril.get_siril_wd() or root
    except Exception:
        previous = root
    work = tempfile.mkdtemp(prefix="dddd-", dir=root)
    try:
        yield work
    finally:
        try:
            # Cleanup must still run when the worker cancellation event is set.
            SirilRunner(runner.siril, runner.log).run(C.cd(previous))
        except Exception as exc:
            runner.log(_("Siril-Arbeitsordner konnte nicht wiederhergestellt werden: {error}", error=exc))
        if keep:
            runner.log(_("Temporäre Dateien behalten in {path}", path=work))
        else:
            try:
                shutil.rmtree(work)
            except OSError as exc:
                runner.log(_("Arbeitsordner konnte nicht entfernt werden: {path} ({error})", path=work, error=exc))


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
    runner.run(C.convert("img_", conv, debayer=True), lambda: _('{a} Bilder konvertiert', a=len(files)))
    out = []
    for i, f in enumerate(files, start=1):
        fr = next(iter(seq_files(conv, "img_")[i - 1:i]), None)
        if fr is None:
            runner.log(_('  {a}: nicht konvertiert', a=os.path.basename(f)))
            continue
        target = os.path.join(solved, os.path.splitext(os.path.basename(f))[0])
        try:
            runner.run(C.load(fr))
            runner.run(C.platesolve_blind(order=order, focal_mm=focal_mm, pixel_um=pixel_um),
                       lambda: _('{a} gelöst', a=os.path.basename(f)))
            runner.run(C.save(target))
            p = find_output(target)
            if p:
                out.append(p)
        except Cancelled:
            raise
        except Exception as e:  # single image not solvable -> continue
            runner.log(_('  {a}: Solving fehlgeschlagen ({b})', a=os.path.basename(f), b=e))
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
    runner.run(C.convert("img_", conv, debayer=True), lambda: _('{a} Bilder konvertiert', a=len(files)))
    out, c3, scale = [], None, scale_hint
    for i, f in enumerate(files, start=1):
        fr = next(iter(seq_files(conv, "img_")[i - 1:i]), None)
        name = os.path.splitext(os.path.basename(f))[0]
        if fr is None:
            runner.log(_('  {a}: nicht konvertiert', a=name))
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
            runner.log(_('  {a}: Bildmitte nicht gelöst – übersprungen', a=name))
            continue
        scale = CS.scale_of(CS.centre_solution(wc, box[0], box[1], shape)[1])
        if c3 is None:
            m = CS.solve_test_crop(runner, lum_b, wc, box, shape, crops, f"{i:04d}", date, scale, runner.log)
            if m not in (None, False):
                c3 = m
                runner.log(_('  Objektivform: c3 = {a:.3f}', a=c3))
        w = CS.local_frame_wcs(wc, box, shape, c3 if c3 is not None else 0.0)
        hh = hdr.copy()
        for k in [k for k in hh.keys() if re.match(r"^(CTYPE|CRVAL|CRPIX|CDELT|CD\d_|PC\d_|PV\d_|[AB]P?_)", k)]:
            del hh[k]
        hh.update(w.to_header(relax=True))
        p = os.path.join(solved, name + ".fit")
        write_fits(p, data, hh)
        runner.log(_('  {a}: Bildmitte gelöst ({b:.1f}″/px)', a=name, b=scale))
        out.append(p)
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
