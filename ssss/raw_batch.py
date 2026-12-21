"""
SSSS batch pipeline: meteor detection directly from a folder of camera RAW files.

The series is processed in batches (default 40 frames, 4 frames overlap). Per batch Siril converts the
RAW files with debayer and registers them against ONE common reference frame of the whole series
(it is linked as image 1 into every batch), SSSS detects trails against the batch median, stores a
difference crop per trail and deletes the batch's FITS. Only one batch is on disk at a time.
State is kept in work/state.json so that a cancelled run can be resumed.

All Siril calls go through a SirilRunner (siril_adapter); without Siril the DryRunner is used.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import time
from dataclasses import asdict

from aaaa_common import siril_cmds as C
from aaaa_common.project import RAW_EXT
from aaaa_common.siril_adapter import Cancelled
from ssss import meteors as M

SEQ = "b_"
MIN_BATCH = 5
STATE_VERSION = 1


class StateMismatch(Exception):
    """A work folder exists for different input files or parameters."""


class BatchFailed(Exception):
    pass


# =============================================================================
# input
# =============================================================================

def list_raw(folder):
    return sorted(os.path.join(folder, f) for f in os.listdir(folder)
                  if os.path.splitext(f)[1].lower() in RAW_EXT and os.path.isfile(os.path.join(folder, f)))


def scan(folder, log=print):
    """
    RAW files of the folder, sorted by capture time (EXIF), then name.
    -> (files, groups) with groups = {(model, width, height): count}
    """
    from aaaa_common.exif import camera_info, read_exif
    files = list_raw(folder)
    info, groups = [], {}
    for f in files:
        ci = camera_info(f)
        key = (ci.get("model", ""), int(ci.get("width", 0)), int(ci.get("height", 0)))
        groups[key] = groups.get(key, 0) + 1
        info.append((read_exif(f).get("date", ""), os.path.basename(f), f))
    info.sort()
    return [f for _d, _n, f in info], groups


def describe_groups(groups):
    return "; ".join(f"{m or '?'} {w}×{h}: {n} Dateien" for (m, w, h), n in sorted(groups.items()))


def plan_batches(n, size=40, overlap=4, min_size=MIN_BATCH):
    """Owned ranges of `size` frames, loaded with `overlap` neighbours on each side; a short last batch is
    merged into the previous one. -> list of dict(index, own=(a, b), load=(a, b))"""
    size = max(1, int(size))
    owns = [[a, min(n, a + size)] for a in range(0, n, size)]
    if len(owns) > 1 and owns[-1][1] - owns[-1][0] < min_size:
        last = owns.pop()
        owns[-1][1] = last[1]
    return [dict(index=i, own=(a, b), load=(max(0, a - overlap), min(n, b + overlap)))
            for i, (a, b) in enumerate(owns)]


# =============================================================================
# conversion bookkeeping
# =============================================================================

_link = M.link_or_copy


def read_conversion(conv_dir, seq=SEQ):
    """Siril's <seq>conversion.txt: 'source' -> 'dir/<seq>00001.fit'. -> {image number: source basename}"""
    out = {}
    path = os.path.join(conv_dir, f"{seq}conversion.txt")
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = re.match(r"\s*'(.+)'\s*->\s*'(.+)'", line)
                if not m:
                    continue
                n = re.search(r"(\d+)\.\w+$", m.group(2))
                if n:
                    out[int(n.group(1))] = os.path.basename(m.group(1).replace("\\", "/"))
    except OSError:
        pass
    return out


# =============================================================================
# batch run
# =============================================================================

