"""PPPP main window: panels, calibration, settings, run."""

from __future__ import annotations

import copy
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
from aaaa_common.i18n import _, LANGUAGES
from aaaa_common import i18n
from aaaa_common.project import (Project, LightFolder, CalibFrames, STEP_DEFS, STEP_IDS, STEP, step_title, list_images,
                      input_kind, human_size, MigrationNeeded, TooNew, migrate_project, DEFAULT_BG, TOOL_VERSION)
from aaaa_common.profiles import ProfileStore, default_profile_root

VERSION = TOOL_VERSION

MODES = [("sky", "Himmel"), ("foreground", "Vordergrund")]
CHANNELS = [("rgb", "RGB"), ("r_mono", "Rot als Mono (Hα)"), ("r_rgb", "Rot in RGB (G, B schwarz)"),
            ("gb_mono", "Grün+Blau als Mono (OIII)"), ("gb_rgb", "Grün+Blau in RGB (blaugrün)")]
COLOR_MODES = [("spcc", "SPCC"), ("assign", "nur Farbe"), ("none", "keine")]
MASK_MODES = [("auto", "automatisch"), ("manual", "manuell"), ("none", "keine")]
CALIB_KINDS = [("none", "nicht verwendet"), ("raw", "Rohbilder (Ordner)"), ("master", "Master-Datei")]
STATE_SYM = {"done": "✓", "open": "·", "deleted": "○", "na": "–", "error": "✗"}

HELP = {
    "mode": "Himmel: Bilder werden mit dem Objektivprofil auf die Sterne registriert und gestackt.\n"
            "Vordergrund: ohne Registrierung, nur kalibriert und mit Rejection gestackt (Rauschminderung). "
            "Das Stativ darf sich nicht bewegt haben.",
    "folders": "Ein oder mehrere Ordner mit Lights, z. B. aus verschiedenen Nächten. Jeder Ordner kann einen "
               "eigenen Kalibriersatz haben. Alle Ordner eines Panels werden zu einer Sequenz zusammengeführt.",
    "profile": "Objektivprofil (Verzeichnung) für dieses Panel. Die Liste ist nach Kamera und Objektiv aus den "
               "EXIF-Daten vorgefiltert; ✓ = Bildgröße passt.",
    "filter": "Filter dieser Aufnahmen. Wählt das passende Objektivprofil und steuert die Registrierung "
              "(bei Hα auf dem Rotkanal).",
    "channel": "RGB: Farbbild.\nRot als Mono: nur der Rotkanal als einkanalige Datei (z. B. Hα).\n"
               "Rot in RGB: Rot bleibt, Grün und Blau werden schwarz – für Programme, die RGB erwarten.",
    "outputs": "FIT linear: 32 Bit, mit Plate-Solve-Lösung.\nTIFF linear: 16 Bit, zum Rendern in Hugin.\n"
               "TIFF autogestretcht: zum Ansehen und für Kontrollpunkte (Panels unterschiedlich hell – gewollt).",
    "solve": "Stack mit lokalem Astrometry.net blind lösen. Nötig für die Kontrollpunkte und den StarBeautifier.",
    "control": "Mittleres Bild zusätzlich lösen und mit dem Objektivprofil vergleichen. Warnt, wenn die Abweichung "
               "im Himmel über der Grenze liegt (Fokus verstellt? falsches Profil?).",
    "tiff_linear": "Nur für TIFF-Eingaben: Die TIFFs sind linear (z. B. aus darktable mit linearem Profil). "
                   "Dann wird kalibriert. Entwickelte TIFFs (Gamma, Weißabgleich) nicht kalibrieren.",
    "test": "Lädt das mittlere Bild des Panels (nach Schritt 200), sucht Sterne mit den aktuellen Einstellungen "
            "und zeigt Anzahl und Verteilung im Protokoll.",
    "cleanup": "Löscht die Zwischenschritte 100–300 aller Panels (nach Rückfrage mit Größenübersicht). "
               "Master, Stacks, Exporte und Protokolle bleiben. Alles ist aus den Originalen neu erzeugbar.",
    "color": "SPCC: spektrophotometrische Farbkalibrierung nach dem Lösen (Kamera-Sensor und Filter aus der "
             "Ausrüstung). Vordergrund-Panels übernehmen die Farbfaktoren eines Himmel-Panels.\n"
             "nur Farbe: Schmalband (Hα, OIII) – keine SPCC, nur die zugeordnete Farbe über den Kanal.\n"
             "keine: Farben bleiben unverändert.",
    "bg": "Milde Hintergrundentfernung je Panel vor der Farbkalibrierung. Parametersatz unter "
          "„Hintergrund einstellen …“ an einem Panel abstimmen und auf andere Panels übernehmen. "
          "Die endgültige Entfernung folgt am fertigen Panorama.",
    "mask": "Himmelsmaske: Stützpunkte der Hintergrundentfernung nur im Himmel.\nautomatisch: aus der "
            "Sterndichte geschätzt.\nmanuell: im Dialog „Hintergrund einstellen …“ korrigiert.\nkeine: ganzes Bild.",
    "stars": "Sterne mit StarNet linear trennen: sternlose Ebene + Sternebene (Schritt 800).",
    "ref": "Nur wenn in den Einstellungen „Referenzbild: manuell“ gewählt ist: Nummer des Bilds "
           "(1 = erstes Bild nach dem Zusammenführen aller Ordner).",
    "color_from": "Vordergrund: von welchem Himmel-Panel die Farbfaktoren übernommen werden. "
                  "„automatisch“ = erstes Himmel-Panel mit gleicher Kamera und gleichem Filter.",
    "position_of": "Vordergrund: Himmel-Panel, das an derselben Kameraposition aufgenommen wurde – liefert die "
                   "Startposition im Hugin-Projekt.",
    "range": "Schritte von … bis … für die gewählten Panels ausführen. Ein Schritt verwirft immer alle späteren "
             "Ergebnisse des Panels. Fehlen Vorstufen (nie gelaufen oder automatisch gelöscht), werden sie "
             "mitgerechnet – das Tool zeigt vorher, was passiert.\nRechtsklick auf eine Schrittspalte: "
             "„Nur dieser Schritt“, „Ab hier neu“, „Bis hier“.",
}

