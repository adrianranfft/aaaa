"""
FFFF – Fisheye Facet Flattening Facility: tkinter window (German texts, English in aaaa_common.i18n).

Pick an image or a folder, choose the lens model and a facet layout, check the preview and split.
Runs without Siril (FITS, TIFF, PNG, JPEG input).
"""

from __future__ import annotations

import os
import tempfile
from aaaa_common import desktop
if desktop.qt:
    from aaaa_common import qt_controls as tk
else:
    import tkinter as tk
if desktop.qt:
    from aaaa_common.qt_controls import filedialog, messagebox, ttk
else:
    from tkinter import filedialog, messagebox, ttk

from aaaa_common import ui_common as U
from aaaa_common import i18n
from aaaa_common.i18n import _, LANGUAGES
from ffff import export as E
from ffff import layout as L
from ffff.geometry import Facet, fov_from_focal

TITLE = "FFFF – Fisheye Facet Flattening Facility"   # four letters + meaning (.claude/rules/tool-naming.md)
MODEL_TXT = {"automatisch (DDDD-Profil, sonst gemessen)": "auto", "äquidistant (genähert)": "equidistant"}
FMT_TXT = {"TIF 16 Bit": "tif", "FITS": "fits"}
INTERP_TXT = {"bikubisch": "bicubic", "bilinear": "bilinear"}
COLS = ("id", "width", "height", "hfov", "yaw", "pitch", "roll")
COL_TXT = ("Kennung", "Breite", "Höhe", "Bildwinkel °", "Gieren °", "Nicken °", "Rollen °")
MODEL_TIP = ("Objektivmodell für die Umrechnung Fisheye -> Kachel. Automatisch: ein passendes DDDD-Profil, sonst "
             "die von SSSS gemessene Objektivform (ZPN), sonst äquidistant. Ohne DDDD-Profil sind die Kachelränder "
             "nur genähert gerade (Ausgabe „approximate“).")
FOCAL_TIP = ("Raster aus Kacheln mit dem Bildwinkel dieser Kleinbild-Brennweite, 3:2, etwa 25 % Überlappung, "
             "Kachelgröße aus dem Maßstab in der Bildmitte.")
GAPS_TIP = ("Fügt Kacheln dort hinzu, wo das Layout Teile des Bildes nicht erfasst, jeweils auf die größte Lücke "
            "ausgerichtet, bis weniger als 1 % offen ist.")
CLICK_TIP = "Klick wählt die Kachel an dieser Stelle; erneut klicken wechselt zur nächsten Kachel dort."
HELP = """FFFF zerlegt Fisheye-Aufnahmen in gerade (rektilineare) Kacheln.
1. Bild oder Ordner wählen (FITS, TIF, PNG, JPEG) und einen Ausgabeordner.
2. Objektivmodell wählen. Mit einem DDDD-Profil sind die Kacheln exakt, sonst genähert.
3. Layout: Sobald ein Bild gewählt ist, entsteht ein Raster aus der eingestellten Brennweite, Lücken werden \
gefüllt. Es passt sich an Bild, Objektiv und Brennweite an, bis du es bearbeitest oder ein Layout lädst. \
„Lücken füllen“ ergänzt jedes Layout. Kacheln in der Tabelle bearbeiten: Gieren dreht nach rechts, Nicken nach \
oben, Rollen im Uhrzeigersinn.
4. Die Vorschau zeigt die echten Kachelränder auf dem Bild und folgt jeder Änderung von selbst; rot = von keiner \
Kachel erfasst, blau = mehrfach. Die in der Tabelle gewählte Kachel ist hervorgehoben; ein Klick ins Bild wählt \
die Kachel dort (erneut klicken wechselt zur nächsten).
5. „Zerlegen“ schreibt je Kachel einen Ordner mit zeitlich nummerierten Dateien (als Siril-Sequenz nutzbar), \
eine Maske, das Layout und ein Manifest. „Fortsetzen“ überspringt fertige Dateien. Originale bleiben unverändert."""


