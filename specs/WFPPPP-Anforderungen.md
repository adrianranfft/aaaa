# Spezifikation: AAAA – Adrian's Awesome Astro Apps (PPPP, SSSS, TTTT, DDDD)

> Namensstand 10.12.: WFPPPP heißt jetzt **PPPP**, Meteors/Meteore **SSSS**, StarBeautifier **TTTT**; die Ordnerstruktur steht in `README.md` und im Change `rename-tools-pppp-ssss`. Im weiteren Text kann noch der alte Name WFPPPP vorkommen.

Stand: 2026-12-10 · Version 0.2.0 · Status: Stufe 1 und 1b umgesetzt, **ungetestet mit echten Daten**
Zusammengeführt aus den früheren Anforderungsdokumenten (PanelStack) und dem Gesprächsverlauf. Diese Fassung ersetzt die bisherige Version vollständig und nutzt die neuen Namen.

## 0. Namen und Konventionen
- **Hauptordner:** `AAAA - Adrian's Awesome Astro Apps` (früher „panelstack“). Enthält die Startskripte im Hauptordner und je einen Code-Ordner pro Tool plus `aaaa_common/`.
- **Tools** (Python-Skripte für Siril ≥ 1.4, tkinter-Oberfläche, Deutsch/Englisch umschaltbar, Hilfe als Tooltip auf allen Feldern):
  - **PPPP** (früher WFPPPP, davor PanelStack) = **P**ano **P**anel **P**re-**P**rocessor (vier P, Anspielung auf WBPP). Startskript `PPPP_Pano_Panel_Pre_Processor.py`, Code in `pppp/`. Die Konfiguration aus `siril-wfpppp` und `siril-panelstack` wird übernommen.
  - **DDDD** (früher LensProfiles; **D**istortion **D**ossier & **D**ata **D**epot, Oberfläche: „Objektivprofile“). Startskript `DDDD_Distortion_Dossier_Data_Depot.py`, Code in `dddd/`. Verzeichnungsprofile messen und verwalten.
  - **SSSS** (früher Meteors/Meteore; **S**hooting **S**tar **S**treak **S**canner, Oberfläche: „Meteore“). Startskript `SSSS_Shooting_Star_Streak_Scanner.py`, Code in `ssss/`. Eigenes Tool, beschlossen 10.12.
  - **TTTT** (früher StarBeautifier; **T**weak **T**he **T**iny **T**winklers). Startskript `TTTT_Tweak_The_Tiny_Twinklers.py`, Code in `tttt/`.
  - **Namensregel:** jeder Toolname besteht aus vier gleichen Buchstaben, ein Buchstabe pro Tool (`.claude/rules/tool-naming.md`).
- **Namenskonvention:** Dateien, Ordner, Modul- und Funktionsnamen, Kommentare und Docstrings sind englisch. Die Oberfläche (Texte in `i18n.py`) bleibt deutsch mit englischer Übersetzung. Die Rückgabewerte `gemischt` und `leer` bleiben deutsch, weil Code und Tests sie vergleichen.

Ziel: Multi-Panel-Aufnahmen (Milchstraße mit Landschaft, Tele-Mosaike) wie mit PixInsight WBPP konfigurieren und automatisch stacken. Dazu gehören Verzeichnungskorrektur aus Objektivprofilen, Kalibrierung, Farbkalibrierung, Hintergrundentfernung, Ausgabe in mehreren Formaten und die Übergabe an Hugin (danach PTGui).

---

## 1. Grundsätze
- **Verzeichnung gehört zum Objektiv:** Kamera + Objektiv + Brennweite + Fokus + Filter bestimmen sie, nicht das Panel. Nach der Entzerrung unterscheiden sich zwei Bilder nur noch durch eine Drehung, also eine Homographie.
- **Profil statt Solve je Panel.** Ein Solve je Panel dient nur der Kontrolle (Abweichung in px).
- **Registrierung mit `-disto`.** Der Stack ist danach entzerrt und wird neu gelöst (blind, lokales Astrometry.net, Maßstab aus Brennweite und Pixelgröße).
- **Hα mit Farbkamera:** erst debayern, dann den Rotkanal nehmen. Für OIII werden Grün und Blau genutzt.
- **Nachgeführte Panels:** kein eigener Modus.
- **Stitching in Hugin:** Siril-Mosaik ist für Weitwinkel ungeeignet. Es kommt erst in Stufe 2 für Tele-Mosaike.
- **Feste Reihenfolge der Schritte:** Schritte lassen sich nur auslassen oder wiederholen, nicht umordnen (beschlossen 10.12.).

