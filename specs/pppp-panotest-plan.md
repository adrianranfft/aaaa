# PPPP-Praxistest · Geminiden-Panorama

Stand 23.12.2026 · Quelle `F:\Fotos\AstroProjects\2026-12-15 - Panotestdata`

## Aktueller Lauf mit elf Panels

Arbeitsverzeichnis `F:\Fotos\AstroProjects\siril scrip testdata\PPPP-Pano-1223`. Der nachfolgende Vier-Panel-Lauf bleibt als Historie erhalten. Für die aktuelle Zuordnung gelten [alle 111 Eingaben](pppp-panotest-11.csv) und [die 13 Einzelaufnahmen](pppp-panotest-matches.csv). Die Pfade in der Spalte source sind relativ zur Quelle, die Ausgabepfade relativ zum Arbeitsverzeichnis. RA und Dec der RGB-Zeilen bezeichnen das Stackzentrum.

### Verarbeitung und Zuordnung

- [x] Vier bisherige Stacks weiterverwendet, sieben weitere mit demselben Profil verarbeitet. 98 RGB-NEFs, 13 separat verarbeitete Softstar-NEFs. Zwei Meteor-TIFFs abgewählt. Die Originaldaten wurden weder verschoben noch umbenannt.
- [x] Der geänderte Import trennt nummerierte Panelordner und hält einzelne Softstar-Dateien abgewählt. Er schlägt nach erfolgreichem Lösen die nächste eindeutige Referenz innerhalb von 3° bei mindestens 0,5° Abstandsvorsprung vor. Die automatische Vorschau trennt RGB07 aufgrund von 15,8 statt 15 s für DSC_7214 in 7 + 1. Für diesen Lauf beide Gruppen über denselben Ordner vereinigt. DSC_7214 registrierte mit 2.000 Sternen und 3,70 px FWHM.
- [x] Zehn Stacks mit je neun Bildern und RGB07 mit acht. Vollbildlösung für acht Panels, bei RGB04, RGB05 und RGB07 mittigen Ausschnitt gelöst und CRPIX auf die volle Größe übertragen. Elf lineare 16-Bit-TIFFs mit 6064 × 4040 Pixeln, TAN-SIP in den zugehörigen FITS. Grünkanal-Korrelation nach Zeilenumkehr jeweils über 0,9999999.
- [x] Positionen aus gelösten Softstar-Ausschnitten und fertigen RGB-Stacks mit dem neuen Importcode abgeglichen. In diesem Test wurden die WCS-Zentren direkt übergeben. Der interaktive Quick-Solve aller RAWs ist damit nicht überprüft. Jede Zuordnung durch Registrierung und Sternvergleich geprüft. Keine Softstar-Aufnahme in einem RGB-Stack.

| RGB | Einzelaufnahmen | Median je Aufnahme in px | P95 in px |
|---|---|---|---|
| 01 | 7154 | 0,24 | 0,62 |
| 02 | 7155, 7156 | 0,27 / 0,21 | 0,93 / 0,52 |
| 03 | 7166 | 0,20 | 0,50 |
| 04 | 7176 | 0,26 | 4,40 |
| 05 | 7186 | 0,29 | 4,32 |
| 06 | 7196 | 0,19 | 0,48 |
| 07 | 7206, 7215 | 0,18 / 0,09 | 0,50 / 0,25 |
| 08 | 7216 | 0,21 | 0,65 |
| 09 | 7226 | 0,18 | 0,45 |
| 10 | 7236 | 0,18 | 0,45 |
| 11 | 7246 | 0,25 | 0,66 |

Die Statistik in `qa11.txt` umfasst nur Sternpaare innerhalb von 5 px. DSC_7176 und DSC_7186 zeigen auffällig hohe P95-Werte. Bei DSC_7186 liegt der Randmedian bei 1,07 px. DSC_7215 passt trotz Quellordner 08 zu RGB07. Seine Sternbreite ähnelt der RGB-Serie. Der tatsächliche Filtereinsatz ist ungeklärt.

### Hugin und PTGui

