"""DDDD window (lens profiles): overview (list by camera), equipment, create profile."""

from __future__ import annotations

import os
import time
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
from aaaa_common.i18n import _, LANGUAGES
from aaaa_common import i18n
from aaaa_common.profiles import ProfileStore, Camera, Lens, Filter, combo_id, slug

STATUS = {
    "ok": ("● vorhanden", "#a9dcbd"),
    "unsicher": ("◐ unsicher", "#f0c48a"),
    "groesse": ("✕ Größe passt nicht", "#c9bcf5"),
    "fehlt": ("○ fehlt", "#f2a19b"),
    "stufe2": ("Stufe 2 (Fisheye)", "#a7adb5"),
}
HELP_STATUS = ("Je Kamera stehen hier die Kombinationen aus Objektiv und Filter, die du brauchst, plus alle "
               "vorhandenen Profile.\n\n● vorhanden: Profil passt (Datum, Restfehler).\n◐ unsicher: Sterne decken "
               "das Bild nicht ganz ab – mit weiteren Bildern neu messen.\n✕ Größe passt nicht: Profil-Bildgröße ≠ "
               "Kamera (z. B. Crop-Modus, Lightroom-TIFF).\n○ fehlt: gewünscht, aber noch nicht gemessen.\n"
               "\nNeue Kombination: „+ Kombination“. Nicht mehr "
               "benötigt: „Aus Liste entfernen“.")


def _kv(label, value, width=20):
    return f"{(_(label) + ':'):<{width}}{value}"


def _name(lst_get, iid):
    o = lst_get(iid)
    return o.name if o else iid


