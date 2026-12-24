"""
Dialog "Set background": tune mild background removal on one panel with a preview,
click through the panels, correct the sky mask, apply parameter sets to other panels.
Also: final background removal on the finished panorama.
"""

from __future__ import annotations

import os
import tempfile
from aaaa_common import desktop
if desktop.qt:
    from aaaa_common import qt_controls as tk
else:
    import tkinter as tk
from dataclasses import asdict
if desktop.qt:
    from aaaa_common.qt_controls import ttk, filedialog, messagebox, simpledialog
else:
    from tkinter import ttk, filedialog, messagebox, simpledialog

import numpy as np

from aaaa_common import ui_common as U
from aaaa_common.i18n import _
from aaaa_common.project import BgParams, DEFAULT_BG
from aaaa_common.imgops import is_dummy, read_fits, preview_rgb, sky_mask_auto, save_mask, load_mask

METHODS = [("poly", "Polynom"), ("rbf", "RBF"), ("graxpert", "GraXpert (KI)")]
FIELDS = [
    ("degree", "Polynomgrad", int, "1 = nur Helligkeitsverlauf (mild), 2–4 = stärker gekrümmte Gradienten. "
                                   "Je Panel mild bleiben, den Rest übernimmt die finale Entfernung am Panorama."),
    ("samples", "Stützpunkte je Zeile", int, "Rasterdichte der Stützpunkte (Siril-Standard 20)."),
    ("tolerance", "Toleranz (MAD)", float, "Stützpunkte, die heller als Median + Toleranz × MAD sind, werden "
                                           "verworfen (Sterne, Nebel). Kleiner = strenger."),
    ("smooth", "Glättung (RBF)", float, "Nur RBF: 0–1, größer = glatter."),
    ("gx_smoothing", "Glättung (GraXpert)", float, "Nur GraXpert: 0–1, größer = glatter (milder)."),
]