1. PPPP liest für die Startpositionen die WCS-Lösungen und ermittelt mit `wcs2pto` Sternzentren. Die WCS-Projektion liefert Suchpositionen im Nachbarbild. Die Zuordnung wird an den gemessenen Sternen geprüft und räumlich verteilt ausgewählt. Die Kontrollpunkte sind reale Bildkoordinaten. Es wurde keine zusätzliche manuelle Himmelsmaske auf die RGB-Panels angewandt.
2. `900_panorama/RGB11_CP.pto` enthält 1.906 Kontrollpunkte in 49 RGB-Bildpaaren. 47 Paare erreichen mindestens 30 Punkte. RGB01–05 hat 29 und RGB04–08 hat 8. Alle elf Bilder sind verbunden.
3. `900_panorama/RGB11_lens2.pto` enthält dieselben Punkte nach Hugin-Optimierung von Ausrichtung, Bildwinkel, Verzeichnung, Versatz und Scherung. Mit pano_trafo gemessener Median und P95 in Panoramapixeln bei 15190 × 7649 sinken von 10,99 / 26,13 auf 0,65 / 1,51. Ziele unter 0,5 / 1,5 verfehlt. Maximum 6,26. Das sind Anpassungsfehler an verwendeten Punkten. Die hohe Zahl freier Parameter erfordert eine unabhängige Sichtprüfung.
4. `900_panorama/RGB11_Softstar_fixed.pto` enthält zusätzlich die 13 einzeln registrierten TIFFs mit kopierter, fester RGB-Geometrie. Die 1.906 Punkte verbinden ausschließlich RGB-Bilder. Nona hat alle 24 Ebenen mit einer auf 2400 × 1200 verkleinerten Projektkopie ausgegeben. Die Ebenen getrennt verwenden, um Softstar nicht automatisch einzublenden.
5. `900_panorama/RGB11_Meteors_CP.pto` ist ein eigenes Projekt mit neun FFFF-Kacheln. 2.843 Punkte, davon 1.906 RGB, 602 zwischen Kacheln und 335 zwischen RGB und Kacheln. Dieses Projekt ist noch nicht gemeinsam optimiert.
6. `PTGui11` enthält zwei von PTGui Trial 13.7 erstellte Eingabeprojekte ohne bestätigte Übernahme der PPPP-Punkte. Die Legacy-Versuche und Punktlisten liegen in `900_panorama`. Der Test mit -stitchnogui brach für alle vier Dateien mit Code 1 ohne Diagnose ab. Siehe `PTGui11/cli-check.txt`. Keine bestätigte PTGui-Montage.

### Testebenen und Grenzen

Unter `layers11` liegen 16 überprüfte RGBA-TIFFs mit 12288 × 4096 Pixeln und 16 Bit je Kanal. Die Testprojektion wurde separat aus Sternpaaren und WCS berechnet. Sie ist unabhängig von der Hugin-Optimierung. Die fünffache Kreuzvalidierung des Kameramodells ergab 1,19 px Median und 2,78 px P95 im jeweiligen zweiten Eingabebild. Die RGB-Vorschau zeigt deutliche Helligkeitsunterschiede und versetzte Landschaft. Für eine fertige Montage muss der Vordergrund getrennt behandelt werden.

- `RGB.tif` und `Soft_*.tif` bilden die 14 Hauptebenen. `blend_check.jpg` zeigt einen Ausschnitt mit 0 %, 25 % und 75 % DSC_7154.
- `Geminiden_WCS.tif` ist die direkte Projektion des Masters. `Geminiden_local.tif` ist eine alternative lokale Korrektur mit 62,1 % der gültigen WCS-Fläche. Die 1.033 versetzten Messfenster ergaben 0,60 px Median und 5,78 px P95. Die Korrektur kann Bahnen am Maskenrand abschneiden und enthält weiterhin den Himmel. Nicht beide Varianten gleichzeitig einblenden.
- Automatische Tests mit Siril-Python, Qt offscreen und Hugin im Suchpfad ergaben 367 bestanden, keine übersprungenen Tests, drei Astropy-Warnungen. Nachweis in `pytest_full.txt`.

## Historie des ersten Laufs mit vier Panels

