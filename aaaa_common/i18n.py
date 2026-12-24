"""
Interface language (German / English).

The texts are written in German in the code. install() hooks into the tkinter widgets,
dialogs and tooltips and translates them on creation using the EN dictionary. When
the language is switched, the interface is rebuilt.
"""

from __future__ import annotations

import os

LANG = "de"
LANGUAGES = [("de", "Deutsch"), ("en", "English")]


def detect_language():
    try:
        import locale
        loc = (locale.getlocale()[0] or "") + (os.environ.get("LANG") or "")
        if "de" in loc.lower() or "german" in loc.lower():
            return "de"
    except Exception:
        pass
    return "en"


def set_language(lang):
    global LANG
    LANG = "en" if lang == "en" else "de"


def _(text, **kw):
    """Translates a German text into the active language; {placeholders} are filled in."""
    t = EN.get(text, text) if LANG == "en" else text
    return t.format(**kw) if kw else t


def tr(v):
    if isinstance(v, str):
        return _(v)
    if isinstance(v, (list, tuple)):
        return type(v)(tr(x) for x in v)
    return v


_installed = False


def install():
    """Have widgets, dialogs and window titles translated (once)."""
    global _installed
    from aaaa_common import desktop
    if desktop.qt or _installed:
        return
    _installed = True
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog

    def wrap_widget(cls):
        o_init, o_conf = cls.__init__, cls.configure

        def init(self, master=None, *a, **kw):
            for k in ("text", "values"):
                if k in kw:
                    kw[k] = tr(kw[k])
            o_init(self, master, *a, **kw)

        def conf(self, cnf=None, **kw):
            for k in ("text", "values"):
                if k in kw:
                    kw[k] = tr(kw[k])
            return o_conf(self, cnf, **kw)
        cls.__init__ = init
        cls.configure = cls.config = conf

    for cls in (ttk.Label, ttk.Button, ttk.Checkbutton, ttk.Radiobutton, ttk.LabelFrame, ttk.Combobox,
                tk.Button, tk.Label):
        wrap_widget(cls)

    o_add = ttk.Notebook.add

    def nb_add(self, child, **kw):
        if "text" in kw:
            kw["text"] = tr(kw["text"])
        return o_add(self, child, **kw)
    ttk.Notebook.add = nb_add

    o_head, o_ins, o_item = ttk.Treeview.heading, ttk.Treeview.insert, ttk.Treeview.item

    def heading(self, column, option=None, **kw):
        if "text" in kw:
            kw["text"] = tr(kw["text"])
        return o_head(self, column, option, **kw)

    def insert(self, parent, index, iid=None, **kw):
        for k in ("text", "values"):
            if k in kw:
                kw[k] = tr(kw[k])
        return o_ins(self, parent, index, iid, **kw)

    def item(self, it, option=None, **kw):
        for k in ("text", "values"):
            if k in kw:
                kw[k] = tr(kw[k])
        return o_item(self, it, option, **kw)
    ttk.Treeview.heading, ttk.Treeview.insert, ttk.Treeview.item = heading, insert, item

    o_title = tk.Wm.wm_title

    def wm_title(self, string=None):
        return o_title(self, tr(string) if string is not None else None)
    tk.Wm.wm_title = tk.Wm.title = wm_title

    for name in ("showinfo", "showwarning", "showerror", "askyesno", "askyesnocancel", "askokcancel"):
        fn = getattr(messagebox, name)

        def mb(title=None, message=None, _fn=fn, **kw):
            return _fn(tr(title), tr(message), **kw)
        setattr(messagebox, name, mb)

    for name in ("askopenfilename", "askopenfilenames", "askdirectory", "asksaveasfilename"):
        fn = getattr(filedialog, name)

        def fd(_fn=fn, **kw):
            if "title" in kw:
                kw["title"] = tr(kw["title"])
            if "filetypes" in kw:
                kw["filetypes"] = [(tr(a), b) for a, b in kw["filetypes"]]
            return _fn(**kw)
        setattr(filedialog, name, fd)


# =============================================================================
# English
# =============================================================================