## 2. DDDD (Objektivprofile)
- **Ausrüstung:** Kameras mit Größe, Pixelgröße, EXIF, **SPCC-Sensor** und **SPCC-Sperrfilter**; Objektive; Filter mit **SPCC-Filter**, **Schmalband** und **Farbe** (Hα → rot, OIII → blaugrün). „Aus Bild lesen“ nutzt FITS-Header, libraw oder EXIF.
- **Profil:** aus einem oder mehreren Bildern, gemeinsam angepasst (radial k1–k3, optional tangential). Ausgabe ist eine SIP-`.wcs` für Siril und die Hugin-Parameter a/b/c. Dazu kommen eine Qualitätsanzeige (Abdeckung, Restfehler, Korrektur am Rand) und der Import vorhandener `.wcs`.
- **Status in der Übersicht:** vorhanden (mit Datum, Restfehler, Abdeckung) · fehlt · unsicher · Größe passt nicht · Stufe 2 (Fisheye).
- **Übersicht:** Liste nach Kamera, „+ Kombination“ (neuer Filter direkt eintippbar), „Aus Liste entfernen“ (Profil bleibt erhalten).
- **Speicherung:** Ordner `profiles` mit `equipment.json` und je Profil einem Ordner. Der Pfad ist einstellbar und auf andere Rechner übertragbar. Ältere Messungen kommen nach `_archive`.

## 3. WFPPPP
### 3.1 Projekt und Version
- `project.json` im frei gewählten Projektordner.
- **Version:** `schema_version`, `created_with`, `saved_with` sowie Version und Zeit je Schritt im Marker. Ältere Projekte werden nach Rückfrage migriert. Vorher wird `project.json.v<N>.bak` gesichert, die Ordner werden umbenannt, nichts wird neu gerechnet. Ist das Projekt neuer als das Tool, wird das Öffnen abgelehnt.
- **Stabile Schritt-IDs:** Der Ordnername je Schritt steht beim Panel in `project.json` (`step_dirs`).
- **Migration v1 → v2:** Die alten deutschen Ordnernamen der Version 0.1 (`10_konvertieren` usw.) werden beim Umbau auf die neuen englischen Namen umbenannt. Projekte, die schon mit 0.2.0 vor der Umbenennung angelegt wurden, werden noch nicht automatisch umbenannt (offen).

### 3.2 Panel
- Name und Modus (Himmel oder Vordergrund).
- Ein oder mehrere Lichtordner, je Ordner ein Kalibriersatz (Vorschlag aus EXIF, Übernehmen für dieses Panel oder markierte Panels).
- Objektivprofil (EXIF-Vorauswahl), Filter, Kanal (RGB, Rot mono/in RGB, Grün+Blau mono/in RGB).
- **Warnung**, wenn ein Panel gemischte Kamera- oder Objektivdaten enthält.
- Solving, Kontrolle, Ausgabeformate.
- **Verarbeitung:** Farbe (SPCC, nur Farbe, keine), Hintergrund ja/nein mit Parametersatz, Himmelsmaske (automatisch, manuell, keine), Sterne (StarNet), manuelles Referenzbild.
- Nur für Vordergrund: „Farbe von“ (Himmel-Panel) und „Position wie“ (Himmel-Panel an derselben Kameraposition, für die Hugin-Startposition).
- Mit einem Schmalbandfilter stellt sich „nur Farbe“ und der passende Kanal automatisch ein.
- **Hinweis bei Nahfokus:** Das Profil wurde auf Unendlich gemessen. Bei extremen Nahaufnahmen passt es nicht mehr genau, das gilt besonders für Vordergrund-Panels.

