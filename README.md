# AAAA – Adrian's Awesome Astro Apps (Version 0.2.0)

Python-Skripte für Siril ≥ 1.4 (sirilpy). Jedes Tool heißt nach der Regel „vier gleiche Buchstaben“ (siehe `.claude/rules/tool-naming.md`).

| Tool | Starter | Bedeutung |
|---|---|---|
| **PPPP** (früher WFPPPP, davor PanelStack) | `PPPP_Pano_Panel_Pre_Processor.py` | **P**ano **P**anel **P**re-**P**rocessor: Multi-Panel-Stacking |
| **SSSS** (früher Meteore) | `SSSS_Shooting_Star_Streak_Scanner.py` | **S**hooting **S**tar **S**treak **S**canner: Meteor-Erkennung |
| **TTTT** (früher StarBeautifier) | `TTTT_Tweak_The_Tiny_Twinklers.py` | **T**weak **T**he **T**iny **T**winklers: Sterne zähmen, Glow |
| **DDDD** (früher LensProfiles, Oberfläche „Objektivprofile“) | `DDDD_Distortion_Dossier_Data_Depot.py` | **D**istortion **D**ossier & **D**ata **D**epot: Verzeichnungsprofile messen |
| **WWWW** | `WWWW_Widefield_WCS_Workflow_Wizard.py` | **W**idefield **W**CS **W**orkflow **W**izard: Standard-OSC-Stacking für Weitwinkel mit gelöstem Referenzbild |

## Ordnerstruktur
```
AAAA/
  PPPP_Pano_Panel_Pre_Processor.py  SSSS_Shooting_Star_Streak_Scanner.py
  TTTT_Tweak_The_Tiny_Twinklers.py  DDDD_Distortion_Dossier_Data_Depot.py
  WWWW_Widefield_WCS_Workflow_Wizard.py                                    <- nur Starter (Dateiname = Menütext in Siril)
  aaaa_common/        gemeinsamer Code (i18n, ui_common, siril_adapter, siril_cmds, project, profiles, lensmodel, exif, imgops, stars, profile_check, wcs_transfer)
  pppp/          app_pppp, app_background, app_import, autoimport, calib_match, pano, wcs2pto
  ssss/          meteors (Kern), app_ssss
  dddd/  app_profiles, profile_fit
  tttt/          star_beautifier
  wwww/          pipeline, scale, app_wwww
  tests/  specs/  openspec/  scripts/ (eigenständige Siril-Skripte .ssf)  archive/ (wcs2pto-Original, bis MMMM steht)
```
Tool-Ordner importieren nur aus `aaaa_common/` und sich selbst; einzige Ausnahme: PPPP öffnet das Fenster von DDDD.

## Installation
1. Inhalt der ZIP in einen Ordner im Siril-Skriptverzeichnis kopieren, z. B. `Siril_Scripts/AAAA/`:
   die Starter `PPPP_Pano_Panel_Pre_Processor.py`, `SSSS_Shooting_Star_Streak_Scanner.py`, `TTTT_Tweak_The_Tiny_Twinklers.py`, `DDDD_Distortion_Dossier_Data_Depot.py`, `WWWW_Widefield_WCS_Workflow_Wizard.py` und die Ordner `aaaa_common/`, `pppp/`, `ssss/`, `dddd/`, `tttt/`, `wwww/`.
   Alte Dateien im Siril-Skriptordner löschen, sonst erscheinen Einträge doppelt: `PanelStack.py`, Ordner `panelstack/`, `WFPPPP.py`, `Meteore.py`, `Objektivprofile.py`, `StarBeautifier.py`, `wcs2pto.py`, Ordner `wfpppp/`, `tests/` und die alten `OSC_*.ssf` (liegen jetzt in `scripts/`).
2. In Siril: Skripte → Python-Skripte neu laden (`reloadscripts`).
3. Skripte → Python-Skripte → **PPPP**, **SSSS**, **TTTT**, **DDDD** oder **WWWW**.

Ohne Siril startet die Oberfläche im Trockenlauf: `python PPPP_Pano_Panel_Pre_Processor.py`. Die Siril-Befehle werden dann nur protokolliert.
Einstellungen aus `siril-wfpppp` bzw. `siril-panelstack` werden beim ersten Start nach `siril-pppp` übernommen; TTTT übernimmt seine Presets aus `siril-starbeautifier`.

