# AAAA in Siril installieren

Diese Anleitung führt unter Windows durch die Einrichtung aller sechs Werkzeuge. Für die ersten Schritte brauchst du eine Internetverbindung zum Laden der Python-Pakete. **Alle sechs Starter verwenden standardmäßig PySide6.** Fehlt PySide6, fordert der Starter über Siril das Paket `PySide6-Essentials` an. Es bringt die benötigten Qt-Widgets und shiboken6 mit.

## 1. Siril vorbereiten

1. Installiere [Siril ab Version 1.4](https://siril.org/download/) und starte es.
2. Öffne **Skripte → Skripte beziehen** (englisch *Get Scripts*) oder direkt **Einstellungen → Skripte**. Dort findest du die lokalen Skriptverzeichnisse und den Online-Katalog.
3. Starte einmal ein vertrauenswürdiges Python-Skript aus Siril, etwa das im [Siril-Tutorial](https://siril.org/tutorials/python_debug/) verlinkte „Hello Siril“. Warte, bis die Python-Umgebung eingerichtet ist. Prüfe bei Fehlern das Siril-Protokoll. Ein erfolgreiches normales `.ssf`-Skript prüft die Python-Anbindung nicht.

AAAA verwendet `sirilpy` aus Sirils Python-Umgebung. Eine globale Python-Installation mit eigenen Paketen hilft Siril in der Regel nicht. Details zum Menü stehen im [Siril-Handbuch](https://siril.readthedocs.io/en/stable/Scripts.html).

## 2. AAAA einrichten

Entpacke das Paket vollständig in einen eigenen beschreibbaren Ordner, beispielsweise `C:\Astro\AAAA`. Du kannst auch direkt das vorhandene Projektverzeichnis verwenden. Prüfe, dass die folgenden Dateien und Ordner auf derselben Ebene liegen.

```text
AAAA/
  PPPP_Pano_Panel_Pre_Processor.py
  SSSS_Shooting_Star_Streak_Scanner.py
  TTTT_Tweak_The_Tiny_Twinklers.py
  DDDD_Distortion_Dossier_Data_Depot.py
  WWWW_Widefield_WCS_Workflow_Wizard.py
  FFFF_Fisheye_Facet_Flattening_Facility.py
  aaaa_common/
  pppp/
  ssss/
  tttt/
  dddd/
  wwww/
  ffff/
```

1. Füge in **Einstellungen → Skripte** genau den Ordner mit den sechs Startdateien als lokales Skriptverzeichnis hinzu. Bei einer doppelt verschachtelten ZIP ist das der innere Ordner.
2. Übernimm die Einstellungen und starte Siril neu. Öffne **Skripte** und suche nach dem lokalen Ordner und den vier Anfangsbuchstaben des Werkzeugs.
3. Starte zuerst **PPPP** aus Siril. Warte, bis die Paketinstallation abgeschlossen ist und das Fenster erscheint. Schließe es anschließend. Öffne die übrigen Werkzeuge einzeln. Weitere Pakete können beim jeweiligen Erststart hinzukommen.

Behalte alle sieben Modulordner zusammen. Beispielsweise nutzt SSSS für den Meteor-Master auch Teile von FFFF. Der Ordner `scripts/` mit Hilfsskripten ist kein Ersatz für das AAAA-Verzeichnis.

## 3. Python-Pakete prüfen

Die Starter prüfen fehlende Pakete über `sirilpy`. Die Tabelle zeigt, was die jeweilige Startprüfung anfordert. Installiere bei Problemen den vollständigen Satz aus dem nächsten Abschnitt, da einzelne Funktionen weitere Module verwenden.

| Tool | Pakete der Startprüfung |
|---|---|
| PPPP | numpy, scipy, astropy, exifread, pillow |
| SSSS | numpy, scipy, astropy, pillow, tifffile |
| TTTT | scipy, astropy, astroquery, pillow. Verwendet zusätzlich numpy. |
| DDDD | numpy, scipy, astropy, exifread, astroquery (einmaliger Katalogdownload) |
| WWWW | numpy, astropy, exifread |
| FFFF | numpy, scipy, astropy, pillow, tifffile |

**FFFF lädt NumPy bereits vor der Paketprüfung.** Bei einem frischen System zuerst PPPP starten oder NumPy wie unten installieren. Der Paketname für den Import `PIL` lautet `pillow`.

### Manuelle Installation unter Windows

Falls Pakete fehlen oder du alle Tools vorab einrichten möchtest, schließe nach der Ersteinrichtung die Skriptfenster und Siril. Öffne PowerShell als normaler Benutzer. Prüfe den [Standardpfad von Sirils Python](https://siril.org/tutorials/python_debug/).

```powershell
$python = Join-Path $env:LOCALAPPDATA 'siril\venv\Scripts\python.exe'
Test-Path -LiteralPath $python
```

Bei `False` zuerst die Python-Einrichtung in Siril prüfen und gegebenenfalls den tatsächlichen Interpreterpfad in `$python` einsetzen. Bei `True` im selben PowerShell-Fenster ausführen.

```powershell
& $python -m pip install PySide6-Essentials numpy scipy astropy exifread pillow tifffile astroquery
& $python -m pip check
& $python -c "from PySide6.QtWidgets import QApplication; import numpy, scipy, astropy, exifread, PIL, tifffile, astroquery; app=QApplication([]); print('AAAA-Pakete OK')"
```

Erwartet werden keine gemeldeten Paketkonflikte und die Ausgabe `AAAA-Pakete OK`. Öffne Siril wieder. Die Verbindung zu Siril prüfst du beim Start aus dessen Menü.

## 4. Zusatzfunktionen gezielt einrichten

| Funktion | Einrichtung |
|---|---|
| PPPP, Schritt 800, Sterntrennung | Installiere die [StarNet-Kommandozeilenversion](https://www.starnetastro.com/download/). Hinterlege die ausführbare Datei in Sirils Einstellungen für externe Programme. Teste die Sterntrennung zuerst in Siril an einer Bildkopie. Ohne StarNet diesen Schritt überspringen. |
| PPPP, Hintergrund mit KI | Installiere [GraXpert](https://graxpert.com/) ab 3.0, richte den Programmpfad in Siril ein und stelle das Modell für die Hintergrundextraktion bereit. Suche unter **Skripte → Skripte beziehen** nach `GraXpert-AI.py`. Prüfe, ob das Skript in Siril startet. PPPP ruft genau diesen Dateinamen auf. Alternativ stehen Polynom und RBF zur Verfügung. |
| Lokale Astrometrie | Für WWWW und die lokale Blindlösung in weiteren Tools die Anleitung unten befolgen. |
| FFFF, alternative Interpolation | OpenCV ist optional. Ohne `cv2` verwendet FFFF SciPy. |
| Zusätzliche RAW-Metadaten | Der gemeinsame EXIF-Code kann bei Bedarf `rawpy` verwenden. |

Für die letzten beiden Optionen bei Bedarf im selben PowerShell-Fenster einzeln ausführen.

```powershell
& $python -m pip install opencv-python-headless
& $python -m pip install rawpy
```

Wenn `cv2` bereits funktioniert, keine zweite OpenCV-Variante installieren. Hinweise zu externen Programmpfaden enthält die [Siril-Konfigurationsreferenz](https://siril.readthedocs.io/en/stable/preferences/preferences_command.html).

### Astrometry.net für die lokale Bildlösung

WWWW löst sein Referenzbild selbst, auch bei Nutzung eines DDDD-Profils. PPPP benötigt den lokalen Solver für Schritt 500, DDDD beispielsweise zum Lösen neuer NEF- oder TIFF-Aufnahmen.

**DDDD offline verwenden**

Bei der ersten Profilmessung mit Internetzugang speichert DDDD die J2000-Positionen und V-Helligkeiten des [Hipparcos-Hauptkatalogs (ESA 1997)](https://vizier.cfa.harvard.edu/viz-bin/VizieR?-source=I/239/hip_main) im Profilordner unter `_katalog/hipparcos_i239_j2000_v1.npy` (ca. 2,8 MB). Danach funktionieren auch andere Himmelsausschnitte und Helligkeitsgrenzen offline. Bei einem Wechsel des Profilordners die Datei in dessen Unterordner `_katalog` kopieren. Bei OneDrive die Datei lokal behalten.

Fehlt die Datei oder ist sie unvollständig, versucht DDDD den Download erneut. Scheitert er, kann eine vorhandene CSV-Datei zum bisherigen Bildfeld aushelfen. Zum Lösen neuer RAW-Bilder bleiben die lokalen Astrometry.net-Indexdateien erforderlich.

1. Installiere unter Windows [ansvr](https://adgsoftware.com/ansvr/). Siril sucht standardmäßig unter `%LOCALAPPDATA%\cygwin_ansvr`. Bei einem anderen Speicherort hinterlege das Cygwin-Stammverzeichnis in **Einstellungen → Astrometrie**.
2. Lade über den Index-Downloader die zu deinem Bildfeld passenden Indexdateien. Das [Siril-Handbuch zur lokalen Astrometrie](https://siril.readthedocs.io/en/stable/astrometry/platesolving.html) erläutert die Auswahl der Serien 4100 und 5200. Ein Gaia-Katalog allein ersetzt diese Dateien nicht.
3. Öffne eine Testaufnahme in Siril und wähle für die astrometrische Lösung ausdrücklich das lokale Astrometry.net. Gib nach Möglichkeit Brennweite und Pixelgröße an. Prüfe, ob Siril eine Himmelsposition und einen Bildmaßstab ermittelt.

## 5. Ersten Start kontrollieren

Verwende einen separaten Testordner mit Bildkopien. Öffne jeweils nur ein Werkzeug. Für diese Prüfung brauchst du keinen vollständigen Verarbeitungslauf.

| Tool | Kurzer Test |
|---|---|
| PPPP | Projektfenster öffnen und kontrollieren, dass kein Trockenlauf gemeldet wird. |
| SSSS | Einen Testordner mit mehreren Aufnahmen derselben Serie wählen und prüfen, ob die Bilder erkannt werden. |
| TTTT | Zuerst eine reine Sternebene in Siril laden, dann TTTT starten. Prüfen, ob die Regler erscheinen. Eine vorhandene Sternebene genügt. |
| DDDD | Objektivprofilfenster öffnen und die Auswahl für Kamera und Objektiv prüfen. |
| WWWW | „Referenzbild lösen“ wählen und die Eingaben für Referenzbild und Bildmaßstab prüfen. Den Solver separat wie oben testen. |
| FFFF | Ein Fisheye-Bild öffnen und die Kachelvorschau prüfen. Für diesen Test genügt auch ein JPEG. |

## Optionaler FFFF-Prototyp mit PySide6

Für den Qt-Modus im AAAA-Verzeichnis eine PowerShell öffnen. Die erste Befehlszeile setzt den Interpreterpfad, die zweite ist nur zur Ersteinrichtung nötig.

```powershell
$python = Join-Path $env:LOCALAPPDATA 'siril\venv\Scripts\python.exe'
& $python -m pip install PySide6-Essentials
& $python .\FFFF_Fisheye_Facet_Flattening_Facility.py --qt
```

Der Prototyp läuft eigenständig mit Sirils Python. Wähle ein Bild oder einen Ordner. Das erste Bild liefert das Modell für die Serie. Rot zeigt Lücken, Blau Mehrfachabdeckung. Mit dem Mausrad zoomen und durch Ziehen verschieben. Nach Änderungen an Modell oder Brennweite die Vorschau neu berechnen. Für den Export einen eigenen leeren Zielordner wählen. „Fortsetzen“ ist für denselben Auftrag vorgesehen.

Der normale Siril-Menüstart verwendet den vollständigen FFFF-Editor mit PySide6. Nutze ihn zum manuellen Bearbeiten und Laden von Layouts oder für einen Trockenlauf. Die Option `--qt` wählt bei FFFF die kompakte Vorschau.

Für einen Vergleich während der Umstellung lässt sich die frühere Oberfläche mit `--tk` aufrufen, etwa `& $python .\FFFF_Fisheye_Facet_Flattening_Facility.py --tk`. Dieser Modus benötigt tkinter, bei TTTT auch ttkthemes. Ein Start aus PowerShell stellt keine Siril-Verbindung sicher.

## Fehler beheben und aktualisieren

- **Kein Menüeintrag** – Kontrolliere den registrierten Ordner und die Dateiendung `.py`. Starte Siril neu.
- **Einträge doppelt** – Entferne den veralteten AAAA-Pfad aus der Liste der Skriptverzeichnisse. Sichere eigene Profile und Einstellungen vor einem Versionswechsel.
- **Fehlendes Modul `aaaa_common` oder `ffff`** – Entpacke alle Modulordner neben die Starter. Diese Module gehören zum Projekt.
- **Fehlendes `PySide6`** – Wiederhole die manuelle Installation in Schritt 3 mit Sirils Python-Pfad und starte Siril neu.
- **Fehlendes `sirilpy`, Verbindungsfehler oder Trockenlauf** – Starte das Skript direkt aus Siril. Wiederhole den Python-Test aus Schritt 1. Ein Doppelklick auf eine Startdatei kann das Windows-Standard-Python verwenden.
- **Update** – Entpacke die neue Version in einen eigenen Ordner und wechsle den registrierten Pfad. Behalte die bisherige Version bis zum erfolgreichen Starttest.
