# Kambium UI

Die gemeinsame Oberfläche liegt in [kambium_ui](../kambium_ui/__init__.py). Neue Ansichten importieren Bausteine aus diesem Paket. Die Bibliothek kennt keine Kursmodule, PDF-Datenbanken oder Modellanbieter.

## Einstieg für die Entwicklung

Öffne zuerst [die öffentliche Schnittstelle des Pakets](../kambium_ui/__init__.py). Wähle unten das passende Muster. Für eine neue Funktion genügt in der Regel ein bestehendes Seitenlayout mit fachlichen Daten und Rückrufen. Ergänze einen fehlenden Baustein im Paket, exportiere ihn über `__all__` und zeige seine Zustände im Test. Die Bibliothek enthält keine Zugangsdaten und startet keine Modellaufrufe.

| Aufgabe | Einstieg | Wiederverwendbares Muster |
|---|---|---|
| Navigation und Schnellstart | [atelier.py](../atelier.py) | `Banner`, `Form`, `btn` und ein gemeinsamer Seitenstapel |
| Suche und PDF | [app.py](../app.py) | `search_input`, `split_view`, `records`, `DocumentRow`, `PageImage` |
| Bibliothek und Ordner | [manager.py](../manager.py) | `folders_tree`, `data_table`, `segments` und kompakte Suche |
| Import und Modulzuordnung | [organizer.py](../organizer.py), [course_dialog.py](../course_dialog.py) | `panel`, `Fields`, `option`, `data_table`, `actions` |
| Analyse und Verlauf | [analysis_flow.py](../analysis_flow.py) | `ScrollPage`, `Steps`, `card_body`, `Picker` |
| Fachbegriffe und Abkürzungen | [atelier.py](../atelier.py) | Gemeinsame Verzeichnisansicht mit `records` und Detailkarte |
| Fachrechner | [calculator.py](../calculator.py) | `FormulaRow`, `Fields` für Wert und Einheit, scrollbare Detailkarte |
| Einstellungen und Modelle | [dialogs.py](../dialogs.py) | `task`, `Field`, `Steps` und `actions` |

### Visuelle Regeln

| Rolle | Standard in logischen Pixeln bzw. sRGB | Einsatz |
|---|---|---|
| Hauptaktion | `accent` #104b32, Text auf `paper` #ffffff | Eine nächste Aktion je Aufgabe, mit einem Verb beschriften |
| Auswahl | `tint` #e1efe5, Text in `accent` | Aktive Zeile, aktiviertes Segment, gewählter Umfang |
| Inhalt | `ink` #213c31, `muted` #63736a | Kernaussage zuerst, ergänzende Hinweise darunter |
| Fehler | `warning` #963d2c | Ursache und nächste Handlung in Klartext, Eingaben behalten |
| Hierarchie | `page_size` 32, `title_size` 22, `body_size` 13 | Serifenschrift für Überschriften, Systemschrift für Daten und Aktionen |
| Abstände | `gutter` 32, `inset` 24, `section_gap` 14, `field_gap` 6 | Aussenrand, Innenrand, Gruppen, zusammengehörige Elemente |
| Formen | `radius` 10, `control_radius` 8, `control_height` 40, `row` 44 | Karten, Eingaben, Mindesthöhe von Formularfeldern, Tabellenzeilen |

Für häufige Aktionen kurze sichtbare Bezeichnungen verwenden. Bei wenigen gegenseitig ausschliessenden Filtern ist `segments` geeignet. Längere Listen verwenden `Picker`. Mit `option` werden unabhängige Einstellungen umgeschaltet. `btn` mit `style="action"` ist eine Nebenaktion, `plain` eine leichte Werkzeugaktion und `danger` eine potenziell destruktive Handlung. Lange Pfade dürfen die Eingabe nicht verbreitern. Die PDF-Treffermarkierung bleibt bernsteinfarben und vom Bedienzustand unabhängig.

### Verbindliche Prüfung

1. Neue Ansichten verwenden die Komponenten aus `kambium_ui`. Qt bleibt für Layouts, Ereignisse, Modelle und die PDF-Zeichenfläche verfügbar. [test_design.py](../tests/test_design.py) prüft direkte Konstruktoraufrufe in den Python-Modulen des Hauptverzeichnisses und lokale Stylesheets.
2. Die Tests öffnen die sieben Hauptbereiche mit 1100 × 710 und 1440 × 900 sowie den Import mit langem Ordnernamen. Beim Hinzufügen einer Route den Test um diese Ansicht erweitern. Bei dynamischen Formularen leere, wartende, fehlerhafte und gültige Zustände sowie Rückkehr prüfen.
3. Mit der Galerie die Abstände und Kontraste ansehen. Auf macOS zusätzlich mit Tastatur, Trackpad und Retina-Anzeige prüfen. Automatische Geometrieprüfungen erkennen keine unverständlichen Bezeichnungen.