class ProfilesWindow:
    def __init__(self, top, store: ProfileStore, siril=None, on_close=None):
        self.top = top
        self.store = store
        self.siril = siril
        self.on_close = on_close
        self.sel = None              # (camera, lens, filter)
        self.result = None           # last measurement
        top.title("DDDD – Distortion Dossier & Data Depot")
        top.geometry("1200x820")
        U.apply_style(top)
        hdr = ttk.Frame(top, padding=(14, 10))
        hdr.pack(fill="x")
        title_row = ttk.Frame(hdr)
        title_row.pack(fill="x")
        ttk.Label(title_row, text="DDDD – Distortion Dossier & Data Depot", style="Title.TLabel").pack(side="left")
        self.root_lbl = ttk.Label(hdr, text="", style="Muted.TLabel")
        self.root_lbl.pack(anchor="w")
        if on_close is None:      # started standalone: own language choice
            if not desktop.qt:
                self.v_lang = tk.StringVar(value=dict(LANGUAGES)[i18n.LANG])
                lcb = ttk.Combobox(hdr, textvariable=self.v_lang, state="readonly", width=9,
                                   values=[n for _k, n in LANGUAGES])
                lcb.place(relx=1.0, rely=0.0, anchor="ne")
                lcb.bind("<<ComboboxSelected>>", lambda _e: self._switch_language())
                U.tip(lcb, "Sprache wechseln: Die Oberfläche wird neu aufgebaut.")
            if desktop.qt:
                from aaaa_common.qt_language import LanguageChoice
                self.cb_lang = LanguageChoice(i18n.LANG, self._switch_language).at_right(title_row.q.layout())
        body = ttk.PanedWindow(top, orient="vertical")
        body.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.nb = ttk.Notebook(body)
        body.add(self.nb, weight=4)
        self.t_over = ttk.Frame(self.nb, padding=8)
        self.t_eq = ttk.Frame(self.nb, padding=8)
        self.t_new = ttk.Frame(self.nb, padding=8)
        self.nb.add(self.t_over, text="Übersicht")
        self.nb.add(self.t_eq, text="Ausrüstung")
        self.nb.add(self.t_new, text="Profil erstellen")
        self.logp = U.LogPanel(body, height=6)
        body.add(self.logp, weight=1)
        self.worker = U.Worker(top, self.logp, siril)
        self._build_overview()
        self._build_equipment()
        self._build_new()
        self.refresh()
        top.protocol("WM_DELETE_WINDOW", self._close)

    def _switch_language(self):
        lang = self.cb_lang.key() if desktop.qt else {n: k for k, n in LANGUAGES}.get(self.v_lang.get(), "de")
        if lang == i18n.LANG:
            return
        i18n.set_language(lang)
        cfg = U.load_config()
        cfg["language"] = lang
        U.save_config(cfg)
        sel, tab = self.sel, self.nb.index(self.nb.select())
        for c in self.top.winfo_children():
            c.destroy()
        self.__init__(self.top, self.store, self.siril, self.on_close)
        self.nb.select(tab)
        if sel and self.ltree.exists("|".join(sel)):
            self.ltree.selection_set("|".join(sel))

    def _close(self):
        if self.worker.busy() and not messagebox.askyesno("DDDD", "Messung läuft noch. Schließen?",
                                                          parent=self.top):
            return
        self.top.destroy()
        if self.on_close:
            self.on_close()

    def refresh(self):
        n = len(self.store.list_profiles())
        self.root_lbl.configure(text=f"{self.store.root} · " + _("{n} Profile", n=n))
        self._fill_list()
        self._fill_equipment()
        self._fill_new_combos()

    # =================================================================== overview
    def _build_overview(self):
        f = self.t_over
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=(0, 8))
        U.help_label(bar, "Profile nach Kamera", HELP_STATUS).pack(side="left")
        ttk.Button(bar, text="+ Profil erstellen", style="Accent.TButton",
                   command=self._remeasure).pack(side="right", padx=2)
        ttk.Button(bar, text=".wcs importieren …", command=self._import_wcs).pack(side="right", padx=2)
        b = ttk.Button(bar, text="+ Kombination …", command=self._add_combo)
        U.tip(b, "Eine Kombination aus Kamera, Objektiv und Filter in die Liste aufnehmen, die ein Profil braucht. "
                 "Ein neuer Filter kann dabei direkt eingetippt werden.")
        b.pack(side="right", padx=2)
        pw = ttk.PanedWindow(f, orient="horizontal")
        pw.pack(fill="both", expand=True)
        lf = ttk.Frame(pw)
        pw.add(lf, weight=5)
        cols = ("status", "date", "rms", "cov", "size")
        self.ltree = ttk.Treeview(lf, columns=cols, show="tree headings", selectmode="browse")
        self.ltree.heading("#0", text="Kamera / Objektiv · Filter")
        self.ltree.column("#0", width=300)
        for c, t, w in (("status", "Status", 150), ("date", "gemessen", 90), ("rms", "Restfehler", 80),
                        ("cov", "Abdeckung", 80), ("size", "Bildgröße", 100)):
            self.ltree.heading(c, text=t)
            self.ltree.column(c, width=w, stretch=False)
        for st, (_t, fg) in STATUS.items():
            self.ltree.tag_configure(st, foreground=fg)
        self.ltree.tag_configure("cam", font=("", 10, "bold"))
        sb = ttk.Scrollbar(lf, command=self.ltree.yview)
        self.ltree.configure(yscrollcommand=sb.set)
        self.ltree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.ltree.bind("<<TreeviewSelect>>", lambda _e: self._on_select())
        self.ltree.bind("<Double-1>", lambda _e: self._remeasure())

        det = ttk.Frame(pw, padding=(10, 0, 0, 0))
        pw.add(det, weight=3)
        self.det_title = ttk.Label(det, text="Eintrag wählen", style="Title.TLabel", wraplength=420)
        self.det_title.pack(anchor="w")
        self.det_text = tk.Text(det, height=11, width=46, bg=U.FIELD, fg=U.TEXT, relief="flat", wrap="word",
                                font=("Consolas", 9))
        self.det_text.pack(fill="x", pady=(6, 6))
        self.cov = tk.Canvas(det, width=264, height=160, bg=U.FIELD, highlightthickness=0)
        self.cov.pack(anchor="w")
        U.tip(self.cov, "Sternabdeckung: Anzahl verwendeter Sterne je Bildbereich (oben = Bild oben). "
                        "Rot = keine Sterne, gelb = wenige.")
        bb = ttk.Frame(det)
        bb.pack(fill="x", pady=(8, 0))
        bb2 = ttk.Frame(det)
        bb2.pack(fill="x", pady=(4, 0))
        ttk.Button(bb, text="Neu messen", command=self._remeasure).pack(side="left")
        ttk.Button(bb, text="Ordner öffnen", command=self._open_dir).pack(side="left", padx=4)
        b = ttk.Button(bb2, text="Aus Liste entfernen", command=self._remove_combo)
        U.tip(b, "Kombination wird nicht mehr benötigt. Ein vorhandenes Profil bleibt erhalten und erscheint "
                 "weiter in der Liste, bis es gelöscht wird.")
        b.pack(side="left")
        ttk.Button(bb2, text="Profil löschen", style="Danger.TButton", command=self._delete).pack(side="left", padx=4)

    def _fill_list(self):
        eq = self.store.equipment
        open_state = {i: self.ltree.item(i, "open") for i in self.ltree.get_children()}
        self.ltree.delete(*self.ltree.get_children())
        groups = self.store.overview()
        if not groups:
            self.ltree.insert("", "end", iid="_leer", text="Noch keine Kamera erfasst – Reiter „Ausrüstung“")
            return
        for g in groups:
            cid = g["camera"]
            ents = g["entries"]
            n_ok = sum(e["status"] == "ok" for e in ents)
            cam = eq.camera(cid)
            label = cam.name if cam else _("{cid} (nicht in Ausrüstung)", cid=cid)
            self.ltree.insert("", "end", iid=f"cam:{cid}", text=label, open=open_state.get(f"cam:{cid}", True),
                              values=(_("{ok} von {n} vorhanden", ok=n_ok, n=len(ents)) if ents else _("keine Einträge"),
                                      "", "", "", f"{cam.width}×{cam.height}" if cam and cam.width else ""),
                              tags=("cam",))
            for e in ents:
                p = e["profile"] or {}
                q = p.get("quality") or {}
                txt, _fg = STATUS[e["status"]]
                iid = f"{cid}|{e['lens']}|{e['filter']}"
                self.ltree.insert(f"cam:{cid}", "end", iid=iid,
                                  text=f"{_name(eq.lens, e['lens'])} · {_name(eq.filter, e['filter'])}",
                                  values=(_(txt) + ("" if e["wanted"] else _("  (nicht in Liste)")),
                                          (p.get("created") or "")[:10],
                                          f"{q['rms_px']} px" if q.get("rms_px") is not None else "",
                                          q.get("coverage_cells", ""),
                                          f"{p['width']}×{p['height']}" if p.get("width") else ""),
                                  tags=(e["status"],))
        if self.sel and self.ltree.exists("|".join(self.sel)):
            self.ltree.selection_set("|".join(self.sel))
            self.ltree.see("|".join(self.sel))

    def _on_select(self):
        sel = self.ltree.selection()
        if not sel or sel[0].startswith("cam:") or sel[0] == "_leer":
            self.sel = None
            self.det_title.configure(text="Eintrag wählen")
            self.det_text.delete("1.0", "end")
            self.cov.delete("all")
            return
        self._show(tuple(sel[0].split("|")))

    def _show(self, key):
        self.sel = key
        cam, lens, flt = key
        eq = self.store.equipment
        p = self.store.get(combo_id(cam, lens, flt))
        self.det_title.configure(text=f"{_name(eq.camera, cam)} · {_name(eq.lens, lens)} · {_name(eq.filter, flt)}")
        self.det_text.delete("1.0", "end")
        self.cov.delete("all")
        if not p:
            self.det_text.insert("end", "Noch kein Profil. „Neu messen“ öffnet „Profil erstellen“ mit dieser "
                                        "Kombination.")
            return
        q = p.get("quality") or {}
        h = q.get("hugin") or {}
        lines = [_kv("gemessen", p.get("created")),
                 _kv("Bildgröße", f"{p.get('width')} × {p.get('height')}"),
                 _kv("Quellbilder", ", ".join(p.get("sources", [])) or "–")]
        if q.get("imported"):
            lines.append(_("importiert (SIP-Ordnung {o}), keine Qualitätsdaten", o=q.get("sip_order")))
        elif (p.get("model") or {}).get("projection") == "fisheye":
            m = p["model"]
            lines += [_kv("Projektion", _("Fisheye (k1 = {k1:.4f}, k2 = {k2:.4f})", k1=m.get("k1", 0), k2=m.get("k2", 0))),
                      _kv("Restfehler", f"{q.get('rms_px')} px RMS · max {q.get('max_px')} px"),
                      _kv("Sterne", q.get("stars")),
                      _kv("Abdeckung", q.get("coverage_cells")),
                      _kv("SIP für Siril", "—"),
                      _kv("Hugin a/b/c", "—")]
        else:
            lines += [_kv("Restfehler", f"{q.get('rms_px')} px RMS · max {q.get('max_px')} px"),
                      _kv("Sterne", q.get("stars")),
                      _kv("Abdeckung", q.get("coverage_cells")),
                      _kv("Korrektur Rand", f"max {q.get('edge_correction_px')} px"),
                      _kv("SIP für Siril", _("Ordnung {o} · Abweichung {e} px", o=q.get("sip_order"),
                                             e=q.get("sip_err_px"))),
                      _kv("Hugin a/b/c", f"{h.get('a', 0):.5f} / {h.get('b', 0):.5f} / {h.get('c', 0):.5f}"),
                      _kv("Hugin Bildwinkel v", f"{h.get('v', 0):.2f}°")]
        self.det_text.insert("end", "\n".join(lines))
        if q.get("coverage"):
            self._draw_coverage(self.cov, q["coverage"])

    @staticmethod
    def _draw_coverage(canvas, grid):
        canvas.delete("all")
        rows, cols = len(grid), len(grid[0])
        W, H = int(canvas["width"]), int(canvas["height"])
        cw, ch = W / cols, H / rows
        for r in range(rows):
            for c in range(cols):
                n = grid[rows - 1 - r][c]      # image top = top
                col = "#4a2a2a" if n == 0 else "#4a4126" if n < 10 else "#2d6a48" if n < 25 else "#2f8f5b"
                canvas.create_rectangle(c * cw + 2, r * ch + 2, (c + 1) * cw - 2, (r + 1) * ch - 2, fill=col,
                                        outline="")
                canvas.create_text((c + .5) * cw, (r + .5) * ch, text=str(n), fill="#e7e9ec", font=("", 9))

    def _add_combo(self):
        eq = self.store.equipment
        if not eq.cameras or not eq.lenses:
            messagebox.showinfo("DDDD", "Bitte zuerst im Reiter „Ausrüstung“ Kamera und Objektiv anlegen.",
                                parent=self.top)
            return
        dlg = tk.Toplevel(self.top)
        dlg.title("Kombination hinzufügen")
        dlg.configure(bg=U.PANEL)
        dlg.transient(self.top)
        cur = self.ltree.selection()
        cur_cam = cur[0][4:] if cur and cur[0].startswith("cam:") else (self.sel[0] if self.sel else None)
        v_cam = tk.StringVar(value=_name(eq.camera, cur_cam) if cur_cam and eq.camera(cur_cam) else eq.cameras[0].name)
        v_lens = tk.StringVar(value=eq.lenses[0].name)
        v_flt = tk.StringVar(value=eq.filters[0].name if eq.filters else "ohne Filter")
        rows = (("Kamera", v_cam, [c.name for c in eq.cameras], "readonly"),
                ("Objektiv", v_lens, [x.name for x in eq.lenses], "readonly"),
                ("Filter", v_flt, [x.name for x in eq.filters], "normal"))
        for r, (lab, var, vals, state) in enumerate(rows):
            ttk.Label(dlg, text=lab).grid(row=r, column=0, sticky="w", padx=10, pady=4)
            ttk.Combobox(dlg, textvariable=var, values=vals, state=state, width=30).grid(row=r, column=1, padx=10,
                                                                                         pady=4)
        ttk.Label(dlg, text="Neuer Filter? Einfach den Namen eintippen.", style="Muted.TLabel").grid(
            row=3, column=0, columnspan=2, sticky="w", padx=10)

        def ok():
            cam = next(c for c in eq.cameras if c.name == v_cam.get())
            lens = next(x for x in eq.lenses if x.name == v_lens.get())
            fname = v_flt.get().strip()
            if not fname:
                return
            flt = next((x for x in eq.filters if x.name == fname), None)
            if flt is None:
                base, n = slug(fname), 2
                fid = base
                while eq.filter(fid):
                    fid, n = f"{base}-{n}", n + 1
                flt = Filter(fid, fname)
                eq.filters.append(flt)
                self.store.save_equipment()
            self.store.add_wanted(cam.id, lens.id, flt.id)
            dlg.destroy()
            self.sel = (cam.id, lens.id, flt.id)
            self.refresh()
            self._show(self.sel)
        ttk.Button(dlg, text="Hinzufügen", style="Accent.TButton", command=ok).grid(row=4, column=1, sticky="e",
                                                                                   padx=10, pady=10)

    def _remove_combo(self):
        if not self.sel:
            return
        self.store.remove_wanted(*self.sel)
        self.refresh()

    def _open_dir(self):
        if self.sel:
            d = self.store.profile_dir(combo_id(*self.sel))
            U.open_folder(d if os.path.isdir(d) else self.store.root)

    def _delete(self):
        if not self.sel:
            return
        cid = combo_id(*self.sel)
        d = self.store.profile_dir(cid)
        if not os.path.isdir(d):
            return
        if messagebox.askyesno("DDDD", "Profil ins Archiv verschieben?", parent=self.top):
            import shutil
            arch = os.path.join(self.store.root, "_archive", f"{cid}_{time.strftime('%Y%m%d-%H%M%S')}")
            os.makedirs(os.path.dirname(arch), exist_ok=True)
            shutil.move(d, arch)
            self.refresh()
            if self.ltree.exists("|".join(self.sel)):
                self._show(self.sel)

    def _remeasure(self):
        eq = self.store.equipment
        if self.sel:
            cam, lens, flt = self.sel
            if eq.camera(cam):
                self.v_ncam.set(eq.camera(cam).name)
            if eq.lens(lens):
                self.v_nlens.set(eq.lens(lens).name)
            if eq.filter(flt):
                self.v_nfilter.set(eq.filter(flt).name)
        self.nb.select(self.t_new)

    def _import_wcs(self):
        if not self.sel:
            messagebox.showinfo("DDDD", "Bitte zuerst einen Eintrag (Objektiv · Filter) wählen oder mit "
                                                   "„+ Kombination“ anlegen.", parent=self.top)
            return
        p = filedialog.askopenfilename(parent=self.top, title=".wcs-Datei (z. B. aus Siril platesolve -disto)",
                                       filetypes=[("WCS", "*.wcs *.fit *.fits"), ("Alle", "*.*")])
        if p:
            self.store.import_wcs(*self.sel, p)
            self.store.add_wanted(*self.sel)
            self.refresh()
            self._show(self.sel)

    # =================================================================== equipment
    def _build_equipment(self):
        f = self.t_eq
        self.eq_trees = {}
        specs = (("cameras", "Kameras", ("name", "size", "exif"), ("Name", "Bildgröße (debayert)", "EXIF-Kamera")),
                 ("lenses", "Objektive", ("name", "focal", "exif"), ("Name", "Brennweite / Typ", "EXIF-Objektiv")),
                 ("filters", "Filter", ("name",), ("Name",)))
        for i, (key, title, cols, heads) in enumerate(specs):
            lf = ttk.LabelFrame(f, text=title, padding=6)
            lf.grid(row=0, column=i, sticky="nsew", padx=4)
            tv = ttk.Treeview(lf, columns=cols, show="headings", height=10)
            for c, h in zip(cols, heads):
                tv.heading(c, text=h)
                tv.column(c, width=140)
            tv.pack(fill="both", expand=True)
            tv.bind("<Double-1>", lambda _e, k=key: self._edit_eq(k))
            bb = ttk.Frame(lf)
            bb.pack(fill="x", pady=(6, 0))
            ttk.Button(bb, text="+ Neu", command=lambda k=key: self._edit_eq(k, new=True)).pack(side="left")
            ttk.Button(bb, text="Bearbeiten", command=lambda k=key: self._edit_eq(k)).pack(side="left", padx=4)
            ttk.Button(bb, text="Entfernen", command=lambda k=key: self._del_eq(k)).pack(side="left")
            self.eq_trees[key] = tv
            f.columnconfigure(i, weight=1 if key != "filters" else 0)
        f.rowconfigure(0, weight=1)
        ttk.Label(f, text="Tipp: Bei Kamera und Objektiv „Aus Bild lesen …“ übernimmt die EXIF-Kennung, damit "
                          "PPPP Profile automatisch vorschlägt.", style="Muted.TLabel").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(8, 0))

    def _fill_equipment(self):
        eq = self.store.equipment
        rows = {"cameras": [(c.id, (c.name, f"{c.width}×{c.height}" if c.width else "–", c.exif_model))
                            for c in eq.cameras],
                "lenses": [(x.id, (x.name, f"{x.focal_mm:g} mm · " + _("Fisheye" if x.kind == "fisheye" else "rechtwinklig"),
                                   x.exif_lens)) for x in eq.lenses],
                "filters": [(x.id, (x.name,)) for x in eq.filters]}
        for key, tv in self.eq_trees.items():
            tv.delete(*tv.get_children())
            for iid, vals in rows[key]:
                tv.insert("", "end", iid=iid, values=vals)

    def _edit_eq(self, key, new=False):
        eq = self.store.equipment
        tv = self.eq_trees[key]
        lst = getattr(eq, key)
        obj = None
        if not new:
            sel = tv.selection()
            if not sel:
                return
            obj = next(o for o in lst if o.id == sel[0])
        fields = {
            "cameras": [("name", "Name", str, "z. B. Nikon Z5 (astromod)"),
                        ("width", "Breite (px, debayert)", int, "Bildbreite nach dem Konvertieren in Siril"),
                        ("height", "Höhe (px, debayert)", int, "Bildhöhe nach dem Konvertieren in Siril"),
                        ("pixel_um", "Pixelgröße (µm)", float, "für die Brennweite in mm"),
                        ("exif_model", "EXIF-Kamera", str, "Kennung aus den Bilddaten, z. B. NIKON Z 5"),
                        ("note", "Notiz", str, "z. B. astromodifiziert"),
                        ("spcc_sensor", "SPCC-Sensor", str,
                         "Sensorname für die Farbkalibrierung genau wie in Sirils SPCC-Liste (Befehl "
                         "„spcc_list oscsensor“). Leer = SPCC nutzt Sirils Voreinstellung."),
                        ("spcc_lpf", "SPCC-Sperrfilter (DSLR)", str,
                         "Nur bei DSLR/DSLM: Sperrfilter wie in Sirils SPCC-Liste („spcc_list osclpf“). "
                         "Bei astromodifizierter Kamera z. B. „Full spectrum“ bzw. der eingebaute Ersatzfilter.")],
            "lenses": [("name", "Name", str, "z. B. Viltrox 16 mm f/1.8"),
                       ("focal_mm", "Brennweite (mm)", float, ""),
                       ("kind", "Objektivtyp", str, "Objektivtyp"),
                       ("exif_lens", "EXIF-Objektiv", str, "Kennung aus den Bilddaten")],
            "filters": [("name", "Name", str, "z. B. Hα 12 nm"),
                        ("spcc_filter", "SPCC-Filter", str,
                         "OSC-Filter für Sirils Farbkalibrierung"),
                        ("narrowband", "Schmalband (keine SPCC)", bool,
                         "Hα, OIII …: keine spektrophotometrische Kalibrierung, das Panel bekommt nur seine Farbe."),
                        ("color", "Farbe (red/teal/green/blue)", str,
                         "Zugeordnete Farbe für Schmalband: Hα → red, OIII → teal.")],
        }[key]
        dlg = tk.Toplevel(self.top)
        dlg.title("Neu" if new else "Bearbeiten")
        dlg.configure(bg=U.PANEL)
        dlg.transient(self.top)
        vars_ = {}
        for r, (attr, label, kind, hint) in enumerate(fields):
            U.help_label(dlg, label, hint or label, row=r, column=0, sticky="w", padx=10, pady=4)
            if attr in ("kind", "spcc_filter"):
                if attr == "kind":
                    choices = [("rectilinear", "rechtwinklig"), ("fisheye", "Fisheye")]
                    selected = "fisheye" if obj and obj.kind == "fisheye" else "rectilinear"
                else:
                    from aaaa_common.siril_adapter import osc_filter_names
                    selected = obj.spcc_filter if obj else ""
                    names = osc_filter_names()
                    if selected and selected not in names:
                        names.append(selected)
                    choices = [("", "Siril-Voreinstellung")] + [(name, name) for name in names]
                v = U.KeyCombo(dlg, choices, selected, width=34)
                v.grid(row=r, column=1, padx=10, pady=4, sticky="ew")
            elif kind is bool:
                v = tk.BooleanVar(value=bool(getattr(obj, attr)) if obj else False)
                ttk.Checkbutton(dlg, variable=v).grid(row=r, column=1, padx=10, pady=4, sticky="w")
            else:
                v = tk.StringVar(value=str(getattr(obj, attr)) if obj else "")
                ttk.Entry(dlg, textvariable=v, width=34).grid(row=r, column=1, padx=10, pady=4)
            vars_[attr] = (v, kind)

        def from_image():
            p = filedialog.askopenfilename(parent=dlg, title="Beispielbild (NEF/TIFF/FITS)")
            if not p:
                return
            from aaaa_common.exif import read_exif, camera_info
            ex = read_exif(p)
            if key == "cameras":
                if p.lower().endswith((".nef", ".nrw", ".cr2", ".cr3", ".arw", ".raf", ".orf", ".rw2", ".dng")):
                    try:
                        U.ensure_packages([("rawpy", "rawpy")])
                    except Exception:
                        pass
                ci = camera_info(p)
                model = ex.get("model") or ci.get("model")
                if model:
                    vars_["exif_model"][0].set(model)
                    if not vars_["name"][0].get():
                        vars_["name"][0].set(model.title())
                if ci["width"]:
                    vars_["width"][0].set(str(ci["width"]))
                    vars_["height"][0].set(str(ci["height"]))
                if ci["pixel_um"]:
                    vars_["pixel_um"][0].set(f"{ci['pixel_um']:g}")
                info.configure(text=_("Bildgröße aus: {a} · Pixelgröße aus: {b}",
                                      a=ci["size_source"] or "–", b=ci["pixel_source"] or "–")
                               + ("\n" + _("Ungefähr – bitte mit einem in Siril konvertierten Bild (FITS) prüfen.")
                                  if "EXIF" in ci["size_source"] or not ci["width"] else ""))
            if key == "lenses":
                if ex.get("lens"):
                    vars_["exif_lens"][0].set(ex["lens"])
                    if not vars_["name"][0].get():
                        vars_["name"][0].set(ex["lens"])
                if ex.get("focal_mm"):
                    vars_["focal_mm"][0].set(f"{ex['focal_mm']:g}")
        info = ttk.Label(dlg, text="", style="Muted.TLabel", wraplength=380, justify="left")
        info.grid(row=len(fields) + 1, column=0, columnspan=2, sticky="w", padx=10)
        if key != "filters":
            b = ttk.Button(dlg, text="Aus Bild lesen …", command=from_image)
            b.grid(row=len(fields), column=0, padx=10, pady=8, sticky="w")
            U.tip(b, "NEF/TIFF/FITS wählen. Am genauesten ist ein in Siril konvertiertes FITS: Größe und Pixelgröße "
                     "stehen dann exakt im Header.")

        def ok():
            vals = {}
            for attr, (v, kind) in vars_.items():
                if isinstance(v, U.KeyCombo):
                    vals[attr] = v.key()
                    continue
                if kind is bool:
                    vals[attr] = bool(v.get())
                    continue
                t = v.get().strip()
                try:
                    vals[attr] = kind(t.replace(",", ".")) if kind is not str else t
                except ValueError:
                    vals[attr] = kind(0)
            if not vals.get("name"):
                messagebox.showerror("Ausrüstung", "Name fehlt.", parent=dlg)
                return
            if key == "lenses" and vals.get("kind") not in ("rectilinear", "fisheye"):
                vals["kind"] = "rectilinear"
            if obj:
                for k, v in vals.items():
                    setattr(obj, k, v)
            else:
                base, n = slug(vals["name"]), 2
                iid = base
                while any(o.id == iid for o in lst):
                    iid, n = f"{base}-{n}", n + 1
                cls = {"cameras": Camera, "lenses": Lens, "filters": Filter}[key]
                lst.append(cls(id=iid, **vals))
            self.store.save_equipment()
            dlg.destroy()
            self.refresh()
        ttk.Button(dlg, text="Übernehmen", style="Accent.TButton", command=ok).grid(
            row=len(fields), column=1, padx=10, pady=8, sticky="e")

    def _del_eq(self, key):
        tv = self.eq_trees[key]
        sel = tv.selection()
        if not sel:
            return
        if not messagebox.askyesno("Ausrüstung", "Eintrag entfernen? Vorhandene Profile bleiben erhalten.",
                                   parent=self.top):
            return
        lst = getattr(self.store.equipment, key)
        lst[:] = [o for o in lst if o.id not in sel]
        self.store.save_equipment()
        self.refresh()

    # =================================================================== create profile
    def _build_new(self):
        f = self.t_new
        k = ttk.LabelFrame(f, text="1  Kombination", padding=8)
        k.pack(fill="x")
        self.v_ncam, self.v_nlens, self.v_nfilter = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.v_terms, self.v_sip, self.v_mag = tk.StringVar(value=_("radial k1–k3")), tk.StringVar(value="5"), \
            tk.StringVar(value="7,5")
        self.cb_ncam = ttk.Combobox(k, textvariable=self.v_ncam, state="readonly", width=24)
        self.cb_nlens = ttk.Combobox(k, textvariable=self.v_nlens, state="readonly", width=24)
        self.cb_nfilter = ttk.Combobox(k, textvariable=self.v_nfilter, width=16)
        U.tip(self.cb_nfilter, "Filter wählen oder einen neuen Namen eintippen – er wird beim Speichern angelegt.")
        for i, (t, w) in enumerate((("Kamera", self.cb_ncam), ("Objektiv", self.cb_nlens),
                                    ("Filter", self.cb_nfilter))):
            ttk.Label(k, text=t).grid(row=0, column=2 * i, sticky="w")
            w.grid(row=0, column=2 * i + 1, padx=(4, 14), sticky="w")
        U.help_label(k, "Modell", "radial k1–k3: Standard für rechtwinklige Objektive.\nradial k1–k2: wenn nur wenig "
                                  "Himmel gemessen werden kann (robuster).\n+ tangential: bei dezentriertem Objektiv.",
                     row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Combobox(k, textvariable=self.v_terms, state="readonly", width=24,
                     values=["radial k1–k3", "radial k1–k2", "radial k1–k3 + tangential"]).grid(
            row=1, column=1, padx=(4, 14), pady=(8, 0), sticky="w")
        U.help_label(k, "SIP-Ordnung", "Polynom für Siril. 5: so löst Siril selbst (Ecken ±0,4 px). 7: genauer "
                                       "(±0,03 px) – ob Siril 7 liest, beim ersten Test prüfen.",
                     row=1, column=2, sticky="w", pady=(8, 0))
        ttk.Combobox(k, textvariable=self.v_sip, state="readonly", width=6, values=["5", "6", "7"]).grid(
            row=1, column=3, padx=(4, 14), pady=(8, 0), sticky="w")
        U.help_label(k, "Katalog bis Mag", "Hipparcos-Sterne bis zu dieser Helligkeit (vollständig bis ca. 7,5). "
                                           "Wird online abgefragt und im Profilordner zwischengespeichert.",
                     row=1, column=4, sticky="w", pady=(8, 0))
        ttk.Entry(k, textvariable=self.v_mag, width=6).grid(row=1, column=5, padx=(4, 14), pady=(8, 0), sticky="w")

        b = ttk.LabelFrame(f, text="2  Bilder", padding=8)
        b.pack(fill="x", pady=(10, 0))
        self.ntree = ttk.Treeview(b, columns=("info",), show="tree headings", height=4)
        self.ntree.heading("#0", text="Datei")
        self.ntree.heading("info", text="Info")
        self.ntree.column("#0", width=420)
        self.ntree.pack(fill="both", expand=True)
        bb = ttk.Frame(b)
        bb.pack(fill="x", pady=(6, 0))
        ttk.Button(bb, text="+ Bilder …", command=self._add_images).pack(side="left")
        ttk.Button(bb, text="Entfernen", command=self._del_images).pack(side="left", padx=4)
        mb = ttk.Button(bb, text="Sterne messen", style="Accent.TButton", command=self._measure)
        mb.pack(side="left", padx=(12, 0))
        if desktop.qt:
            from PySide6.QtWidgets import QCheckBox
            self.keep_temp = QCheckBox(_("Temporäre Dateien behalten"), bb.q)
            bb.q.layout().addWidget(self.keep_temp)
        U.tip(mb, "NEF/TIFF: Siril konvertiert, debayert und löst jedes Bild blind (Astrometry.net). Bereits "
                  "gelöste FITS werden direkt verwendet. Danach gemeinsame Anpassung aller Bilder.")
        ttk.Label(b, text="Tipp: kurze Belichtungen ohne Strichspuren, Fokus wie beim Shooting. Kamera zwischen den "
                          "Bildern kippen/drehen (quer, hoch, über Kopf), damit der Himmel nacheinander alle Bereiche "
                          "füllt. Vordergrund darf im Bild sein.", style="Muted.TLabel", wraplength=1000,
                  justify="left").pack(anchor="w", pady=(6, 0))

        r = ttk.LabelFrame(f, text="3  Ergebnis", padding=8)
        r.pack(fill="x", pady=(10, 0))
        self.ncov = tk.Canvas(r, width=264, height=160, bg=U.FIELD, highlightthickness=0)
        self.ncov.grid(row=0, column=0, rowspan=2, sticky="nw")
        self.nres = tk.Text(r, height=9, width=70, bg=U.FIELD, fg=U.TEXT, relief="flat", font=("Consolas", 9))
        self.nres.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        self.save_btn = ttk.Button(r, text="Profil speichern", style="Accent.TButton", command=self._save_profile)
        self.save_btn.grid(row=1, column=1, sticky="e", pady=(8, 0))
        self.save_btn.state(["disabled"])
        r.columnconfigure(1, weight=1)

    def _fill_new_combos(self):
        eq = self.store.equipment
        self.cb_ncam.configure(values=[c.name for c in eq.cameras])
        self.cb_nlens.configure(values=[x.name for x in eq.lenses])
        self.cb_nfilter.configure(values=[x.name for x in eq.filters])
        if not self.v_nfilter.get() and eq.filters:
            self.v_nfilter.set(eq.filters[0].name)

    def _add_images(self):
        ps = filedialog.askopenfilenames(parent=self.top, title="Bilder für das Profil",
                                         filetypes=[("Bilder", "*.nef *.NEF *.tif *.tiff *.fit *.fits"),
                                                    ("Alle", "*.*")])
        if not ps:
            return
        from aaaa_common.exif import read_exif
        eq = self.store.equipment
        for p in ps:
            ex = read_exif(p) if not p.lower().endswith((".fit", ".fits")) else {}
            info = " · ".join(x for x in (ex.get("model"), ex.get("lens"),
                                          f"{ex.get('focal_mm', 0):g} mm" if ex.get("focal_mm") else "") if x)
            self.ntree.insert("", "end", text=p, values=(info or "FITS (gelöst?)",))
            if ex.get("model") and not self.v_ncam.get():
                cam = next((c for c in eq.cameras if c.exif_model.upper() == ex["model"].upper()), None)
                if cam:
                    self.v_ncam.set(cam.name)
            if ex.get("lens") and not self.v_nlens.get():
                ln = next((x for x in eq.lenses if x.exif_lens.upper() == ex["lens"].upper()), None)
                if ln:
                    self.v_nlens.set(ln.name)

    def _del_images(self):
        for i in self.ntree.selection():
            self.ntree.delete(i)

    def _combo(self):
        eq = self.store.equipment
        cam = next((c for c in eq.cameras if c.name == self.v_ncam.get()), None)
        lens = next((x for x in eq.lenses if x.name == self.v_nlens.get()), None)
        fname = self.v_nfilter.get().strip()
        flt = next((x for x in eq.filters if x.name == fname), None)
        if flt is None and fname:
            base, n = slug(fname), 2
            fid = base
            while eq.filter(fid):
                fid, n = f"{base}-{n}", n + 1
            flt = Filter(fid, fname)
            eq.filters.append(flt)
            self.store.save_equipment()
            self.cb_nfilter.configure(values=[x.name for x in eq.filters])
        return cam, lens, flt

    def _measure(self):
        files = [self.ntree.item(i, "text") for i in self.ntree.get_children()]
        if not files:
            messagebox.showinfo("DDDD", "Bitte Bilder hinzufügen.", parent=self.top)
            return
        cam, lens, flt = self._combo()
        if not (cam and lens and flt):
            messagebox.showinfo("DDDD", "Bitte Kamera, Objektiv und Filter wählen.", parent=self.top)
            return
        fits_only = all(f.lower().endswith((".fit", ".fits", ".fts")) for f in files)
        fish = lens.kind == "fisheye"
        if not fits_only and self.siril is None:
            messagebox.showerror("DDDD", "Für NEF/TIFF wird Siril benötigt (Konvertieren und Lösen). "
                                                    "Bitte das Skript aus Siril starten oder gelöste FITS wählen.",
                                 parent=self.top)
            return
        terms = {_("radial k1–k3"): ("k1k2k3", False), _("radial k1–k2"): ("k1k2", False),
                 _("radial k1–k3 + tangential"): ("k1k2k3", True)}.get(self.v_terms.get(), ("k1k2k3", False))
        try:
            mag = float(self.v_mag.get().replace(",", "."))
        except ValueError:
            mag = 7.5
        sip_order = int(self.v_sip.get())
        keep_temp = desktop.qt and self.keep_temp.isChecked()
        self.save_btn.state(["disabled"])
        self.result = None

        def job(w):
            U.ensure_packages([("astroquery", "astroquery")])
            if fits_only:
                return measure(w)
            from aaaa_common.siril_adapter import SirilRunner, profile_workspace
            runner = SirilRunner(self.siril, w.log, w.progress)
            runner.cancel = w.cancel
            with profile_workspace(runner, U.work_root(), keep_temp) as work:
                return measure(w, runner, work)

        def measure(w, runner=None, work=None):
            from dddd.profile_fit import measure_profile, profile_quality
            paths = files
            if runner is not None:
                from aaaa_common.siril_adapter import prepare_profile_frames
                focal = None
                if lens.focal_mm:
                    focal = lens.focal_mm
                else:
                    from aaaa_common.exif import read_exif
                    focal = read_exif(files[0]).get("focal_mm") or None
                if not (focal and cam.pixel_um):
                    w.log(_("Hinweis: Brennweite oder Pixelgröße unbekannt – Astrometry.net sucht über alle "
                            "Maßstäbe (langsam). In „Ausrüstung“ eintragen."))
                if fish:
                    from aaaa_common.siril_adapter import prepare_fisheye_frames
                    w.log(_("Fisheye: je Bild wird nur die Bildmitte gelöst, die Anpassung wächst von innen "
                            "nach außen."))
                    hint = 206.265 * cam.pixel_um / focal if (focal and cam.pixel_um) else 0.0
                    paths = prepare_fisheye_frames(runner, files, work, scale_hint=hint)
                else:
                    paths = prepare_profile_frames(runner, files, work, focal_mm=focal,
                                                   pixel_um=cam.pixel_um or None)
                if not paths:
                    raise RuntimeError("Kein Bild konnte gelöst werden.")
            w.progress("Anpassung …", None)
            res, grid, _frames = measure_profile(paths, maglim=mag,
                                                 cache_dir=os.path.join(self.store.root, "_katalog"),
                                                 terms=terms[0], tangential=terms[1], log=w.log,
                                                 projection="fisheye" if fish else "rectilinear")
            q, sip = profile_quality(res, grid, sip_order=sip_order)
            return dict(res=res, grid=grid, q=q, sip=sip, sources=files)
        self.worker.start(job, on_done=self._measured, title="Profil wird gemessen …")

    def _measured(self, ok, r):
        if not ok or not r:
            return
        self.result = r
        q = r["q"]
        m = r["res"].model
        h = q.get("hugin")
        sip_txt = _("Ordnung {o} · Abweichung {e} px", o=q["sip_order"], e=q["sip_err_px"]) if h else "—"
        hug_txt = f"{h['a']:.5f} / {h['b']:.5f} / {h['c']:.5f} · v = {h['v']:.2f}°" if h else "—"
        lines = [_kv("Restfehler", f"{q['rms_px']} px RMS · max {q['max_px']} px", 20),
                 _kv("Sterne gesamt", _("{n} aus {m} Bildern", n=q["stars"], m=len(q["per_frame"])), 20),
                 _kv("Brennweite", f"{m.f:.1f} px", 20) + (f" = {m.f * self._cam_pixel() / 1000:.2f} mm"
                                                     if self._cam_pixel() else ""),
                 _kv("Bildzentrum", f"{m.cx - (m.width - 1) / 2:+.1f} / {m.cy - (m.height - 1) / 2:+.1f} px", 20),
                 _kv("Korrektur Rand", f"max {q['edge_correction_px']} px", 20),
                 _kv("SIP für Siril", sip_txt, 20),
                 _kv("Hugin a/b/c", hug_txt, 20),
                 _kv("Bildgröße", f"{m.width} × {m.height}", 20),
                 _kv("Abdeckung", q["coverage_cells"], 20) + ("" if q["coverage_ok"] else _("  – UNSICHER")),
                 "", _("Je Bild:")] + ["  " + _("{name}: {n} Sterne, {r} px", name=p["name"], n=p["stars"],
                                               r=p["rms_px"]) for p in q["per_frame"]]
        self.nres.delete("1.0", "end")
        self.nres.insert("end", "\n".join(lines))
        self._draw_coverage(self.ncov, q["coverage"])
        cam, _l, _f = self._combo()
        if cam and cam.width and (cam.width, cam.height) != (m.width, m.height):
            self.logp.write(_("Hinweis: Bildgröße {a} ≠ Kamera {b}", a=f"{m.width}×{m.height}", b=f"{cam.width}×{cam.height}"))
        self.save_btn.state(["!disabled"])

    def _cam_pixel(self):
        cam, _l, _f = self._combo()
        return cam.pixel_um if cam else 0

    def _save_profile(self):
        if not self.result:
            return
        cam, lens, flt = self._combo()
        r = self.result
        cid = combo_id(cam.id, lens.id, flt.id)
        if self.store.get(cid) and not messagebox.askyesno(
                "DDDD", "Für diese Kombination gibt es schon ein Profil. Das alte wird archiviert. "
                                   "Fortfahren?", parent=self.top):
            return
        self.store.save_profile(cam.id, lens.id, flt.id, r["res"].model, r["sip"], r["q"], sources=r["sources"])
        m = r["res"].model
        if not cam.width:                    # take the camera image size from the measurement
            cam.width, cam.height = m.width, m.height
            self.store.save_equipment()
        self.logp.write(_("Profil gespeichert: {p}", p=self.store.profile_dir(cid)))
        self.store.add_wanted(cam.id, lens.id, flt.id)
        self.sel = (cam.id, lens.id, flt.id)
        self.refresh()
        self._show(self.sel)
        self.nb.select(self.t_over)