SETTINGS_FIELDS = [
    # (section, key, label, type, choices, help)
    ("Sternerkennung", "findstar_sigma", "Sigma (Schwelle)", float, None,
     "Erkennungsschwelle in Vielfachen des Rauschens. Kleiner = mehr, auch schwache Sterne; "
     "größer = nur helle. Siril-Standard 1,0."),
    ("Sternerkennung", "findstar_roundness", "Rundheit min.", float, None,
     "Mindest-Rundheit 0–1. Bei 16 mm sind Sterne am Rand leicht länglich – bei zu wenigen Sternen 0,3–0,4."),
    ("Sternerkennung", "findstar_radius", "Suchradius (px)", int, None,
     "Fenster in Pixeln, in dem ein Stern vermessen wird. Für große oder unscharfe Sterne erhöhen."),
    ("Sternerkennung", "findstar_relax", "Lockerer Modus (relax)", bool, None,
     "Lockert die Prüfung der Sternform, damit auch verzogene Sterne am Bildrand erkannt werden."),
    ("Registrierung", "reg_maxstars", "Referenzsterne (max)", int, None,
     "Wie viele Sterne je Einzelbild Siril nutzt, um die Bilder EINES Panels auszurichten (100–2000). "
     "Mehr = genauer bei starker Verzeichnung, etwas langsamer."),
    ("Registrierung", "reg_minpairs", "Mindest-Sternpaare", int, None,
     "Bilder mit weniger übereinstimmenden Sternen zum Referenzbild werden aussortiert (Wolken, Verwacklung)."),
    ("Registrierung", "reg_transf", "Transformation", str,
     [("homography", "Homographie"), ("affine", "Affin"), ("similarity", "Ähnlichkeit"), ("shift", "Verschiebung")],
     "Homographie ist für Weitwinkel ohne Nachführung nötig. Verschiebung/Ähnlichkeit nur für nachgeführte Tele."),
    ("Registrierung", "reg_interp", "Interpolation", str,
     [("lanczos4", "Lanczos4"), ("cubic", "Kubisch"), ("linear", "Linear"), ("area", "Fläche")],
     "Wie Pixel beim Ausrichten neu berechnet werden. Lanczos4 ist am schärfsten; bei dunklen Ringen um helle "
     "Sterne „Kubisch“ probieren."),
    ("Registrierung", "ref_mode", "Referenzbild", str,
     [("middle", "mittleres Bild"), ("best", "bestes Bild (Siril)"), ("manual", "manuell je Panel")],
     "Auf welches Bild ausgerichtet wird. Mittleres Bild: wenig Drehung zu allen anderen. Bestes Bild: Siril "
     "wählt in einem Vorlauf das schärfste Bild (2 Durchgänge). Manuell: Nummer je Panel."),
    ("Registrierung", "drizzle", "Drizzle (Bayer)", bool, None,
     "Bayer-Drizzle auf den unentwickelten Rohdaten: mehr Auflösung und weniger Farbrauschen, wenn die Bilder "
     "gegeneinander versetzt sind – ohne Nachführung von selbst, mit Nachführung nur mit Dithering. "
     "Kostet Zeit und Speicher. Zusammenspiel mit dem Objektivprofil im ersten Test prüfen."),
    ("Registrierung", "drizzle_scale", "Drizzle-Faktor", float, None,
     "1,0 für Weitwinkel (Bayer-Drizzle), 2,0 für Tele mit vielen versetzten Bildern."),
    ("Registrierung", "drizzle_pixfrac", "Drizzle-Pixelanteil", float, None,
     "Tropfengröße 0,1–1,0. Mit 1,0 beginnen; kleiner nur bei sehr vielen Bildern."),
    ("Kalibrierung", "cc_enable", "Cosmetic Correction", bool, None,
     "Heiße und kalte Pixel anhand des Master-Darks erkennen und ersetzen (nur wenn ein Dark vorhanden ist)."),
    ("Kalibrierung", "cc_sig_cold", "Sigma kalte Pixel", float, None,
     "Schwelle für kalte (zu dunkle) Pixel in Vielfachen des Rauschens. 0 schaltet die Korrektur ab."),
    ("Kalibrierung", "cc_sig_hot", "Sigma heiße Pixel", float, None,
     "Schwelle für heiße Pixel. Kleiner = mehr Pixel werden ersetzt. 3 ist üblich."),
    ("Stacking", "stack_weight", "Gewichtung", str,
     [("noise", "nach Rauschen"), ("wfwhm", "nach Schärfe (wFWHM)"), ("nbstars", "nach Sternanzahl"),
      ("none", "keine")],
     "Wie stark jedes Bild in den Stack eingeht. Nach Rauschen ist ohne Nachführung sinnvoll, weil sich "
     "Höhe und Lichtverschmutzung während der Serie ändern."),
    ("Stacking", "autocrop", "Autocrop", bool, None,
     "Ränder ohne volle Bildabdeckung nach dem Stacken abschneiden (vor Lösen und Hugin)."),
    ("Stacking", "stack_rej", "Rejection", str,
     [("w", "Winsorized Sigma"), ("s", "Sigma"), ("l", "Linear Fit"), ("g", "Generalized ESD"),
      ("a", "MAD"), ("p", "Perzentil"), ("n", "keine")],
     "Verfahren gegen Ausreißer wie Flugzeuge, Satelliten und Hotpixel. Winsorized Sigma ist ab ca. 15 Bildern "
     "ein guter Standard; Linear Fit / Generalized ESD bei sehr vielen Bildern."),
    ("Stacking", "stack_sig_low", "Sigma unten", float, None,
     "Ab welcher Abweichung nach unten ein Pixel verworfen wird. Kleiner = strenger. 3 ist üblich."),
    ("Stacking", "stack_sig_high", "Sigma oben", float, None,
     "Ab welcher Abweichung nach oben ein Pixel verworfen wird (Satelliten, Flugzeuge). 3 ist üblich."),
    ("Stacking", "stack_norm", "Normalisierung", str,
     [("addscale", "Additiv + Skalierung"), ("add", "Additiv"), ("mulscale", "Multiplikativ + Skalierung"),
      ("mul", "Multiplikativ"), ("none", "keine")],
     "Gleicht Helligkeitsunterschiede zwischen den Bildern aus. Additiv + Skalierung für Lights."),
    ("Stacking", "stack_best_pct", "Nur beste Bilder (%)", int, None,
     "Nur die schärfsten x % stacken (gewichtete FWHM). 100 = alle Bilder."),
    ("Stacking", "stack_rgb_equal", "RGB-Kanäle angleichen", bool, None,
     "Gleicht die Hintergründe von Rot, Grün und Blau an – ergibt einen neutralen Hintergrund."),
    ("Solving", "solve_order_stack", "SIP-Ordnung Stack", int, None,
     "Der Stack ist durch das Objektivprofil bereits entzerrt – eine niedrige Ordnung (2) reicht."),
    ("Solving", "control_max_px", "Max. Abweichung Kontrolle (px)", float, None,
     "Grenze für die Kontrolle des Profils am mittleren Bild. Wird sie überschritten, warnt das Tool."),
    ("Farbe (SPCC)", "spcc_catalog", "Katalog", str,
     [("localgaia", "Gaia lokal"), ("gaia", "Gaia online")],
     "Gaia-Spektren für die Farbkalibrierung. Lokal ist schneller und offline (Siril-Katalog installieren)."),
    ("Farbe (SPCC)", "spcc_whiteref", "Weißreferenz", "text", None,
     "Referenz für Weiß, genau wie in Sirils SPCC-Liste. Standard: Average Spiral Galaxy."),
    ("Sterne", "starnet_stretch", "StarNet: linear (-stretch)", bool, None,
     "Lineare Daten vorübergehend strecken, damit StarNet arbeiten kann – Ergebnis bleibt linear."),
    ("Sterne", "starnet_upscale", "StarNet: hochskalieren", bool, None,
     "Für sehr kleine Sterne (Weitwinkel) vor der Trennung 2× hochskalieren. Langsamer."),
    ("Panorama-Stitching (Hugin)", "pano_projection", "Projektion", str,
     [("equirect", "Equirektangular"), ("cylinder", "Zylindrisch"), ("stereographic", "Stereografisch")],
     "Startprojektion der Hugin-Datei; lässt sich in Hugin jederzeit ändern."),
    ("Panorama-Stitching (Hugin)", "pano_points", "Kontrollpunkte pro Bildpaar", int, None,
     "Wie viele Punkte je überlappendem Panelpaar in die Hugin-Datei geschrieben werden, gleichmäßig verteilt. "
     "30–50 reichen."),
    ("Panorama-Stitching (Hugin)", "pano_auto_stars", "Sternauswahl automatisch", bool, None,
     "Aus wie vielen hellen Sternen je Panel Kandidaten gesucht werden, rechnet das Tool selbst aus – genug, "
     "damit nach allen Prüfungen je Paar die gewünschte Punktzahl übrig bleibt."),
    ("Panorama-Stitching (Hugin)", "pano_stars", "Sternauswahl je Panel", int, None,
     "Nur wenn „automatisch“ aus ist: feste Anzahl heller Sterne je Panel."),
    ("Panorama-Stitching (Hugin)", "pano_radius", "Suchradius Einrasten (px)", float, None,
     "Wie weit vom berechneten Ort im Nachbarpanel nach dem passenden Stern gesucht wird."),
    ("Panorama-Stitching (Hugin)", "pano_min_sep", "Mindestabstand Nachbarsterne (px)", float, None,
     "Sterne mit einem ähnlich hellen Nachbarn in diesem Abstand werden nicht verwendet (keine Verwechslung)."),
    ("Panorama-Stitching (Hugin)", "pano_preview", "Vorschau-PNG je Bildpaar", bool, None,
     "Speichert je Panelpaar ein Bild mit nummerierten Punkten zur Kontrolle."),
]