### 3.3 Schritte und Ordner (100er-Abstände, dreistellig, beschlossen 09./10.12.)
```
<Projekt>/ project.json, log/, 000_calibration/<Satz>/, 000_import/ (Teilordner aus dem Import)
  P01_<Name>/ 100_convert 200_calibrate 300_register 400_stack 500_solve
              550_background 600_color 700_export 800_stars · sky_mask.json · meteors/
  900_panorama/ <Projekt>.pto, <Projekt>_kontrollpunkte.pto, Vorschauen
```
- Bei Vordergrund-Panels entfallen 300, 500 und 550. Ihre Farbe (600) übernimmt die Faktoren vom Himmel-Panel. Bei Schmalband entfällt 600.
- Die Schrittnamen sind stabile IDs (`convert`, `calibrate`, `register`, `stack`, `solve`, `background`, `color`, `export`, `stars`). Die Nummer dient nur der Anzeige und Sortierung.

### 3.4 Schritte auswählen und neu starten
- In der Panel-Liste hat jeder Schritt eine Spalte mit Status: ✓ fertig, ○ gelöscht, · offen, ✗ Fehler, – entfällt.
- In der Laufleiste stehen **Schritte von … bis …** und der Umfang (Auswahl oder alle Panels). Ein Rechtsklick auf eine Schrittspalte bietet **„Nur …“, „Ab … neu“, „Bis …“**.
- Ein Schritt verwirft immer alle späteren Ergebnisse des Panels vollständig. Ab Schritt 200 neu heißt also: die Ergebnisse bis 200 bleiben, alles danach wird gelöscht und neu gerechnet.
- Fehlt die Eingabe des ersten Schritts, weil ein Schritt nie lief oder ein Zwischenschritt automatisch gelöscht wurde, rechnet das Tool die nötigen Vorstufen mit. Vorher zeigt es an, was neu gerechnet und was verworfen wird. Für Panels, die man noch abstimmt, schaltet man das automatische Löschen aus.
- Himmel-Panels laufen vor Vordergrund-Panels, damit die Farbfaktoren schon vorliegen.

### 3.5 Kalibrierung, Registrierung, Stacking
- **Kalibriersätze:** Rohbilder oder Master. Ein Master wird nur einmal gerechnet.
- **Cosmetic Correction:** über den Master-Dark, Sigma für kalte und heiße Pixel einstellbar.
- **Referenzbild:** mittleres Bild (Standard), bestes Bild (Siril `-2pass` + `seqapplyreg`) oder manuell je Panel.
- **Registrierungsparameter:** Anzahl Referenzsterne (`-maxstars`, 100–2000), Mindest-Sternpaare (`-minpairs`), Transformation (Standard Homographie), Interpolation.
- **Sternerkennung:** Sigma, Rundheit, Radius, relax. Die Funktion „Sternerkennung testen“ zeigt am mittleren Bild Anzahl und Abdeckung der Sterne.
- **Drizzle:** optional, Standard aus. Bayer-Drizzle auf CFA-Daten, Faktor und Pixelanteil einstellbar. Mit Nachführung bringt es ohne Dithering kaum etwas.
- **Gewichtung:** nach Rauschen (Standard), wFWHM, Sternanzahl oder keine. Dazu Rejection-Typ mit Sigma-Grenzen, Normalisierung und „nur beste X %“.
- **SIP-Ordnung für das Solving des Stacks:** niedrig, da der Stack bereits entzerrt ist.
- **Autocrop:** schneidet nach dem Stack Ränder ohne volle Abdeckung ab.

### 3.6 Hintergrundentfernung (beschlossen 09.12.)
- **Zweistufig:** je Panel mild (Schritt 550, vor der SPCC), dann eine finale Entfernung am fertigen Panorama.
- **Verfahren:** Siril-Polynom (mild mit Grad 1), RBF oder GraXpert (über Sirils GraXpert-Skript `pyscript`, ohne Himmelsmaske).
- **Dialog „Hintergrund einstellen“:**
  - An einem gestackten Panel einstellen und eine Vorschau vorher/nachher ansehen.
  - Mit ◀ ▶ durch die Panels klicken.
  - Parametersätze anlegen, Standard ist „mild“. Einzelne Panels können eigene Sätze bekommen, auch nachträglich.
  - **Übernehmen** für dieses Panel, markierte Panels oder alle Panels.
- **Himmelsmaske:** wird automatisch aus der Sterndichte geschätzt, im Dialog per Klick korrigiert und als `sky_mask.json` gespeichert. Die Stützpunkte liegen nur im Himmel.
- **Finale Entfernung:** im selben Dialog („Finale Entfernung am Panorama …“).
- **Risiko:** Je Panel unterschiedlich entfernte Gradienten können Helligkeitssprünge in den Überlappungen erzeugen. Deshalb nur mild je Panel, der Rest kommt am Panorama.

