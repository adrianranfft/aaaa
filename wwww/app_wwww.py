"""WWWW window: choose a stack folder and calibration variant, then run the wide-field pipeline in Siril."""

from __future__ import annotations

import os
from aaaa_common import desktop
if desktop.qt:
    from aaaa_common import qt_controls as tk
else:
    import tkinter as tk
if desktop.qt:
    from aaaa_common.qt_controls import filedialog, messagebox, ttk
else:
    from tkinter import filedialog, messagebox, ttk

from aaaa_common import i18n
from aaaa_common.i18n import _
from aaaa_common.ui_common import (LogPanel, NumberField, Worker, apply_style, connect_siril, help_label,
                                   load_config, open_folder, save_config)
from wwww.pipeline import VARIANTS, VARIANT_BY_KEY, Settings, WidefieldPipeline, detect_variant, open_log
from wwww.scale import describe, resolve_scale, usable_profiles

TITLE = "WWWW – Widefield WCS Workflow Wizard"
CFG_KEY = "wwww"
REF_MODES = (("middle", "mittleres Bild"), ("first", "erstes Bild"), ("number", "Bildnummer"))
SOURCES = (("solve", "Referenzbild lösen"), ("profile", "Objektivprofil (DDDD)"))


class WwwwWindow:
    def __init__(self, root, siril=None, store=None):
        self.root, self.siril, self.store = root, siril, store
        cfg = load_config()
        self.cfg = cfg
        c = cfg.get(CFG_KEY, {})
        root.title(TITLE)
        root.geometry("900x700")
        root.minsize(700, 520)
        apply_style(root)
        self.profiles = usable_profiles(store)

        self._build(c)
        self.worker = Worker(root, self.logp, siril)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def _build(self, c):
        root = self.root
        self.v_dir = tk.StringVar(value=c.get("stack_dir", ""))
        self.v_variant = tk.StringVar(value=_(VARIANT_BY_KEY[c.get("variant", "lights")].label))
        self.v_source = tk.StringVar(value=_(dict(SOURCES)[c.get("disto_source", "solve")]))
        self.v_profile = tk.StringVar(value=c.get("profile", ""))
        self.v_ref = tk.StringVar(value=_(dict(REF_MODES)[c.get("ref_mode", "middle")]))
        self.v_sip = tk.BooleanVar(value=bool(c.get("include_sip", False)))
        self.v_hint = tk.StringVar(value="")

        outer = ttk.Frame(root, padding=14)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(1, weight=1)
        ttk.Label(outer, text=TITLE, style="Title.TLabel").grid(row=0, column=0, columnspan=2, sticky="w",
                                                               pady=(0, 10))
        if desktop.qt:
            from aaaa_common.qt_language import LanguageChoice
            self.cb_lang = LanguageChoice(i18n.LANG, self._switch_language)
            outer.q.layout().addWidget(self.cb_lang, 0, 2, tk.Qt.AlignRight | tk.Qt.AlignTop)
        r = 1
        help_label(outer, "Stack-Ordner", "Ordner oberhalb von lights, darks, biases und flats. Ergebnis und Log "
                   "landen hier; Zwischendateien in process/ und masters/. Die Originale bleiben unverändert.",
                   row=r, column=0, sticky="w", padx=(0, 10))
        e_dir = ttk.Entry(outer, textvariable=self.v_dir)
        e_dir.grid(row=r, column=1, sticky="ew", pady=4)
        e_dir.bind("<Return>", lambda _e: self.folder_changed())
        e_dir.bind("<FocusOut>", lambda _e: self.folder_changed())
        ttk.Button(outer, text="Auswählen…", command=self.choose_dir).grid(row=r, column=2, padx=(8, 0))
        r += 1
        help_label(outer, "Kalibrierung", "Wie Sirils Standardskripte OSC_Preprocessing*.ssf. Wird beim Wählen "
                   "des Ordners nach den vorhandenen Unterordnern vorausgewählt.",
                   row=r, column=0, sticky="w")
        ttk.Combobox(outer, textvariable=self.v_variant, state="readonly",
                     values=[_(v.label) for v in VARIANTS]).grid(row=r, column=1, columnspan=2, sticky="ew", pady=4)
        r += 1
        help_label(outer, "Verzeichnung", "Referenzbild lösen: ein Bild des Stacks wird mit lokalem "
                   "Astrometry.net gelöst, seine Verzeichnung (distortion.wcs) richtet alle Bilder aus. "
                   "Objektivprofil: die Verzeichnung kommt aus DDDD; das Referenzbild wird nur noch für die WCS "
                   "des Stacks gelöst.", row=r, column=0, sticky="w")
        src = ttk.Combobox(outer, textvariable=self.v_source, state="readonly", values=[_(t) for _k, t in SOURCES])
        src.grid(row=r, column=1, columnspan=2, sticky="ew", pady=4)
        src.bind("<<ComboboxSelected>>", lambda _e: self._update_state())
        r += 1
        help_label(outer, "Objektivprofil", "DDDD-Profil mit Verzeichnungsdatei. Wird nach Kamera und Objektiv "
                   "der Lights vorausgewählt.", row=r, column=0, sticky="w")
        self.cb_profile = ttk.Combobox(outer, textvariable=self.v_profile, state="readonly",
                                       values=[p["id"] for p in self.profiles])
        self.cb_profile.grid(row=r, column=1, columnspan=2, sticky="ew", pady=4)
        r += 1

        grid = ttk.Frame(outer)
        grid.grid(row=r, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        help_label(grid, "Brennweite (mm, 0 = auto)", "Nur zum Überschreiben. 0 = automatisch: DDDD-Profil, sonst "
                   "EXIF, sonst FITS-Kopf des kalibrierten Referenzbilds.", row=0, column=0, sticky="w", padx=(0, 6))
        self.f_focal = NumberField(grid, 0.0, float, 0.0, 5000.0)
        self.f_focal.entry.grid(row=0, column=1, sticky="w", padx=(0, 16))
        help_label(grid, "Pixelgröße (µm, 0 = auto)", "Nur zum Überschreiben. 0 = automatisch: DDDD-Profil, sonst "
                   "FITS-Kopf, sonst Sensorbreite der Kamera geteilt durch die Bildbreite des kalibrierten "
                   "Referenzbilds. Ohne Maßstab wird blind über alle Maßstäbe gelöst (langsamer).",
                   row=0, column=2, sticky="w", padx=(0, 6))
        self.f_pixel = NumberField(grid, 0.0, float, 0.0, 30.0)
        self.f_pixel.entry.grid(row=0, column=3, sticky="w", padx=(0, 16))
        help_label(grid, "SIP-Ordnung", "Polynomgrad der Verzeichnung beim Lösen (3 = kubisch, bei starken "
                   "Rändern 4).", row=0, column=4, sticky="w", padx=(0, 6))
        self.f_order = NumberField(grid, c.get("sip_order", 3), int, 2, 5, width=4)
        self.f_order.entry.grid(row=0, column=5, sticky="w")
        help_label(grid, "Referenzbild", "Bild, auf das registriert und dessen Lösung übernommen wird. Das "
                   "mittlere Bild hält bei nicht nachgeführten Serien den Abstand zu allen Bildern klein.",
                   row=1, column=0, sticky="w", padx=(0, 6), pady=(8, 0))
        ttk.Combobox(grid, textvariable=self.v_ref, state="readonly", width=16,
                     values=[_(t) for _k, t in REF_MODES]).grid(row=1, column=1, sticky="w", pady=(8, 0))
        help_label(grid, "Nummer", "Nur für „Bildnummer“: 1 = erstes kalibriertes Bild.",
                   row=1, column=2, sticky="w", padx=(0, 6), pady=(8, 0))
        self.f_refnum = NumberField(grid, c.get("ref_number", 1), int, 1, 100000, width=6)
        self.f_refnum.entry.grid(row=1, column=3, sticky="w", pady=(8, 0))
        sip = ttk.Checkbutton(grid, text="SIP übernehmen", variable=self.v_sip)
        sip.grid(row=1, column=4, columnspan=2, sticky="w", pady=(8, 0))
        from aaaa_common.ui_common import tip
        tip(sip, _("Die SIP-Verzeichnung des Referenzbilds mit in den Stack schreiben. Aus: nur die lineare "
                   "Lösung, weil register -disto die Bilder vermutlich entzerrt (noch nicht mit echten Daten "
                   "geprüft)."))
        r += 1
        ttk.Label(outer, textvariable=self.v_hint, style="Muted.TLabel", wraplength=820).grid(
            row=r, column=0, columnspan=3, sticky="w", pady=(8, 4))
        r += 1
        bar = ttk.Frame(outer)
        bar.grid(row=r, column=0, columnspan=3, sticky="w", pady=(4, 8))
        self.b_start = ttk.Button(bar, text="Stacken", style="Accent.TButton", command=self.start)
        self.b_start.pack(side="left")
        self.b_cancel = ttk.Button(bar, text="Abbrechen", command=self.cancel, state="disabled")
        self.b_cancel.pack(side="left", padx=8)
        ttk.Button(bar, text="Ordner öffnen", command=self.open_dir).pack(side="left")
        r += 1
        self.logp = LogPanel(outer, height=12)
        self.logp.grid(row=r, column=0, columnspan=3, sticky="nsew")
        outer.rowconfigure(r, weight=1)
        self._update_state()

    def _switch_language(self):
        lang = self.cb_lang.key()
        if self.worker.busy() or lang == i18n.LANG:
            self.cb_lang.setCurrentIndex(self.cb_lang.findData(i18n.LANG))
            return
        settings = self.settings()
        state = dict(stack_dir=self.v_dir.get(), variant=settings.variant, disto_source=settings.disto_source,
                     profile=self.v_profile.get(), ref_mode=settings.ref_mode, ref_number=settings.ref_number,
                     sip_order=settings.sip_order, include_sip=settings.include_sip)
        log = self.logp.text.q.toPlainText()
        self.cfg["language"] = lang
        save_config(self.cfg)
        i18n.set_language(lang)
        for child in self.root.winfo_children():
            child.destroy()
        self._build(state)
        self.f_focal.set(settings.focal_mm)
        self.f_pixel.set(settings.pixel_um)
        self.logp.text.q.setPlainText(log)
        self.worker.logp = self.logp

    # ------------------------------------------------------------ helpers
    def _key(self, pairs, text):
        return next((k for k, t in pairs if _(t) == text), pairs[0][0])

    def _variant_key(self):
        return next((v.key for v in VARIANTS if _(v.label) == self.v_variant.get()), "lights")

    def _update_state(self):
        profile = self._key(SOURCES, self.v_source.get()) == "profile"
        self.cb_profile.configure(state="readonly" if profile else "disabled")
        if profile and not self.profiles:
            self.v_hint.set(_("Keine DDDD-Profile mit Verzeichnungsdatei gefunden."))

    def choose_dir(self):
        path = filedialog.askdirectory(title=_("Ordner oberhalb von lights auswählen"),
                                       initialdir=self.v_dir.get() or None)
        if path:
            self.v_dir.set(path)
            self.folder_changed()

    def folder_changed(self):
        d = self.v_dir.get().strip()
        if not os.path.isdir(d):
            return
        self.v_variant.set(_(VARIANT_BY_KEY[detect_variant(d)].label))
        from aaaa_common.project import list_images
        lights = list_images(os.path.join(d, "lights")) if os.path.isdir(os.path.join(d, "lights")) else []
        if not lights:
            self.v_hint.set(_("Kein Ordner lights mit Bildern gefunden."))
            return
        # overrides belong to one folder: back to automatic
        self.f_focal.set(0.0)
        self.f_pixel.set(0.0)
        g = resolve_scale(lights[0], None, self.store)
        if g.profile is not None:
            self.v_profile.set(g.profile["id"])
        self.v_hint.set(_("{n} Lights · automatisch: {s}", n=len(lights),
                          s=describe(g, "Pixelgröße folgt beim Lauf aus dem kalibrierten Bild"))
                        + (_(" · Profil {p}", p=g.profile["id"]) if g.profile else ""))

    def settings(self):
        prof = next((p for p in self.profiles if p["id"] == self.v_profile.get()), None)
        return Settings(variant=self._variant_key(), disto_source=self._key(SOURCES, self.v_source.get()),
                        profile_wcs=prof["_wcs"] if prof else "", focal_mm=self.f_focal.get(),
                        pixel_um=self.f_pixel.get(), ref_mode=self._key(REF_MODES, self.v_ref.get()),
                        ref_number=self.f_refnum.get(1), sip_order=self.f_order.get(3),
                        include_sip=bool(self.v_sip.get()))

    def _save_cfg(self, s: Settings):
        self.cfg[CFG_KEY] = dict(stack_dir=self.v_dir.get().strip(), variant=s.variant,
                                 disto_source=s.disto_source, profile=self.v_profile.get(),
                                 ref_mode=s.ref_mode,
                                 ref_number=s.ref_number, sip_order=s.sip_order, include_sip=s.include_sip)
        try:
            save_config(self.cfg)
        except OSError:
            pass

    # ------------------------------------------------------------ run
    def start(self):
        d = self.v_dir.get().strip()
        if not os.path.isdir(d):
            messagebox.showerror(TITLE, _("Bitte einen vorhandenen Stack-Ordner auswählen."))
            return
        s = self.settings()
        from aaaa_common.siril_adapter import DryRunner, SirilRunner
        probe = WidefieldPipeline(DryRunner(log=lambda m: None), d, s)
        try:
            probe.check()
        except ValueError as e:
            messagebox.showerror(TITLE, str(e))
            return
        self._save_cfg(s)
        self.b_start.configure(state="disabled")
        self.b_cancel.configure(state="normal")

        def job(w):
            logfile = open_log(d)

            def log(msg):
                logfile.write(msg + "\n")
                w.log(msg)
            try:
                if self.siril is None:
                    log(_("Keine Siril-Verbindung – Trockenlauf, die Befehle werden nur protokolliert."))
                    runner = DryRunner(log=log)
                else:
                    runner = SirilRunner(self.siril, log=log, progress=w.progress)
                runner.cancel = w.cancel
                return WidefieldPipeline(runner, d, s, log=log, store=self.store).run()
            finally:
                logfile.close()

        self.worker.start(job, on_done=self.done, title=_("WWWW läuft …"))

    def done(self, ok, res):
        self.b_start.configure(state="normal")
        self.b_cancel.configure(state="disabled")
        if ok and res:
            self.v_hint.set(_("Fertig: {f}", f=os.path.basename(res)))

    def cancel(self):
        self.worker.cancel.set()
        self.logp.write(_("Abbruch angefordert – endet nach dem laufenden Siril-Befehl."))

    def open_dir(self):
        d = self.v_dir.get().strip()
        if os.path.isdir(d):
            open_folder(d)

    def close(self):
        if self.worker.busy():
            messagebox.showinfo(TITLE, _("WWWW läuft noch. Abbrechen oder warten, bis der Lauf beendet ist."))
            return
        self.root.destroy()


def main():
    i18n.set_language(load_config().get("language") or i18n.detect_language())
    i18n.install()
    from aaaa_common.profiles import ProfileStore, default_store_root
    siril, msg = connect_siril()
    try:
        store = ProfileStore(default_store_root())
    except OSError:
        store = None
    root = tk.Tk()
    win = WwwwWindow(root, siril, store)
    win.logp.write(msg)
    if win.v_dir.get():
        win.folder_changed()
    root.mainloop()
