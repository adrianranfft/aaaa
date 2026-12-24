# Geminiden – Registrierung vom 24.12.2026

Datensatz vom 15.12.2026. Prüfprojekt mit elf RGB-Stacks und neun Kacheln desselben registrierten Geminiden-Masters. Die aktuelle Benutzeransicht bleibt erhalten. Das Prüfprojekt verwendet die frühere equirektanguläre Fläche mit 15.190 × 7.649 Pixeln und 238,279° Bildwinkel.

## Kontrollpunkte

In Hugin trail-check.pto öffnen. Die letzten 13 Punkte sind Messungen aus den FFFF-Kacheln. Das Projekt registered.pto enthält die ursprünglichen 4.588 Sternpunkte. Hugin hat 4.601 Punkte im Prüfprojekt eingelesen. In landmarks.csv stehen die Bildnummern ab null, TIFF-Koordinaten und Abweichungen. Die Kandidaten 5, 6, 14, 17, 18, 20, 22, 27, 28, 30, 33, 35 und 40 liefern je einen Punkt. Median 0,915 px, P95 3,102 px. Die Kandidaten 22 und 40 liegen über 3 px zwischen Kacheln 13 und 16. Diese Punkte dienen der Kontrolle, da alle Kacheln dieselbe Quelle haben.

Der Detektor findet 40 helle Liniensegmente ab 100 px. Eine Bahn kann mehrere Segmente enthalten. Artefakte sind möglich. Auf 37 Segmenten waren 139 vollständige RGB-Vergleiche möglich. Der höchste Wert lag bei 1,18 gegenüber der Prüfschwelle 3 (mediane Helligkeit über dem lokalen Hintergrund in robusten Rauscheinheiten, Suchbereich ±8 px). Damit gibt es keine hinreichend belegte direkte RGB-Zuordnung. Schwache oder im Stack entfernte Spuren lassen sich so nicht ausschließen.

## Sternfehler und Optimierung

before.svg zeigt die Fehlervektoren 35-fach vergrößert, rot über 3 px. 23 von 34 Ausreißern betreffen die Kacheln 11 und 13. 26 betreffen RGB-Bild 4 oder 7. Das lokalisiert die Probleme, ohne eine Ursache zu beweisen. Bei der erneuten Winkeloptimierung wurden 422 Übergangspunkte räumlich zurückgehalten und 28 Trainingsausreißer im zweiten Fit entfernt. P95 auf den 422 Punkten stieg von 1,660 auf 1,694 px. Die Ausgangslösung bleibt erhalten. Sie hatte die 422 Punkte bereits im früheren Lauf verwendet. Die beiden neuen Fits wurden ohne sie gerechnet.

## Direkte Ebene und Sichtprüfung

trail-review.tif ist eine transparente 16-Bit-Prüfebene mit schmalen Streifen des linearen Masters. Sie enthält auch Hintergrund und Sterne innerhalb der Maske. Zum Prüfen zusammen mit dem unbeschnittenen RGB-Panorama gleicher Projektion öffnen und aufhellen. Die Achsenrichtung wurde korrigiert. Alle 13 Messpunkte liegen auf der Maske. Die globale Rotation weicht an 225 Kachelpositionen im Median um rund 0,81 px und im P95 um 2,31 px als Winkelfehler in Pixeln vom Hugin-Modell ab.

trails.csv nennt FITS-Endpunkte ab null und die Mitte im Panorama. Lokales P95 aus Sternpaaren im 400-px-Radius. Zuerst 24 (6,81 px), 5 (4,41), 34 (3,95), 22 (3,24), 32 (3,003) ansehen. Für 3, 7, 9, 13, 18, 35 und 37 fehlen fünf lokale Vergleichspaare. 27 Segmente liegen unter 2 px, eines zwischen 2 und 3 px. Die Werte beschreiben die lokale Sternregistrierung, nicht die tatsächliche Abweichung einer Meteorbahn.

## Wiederholung

Im Repository mit Hugin im PATH und Siril-Python ausführen. Der Zielordner muss neu sein.

    python -m pppp.meteor_registration PROJECT.pto FACETS MASTER.fit OUTPUT --rgb PPPP_PROJECT

Erwartet ein kombiniertes Hugin-Projekt mit RGB zuerst und danach den passend sortierten FFFF-Kacheln sowie facets/astrometry.json mit akzeptierter WCS. Optional enthält --confirmed FILE.csv manuell bestätigte identische Ereignisse als RGB-Index,Kachelindex,x,y,u,v ohne Kopfzeile in TIFF-Pixeln ab null. Nur geometrisch plausible Paare innerhalb 3 px gelangen in den Kandidaten-Fit. Die Identität muss anhand beider Aufnahmen geprüft sein. Der Befehl erzeugt Prüfprodukte und ersetzt keine Quelldateien.

381 Tests bestanden. Drei Astropy-Warnungen.