## Gestaltungsprinzipien

- Kambium verwendet Tannengrün für Aktionen und den aktiven Schritt. Die Serifenschrift kennzeichnet die Seitenhierarchie. Bedienung und Daten stehen in einer gut lesbaren serifenlosen Schrift.
- Jede Seite hat eine Aufgabe. Bei mehreren Schritten zeigt `Steps(["Verbinden", "Modell wählen"], current=0)` den aktuellen Stand. Mit `show_step(1)` weiterschalten. Die Zählung beginnt intern bei null.
- Beschriftungen stehen über dem Feld. `Fields(Field("Anbieter", picker), Field("Port", port_input(8642)))` kombiniert ein flexibles Hauptfeld mit einem kompakten Zusatzfeld. Lange Eingaben erhalten eine eigene Zeile. `field.setVisible(False)` blendet Beschriftung, Eingabe und Hilfe gemeinsam aus.
- `Fields` direkt mit `body.addLayout(...)` einhängen. So bleibt die Mindesthöhe erhalten und die Seite scrollt bei Platzmangel. Abstand innerhalb einer Gruppe, zwischen Spalten und Mindesthöhe liegen in `Theme`.
- Eine Hauptaktion unten rechts. Bei ungültiger Eingabe bleibt sie gesperrt. Für Zwischenschritte `actions(form, body, "Verbinden", submit=verbinden)` verwenden. Bei laufender Prüfung doppelte Aufträge verhindern und Abbrechen verfügbar lassen. Fehler in Klartext neben der Eingabe zeigen.
- Vertrauliche Eingaben mit `secret_input("Schlüssel")` maskieren. Nur Testdaten in Vorschauen verwenden.

## Aufbau

| Ebene | Datei | Bausteine und Verwendung |
|---|---|---|
| Design | [theme.py](../kambium_ui/theme.py) | `Theme` definiert die Grundfarben, Schrift, Radien und Abstände. `DEFAULT` gilt beim Start. |
| Regeln | [styles.py](../kambium_ui/styles.py) | `BASE` und `COMPONENTS` verwenden Platzhalter wie `@{accent}`. |
| Grundelemente | [primitives.py](../kambium_ui/primitives.py) | `named`, `label`, `btn`, `page`, `task` und `ImagePane`. |
| Auswahl | [choices.py](../kambium_ui/choices.py) | `segments` zeigt kurze Auswahlen. `Picker` und `menu_button` verwenden dieselbe eingebettete `ChoiceList`. Ab neun Einträgen erscheint ein Suchfeld. |
| Bedienelemente | [controls.py](../kambium_ui/controls.py) | Suchfeld, Text, Zahlen, Optionen, Fortschritt, Listen, Tabellen, Baum, geteilte Ansichten und Karten. |
| Darstellung | [rows.py](../kambium_ui/rows.py), [banner.py](../kambium_ui/banner.py) | Zeichnung von Dokument- und Formelzeilen sowie Jahresringen. |
| Formulare | [fields.py](../kambium_ui/fields.py) | `Field`, `Fields`, `Steps`, `port_input` und `secret_input`. |
| Navigation | [forms.py](../kambium_ui/forms.py) | `Form`, `panel` und `actions` verwalten verschachtelte Eingaben und die Rückkehr zur vorherigen Ansicht. |
| Dateien | [files.py](../kambium_ui/files.py) | `FilePage` kombiniert Form, Pfadeingabe, Liste und Auswahlprüfung. `dropped_paths` prüft lokale Finder-Objekte. |
| Bedienung | [interaction.py](../kambium_ui/interaction.py) | Hinweise erscheinen in der Statusleiste. Textbefehle verwenden eine eingebettete Auswahlliste. |

## Design ändern

Ändere für ein dauerhaftes Erscheinungsbild die Werte von `Theme` vor dem Start. Für einen schnellen Vergleich der Stilregeln im laufenden Entwicklungsfenster genügt dieser Aufruf.

```python
from dataclasses import replace
from kambium_ui import DEFAULT, install

install(window, replace(DEFAULT, accent="#245443", tint="#e3f2ea", radius=14))
# Zurück zum Standard
install(window)
```

Die Vorschau aktualisiert die Stilregeln. Abstände, Zeilenhöhen und gezeichnete Symbole, die beim Erstellen der Widgets gesetzt werden, benötigen einen Neustart. Neue allgemein verwendete Farben gehören in das Theme. Die Markierung der PDF-Treffer bleibt unabhängig von der Akzentfarbe der Bedienelemente.

## Eine Unterseite ergänzen

