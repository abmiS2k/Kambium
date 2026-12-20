# Kambium für macOS

Kambium ist eine lokale PDF-Bibliothek für Unterrichtsunterlagen, Normen und handschriftliche Ergänzungen. Die Suche führt direkt zur markierten Fundstelle im Original. Sie funktioniert ohne Internet.

[Mac-Version herunterladen](https://github.com/abmiS2k/Kambium-Downloads/releases/latest) · [Handbuch](docs/Handbuch.md) · [Versionen](https://github.com/abmiS2k/Kambium/releases)

## Einstieg

1. Laufende Importe und Prüfungen abschliessen. Die alte App beenden und Kambium.app nach Programme ziehen. Die Bibliothek bleibt erhalten. Die Entwicklerversion für Apple Silicon ist noch nicht von Apple notarisiert.
2. Über **Importieren** einen Hauptordner oder einzelne PDFs auswählen. Kopien und Verknüpfungen sind möglich.
3. Mit **⌘F** suchen. Die Reiter trennen Unterlagen und Normen. Über **Seitenprüfung & KI** lassen sich Hinweise bearbeiten und Analysen starten.

## Neu in 0.12.0

Unter **Werkzeuge → Nach Kursmodulen ordnen** kannst du Modul- und Themenordner prüfen und übernehmen. Die Cloud-Analyse startet wieder mit Codex 0.179. [Release-Hinweise](RELEASE.md)

## Neu in 0.11.1

Kambium erkennt die in ChatGPT.app integrierte Codex CLI. Unter **Werkzeuge → Codex einrichten** kannst du die App auch im Finder auswählen.

## Neu in 0.11.0

Stapelverarbeitung für alle PDFs und optionale ChatGPT-Anmeldung über Codex mit Modellauswahl.

## Neu in 0.10.0

Updates lassen sich unter **Werkzeuge → Updates** ohne GitHub-Konto herunterladen. Kambium prüft die SHA-256-Prüfsumme vor dem Öffnen. Die Installation erfolgt im Finder. PDFium und Tesseract übernehmen die lokale PDF-Verarbeitung und Texterkennung. Erforderlich sind Apple Silicon und macOS 15 oder neuer.

## Neu in 0.9.1

Unter **Importieren** öffnet sich für Hauptordner und PDFs die native macOS-Dateiauswahl mit Finder-Seitenleiste. Mehrere PDFs lassen sich mit ⌘ auswählen. Die Ablage und den Zielordner bestimmst du anschliessend in Kambium.

## Neu in 0.9.0

- **Fachbegriffe** zeigt 48 Begriffsgruppen mit 137 Bezeichnungen und automatisch erkannte Begriffspaare aus der Bibliothek. **Synonyme** erweitert die Suche und lässt sich abschalten.
- **Nur Analysen** durchsucht gespeicherte Ergebnisse ohne Modellaufruf. Bei **PDFs + Analysen** haben PDF-Treffer Vorrang.
- Schnellere Ordnersuche und schnellerer PDF-Wechsel. Bestehende Bibliotheken werden beim ersten Öffnen einmalig für das Verzeichnis eingelesen. Ein erneuter Import ist nicht nötig.

## Neu in 0.8.0

Unter **Bibliothek → Organisieren** lassen sich PDFs nach Ordner, Quelle und Typ filtern, gemeinsam verschieben und aus der Bibliothek entfernen. **Nur Auswahl** zeigt auch Markierungen aus anderen Ordnern.

## Neu in 0.7.0

- [Lokale Installation und Updates](docs/Lokal.md) ohne kostenpflichtiges Apple-Entwicklerkonto.
- **Werkzeuge → Lokale Modelle** erkennt das Systemmodell von Apple Intelligence sowie Modelle laufender LM-Studio-, llama.cpp- und Ollama-Server.
- [Entwicklungsablauf](CONTRIBUTING.md) mit main, develop und automatischen Pull-Request-Tests.

## Bibliothek

- **Werkzeuge → Nach Kursmodulen ordnen** schlägt für vollständige Unterlagen Modul und Thema vor. [Vorschau und Regeln](docs/Handbuch.md#unterlagen-nach-kursmodulen-ordnen)

- **Bestand prüfen** arbeitet parallel mit Fortschritt und geschätzter Restzeit.
- **Werkzeuge** ermöglicht das Entfernen mehrerer PDFs oder eines Ordners. [Auswirkungen auf Index und Quellen](docs/Handbuch.md#bibliothek-verwalten)
- Einheitliche Dialoge für Import, Verwaltung, Dateiauswahl und Analyse.
- **Werkzeuge → Stapelverarbeitung** für lokale Analyse, Cloud-Analyse, Neuaufbau des Index und Bestandsprüfung aller PDFs.
- [Cloud-Analyse](docs/Handbuch.md#cloud-analyse) mit ChatGPT über Codex, Modellauswahl aus der Liste und Freigabe pro Auftrag.

## Entwicklung

Python 3.12, PySide6, PDFium, Tesseract, SQLite FTS5 und Apple Vision. [Lokale Einrichtung](docs/Handbuch.md#auf-dem-mac-starten) und [Technik](docs/Handbuch.md#technik-und-grenzen).

```sh
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests
./Build.command
```

Der manuelle GitHub-Workflow baut und prüft die App auf Apple Silicon. Nur ein ausdrücklich als Release gestarteter Lauf auf main veröffentlicht ein DMG im privaten Repository. Temporäre Build-Artefakte laufen nach sieben Tagen ab. Frühere Releases bleiben verfügbar.
