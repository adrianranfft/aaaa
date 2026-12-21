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
from ssss import fp_filters as F
from ssss import meteors as M
from aaaa_common.i18n import _, LANGUAGES
from aaaa_common.imgops import is_dummy, read_fits, write_fits
from ssss import project as SP
from ssss import review_tabs as RT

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
1. Eingang wählen: Ordner mit registrierten FITS oder Ordner mit RAW-Dateien – oder ein gespeichertes \
SSSS-Projekt öffnen.
2. „Erkennen“ starten. SSSS sucht Spuren im Differenzbild (Bild − Vergleichsbild) und ordnet sie ein.
3. Die Liste durchgehen und Treffer an- oder abwählen. Rechts oben steht der Ausschnitt um die Spur, \
rechts unten das ganze Bild mit allen Spuren rot markiert.
4. „Meteor-Master erstellen“ fasst die angewählten Spuren zu einem Bild zusammen.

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


class MeteorWindow:
    def __init__(self, top, siril=None):
        self.top, self.siril = top, siril
        self.project_path = None    # ssss_project.json of the open run
        self.ref_path = None        # comparison image of a FITS-folder run (meteors/work/ref.fit)
        top.title(_("SSSS – Meteore: Erkennung und Meteor-Master"))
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
        self.v_src = tk.StringVar(value="folder")
        U.help_label(src, "SSSS-Projekt", "Ein früherer Lauf mit Einstellungen und deiner Auswahl. Die Liste "
                                          "zeigt die zuletzt benutzten Projekte.", row=0, column=0, sticky="w")
        self.v_project = tk.StringVar()
        self.cb_project = ttk.Combobox(src, textvariable=self.v_project, state="readonly", width=50)
        self.cb_project.grid(row=0, column=1, sticky="ew", padx=6, pady=(0, 4))
        self.cb_project.bind("<<ComboboxSelected>>", lambda _e: self._open_recent())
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
        sf = ttk.Frame(par)
        sf.grid(row=2, column=3, sticky="w")
        U.help_label(sf, "Strenge", STRICT_TIP, row=0, column=0, sticky="w", padx=(10, 4))
        self.cb_strict = ttk.Combobox(sf, state="readonly", width=11, values=[_(n) for n in F.LEVEL_NAMES])
        self.cb_strict.current(F.LEVEL_NAMES.index("normal"))
        self.cb_strict.grid(row=0, column=1, sticky="w")
        self.cb_strict.bind("<<ComboboxSelected>>", lambda _e: self._on_strictness())
        U.help_label(par, "Kerne (0 = auto)", "Wie viele Bilder gleichzeitig ausgewertet werden. 0 = automatisch: "
                                              "Prozessorkerne − 1, begrenzt durch den freien Arbeitsspeicher "
                                              "(etwa 2,5 GB pro Kern bei 45 MP). 1 = nacheinander.",
                     row=2, column=4, sticky="w", padx=(10, 4))
        self.nf_workers = U.NumberField(par, 0, int, lo=0, hi=64, width=6)
        self.nf_workers.entry.grid(row=2, column=5, sticky="w")
        memf = ttk.Frame(par)                       # columns 7–9 of this row hold the buttons
        memf.grid(row=2, column=6, sticky="w")
        U.help_label(memf, "RAM-Anteil (%)", "Wie viel des gerade freien Arbeitsspeichers SSSS für gleichzeitige "
                                             "Arbeit einplanen darf. Vor jedem Schritt (Median, FWHM, Erkennung) "
                                             "wird neu gemessen; passen weniger Aufgaben hinein, laufen weniger "
                                             "gleichzeitig. Kleiner = sicherer neben Siril, aber langsamer.",
                     row=0, column=0, sticky="w", padx=(10, 4))
        self.nf_mem = U.NumberField(memf, 55, int, lo=10, hi=90, width=6)
        self.nf_mem.entry.grid(row=0, column=1, sticky="w")
        mf = ttk.Frame(par)
        mf.grid(row=3, column=0, columnspan=10, sticky="w", pady=(2, 0))
        U.help_label(mf, "Meteor-Master", "Unregistriert: jede Spur bleibt, wo sie im eigenen Bild war – für "
                                          "nachgeführte Aufnahmen oder als Komposit über dem Vordergrund. "
                                          "Registriert: jede Spur wird an ihre Himmelsposition im Referenzbild "
                                          "verschoben, alle Meteore zeigen auf den Radianten. Dafür wird jedes "
                                          "Trefferbild mit Siril gelöst (Plate-Solve, wird gespeichert).",
                     row=0, column=0, sticky="w")
        self.v_mode = tk.StringVar(value="unregistriert")
        self.v_mode.trace_add("write", lambda *_a: self._schedule_sync())
        ttk.Radiobutton(mf, text="unregistriert", value="unregistriert", variable=self.v_mode).grid(
            row=0, column=1, padx=(8, 0))
        ttk.Radiobutton(mf, text="registriert (Himmel)", value="registriert", variable=self.v_mode).grid(
            row=0, column=2, padx=(8, 0))
        U.help_label(mf, "Referenzbild", "Bild, dessen Himmelsausschnitt und Hintergrund der registrierte "
                                         "Master bekommt. Leer = automatisch: das gelöste Trefferbild mit den "
                                         "meisten Sternen aus der Mitte der Nacht.",
                     row=0, column=3, sticky="w", padx=(16, 4))
        self.v_ref = tk.StringVar()
        self.v_ref.trace_add("write", lambda *_a: self._schedule_sync())
        ttk.Entry(mf, textvariable=self.v_ref, width=36).grid(row=0, column=4, sticky="w")
        ttk.Button(mf, text="Wählen …", command=self._pick_ref).grid(row=0, column=5, padx=4)
        U.help_label(mf, "Brennweite (mm, 0 = auto)", LENS_FOCAL_TIP, row=0, column=6, sticky="w", padx=(16, 4))
        self.nf_focal = U.NumberField(mf, 0.0, float, lo=0, hi=2000, width=6)
        self.nf_focal.entry.grid(row=0, column=7, sticky="w")
        U.help_label(mf, "Projektion", LENS_PROJ_TIP, row=0, column=8, sticky="w", padx=(12, 4))
        self.cb_proj = ttk.Combobox(mf, state="readonly", width=9, values=list(PROJ_TXT))
        self.cb_proj.current(0)
        self.cb_proj.grid(row=0, column=9, sticky="w")
        U.help_label(mf, "Objektiv (DDDD)", LENS_DDDD_TIP, row=0, column=10, sticky="w", padx=(12, 4))
        self._lens_ids = self._dddd_lenses()
        self.cb_lens = ttk.Combobox(mf, state="readonly", width=22, values=[_(LENS_AUTO)] + list(self._lens_ids))
        self.cb_lens.current(0)
        self.cb_lens.grid(row=0, column=11, sticky="w")
        U.help_label(mf, "Plate-Solve", PLAN_TIP, row=1, column=0, sticky="w", pady=(4, 0))
        self.cb_plan = ttk.Combobox(mf, state="readonly", width=30, values=[_(k) for k in PLAN_TXT])
        self.cb_plan.current(0)
        self.cb_plan.grid(row=1, column=1, columnspan=3, sticky="w", padx=(8, 0), pady=(4, 0))
        self._lens_folder = None
        for var in (self.v_dir, self.v_raw, self.v_src):
            var.trace_add("write", lambda *_a: self._load_lens())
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
        cols = ("sel", "frame", "file", "time", "cls", "shower", "len", "dist", "note")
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
                        ("note", "Hinweis", 160)):
            self.tv.heading(c, text=t)
            self.tv.column(c, width=w, stretch=c == "note", anchor="w" if c in ("file", "time", "note") else "center")
        self.tv.pack(fill="both", expand=True)
        self.tv.bind("<<TreeviewSelect>>", lambda _e: self._show())
        self.tv.bind("<Double-1>", lambda _e: self._mark(True))
        kl = ttk.Frame(lf)
        kl.pack(fill="x", pady=(4, 0))
        ttk.Label(kl, text=KEYS_LINE, style="Muted.TLabel").pack(side="left")
        self.v_advance = tk.BooleanVar(value=False)
        ca = ttk.Checkbutton(kl, text="Nach Auswahl weiter", variable=self.v_advance)
        ca.pack(side="right")
        U.tip(ca, "Nach M oder U springt die Liste zur nächsten Spur.")
        bb = ttk.Frame(lf)
        bb.pack(fill="x", pady=4)
        ttk.Button(bb, text="Markieren (M)", command=lambda: self._mark(True)).pack(side="left")
        ttk.Button(bb, text="Abwählen (U)", command=lambda: self._mark(False)).pack(side="left", padx=(4, 0))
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
        return list(PLAN_TXT.values())[max(0, self.cb_plan.current())]

    def _set_plan_mode(self, mode):
        vals = list(PLAN_TXT.values())
        self.cb_plan.current(vals.index(mode) if mode in vals else 0)

    def _lens_choice(self):
        i = self.cb_lens.current()
        return list(self._lens_ids.values())[i - 1] if i > 0 else ""

    def _set_lens_choice(self, ref):
        names = [n for n, i in self._lens_ids.items() if ref and (i == ref or n == ref)]
        self.cb_lens.current(1 + list(self._lens_ids).index(names[0]) if names else 0)

    def _load_lens(self):
        """Show the user values of the input folder's lens file."""
        d = self._lens_dir()
        if d == self._lens_folder:
            return
        self._lens_folder = d
        from aaaa_common import lens_sidecar as LS
        e = LS.read(d) if d else {}
        self.nf_focal.set(LS._num(e.get("focal_mm")))
        vals = list(PROJ_TXT.values())
        self.cb_proj.current(vals.index(e.get("projection")) if e.get("projection") in vals else 0)
        self._set_lens_choice(str(e.get("lens", "") or ""))

    def _store_lens(self):
        """Write changed lens fields to the input folder's lens file (originals stay untouched)."""
        d = self._lens_dir()
        if not d:
            return
        from aaaa_common import lens_sidecar as LS
        proj = list(PROJ_TXT.values())[max(0, self.cb_proj.current())]
        try:
            if LS.set_user(d, focal_mm=self.nf_focal.get(0.0), projection=proj, lens=self._lens_choice()):
                self.logp.write(_("Objektivdatei gespeichert: {f}", f=LS.path_for(d)))
        except OSError as e:
            self.logp.write(_("Objektivdatei nicht gespeichert: {e}", e=e))

    def _params(self):
        p = M.Params(shower=self.v_shower.get())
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

    def _detect(self, restart=False):
        if self.worker.busy():
            return
        if self.v_src.get() == "raw":
            return self._detect_raw(restart)
        if not self._confirm_replace(self.v_dir.get().strip()):
            return
        self._store_lens()
        p = self._params()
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
            self.files, self.ref, self.ref_path, self.header = [], None, None, None
            self.out_dir, self.name = out_dir, name
            self._save_project()
            n = {c: sum(t.cls == c for t in self.trails) for c in M.CLASSES}
            self.logp.write(_("Gefunden: {m} Meteore, {s} Satelliten, {f} Flugzeuge, {u} unsicher, {a} Artefakte",
                              m=n["meteor"], s=n["satellit"], f=n["flugzeug"], u=n["unsicher"], a=n["artefakt"]))
            self._ov.update(frame=None, img=None)
            self._crop_cache.clear()
            self._fill(focus_first=True)
        self.worker.start(job, on_done=done, title="RAW-Batches …")

    # ------------------------------------------------------------------ list
    @staticmethod
    def _values(t):
        return (("☑" if t.selected else "☐") + (" ✓" if RT.is_confirmed(t) else ""), t.frame + 1, os.path.basename(t.file or ""),
                t.time[:19].replace("T", " "), _(CLS_TXT[t.cls]),
                t.shower, f"{t.length:.0f}", f"{t.radiant_dist:.1f}" if t.radiant_dist >= 0 else "–", _(t.note))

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
        self.tv.delete(*self.tv.get_children())
        self._by_id = {str(t.id): t for t in self.trails}
        for t in self.trails:
            if pred(t):
                self.tv.insert("", "end", iid=str(t.id), values=self._values(t))
        self._tab_titles()
        keep = [s for s in sel if self.tv.exists(s)]
        kids = self.tv.get_children()
        if (focus_first or first_row) and kids:
            keep = [kids[0]]
        if keep:
            self.tv.selection_set(keep)
            self.tv.focus(keep[0])
            self.tv.see(keep[0])
        elif first_row:
            self.canvas.delete("all")                # empty tab: no cutout of a trail from another tab
            self._status()
        if focus_first or first_row:
            self.tv.focus_set()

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
        i = self.cb_strict.current()
        return F.LEVEL_NAMES[i] if 0 <= i < len(F.LEVEL_NAMES) else "normal"

    def _set_strictness(self, level):
        self.cb_strict.current(F.LEVEL_NAMES.index(F.level_name(level)))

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
        n = M.reclassify(self.trails, shape, p, level, wcs)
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
        rev = {_(v): k for k, v in CLS_TXT.items()}
        c = rev.get(self.v_cls.get())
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
            params=asdict(self._params()), strictness=self._strictness(),
            workers=self.nf_workers.get(0), mem_budget=self.nf_mem.get(55),
            batch=dict(size=self.nf_batch.get(40), overlap=self.nf_overlap.get(4),
                       register=bool(self.v_register.get()), prefetch=bool(self.v_prefetch.get())),
            master=dict(mode=self.v_mode.get(), ref=self.v_ref.get().strip(), plan=self._plan_mode()),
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
        self._recent = {os.path.dirname(os.path.dirname(p)): p for p in lst}
        self.cb_project.configure(values=list(self._recent))
        cur = self.project_path and os.path.dirname(os.path.dirname(self.project_path))
        self.v_project.set(cur or "")

    def _open_recent(self):
        p = getattr(self, "_recent", {}).get(self.v_project.get())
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
        self.v_shower.set(p.shower)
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
        self._fill(focus_first=True)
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
        lang = {n: k for k, n in LANGUAGES}.get(self.v_lang.get(), "de")
        if lang == i18n.LANG:
            return
        keep = dict(src=self.v_src.get(), dir=self.v_dir.get(), raw=self.v_raw.get(),
                    wcs=self.v_wcs.get(), shower=self.v_shower.get(), register=self.v_register.get(),
                    advance=self.v_advance.get(), prefetch=self.v_prefetch.get(), workers=self.nf_workers.get(0),
                    mem=self.nf_mem.get(55),
                    mode=self.v_mode.get(), ref=self.v_ref.get(),
                    batch=self.nf_batch.get(40), overlap=self.nf_overlap.get(4),
                    nf={k: nf.get(0) for k, nf in self.nf.items()}, sel=self.tv.selection(),
                    focal=self.nf_focal.get(0.0), proj=self.cb_proj.current(), lens=self._lens_choice(),
                    plan=self._plan_mode(), strict=self._strictness())
        i18n.set_language(lang)
        cfg = U.load_config()
        cfg["language"] = lang
        U.save_config(cfg)
        for c in self.top.winfo_children():
            c.destroy()
        self._help = None
        self._build()
        self.top.title(_("SSSS – Meteore: Erkennung und Meteor-Master"))
        for var, k in ((self.v_src, "src"), (self.v_dir, "dir"), (self.v_raw, "raw"),
                       (self.v_wcs, "wcs"), (self.v_shower, "shower"), (self.v_register, "register"),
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
        self.cb_proj.current(max(0, keep["proj"]))
        self._set_lens_choice(keep["lens"])
        self._set_plan_mode(keep["plan"])
        self._set_strictness(keep["strict"])
        self.worker.logp = self.logp
        self._fill()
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
        from PIL import Image, ImageTk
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
        self._store_lens()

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
            self._save_project()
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
        out, _info, _skipped, _ref = S.sky_master(self.trails, source_of, r, self.out_dir, out, w.log, w.progress,
                                                  ref_source=ref_src, plan=plan)
        times = {t.frame: t.time for t in self.trails}
        wmap = S.frame_wcs_map(self.out_dir, source_of, sorted(times), times)
        M.assign_radiant(self.trails, p, wmap, set_class=False)
        M.sync_frames(self.trails, source_of, os.path.join(self.out_dir, FRAMES_DIR), w.log)
        M.save_csv(os.path.join(self.out_dir, f"{self.name}_spuren.csv"), self.trails)
        from aaaa_common import siril_cmds as C
        r.run(C.load(out))
        r.run(C.savetif(os.path.splitext(out)[0]))
        return [out, os.path.splitext(out)[0] + ".tif"]
