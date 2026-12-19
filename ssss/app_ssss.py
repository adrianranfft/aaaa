"""
SSSS (Shooting Star Streak Scanner), standalone meteor tool: find meteors in the registered images of a panel, classify them,
select them and combine them into one meteor master per panel (registered form).
Input: PPPP project (panel) or a folder with registered FITS.
"""

from __future__ import annotations

import glob
import math
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import numpy as np

from aaaa_common import ui_common as U
from aaaa_common import i18n
from ssss import meteors as M
from aaaa_common.i18n import _, LANGUAGES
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
KEYS_LINE = ("↑↓ Spur · ←→ Bild · X / Leertaste an/aus · Shift+X ganzes Bild · P an · U aus · "
             "+ − 0 Zoom · F1 Hilfe")
HELP_TEXT = """Ablauf
1. Eingang wählen: PPPP-Panel, Ordner mit registrierten FITS oder Ordner mit RAW-Dateien.
2. „Erkennen“ starten. SSSS sucht Spuren im Differenzbild (Bild − Vergleichsbild) und ordnet sie ein.
3. Die Liste durchgehen und Treffer an- oder abwählen. Rechts oben steht der Ausschnitt um die Spur, \
rechts unten das ganze Bild mit allen Spuren rot markiert.
4. „Meteor-Master erstellen“ fasst die angewählten Spuren zu einem Bild zusammen.

Tasten (Liste oder Gesamtbild aktiv)
↑ / ↓        vorige / nächste Spur
← / →        erste Spur des vorigen / nächsten Bilds mit Treffern
X, Leertaste  Spur an- oder abwählen
Shift+X      alle Spuren des Bilds umschalten
P / U        Spur anwählen / abwählen
+ / − / 0    Gesamtbild hinein- / herauszoomen / einpassen
F1 oder ?    diese Hilfe · Esc schließt sie
Mausrad zoomt im Gesamtbild, Ziehen verschiebt es. Beim starken Hineinzoomen werden die Ausschnitte in voller \
Auflösung eingeblendet.
„Nach Auswahl weiter“: nach X, P oder U springt die Liste zur nächsten Spur.

Gesamtbild
Hellrot = aktive Spur, dunkelrot = andere angewählte Spuren, gestrichelt = abgewählt.

Klassen
Meteor: einzelne Spur, nicht quer durchs ganze Bild – vorausgewählt.
Satellit: dieselbe Spur auch im Nachbarbild (oder zwei Bilder weiter) oder quer durchs Bild.
Flugzeug: gestrichelt oder mit periodischer Helligkeit (Blinklicht).
unsicher: beide Enden am Bildrand.
SSSS verwirft keine Spur wegen ihrer Klasse; nur die Vorauswahl hängt davon ab.

Spalte „Master“
☑ = die Spur kommt in den Meteor-Master, und ihr Bild liegt in meteors/meteor_frames.

Ordner meteor_frames
Enthält Verknüpfungen (oder Kopien) der Bilder mit angewählten Spuren und folgt der Auswahl. SSSS entfernt dort \
nur Dateien, die es selbst angelegt hat und die unverändert sind. Eigene Dateien und Originale werden nie \
verändert oder gelöscht."""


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
        self._ov = dict(frame=None, img=None, f=1, z=1.0, ox=0.0, oy=0.0, active=None, drag=None)
        self._crop_cache = {}
        self._sync_job = None
        self._help = None
        self._build()
        self.worker = U.Worker(top, self.logp, siril)
        top.bind("<F1>", lambda _e: self._show_help())

    # ------------------------------------------------------------------ layout
    def _build(self):
        f = ttk.Frame(self.top, padding=10)
        f.pack(fill="both", expand=True)
        hdr = ttk.Frame(f)
        hdr.pack(fill="x")
        ttk.Button(hdr, text="Hilfe", command=self._show_help).pack(side="right")
        self.v_lang = tk.StringVar(value=dict(LANGUAGES)[i18n.LANG])
        lcb = ttk.Combobox(hdr, textvariable=self.v_lang, state="readonly", width=9,
                           values=[n for _k, n in LANGUAGES])
        lcb.pack(side="right", padx=6)
        lcb.bind("<<ComboboxSelected>>", lambda _e: self._switch_language())
        U.tip(lcb, "Sprache wechseln: Die Oberfläche wird neu aufgebaut.")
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
        U.tip(cr, "Betrifft nur die Erkennung: Die Sterne werden auf ein gemeinsames Referenzbild ausgerichtet. "
                  "Bei festem Stativ aus lassen – über Stunden scheitert das, und der Vordergrund bleibt auch so "
                  "still, weil der Batch-Median die wandernden Sterne entfernt. Für die Himmelsausrichtung der "
                  "Spuren im Meteor-Master gibt es den Modus „registriert (Himmel)“.")
        self.v_prefetch = tk.BooleanVar(value=False)
        cp = ttk.Checkbutton(bf, text="Vorab konvertieren", variable=self.v_prefetch)
        cp.grid(row=0, column=5, padx=(8, 0))
        U.tip(cp, "Siril wandelt den nächsten Batch schon um, während der aktuelle ausgewertet wird. Schneller, "
                  "braucht aber doppelt so viel Platz auf der Festplatte (zwei Batches gleichzeitig).")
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
        U.help_label(par, "Kerne (0 = auto)", "Wie viele Bilder gleichzeitig ausgewertet werden. 0 = automatisch: "
                                              "Prozessorkerne − 1, begrenzt durch den freien Arbeitsspeicher "
                                              "(etwa 2,5 GB pro Kern bei 45 MP). 1 = nacheinander.",
                     row=2, column=4, sticky="w", padx=(10, 4))
        self.nf_workers = U.NumberField(par, 0, int, lo=0, hi=64, width=6)
        self.nf_workers.entry.grid(row=2, column=5, sticky="w")
        mf = ttk.Frame(par)
        mf.grid(row=3, column=0, columnspan=10, sticky="w", pady=(2, 0))
        U.help_label(mf, "Meteor-Master", "Unregistriert: jede Spur bleibt, wo sie im eigenen Bild war – für "
                                          "nachgeführte Aufnahmen oder als Komposit über dem Vordergrund. "
                                          "Registriert: jede Spur wird an ihre Himmelsposition im Referenzbild "
                                          "verschoben, alle Meteore zeigen auf den Radianten. Dafür wird jedes "
                                          "Trefferbild mit Siril gelöst (Plate-Solve, wird gespeichert).",
                     row=0, column=0, sticky="w")
        self.v_mode = tk.StringVar(value="unregistriert")
        ttk.Radiobutton(mf, text="unregistriert", value="unregistriert", variable=self.v_mode).grid(
            row=0, column=1, padx=(8, 0))
        ttk.Radiobutton(mf, text="registriert (Himmel)", value="registriert", variable=self.v_mode).grid(
            row=0, column=2, padx=(8, 0))
        U.help_label(mf, "Referenzbild", "Bild, dessen Himmelsausschnitt und Hintergrund der registrierte "
                                         "Master bekommt. Leer = automatisch: das gelöste Trefferbild mit den "
                                         "meisten Sternen aus der Mitte der Nacht.",
                     row=0, column=3, sticky="w", padx=(16, 4))
        self.v_ref = tk.StringVar()
        ttk.Entry(mf, textvariable=self.v_ref, width=36).grid(row=0, column=4, sticky="w")
        ttk.Button(mf, text="Wählen …", command=self._pick_ref).grid(row=0, column=5, padx=4)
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
        tf = ttk.Frame(lf)
        tf.pack(fill="both", expand=True)
        self.tv = ttk.Treeview(tf, columns=cols, show="headings", selectmode="extended")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        for c, t, w in (("sel", "Master", 60), ("frame", "Bild", 50), ("time", "Zeit", 150), ("cls", "Klasse", 80),
                        ("shower", "Strom", 100), ("len", "Länge px", 70), ("dist", "Radiant °", 70),
                        ("note", "Hinweis", 160)):
            self.tv.heading(c, text=t)
            self.tv.column(c, width=w, stretch=c == "note", anchor="w" if c in ("time", "note") else "center")
        self.tv.pack(fill="both", expand=True)
        self.tv.bind("<<TreeviewSelect>>", lambda _e: self._show())
        self.tv.bind("<Double-1>", lambda _e: self._toggle())
        kl = ttk.Frame(lf)
        kl.pack(fill="x", pady=(4, 0))
        ttk.Label(kl, text=KEYS_LINE, style="Muted.TLabel").pack(side="left")
        self.v_advance = tk.BooleanVar(value=False)
        ca = ttk.Checkbutton(kl, text="Nach Auswahl weiter", variable=self.v_advance)
        ca.pack(side="right")
        U.tip(ca, "Nach X, P oder U springt die Liste zur nächsten Spur.")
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
        rf = ttk.PanedWindow(body, orient="vertical")
        body.add(rf, weight=2)
        self.canvas = tk.Canvas(rf, bg="#111", highlightthickness=0, height=200)
        rf.add(self.canvas, weight=1)
        self.ov = tk.Canvas(rf, bg="#111", highlightthickness=0, height=260, takefocus=1)
        rf.add(self.ov, weight=2)
        self.ov.bind("<MouseWheel>", self._ov_wheel)
        self.ov.bind("<Button-4>", lambda e: self._ov_zoom(1.25, e.x, e.y))
        self.ov.bind("<Button-5>", lambda e: self._ov_zoom(0.8, e.x, e.y))
        self.ov.bind("<ButtonPress-1>", self._ov_press)
        self.ov.bind("<B1-Motion>", self._ov_motion)
        self.ov.bind("<Configure>", lambda _e: self._ov_draw())
        for w in (self.tv, self.ov):
            self._bind_keys(w)
        self.logp = U.LogPanel(f, height=6)
        self.logp.pack(fill="x")

    def _pick_dir(self, var, kind="folder"):
        d = filedialog.askdirectory(parent=self.top)
        if d:
            var.set(d)
            self.v_src.set(kind)

    def _pick_ref(self):
        p = filedialog.askopenfilename(parent=self.top, initialdir=self.v_raw.get() or None)
        if p:
            self.v_ref.set(p)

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
        workers = self.nf_workers.get(0)

        def job(w):
            files, ref, wcs, sky, hdr, crop, out_dir, name = self._inputs(w)
            w.log(_("{n} Bilder, Vergleichsbild: {r}", n=len(files), r=_("Stack") if ref is not None else _("Median")))
            trails, ref = M.detect(files, ref, p, sky, wcs, w.log, w.progress, seq_path=self._seq_for(files),
                                   preview_dir=os.path.join(out_dir, "previews"), workers=workers,
                                   cancel=w.cancel.is_set)
            if w.cancel.is_set():
                from aaaa_common.siril_adapter import Cancelled
                raise Cancelled()
            os.makedirs(out_dir, exist_ok=True)
            M.save_csv(os.path.join(out_dir, f"{name}_spuren.csv"), trails)
            M.sync_frames(trails, lambda f: files[f], os.path.join(out_dir, FRAMES_DIR), w.log)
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
            self._ov.update(frame=None, img=None)
            self._crop_cache.clear()
            self._fill(focus_first=True)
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
        workers, prefetch = self.nf_workers.get(0), self.v_prefetch.get()
        out_dir = os.path.join(d, "meteors")
        name = os.path.basename(d.rstrip("/\\")) or "serie"

        def job(w):
            r = SirilRunner(self.siril, w.log, w.progress)
            r.cancel = w.cancel
            br = BatchRun(r, d, out_dir, p, size, overlap, log=w.log, progress=w.progress, register=register,
                          workers=workers, prefetch=prefetch)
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
            M.sync_frames(trails, br.source, os.path.join(out_dir, FRAMES_DIR), w.log)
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
            self.v_mode.set("unregistriert" if register else "registriert")   # fixed tripod: sky geometry
            self.files, self.ref, self.header, self.crop = [], None, None, None
            self.out_dir, self.name = out_dir, name
            n = {c: sum(t.cls == c for t in self.trails) for c in M.CLASSES}
            self.logp.write(_("Gefunden: {m} Meteore, {s} Satelliten, {f} Flugzeuge, {u} unsicher",
                              m=n["meteor"], s=n["satellit"], f=n["flugzeug"], u=n["unsicher"]))
            self._ov.update(frame=None, img=None)
            self._crop_cache.clear()
            self._fill(focus_first=True)
        self.worker.start(job, on_done=done, title="RAW-Batches …")

    # ------------------------------------------------------------------ list
    @staticmethod
    def _values(t):
        return ("☑" if t.selected else "☐", t.frame + 1, t.time[:19].replace("T", " "), _(CLS_TXT[t.cls]),
                t.shower, f"{t.length:.0f}", f"{t.radiant_dist:.1f}" if t.radiant_dist >= 0 else "–", _(t.note))

    def _fill(self, focus_first=False):
        sel = self.tv.selection()
        self.tv.delete(*self.tv.get_children())
        self._by_id = {str(t.id): t for t in self.trails}
        for t in self.trails:
            self.tv.insert("", "end", iid=str(t.id), values=self._values(t))
        keep = [s for s in sel if self.tv.exists(s)]
        kids = self.tv.get_children()
        if focus_first and kids:
            keep = [kids[0]]
        if keep:
            self.tv.selection_set(keep)
            self.tv.focus(keep[0])
            self.tv.see(keep[0])
        if focus_first:
            self.tv.focus_set()

    def _trail(self, iid):
        t = getattr(self, "_by_id", {}).get(iid)
        return t if t is not None else next(t for t in self.trails if str(t.id) == iid)

    def _changed(self, trails):
        """Selection or class of some trails changed: update their rows and the overlay, sync the folder."""
        for t in trails:
            if self.tv.exists(str(t.id)):
                self.tv.item(str(t.id), values=self._values(t))
        self._ov_draw()
        self._schedule_sync()

    def _active(self):
        sel = list(self.tv.selection())
        foc = self.tv.focus()
        return sel or ([foc] if foc else [])

    def _toggle(self):
        ts = [self._trail(i) for i in self._active()]
        for t in ts:
            t.selected = not t.selected
        self._changed(ts)

    def _set_sel(self, value):
        ts = [self._trail(i) for i in self._active()]
        for t in ts:
            t.selected = value
        self._changed(ts)

    def _toggle_frame(self):
        act = self._active()
        if not act:
            return
        fr = self._trail(act[0]).frame
        ts = [t for t in self.trails if t.frame == fr]
        new = not all(t.selected for t in ts)       # any deselected -> select all, else deselect all
        for t in ts:
            t.selected = new
        self._changed(ts)

    def _select_where(self, cond):
        for t in self.trails:
            t.selected = bool(cond(t))
        self._changed(self.trails)

    def _set_cls(self):
        rev = {_(v): k for k, v in CLS_TXT.items()}
        c = rev.get(self.v_cls.get())
        ts = [self._trail(i) for i in self.tv.selection()]
        for t in ts:
            t.cls = c
            t.selected = c == "meteor"
        self._changed(ts)

    def _goto(self, iid):
        self.tv.selection_set(iid)
        self.tv.focus(iid)
        self.tv.see(iid)

    def _advance(self):
        if self.v_advance.get():
            nxt = self.tv.next(self.tv.focus() or "")
            if nxt:
                self._goto(nxt)

    def _jump_frame(self, step):
        kids = self.tv.get_children()
        if not kids:
            return
        act = self._active()
        cur = self._trail(act[0]).frame if act else None
        frames = [self._trail(i).frame for i in kids]
        if cur is None:
            return self._goto(kids[0])
        if step > 0:
            k = next((k for k, f in enumerate(frames) if f > cur), None)
        else:
            prev = [f for f in frames if f < cur]
            k = frames.index(prev[-1]) if prev else None
        if k is not None:
            self._goto(kids[k])

    def _bind_keys(self, w):
        def key(fn, advance=False):
            def h(_e):
                fn()
                if advance:
                    self._advance()
                return "break"
            return h

        def x_key(e):
            (self._toggle_frame if e.state & 0x1 else self._toggle)()
            if not e.state & 0x1:
                self._advance()
            return "break"
        w.bind("<KeyPress-x>", x_key)
        w.bind("<KeyPress-X>", x_key)
        w.bind("<space>", key(self._toggle, True))
        for k in ("p", "P"):
            w.bind(f"<KeyPress-{k}>", key(lambda: self._set_sel(True), True))
        for k in ("u", "U"):
            w.bind(f"<KeyPress-{k}>", key(lambda: self._set_sel(False), True))
        w.bind("<Left>", key(lambda: self._jump_frame(-1)))
        w.bind("<Right>", key(lambda: self._jump_frame(1)))
        for k in ("<plus>", "<KP_Add>", "<equal>"):
            w.bind(k, key(lambda: self._ov_zoom_trail(2.0)))
        for k in ("<minus>", "<KP_Subtract>"):
            w.bind(k, key(lambda: self._ov_zoom_trail(0.5)))
        for k in ("<Key-0>", "<KP_0>"):
            w.bind(k, key(self._ov_fit_draw))
        w.bind("<question>", key(self._show_help))
        if w is self.ov:
            for k in ("<Up>", "<Down>"):
                w.bind(k, key(lambda d=k: self._step_row(-1 if d == "<Up>" else 1)))

    def _step_row(self, d):
        f = self.tv.focus()
        n = (self.tv.prev(f) if d < 0 else self.tv.next(f)) if f else (self.tv.get_children() or [""])[0]
        if n:
            self._goto(n)

    # ------------------------------------------------------------------ meteor frames folder
    def _source_of(self):
        if self.batch is not None:
            return self.batch.source
        files = self.files
        return lambda f: files[f] if 0 <= f < len(files) else None

    def _schedule_sync(self):
        if not self.out_dir or not self.trails:
            return
        if self._sync_job is not None:
            self.top.after_cancel(self._sync_job)
        self._sync_job = self.top.after(1500, self._sync_now)

    def _sync_now(self):
        self._sync_job = None
        if self.worker.busy():                   # a running job syncs itself at its end
            return
        try:
            M.sync_frames(self.trails, self._source_of(), os.path.join(self.out_dir, FRAMES_DIR),
                          self.logp.write)
        except OSError as e:
            self.logp.write(_("meteor_frames nicht aktualisiert: {e}", e=e))

    # ------------------------------------------------------------------ help and language
    def _show_help(self):
        if self._help is not None and self._help.winfo_exists():
            self._help.lift()
            return
        h = self._help = tk.Toplevel(self.top)
        h.title(_("SSSS – Hilfe"))
        h.configure(bg=U.PANEL)
        h.geometry("760x640")
        txt = tk.Text(h, wrap="word", bg=U.FIELD, fg=U.TEXT, relief="flat", padx=12, pady=10,
                      font=("Segoe UI", 10))
        sb = ttk.Scrollbar(h, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", _(HELP_TEXT))
        txt.configure(state="disabled")
        h.bind("<Escape>", lambda _e: h.destroy())
        h.focus_set()

    def _switch_language(self):
        lang = {n: k for k, n in LANGUAGES}.get(self.v_lang.get(), "de")
        if lang == i18n.LANG:
            return
        keep = dict(src=self.v_src.get(), panel=self.v_panel.get(), dir=self.v_dir.get(), raw=self.v_raw.get(),
                    wcs=self.v_wcs.get(), shower=self.v_shower.get(), register=self.v_register.get(),
                    advance=self.v_advance.get(), prefetch=self.v_prefetch.get(), workers=self.nf_workers.get(0),
                    mode=self.v_mode.get(), ref=self.v_ref.get(),
                    batch=self.nf_batch.get(40), overlap=self.nf_overlap.get(4),
                    nf={k: nf.get(0) for k, nf in self.nf.items()}, sel=self.tv.selection())
        i18n.set_language(lang)
        cfg = U.load_config()
        cfg["language"] = lang
        U.save_config(cfg)
        for c in self.top.winfo_children():
            c.destroy()
        self._help = None
        self._build()
        self.top.title(_("SSSS – Meteore: Erkennung und Meteor-Master"))
        for var, k in ((self.v_src, "src"), (self.v_panel, "panel"), (self.v_dir, "dir"), (self.v_raw, "raw"),
                       (self.v_wcs, "wcs"), (self.v_shower, "shower"), (self.v_register, "register"),
                       (self.v_advance, "advance"), (self.v_prefetch, "prefetch"), (self.v_mode, "mode"),
                       (self.v_ref, "ref")):
            var.set(keep[k])
        self.nf_workers.set(keep["workers"])
        self.nf_batch.set(keep["batch"])
        self.nf_overlap.set(keep["overlap"])
        for k, v in keep["nf"].items():
            self.nf[k].set(v)
        self.worker.logp = self.logp
        self._fill()
        sel = [s for s in keep["sel"] if self.tv.exists(s)]
        if sel:
            self._goto(sel[0])
        self.tv.focus_set()

    # ------------------------------------------------------------------ previews
    def _show(self):
        sel = self.tv.selection()
        if not sel or not (self.files or self.batch):
            return
        from PIL import Image, ImageTk
        t = self._trail(sel[0])
        self._ov_show(t)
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

    def _preview_of(self, t):
        """(PIL image, scale) of the frame preview; FITS input: created on first use."""
        from PIL import Image
        path = t.extra.get("preview")
        if (not path or not os.path.isfile(path)) and self.files and self.out_dir and 0 <= t.frame < len(self.files):
            path = os.path.join(self.out_dir, "previews", f"prev_f{t.frame:05d}.png")
            try:
                f = M.save_preview(read_fits(self.files[t.frame])[0], path)
            except Exception as e:  # noqa: BLE001
                self.logp.write(_("Keine Gesamtvorschau: {e}", e=e))
                return None, 1
            for o in self.trails:
                if o.frame == t.frame:
                    o.extra["preview"], o.extra["preview_scale"] = path, f
        if not path or not os.path.isfile(path):
            return None, 1
        return Image.open(path).convert("L"), int(t.extra.get("preview_scale", 1) or 1)

    def _ov_show(self, t):
        st = self._ov
        st["active"] = t.id
        if st["frame"] != t.frame:
            st["img"], st["f"] = self._preview_of(t)
            st["frame"] = t.frame
            self._ov_fit()
        self._ov_draw()

    def _ov_fit(self):
        st, img = self._ov, self._ov["img"]
        if img is None:
            return
        cw, ch = max(50, self.ov.winfo_width()), max(50, self.ov.winfo_height())
        pw, ph = img.size
        z = min(cw / pw, ch / ph)
        st.update(z=z, ox=(pw - cw / z) / 2, oy=(ph - ch / z) / 2)

    def _ov_fit_draw(self):
        self._ov_fit()
        self._ov_draw()

    def _ov_limits(self):
        img = self._ov["img"]
        cw, ch = max(50, self.ov.winfo_width()), max(50, self.ov.winfo_height())
        zfit = min(cw / img.size[0], ch / img.size[1])
        return 0.5 * zfit, max(64 * zfit, 8.0 * self._ov["f"])

    def _ov_zoom(self, factor, sx, sy):
        st = self._ov
        if st["img"] is None:
            return
        lo, hi = self._ov_limits()
        z = min(hi, max(lo, st["z"] * factor))
        px, py = st["ox"] + sx / st["z"], st["oy"] + sy / st["z"]
        st.update(z=z, ox=px - sx / z, oy=py - sy / z)
        self._ov_draw()

    def _ov_wheel(self, e):
        self._ov_zoom(1.25 if e.delta > 0 else 0.8, e.x, e.y)
        return "break"

    def _ov_zoom_trail(self, factor):
        """Zoom in/out and centre the active trail."""
        st = self._ov
        if st["img"] is None:
            return
        t = getattr(self, "_by_id", {}).get(str(st["active"]))
        lo, hi = self._ov_limits()
        z = min(hi, max(lo, st["z"] * factor))
        cw, ch = max(50, self.ov.winfo_width()), max(50, self.ov.winfo_height())
        if t is not None:
            px, py = self._to_prev((t.x0 + t.x1) / 2, (t.y0 + t.y1) / 2)
        else:
            px, py = st["ox"] + cw / (2 * st["z"]), st["oy"] + ch / (2 * st["z"])
        st.update(z=z, ox=px - cw / (2 * z), oy=py - ch / (2 * z))
        self._ov_draw()

    def _ov_press(self, e):
        self.ov.focus_set()
        self._ov["drag"] = (e.x, e.y, self._ov["ox"], self._ov["oy"])

    def _ov_motion(self, e):
        st = self._ov
        if st["drag"] is None or st["img"] is None:
            return
        x0, y0, ox, oy = st["drag"]
        st.update(ox=ox - (e.x - x0) / st["z"], oy=oy - (e.y - y0) / st["z"])
        self._ov_draw()

    def _to_prev(self, x, y):
        """Full-frame pixel (FITS rows, bottom-up) -> preview pixel (rows flipped)."""
        st = self._ov
        return x / st["f"], st["img"].size[1] - y / st["f"]

    def _crop_img(self, t):
        """Stretched full-resolution crop (uint8, rows flipped) and its full-frame box, cached."""
        if t.id in self._crop_cache:
            return self._crop_cache[t.id]
        res = None
        if t.extra.get("crop"):
            try:
                crop, x0, y0, _s = M._load_crop(t)
                lum = M.luminance(crop)
                s = M.mad(lum) or 1e-6
                img = (np.flipud(np.clip(lum / (8 * s), 0, 1) ** 0.6) * 255).astype(np.uint8)
                res = (img, x0, y0)
            except Exception:  # noqa: BLE001 – a missing crop only hides the detail
                res = None
        self._crop_cache[t.id] = res
        return res

    def _ov_draw(self):
        from PIL import Image, ImageTk
        c, st = self.ov, self._ov
        c.delete("all")
        cw, ch = max(50, c.winfo_width()), max(50, c.winfo_height())
        img = st["img"]
        if img is None:
            if st["frame"] is not None:
                c.create_text(cw / 2, ch / 2, fill="#888", text=_("Keine Gesamtvorschau für dieses Bild"))
            return
        z, ox, oy, f = st["z"], st["ox"], st["oy"], st["f"]
        pw, ph = img.size
        x0, y0 = max(0, int(math.floor(ox))), max(0, int(math.floor(oy)))
        x1, y1 = min(pw, int(math.ceil(ox + cw / z))), min(ph, int(math.ceil(oy + ch / z)))
        trails = [t for t in self.trails if t.frame == st["frame"]]
        if x1 > x0 and y1 > y0:
            sw, sh = max(1, int(round((x1 - x0) * z))), max(1, int(round((y1 - y0) * z)))
            region = img.crop((x0, y0, x1, y1)).resize((sw, sh), Image.NEAREST if z > 3 else Image.BILINEAR)
            if z / f >= 0.5:                          # zoomed in: full-resolution crops instead of the preview
                arr = np.asarray(region).copy()
                for t in trails:
                    ci = self._crop_img(t)
                    if ci is None:
                        continue
                    cimg, cx0, cy0 = ci
                    hh, ww = cimg.shape
                    # crop box in preview coordinates (rows flipped), then in region pixels
                    bx0, by0 = cx0 / f, ph - (cy0 + hh) / f
                    tx0, ty0 = (bx0 - x0) * z, (by0 - y0) * z
                    tw, th = max(1, int(round(ww / f * z))), max(1, int(round(hh / f * z)))
                    ix0, iy0 = int(round(tx0)), int(round(ty0))
                    a0, b0 = max(0, ix0), max(0, iy0)
                    a1, b1 = min(sw, ix0 + tw), min(sh, iy0 + th)
                    if a1 <= a0 or b1 <= b0:
                        continue
                    part = np.asarray(Image.fromarray(cimg).resize((tw, th), Image.BILINEAR))
                    sub = part[b0 - iy0:b1 - iy0, a0 - ix0:a1 - ix0]
                    np.maximum(arr[b0:b1, a0:a1], sub, out=arr[b0:b1, a0:a1])
                region = Image.fromarray(arr)
            self._ov_img = ImageTk.PhotoImage(region)
            c.create_image((x0 - ox) * z, (y0 - oy) * z, anchor="nw", image=self._ov_img)
        for t in sorted(trails, key=lambda t: t.id == st["active"]):      # active outline on top
            px0, py0 = self._to_prev(t.x0, t.y0)
            px1, py1 = self._to_prev(t.x1, t.y1)
            sx0, sy0 = (px0 - ox) * z, (py0 - oy) * z
            sx1, sy1 = (px1 - ox) * z, (py1 - oy) * z
            L = math.hypot(sx1 - sx0, sy1 - sy0) or 1.0
            ux, uy = (sx1 - sx0) / L, (sy1 - sy0) / L
            hw = max(6.0, (1.5 * t.width + 4) / f * z)
            pts = [sx0 - ux * hw - uy * hw, sy0 - uy * hw + ux * hw, sx1 + ux * hw - uy * hw, sy1 + uy * hw + ux * hw,
                   sx1 + ux * hw + uy * hw, sy1 + uy * hw - ux * hw, sx0 - ux * hw + uy * hw, sy0 - uy * hw - ux * hw]
            if t.id == st["active"]:
                col, wid, dash = "#ff3b3b", 2, ()
            elif t.selected:
                col, wid, dash = "#b02525", 1, ()
            else:
                col, wid, dash = "#8a2a2a", 1, (4, 3)
            if t.id == st["active"] and not t.selected:
                dash = (6, 3)
            c.create_polygon(*pts, outline=col, fill="", width=wid, dash=dash)
        t0 = trails[0] if trails else None
        if t0 is not None:
            c.create_text(8, 8, anchor="nw", fill="#ddd",
                          text=f"{_('Bild')} {t0.frame + 1} · {t0.file} · {len(trails)} {_('Spur(en)')} · "
                               f"{z / f:.2g}×")

    def _master(self):
        if not self.trails or self.worker.busy():
            return

        mode, ref_src, p = self.v_mode.get(), self.v_ref.get().strip() or None, self._params()
        if mode == "registriert" and self.siril is None:
            messagebox.showerror("SSSS", _("Der registrierte Master braucht Siril (Plate-Solve)."), parent=self.top)
            return

        def job(w):
            os.makedirs(self.out_dir, exist_ok=True)
            if mode == "registriert":
                return self._sky_master_job(w, ref_src, p)
            out = os.path.join(self.out_dir, f"{self.name}_meteor_master_unregistriert.fit")
            if self.batch is not None:
                M.build_master_from_crops(self.trails, out, self.header, log=w.log)
                source_of = self.batch.source
            else:
                M.build_master(self.files, self.trails, self.ref, out, self.header, w.log)
                files = self.files
                source_of = lambda f: files[f] if 0 <= f < len(files) else None  # noqa: E731
            M.sync_frames(self.trails, source_of, os.path.join(self.out_dir, FRAMES_DIR), w.log)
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

        def done(ok, r):
            if not ok:
                if r is not None:
                    messagebox.showerror("SSSS", str(r), parent=self.top)
                return
            self.logp.write(_("Meteor-Master: {f}", f=", ".join(r)))
            for t in self.trails:               # radiant column after solving
                if self.tv.exists(str(t.id)):
                    self.tv.item(str(t.id), values=self._values(t))
        self.worker.start(job, on_done=done, title="Meteor-Master …")

    def _sky_master_job(self, w, ref_src, p):
        """Registered master: solve the hit frames, warp the crops into the reference frame's sky geometry."""
        from ssss import sky_master as S
        from aaaa_common.siril_adapter import SirilRunner
        if not any(t.selected and t.extra.get("crop") for t in self.trails):
            raise RuntimeError(_("Der registrierte Master braucht gespeicherte Spurausschnitte (Eingang "
                                 "„Ordner mit RAW-Dateien“)."))
        r = SirilRunner(self.siril, w.log, w.progress)
        r.cancel = w.cancel
        source_of = self._source_of()
        out = os.path.join(self.out_dir, f"{self.name}_meteor_master_registriert.fit")
        out, _info, _skipped, _ref = S.sky_master(self.trails, source_of, r, self.out_dir, out, w.log, w.progress,
                                                  ref_source=ref_src)
        times = {t.frame: t.time for t in self.trails}
        wmap = S.frame_wcs_map(self.out_dir, source_of, sorted(times), times)
        M.assign_radiant(self.trails, p, wmap, set_class=False)
        M.sync_frames(self.trails, source_of, os.path.join(self.out_dir, FRAMES_DIR), w.log)
        M.save_csv(os.path.join(self.out_dir, f"{self.name}_spuren.csv"), self.trails)
        from aaaa_common import siril_cmds as C
        r.run(C.load(out))
        r.run(C.savetif(os.path.splitext(out)[0]))
        return [out, os.path.splitext(out)[0] + ".tif"]
