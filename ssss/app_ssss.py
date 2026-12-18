"""
SSSS (Shooting Star Streak Scanner), standalone meteor tool: find meteors in the registered images of a panel, classify them,
select them and combine them into one meteor master per panel (registered form).
Input: PPPP project (panel) or a folder with registered FITS.
"""

from __future__ import annotations

import glob
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import numpy as np

from aaaa_common import ui_common as U
from ssss import meteors as M
from aaaa_common.i18n import _
from aaaa_common.project import Project, step_title
from aaaa_common.imgops import is_dummy, read_fits, load_mask, mask_pixels, write_fits

FRAMES_DIR = "meteor_frames"       # frames with selected meteors (hard links or copies), below meteors/
CLS_TXT = {"meteor": "Meteor", "satellit": "Satellit", "flugzeug": "Flugzeug", "unsicher": "unsicher"}
PFIELDS = [("sigma", "Schwelle (σ)", float, "Mindesthelligkeit der Spur im Differenzbild in Vielfachen des "
                                             "Rauschens. Kleiner = auch schwache Meteore, mehr Fehltreffer."),
           ("min_length", "Mindestlänge (px)", float, "Kürzere Spuren werden ignoriert."),
           ("min_elong", "Länge/Breite min.", float, "Wie länglich eine Spur sein muss (Sterne/Rauschen sind rund)."),
           ("star_level", "Sterne ausblenden ab (σ)", float, "Helle Sterne im Vergleichsbild werden ausgeblendet "
                                                            "(Reste der Registrierung)."),
           ("radiant_tol", "Radiant-Toleranz (°)", float, "Wie genau die verlängerte Spur auf den Radianten "
                                                          "zeigen muss.")]
PFIELDS2 = [("width_factor", "Breitenfaktor (× FWHM)", float,
             "Maximale Spurbreite = 1 + Faktor × Stern-FWHM. Breitere Spuren (Wolken, Vordergrund, "
             "Registrierungsränder) werden verworfen. Die FWHM wird aus den Bildern gemessen."),
            ("max_width", "Max. Breite (px, 0 = auto)", float,
             "Feste maximale Spurbreite in Pixeln statt des Werts aus der FWHM. 0 = automatisch."),
            ("min_length_deg", "Mindestlänge (°, 0 = aus)", float,
             "Mindestlänge am Himmel in Grad. Braucht den Abbildungsmaßstab (Pixelgröße und Brennweite aus "
             "FITS-Header oder EXIF). 0 = die Mindestlänge in Pixeln gilt.")]


