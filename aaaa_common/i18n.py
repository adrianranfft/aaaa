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
    if _installed:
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
    "Neu messen": "Measure again", "Ordner öffnen": "Open folder", "Aus Liste entfernen": "Remove from list",
    "Profil löschen": "Delete profile", "● vorhanden": "● available", "◐ unsicher": "◐ uncertain",
    "✕ Größe passt nicht": "✕ size mismatch", "○ fehlt": "○ missing", "Stufe 2 (Fisheye)": "Stage 2 (fisheye)",
    "  (nicht in Liste)": "  (not in list)", "keine Einträge": "no entries",
    "{ok} von {n} vorhanden": "{ok} of {n} available", "{cid} (nicht in Ausrüstung)": "{cid} (not in equipment)",
    "Noch keine Kamera erfasst – Reiter „Ausrüstung“": "No camera yet – see “Equipment” tab",
    "Je Kamera stehen hier die Kombinationen aus Objektiv und Filter, die du brauchst, plus alle vorhandenen "
    "Profile.\n\n● vorhanden: Profil passt (Datum, Restfehler).\n◐ unsicher: Sterne decken das Bild nicht ganz ab "
    "– mit weiteren Bildern neu messen.\n✕ Größe passt nicht: Profil-Bildgröße ≠ Kamera (z. B. Crop-Modus, "
    "Lightroom-TIFF).\n○ fehlt: gewünscht, aber noch nicht gemessen.\nStufe 2: Fisheye-Objektive folgen später."
    "\n\nNeue Kombination: „+ Kombination“. Nicht mehr benötigt: „Aus Liste entfernen“.":
        "For each camera, this lists the lens and filter combinations you need plus all existing profiles.\n\n"
        "● available: profile fits (date, residual).\n◐ uncertain: stars do not cover the whole image – measure "
        "again with more frames.\n✕ size mismatch: profile image size ≠ camera (e.g. crop mode, Lightroom TIFF).\n"
        "○ missing: wanted but not measured yet.\nStage 2: fisheye lenses will follow later.\n\nNew combination: "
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
    "Typ (rectilinear/fisheye)": "Type (rectilinear/fisheye)", "rectilinear = normales Weitwinkel":
        "rectilinear = normal wide angle", "Kennung aus den Bilddaten": "Identifier from the image data",
    "z. B. Hα 12 nm": "e.g. Hα 12 nm", "ohne Filter": "no filter",
    "1  Kombination": "1  Combination", "2  Bilder": "2  Images", "3  Ergebnis": "3  Result", "Modell": "Model",
    "SIP-Ordnung": "SIP order", "Katalog bis Mag": "Catalogue to mag", "+ Bilder …": "+ Images …",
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
    'Auswahl an/aus': 'Toggle selection',
    'Autocrop': 'Autocrop',
    'Automatischer Import': 'Automatic import',
    'Automatischer Import …': 'Automatic import …',
    'Bild': 'Frame',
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
    'Gefunden: {m} Meteore, {s} Satelliten, {f} Flugzeuge, {u} unsicher': 'Found: {m} meteors, {s} satellites, {f} aircraft, {u} uncertain',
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
    'Hugin-Projekt erzeugen': 'Create Hugin project',
    'Katalog': 'Catalogue',
    'Klasse': 'Class',
    'Klasse ändern:': 'Change class:',
    'Leoniden': 'Leonids',
    'Lesen': 'Read',
    'Lyriden': 'Lyrids',
    'Länge px': 'Length px',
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
    'SSSS – Meteore: Erkennung und Meteor-Master': 'SSSS – meteors: detection and meteor master',
    'SSSS …': 'SSSS …',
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
    'Projekt öffnen …': 'Open project …',
    'Projektion': 'Projection',
    'Quadrantiden': 'Quadrantids',
    'RBF': 'RBF',
    'Radiant °': 'Radiant °',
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
    'PPPP-Panel': 'PPPP panel',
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
    'Registrierte Bilder fehlen – erzeuge {s}': 'Registered frames missing – creating {s}',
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
    'Vorab konvertieren': 'Convert ahead',
    'Siril wandelt den nächsten Batch schon um, während der aktuelle ausgewertet wird. Schneller, braucht aber '
    'doppelt so viel Platz auf der Festplatte (zwei Batches gleichzeitig).':
        'Siril already converts the next batch while the current one is analysed. Faster, but needs twice the '
        'disk space (two batches at a time).',
    # SSSS review (overlay, keys, help)
    'Hilfe': 'Help',
    'SSSS – Hilfe': 'SSSS – Help',
    'Nach Auswahl weiter': 'Advance after selecting',
    'Nach X, P oder U springt die Liste zur nächsten Spur.': 'After X, P or U the list moves to the next trail.',
    '↑↓ Spur · ←→ Bild · X / Leertaste an/aus · Shift+X ganzes Bild · P an · U aus · + − 0 Zoom · F1 Hilfe':
        '↑↓ trail · ←→ frame · X / Space on/off · Shift+X whole frame · P on · U off · + − 0 zoom · F1 help',
    'Spur(en)': 'trail(s)',
    'quer durchs Bild': 'across the frame',
    'periodische Helligkeit (Blinklicht)': 'periodic brightness (flashing light)',
    'Keine Gesamtvorschau für dieses Bild': 'No full-frame preview for this frame',
    'Keine Gesamtvorschau: {e}': 'No full-frame preview: {e}',
    'meteor_frames nicht aktualisiert: {e}': 'meteor_frames not updated: {e}',
    """Ablauf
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
verändert oder gelöscht.""": """Workflow
1. Choose the input: PPPP panel, folder with registered FITS or folder with RAW files.
2. Start "Detect". SSSS looks for trails in the difference image (frame − reference) and classifies them.
3. Go through the list and select or deselect hits. Top right shows the cutout around the trail, bottom right \
the whole frame with all trails marked in red.
4. "Build meteor master" combines the selected trails into one image.

Keys (list or full frame focused)
↑ / ↓        previous / next trail
← / →        first trail of the previous / next frame with hits
X, Space     toggle the trail
Shift+X      toggle all trails of the frame
P / U        select / deselect the trail
+ / − / 0    zoom the full frame in / out / fit
F1 or ?      this help · Esc closes it
The mouse wheel zooms the full frame, dragging pans it. When zoomed in far, the cutouts are shown at full \
resolution.
"Advance after selecting": after X, P or U the list moves to the next trail.

Full frame
Bright red = active trail, dark red = other selected trails, dashed = deselected.

Classes
Meteor: single trail, not across the whole frame – preselected.
Satellite: the same trail also in the neighbouring frame (or two frames on) or across the frame.
Aircraft: dashed or with periodic brightness (flashing light).
uncertain: both ends at the image border.
SSSS never drops a trail because of its class; only the preselection depends on it.

Column "Master"
☑ = the trail goes into the meteor master and its frame is placed in meteors/meteor_frames.

Folder meteor_frames
Holds links (or copies) of the frames with selected trails and follows the selection. SSSS only removes files \
there that it created itself and that are unchanged. Your own files and the originals are never changed or \
deleted.""",
}