### 3.7 Farbkalibrierung SPCC (verbindlich, Schritt 600)
- Läuft auf dem gelösten, linearen Stack nach der Hintergrundentfernung. Sensor, Sperrfilter (DSLR, z. B. „Full spectrum“ bei Astromodifikation) und Filter kommen aus der Ausrüstung. Katalog: Gaia lokal oder online. Die Weißreferenz ist einstellbar.
- Die Farbfaktoren je Kanal (Regression vorher/nachher) werden gespeichert und auf Vordergrund-Panels übertragen.
- Für Schmalband gibt es keine SPCC, nur die zugeordnete Farbe.

### 3.8 Export, Sterne, Aufräumen
- **Export (700):** Kanal, FIT linear 32 Bit, TIFF linear 16 Bit, TIFF autogestretcht (verknüpft).
- **Sterne (800):** StarNet trennt linear (`-stretch`, optional hochskaliert) in eine sternlose Ebene und eine Sternebene. Beide Ebenen haben dieselbe Geometrie und Farbe, damit sie sich in Hugin getrennt stretchen und rendern lassen.
- **Zwischenschritte 100–300:** werden nach dem erfolgreichen Folgeschritt automatisch gelöscht (je Schritt abschaltbar). „Aufräumen“ zeigt vorher eine Größenübersicht und fragt nach. Die Originale werden nie angefasst.
- **Speicherplatz:** Ein debayertes 24-MP-Bild als 32-Bit-FIT ist etwa 290 MB; 200 Bilder über mehrere Schritte ergeben schnell über 100 GB.

### 3.9 Eingaben
- NEF ist der Normalfall. TIFF ist erlaubt: entwickelte TIFFs werden nicht kalibriert, die Option „TIFF ist linear“ hebt das auf.
- NEF und TIFF dürfen nicht gemischt werden. Die Bildgröße muss zum Profil passen (Lightroom-TIFFs sind oft wenige px kleiner als NEF und brauchen ein eigenes Profil).

### 3.10 Automatischer Import (Stufe 1b)
- Einen Nacht-Ordner lesen. Die Bildtypen ergeben sich aus den Ordnernamen. Lights werden nach EXIF (Kamera, Objektiv, Brennweite, ISO, Belichtung) und **Zeitlücken** gruppiert.
- **Schnelles Solven je Gruppe** mit Namen nach Objekt oder Sternbild, z. B. „Orion-Nebel“ oder „Barnard's Loop“. Ist eine Gruppe nicht lösbar, wird Vordergrund vorgeschlagen.
- Eine Vorschau zum Bearbeiten (Name, Modus, Übernehmen). Danach werden Panels und Kalibriersätze angelegt.
- Ist nur ein Teil eines Ordners gemeint, entsteht ein Link-Ordner unter `000_import`.

### 3.11 Mehrere Nächte
- Ähnlicher Ausschnitt, gleiche Kamera, Objektiv, Brennweite und Filter: Die Ordner aller Nächte kommen in ein Panel (je Ordner ein Kalibriersatz). Alles wird auf ein Referenzbild registriert und senkt so das Rauschen. Am Rand liegen weniger Bilder übereinander, der Autocrop schneidet das ab.
- *(zurückgestellt)* Bilder eines Nachbarpanels mit großer Überdeckung lassen sich zu einem Panel dazunehmen. Das geht technisch über mehrere Ordner, aber ohne Überlappungsprüfung. Am Rand entsteht ein Rauschgefälle, deshalb braucht es gute Flats.

## 4. Übergabe an Hugin / PTGui (Schritt 900)
- Die `.pto` wird **vollständig erzeugt**:
  - **Himmel-Panels:** entzerrt (a=b=c=0). Bildwinkel und Startposition (yaw, pitch, roll) kommen aus dem WCS. Bezugssystem: mittlere Blickrichtung, „oben“ = Himmelsnordpol. Den Horizont richtest du in Hugin aus.
  - **Vordergrund-Panels:** Objektivparameter a/b/c, Bildwinkel und Verschiebung aus dem Profil, Startposition von „Position wie“.
  - **Kontrollpunkte:** aus den Sternen (`wcs2pto`, eingebaut), mit Himmelsmasken als `_mask.png`.
