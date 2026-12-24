Kambium 0.36.0 für Apple Silicon ab macOS 15

- **Neu planen** gibt nach einem Fehler oder einer Pause die Seitenauswahl frei. Über **Zum Restauftrag** kehrst du zurück, solange du keinen neuen Lauf gestartet hast.
- Bei HTTP 422 versucht Kambium abgelehnte Textgruppen seitenweise und grosse Seitenbilder einmal verkleinert. Bei erneuter Ablehnung bleibt die Seite offen.
- Die Laufdetails zählen fehlgeschlagene Anfragen und zeigen Seiten pro Stunde getrennt für Text und Bild.
- Bei mehreren niedrig aufgelösten Fotos auf textreichen Seiten vermeidet Kambium unnötiges Vergrössern.

**Vor dem Update** – Beende Importe, pausiere Analysen und schliesse Kambium und Hermes. Öffne Kambium.dmg und ersetze die App unter Programme. Die App ist nicht von Apple notarisiert.

Beim Wechsel von 0.34 oder älter verschiebt Kambium die bisherige Bibliothek samt Kopien und Analyseverlauf nach `~/Library/Application Support/Kambium/Bibliothek/`. Verknüpfte Originale bleiben an ihrem Speicherort. Verwende danach keine ältere Version mehr.