class FacetWindow:
    def __init__(self, top, siril=None):
        self.top, self.siril = top, siril
        top.title(TITLE)
        U.apply_style(top)
        top.geometry("1250x820")
        self.layout = L.new_layout([])
        self._auto = True           # layout is the automatic grid (recreated on image/model/focal changes)
        self.proj = None
        self._img = None
        self._pv = None
        self._geo = None            # preview on the canvas: (x0, y0, zoom, binning k, preview height)
        self._last_click = None     # (x, y, hit ids, index) to cycle through overlapping facets
        self._build()
        self.worker = U.Worker(top, self.logp, siril)
        self._fill_table()

    # ------------------------------------------------------------------ layout
    def _build(self):
        f = ttk.Frame(self.top, padding=10)
        f.pack(fill="both", expand=True)
        hdr = ttk.Frame(f)
        hdr.pack(fill="x")
        ttk.Button(hdr, text="Hilfe", command=lambda: messagebox.showinfo(TITLE, _(HELP), parent=self.top)).pack(
            side="right")
        if not desktop.qt:
            self.cb_lang = U.KeyCombo(hdr, LANGUAGES, i18n.LANG, on_change=self._switch_language, width=9)
            self.cb_lang.pack(side="right", padx=6)
            U.tip(self.cb_lang, "Sprache wechseln: Die Oberfläche wird neu aufgebaut.")
        if desktop.qt:
            from aaaa_common.qt_language import LanguageChoice
            self.cb_lang = LanguageChoice(i18n.LANG, self._switch_language).at_right(hdr.q.layout())
        body = ttk.PanedWindow(f, orient="horizontal")
        body.pack(fill="both", expand=True, pady=(6, 0))
        left = ttk.Frame(body)
        right = ttk.Frame(body)
        body.add(left, weight=1)
        body.add(right, weight=1)

        io = ttk.LabelFrame(left, text="Eingang und Ausgabe", padding=6)
        io.pack(fill="x")
        self.v_in, self.v_out = tk.StringVar(), tk.StringVar()
        ttk.Label(io, text="Bild oder Ordner").grid(row=0, column=0, sticky="w")
        ein = ttk.Entry(io, textvariable=self.v_in, width=40)
        ein.grid(row=0, column=1, sticky="ew", padx=4)
        ein.bind("<Return>", lambda _e: self._input_changed())
        ein.bind("<FocusOut>", lambda _e: self._input_changed())
        ttk.Button(io, text="Datei …", command=self._pick_file).grid(row=0, column=2)
        ttk.Button(io, text="Ordner …", command=self._pick_dir).grid(row=0, column=3, padx=(4, 0))
        ttk.Label(io, text="Ausgabeordner").grid(row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Entry(io, textvariable=self.v_out, width=40).grid(row=1, column=1, sticky="ew", padx=4, pady=(4, 0))
        ttk.Button(io, text="Wählen …", command=self._pick_out).grid(row=1, column=2, pady=(4, 0))
        io.columnconfigure(1, weight=1)

        mf = ttk.LabelFrame(left, text="Objektiv", padding=6)
        mf.pack(fill="x", pady=(8, 0))
        U.help_label(mf, "Modell", MODEL_TIP, row=0, column=0, sticky="w")
        self.cb_model = U.KeyCombo(mf, [(v, k) for k, v in MODEL_TXT.items()], "auto", width=36,
                                   on_change=self._model_changed)
        self.cb_model.grid(row=0, column=1, sticky="w", padx=4)
        self.lbl_model = ttk.Label(mf, text="", style="Muted.TLabel")
        self.lbl_model.grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 0))

        lf = ttk.LabelFrame(left, text="Layout", padding=6)
        lf.pack(fill="both", expand=True, pady=(8, 0))
        bb = ttk.Frame(lf)
        bb.pack(fill="x")
        lab = ttk.Label(bb, text="Raster aus Brennweite (mm)")
        lab.pack(side="left", padx=(0, 4))
        U.tip(lab, FOCAL_TIP)
        self.cb_focal = ttk.Combobox(bb, values=["14", "20", "24", "28", "35", "50"], width=5)   # free value
        self.cb_focal.set("24")
        self.cb_focal.pack(side="left")
        self.cb_focal.bind("<<ComboboxSelected>>", lambda _e: self._focal_changed())
        self.cb_focal.bind("<Return>", lambda _e: self._focal_changed())
        ttk.Button(bb, text="Raster", command=self._grid_layout).pack(side="left", padx=(4, 0))
        b = ttk.Button(bb, text="Lücken füllen", command=self._fill_gaps)
        b.pack(side="left", padx=(4, 0))
        U.tip(b, GAPS_TIP)
        ttk.Button(bb, text="Laden …", command=self._load_layout).pack(side="left", padx=(12, 0))
        ttk.Button(bb, text="Speichern …", command=self._save_layout).pack(side="left", padx=(4, 0))
        self.tv = ttk.Treeview(lf, columns=COLS, show="headings", height=8, selectmode="browse")
        for c, t in zip(COLS, COL_TXT):
            self.tv.heading(c, text=t)
            self.tv.column(c, width=70 if c != "id" else 90, anchor="center")
        self.tv.pack(fill="both", expand=True, pady=(6, 0))
        self.tv.bind("<<TreeviewSelect>>", lambda _e: (self._to_fields(), self._draw_sel()))
        ef = ttk.Frame(lf)
        ef.pack(fill="x", pady=(4, 0))
        self.ent = {}
        for k, (c, t) in enumerate(zip(COLS, COL_TXT)):
            ttk.Label(ef, text=t).grid(row=0, column=k, sticky="w")
            e = ttk.Entry(ef, width=9)
            e.grid(row=1, column=k, sticky="w", padx=(0, 4))
            self.ent[c] = e
        eb = ttk.Frame(lf)
        eb.pack(fill="x", pady=(4, 0))
        ttk.Button(eb, text="Übernehmen", command=self._apply_fields).pack(side="left")
        ttk.Button(eb, text="Hinzufügen", command=self._add_facet).pack(side="left", padx=4)
        ttk.Button(eb, text="Entfernen", command=self._remove_facet).pack(side="left")

        rf = ttk.LabelFrame(left, text="Zerlegen", padding=6)
        rf.pack(fill="x", pady=(8, 0))
        ttk.Label(rf, text="Format").grid(row=0, column=0, sticky="w")
        self.cb_fmt = U.KeyCombo(rf, [(v, k) for k, v in FMT_TXT.items()], "tif", width=10)
        self.cb_fmt.grid(row=0, column=1, sticky="w", padx=4)
        ttk.Label(rf, text="Interpolation").grid(row=0, column=2, sticky="w", padx=(12, 0))
        self.cb_interp = U.KeyCombo(rf, [(v, k) for k, v in INTERP_TXT.items()], "bicubic", width=10)
        self.cb_interp.grid(row=0, column=3, sticky="w", padx=4)
        self.v_dry, self.v_resume = tk.BooleanVar(value=False), tk.BooleanVar(value=True)
        ttk.Checkbutton(rf, text="Probelauf", variable=self.v_dry).grid(row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Checkbutton(rf, text="Fortsetzen", variable=self.v_resume).grid(row=1, column=1, sticky="w", pady=(4, 0))
        bf = ttk.Frame(left)
        bf.pack(fill="x", pady=8)
        ttk.Button(bf, text="Zerlegen", style="Accent.TButton", command=self._split).pack(side="left")
        ttk.Button(bf, text="Abbrechen", command=lambda: self.worker.cancel.set()).pack(side="left", padx=6)

        self.canvas = tk.Canvas(right, bg="#111", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _e: self._draw())
        self.canvas.bind("<Button-1>", self._click)
        U.tip(self.canvas, CLICK_TIP)
        self.lbl_cov = ttk.Label(right, text="", style="Muted.TLabel")
        self.lbl_cov.pack(fill="x", pady=(4, 0))
        self.logp = U.LogPanel(f, height=7)
        self.logp.pack(fill="x", pady=(8, 0))

    def _switch_language(self):
        """Rebuild the window in the chosen language; inputs, layout, model and preview are kept."""
        lang = self.cb_lang.key("de")
        if lang == i18n.LANG:
            return
        keep = dict(inp=self.v_in.get(), out=self.v_out.get(), model=self.cb_model.key("auto"),
                    model_txt=self.lbl_model.cget("text"), focal=self.cb_focal.get(), fmt=self.cb_fmt.key("tif"),
                    interp=self.cb_interp.key("bicubic"), dry=self.v_dry.get(), resume=self.v_resume.get())
        i18n.set_language(lang)
        cfg = U.load_config()
        cfg["language"] = lang
        U.save_config(cfg)
        for c in self.top.winfo_children():
            c.destroy()
        self._build()
        self.top.title(TITLE)
        self.v_in.set(keep["inp"])
        self.v_out.set(keep["out"])
        self.cb_model.set_key(keep["model"])
        self.cb_focal.set(keep["focal"])
        self.cb_fmt.set_key(keep["fmt"])
        self.cb_interp.set_key(keep["interp"])
        self.v_dry.set(keep["dry"])
        self.v_resume.set(keep["resume"])
        if self.proj is not None:
            self.lbl_model.configure(text=_("Modell: {w}×{h} px", w=self.proj.width, h=self.proj.height)
                                     + (_(" – Objektivmodell genähert") if self.proj.approximate else ""))
        self.worker.logp = self.logp
        self._fill_table()
        if self._pv is not None and self.proj is not None:
            self.top.after(50, self._preview)      # coverage line in the new language

    # ------------------------------------------------------------------ input
    def _pick_file(self):
        p = filedialog.askopenfilename(parent=self.top, filetypes=[(_("Bilder"), " ".join("*" + e for e in E.IMAGE_EXT))])
        if p:
            self.v_in.set(p)
            self._input_changed()

    def _pick_dir(self):
        p = filedialog.askdirectory(parent=self.top)
        if p:
            self.v_in.set(p)
            self._input_changed()

    def _pick_out(self):
        p = filedialog.askdirectory(parent=self.top)
        if p:
            self.v_out.set(p)

    def _reset_model(self):
        self.proj = None
        self._img = None
        self._pv = self._geo = None
        self._last_click = None
        self.lbl_model.configure(text="")
        self.lbl_cov.configure(text="")
        self.canvas.delete("all")

    def _input_changed(self):
        """New image or folder: load the model, create the grid if automatic, show the preview."""
        p = self.v_in.get().strip()
        if p == getattr(self, "_loaded_in", None):
            return
        self._loaded_in = p
        self._reset_model()
        if p:
            self._refresh()

    def _model_changed(self):
        self._reset_model()
        if self.v_in.get().strip():
            self._refresh()

    def _focal_changed(self):
        if self._auto and self.v_in.get().strip():
            self._refresh()

    def _refresh(self):
        """Automatic grid (while the layout is automatic) and preview for the current image."""
        try:
            proj = self._ensure_model()
        except (ValueError, OSError) as e:
            messagebox.showerror(TITLE, str(e), parent=self.top)
            return
        if self._auto or not self.layout.get("facets"):
            self._make_grid(proj)
        else:
            self._preview()

    def _files(self):
        p = self.v_in.get().strip()
        if not p or not os.path.exists(p):
            raise ValueError(_("Bitte ein Bild oder einen Ordner wählen."))
        files = E.list_inputs(p)
        if not files:
            raise ValueError(_("Keine Bilder in {p}", p=p))
        return files

    def _ensure_model(self):
        """Lens model from the first image (loaded once)."""
        if self.proj is not None:
            return self.proj
        from ffff.model import resolve
        files = self._files()
        data, _h = E.read_image(files[0])
        self._img = data
        self.proj, desc = resolve(files[0], data.shape[-2:], self.cb_model.key("auto"))
        self.lbl_model.configure(text=_("Modell: {d} – {w}×{h} px", d=_(desc), w=self.proj.width, h=self.proj.height))
        return self.proj

    # ------------------------------------------------------------------ layout table
    def _fill_table(self, keep=None):
        self.tv.delete(*self.tv.get_children())
        for d in self.layout.get("facets", []):
            self.tv.insert("", "end", iid=str(d["id"]), values=tuple(
                d[c] if c in ("id", "width", "height") else f"{float(d.get(c, 0)):.2f}" for c in COLS))
        if keep and self.tv.exists(keep):
            self.tv.selection_set(keep)
            self.tv.see(keep)

    def _to_fields(self):
        sel = self.tv.selection()
        if not sel:
            return
        d = next(x for x in self.layout["facets"] if str(x["id"]) == sel[0])
        for c in COLS:
            self.ent[c].delete(0, "end")
            self.ent[c].insert(0, str(d.get(c, 0)))

    def _fields(self):
        try:
            return dict(id=self.ent["id"].get().strip(), width=int(self.ent["width"].get()),
                        height=int(self.ent["height"].get()), hfov=float(self.ent["hfov"].get().replace(",", ".")),
                        yaw=float(self.ent["yaw"].get().replace(",", ".") or 0),
                        pitch=float(self.ent["pitch"].get().replace(",", ".") or 0),
                        roll=float(self.ent["roll"].get().replace(",", ".") or 0))
        except ValueError:
            raise ValueError(_("Breite und Höhe müssen ganze Zahlen sein, die Winkel Zahlen."))

    def _set_layout(self, lay, auto=False):
        msgs = L.validate(lay)
        if msgs:
            messagebox.showerror(TITLE, "\n".join(msgs), parent=self.top)
            return False
        sel = self.tv.selection()
        self.layout = lay
        self._auto = auto
        self._last_click = None
        self._fill_table(keep=sel[0] if sel else None)
        if self.proj is not None:
            self._preview()                    # the preview always shows the current layout
        return True

    def _apply_fields(self):
        sel = self.tv.selection()
        try:
            d = self._fields()
        except ValueError as e:
            messagebox.showerror(TITLE, str(e), parent=self.top)
            return
        fl = [dict(x) for x in self.layout["facets"]]
        if sel:
            fl = [d if str(x["id"]) == sel[0] else x for x in fl]
        else:
            fl.append(d)
        self._set_layout(L.new_layout(fl, self.layout.get("model"), self.layout.get("defaults")))

    def _add_facet(self):
        try:
            d = self._fields()
        except ValueError as e:
            messagebox.showerror(TITLE, str(e), parent=self.top)
            return
        self._set_layout(L.new_layout(self.layout["facets"] + [d], self.layout.get("model"),
                                      self.layout.get("defaults")))

    def _remove_facet(self):
        sel = self.tv.selection()
        if sel:
            fl = [x for x in self.layout["facets"] if str(x["id"]) != sel[0]]
            if fl:
                self._set_layout(L.new_layout(fl, self.layout.get("model"), self.layout.get("defaults")))

    def _focal(self):
        try:
            v = float(self.cb_focal.get().replace(",", "."))
            return v if 4 <= v <= 400 else 24.0
        except ValueError:
            return 24.0

    def _grid_layout(self):
        try:
            proj = self._ensure_model()
        except (ValueError, OSError) as e:
            messagebox.showerror(TITLE, str(e), parent=self.top)
            return
        self._make_grid(proj)

    def _make_grid(self, proj):
        f = self._focal()
        lay, extra = L.fill_gaps(proj, L.grid_layout(proj, f, fill=False))
        if self._set_layout(lay, auto=True):
            h, v = fov_from_focal(f)
            self.logp.write(_("Raster {f:g} mm ≙ {h:.1f}° × {v:.1f}°: {n} Kacheln", f=f, h=h, v=v,
                              n=len(self.layout["facets"]))
                            + (_(", davon {e} für Lücken", e=extra) if extra else ""))

    def _fill_gaps(self):
        try:
            proj = self._ensure_model()
        except (ValueError, OSError) as e:
            messagebox.showerror(TITLE, str(e), parent=self.top)
            return
        if not self.layout.get("facets"):
            self._make_grid(proj)
            return
        lay, extra = L.fill_gaps(proj, self.layout)
        if extra:
            self._set_layout(lay, auto=self._auto)
            self.logp.write(_("Lücken gefüllt: {e} Kachel(n) hinzugefügt", e=extra))
        else:
            self.logp.write(_("Keine Lücke, die eine weitere Kachel lohnt"))

    def _load_layout(self):
        p = filedialog.askopenfilename(parent=self.top, filetypes=[("JSON", "*.json")])
        if p:
            try:
                self._set_layout(L.load(p))
            except L.LayoutError as e:
                messagebox.showerror(TITLE, str(e), parent=self.top)

    def _save_layout(self):
        p = filedialog.asksaveasfilename(parent=self.top, defaultextension=".json", initialfile=L.LAYOUT_FILE,
                                         filetypes=[("JSON", "*.json")])
        if p:
            L.save(p, self.layout)
            self.logp.write(_("Layout gespeichert: {p}", p=p))

    # ------------------------------------------------------------------ preview and run
    def _preview(self):
        try:
            proj = self._ensure_model()
        except (ValueError, OSError) as e:
            messagebox.showerror(TITLE, str(e), parent=self.top)
            return
        out = os.path.join(tempfile.gettempdir(), "ffff_preview.png")
        if not self.layout.get("facets"):
            self._make_grid(proj)
            return
        _p, sh = L.preview(self._img, proj, self.layout, out)
        from PIL import Image
        with Image.open(out) as im:
            self._pv = im.convert("RGB")
        self.lbl_cov.configure(text=_("Abdeckung: {z:.0%} ohne Kachel, {o:.0%} einfach, {m:.0%} mehrfach",
                                      z=sh["zero"], o=sh["one"], m=sh["more"])
                               + (_(" – Objektivmodell genähert") if proj.approximate else ""))
        self._draw()

    def _draw(self):
        c = self.canvas
        c.delete("all")
        if self._pv is None:
            return
        from PIL import Image
        ImageTk = desktop.image_module()
        cw, ch = max(10, c.winfo_width()), max(10, c.winfo_height())
        iw, ih = self._pv.size
        f = min(cw / iw, ch / ih)
        dw, dh = max(1, int(iw * f)), max(1, int(ih * f))
        self._tk = ImageTk.PhotoImage(self._pv.resize((dw, dh), Image.LANCZOS))
        c.create_image(cw // 2, ch // 2, image=self._tk)
        # same binning as layout.preview: source pixel x -> preview x / k, rows flipped
        k = max(1, int(1 / min(1.0, 1600 / self._img.shape[-1])))
        self._geo = (cw // 2 - dw / 2, ch // 2 - dh / 2, dw / iw, k, ih)
        self._draw_sel()

    def _selected(self):
        sel = self.tv.selection()
        d = next((x for x in self.layout.get("facets", []) if sel and str(x["id"]) == sel[0]), None)
        return Facet.from_dict(d) if d else None

    def _draw_sel(self):
        """Highlight the facet selected in the list on the preview."""
        c = self.canvas
        c.delete("sel")
        fc = self._selected()
        if fc is None or self._geo is None or self.proj is None:
            return
        x0, y0, z, k, hs = self._geo
        x, y = L.border(self.proj, fc)
        seg = []
        for xx, yy in list(zip(x, y)) + [(float("nan"), 0.0)]:
            if xx == xx:                                   # not NaN
                seg.append((x0 + xx / k * z, y0 + (hs - 1 - yy / k) * z))
                continue
            if len(seg) > 1:
                c.create_line(*[v for p in seg for v in p], fill="#00e5ff", width=3, tags="sel")
            seg = []
        if all(v == v for v in x) and len(x) > 1:          # closed border: join the ends
            c.create_line(x0 + x[-1] / k * z, y0 + (hs - 1 - y[-1] / k) * z,
                          x0 + x[0] / k * z, y0 + (hs - 1 - y[0] / k) * z, fill="#00e5ff", width=3, tags="sel")

    def _click(self, e):
        """Select the facet under the click in the list; a repeated click on the same spot cycles."""
        if self._geo is None or self.proj is None:
            return
        import numpy as np
        x0, y0, z, k, hs = self._geo
        sx, sy = (e.x - x0) / z * k, (hs - 1 - (e.y - y0) / z) * k
        rays, ok = self.proj.unproject(np.array([sx]), np.array([sy]))
        if not ok[0]:
            return
        hits = []
        for d in self.layout.get("facets", []):
            fc = Facet.from_dict(d)
            i, j, front = fc.to_facet(rays)
            if front[0] and -0.5 <= i[0] <= fc.width - 0.5 and -0.5 <= j[0] <= fc.height - 0.5:
                hits.append((((i[0] - fc.cx) / fc.width) ** 2 + ((j[0] - fc.cy) / fc.height) ** 2, fc.id))
        if not hits:
            return
        ids = [h[1] for h in sorted(hits)]
        lc = self._last_click
        n = 0
        if lc and abs(lc[0] - e.x) <= 4 and abs(lc[1] - e.y) <= 4 and lc[2] == ids:
            n = (lc[3] + 1) % len(ids)
        self._last_click = (e.x, e.y, ids, n)
        self.tv.selection_set(ids[n])
        self.tv.see(ids[n])

    def _split(self):
        if self.worker.busy():
            return
        try:
            files = self._files()
            proj = self._ensure_model()
            out = self.v_out.get().strip()
            if not out:
                raise ValueError(_("Bitte einen Ausgabeordner wählen."))
            L.check(self.layout)
        except (ValueError, OSError, L.LayoutError) as e:
            messagebox.showerror(TITLE, str(e), parent=self.top)
            return
        lay, fmt, interp = self.layout, self.cb_fmt.key("tif"), self.cb_interp.key("bicubic")
        dry, resume = bool(self.v_dry.get()), bool(self.v_resume.get())

        def job(w):
            return E.split(files, lay, proj, out, fmt, interp, resume, w.log, w.progress,
                           cancel=w.cancel.is_set, dry_run=dry)

        def done(ok, r):
            if ok and r:
                self.logp.write(_("Fertig: {o} geschrieben, {s} übersprungen, {f} fehlgeschlagen",
                                  o=r["ok"], s=r["skipped"], f=r["failed"]) + (_(" – abgebrochen") if r["cancelled"]
                                                                                 else ""))
        self.worker.start(job, on_done=done, title=_("Zerlegen …"))


def main():
    from aaaa_common.ui_common import ensure_packages, connect_siril, load_config
    ensure_packages([("numpy", "numpy"), ("scipy", "scipy"), ("astropy", "astropy"), ("PIL", "pillow"),
                     ("tifffile", "tifffile")])
    from aaaa_common import i18n
    i18n.set_language(load_config().get("language") or i18n.detect_language())
    i18n.install()
    siril, msg = connect_siril()
    root = tk.Tk()
    win = FacetWindow(root, siril)
    win.logp.write(msg or "")
    root.mainloop()