class BackgroundDialog:
    def __init__(self, app, panel=None):
        self.app = app
        self.p = app.project
        self.top = tk.Toplevel(app.root)
        self.top.title(_("Hintergrund einstellen"))
        self.top.configure(bg=U.PANEL)
        self.top.geometry("1360x820")
        self.panels = [x for x in self.p.panels if x.mode == "sky"]
        self.cur = panel if panel in self.panels else (self.panels[0] if self.panels else None)
        self.before = self.after = None
        self.mask = None
        self.edit_mask = tk.BooleanVar(value=False)
        self.show_mask = tk.BooleanVar(value=True)
        self._imgs = []
        self._scale = 1.0
        self._build()
        self._load_set(self.cur.bg_set if self.cur else DEFAULT_BG)
        self._show_panel()

    # ------------------------------------------------------------------ layout
    def _build(self):
        pw = ttk.PanedWindow(self.top, orient="horizontal")
        pw.pack(fill="both", expand=True, padx=8, pady=8)
        left = ttk.Frame(pw)
        pw.add(left, weight=1)
        ttk.Label(left, text="Himmel-Panels", style="Title.TLabel").pack(anchor="w")
        self.tv = ttk.Treeview(left, columns=("set", "state"), show="tree headings", selectmode="extended", height=18)
        self.tv.heading("#0", text="Panel")
        self.tv.heading("set", text="Parametersatz")
        self.tv.heading("state", text="Hintergrund")
        self.tv.column("#0", width=140)
        self.tv.column("set", width=130)
        self.tv.column("state", width=80, anchor="center")
        self.tv.pack(fill="both", expand=True)
        self.tv.bind("<<TreeviewSelect>>", lambda _e: self._pick())
        nav = ttk.Frame(left)
        nav.pack(fill="x", pady=4)
        ttk.Button(nav, text="◀", width=3, command=lambda: self._step(-1)).pack(side="left")
        ttk.Button(nav, text="▶", width=3, command=lambda: self._step(1)).pack(side="left", padx=4)
        U.tip(ttk.Label(nav, text="Mehrfachauswahl mit Strg/Umschalt", style="Muted.TLabel"),
              "Für „Auf markierte übernehmen“.").pack(side="left", padx=6)

        mid = ttk.Frame(pw)
        pw.add(mid, weight=4)
        self.info = ttk.Label(mid, text="", style="Muted.TLabel")
        self.info.pack(anchor="w")
        self.canvas = tk.Canvas(mid, bg="#111", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<Configure>", lambda _e: self._draw())
        mb = ttk.Frame(mid)
        mb.pack(fill="x", pady=4)
        U.tip(ttk.Checkbutton(mb, text="Maske zeigen", variable=self.show_mask, command=self._draw),
              "Vordergrund (keine Stützpunkte) wird rötlich getönt.").pack(side="left")
        U.tip(ttk.Checkbutton(mb, text="Maske bearbeiten (Klick)", variable=self.edit_mask),
              "Klick in das erste Bild (vorher) schaltet einen Block zwischen Himmel und Vordergrund um.").pack(
            side="left", padx=8)
        b = ttk.Button(mb, text="Maske automatisch", command=self._auto_mask)
        U.tip(b, "Maske neu aus der Sterndichte schätzen.")
        b.pack(side="left", padx=2)
        b = ttk.Button(mb, text="Maske speichern", command=self._save_mask)
        U.tip(b, "Maske als manuelle Maske dieses Panels speichern (wird dann nicht mehr automatisch überschrieben).")
        b.pack(side="left", padx=2)

        right = ttk.Frame(pw, padding=(8, 0, 0, 0))
        pw.add(right, weight=1)
        ttk.Label(right, text="Parametersatz", style="Title.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        self.v_set = tk.StringVar()
        self.cb_set = ttk.Combobox(right, textvariable=self.v_set, state="readonly", width=24)
        self.cb_set.grid(row=1, column=0, columnspan=2, sticky="ew", pady=2)
        self.cb_set.bind("<<ComboboxSelected>>", lambda _e: self._load_set(self.v_set.get()))
        sb = ttk.Frame(right)
        sb.grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 8))
        ttk.Button(sb, text="Neu …", command=self._new_set).pack(side="left")
        ttk.Button(sb, text="Löschen", command=self._del_set).pack(side="left", padx=4)
        U.help_label(right, "Verfahren", "Polynom: glatte Verläufe (mild mit Grad 1). RBF: flexibler. "
                                         "GraXpert: KI-Modell (Siril-GraXpert-Skript, keine Himmelsmaske).",
                     row=3, column=0, sticky="w")
        self.v_method = tk.StringVar()
        ttk.Combobox(right, textvariable=self.v_method, state="readonly", width=16,
                     values=[_(t) for _k, t in METHODS]).grid(row=3, column=1, sticky="e", pady=2)
        self.nf = {}
        for r, (key, label, kind, hint) in enumerate(FIELDS, start=4):
            U.help_label(right, label, hint, row=r, column=0, sticky="w")
            nf = U.NumberField(right, 0, kind)
            nf.entry.grid(row=r, column=1, sticky="e", pady=2)
            self.nf[key] = nf
        r = 4 + len(FIELDS)
        self.v_usemask = tk.BooleanVar()
        U.tip(ttk.Checkbutton(right, text="Stützpunkte nur im Himmel", variable=self.v_usemask),
              "Himmelsmaske verwenden (Polynom/RBF).").grid(row=r, column=0, columnspan=2, sticky="w")
        self.v_dither = tk.BooleanVar()
        U.tip(ttk.Checkbutton(right, text="Dithering", variable=self.v_dither),
              "Gegen Stufen bei sehr flachen Gradienten.").grid(row=r + 1, column=0, columnspan=2, sticky="w")
        self.v_div = tk.BooleanVar()
        U.tip(ttk.Checkbutton(right, text="Division statt Subtraktion", variable=self.v_div),
              "Nur GraXpert: Division korrigiert Vignettierung, Subtraktion Lichtverschmutzung.").grid(
            row=r + 2, column=0, columnspan=2, sticky="w")
        r += 3
        acts = [("Vorschau berechnen", self._preview, "Accent.TButton",
                 "Hintergrundentfernung mit diesem Satz am gewählten Panel rechnen (ohne den Schritt abzuschließen)."),
                ("Satz speichern", self._store_set, "TButton", "Werte im gewählten Parametersatz speichern."),
                ("Diesem Panel zuweisen", lambda: self._assign("cur"), "TButton", ""),
                ("Auf markierte übernehmen", lambda: self._assign("sel"), "TButton",
                 "Satz allen links markierten Panels zuweisen."),
                ("Auf alle übernehmen", lambda: self._assign("all"), "TButton",
                 "Satz allen Himmel-Panels zuweisen – z. B. die vorsichtige Einstellung für den Anfang."),
                ("Finale Entfernung am Panorama …", self._final, "Warn.TButton",
                 "Fertig gerendertes Panorama (TIFF/FITS) wählen: Hintergrundentfernung mit diesem Satz, "
                 "Ergebnis als <name>_bg.fit/.tif daneben.")]
        for k, (txt, cmd, sty, hint) in enumerate(acts):
            b = ttk.Button(right, text=txt, command=cmd, style=sty)
            if hint:
                U.tip(b, hint)
            b.grid(row=r + k, column=0, columnspan=2, sticky="ew", pady=2)
        self._fill_tree()

    # ------------------------------------------------------------------ panels
    def _fill_tree(self):
        self.tv.delete(*self.tv.get_children())
        sym = {"done": "✓", "open": "·", "deleted": "○", "error": "✗", "na": "–"}
        for pn in self.panels:
            self.tv.insert("", "end", iid=pn.id, text=f"{pn.id} {pn.name}",
                           values=(pn.bg_set, sym[self.p.step_state(pn, "background")]))
        if self.cur:
            self.tv.selection_set(self.cur.id)

    def _pick(self):
        sel = self.tv.selection()
        if sel and (self.cur is None or sel[0] != self.cur.id) and len(sel) == 1:
            self.cur = self.p.panel(sel[0])
            self._load_set(self.cur.bg_set)
            self._show_panel()

    def _step(self, d):
        if not self.panels:
            return
        i = self.panels.index(self.cur) if self.cur in self.panels else 0
        self.cur = self.panels[(i + d) % len(self.panels)]
        self.tv.selection_set(self.cur.id)
        self._load_set(self.cur.bg_set)
        self._show_panel()

    def _pipe(self, w=None):
        from aaaa_common.siril_adapter import PanelPipeline
        runner = self.app._make_runner(w) if w else None
        return PanelPipeline(runner, self.p, self.app.store) if runner else None

    def _source(self):
        from aaaa_common.siril_adapter import PanelPipeline, DryRunner
        try:
            return PanelPipeline(DryRunner(lambda *_: None), self.p, self.app.store).latest_image(self.cur, "background")
        except RuntimeError:
            return None

    def _show_panel(self):
        self.before = self.after = None
        self.mask = None
        if not self.cur:
            self.info.configure(text=_("Keine Himmel-Panels im Projekt."))
            self._draw()
            return
        src = self._source()
        if not src or is_dummy(src):
            self.info.configure(text=_("{p}: noch kein Stack – Panel zuerst bis „500 Lösen“ rechnen.", p=self.cur.id))
            self._draw()
            return
        data, _h = read_fits(src)
        self.before = data
        self.mask = load_mask(os.path.join(self.p.panel_dir(self.cur), "sky_mask.json"))
        bgf = self.p.marker(self.cur, "background").get("params", {}).get("file")
        if bgf and not is_dummy(bgf):
            self.after, _h = read_fits(bgf)
        self.info.configure(text=_("{p} · erstes Bild: vorher · zweites Bild: nachher ({s})", p=f"{self.cur.id} {self.cur.name}",
                                   s=_("Schritt 550") if self.after is not None else _("noch keine Vorschau")))
        self._draw()
        self.top.after(150, self._draw)

    # ------------------------------------------------------------------ drawing
    def _draw(self):
        from PIL import Image
        ImageTk = desktop.image_module()
        c = self.canvas
        c.delete("all")
        self._imgs = []
        cw, ch = max(200, c.winfo_width()), max(200, c.winfo_height())
        if self.before is None:
            c.create_text(cw / 2, ch / 2, text=_("keine Vorschau"), fill="#aaa")
            return
        h, w = self.before.shape[-2:]
        # before/after side by side or stacked – depending on which becomes larger
        s_side = min((cw - 10) / 2 / w, ch / h)
        s_stack = min(cw / w, (ch - 10) / 2 / h)
        self._vertical = s_stack > s_side
        self._scale = max(s_side, s_stack)
        for k, data in enumerate((self.before, self.after)):
            if data is None:
                continue
            arr = preview_rgb(data, int(max(w, h) * self._scale) + 1,
                              self.mask if (k == 0 and self.show_mask.get()) else None)
            im = Image.fromarray(arr).resize((max(1, int(w * self._scale)), max(1, int(h * self._scale))))
            tkim = ImageTk.PhotoImage(im)
            self._imgs.append(tkim)
            off = k * (int(h * self._scale) + 10 if self._vertical else int(w * self._scale) + 10)
            c.create_image(0 if self._vertical else off, off if self._vertical else 0, image=tkim, anchor="nw")

    def _click(self, ev):
        if not (self.edit_mask.get() and self.before is not None):
            return
        h, w = self.before.shape[-2:]
        x = ev.x / self._scale
        y_top = ev.y / self._scale
        if not (0 <= x < w and 0 <= y_top < h):
            return
        if self.mask is None:
            blk = max(24, min(h, w) // 40)
            self.mask = dict(grid=np.ones((max(1, h // blk), max(1, w // blk)), int).tolist(), block=blk,
                             width=w, height=h, source="manual")
        g = np.asarray(self.mask["grid"])
        b = self.mask["block"]
        gy = min(g.shape[0] - 1, int((h - 1 - y_top) // b))        # preview is mirrored (top = top)
        gx = min(g.shape[1] - 1, int(x // b))
        g[gy, gx] = 0 if g[gy, gx] else 1
        self.mask["grid"] = g.tolist()
        self.mask["source"] = "manual"
        self._draw()

    def _auto_mask(self):
        if self.before is not None:
            self.mask = sky_mask_auto(self.before)
            self._draw()

    def _save_mask(self):
        if self.mask is None or not self.cur:
            return
        self.mask["source"] = "manual"
        save_mask(os.path.join(self.p.panel_dir(self.cur), "sky_mask.json"), self.mask)
        self.cur.sky_mask = "manual"
        self.app._mark_dirty()
        self.app.logp.write(_("{p}: Himmelsmaske gespeichert (manuell)", p=self.cur.id))

    # ------------------------------------------------------------------ parameter sets
    def _load_set(self, name):
        if name not in self.p.bg_sets:
            name = DEFAULT_BG
            self.p.bg_sets.setdefault(DEFAULT_BG, asdict(BgParams()))
        self.cb_set.configure(values=list(self.p.bg_sets))
        self.v_set.set(name)
        bp = BgParams.from_dict(self.p.bg_sets[name])
        self.v_method.set(_(dict(METHODS)[bp.method]))
        for key, nf in self.nf.items():
            nf.set(getattr(bp, key))
        self.v_usemask.set(bp.use_mask)
        self.v_dither.set(bp.dither)
        self.v_div.set(bp.correction == "division")

    def _params(self):
        rev = {_(t): k for k, t in METHODS}
        bp = BgParams(method=rev.get(self.v_method.get(), "poly"))
        for key, nf in self.nf.items():
            setattr(bp, key, nf.get(getattr(bp, key)))
        bp.degree = max(1, min(4, bp.degree))
        bp.use_mask, bp.dither = bool(self.v_usemask.get()), bool(self.v_dither.get())
        bp.correction = "division" if self.v_div.get() else "subtraction"
        return bp

    def _store_set(self):
        self.p.bg_sets[self.v_set.get()] = asdict(self._params())
        self.app._mark_dirty()
        self.app.logp.write(_("Parametersatz „{n}“ gespeichert", n=self.v_set.get()))

    def _new_set(self):
        name = simpledialog.askstring(_("Neuer Parametersatz"), _("Name:"), parent=self.top)
        if name:
            self.p.bg_sets[name] = asdict(self._params())
            self._load_set(name)
            self.app._mark_dirty()

    def _del_set(self):
        name = self.v_set.get()
        if name == DEFAULT_BG:
            messagebox.showinfo("PPPP", _("Der Standardsatz bleibt erhalten."), parent=self.top)
            return
        self.p.bg_sets.pop(name, None)
        for pn in self.p.panels:
            if pn.bg_set == name:
                pn.bg_set = DEFAULT_BG
        self._load_set(DEFAULT_BG)
        self._fill_tree()
        self.app._mark_dirty()

    def _assign(self, scope):
        self._store_set()
        name = self.v_set.get()
        if scope == "cur":
            targets = [self.cur] if self.cur else []
        elif scope == "sel":
            targets = [self.p.panel(i) for i in self.tv.selection()]
        else:
            targets = list(self.panels)
        changed = []
        for pn in targets:
            if pn.bg_set != name:
                pn.bg_set = name
                changed.append(pn)
        self._fill_tree()
        self.app._mark_dirty()
        self.app._refresh_all()
        done = [pn.id for pn in changed if self.p.step_state(pn, "background") == "done"]
        self.app.logp.write(_("Satz „{n}“ für {k} Panel(s) übernommen.", n=name, k=len(targets)) +
                            (" " + _("Neu rechnen ab 550 für: {p}", p=", ".join(done)) if done else ""))

    # ------------------------------------------------------------------ computing
    def _preview(self):
        if not self.cur or self.app.worker.busy():
            return
        bp = self._params()
        pn = self.cur
        if self.mask is not None and bp.use_mask:
            # use the current (possibly edited) mask for the preview
            save_mask(os.path.join(self.p.panel_dir(pn), "sky_mask.json"), self.mask)
        out = os.path.join(tempfile.gettempdir(), f"pppp_bg_{pn.id}")

        def job(w):
            pipe = self._pipe(w)
            return pipe.background(pn, params=bp, out_path=out)

        def done(ok, res):
            if ok and res and not is_dummy(res):
                self.after, _h = read_fits(res)
                self.info.configure(text=_("{p} · erstes Bild: vorher · zweites Bild: Vorschau", p=f"{pn.id} {pn.name}"))
                self._draw()
        self.app.worker.start(job, on_done=done, title="Vorschau Hintergrund …")

    def _final(self):
        f = filedialog.askopenfilename(parent=self.top, title=_("Panorama (TIFF/FITS) wählen"),
                                       filetypes=[("Bilder", "*.tif *.tiff *.fit *.fits"), ("Alle", "*.*")])
        if not f or self.app.worker.busy():
            return
        bp = self._params()

        def job(w):
            from aaaa_common import siril_cmds as C
            r = self.app._make_runner(w)
            base = os.path.splitext(f)[0] + "_bg"
            r.run(C.load(f))
            if bp.method == "graxpert":
                r.run(C.graxpert_bge(bp.gx_smoothing, bp.correction), "Hintergrund (GraXpert)")
            else:
                r.run(C.subsky(bp.method, bp.degree, bp.samples, bp.tolerance, bp.smooth, bp.dither),
                      "Hintergrund Panorama")
            r.run(C.save(base))
            r.run(C.savetif(base))
            return base
        self.app.worker.start(job, on_done=lambda ok, r: ok and self.app.logp.write(
            _("Finale Hintergrundentfernung: {p}.fit / .tif", p=r)), title="Panorama-Hintergrund …")