class MeteorWindow:
    def __init__(self, top, siril=None, project=None, store=None):
        self.top, self.siril, self.project, self.store = top, siril, project, store
        top.title(_("SSSS – Meteore: Erkennung und Meteor-Master"))
        U.apply_style(top) if not isinstance(top, tk.Toplevel) else top.configure(bg=U.PANEL)
        top.geometry("1250x820")
        self.trails, self.files, self.ref, self.header, self.crop = [], [], None, None, None
        self.out_dir = None
        self.batch = None           # BatchRun of the last RAW batch run (trails carry their crops)
        self._img = None
        self._build()
        self.worker = U.Worker(top, self.logp, siril)

    # ------------------------------------------------------------------ layout
    def _build(self):
        f = ttk.Frame(self.top, padding=10)
        f.pack(fill="both", expand=True)
        src = ttk.LabelFrame(f, text="Eingang", padding=6)
        src.pack(fill="x")
        self.v_src = tk.StringVar(value="project" if self.project else "folder")
        ttk.Radiobutton(src, text="PPPP-Panel", value="project", variable=self.v_src).grid(row=0, column=0, sticky="w")
        self.v_panel = tk.StringVar()
        vals = [f"{p.id} {p.name}" for p in (self.project.panels if self.project else []) if p.mode == "sky"]
        cb = ttk.Combobox(src, textvariable=self.v_panel, state="readonly", width=30, values=vals)
        cb.grid(row=0, column=1, sticky="w", padx=6)
        if vals:
            self.v_panel.set(vals[0])
        ttk.Button(src, text="Projekt öffnen …", command=self._open_project).grid(row=0, column=2, padx=4)
        U.tip(cb, "Registrierte Bilder (Schritt 300), Stack als Vergleichsbild, Plate-Solve und Himmelsmaske "
                  "kommen aus dem Projekt. Fehlen die registrierten Bilder, werden sie neu erzeugt.")
        ttk.Radiobutton(src, text="Ordner mit registrierten FITS", value="folder",
                        variable=self.v_src).grid(row=1, column=0, sticky="w")
        self.v_dir = tk.StringVar()
        ttk.Entry(src, textvariable=self.v_dir, width=50).grid(row=1, column=1, sticky="ew", padx=6)
        ttk.Button(src, text="Wählen …", command=lambda: self._pick_dir(self.v_dir)).grid(row=1, column=2, padx=4)
        rb = ttk.Radiobutton(src, text="Ordner mit RAW-Dateien", value="raw", variable=self.v_src)
        rb.grid(row=2, column=0, sticky="w")
        U.tip(rb, "SSSS wandelt die RAW-Dateien in Batches mit Siril um, sucht Spuren gegen den Median des "
                  "Batches und löscht die Zwischendateien danach. Meteor-Aufnahmen landen in "
                  "meteors/meteor_frames. Nur eine Kamera und Bildgröße pro Lauf. Ein abgebrochener Lauf wird "
                  "beim nächsten Start fortgesetzt.")
        self.v_raw = tk.StringVar()
        ttk.Entry(src, textvariable=self.v_raw, width=50).grid(row=2, column=1, sticky="ew", padx=6)
        ttk.Button(src, text="Wählen …", command=lambda: self._pick_dir(self.v_raw, "raw")).grid(
            row=2, column=2, padx=4)
        bf = ttk.Frame(src)
        bf.grid(row=2, column=3, sticky="w", padx=(6, 0))
        U.help_label(bf, "Batch", "Bilder pro Batch. Mehr = weniger Überlappungsarbeit, aber mehr "
                                  "Speicher und Platz auf der Festplatte.", row=0, column=0, sticky="w")
        self.nf_batch = U.NumberField(bf, 40, int, lo=5, hi=500, width=5)
        self.nf_batch.entry.grid(row=0, column=1, padx=(4, 8))
        U.help_label(bf, "Überlappung", "Nachbarbilder, die zusätzlich für das Vergleichsbild geladen "
                                        "werden.", row=0, column=2, sticky="w")
        self.nf_overlap = U.NumberField(bf, 4, int, lo=0, hi=50, width=4)
        self.nf_overlap.entry.grid(row=0, column=3, padx=4)
        self.v_register = tk.BooleanVar(value=False)
        cr = ttk.Checkbutton(bf, text="Registrieren", variable=self.v_register)
        cr.grid(row=0, column=4, padx=(8, 0))
        U.tip(cr, "Nur für nachgeführte Aufnahmen. Bei festem Stativ aus lassen: dann bleibt der Vordergrund "
                  "still und die wandernden Sterne verschwinden im Vergleichsbild. Mit Registrierung wird auf "
                  "ein gemeinsames Referenzbild ausgerichtet – über Stunden am festen Stativ scheitert das.")
        U.help_label(src, "Gelöstes Bild (optional)", "FITS mit Plate-Solve in derselben Geometrie wie die "
                                                       "registrierten Bilder – für die Radiant-Zuordnung.",
                     row=3, column=0, sticky="w")
        self.v_wcs = tk.StringVar()
        ttk.Entry(src, textvariable=self.v_wcs, width=50).grid(row=3, column=1, sticky="ew", padx=6)
        ttk.Button(src, text="Wählen …", command=self._pick_wcs).grid(row=3, column=2, padx=4)
        src.columnconfigure(1, weight=1)

        par = ttk.LabelFrame(f, text="Erkennung", padding=6)
        par.pack(fill="x", pady=6)
        self.nf = {}
        p0 = M.Params()
        for k, (key, label, kind, hint) in enumerate(PFIELDS):
            U.help_label(par, label, hint, row=0, column=2 * k, sticky="w", padx=(0 if k == 0 else 10, 4))
            nf = U.NumberField(par, getattr(p0, key), kind, width=6)
            nf.entry.grid(row=0, column=2 * k + 1, sticky="w")
            self.nf[key] = nf
        for k, (key, label, kind, hint) in enumerate(PFIELDS2):
            U.help_label(par, label, hint, row=1, column=2 * k, sticky="w", padx=(0 if k == 0 else 10, 4), pady=4)
            nf = U.NumberField(par, getattr(p0, key), kind, lo=0, width=6)
            nf.entry.grid(row=1, column=2 * k + 1, sticky="w")
            self.nf[key] = nf
        U.help_label(par, "Strom", "Meteorstrom für die Radiant-Zuordnung.", row=2, column=0, sticky="w")
        self.v_shower = tk.StringVar(value=p0.shower)
        ttk.Combobox(par, textvariable=self.v_shower, state="readonly", width=16,
                     values=list(M.SHOWERS)).grid(row=2, column=1, columnspan=2, sticky="w", pady=4)
        ttk.Button(par, text="▶  Erkennen", style="Accent.TButton", command=self._detect).grid(
            row=2, column=7, sticky="e")
        ttk.Button(par, text="Abbrechen", command=lambda: self.worker.cancel.set()).grid(
            row=2, column=8, sticky="e", padx=(6, 0))
        ttk.Button(par, text="Meteor-Master erstellen", command=self._master).grid(row=2, column=9, sticky="e",
                                                                                   padx=6)

        body = ttk.PanedWindow(f, orient="horizontal")
        body.pack(fill="both", expand=True)
        lf = ttk.Frame(body)
        body.add(lf, weight=3)
        cols = ("sel", "frame", "time", "cls", "shower", "len", "dist", "note")
        self.tv = ttk.Treeview(lf, columns=cols, show="headings", selectmode="extended")
        for c, t, w in (("sel", "Master", 60), ("frame", "Bild", 50), ("time", "Zeit", 150), ("cls", "Klasse", 80),
                        ("shower", "Strom", 100), ("len", "Länge px", 70), ("dist", "Radiant °", 70),
                        ("note", "Hinweis", 160)):
            self.tv.heading(c, text=t)
            self.tv.column(c, width=w, stretch=c == "note", anchor="w" if c in ("time", "note") else "center")
        self.tv.pack(fill="both", expand=True)
        self.tv.bind("<<TreeviewSelect>>", lambda _e: self._show())
        self.tv.bind("<Double-1>", lambda _e: self._toggle())
        bb = ttk.Frame(lf)
        bb.pack(fill="x", pady=4)
        ttk.Button(bb, text="Auswahl an/aus", command=self._toggle).pack(side="left")
        ttk.Button(bb, text="Nur Meteore", command=lambda: self._select_where(lambda t: t.cls == "meteor")).pack(
            side="left", padx=4)
        ttk.Button(bb, text="Nur Strom", command=lambda: self._select_where(
            lambda t: t.shower == self.v_shower.get())).pack(side="left")
        self.v_cls = tk.StringVar()
        cbc = ttk.Combobox(bb, textvariable=self.v_cls, state="readonly", width=10,
                           values=[_(x) for x in CLS_TXT.values()])
        cbc.pack(side="right")
        cbc.bind("<<ComboboxSelected>>", lambda _e: self._set_cls())
        ttk.Label(bb, text="Klasse ändern:").pack(side="right", padx=4)
        rf = ttk.Frame(body)
        body.add(rf, weight=2)
        self.canvas = tk.Canvas(rf, bg="#111", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.logp = U.LogPanel(f, height=6)
        self.logp.pack(fill="x")

    def _pick_dir(self, var, kind="folder"):
        d = filedialog.askdirectory(parent=self.top)
        if d:
            var.set(d)
            self.v_src.set(kind)

    def _pick_wcs(self):
        p = filedialog.askopenfilename(parent=self.top, filetypes=[("FITS", "*.fit *.fits *.fts")])
        if p:
            self.v_wcs.set(p)

    def _open_project(self):
        p = filedialog.askopenfilename(parent=self.top, filetypes=[("PPPP-Projekt", "project.json")])
        if p:
            self.project = Project.load(os.path.dirname(p))
            if self.store is None:
                from aaaa_common.profiles import ProfileStore, default_profile_root
                cfg = U.load_config()
                self.store = ProfileStore(cfg.get("profile_root") or default_profile_root(
                    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            self.top.destroy()
            MeteorWindow(tk.Toplevel(), self.siril, self.project, self.store)

    def _params(self):
        p = M.Params(shower=self.v_shower.get())
        for key, nf in self.nf.items():
            setattr(p, key, nf.get(getattr(p, key)))
        return p

    # ------------------------------------------------------------------ input
    def _panel(self):
        pid = self.v_panel.get().split(" ")[0]
        return self.project.panel(pid) if self.project else None

    def _ensure_registered(self, w, pn):
        """Provide registered images (re-create if needed, without deleting them automatically)."""
        pr = self.project
        if pr.step_state(pn, "register") == "done":
            return
        from aaaa_common.siril_adapter import PanelPipeline, SirilRunner, DryRunner, control_solve
        r = SirilRunner(self.siril, w.log, w.progress) if self.siril is not None else DryRunner(w.log)
        r.cancel = w.cancel
        keep = dict(pr.settings.auto_delete)
        pr.settings.auto_delete["register"] = False
        try:
            plan = pr.plan_run(pn, "register", "register")
            w.log(_("Registrierte Bilder fehlen – erzeuge {s}", s=", ".join(step_title(s) for s in plan["steps"])))
            PanelPipeline(r, pr, self.store).run_steps(pn, plan["steps"], control=control_solve)
        finally:
            pr.settings.auto_delete = keep
            pr.save()

    def _inputs(self, w):
        """-> files, ref, wcs, sky, header, crop, out_dir"""
        from astropy.wcs import WCS
        from aaaa_common.siril_adapter import seq_files
        if self.v_src.get() == "project" and self.project:
            pn = self._panel()
            if pn is None:
                raise RuntimeError(_("Bitte ein Panel wählen."))
            self._ensure_registered(w, pn)
            pr = self.project
            m = pr.marker(pn, "register").get("params", {})
            files = seq_files(pr.step_dir(pn, "register"), m.get("seq", ""))
            ref = hdr = crop = sky = wcs = None
            ms = pr.marker(pn, "stack").get("params", {})
            sf = ms.get("uncropped") or ms.get("file")
            if sf and not is_dummy(sf):
                ref, _h = read_fits(sf)
            crop = ms.get("crop")
            solved = pr.marker(pn, "solve").get("params", {}).get("file")
            if solved and not is_dummy(solved):
                from astropy.io import fits
                hdr = fits.getheader(solved)
                if crop:
                    hdr["CRPIX1"] = hdr.get("CRPIX1", 0) + crop[0]
                    hdr["CRPIX2"] = hdr.get("CRPIX2", 0) + crop[1]
                wcs = WCS(hdr, naxis=2)
            mk = load_mask(os.path.join(pr.panel_dir(pn), "sky_mask.json"))
            if mk and files and not is_dummy(files[0]):
                H, W = read_fits(files[0])[0].shape[-2:]
                part = mask_pixels(mk, mk["height"], mk["width"])
                sky = np.zeros((H, W), bool)
                x0, y0 = (crop[0], crop[1]) if crop else (0, 0)
                sky[y0:y0 + part.shape[0], x0:x0 + part.shape[1]] = part[:H - y0, :W - x0]
            out_dir = os.path.join(pr.panel_dir(pn), "meteors")
            name = pn.id
        else:
            d = self.v_dir.get().strip()
            files = sorted(f for f in sum((glob.glob(os.path.join(d, e)) for e in ("*.fit", "*.fits", "*.fts")), [])
                           if not any(k in os.path.basename(f).lower() for k in ("master", "stack")))
            ref = sky = wcs = hdr = crop = None
            if self.v_wcs.get():
                from astropy.io import fits
                hdr = fits.getheader(self.v_wcs.get())
                wcs = WCS(hdr, naxis=2)
            out_dir = os.path.join(d, "meteors")
            name = os.path.basename(d.rstrip("/\\")) or "serie"
        files = [f for f in files if not is_dummy(f)]
        if len(files) < 3:
            raise RuntimeError(_("Zu wenige registrierte Bilder ({n}).", n=len(files)))
        return files, ref, wcs, sky, hdr, crop, out_dir, name

    # ------------------------------------------------------------------ actions
    def _seq_for(self, files):
        """Siril .seq with registration data next to the registered frames (for the star FWHM)."""
        d = os.path.dirname(files[0]) if files else ""
        for s in sorted(glob.glob(os.path.join(d, "*.seq")), key=lambda x: os.path.basename(x).startswith("r_")):
            if M.fwhm_from_seq(s) > 0:
                return s
        return None

    def _detect(self, restart=False):
        if self.worker.busy():
            return
        if self.v_src.get() == "raw":
            return self._detect_raw(restart)
        p = self._params()

        def job(w):
            files, ref, wcs, sky, hdr, crop, out_dir, name = self._inputs(w)
            w.log(_("{n} Bilder, Vergleichsbild: {r}", n=len(files), r=_("Stack") if ref is not None else _("Median")))
            trails, ref = M.detect(files, ref, p, sky, wcs, w.log, w.progress, seq_path=self._seq_for(files))
            os.makedirs(out_dir, exist_ok=True)
            M.save_csv(os.path.join(out_dir, f"{name}_spuren.csv"), trails)
            M.export_frames(trails, lambda f: files[f], os.path.join(out_dir, FRAMES_DIR), w.log)
            return files, ref, hdr, crop, out_dir, name, trails

        def done(ok, res):
            if not ok:
                if res is not None:
                    messagebox.showerror("SSSS", str(res), parent=self.top)
                return
            self.batch = None
            self.files, self.ref, self.header, self.crop, self.out_dir, self.name, self.trails = res
            n = {c: sum(t.cls == c for t in self.trails) for c in M.CLASSES}
            self.logp.write(_("Gefunden: {m} Meteore, {s} Satelliten, {f} Flugzeuge, {u} unsicher",
                              m=n["meteor"], s=n["satellit"], f=n["flugzeug"], u=n["unsicher"]))
            self._fill()
        self.worker.start(job, on_done=done, title="Suche Spuren …")

    def _detect_raw(self, restart=False):
        from ssss.raw_batch import BatchRun, StateMismatch
        from aaaa_common.siril_adapter import SirilRunner
        d = self.v_raw.get().strip()
        if not d or not os.path.isdir(d):
            messagebox.showerror("SSSS", _("Bitte einen Ordner mit RAW-Dateien wählen."), parent=self.top)
            return
        if self.siril is None:
            messagebox.showerror("SSSS", _("Für RAW-Dateien wird Siril benötigt (Umwandeln und Registrieren)."),
                                 parent=self.top)
            return
        p = self._params()
        size, overlap, register = self.nf_batch.get(40), self.nf_overlap.get(4), self.v_register.get()
        out_dir = os.path.join(d, "meteors")
        name = os.path.basename(d.rstrip("/\\")) or "serie"

        def job(w):
            r = SirilRunner(self.siril, w.log, w.progress)
            r.cancel = w.cancel
            br = BatchRun(r, d, out_dir, p, size, overlap, log=w.log, progress=w.progress, register=register)
            kind, n_done, n_all = br.status()
            if kind == "mismatch" and not restart:
                return "mismatch", br
            if kind == "resume" and not restart:
                w.log(_("Setze fort: {d} von {n} Batches fertig", d=n_done, n=n_all))
            wcs = None
            if self.v_wcs.get():
                from astropy.io import fits
                from astropy.wcs import WCS
                wcs = WCS(fits.getheader(self.v_wcs.get()), naxis=2)
            trails, shape, _st = br.run(restart=restart)
            if wcs is not None:
                trails = br.trails(wcs)
            os.makedirs(out_dir, exist_ok=True)
            M.save_csv(os.path.join(out_dir, f"{name}_spuren.csv"), trails)
            M.export_frames(trails, br.source, os.path.join(out_dir, FRAMES_DIR), w.log)
            return "ok", (br, trails)

        def done(ok, res):
            if not ok:
                if res is not None and not isinstance(res, StateMismatch):
                    messagebox.showerror("SSSS", str(res), parent=self.top)
                return
            kind, val = res
            if kind == "mismatch":
                if messagebox.askyesno("SSSS", _("Im Ausgabeordner liegt ein Lauf mit anderen Dateien oder "
                                                 "Einstellungen. Verwerfen und neu beginnen?"), parent=self.top):
                    self._detect(restart=True)
                return
            self.batch, self.trails = val
            self.files, self.ref, self.header, self.crop = [], None, None, None
            self.out_dir, self.name = out_dir, name
            n = {c: sum(t.cls == c for t in self.trails) for c in M.CLASSES}
            self.logp.write(_("Gefunden: {m} Meteore, {s} Satelliten, {f} Flugzeuge, {u} unsicher",
                              m=n["meteor"], s=n["satellit"], f=n["flugzeug"], u=n["unsicher"]))
            self._fill()
        self.worker.start(job, on_done=done, title="RAW-Batches …")

    def _fill(self):
        sel = self.tv.selection()
        self.tv.delete(*self.tv.get_children())
        for t in self.trails:
            self.tv.insert("", "end", iid=str(t.id), values=(
                "☑" if t.selected else "☐", t.frame + 1, t.time[:19].replace("T", " "), _(CLS_TXT[t.cls]),
                t.shower, f"{t.length:.0f}", f"{t.radiant_dist:.1f}" if t.radiant_dist >= 0 else "–", t.note))
        keep = [s for s in sel if self.tv.exists(s)]
        if keep:
            self.tv.selection_set(keep)

    def _trail(self, iid):
        return next(t for t in self.trails if str(t.id) == iid)

    def _toggle(self):
        for iid in self.tv.selection():
            t = self._trail(iid)
            t.selected = not t.selected
        self._fill()

    def _select_where(self, cond):
        for t in self.trails:
            t.selected = bool(cond(t))
        self._fill()

    def _set_cls(self):
        rev = {_(v): k for k, v in CLS_TXT.items()}
        c = rev.get(self.v_cls.get())
        for iid in self.tv.selection():
            t = self._trail(iid)
            t.cls = c
            t.selected = c == "meteor"
        self._fill()

    def _show(self):
        sel = self.tv.selection()
        if not sel or not (self.files or self.batch):
            return
        from PIL import Image, ImageTk
        t = self._trail(sel[0])
        arr = M.cutout_from_crop(t) if t.extra.get("crop") else M.cutout(self.files, self.ref, t)
        cw, ch = max(200, self.canvas.winfo_width()), max(200, self.canvas.winfo_height())
        im = Image.fromarray(arr)
        sc = min(cw / im.width, ch / im.height)
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))))
        self._img = ImageTk.PhotoImage(im)
        self.canvas.delete("all")
        self.canvas.create_image(cw / 2, ch / 2, image=self._img)
        self.canvas.create_text(8, 8, anchor="nw", fill="#ddd",
                                text=f"#{t.id} · {_('Bild')} {t.frame + 1} · {_(CLS_TXT[t.cls])} {t.shower}")

    def _master(self):
        if not self.trails or self.worker.busy():
            return

        def job(w):
            os.makedirs(self.out_dir, exist_ok=True)
            out = os.path.join(self.out_dir, f"{self.name}_meteor_master.fit")
            if self.batch is not None:
                M.build_master_from_crops(self.trails, out, self.header, log=w.log)
                source_of = self.batch.source
            else:
                M.build_master(self.files, self.trails, self.ref, out, self.header, w.log)
                files = self.files
                source_of = lambda f: files[f] if 0 <= f < len(files) else None  # noqa: E731
            M.export_frames(self.trails, source_of, os.path.join(self.out_dir, FRAMES_DIR), w.log)
            M.save_csv(os.path.join(self.out_dir, f"{self.name}_spuren.csv"), self.trails)
            res = [out]
            if self.crop:
                # same geometry as the stack/export of the panel (for Hugin)
                data, hdr = read_fits(out)
                x0, y0, x1, y1 = self.crop
                d = data[..., y0:y1, x0:x1]
                if hdr is not None and "CRPIX1" in hdr:
                    hdr["CRPIX1"] -= x0
                    hdr["CRPIX2"] -= y0
                cp = os.path.join(self.out_dir, f"{self.name}_meteor_master_crop.fit")
                write_fits(cp, d, hdr)
                res.append(cp)
            if self.siril is not None:
                from aaaa_common import siril_cmds as C
                from aaaa_common.siril_adapter import SirilRunner
                r = SirilRunner(self.siril, w.log)
                r.run(C.load(res[-1]))
                r.run(C.savetif(os.path.splitext(res[-1])[0]))
                res.append(os.path.splitext(res[-1])[0] + ".tif")
            return res

        self.worker.start(job, on_done=lambda ok, r: ok and self.logp.write(
            _("Meteor-Master: {f}", f=", ".join(r))), title="Meteor-Master …")
