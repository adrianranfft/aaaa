# AAAA – Adrian's Awesome Astro Apps (Version 0.2.0)

Python-Skripte für Siril ≥ 1.4 (sirilpy). Jedes Tool heißt nach der Regel „vier gleiche Buchstaben“ (siehe `.claude/rules/tool-naming.md`).

| Tool | Starter | Bedeutung |
|---|---|---|
| **PPPP** (früher WFPPPP, davor PanelStack) | `PPPP_Pano_Panel_Pre_Processor.py` | **P**ano **P**anel **P**re-**P**rocessor: Multi-Panel-Stacking |
| **SSSS** (früher Meteore) | `SSSS_Shooting_Star_Streak_Scanner.py` | **S**hooting **S**tar **S**treak **S**canner: Meteor-Erkennung |
| **TTTT** (früher StarBeautifier) | `TTTT_Tweak_The_Tiny_Twinklers.py` | **T**weak **T**he **T**iny **T**winklers: Sterne zähmen, Glow |
| **DDDD** (früher LensProfiles, Oberfläche „Objektivprofile“) | `DDDD_Distortion_Dossier_Data_Depot.py` | **D**istortion **D**ossier & **D**ata **D**epot: Verzeichnungsprofile messen |
| **WWWW** | `WWWW_Widefield_WCS_Workflow_Wizard.py` | **W**idefield **W**CS **W**orkflow **W**izard: Standard-OSC-Stacking für Weitwinkel mit gelöstem Referenzbild |
| **FFFF** | `FFFF_Fisheye_Facet_Flattening_Facility.py` | **F**isheye **F**acet **F**lattening **F**acility: gerade Kacheln aus Fisheye-Aufnahmen für Panoramen |

## Ordnerstruktur
```
AAAA/
  PPPP_Pano_Panel_Pre_Processor.py  SSSS_Shooting_Star_Streak_Scanner.py
  TTTT_Tweak_The_Tiny_Twinklers.py  DDDD_Distortion_Dossier_Data_Depot.py
  WWWW_Widefield_WCS_Workflow_Wizard.py  FFFF_Fisheye_Facet_Flattening_Facility.py   <- nur Starter (Dateiname = Menütext in Siril)
  aaaa_common/        gemeinsamer Code (i18n, ui_common, siril_adapter, siril_cmds, project, profiles, lensmodel, exif, imgops, stars, profile_check, wcs_transfer)
  pppp/          app_pppp, app_background, app_import, autoimport, calib_match, pano, wcs2pto
  ssss/          meteors (Kern), app_ssss
  dddd/  app_profiles, profile_fit
  tttt/          star_beautifier
  wwww/          pipeline, scale, app_wwww
  ffff/          geometry, mapping, layout, export, model, app_ffff, __main__ (Kommandozeile)
  tests/  specs/  openspec/  scripts/ (eigenständige Siril-Skripte .ssf)  archive/ (wcs2pto-Original, bis MMMM steht)
```
Tool-Ordner importieren nur aus `aaaa_common/` und sich selbst; Ausnahmen: PPPP öffnet das Fenster von DDDD, SSSS nutzt
den Kern von FFFF (`ffff.geometry`, `ffff.mapping`, `ffff.layout`) für die Kacheln des Meteor-Masters.

## Installation
Alle sechs Starter verwenden PySide6. Für die Umstellung bleibt die frühere Oberfläche über `--tk` erreichbar. Bei FFFF öffnet `--qt` die kompakte Vorschau.

Die [ausführliche Windows-Installationsanleitung](INSTALL.md) erklärt die Siril-Einrichtung, Python-Pakete, Astrometry.net, StarNet und GraXpert sowie den ersten Start aller sechs Tools.

1. Inhalt der ZIP in einen Ordner im Siril-Skriptverzeichnis kopieren, z. B. `Siril_Scripts/AAAA/`:
   die Starter `PPPP_Pano_Panel_Pre_Processor.py`, `SSSS_Shooting_Star_Streak_Scanner.py`, `TTTT_Tweak_The_Tiny_Twinklers.py`, `DDDD_Distortion_Dossier_Data_Depot.py`, `WWWW_Widefield_WCS_Workflow_Wizard.py`, `FFFF_Fisheye_Facet_Flattening_Facility.py` und die Ordner `aaaa_common/`, `pppp/`, `ssss/`, `dddd/`, `tttt/`, `wwww/`, `ffff/`.
   Alte Dateien im Siril-Skriptordner löschen, sonst erscheinen Einträge doppelt: `PanelStack.py`, Ordner `panelstack/`, `WFPPPP.py`, `Meteore.py`, `Objektivprofile.py`, `StarBeautifier.py`, `wcs2pto.py`, Ordner `wfpppp/`, `tests/` und die alten `OSC_*.ssf` (liegen jetzt in `scripts/`).
