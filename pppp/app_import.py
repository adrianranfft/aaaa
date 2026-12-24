"""Dialog "Automatic import": read the night folder, check and name groups, create panels."""

from __future__ import annotations

import os
from aaaa_common import desktop
if desktop.qt:
    from aaaa_common import qt_controls as tk
else:
    import tkinter as tk
if desktop.qt:
    from aaaa_common.qt_controls import ttk, filedialog, messagebox
else:
    from tkinter import ttk, filedialog, messagebox

from aaaa_common import ui_common as U
from pppp import autoimport as A
from aaaa_common.i18n import _

KINDS = {"light": "Lights", "dark": "Darks", "flat": "Flats", "bias": "Bias", "darkflat": "Dark-Flats"}


class ImportDialog:
    def __init__(self, app):
        self.app = app
        self.groups = []
        self.top = tk.Toplevel(app.root)
        self.top.title(_("Automatischer Import"))
        self.top.configure(bg=U.PANEL)
        self.top.geometry("1180x640")
        self._build()

    def _build(self):
        f = ttk.Frame(self.top, padding=10)
        f.pack(fill="both", expand=True)
        r1 = ttk.Frame(f)
        r1.pack(fill="x")
        U.help_label(r1, "Nacht-Ordner", "Ordner mit allen Aufnahmen einer Nacht (Unterordner erlaubt). Bildtypen "
                                          "über Ordnernamen (dark, flat, bias/offset, darkflat), alles andere "
                                          "gilt als Lights.").pack(side="left")
        self.v_dir = tk.StringVar()
        ttk.Entry(r1, textvariable=self.v_dir, width=60).pack(side="left", padx=6, fill="x", expand=True)
        ttk.Button(r1, text="Wählen …", command=self._pick).pack(side="left")
        U.help_label(r1, "Zeitlücke (min)", "Eine Pause länger als diese Zeit beginnt ein neues Panel (Schwenk). "
                                            "Mindestens drei Belichtungszeiten.").pack(side="left", padx=(12, 4))
        self.nf_gap = U.NumberField(r1, 3.0, float, width=5)
        self.nf_gap.entry.pack(side="left")
        ttk.Button(r1, text="Lesen", style="Accent.TButton", command=self._scan).pack(side="left", padx=6)

        cols = ("use", "kind", "n", "span", "cam", "mode", "note")
        self.tv = ttk.Treeview(f, columns=cols, show="tree headings", height=16)
        self.tv.heading("#0", text="Name")
        self.tv.column("#0", width=200)
        for c, t, w in (("use", "Übernehmen", 80), ("kind", "Typ", 80), ("n", "Bilder", 60),
                        ("span", "Zeit", 140), ("cam", "Kamera · Objektiv · Brennweite · ISO · Belichtung", 330),
                        ("mode", "Modus", 90), ("note", "Hinweis", 170)):
            self.tv.heading(c, text=t)
            self.tv.column(c, width=w, stretch=c in ("cam", "note"))
        self.tv.pack(fill="both", expand=True, pady=8)
        self.tv.bind("<<TreeviewSelect>>", lambda _e: self._select())

        ed = ttk.Frame(f)
        ed.pack(fill="x")
        ttk.Label(ed, text="Name").pack(side="left")
        self.v_name = tk.StringVar()
        ttk.Entry(ed, textvariable=self.v_name, width=28).pack(side="left", padx=6)
        self.v_mode = tk.StringVar()
        ttk.Combobox(ed, textvariable=self.v_mode, state="readonly", width=12,
                     values=[_("Himmel"), _("Vordergrund")]).pack(side="left")
        self.v_use = tk.BooleanVar(value=True)
        ttk.Checkbutton(ed, text="übernehmen", variable=self.v_use).pack(side="left", padx=8)
        ttk.Button(ed, text="Ändern", command=self._apply_edit).pack(side="left")
        b = ttk.Button(ed, text="Gruppen lösen und benennen", command=self._solve)
        U.tip(b, "Je Gruppe das mittlere Bild schnell lösen (Astrometry.net mit Bildmaßstab aus EXIF und "
                 "Ausrüstung) und nach Objekt oder Sternbild benennen. Nicht lösbare Gruppen werden als "
                 "Vordergrund vorgeschlagen.")
        b.pack(side="right")
        bot = ttk.Frame(f)
        bot.pack(fill="x", pady=(8, 0))
        ttk.Button(bot, text="Abbrechen", command=self.top.destroy).pack(side="right")
        ttk.Button(bot, text="Panels anlegen", style="Accent.TButton", command=self._create).pack(side="right", padx=6)

    def _pick(self):
        d = filedialog.askdirectory(parent=self.top, title=_("Nacht-Ordner wählen"))
        if d:
            self.v_dir.set(d)

    def _scan(self):
        root = self.v_dir.get().strip()
        if not os.path.isdir(root) or self.app.worker.busy():
            return
        gap = self.nf_gap.get(3.0)

        def job(w):
            w.log(_("Lese {d} …", d=root))
            return A.group_images(A.scan(root, w.log), gap)

        def done(ok, res):
            if ok:
                self.groups = res
                self._fill()
        self.app.worker.start(job, on_done=done, title="Lese EXIF …")

    def _fill(self):
        self.tv.delete(*self.tv.get_children())
        for k, g in enumerate(self.groups):
            sm = g.summary()
            cam = f"{sm['camera']} · {sm['lens']} · {sm['focal']:g} mm · ISO {sm['iso']} · {sm['exposure']:g} s"
            self.tv.insert("", "end", iid=str(k), text=g.name,
                           values=("☑" if g.include else "☐", _(KINDS[g.kind]), sm["n"], sm["span"], cam,
                                   (_("Himmel") if g.mode == "sky" else _("Vordergrund")) if g.kind == "light" else "",
                                   g.note))

    def _select(self):
        sel = self.tv.selection()
        if not sel:
            return
        g = self.groups[int(sel[0])]
        self.v_name.set(g.name)
        self.v_mode.set(_("Himmel") if g.mode == "sky" else _("Vordergrund"))
        self.v_use.set(g.include)

    def _apply_edit(self):
        sel = self.tv.selection()
        if not sel:
            return
        g = self.groups[int(sel[0])]
        g.name = self.v_name.get().strip() or g.name
        g.mode = "sky" if self.v_mode.get() == _("Himmel") else "foreground"
        g.include = bool(self.v_use.get())
        self._fill()
        self.tv.selection_set(sel)

    def _solve(self):
        lights = [g for g in self.groups if g.kind == "light"]
        if not lights or self.app.worker.busy():
            return
        if self.app.siril is None:
            messagebox.showinfo("PPPP", _("Ohne Verbindung zu Siril kann nicht gelöst werden."), parent=self.top)
            return
        eq = self.app.store.equipment

        def job(w):
            from aaaa_common.siril_adapter import solve_center
            r = self.app._make_runner(w)
            for k, g in enumerate(lights):
                w.progress(g.name, k / len(lights))
                f0 = g.files[0]
                cam = next((c for c in eq.cameras if c.exif_model and c.exif_model.upper() == (f0.model or "").upper()),
                           None)
                px = cam.pixel_um if cam and cam.pixel_um else None
                res = A.quick_solve(g, lambda p: solve_center(r, p, f0.focal_mm or None, px), w.log)
                w.log(f"  {g.name}: " + (f"RA {res[0]:.1f}°, Dec {res[1]:+.1f}°" if res else _("nicht gelöst")))
            A.match_overlays(self.groups)
            A.unique_names(self.groups)
            return True
        self.app.worker.start(job, on_done=lambda ok, _r: self._fill(), title="Gruppen lösen …")

    def _create(self):
        if not self.groups:
            return
        pr = self.app.project
        panels, sets = A.apply(pr, self.groups, log=self.app.logp.write)
        m = self.app._matcher()
        for pn in panels:
            for fol in pn.folders:
                if not fol.calib:
                    cs, _why = m.suggest(fol.path)
                    if cs:
                        fol.calib = cs.id
        self.app._mark_dirty()
        self.app._refresh_all()
        self.app.logp.write(_("Import: {p} Panel(s), {s} Kalibriersatz/-sätze angelegt.", p=len(panels), s=len(sets)))
        self.top.destroy()
