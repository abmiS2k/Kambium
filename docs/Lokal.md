# Kambium lokal aktualisieren

Für den eigenen Apple-Silicon-Mac lässt sich Kambium aus dem freigegebenen Quellcode bauen. So entsteht die App auf deinem Mac. Gatekeeper bleibt aktiv. Der Build ist lokal signiert, aber nicht von Apple notarisiert. macOS kann weiterhin nach Zugriffsrechten fragen. Für heruntergeladene DMGs gilt weiterhin die bisherige Sicherheitsprüfung.

## Einmal einrichten

1. Die aktuellen Apple Command Line Tools installieren. Für das Apple-Systemmodell brauchst du das macOS-26-SDK. Bei Bedarf Xcode 26 auswählen. Mit `xcrun --sdk macosx --show-sdk-version` prüfen.
2. GitHub CLI und Python 3.12 installieren. Bei bestehendem Homebrew genügt `brew install gh python@3.12`.
3. Im Terminal mit dem GitHub-Konto anmelden, das auf das private Projekt zugreifen darf. Bei bereits eingerichteter Anmeldung den ersten Befehl überspringen.

```sh
gh auth login
gh repo clone abmiS2k/Kambium "$HOME/Kambium-Quellcode"
open "$HOME/Kambium-Quellcode"
```

4. Kambium beenden. Im Finder **Update.command** doppelklicken und die angezeigte Version mit **j** bestätigen. Der erste Build benötigt Internetzugang und einige Minuten. Im Finder erscheint anschliessend die neue App unter `~/Applications/Kambium.app`. Diese App verwenden und bei Bedarf ins Dock ziehen. Eine eventuell vorhandene DMG-Installation in /Applications bleibt separat. Beide greifen auf dieselbe Bibliothek zu. Nur eine davon gleichzeitig starten.

## Spätere Updates

Kambium beenden und dasselbe **Update.command** starten. Es ermittelt das neueste stabile GitHub-Release, prüft, dass der Tag zu main gehört, und baut einen sauberen Quellcode-Snapshot mit Tests. Das Skript ersetzt die lokale App erst nach dem Selbsttest und der Signaturprüfung. Die Vorgängerversion bleibt unter `~/Library/Application Support/Kambium/Backups` erhalten. Die Sicherung enthält die App, keine Bibliotheksdaten. Die Arbeitskopie bleibt unverändert. Für Änderungen am Update-Skript selbst im unveränderten Projektordner `git pull --ff-only` verwenden.

## Lokale Modelle

**Verwalten → Lokale Modelle** listet passende Modelle der folgenden Anbieter. Die Suche sendet keine Dokumente. Es wird nur das gewählte Modell verwendet. Falls es ausfällt, gibt es keinen automatischen Wechsel in die Cloud.

| Anbieter | Voraussetzung |
|---|---|
| Apple Intelligence | macOS 26 oder neuer, Apple Intelligence aktiviert, Systemmodell vollständig geladen. Verarbeitet Text, einschliesslich bereits erkannter OCR. |
| LM Studio | Lokalen Server unter Developer auf Port 1234 starten. Aktuelle Versionen melden auch Bildfähigkeit. Ältere Versionen werden für Text verwendet. |
| llama.cpp | llama-server mit lokalem Modell auf Port 8080 starten. Bildfähigkeit wird über /props ermittelt. |
| Ollama | Lokaler Dienst auf Port 11434. Modell wählen oder Namen manuell eingeben. |

Für Handschrift ein Bildmodell verwenden. Bei LM Studio und llama.cpp unterstützen wir lokale Server ohne API-Key. Nur selbst verwaltete Dienste ohne Weiterleitung verwenden. Die Modellsuche durchsucht keine privaten Verzeichnisse nach Gewichtsdateien. Die App speichert Anbieter und Modellnamen lokal und lädt keine Modellgewichte selbst herunter. Suchindex und lokale Analyse benötigen kein Cloud-Abo.
