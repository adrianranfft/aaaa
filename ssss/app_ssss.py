"""
SSSS (Shooting Star Streak Scanner), standalone meteor tool: find meteors in the registered images of a panel, classify them,
select them and combine them into one meteor master per panel (registered form).
Input: PPPP project (panel) or a folder with registered FITS.
"""

from __future__ import annotations

import glob
import math
import os
from aaaa_common import desktop
if desktop.qt:
    from aaaa_common import qt_controls as tk
    from ssss.table_columns import TableColumns
else:
    import tkinter as tk
if desktop.qt:
    from aaaa_common.qt_controls import ttk, filedialog, messagebox
else:
    from tkinter import ttk, filedialog, messagebox

import numpy as np

from aaaa_common import ui_common as U
from aaaa_common import i18n
from ssss import fp_filters as F
from ssss import meteors as M
from aaaa_common.i18n import _, LANGUAGES
from aaaa_common.imgops import is_dummy, read_fits, write_fits
from ssss import project as SP
from ssss import review_tabs as RT

TITLE = "SSSS – Shooting Star Streak Scanner"   # four letters + meaning (.claude/rules/tool-naming.md)
SKY_MASK_SUFFIX = "_himmelsmaske.png"   # = ssss.sky_fill.MASK_SUFFIX
LAYER_SUFFIX = "_meteors"               # meteor-only file, = ssss.sky_master.meteor_layer_path
FRAMES_DIR = "meteor_frames"       # frames with selected meteors (hard links or copies), below meteors/
CLS_TXT = {"meteor": "Meteor", "satellit": "Satellit", "flugzeug": "Flugzeug", "unsicher": "unsicher",
           "artefakt": "Artefakt"}
def _measures_txt(t):
    """False-positive measures for the cutout caption (empty for older runs without them)."""
    x, parts = t.extra, []
    if x.get("contrast") is not None:
        parts.append(f"{_('Kontrast')} {x['contrast']:.2f}")
    if x.get("neg_ratio") is not None:
        parts.append(f"neg {x['neg_ratio']:.2f}")
    if x.get("static_frames"):
        parts.append(f"{_('gleiche Stelle')} {x['static_frames']}")
    return (" · " + " · ".join(parts)) if parts else ""


PFIELDS = [("sigma", "Schwelle (σ)", float, "Mindesthelligkeit der Spur im Differenzbild in Vielfachen des "
                                             "Rauschens. Kleiner = auch schwache Meteore, mehr Fehltreffer."),
           ("min_length", "Mindestlänge (px)", float, "Kürzere Spuren werden ignoriert."),
           ("min_elong", "Länge/Breite min.", float, "Wie länglich eine Spur sein muss (Sterne/Rauschen sind rund)."),
           ("star_level", "Sterne ausblenden ab (σ)", float, "Helle Sterne im Vergleichsbild werden ausgeblendet "
                                                            "(Reste der Registrierung).")]
RADIANT_FIELD = ("radiant_tol", "Radiant-Toleranz (°)", float, "Wie genau die verlängerte Spur (Großkreis) am "
                                                              "Radianten vorbeigehen darf.")
PFIELDS2 = [("width_factor", "Breitenfaktor (× FWHM)", float,
             "Maximale Spurbreite = 1 + Faktor × Stern-FWHM. Breitere Spuren (Wolken, Vordergrund, "
             "Registrierungsränder) werden verworfen. Die FWHM wird aus den Bildern gemessen."),
            ("max_width", "Max. Breite (px, 0 = auto)", float,
             "Feste maximale Spurbreite in Pixeln statt des Werts aus der FWHM. 0 = automatisch."),
            ("min_length_deg", "Mindestlänge (°, 0 = aus)", float,
             "Mindestlänge am Himmel in Grad. Braucht den Abbildungsmaßstab (Pixelgröße und Brennweite aus "
             "FITS-Header oder EXIF). 0 = die Mindestlänge in Pixeln gilt.")]
STEP_TITLES = ("1 Eingang", "2 Erkennung", "3 Prüfung", "4 Meteor-Master", "5 Kontrolle")
STEP_NEXT = ("Weiter: Eingang wählen oder ein Projekt öffnen, dann „2 Erkennung“.",
             "Nach der Erkennung geht es mit „3 Prüfung“ weiter.",
             "",
             "Ein registrierter Master öffnet danach „5 Kontrolle“ mit der Radiant-Prüfung.",
             "")
STEP_NEEDS = ("", "einen Eingangsordner", "eine Erkennung oder ein geöffnetes Projekt",
              "eine Erkennung oder ein geöffnetes Projekt", "einen registrierten Meteor-Master")
FILTER_TIP = ("Nur angewählte Spuren, deren Großkreis höchstens um die Radiant-Toleranz am Radianten des Stroms "
              "vorbeigeht und die vom Radianten weg zeigen, kommen in den Master. Deine Auswahl bleibt "
              "unverändert. Spuren ohne Himmelsausrichtung (kein WCS) bleiben draußen. Der gefilterte Master "
              "bekommt den Stromnamen im Dateinamen und überschreibt den vollständigen nicht.")
FMT_TXT = {"FIT + TIF": "both", "FIT": "fit", "TIF": "tif"}
DEPTH_TXT = {"16 Bit": 16, "32 Bit (Float)": 32}
FG_TXT = {"behalten": "keep", "abschneiden": "clip", "Himmel füllen": "fill"}
FG_TIP = ("Nur registrierter Master. Spuren aus anderen Uhrzeiten können auf dem Vordergrund des Referenzbilds "
          "landen, weil sich der Himmel dreht. behalten: wie bisher. abschneiden: Spuren verschwinden hinter dem "
          "Vordergrund (Einzelbild). Himmel füllen: der Himmel hinter dem Vordergrund kommt aus anderen Bildern der "
          "Nacht, der Vordergrund wird durchsichtig; dazu eine Himmelsmaske (PNG) und ein TIF mit Alphakanal "
          "(Panorama, FFFF-Kacheln). Die automatische Maske liegt in meteors/sky/sky_mask_auto.png; eine "
          "korrigierte Kopie als sky_mask.png hat Vorrang.")
CONTENT_TXT = {"Himmel mit Sternschnuppen": "composite", "Nur Sternschnuppen (schwarz)": "meteors", "Beides": "both"}
CONTENT_TIP = ("Nur registrierter Master. Himmel mit Sternschnuppen: wie bisher. Nur Sternschnuppen: eine Datei "
               "<Name>_meteors mit den Sternschnuppen auf exakt schwarzem Hintergrund, ohne Himmel und Sterne, mit "
               "dem WCS des Referenzbilds. Zum Einbinden in ein anderes Bild mit „Negativ multiplizieren“ (Screen) "
               "oder „Addieren“, oder über den WCS registrieren. Der Übergang zum Schwarz ist weich, ohne Kante. "
               "Beides: beide Dateien aus demselben Lauf.")
STRETCH_TXT = {"linear": "linear", "asinh (für gestreckte Bilder)": "asinh"}
STRETCH_TIP = ("Nur für das TIF von „Nur Sternschnuppen“. linear: die Werte wie im FIT, passend zu einem noch "
               "linearen Bild. asinh: gestreckt, zum Einblenden in ein schon gestrecktes Bild; Schwarz bleibt exakt "
               "schwarz, ohne Schwarzpunkt. Das FIT bleibt immer linear.")
FILL_N_TIP = ("Anzahl der Bilder, aus denen der Himmel hinter dem Vordergrund gefüllt wird (2–12), verteilt über die "
              "Nacht, Anfang und Ende zuerst. Mehr Bilder füllen mehr, dauern aber länger.")
FACET_TIP = ("Nur registrierter Master. Zerlegt den Master nach dem Erstellen mit FFFF in gerade (rektilineare) "
             "Kacheln für Hugin oder PTGui, jede mit eigenem Himmels-WCS aus dem Master (kein neuer Plate-Solve). "
             "Die Kacheln liegen in meteors/facets/. Bei „Himmel füllen“ bekommt jede Kachel die Himmelsmaske als "
             "Alphakanal; Kacheln nur mit Vordergrund entfallen.")
FOCAL_TIP = ("Bildwinkel der Kacheln als Kleinbild-Brennweite, passend zu den anderen Bildern des Panoramas. "
             "Vorgaben 14–50 mm oder ein eigener Wert. Die Kachelgröße folgt aus dem Maßstab in der Mitte des "
             "Masters, die Kacheln überlappen etwa 25 %.")
HORIZON_TIP = ("Füllbilder liefern nur Himmel, der mindestens so weit über ihrem eigenen Horizont liegt. Darunter "
               "verschieben Refraktion und Dunst die Sterne, und die Nähte passen schlechter.")
FMT_TIP = ("Dateiformat des Meteor-Masters. FIT behält beim registrierten Master die Himmelskoordinaten (WCS). "
           "TIF schreibt SSSS selbst, auch ohne Siril, oberste Bildzeile zuerst wie in Siril. Bei „TIF“ bleibt "
           "kein FIT im Ausgabeordner.")
DEPTH_TIP = ("Bittiefe des TIF. 16 Bit: Werte linear auf 0–65535, öffnet jedes Programm. 32 Bit (Float): die vollen "
             "linearen Werte des Masters, nicht jedes Programm kommt damit gut zurecht.")
MNAME_TIP = ("Dateiname des Meteor-Masters ohne Endung. Leer = automatisch: <Projekt>_meteor_master_<Modus>, "
             "mit Strom-Filter zusätzlich der Stromname. Gespeichert werden .fit und .tif, beim registrierten "
             "Master auch die Radiant-Kontrolle mit demselben Namen. Ein vorhandener Master mit diesem Namen "
             "wird erst nach Rückfrage überschrieben.")
PROJ_TXT = {"auto": "", "normal": "rectilinear", "Fisheye": "fisheye"}
STRICT_TIP = ("Wie streng SSSS Spuren als Fehltreffer aussortiert (Artefakte, Sternreste). Wirkt nur auf die "
              "Einordnung und Vorauswahl, nicht auf die Erkennung; aussortierte Spuren bleiben in ihren Reitern. "
              "Beim Umstellen wird ein geladenes Projekt sofort neu eingeordnet, ohne neue Erkennung; "
              "Bestätigungen, Ablehnungen und von Hand gesetzte Klassen bleiben.\n"
              "vorsichtig: weniger aussortiert, mehr Nachkontrolle.\n"
              "normal: Standard.\n"
              "streng: mehr aussortiert, Risiko, Sternschnuppen zu verlieren.\n"
              "Gemessen an zwei geprüften Nächten (Geminiden 13./14.12.2026, Nikon Z 7II), gegenüber dem "
              "ungefilterten Lauf: vorsichtig sortiert 147 + 48 Fehltreffer aus, 0 Meteore verloren, 34 + 41 "
              "Spuren mehr zu prüfen als normal; normal 188 + 49, 0 verloren; streng 207 + 89, 1 von 253 "
              "bestätigten Meteoren verloren.")
LENS_FOCAL_TIP = ("Brennweite des Objektivs für diesen Bilderordner, wenn EXIF falsch ist (z. B. manuelles Objektiv). "
                  "Gemeint ist der Maßstab in der Bildmitte, bei Fisheyes oft nicht die Nennbrennweite. "
                  "0 = automatisch: gemessener Wert aus dem Plate-Solve, sonst EXIF. Wird in aaaa_lens.json "
                  "im Bilderordner gespeichert, die Originale bleiben unverändert.")
LENS_PROJ_TIP = ("Abbildung des Objektivs: normal (rektilinear) oder Fisheye. Beim ersten Plate-Solve wird die "
                 "Objektivform gemessen und in aaaa_lens.json gespeichert; diese Vorgabe gilt nur, wenn die "
                 "Messung nicht gelingt. Mit einem DDDD-Profil wird sie nicht gebraucht.")
LENS_AUTO = "automatisch (EXIF)"
PLAN_TXT = {"Prüfbilder (15 min / 50 Bilder)": "anchors", "alle Bilder einzeln": "all",
            "nur Trefferbilder": "hits"}
PLAN_TIP = ("Wie der registrierte Master die Bilder löst. Prüfbilder: alle 15 Minuten bzw. 50 Bilder wird das Bild "
            "mit den meisten Sternen gelöst; alle anderen Bilder bekommen dessen Lösung, gedreht um die Sternzeit. "
            "Weichen zwei Prüfbilder voneinander ab oder springt das Sternmuster aus der Erkennung, sucht SSSS das "
            "Bild mit der Verstellung durch Halbieren. Alle Bilder einzeln: jedes Bild wird gelöst (sehr langsam), "
            "nicht lösbare bekommen die Lösung eines Nachbarbildes derselben Aufstellung. Nur Trefferbilder: nur "
            "Bilder mit Meteoren werden gelöst (früheres Verhalten).")
