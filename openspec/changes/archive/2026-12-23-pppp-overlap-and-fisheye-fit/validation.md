# PPPP – Validierung mit den Panotestdaten vom 15.12.2026

OpenSpec-Change `pppp-overlap-and-fisheye-fit`

## Prüfablauf

- [x] Elf bereits registrierte lineare RGB-Stacks als Master in ein separates Projekt übernehmen. Kein erneuter RAW-Import, kein erneutes Stacking und keine Änderung der Softstar-Zuordnung.
- [x] Überlappungen über FITS-WCS vergleichen. Pro Himmelsposition und Kanal den Median aus 81 Pixeln bilden. Ein Fünftel der Gitterpositionen vom Fit ausnehmen. Offset und zwei radiale Terme in logarithmischer Intensität robust anpassen. Verstärkung auf 1/3 bis 3 begrenzen. Median und P95 müssen pro Panel sinken.
- [x] Alle elf Panels bestehen. Koeffizienten und Prüfwerte stehen in balance.json sowie in project/P*/700_export/.done.json. Siril verwendet für alle Anzeigekopien dieselbe Kurve `mtf 0 0.0360480625 1`. Die linearen Ausgangsprodukte bleiben erhalten.
- [x] Mit einem zweiten, zufälligen Himmelsraster (Seed 77, 24.000 Positionen) die exportierten TIFFs gegen Shared_RGB prüfen. Für beide Varianten dieselben 62.394 Positionspaare verwenden, alle drei Kanäle im alten Bildpaar über 1.000 von 65.535. Die absolute Differenz der Kanalmediane in Prozentpunkten des TIFF-Wertebereichs sinkt im Median von 7,69 auf 1,40 und im P95 von 21,30 auf 4,92. Überlappungen können mehrfach vertreten sein. Helligkeitsverläufe am Horizont bleiben möglich.
- [x] Den registrierten Geminiden-Master mit dem DDDD-Profil nikon-z7-2__ttartisan__ohne und lokalem Hipparcos-Katalog neu lösen. 2.069 Trainingssterne, 599 zurückgehaltene Zuordnungen in 12 von 12 Bildfeldern. Die neue Lösung schlägt die Zuordnungen im Suchradius von 8 Pixeln vor. Beide Lösungen werden an denselben Treffern bewertet. Die Stichprobe erfasst keine verfehlten Zuordnungen. Im Master sinken Median und P95 von 83,03 und 271,93 auf 0,30 und 2,06 Pixel. Details in facets/astrometry.json.
- [x] FFFF erzeugt neun TAN-Kacheln, laut Abdeckungsprüfung 0 % ungedeckt. Für Hugin erhalten sie eine eigene, untereinander gemeinsame Asinh-Kurve und transparente Außenflächen.
- [x] Mit wcs2pto Sternpaare messen. Die optimierte RGB-Geometrie bleibt fest. Hugin autooptimiser -n optimiert Gier-, Nick- und Rollwinkel der neun Kacheln. pano_trafo misst die Abstände auf der 15.190 × 7.649 Pixel großen Panoramafläche.
- [x] Alle Bildpfade prüfen und mit nona bei 10 % Auflösung 11 bzw. 20 Ebenen erfolgreich remappen. Bei den Geminiden-TIFFs meldet nona fehlende SampleFormat-Tags und erkennt UINT16.

## Hugin nach Optimierung

| Paare | Punkte | Median px | P95 px | Maximum px |
|---|---:|---:|---:|---:|
| RGB untereinander | 1.906 | 0,65 | 1,51 | 6,26 |
| RGB zu Geminiden | 2.100 | 0,69 | 1,66 | 8,07 |
| Geminiden untereinander | 582 | 0,40 | 1,67 | 2,82 |

Alle neun Kacheln sind direkt mit RGB verbunden. 34 der 2.100 Übergangspunkte liegen über 3 Pixeln. Vor der Winkeloptimierung lagen diese 2.100 Punkte bei 82,99 Pixeln Median. Im früheren Projekt lag der Median nach Optimierung bei 5,73 Pixeln auf nur 335 anderen Übergangspunkten. Die Punktmengen sind nicht direkt vergleichbar. Die Hugin-Werte sind Anpassungsfehler der verwendeten Kontrollpunkte. Sie belegen keine exakte Lage jeder Meteorbahn.

## Sichtprüfung

Zuerst review/RGB11_balanced.pto öffnen. Für die zweite Prüfung review/RGB11_Geminiden.pto öffnen und Bilder 11 bis 19 einzeln zu den Bildern 0 bis 10 zuschalten. Sterne am Rand und an den Bahnen vergleichen. Die Kacheln enthalten auch den Fisheye-Himmel. Die Projekte sind Prüfstände ohne isolierte Meteor- oder Softstar-Ebenen. Der Projektaufbau für diesen Vergleich erfolgte mit einem separaten Testskript. Der automatische RGB-Abgleich und die Master-Verfeinerung sind im Anwendungscode integriert.


## Regressionstests

377 Tests bestanden, drei Astropy-Warnungen in test_check und test_lens.
