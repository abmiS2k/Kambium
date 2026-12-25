# Entwicklung

- **main** enthält veröffentlichungsfähige Änderungen. Nur von hier werden stabile Releases erstellt.
- **develop** bündelt die geprüften Änderungen für die nächste Version.
- **feature/** und **fix/** sind kurzlebige Arbeitsbranches ab develop. Änderungen per Pull Request nach develop übernehmen und nach erfolgreichem Merge den Arbeitsbranch löschen.

## Oberfläche

Neue Ansichten aus [Kambium UI](docs/Komponenten.md) zusammensetzen. Fehlende wiederverwendbare Bausteine zuerst dort mit Beispiel und Test ergänzen. Farben, Abstände und Zustände zentral definieren. Vor dem Pull Request die Ansicht in der Vorschau mit kleiner Fensterhöhe, grösserer Schrift sowie leerer, fehlerhafter und gültiger Eingabe prüfen.

## Freigabe

Den macOS-Build erst starten, wenn der Auftraggeber ausdrücklich eine Version testen möchte. Bis dahin bleiben Änderungen auf Arbeitsbranches oder develop. Quellcode-Tests, Oberflächenprüfungen und Leistungsmessungen können jederzeit ohne Paketierung laufen. Für einen Test ohne Veröffentlichung im manuellen Workflow die Release-Option ausgeschaltet lassen. Schritte 3 und 4 gelten für die vereinbarte Veröffentlichung.

1. Tests und Dokumentation anpassen. Keine PDFs, Bibliotheken, Zugangsdaten oder lokalen Modellgewichte ins Repository aufnehmen.
2. Pull Request nach develop öffnen. Die automatischen Linux-Tests abwarten. Die Regeln sind im privaten Free-Tarif eine Arbeitsvereinbarung.
3. Version in updates.py, README und Release-Hinweise aktualisieren. Pull Request von develop nach main erstellen. Tests und Apple-Silicon-Build prüfen. Per Merge-Commit integrieren und develop auf den Stand von main bringen.
4. **Kambium macOS** auf main mit aktivierter Release-Option starten. Die Prüfsumme und die Update-Erkennung der letzten Version kontrollieren. Als Installationsabbild nur `Kambium.dmg` veröffentlichen.

Der macOS-Workflow verwendet öffentliche Standard-Runner. Für reine Entwicklung kann der Mac-Build auch lokal laufen. Hinweise dazu stehen im [Handbuch](docs/Handbuch.md).

## Öffentliche Downloads

Das Quellprojekt ist öffentlich. Für die nächste ausdrücklich gewünschte Freigabe die App auf Apple Silicon testen, insbesondere PDF-Positionen, Handschrift, OCR, Signatur, Lizenzhinweise und die Kompatibilität mit vorhandenen Bibliotheken. Die bisherige Version 0.9.1 und ältere Builds enthalten PyMuPDF und dürfen nicht in den öffentlichen Download-Kanal kopiert werden.

Nach dem Release im Hauptrepository im zugehörigen geprüften Checkout mit einem für beide Repositories berechtigten Maintainer-Konto `python3 publish_download.py --publish vX.Y.Z` ausführen. Das Skript überträgt ausschliesslich die geprüfte DMG in das eigenständige öffentliche Repository abmiS2k/Kambium-Downloads. Niemals den Git-Verlauf des Hauptrepositorys dorthin pushen. Anschliessend ohne Anmeldung den veröffentlichten Download und dessen Prüfsumme prüfen. Die automatisch von GitHub erzeugten Quellarchive dürfen nur den öffentlichen README-Stand enthalten.

## Plattformstrategie bis 0.29

Die laufende Entwicklung konzentriert sich auf macOS. Die Windows-Anwenderversion beginnt nach der Stabilisierung von Import, Analyse, Datenformat, Suche und Quellenprüfung. Keine parallelen Produktzweige pflegen. Vor diesem Wechsel die bestehende Mac-Bibliothek mit realen Kursunterlagen prüfen und den Offline-Export samt Versionskompatibilität absichern.

Die fachliche Logik in `knowledge.py`, `hybrid.py` und `evidence.py` bleibt unabhängig von Qt. Die Bedienung liegt in `knowledge_ui.py`. Plattformabhängige Sprachvektoren sind optional. Die Lesefunktionen dürfen weder einen laufenden Modellserver noch eine Internetverbindung voraussetzen.
