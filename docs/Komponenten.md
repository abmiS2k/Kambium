# Kambium UI

Die gemeinsame Oberfläche liegt in [kambium_ui](../kambium_ui/__init__.py). Neue Ansichten importieren Bausteine aus diesem Paket. Die Bibliothek kennt keine Kursmodule, PDF-Datenbanken oder Modellanbieter.

## Aufbau

| Ebene | Datei | Bausteine und Verwendung |
|---|---|---|
| Design | [theme.py](../kambium_ui/theme.py) | `Theme` definiert die Grundfarben, Schrift, Radien und Abstände. `DEFAULT` gilt beim Start. |
| Regeln | [styles.py](../kambium_ui/styles.py) | `BASE` und `COMPONENTS` verwenden Platzhalter wie `@{accent}`. |
| Grundelemente | [primitives.py](../kambium_ui/primitives.py) | `named`, `label`, `btn`, `page`, `task` und `ImagePane`. |
| Auswahl | [choices.py](../kambium_ui/choices.py) | `segments` zeigt kurze Auswahlen. `Picker` und `menu_button` verwenden dieselbe eingebettete `ChoiceList`. Ab neun Einträgen erscheint ein Suchfeld. |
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
from PySide6.QtWidgets import QLineEdit
from kambium_ui import actions, label, panel

def name_editieren(window, bisher):
    form, body = panel(window, "Ordner umbenennen")
    body.addWidget(label("Name in der Bibliothek"))
    feld = QLineEdit(bisher)
    body.addWidget(feld)
    speichern = actions(form, body, "Speichern")
    feld.textChanged.connect(lambda text: speichern.setEnabled(bool(text.strip())))
    speichern.setEnabled(bool(bisher.strip()))
    if form.exec():
        return feld.text().strip()
    return bisher
```

`Form` ist eine scrollbare Seite im vorhandenen Inhaltsbereich. `exec()` wartet über die Qt-Ereignisschleife auf die Auswahl. Erst nach Bestätigung schreiben. Für einen Bericht, dessen Ergebnis der Aufrufer nicht braucht, genügt `push()`. Beim Verlassen wird die Unterseite zur Löschung vorgemerkt. Speichere benötigte Werte direkt bei der Rückkehr.

Bei einem neuen Hauptbereich verwende `page()` und hänge die Seite an den vorhandenen Stapel in [atelier.py](../atelier.py). Verwende für importierte Texte `label()` mit Klartext. Die Fachlogik bleibt im jeweils zuständigen Modul. Neue Betriebssystemfenster, native Auswahlmenüs und automatische externe Programmstarts gehören nicht in die Oberfläche.

## Prüfen

```sh
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
QT_QPA_PLATFORM=offscreen python app.py --self-test
```

Die [Fenstertests](../tests/test_import_dialogs.py) prüfen Auswahl, Navigation und Abbruch. [Seitenprüfung](../tests/test_quality.py) testet Original, Zoom und Suchindex. Prüfe ausserdem bei schmalem Fenster und mit langen Pfaden, ob Beschriftungen, Fokus und Aktionen erreichbar bleiben.