EN = {
    "Keine gültige Himmelslösung nach {n} Versuchen.": "No valid sky solution after {n} attempts.",
    "Gemeinsamer RGB-Stretch für {ids}": "Shared RGB stretch for {ids}",
    "Keine nutzbaren RGB-Pixel in {path}": "No usable RGB pixels in {path}",
    "+ FITS-Master": "+ FITS master",
    "FITS-Master auswählen": "Select FITS master",
    "Ungültiges FITS-Bild": "Invalid FITS image",
    "Master": "Master",
    "Master + WCS": "Master + WCS",
    "Master ohne WCS": "Master without WCS",
    "FITS-Master fehlt oder ist ungültig. Bitte neu importieren.": "Missing or invalid FITS master. Import it again.",
    "Bitte einen separaten Ausgabeordner wählen.": "Select a separate output folder.",
    "Einpassen": "Fit",
    "01   QUELLE": "01   SOURCE",
    "Bild öffnen": "Open image",
    "02   KACHELRASTER": "02   FACET GRID",
    "03   EXPORT": "03   EXPORT",
    "Kleinbild-Brennweite": "35 mm equivalent focal length",
    "Fortsetzen": "Resume",
    "Exportieren …": "Export …",
    "Mausrad zum Zoomen · Ziehen zum Verschieben": "Scroll to zoom · Drag to pan",
    "Protokoll": "Log",
    "Ausgabeordner": "Output folder",
    "Export läuft …": "Exporting …",
    "Vorschau läuft …": "Generating preview …",
    "Bitte auf das Ende der Verarbeitung warten.": "Please wait for processing to finish.",
    "{n} Kacheln  ·  Rot {z:.0%} frei  ·  Blau {m:.0%} mehrfach":
        "{n} facets  ·  Red {z:.0%} uncovered  ·  Blue {m:.0%} overlapping",
    # ---------------------------------------------------------------- general
    "Speichern": "Save", "Öffnen …": "Open …", "Neues Projekt": "New project", "Abbrechen": "Cancel",
    "Entfernen": "Remove", "Duplizieren": "Duplicate", "Bearbeiten": "Edit", "Neu": "New", "+ Neu": "+ New",
    "Hinzufügen": "Add", "Übernehmen": "Apply", "Wählen …": "Choose …", "Alle": "All", "Datei": "File",
    "Info": "Info", "Name": "Name", "Status": "Status", "Bereit": "Ready", "Fertig": "Done",
    "Beendet mit Fehler": "Finished with error", "Arbeite …": "Working …", "Abgebrochen.": "Cancelled.",
    "Sprache": "Language", "Name fehlt.": "Name is missing.", "Projekt": "Project",
    "Mit Siril verbunden": "Connected to Siril",
    "sirilpy nicht gefunden – Trockenlauf (Befehle werden nur protokolliert)":
        "sirilpy not found – dry run (commands are only logged)",
    "Siril-Version älter als 1.4 – bitte aktualisieren": "Siril older than 1.4 – please update",
    "Keine Verbindung zu Siril ({e}) – Trockenlauf": "No connection to Siril ({e}) – dry run",
    "Fehlende Pakete: ": "Missing packages: ",
    "Unterstrichene Begriffe: Maus darüber zeigt die Erklärung.":
        "Underlined terms: hover to see the explanation.",
    "Sprache wechseln: Die Oberfläche wird neu aufgebaut.": "Changing the language rebuilds the window.",

    # ---------------------------------------------------------------- main window
    "DDDD …": "DDDD …", "Panels": "Panels", "Kalibrierung": "Calibration",
    "Einstellungen": "Settings", "+ Panel": "+ Panel", "Modus": "Mode", "Bilder": "Images",
    "Profil (Kamera · Objektiv · Filter)": "Profile (camera · lens · filter)",
    "Schritte 10 20 30 40 50 60": "Steps 10 20 30 40 50 60",
    "Schritte: ✓ fertig · ○ gelöscht (neu erzeugbar) · · offen · – entfällt":
        "Steps: ✓ done · ○ deleted (can be regenerated) · · open · – not applicable",
    "Himmel": "Sky", "Vordergrund": "Foreground", "RGB": "RGB", "Rot als Mono": "Red as mono",
    "Rot in RGB (G, B schwarz)": "Red in RGB (G, B black)",
    "Ordner & Kalibriersatz": "Folders & calibration set", "Ordner": "Folder", "Kalibriersatz": "Calibration set",
    "Kalibriersatz:": "Calibration set:", "+ Ordner …": "+ Folder …", "(keiner)": "(none)",
    "Objektivprofil": "Lens profile", "Filter": "Filter", "Profil": "Profile", "Kanal": "Channel",
    "Ausgabe": "Output", "FIT linear (32 Bit)": "FIT linear (32-bit)", "TIFF linear (16 Bit)": "TIFF linear (16-bit)",
    "TIFF gestretcht": "TIFF stretched", "Solving (blind)": "Solving (blind)", "Stack lösen": "Solve stack",
    "Profil prüfen": "Check profile", "TIFF ist linear": "TIFF is linear",
    "keine EXIF-Daten gefunden": "no EXIF data found",
    "EXIF erkannt: {model} · {lens} · {focal} mm": "EXIF detected: {model} · {lens} · {focal} mm",
    "  – ACHTUNG: gemischte Kamera/Objektiv-Daten im Ordner": "  – WARNING: mixed camera/lens data in folder",
    "– kein Profil – ({flt})": "– no profile – ({flt})", "{n} Ordner": "{n} folders",
    "noch nicht gespeichert": "not saved yet",
    "Ausführen für:": "Run for:", "Auswahl": "Selection", "alle Panels": "all panels",
    "Sternerkennung testen": "Test star detection", "▶  Alle Schritte": "▶  All steps",
    "Aufräumen …": "Clean up …", "Aufräumen": "Clean up", "Einzelne Schritte:": "Single steps:",
    "10 Konvertieren": "10 Convert", "20 Kalibrieren": "20 Calibrate", "30 Registrieren": "30 Register",
    "40 Stack": "40 Stack", "50 Solve": "50 Solve", "60 Export": "60 Export",
    "Führt alle Schritte (10–60) für die gewählten Panels aus. Zwischenschritte werden je nach Einstellung "
    "automatisch gelöscht.": "Runs all steps (10–60) for the selected panels. Intermediate steps are deleted "
                             "automatically depending on the settings.",
    "Rohbilder aller Ordner in Siril-Sequenzen umwandeln.": "Convert the raw images of all folders into Siril sequences.",
    "Master erzeugen (falls nötig), kalibrieren, debayern, Ordner zusammenführen.":
        "Build masters (if needed), calibrate, debayer, merge folders.",
    "Mittleres Bild als Referenz, Registrierung mit Objektivprofil (-disto). Optional Profil prüfen.":
        "Middle frame as reference, registration with the lens profile (-disto). Optionally check the profile.",
    "Stacken mit Rejection und Normalisierung.": "Stack with rejection and normalisation.",
    "Stack blind mit Astrometry.net lösen.": "Blind-solve the stack with Astrometry.net.",
    "Kanal wählen und Dateien ausgeben (FIT / TIFF linear / TIFF gestretcht).":
        "Pick the channel and write the files (FIT / TIFF linear / TIFF stretched).",
    "Himmel: Bilder werden mit dem Objektivprofil auf die Sterne registriert und gestackt.\nVordergrund: ohne "
    "Registrierung, nur kalibriert und mit Rejection gestackt (Rauschminderung). Das Stativ darf sich nicht bewegt "
    "haben.": "Sky: frames are registered on the stars using the lens profile and stacked.\nForeground: no "
              "registration, only calibrated and stacked with rejection (noise reduction). The tripod must not have "
              "moved.",
    "Ein oder mehrere Ordner mit Lights, z. B. aus verschiedenen Nächten. Jeder Ordner kann einen eigenen "
    "Kalibriersatz haben. Alle Ordner eines Panels werden zu einer Sequenz zusammengeführt.":
        "One or more folders with lights, e.g. from different nights. Each folder can have its own calibration set. "
        "All folders of a panel are merged into one sequence.",
    "Objektivprofil (Verzeichnung) für dieses Panel. Die Liste ist nach Kamera und Objektiv aus den EXIF-Daten "
    "vorgefiltert; ✓ = Bildgröße passt.": "Lens profile (distortion) for this panel. The list is pre-filtered by "
                                         "camera and lens from the EXIF data; ✓ = image size matches.",
    "Filter dieser Aufnahmen. Wählt das passende Objektivprofil und steuert die Registrierung (bei Hα auf dem "
    "Rotkanal).": "Filter used for these frames. Selects the matching lens profile and controls registration "
                  "(on the red channel for Hα).",
    "RGB: Farbbild.\nRot als Mono: nur der Rotkanal als einkanalige Datei (z. B. Hα).\nRot in RGB: Rot bleibt, "
    "Grün und Blau werden schwarz – für Programme, die RGB erwarten.":
        "RGB: colour image.\nRed as mono: only the red channel as a single-channel file (e.g. Hα).\nRed in RGB: red "
        "stays, green and blue become black – for programs that expect RGB.",
    "FIT linear: 32 Bit, mit Plate-Solve-Lösung.\nTIFF linear: 16 Bit, zum Rendern in Hugin.\nTIFF autogestretcht: "
    "zum Ansehen und für Kontrollpunkte (Panels unterschiedlich hell – gewollt).":
        "FIT linear: 32-bit, with plate-solve solution.\nTIFF linear: 16-bit, for rendering in Hugin.\nTIFF "
        "auto-stretched: for viewing and control points (panels differ in brightness – intended).",
    "Stack mit lokalem Astrometry.net blind lösen. Nötig für die Kontrollpunkte und den StarBeautifier.":
        "Blind-solve the stack with local Astrometry.net. Needed for control points and StarBeautifier.",
    "Mittleres Bild zusätzlich lösen und mit dem Objektivprofil vergleichen. Warnt, wenn die Abweichung im Himmel "
    "über der Grenze liegt (Fokus verstellt? falsches Profil?).":
        "Also solve the middle frame and compare it with the lens profile. Warns if the deviation in the sky "
        "exceeds the limit (focus changed? wrong profile?).",
    "Nur für TIFF-Eingaben: Die TIFFs sind linear (z. B. aus darktable mit linearem Profil). Dann wird kalibriert. "
    "Entwickelte TIFFs (Gamma, Weißabgleich) nicht kalibrieren.":
        "TIFF input only: the TIFFs are linear (e.g. from darktable with a linear profile). They are then "
        "calibrated. Do not calibrate developed TIFFs (gamma, white balance).",
    "Lädt das mittlere Bild des Panels (nach Schritt 20), sucht Sterne mit den aktuellen Einstellungen und zeigt "
    "Anzahl und Verteilung im Protokoll.": "Loads the middle frame of the panel (after step 20), detects stars with "
                                          "the current settings and shows count and distribution in the log.",
    "Löscht die Zwischenschritte 10–30 aller Panels (nach Rückfrage mit Größenübersicht). Master, Stacks, Exporte "
    "und Protokolle bleiben. Alles ist aus den Originalen neu erzeugbar.":
        "Deletes intermediate steps 10–30 of all panels (after confirmation with a size overview). Masters, stacks, "
        "exports and logs are kept. Everything can be regenerated from the originals.",

    # settings
    "Sternerkennung": "Star detection", "Sigma (Schwelle)": "Sigma (threshold)", "Rundheit min.": "Min. roundness",
    "Suchradius (px)": "Search radius (px)", "Lockerer Modus (relax)": "Relaxed mode (relax)",
    "Registrierung": "Registration", "Referenzsterne (max)": "Reference stars (max)",
    "Mindest-Sternpaare": "Min. star pairs", "Transformation": "Transformation", "Interpolation": "Interpolation",
    "Stacking": "Stacking", "Rejection": "Rejection", "Sigma unten": "Sigma low", "Sigma oben": "Sigma high",
    "Normalisierung": "Normalisation", "Nur beste Bilder (%)": "Best frames only (%)",
    "RGB-Kanäle angleichen": "Equalise RGB channels", "Solving": "Solving", "SIP-Ordnung Stack": "SIP order stack",
    "Max. Abweichung Kontrolle (px)": "Max. deviation check (px)",
    "Panorama-Stitching (Hugin)": "Panorama stitching (Hugin)",
    "Kontrollpunkte pro Bildpaar": "Control points per image pair",
    "Sternauswahl automatisch": "Automatic star selection", "Sternauswahl je Panel": "Stars per panel",
    "Suchradius Einrasten (px)": "Snap search radius (px)",
    "Mindestabstand Nachbarsterne (px)": "Min. distance to neighbours (px)",
    "Vorschau-PNG je Bildpaar": "Preview PNG per image pair",
    "Speicherplatz & Aufräumen": "Disk space & clean-up", "Pfade": "Paths",
    "Ordner Objektivprofile": "Lens profile folder",
    "{s} {name} automatisch löschen – {txt}": "Delete {s} {name} automatically – {txt}",
    "nach 20 Kalibrieren": "after 20 Calibrate", "nach 30 Registrieren / 40 Stacken": "after 30 Register / 40 Stack",
    "nach 40 Stacken": "after 40 Stack",
    "Homographie": "Homography", "Affin": "Affine", "Ähnlichkeit": "Similarity", "Verschiebung": "Shift",
    "Lanczos4": "Lanczos4", "Kubisch": "Cubic", "Linear": "Linear", "Fläche": "Area",
    "Winsorized Sigma": "Winsorized sigma", "Sigma": "Sigma", "Linear Fit": "Linear fit",
    "Generalized ESD": "Generalized ESD", "MAD": "MAD", "Perzentil": "Percentile", "keine": "none",
    "Additiv + Skalierung": "Additive + scaling", "Additiv": "Additive",
    "Multiplikativ + Skalierung": "Multiplicative + scaling", "Multiplikativ": "Multiplicative",
    "Erkennungsschwelle in Vielfachen des Rauschens. Kleiner = mehr, auch schwache Sterne; größer = nur helle. "
    "Siril-Standard 1,0.": "Detection threshold in multiples of the noise. Smaller = more stars incl. faint ones; "
                           "larger = bright ones only. Siril default 1.0.",
    "Mindest-Rundheit 0–1. Bei 16 mm sind Sterne am Rand leicht länglich – bei zu wenigen Sternen 0,3–0,4.":
        "Minimum roundness 0–1. At 16 mm stars are slightly elongated at the edges – use 0.3–0.4 if too few stars "
        "are found.",
    "Fenster in Pixeln, in dem ein Stern vermessen wird. Für große oder unscharfe Sterne erhöhen.":
        "Window in pixels in which a star is measured. Increase for large or soft stars.",
    "Lockert die Prüfung der Sternform, damit auch verzogene Sterne am Bildrand erkannt werden.":
        "Relaxes the star shape check so that distorted stars at the image edge are detected too.",
    "Wie viele Sterne je Einzelbild Siril nutzt, um die Bilder EINES Panels auszurichten (100–2000). Mehr = "
    "genauer bei starker Verzeichnung, etwas langsamer.":
        "How many stars per frame Siril uses to align the frames of ONE panel (100–2000). More = more accurate "
        "with strong distortion, slightly slower.",
    "Bilder mit weniger übereinstimmenden Sternen zum Referenzbild werden aussortiert (Wolken, Verwacklung).":
        "Frames with fewer matching stars to the reference are discarded (clouds, shake).",
    "Homographie ist für Weitwinkel ohne Nachführung nötig. Verschiebung/Ähnlichkeit nur für nachgeführte Tele.":
        "Homography is required for untracked wide angle. Shift/similarity only for tracked tele.",
    "Wie Pixel beim Ausrichten neu berechnet werden. Lanczos4 ist am schärfsten; bei dunklen Ringen um helle Sterne "
    "„Kubisch“ probieren.": "How pixels are resampled during alignment. Lanczos4 is sharpest; try “Cubic” if dark "
                            "rings appear around bright stars.",
    "Verfahren gegen Ausreißer wie Flugzeuge, Satelliten und Hotpixel. Winsorized Sigma ist ab ca. 15 Bildern ein "
    "guter Standard; Linear Fit / Generalized ESD bei sehr vielen Bildern.":
        "Method against outliers such as planes, satellites and hot pixels. Winsorized sigma is a good default from "
        "about 15 frames; linear fit / generalized ESD for very many frames.",
    "Ab welcher Abweichung nach unten ein Pixel verworfen wird. Kleiner = strenger. 3 ist üblich.":
        "Deviation below which a pixel is rejected. Smaller = stricter. 3 is common.",
    "Ab welcher Abweichung nach oben ein Pixel verworfen wird (Satelliten, Flugzeuge). 3 ist üblich.":
        "Deviation above which a pixel is rejected (satellites, planes). 3 is common.",
    "Gleicht Helligkeitsunterschiede zwischen den Bildern aus. Additiv + Skalierung für Lights.":
        "Compensates brightness differences between frames. Additive + scaling for lights.",
    "Nur die schärfsten x % stacken (gewichtete FWHM). 100 = alle Bilder.":
        "Stack only the sharpest x % (weighted FWHM). 100 = all frames.",
    "Gleicht die Hintergründe von Rot, Grün und Blau an – ergibt einen neutralen Hintergrund.":
        "Equalises the red, green and blue backgrounds – gives a neutral background.",
    "Der Stack ist durch das Objektivprofil bereits entzerrt – eine niedrige Ordnung (2) reicht.":
        "The stack is already undistorted by the lens profile – a low order (2) is enough.",
    "Grenze für die Kontrolle des Profils am mittleren Bild. Wird sie überschritten, warnt das Tool.":
        "Limit for checking the profile on the middle frame. The tool warns if it is exceeded.",
    "Wie viele Punkte je überlappendem Panelpaar in die Hugin-Datei geschrieben werden, gleichmäßig verteilt. "
    "30–50 reichen.": "How many points per overlapping panel pair are written to the Hugin file, evenly "
                      "distributed. 30–50 are enough.",
    "Aus wie vielen hellen Sternen je Panel Kandidaten gesucht werden, rechnet das Tool selbst aus – genug, damit "
    "nach allen Prüfungen je Paar die gewünschte Punktzahl übrig bleibt.":
        "The tool works out how many bright stars per panel to use as candidates – enough that the requested "
        "number of points per pair remains after all checks.",
    "Nur wenn „automatisch“ aus ist: feste Anzahl heller Sterne je Panel.":
        "Only when “automatic” is off: fixed number of bright stars per panel.",
    "Wie weit vom berechneten Ort im Nachbarpanel nach dem passenden Stern gesucht wird.":
        "How far from the computed position the matching star is searched in the neighbouring panel.",
    "Sterne mit einem ähnlich hellen Nachbarn in diesem Abstand werden nicht verwendet (keine Verwechslung).":
        "Stars with a similarly bright neighbour within this distance are not used (no mix-ups).",
    "Speichert je Panelpaar ein Bild mit nummerierten Punkten zur Kontrolle.":
        "Saves an image with numbered points per panel pair for checking.",
    "Daten dieses Schritts werden gelöscht, sobald der folgende Schritt erfolgreich war. Sie lassen sich jederzeit "
    "aus den Originalen neu erzeugen.": "The data of this step is deleted as soon as the following step has "
                                        "succeeded. It can always be regenerated from the originals.",
    "Ordner mit allen Objektivprofilen (gilt für diesen Rechner). Kann ein Cloud- oder Git-Ordner sein, damit "
    "mehrere Rechner dieselben Profile nutzen.": "Folder with all lens profiles (for this computer). Can be a cloud "
                                                "or Git folder so several computers share the same profiles.",

    # calibration
    "Kalibriersätze": "Calibration sets", "+ Satz": "+ Set", "Kamera · Objektiv · Filter": "Camera · lens · filter",
    "Kamera": "Camera", "Objektiv": "Lens", "Kalibrierbilder": "Calibration frames", "Bias": "Bias",
    "Darks": "Darks", "Dark-Flats": "Dark flats", "Flats": "Flats", "Master erzeugen": "Build masters",
    "nicht verwendet": "not used", "Rohbilder (Ordner)": "Raw frames (folder)", "Master-Datei": "Master file",
    "Master ✓": "Master ✓", "Datei fehlt": "File missing", "Ordner fehlt": "Folder missing",
    "{n} Bilder": "{n} frames", "Kalibrierung {n}": "Calibration {n}",
    "Offset-Bilder (kürzeste Belichtung, Objektivdeckel drauf).": "Offset frames (shortest exposure, lens cap on).",
    "Dunkelbilder mit gleicher Belichtung, ISO und Temperatur wie die Lights. Enthalten den Bias – Bias wird dann "
    "nicht zusätzlich abgezogen.": "Dark frames with the same exposure, ISO and temperature as the lights. They "
                                   "contain the bias – bias is then not subtracted separately.",
    "Dunkelbilder mit der Belichtung der Flats. Ersetzt Bias beim Kalibrieren der Flats.":
        "Dark frames with the flats' exposure. Replace the bias when calibrating the flats.",
    "Gleichmäßig ausgeleuchtete Bilder mit gleichem Fokus, Filter und Objektiv. Korrigieren Vignettierung und "
    "Staub.": "Evenly illuminated frames with the same focus, filter and lens. Correct vignetting and dust.",
    "Noch kein Kalibriersatz. Mit „+ Satz“ anlegen.": "No calibration set yet. Create one with “+ Set”.",
    "Verwendet von: {users}\nMaster liegen im Projekt unter 000_kalibrierung/ und werden nur einmal gerechnet.":
        "Used by: {users}\nMasters are stored in the project under 000_kalibrierung/ and computed only once.",
    "{pid} · Ordner {n}": "{pid} · folder {n}",

    # dialogs / messages
    "Ordner mit Lights wählen": "Choose folder with lights", "Ordner mit Kalibrierbildern": "Folder with calibration frames",
    "Master-Datei wählen": "Choose master file", "Ordner für das neue Projekt wählen (leer oder neu)":
        "Choose a folder for the new project (empty or new)",
    "In diesem Ordner liegt bereits ein Projekt. Bitte „Öffnen“.": "There is already a project in this folder. "
                                                                  "Please use “Open”.",
    "Projekt öffnen": "Open project", "Ordner für das Projekt wählen": "Choose a folder for the project",
    "Ordner für Objektivprofile": "Folder for lens profiles", "Änderungen speichern?": "Save changes?",
    "Es läuft bereits ein Schritt.": "A step is already running.", "Bitte ein Panel wählen.": "Please select a panel.",
    "Bitte zuerst beheben:\n\n": "Please fix first:\n\n", "Starte …": "Starting …",
    "Abbruch angefordert – endet nach dem laufenden Siril-Befehl.":
        "Cancel requested – stops after the current Siril command.",
    "Für den Test wird Schritt 20 (Kalibrieren) dieses Panels benötigt.":
        "The test needs step 20 (calibrate) of this panel.",
    "Sternerkennung …": "Star detection …", "Keine Zwischenschritte zum Löschen vorhanden.":
        "No intermediate steps to delete.",
    "Bitte Projekt speichern und einen Kalibriersatz wählen.": "Please save the project and select a calibration set.",
    "Master …": "Masters …", "Es läuft noch ein Schritt. Trotzdem beenden?": "A step is still running. Quit anyway?",
    "Keine Bilder in Schritt 20 gefunden.": "No frames found in step 20.",
    "Verteilung (Bild oben = letzte Zeile):": "Distribution (image top = last row):",
    "{n} Panel(s) aus dem Projekt entfernen?\nBereits erzeugte Dateien bleiben auf der Platte.":
        "Remove {n} panel(s) from the project?\nFiles already created stay on disk.",
    "{name} wird von {users} verwendet. Trotzdem entfernen?": "{name} is used by {users}. Remove anyway?",
    "{pid}: Schritt {prev} ist gelöscht – bitte ab Schritt {start} neu ausführen.":
        "{pid}: step {prev} has been deleted – please re-run from step {start}.",
    "{pid}: Schritt {prev} ist noch nicht gelaufen – bitte ab Schritt {start} neu ausführen.":
        "{pid}: step {prev} has not run yet – please run from step {start}.",
    "Folgende Zwischenschritte löschen?\n\n{lines}\n\nGesamt: {total}\n\nMaster, Stacks, Exporte und Logs bleiben. "
    "Alles ist aus den Originalen neu erzeugbar.":
        "Delete these intermediate steps?\n\n{lines}\n\nTotal: {total}\n\nMasters, stacks, exports and logs are "
        "kept. Everything can be regenerated from the originals.",
    "Aufgeräumt: {size} frei": "Cleaned up: {size} freed", "Gespeichert: {p}": "Saved: {p}",
    "Projekt geöffnet: {p}": "Project opened: {p}", "Neues Projekt: {p}": "New project: {p}",
    "Letztes Projekt nicht ladbar: {e}": "Could not load last project: {e}",
    "{pid}: {n} Sterne im mittleren Bild ({f}); Registrierung nutzt bis zu {m}.":
        "{pid}: {n} stars in the middle frame ({f}); registration uses up to {m}.",
    "  {n} von {total} Feldern mit < 5 Sternen – im Vordergrund normal.":
        "  {n} of {total} cells with < 5 stars – normal in the foreground.",
    "Panel {n}": "Panel {n}", " (Kopie)": " (copy)",

    # ---------------------------------------------------------------- Objektivprofile
    "Objektivprofile": "Lens profiles", "Übersicht": "Overview", "Ausrüstung": "Equipment",
    "Profil erstellen": "Create profile", "+ Profil erstellen": "+ Create profile", "+ Kombination …": "+ Combination …",
    ".wcs importieren …": "Import .wcs …", "Profile nach Kamera": "Profiles by camera",
    "Kamera / Objektiv · Filter": "Camera / lens · filter", "gemessen": "measured", "Restfehler": "Residual",
    "Abdeckung": "Coverage", "Bildgröße": "Image size", "Eintrag wählen": "Select an entry",
    "Fisheye (k1 = {k1:.4f}, k2 = {k2:.4f})": "fisheye (k1 = {k1:.4f}, k2 = {k2:.4f})",
    "Fisheye: je Bild wird nur die Bildmitte gelöst, die Anpassung wächst von innen nach außen.":
        "Fisheye: only the centre of each frame is solved, the fit grows from the inside out.",
    "Neu messen": "Measure again", "Ordner öffnen": "Open folder", "Aus Liste entfernen": "Remove from list",
    "Profil löschen": "Delete profile", "● vorhanden": "● available", "◐ unsicher": "◐ uncertain",
    "✕ Größe passt nicht": "✕ size mismatch", "○ fehlt": "○ missing", "Stufe 2 (Fisheye)": "Stage 2 (fisheye)",
    "  (nicht in Liste)": "  (not in list)", "keine Einträge": "no entries",
    "{ok} von {n} vorhanden": "{ok} of {n} available", "{cid} (nicht in Ausrüstung)": "{cid} (not in equipment)",
    "Noch keine Kamera erfasst – Reiter „Ausrüstung“": "No camera yet – see “Equipment” tab",
    "Je Kamera stehen hier die Kombinationen aus Objektiv und Filter, die du brauchst, plus alle vorhandenen "
    "Profile.\n\n● vorhanden: Profil passt (Datum, Restfehler).\n◐ unsicher: Sterne decken das Bild nicht ganz ab "
    "– mit weiteren Bildern neu messen.\n✕ Größe passt nicht: Profil-Bildgröße ≠ Kamera (z. B. Crop-Modus, "
    "Lightroom-TIFF).\n○ fehlt: gewünscht, aber noch nicht gemessen.\n"
    "\nNeue Kombination: „+ Kombination“. Nicht mehr benötigt: „Aus Liste entfernen“.":
        "For each camera, this lists the lens and filter combinations you need plus all existing profiles.\n\n"
        "● available: profile fits (date, residual).\n◐ uncertain: stars do not cover the whole image – measure "
        "again with more frames.\n✕ size mismatch: profile image size ≠ camera (e.g. crop mode, Lightroom TIFF).\n"
        "○ missing: wanted but not measured yet.\n\nNew combination: "
        "“+ Combination”. No longer needed: “Remove from list”.",
    "Eine Kombination aus Kamera, Objektiv und Filter in die Liste aufnehmen, die ein Profil braucht. Ein neuer "
    "Filter kann dabei direkt eingetippt werden.": "Add a camera, lens and filter combination that needs a "
                                                  "profile. A new filter can be typed in directly.",
    "Sternabdeckung: Anzahl verwendeter Sterne je Bildbereich (oben = Bild oben). Rot = keine Sterne, gelb = "
    "wenige.": "Star coverage: number of stars used per image area (top = image top). Red = no stars, yellow = few.",
    "Kombination wird nicht mehr benötigt. Ein vorhandenes Profil bleibt erhalten und erscheint weiter in der "
    "Liste, bis es gelöscht wird.": "The combination is no longer needed. An existing profile is kept and stays "
                                    "in the list until it is deleted.",
    "Kombination hinzufügen": "Add combination", "Neuer Filter? Einfach den Namen eintippen.":
        "New filter? Just type its name.",
    "Bitte zuerst im Reiter „Ausrüstung“ Kamera und Objektiv anlegen.":
        "Please add a camera and lens in the “Equipment” tab first.",
    "Bitte zuerst einen Eintrag (Objektiv · Filter) wählen oder mit „+ Kombination“ anlegen.":
        "Please select an entry (lens · filter) first or create one with “+ Combination”.",
    ".wcs-Datei (z. B. aus Siril platesolve -disto)": ".wcs file (e.g. from Siril platesolve -disto)",
    "Profil ins Archiv verschieben?": "Move profile to the archive?",
    "Noch kein Profil. „Neu messen“ öffnet „Profil erstellen“ mit dieser Kombination.":
        "No profile yet. “Measure again” opens “Create profile” with this combination.",
    "Kameras": "Cameras", "Objektive": "Lenses", "Bildgröße (debayert)": "Image size (debayered)",
    "EXIF-Kamera": "EXIF camera", "Brennweite / Typ": "Focal length / type", "EXIF-Objektiv": "EXIF lens",
    "Fisheye": "Fisheye", "rechtwinklig": "rectilinear", "Aus Bild lesen …": "Read from image …",
    "Beispielbild (NEF/TIFF)": "Sample image (NEF/TIFF)",
    "Eintrag entfernen? Vorhandene Profile bleiben erhalten.": "Remove entry? Existing profiles are kept.",
    "Tipp: Bei Kamera und Objektiv „Aus Bild lesen …“ übernimmt die EXIF-Kennung, damit PPPP Profile "
    "automatisch vorschlägt.": "Tip: “Read from image …” on camera and lens takes over the EXIF identifier so "
                              "PPPP can suggest profiles automatically.",
    "z. B. Nikon Z5 (astromod)": "e.g. Nikon Z5 (astro-modified)", "Breite (px, debayert)": "Width (px, debayered)",
    "Bildbreite nach dem Konvertieren in Siril": "Image width after conversion in Siril",
    "Höhe (px, debayert)": "Height (px, debayered)", "Bildhöhe nach dem Konvertieren in Siril":
        "Image height after conversion in Siril", "Pixelgröße (µm)": "Pixel size (µm)",
    "für die Brennweite in mm": "for the focal length in mm", "EXIF-Kamera ": "EXIF camera ",
    "Kennung aus den Bilddaten, z. B. NIKON Z 5": "Identifier from the image data, e.g. NIKON Z 5",
    "Notiz": "Note", "z. B. astromodifiziert": "e.g. astro-modified", "z. B. Viltrox 16 mm f/1.8":
        "e.g. Viltrox 16 mm f/1.8", "Brennweite (mm)": "Focal length (mm)",
    "Objektivtyp": "Lens type", "SPCC-Filter": "SPCC filter",
    "Siril-Voreinstellung": "Siril default",
    "OSC-Filter für Sirils Farbkalibrierung": "OSC filter for Siril color calibration",
    "Kennung aus den Bilddaten": "Identifier from the image data",
    "z. B. Hα 12 nm": "e.g. Hα 12 nm", "ohne Filter": "no filter",
    "1  Kombination": "1  Combination", "2  Bilder": "2  Images", "3  Ergebnis": "3  Result", "Modell": "Model",
    "SIP-Ordnung": "SIP order", "Katalog bis Mag": "Catalogue to mag", "+ Bilder …": "+ Images …",
    "Temporäre Dateien behalten": "Keep temporary files",
    "Temporäre Dateien behalten in {path}": "Temporary files kept in {path}",
    "Arbeitsordner konnte nicht entfernt werden: {path} ({error})": "Could not remove workspace: {path} ({error})",
    "Siril-Arbeitsordner konnte nicht wiederhergestellt werden: {error}": "Could not restore the Siril working directory: {error}",
    "Sterne messen": "Measure stars", "Profil speichern": "Save profile", "Bilder für das Profil":
        "Images for the profile", "Bilder": "Images",
    "radial k1–k3": "radial k1–k3", "radial k1–k2": "radial k1–k2", "radial k1–k3 + tangential":
        "radial k1–k3 + tangential",
    "radial k1–k3: Standard für rechtwinklige Objektive.\nradial k1–k2: wenn nur wenig Himmel gemessen werden kann "
    "(robuster).\n+ tangential: bei dezentriertem Objektiv.": "radial k1–k3: default for rectilinear lenses.\n"
                                                              "radial k1–k2: if only little sky can be measured "
                                                              "(more robust).\n+ tangential: for a decentred lens.",
    "Polynom für Siril. 5: so löst Siril selbst (Ecken ±0,4 px). 7: genauer (±0,03 px) – ob Siril 7 liest, beim "
    "ersten Test prüfen.": "Polynomial for Siril. 5: what Siril itself solves with (corners ±0.4 px). 7: more "
                           "accurate (±0.03 px) – check in the first test whether Siril reads 7.",
    "Hipparcos-Sterne bis zu dieser Helligkeit (vollständig bis ca. 7,5). Wird online abgefragt und im Profilordner "
    "zwischengespeichert.": "Hipparcos stars down to this magnitude (complete to about 7.5). Queried online and "
                           "cached in the profile folder.",
    "NEF/TIFF: Siril konvertiert, debayert und löst jedes Bild blind (Astrometry.net). Bereits gelöste FITS werden "
    "direkt verwendet. Danach gemeinsame Anpassung aller Bilder.":
        "NEF/TIFF: Siril converts, debayers and blind-solves each image (Astrometry.net). Already solved FITS are "
        "used directly. Then all images are fitted together.",
    "Tipp: kurze Belichtungen ohne Strichspuren, Fokus wie beim Shooting. Kamera zwischen den Bildern "
    "kippen/drehen (quer, hoch, über Kopf), damit der Himmel nacheinander alle Bereiche füllt. Vordergrund darf im "
    "Bild sein.": "Tip: short exposures without trails, focus as in the shoot. Tilt/rotate the camera between "
                  "frames (landscape, portrait, upside down) so the sky fills every area in turn. Foreground may "
                  "be in the frame.",
    "Filter wählen oder einen neuen Namen eintippen – er wird beim Speichern angelegt.":
        "Pick a filter or type a new name – it is created when saving.",
    "Bitte Bilder hinzufügen.": "Please add images.", "Bitte Kamera, Objektiv und Filter wählen.":
        "Please select camera, lens and filter.",
    "Für NEF/TIFF wird Siril benötigt (Konvertieren und Lösen). Bitte das Skript aus Siril starten oder gelöste "
    "FITS wählen.": "NEF/TIFF needs Siril (conversion and solving). Please start the script from Siril or select "
                    "solved FITS.",
    "Kein Bild konnte gelöst werden.": "No image could be solved.", "Anpassung …": "Fitting …",
    "Profil wird gemessen …": "Measuring profile …", "Je Bild:": "Per image:", "  – UNSICHER": "  – UNCERTAIN",
    "Messung läuft noch. Schließen?": "Measurement still running. Close?", "FITS (gelöst?)": "FITS (solved?)",
    "Für diese Kombination gibt es schon ein Profil. Das alte wird archiviert. Fortfahren?":
        "A profile already exists for this combination. The old one will be archived. Continue?",
    "Profil gespeichert: {p}": "Profile saved: {p}",
    "Hinweis: Bildgröße {a} ≠ Kamera {b}": "Note: image size {a} ≠ camera {b}",
    # ---------------------------------------------------------------- additions
    "{n} Profile": "{n} profiles", "gemessen": "measured", "Quellbilder": "Source images", "Sterne": "Stars",
    "Korrektur Rand": "Edge correction", "SIP für Siril": "SIP for Siril", "Hugin a/b/c": "Hugin a/b/c",
    "Hugin Bildwinkel v": "Hugin field of view v", "Sterne gesamt": "Stars total", "Brennweite": "Focal length",
    "Bildzentrum": "Image centre", "{n} aus {m} Bildern": "{n} from {m} images",
    "importiert (SIP-Ordnung {o}), keine Qualitätsdaten": "imported (SIP order {o}), no quality data",
    "Ordnung {o} · Abweichung {e} px": "order {o} · deviation {e} px",
    "{name}: {n} Sterne, {r} px": "{name}: {n} stars, {r} px",
    "konvertieren": "convert", "kalibrieren": "calibrate", "registrieren": "register", "stack": "stack",
    "solve": "solve", "export": "export", "fehler": "error", "warnung": "warning",
    "Bildgröße aus: {a} · Pixelgröße aus: {b}": "Image size from: {a} · pixel size from: {b}",
    "Ungefähr – bitte mit einem in Siril konvertierten Bild (FITS) prüfen.":
        "Approximate – please check with an image converted in Siril (FITS).",
    "Beispielbild (NEF/TIFF/FITS)": "Sample image (NEF/TIFF/FITS)",
    "NEF/TIFF/FITS wählen. Am genauesten ist ein in Siril konvertiertes FITS: Größe und Pixelgröße stehen dann exakt "
    "im Header.": "Choose NEF/TIFF/FITS. Most accurate is a FITS converted in Siril: size and pixel size are then "
                  "exact in the header.",
    "Sensorbreite": "sensor width", "EXIF (ungefähr)": "EXIF (approximate)",
    "Hinweis: Brennweite oder Pixelgröße unbekannt – Astrometry.net sucht über alle Maßstäbe (langsam). In "
    "„Ausrüstung“ eintragen.": "Note: focal length or pixel size unknown – Astrometry.net searches all scales "
                               "(slow). Enter them under “Equipment”.",
    "Satz übernehmen für:": "Apply set to:", "alle Ordner dieses Panels": "all folders of this panel",
    "markierte Panels": "selected panels", "Vorschlagen": "Suggest",
    "Den Kalibriersatz des gewählten Ordners für alle Ordner dieses Panels übernehmen.":
        "Apply the selected folder's calibration set to all folders of this panel.",
    "Den Kalibriersatz des gewählten Ordners für alle Ordner aller links markierten Panels übernehmen "
    "(Mehrfachauswahl mit Strg/Umschalt).": "Apply the selected folder's calibration set to all folders of all "
                                            "panels selected on the left (multi-select with Ctrl/Shift).",
    "Passenden Kalibriersatz für den gewählten Ordner vorschlagen: gleiche Kamera, passendes Objektiv, Aufnahmedatum "
    "am nächsten (aus den EXIF-Daten).": "Suggest a matching calibration set for the selected folder: same camera, "
                                        "matching lens, closest capture date (from EXIF).",
    "Kalibriersatz vorgeschlagen: {name} ({why})": "Calibration set suggested: {name} ({why})",
    "Kein passender Kalibriersatz gefunden (Kamera aus den EXIF-Daten muss zur Kamera des Satzes passen).":
        "No matching calibration set found (the camera from EXIF must match the set's camera).",
    "Bitte zuerst einen Ordner mit dem gewünschten Kalibriersatz wählen.":
        "Please select a folder with the desired calibration set first.",
    "Kalibriersatz „{name}“ für {n} Ordner übernommen.": "Calibration set “{name}” applied to {n} folders.",
    "{w} davon mit Warnung – bitte prüfen.": "{w} of them with a warning – please check.",
    "Kamera passt nicht ({a} ≠ {b})": "Camera does not match ({a} ≠ {b})",
    "Darks: ISO {a} ≠ Lights ISO {b}": "Darks: ISO {a} ≠ lights ISO {b}",
    "Darks: Belichtung {a} s ≠ Lights {b} s": "Darks: exposure {a} s ≠ lights {b} s",
    "Kalibrierbilder {d} Tage von den Lights entfernt": "Calibration frames are {d} days away from the lights",
    "{d} Tage Abstand": "{d} days apart", "gleiche Nacht": "same night",
    "dieses Panel": "this panel", "Vorschlag": "Suggest",
    # --- PPPP 0.2 ---
    '(keine)': '(none)',
    'Konvertieren': 'Convert',
    'Kalibrieren': 'Calibrate',
    'Registrieren': 'Register',
    'Stacken': 'Stack',
    'Lösen': 'Solve',
    'Hintergrund': 'Background',
    'Farbe (SPCC)': 'Colour (SPCC)',
    'Export': 'Export',
    'Sterne': 'Stars',
    'Auf alle übernehmen': 'Apply to all',
    'Auf markierte übernehmen': 'Apply to selected',
    'Autocrop': 'Autocrop',
    'Automatischer Import': 'Automatic import',
    'Automatischer Import …': 'Automatic import …',
    'Bild': 'Frame',
    'Datei': 'File',
    'Bild {a}/{b}': 'Frame {a}/{b}',
    'Cosmetic Correction': 'Cosmetic correction',
    'Diesem Panel zuweisen': 'Assign to this panel',
    'Dithering': 'Dithering',
    'Division statt Subtraktion': 'Division instead of subtraction',
    'Drizzle (Bayer)': 'Drizzle (Bayer)',
    'Drizzle-Faktor': 'Drizzle scale',
    'Drizzle-Pixelanteil': 'Drizzle pixel fraction',
    'Eingang': 'Input',
    'Einstellen …': 'Adjust …',
    'Equirektangular': 'Equirectangular',
    'Erkennung': 'Detection',
    'Eta-Aquariiden': 'Eta Aquariids',
    'Farbe': 'Colour',
    'Farbe von': 'Colour from',
    'Finale Entfernung am Panorama …': 'Final removal on panorama …',
    'Flugzeug': 'Aircraft',
    'Gaia lokal': 'Gaia local',
    'Gaia online': 'Gaia online',
    'Gefunden: {m} Meteore, {s} Satelliten, {f} Flugzeuge, {u} unsicher, {a} Artefakte': 'Found: {m} meteors, {s} satellites, {f} aircraft, {u} uncertain, {a} artefacts',
    'Gelöstes Bild (optional)': 'Solved image (optional)',
    'Geminiden': 'Geminids',
    'Gewichtung': 'Weighting',
    'Glättung (GraXpert)': 'Smoothing (GraXpert)',
    'Glättung (RBF)': 'Smoothing (RBF)',
    'GraXpert (KI)': 'GraXpert (AI)',
    'Gruppen lösen und benennen': 'Solve and name groups',
    'Grün+Blau als Mono (OIII)': 'Green+blue as mono (OIII)',
    'Grün+Blau in RGB (blaugrün)': 'Green+blue in RGB (teal)',
    'Rot als Mono (Hα)': 'Red as mono (Hα)',
    'Himmel-Panels': 'Sky panels',
    'Himmelsmaske': 'Sky mask',
    'Hintergrund (mild)': 'Background (mild)',
    'Hintergrund einstellen': 'Adjust background',
    'Hintergrund einstellen …': 'Adjust background …',
    'Hinweis': 'Note',
    'PTGui-Projekt erzeugen': 'Create PTGui project',
    'Experimentelles PTGui-Legacy-Projekt (.pts) mit Sternkontrollpunkten':
        'Experimental PTGui legacy project (.pts) with star control points',
    'Projektdatei ersetzen?\n{p}': 'Replace project file?\n{p}',
    'Projektpfad geändert': 'Project path changed',
    'PTGui-Datei: {p}': 'PTGui file: {p}',
    'Verworfene Kontrollpunkte: {n}': 'Discarded control points: {n}',
    'Nur Geometrie – zu wenige gelöste Bilder oder keine gültigen Treffer.':
        'Geometry only – too few solved images or no valid matches.',
    'PTGui Legacy 11 (experimentell): {n} Bilder, {c} Kontrollpunkte. Masken manuell prüfen.':
        'PTGui Legacy 11 (experimental): {n} images, {c} control points. Check masks manually.',
    'Hugin-Projekt erzeugen': 'Create Hugin project',
    'Katalog': 'Catalogue',
    'Klasse': 'Class',
    'Klasse ändern:': 'Change class:',
    'Leoniden': 'Leonids',
    'Lesen': 'Read',
    'Lyriden': 'Lyrids',
    'Länge px': 'Length px',
    'Klarer Himmel': 'Clear sky',
    'alle': 'all',
    'Nur Spuren aus Bildern mit mindestens so viel klarem Himmel zeigen. Bilder ohne Messung (ältere Läufe) bleiben immer sichtbar. Ändert keine Einordnung.': 'Show only trails from frames with at least this much clear sky. Frames without a measurement (older runs) always stay visible. Does not change any class.',
    'Länge/Breite min.': 'Min. length/width',
    'Löschen': 'Delete',
    'Maske automatisch': 'Automatic mask',
    'Maske bearbeiten (Klick links)': 'Edit mask (click left)',
    'Maske speichern': 'Save mask',
    'Maske zeigen': 'Show mask',
    'Master': 'Master',
    'Median': 'Median',
    'Mehrfachauswahl mit Strg/Umschalt': 'Multi-select with Ctrl/Shift',
    'Meteor': 'Meteor',
    'Meteor-Master erstellen': 'Create meteor master',
    'Mindestlänge (px)': 'Min. length (px)',
    'Nacht-Ordner': 'Night folder',
    'Neu …': 'New …',
    'Nur Meteore': 'Meteors only',
    'Nur Strom': 'Shower only',
    'Ordner mit registrierten FITS': 'Folder with registered FITS',
    'Orioniden': 'Orionids',
    'Panel': 'Panel',
    'Panels anlegen': 'Create panels',
    'Parametersatz': 'Parameter set',
    'Perseiden': 'Perseids',
    'Polynom': 'Polynomial',
    'Polynomgrad': 'Polynomial degree',
    'Position wie': 'Position as',
    'Projektion': 'Projection',
    'Quadrantiden': 'Quadrantids',
    'RBF': 'RBF',
    'Radiant °': 'Radiant °',
    'Bitte in Schritt 2 einen Meteorstrom wählen.': 'Please choose a meteor shower in step 2.',
    'Abseits': 'Off radiant',
    'Kein Meteorstrom': 'No meteor shower',
    'Kandidatenbilder lösen': 'Plate-solve candidate frames',
    'Meteore außerhalb des Stroms als unsicher einstufen': 'Classify off-shower meteors as uncertain',
    'Kein Siril für die Radiantenprüfung.': 'Siril unavailable for radiant check.',
    'Radiantenprüfung unvollständig: {e}': 'Incomplete radiant check: {e}',
    'Radiant-Toleranz (°)': 'Radiant tolerance (°)',
    'Referenzbild': 'Reference frame',
    'Referenzbild Nr.': 'Reference frame no.',
    'SPCC': 'SPCC',
    'Satellit': 'Satellite',
    'Satz speichern': 'Save set',
    'Schritte von': 'Steps from',
    'Schwelle (σ)': 'Threshold (σ)',
    'Sigma heiße Pixel': 'Sigma hot pixels',
    'Sigma kalte Pixel': 'Sigma cold pixels',
    'Standard (mild)': 'Standard (mild)',
    'StarNet: hochskalieren': 'StarNet: upscale',
    'StarNet: linear (-stretch)': 'StarNet: linear (-stretch)',
    'Stereografisch': 'Stereographic',
    'Sterne ausblenden ab (σ)': 'Mask stars above (σ)',
    'Sterne trennen (StarNet)': 'Separate stars (StarNet)',
    'Strom': 'Shower',
    'Strenge': 'Strictness',
    'vorsichtig': 'cautious',
    'normal': 'normal',
    'streng': 'strict',
    'Wie streng SSSS Spuren als Fehltreffer aussortiert (Artefakte, Sternreste). Wirkt nur auf die Einordnung und Vorauswahl, nicht auf die Erkennung; aussortierte Spuren bleiben in ihren Reitern. Beim Umstellen wird ein geladenes Projekt sofort neu eingeordnet, ohne neue Erkennung; Bestätigungen, Ablehnungen und von Hand gesetzte Klassen bleiben.\nvorsichtig: weniger aussortiert, mehr Nachkontrolle.\nnormal: Standard.\nstreng: mehr aussortiert, Risiko, Sternschnuppen zu verlieren.\nGemessen an zwei geprüften Nächten (Geminiden 13./14.12.2026, Nikon Z 7II), gegenüber dem ungefilterten Lauf: vorsichtig sortiert 147 + 48 Fehltreffer aus, 0 Meteore verloren, 34 + 41 Spuren mehr zu prüfen als normal; normal 188 + 49, 0 verloren; streng 207 + 89, 1 von 253 bestätigten Meteoren verloren.': 'How strictly SSSS sorts out trails as false hits (artefacts, star residues). Only affects the classification and preselection, not the detection; sorted-out trails stay in their tabs. Changing it re-classifies a loaded project at once, without a new detection; confirmations, rejections and classes set by hand stay.\ncautious: less sorted out, more to review.\nnormal: default.\nstrict: more sorted out, risk of losing shooting stars.\nMeasured on two reviewed nights (Geminids 13/14 Dec 2026, Nikon Z 7II), compared with the unfiltered run: cautious sorts out 147 + 48 false hits, 0 meteors lost, 34 + 41 more trails to review than normal; normal 188 + 49, 0 lost; strict 207 + 89, 1 of 253 confirmed meteors lost.',
    'Strenge: {s} – gilt für die nächste Erkennung (Bildgröße des Laufs unbekannt, Projekt nicht neu eingeordnet).': 'Strictness: {s} – applies to the next detection (image size of the run unknown, project not re-classified).',
    'Strenge: {s} – {n} Spuren neu eingeordnet, {k} Kandidaten.': 'Strictness: {s} – {n} trails re-classified, {k} candidates.',
    'Stützpunkte je Zeile': 'Samples per row',
    'Stützpunkte nur im Himmel': 'Samples in sky only',
    'Suche Spuren …': 'Searching trails …',
    'Tauriden (Süd)': 'Taurids (south)',
    'Toleranz (MAD)': 'Tolerance (MAD)',
    'Typ': 'Type',
    'Ursiden': 'Ursids',
    'Verarbeitung': 'Processing',
    'Verfahren': 'Method',
    'Vorschau berechnen': 'Compute preview',
    'Weißreferenz': 'White reference',
    'Zeit': 'Time',
    'Zeitlücke (min)': 'Time gap (min)',
    'Zylindrisch': 'Cylindrical',
    'auch im Nachbarbild': 'also in neighbouring frame',
    'automatisch': 'automatic',
    'bestes Bild (Siril)': 'best frame (Siril)',
    'bis': 'to',
    'gestrichelt (Blinklicht)': 'dashed (strobe light)',
    'manuell': 'manual',
    'manuell je Panel': 'manual per panel',
    'mittleres Bild': 'middle frame',
    'nach 200 Kalibrieren': 'after 200 Calibrate',
    'nach 300 Registrieren / 400 Stacken': 'after 300 Register / 400 Stack',
    'nach 400 Stacken': 'after 400 Stack',
    'nach Rauschen': 'by noise',
    'nach Schärfe (wFWHM)': 'by sharpness (wFWHM)',
    'nach Sternanzahl': 'by star count',
    'nicht lösbar – Vordergrund?': 'not solvable – foreground?',
    'noch keine Vorschau': 'no preview yet',
    'nur Farbe': 'colour only',
    'unsicher': 'uncertain',
    '{n} Bilder, Vergleichsbild: {r}': '{n} frames, reference: {r}',
    '{p} · erstes Bild: vorher · zweites Bild: nachher ({s})': '{p} · first image: before · second: after ({s})',
    '{p} · erstes Bild: vorher · zweites Bild: Vorschau': '{p} · first image: before · second: preview',
    'Maske bearbeiten (Klick)': 'Edit mask (click)',
    'Ändern': 'Apply',
    'übernehmen': 'include',
    '▶  Ausführen': '▶  Run',
    '▶  Erkennen': '▶  Detect',
    'Schritt 550': 'step 550',
    'Stack': 'Stack',
    'Lights': 'Lights',
    '✓ fertig · ○ gelöscht (neu erzeugbar) · · offen · ✗ Fehler · – entfällt   Rechtsklick auf eine Schrittspalte: einzelne Schritte ausführen': '✓ done · ○ deleted (can be recreated) · · open · ✗ error · – n/a   Right-click a step column: run single steps',
    'Kamera · Objektiv · Brennweite · ISO · Belichtung': 'Camera · lens · focal length · ISO · exposure',
    'Nur „{s}“ ausführen': 'Run only “{s}”',
    'Ab „{s}“ neu (alles danach verwerfen)': 'Redo from “{s}” (discard everything after)',
    'Bis „{s}“ ausführen': 'Run up to “{s}”',
    'Vorstufen fehlen und werden neu gerechnet: {s}': 'missing earlier steps will be recomputed: {s}',
    'werden verworfen: {s}': 'will be discarded: {s}',
    'Folgendes wird ausgeführt:\n\n{l}\n\nFortfahren?': 'The following will run:\n\n{l}\n\nContinue?',
    'Für die Auswahl gibt es keine passenden Schritte.': 'No matching steps for the selection.',
    'Hugin-Datei: {p}': 'Hugin file: {p}',
    'Bitte zuerst ein Projekt anlegen oder öffnen.': 'Please create or open a project first.',
    'Das Projekt wurde mit einer älteren Version erstellt (Schema {old}, aktuell {new}).\n\nProjekt migrieren? Vorher wird project.json gesichert; Ordner werden umbenannt (z. B. 40_stack -> 400_stack), nichts wird neu gerechnet.': 'The project was created with an older version (schema {old}, current {new}).\n\nMigrate the project? project.json is backed up first; folders are renamed (e.g. 40_stack -> 400_stack), nothing is recomputed.',
    'Projekt nicht geöffnet (Migration abgelehnt)': 'Project not opened (migration declined)',
    'Projekt migriert, Sicherung: {b}': 'Project migrated, backup: {b}',
    'Keine Himmel-Panels im Projekt.': 'No sky panels in the project.',
    '{p}: noch kein Stack – Panel zuerst bis „500 Lösen“ rechnen.': '{p}: no stack yet – run the panel up to “500 Solve” first.',
    'keine Vorschau': 'no preview',
    'Der Standardsatz bleibt erhalten.': 'The standard set is kept.',
    'Neuer Parametersatz': 'New parameter set',
    'Name:': 'Name:',
    'Parametersatz „{n}“ gespeichert': 'Parameter set “{n}” saved',
    'Satz „{n}“ für {k} Panel(s) übernommen.': 'Set “{n}” applied to {k} panel(s).',
    'Neu rechnen ab 550 für: {p}': 'Recompute from 550 for: {p}',
    '{p}: Himmelsmaske gespeichert (manuell)': '{p}: sky mask saved (manual)',
    'Panorama (TIFF/FITS) wählen': 'Choose panorama (TIFF/FITS)',
    'Finale Hintergrundentfernung: {p}.fit / .tif': 'Final background removal: {p}.fit / .tif',
    'Nacht-Ordner wählen': 'Choose night folder',
    'Lese {d} …': 'Reading {d} …',
    'Ohne Verbindung zu Siril kann nicht gelöst werden.': 'Cannot solve without a connection to Siril.',
    'nicht gelöst': 'not solved',
    'Import: {p} Panel(s), {s} Kalibriersatz/-sätze angelegt.': 'Import: {p} panel(s), {s} calibration set(s) created.',
    'Darks': 'Darks',
    'Flats': 'Flats',
    'Bias': 'Bias',
    'Dark-Flats': 'Dark flats',
    'Zu wenige registrierte Bilder ({n}).': 'Too few registered frames ({n}).',
    'Meteor-Master: {f}': 'Meteor master: {f}',
    '{s} {name} automatisch löschen – {txt}': 'Delete {s} {name} automatically – {txt}',
    # ---------------------------------------------------------------- SSSS RAW batches + filters
    'Ordner mit RAW-Dateien': 'Folder with RAW files',
    'SSSS wandelt die RAW-Dateien in Batches mit Siril um, sucht Spuren gegen den Median des Batches und löscht '
    'die Zwischendateien danach. Meteor-Aufnahmen landen in meteors/meteor_frames. Nur eine Kamera und '
    'Bildgröße pro Lauf. Ein abgebrochener Lauf wird beim nächsten Start fortgesetzt.':
        'SSSS converts the RAW files with Siril in batches, searches for trails against the batch median and '
        'deletes the intermediate files afterwards. Frames with meteors are placed in meteors/meteor_frames. '
        'One camera and image size per run. A cancelled run is resumed on the next start.',
    'Batch': 'Batch',
    'Bilder pro Batch. Mehr = weniger Überlappungsarbeit, aber mehr Speicher und Platz auf der Festplatte.':
        'Frames per batch. More = less overlap work, but more memory and disk space.',
    'Überlappung': 'Overlap',
    'Nachbarbilder, die zusätzlich für das Vergleichsbild geladen werden.':
        'Neighbouring frames loaded additionally for the reference image.',
    'Breitenfaktor (× FWHM)': 'Width factor (× FWHM)',
    'Maximale Spurbreite = 1 + Faktor × Stern-FWHM. Breitere Spuren (Wolken, Vordergrund, '
    'Registrierungsränder) werden verworfen. Die FWHM wird aus den Bildern gemessen.':
        'Maximum trail width = 1 + factor × star FWHM. Wider trails (clouds, foreground, registration '
        'borders) are rejected. The FWHM is measured from the images.',
    'Max. Breite (px, 0 = auto)': 'Max. width (px, 0 = auto)',
    'Feste maximale Spurbreite in Pixeln statt des Werts aus der FWHM. 0 = automatisch.':
        'Fixed maximum trail width in pixels instead of the value from the FWHM. 0 = automatic.',
    'Mindestlänge (°, 0 = aus)': 'Min. length (°, 0 = off)',
    'Mindestlänge am Himmel in Grad. Braucht den Abbildungsmaßstab (Pixelgröße und Brennweite aus '
    'FITS-Header oder EXIF). 0 = die Mindestlänge in Pixeln gilt.':
        'Minimum length on the sky in degrees. Needs the plate scale (pixel size and focal length from the '
        'FITS header or EXIF). 0 = the minimum length in pixels applies.',
    'Bitte einen Ordner mit RAW-Dateien wählen.': 'Please choose a folder with RAW files.',
    'Für RAW-Dateien wird Siril benötigt (Umwandeln und Registrieren).':
        'RAW files need Siril (conversion and registration).',
    'Setze fort: {d} von {n} Batches fertig': 'Resuming: {d} of {n} batches finished',
    'Im Ausgabeordner liegt ein Lauf mit anderen Dateien oder Einstellungen. Verwerfen und neu beginnen?':
        'The output folder holds a run with other files or settings. Discard it and start over?',
    'RAW-Batches …': 'RAW batches …',
    'Registrieren': 'Register',
    'Betrifft nur die Erkennung: Die Sterne werden auf ein gemeinsames Referenzbild ausgerichtet. Bei festem '
    'Stativ aus lassen – über Stunden scheitert das, und der Vordergrund bleibt auch so still, weil der '
    'Batch-Median die wandernden Sterne entfernt. Für die Himmelsausrichtung der Spuren im Meteor-Master gibt es '
    'den Modus „registriert (Himmel)“.':
        'Affects detection only: the stars are aligned to one common reference frame. Leave off for a fixed '
        'tripod – over hours this fails, and the foreground stays still anyway because the batch median removes '
        'the moving stars. For the sky alignment of the trails in the meteor master, use the mode "registered (sky)".',
    # SSSS registered master
    'Meteor-Master': 'Meteor master',
    'Unregistriert: jede Spur bleibt, wo sie im eigenen Bild war – für nachgeführte Aufnahmen oder als Komposit '
    'über dem Vordergrund. Registriert: jede Spur wird an ihre Himmelsposition im Referenzbild verschoben, alle '
    'Meteore zeigen auf den Radianten. Dafür wird jedes Trefferbild mit Siril gelöst (Plate-Solve, wird '
    'gespeichert).':
        'Unregistered: every trail stays where it was in its own frame – for tracked exposures or as a composite '
        'over the foreground. Registered: every trail is moved to its sky position in the reference frame, all '
        'meteors point back to the radiant. For this, every hit frame is plate-solved with Siril (stored for '
        'later).',
    'unregistriert': 'unregistered',
    'registriert (Himmel)': 'registered (sky)',
    'Referenzbild': 'Reference frame',
    'Bild, dessen Himmelsausschnitt und Hintergrund der registrierte Master bekommt. Leer = automatisch: das '
    'gelöste Trefferbild mit den meisten Sternen aus der Mitte der Nacht.':
        'Frame whose sky area and background the registered master gets. Empty = automatic: the solved hit frame '
        'with the most stars from the middle of the night.',
    'Der registrierte Master braucht Siril (Plate-Solve).': 'The registered master needs Siril (plate solving).',
    'Der registrierte Master braucht gespeicherte Spurausschnitte (Eingang „Ordner mit RAW-Dateien“).':
        'The registered master needs stored trail crops (input "Folder with RAW files").',
    # SSSS on several cores
    'Kerne (0 = auto)': 'Cores (0 = auto)',
    'Wie viele Bilder gleichzeitig ausgewertet werden. 0 = automatisch: Prozessorkerne − 1, begrenzt durch den '
    'freien Arbeitsspeicher (etwa 2,5 GB pro Kern bei 45 MP). 1 = nacheinander.':
        'How many frames are analysed at the same time. 0 = automatic: CPU cores − 1, limited by free memory '
        '(about 2.5 GB per core at 45 MP). 1 = one after another.',
    'RAM-Anteil (%)': 'RAM share (%)',
    'Wie viel des gerade freien Arbeitsspeichers SSSS für gleichzeitige Arbeit einplanen darf. Vor jedem Schritt '
    '(Median, FWHM, Erkennung) wird neu gemessen; passen weniger Aufgaben hinein, laufen weniger gleichzeitig. '
    'Kleiner = sicherer neben Siril, aber langsamer.':
        'How much of the currently free memory SSSS may plan to use for parallel work. Measured again before each '
        'step (median, FWHM, detection); if fewer tasks fit, fewer run at the same time. Smaller = safer next to '
        'Siril, but slower.',
    'Vorab konvertieren': 'Convert ahead',
    'Siril wandelt den nächsten Batch schon um, während der aktuelle ausgewertet wird. Schneller, braucht aber '
    'doppelt so viel Platz auf der Festplatte (zwei Batches gleichzeitig).':
        'Siril already converts the next batch while the current one is analysed. Faster, but needs twice the '
        'disk space (two batches at a time).',
    # SSSS review (overlay, keys, help)
    'Hilfe': 'Help',
    'SSSS – Hilfe': 'SSSS – Help',
    'Klick zum Sortieren, Rechtsklick zum Filtern': 'Click to sort, right-click to filter',
    'Spalte filtern …': 'Filter column …',
    'Alle Spaltenfilter löschen': 'Clear all column filters',
    'Sortierung zurücksetzen': 'Reset sorting',
    'Enthält (leer zum Löschen)': 'Contains (leave blank to clear)',
    'Der Sternabgleich für RAW-Dateien braucht Siril.': 'Matching stars in RAW files requires Siril.',
    'Helligkeit an Sternen abgleichen': 'Match brightness using stars',
    'Gleicht die Meteorspuren anhand gemeinsamer Sterne an das Referenzbild an. '
    'Unregistriert dient das erste geeignete Trefferbild als Referenz. '
    'Liest die Bilder erneut ein. Ohne sichere Zuordnung bleibt die Helligkeit unverändert.':
        'Match meteor trails to the reference using common stars. Unregistered masters use the first suitable '
        'hit frame. Reads frames again. Unreliable matches leave brightness unchanged.',
    'Bild nicht lesbar': 'Cannot read image',
    'Sternabgleich: Referenz {name}': 'Star matching: reference {name}',
    'Zu wenige verlässliche Sternpaare': 'Too few reliable star matches',
    'Sternabgleich Bild {n}: ×{factor:.3f} ({count} Sterne)': 'Star matching frame {n}: ×{factor:.3f} ({count} stars)',
    'Sternabgleich Bild {n}: unverändert ({reason})': 'Star matching frame {n}: unchanged ({reason})',
    'Nach Auswahl weiter': 'Advance after selecting',
    'Nach M oder U springt die Liste zur nächsten Spur.': 'After M or U the list moves to the next trail.',
    '↑↓ Spur · ←→ Bild · M Meteor (Master) · U abwählen · Shift+M / Shift+U ganzes Bild · '
    'Strg+Tab Reiter · + − 0 Zoom · F1 Hilfe':
        '↑↓ trail · ←→ frame · M meteor (master) · U deselect · Shift+M / Shift+U whole frame · '
        'Ctrl+Tab tab · + − 0 zoom · F1 help',
    'Markieren (M)': 'Mark (M)',
    'Abwählen (U)': 'Deselect (U)',
    'Kandidaten': 'Candidates',
    'Bestätigt': 'Confirmed',
    'Abgelehnt': 'Rejected',
    'Angewählt': 'Selected',
    'Alle': 'All',
    'kein Master': 'no master',
    'bestätigt': 'confirmed',
    'Grün = die Spur kommt in den Meteor-Master, rot = nicht.': 'Green = the trail goes into the meteor master, red = it does not.',
    'Spuren nach Klasse. „Kandidaten“: noch nicht geprüft, „Bestätigt“: mit M bestätigt, „Abgelehnt“: mit U abgewählt. '
    'Strg+Tab / Strg+Shift+Tab wechselt den Reiter.':
        'Trails by class. "Candidates": not yet reviewed, "Confirmed": confirmed with M, "Rejected": deselected with U. '
        'Ctrl+Tab / Ctrl+Shift+Tab switches the tab.',
    'Spur(en)': 'trail(s)',
    'quer durchs Bild': 'across the frame',
    'Artefakt': 'Artefact',
    'unscharf (Wolke/Dunst)': 'unsharp (cloud/haze)',
    'Doppellinie': 'double line',
    'Sternreste – wandert mit dem Himmel': 'star residues – drifting with the sky',
    'Bild aufgehellt': 'frame brightened',
    'Blinklicht?': 'flashing light?',
    'rot – Flugzeug?': 'red – aircraft?',
    'rot + Nachbarbild': 'red + neighbouring frame',
    'rot + Blinklicht': 'red + flashing light',
    'Kontrast': 'contrast',
    'gleiche Stelle': 'same place',
    'periodische Helligkeit (Blinklicht)': 'periodic brightness (flashing light)',
    'Keine Gesamtvorschau für dieses Bild': 'No full-frame preview for this frame',
    'Keine Gesamtvorschau: {e}': 'No full-frame preview: {e}',
    'meteor_frames nicht aktualisiert: {e}': 'meteor_frames not updated: {e}',
    """Ablauf
Die Arbeit ist in fünf Schritte (Reiter) geteilt. Ein Reiter wird frei, sobald seine Voraussetzung erfüllt \
ist; oben links steht, was noch fehlt. Jeder Schritt kann jederzeit wiederholt werden. Strg+1 … Strg+5 \
wechselt den Schritt.
1 Eingang: Ordner mit registrierten FITS oder Ordner mit RAW-Dateien wählen – oder ein gespeichertes \
SSSS-Projekt öffnen.
2 Erkennung: Strom und Toleranz wählen, dann „Erkennen“ starten. Die Radiantenprüfung dient zunächst nur zur Information. Der optionale Filter stuft unpassende automatische Meteore als unsicher ein. SSSS sucht Spuren im Differenzbild (Bild − Vergleichsbild) und ordnet sie ein.
3 Prüfung: die Liste durchgehen und Treffer an- oder abwählen. Rechts oben steht der Ausschnitt um die Spur, \
rechts unten das ganze Bild mit allen Spuren rot markiert.
4 Meteor-Master: Modus und Objektiv wählen und „Meteor-Master erstellen“. „Nur Spuren des Stroms“ \
nimmt nur Spuren, deren Großkreis höchstens um die Radiant-Toleranz am Radianten vorbeigeht; die Auswahl \
bleibt dabei unverändert, und der Master bekommt den Stromnamen im Dateinamen. „Vordergrund“ gilt nur für den \
registrierten Master: Spuren aus anderen Uhrzeiten können auf dem Vordergrund des Referenzbilds landen. \
„abschneiden“ versteckt sie hinter dem Vordergrund (Einzelbild), „Himmel füllen“ holt den Himmel hinter dem \
Vordergrund aus anderen Bildern der Nacht und macht den Vordergrund durchsichtig (Panorama). Die Himmelsmaske \
liegt als meteors/sky/sky_mask_auto.png bereit; eine korrigierte Kopie als sky_mask.png hat Vorrang.
5 Kontrolle: nach einem registrierten Master zeigt SSSS alle Spuren im Master, grün = Strom, rot = abseits, \
mit ihrer Rückverlängerung entlang des Großkreises. Stimmen Bilder mit eigenem Plate-Solve und abgeleitete \
Bilder im Abstand zum Radianten überein, kommen rote Spuren nicht von der Ausrichtung. Doppelklick in der \
Liste zeigt die Spur in der Prüfung. Das Bild liegt als …_radiantkontrolle.jpg neben dem Master.

Tasten (Liste oder Gesamtbild aktiv)
↑ / ↓        vorige / nächste Spur
← / →        erste Spur des vorigen / nächsten Bilds mit Treffern
M            Meteor markieren: kommt in den Master und gilt als bestätigt
U            Markierung entfernen: nicht in den Master
Shift+M / U  alle Spuren des Bilds markieren / abwählen
Strg+Tab     nächster Reiter · Strg+Shift+Tab voriger Reiter
+ / − / 0    Gesamtbild hinein- / herauszoomen / einpassen
F1 oder ?    diese Hilfe · Esc schließt sie
Mausrad zoomt im Gesamtbild, Ziehen verschiebt es. Beim starken Hineinzoomen werden die Ausschnitte in voller \
Auflösung eingeblendet.
„Nach Auswahl weiter“: nach M oder U springt die Liste zur nächsten Spur.

Reiter
Die Liste ist nach Klassen aufgeteilt, in Klammern steht die Anzahl. „Kandidaten“ enthält die noch nicht \
geprüften Meteore, „Bestätigt“ die mit M markierten, „Abgelehnt“ die mit U abgewählten – beide müssen nicht \
erneut geprüft werden. „Angewählt“ zeigt alles, was in den Master kommt, „Alle“ jede Spur.
Vorgehen: zuerst Satellit, Flugzeug und unsicher durchsehen und übersehene Meteore mit M übernehmen, dann im \
Reiter „Kandidaten“ Treffer mit M markieren und Fehltreffer mit U abwählen. Ist „Kandidaten“ leer, ist alles \
geprüft. Es gibt keine Umschalttaste: ein \
zweites M ändert nichts, nur U nimmt die Markierung zurück. Eine geänderte Spur bleibt sichtbar, bis der Reiter \
gewechselt wird. „Klasse ändern“ hebt die Bestätigung auf; „Nur Meteore“ und „Nur Strom“ lassen bestätigte \
Meteore angewählt.

Gesamtbild
Hellrot = aktive Spur, dunkelrot = andere angewählte Spuren, gestrichelt = abgewählt.

Klassen
Meteor: einzelne Spur, nicht quer durchs ganze Bild – vorausgewählt.
Satellit: dieselbe Spur auch im Nachbarbild (oder zwei Bilder weiter) oder quer durchs Bild.
Flugzeug: gestrichelt, periodische Helligkeit, Doppellinie (Positionslichter) oder rot und im \
Nachbarbild bzw. mit Blinklicht.
unsicher: beide Enden am Bildrand, oder das ganze Bild ist aufgehellt (Lampe, Scheinwerfer).
Artefakt: kein bewegtes Licht – dieselbe Stelle in mindestens 3 anderen Bildern (Horizont, Sternreste), \
kurze Sternreste, die mit dem Himmel wandern und in den Bildern davor und danach nahe beieinander \
wiederkehren (Plejaden, Oriongürtel: „Sternreste – wandert mit dem Himmel“), oder unscharf wie eine Wolke \
(„unscharf (Wolke/Dunst)“).
Hinweise „Blinklicht?“ und „rot – Flugzeug?“ ändern die Klasse nicht.
SSSS verwirft keine Spur wegen ihrer Klasse; nur die Vorauswahl hängt davon ab.
Strenge (vorsichtig / normal / streng) legt fest, wie streng diese Regeln aussortieren. Beim Umstellen wird \
ein geladenes Projekt sofort neu eingeordnet, ohne neue Erkennung; Bestätigungen (M), Ablehnungen (U) und von \
Hand gesetzte Klassen bleiben erhalten. vorsichtig = weniger aussortiert, mehr Nachkontrolle; streng = mehr \
aussortiert, Risiko, Sternschnuppen zu verlieren. Die gemessenen Zahlen stehen im Tooltip.

Spalte „Master“
☑ = die Spur kommt in den Meteor-Master, und ihr Bild liegt in meteors/meteor_frames.
☑ ✓ = bestätigter Meteor.
Rechts neben dem Ausschnitt: grün „X Master“ = angewählt, rot „– kein Master“ = abgewählt.

Ordner meteor_frames
Enthält Verknüpfungen (oder Kopien) der Bilder mit angewählten Spuren und folgt der Auswahl. SSSS entfernt dort \
nur Dateien, die es selbst angelegt hat und die unverändert sind. Eigene Dateien und Originale werden nie \
verändert oder gelöscht.

SSSS-Projekt
Jeder Lauf wird als meteors/ssss_project.json im Eingangsordner gespeichert: Eingang, Einstellungen und die \
Spurliste mit deiner Auswahl. SSSS speichert automatisch nach dem Erkennen, nach jeder Änderung der Auswahl und \
nach dem Erstellen eines Masters. „Öffnen …“ oder die Liste der letzten Projekte stellt alles wieder her, ohne \
neu zu erkennen. Der Eingangsordner kann als Ganzes verschoben werden. Eine neue Erkennung im selben Ordner \
ersetzt die Spurliste und die Auswahl (SSSS fragt vorher).""": """Workflow
The work is split into five steps (tabs). A tab unlocks once its precondition is met; the top left names what \
is still missing. Every step can be repeated at any time. Ctrl+1 … Ctrl+5 switches the step.
1 Input: choose a folder with registered FITS or a folder with RAW files – or open a saved SSSS project.
2 Detection: choose a shower and tolerance, then start "Detect". Radiant checks are informational by default. The optional filter marks incompatible automatic meteor candidates as uncertain. SSSS looks for trails in the difference image (frame − reference) and classifies \
them.
3 Review: go through the list and select or deselect hits. Top right shows the cutout around the trail, bottom \
right the whole frame with all trails marked in red.
4 Meteor master: choose mode and lens and press "Create meteor master". "Shower trails only" takes only \
trails whose great circle passes the radiant within the radiant tolerance; your selection stays unchanged, and \
the master gets the shower name in its file name. "Foreground" applies to the registered master only: trails \
from other times can land on the foreground of the reference frame. "clip" hides them behind the foreground \
(single image), "fill sky" takes the sky behind the foreground from other frames of the night and makes the \
foreground transparent (panorama). The sky mask is stored as meteors/sky/sky_mask_auto.png; a corrected copy \
saved as sky_mask.png takes precedence.
5 Check: after a registered master SSSS shows every trail in the master, green = shower, red = off the radiant, \
with its backward extension along the great circle. If frames with their own plate solve and derived frames \
agree in their distance to the radiant, red trails do not come from the registration. A double-click in the \
list shows the trail in the review. The picture is saved as …_radiantkontrolle.jpg next to the master.

Keys (list or full frame focused)
↑ / ↓        previous / next trail
← / →        first trail of the previous / next frame with hits
M            mark as meteor: goes into the master and counts as confirmed
U            remove the mark: not in the master
Shift+M / U  mark / deselect all trails of the frame
Ctrl+Tab     next tab · Ctrl+Shift+Tab previous tab
+ / − / 0    zoom the full frame in / out / fit
F1 or ?      this help · Esc closes it
The mouse wheel zooms the full frame, dragging pans it. When zoomed in far, the cutouts are shown at full \
resolution.
"Advance after selecting": after M or U the list moves to the next trail.

Tabs
The list is split by class; the number in brackets is the count. "Candidates" holds the meteors not yet \
reviewed, "Confirmed" those marked with M, "Rejected" those deselected with U – neither needs a second review. \
"Selected" shows everything that goes into the master, "All" every trail.
Workflow: first go through satellite, aircraft and uncertain and take over missed meteors with M, then confirm \
hits in the "Candidates" tab with M and deselect false hits with U. When "Candidates" is empty, everything is \
reviewed. There is no toggle key: a second M changes \
nothing, only U removes the mark. A changed trail stays visible until the tab is switched. "Change class" \
removes the confirmation; "Meteors only" and "Shower only" keep confirmed meteors selected.

Full frame
Bright red = active trail, dark red = other selected trails, dashed = deselected.

Classes
Meteor: single trail, not across the whole frame – preselected.
Satellite: the same trail also in the neighbouring frame (or two frames on) or across the frame.
Aircraft: dashed, periodic brightness, double line (navigation lights) or red and also in the \
neighbouring frame or with a flashing light.
uncertain: both ends at the image border, or the whole frame is brightened (torch, headlights).
Artefact: no moving light – the same place in at least 3 other frames (horizon, star residues), short \
star residues that drift with the sky and recur close together in the frames before and after (Pleiades, \
Orion's belt: "star residues – drifting with the sky"), or unsharp like a cloud ("unsharp (cloud/haze)").
The notes "flashing light?" and "red – aircraft?" do not change the class.
SSSS never drops a trail because of its class; only the preselection depends on it.
Strictness (cautious / normal / strict) sets how strictly these rules sort out. Changing it re-classifies a \
loaded project at once, without a new detection; confirmations (M), rejections (U) and classes set by hand \
stay. cautious = less sorted out, more to review; strict = more sorted out, risk of losing shooting stars. \
The measured numbers are in the tooltip.

Column "Master"
☑ = the trail goes into the meteor master and its frame is placed in meteors/meteor_frames.
☑ ✓ = confirmed meteor.
Right of the cutout: green "X Master" = selected, red "– no master" = deselected.

Folder meteor_frames
Holds links (or copies) of the frames with selected trails and follows the selection. SSSS only removes files \
there that it created itself and that are unchanged. Your own files and the originals are never changed or \
deleted.

SSSS project
Every run is saved as meteors/ssss_project.json in the input folder: input, settings and the trail list with \
your selection. SSSS saves automatically after detection, after every change of the selection and after building \
a master. "Open …" or the list of recent projects restores everything without detecting again. The input folder \
can be moved as a whole. A new detection in the same folder replaces the trail list and the selection (SSSS asks \
first).""",
    'SSSS-Projekt': 'SSSS project',
    'Ein früherer Lauf mit Einstellungen und deiner Auswahl. Die Liste zeigt die zuletzt benutzten Projekte.':
        'An earlier run with its settings and your selection. The list shows the recently used projects.',
    'Zuletzt benutzte SSSS-Projekte. Auswählen öffnet das Projekt.':
        'Recently used SSSS projects. Selecting one opens it.',
    'In diesem Ordner gibt es schon ein SSSS-Projekt. Öffnen?': 'This folder already has an SSSS project. Open it?',
    'In diesem Ordner gibt es schon ein SSSS-Projekt. Eine neue Erkennung ersetzt die Spurliste und deine Auswahl. '
    'Fortfahren?': 'This folder already has an SSSS project. A new detection replaces the trail list and your '
                   'selection. Continue?',
    'SSSS-Projekt nicht gespeichert: {e}': 'SSSS project not saved: {e}',
    'SSSS-Projekt öffnen': 'Open SSSS project',
    'Kein SSSS-Projekt gefunden.': 'No SSSS project found.',
    'SSSS-Projekt geöffnet: {p} – {n} Spuren': 'SSSS project opened: {p} – {n} trails',
    '{n} von {m} Bildern fehlen – Vorschauen und Master sind dafür nicht möglich.':
        '{n} of {m} frames are missing – no previews or master for them.',
    'Vergleichsbild nicht lesbar: {e}': 'Reference image not readable: {e}',
    'Vergleichsbild …': 'Reference image …',
    'Vergleichsbild wird berechnet …': 'Computing the reference image …',
    'Bild fehlt': 'Frame missing',
    'Brennweite (mm, 0 = auto)': 'Focal length (mm, 0 = auto)',
    'Objektivdatei gespeichert: {f}': 'Lens file saved: {f}',
    'Objektivdatei nicht gespeichert: {e}': 'Lens file not saved: {e}',
    'Brennweite des Objektivs für diesen Bilderordner, wenn EXIF falsch ist (z. B. manuelles Objektiv). '
    'Gemeint ist der Maßstab in der Bildmitte, bei Fisheyes oft nicht die Nennbrennweite. 0 = automatisch: '
    'gemessener Wert aus dem Plate-Solve, sonst EXIF. Wird in aaaa_lens.json im Bilderordner gespeichert, die '
    'Originale bleiben unverändert.':
        'Focal length of the lens for this image folder if EXIF is wrong (e.g. manual lens). It means the scale in '
        'the image centre, for fisheyes often not the nominal focal length. 0 = automatic: measured value from the '
        'plate solve, else EXIF. Stored in aaaa_lens.json in the image folder, the originals stay unchanged.',
    'Abbildung des Objektivs: normal (rektilinear) oder Fisheye. Beim ersten Plate-Solve wird die Objektivform '
    'gemessen und in aaaa_lens.json gespeichert; diese Vorgabe gilt nur, wenn die Messung nicht gelingt. Mit einem '
    'DDDD-Profil wird sie nicht gebraucht.':
        'Lens projection: normal (rectilinear) or fisheye. The lens shape is measured at the first plate solve and '
        'stored in aaaa_lens.json; this setting only applies if the measurement fails. Not needed with a DDDD '
        'profile.',
    'Objektiv (DDDD)': 'Lens (DDDD)',
    'Plate-Solve': 'Plate solve',
    'Prüfbilder (15 min / 50 Bilder)': 'check frames (15 min / 50 frames)',
    'alle Bilder einzeln': 'every frame',
    'nur Trefferbilder': 'hit frames only',
    'Keine Sternmuster aus der Erkennung (älterer Lauf) – nur Prüfbilder, keine Sprungkandidaten':
        'No star patterns from the detection (older run) – check frames only, no jump candidates',
    'Wie der registrierte Master die Bilder löst. Prüfbilder: alle 15 Minuten bzw. 50 Bilder wird das Bild mit den '
    'meisten Sternen gelöst; alle anderen Bilder bekommen dessen Lösung, gedreht um die Sternzeit. Weichen zwei '
    'Prüfbilder voneinander ab oder springt das Sternmuster aus der Erkennung, sucht SSSS das Bild mit der '
    'Verstellung durch Halbieren. Alle Bilder einzeln: jedes Bild wird gelöst (sehr langsam), nicht lösbare '
    'bekommen die Lösung eines Nachbarbildes derselben Aufstellung. Nur Trefferbilder: nur Bilder mit Meteoren '
    'werden gelöst (früheres Verhalten).':
        'How the registered master solves the frames. Check frames: every 15 minutes or 50 frames the frame with '
        'the most stars is solved; all other frames get its solution, rotated by sidereal time. If two check '
        'frames disagree or the star pattern from the detection jumps, SSSS finds the frame where the camera was '
        'moved by halving. Every frame: each frame is solved (very slow), unsolvable ones get the solution of a '
        'neighbour of the same setup. Hit frames only: only frames with meteors are solved (previous behaviour).',
    'automatisch (EXIF)': 'automatic (EXIF)',
    'Objektiv aus der DDDD-Ausrüstung. Gibt es in DDDD ein Profil für Kamera und Objektiv, richtet der '
    'registrierte Meteor-Master das ganze Bild genau aus (auch Fisheye-Ränder). automatisch = Objektiv über den '
    'EXIF-Namen finden – bei manuellen Objektiven fehlt er, dann hier wählen. Wird in aaaa_lens.json im '
    'Bilderordner gespeichert.':
        'Lens from the DDDD equipment. If DDDD has a profile for camera and lens, the registered meteor master '
        'aligns the whole frame exactly (fisheye edges too). automatic = find the lens by its EXIF name – manual '
        'lenses have none, then choose it here. Stored in aaaa_lens.json in the image folder.',
    # ---------------------------------------------------------------- WWWW
    'Ohne DBF · nur Lights': 'Without DBF · lights only',
    'Mit DBF · Darks, Bias und Flats': 'With DBF · darks, biases and flats',
    'Mit Flats und Bias · ohne Darks': 'With flats and biases · no darks',
    'Ohne Flats · nur Darks': 'Without flats · darks only',
    'erstes Bild': 'first frame',
    'Bildnummer': 'frame number',
    'Nummer': 'Number',
    'Referenzbild lösen': 'Solve reference frame',
    'Objektivprofil (DDDD)': 'Lens profile (DDDD)',
    'Stack-Ordner': 'Stack folder',
    'Verzeichnung': 'Distortion',
    'Auswählen…': 'Choose…',
    'SIP übernehmen': 'Copy SIP',
    'ja': 'yes',
    'nein': 'no',
    'unbekannt': 'unknown',
    'Ordner oberhalb von lights, darks, biases und flats. Ergebnis und Log landen hier; Zwischendateien in '
    'process/ und masters/. Die Originale bleiben unverändert.':
        'Folder above lights, darks, biases and flats. Result and log are written here; intermediate files go to '
        'process/ and masters/. The originals stay unchanged.',
    'Wie Sirils Standardskripte OSC_Preprocessing*.ssf. Wird beim Wählen des Ordners nach den vorhandenen '
    'Unterordnern vorausgewählt.':
        "As Siril's standard scripts OSC_Preprocessing*.ssf. Preselected from the subfolders when the folder is "
        "chosen.",
    'Referenzbild lösen: ein Bild des Stacks wird mit lokalem Astrometry.net gelöst, seine Verzeichnung '
    '(distortion.wcs) richtet alle Bilder aus. Objektivprofil: die Verzeichnung kommt aus DDDD; das Referenzbild '
    'wird nur noch für die WCS des Stacks gelöst.':
        'Solve reference frame: one frame of the stack is solved with local Astrometry.net, its distortion '
        '(distortion.wcs) aligns all frames. Lens profile: the distortion comes from DDDD; the reference frame is '
        'only solved for the WCS of the stack.',
    'DDDD-Profil mit Verzeichnungsdatei. Wird nach Kamera und Objektiv der Lights vorausgewählt.':
        "DDDD profile with a distortion file. Preselected from the lights' camera and lens.",
    'Polynomgrad der Verzeichnung beim Lösen (3 = kubisch, bei starken Rändern 4).':
        'Polynomial degree of the distortion in the solve (3 = cubic, 4 for strong edges).',
    'Bild, auf das registriert und dessen Lösung übernommen wird. Das mittlere Bild hält bei nicht nachgeführten '
    'Serien den Abstand zu allen Bildern klein.':
        'Frame the others are registered to and whose solution is taken over. For untracked series the middle '
        'frame keeps the distance to all frames small.',
    'Nur für „Bildnummer“: 1 = erstes kalibriertes Bild.': 'Only for “frame number”: 1 = first calibrated frame.',
    'Die SIP-Verzeichnung des Referenzbilds mit in den Stack schreiben. Aus: nur die lineare Lösung, weil '
    'register -disto die Bilder vermutlich entzerrt (noch nicht mit echten Daten geprüft).':
        'Also write the SIP distortion of the reference frame into the stack. Off: linear solution only, because '
        'register -disto probably undistorts the frames (not yet checked with real data).',
    'Keine DDDD-Profile mit Verzeichnungsdatei gefunden.': 'No DDDD profiles with a distortion file found.',
    'Ordner oberhalb von lights auswählen': 'Choose the folder above lights',
    'Kein Ordner lights mit Bildern gefunden.': 'No lights folder with images found.',
    ' · Profil {p}': ' · profile {p}',
    'Bitte einen vorhandenen Stack-Ordner auswählen.': 'Please choose an existing stack folder.',
    'WWWW läuft …': 'WWWW running …',
    'Fertig: {f}': 'Done: {f}',
    'WWWW läuft noch. Abbrechen oder warten, bis der Lauf beendet ist.':
        'WWWW is still running. Cancel or wait until the run has finished.',
    'Abbruch angefordert – endet nach dem laufenden Siril-Befehl.':
        'Cancel requested – stops after the current Siril command.',
    'Keine Siril-Verbindung – Trockenlauf, die Befehle werden nur protokolliert.':
        'No Siril connection – dry run, the commands are only logged.',
    'WWWW: {d} · {v}': 'WWWW: {d} · {v}',
    'Master erstellen …': 'Building masters …',
    'Lights kalibrieren …': 'Calibrating lights …',
    'Referenzbild: {i} von {n} ({f})': 'Reference frame: {i} of {n} ({f})',
    'Referenzbild lösen …': 'Solving reference frame …',
    'Registrieren …': 'Registering …',
    'Stacken …': 'Stacking …',
    'WCS übertragen …': 'Copying WCS …',
    'Ergebnis: {f} ({t:.0f} s)': 'Result: {f} ({t:.0f} s)',
    'Der benötigte Ordner fehlt: {d}': 'The required folder is missing: {d}',
    '{d} braucht mindestens {n} Bilddatei(en).': '{d} needs at least {n} image file(s).',
    'Master nicht erstellt: {f}': 'Master not created: {f}',
    'Zu wenige kalibrierte Lights ({n}).': 'Too few calibrated lights ({n}).',
    'WARNUNG: Stack ohne WCS gespeichert (Referenzbild nicht gelöst).':
        'WARNING: stack saved without WCS (reference frame not solved).',
    'Trockenlauf: WCS-Übertragung übersprungen.': 'Dry run: WCS copy skipped.',
    'Stack nicht erstellt.': 'Stack not created.',
    'Kein DDDD-Objektivprofil mit Verzeichnung (.wcs) gewählt.': 'No DDDD lens profile with distortion (.wcs) chosen.',
    'Lösen des Referenzbilds fehlgeschlagen: {e}': 'Solving the reference frame failed: {e}',
    'Lösen des Referenzbilds fehlgeschlagen: keine gelöste Datei.': 'Solving the reference frame failed: no solved file.',
    'Lösen des Referenzbilds fehlgeschlagen: {f} fehlt.': 'Solving the reference frame failed: {f} is missing.',
    'WCS des Referenzbilds übertragen: {n} Schlüssel, SIP: {s}': 'WCS of the reference frame copied: {n} keys, SIP: {s}',
    'WARNUNG: WCS nicht übertragen – {e}': 'WARNING: WCS not copied – {e}',
    'Referenzbild nicht gelöst – Registrierung nicht gestartet. Anderes Referenzbild wählen oder ein '
    'DDDD-Objektivprofil verwenden.':
        'Reference frame not solved – registration not started. Choose another reference frame or use a DDDD '
        'lens profile.',
    'WARNUNG: Referenzbild nicht gelöst – Registrierung mit dem Objektivprofil, Stack ohne WCS.':
        'WARNING: reference frame not solved – registering with the lens profile, stack without WCS.',
    '{f} ist nicht gelöst (keine WCS).': '{f} is not solved (no WCS).',
    'ROWORDER unterschiedlich – wurde der Stack gespiegelt?': 'ROWORDER differs – was the stack mirrored?',
    'Größe passt nicht ({k}: Referenz {a}, Ziel {b}). Framing, Crop oder Drizzle haben die Geometrie verändert.':
        'Size mismatch ({k}: reference {a}, target {b}). Framing, crop or drizzle changed the geometry.',
    'Pixelgröße (µm, 0 = auto)': 'Pixel size (µm, 0 = auto)',
    'Nur zum Überschreiben. 0 = automatisch: DDDD-Profil, sonst EXIF, sonst FITS-Kopf des kalibrierten '
    'Referenzbilds.':
        'Override only. 0 = automatic: DDDD profile, else EXIF, else the FITS header of the calibrated reference '
        'frame.',
    'Nur zum Überschreiben. 0 = automatisch: DDDD-Profil, sonst FITS-Kopf, sonst Sensorbreite der Kamera geteilt '
    'durch die Bildbreite des kalibrierten Referenzbilds. Ohne Maßstab wird blind über alle Maßstäbe gelöst '
    '(langsamer).':
        "Override only. 0 = automatic: DDDD profile, else the FITS header, else the camera's sensor width divided "
        'by the width of the calibrated reference frame. Without a scale the solve runs blind over all scales '
        '(slower).',
    '{n} Lights · automatisch: {s}': '{n} lights · automatic: {s}',
    'Pixelgröße folgt beim Lauf aus dem kalibrierten Bild': 'pixel size follows from the calibrated frame during the run',
    'Brennweite unbekannt': 'focal length unknown',
    'Pixelgröße unbekannt': 'pixel size unknown',
    'manuell': 'manual',
    'Sensorbreite': 'sensor width',
    'Kleinbild-Äquivalent': '35 mm equivalent',
    'Maßstab: {d}': 'Scale: {d}',
    'Maßstab unbekannt – Referenzbild wird blind über alle Maßstäbe gelöst (langsamer).':
        'Scale unknown – the reference frame is solved blind over all scales (slower).',
    'Neuer Versuch blind über alle Maßstäbe (langsamer) …': 'Retrying blind over all scales (slower) …',
    # SSSS step tabs, shower filter, radiant check (change ssss-workflow-steps)
    '1 Eingang': '1 Input', '2 Erkennung': '2 Detection', '3 Prüfung': '3 Review',
    '4 Meteor-Master': '4 Meteor master', '5 Kontrolle': '5 Check',
    'Weiter: Eingang wählen oder ein Projekt öffnen, dann „2 Erkennung“.':
        'Next: choose the input or open a project, then "2 Detection".',
    'Nach der Erkennung geht es mit „3 Prüfung“ weiter.': 'After the detection continue with "3 Review".',
    'Ein registrierter Master öffnet danach „5 Kontrolle“ mit der Radiant-Prüfung.':
        'A registered master then opens "5 Check" with the radiant check.',
    'einen Eingangsordner': 'an input folder',
    'eine Erkennung oder ein geöffnetes Projekt': 'a detection or an opened project',
    'einen registrierten Meteor-Master': 'a registered meteor master',
    '„{t}“ braucht {n}.': '"{t}" needs {n}.',
    'Nur angewählte Spuren, deren Großkreis höchstens um die Radiant-Toleranz am Radianten des Stroms '
    'vorbeigeht und die vom Radianten weg zeigen, kommen in den Master. Deine Auswahl bleibt '
    'unverändert. Spuren ohne Himmelsausrichtung (kein WCS) bleiben draußen. Der gefilterte Master '
    'bekommt den Stromnamen im Dateinamen und überschreibt den vollständigen nicht.':
        'Only selected trails whose great circle passes the shower radiant within the radiant tolerance and '
        'that point away from the radiant go into the master. Your selection stays unchanged. Trails without '
        'sky alignment (no WCS) are left out. The filtered master gets the shower name in its file name and '
        'does not overwrite the full one.',
    'Wie genau die verlängerte Spur (Großkreis) am Radianten vorbeigehen darf.':
        'How closely the extended trail (great circle) must pass the radiant.',
    'Modus': 'Mode', 'Objektiv': 'Lens',
    'Meteorstrom für die Radiant-Zuordnung und den Strom-Filter.':
        'Meteor shower for the radiant assignment and the shower filter.',
    'Spuren am Radianten ausrichten': 'Align trails with the radiant',
    'Maximaler Drehwinkel (°)': 'Maximum rotation (°)',
    'Nur registriert. Bei größerer Abweichung bleibt die Spur unverändert.':
        'Registered only. Trails beyond the limit remain unchanged.',
    'Bitte einen Drehwinkel von 0 bis 90° eingeben.': 'Enter a rotation angle from 0 to 90°.',
    'Nur Spuren des Stroms': 'Shower trails only',
    'Spuren abseits des Radianten (Doppelklick: in der Prüfung zeigen)':
        'Trails off the radiant (double-click: show in the review)',
    'gelöst': 'solved', 'abgeleitet': 'derived',
    'Keine Radiant-Kontrolle zu diesem Master – bitte den registrierten Master neu erstellen.':
        'No radiant check for this master – please build the registered master again.',
    '{n} Spuren im Master, davon {m} im Strom {s} (Großkreis ≤ {tol:g}° am Radianten), {o} abseits.':
        '{n} trails in the master, {m} of them in the shower {s} (great circle ≤ {tol:g}° from the radiant), '
        '{o} off the radiant.',
    'Mittlerer Abstand (Median) der Stromspuren: {d} – Bilder mit eigenem Plate-Solve {ds} ({ns}), Bilder mit '
    'abgeleitetem WCS {dd} ({nd}).':
        'Median distance of the shower trails: {d} – frames with their own plate solve {ds} ({ns}), frames with '
        'derived WCS {dd} ({nd}).',
    'Gelöste und abgeleitete Bilder stimmen überein: Spuren abseits des Radianten kommen nicht von der '
    'Ausrichtung, sondern sind sporadische Meteore oder andere Ströme.':
        'Solved and derived frames agree: trails off the radiant do not come from the registration; they are '
        'sporadic meteors or other showers.',
    'Gelöste und abgeleitete Bilder weichen voneinander ab – die Ausrichtung der abgeleiteten Bilder prüfen.':
        'Solved and derived frames differ – check the alignment of the derived frames.',
    'Der Radiant liegt außerhalb des Bildes.': 'The radiant lies outside the image.',
    'Grün = Strom, rot = abseits; dünne Linien = Rückverlängerung entlang des Großkreises.':
        'Green = shower, red = off the radiant; thin lines = backward extension along the great circle.',
    'Noch keine Radiant-Kontrolle – sie entsteht mit dem registrierten Master.':
        'No radiant check yet – it is created with the registered master.',
    'Strom-Filter {s} (≤ {tol:g}°): {k} Spuren im Master, {o} abseits des Radianten, {n} ohne WCS – die Auswahl '
    'bleibt unverändert':
        'Shower filter {s} (≤ {tol:g}°): {k} trails in the master, {o} off the radiant, {n} without WCS – the '
        'selection stays unchanged',
    'Der Strom-Filter braucht die Himmelsausrichtung: zuerst einen registrierten Master erstellen oder ein '
    'gelöstes Bild angeben.':
        'The shower filter needs the sky alignment: build a registered master first or give a solved image.',
    'Radiant-Kontrolle nicht erstellt: {e}': 'Radiant check not created: {e}',
    'Radiant-Kontrolle: {m} von {n} Spuren im Strom, {o} abseits -> {f}':
        'Radiant check: {m} of {n} trails in the shower, {o} off the radiant -> {f}',
    'Dateiname': 'File name',
    '{f} gibt es schon. Überschreiben?': '{f} already exists. Overwrite?',
    'Dateiname des Meteor-Masters ohne Endung. Leer = automatisch: <Projekt>_meteor_master_<Modus>, mit '
    'Strom-Filter zusätzlich der Stromname. Gespeichert werden .fit und .tif, beim registrierten Master auch die '
    'Radiant-Kontrolle mit demselben Namen. Ein vorhandener Master mit diesem Namen wird erst nach Rückfrage '
    'überschrieben.':
        'File name of the meteor master without extension. Empty = automatic: <project>_meteor_master_<mode>, '
        'with the shower filter also the shower name. .fit and .tif are written, for the registered master also '
        'the radiant check with the same name. An existing master with this name is only overwritten after '
        'asking.',
    'Format': 'Format',
    'Wird gespeichert als: {f}': 'Saved as: {f}',
    'TIF-Bittiefe': 'TIF bit depth',
    'TIF ({d} Bit): {f}': 'TIF ({d} bit): {f}',
    'Dateiformat des Meteor-Masters. FIT behält beim registrierten Master die Himmelskoordinaten (WCS). TIF '
    'schreibt SSSS selbst, auch ohne Siril, oberste Bildzeile zuerst wie in Siril. Bei „TIF“ bleibt kein FIT im '
    'Ausgabeordner.':
        'File format of the meteor master. FIT keeps the sky coordinates (WCS) of the registered master. SSSS '
        'writes the TIF itself, also without Siril, top row first as in Siril. With "TIF" no FIT is left in the '
        'output folder.',
    'Bittiefe des TIF. 16 Bit: Werte linear auf 0–65535, öffnet jedes Programm. 32 Bit (Float): die vollen '
    'linearen Werte des Masters, nicht jedes Programm kommt damit gut zurecht.':
        'Bit depth of the TIF. 16 bit: values linear in 0–65535, opens in every program. 32 bit (float): the full '
        'linear values of the master; not every program handles it well.',
    'Nach dem Strom-Filter {s} bleibt keine Spur übrig – kein Master geschrieben.':
        'No trail is left after the shower filter {s} – no master written.',
    'Vordergrund': 'Foreground',
    'behalten': 'keep',
    'abschneiden': 'clip',
    'Himmel füllen': 'fill sky',
    'Füllbilder': 'Fill frames',
    'Horizontabstand (°)': 'Horizon distance (°)',
    'Inhalt': 'Content',
    'Himmel mit Sternschnuppen': 'Sky with meteors',
    'Nur Sternschnuppen (schwarz)': 'Meteors only (black)',
    'Beides': 'Both',
    'TIF gestreckt': 'TIF stretch',
    'linear': 'linear',
    'asinh (für gestreckte Bilder)': 'asinh (for stretched images)',
    ' – asinh-gestreckt': ' – asinh stretched',
    'Nur registrierter Master. Himmel mit Sternschnuppen: wie bisher. Nur Sternschnuppen: eine Datei '
    '<Name>_meteors mit den Sternschnuppen auf exakt schwarzem Hintergrund, ohne Himmel und Sterne, mit '
    'dem WCS des Referenzbilds. Zum Einbinden in ein anderes Bild mit „Negativ multiplizieren“ (Screen) '
    'oder „Addieren“, oder über den WCS registrieren. Der Übergang zum Schwarz ist weich, ohne Kante. '
    'Beides: beide Dateien aus demselben Lauf.':
        'Registered master only. Sky with meteors: as before. Meteors only: a file <name>_meteors with the '
        'meteors on an exactly black background, without sky and stars, with the WCS of the reference frame. To '
        'put it into another image with "Screen" or "Add", or register it by its WCS. The transition to black '
        'is soft, without an edge. Both: both files from the same run.',
    'Nur für das TIF von „Nur Sternschnuppen“. linear: die Werte wie im FIT, passend zu einem noch '
    'linearen Bild. asinh: gestreckt, zum Einblenden in ein schon gestrecktes Bild; Schwarz bleibt exakt '
    'schwarz, ohne Schwarzpunkt. Das FIT bleibt immer linear.':
        'Only for the TIF of "Meteors only". linear: the values as in the FIT, for an image that is still '
        'linear. asinh: stretched, for blending into an image that is already stretched; black stays exactly '
        'black, no black point. The FIT always stays linear.',
    ' – mit Alphakanal': ' – with alpha channel',
    'Himmel füllen: Plate-Solve „nur Trefferbilder“ – gefüllt wird nur aus Trefferbildern':
        'Fill sky: plate solve "hit frames only" – the sky is filled from hit frames only',
    'Nur registrierter Master. Spuren aus anderen Uhrzeiten können auf dem Vordergrund des Referenzbilds '
    'landen, weil sich der Himmel dreht. behalten: wie bisher. abschneiden: Spuren verschwinden hinter dem '
    'Vordergrund (Einzelbild). Himmel füllen: der Himmel hinter dem Vordergrund kommt aus anderen Bildern der '
    'Nacht, der Vordergrund wird durchsichtig; dazu eine Himmelsmaske (PNG) und ein TIF mit Alphakanal '
    '(Panorama, FFFF-Kacheln). Die automatische Maske liegt in meteors/sky/sky_mask_auto.png; eine '
    'korrigierte Kopie als sky_mask.png hat Vorrang.':
        'Registered master only. Trails from other times can land on the foreground of the reference frame '
        'because the sky turns. keep: as before. clip: trails disappear behind the foreground (single image). '
        'fill sky: the sky behind the foreground comes from other frames of the night and the foreground becomes '
        'transparent; with a sky mask (PNG) and a TIF with alpha channel (panorama, FFFF facets). The automatic '
        'mask is stored in meteors/sky/sky_mask_auto.png; a corrected copy saved as sky_mask.png takes '
        'precedence.',
    'Anzahl der Bilder, aus denen der Himmel hinter dem Vordergrund gefüllt wird (2–12), verteilt über die '
    'Nacht, Anfang und Ende zuerst. Mehr Bilder füllen mehr, dauern aber länger.':
        'Number of frames the sky behind the foreground is filled from (2–12), spread over the night, start and '
        'end first. More frames fill more but take longer.',
    'Füllbilder liefern nur Himmel, der mindestens so weit über ihrem eigenen Horizont liegt. Darunter '
    'verschieben Refraktion und Dunst die Sterne, und die Nähte passen schlechter.':
        'Fill frames only give sky at least this far above their own horizon. Below that, refraction and haze '
        'shift the stars and the seams fit worse.',
    'Kacheln': 'Facets',
    'Kacheln für das Panorama (FFFF)': 'Facets for the panorama (FFFF)',
    'Brennweite (mm)': 'Focal length (mm)',
    'Kacheln nicht erstellt: {e}': 'Facets not created: {e}',
    'Nur registrierter Master. Zerlegt den Master nach dem Erstellen mit FFFF in gerade (rektilineare) '
    'Kacheln für Hugin oder PTGui, jede mit eigenem Himmels-WCS aus dem Master (kein neuer Plate-Solve). '
    'Die Kacheln liegen in meteors/facets/. Bei „Himmel füllen“ bekommt jede Kachel die Himmelsmaske als '
    'Alphakanal; Kacheln nur mit Vordergrund entfallen.':
        'Registered master only. After it is created, FFFF splits the master into straight (rectilinear) facets '
        'for Hugin or PTGui, each with its own sky WCS from the master (no new plate solve). The facets are '
        'stored in meteors/facets/. With "fill sky" every facet gets the sky mask as alpha channel; facets with '
        'foreground only are left out.',
    'Bildwinkel der Kacheln als Kleinbild-Brennweite, passend zu den anderen Bildern des Panoramas. '
    'Vorgaben 14–50 mm oder ein eigener Wert. Die Kachelgröße folgt aus dem Maßstab in der Mitte des '
    'Masters, die Kacheln überlappen etwa 25 %.':
        'Field of view of the facets as full-frame focal length, to match the other frames of the panorama. '
        'Presets 14–50 mm or your own value. The facet size follows from the scale at the centre of the master; '
        'the facets overlap by about 25 %.',
    # FFFF – Fisheye Facet Flattening Facility
    'Eingang und Ausgabe':
        'Input and output',
    'Bild oder Ordner':
        'Image or folder',
    'Datei …':
        'File …',
    'Ordner …':
        'Folder …',
    'Ausgabeordner':
        'Output folder',
    'automatisch (DDDD-Profil, sonst gemessen)':
        'automatic (DDDD profile, else measured)',
    'äquidistant (genähert)':
        'equidistant (approximate)',
    'Layout':
        'Layout',
    'Raster aus Brennweite (mm)':
        'Grid from focal length (mm)',
    'Raster':
        'Grid',
    'Laden …':
        'Load …',
    'Speichern …':
        'Save …',
    'Kennung':
        'Id',
    'Breite':
        'Width',
    'Höhe':
        'Height',
    'Bildwinkel °':
        'Field of view °',
    'Gieren °':
        'Yaw °',
    'Nicken °':
        'Pitch °',
    'Rollen °':
        'Roll °',
    'Zerlegen':
        'Split',
    'TIF 16 Bit':
        'TIF 16 bit',
    'FITS':
        'FITS',
    'bikubisch':
        'bicubic',
    'bilinear':
        'bilinear',
    'Probelauf':
        'Dry run',
    'Fortsetzen':
        'Resume',
    'Vorschau':
        'Preview',
    'Bitte ein Bild oder einen Ordner wählen.':
        'Please choose an image or a folder.',
    'Keine Bilder in {p}':
        'No images in {p}',
    'Modell: {d} – {w}×{h} px':
        'Model: {d} – {w}×{h} px',
    'Breite und Höhe müssen ganze Zahlen sein, die Winkel Zahlen.':
        'Width and height must be whole numbers, the angles numbers.',
    'Raster {f:g} mm ≙ {h:.1f}° × {v:.1f}°: {n} Kacheln':
        'Grid {f:g} mm ≙ {h:.1f}° × {v:.1f}°: {n} facets',
    'Layout gespeichert: {p}':
        'Layout saved: {p}',
    'Abdeckung: {z:.0%} ohne Kachel, {o:.0%} einfach, {m:.0%} mehrfach':
        'Coverage: {z:.0%} without facet, {o:.0%} single, {m:.0%} multiple',
    ' – Objektivmodell genähert':
        ' – approximate lens model',
    'Bitte einen Ausgabeordner wählen.':
        'Please choose an output folder.',
    'Fertig: {o} geschrieben, {s} übersprungen, {f} fehlgeschlagen':
        'Done: {o} written, {s} skipped, {f} failed',
    ' – abgebrochen':
        ' – cancelled',
    'Zerlegen …':
        'Splitting …',
    'Objektivmodell für die Umrechnung Fisheye -> Kachel. Automatisch: ein passendes DDDD-Profil, sonst die von SSSS gemessene Objektivform (ZPN), sonst äquidistant. Ohne DDDD-Profil sind die Kachelränder nur genähert gerade (Ausgabe „approximate“).':
        'Lens model for the fisheye -> facet mapping. Automatic: a matching DDDD profile, else the lens shape measured by SSSS (ZPN), else equidistant. Without a DDDD profile the facet borders are only approximately straight (output "approximate").',
    'Raster aus Kacheln mit dem Bildwinkel dieser Kleinbild-Brennweite, 3:2, etwa 25 % Überlappung, Kachelgröße aus dem Maßstab in der Bildmitte.':
        'Grid of facets with the field of view of this full-frame focal length, 3:2, about 25 % overlap, facet size from the scale at the image centre.',
    'FFFF zerlegt Fisheye-Aufnahmen in gerade (rektilineare) Kacheln.\n1. Bild oder Ordner wählen (FITS, TIF, PNG, JPEG) und einen Ausgabeordner.\n2. Objektivmodell wählen. Mit einem DDDD-Profil sind die Kacheln exakt, sonst genähert.\n3. Layout: Sobald ein Bild gewählt ist, entsteht ein Raster aus der eingestellten Brennweite, Lücken werden gefüllt. Es passt sich an Bild, Objektiv und Brennweite an, bis du es bearbeitest oder ein Layout lädst. „Lücken füllen“ ergänzt jedes Layout. Kacheln in der Tabelle bearbeiten: Gieren dreht nach rechts, Nicken nach oben, Rollen im Uhrzeigersinn.\n4. Die Vorschau zeigt die echten Kachelränder auf dem Bild und folgt jeder Änderung von selbst; rot = von keiner Kachel erfasst, blau = mehrfach. Die in der Tabelle gewählte Kachel ist hervorgehoben; ein Klick ins Bild wählt die Kachel dort (erneut klicken wechselt zur nächsten).\n5. „Zerlegen“ schreibt je Kachel einen Ordner mit zeitlich nummerierten Dateien (als Siril-Sequenz nutzbar), eine Maske, das Layout und ein Manifest. „Fortsetzen“ überspringt fertige Dateien. Originale bleiben unverändert.':
        'FFFF splits fisheye images into straight (rectilinear) facets.\n1. Choose an image or a folder (FITS, TIF, PNG, JPEG) and an output folder.\n2. Choose the lens model. With a DDDD profile the facets are exact, otherwise approximate.\n3. Layout: as soon as an image is chosen, a grid from the chosen focal length is created and its gaps are filled. It follows image, lens and focal length until you edit it or load a layout. "Fill gaps" extends any layout. Edit facets in the table: yaw turns right, pitch up, roll clockwise.\n4. The preview shows the real facet borders on the image and follows every change by itself; red = covered by no facet, blue = covered more than once. The facet chosen in the table is highlighted; a click into the image selects the facet there (click again for the next one).\n5. "Split" writes one folder per facet with files numbered by time (usable as a Siril sequence), a mask, the layout and a manifest. "Resume" skips finished files. Originals stay unchanged.',
    'Modell: {w}×{h} px': 'Model: {w}×{h} px',
    'Lücken füllen': 'Fill gaps',
    ', davon {e} für Lücken': ', {e} of them for gaps',
    'Lücken gefüllt: {e} Kachel(n) hinzugefügt': 'Gaps filled: {e} facet(s) added',
    'Keine Lücke, die eine weitere Kachel lohnt': 'No gap worth another facet',
    'Fügt Kacheln dort hinzu, wo das Layout Teile des Bildes nicht erfasst, jeweils auf die größte Lücke ausgerichtet, bis weniger als 1 % offen ist.':
        'Adds facets where the layout leaves parts of the image uncovered, each aimed at the largest gap, until less than 1 % is open.',
    'Klick wählt die Kachel an dieser Stelle; erneut klicken wechselt zur nächsten Kachel dort.':
        'A click selects the facet at this spot; click again for the next facet there.',
}