## Ablauf je Panel (feste Reihenfolge, stabile Schritt-IDs)
| Nr. | ID | Inhalt |
|-----|----|--------|
| 100 | convert | Rohbilder aller Ordner konvertieren |
| 200 | calibrate | Master, Kalibrierung, Cosmetic Correction, Debayer (bei Drizzle CFA), Ordner zusammenführen |
| 300 | register | Referenzbild (Mitte/bestes/manuell), Registrierung mit Objektivprofil (`-disto`), optional Drizzle |
| 400 | stack | Rejection-Stack mit Gewichtung, Autocrop |
| 500 | solve | Stack blind lösen (Astrometry.net, Maßstab aus Profil) |
| 550 | background | milde Hintergrundentfernung, Stützpunkte nur im Himmel (Himmelsmaske) |
| 600 | color | SPCC (Himmel) bzw. Farbfaktoren übernehmen (Vordergrund) |
| 700 | export | Kanal (RGB, Hα, OIII), FIT/TIFF linear, TIFF gestretcht |
| 800 | stars | StarNet: sternlose Ebene + Sternebene |
| 900 | (Projekt) | Hugin-`.pto` mit Startpositionen und Kontrollpunkten |

- In der Panel-Liste hat jeder Schritt eine Statusspalte. Mit Rechtsklick darauf: „Nur …“, „Ab … neu“, „Bis …“.
  Unten wählst du „Schritte von … bis …“.
- Ein Schritt verwirft immer alle späteren Ergebnisse des Panels. Fehlende Vorstufen werden mitgerechnet, zum
  Beispiel wenn sie automatisch gelöscht wurden. Vorher zeigt das Tool an, was passiert.
- `project.json` enthält `schema_version`, `created_with` und je Schritt den Ordnernamen. Ältere Projekte werden
  beim Öffnen nach Rückfrage migriert. Vorher wird eine Sicherung angelegt, nichts wird neu gerechnet.

## Weitere Funktionen
- **Automatischer Import:** Nacht-Ordner lesen, Gruppen nach EXIF und Zeitlücken bilden, je Gruppe schnell
  lösen und benennen (zum Beispiel „Orion-Nebel“), danach Panels und Kalibriersätze anlegen.
- **Hintergrund einstellen:** Vorschau an einem Panel, mit ◀ ▶ durch die Panels klicken, Himmelsmaske bearbeiten,
  Parametersätze auf markierte oder alle Panels übernehmen. Die finale Entfernung läuft am fertigen Panorama.
- **SPCC:** Bei der Kamera den „SPCC-Sensor“ und „SPCC-Sperrfilter“ eintragen, beim Filter den „SPCC-Filter“,
  jeweils genau wie in Sirils Listen (`spcc_list oscsensor`, `spcc_list osclpf`, `spcc_list oscfilter`).
  Schmalbandfilter sind dort als „Schmalband“ markiert und haben eine zugeordnete Farbe.
- **SSSS (eigenes Tool):** liest einen Ordner mit registrierten FITS oder einen Ordner mit RAW-Dateien (ganze
  Meteor-Nächte in Batches). Es findet Spuren, ordnet sie als Meteor, Satellit oder Flugzeug ein und prüft den
  Radianten (z. B. Geminiden). Aus den ausgewählten Meteoren entsteht ein Meteor-Master, unregistriert
  (Kamerageometrie) oder registriert (Himmelsgeometrie). Jeder Lauf wird als SSSS-Projekt
  (`meteors/ssss_project.json`) mit Einstellungen und Auswahl gespeichert und lässt sich wieder öffnen.
- **SSSS-Benchmark:** misst die Erkennung einer Nacht gegen eine Referenz, die mit jeder Prüfung wächst
  (`meteors/ssss_reference.json`). Ablauf, jeweils mit dem Eingangsordner der Nacht:
  1. `python -m ssss.benchmark init <Eingang> <Ordner mit ausgewählten Meteor-Bildern>` – übernimmt die Auswahl
     (unsicher und unvollständig erlaubt; der Ordner wird nur gelesen).
  2. SSSS-Lauf wie gewohnt.
  3. `python -m ssss.benchmark apply <Eingang>` – bei geschlossenem Projekt; schreibt bekannte Urteile ins Projekt
     (Sicherung `ssss_project.json.bak`). Im Review stehen danach nur noch ungeprüfte Spuren unter „Kandidaten“.
  4. Im Review mit M bestätigen und mit U ablehnen (abgelehnte Spuren landen im Reiter „Abgelehnt“).
  5. `python -m ssss.benchmark score <Eingang>` – übernimmt die Entscheidungen in die Referenz und schreibt
     `meteors/benchmark/report.txt`, `history.csv` und Kontaktbögen nur für offene Zweifelsfälle.

  Ungeprüfte Spuren zählen nie als Fehltreffer. Ein falsch ausgewähltes Bild nimmt
  `python -m ssss.benchmark withdraw <Eingang> <Datei>` heraus. `python -m ssss.benchmark summary <Liste.json>` zeigt
  alle Datensätze (Rolle „tuning“ oder „control“) in einer Tabelle.