LENS_DDDD_TIP = ("Objektiv aus der DDDD-Ausrüstung. Gibt es in DDDD ein Profil für Kamera und Objektiv, richtet "
                 "der registrierte Meteor-Master das ganze Bild genau aus (auch Fisheye-Ränder). automatisch = "
                 "Objektiv über den EXIF-Namen finden – bei manuellen Objektiven fehlt er, dann hier wählen. "
                 "Wird in aaaa_lens.json im Bilderordner gespeichert.")
KEYS_LINE = ("↑↓ Spur · ←→ Bild · M Meteor (Master) · U abwählen · Shift+M / Shift+U ganzes Bild · "
             "Strg+Tab Reiter · + − 0 Zoom · F1 Hilfe")
HELP_TEXT = """Ablauf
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
ersetzt die Spurliste und die Auswahl (SSSS fragt vorher)."""


def shower_key(name):
    """Shower key of meteors.SHOWERS for a key or a shown (translated) name, in any UI language; unknown names
    are returned unchanged."""
    if name in M.SHOWERS:
        return name
    for k in M.SHOWERS:
        if name in (_(k), i18n.EN.get(k, k)):
            return k
    return name


class MeteorWindow:
    def __init__(self, top, siril=None):
        self.top, self.siril = top, siril
        self.project_path = None    # ssss_project.json of the open run
        self.ref_path = None        # comparison image of a FITS-folder run (meteors/work/ref.fit)
        top.title(TITLE)
        U.apply_style(top) if not isinstance(top, tk.Toplevel) else top.configure(bg=U.PANEL)
        top.geometry("1250x820")
        self.trails, self.files, self.ref, self.header = [], [], None, None
        self.out_dir = None
        self.batch = None           # BatchRun of the last RAW batch run (trails carry their crops)
        self._img = None
        self._ov = dict(frame=None, img=None, f=1, z=1.0, ox=0.0, oy=0.0, active=None, drag=None)
        self._crop_cache = {}
        self._sync_job = None
        self._help = None
        self.master_last = None     # file name of the last registered master (tab 5)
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
        if not desktop.qt:
            self.cb_lang = lcb = U.KeyCombo(hdr, LANGUAGES, i18n.LANG, on_change=self._switch_language, width=9)
            lcb.pack(side="right", padx=6)
            U.tip(lcb, "Sprache wechseln: Die Oberfläche wird neu aufgebaut.")
        self.step_hint = ttk.Label(hdr, text="", style="Muted.TLabel")
        self.step_hint.pack(side="left")
        if desktop.qt:
            from aaaa_common.qt_language import LanguageChoice
            self.cb_lang = LanguageChoice(i18n.LANG, self._switch_language).at_right(hdr.q.layout())
        # step tabs: the order of the work; a tab unlocks once its precondition holds (_update_steps)
        self.steps = ttk.Notebook(f, takefocus=0)
        self.steps.pack(fill="both", expand=True, pady=(6, 0))
        pages = []
        for title in STEP_TITLES:
            pg = ttk.Frame(self.steps, padding=8)
            self.steps.add(pg, text=_(title))
            pages.append(pg)
        self._build_input(pages[0])
        self._build_detect(pages[1])
        self._build_review(pages[2])
        self._build_master(pages[3])
        self._build_check(pages[4])
        self.logp = U.LogPanel(f, height=6)
        self.logp.pack(fill="x", pady=(6, 0))
        for k in range(len(STEP_TITLES)):
            self.top.bind(f"<Control-Key-{k + 1}>", lambda _e, k=k: self._goto_step(k))
        for var in (self.v_dir, self.v_raw, self.v_src):
            var.trace_add("write", lambda *_a: self._update_steps())
        self._update_steps()

    def _build_input(self, page):
        src = ttk.LabelFrame(page, text="Eingang", padding=6)
        src.pack(fill="x")
        self.v_src = tk.StringVar(value="folder")
        U.help_label(src, "SSSS-Projekt", "Ein früherer Lauf mit Einstellungen und deiner Auswahl. Die Liste "
                                          "zeigt die zuletzt benutzten Projekte.", row=0, column=0, sticky="w")
        self.cb_project = U.KeyCombo(src, [], on_change=self._open_recent, width=50)
        self.cb_project.grid(row=0, column=1, sticky="ew", padx=6, pady=(0, 4))
        self.cb_project.bind("<Button-1>", lambda _e: self._refresh_recent(), add="+")
        U.tip(self.cb_project, "Zuletzt benutzte SSSS-Projekte. Auswählen öffnet das Projekt.")
        ttk.Button(src, text="Öffnen …", command=self._open_dialog).grid(row=0, column=2, padx=4, pady=(0, 4))
        self._refresh_recent()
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
        bf.grid(row=3, column=1, columnspan=2, sticky="w", padx=6, pady=(4, 0))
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
                     row=4, column=0, sticky="w", pady=(6, 0))
        self.v_wcs = tk.StringVar()
        ttk.Entry(src, textvariable=self.v_wcs, width=50).grid(row=4, column=1, sticky="ew", padx=6, pady=(6, 0))
        ttk.Button(src, text="Wählen …", command=self._pick_wcs).grid(row=4, column=2, padx=4, pady=(6, 0))
        src.columnconfigure(1, weight=1)
        ttk.Label(page, text=STEP_NEXT[0], style="Muted.TLabel").pack(anchor="w", pady=(8, 0))

    def _build_detect(self, page):
        par = ttk.LabelFrame(page, text="Erkennung", padding=6)
        par.pack(fill="x")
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
        U.help_label(par, "Strenge", STRICT_TIP, row=2, column=0, sticky="w")
        self.cb_strict = U.KeyCombo(par, [(n, n) for n in F.LEVEL_NAMES], "normal", on_change=self._on_strictness,
                                    width=11)
        self.cb_strict.grid(row=2, column=1, sticky="w", pady=4)
        U.help_label(par, "Kerne (0 = auto)", "Wie viele Bilder gleichzeitig ausgewertet werden. 0 = automatisch: "
                                              "Prozessorkerne − 1, begrenzt durch den freien Arbeitsspeicher "
                                              "(etwa 2,5 GB pro Kern bei 45 MP). 1 = nacheinander.",
                     row=2, column=2, sticky="w", padx=(10, 4))
        self.nf_workers = U.NumberField(par, 0, int, lo=0, hi=64, width=6)
        self.nf_workers.entry.grid(row=2, column=3, sticky="w")
        U.help_label(par, "RAM-Anteil (%)", "Wie viel des gerade freien Arbeitsspeichers SSSS für gleichzeitige "
                                            "Arbeit einplanen darf. Vor jedem Schritt (Median, FWHM, Erkennung) "
                                            "wird neu gemessen; passen weniger Aufgaben hinein, laufen weniger "
                                            "gleichzeitig. Kleiner = sicherer neben Siril, aber langsamer.",
                     row=2, column=4, sticky="w", padx=(10, 4))
        self.nf_mem = U.NumberField(par, 55, int, lo=10, hi=90, width=6)
        self.nf_mem.entry.grid(row=2, column=5, sticky="w")
        sf = ttk.LabelFrame(page, text="Strom", padding=6)
        sf.pack(fill="x", pady=(8, 0))
        U.help_label(sf, "Strom", "Meteorstrom für die Radiant-Zuordnung und den Strom-Filter.",
                     row=0, column=0, sticky="w")
        self.cb_shower = U.KeyCombo(sf, [("none", "Kein Meteorstrom")] + [(k, k) for k in M.SHOWERS], p0.shower, width=16,
                                    on_change=self._radiant_changed)
        self.cb_shower.grid(row=0, column=1, sticky="w", padx=(8, 0))
        key, label, kind, hint = RADIANT_FIELD
        U.help_label(sf, label, hint, row=0, column=2, sticky="w", padx=(16, 4))
        self.nf[key] = U.NumberField(sf, getattr(p0, key), kind, lo=0, hi=90, width=6)
        self.nf[key].entry.grid(row=0, column=3, sticky="w")
        for event in ("<FocusOut>", "<Return>"):
            self.nf[key].entry.bind(event, lambda _e: self._radiant_changed(), add="+")
        self.v_early = tk.BooleanVar(value=True)
        self.v_radiant_class = tk.BooleanVar(value=False)
        ttk.Checkbutton(sf, text="Kandidatenbilder lösen", variable=self.v_early,
                        command=self._schedule_sync).grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(sf, text="Meteore außerhalb des Stroms als unsicher einstufen", variable=self.v_radiant_class,
                        command=self._radiant_changed).grid(row=1, column=2, columnspan=2, sticky="w")
        bb = ttk.Frame(page)
        bb.pack(fill="x", pady=8)
        ttk.Button(bb, text="▶  Erkennen", style="Accent.TButton", command=self._detect).pack(side="left")
        ttk.Button(bb, text="Abbrechen", command=lambda: self.worker.cancel.set()).pack(side="left", padx=6)
        ttk.Label(page, text=STEP_NEXT[1], style="Muted.TLabel").pack(anchor="w")

    def _build_review(self, page):
        body = ttk.PanedWindow(page, orient="horizontal")
        body.pack(fill="both", expand=True)
        lf = ttk.Frame(body)
        body.add(lf, weight=3)
        cols = ("sel", "frame", "file", "time", "cls", "shower", "len", "dist", "clear", "note")
        # tabs per class (one list, the tab bar only filters it)
        self._tabs = RT.review_tabs(M.CLASSES, CLS_TXT)
        self._tab_key = getattr(self, "_tab_key", "meteor")       # kept across a language switch
        self.nb = ttk.Notebook(lf, takefocus=0)
        for _key, title, _pred in self._tabs:
            self.nb.add(ttk.Frame(self.nb, height=1), text=_(title))
        self.nb.pack(fill="x")
        self.nb.bind("<<NotebookTabChanged>>", lambda _e: self._tab_changed())
        U.tip(self.nb, "Spuren nach Klasse. „Kandidaten“: noch nicht geprüft, „Bestätigt“: mit M bestätigt, „Abgelehnt“: mit U abgewählt. "
                       "Strg+Tab / Strg+Shift+Tab wechselt den Reiter.")
        tf = ttk.Frame(lf)
        tf.pack(fill="both", expand=True)
        self.tv = ttk.Treeview(tf, columns=cols, show="headings", selectmode="extended")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        for c, t, w in (("sel", "Master", 60), ("frame", "Bild", 50), ("file", "Datei", 110), ("time", "Zeit", 150), ("cls", "Klasse", 80),
                        ("shower", "Strom", 100), ("len", "Länge px", 70), ("dist", "Radiant °", 70),
                        ("clear", "Klarer Himmel", 90), ("note", "Hinweis", 160)):
            self.tv.heading(c, text=t)
            self.tv.column(c, width=w, stretch=c == "note", anchor="w" if c in ("file", "time", "note") else "center")
        if desktop.qt:
            self.review_columns = TableColumns(self.tv, self._fill)
        self.tv.pack(fill="both", expand=True)
        self.tv.bind("<<TreeviewSelect>>", lambda _e: self._show())
        self.tv.bind("<Double-1>", lambda _e: self._mark(True))
        kl = ttk.Frame(lf)
        kl.pack(fill="x", pady=(4, 0))
        ttk.Label(kl, text=KEYS_LINE, style="Muted.TLabel").pack(side="left")
        self.v_advance = tk.BooleanVar(value=False)
        ca = ttk.Checkbutton(kl, text="Nach Auswahl weiter", variable=self.v_advance)
        ca.pack(side="right")
        self._clear_labels = [_("alle")] + [f"≥ {v * 100:.0f} %" for v in RT.CLEAR_FILTER[1:]]
        self.cb_clear = ttk.Combobox(kl, values=self._clear_labels, width=8, state="readonly")
        self.cb_clear.current(RT.CLEAR_FILTER.index(getattr(self, "_clear_min", None)))
        self.cb_clear.pack(side="right", padx=(0, 8))
        self.cb_clear.bind("<<ComboboxSelected>>", lambda _e: self._on_clear_filter())
        ttk.Label(kl, text=_("Klarer Himmel")).pack(side="right", padx=(0, 4))
        U.tip(self.cb_clear, "Nur Spuren aus Bildern mit mindestens so viel klarem Himmel zeigen. "
                             "Bilder ohne Messung (ältere Läufe) bleiben immer sichtbar. Ändert keine Einordnung.")
        U.tip(ca, "Nach M oder U springt die Liste zur nächsten Spur.")
        bb = ttk.Frame(lf)
        bb.pack(fill="x", pady=4)
        ttk.Button(bb, text="Markieren (M)", command=lambda: self._mark(True)).pack(side="left")
        ttk.Button(bb, text="Abwählen (U)", command=lambda: self._mark(False)).pack(side="left", padx=(4, 0))
        ttk.Button(bb, text="Nur Meteore", command=lambda: self._select_where(lambda t: t.cls == "meteor")).pack(
            side="left", padx=4)
        ttk.Button(bb, text="Nur Strom", command=lambda: self._shower() in M.SHOWERS and self._select_where(
            lambda t: t.shower == self._shower())).pack(side="left")
        self.cb_cls = U.KeyCombo(bb, list(CLS_TXT.items()), on_change=self._set_cls, width=10)
        self.cb_cls.pack(side="right")
        ttk.Label(bb, text="Klasse ändern:").pack(side="right", padx=4)
        rf = ttk.PanedWindow(body, orient="vertical")
        body.add(rf, weight=2)
        cf = ttk.Frame(rf)                           # cutout + master status of the active trail
        rf.add(cf, weight=1)
        self.st_lbl = tk.Label(cf, width=11, fg="white", bg=RT.STATUS_NONE, font=("Segoe UI", 12, "bold"),
                               justify="center")
        self.st_lbl.pack(side="right", fill="y")
        U.tip(self.st_lbl, "Grün = die Spur kommt in den Meteor-Master, rot = nicht.")
        self.canvas = tk.Canvas(cf, bg="#111", highlightthickness=0, height=200)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.ov = tk.Canvas(rf, bg="#111", highlightthickness=0, height=260, takefocus=1)
        rf.add(self.ov, weight=2)
        self.ov.bind("<MouseWheel>", self._ov_wheel)
        self.ov.bind("<Button-4>", lambda e: self._ov_zoom(1.25, e.x, e.y))
        self.ov.bind("<Button-5>", lambda e: self._ov_zoom(0.8, e.x, e.y))
        self.ov.bind("<ButtonPress-1>", self._ov_press)
        self.ov.bind("<B1-Motion>", self._ov_motion)
        self.ov.bind("<Configure>", lambda _e: self._ov_configure())
        for w in (self.tv, self.ov):
            self._bind_keys(w)

    def _build_master(self, page):
        p0 = M.Params()
        mf = ttk.LabelFrame(page, text="Meteor-Master", padding=6)
        mf.pack(fill="x")
        U.help_label(mf, "Modus", "Unregistriert: jede Spur bleibt, wo sie im eigenen Bild war – für "
                                  "nachgeführte Aufnahmen oder als Komposit über dem Vordergrund. "
                                  "Registriert: jede Spur wird an ihre Himmelsposition im Referenzbild "
                                  "verschoben, alle Meteore zeigen auf den Radianten. Dafür wird jedes "
                                  "Trefferbild mit Siril gelöst (Plate-Solve, wird gespeichert).",
                     row=0, column=0, sticky="w")
        self.v_mode = tk.StringVar(value="unregistriert")
        self.v_mode.trace_add("write", lambda *_a: self._schedule_sync())
        mm = ttk.Frame(mf)
        mm.grid(row=0, column=1, columnspan=5, sticky="w")
        ttk.Radiobutton(mm, text="unregistriert", value="unregistriert", variable=self.v_mode).pack(
            side="left", padx=(8, 0))
        ttk.Radiobutton(mm, text="registriert (Himmel)", value="registriert", variable=self.v_mode).pack(
            side="left", padx=(8, 0))
        U.help_label(mf, "Referenzbild", "Bild, dessen Himmelsausschnitt und Hintergrund der registrierte "
                                         "Master bekommt. Leer = automatisch: das gelöste Trefferbild mit den "
                                         "meisten Sternen aus der Mitte der Nacht.",
                     row=1, column=0, sticky="w", pady=(4, 0))
        self.v_ref = tk.StringVar()
        self.v_ref.trace_add("write", lambda *_a: self._schedule_sync())
        ttk.Entry(mf, textvariable=self.v_ref, width=50).grid(row=1, column=1, columnspan=4, sticky="ew",
                                                             padx=(8, 0), pady=(4, 0))
        ttk.Button(mf, text="Wählen …", command=self._pick_ref).grid(row=1, column=5, padx=4, pady=(4, 0))
        U.help_label(mf, "Plate-Solve", PLAN_TIP, row=2, column=0, sticky="w", pady=(4, 0))
        self.cb_plan = U.KeyCombo(mf, [(v, k) for k, v in PLAN_TXT.items()], "anchors", width=30)
        self.cb_plan.grid(row=2, column=1, columnspan=3, sticky="w", padx=(8, 0), pady=(4, 0))
        U.help_label(mf, "Dateiname", MNAME_TIP, row=3, column=0, sticky="w", pady=(4, 0))
        self.v_mname = tk.StringVar()
        ttk.Entry(mf, textvariable=self.v_mname, width=50).grid(row=3, column=1, columnspan=4, sticky="ew",
                                                               padx=(8, 0), pady=(4, 0))
        ff = ttk.Frame(mf)
        ff.grid(row=4, column=1, columnspan=5, sticky="w", padx=(8, 0), pady=(4, 0))
        U.help_label(ff, "Format", FMT_TIP, row=0, column=0, sticky="w")
        self.cb_fmt = U.KeyCombo(ff, [(v, k) for k, v in FMT_TXT.items()], "both", width=10)
        self.cb_fmt.grid(row=0, column=1, sticky="w", padx=(6, 0))
        U.help_label(ff, "TIF-Bittiefe", DEPTH_TIP, row=0, column=2, sticky="w", padx=(16, 0))
        self.cb_depth = U.KeyCombo(ff, [(v, k) for k, v in DEPTH_TXT.items()], 16, width=14)
        self.cb_depth.grid(row=0, column=3, sticky="w", padx=(6, 0))
        for cb in (self.cb_fmt, self.cb_depth):
            cb.bind("<<ComboboxSelected>>", lambda _e: (self._fg_state(), self._mname_preview(),
                                                        self._schedule_sync()))
        self.v_normalize = tk.BooleanVar(value=False)
        normalize = ttk.Checkbutton(ff, text="Helligkeit an Sternen abgleichen", variable=self.v_normalize)
        normalize.grid(row=0, column=4, sticky="w", padx=(16, 0))
        U.tip(normalize, "Gleicht die Meteorspuren anhand gemeinsamer Sterne an das Referenzbild an. "
                         "Unregistriert dient das erste geeignete Trefferbild als Referenz. "
                         "Liest die Bilder erneut ein. Ohne sichere Zuordnung bleibt die Helligkeit unverändert.")
        self.lbl_mname = ttk.Label(mf, text="", style="Muted.TLabel")
        self.lbl_mname.grid(row=5, column=1, columnspan=5, sticky="w", padx=(8, 0), pady=(2, 0))
        U.help_label(mf, "Inhalt", CONTENT_TIP, row=6, column=0, sticky="w", pady=(4, 0))
        cf = ttk.Frame(mf)
        cf.grid(row=6, column=1, columnspan=5, sticky="w", padx=(8, 0), pady=(4, 0))
        sync = lambda: (self._fg_state(), self._mname_preview(), self._schedule_sync())  # noqa: E731
        self.cb_content = U.KeyCombo(cf, [(v, k) for k, v in CONTENT_TXT.items()], "composite", width=28,
                                     on_change=sync)
        self.cb_content.grid(row=0, column=0, sticky="w")
        U.help_label(cf, "TIF gestreckt", STRETCH_TIP, row=0, column=1, sticky="w", padx=(16, 4))
        self.cb_stretch = U.KeyCombo(cf, [(v, k) for k, v in STRETCH_TXT.items()], "linear", width=28,
                                     on_change=sync)
        self.cb_stretch.grid(row=0, column=2, sticky="w")
        U.help_label(mf, "Vordergrund", FG_TIP, row=7, column=0, sticky="w", pady=(4, 0))
        gf = ttk.Frame(mf)
        gf.grid(row=7, column=1, columnspan=5, sticky="w", padx=(8, 0), pady=(4, 0))
        self.cb_fg = U.KeyCombo(gf, [(v, k) for k, v in FG_TXT.items()], "keep", width=14,
                                on_change=lambda: (self._fg_state(), self._mname_preview(), self._schedule_sync()))
        self.cb_fg.grid(row=0, column=0, sticky="w")
        U.help_label(gf, "Füllbilder", FILL_N_TIP, row=0, column=1, sticky="w", padx=(16, 4))
        self.nf_fill = U.NumberField(gf, 6, int, lo=2, hi=12, width=4)
        self.nf_fill.entry.grid(row=0, column=2, sticky="w")
        U.help_label(gf, "Horizontabstand (°)", HORIZON_TIP, row=0, column=3, sticky="w", padx=(16, 4))
        self.nf_horizon = U.NumberField(gf, 5.0, float, lo=0, hi=45, width=5)
        self.nf_horizon.entry.grid(row=0, column=4, sticky="w")
        self.v_mode.trace_add("write", lambda *_a: self._fg_state())
        kf = ttk.Frame(mf)
        kf.grid(row=8, column=1, columnspan=5, sticky="w", padx=(8, 0), pady=(4, 0))
        self.v_facets = tk.BooleanVar(value=False)
        self.chk_facets = ttk.Checkbutton(kf, text="Kacheln für das Panorama (FFFF)", variable=self.v_facets,
                                          command=self._fg_state)
        self.chk_facets.grid(row=0, column=0, sticky="w")
        U.tip(self.chk_facets, FACET_TIP)
        U.help_label(kf, "Brennweite (mm)", FOCAL_TIP, row=0, column=1, sticky="w", padx=(16, 4))
        from ssss.facet_master import FOCAL_PRESETS
        self.cb_focal = ttk.Combobox(kf, values=[str(v) for v in FOCAL_PRESETS], width=6)   # free value allowed
        self.cb_focal.set("24")
        self.cb_focal.grid(row=0, column=2, sticky="w")
        self.lbl_focal = ttk.Label(kf, text="", style="Muted.TLabel")
        self.lbl_focal.grid(row=0, column=3, sticky="w", padx=(8, 0))
        for ev in ("<<ComboboxSelected>>", "<KeyRelease>", "<FocusOut>"):
            self.cb_focal.bind(ev, lambda _e: self._focal_label())
        self._focal_label()
        U.help_label(mf, "Kacheln", FACET_TIP, row=8, column=0, sticky="w", pady=(4, 0))
        self._fg_state()
        mf.columnconfigure(4, weight=1)

        lf = ttk.LabelFrame(page, text="Objektiv", padding=6)
        lf.pack(fill="x", pady=(8, 0))
        U.help_label(lf, "Brennweite (mm, 0 = auto)", LENS_FOCAL_TIP, row=0, column=0, sticky="w", padx=(0, 4))
        self.nf_focal = U.NumberField(lf, 0.0, float, lo=0, hi=2000, width=6)
        self.nf_focal.entry.grid(row=0, column=1, sticky="w")
        U.help_label(lf, "Projektion", LENS_PROJ_TIP, row=0, column=2, sticky="w", padx=(12, 4))
        self.cb_proj = U.KeyCombo(lf, [(v, k) for k, v in PROJ_TXT.items()], "", width=9)
        self.cb_proj.grid(row=0, column=3, sticky="w")
        U.help_label(lf, "Objektiv (DDDD)", LENS_DDDD_TIP, row=0, column=4, sticky="w", padx=(12, 4))
        self._lens_ids = self._dddd_lenses()
        self.cb_lens = U.KeyCombo(lf, [("", LENS_AUTO)] + [(i, n) for n, i in self._lens_ids.items()], "",
                                  width=22)
        self.cb_lens.grid(row=0, column=5, sticky="w")
        self._lens_folder = None
        for var in (self.v_dir, self.v_raw, self.v_src):
            var.trace_add("write", lambda *_a: self._load_lens())

        sf = ttk.LabelFrame(page, text="Strom", padding=6)
        sf.pack(fill="x", pady=(8, 0))
        self.v_filter = tk.BooleanVar(value=False)
        cf = ttk.Checkbutton(sf, text="Nur Spuren des Stroms", variable=self.v_filter)
        cf.grid(row=0, column=4, sticky="w", padx=(16, 0))
        self.v_filter.trace_add("write", lambda *_a: self._schedule_sync())
        U.tip(cf, FILTER_TIP)
        self.v_rotate = tk.BooleanVar(value=False)
        self.v_rotation_limit = tk.StringVar(value="5")
        rotate = ttk.Checkbutton(sf, text="Spuren am Radianten ausrichten", variable=self.v_rotate)
        rotate.grid(row=1, column=4, sticky="w", padx=(16, 8))
        ttk.Label(sf, text="Maximaler Drehwinkel (°)").grid(row=1, column=5, sticky="w")
        limit = ttk.Entry(sf, textvariable=self.v_rotation_limit, width=6)
        limit.grid(row=1, column=6, padx=4)
        U.tip(rotate, "Nur registriert. Bei größerer Abweichung bleibt die Spur unverändert.")

        def rotation_state(*_args):
            reg = self.v_mode.get() == "registriert"
            rotate.configure(state="normal" if reg else "disabled")
            limit.configure(state="normal" if reg and self.v_rotate.get() else "disabled")

        self.v_mode.trace_add("write", rotation_state)
        self.v_rotate.trace_add("write", rotation_state)
        rotation_state()
        for var in (self.v_mname, self.v_mode, self.v_filter):
            var.trace_add("write", lambda *_a: self._mname_preview())
        self.v_mname.trace_add("write", lambda *_a: self._schedule_sync())
        self._mname_preview()
        bb = ttk.Frame(page)
        bb.pack(fill="x", pady=8)
        ttk.Button(bb, text="Meteor-Master erstellen", style="Accent.TButton", command=self._master).pack(
            side="left")
        ttk.Button(bb, text="Abbrechen", command=lambda: self.worker.cancel.set()).pack(side="left", padx=6)
        ttk.Label(page, text=STEP_NEXT[3], style="Muted.TLabel").pack(anchor="w")

    def _build_check(self, page):
        body = ttk.PanedWindow(page, orient="horizontal")
        body.pack(fill="both", expand=True)
        self.chk_canvas = tk.Canvas(body, bg="#111", highlightthickness=0)
        body.add(self.chk_canvas, weight=3)
        self.chk_canvas.bind("<Configure>", lambda _e: self._check_draw())
        rf = ttk.Frame(body, padding=(8, 0, 0, 0))
        body.add(rf, weight=1)
        self.chk_title = ttk.Label(rf, text="", font=("Segoe UI", 10, "bold"))
        self.chk_title.pack(anchor="w")
        self.chk_sum = ttk.Label(rf, text="", wraplength=360, justify="left")
        self.chk_sum.pack(anchor="w", fill="x", pady=(4, 8))
        rf.bind("<Configure>", lambda e: self.chk_sum.configure(wraplength=max(200, e.width - 10)))
        ttk.Label(rf, text="Spuren abseits des Radianten (Doppelklick: in der Prüfung zeigen)",
                  style="Muted.TLabel").pack(anchor="w")
        tf = ttk.Frame(rf)
        tf.pack(fill="both", expand=True)
        self.chk_tv = ttk.Treeview(tf, columns=("file", "time", "dist", "kind"), show="headings")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.chk_tv.yview)
        self.chk_tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        for c, t, w in (("file", "Datei", 110), ("time", "Zeit", 70), ("dist", "Radiant °", 70),
                        ("kind", "WCS", 80)):
            self.chk_tv.heading(c, text=t)
            self.chk_tv.column(c, width=w, anchor="w" if c in ("file", "time") else "center")
        if desktop.qt:
            self.check_columns = TableColumns(self.chk_tv, self._refresh_check_rows)
        self.chk_tv.pack(fill="both", expand=True)
        self.chk_tv.bind("<Double-1>", lambda _e: self._check_goto())
        self._chk_img = None
        self._chk_pil = None

    # ------------------------------------------------------------------ step tabs
    def _has_input(self):
        return bool((self.v_raw if self.v_src.get() == "raw" else self.v_dir).get().strip()) or bool(self.trails)

    def _master_path(self):
        """Last registered master of the open project, or None if it does not exist."""
        if not self.out_dir:
            return None
        # older projects do not know the last master: the unfiltered registered master of the run
        last = getattr(self, "master_last", None)
        auto = f"{getattr(self, 'name', '')}_meteor_master_registriert"
        for name in ([last] if last else [auto + ".fit", auto + ".tif"]):
            p = os.path.join(self.out_dir, name)
            if os.path.isfile(p):
                return p
        return None

    def _step_ok(self):
        trails = bool(self.trails)
        return [True, self._has_input(), trails, trails, self._master_path() is not None]

    def _update_steps(self):
        """Enable the step tabs whose precondition holds; name the missing ones in the hint line."""
        if not hasattr(self, "steps"):
            return
        ok = self._step_ok()
        for k, on in enumerate(ok):
            self.steps.tab(k, state="normal" if on else "disabled")
        cur = self.steps.index(self.steps.select())
        if not ok[cur]:
            self.steps.select(max(k for k in range(cur + 1) if ok[k]))
        locked = [k for k, on in enumerate(ok) if not on]
        if locked:
            k = locked[0]
            self.step_hint.configure(text=_("„{t}“ braucht {n}.", t=_(STEP_TITLES[k]), n=_(STEP_NEEDS[k])))
        else:
            self.step_hint.configure(text="")

    def _goto_step(self, k):
        if self._step_ok()[k]:
            self.steps.select(k)
            if k == 2:
                self.tv.focus_set()

    def _step(self):
        return self.steps.index(self.steps.select())

    # ------------------------------------------------------------------ check tab
    def _show_check(self):
        """Load the radiant check of the last registered master into tab 5."""
        from ssss import radiant_check as RC
        self._chk_pil = None
        self._check_rows = []
        self.chk_tv.delete(*self.chk_tv.get_children())
        mp = self._master_path()
        if mp is None:
            self.chk_title.configure(text="")
            self.chk_sum.configure(text="")
            self._check_draw()
            return
        jpg, _meta = RC.paths(mp)
        meta = RC.load_meta(mp)
        self.chk_title.configure(text=os.path.basename(mp))
        if os.path.isfile(jpg):
            from PIL import Image
            with Image.open(jpg) as im:
                self._chk_pil = im.convert("RGB")
        if meta is None:
            self.chk_sum.configure(text=_("Keine Radiant-Kontrolle zu diesem Master – bitte den registrierten "
                                          "Master neu erstellen."))
        else:
            self.chk_sum.configure(text=self._check_text(meta))
            for it in sorted((i for i in meta["items"] if not i["member"]), key=lambda i: -i["dist"]):
                values = (os.path.basename(it.get("file") or ""), (it.get("time") or "")[11:19],
                          f"{it['dist']:.1f}", _(it.get("kind") or "–"))
                self._check_rows.append((str(it["id"]), values))
            self._refresh_check_rows()
        self._check_draw()

    def _refresh_check_rows(self):
        if desktop.qt:
            selected = self.chk_tv.selection()
            self.check_columns.populate(getattr(self, "_check_rows", []))
            self.chk_tv.selection_set([key for key in selected if self.chk_tv.exists(key)])
        else:
            for key, values in self._check_rows:
                self.chk_tv.insert("", "end", iid=key, values=values)

    @staticmethod
    def _check_text(meta):
        s = meta["summary"]

        def deg(v):
            return "–" if v is None else f"{v:.1f}°"
        lines = [_("{n} Spuren im Master, davon {m} im Strom {s} (Großkreis ≤ {tol:g}° am Radianten), "
                   "{o} abseits.", n=s["n"], m=s["members"], s=_(meta["shower"]), tol=meta["tol"], o=s["off"]),
                 _("Mittlerer Abstand (Median) der Stromspuren: {d} – Bilder mit eigenem Plate-Solve {ds} "
                   "({ns}), Bilder mit abgeleitetem WCS {dd} ({nd}).", d=deg(s["median"]), ds=deg(s["median_solved"]),
                   ns=s["n_solved"], dd=deg(s["median_derived"]), nd=s["n_derived"])]
        if s["median_solved"] is not None and s["median_derived"] is not None:
            if abs(s["median_solved"] - s["median_derived"]) <= 1.0:
                lines.append(_("Gelöste und abgeleitete Bilder stimmen überein: Spuren abseits des Radianten "
                               "kommen nicht von der Ausrichtung, sondern sind sporadische Meteore oder andere "
                               "Ströme."))
            else:
                lines.append(_("Gelöste und abgeleitete Bilder weichen voneinander ab – die Ausrichtung der "
                               "abgeleiteten Bilder prüfen."))
        if not s.get("radiant_inside", True):
            lines.append(_("Der Radiant liegt außerhalb des Bildes."))
        lines.append(_("Grün = Strom, rot = abseits; dünne Linien = Rückverlängerung entlang des Großkreises."))
        return "\n\n".join(lines)

    def _check_draw(self):
        c = self.chk_canvas
        c.delete("all")
        if self._chk_pil is None:
            c.create_text(max(20, c.winfo_width() // 2), max(20, c.winfo_height() // 2), fill="#888",
                          text=_("Noch keine Radiant-Kontrolle – sie entsteht mit dem registrierten Master."))
            return
        from PIL import Image
        ImageTk = desktop.image_module()
        cw, ch = max(10, c.winfo_width()), max(10, c.winfo_height())
        iw, ih = self._chk_pil.size
        f = min(cw / iw, ch / ih)
        im = self._chk_pil.resize((max(1, int(iw * f)), max(1, int(ih * f))), Image.LANCZOS)
        self._chk_img = ImageTk.PhotoImage(im)
        c.create_image(cw // 2, ch // 2, image=self._chk_img)

    def _check_goto(self):
        sel = self.chk_tv.selection()
        if sel:
            self._goto_trail(sel[0])

    def _goto_trail(self, iid):
        """Show trail iid in the review: its class tab, selected and focused."""
        t = next((t for t in self.trails if str(t.id) == str(iid)), None)
        if t is None:
            return
        self.steps.select(2)
        if desktop.qt and self.review_columns.filters:
            values = self._values(t)
            filters = self.review_columns.filters
            for i in list(filters):
                if filters[i].casefold() not in str(values[i]).casefold():
                    del filters[i]
            self.review_columns.update_labels()
        keys = [k for k, _t, pred in self._tabs if pred(t)]
        if keys and self._tab_key not in keys:
            self._tab_key = keys[0]
        self._fill()
        if self.tv.exists(str(t.id)):
            self._goto(str(t.id))
            self.tv.focus_set()

    def _pick_dir(self, var, kind="folder"):
        d = filedialog.askdirectory(parent=self.top)
        if d:
            var.set(d)
            self.v_src.set(kind)
            pp = SP.find(d)
            if pp and messagebox.askyesno("SSSS", _("In diesem Ordner gibt es schon ein SSSS-Projekt. Öffnen?"),
                                          parent=self.top):
                self._open_ssss_project(pp)

    def _pick_ref(self):
        p = filedialog.askopenfilename(parent=self.top, initialdir=self.v_raw.get() or None)
        if p:
            self.v_ref.set(p)

    def _pick_wcs(self):
        p = filedialog.askopenfilename(parent=self.top, filetypes=[("FITS", "*.fit *.fits *.fts")])
        if p:
            self.v_wcs.set(p)

    # ------------------------------------------------------------------ lens file
    def _lens_dir(self):
        d = (self.v_raw if self.v_src.get() == "raw" else self.v_dir).get().strip()
        return d if d and os.path.isdir(d) else None

    @staticmethod
    def _dddd_lenses():
        """{lens name: id} of the DDDD equipment (empty without a profile store)."""
        try:
            from aaaa_common.profiles import ProfileStore, default_store_root
            root = default_store_root()
            if not os.path.isdir(root):
                return {}
            return {x.name: x.id for x in ProfileStore(root).equipment.lenses}
        except Exception:  # noqa: BLE001 – broken store: field stays on automatic
            return {}

    def _plan_mode(self):
        return self.cb_plan.key("anchors")

    def _set_plan_mode(self, mode):
        if not self.cb_plan.set_key(mode):
            self.cb_plan.set_key("anchors")

    def _lens_choice(self):
        return self.cb_lens.key("")

    def _set_lens_choice(self, ref):
        ids = [i for n, i in self._lens_ids.items() if ref and (i == ref or n == ref)]
        self.cb_lens.set_key(ids[0] if ids else "")

    def _load_lens(self):
        """Show the user values of the input folder's lens file."""
        d = self._lens_dir()
        if d == self._lens_folder:
            return
        self._lens_folder = d
        from aaaa_common import lens_sidecar as LS
        e = LS.read(d) if d else {}
        self.nf_focal.set(LS._num(e.get("focal_mm")))
        if not self.cb_proj.set_key(e.get("projection") or ""):
            self.cb_proj.set_key("")
        self._set_lens_choice(str(e.get("lens", "") or ""))

    def _store_lens(self):
        """Write changed lens fields to the input folder's lens file (originals stay untouched)."""
        d = self._lens_dir()
        if not d:
            return
        from aaaa_common import lens_sidecar as LS
        proj = self.cb_proj.key("")
        try:
            if LS.set_user(d, focal_mm=self.nf_focal.get(0.0), projection=proj, lens=self._lens_choice()):
                self.logp.write(_("Objektivdatei gespeichert: {f}", f=LS.path_for(d)))
        except OSError as e:
            self.logp.write(_("Objektivdatei nicht gespeichert: {e}", e=e))

    def _shower(self):
        """Key of the chosen shower (meteors.SHOWERS); the list shows translated names."""
        return self.cb_shower.key(M.Params().shower)

    def _set_shower(self, name):
        """Select a shower by key; translated names from projects of an English session are mapped back."""
        self.cb_shower.set_key(shower_key(name))

    def _params(self):
        p = M.Params(shower=self._shower())
        for key, nf in self.nf.items():
            setattr(p, key, nf.get(getattr(p, key)))
        return p

    # ------------------------------------------------------------------ input
    def _inputs(self):
        """FITS-folder input -> files, ref, wcs, sky, header, out_dir, name"""
        from astropy.wcs import WCS
        d = self.v_dir.get().strip()
        files = sorted(f for f in sum((glob.glob(os.path.join(d, e)) for e in ("*.fit", "*.fits", "*.fts")), [])
                       if not any(k in os.path.basename(f).lower() for k in ("master", "stack")))
        ref = sky = wcs = hdr = None
        if self.v_wcs.get():
            from astropy.io import fits
            hdr = fits.getheader(self.v_wcs.get())
            wcs = WCS(hdr, naxis=2)
        out_dir = os.path.join(d, SP.OUT_DIR)
        name = os.path.basename(d.rstrip("/\\")) or "serie"
        files = [f for f in files if not is_dummy(f)]
        if len(files) < 3:
            raise RuntimeError(_("Zu wenige registrierte Bilder ({n}).", n=len(files)))
        return files, ref, wcs, sky, hdr, out_dir, name

    # ------------------------------------------------------------------ actions
    def _seq_for(self, files):
        """Siril .seq with registration data next to the registered frames (for the star FWHM)."""
        d = os.path.dirname(files[0]) if files else ""
        for s in sorted(glob.glob(os.path.join(d, "*.seq")), key=lambda x: os.path.basename(x).startswith("r_")):
            if M.fwhm_from_seq(s) > 0:
                return s
        return None

    def _confirm_replace(self, folder):
        """An existing project in `folder` is replaced by a new detection: ask first."""
        if not folder or not os.path.isfile(SP.project_path(folder)):
            return True
        return messagebox.askyesno("SSSS", _("In diesem Ordner gibt es schon ein SSSS-Projekt. Eine neue Erkennung "
                                             "ersetzt die Spurliste und deine Auswahl. Fortfahren?"), parent=self.top)

    def _radiant_changed(self):
        self._mname_preview()
        if self.trails and not self.worker.busy():
            M.review_radiant(self.trails, self._params(), self.v_radiant_class.get())
            self._fill()
            self._ov_draw()
            self._schedule_sync()

    def _candidate_sky(self, w, trails, p, source, out_dir, wcs, early, classify):
        from aaaa_common.siril_adapter import Cancelled, SirilRunner
        from ssss import sky_master as S

        if early and trails and wcs is None:
            if self.siril is None:
                w.log(_("Kein Siril für die Radiantenprüfung."))
            else:
                runner = SirilRunner(self.siril, w.log, w.progress)
                runner.cancel = w.cancel
                wcs = {}
                try:
                    solver = S.SkySolver(runner, os.path.join(out_dir, "sky"), w.log, w.progress)
                    sources = {i: source(i) for i in sorted({t.frame for t in trails})}
                    for i, record in solver.solve(sources).items():
                        if record and record.get("wcs"):
                            wcs[i] = S.wcs_from_header_text(record["wcs"])
                except Cancelled:
                    raise
                except Exception as exc:
                    w.log(_("Radiantenprüfung unvollständig: {e}", e=exc))
        if w.cancel.is_set():
            raise Cancelled()
        M.review_radiant(trails, p, classify, wcs)

    def _detect(self, restart=False):
        if self.worker.busy():
            return
        if self.v_src.get() == "raw":
            return self._detect_raw(restart)
        if not self._confirm_replace(self.v_dir.get().strip()):
            return
        self._store_lens()
        p = self._params()
        early, classify = self.v_early.get(), self.v_radiant_class.get()
        workers, mem_budget, level = self.nf_workers.get(0), self._mem_budget(), self._strictness()

        def job(w):
            files, ref, wcs, sky, hdr, out_dir, name = self._inputs()
            w.log(_("{n} Bilder, Vergleichsbild: {r}", n=len(files), r=_("Median")))
            trails, ref = M.detect(files, ref, p, sky, wcs, w.log, w.progress, seq_path=self._seq_for(files),
                                   preview_dir=os.path.join(out_dir, "previews"), workers=workers,
                                   cancel=w.cancel.is_set, mem_budget=mem_budget, level=level)
            if w.cancel.is_set():
                from aaaa_common.siril_adapter import Cancelled
                raise Cancelled()
            os.makedirs(os.path.join(out_dir, "work"), exist_ok=True)
            ref_path = os.path.join(out_dir, "work", "ref.fit")    # for the cutouts after reopening
            write_fits(ref_path, ref)
            self._candidate_sky(w, trails, p, files.__getitem__, out_dir, wcs, early, classify)
            M.save_csv(os.path.join(out_dir, f"{name}_spuren.csv"), trails)
            M.sync_frames(trails, lambda f: files[f], os.path.join(out_dir, FRAMES_DIR), w.log)
            return files, ref, ref_path, hdr, out_dir, name, trails

        def done(ok, res):
            if not ok:
                if res is not None:
                    messagebox.showerror("SSSS", str(res), parent=self.top)
                return
            self.batch = None
            self.files, self.ref, self.ref_path, self.header, self.out_dir, self.name, self.trails = res
            self._save_project()
            n = {c: sum(t.cls == c for t in self.trails) for c in M.CLASSES}
            self.logp.write(_("Gefunden: {m} Meteore, {s} Satelliten, {f} Flugzeuge, {u} unsicher, {a} Artefakte",
                              m=n["meteor"], s=n["satellit"], f=n["flugzeug"], u=n["unsicher"], a=n["artefakt"]))
            self._ov.update(frame=None, img=None)
            self._crop_cache.clear()
            self._after_trails(review=True)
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
        early, classify = self.v_early.get(), self.v_radiant_class.get()
        size, overlap, register = self.nf_batch.get(40), self.nf_overlap.get(4), self.v_register.get()
        workers, prefetch, mem_budget = self.nf_workers.get(0), self.v_prefetch.get(), self._mem_budget()
        level = self._strictness()
        if not restart and not self._confirm_replace(d):
            return
        self._store_lens()
        out_dir = os.path.join(d, SP.OUT_DIR)
        name = os.path.basename(d.rstrip("/\\")) or "serie"

        def job(w):
            r = SirilRunner(self.siril, w.log, w.progress)
            r.cancel = w.cancel
            br = BatchRun(r, d, out_dir, p, size, overlap, log=w.log, progress=w.progress, register=register,
                          workers=workers, prefetch=prefetch, mem_budget=mem_budget, level=level)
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
            self._candidate_sky(w, trails, p, br.source, out_dir, wcs, early, classify)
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
            self.files, self.ref, self.ref_path, self.header = [], None, None, None
            self.out_dir, self.name = out_dir, name
            self._save_project()
            n = {c: sum(t.cls == c for t in self.trails) for c in M.CLASSES}
            self.logp.write(_("Gefunden: {m} Meteore, {s} Satelliten, {f} Flugzeuge, {u} unsicher, {a} Artefakte",
                              m=n["meteor"], s=n["satellit"], f=n["flugzeug"], u=n["unsicher"], a=n["artefakt"]))
            self._ov.update(frame=None, img=None)
            self._crop_cache.clear()
            self._after_trails(review=True)
        self.worker.start(job, on_done=done, title="RAW-Batches …")

    # ------------------------------------------------------------------ list
    @staticmethod
    def _values(t):
        return (("☑" if t.selected else "☐") + (" ✓" if RT.is_confirmed(t) else ""), t.frame + 1, os.path.basename(t.file or ""),
                t.time[:19].replace("T", " "), _(CLS_TXT[t.cls]),
                (_(t.shower) if t.shower in M.SHOWERS else _("Abseits") if t.radiant_dist >= 0 else "–"),
                f"{t.length:.0f}", f"{t.radiant_dist:.1f}" if t.radiant_dist >= 0 else "–", RT.clear_text(t),
                _(t.note))

    def _after_trails(self, review=False, step=None):
        """A new trail list (detection or opened project): fill the review, unlock the steps, load the check."""
        if review:
            self._schedule_sync()
        self._fill(focus_first=True)
        self._update_steps()
        self._mname_preview()                    # the run name is known only now
        self._show_check()
        ok = self._step_ok()
        if step is not None and 0 <= step < len(ok) and ok[step]:
            self.steps.select(step)
        elif review or step is not None:
            self._goto_step(2 if ok[2] else 0)

    def _fill(self, focus_first=False, first_row=False):
        """Fill the list with the trails of the active tab. focus_first: after a detection or opening a project
        (opens the first non-empty tab, Kandidaten preferred); first_row: after a tab switch."""
        if focus_first:
            self._tab_key = RT.first_tab(self.trails, self._tabs)
        keys = [k for k, _t, _p in self._tabs]
        if self._tab_key not in keys:
            self._tab_key = keys[0]
        idx = keys.index(self._tab_key)
        if self.nb.index(self.nb.select()) != idx:
            self.nb.select(idx)                      # _tab_changed sees the same key and does nothing
        pred = self._tabs[idx][2]
        sel = self.tv.selection()
        focused = self.tv.focus()
        self._by_id = {str(t.id): t for t in self.trails}
        cmin = getattr(self, "_clear_min", None)
        rows = ((str(t.id), self._values(t)) for t in self.trails if pred(t) and RT.clear_ok(t, cmin))
        if desktop.qt:
            self.review_columns.populate(rows)
        else:
            self.tv.delete(*self.tv.get_children())
            for key, values in rows:
                self.tv.insert("", "end", iid=key, values=values)
        self._tab_titles()
        keep = [s for s in sel if self.tv.exists(s)]
        kids = self.tv.get_children()
        if (focus_first or first_row or (sel and not keep)) and kids:
            keep = [kids[0]]
        if keep:
            self.tv.selection_set(keep)
            current = focused if focused in keep else keep[0]
            self.tv.focus(current)
            self.tv.see(current)
        elif first_row or not kids:
            self._ov.update(frame=None, img=None, active=None)
            self.ov.delete("all")
            self.canvas.delete("all")                # empty tab: no cutout of a trail from another tab
            self._status()
        if focus_first or first_row:
            self.tv.focus_set()

    def _on_clear_filter(self):
        self._clear_min = RT.CLEAR_FILTER[self.cb_clear.current()]
        self._fill(first_row=True)

    def _tab_titles(self):
        counts = RT.tab_counts(self.trails, self._tabs)
        for i, (key, title, _pred) in enumerate(self._tabs):
            self.nb.tab(i, text=RT.tab_title(_(title), counts[key]))

    def _tab_changed(self):
        key = self._tabs[self.nb.index(self.nb.select())][0]
        if key != self._tab_key:
            self._tab_key = key
            self._fill(first_row=True)

    def _step_tab(self, d):
        self.nb.select((self.nb.index(self.nb.select()) + d) % len(self._tabs))
        self._tab_changed()

    def _trail(self, iid):
        t = getattr(self, "_by_id", {}).get(iid)
        return t if t is not None else next(t for t in self.trails if str(t.id) == iid)

    def _changed(self, trails):
        """Selection or class of some trails changed: update their rows (they stay in the current tab until it
        is switched), the tab counts and the overlay, sync the folder. Deselecting ends a confirmation."""
        for t in trails:
            if not t.selected:
                RT.unconfirm(t)
            if self.tv.exists(str(t.id)):
                self.tv.item(str(t.id), values=self._values(t))
        self._tab_titles()
        self._status()
        self._ov_draw()
        self._schedule_sync()

    def _active(self):
        sel = list(self.tv.selection())
        foc = self.tv.focus()
        return sel or ([foc] if foc else [])

    def _mark(self, marked, whole_frame=False):
        """M (marked): confirmed meteor in the master · U (unmarked): out of the master, not confirmed.
        whole_frame (Shift+M / Shift+U): all trails of the active trail's frame. No toggles."""
        ts = [self._trail(i) for i in self._active()]
        if whole_frame and ts:
            ts = [t for t in self.trails if t.frame == ts[0].frame]
        for t in ts:
            if marked:
                RT.mark_meteor(t, CLS_TXT)
            else:
                RT.unmark(t)
        self._changed(ts)

    # ------------------------------------------------------------------ strictness
    def _strictness(self):
        return self.cb_strict.key("normal")

    def _set_strictness(self, level):
        self.cb_strict.set_key(F.level_name(level))

    def _run_shape(self):
        """(image shape, classification parameters) of the loaded run, or (None, params)."""
        if self.batch is not None:
            return self.batch.stored_run()
        if self.ref is not None:
            return tuple(self.ref.shape[-2:]), self._params()
        return None, self._params()

    def _on_strictness(self):
        """Level changed: re-classify the loaded project at once, without a new detection (D4)."""
        level = self._strictness()
        if not self.trails or self.worker.busy():
            return
        shape, p = self._run_shape()
        if not shape:
            self.logp.write(_("Strenge: {s} – gilt für die nächste Erkennung (Bildgröße des Laufs unbekannt, "
                              "Projekt nicht neu eingeordnet).", s=_(level)))
            self._schedule_sync()
            return
        wcs = None
        if self.v_wcs.get().strip() and os.path.isfile(self.v_wcs.get().strip()):
            from astropy.io import fits
            from astropy.wcs import WCS
            wcs = WCS(fits.getheader(self.v_wcs.get().strip()), naxis=2)
        M.review_radiant(self.trails, p)
        n = M.reclassify(self.trails, shape, p, level, wcs)
        M.review_radiant(self.trails, self._params(), self.v_radiant_class.get(), wcs)
        n_met = sum(1 for t in self.trails if t.cls == "meteor" and t.selected and not RT.is_confirmed(t))
        self.logp.write(_("Strenge: {s} – {n} Spuren neu eingeordnet, {k} Kandidaten.", s=_(level), n=n, k=n_met))
        self._crop_cache.clear()
        self._tab_titles()
        self._fill()
        self._ov_draw()
        self._schedule_sync()

    def _select_where(self, cond):
        for t in self.trails:
            on = bool(cond(t)) or RT.is_confirmed(t)                # confirmed meteors stay selected
            if on != t.selected:
                RT.set_selected(t, on)                              # user decision, survives re-classifying
        self._changed(self.trails)

    def _set_cls(self):
        c = self.cb_cls.key()
        self.cb_cls.set_key(None)                                  # action list: no lasting selection
        if c is None:
            return
        ts = [self._trail(i) for i in self.tv.selection()]
        for t in ts:
            RT.unconfirm(t)
            t.cls = c
            t.selected = c == "meteor"
            t.extra["manual_cls"] = True                           # kept by a re-classification
            t.extra.pop("picked", None)
            if c == "meteor":
                t.extra.pop("rejected", None)
            else:
                t.extra["rejected"] = True                         # set by hand to another class: not a meteor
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
            target = min((f for f in frames if f > cur), default=None)
        else:
            target = max((f for f in frames if f < cur), default=None)
        k = frames.index(target) if target is not None else None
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

        def mark_key(marked):
            def h(e):
                frame = bool(e.state & 0x1)              # Shift: the whole frame
                self._mark(marked, whole_frame=frame)
                if not frame:
                    self._advance()
                return "break"
            return h
        for k in ("m", "M"):
            w.bind(f"<KeyPress-{k}>", mark_key(True))
        for k in ("u", "U"):
            w.bind(f"<KeyPress-{k}>", mark_key(False))
        w.bind("<Control-Tab>", key(lambda: self._step_tab(1)))
        for k in ("<Control-Shift-Tab>", "<Control-ISO_Left_Tab>"):
            try:
                w.bind(k, key(lambda: self._step_tab(-1)))
            except tk.TclError:                      # keysym unknown on this platform
                pass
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
        self._save_project()

    # ------------------------------------------------------------------ SSSS project
    def _mem_budget(self):
        """RAM share field as a fraction (10–90 %)."""
        return min(90, max(10, self.nf_mem.get(55))) / 100.0

    def _save_project(self):
        """Store the run as meteors/ssss_project.json (input, settings, trails with selection)."""
        if not self.out_dir:            # callers: job callbacks (job finished) and _sync_now (checks busy)
            return
        from dataclasses import asdict
        path = os.path.join(self.out_dir, SP.PROJECT_FILE)
        raw = self.batch is not None
        data = dict(
            created_with="SSSS", name=self.name,
            input=dict(kind="raw" if raw else "folder", folder=os.path.dirname(os.path.abspath(self.out_dir)),
                       wcs=self.v_wcs.get().strip()),
            early_solve=self.v_early.get(), radiant_class=self.v_radiant_class.get(),
            params=asdict(self._params()), strictness=self._strictness(),
            workers=self.nf_workers.get(0), mem_budget=self.nf_mem.get(55),
            batch=dict(size=self.nf_batch.get(40), overlap=self.nf_overlap.get(4),
                       register=bool(self.v_register.get()), prefetch=bool(self.v_prefetch.get())),
            master=dict(mode=self.v_mode.get(), ref=self.v_ref.get().strip(), plan=self._plan_mode(),
                        normalize=self.v_normalize.get(), rotate=self.v_rotate.get(), rotation_limit=self.v_rotation_limit.get(),
                        filter=bool(self.v_filter.get()), last=self.master_last or "",
                        name=self.v_mname.get().strip(), format=self._fmt(), depth=self._depth(),
                        foreground=self._fg(), content=self._content(), stretch=self._stretch(),
                        fill_frames=int(self.nf_fill.get(6)),
                        horizon_deg=float(self.nf_horizon.get(5.0))),
            facets=dict(master=bool(self.v_facets.get()), focal_mm=self._focal(), layout=None, solve=False),
            step=self._step(),
            frames=list(self.batch.files or []) if raw else list(self.files),
            ref_image=self.ref_path, trails=SP.trails_to_list(self.trails))
        try:
            SP.save(path, data)
        except OSError as e:
            self.logp.write(_("SSSS-Projekt nicht gespeichert: {e}", e=e))
            return
        if self.project_path != path:
            self.project_path = path
            cfg = U.load_config()
            SP.add_recent(cfg, path)
            U.save_config(cfg)
            self._refresh_recent()

    def _refresh_recent(self):
        lst = SP.recent(U.load_config())
        self.cb_project.set_items([(p, os.path.dirname(os.path.dirname(p))) for p in lst], self.project_path)

    def _open_recent(self):
        p = self.cb_project.key()
        if p:
            self._open_ssss_project(p)

    def _open_dialog(self):
        p = filedialog.askopenfilename(parent=self.top, title=_("SSSS-Projekt öffnen"),
                                       filetypes=[(_("SSSS-Projekt"), SP.PROJECT_FILE)])
        if p:
            self._open_ssss_project(p)

    def _open_ssss_project(self, path):
        """Restore a saved run: settings and trail list with selection, no detection."""
        if self.worker.busy():
            return
        pp = SP.find(path)
        try:
            if pp is None:
                raise SP.ProjectError(_("Kein SSSS-Projekt gefunden."))
            d = SP.load(pp)
        except SP.ProjectError as e:
            messagebox.showerror("SSSS", str(e), parent=self.top)
            return
        if self._sync_job is not None:          # pending save of the previous project
            self.top.after_cancel(self._sync_job)
            self._sync_now()
        inp, b, m = d.get("input", {}), d.get("batch", {}), d.get("master", {})
        raw = inp.get("kind") == "raw"
        folder = inp.get("folder", "")
        p = SP.from_fields(M.Params, d.get("params"))
        self.v_src.set("raw" if raw else "folder")
        (self.v_raw if raw else self.v_dir).set(folder)
        self.v_wcs.set(inp.get("wcs") or "")
        for key, nf in self.nf.items():
            nf.set(getattr(p, key))
        self.v_early.set(d.get("early_solve", True))
        self.v_radiant_class.set(d.get("radiant_class", False))
        self._set_shower(p.shower)
        self._set_strictness(SP.strictness(d))
        self.nf_workers.set(int(d.get("workers", 0)))
        self.nf_mem.set(int(d.get("mem_budget", 55)))
        self.nf_batch.set(int(b.get("size", 40)))
        self.nf_overlap.set(int(b.get("overlap", 4)))
        self.v_register.set(bool(b.get("register", False)))
        self.v_prefetch.set(bool(b.get("prefetch", False)))
        self.v_mode.set(m.get("mode") or "unregistriert")
        self.v_ref.set(m.get("ref") or "")
        self._set_plan_mode(m.get("plan") or "anchors")
        ms = SP.master_settings(d)
        self.v_filter.set(ms["filter"])
        self.v_normalize.set(bool(m.get("normalize", False)))
        self.v_rotate.set(bool(m.get("rotate", False)))
        self.v_rotation_limit.set(str(m.get("rotation_limit", "5")))
        self.v_mname.set(ms["name"])
        self._set_fmt(ms["format"])
        self._set_depth(ms["depth"])
        self.nf_fill.set(ms["fill_frames"])
        self.nf_horizon.set(ms["horizon_deg"])
        fs = SP.facet_settings(d)
        self.v_facets.set(fs["master"])
        self.cb_focal.set(f"{fs['focal_mm']:g}")
        self._focal_label()
        self._set_fg(ms["foreground"])
        self._set_content(ms["content"])
        self._set_stretch(ms["stretch"])
        self._mname_preview()
        self.master_last = ms["last"]
        frames = d.get("frames", [])
        self.out_dir = os.path.dirname(pp)
        self.name = d.get("name") or os.path.basename(folder.rstrip("/\\")) or "serie"
        self.trails = [SP.from_fields(M.Trail, t) for t in d.get("trails", [])]
        self.header, self.ref = None, None
        if inp.get("wcs") and os.path.isfile(inp["wcs"]):
            from astropy.io import fits
            self.header = fits.getheader(inp["wcs"])
        if raw:
            from ssss.raw_batch import BatchRun
            self.batch = BatchRun(None, folder, self.out_dir, p, int(b.get("size", 40)), int(b.get("overlap", 4)),
                                  files=frames, register=bool(b.get("register", False)), log=self.logp.write)
            self.files, self.ref_path = [], None
        else:
            self.batch, self.files, self.ref_path = None, frames, d.get("ref_image")
        self.project_path = pp
        cfg = U.load_config()
        SP.add_recent(cfg, pp)
        U.save_config(cfg)
        self._refresh_recent()
        missing = sum(1 for f in frames if not os.path.isfile(f))
        self.logp.write(_("SSSS-Projekt geöffnet: {p} – {n} Spuren", p=pp, n=len(self.trails)))
        if missing:
            self.logp.write(_("{n} von {m} Bildern fehlen – Vorschauen und Master sind dafür nicht möglich.",
                              n=missing, m=len(frames)))
        self._ov.update(frame=None, img=None)
        self._crop_cache.clear()
        st = SP.step(d, len(STEP_TITLES))
        self._after_trails(step=2 if st is None else st)
        if not raw:
            self._load_ref()

    def _load_ref(self):
        """Comparison image of a FITS-folder run: stored file, else the median again (and store it)."""
        files, rp = [f for f in self.files if os.path.isfile(f)], self.ref_path
        if rp and os.path.isfile(rp):
            try:
                self.ref = read_fits(rp)[0]
                return
            except Exception as e:  # noqa: BLE001
                self.logp.write(_("Vergleichsbild nicht lesbar: {e}", e=e))
        if len(files) < 3:
            return
        rp = rp or os.path.join(self.out_dir, "work", "ref.fit")

        def job(w):
            ref = M.median_reference(files, self._params().strip_rows, w.log)
            os.makedirs(os.path.dirname(rp), exist_ok=True)
            write_fits(rp, ref)
            return ref

        def done(ok, res):
            if ok:
                self.ref, self.ref_path = res, rp
                self._save_project()
                self._show()
        self.worker.start(job, on_done=done, title="Vergleichsbild …")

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
        lang = self.cb_lang.key("de")
        if lang == i18n.LANG:
            return
        keep = dict(src=self.v_src.get(), dir=self.v_dir.get(), raw=self.v_raw.get(),
                    wcs=self.v_wcs.get(), shower=self._shower(), register=self.v_register.get(),
                    advance=self.v_advance.get(), prefetch=self.v_prefetch.get(), workers=self.nf_workers.get(0),
                    mem=self.nf_mem.get(55),
                    mode=self.v_mode.get(), ref=self.v_ref.get(),
                    batch=self.nf_batch.get(40), overlap=self.nf_overlap.get(4),
                    nf={k: nf.get(0) for k, nf in self.nf.items()}, sel=self.tv.selection(),
                    focal=self.nf_focal.get(0.0), proj=self.cb_proj.key(""), lens=self._lens_choice(),
                    early=self.v_early.get(), radiant=self.v_radiant_class.get(),
                    normalize=self.v_normalize.get(), rotate=self.v_rotate.get(), rotation_limit=self.v_rotation_limit.get(),
                    plan=self._plan_mode(), strict=self._strictness(), filter=self.v_filter.get(),
                    mname=self.v_mname.get(), fmt=self._fmt(), depth=self._depth(),
                    fg=self._fg(), fill=self.nf_fill.get(6), horizon=self.nf_horizon.get(5.0),
                    facets=self.v_facets.get(), focal_mm=self.cb_focal.get(),
                    step=self._step())
        i18n.set_language(lang)
        cfg = U.load_config()
        cfg["language"] = lang
        U.save_config(cfg)
        for c in self.top.winfo_children():
            c.destroy()
        self._help = None
        self._build()
        self.top.title(TITLE)
        for var, k in ((self.v_src, "src"), (self.v_dir, "dir"), (self.v_raw, "raw"),
                       (self.v_wcs, "wcs"), (self.v_register, "register"),
                       (self.v_advance, "advance"), (self.v_prefetch, "prefetch"), (self.v_mode, "mode"),
                       (self.v_ref, "ref")):
            var.set(keep[k])
        self.nf_workers.set(keep["workers"])
        self.nf_mem.set(keep["mem"])
        self.nf_batch.set(keep["batch"])
        self.nf_overlap.set(keep["overlap"])
        for k, v in keep["nf"].items():
            self.nf[k].set(v)
        self.nf_focal.set(keep["focal"])
        self.cb_proj.set_key(keep["proj"])
        self._set_lens_choice(keep["lens"])
        self._set_plan_mode(keep["plan"])
        self._set_strictness(keep["strict"])
        self.v_filter.set(keep["filter"])
        self.v_normalize.set(keep["normalize"])
        self.v_rotate.set(keep["rotate"])
        self.v_rotation_limit.set(keep["rotation_limit"])
        self.v_early.set(keep["early"])
        self.v_radiant_class.set(keep["radiant"])
        self._set_shower(keep["shower"])
        self.v_mname.set(keep["mname"])
        self._set_fmt(keep["fmt"])
        self._set_depth(keep["depth"])
        self.nf_fill.set(keep["fill"])
        self.nf_horizon.set(keep["horizon"])
        self.v_facets.set(keep["facets"])
        self.cb_focal.set(keep["focal_mm"])
        self._focal_label()
        self._set_fg(keep["fg"])
        self._mname_preview()
        self.worker.logp = self.logp
        self._fill()
        self._update_steps()
        self._show_check()
        if self._step_ok()[keep["step"]]:
            self.steps.select(keep["step"])
        sel = [s for s in keep["sel"] if self.tv.exists(s)]
        if sel:
            self._goto(sel[0])
        self.tv.focus_set()

    # ------------------------------------------------------------------ previews
    def _status(self):
        """Master status of the active trail next to the cutout."""
        sel = self.tv.selection()
        t = self._trail(sel[0]) if sel and self.tv.exists(sel[0]) else None
        lines, colour = RT.master_status(t)
        big = lines[:1]
        self.st_lbl.configure(text="\n".join(big + [_(x) for x in lines[1:]]), bg=colour)

    def _show(self):
        self._status()
        sel = self.tv.selection()
        if not sel or not (self.files or self.batch):
            return
        from PIL import Image
        ImageTk = desktop.image_module()
        t = self._trail(sel[0])
        self._ov_show(t)
        cw, ch = max(200, self.canvas.winfo_width()), max(200, self.canvas.winfo_height())
        try:
            if t.extra.get("crop"):
                arr = M.cutout_from_crop(t)
            elif self.ref is None:
                raise RuntimeError(_("Vergleichsbild wird berechnet …"))
            else:
                arr = M.cutout(self.files, self.ref, t)
        except Exception as e:  # noqa: BLE001 – missing frame or crop after reopening a project
            self._img = None
            self.canvas.delete("all")
            msg = _("Bild fehlt") if isinstance(e, OSError) else str(e)
            self.canvas.create_text(cw / 2, ch / 2, fill="#888", text=msg, width=cw - 20)
            return
        im = Image.fromarray(arr)
        sc = min(cw / im.width, ch / im.height)
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))))
        self._img = ImageTk.PhotoImage(im)
        self.canvas.delete("all")
        self.canvas.create_image(cw / 2, ch / 2, image=self._img)
        self.canvas.create_text(8, 8, anchor="nw", fill="#ddd",
                                text=f"#{t.id} · {_('Bild')} {t.frame + 1} · {os.path.basename(t.file or '')} · "
                                     f"{_(CLS_TXT[t.cls])} {t.shower}" + _measures_txt(t))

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
        # a hidden step tab has no canvas size yet: fit again once the canvas is shown (<Configure>)
        st["refit"] = not self.ov.winfo_ismapped() or self.ov.winfo_width() <= 1
        cw, ch = max(50, self.ov.winfo_width()), max(50, self.ov.winfo_height())
        pw, ph = img.size
        z = min(cw / pw, ch / ph)
        st.update(z=z, ox=(pw - cw / z) / 2, oy=(ph - ch / z) / 2)

    def _ov_configure(self):
        if self._ov.get("refit"):
            self._ov_fit()
        self._ov_draw()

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
        from PIL import Image
        ImageTk = desktop.image_module()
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

    def _master_stem(self, mode=None, p=None, filt=None):
        p = p or self._params()
        return M.master_stem(self.v_mname.get(), getattr(self, "name", None) or "serie", mode or self.v_mode.get(),
                             p.shower, self.v_filter.get() if filt is None else filt)

    def _fg(self):
        """Foreground mode key; only the registered master uses it (change ssss-sky-fill)."""
        return self.cb_fg.key("keep") if hasattr(self, "cb_fg") else "keep"

    def _set_fg(self, key):
        if not self.cb_fg.set_key(key):
            self.cb_fg.set_key("keep")
        self._fg_state()

    def _fg_state(self):
        if not hasattr(self, "nf_horizon"):
            return
        reg = self.v_mode.get() == "registriert"
        self.cb_fg.configure(state="readonly" if reg else "disabled")
        on = "normal" if reg and self._fg() == "fill" else "disabled"
        self.nf_fill.entry.configure(state=on)
        self.nf_horizon.entry.configure(state=on)
        if hasattr(self, "cb_content"):
            self.cb_content.configure(state="readonly" if reg else "disabled")
            lay = reg and self._content() != "composite" and self._fmt() != "fit"
            self.cb_stretch.configure(state="readonly" if lay else "disabled")
        if hasattr(self, "chk_facets"):
            self.chk_facets.configure(state="normal" if reg else "disabled")
            self.cb_focal.configure(state="normal" if reg and self.v_facets.get() else "disabled")

    def _content(self):
        """Content key of the registered master as chosen (change ssss-meteor-only-master)."""
        return self.cb_content.key("composite") if hasattr(self, "cb_content") else "composite"

    def _content_eff(self):
        """Content the next build writes: the unregistered master is always the composite."""
        return self._content() if self.v_mode.get() == "registriert" else "composite"

    def _set_content(self, key):
        if not self.cb_content.set_key(key):
            self.cb_content.set_key("composite")
        self._fg_state()

    def _stretch(self):
        """Stretch key of the meteor-only TIF."""
        return self.cb_stretch.key("linear") if hasattr(self, "cb_stretch") else "linear"

    def _set_stretch(self, key):
        if not self.cb_stretch.set_key(key):
            self.cb_stretch.set_key("linear")

    def _focal(self):
        """Facet focal length in mm (free value in the combobox, read as a number; 24 when invalid)."""
        try:
            v = float(self.cb_focal.get().replace(",", "."))
        except (ValueError, tk.TclError):
            return 24.0
        return v if 4.0 <= v <= 400.0 else 24.0

    def _focal_label(self):
        from ssss.facet_master import angles_text
        self.lbl_focal.configure(text=angles_text(self._focal()))

    def _fill_opts(self):
        return dict(frames=int(self.nf_fill.get(6)), horizon_deg=float(self.nf_horizon.get(5.0)))

    def _fmt(self):
        return self.cb_fmt.key("both")

    def _set_fmt(self, key):
        if not self.cb_fmt.set_key(key):
            self.cb_fmt.set_key("both")

    def _depth(self):
        return self.cb_depth.key(16)

    def _set_depth(self, d):
        if not self.cb_depth.set_key(d):
            self.cb_depth.set_key(16)

    @staticmethod
    def _master_files(stem, fmt):
        """Files a master build writes (main file first)."""
        return {"both": [stem + ".fit", stem + ".tif"], "fit": [stem + ".fit"], "tif": [stem + ".tif"]}[fmt]

    @classmethod
    def _content_files(cls, stem, fmt, content="composite"):
        """Master files for a content key (change ssss-meteor-only-master), main file first."""
        names = [] if content == "meteors" else cls._master_files(stem, fmt)
        return names + ([] if content == "composite" else cls._master_files(stem + LAYER_SUFFIX, fmt))

    def _mname_preview(self):
        if not hasattr(self, "lbl_mname") or not hasattr(self, "cb_depth"):
            return
        try:
            stem = M.master_stem(self.v_mname.get(), getattr(self, "name", None) or "serie", self.v_mode.get(),
                                 self._shower(), bool(self.v_filter.get()))
        except tk.TclError:
            return
        fmt = self._fmt()
        self.cb_depth.configure(state="disabled" if fmt == "fit" else "readonly")
        content = self._content_eff()
        parts = ([] if content == "meteors" else [(stem, self._fill_on(), False)]) + \
            ([] if content == "composite" else [(stem + LAYER_SUFFIX, False, self._stretch() == "asinh")])
        names = []
        for st, alpha, asinh in parts:
            n = self._master_files(st, fmt)
            if fmt != "fit":
                n[-1] += f" ({self._depth()} Bit" + (", Alpha" if alpha else "") + (", asinh" if asinh else "") + ")"
            names += n
        if self._fill_on() and content != "meteors":
            names.append(stem + SKY_MASK_SUFFIX)
        self.lbl_mname.configure(text=_("Wird gespeichert als: {f}", f=" · ".join(names)))

    def _fill_on(self):
        return self.v_mode.get() == "registriert" and self._fg() == "fill"

    def _build_target(self, stem, fmt):
        """FIT the builders write: the final file, or a temporary one when only a TIF is kept."""
        if fmt == "tif":
            os.makedirs(os.path.join(self.out_dir, "work"), exist_ok=True)
            return os.path.join(self.out_dir, "work", "master_tmp.fit")
        return os.path.join(self.out_dir, stem + ".fit")

    def _finish_master(self, w, fit, stem, fmt, depth, mask=None, content="composite", stretch="linear"):
        """Write the TIF (by SSSS, without Siril) and drop the temporary FIT. mask: sky mask PNG of a filled
        master, written into the composite TIF as alpha. content / stretch (change ssss-meteor-only-master):
        the meteor-only layer next to `fit` gets its own TIF, asinh-stretched on request; its FIT stays linear.
        -> written files, main first"""
        from aaaa_common.imgops import write_tiff
        from ssss import sky_master as S
        parts = ([] if content == "meteors" else [(fit, stem, mask, "linear")]) + \
            ([] if content == "composite" else [(S.meteor_layer_path(fit), stem + LAYER_SUFFIX, None, stretch)])
        files = []
        for src, st, msk, strc in parts:
            names = [os.path.join(self.out_dir, f) for f in self._master_files(st, fmt)]
            if fmt in ("both", "tif"):
                data, _hdr = read_fits(src)
                alpha = None
                if msk and os.path.isfile(msk):
                    from ssss.sky_fill import read_mask_png
                    alpha = read_mask_png(msk)
                    if alpha.shape != data.shape[-2:]:
                        alpha = None
                if strc == "asinh":
                    from ssss.meteor_layer import stretch_asinh
                    data = stretch_asinh(data)
                write_tiff(names[-1], data, depth, alpha=alpha)
                w.log(_("TIF ({d} Bit): {f}", d=depth, f=names[-1])
                      + (_(" – mit Alphakanal") if alpha is not None else "")
                      + (_(" – asinh-gestreckt") if strc == "asinh" else ""))
            files += names
            if fmt == "tif":
                try:
                    os.remove(src)
                except OSError:
                    pass
        if mask and os.path.isfile(mask):
            files.append(mask)
        return files

    def _master(self):
        if not self.trails or self.worker.busy():
            return

        mode, ref_src, p = self.v_mode.get(), self.v_ref.get().strip() or None, self._params()
        filt = bool(self.v_filter.get())
        normalize = self.v_normalize.get()
        rotate = mode == "registriert" and self.v_rotate.get()
        alignment = None
        if rotate and p.shower in M.SHOWERS:
            try:
                limit = float(self.v_rotation_limit.get().replace(",", "."))
                if not 0 <= limit <= 90:
                    raise ValueError
            except ValueError:
                messagebox.showerror("SSSS", _("Bitte einen Drehwinkel von 0 bis 90° eingeben."), parent=self.top)
                return
            alignment = M.SHOWERS[p.shower], limit
        if (filt or rotate) and p.shower not in M.SHOWERS:
            messagebox.showerror("SSSS", _("Bitte in Schritt 2 einen Meteorstrom wählen."), parent=self.top)
            return
        if normalize and self.batch is not None and self.siril is None:
            messagebox.showerror("SSSS", _("Der Sternabgleich für RAW-Dateien braucht Siril."), parent=self.top)
            return
        if mode == "registriert" and self.siril is None:
            messagebox.showerror("SSSS", _("Der registrierte Master braucht Siril (Plate-Solve)."), parent=self.top)
            return
        stem = self._master_stem(mode, p, filt)
        fmt, depth = self._fmt(), self._depth()
        content, stretch = self._content_eff(), self._stretch()
        names = self._content_files(stem, fmt, content) + \
            ([stem + SKY_MASK_SUFFIX] if self._fill_on() and content != "meteors" else [])
        exist = [f for f in names if os.path.isfile(os.path.join(self.out_dir, f))]
        if self.v_mname.get().strip() and exist:
            if not messagebox.askyesno("SSSS", _("{f} gibt es schon. Überschreiben?", f=", ".join(exist)),
                                       parent=self.top):
                return
        self._store_lens()

        def job(w):
            os.makedirs(self.out_dir, exist_ok=True)
            if mode == "registriert":
                return self._sky_master_job(w, ref_src, p, filt, stem, fmt, depth, content, stretch, alignment, normalize)
            out = self._build_target(stem, fmt)
            source_of = self._source_of()
            trails = self.trails
            if filt:
                trails = self._filter_unregistered(w, p, source_of)
            scales = None
            if normalize:
                from ssss import sky_master as S
                from ssss.star_normalization import factors
                frames = {t.frame for t in trails if t.selected}
                wcs = {}
                if self.batch is not None:
                    from aaaa_common.siril_adapter import SirilRunner
                    runner = SirilRunner(self.siril, w.log, w.progress)
                    runner.cancel = w.cancel
                    load = S.SkySolver(runner, os.path.join(self.out_dir, "sky"), w.log).load_frame
                    wcs = S.frame_wcs_map(self.out_dir, source_of, frames)
                else:
                    def load(path):
                        return read_fits(path)[0]
                scales = factors(frames, source_of, load, w.log, w.cancel, wcs)
            if self.batch is not None:
                M.build_master_from_crops(trails, out, self.header, log=w.log, scales=scales)
            else:
                M.build_master(self.files, trails, self.ref, out, self.header, w.log, scales=scales)
            M.sync_frames(self.trails, source_of, os.path.join(self.out_dir, FRAMES_DIR), w.log)
            M.save_csv(os.path.join(self.out_dir, f"{self.name}_spuren.csv"), self.trails)
            return self._finish_master(w, out, stem, fmt, depth)

        def done(ok, r):
            if not ok:
                if r is not None:
                    messagebox.showerror("SSSS", str(r), parent=self.top)
                return
            self.logp.write(_("Meteor-Master: {f}", f=", ".join(r)))
            self._fill()
            if mode == "registriert":
                self.master_last = os.path.basename(r[0])
                self._update_steps()
                if p.shower in M.SHOWERS:
                    self._show_check()
                    self.steps.select(4)
            self._save_project()
        self.worker.start(job, on_done=done, title="Meteor-Master …")

    def _filter_log(self, w, p, keep, off, nowcs):
        w.log(_("Strom-Filter {s} (≤ {tol:g}°): {k} Spuren im Master, {o} abseits des Radianten, {n} ohne WCS – "
                "die Auswahl bleibt unverändert", s=_(p.shower), tol=p.radiant_tol, k=len(keep), o=len(off),
                n=len(nowcs)))

    def _filter_unregistered(self, w, p, source_of):
        """Shower filter without a new plate solve: WCS from an earlier registered run or the solved image."""
        from ssss import sky_master as S
        times = {t.frame: t.time for t in self.trails}
        wmap = S.frame_wcs_map(self.out_dir, source_of, sorted(times), times)
        if wmap:
            wcs_of = wmap.get
        elif self.header is not None and "CTYPE1" in self.header:
            from astropy.wcs import WCS
            one = WCS(self.header, naxis=2)
            wcs_of = lambda _f: one  # noqa: E731
        else:
            raise RuntimeError(_("Der Strom-Filter braucht die Himmelsausrichtung: zuerst einen registrierten "
                                 "Master erstellen oder ein gelöstes Bild angeben."))
        M.assign_radiant(self.trails, p, wcs_of, set_class=False)
        keep, off, nowcs = M.filter_shower(self.trails, p, wcs_of)
        self._filter_log(w, p, keep, off, nowcs)
        self._require_trails(keep, p)
        return keep

    @staticmethod
    def _require_trails(keep, p):
        if not keep:
            raise RuntimeError(_("Nach dem Strom-Filter {s} bleibt keine Spur übrig – kein Master geschrieben.",
                                 s=_(p.shower)))

    def _sky_master_job(self, w, ref_src, p, filt=False, stem=None, fmt="both", depth=16, content="composite",
                        stretch="linear", alignment=None, normalize=False):
        """Registered master: solve the hit frames, warp the crops into the reference frame's sky geometry,
        then draw the radiant check."""
        from ssss import sky_master as S
        from aaaa_common.siril_adapter import SirilRunner
        if not any(t.selected and t.extra.get("crop") for t in self.trails):
            raise RuntimeError(_("Der registrierte Master braucht gespeicherte Spurausschnitte (Eingang "
                                 "„Ordner mit RAW-Dateien“)."))
        r = SirilRunner(self.siril, w.log, w.progress)
        r.cancel = w.cancel
        source_of = self._source_of()
        stem = stem or f"{self.name}_meteor_master_registriert"
        target = self._build_target(stem, fmt)
        main = os.path.join(self.out_dir, self._content_files(stem, fmt, content)[0])
        mode = self._plan_mode()
        plan = dict(mode=mode)
        if mode != "hits":
            if self.batch is not None:
                files = list(self.batch.files or [])
                plan.update(sources={i: f for i, f in enumerate(files)}, patterns=self.batch.patterns())
                if not plan["patterns"]:
                    w.log(_("Keine Sternmuster aus der Erkennung (älterer Lauf) – nur Prüfbilder, keine "
                            "Sprungkandidaten"))
            else:
                plan.update(sources={i: f for i, f in enumerate(self.files)}, patterns=None)
        got = {}

        def keep(trails, wcs_of):
            got["wcs_of"] = wcs_of
            M.assign_radiant(trails, p, wcs_of, set_class=False)
            if not filt:
                return trails
            k, off, nowcs = M.filter_shower(trails, p, wcs_of)
            self._filter_log(w, p, k, off, nowcs)
            self._require_trails(k, p)
            return k
        fg = self._fg()
        mask = (os.path.join(self.out_dir, stem + SKY_MASK_SUFFIX) if fg == "fill" and content != "meteors"
                else None)                         # the sky mask belongs to the composite
        if fg == "fill" and mode == "hits":
            w.log(_("Himmel füllen: Plate-Solve „nur Trefferbilder“ – gefüllt wird nur aus Trefferbildern"))
        out, _info, skipped, _ref = S.sky_master(self.trails, source_of, r, self.out_dir, target, w.log,
                                                 w.progress, ref_source=ref_src, plan=plan, keep=keep, foreground=fg,
                                                 fill=self._fill_opts(), mask_path=mask, content=content,
                                                 meteor_path=S.meteor_layer_path(target), alignment=alignment,
                                                 normalize=normalize)
        if mask and not os.path.isfile(mask):
            mask = None
        times = {t.frame: t.time for t in self.trails}
        wmap = S.frame_wcs_map(self.out_dir, source_of, sorted(times), times)
        # Preserve the exact selection used for this master and its check image.
        M.review_radiant(self.trails, p, wcs=wmap, info_only=True)
        M.sync_frames(self.trails, source_of, os.path.join(self.out_dir, FRAMES_DIR), w.log)
        M.save_csv(os.path.join(self.out_dir, f"{self.name}_spuren.csv"), self.trails)
        # radiant check of the trails that went into this master
        wcs_of = got.get("wcs_of") or wmap.get
        skip = {t.id for t in skipped}
        used = [t for t in self.trails if t.selected and t.extra.get("crop") and t.id not in skip
                and wcs_of(t.frame) is not None and (not filt or M.on_radiant(t, p, wcs_of(t.frame)))]
        try:
            self._radiant_check(w, out, used, wcs_of, p, source_of, main)
        except Exception as e:  # noqa: BLE001 – the master itself is written; the check is an extra
            w.log(_("Radiant-Kontrolle nicht erstellt: {e}", e=e))
        if self.v_facets.get():
            self._facet_split(w, out, mask, used, wcs_of)
        return self._finish_master(w, target, stem, fmt, depth, mask, content, stretch)

    def _facet_split(self, w, master_fit, mask, used, wcs_of):
        """Facets of the registered master for the panorama (FFFF use A); errors do not stop the master."""
        from astropy.io import fits
        from astropy.wcs import WCS
        from ssss import facet_master as FM
        from ssss import sky_master as S
        try:
            ref_wcs = WCS(fits.getheader(master_fit), naxis=2)
            ends = []
            for t in used:
                wf = wcs_of(t.frame)
                if wf is not None:
                    u, v = S.frame_to_ref(wf, ref_wcs, [t.x0, t.x1], [t.y0, t.y1])
                    ends.append((f"{os.path.basename(t.file or '')} #{t.id}", (u[0], v[0]), (u[1], v[1])))
            FM.split_master(master_fit, os.path.join(self.out_dir, FM.FACET_DIR), self._focal(),
                            mask_png=mask, trails=ends, log=w.log)
        except Exception as e:  # noqa: BLE001
            w.log(_("Kacheln nicht erstellt: {e}", e=e))

    def _radiant_check(self, w, master, used, wcs_of, p, source_of, main=None):
        """Check image of the master FIT `master`, named after the kept main file `main` (FIT or TIF)."""
        from astropy.io import fits
        from astropy.wcs import WCS
        from ssss import radiant_check as RC
        if p.shower not in M.SHOWERS:
            return
        ref_wcs = WCS(fits.getheader(master), naxis=2)
        kinds = RC.wcs_kinds(self.out_dir, sorted({t.frame for t in used}), source_of)
        main = main or master
        jpg, _meta = RC.paths(main)
        geo = RC.render(master, lambda sc, sh: RC.geometry(used, wcs_of, ref_wcs, p.shower, p.radiant_tol, sh, sc,
                                                           kinds), jpg)
        RC.save_meta(main, geo, [t.id for t in used])
        s = geo["summary"]
        w.log(_("Radiant-Kontrolle: {m} von {n} Spuren im Strom, {o} abseits -> {f}", m=s["members"], n=s["n"],
                o=s["off"], f=jpg))