- **Workflow:** zuerst mit den gestretchten TIFFs arbeiten, in Hugin dann gegen die linearen TIFFs tauschen.
- **Mittelnder Blender** in Hugin für Rauschgewinn in Überlappungen: Stufe 2.
- **PTGui:** folgt nach Hugin (Stufe 2).

## 5. Meteors (separat, beschlossen 10.12.)
- **Eingang:** ein WFPPPP-Panel (registrierte Bilder aus 300; fehlen sie, werden sie ohne automatisches Löschen neu erzeugt) oder ein Ordner mit registrierten FITS plus optional ein gelöstes Bild.
- **Erkennung:**
  - Das Vergleichsbild ist der Panel-Stack (ohne Crop), sonst der Median.
  - Ausgewertet wird die Differenz je Bild. Sterne und Vordergrund (Himmelsmaske) werden ausgeblendet.
  - Längliche Spuren werden über eine Hauptachsen-Analyse gefunden. Gestrichelte Spuren werden zusammengefasst.
  - **Schwellen** je Objektiv und ISO einstellbar, mit Vorschau.
- **Klassen:** Meteor, Satellit (quer durchs Bild oder auch im Nachbarbild), Flugzeug (gestrichelt) und unsicher. Über das WCS wird jede Spur einem **Radianten** zugeordnet (Geminiden und weitere große Ströme) oder als sporadisch markiert.
- **Liste:** Bild, Zeit, Klasse, Strom, Länge und Radiant-Abstand, dazu ein Ausschnitt. Auswahl und Klasse lassen sich ändern. Export als CSV.
- **Meteor-Master je Panel:** Die ausgewählten Spuren kommen aus den Differenzbildern (Hintergrund ist schon abgezogen) per **Maximum** in ein Bild, in **registrierter Form** und mit WCS. Es gibt eine zusätzliche Fassung mit dem Zuschnitt des Stacks (gleiche Geometrie wie der Export, für Hugin) und mit Siril ein TIFF. Aus 5 Panels werden 5 Master. Ablage in `meteors/`.
- **Verwendung:** Der Master ist eine eigene Ebene über dem Sternhimmel-Stack (getrennt stretchbar). Im Panorama wird er je Panel wie die Stacks zusammengesetzt, der Vordergrund kommt aus dem Vordergrund-Panel.
- **Einschränkungen:** Sehr schwache Meteore gehen im Rauschen unter. Die Interpolation der Registrierung macht Spuren etwas weicher (gleiche Interpolation wie beim Stack). Ohne Nachführung verschmiert der Vordergrund im registrierten Bild, deshalb nur den Himmel verwenden. Die Erkennung auf unregistrierten Bildern ist schärfer, der Vergleich mit dem Median braucht aber registrierte Bilder (Speicher und Rechenzeit).

## 6. Architektur
- **Siril als Rechen-Engine:** Python übernimmt Oberfläche, Projekt, Ablauf, Profile, Bildoperationen (numpy/astropy), Hugin-Export und Meteors.
- **Module:** `project` (Modell, Schritte, Migration), `siril_cmds` (Befehlstexte), `siril_adapter` (alle Siril-Aufrufe an einer Stelle), `lensmodel` / `profile_fit` / `profile_check` (Objektivmodell), `profiles` (Ausrüstung und Profilordner), `calib_match`, `exif`, `stars`, `imgops`, `pano` (Hugin-`.pto`), `wcs2pto` (Kontrollpunkte), `autoimport`, `meteors` (Kern ohne Oberfläche), `i18n`, `ui_common`, `app_*` (Oberfläche).
- **Kern ohne Siril testbar.** 18 Tests, darunter die `.pto`-Geometrie mit Hugins `pano_trafo`. Ein Trockenlauf ohne Siril ist möglich.
- **Fallback**, falls Siril die eigene `.wcs` nicht annimmt: die Bilder in Python entzerren.