Die [ursprüngliche Dateiliste](pppp-panotest-inputs.csv) dokumentiert die damalige Ordnerzuordnung. Der damals fehlende Bezug von DSC_7186 ist durch das neue RGB05 geklärt.

Arbeitsverzeichnis `F:\Fotos\AstroProjects\siril scrip testdata\PPPP-Pano-1223`. PPPP 0.2.0 über PanelPipeline, Siril CLI 1.4.6 mit sirilpy 1.0.27. PTGui 13.7 installiert. Die Desktop-Steuerung brach vor dem Start mit einem Sandbox-Fehler ab. Der PTGui-Import und das native Rendering sind ungeprüft.

| Pfad im Arbeitsverzeichnis | Verwendung |
|---|---|
| `project.json` | Vier RGB-Panels mit Arbeitskopien, ohne Softstar-Beimischung |
| `900_panorama/Geminiden RGB4_kontrollpunkte.pto` | Vollständiges RGB-Projekt mit 240 Sternpaaren. Die ältere Datei „Geminiden 2026“ enthält nur drei Panels. |
| `900_panorama/RGB_Meteors_CP.pto` | Vier Panels und neun FFFF-Kacheln mit insgesamt 913 Punktpaaren |
| `900_panorama/*_legacy.pts`, `*_points.csv` | Experimentelle PTGui-Übergabe und nachprüfbare Koordinaten. Alle Bildpfade und Punktgrenzen geprüft. |
| `test_layers/` | Gemeinsame Testprojektion, 8600 × 6200, 16-Bit-RGBA, fünf registrierte Einzelbilder, zwei lokal korrigierte Ebenen und RGB |
| `layers/` | Zwischenstände einschließlich unkorrigierter WCS-Projektionen. Für den Vergleich die Dateien in test_layers verwenden. |
| `meteors/` | FFFF-Kacheln, Masken, Layout und Manifest |

Ziel sind ein RGB-Panorama, sechs unabhängig nutzbare Softstar-Aufnahmen und eine Geminiden-Ebene in derselben PTGui-Projektion. Häkchen dokumentieren ausgeführte Prüfungen. Das Ergebnis steht jeweils daneben.

## 1. Import ohne Bildverarbeitung

- [x] Gesamten Quellordner mit Python und dem Vorschaupfad aus `pppp/app_import.py` prüfen. Zum Wiederholen im Projektverzeichnis in PowerShell ausführen.

~~~powershell
python -B -c "from pppp.autoimport import scan, group_images; groups=group_images(scan(r'F:\Fotos\AstroProjects\2026-12-15 - Panotestdata'), 3.0); [print(g.kind,len(g.files),*[i.path for i in g.files],sep='\n') for g in groups]"
~~~

- [x] **Dateierkennung bestanden.** 42 NEFs und zwei Meteor-TIFFs gefunden. Das Meteor-FITS, frühere Prozessdateien und Nebenprodukte sind keine zusätzlichen Eingaben der Vorschau.
- [x] **Paneltrennung fehlgeschlagen.** Für jedes RGB-Panel muss eine Gruppe exakt seine neun Pfade enthalten. Ergebnis 0 von 4. Keine Softstar-Aufnahme steht allein.

| Gruppe | Anzahl | Tatsächlicher Inhalt |
|---|---:|---|
| 1 | 2 | Meteor-TIFF und gestrecktes TIFF als Lights |
| 2 | 31 | DSC_7145–7175, RGB 01–03 plus Softstar 01 und 02 |
| 3 | 11 | DSC_7176–7186, Softstar 03 plus RGB 04 und Softstar 04 |

Alle NEFs haben denselben Gruppenschlüssel (NIKON Z5_2, Viltrox AF 16/1.8 Z, 16 mm, ISO 3200, 15 s). Bei 3 Minuten Standardabstand trennt PPPP erst zwischen 7175 und 7176 (5 min 37 s). Ordnerwechsel und Mitternacht trennen die Serie nicht. Damit landet sogar Softstar 03 beim nächsten RGB-Panel.

## 2. Ersatzzuordnung nach Ordnernamen

