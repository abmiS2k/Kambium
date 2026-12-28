# Kambium für macOS

Kambium ist eine lokale PDF-Bibliothek für Unterrichtsunterlagen, Normen und handschriftliche Ergänzungen. Die Suche führt direkt zur markierten Fundstelle im Original. Sie funktioniert ohne Internet.

[Mac-Version herunterladen](https://github.com/abmiS2k/Kambium-Downloads/releases/latest) · [Handbuch](docs/Handbuch.md) · [Versionen](https://github.com/abmiS2k/Kambium/releases)

[Design und Komponenten](docs/Komponenten.md) · [Entwicklung und Freigabe](CONTRIBUTING.md)

## Neu in 0.37.0

Hermes zeigt nach dem Durchgang, wie viele Seiten gespeichert wurden und welche einen neuen Versuch benötigen. Die Laufdetails lassen sich nach HTTP-422-Fehlern durchsuchen. Während einer Analyse pausiert die automatische Quellenprüfung mit OCR. Der [Fachrechner](docs/Handbuch.md#fachrechner) erkennt weitere mathematische Zeichen und bietet beim Einlesen von Screenshots eine Zeichenauswahl.

## Neu in 0.36.1

Bei HTTP 422 stellt die Hermes-Schnellanalyse einzelne abgelehnte Seiten zurück und bearbeitet die übrigen weiter. Nach der Vernetzung kannst du gezielt die zurückgestellten Seiten erneut versuchen. [Anleitung](docs/Handbuch.md#schnellanalyse-und-wissensnetz)

## Neu in 0.36.0

Nach einem Abbruch kannst du eine Hermes-Analyse fortsetzen oder neu planen. Die Laufdetails zeigen fehlgeschlagene Anfragen und den Durchsatz für Text- und Bildseiten getrennt. [Anleitung](docs/Handbuch.md#schnellanalyse-und-wissensnetz)

## Neu in 0.35.0

Der [Schnellstart](docs/Handbuch.md#schnellstart) hebt jede Funktion direkt im Fenster hervor. Hermes-Entwürfe lassen sich nach Modell filtern und entfernen. Der Fachrechner behält beim Blick ins Original deine Eingaben.

## Neu in 0.34.0

Im Auftragsverlauf kannst du gespeicherte Hermes-Entwürfe je Lauf mit der Originalseite vergleichen und bewerten. [Anleitung](docs/Handbuch.md#ergebnisse-eines-hermes-laufs-prüfen)

## Neu in 0.33.0

Die Hermes-Schnellanalyse bündelt kurze Texte und vernetzt die Ergebnisse lokal. Mit freigegebenen Seitenbildern vergleicht der Modelltest automatisch Bild- und Texteingaben. [Anleitung](docs/Handbuch.md#schnellanalyse-und-wissensnetz)

## Neu in 0.32.0

Hermes unterstützt Rapid-MLX neben llama.cpp. Vergleiche beide Laufzeiten mit denselben Seiten und unveränderten Entwürfen. Bei Neuanalysen lassen sich doppelte Modellaufrufe vermeiden. [Anleitung](docs/Handbuch.md#rapid-mlx-über-hermes)

## Neu in 0.31.0

Die [Hermes-Schnellanalyse](docs/Handbuch.md#schnellanalyse-und-wissensnetz) kann Seiten nach bisherigem Modell und Bearbeitungsstand auswählen. Laufdetails zeigen die Verteilung und neue Tageszahlen.

## Neu in 0.30.0

Die [Bibliothek](docs/Handbuch.md#bibliothek-verwalten) kombiniert frei benennbare Kategorien mit Kursordnern. Unter **Analyse** verarbeiten Hermes und ChatGPT standardmässig nur offene Seiten. Über **Eigener Auftrag** kannst du bestehende Analysen ersetzen. Unter **Analyse → Wissensnetz** findest du die Verknüpfungen. Die folgenden Versionshinweise beschreiben den jeweiligen damaligen Stand.

## Wer hat Kambium programmiert?

Die Projektleitung gibt die Anforderungen, die Gestaltung und die Prioritäten vor und testet Kambium im Alltag. OpenAI Codex hat im Auftrag der Projektleitung die Anwendung programmiert, Tests geschrieben und Releases vorbereitet. Die [Pull Requests](https://github.com/abmiS2k/Kambium/pulls?q=is%3Apr+is%3Amerged) dokumentieren die Änderungen. Für die Offline-Suche ist kein OpenAI-Konto nötig.

## Neu in 0.29.0

Die [Schnellanalyse und das Wissensnetz](docs/Handbuch.md#wissensnetz-und-quellenprüfung) verbinden die lokale Aufbereitung mit der Offline-Suche, dem Vergleich zweier Originalseiten und der Prüfung abweichender Messwerte.

## Neu in 0.25.1

**Einstellungen → Schnellanalyse** erkennt die lokale Hermes Runtime und listet die vom Router bereitgestellten Modelle unabhängig von der Modellfamilie auf. Kambium merkt sich die Auswahl. Bestehende manuelle Verbindungen bleiben erhalten. [Einrichtung](docs/Handbuch.md#schnellanalyse-mit-llamacpp)

## Neu in 0.25.0

Die [Schnellanalyse](docs/Handbuch.md#schnellanalyse-mit-llamacpp) verarbeitet offene Seiten in einem eigenen Prozess über llama.cpp. Hermes startet oder pausiert den Auftrag. Die lokale Vorauswahl nutzt verfügbare macOS-Sprachvektoren, Fachbegriffe und Synonyme. Unter **Analyse** findest du den Testlauf und die Verbrauchsanzeige.

## Neu in 0.24.0

Hermes kann direkt auf die freigegebene Bibliothek zugreifen, OCR-Text und Seitenbilder auswerten und belegte Querverweise zwischen PDFs vorschlagen. Unter **Einstellungen → Hermes-Zugriff** findest du den Terminalbefehl und den Auftrag, mit dem Hermes deinen eigenen Skill erstellt. [Anleitung](docs/Handbuch.md#kambium-aus-hermes-steuern)

## Neu in 0.23.0

Bei aktivem Hermes-Plugin `mobile_device` bietet Kambium eine gezielte Anpassung des Standardprofils mit Sicherung an.

Hermes kann den lokalen Schlüssel auf Wunsch pro Port im macOS-Schlüsselbund speichern. [Einrichtung und Entfernen](docs/Handbuch.md#hermes-einrichten)

## Neu in 0.22.0

- Alle sieben Hauptansichten verwenden die gemeinsame Kambium-Oberfläche. Suche, Tabellen, Formulare und Auswahllisten folgen denselben Gestaltungsregeln.
- Bei Hermes zuerst die Verbindung prüfen, danach Modell und Freigaben auswählen. Die Zugangsdaten bleiben auf die Sitzung beschränkt.
- Beim Import bleiben mehrzeilige Hinweise unter dem zugehörigen Feld. Im Fachrechner stehen Wert und Einheit nebeneinander. Ausstehende Vorschauen werden beim Beenden gestoppt.

## Neu in 0.21.0

- Unter **Einstellungen → Lokales Modell → Hermes** kannst du ein lokales Hermes-Agent-Gateway verbinden und das Modell aus der Liste wählen. Die Bildanalyse ist optional.
- Kambium verbindet sich mit 127.0.0.1, standardmässig auf Port 8642. Der lokale Schlüssel gilt in Kambium nur für die laufende Sitzung. Verwende ein separates Hermes-Profil mit lokalem Modell ohne externe Weiterleitung, MCP-Server oder Werkzeuge. Hermes kann Sitzungen speichern.
- Logo und Symbole verwenden 256 dpi und eine vierfache Auflösung pro Achse für die Darstellung. Das macOS-Icon wurde in allen zehn Grössen neu gerendert.

## Neu in 0.20.0

- Im **Fachrechner** zeigt die Liste Titel und Grundformel. Der Dateiname bleibt durchsuchbar.
- Für jede Eingabe und das Ergebnis gibt es genau eine Einheitenauswahl. Kambium rechnet kompatible Einheiten um. So ergeben 60 s Rüstzeit und 120 min Ausführungszeit zusammen **121 min**. Fehlende oder unvereinbare Einheiten verhindern die Ausgabe.
- Über «Originalseite öffnen» erscheint ein Ausschnitt aus dem PDF, wenn die Formel anhand der Textpositionen auffindbar ist. Die rechte Karte hat einen einheitlich abgerundeten Rahmen.
- Prüfe bei unbekannten Quellenformeln fest eingebaute Umrechnungsfaktoren am Original. Kambium rechnet solche Formeln mit SI-Einheiten und behandelt reine Zahlen als dimensionslose Faktoren.

## Neu in 0.19.1

Behebt den Startabbruch von 0.19.0 beim Einlesen von Abkürzungen mit Bindestrichen und Leerzeichen. Die abgebrochene Indexierung wird beim nächsten Start automatisch wiederholt.

Wenn Kambium sofort wieder schliesst, lade **Kambium.dmg** direkt herunter und ersetze nur die App in «Programme». Die Bibliothek bleibt erhalten. Ein erneuter Import ist nicht nötig.

## Neu in 0.19.0

- **Abkürzungen** steht neben den Fachbegriffen. Suche nach Kürzel oder Langform. Kambium zeigt die Herkunft an und öffnet die Fundstelle im PDF. Mehrere Bedeutungen bleiben getrennt sichtbar.
- Bestehende Unterlagen werden beim ersten Öffnen lokal auf Abkürzungen geprüft. Der erste Start kann daher etwas länger dauern. Ein erneuter Import und ein KI-Modell sind dafür nicht nötig.
- **Analyse** zeigt den Stand für den gewählten Umfang in drei Zeilen. Die Seitenangabe in der PDF-Ansicht hat mehr Abstand zu den Schaltflächen.
- **Fachrechner** filtert Wortlisten und Einheitenangaben aus den automatisch erkannten Formeln. Die Bereinigung erfasst auch bestehende Einträge. Originale und manuell bestätigte Screenshots bleiben erhalten.

## Neu in 0.18.0

- Kambium liest Beschriftungen in eingebetteten Bildern auch auf PDF-Seiten mit digitalem Text. Für bestehende PDFs wähle **Analyse → Auftrag planen → Gesamte Bibliothek → Aufgaben wählen → Bilder und Grafiken lesen**. Einzelne PNG- und JPEG-Dateien lassen sich ebenfalls importieren.
- Optional beschreibt ein lokales Bildmodell Abbildungen und Vektorzeichnungen. Es erhält ein Bild der ganzen Seite. Verwende nur vertrauenswürdige lokale Server. Vergleiche KI-Entwürfe mit dem Original.
- Im Fachrechner kannst du für jede Eingabe und das Ergebnis passende Einheiten wählen. Bei Formeln aus Unterlagen oder Screenshots gib zuerst die in der Quelle verwendeten Einheiten an.
- Wähle automatisch oder 0 bis 10 Nachkommastellen. Nur die Ausgabe wird gerundet. Ein gerundetes Ergebnis trägt **≈** und den Hinweis **Gerundet**. Exakte Ergebnisse behalten **=**.

## Neu in 0.17.0

- Die Suche aktualisiert die Treffer beim Tippen. Die PDF-Vorschau rendert mit höherer Pixeldichte. Mausradbewegungen werden geglättet.
- Der Fachrechner zeigt Gegeben, Gesucht, Lösungsweg und Ergebnis. Er enthält acht Grundformeln. Gleichungen aus PDFs und lokal eingefügten Screenshots stehen vor den Grundformeln.
- Wähle für bereits importierte PDFs **Analyse → Auftrag planen → Gesamte Bibliothek → Aufgaben wählen → Formeln erfassen**. Deaktiviere «Inhalte erschliessen», wenn du nur die lokale Formelsuche möchtest. Prüfe erkannte Formeln und Einheiten am Original.
- Unter **Bibliothek → Ordner → Modulübersicht auswählen** kannst du ein importiertes PDF als Leitlinie festlegen. Vorschläge berücksichtigen auch den Speicherort.
- Die Analyse zeigt den Bearbeitungsstand. Über das Stiftsymbol auf der Seite kannst du Vorschläge annehmen, bearbeiten oder ablehnen. KI-Entwürfe werden als Klartext angezeigt.

## Neu in 0.16.1

Kambium setzt die Analyse fort, wenn ein Modell keine Zusammenfassung oder nur ein Thema liefert. Bestehende Entwürfe bleiben auf diesen Seiten erhalten.

Der Abschlussbericht nennt die Anzahl der betroffenen Seiten und zeigt bis zu fünf Beispiele mit Dateiname und Seitenzahl. Um fehlende Entwürfe nachzuholen, starte die Analyse erneut und aktiviere «Vorhandene KI-Entwürfe behalten».

## Neu in 0.16.0

Die Cloud-Analyse bearbeitet wahlweise bis zu drei Seiten gleichzeitig und zeigt die gespeicherten Seiten pro Minute an. Für Text empfiehlt Kambium GPT-5.4 mini, sofern verfügbar. Bei erschöpftem Codex-Kontingent pausiert die Analyse und läuft bei offenem Kambium automatisch weiter.

## Neu in 0.15.0

Kambium verwendet eine gemeinsame [Komponentenbibliothek](docs/Komponenten.md). Dateiauswahl, Modellverwaltung, Berichte und Bestätigungen bleiben im Hauptfenster. Ziehe einen Ordner oder mehrere PDFs direkt aus dem Finder in Kambium.

## Einstieg

1. Laufende Importe und Prüfungen abschliessen. Die alte App beenden und Kambium.app nach Programme ziehen. Die Bibliothek bleibt erhalten. Die Entwicklerversion für Apple Silicon ist noch nicht von Apple notarisiert.
2. Über **Bibliothek → Importieren** einen Hauptordner oder einzelne PDFs auswählen. Kopien und Verknüpfungen sind möglich.
3. Mit **⌘F** suchen. Die Reiter trennen Unterlagen und Normen. Unter **Hinweise zur Seite** kannst du Vorschläge prüfen. **Analyse** führt durch alle optionalen Aufgaben.

## Neu in 0.14.0

Ein [Analyseassistent](docs/Handbuch.md#analyse) führt von der Auswahl bis zum Ergebnis. Das Fachlexikon zeigt Synonyme und Herkunft direkt im Hauptfenster.

## Neu in 0.13.0

Der Schnellstart erklärt Import, Suche und Kursmodule in drei Schritten. Über die Seitenleiste kannst du ihn wiederholen. Die Suche zeigt Textausschnitte aus den ersten Trefferseiten. In der Bibliothek markierst du PDFs einzeln oder gemeinsam. Bei genau einer Auswahl öffnet **Öffnen** das PDF in der Suche.

## Neu in 0.12.0

Unter **Bibliothek → Ordner → Kursmodule vorschlagen** kannst du Modul- und Themenordner prüfen und übernehmen. Die Cloud-Analyse startet wieder mit Codex 0.179. [Release-Hinweise](RELEASE.md)

## Neu in 0.11.1

Kambium erkennt die in ChatGPT.app integrierte Codex CLI. Unter **Einstellungen → ChatGPT und Codex** kannst du die App auch im Finder auswählen.

## Neu in 0.11.0

Stapelverarbeitung für alle PDFs und optionale ChatGPT-Anmeldung über Codex mit Modellauswahl.

## Neu in 0.10.0

Updates lassen sich unter **Einstellungen → Updates** ohne GitHub-Konto herunterladen. Kambium prüft die SHA-256-Prüfsumme vor dem Öffnen. Die Installation erfolgt im Finder. PDFium und Tesseract übernehmen die lokale PDF-Verarbeitung und Texterkennung. Erforderlich sind Apple Silicon und macOS 15 oder neuer.

## Neu in 0.9.1

Unter **Importieren** öffnet sich für Hauptordner und PDFs die native macOS-Dateiauswahl mit Finder-Seitenleiste. Mehrere PDFs lassen sich mit ⌘ auswählen. Die Ablage und den Zielordner bestimmst du anschliessend in Kambium.

## Neu in 0.9.0

- **Fachbegriffe** zeigt 48 Begriffsgruppen mit 137 Bezeichnungen und automatisch erkannte Begriffspaare aus der Bibliothek. **Synonyme** erweitert die Suche und lässt sich abschalten.
- **Nur Analysen** durchsucht gespeicherte Ergebnisse ohne Modellaufruf. Bei **PDFs + Analysen** haben PDF-Treffer Vorrang.
- Schnellere Ordnersuche und schnellerer PDF-Wechsel. Bestehende Bibliotheken werden beim ersten Öffnen einmalig für das Verzeichnis eingelesen. Ein erneuter Import ist nicht nötig.

## Neu in 0.8.0

Unter **Bibliothek** lassen sich PDFs nach Ordner, Quelle und Typ filtern, gemeinsam verschieben und aus der Bibliothek entfernen. **Nur Auswahl** zeigt auch Markierungen aus anderen Ordnern.

## Neu in 0.7.0

- [Lokale Installation und Updates](docs/Lokal.md) ohne kostenpflichtiges Apple-Entwicklerkonto.
- **Einstellungen → Lokales Modell** erkennt das Systemmodell von Apple Intelligence sowie Modelle laufender LM-Studio-, llama.cpp- und Ollama-Server.
- [Entwicklungsablauf](CONTRIBUTING.md) mit main, develop und automatischen Pull-Request-Tests.

## Bibliothek

- **Bibliothek → Ordner → Kursmodule vorschlagen** schlägt für vollständige Unterlagen Modul und Thema vor. [Vorschau und Regeln](docs/Handbuch.md#unterlagen-nach-kursmodulen-ordnen)

- **Seiten prüfen** arbeitet parallel mit Fortschritt und geschätzter Restzeit.
- **Bibliothek** ermöglicht das Entfernen mehrerer PDFs oder eines Ordners. [Auswirkungen auf Index und Quellen](docs/Handbuch.md#bibliothek-verwalten)
- Einheitliche Dialoge für Import, Verwaltung, Dateiauswahl und Analyse.
- **Analyse → Auftrag planen → Gesamte Bibliothek** für lokale Analyse, Cloud-Analyse, Neuaufbau des Index und Bestandsprüfung aller PDFs.
- [Cloud-Analyse](docs/Handbuch.md#cloud-analyse) mit ChatGPT über Codex, Modellauswahl aus der Liste und Freigabe pro Auftrag.

## Entwicklung

Python 3.12, PySide6, PDFium, Tesseract, SQLite FTS5 und Apple Vision. [Lokale Einrichtung](docs/Handbuch.md#auf-dem-mac-starten) und [Technik](docs/Handbuch.md#technik-und-grenzen).

```sh
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests
./Build.command
```

Der manuelle GitHub-Workflow baut und prüft die App auf Apple Silicon. Nur ein ausdrücklich als Release gestarteter Lauf auf main veröffentlicht ein DMG im öffentlichen Hauptrepository. Temporäre Build-Artefakte laufen nach sieben Tagen ab. Frühere Releases bleiben verfügbar.