2. In Siril: Skripte → Python-Skripte neu laden (`reloadscripts`).
3. Skripte → Python-Skripte → **PPPP**, **SSSS**, **TTTT**, **DDDD**, **WWWW** oder **FFFF**.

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
| 900 | (Projekt) | Hugin-`.pto` oder experimentelles PTGui-Legacy-Projekt (`.pts`) |

- **PTGui-Projekt erzeugen** schreibt nach dem TIFF-Export eine eigene Datei
  `900_panorama/<Projekt>.pts` im alten Textformat. Die Angabe `fileversion 11` bezeichnet
  das Legacy-Format. **Der Import ist unbestätigt.** PTGui Trial 13.7 beendete sowohl den
  Stitching-Test als auch den Vorlagentest mit Code 1. Für den bisherigen Ablauf bleibt
  **Hugin-Projekt erzeugen** verfügbar.
- PPPP bevorzugt gestreckte TIFFs und verwendet sonst das erste lesbare TIFF. Bei erfolgreichem
  Import zuerst Bildreihenfolge, Projektion, Sternpunkte und Masken prüfen, dann bei Bedarf
  gestreckte Bilder durch lineare TIFFs gleicher Größe und Ausrichtung ersetzen. Masken
  müssen separat zugeordnet werden. Ohne Treffer enthält die Datei nur die Startgeometrie.
  Fehlende Lösungen oder Profile können zu neutralen Winkeln bzw. 60° Bildfeld führen.
  Unterstützt werden im Export equirektanguläre und zylindrische Panoramen mit
  geradlinig abbildenden Objektiven.
- Mit **+ FITS-Master** fügst du einen fertigen Stack als eigenes Himmelspanel hinzu. Die Datei muss
  am gewählten Ort verfügbar bleiben. PPPP überspringt die Schritte 100 bis 400 und bei nutzbarem
  Himmels-WCS auch Schritt 500. Ist der Master bereits hintergrund- und farbkorrigiert, deaktiviere
  die Hintergrundentfernung und wähle für die Farbe „keine“. Lights-Panels bleiben unverändert.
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
- **SSSS – nur Sternschnuppen:** Beim registrierten Master wählt „Inhalt“ zwischen „Himmel mit Sternschnuppen“
  (wie bisher), „Nur Sternschnuppen (schwarz)“ und „Beides“. Die Datei `<Name>_meteors.fit/.tif` enthält nur die
  Sternschnuppen auf exakt schwarzem Hintergrund, mit dem WCS des Referenzbilds. Je Spur wird der Hintergrund
  abgezogen, und über das Querprofil der Spur wird ausgeblendet, was nicht zur Spur gehört (Rauschen, Sternreste
  daneben). Der Rand fällt weich auf exakt 0 ab. Einbinden in ein anderes Bild mit Screen/Addieren oder über den
  WCS. „TIF gestreckt: asinh“ streckt nur das TIF dieser Ebene (ohne Schwarzpunkt) für bereits gestreckte Bilder;
  das FIT bleibt linear.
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

## FFFF – gerade Kacheln aus Fisheye-Aufnahmen
FFFF rechnet ein Fisheye-Bild in mehrere überlappende, gerade (rektilineare) Kacheln um. Die Kacheln lassen sich in
Hugin oder PTGui leichter verbinden als ein 180°-Fisheye voller Sterne. Läuft mit oder ohne Siril; Eingang FITS, TIF, PNG
oder JPEG (RAW vorher in Siril konvertieren).
- Objektiv: ein passendes DDDD-Profil (exakt), sonst die von SSSS gemessene Objektivform (ZPN), sonst äquidistant. Ohne
  Profil steht in Manifest und Log „approximate“.