## 7. Ausbaustufen
- **Stufe 1 + 1b (umgesetzt in 0.2.0):** alles aus den Abschnitten 2–5.
- **Stufe 2:**
  - Mehrere Nächte mit unterschiedlichen Brennweiten und Detail-Ebenen (z. B. 85 mm); Ebenen kombinieren (RGB + Hα/OIII).
  - PSF-Gewichtung und lokale Normalisierung.
  - **Fisheye** (z. B. TTArtisan 11 mm, ~180°): eigenes Fisheye-Modell aus der Mehrbild-Kalibrierung und eigene Umprojektion vor dem Stacken. Sirils `-disto` (SIP auf TAN) kann Fisheye nicht abbilden.
  - StarBeautifier und Star-Glow je Panel (mit Helligkeitsnormalisierung; offen ist, ob je Panel oder erst am Panorama). Ablauf: Sterne linear trennen (`starnet -stretch`), StarBeautifier auf die Sternebene mit **gleichen Parametern für alle Panels** (einmal für lineare Daten abstimmen), dann in Hugin Sternlos- und Sternebene mit derselben Geometrie rendern und zusammenführen. Die Panels müssen vorher auf gleiche Helligkeit normalisiert sein (Faktor aus gemeinsamen Sternen der Überlappungen), weil die Reduktion nichtlinear ist.
  - PTGui-Export; Siril-Mosaik für Tele.
  - Eingang mehrerer Ordner aus Nachbarpanels mit Überlappungsprüfung.
  - Mittelnder Blender in Hugin (siehe 4).
  - Kombination der Ebenen (RGB-Panorama + Hα/OIII-Panorama).
  - Ganz hinten: **Panorama-Stacking aller Einzelbilder** (jedes Bild direkt in die Panoramaprojektion, nur eine Interpolation; grob 30 min bis 2 h für 300–500 Bilder). Hugin oder PTGui bleiben für Geometrie, Vordergrund und Endkomposition.
- **Noch offen:** GraXpert-Entrauschen (Platz zwischen 600 und 700) und StarXTerminator (vermutlich nur in PixInsight; die Sterntrennung bleibt austauschbar).
- **Einstellung GraXpert:** Pfad zur Installation und KI-Modelle in den Einstellungen konfigurierbar.

## 8. Risiken und bei den ersten echten Läufen prüfen
- **Registrierung:**
  - Nimmt Siril die eigene `.wcs` für `register -disto=file` an?
  - Funktioniert „bestes Bild“ (`-2pass` + `seqapplyreg`) zusammen mit `-disto`?
  - Funktioniert Drizzle zusammen mit `-disto`?
  - Verhalten von `-disto` beim Export (Entzerrung des ganzen Bilds) und Extrapolation im Vordergrund.
  - Extreme Weitwinkel (Laowa 10 mm, ~120°, rechtwinklig): SIP-Ordnung und Randgenauigkeit.
- **Hintergrund:** Stützpunkte über `set_bgsamples` (Richtung der y-Achse) und `subsky -existing`.
- **SPCC:** Namen von Sensor, Sperrfilter und Filter (Z5 astromod, CLS-CCD), lokaler Gaia-Katalog.
- **StarNet:** Namen der Ausgabedateien.
- **Allgemein:** `setref`-Zählung, Pfade mit Leerzeichen, Astrometry.net-Indexdateien für große Felder.
- **Meteors:** Speicherbedarf und Laufzeit bei 2000–3000 Bildern (Median streifenweise; je Bild ein ganzes Bild im Speicher).

## 9. Testdaten (vom Nutzer)
- NEFs eines Panels (Viltrox 16 mm), Bilder für die Profilmessung (z. B. Zenit, gleiche Kombination), Flats/Darks/Bias.
- Geminiden-Serie für das Meteor-Tool.

## 10. Bezüge
- Code: Hauptordner `AAAA - Adrian's Awesome Astro Apps` (Ordner `aaaa_common/`, `pppp/`, `ssss/`, `dddd/`, `tttt/`, Startskripte `PPPP_Pano_Panel_Pre_Processor.py`, `SSSS_Shooting_Star_Streak_Scanner.py`, `TTTT_Tweak_The_Tiny_Twinklers.py`, `DDDD_Distortion_Dossier_Data_Depot.py`)
- `wcs2pto-Konzept.md`
- `StarBeautifier.py`
- `OSC_Preprocessing_WithoutDBF_Disto.ssf`
- `siril-workflow-milchstrasse-landschaft.md`