- [x] Panelnummer aus `Panel RGB NN` übernehmen, NEFs direkt oder unter `LIGHTS` zulassen. Den Namensbestandteil `Softstar` auch in `Softstart` erkennen. Jede dieser Dateien als eigene Gruppe führen. Meteorordner separat halten.
- [x] **Bestanden.** Jede vorselektierte Liste einzeln an `group_images` übergeben. Zehnmal genau eine Gruppe mit den erwarteten Dateien erhalten. Alle 42 Pfade eindeutig, keine Doppelbelegung. Bis hier wurde nur der Importkern getestet.

| Referenz | RGB-NEFs inklusive Grenzen | Einzeln zu registrierende NEFs |
|---|---|---|
| RGB01 | DSC_7145–7153 | DSC_7154, DSC_7155, DSC_7156 |
| RGB02 | DSC_7157–7165 | DSC_7166 |
| RGB03 | DSC_7167–7175 | DSC_7176 |
| RGB04 | DSC_7177–7185 | DSC_7186 |

## 3. Testprojekt und Übergabe an PPPP

- [x] Arbeitsverzeichnis PPPP-Pano-1223 bei 1462 GiB freiem Speicher angelegt. Quelldaten und vorhandene Prozessordner unverändert.
- [x] Zehn Eingabeordner, 42 SHA-256-Vergleiche bestanden. Nachweis in checksums.txt.
- [x] Projekt gespeichert und erneut geladen. Vier RGB-Gruppen mit je neun erwarteten NEFs. Softstar getrennt gehalten.

## 4. RGB-Verarbeitung in Siril über PPPP

Profil `nikonz5-2__viltrox-af-16-1-8-z__ohne`, RGGB, Debayering ohne Kalibrierungsframes, Homographie mit Profilkorrektur, Referenz jeweils Bild 5. Winsorisierte Sigma-Rejection 3/3, addscale, Rauschgewichtung, kein Drizzle, kein Beschnitt, keine Hintergrund- oder Farbkalibrierung. Alle vier Exporte 6064 × 4040, TAN-SIP und lineares 16-Bit-TIFF. Korrelation des grünen Kanals nach Zeilenumkehr jeweils > 0,9999999.

| Panel | registriert | Median FWHM in px | Median Rundheit | Plate Solving |
|---|---:|---:|---:|---|
| 01 | 9/9 | 3,27 | 0,724 | Vollbild |
| 02 | 9/9 | 3,51 | 0,723 | Vollbild |
| 03 | 9/9 | 3,57 | 0,746 | Vollbild |
| 04 | 9/9 | 3,88 | 0,739 | Vollbild zweimal fehlgeschlagen, beim ersten Versuch Astrometry.net Signal 11. Mittige 2800 × 2800 gelöst, CRPIX um 1632 und 620 verschoben, volle Bilddaten erhalten. |

Einzelmessungen in den jeweiligen 200_calibrate/pp_f1_.seq, Zusammenfassung in qa2.txt. Siril meldete trotz Python-Ausnahme einen erfolgreichen Skriptabschluss. Deshalb zusätzlich runner.log und Ausgabedateien prüfen.

- [x] RGB01 als Pilot durchgeführt, RAW-Entwicklung und Abmessungen geprüft.
- [x] Registrierung und Stacking aller vier Panels durchgeführt. Keine Ausschlüsse.
- [x] 100-%-Stichprobe in Zentrum und vier Eckbereichen je Panel in corners.png gepr?ft. Zentrum ohne auff?llige Verdopplung, Randsterne teils l?nglich. RGB01 und RGB04 enthalten Landschaft. F?r die endg?ltige Montage Vordergrund separat maskieren.
- [x] Dieselben Stichproben auf die vier Exporte angewandt. Laufzeiten und Fehlermeldungen in pilot.txt, batch.txt, retry.txt und center.txt.

## 5. Softstar-Einzelregistrierung

