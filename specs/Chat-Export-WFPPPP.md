# Chat-Export: WFPPPP / AAAA – Adrian's Awesome Astro Apps

Export der Nachrichten (Adrian und Claude). Werkzeugaufrufe und deren Ausgaben sind nicht enthalten. Vorher liegende Teile des Gesprächs sind nur als Zusammenfassung enthalten.

---

## Vorgeschichte (Zusammenfassung)

Ziel ist ein Siril-Python-Tool mit tkinter-Oberfläche. Es startete als „PanelStack“ und wurde in **WFPPPP** umbenannt („Wide-Field Pano Panel Pre-Processor“). Es automatisiert WBPP-ähnlich Multi-Panel-Aufnahmen: Verzeichnungskorrektur aus Objektivprofilen, Kalibrierung, Registrierung mit `-disto`, Stacking, Plate Solving, Hintergrundentfernung, SPCC-Farbkalibrierung, Export, StarNet und die Erzeugung einer Hugin-`.pto`.

Zusätzliche Werkzeuge: **Objektivprofile** (Verzeichnungsmessung) und **Meteore** (Meteor-Erkennung mit Master je Panel).

Festlegungen aus dem bisherigen Verlauf:
- SPCC ist verbindlich und hat einen eigenen Schritt.
- Die Schrittreihenfolge ist fest; Schritte können nur ausgelassen oder wiederholt werden.
- Schrittnummern in 100er-Abständen; Projektdatei mit Schema-Version.
- Hintergrundentfernung zweistufig: mild je Panel, finale Entfernung am Panorama.
- Meteor-Tool ist ein separates Werkzeug mit einem Master je Panel.

---

## Gesprächsverlauf

**Adrian:** Gut, dann haben wir jetzt die Anforderungen zusammengetragen. Du hast sie ja schon dokumentiert, richtig? Bitte validiere nochmal, dass alle Anforderungen im Dokument enthalten sind. Und dann bitte umsetzen.

**Claude:** Anforderungen geprüft: Fünf Punkte fehlten und sind ergänzt (Neustart ab einem Schritt bei automatisch gelöschten Vorstufen, feste Reihenfolge, Nachbarpanel-Bilder zurückgestellt, mittelnder Blender in Hugin, Panorama-Stacking ganz hinten). Umgesetzt als Version 0.2.0: Schrittnamen in 100ern, Projektversion und Migration, Schritt-Auswahl in der Oberfläche, milde Hintergrundentfernung je Panel, SPCC, StarNet, Hintergrund-Dialog, automatischer Import, Hugin-`.pto` mit Startpositionen und Kontrollpunkten sowie das Meteor-Tool. 18 automatische Tests laufen durch. Noch nicht mit echten Siril-Läufen geprüft.

**Adrian:** Soll ich die alten Dokumente löschen?

**Claude:** Erst nach Prüfung auf vollständige Abdeckung. Einige Punkte fehlten noch, die ich ergänzen würde.

**Adrian:** Okay, wenn es um die alten Dokumente geht, dann dürfen die gelöscht werden, wenn sie in den neuen vollständig abgedeckt sind.

**Claude:** Die Prüfung ergab Lücken (Registrierungsparameter, SIP-Ordnung, Warnungen, StarBeautifier-Ablauf, GraXpert-Einstellungen, Meteor-Schwellen und -Einschränkungen, Risiken). Vorschlag: ergänzen, danach löschen.

**Adrian:** Ja, machen.

**Claude:** Ergänzt in `WFPPPP-Anforderungen.md`, danach die beiden alten Dokumente und 17 Dateien unter `panelstack/` gelöscht.

**Adrian:** Dokumentation im Code auf Englisch anpassen, Ordnernamen auf Englisch. Wie sieht die Ordnerstruktur im scripts-Ordner aus?

**Claude:** Im Cloud-Arbeitsbereich gibt es keinen `scripts`-Ordner, und der Rechner war nicht erreichbar. Frage: welcher Ordner ist gemeint?

**Adrian:** Aber wie sehen die Ordner aus, in denen die Python-Skripte liegen müssen? Struktur zeigen.

**Claude:** Die Struktur mit `WFPPPP.py`, `Objektivprofile.py`, `Meteore.py` neben dem Paketordner `wfpppp/` und dem Testordner `tests/` gezeigt. Dieser Ordner kommt in den Siril-Skriptordner.

**Adrian:** Nur Kommentare, Docstrings und Ordner- und Dateinamen auf Englisch.

**Claude:** Umbenannt: Schrittordner (`100_convert` … `800_stars`), `000_calibration`, `_archive`, `sky_mask.json`, `meteors`. Tests laufen. Danach Kommentare und Docstrings übersetzt, Oberflächentexte bleiben deutsch.

**Adrian:** Und statt „panelstack“ nennen wir den Hauptordner ATAT – Adrian's tolle Astro Tool.

**Adrian:** Englische Alternative für „tolle“ mit T am Wortanfang.

**Claude:** „Terrific“ – ATAT = Adrian's Terrific Astro Tool.

**Adrian:** Oder AAAA – Adrian's awesome astro accessories? Alternative für „accessories“?

**Claude:** Vorschläge: „apps“ oder „applications“.

**Adrian:** apps!

**Claude:** Hauptordner heißt jetzt **AAAA – Adrian's Awesome Astro Apps**. Fehler korrigiert: ein englischer UI-Text nannte noch „PanelStack“. ZIP neu gebaut.

**Adrian:** Überarbeitung der kompletten Spec mit den neuen Namen.

**Claude:** Die Spezifikation `WFPPPP-Anforderungen.md` ist überarbeitet: neue Namen, Namenskonvention, Projektbaum, Modulübersicht. Außerdem wurden `Objektivprofile.py` und `Meteore.py` in `LensProfiles.py` und `Meteors.py` umbenannt, weil das deutsche Dateinamen waren. Die Projektkopien unter `claude/wfpppp/` sind noch alt; Synchronisierung angeboten.

**Adrian:** Chat vollständig exportieren.

**Claude:** Diese Datei.

---

## Offene Punkte zum Projekt

- Projektkopien unter `claude/wfpppp/` mit dem aktuellen Code synchronisieren (angeboten, nicht erledigt).
- Migration für Projekte, die mit 0.2.0 vor der Umbenennung der Ordner angelegt wurden (offen).
- Erster echter Lauf mit Siril und NEF-Daten: `register -disto=file` mit der eigenen `.wcs`, `-2pass` und Drizzle mit `-disto`, Orientierung der Hintergrund-Stützpunkte, SPCC-Namen (Z5 astromod, CLS-CCD), StarNet-Ausgabedateien.
- Alte Datei `panelstack.zip` im Ausgabeordner: löschen?