## WWWW – Weitwinkel-Stacking mit gelöstem Referenzbild
Für einen einzelnen Stack (kein Mosaik). Ordner wie bei Sirils Standardskripten: ein Stack-Ordner mit `lights/` und je nach
Variante `darks/`, `biases/`, `flats/`. Die Variante wird nach den vorhandenen Ordnern vorausgewählt:

| Variante | Ordner | entspricht |
|---|---|---|
| Ohne DBF · nur Lights | lights | `OSC_Preprocessing_WithoutDBF.ssf` |
| Mit DBF · Darks, Bias und Flats | lights, darks, biases, flats | `OSC_Preprocessing.ssf` |
| Mit Flats und Bias · ohne Darks | lights, biases, flats | `OSC_Preprocessing_WithoutDark.ssf` |
| Ohne Flats · nur Darks | lights, darks | `OSC_Preprocessing_WithoutFlat.ssf` |

Ablauf: Master und Kalibrierung wie in den Standardskripten → Referenzbild (Standard: mittleres Bild) mit lokalem
Astrometry.net lösen (Maßstab aus Brennweite/Pixelgröße, SIP, ganzes Bildfeld) → alle Bilder mit dieser Verzeichnung
registrieren (`register -disto=file distortion.wcs`) → stacken mit der Geometrie des Referenzbilds (kein Drizzle, kein
Crop, kein Spiegeln) → WCS des Referenzbilds in den Stack kopieren → `result_<Belichtungszeit>s.fit` und
`wwww_<Datum>.log` im Stack-Ordner. Zwischendateien liegen in `process/` und `masters/`; ein früheres Ergebnis wird nie
überschrieben (`_2`, `_3` …).
Statt das Referenzbild für die Verzeichnung zu lösen, kann ein DDDD-Objektivprofil gewählt werden; scheitert dann das
Lösen, entsteht der Stack trotzdem, nur ohne WCS.
Brennweite und Pixelgröße ermittelt WWWW automatisch nach dem Kalibrieren: Brennweite aus DDDD, EXIF oder dem FITS-Kopf,
Pixelgröße aus DDDD, dem FITS-Kopf (`XPIXSZ`, schreibt Siril beim Konvertieren) oder der Sensorbreite geteilt durch die
Bildbreite. Die Felder dienen nur zum Überschreiben (0 = automatisch). Ohne Maßstab, oder wenn der Solve damit scheitert,
löst WWWW blind über alle Maßstäbe (langsamer).
Voraussetzung: lokales Astrometry.net in Siril eingerichtet (Einstellungen → Astrometrie).
Die Vorlage `scripts/OSC_Preprocessing_WithoutDBF_RefWCS.ssf` mit `scripts/copy_ref_wcs.py` macht dasselbe nur für die
Variante ohne DBF.

## Noch ungeprüft mit echten Daten (bitte beim ersten Lauf beobachten)
- `register -disto=file` mit der selbst erzeugten `.wcs`, „bestes Bild“ (`-2pass` + `seqapplyreg`) mit `-disto`
  sowie Drizzle zusammen mit `-disto`.
- Stützpunkte der Hintergrundentfernung über `set_bgsamples` (Ausrichtung der y-Achse:
  `imgops.SAMPLES_FLIP_Y`).
- SPCC-Namen für die astromodifizierte Z5 und den CLS-CCD in Sirils Datenbank.
- StarNet-Ausgabedateien (`starmask_*`).
- WWWW: ob `register -disto` die Bilder entzerrt und die SIP-Lösung des Referenzbilds deshalb nicht auf den Stack passt
  (Option „SIP übernehmen“, Standard aus), und ob `LIVETIME` im Stack die Gesamtbelichtung enthält.
- Die Startpositionen der `.pto` sind mit Hugins `pano_trafo` an künstlichen Lösungen geprüft
  (Abweichung < 1 px). Den Horizont richtest du in Hugin aus, denn ohne Standort ist das Bezugssystem äquatorial.

## Entwicklung
Kern ohne Siril testbar: `python -m pytest tests` (24 Tests; `tests/test_layout.py` prüft die Ordnerregeln).
Module: `project` (Modell, Schritte, Migration), `siril_cmds` (Befehle), `siril_adapter` (Ablauf), `imgops`
(Autocrop, Farbfaktoren, Himmelsmaske, Kanäle), `pano` + `wcs2pto` (Hugin), `autoimport`, `meteors`, `ssss/project`,
`lensmodel`/`profile_fit`/`profiles` (Objektivprofile). Oberfläche: `app_pppp`, `app_background`, `app_import`,
`app_ssss`, `app_profiles`, `ui_common`, `i18n`. Ordner siehe oben.