Erster Versuch nach Ordnern nur bei 7154 erfolgreich. Alle sechs Bildzentren separat über einen Ausschnitt gelöst. Danach für fünf Bilder das mittlere RGB-NEF als geometrische Referenz wie im Stack verwendet. Unabhängiger Vergleich von Sternzentren gegen den Stack mit maximal 5 px Suchradius. Die Statistik ist auf Treffer innerhalb des Radius beschränkt und enthält mögliche Fehlzuordnungen. Die Ordnerbezeichnung allein belegt den verwendeten Filter nicht.

Jede Datei separat entwickeln und auf den zugehörigen fertigen RGB-Stack registrieren. Keine gemeinsame Integration. Pro Bild Transformation, gültige Fläche und Restfehler an unabhängigen, ungesättigten Sternen in Mitte und Randbereichen prüfen. Bei zu wenigen brauchbaren Sternen manuelle Kontrollpunkte prüfen und den Fall offen lassen. Zielwert für den Median unter 1 px, identisches Pixelraster wie die Referenz.

| Erledigt | Bild | Referenz | Median / Randprüfung / Ausgabepfad |
|---|---|---|---|
| [x] | 7154 | RGB01 | 4279 Treffer, Median 0,24 px, P95 0,62 px, Randmedian 0,25 px |
| [x] | 7155 | RGB02 | 4380 Treffer, 0,27 / 0,93 / 0,33 px |
| [x] | 7156 | RGB02 | 4388 Treffer, 0,21 / 0,52 / 0,22 px |
| [x] | 7166 | RGB03 | 4380 Treffer, 0,20 / 0,50 / 0,21 px |
| [x] | 7176 | RGB04 | 2336 Treffer, 0,26 / 4,40 / 0,57 px. Rand prüfen. |
| [x] | 7186 | eigenes Feld | Zentrum RA 135,32°, Dec +21,18°. Nur Überlappung lokal auf das RGB-Panorama registriert. |

## 6. Stern-Kontrollpunkte und PTGui

- [x] Alle sechs RGB-Paare verbunden, je 40 Punkte. Separater Geometrietest mit fünffacher Kreuzvalidierung und projektiven Kameramatrizen. Die Fehler beziehen sich auf das jeweils zweite Bild in Originalpixeln. Keine Messung aus PTGui.

| Paar | Median px | P95 px |
|---|---:|---:|
| 01–02 | 1,33 | 2,52 |
| 01–03 | 1,20 | 1,94 |
| 01–04 | 0,99 | 2,10 |
| 02–03 | 1,33 | 2,21 |
| 02–04 | 1,20 | 2,71 |
| 03–04 | 1,46 | 2,79 |

Die Zielwerte wurden verfehlt. Eine zusätzliche kubische Korrektur brachte bei 03–04 höhere Randfehler und wurde verworfen. Testprojektion aus den vier RGB-Matrizen mit weichen Überblendungen, ohne photometrische Angleichung oder getrennte Landschaftsregistrierung.

- [ ] An einem überlappenden RGB-Paar zuerst prüfen, ob PTGui die von PPPP erzeugten PTO-Bildzuordnungen und Kontrollpunkte übernimmt. Punktzahl und Pixelkoordinaten stichprobenartig vor und nach dem Import vergleichen. Bei Inkompatibilität den Übergabefehler separat protokollieren und für den Bildtest Sternpunkte in PTGui setzen.
- [ ] Alle sechs möglichen RGB-Paare anhand der WCS-Flächen auf Überlappung prüfen. Je nutzbarem Paar Sternpunkte über die gemeinsame Fläche verteilen. Landschaft, Meteore und gesättigte Sterne ausschließen. Alle vier Panels müssen direkt oder indirekt verbunden sein.
- [ ] RGB-Geometrie optimieren. Pro Paar Punktzahl, Median und 95. Perzentil der Fehler in Pixeln erfassen. Vorläufige Ziele bei ausreichender Überlappung ≥ 30 Punkte, Median < 0,5 px und P95 < 1,5 px. Auffällige Punkte im Bild prüfen und Ausschlüsse begründen.
- [ ] Projektkopie mit fester Geometrie speichern. Für jedes registrierte Softstar-Bild die Parameter seines RGB-Panels übernehmen. Sechs getrennte Ebenen mit identischer Projektion, Leinwand, Ausrichtung und Beschnitt rendern. Außerhalb der Bildfläche Transparenz prüfen.

