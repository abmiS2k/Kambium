# Bibliothek und Suche in 0.8.0

Stand 5828ac9. Quellcodeprüfung und Qt-Test unter Linux mit Fusion, ohne App-Build. Die Messwerte dienen zum Vergleich innerhalb der Testumgebung.

## Zuerst korrigieren

1. **Leere Suche mit alten Treffern** · In app.py ist die Suche an die Eingabetaste und die Schaltfläche gebunden. Nach der Suche nach «Holz» und dem Leeren des Eingabefelds bleiben die alten Suchwörter und die Trefferseiten aktiv. Beim Übergang auf eine leere Eingabe die Suche zurücksetzen. Ordner, Dokument und Prüffilter beibehalten. Mit Löschtaste und Löschsymbol testen.
2. **Verwechslungsgefahr bei Mehrfachauswahl** · Bei 870 × 580 Pixeln zeigt manager.py verschiedene Dateien als «Arbeitssicherhei…». Die Dateispalte mittig kürzen, die Kennung am Ende erhalten und bei wenig Platz Quelle und Ordner in eine zweite Zeile verschieben. Vor dem Entfernen ausgeblendete Markierungen mit einem direkten Link zur Auswahlprüfung hervorheben. Bei gleichem Dateinamen die vollständigen Pfade zugänglich halten.
3. **Trefferliste zu klein** · Bei 1100 × 710 Pixeln und «Noch ungeprüft» öffnet app.py automatisch das KI-Panel. Für die Liste bleiben 75 Pixel, also ein vollständiger Eintrag. Prüfung und KI auf Wunsch öffnen. Bei kleinen Fensterhöhen eine separate Detailansicht anbieten. Ziel sind mindestens drei vollständige Treffer bei 710 Pixeln Höhe.
4. **Zwei Schaltflächen mit dem Namen «Verwalten»** · In interface.py das globale Menü «Werkzeuge» nennen und in app.py den direkten Zugang zur Mehrfachauswahl «Organisieren». Die hinterlegte Aktion «PDFs entfernen» öffnet ebenfalls die Verwaltung.

## Geschwindigkeit

Synthetische Bibliothek mit 10 Quellen, 10’000 Dokumenten und je zehn Seiten. Jede Seite enthält das Wort «Holz», leere Notizen und keine Wortkoordinaten. Für die Vorschau wurden einfache lokale Test-PDFs verwendet. Messung einschliesslich der Qt-Ereignisverarbeitung, ausser beim isolierten SQL-Vergleich. Keine Aussage über OCR oder den M4 Pro.

- **Häufiger Suchbegriff** · Im ersten Lauf jeweils Median aus drei Messungen. Alle Dokumente 459 ms, Ordner mit 100 PDFs 345 ms. library.search lädt alle Treffer mit fetchall, Window.refresh filtert danach nach Ordner und Prüfstatus. Die Abfrage vor der Sortierung einschränken und Treffer je PDF zusammenfassen. Trefferseiten erst beim Öffnen abrufen. Die beste Fundstelle, die Zahl der gefundenen Seiten und die Priorisierung der Normen müssen erhalten bleiben.
- **PDF-Wechsel** · Window.show_page sucht über die unindexierte Dokumentkennung in der Volltexttabelle. Beim Test mit zehn Seiten pro PDF ergab die isolierte Abfrage im Median 17,6 ms. Eine temporäre Zuordnung von Dokumentkennung zu Seitenzeilen brauchte einmalig 44,3 ms für Aufbau und Index. Danach dauerten 100 wiederholte Abfragen desselben PDFs zusammen 2,4 ms im Median. Das betrifft nur SQL bei warmem Cache. Vor einer Übernahme die Zuordnung bei Import, Aktualisierung, Entfernung und Wiederöffnung auf Konsistenz testen.
- **Neuladen** · Window.reload und Window.select befüllen die Dokumentauswahl und die Ergebnisliste erneut. Median 261 ms. Ein gemeinsames Tabellenmodell mit bedarfsgerechter Anzeige prüfen. Nach Änderungen Auswahl, Scrollposition und Seite erhalten, sofern das PDF weiterhin existiert.
