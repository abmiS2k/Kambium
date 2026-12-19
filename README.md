# Werkblatt für macOS

Erster Entwicklungsstand für Apple Silicon. Die Verwaltung importiert PDFs, erkennt Text, erzeugt bei Bedarf KI-Suchhinweise und exportiert eine Bibliothek für die geplante Windows-Leseanwendung. Windows ist noch in Entwicklungsvorbereitung.

## Auf dem Mac starten

Im Projektordner mit Python 3.12 für Apple Silicon und Internet für die Ersteinrichtung ausführen.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt certifi
python prepare.py
python app.py
```

Für eine lokale App mit Installationsabbild im Projektordner `./Build.command` starten. Nach den Tests erzeugt PyInstaller `dist/Werkblatt.app` und das Skript packt sie in `dist/Werkblatt.dmg`. Die Anwendung ist für lokale Entwicklung signiert. Apple-Notarisierung und Developer-ID-Signatur stehen aus.

## Bibliothek aufbauen

1. Über **PDFs importieren** eine oder mehrere Dateien auswählen. Die Originale bleiben unverändert. Eine Kopie und der Seitenindex liegen in `~/Library/Application Support/Werkblatt/`. Identische Dateien werden anhand von SHA-256 übersprungen.
2. SIA-, DIN-, ISO- und SN_-Dateinamen werden als Normen vorbelegt. Die Auswahl oben links auf ein Dokument setzen und bei Bedarf **Quellentyp ändern**. Zurück auf **Alle Dokumente** wechseln.
3. **Klebstoffe** priorisiert Unterlagen, **Normen Klebstoffe** priorisiert Normen. Beide Gruppen zeigen ihre Seitenzahl. Menü und Ergebnisse lassen sich über die Trennlinie verbreitern. Goldgelbe Markierungen liegen über der Vorschau.
4. Optional Ollama für macOS installieren, lokale Verarbeitung in Ollama aktivieren und vorab `ollama pull gemma3:4b` ausführen. Ollama muss laufen. Für den ersten Versuch **Seite analysieren** auswählen. **Dokument analysieren** überspringt bereits mit demselben Modell bearbeitete Seiten. Die Seitenanalyse kann mehrere Minuten dauern. Für einen erneuten Versuch auf einer Seite die Einzelanalyse verwenden.
5. **Bibliothek exportieren** erzeugt eine unverschlüsselte Datei mit Endung `.werkblatt`. Sie enthält alle PDFs und KI-Entwürfe. Ausschliesslich auf eigene, vertrauenswürdige Geräte kopieren.

## Technik und Grenzen

PyMuPDF extrahiert Text und Wortpositionen. Bei grossen Bildflächen, fehlendem Text mit Grafikinhalt oder auffälligen Steuerzeichen nutzt die App eingebettete Tesseract-OCR auf Deutsch und Englisch. Kleine eingebettete Bilder, mehrspaltige Tabellen, getrennte Wörter und Handschrift können unvollständig sein. Bei einem lokalen Bildmodell wird die Seite einschliesslich Anmerkungen als Bild mitgegeben. PDF-Text ist auf 10 000 Zeichen pro KI-Aufruf begrenzt. Modellantworten können Fehler enthalten. Zahlen und Normziffern am Original prüfen.

Die KI-Schnittstelle spricht nur mit Ollama unter 127.0.0.1:11434. Die Anwendung lehnt als Cloud-Modelle erkannte Modelle ab. Für strikt lokalen Betrieb in Ollama Cloud-Funktionen deaktivieren und das Gerät nach dem Download vom Netz trennen. Kein API-Schlüssel erforderlich. Die Suche nutzt SQLite FTS5 und Wortanfänge. Sie findet auch KI-Entwürfe, die getrennt vom Original angezeigt werden. Semantische Suche, Fachrechner und automatische Überprüfung der Antworten sind noch offen.

## Datenaustausch v1

ZIP mit manifest.json (Version, Dokumente, Prüfsumme des Index), library.sqlite (Tabellen documents und pages, UTF-8, FTS5) und pdf/&lt;sha256&gt;.pdf. Seitenzahlen beginnen bei 1. boxes enthält JSON-Listen aus Wort und vier normierten Koordinaten links, oben, rechts, unten nach Seitendrehung. KI-Entwürfe stehen in notes mit Modellbezeichnung in model. Vor dem künftigen Import müssen Pfade, Formatversion und Prüfsummen geprüft werden. Für die Windows-Anwendung ist kein Modell für die reine Indexsuche erforderlich.

## Entwicklung

`QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v` verwendet synthetische PDFs. OCR-Sprachdaten vorab mit prepare.py laden. Abhängigkeiten vor Weitergabe lizenzrechtlich prüfen, insbesondere PyMuPDF (AGPL oder kommerzielle Lizenz), Qt/PySide6 und Tesseract-Sprachdaten aus tessdata_fast (Apache 2.0). Keine Nutzerdaten einchecken.

## Ordnerimport ab 0.2.0

**Ordner importieren** liest alle PDFs aus dem ausgewählten Hauptordner und seinen Unterordnern ein. Versteckte Dateien und Ordner, symbolische Links und die eigene Bibliothek werden ausgelassen. Der sichtbare Dokumentname enthält den Pfad ab dem Hauptordner. Identische PDFs behalten den zuerst importierten Namen. Eine geänderte Datei wird als neues Dokument hinzugefügt. Erneutes Einlesen löscht keine früheren Fassungen. **Import abbrechen** beendet den Vorgang zwischen Seiten oder Dateien. Bereits abgeschlossene Dokumente bleiben erhalten. Einzelne Lesefehler stoppen den Stapel nicht.

## Updates

**Updates …** prüft auf ausdrücklichen Wunsch das neueste stabile GitHub-Release. Ohne angemeldete GitHub-CLI öffnet die App nach Bestätigung die private Release-Seite im Browser. Dort Versionsnummer vergleichen und bei Bedarf Werkblatt.dmg herunterladen.

Optional mit der GitHub-CLI aus Homebrew und Anmeldung über `gh auth login` kann die App die Version selbst vergleichen, das DMG nach Bestätigung in Downloads speichern und die von GitHub gelieferte SHA-256-Prüfsumme prüfen. Werkblatt erhält keine eingebauten Zugangsdaten. Die Prüfung überträgt keine Bibliotheksinhalte. Die Prüfsumme ersetzt keine Apple-Notarisierung.

Vor dem Ersetzen der App Werkblatt beenden, dann die neue App im Finder nach Programme ziehen und die alte Version ersetzen. Die Bibliothek liegt separat. Beim nächsten Start kann macOS erneut die Freigabe verlangen.