## 7. Geminiden und Endkontrolle

- [x] Master 8288 × 5520 mit ZPN-WCS und sichtbaren Sternen. FFFF über ssss.facet_master, 24-mm-Raster, neun Kacheln à 5088 × 3392. Abdeckungsstichprobe 49 % einfach und 51 % mehrfach. Maximaler interner WCS-Fehler 0,0005 px. Dieser Wert prüft ausschließlich die Übertragung des Master-WCS.
- [x] 602 Kontrollpunkte zwischen Kacheln, 71 zwischen RGB und Kacheln, 240 zwischen RGB-Panels. Nur eine der acht direkten RGB-Kachel-Verbindungen erreicht 30 Punkte. Schwache Verbindungen vor einer Optimierung kontrollieren.
- [x] Direkte WCS-Projektion des Masters zeigt Abweichungen bis zu vielen Dutzend Pixeln. Für den Ebenentest den Master zusammenhängend projiziert, um Kachelnähte zu vermeiden. Lokale Verschiebung über Phasenkorrelation von Sternfeldern und Interpolation korrigiert. Unzureichend gestützte Bereiche transparent gelassen. Dadurch können Meteorbahnen am Maskenrand abgeschnitten sein. Geminiden enthält auch Himmel und Landschaft.
- [x] Kontrolle auf versetztem, teilweise überlappendem Messraster. 7186 bei 264 Messfenstern mit 0,15 px Median und 0,67 px P95. Geminiden bei 357 Messfenstern mit 0,54 px Median und 3,14 px P95. Diese Werte betreffen lokale Verschiebungen im Panorama, keine Einzelsternfehler. Siehe refine.log. Keine Freigabe als fertiges Panorama.

- [ ] Registrierten FITS-Master aus dem Meteorordner auf Linearität, WCS, Fisheye-Modell und Reststerne prüfen. TIFF-Varianten nur zum Vergleich verwenden.
- [x] FFFF-Kacheln mit Layout und Manifest gespeichert. Abdeckung und WCS-?bertragung gepr?ft.
- [ ] Kacheln über Sterne an das feste RGB-Panorama anbinden. Bei fehlenden Sternen nur mit geprüfter WCS-Referenz fortfahren. Ohne belastbare Referenz die Ausrichtung als ungeprüft markieren. Meteorbahnen an Kachelgrenzen auf Lücken und Duplikate prüfen.
- [ ] RGB, sechs Softstar-Ebenen und Meteor-Ebene deckungsgleich übereinanderlegen. Bei 100 % Zentrum, Ecken und Nähte durch Ein- und Ausblenden prüfen. Zwei Einstellungen der Softstar-Stärke vergleichen. PTGui-Projekt erneut öffnen und Dateiverweise kontrollieren.

## Laufprotokoll

Pro Prüfschritt eine Zeile ergänzen. Fehler mit Eingabedatei, Einstellungen, Logauszug und reproduzierbaren Schritten belegen. Wiederholungen separat erfassen.

| Datum | Schritt | Ergebnis | Nachweis / nächster Schritt |
|---|---|---|---|
| 23.12.2026 | 1 | Gruppierung fehlgeschlagen | 2 + 31 + 11 Dateien, Vorschau verwerfen |
| 23.12.2026 | 2 | bestanden | CSV mit 4 × 9 und 6 × 1 NEFs |
| 23.12.2026 | 3 | bestanden | 42 Arbeitskopien und Projekt geprüft |
| 23.12.2026 | 4 | teilweise | 36/36 registriert, RGB04 mit Ersatzlösung, Sichtprüfung bei 100 % offen |
| 23.12.2026 | 5 | teilweise | Fünf direkte Registrierungen, 7186 lokal im Überlappungsbereich |
| 23.12.2026 | 6 | teilweise | Kontrollpunkte vorhanden, Genauigkeitsziel verfehlt, PTGui-Import offen |
| 23.12.2026 | 7 | teilweise | Testebenen erzeugt, Randbereiche und Meteorbahnen noch zu prüfen |
