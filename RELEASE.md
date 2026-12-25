Kambium 0.36.1 für Apple Silicon ab macOS 15

- Bei HTTP 422 stellt Kambium einzelne abgelehnte Seiten zurück und bearbeitet die übrigen Seiten weiter. Bisherige Entwürfe bleiben erhalten.
- Nach der Vernetzung zeigen die Laufdetails bis zu zehn betroffene PDFs mit Seitenzahlen. «Fortsetzen» versucht nur die zurückgestellten Seiten erneut.
- Nach drei Gruppen in Folge ohne gültigen Entwurf stoppt Kambium, damit du die Einstellungen prüfen kannst.

**Vor dem Update** – Beende Importe, pausiere Analysen und schliesse Kambium und Hermes. Öffne Kambium.dmg und ersetze die App unter Programme. Die App ist nicht von Apple notarisiert.

Beim Wechsel von 0.34 oder älter verschiebt Kambium die bisherige Bibliothek samt Kopien und Analyseverlauf nach `~/Library/Application Support/Kambium/Bibliothek/`. Verknüpfte Originale bleiben an ihrem Speicherort. Verwende danach keine ältere Version mehr.
