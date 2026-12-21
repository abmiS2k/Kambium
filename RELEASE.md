Kambium 0.21.0 für Apple Silicon ab macOS 15

- Unter **Einstellungen → Lokales Modell → Hermes** kannst du ein lokales Hermes-Agent-Gateway verbinden und das Modell aus der Liste wählen. Die Bildanalyse ist optional.
- Kambium verbindet sich mit 127.0.0.1, standardmässig auf Port 8642. Der lokale Schlüssel gilt in Kambium nur für die laufende Sitzung. Verwende ein separates Hermes-Profil mit lokalem Modell ohne externe Weiterleitung, MCP-Server oder Werkzeuge. Hermes kann Sitzungen speichern.
- Logo und Symbole verwenden 256 dpi und eine vierfache Auflösung pro Achse für die Darstellung. Das macOS-Icon wurde in allen zehn Grössen neu gerendert.

### Hermes einrichten

1. Stelle im Hermes-Analyseprofil ein lokales Modell ohne Cloud-Fallback ein. Deaktiviere auch MCP-Server und externe Erweiterungen. Ergänze in der vorhandenen `config.yaml` unter `platform_toolsets` den Eintrag `api_server: []`. Andere Einträge kannst du belassen.
2. Aktiviere im selben Profil in `.env` die Option `API_SERVER_ENABLED=true` und setze einen eigenen starken `API_SERVER_KEY`. Belasse die Bindung auf `127.0.0.1`. Starte das Gateway mit `hermes gateway` oder starte den laufenden Dienst neu.
3. Wähle in Kambium **Einstellungen → Lokales Modell → Hermes**, gib den lokalen Schlüssel ein und klicke auf **Verbinden**. Wähle das Modell, bestätige die lokale Verarbeitung und aktiviere die Bildoption nur für ein Bildmodell. Nach einem Neustart erneut verbinden.

Kambium fragt die Modellliste und die Werkzeugkonfiguration ab. Die Hermes-Version muss `/v1/models`, `/v1/toolsets` und `/v1/chat/completions` unterstützen. Bei gemeldeten aktiven Werkzeugen blockiert Kambium die Analyse. Die Modellliste kann einen Agentennamen wie `hermes-agent` enthalten. Kambium kann den tatsächlichen Anbieter hinter einem solchen Namen nicht überprüfen. [Hermes-Dokumentation](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/api-server.md)

**Installation** – Beende laufende Aufträge und Kambium, öffne Kambium.dmg und ersetze die App unter Programme. Die Bibliothek bleibt erhalten. Diese Version ist nicht von Apple notarisiert.