- Layout: Sobald ein Bild gewählt ist, entsteht ein Raster aus einer Kleinbild-Brennweite (Standard 24 mm, 3:2, etwa
  25 % Überlappung); verbliebene Lücken, etwa die Bildecken, werden mit Zusatzkacheln gefüllt. Das Raster folgt Bild,
  Objektiv und Brennweite, bis du es bearbeitest oder eine gespeicherte `ffff_layout.json` lädst. „Lücken füllen“
  ergänzt jedes Layout. Gieren dreht nach rechts, Nicken nach oben, Rollen im Uhrzeigersinn.
- Vorschau: die echten Kachelränder auf dem Bild, rot = keine Kachel, blau = mehrfach; sie folgt jeder Änderung von
  selbst. Die in der Tabelle gewählte Kachel ist hervorgehoben, ein Klick ins Bild wählt die Kachel dort.
- Ausgabe: je Kachel ein Ordner mit zeitlich nummerierten 16-Bit-TIF oder FITS (als Siril-Sequenz nutzbar), `mask.png`,
  dazu `ffff_layout.json`, `ffff_run.json`, `ffff_lens.json`, `ffff_manifest.jsonl` und `ffff.log`. „Fortsetzen“
  überspringt fertige Dateien mit demselben Layout. Originale bleiben unverändert.
- Kommandozeile: `python -m ffff preview BILD --out vorschau.png --focal 24` und
  `python -m ffff split ORDNER --out AUSGABE [--layout L] [--format tif|fits] [--dry-run] [--resume]`
  (Rückgabe 0 fertig, 1 teilweise fehlgeschlagen, 2 Konfigurationsfehler, 130 abgebrochen).
- In SSSS (Schritt 4, nur registrierter Master, Standard aus): „Kacheln für das Panorama (FFFF)“ zerlegt den Master
  nach dem Erstellen in `meteors/facets/`. Jede Kachel bekommt ein TAN-WCS aus dem WCS des Masters, ohne neuen
  Plate-Solve. Mit „Vordergrund: Himmel füllen“ trägt jede Kachel die Himmelsmaske als Alphakanal; Kacheln nur mit
  Vordergrund entfallen.

## Noch ungeprüft mit echten Daten (bitte beim ersten Lauf beobachten)
- `register -disto=file` mit der selbst erzeugten `.wcs`, „bestes Bild“ (`-2pass` + `seqapplyreg`) mit `-disto`
  sowie Drizzle zusammen mit `-disto`.
- Stützpunkte der Hintergrundentfernung über `set_bgsamples` (Ausrichtung der y-Achse:
  `imgops.SAMPLES_FLIP_Y`).
- SPCC-Namen für die astromodifizierte Z5 und den CLS-CCD in Sirils Datenbank.
- StarNet-Ausgabedateien (`starmask_*`).
- WWWW: ob `register -disto` die Bilder entzerrt und die SIP-Lösung des Referenzbilds deshalb nicht auf den Stack passt
  (Option „SIP übernehmen“, Standard aus), und ob `LIVETIME` im Stack die Gesamtbelichtung enthält.
- FFFF: Kacheln des Meteor-Masters in Hugin/PTGui; Nähte und Helligkeit von „Himmel füllen“ (SSSS).
- SSSS „Nur Sternschnuppen“: Schwellen der Profil-Ausblendung (schwache Spurenden, Flares, Sternreste direkt an der
  Spur) und Stärke der asinh-Streckung; bisher nur an synthetischen Spuren geprüft.
- Die Startpositionen der `.pto` sind mit Hugins `pano_trafo` an künstlichen Lösungen geprüft
  (Abweichung < 1 px). Den Horizont richtest du in Hugin aus, denn ohne Standort ist das Bezugssystem äquatorial.

## Entwicklung
Kern ohne Siril testbar: `python -m pytest tests` (24 Tests; `tests/test_layout.py` prüft die Ordnerregeln).
Module: `project` (Modell, Schritte, Migration), `siril_cmds` (Befehle), `siril_adapter` (Ablauf), `imgops`
(Autocrop, Farbfaktoren, Himmelsmaske, Kanäle), `pano` + `wcs2pto` (Hugin), `autoimport`, `meteors`, `ssss/project`,
`lensmodel`/`profile_fit`/`profiles` (Objektivprofile). Oberfläche: `app_pppp`, `app_background`, `app_import`,
`app_ssss`, `app_profiles`, `ui_common`, `i18n`. Ordner siehe oben.