class PpppApp:
    def __init__(self, root, script_dir, siril=None, siril_msg=""):
        self.root = root
        self.script_dir = script_dir
        self.siril = siril
        self.cfg = U.load_config()
        self.store = ProfileStore(self.cfg.get("profile_root") or default_profile_root(script_dir))
        self.project = Project(root="", name="Neues Projekt")
        self.dirty = False
        self.cur_panel = None
        self.cur_calib = None
        self._loading = False
        self.profile_map = {}
        self.filter_map = {}

        root.title(f"PPPP – Pano Panel Pre-Processor v{VERSION}")
        root.geometry("1320x900")
        root.minsize(1000, 700)
        U.apply_style(root)
        self._build()
        self.worker = U.Worker(root, self.logp, siril)
        self.logp.write(siril_msg or "")
        last = self.cfg.get("last_project")
        if last and os.path.isfile(os.path.join(last, "project.json")):
            try:
                self._open(last)
            except Exception as e:  # noqa: BLE001
                self.logp.write(_("Letztes Projekt nicht ladbar: {e}", e=e))
        self._refresh_all()
        root.protocol("WM_DELETE_WINDOW", self._close)

    # =================================================================== layout
    def _build(self):
        hdr = ttk.Frame(self.root, padding=(14, 10))
        hdr.pack(fill="x")
        left = ttk.Frame(hdr)
        left.pack(side="left", fill="x", expand=True)
        self.title_lbl = ttk.Label(left, text="", style="Title.TLabel")
        self.title_lbl.pack(anchor="w")
        self.path_lbl = ttk.Label(left, text="", style="Muted.TLabel")
        self.path_lbl.pack(anchor="w")
        if not desktop.qt:
            self.v_lang = tk.StringVar(value=dict(LANGUAGES)[i18n.LANG])
            lcb = ttk.Combobox(hdr, textvariable=self.v_lang, state="readonly", width=9,
                               values=[n for _k, n in LANGUAGES])
            lcb.pack(side="left", padx=(3, 12))
            lcb.bind("<<ComboboxSelected>>", lambda _e: self._switch_language())
            U.tip(lcb, "Sprache wechseln: Die Oberfläche wird neu aufgebaut.")
        for txt, cmd, sty in (("DDDD …", self._open_profiles, "TButton"),
                              ("Automatischer Import …", self._auto_import, "TButton"),
                              ("Neues Projekt", self._new, "TButton"),
                              ("Öffnen …", self._open_dialog, "TButton"),
                              ("Speichern", self._save, "Accent.TButton")):
            ttk.Button(hdr, text=txt, command=cmd, style=sty).pack(side="left", padx=3)

        if desktop.qt:
            from aaaa_common.qt_language import LanguageChoice
            self.cb_lang = LanguageChoice(i18n.LANG, self._switch_language).at_right(hdr.q.layout())
        body = ttk.PanedWindow(self.root, orient="vertical")
        body.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.nb = ttk.Notebook(body)
        body.add(self.nb, weight=4)
        self.tab_panels = ttk.Frame(self.nb, padding=8)
        self.tab_calib = ttk.Frame(self.nb, padding=8)
        self.tab_settings = ttk.Frame(self.nb, padding=8)
        self.nb.add(self.tab_panels, text="Panels")
        self.nb.add(self.tab_calib, text="Kalibrierung")
        self.nb.add(self.tab_settings, text="Einstellungen")
        self._build_panels(self.tab_panels)
        self._build_calib(self.tab_calib)
        self._build_settings(self.tab_settings)

        bottom = ttk.Frame(body)
        body.add(bottom, weight=1)
        self._build_actions(bottom)
        self.logp = U.LogPanel(bottom, height=6)
        self.logp.pack(fill="both", expand=True)

    # ------------------------------------------------------------------ panels
    def _build_panels(self, f):
        pw = ttk.PanedWindow(f, orient="horizontal")
        pw.pack(fill="both", expand=True)
        lf = ttk.Frame(pw)
        pw.add(lf, weight=4)
        bar = ttk.Frame(lf)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Panels", style="Title.TLabel").pack(side="left")
        for txt, cmd in (("Entfernen", self._del_panel), ("Duplizieren", self._dup_panel),
                         ("+ Panel", self._add_panel)):
            ttk.Button(bar, text=txt, command=cmd).pack(side="right", padx=2)
        if desktop.qt:
            from PySide6.QtWidgets import QPushButton
            button = QPushButton(_("+ FITS-Master"), bar.q)
            button.clicked.connect(self._add_master)
            bar.q.layout().addWidget(button)
        cols = ("name", "mode", "count", "profile") + tuple(f"s_{d.id}" for d in STEP_DEFS)
        self.ptree = ttk.Treeview(lf, columns=cols, show="tree headings", selectmode="extended")
        self.ptree.heading("#0", text="ID")
        self.ptree.column("#0", width=50, stretch=False)
        for c, t, w in (("name", "Name", 100), ("mode", "Modus", 76), ("count", "Bilder", 76),
                        ("profile", "Profil (Kamera · Objektiv · Filter)", 120)):
            self.ptree.heading(c, text=t)
            self.ptree.column(c, width=w, stretch=c in ("name", "profile"))
        for d in STEP_DEFS:
            self.ptree.heading(f"s_{d.id}", text=str(d.num))
            self.ptree.column(f"s_{d.id}", width=40, stretch=False, anchor="center")
        self.ptree.pack(fill="both", expand=True)
        self.ptree.bind("<<TreeviewSelect>>", lambda _e: self._select_panel())
        for ev in ("<Button-3>", "<Button-2>"):
            self.ptree.bind(ev, self._step_menu)
        legend = "   ".join(f"{d.num} {_(d.label)}" for d in STEP_DEFS)
        ttk.Label(lf, text=legend, style="Muted.TLabel", wraplength=700, justify="left").pack(anchor="w", pady=(4, 0))
        ttk.Label(lf, text="✓ fertig · ○ gelöscht (neu erzeugbar) · · offen · ✗ Fehler · – entfällt   "
                           "Rechtsklick auf eine Schrittspalte: einzelne Schritte ausführen",
                  style="Muted.TLabel").pack(anchor="w")

        sf = U.ScrollFrame(pw, padding=(10, 0, 0, 0))
        pw.add(sf, weight=3)
        self.root.after(300, lambda: pw.winfo_exists() and pw.sashpos(0, int(pw.winfo_width() * 0.6)))
        rf = sf.inner
        self.detail = rf
        self._build_panel_detail(rf)

    def _build_panel_detail(self, f):
        self.v_name = tk.StringVar()
        self.v_mode = tk.StringVar(value="sky")
        self.v_filter = tk.StringVar()
        self.v_profile = tk.StringVar()
        self.v_channel = tk.StringVar(value="rgb")
        self.v_solve = tk.BooleanVar(value=True)
        self.v_control = tk.BooleanVar(value=True)
        self.v_out_fit = tk.BooleanVar(value=True)
        self.v_out_tl = tk.BooleanVar(value=True)
        self.v_out_ts = tk.BooleanVar(value=True)
        self.v_tiff_lin = tk.BooleanVar(value=False)
        self.v_fcalib = tk.StringVar()

        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Label(top, text="Name").grid(row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.v_name, width=28).grid(row=0, column=1, sticky="ew", padx=6)
        mf = ttk.Frame(top)
        mf.grid(row=0, column=2, sticky="e")
        U.help_label(mf, "Modus", HELP["mode"]).pack(side="left", padx=(0, 4))
        for val, txt in MODES:
            ttk.Radiobutton(mf, text=txt, value=val, variable=self.v_mode).pack(side="left")
        top.columnconfigure(1, weight=1)

        fl = ttk.LabelFrame(f, text="Ordner & Kalibriersatz", padding=6)
        fl.pack(fill="x", pady=(10, 0))
        if desktop.qt:
            from PySide6.QtWidgets import QLabel
            from PySide6.QtCore import Qt
            self.light_box = fl.q
            self.mode_box = mf.q
            self.master_label = QLabel(f.q)
            self.master_label.setTextFormat(Qt.PlainText)
            self.master_label.setWordWrap(True)
            self.master_label.hide()
            f.q.layout().addWidget(self.master_label)
        U.tip(fl, HELP["folders"])
        self.ftree = ttk.Treeview(fl, columns=("n", "calib"), show="tree headings", height=3)
        self.ftree.heading("#0", text="Ordner")
        self.ftree.heading("n", text="Bilder")
        self.ftree.heading("calib", text="Kalibriersatz")
        self.ftree.column("#0", width=250)
        self.ftree.column("n", width=80, stretch=False)
        self.ftree.column("calib", width=160)
        self.ftree.pack(fill="x")
        self.ftree.bind("<<TreeviewSelect>>", lambda _e: self._select_folder())
        fb = ttk.Frame(fl)
        fb.pack(fill="x", pady=(6, 0))
        ttk.Button(fb, text="+ Ordner …", command=self._add_folder).pack(side="left")
        ttk.Button(fb, text="Entfernen", command=self._del_folder).pack(side="left", padx=4)
        ttk.Label(fb, text="Kalibriersatz:").pack(side="left", padx=(12, 4))
        self.cb_fcalib = ttk.Combobox(fb, textvariable=self.v_fcalib, state="readonly", width=28)
        self.cb_fcalib.pack(side="left", fill="x", expand=True)
        self.cb_fcalib.bind("<<ComboboxSelected>>", lambda _e: self._set_folder_calib())
        fb2 = ttk.Frame(fl)
        fb2.pack(fill="x", pady=(4, 0))
        ttk.Label(fb2, text="Satz übernehmen für:", style="Muted.TLabel").pack(side="left", padx=(0, 4))
        b = ttk.Button(fb2, text="dieses Panel", command=lambda: self._apply_calib("panel"))
        U.tip(b, "Den Kalibriersatz des gewählten Ordners für alle Ordner dieses Panels übernehmen.")
        b.pack(side="left", padx=2)
        b = ttk.Button(fb2, text="markierte Panels", command=lambda: self._apply_calib("selected"))
        U.tip(b, "Den Kalibriersatz des gewählten Ordners für alle Ordner aller links markierten Panels "
                 "übernehmen (Mehrfachauswahl mit Strg/Umschalt).")
        b.pack(side="left", padx=2)
        b = ttk.Button(fb2, text="Vorschlag", command=self._suggest_calib)
        U.tip(b, "Passenden Kalibriersatz für den gewählten Ordner vorschlagen: gleiche Kamera, passendes Objektiv, "
                 "Aufnahmedatum am nächsten (aus den EXIF-Daten).")
        b.pack(side="left", padx=2)
        self.exif_lbl = ttk.Label(fl, text="", style="Ok.TLabel")
        self.exif_lbl.pack(anchor="w", pady=(6, 0))
        self.calib_warn = ttk.Label(fl, text="", style="Warn.TLabel", wraplength=520, justify="left")

        pf = ttk.LabelFrame(f, text="Objektivprofil", padding=6)
        pf.pack(fill="x", pady=(10, 0))
        U.help_label(pf, "Filter", HELP["filter"], row=0, column=0, sticky="w")
        self.cb_filter = ttk.Combobox(pf, textvariable=self.v_filter, state="readonly", width=20)
        self.cb_filter.grid(row=0, column=1, sticky="w", padx=6, pady=2)
        U.help_label(pf, "Profil", HELP["profile"], row=1, column=0, sticky="w")
        self.cb_profile = ttk.Combobox(pf, textvariable=self.v_profile, state="readonly", width=46)
        self.cb_profile.grid(row=1, column=1, sticky="ew", padx=6, pady=2)
        pf.columnconfigure(1, weight=1)
        self.cb_filter.bind("<<ComboboxSelected>>", lambda _e: self._filter_changed())

        row = ttk.Frame(f)
        row.pack(fill="x", pady=(10, 0))
        kf = ttk.LabelFrame(row, text="Kanal", padding=6)
        kf.pack(side="left", fill="both", expand=True)
        U.tip(kf, HELP["channel"])
        for val, txt in CHANNELS:
            ttk.Radiobutton(kf, text=txt, value=val, variable=self.v_channel).pack(anchor="w")
        of = ttk.LabelFrame(row, text="Ausgabe", padding=6)
        of.pack(side="left", fill="both", expand=True, padx=6)
        U.tip(of, HELP["outputs"])
        ttk.Checkbutton(of, text="FIT linear (32 Bit)", variable=self.v_out_fit).pack(anchor="w")
        ttk.Checkbutton(of, text="TIFF linear (16 Bit)", variable=self.v_out_tl).pack(anchor="w")
        ttk.Checkbutton(of, text="TIFF gestretcht", variable=self.v_out_ts).pack(anchor="w")
        sf = ttk.LabelFrame(row, text="Solving (blind)", padding=6)
        sf.pack(side="left", fill="both", expand=True)
        self.solve_box = ttk.Checkbutton(sf, text="Stack lösen", variable=self.v_solve)
        U.tip(self.solve_box, HELP["solve"]).pack(anchor="w")
        U.tip(ttk.Checkbutton(sf, text="Profil prüfen", variable=self.v_control),
              HELP["control"]).pack(anchor="w")
        self.cb_tifflin = ttk.Checkbutton(sf, text="TIFF ist linear", variable=self.v_tiff_lin)
        U.tip(self.cb_tifflin, HELP["tiff_linear"])
        self.cb_tifflin.pack(anchor="w")

        vf = ttk.LabelFrame(f, text="Verarbeitung", padding=6)
        vf.pack(fill="x", pady=(10, 0))
        self.v_color = tk.StringVar(value="spcc")
        self.v_bg = tk.BooleanVar(value=True)
        self.v_bgset = tk.StringVar(value=DEFAULT_BG)
        self.v_mask = tk.StringVar()
        self.v_stars = tk.BooleanVar(value=False)
        self.v_ref = tk.StringVar(value="0")
        self.v_color_from = tk.StringVar()
        self.v_position_of = tk.StringVar()
        U.help_label(vf, "Farbe", HELP["color"], row=0, column=0, sticky="w")
        cf = ttk.Frame(vf)
        cf.grid(row=0, column=1, columnspan=3, sticky="w", padx=6)
        for val, txt in COLOR_MODES:
            ttk.Radiobutton(cf, text=txt, value=val, variable=self.v_color).pack(side="left", padx=(0, 6))
        cb = ttk.Checkbutton(vf, text="Hintergrund (mild)", variable=self.v_bg)
        U.tip(cb, HELP["bg"])
        cb.grid(row=1, column=0, sticky="w", pady=2)
        self.cb_bgset = ttk.Combobox(vf, textvariable=self.v_bgset, state="readonly", width=20)
        self.cb_bgset.grid(row=1, column=1, sticky="w", padx=6)
        U.tip(self.cb_bgset, "Parametersatz der Hintergrundentfernung für dieses Panel.")
        b = ttk.Button(vf, text="Einstellen …", command=self._open_background)
        U.tip(b, "Hintergrundentfernung an diesem Panel mit Vorschau abstimmen, durch die Panels klicken, "
                 "Himmelsmaske korrigieren und Parameter auf andere Panels übernehmen.")
        b.grid(row=1, column=2, sticky="w")
        U.help_label(vf, "Himmelsmaske", HELP["mask"], row=2, column=0, sticky="w")
        self.cb_mask = ttk.Combobox(vf, textvariable=self.v_mask, state="readonly", width=14,
                                    values=[t for _k, t in MASK_MODES])
        self.cb_mask.grid(row=2, column=1, sticky="w", padx=6, pady=2)
        cb = ttk.Checkbutton(vf, text="Sterne trennen (StarNet)", variable=self.v_stars)
        U.tip(cb, HELP["stars"])
        cb.grid(row=2, column=2, columnspan=2, sticky="w")
        U.help_label(vf, "Referenzbild Nr.", HELP["ref"], row=3, column=0, sticky="w")
        ttk.Entry(vf, textvariable=self.v_ref, width=6).grid(row=3, column=1, sticky="w", padx=6, pady=2)
        U.help_label(vf, "Farbe von", HELP["color_from"], row=4, column=0, sticky="w")
        self.cb_color_from = ttk.Combobox(vf, textvariable=self.v_color_from, state="readonly", width=20)
        self.cb_color_from.grid(row=4, column=1, sticky="w", padx=6, pady=2)
        U.help_label(vf, "Position wie", HELP["position_of"], row=4, column=2, sticky="w")
        self.cb_position_of = ttk.Combobox(vf, textvariable=self.v_position_of, state="readonly", width=16)
        self.cb_position_of.grid(row=4, column=3, sticky="w", padx=6, pady=2)

        for v in (self.v_name, self.v_mode, self.v_profile, self.v_channel, self.v_solve, self.v_control,
                  self.v_out_fit, self.v_out_tl, self.v_out_ts, self.v_tiff_lin, self.v_color, self.v_bg,
                  self.v_bgset, self.v_mask, self.v_stars, self.v_ref, self.v_color_from, self.v_position_of):
            v.trace_add("write", lambda *_: self._detail_changed())
        self._enable_detail(False)

    def _enable_detail(self, on):
        def walk(w):
            for c in w.winfo_children():
                try:
                    if isinstance(c, ttk.Combobox):
                        c.configure(state="readonly" if on else "disabled")
                    elif isinstance(c, (ttk.Entry, ttk.Button, ttk.Radiobutton, ttk.Checkbutton)):
                        c.state(["!disabled"] if on else ["disabled"])
                except tk.TclError:
                    pass
                walk(c)
        walk(self.detail)

    # ------------------------------------------------------------------ calibration
    def _build_calib(self, f):
        pw = ttk.PanedWindow(f, orient="horizontal")
        pw.pack(fill="both", expand=True)
        lf = ttk.Frame(pw)
        pw.add(lf, weight=1)
        bar = ttk.Frame(lf)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Kalibriersätze", style="Title.TLabel").pack(side="left")
        ttk.Button(bar, text="Entfernen", command=self._del_calib).pack(side="right", padx=2)
        ttk.Button(bar, text="+ Satz", command=self._add_calib).pack(side="right", padx=2)
        self.ctree = ttk.Treeview(lf, columns=("info",), show="tree headings")
        self.ctree.heading("#0", text="Name")
        self.ctree.heading("info", text="Kamera · Objektiv · Filter")
        self.ctree.column("#0", width=230)
        self.ctree.pack(fill="both", expand=True)
        self.ctree.bind("<<TreeviewSelect>>", lambda _e: self._select_calib())

        rf = ttk.Frame(pw, padding=(10, 0, 0, 0))
        pw.add(rf, weight=2)
        self.cdetail = rf
        self.vc_name = tk.StringVar()
        self.vc_cam = tk.StringVar()
        self.vc_lens = tk.StringVar()
        self.vc_filter = tk.StringVar()
        g = ttk.Frame(rf)
        g.pack(fill="x")
        ttk.Label(g, text="Name").grid(row=0, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.vc_name).grid(row=0, column=1, columnspan=5, sticky="ew", padx=6, pady=2)
        self.cb_ccam = ttk.Combobox(g, textvariable=self.vc_cam, state="readonly", width=18)
        self.cb_clens = ttk.Combobox(g, textvariable=self.vc_lens, state="readonly", width=18)
        self.cb_cfilter = ttk.Combobox(g, textvariable=self.vc_filter, state="readonly", width=14)
        for i, (t, w) in enumerate((("Kamera", self.cb_ccam), ("Objektiv", self.cb_clens),
                                    ("Filter", self.cb_cfilter))):
            ttk.Label(g, text=t).grid(row=1, column=2 * i, sticky="w", pady=(6, 0))
            w.grid(row=1, column=2 * i + 1, sticky="ew", padx=6, pady=(6, 0))
        g.columnconfigure(1, weight=1)

        tbl = ttk.LabelFrame(rf, text="Kalibrierbilder", padding=6)
        tbl.pack(fill="x", pady=(10, 0))
        self.calib_rows = {}
        for r, (key, label, tipt) in enumerate((
                ("bias", "Bias", "Offset-Bilder (kürzeste Belichtung, Objektivdeckel drauf)."),
                ("dark", "Darks", "Dunkelbilder mit gleicher Belichtung, ISO und Temperatur wie die Lights. "
                                  "Enthalten den Bias – Bias wird dann nicht zusätzlich abgezogen."),
                ("darkflat", "Dark-Flats", "Dunkelbilder mit der Belichtung der Flats. Ersetzt Bias beim "
                                           "Kalibrieren der Flats."),
                ("flat", "Flats", "Gleichmäßig ausgeleuchtete Bilder mit gleichem Fokus, Filter und Objektiv. "
                                  "Korrigieren Vignettierung und Staub."))):
            U.help_label(tbl, label, tipt, row=r, column=0, sticky="w", pady=3)
            kv, pv = tk.StringVar(value=_("nicht verwendet")), tk.StringVar()
            cb = ttk.Combobox(tbl, textvariable=kv, state="readonly", width=18,
                              values=[t for _k, t in CALIB_KINDS])
            cb.grid(row=r, column=1, padx=6)
            e = ttk.Entry(tbl, textvariable=pv, width=50)
            e.grid(row=r, column=2, sticky="ew")
            b = ttk.Button(tbl, text="…", width=3, command=lambda k=key: self._pick_calib_path(k))
            b.grid(row=r, column=3, padx=(4, 0))
            st = ttk.Label(tbl, text="", style="Muted.TLabel", width=16)
            st.grid(row=r, column=4, padx=(8, 0), sticky="w")
            self.calib_rows[key] = (kv, pv, st)
            kv.trace_add("write", lambda *_: self._calib_changed())
            pv.trace_add("write", lambda *_: self._calib_changed())
        tbl.columnconfigure(2, weight=1)
        for v in (self.vc_name, self.vc_cam, self.vc_lens, self.vc_filter):
            v.trace_add("write", lambda *_: self._calib_changed())
        bf = ttk.Frame(rf)
        bf.pack(fill="x", pady=(10, 0))
        ttk.Button(bf, text="Master erzeugen", style="Accent.TButton", command=self._build_masters).pack(side="left")
        self.calib_used = ttk.Label(rf, text="", style="Muted.TLabel", wraplength=600, justify="left")
        self.calib_used.pack(anchor="w", pady=(10, 0))

    # ------------------------------------------------------------------ settings
    def _build_settings(self, f):
        canvas = tk.Canvas(f, bg=U.PANEL, highlightthickness=0)
        sb = ttk.Scrollbar(f, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        ttk.Label(inner, text="Unterstrichene Begriffe: Maus darüber zeigt die Erklärung.",
                  style="Muted.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        self.set_widgets = {}
        frames = {}
        order = []
        for sec, *_rest in SETTINGS_FIELDS:
            if sec not in frames:
                frames[sec] = None
                order.append(sec)
        for i, sec in enumerate(order):
            lf = ttk.LabelFrame(inner, text=sec, padding=8)
            lf.grid(row=1 + i // 3, column=i % 3, sticky="nsew", padx=6, pady=6)
            frames[sec] = [lf, 0]
        for sec, key, label, kind, choices, helptext in SETTINGS_FIELDS:
            lf, r = frames[sec]
            if kind is bool:
                v = tk.BooleanVar()
                w = ttk.Checkbutton(lf, text=label, variable=v)
                w.grid(row=r, column=0, columnspan=2, sticky="w", pady=2)
                U.tip(w, helptext)
                self.set_widgets[key] = ("bool", v)
            elif kind == "text":
                U.help_label(lf, label, helptext, row=r, column=0, sticky="w", pady=2)
                v = tk.StringVar()
                ttk.Entry(lf, textvariable=v, width=24).grid(row=r, column=1, sticky="e", padx=(8, 0), pady=2)
                self.set_widgets[key] = ("text", v)
            elif choices:
                U.help_label(lf, label, helptext, row=r, column=0, sticky="w", pady=2)
                v = tk.StringVar()
                cb = ttk.Combobox(lf, textvariable=v, state="readonly", width=22,
                                  values=[t for _k, t in choices])
                cb.grid(row=r, column=1, sticky="e", padx=(8, 0), pady=2)
                self.set_widgets[key] = ("choice", v, choices)
            else:
                U.help_label(lf, label, helptext, row=r, column=0, sticky="w", pady=2)
                nf = U.NumberField(lf, 0, kind)
                nf.entry.grid(row=r, column=1, sticky="e", padx=(8, 0), pady=2)
                self.set_widgets[key] = ("num", nf)
            frames[sec][1] = r + 1
        n = len(order)
        cl = ttk.LabelFrame(inner, text="Speicherplatz & Aufräumen", padding=8)
        cl.grid(row=1 + (n + 2) // 3, column=0, columnspan=2, sticky="nsew", padx=6, pady=6)
        self.v_autodel = {}
        for r, (sid, txt) in enumerate((("convert", "nach 200 Kalibrieren"),
                                        ("calibrate", "nach 300 Registrieren / 400 Stacken"),
                                        ("register", "nach 400 Stacken"))):
            v = tk.BooleanVar(value=True)
            cbx = ttk.Checkbutton(cl, text=_("{s} {name} automatisch löschen – {txt}", s=STEP[sid].num,
                                             name=_(STEP[sid].label), txt=_(txt)), variable=v)
            cbx.grid(row=r, column=0, sticky="w", pady=1)
            U.tip(cbx, "Daten dieses Schritts werden gelöscht, sobald der folgende Schritt erfolgreich war. "
                       "Sie lassen sich jederzeit aus den Originalen neu erzeugen – ein Neustart ab einem "
                       "späteren Schritt rechnet sie dann aber erst neu. Für Panels, die du noch abstimmst, "
                       "ausschalten.")
            self.v_autodel[sid] = v
        ttk.Button(cl, text="Aufräumen …", style="Warn.TButton", command=self._cleanup).grid(
            row=3, column=0, sticky="w", pady=(8, 0))
        pfad = ttk.LabelFrame(inner, text="Pfade", padding=8)
        pfad.grid(row=1 + (n + 2) // 3, column=2, sticky="nsew", padx=6, pady=6)
        U.help_label(pfad, "Ordner Objektivprofile",
                     "Ordner mit allen Objektivprofilen (gilt für diesen Rechner). Kann ein Cloud- oder Git-Ordner "
                     "sein, damit mehrere Rechner dieselben Profile nutzen.", row=0, column=0, sticky="w")
        self.v_profroot = tk.StringVar(value=self.store.root)
        ttk.Entry(pfad, textvariable=self.v_profroot, width=36).grid(row=1, column=0, sticky="ew", pady=2)
        ttk.Button(pfad, text="Wählen …", command=self._pick_profroot).grid(row=1, column=1, padx=4)
        for c in range(3):
            inner.columnconfigure(c, weight=1)

    def _settings_to_ui(self):
        st = self.project.settings
        for key, w in self.set_widgets.items():
            val = getattr(st, key)
            if w[0] == "bool":
                w[1].set(bool(val))
            elif w[0] == "text":
                w[1].set(str(val))
            elif w[0] == "choice":
                w[1].set(_(dict(w[2]).get(val, val)))
            else:
                w[1].set(val)
        for k, v in self.v_autodel.items():
            v.set(bool(st.auto_delete.get(k, True)))

    def _ui_to_settings(self):
        st = self.project.settings
        for key, w in self.set_widgets.items():
            if w[0] == "bool":
                setattr(st, key, bool(w[1].get()))
            elif w[0] == "text":
                setattr(st, key, w[1].get().strip())
            elif w[0] == "choice":
                rev = {_(t): k for k, t in w[2]}
                setattr(st, key, rev.get(w[1].get(), getattr(st, key)))
            else:
                setattr(st, key, w[1].get(getattr(st, key)))
        st.reg_maxstars = max(100, min(2000, st.reg_maxstars))
        st.stack_best_pct = max(1, min(100, st.stack_best_pct))
        st.auto_delete = {k: bool(v.get()) for k, v in self.v_autodel.items()}
        st.drizzle_scale = max(0.1, min(3.0, st.drizzle_scale))
        st.drizzle_pixfrac = max(0.1, min(1.0, st.drizzle_pixfrac))

    # ------------------------------------------------------------------ actions
    def _build_actions(self, f):
        bar = ttk.Frame(f, padding=(8, 8, 8, 2))
        bar.pack(fill="x")
        self.v_scope = tk.StringVar(value="sel")
        ttk.Label(bar, text="Ausführen für:").pack(side="left")
        ttk.Radiobutton(bar, text="Auswahl", value="sel", variable=self.v_scope).pack(side="left", padx=4)
        ttk.Radiobutton(bar, text="alle Panels", value="all", variable=self.v_scope).pack(side="left", padx=(4, 14))
        self.run_buttons = []
        b = ttk.Button(bar, text="Sternerkennung testen", command=self._test_stars)
        U.tip(b, HELP["test"])
        b.pack(side="left", padx=2)
        self.run_buttons.append(b)
        b = ttk.Button(bar, text="▶  Alle Schritte", style="Accent.TButton", command=lambda: self._run(None, None))
        U.tip(b, "Führt alle Schritte für die gewählten Panels aus. Zwischenschritte werden je nach "
                 "Einstellung automatisch gelöscht.")
        b.pack(side="left", padx=2)
        self.run_buttons.append(b)
        ttk.Button(bar, text="Abbrechen", style="Danger.TButton", command=self._cancel).pack(side="right", padx=2)
        b = ttk.Button(bar, text="Aufräumen …", style="Warn.TButton", command=self._cleanup)
        U.tip(b, HELP["cleanup"])
        b.pack(side="right", padx=2)
        bar2 = ttk.Frame(f, padding=(8, 2, 8, 2))
        bar2.pack(fill="x")
        titles = [_(step_title(sid)) for sid in STEP_IDS]
        self.v_from = tk.StringVar(value=titles[0])
        self.v_to = tk.StringVar(value=titles[-1])
        U.help_label(bar2, "Schritte von", HELP["range"]).pack(side="left", padx=(0, 4))
        ttk.Combobox(bar2, textvariable=self.v_from, state="readonly", width=16, values=titles).pack(side="left")
        ttk.Label(bar2, text="bis").pack(side="left", padx=4)
        ttk.Combobox(bar2, textvariable=self.v_to, state="readonly", width=16, values=titles).pack(side="left")
        b = ttk.Button(bar2, text="▶  Ausführen", command=self._run_range)
        U.tip(b, HELP["range"])
        b.pack(side="left", padx=6)
        self.run_buttons.append(b)
        if desktop.qt:
            from PySide6.QtWidgets import QPushButton
            self.ptgui_button = QPushButton(_("PTGui-Projekt erzeugen"), bar2.q)
            self.ptgui_button.setToolTip(_("Experimentelles PTGui-Legacy-Projekt (.pts) mit Sternkontrollpunkten"))
            self.ptgui_button.clicked.connect(self._make_pts)
            bar2.q.layout().addWidget(self.ptgui_button)
        b = ttk.Button(bar2, text="Hugin-Projekt erzeugen", command=self._make_pto)
        U.tip(b, "Schritt 900: Hugin-Datei mit allen exportierten Panels, Startpositionen aus dem Plate-Solve, "
                 "Objektivparametern für Vordergrundbilder und Kontrollpunkten aus den Sternen.")
        b.pack(side="right", padx=2)
        self.run_buttons.append(b)
        b = ttk.Button(bar2, text="Hintergrund einstellen …", command=self._open_background)
        U.tip(b, HELP["bg"])
        b.pack(side="right", padx=2)

    # =================================================================== data -> UI
    def _refresh_all(self):
        self._loading = True
        try:
            p = self.project
            self.title_lbl.configure(text=f"PPPP · {p.name}" + (" *" if self.dirty else ""))
            self.path_lbl.configure(text=p.path if p.root else "noch nicht gespeichert")
            eq = self.store.equipment
            self.filter_map = {f.name: f.id for f in eq.filters}
            self.cb_filter.configure(values=list(self.filter_map))
            self.cb_ccam.configure(values=[""] + [c.id for c in eq.cameras])
            self.cb_clens.configure(values=[""] + [x.id for x in eq.lenses])
            self.cb_cfilter.configure(values=[f.id for f in eq.filters])
            self.cb_fcalib.configure(values=["(keiner)"] + [c.name for c in p.calib_sets])
            self.cb_bgset.configure(values=list(p.bg_sets))
            skies = [f"{x.id} {x.name}" for x in p.panels if x.mode == "sky"]
            self.cb_color_from.configure(values=[_("automatisch")] + skies)
            self.cb_position_of.configure(values=[_("(keine)")] + skies)
            self._fill_panel_tree()
            self._fill_calib_tree()
            self._settings_to_ui()
        finally:
            self._loading = False
        self._select_panel()
        self._select_calib()

    def _panel_row(self, pn):
        n = sum(len(list_images(f.path)) for f in pn.folders if os.path.isdir(f.path))
        kinds = {input_kind(f.path) for f in pn.folders if os.path.isdir(f.path)}
        kind = "NEF" if kinds == {"raw"} else "TIFF" if kinds == {"tiff"} else "/".join(sorted(kinds)) or "–"
        cnt = f"{n} {kind}" + (" · " + _("{n} Ordner", n=len(pn.folders)) if len(pn.folders) > 1 else "")
        if pn.master_path:
            cnt = _("Master + WCS") if pn.master_wcs else _("Master")
        steps = []
        for sid in STEP_IDS:
            st = self.project.step_state(pn, sid) if self.project.root else \
                ("na" if sid not in pn.steps() else "open")
            steps.append(STATE_SYM[st])
        flt = next((f.name for f in self.store.equipment.filters if f.id == pn.filter), pn.filter)
        prof = pn.profile.replace("__", " · ") if pn.profile else _("– kein Profil – ({flt})", flt=flt)
        return (pn.name, _(dict(MODES)[pn.mode]), cnt, prof, *steps)

    def _fill_panel_tree(self):
        sel = self.ptree.selection()
        self.ptree.delete(*self.ptree.get_children())
        for pn in self.project.panels:
            self.ptree.insert("", "end", iid=pn.id, text=pn.id, values=self._panel_row(pn))
        keep = [s for s in sel if self.ptree.exists(s)]
        if keep:
            self.ptree.selection_set(keep)
        elif self.project.panels:
            self.ptree.selection_set(self.project.panels[0].id)

    def _select_panel(self):
        sel = self.ptree.selection()
        self.cur_panel = self.project.panel(sel[0]) if sel else None
        pn = self.cur_panel
        self._loading = True
        try:
            self._enable_detail(pn is not None)
            if desktop.qt:
                master = bool(pn and pn.master_path)
                self.light_box.setVisible(not master)
                self.mode_box.setEnabled(not master)
                self.solve_box.q.parentWidget().setEnabled(not master or not pn.master_wcs)
                self.master_label.setVisible(master)
                if master:
                    status = _("Master + WCS") if pn.master_wcs else _("Master ohne WCS")
                    self.master_label.setText(f"{status} · {pn.master_path}")
            if pn is None:
                return
            self.v_name.set(pn.name)
            self.v_mode.set(pn.mode)
            self.v_channel.set(pn.channel)
            self.v_solve.set(pn.solve)
            self.v_control.set(pn.control_solve)
            self.v_out_fit.set(pn.out_fit)
            self.v_out_tl.set(pn.out_tif_linear)
            self.v_out_ts.set(pn.out_tif_stretched)
            self.v_tiff_lin.set(pn.tiff_linear)
            self.v_color.set(pn.color_mode)
            self.v_bg.set(pn.background)
            self.v_bgset.set(pn.bg_set)
            self.v_mask.set(_(dict(MASK_MODES).get(pn.sky_mask, "automatisch")))
            self.v_stars.set(pn.stars)
            self.v_ref.set(str(pn.ref_manual))
            ref = self.project.panel(pn.color_from) if pn.color_from else None
            self.v_color_from.set(f"{ref.id} {ref.name}" if ref else _("automatisch"))
            ref = self.project.panel(pn.position_of) if pn.position_of else None
            self.v_position_of.set(f"{ref.id} {ref.name}" if ref else _("(keine)"))
            flt = next((f.name for f in self.store.equipment.filters if f.id == pn.filter), "")
            self.v_filter.set(flt)
            self._fill_folders()
            self._update_profiles()
        finally:
            self._loading = False

    def _fill_folders(self):
        pn = self.cur_panel
        self.ftree.delete(*self.ftree.get_children())
        for i, f in enumerate(pn.folders):
            n = len(list_images(f.path)) if os.path.isdir(f.path) else 0
            cs = self.project.calib(f.calib)
            self.ftree.insert("", "end", iid=str(i), text=f.path,
                              values=(f"{n} {input_kind(f.path)}" if n else _("Ordner fehlt"), cs.name if cs else _("(keiner)")))
        if pn.folders:
            self.ftree.selection_set("0")
            self._select_folder()
        self._update_exif()

    def _update_exif(self):
        pn = self.cur_panel
        self.exif_info = None
        if not pn or not pn.folders:
            self.exif_lbl.configure(text="")
            return
        try:
            from aaaa_common.exif import folder_exif
            info = folder_exif(pn.folders[0].path)
        except Exception:
            info = {}
        self.exif_info = info
        if info.get("model"):
            txt = _("EXIF erkannt: {model} · {lens} · {focal} mm", model=info["model"], lens=info.get("lens") or "?",
                    focal=f"{info.get('focal_mm', 0):g}")
            if info.get("mixed"):
                txt += _("  – ACHTUNG: gemischte Kamera/Objektiv-Daten im Ordner")
            self.exif_lbl.configure(text=txt, style="Warn.TLabel" if info.get("mixed") else "Ok.TLabel")
        else:
            self.exif_lbl.configure(text="keine EXIF-Daten gefunden", style="Muted.TLabel")

    def _update_profiles(self):
        pn = self.cur_panel
        info = self.exif_info or {}
        cands = self.store.candidates(info.get("model"), info.get("lens"))
        fid = self.filter_map.get(self.v_filter.get(), pn.filter if pn else "")
        self.profile_map = {}
        for prof, size_ok in cands:
            q = prof.get("quality") or {}
            mark = "✓" if size_ok and q.get("coverage_ok", True) else "⚠"
            txt = f"{prof['id'].replace('__', ' · ')} – {prof.get('created', '')[:10]} {mark}"
            if prof.get("filter") == fid:
                self.profile_map = {txt: prof["id"], **self.profile_map}
            else:
                self.profile_map[txt] = prof["id"]
        self.cb_profile.configure(values=list(self.profile_map))
        cur = next((t for t, i in self.profile_map.items() if pn and i == pn.profile), "")
        if not cur and pn and not pn.profile and not pn.master_path:
            cur = next((t for t, i in self.profile_map.items() if i.endswith(f"__{fid}")), "")
            if cur:
                pn.profile = self.profile_map[cur]
        self.v_profile.set(cur)

    # =================================================================== UI -> data
    def _mark_dirty(self):
        if not self.dirty:
            self.dirty = True
            self.title_lbl.configure(text=f"PPPP · {self.project.name} *")

    def _detail_changed(self):
        if self._loading or not self.cur_panel:
            return
        pn = self.cur_panel
        pn.name = self.v_name.get().strip() or pn.name
        pn.mode = self.v_mode.get()
        pn.channel = self.v_channel.get()
        pn.solve = bool(self.v_solve.get())
        pn.control_solve = bool(self.v_control.get())
        pn.out_fit = bool(self.v_out_fit.get())
        pn.out_tif_linear = bool(self.v_out_tl.get())
        pn.out_tif_stretched = bool(self.v_out_ts.get())
        pn.tiff_linear = bool(self.v_tiff_lin.get())
        pn.color_mode = self.v_color.get()
        pn.background = bool(self.v_bg.get())
        pn.bg_set = self.v_bgset.get() or DEFAULT_BG
        pn.sky_mask = {_(t): k for k, t in MASK_MODES}.get(self.v_mask.get(), pn.sky_mask)
        pn.stars = bool(self.v_stars.get())
        try:
            pn.ref_manual = max(0, int(self.v_ref.get() or 0))
        except ValueError:
            pass
        pn.color_from = self.v_color_from.get().split(" ")[0] if self.v_color_from.get()[:1] == "P" else ""
        pn.position_of = self.v_position_of.get().split(" ")[0] if self.v_position_of.get()[:1] == "P" else ""
        if self.v_profile.get() in self.profile_map:
            pn.profile = self.profile_map[self.v_profile.get()]
        self.ptree.item(pn.id, values=self._panel_row(pn))
        self._mark_dirty()

    def _filter_changed(self):
        if self.cur_panel:
            pn = self.cur_panel
            pn.filter = self.filter_map.get(self.v_filter.get(), "ohne")
            pn.profile = ""
            flt = self.store.equipment.filter(pn.filter)
            if flt is not None and flt.narrowband:
                # narrowband: no SPCC, channel according to the assigned color
                self.v_color.set("assign")
                self.v_channel.set("gb_rgb" if flt.color in ("teal", "green", "blue") else "r_rgb")
            elif flt is not None and self.v_color.get() == "assign":
                self.v_color.set("spcc")
                self.v_channel.set("rgb")
            self._update_profiles()
            self._detail_changed()

    def _add_master(self):
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        path, _filter = QFileDialog.getOpenFileName(
            self.root.q, _("FITS-Master auswählen"), "", "FITS (*.fit *.fits *.fts)")
        if not path:
            return
        try:
            panel = self.project.add_master(path)
        except (OSError, ValueError, TypeError, IndexError) as error:
            QMessageBox.warning(self.root.q, "PPPP", _("Ungültiges FITS-Bild") + f"\n{path}\n{error}")
            return
        self._mark_dirty()
        self._fill_panel_tree()
        self.ptree.selection_set(panel.id)
        self._select_panel()

    def _add_panel(self):
        pn = self.project.add_panel(_("Panel {n}", n=len(self.project.panels) + 1))
        self._mark_dirty()
        self._fill_panel_tree()
        self.ptree.selection_set(pn.id)
        if desktop.qt:
            self._select_panel()
        self._add_folder()

    def _dup_panel(self):
        if not self.cur_panel:
            return
        d = copy.deepcopy(self.cur_panel)
        d.id = self.project.next_panel_id()
        d.name += _(" (Kopie)")
        d.folders = []
        self.project.panels.append(d)
        self._mark_dirty()
        self._fill_panel_tree()
        self.ptree.selection_set(d.id)

    def _del_panel(self):
        sel = self.ptree.selection()
        if not sel or not messagebox.askyesno("PPPP", _("{n} Panel(s) aus dem Projekt entfernen?\nBereits "
                                                                "erzeugte Dateien bleiben auf der Platte.", n=len(sel))):
            return
        self.project.panels = [p for p in self.project.panels if p.id not in sel]
        self._mark_dirty()
        self._fill_panel_tree()
        self._select_panel()

    def _add_folder(self):
        if not self.cur_panel:
            return
        d = filedialog.askdirectory(title="Ordner mit Lights wählen")
        if not d:
            return
        calib = self.cur_panel.folders[-1].calib if self.cur_panel.folders else ""
        cs, why = self._matcher().suggest(d)
        if cs is not None:
            calib = cs.id
            self.logp.write(_("Kalibriersatz vorgeschlagen: {name} ({why})", name=cs.name, why=why or "–"))
        self.cur_panel.folders.append(LightFolder(path=d, calib=calib))
        if len(self.cur_panel.folders) == 1 and self.cur_panel.name.startswith(_("Panel {n}", n="").strip()):
            self.cur_panel.name = os.path.basename(d)
            self.v_name.set(self.cur_panel.name)
        self._fill_folders()
        self._update_profiles()
        self._detail_changed()

    def _del_folder(self):
        sel = self.ftree.selection()
        if self.cur_panel and sel:
            del self.cur_panel.folders[int(sel[0])]
            self._fill_folders()
            self._detail_changed()

    def _select_folder(self):
        sel = self.ftree.selection()
        if self.cur_panel and sel:
            f = self.cur_panel.folders[int(sel[0])]
            cs = self.project.calib(f.calib)
            self.v_fcalib.set(cs.name if cs else _("(keiner)"))
            self._show_calib_warnings(f.path, cs)

    def _matcher(self):
        from pppp.calib_match import CalibMatcher
        m = getattr(self, "_calib_matcher", None)
        if m is None or m.project is not self.project or m.store is not self.store:
            m = self._calib_matcher = CalibMatcher(self.project, self.store)
        return m

    def _show_calib_warnings(self, folder, cs):
        try:
            warns = self._matcher().check(folder, cs) if cs else []
        except Exception:
            warns = []
        self.calib_warn.configure(text="\n".join("⚠ " + _(t, **kw) for t, kw in warns))
        if warns:
            self.calib_warn.pack(anchor="w", pady=(4, 0))
        else:
            self.calib_warn.pack_forget()

    def _suggest_calib(self):
        sel = self.ftree.selection()
        if not (self.cur_panel and sel):
            return
        f = self.cur_panel.folders[int(sel[0])]
        cs, why = self._matcher().suggest(f.path)
        if cs is None:
            messagebox.showinfo("PPPP", "Kein passender Kalibriersatz gefunden (Kamera aus den EXIF-Daten "
                                              "muss zur Kamera des Satzes passen).")
            return
        f.calib = cs.id
        self.logp.write(_("Kalibriersatz vorgeschlagen: {name} ({why})", name=cs.name, why=why or "–"))
        self._fill_folders()
        self.ftree.selection_set(sel)
        self._select_folder()
        self._mark_dirty()

    def _apply_calib(self, scope):
        sel = self.ftree.selection()
        if not (self.cur_panel and sel):
            messagebox.showinfo("PPPP", "Bitte zuerst einen Ordner mit dem gewünschten Kalibriersatz wählen.")
            return
        calib = self.cur_panel.folders[int(sel[0])].calib
        if scope == "panel":
            panels = [self.cur_panel]
        else:
            ids = set(self.ptree.selection())
            panels = [p for p in self.project.panels if p.id in ids]
        n = 0
        warn = 0
        for p in panels:
            for f in p.folders:
                f.calib = calib
                n += 1
                if calib and self._matcher().check(f.path, self.project.calib(calib)):
                    warn += 1
        cs = self.project.calib(calib)
        self.logp.write(_("Kalibriersatz „{name}“ für {n} Ordner übernommen.", name=cs.name if cs else _("(keiner)"),
                          n=n) + (" " + _("{w} davon mit Warnung – bitte prüfen.", w=warn) if warn else ""))
        self._fill_panel_tree()
        self.ptree.selection_set([p.id for p in panels] if scope == "selected" else self.cur_panel.id)
        self._fill_folders()
        self._mark_dirty()

    def _set_folder_calib(self):
        sel = self.ftree.selection()
        if not (self.cur_panel and sel):
            return
        name = self.v_fcalib.get()
        cs = next((c for c in self.project.calib_sets if c.name == name), None)
        self.cur_panel.folders[int(sel[0])].calib = cs.id if cs else ""
        self._fill_folders()
        self.ftree.selection_set(sel)
        self._mark_dirty()

    # ------------------------------------------------------------------ calibration
    def _fill_calib_tree(self):
        sel = self.ctree.selection()
        self.ctree.delete(*self.ctree.get_children())
        for c in self.project.calib_sets:
            self.ctree.insert("", "end", iid=c.id, text=c.name,
                              values=(" · ".join(x for x in (c.camera, c.lens, c.filter) if x),))
        keep = [s for s in sel if self.ctree.exists(s)]
        if keep:
            self.ctree.selection_set(keep)
        elif self.project.calib_sets:
            self.ctree.selection_set(self.project.calib_sets[0].id)

    def _select_calib(self):
        sel = self.ctree.selection()
        self.cur_calib = self.project.calib(sel[0]) if sel else None
        c = self.cur_calib
        self._loading = True
        try:
            if c is None:
                self.vc_name.set("")
                for kv, pv, st in self.calib_rows.values():
                    kv.set(_("nicht verwendet"))
                    pv.set("")
                    st.configure(text="")
                self.calib_used.configure(text="Noch kein Kalibriersatz. Mit „+ Satz“ anlegen.")
                return
            self.vc_name.set(c.name)
            self.vc_cam.set(c.camera)
            self.vc_lens.set(c.lens)
            self.vc_filter.set(c.filter)
            for key, (kv, pv, st) in self.calib_rows.items():
                cf = getattr(c, key)
                kv.set(_(dict(CALIB_KINDS)[cf.kind]))
                pv.set(cf.path)
                st.configure(text=self._calib_status(c, key))
            users = [_("{pid} · Ordner {n}", pid=p.id, n=i + 1) for p in self.project.panels
                     for i, f in enumerate(p.folders) if f.calib == c.id]
            self.calib_used.configure(text=_("Verwendet von: {users}\nMaster liegen im Projekt unter 000_calibration/ "
                                             "und werden nur einmal gerechnet.", users=", ".join(users) or "–"))
        finally:
            self._loading = False

    def _calib_status(self, c, key):
        cf = getattr(c, key)
        if cf.kind == "none":
            return ""
        if cf.kind == "master":
            return "Master ✓" if os.path.isfile(cf.path) else "Datei fehlt"
        if not os.path.isdir(cf.path):
            return "Ordner fehlt"
        if self.project.root:
            from aaaa_common.siril_adapter import find_output
            if find_output(os.path.join(self.project.calib_dir(c), f"master_{key}")):
                return "Master ✓"
        return _("{n} Bilder", n=len(list_images(cf.path)))

    def _calib_changed(self):
        if self._loading or not self.cur_calib:
            return
        c = self.cur_calib
        c.name = self.vc_name.get().strip() or c.name
        c.camera, c.lens, c.filter = self.vc_cam.get(), self.vc_lens.get(), self.vc_filter.get() or "ohne"
        rev = {_(t): k for k, t in CALIB_KINDS}
        for key, (kv, pv, _st) in self.calib_rows.items():
            setattr(c, key, CalibFrames(kind=rev.get(kv.get(), "none"), path=pv.get().strip()))
        self.ctree.item(c.id, text=c.name, values=(" · ".join(x for x in (c.camera, c.lens, c.filter) if x),))
        self.cb_fcalib.configure(values=["(keiner)"] + [x.name for x in self.project.calib_sets])
        self._mark_dirty()

    def _pick_calib_path(self, key):
        if not self.cur_calib:
            return
        kv, pv, _st = self.calib_rows[key]
        if kv.get() == _(dict(CALIB_KINDS)["master"]):
            p = filedialog.askopenfilename(title="Master-Datei", filetypes=[("FITS", "*.fit *.fits *.fts"),
                                                                            ("Alle", "*.*")])
        else:
            p = filedialog.askdirectory(title="Ordner mit Kalibrierbildern")
            if p and kv.get() == _("nicht verwendet"):
                kv.set(_(dict(CALIB_KINDS)["raw"]))
        if p:
            pv.set(p)

    def _add_calib(self):
        c = self.project.add_calib_set(_("Kalibrierung {n}", n=len(self.project.calib_sets) + 1))
        self._mark_dirty()
        self._fill_calib_tree()
        self.ctree.selection_set(c.id)
        self.cb_fcalib.configure(values=["(keiner)"] + [x.name for x in self.project.calib_sets])

    def _del_calib(self):
        c = self.cur_calib
        if not c:
            return
        users = [p.id for p in self.project.panels for f in p.folders if f.calib == c.id]
        if users and not messagebox.askyesno("PPPP", _("{name} wird von {users} verwendet. Trotzdem entfernen?",
                                                               name=c.name, users=", ".join(sorted(set(users))))):
            return
        for p in self.project.panels:
            for f in p.folders:
                if f.calib == c.id:
                    f.calib = ""
        self.project.calib_sets.remove(c)
        self._mark_dirty()
        self._refresh_all()

    # =================================================================== project
    def _new(self):
        if not self._maybe_save():
            return
        d = filedialog.askdirectory(title="Ordner für das neue Projekt wählen (leer oder neu)")
        if not d:
            return
        if os.path.isfile(os.path.join(d, "project.json")):
            messagebox.showerror("PPPP", "In diesem Ordner liegt bereits ein Projekt. Bitte „Öffnen“.")
            return
        self.project = Project(root=d, name=os.path.basename(d) or "Projekt")
        self.project.save()
        self.dirty = False
        self._remember(d)
        self._refresh_all()
        self.logp.write(_("Neues Projekt: {p}", p=d))

    def _open_dialog(self):
        if not self._maybe_save():
            return
        p = filedialog.askopenfilename(title="Projekt öffnen", filetypes=[("PPPP-Projekt", "project.json")])
        if p:
            self._open(os.path.dirname(p))
            self._refresh_all()

    def _open(self, root):
        try:
            self.project = Project.load(root)
        except TooNew as e:
            messagebox.showerror("PPPP", str(e))
            raise
        except MigrationNeeded as e:
            if not messagebox.askyesno("PPPP", _(
                    "Das Projekt wurde mit einer älteren Version erstellt (Schema {old}, aktuell {new}).\n\n"
                    "Projekt migrieren? Vorher wird project.json gesichert; Ordner werden umbenannt "
                    "(z. B. 40_stack -> 400_stack), nichts wird neu gerechnet.", old=e.found, new=2)):
                raise RuntimeError(_("Projekt nicht geöffnet (Migration abgelehnt)"))
            bak = migrate_project(root, log=self.logp.write)
            self.logp.write(_("Projekt migriert, Sicherung: {b}", b=bak))
            self.project = Project.load(root)
        self.dirty = False
        self._remember(root)
        self.logp.write(_("Projekt geöffnet: {p}", p=root))

    def _save(self):
        self._ui_to_settings()
        if not self.project.root:
            d = filedialog.askdirectory(title="Ordner für das Projekt wählen")
            if not d:
                return False
            self.project.root = d
            if self.project.name == "Neues Projekt":
                self.project.name = os.path.basename(d)
        self.project.save()
        self.dirty = False
        self._remember(self.project.root)
        new_root = self.v_profroot.get().strip()
        if new_root and os.path.abspath(new_root) != self.store.root:
            self.store = ProfileStore(new_root)
            self.cfg["profile_root"] = self.store.root
            U.save_config(self.cfg)
        self._refresh_all()
        self.logp.write(_("Gespeichert: {p}", p=self.project.path))
        return True

    def _remember(self, root):
        self.cfg["last_project"] = root
        U.save_config(self.cfg)

    def _maybe_save(self):
        if not self.dirty:
            return True
        r = messagebox.askyesnocancel("PPPP", "Änderungen speichern?")
        if r is None:
            return False
        return self._save() if r else True

    def _pick_profroot(self):
        d = filedialog.askdirectory(title="Ordner für Objektivprofile")
        if d:
            self.v_profroot.set(d)
            self.store = ProfileStore(d)
            self.cfg["profile_root"] = self.store.root
            U.save_config(self.cfg)
            self._refresh_all()

    def _open_profiles(self):
        from dddd.app_dddd import ProfilesWindow
        ProfilesWindow(tk.Toplevel(self.root), self.store, self.siril,
                       on_close=lambda: (self.store.__init__(self.store.root), self._refresh_all()))

    def _switch_language(self):
        lang = self.cb_lang.key() if desktop.qt else {n: k for k, n in LANGUAGES}.get(self.v_lang.get(), "de")
        if lang == i18n.LANG:
            return
        history = self.logp.text.q.toPlainText() if desktop.qt else self.logp.text.get("1.0", "end-1c")
        self._ui_to_settings()
        i18n.set_language(lang)
        self.cfg["language"] = lang
        U.save_config(self.cfg)
        sel = self.ptree.selection()
        tab = self.nb.index(self.nb.select())
        for c in self.root.winfo_children():
            c.destroy()
        self._build()
        self.worker.logp = self.logp
        self.logp.text.configure(state="normal")
        self.logp.text.insert("end", history)
        self.logp.text.see("end")
        self.logp.text.configure(state="disabled")
        self._refresh_all()
        if sel and self.ptree.exists(sel[0]):
            self.ptree.selection_set(sel)
        self.nb.select(tab)

    def _close(self):
        if self.worker.busy() and not messagebox.askyesno("PPPP", "Es läuft noch ein Schritt. Trotzdem beenden?"):
            return
        if not self._maybe_save():
            return
        if self.siril is not None:
            try:
                self.siril.disconnect()
            except Exception:
                pass
        self.root.destroy()

    # =================================================================== run
    def _target_panels(self):
        if self.v_scope.get() == "all":
            return list(self.project.panels)
        sel = self.ptree.selection()
        return [p for p in self.project.panels if p.id in sel]

    def _prepare_run(self):
        if self.worker.busy():
            messagebox.showinfo("PPPP", "Es läuft bereits ein Schritt.")
            return None
        if not self._save():
            return None
        panels = self._target_panels()
        if not panels:
            messagebox.showinfo("PPPP", "Bitte ein Panel wählen.")
            return None
        issues = [i for i in self.project.validate(self.store) if i[1] in {p.id for p in panels}]
        errs = [i for i in issues if i[0] == "fehler"]
        for lvl, pid, txt in issues:
            self.logp.write(f"{_(lvl.upper())} {pid}: {txt}")
        if errs:
            messagebox.showerror("PPPP", "Bitte zuerst beheben:\n\n" +
                                 "\n".join(f"{p}: {t}" for _l, p, t in errs))
            return None
        return panels

    def _make_runner(self, w):
        from aaaa_common.siril_adapter import SirilRunner, DryRunner
        r = SirilRunner(self.siril, w.log, w.progress) if self.siril is not None else DryRunner(w.log)
        r.progress = w.progress
        r.cancel = w.cancel
        return r

    def _run_range(self):
        rev = {_(step_title(sid)): sid for sid in STEP_IDS}
        a, b = rev.get(self.v_from.get()), rev.get(self.v_to.get())
        if a and b and STEP_IDS.index(a) > STEP_IDS.index(b):
            a, b = b, a
        self._run(a, b)

    def _step_menu(self, ev):
        col = self.ptree.identify_column(ev.x)
        row = self.ptree.identify_row(ev.y)
        if not row:
            return
        try:
            cname = self.ptree["columns"][int(col[1:]) - 1]
        except (ValueError, IndexError):
            return
        if not cname.startswith("s_"):
            return
        sid = cname[2:]
        if row not in self.ptree.selection():
            self.ptree.selection_set(row)
        m = tk.Menu(self.root, tearoff=0)
        title = _(step_title(sid))
        m.add_command(label=_("Nur „{s}“ ausführen", s=title), command=lambda: self._run(sid, sid, scope="sel"))
        m.add_command(label=_("Ab „{s}“ neu (alles danach verwerfen)", s=title),
                      command=lambda: self._run(sid, None, scope="sel"))
        m.add_command(label=_("Bis „{s}“ ausführen", s=title), command=lambda: self._run(None, sid, scope="sel"))
        try:
            m.tk_popup(ev.x_root, ev.y_root)
        finally:
            m.grab_release()

    def _run(self, start, end, scope=None):
        if scope:
            self.v_scope.set(scope)
        panels = self._prepare_run()
        if not panels:
            return
        self._ui_to_settings()
        from aaaa_common.siril_adapter import order_panels
        panels = order_panels(panels)
        plans, lines = {}, []
        for pn in panels:
            pl = self.project.plan_run(pn, start, end)
            if not pl["steps"]:
                continue
            plans[pn.id] = pl
            txt = f"{pn.id} {pn.name}: " + ", ".join(str(STEP[s].num) for s in pl["steps"])
            if pl["recompute"]:
                txt += "\n    " + _("Vorstufen fehlen und werden neu gerechnet: {s}",
                                    s=", ".join(_(step_title(x)) for x in pl["recompute"]))
            done_later = [x for x in pl["discard"] if x not in pl["steps"]]
            if done_later:
                txt += "\n    " + _("werden verworfen: {s}", s=", ".join(_(step_title(x)) for x in done_later))
            lines.append(txt)
        if not plans:
            messagebox.showinfo("PPPP", "Für die Auswahl gibt es keine passenden Schritte.")
            return
        risky = any(p["recompute"] or [x for x in p["discard"] if x not in p["steps"]] for p in plans.values())
        if risky and not messagebox.askyesno("PPPP", _("Folgendes wird ausgeführt:\n\n{l}\n\nFortfahren?",
                                                           l="\n".join(lines))):
            return
        for ln in lines:
            self.logp.write(ln)

        def job(w):
            from aaaa_common.siril_adapter import PanelPipeline, control_solve
            runner = self._make_runner(w)
            pipe = PanelPipeline(runner, self.project, self.store)
            todo = [pn for pn in panels if pn.id in plans]
            pipe.run_batch(todo, plans, control=control_solve)
            return True
        self._set_running(True)
        self.worker.start(job, on_done=self._run_done, title="Starte …")

    def _make_pts(self):
        if not self.project.root or self.worker.busy():
            return
        from PySide6.QtWidgets import QMessageBox
        from pppp.ptgui import build_pts, destination
        self._ui_to_settings()
        target = destination(self.project)
        overwrite = target.exists()
        if overwrite and QMessageBox.question(
                self.root.q, "PTGui", _("Projektdatei ersetzen?\n{p}", p=target),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        self._save()
        project = self.project

        def job(w):
            if destination(project) != target:
                raise RuntimeError(_("Projektpfad geändert"))
            return build_pts(project, self.store, log=w.log, overwrite=overwrite, cancel=w.cancel)

        def done(ok, result):
            self._set_running(False)
            if ok:
                self.logp.write(_("PTGui-Datei: {p}", p=result))

        self._set_running(True)
        self.worker.start(job, on_done=done, title="PTGui Legacy …")

    def _make_pto(self):
        if not self.project.root or self.worker.busy():
            return
        self._save()

        def job(w):
            from pppp.pano import build_pto
            return build_pto(self.project, self.store, log=w.log)
        self.worker.start(job, on_done=lambda ok, r: ok and self.logp.write(_("Hugin-Datei: {p}", p=r)),
                          title="Hugin-Projekt …")

    def _open_background(self):
        if not self.project.root:
            messagebox.showinfo("PPPP", "Bitte zuerst ein Projekt anlegen oder öffnen.")
            return
        self._ui_to_settings()
        from pppp.app_background import BackgroundDialog
        BackgroundDialog(self, self.cur_panel)

    def _auto_import(self):
        if not self.project.root and not self._save():
            return
        from pppp.app_import import ImportDialog
        ImportDialog(self)

    def _run_done(self, ok, res):
        self._set_running(False)
        self._fill_panel_tree()
        self.project.save()
        if not ok and res is not None:
            messagebox.showerror("PPPP", str(res))

    def _set_running(self, on):
        if desktop.qt:
            self.ptgui_button.setEnabled(not on)
        for b in self.run_buttons:
            b.state(["disabled"] if on else ["!disabled"])

    def _cancel(self):
        if self.worker.busy():
            self.worker.cancel.set()
            self.logp.write(_("Abbruch angefordert – endet nach dem laufenden Siril-Befehl."))

    def _test_stars(self):
        pn = self.cur_panel
        if not pn:
            return
        if not self.project.root or self.project.step_state(pn, "calibrate") != "done":
            messagebox.showinfo("PPPP", "Für den Test wird Schritt 200 (Kalibrieren) dieses Panels benötigt.")
            return
        self._ui_to_settings()
        st = self.project.settings

        def job(w):
            from aaaa_common import siril_cmds as C
            from aaaa_common.siril_adapter import seq_files
            from aaaa_common.lensmodel import coverage_grid
            m = self.project.marker(pn, "calibrate").get("params", {})
            files = seq_files(self.project.step_dir(pn, "calibrate"), m.get("seq", ""))
            if not files:
                raise RuntimeError("Keine Bilder in Schritt 200 gefunden.")
            frame = files[(len(files) - 1) // 2]
            runner = self._make_runner(w)
            runner.run(C.load(frame))
            runner.run(C.setfindstar(st.findstar_sigma, st.findstar_roundness, st.findstar_radius,
                                     st.findstar_relax))
            runner.run(C.findstar())
            xs, ys, W, H = [], [], 0, 0
            if self.siril is not None:
                stars = self.siril.get_image_stars() or []
                xs = [s.xpos for s in stars]
                ys = [s.ypos for s in stars]
                shape = self.siril.get_image_shape()
                H, W = shape[-2], shape[-1]
            n = len(xs)
            w.log(_("{pid}: {n} Sterne im mittleren Bild ({f}); Registrierung nutzt bis zu {m}.",
                    pid=pn.id, n=n, f=os.path.basename(frame), m=st.reg_maxstars))
            if n and W:
                g = coverage_grid(W, H, xs, ys)
                w.log(_("Verteilung (Bild oben = letzte Zeile):"))
                for row in g[::-1]:
                    w.log("   " + " ".join(f"{v:5d}" for v in row))
                empty = int((g < 5).sum())
                if empty:
                    w.log(_("  {n} von {total} Feldern mit < 5 Sternen – im Vordergrund normal.", n=empty, total=g.size))
        self.worker.start(job, title="Sternerkennung …")

    def _cleanup(self):
        if not self.project.root:
            return
        plan = self.project.cleanup_plan()
        if not plan:
            messagebox.showinfo("PPPP", "Keine Zwischenschritte zum Löschen vorhanden.")
            return
        total = sum(p[3] for p in plan)
        lines = [f"{pid} · {_(step_title(s))}: {human_size(b)}" for pid, s, _d, b in plan]
        if not messagebox.askyesno("Aufräumen", _(
                "Folgende Zwischenschritte löschen?\n\n{lines}\n\nGesamt: {total}\n\nMaster, Stacks, Exporte und Logs "
                "bleiben. Alles ist aus den Originalen neu erzeugbar.",
                lines="\n".join(lines[:25]) + ("\n…" if len(lines) > 25 else ""), total=human_size(total))):
            return
        freed = 0
        for pid, s, _d, _b in plan:
            freed += self.project.delete_intermediate(self.project.panel(pid), s)
        self.logp.write(_("Aufgeräumt: {size} frei", size=human_size(freed)))
        self._fill_panel_tree()

    def _build_masters(self):
        c = self.cur_calib
        if not c or not self.project.root:
            messagebox.showinfo("PPPP", "Bitte Projekt speichern und einen Kalibriersatz wählen.")
            return
        self._save()

        def job(w):
            from aaaa_common.siril_adapter import build_masters
            res = build_masters(self._make_runner(w), self.project, c)
            for k, v in res.items():
                w.log(f"Master {k}: {v}")
        self.worker.start(job, on_done=lambda ok, r: self._select_calib(), title="Master …")