# PPPP processing messages
EN.update({
    'GHS Luminanz: {n} Stufen': 'Luminance GHS: {n} stages',
    'Ungültige RGB-Daten in {path}': 'Invalid RGB data in {path}',
    'FEHLER: {error}': 'ERROR: {error}',
    'Kontroll-Solve': 'Verification solve',
    '  Kontrolle Bild {a}: Abweichung zum Profil im Himmel max {b:.2f} px, RMS {c:.2f} px – {d}': '  Frame {a}: maximum sky deviation from profile {b:.2f} px, RMS {c:.2f} px – {d}',
    '{a} Bilder konvertiert': 'Converted {a} images',
    '  siril> set_bgsamples ({a} Punkte)': '  siril> set_bgsamples ({a} points)',
    '{a}: kein Stack vorhanden – bitte ab {b} ausführen': '{a}: no stack available – run from {b}',
    'gestackt': 'stacked',
    '  Himmelsmaske ({a}): {b:.0%} Himmel, {c} Stützpunkte': '  Sky mask ({a}): {b:.0%} sky, {c} samples',
    'Farbkalibrierung (SPCC)': 'Color calibration (SPCC)',
    'Sterne getrennt (StarNet)': 'Stars separated (StarNet)',
    '  {a}: Bildmitte gelöst ({b:.1f}″/px)': '  {a}: image center solved ({b:.1f}″/px)',
    '{a}: Ergebnis von {b} unvollständig – bitte ab {c} neu ausführen': '{a}: incomplete result for {b} – restart from {c}',
    '{a} · 100: Ordner {b}: {c} Bilder ({d}) – {e}': '{a} · 100: Folder {b}: {c} images ({d}) – {e}',
    'konvertiert {a}': 'converted {a}',
    '{a} Ordner zusammengeführt': 'merged {a} folders',
    '{a}: Objektivprofil {b} nicht gefunden': '{a}: lens profile {b} not found',
    'Transformationen (bestes Referenzbild)': 'Transformations (best reference frame)',
    'registrierte Bilder ausgegeben': 'registered images written',
    'registriert': 'registered',
    'Hintergrund (GraXpert)': 'Background (GraXpert)',
    'Hintergrund ({a}{b})': 'Background ({a}{b})',
    '  Farbfaktoren von {a} übernommen: ': '  Applied color factors from {a}: ',
    '  Hinweis: kein SPCC-Sensor bei der Kamera eingetragen – Siril nutzt seine Voreinstellung': '  No camera SPCC sensor specified – using the Siril default',
    '  Farbfaktoren (für Vordergrund): ': '  Color factors (for foreground): ',
    '  {a} gelöscht ({b:.1f} GB frei)': '  {a} deleted ({b:.1f} GB freed)',
    '  {a}: nicht konvertiert': '  {a}: not converted',
    '{a} gelöst': '{a} solved',
    '  {a}: Bildmitte nicht gelöst – übersprungen': '  {a}: image center not solved – skipped',
    'kalibriert {a}': 'calibrated {a}',
    '  „Bestes Bild“ lieferte keine Bilder – Rückfall auf das mittlere Bild': '  No images from best frame selection – using middle frame',
    '  Hinweis: GraXpert nutzt keine Himmelsmaske – bei Vordergrund im Bild Ergebnis prüfen': '  GraXpert uses no sky mask – check the result if the frame contains foreground',
    '{a}: Farbfaktoren fehlen – zuerst {b} für das passende Himmel-Panel ausführen': '{a}: missing color factors – first run {b} for the matching sky panel',
    '  {a}: Solving fehlgeschlagen ({b})': '  {a}: solve failed ({b})',
    '  Objektivform: c3 = {a:.3f}': '  Lens model: c3 = {a:.3f}',
    '  {a}: entwickelte TIFFs – Kalibrierung übersprungen': '  {a}: developed TIFFs – skipped calibration',
    '  Stützpunkte setzen nicht möglich ({a}) – Siril wählt sie selbst': '  Could not set samples ({a}) – Siril will select them',
    ' mit {name}': ' with {name}',
    ' (CFA für Drizzle)': ' (CFA for drizzle)',
    'Polynom {degree}': 'Polynomial {degree}',
    ', nur Himmel': ', sky only',
    'ZU GROSS (Fokus/Profil prüfen)': 'TOO LARGE (check focus/profile)',
    ' (Vordergrund)': ' (foreground)',
    'Hugin-Projekt: {a}': 'Hugin project: {a}',
    'Keine exportierten Panels für das Panorama gefunden.': 'No exported panels found for panorama.',
    '{a} Kontrollpunkte -> {b}': '{a} control points -> {b}',
    '{a}: Export fehlt – nicht im Panorama': '{a}: no export – excluded from panorama',
    '{a}: kein TIFF exportiert – nicht im Panorama': '{a}: no TIFF export – excluded from panorama',
    'Kontrollpunkte: {a}': 'Control points: {a}',
    '{a}: kein WCS ({b}) – Startposition 0/0/0': '{a}: no WCS ({b}) – initial position 0/0/0',
    '{a}: Fisheye-Profil – keine Hugin-Objektivparameter (Fisheye in Hugin folgt mit Stufe 2)': '{a}: fisheye profile – no Hugin lens parameters',
    '  Maske nicht geschrieben: {a}': '  Mask not written: {a}',
    '{a}: kein Profil – Objektivparameter in Hugin optimieren': '{a}: no profile – optimize lens parameters in Hugin',
    '  {a} Bilder -> {b} ({c})': '  {a} images -> {b} ({c})',
    '  {a}: {b} Bilder ({c})': '  {a}: {b} images ({c})',
    '  {a}: Solve fehlgeschlagen ({b})': '  {a}: solve failed ({b})',
    'FEHLER': 'ERROR',
    'WARNUNG': 'WARNING',
    'Sicherung: {path}': 'Backup: {path}',
    'Migration Schema {old} -> {new}': 'Migrating schema {old} -> {new}',
    'Kopie': 'Copy',
    'doppelte Panel-ID': 'duplicate panel ID',
    'kein Ordner mit Lights': 'no light frame folder',
    'Ordner fehlt: {value}': 'missing folder: {value}',
    'keine Bilder in {value}': 'no images in {value}',
    'Kalibriersatz unbekannt: {value}': 'unknown calibration set: {value}',
    'Kalibrierung auf entwickelten TIFFs wird übersprungen': 'skipping calibration of developed TIFFs',
    'NEF und TIFF in einem Panel gemischt': 'mixed NEF and TIFF in one panel',
    'kein Objektivprofil gewählt': 'no lens profile selected',
    'Rotkanal aus entwickeltem TIFF (Weißabgleich, Gamma)': 'red channel from developed TIFF (white balance, gamma)',
    'Profil nicht gefunden: {value}': 'profile not found: {value}',
    'kein passendes Himmel-Panel für die Farbfaktoren – Farbe wird übersprungen': 'no matching sky panel for color factors – skipping color',
    'Hintergrund-Satz „{value}“ fehlt – Standard wird verwendet': 'missing background preset “{value}” – using default',
    'Drizzle braucht RAW-Daten (CFA) – bei TIFF ohne Drizzle': 'drizzle requires RAW (CFA) – disabled for TIFF',
    'kein manuelles Referenzbild – mittleres Bild wird verwendet': 'no manual reference frame – using middle frame',
})