class BatchRun:
    def __init__(self, runner, folder, out_dir, p: M.Params | None = None, size=40, overlap=4,
                 ref_index=None, log=print, progress=None, files=None, register=False, workers=1, prefetch=False,
                 mem_budget=None, level="normal"):
        """register=False (fixed tripod, default): frames stay in camera geometry, the batch median removes the
        moving stars and keeps the foreground. register=True: registration on one common reference frame.
        workers: processes for median/FWHM/detection (0 = auto, 1 = sequential). prefetch: Siril converts the
        next batch while the current one is detected (two batch folders on disk at a time).
        mem_budget: share of the free memory for parallel work (default ssss.parallel.DEFAULT_BUDGET); each phase
        runs only as many tasks at once as fit.
        level: strictness of the classification (change ssss-strictness-levels); it only affects the
        classification of the stored trails, so it is not part of the run fingerprint either.
        None of these changes the results, so none is part of the run fingerprint."""
        from ssss import parallel as P
        self.mem_budget = P.DEFAULT_BUDGET if mem_budget is None else float(mem_budget)
        self.mem = P.MemWatch()
        self.level = level
        self.r = runner
        self.workers = int(workers)
        self.prefetch = bool(prefetch)
        self.pool = None
        self.register = bool(register)
        self.folder = folder
        self.out_dir = out_dir
        self.work = os.path.join(out_dir, "work")
        self.crop_dir = os.path.join(self.work, "crops")
        self.preview_dir = os.path.join(self.work, "previews")
        self.state_path = os.path.join(self.work, "state.json")
        self.p = p or M.Params()
        self.size, self.overlap = int(size), int(overlap)
        self.log = log
        self.progress = progress or (lambda msg, frac: None)
        self.files = files
        self.groups = None
        self.ref_index = ref_index
        self.state = None

    # ------------------------------------------------------------ state
    def _inputs(self):
        if self.files is None:
            self.files, self.groups = scan(self.folder, self.log)
        if not self.register:
            self.ref_index = -1                       # no common reference frame without registration
        elif self.ref_index is None and len(self.files) >= 3 and not (self.groups and len(self.groups) > 1):
            self.ref_index = self._pick_reference()
        elif self.ref_index is None:
            self.ref_index = len(self.files) // 2
        return self.files

    def source(self, frame):
        """RAW file of a frame number."""
        return self.files[frame] if self.files and 0 <= frame < len(self.files) else None

    def _pick_reference(self, n_candidates=12):
        """Common reference frame: most stars among candidates from the middle half (cached)."""
        import numpy as np
        from aaaa_common.imgops import read_fits, luminance
        from aaaa_common.stars import detect_stars
        files = self.files
        n = len(files)
        mid = n // 2
        names = [os.path.basename(f) for f in files]
        cache = os.path.join(self.out_dir, "reference.json")      # outside work/: survives a restart
        try:
            with open(cache, encoding="utf-8") as fh:
                d = json.load(fh)
            if d.get("inputs") == names:
                self.log(f"Referenzbild (gespeichert): {names[d['index']]} – {d.get('stars', '?')} Sterne")
                return int(d["index"])
        except (OSError, ValueError, KeyError, IndexError):
            pass
        lo, hi = n // 4, max(n // 4 + 1, (3 * n) // 4)
        cand = sorted({int(round(x)) for x in np.linspace(lo, hi - 1, min(n_candidates, hi - lo))})
        pdir = os.path.join(self.work, "refpick")
        M.fresh_dir(pdir)
        in_dir, conv = os.path.join(pdir, "in"), os.path.join(pdir, "conv")
        os.makedirs(in_dir, exist_ok=True)
        names_in = {}
        for k, i in enumerate(cand, start=1):
            nm = f"{k:04d}_{names[i]}"
            _link(files[i], os.path.join(in_dir, nm))
            names_in[nm] = i
        self.log(f"Referenzbild: zähle Sterne in {len(cand)} Kandidaten …")
        counts = {}
        try:
            self.r.run(C.cd(in_dir))
            self.r.run(C.convert(SEQ, conv, debayer=True), f"Kandidaten konvertiert ({len(cand)})")
            conv_map = read_conversion(conv) or {k + 1: nm for k, nm in enumerate(sorted(names_in))}
            for num, nm in conv_map.items():
                i = names_in.get(nm)
                path = os.path.join(conv, f"{SEQ}{num:05d}.fit")
                if i is None:
                    continue
                try:
                    lum = luminance(read_fits(path)[0])
                    h, w = (lum.shape[0] // 2) * 2, (lum.shape[1] // 2) * 2
                    small = lum[:h, :w].reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3))
                    counts[i] = len(detect_stars(small, snr=8.0)["x"])
                except Exception:  # noqa: BLE001 – unreadable candidate counts as 0 stars
                    counts[i] = 0
        except Cancelled:
            raise
        except Exception as ex:  # noqa: BLE001
            self.log(f"Referenzbild: Kandidaten nicht auswertbar ({ex})")
        finally:
            shutil.rmtree(pdir, ignore_errors=True)
        self.log("  Sterne: " + ", ".join(f"{names[i]} {c}" for i, c in sorted(counts.items())))
        if not counts or max(counts.values()) <= 0:
            self.log(f"Referenzbild: keine Sterne gezählt – mittleres Bild {names[mid]}")
            return mid
        best = max(counts, key=lambda i: (counts[i], -abs(i - mid)))
        self.log(f"Referenzbild: {names[best]} ({counts[best]} Sterne)")
        os.makedirs(self.out_dir, exist_ok=True)
        with open(cache, "w", encoding="utf-8") as fh:
            json.dump(dict(inputs=names, index=best, stars=counts[best]), fh)
        return best

    def fingerprint(self):
        files = self._inputs()
        st = [(os.path.basename(f), os.path.getsize(f), int(os.path.getmtime(f))) for f in files]
        return dict(version=STATE_VERSION, inputs=st, size=self.size, overlap=self.overlap,
                    ref=self.ref_index, register=self.register, params=asdict(self.p))

    def _load(self):
        try:
            with open(self.state_path, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return None

    def _save(self):
        os.makedirs(self.work, exist_ok=True)
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.state, fh)
        os.replace(tmp, self.state_path)

    def status(self):
        """-> ("new"|"resume"|"mismatch", finished batches, all batches)"""
        fp = self.fingerprint()
        n = len(plan_batches(len(self.files), self.size, self.overlap))
        st = self._load()
        if st is None:
            return "new", 0, n
        if st.get("fingerprint") != json.loads(json.dumps(fp)):
            return "mismatch", 0, n
        done = sum(1 for b in st.get("batches", {}).values() if b.get("status") == "done")
        return "resume", done, n

    # ------------------------------------------------------------ run
    def run(self, restart=False):
        """-> (trails classified, (H, W), state dict). Raises StateMismatch / RuntimeError / Cancelled."""
        files = self._inputs()
        if self.groups is not None and len(self.groups) > 1:
            raise RuntimeError("Gemischte Kameras oder Bildgrößen – bitte getrennt auswerten: "
                               + describe_groups(self.groups))
        if len(files) < 3:
            raise RuntimeError(f"Zu wenige RAW-Dateien ({len(files)}).")
        kind, _d, _n = self.status()
        if kind == "mismatch" and not restart:
            raise StateMismatch("Arbeitsordner gehört zu anderen Dateien oder Einstellungen")
        if restart or kind == "mismatch":
            shutil.rmtree(self.work, ignore_errors=True)
        fp = json.loads(json.dumps(self.fingerprint()))
        self.state = self._load() if kind == "resume" and not restart else None
        if self.state is None:
            self.state = dict(fingerprint=fp, batches={}, shape=None)
            self._save()
        batches = plan_batches(len(files), self.size, self.overlap)
        self.log(f"{len(files)} RAW-Dateien, {len(batches)} Batches à {self.size} (+{self.overlap} Überlappung), "
                 + (f"registriert auf {os.path.basename(files[self.ref_index])}" if self.register
                    else "ohne Registrierung (festes Stativ)"))
        from ssss import parallel as P
        n = P.worker_count(self.workers, budget=self.mem_budget)
        self.pool = P.make_pool(n, self.log) if n > 1 else None
        self._n_workers = n if self.pool is not None else 1
        self.log(f"Kerne: {n if self.pool is not None else 1} Worker-Prozess(e)"
                 + (f", Speicherbudget {round(self.mem_budget * 100)} % des freien RAM" if self.pool is not None else "")
                 + (", nächster Batch wird vorab konvertiert" if self.prefetch else ""))
        todo = [b for b in batches if self.state["batches"].get(str(b["index"]), {}).get("status") != "done"]
        for b in batches:
            if b not in todo:
                self.log(f"Batch {b['index'] + 1}/{len(batches)}: bereits fertig")
        ahead = {}                              # batch index -> conversion result or BatchFailed (prefetch)
        try:
            for i, b in enumerate(todo):
                key = str(b["index"])
                self.progress(f"Batch {b['index'] + 1}/{len(batches)}", b["index"] / len(batches))
                nxt = todo[i + 1] if self.prefetch and i + 1 < len(todo) else None
                self._batch_start = time.monotonic()
                try:
                    cv = ahead.pop(b["index"], None)
                    if isinstance(cv, Exception):
                        raise cv
                    cv = cv or self._convert(b, len(batches))
                    self._detect_batch(b, len(batches), cv, nxt, ahead)
                except BatchFailed as e:
                    self.log(f"Batch {b['index'] + 1}: fehlgeschlagen – {e}")
                    self.state["batches"][key] = dict(status="failed", reason=str(e))
                    self._save()
                    shutil.rmtree(self._bdir(b), ignore_errors=True)
        finally:
            P.shutdown(self.pool)
            self.pool = None
            for b in todo:                      # a batch converted ahead but not detected is redone next time
                if self.state["batches"].get(str(b["index"]), {}).get("status") != "done" and b["index"] in ahead:
                    shutil.rmtree(self._bdir(b), ignore_errors=True)
        failed = [int(k) + 1 for k, v in self.state["batches"].items() if v.get("status") == "failed"]
        if failed:
            self.log(f"Fehlgeschlagene Batches: {', '.join(map(str, sorted(failed)))} – erneut starten, "
                     "um nur diese zu wiederholen")
        return self.trails(), tuple(self.state["shape"] or (0, 0)), self.state

    def stored_run(self):
        """(image shape, classification parameters) of the stored run, for re-classifying an opened project
        (change ssss-strictness-levels). -> (shape or None, Params)"""
        if self.state is None:
            self.state = self._load()
        if not self.state or not self.state.get("shape"):
            return None, self.p
        return tuple(self.state["shape"]), self.classify_params()

    def classify_params(self):
        """Detection parameters with the run's median star FWHM, as used for the classification."""
        from dataclasses import replace
        import numpy as np
        fw = [v["fwhm"] for v in self.state["batches"].values() if v.get("fwhm")]
        return replace(self.p, fwhm=self.p.fwhm or (float(np.median(fw)) if fw else 0.0))

    def trails(self, wcs=None):
        out = []
        for v in self.state["batches"].values():
            for d in v.get("trails", []):
                t = M.Trail(**d)
                for key, d in (("crop", self.crop_dir), ("preview", self.preview_dir)):
                    if t.extra.get(key) and not os.path.isabs(t.extra[key]):
                        t.extra[key] = os.path.join(d, t.extra[key])
                out.append(t)
        if self.state.get("shape"):
            M.finish(out, tuple(self.state["shape"]), self.classify_params(), wcs, level=self.level)
        return out

    def patterns(self):
        """Star patterns of all detected frames (ssss.solve_plan). -> {frame: dict(time, n, x, y)}"""
        out = {}
        for v in (self.state or {}).get("batches", {}).values():
            for k, pat in (v.get("patterns") or {}).items():
                out[int(k)] = pat
        return out

    def _bdir(self, b):
        return os.path.join(self.work, f"batch_{b['index'] + 1:03d}")

    def _batch(self, b, nb):
        """Convert and detect one batch (sequential path, kept for callers and tests)."""
        self._batch_start = time.monotonic()
        self._detect_batch(b, nb, self._convert(b, nb))

    def _convert(self, b, nb):
        """Link the batch RAWs, convert (and register) with Siril. -> dict(frames, conv, ref_raw, bdir)"""
        t0 = time.monotonic()
        files = self.files
        bdir = self._bdir(b)
        M.fresh_dir(bdir)
        in_dir, conv = os.path.join(bdir, "in"), os.path.join(bdir, "conv")
        os.makedirs(in_dir, exist_ok=True)
        a, e = b["load"]
        ref_raw = files[self.ref_index] if self.register else files[(a + e) // 2]
        names = {}
        if self.register:
            # link names sort in Siril's order: reference first, then the batch frames
            names[f"0000_ref_{os.path.basename(ref_raw)}"] = None
            _link(ref_raw, os.path.join(in_dir, next(iter(names))))
        for i in range(a, e):
            nm = f"{i - a + 1:04d}_{os.path.basename(files[i])}"
            _link(files[i], os.path.join(in_dir, nm))
            names[nm] = i
        self.log(f"Batch {b['index'] + 1}/{nb}: Bilder {a + 1}–{e} (eigene {b['own'][0] + 1}–{b['own'][1]})")
        try:
            self.r.run(C.cd(in_dir))
            self.r.run(C.convert(SEQ, conv, debayer=True), f"konvertiert {len(names)}")
            self.r.run(C.cd(conv))
            # map Siril image numbers to frames (conversion.txt; without it: alphabetical order)
            conv_map = read_conversion(conv) or {k + 1: nm for k, nm in enumerate(sorted(names))}
            if self.register:
                ref_num = next((k for k, nm in conv_map.items() if nm.startswith("0000_ref_")), 1)
                self.r.run(C.setref(SEQ, ref_num))
                self.r.run(C.register(SEQ, prefix="r_"), "registriert")
        except Cancelled:
            raise
        except Exception as ex:  # noqa: BLE001 – a Siril error fails this batch only
            raise BatchFailed(f"Siril: {ex}") from ex
        if self.register:
            # converted frames are no longer needed once registered (saves about a third of the disk peak)
            for f in os.listdir(conv):
                if re.fullmatch(rf"{re.escape(SEQ)}\d+\.fits?", f):
                    os.remove(os.path.join(conv, f))
        shutil.rmtree(in_dir, ignore_errors=True)
        prefix = "r_" if self.register else ""
        frames = []
        for num, nm in sorted(conv_map.items()):
            gi = names.get(nm)
            path = os.path.join(conv, f"{prefix}{SEQ}{num:05d}.fit")
            if gi is None or not os.path.exists(path) or os.path.getsize(path) == 0:
                if gi is not None:
                    self.log(f"  {os.path.basename(files[gi])}: nicht registriert" if self.register
                             else f"  {os.path.basename(files[gi])}: nicht konvertiert")
                continue
            frames.append((gi, path))
        if len(frames) < 3:
            raise BatchFailed(f"nur {len(frames)} Bilder " + ("registriert" if self.register else "konvertiert"))
        return dict(frames=frames, conv=conv, ref_raw=ref_raw, bdir=bdir, secs=time.monotonic() - t0)

    def _convert_ahead(self, b, nb, ahead):
        """Thread body for prefetch: store the conversion result (or its exception) in ahead."""
        try:
            ahead[b["index"]] = self._convert(b, nb)
        except (BatchFailed, Cancelled) as e:
            ahead[b["index"]] = e
        except Exception as e:  # noqa: BLE001 – reported when that batch is due
            ahead[b["index"]] = BatchFailed(str(e))

    def _detect_batch(self, b, nb, cv, nxt=None, ahead=None):
        """Median, FWHM and detection of a converted batch; with nxt, Siril converts that batch meanwhile."""
        import threading
        self._times = dict(convert=cv.get("secs"))
        th = None
        if nxt is not None and ahead is not None:
            th = threading.Thread(target=self._convert_ahead, args=(nxt, nb, ahead), daemon=True)
            th.start()
        try:
            res = self._detect_converted(b, cv, nb)
        finally:
            if th is not None:
                th.join()
        if self.r.cancel.is_set():          # cancelled during detection or the conversion ahead: not done
            raise Cancelled()
        self._finish_batch(b, nb, *res)

    def _detect_converted(self, b, cv, nb):
        files, frames, conv, ref_raw, bdir = self.files, cv["frames"], cv["conv"], cv["ref_raw"], cv["bdir"]
        pool = self.pool
        self.mem.sample()
        t0 = time.monotonic()
        ref = M.median_reference([p for _g, p in frames], self.p.strip_rows, self.log, pool=pool,
                                 budget=self.mem_budget, mem=self.mem)
        p = self.p
        if not self.register and p.fwhm <= 0:
            # the median of unregistered frames has no stars: median FWHM of three single frames
            from dataclasses import replace
            import numpy as np
            from ssss import parallel as P
            picks = [frames[k][1] for k in sorted({0, len(frames) // 2, len(frames) - 1})]
            if pool is not None:
                k, note = P.slots(pool, P.task_bytes("fwhm", ref.shape), self.mem_budget)
                if note:
                    self.log(f"  FWHM: {note}")
                vals = []
                for fu in P.bounded(pool, P.fwhm_task, [(x,) for x in picks], k):
                    v, peak = fu.result()
                    vals.append(v)
                    self.mem.worker(peak)
                    self.mem.sample()
            else:
                vals = [P.fwhm(x) for x in picks]
            vals = [v for v in vals if v > 0]
            p = replace(p, fwhm=float(np.median(vals)) if vals else 0.0)
            self.log(f"Stern-FWHM: {p.fwhm:.2f} px (Median aus {len(vals)} Einzelbildern)")
        t1 = time.monotonic()
        ctx = M.prepare(ref, p, seq_path=os.path.join(conv, f"{SEQ}.seq") if self.register else None,
                        fits_path=frames[0][1], raw_path=ref_raw, log=self.log)
        own = [(g, p) for g, p in frames if b["own"][0] <= g < b["own"][1]]
        self._patterns = {}
        trails = M.detect_files([p for _g, p in own], ctx, frames=[g for g, _p in own],
                                names=[os.path.basename(files[g]) for g, _p in own], crop_dir=self.crop_dir,
                                log=self.log, cancel=self.r.cancel.is_set, preview_dir=self.preview_dir,
                                pool=pool, ctx_dir=os.path.join(bdir, "ctx"), budget=self.mem_budget, mem=self.mem,
                                patterns=self._patterns)
        if self.r.cancel.is_set():
            raise Cancelled()
        times = getattr(self, "_times", None) or {}
        times.update(median=t1 - t0, detect=time.monotonic() - t1)
        self._times = times
        return trails, ctx, frames, bdir

    def _finish_batch(self, b, nb, trails, ctx, frames, bdir):
        """Store the batch's trails as done and delete its folder."""
        if ctx.stats.get("width"):
            self.log(f"  {ctx.stats['width']} Kandidaten wegen zu großer Breite verworfen")
        for t in trails:
            for key in ("crop", "preview"):
                if t.extra.get(key):
                    t.extra[key] = os.path.basename(t.extra[key])
        self.state["shape"] = list(ctx.ref_lum.shape)
        M.release_context(ctx)                     # memory-mapped context files must be closed before rmtree
        self.state["batches"][str(b["index"])] = dict(
            status="done", trails=[asdict(t) for t in trails], fwhm=ctx.p.fwhm, scale=ctx.p.scale,
            registered=len(frames), owned=b["own"][1] - b["own"][0],
            patterns={str(k): v for k, v in (getattr(self, "_patterns", None) or {}).items()},
            times=self._batch_times(len(frames)))
        self._save()
        shutil.rmtree(bdir, ignore_errors=True)
        self.log(f"Batch {b['index'] + 1}/{nb}: {len(trails)} Spur(en), Zwischendateien gelöscht")
        self.log("  " + self.mem.report())

    def _batch_times(self, n_frames):
        """Wall-clock seconds of the finished batch: conversion (+ registration; with prefetch it ran while the
        previous batch was detected), median (+ FWHM), detection, total of this batch's step."""
        t = dict(getattr(self, "_times", None) or {})
        start = getattr(self, "_batch_start", None)
        rnd = lambda v: None if v is None else round(float(v), 2)     # noqa: E731
        return dict(convert=rnd(t.get("convert")), median=rnd(t.get("median")), detect=rnd(t.get("detect")),
                    total=rnd(time.monotonic() - start) if start is not None else None,
                    frames=int(n_frames), workers=getattr(self, "_n_workers", 1))

    def cleanup(self):
        """Delete the whole work folder (state, crops)."""
        shutil.rmtree(self.work, ignore_errors=True)