```python
from kambium_ui import Field, Fields, actions, panel, text_input

def name_editieren(window, bisher):
    form, body = panel(window, "Ordner umbenennen")
    feld = text_input(bisher)
    body.addLayout(Fields(Field("Name in der Bibliothek", feld)))
    speichern = actions(form, body, "Speichern")
    feld.textChanged.connect(lambda text: speichern.setEnabled(bool(text.strip())))
    speichern.setEnabled(bool(bisher.strip()))
    if form.exec():
        return feld.text().strip()
    return bisher
```

`Form` ist eine scrollbare Seite im vorhandenen Inhaltsbereich. `exec()` wartet über die Qt-Ereignisschleife auf die Auswahl. Erst nach Bestätigung schreiben. Für einen Bericht, dessen Ergebnis der Aufrufer nicht braucht, genügt `push()`. Beim Verlassen wird die Unterseite zur Löschung vorgemerkt. Speichere benötigte Werte direkt bei der Rückkehr.

Bei einem neuen Hauptbereich verwende `page()` und hänge die Seite an den vorhandenen Stapel in [atelier.py](../atelier.py). Verwende für importierte Texte `label()` mit Klartext. Die Fachlogik bleibt im jeweils zuständigen Modul. Neue Betriebssystemfenster, native Auswahlmenüs und automatische externe Programmstarts gehören nicht in die Oberfläche.

## Vorschau und Tests

Die Galerie rendert das echte Formular mit einer simulierten Verbindung bei 710 × 320 und 980 × 680 Pixeln. Die PNGs zeigen die ganze Karte einschliesslich des scrollbaren Bereichs. Neue Formzustände in [test_components.py](../tests/test_components.py) ergänzen.

```sh
QT_QPA_PLATFORM=offscreen PYTHONPATH=. python tests/test_components.py --output /tmp/kambium-ui
```

## Prüfen

```sh
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
QT_QPA_PLATFORM=offscreen python app.py --self-test
```

Die [Fenstertests](../tests/test_import_dialogs.py) prüfen Auswahl, Navigation und Abbruch. [Seitenprüfung](../tests/test_quality.py) testet Original, Zoom und Suchindex. Prüfe ausserdem bei schmalem Fenster und mit langen Pfaden, ob Beschriftungen, Fokus und Aktionen erreichbar bleiben.

### Aufgaben im Analysebereich

`task(layout, icon, title, description, action, fn)` fügt eine Aufgabenkarte ein und gibt den Rahmen zurück. So lassen sich ganze Einträge abhängig vom laufenden Auftrag einblenden. Beispiel aus der Analyseübersicht

```python
card = task(box, "book-open", "Wissensnetz", "Quellen vergleichen", "Netz öffnen", open_network)
card.setVisible(show_network)
```

Start, Pause und Fortsetzung der Schnellanalyse gehören in die Übersicht. Die Einstellungen verwalten die Verbindung. Für Status und Umfang gelten die Werte aus `fast_job.status` und `hermes_library.stats`.

## Intervalle und Bibliotheksfilter

Verwende für ein direkt editierbares Intervall den `Stepper` aus `kambium_ui`. Minus und Plus folgen den Grenzen des Eingabefeldes und haben zugängliche Beschriftungen.

```python
interval = Stepper("Prüfintervall")
interval.input.setRange(5, 1440)
interval.input.setSuffix(" Minuten")
interval.input.setValue(30)
layout.addLayout(Fields(Field("Prüfintervall", interval)))
```

Die Bibliothek kombiniert zwei `folders_tree()` in einer senkrechten `split_view()`. Kategorien und Ordner bleiben unabhängig auswählbar. Für den macOS-Import öffnet `files(parent, "folder")` oder `files(parent, "open")` die native Dateiauswahl. Die anschliessende Konfiguration bleibt im Hauptfenster.

## SnapSlider

Für Auftragsgrössen mit stark unterschiedlichen Werten. Übergib die Rastpunkte und die Einheit, aktualisiere die Obergrenze mit `setTotal`. `value()` liefert die genaue Zahl, `limit()` am rechten Ende 0 für alle. Pfeiltasten ändern um eins, das Mausrad scrollt die Seite.

## Schnellstart

`Spotlight` legt eine abgedunkelte Ebene direkt über das Hauptfenster. Jeder Schritt enthält den Bereichsindex, eine Funktion für das aktuelle Zielwidget, einen Titel und einen kurzen Handlungshinweis. Beispiel aus dem Aufbau in `atelier.guide`:

```python
steps = [(1, lambda: w.import_menu, "PDFs importieren", "Wähle einen Ordner im Finder.")]
done = Spotlight(w, steps, activate).start()
```

`activate(index)` zeigt den Bereich ohne eine Aktion auszulösen. Nur verfügbare Schritte aufnehmen. Die Komponente scrollt das Ziel ins Bild und richtet den Hinweis beim Grössenwechsel neu aus. Bei Abbruch liefert sie `False`, damit der Aufrufer die vorige Ansicht wiederherstellen kann.
