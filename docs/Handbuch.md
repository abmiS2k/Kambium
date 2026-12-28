# Handbuch für macOS

Ab Version 0.7.0 gibt es [lokale Builds und eine Auswahl lokaler Modelle](Lokal.md).

## Schnellstart

Beim ersten Öffnen führt dich Kambium durch die Oberfläche. Der helle Ausschnitt zeigt die beschriebene Funktion. Mit ← und → wechselst du den Schritt. Esc beendet die Tour und bringt dich zurück zur vorherigen Ansicht. Die Tour startet weder einen Import noch eine Analyse.

Über «Schnellstart» in der Seitenleiste kannst du die Tour wiederholen. Nach dem ersten Import kommen weitere Schritte zur Analyse hinzu.

## Bibliothek auf dem Mac

Beende vor dem Update laufende Importe, pausiere die Analyse und schliesse ältere App- und Hermes-Prozesse. Kambium verschiebt beim ersten Start die frühere Bibliothek samt Datenbank, Kopien und Analyseverlauf nach `~/Library/Application Support/Kambium/Bibliothek/`. Verknüpfte Originale bleiben an ihrem Speicherort. Bei zwei vorhandenen Bibliotheken stoppt der Umstieg ohne Überschreiben. Sichere beide Ordner separat. Öffne danach keine ältere App-Version mehr.

## Auf dem Mac starten

Im Projektordner mit Python 3.12 für Apple Silicon und Internet für die Ersteinrichtung ausführen.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt certifi
python prepare.py
python app.py
```

Für eine lokale App mit Installationsabbild im Projektordner `./Build.command` starten. Nach den Tests erzeugt PyInstaller `dist/Kambium.app` und das Skript packt sie in `dist/Kambium.dmg`. Die Anwendung ist für lokale Entwicklung signiert. Apple-Notarisierung und Developer-ID-Signatur stehen aus.

## Bibliothek verwalten

Lehrmittel, Normen, Skripts und Zusatzunterlagen stehen über dem Ordnerbaum. Eine Kategorie lässt sich mit Kursordner, Quelle und Suchtext kombinieren. Die Zahlen links zeigen den Gesamtbestand der jeweiligen Gruppe. Identische PDFs zählen einmal.

Unter **Bibliothek → Gliederung** legst du Kategorien an oder benennst sie um. Normen behalten dabei ihre Suchpriorität. Wähle ein oder mehrere PDFs und **Kategorie ändern**, um die Zuordnung zu korrigieren. Kontrolliere mit **Nur Auswahl** auch ausgeblendete PDFs. Bei der ersten Zuordnung werden bisherige Normen übernommen und andere PDFs nach Dateinamen eingeteilt. Ohne erkennbaren Hinweis landen sie unter Zusatzunterlagen. Beim Import kannst du die Kategorie für neue Dateien der Quelle selbst wählen. Die Originaldateien bleiben unverändert.

Ein Klick markiert ein PDF, ⇧ + Klick einen Bereich. **Alle Treffer auswählen** oder ⌘A in der Tabelle fügt alle gefilterten PDFs hinzu, auch ausserhalb des sichtbaren Ausschnitts. Beim Filterwechsel bleiben Markierungen erhalten. Mit **Nur Auswahl** vor dem Entfernen oder Verschieben alle markierten PDFs prüfen. **Auswahl aufheben** leert die gesamte Auswahl. Verschieben ändert nur den Bibliotheksordner. Entfernen betrifft alle Verknüpfungen des gewählten PDFs.

**Bibliothek → Gliederung → Entfernen** bezieht sich auf den aktuell gewählten Bibliotheksordner mit allen Unterordnern, unabhängig vom Suchbegriff. Direkt zugeordnete Importquellen werden pausiert.

Das Entfernen löscht die Indexeinträge, Prüfungen, manuellen Ergänzungen und KI-Entwürfe. Es gibt keine Rückgängig-Funktion. Bei Bedarf vorher die Bibliothek exportieren. Originale, frühere Exporte und interne PDF-Kopien bleiben bestehen. Die automatische Quellenprüfung ignoriert entfernte Dateipfade, auch wenn sich der Inhalt ändert. Ein expliziter Neuimport der Datei oder eines übergeordneten Ordners hebt die Ausnahme für erfolgreich importierte Pfade auf. Ein neuer Dateipfad gilt als neue Quelle.

**Seiten prüfen** arbeitet ausschliesslich an bisher ungeprüften Seiten. Die App erfasst den Index einmal und verteilt die Arbeit auf bis zu acht Prozesse. Abgeschlossene Blöcke bleiben bei einem Abbruch gespeichert. Die Restzeit ist eine Schätzung. Sind alle Seiten geprüft, werden nur noch die offenen Hinweise angezeigt.

## Fachbegriffe und Synonyme

Kambium berücksichtigt auch Begriffe aus den Analysen, wenn sie im erfassten Seitentext vorkommen. Typische Namensmuster werden herausgefiltert und erkannte Wortformen wie Brett, Brettes und Brettern zusammen angezeigt. Diese Regeln können mehrdeutige Namen und seltene Wortformen übersehen.

In der Seitenleiste öffnet **Fachbegriffe** das durchsuchbare Verzeichnis. Es enthält deutsche, schweizerische und englische Bezeichnungen sowie Abkürzungen. Die Detailansicht zählt die Seiten mit mindestens einer der aufgeführten Bezeichnungen in der gesamten Bibliothek. Jede Seite zählt einmal. Die eigentliche Suche berücksichtigt zusätzlich aktive Filter und Wortanfänge.

- **Schublade** findet auch «Schubkasten» und «drawer». **MDF** findet «mitteldichte Faserplatte» und «medium density fibreboard».
- Kambium erweitert vollständige Suchbegriffe. Weitere Wörter müssen auf derselben Seite vorkommen. Die Suche nach **Schublade Holz** findet damit auch «Schubkasten aus Holz». Mit ausgeschaltetem **Synonyme** bleibt die normale Wortanfangssuche aktiv.
- Innerhalb von Unterlagen und Normen stehen direkte PDF-Treffer vor PDF-Treffern über Synonyme. Es folgen Fundstellen, die den gespeicherten KI-Entwurf benötigen. Über der Seite steht die gefundene alternative Bezeichnung.
- Bei bestehenden Bibliotheken liest Kambium einmalig den erfassten Text. Neue Importe und bestätigte Ergänzungen aktualisieren das Verzeichnis. Eindeutige Schreibmuster wie «Stirnholz (auch: Hirnholz)» oder «Furnier (engl. veneer)» liefern zusätzliche Einzelwortpaare. KI-Entwürfe liefern keine neuen Gleichsetzungen. Beim Entfernen eines PDFs entfallen die nur daraus stammenden Einträge.
- Bei **Aus PDF** zeigt der Mauszeiger über der Herkunft bis zu fünf Belegstellen. Die Erkennung kann fehlerhaft sein. Ein Synonym ist eine Suchhilfe und keine verbindliche fachliche Definition.

## Gespeicherte Analysen offline nachschlagen

Nach einer erfolgreichen Analyse speichert Kambium den Entwurf und die Modellbezeichnung zur jeweiligen Seite. Der lokale Volltextindex wird beim Speichern aktualisiert. Vorhandene Entwürfe sind sofort nutzbar. Pro Seite bleibt der letzte gespeicherte Entwurf erhalten.

Im Auswahlfeld neben dem Ordner stehen drei Suchbereiche zur Verfügung.

- **PDFs + Analysen** priorisiert innerhalb jeder Dokumentart Seiten, auf denen der erfasste PDF-Text alle Suchbegriffe enthält. Hängt ein Treffer vom Entwurf ab, öffnet sich dieser über der Originalseite.
- **Nur PDF-Text** berücksichtigt den digitalen Text, OCR und bestätigte Ergänzungen. Ungeprüfte Modellausgaben bleiben aus der Suche ausgeschlossen.
- **Nur Analysen** zeigt ohne Suchbegriff alle bereits analysierten Seiten im gewählten Bereich. Mit einem Suchwort wie «Faserrichtung» werden die gespeicherten Entwürfe nach Wortanfängen durchsucht. Mit **Analyse lesen** lässt sich der Entwurf auf- und zuklappen.

Die Suche startet kein Sprachmodell und stellt keine Netzwerkanfrage. Sie erzeugt keine neuen Antworten. Modelltexte können Fehler enthalten. Im Zweifel gilt die PDF-Seite. Fehlt bei einer Verknüpfung das Quelllaufwerk, bleibt der gespeicherte Text abrufbar. Die Originalansicht benötigt die Datei oder eine lokale Kopie.

### Abruf aus einer exportierten Bibliothek

Für die spätere Windows-Anwendung ist der Abruf in `retrieval.py` von Qt und den Modellanbietern getrennt. Der Export enthält die Analyse zusammen mit der Quelle in `library.sqlite`. Das folgende Beispiel liest aus einer lokal entpackten Datenbank bis zu zehn gespeicherte Entwürfe als JSON. Es benötigt nur Python 3.12 mit SQLite FTS5.

```sh
python3 retrieval.py library.sqlite "Faserrichtung" --limit 10
```

`body` enthält den erfassten Text einschliesslich bestätigter Ergänzungen. `notes` enthält den KI-Entwurf. `name`, `doc`, `number` und `model` liefern Dateinamen, Dokumentkennung, PDF-Seite und Modell. Die Datenbank wird schreibgeschützt geöffnet.

## Unterlagen nach Kursmodulen ordnen

Unter **Bibliothek → Gliederung → Kursmodule vorschlagen** öffnest du die Vorschau für alle Unterlagen, unabhängig von aktiven Filtern. Sie ist auch über **Stapelverarbeitung** erreichbar. Als Norm gekennzeichnete PDFs und manuell verschobene Unterlagen bleiben ausgenommen.

1. Analysiere die Unterlagen bei Bedarf lokal oder nach Freigabe in der Cloud. Neue Analysen können pro Seite ein Thema aus 22 Fachthemen liefern. Kambium speichert es getrennt vom Suchtext. Für frühere Analysen wertet Kambium Fachbegriffe im gespeicherten Entwurf aus. Die Vorschau funktioniert offline ohne Modellaufruf.
2. Prüfe die Spalten **Ziel in Kambium** und **Grundlage**. Eine Modulkennung besteht aus einem Buchstaben und zwei Ziffern. Kambium gleicht Dateinamen, Ordner und die ersten Zeilen der ersten beiden Seiten ab. Ein eindeutiger Dateiname erlaubt eine Vorauswahl. Konflikte und fehlende Module bleiben zur Prüfung offen.
3. Ein Thema mit mehr als der Hälfte der analysierten Seiten bestimmt den Unterordner. Ohne passende Seitenhinweise hilft der Titel. Bei mehreren Themen ohne Mehrheit bleibt der Modulvorschlag abgewählt. Jeder Vorschlag betrifft die ganze PDF.
4. Markiere eine oder mehrere Zeilen, gib beispielsweise `Q08/Qualitätssicherung` ein und klicke auf **Ziel setzen**. Die Eingabe erlaubt ein Modul und bis zu zwei Unterordner. Über **Alle abwählen** kannst du zuerst die Vorauswahl entfernen. Filtern verändert die Häkchen nicht.
5. **Übernehmen** verschiebt nur die angehakten Dokumente innerhalb von Kambium. **Abbrechen** verwirft die Vorschau. Importquellen und PDF-Dateien bleiben unverändert. Eine automatisch vorgeschlagene Zuordnung direkt zum Modul kann nach einer späteren Analyse um einen Themenordner ergänzt werden. Bestätigte Themenordner und eigene Ziele bleiben bei der nächsten Prüfung geschützt. Für spätere Korrekturen verwende **PDF verschieben** oder **Organisieren**.

## Analyse

Die Suche funktioniert sofort nach dem Import. Die Analyse ist optional und verändert die Originale nicht.

### Analysen entfernen

Unter **Analyse → Hermes-Ergebnisse** kannst du das Modell wählen und nach Dateiname oder Inhalt suchen. **Entwurf entfernen** betrifft die ausgewählte Seite. **Gefilterte entfernen** betrifft sämtliche Treffer des gewählten Modells, auch auf weiteren Trefferseiten. Prüfe die Anzahl vor dem Bestätigen. Die Seiten stehen danach erneut für die Analyse bereit. Die Originale bleiben unverändert.

Unter **Analyse → Auftragsverlauf → Lauf entfernen** löschst du separat die archivierten Fassungen und Bewertungen eines Laufs. Aktuelle Entwürfe bleiben dabei erhalten.

### Ergebnisse eines Hermes-Laufs prüfen

Öffne **Analyse → Auftragsverlauf**, wähle Datum und Lauf und dann **Ergebnisse prüfen**. Links steht der damalige Entwurf mit Modell, rechts die PDF-Seite mit Zoom. Die Seitenzahl zählt ab der ersten PDF-Seite inklusive Deckblatt. Sie kann von der gedruckten Nummer abweichen. Prüfe Masse, Formeln und Grafiken am Original.

Wähle **Passt**, **Teilweise**, **Falsche Seite** oder **Inhalt falsch**. Mit **Ungeprüft** entfernst du eine Bewertung. Die Zähler beziehen sich auf gespeicherte Entwürfe dieses Laufs. **Nächste Beanstandung** führt zu allen Bewertungen ausser «Passt» und «Ungeprüft». Bewertungen verändern keine Entwürfe und lösen keine Analyse aus.

Jeder neue Hermes-Lauf mit gespeicherten Ergebnissen bekommt einen eigenen Eintrag, auch beim Fortsetzen. Tests ohne Speicherung erscheinen hier nicht. Bei Altbeständen lässt sich höchstens der letzte abgeschlossene Lauf anhand von Zeit und Modell schätzen. Unter **Hermes-Ergebnisse** kannst du auch ältere aktuelle Entwürfe mit der Quelle vergleichen. Beim Entfernen eines PDFs verschwinden seine archivierten Entwürfe und Bewertungen. Sie werden nicht exportiert.

### Schnellanalyse und Wissensnetz

Nach einer Pause oder einem Fehler kannst du mit «Fortsetzen» die restlichen Seiten bearbeiten oder mit «Neu planen» die Auswahl ändern. «Zum Restauftrag» bringt dich zurück. Erst ein neuer Lauf ersetzt die Restliste. Bisherige Entwürfe bleiben bis zur erfolgreichen Neuanalyse erhalten.

Die Laufdetails trennen den Durchsatz für Text- und Bildseiten. Fehlgeschlagene Anfragen zählen mit. Bei HTTP 422 versucht Kambium Textgruppen einzeln und grosse Seitenbilder einmal mit maximal 1’280 Pixeln Kantenlänge. Bei erneuter Ablehnung stellt Kambium die Seite zurück und bearbeitet die übrigen Seiten. Bestehende Entwürfe bleiben erhalten. Unter «Laufdetails» kannst du abgelehnte Einzelanfragen nach PDF, Seite, Modell oder Fehlerkategorie filtern. «Zurückgestellt» kennzeichnet die Seiten, die einen neuen Versuch benötigen. Nach der Vernetzung kannst du mit «Fortsetzen» nur die zurückgestellten Seiten erneut versuchen. Nach drei Gruppen in Folge ohne gültigen Entwurf stoppt der Lauf zur Prüfung.

Hermes mit Rapid-MLX und llama.cpp analysiert standardmässig in zwei Schritten. Das Modell verarbeitet bis zu sechs kurze Textseiten eines PDFs gemeinsam oder eine Bildseite einzeln. Kambium übermittelt identische Kopf- und Fusszeilen im Stapel nur einmal. Bei genügend Text kann Kambium Randdekoration auslassen und Grafiken mit umliegender Beschriftung ausschneiden. Für OCR, erkannte Stifteingaben und komplexe Zeichnungen bleibt die ganze Seite verfügbar.

Anschliessend aktualisiert Kambium das Wissensnetz lokal anhand von Fachbegriffen, Formeln und Inhalten der gesamten Bibliothek. Verbindungen über gemeinsame Begriffe erscheinen im Wissensnetz. Der Zähler «Querverweise» erfasst nur Verweise mit zwei Zitaten. Für neue solche Belege aktiviere unter **Einstellungen → Hermes → Modell wählen** die zusätzliche KI-Prüfung. Sie sendet bis zu drei Vergleichsstellen pro Seite an das lokale Modell.

Unter **Analyse → Hermes · Schnellanalyse** zuerst die Seitengruppe wählen. Die Zahl neben jeder Gruppe gilt für die gesamte Bibliothek. Danach den Umfang mit dem Regler wählen. Das gilt auch bei null offenen Seiten.

| Gruppe | Hermes-Wert für `scope` | Auswahl |
| --- | --- | --- |
| Noch nie analysiert | `open` | Standard für neue Seiten ohne bisherigen Eintrag |
| Mit anderem Modell analysiert | `other` | Bekannter Modellname weicht vom gewählten Hauptmodell ab |
| Mit aktuellem Modell analysiert | `current` | Gespeicherter Modellname stimmt mit dem Hauptmodell überein |
| Unvollständig oder Modell unbekannt | `incomplete` | Etwa fehlende Antwort, reine Grafikanalyse oder unbekannte Herkunft |
| Alle erneut analysieren | `all` | Gesamte Bibliothek inklusive bisher unbearbeiteter Seiten |

Bei Neuanalysen verwendet Kambium standardmässig das Hauptmodell. Für «Alle» und «Unvollständig» kannst du mit llama.cpp ein Zweitmodell für kurze, einfache Textseiten zulassen. Bei identischen Seiten desselben PDFs mit gleichem Modell und Vergleichskontext kann Kambium eine frische Antwort desselben Laufs übernehmen. Ältere Antworten verwendet es dafür nie. Erst eine erfolgreich gespeicherte Antwort ersetzt den bisherigen Entwurf. Ausgehende Querverweise mit Zitaten werden nur mit aktivierter KI-Prüfung ersetzt. **Fortsetzen** verwendet die restliche Auswahl desselben Auftrags. Bei einem neuen Auftrag mit `all` oder `current` können dieselben Seiten wieder ausgewählt werden.

**Laufdetails** zeigt die aktuelle Verteilung nach Modell und die letzten 30 Tages- und Modelleinträge. Die Tageszahlen zählen gespeicherte Ergebnisse einschliesslich erneuter Auswertung und Wiederverwendung. Ältere Ergebnisse ohne gespeicherten Zeitpunkt bleiben undatiert. Die Einstufung ist keine fachliche Qualitätsprüfung.

Hermes kann mit `batch` und `{"action":"status"}` die Gruppen unter `scopes`, die Modelle unter `models` und den Verlauf unter `history` abrufen. Für eine ausdrücklich gewünschte Neuanalyse von bis zu 100 Seiten anderer Modelle dient `{"action":"start","scope":"other","limit":100}`. Nach dem Update bei Bedarf Hermes neu starten und über `skill_guide` den Skill aktualisieren.


Öffne **Analyse**. Bei der ersten Verwendung führt dich **Hermes einrichten** zur Freigabe für alle importierten PDFs. Schliesse die Einrichtung und wähle über **Modell wählen** das lokale Modell. Die Freigabe und die Modellwahl starten noch keine Analyse.

1. Schiebe den Regler auf **3 Seiten** und dann **Starten**. Prüfe die Entwürfe über **Hermes-Ergebnisse**. Anschliessend kannst du die Seitenzahl frei wählen. Der Regler rastet bei häufigen Werten ein. Die Pfeiltasten ändern die Auswahl um eine Seite. Ganz rechts wählst du alle passenden Seiten. Die Auswahl umfasst auch Normen und gilt unabhängig von Suchfiltern.
2. Der obere Balken zählt analysierte Seiten aus beiden Verfahren. Ein Anbieterwechsel allein löst keine zweite Analyse aus. Der zweite Balken zeigt die aktuelle Phase. Bei der Indexierung und Vernetzung zählt die ganze Bibliothek, während der Analyse nur der gewählte Umfang. Unter **Laufdetails** findest du Zeiten, Modellaufrufe und Tokenangaben.
3. Auch über Hermes gestartete Schnellanalysen kannst du hier pausieren und fortsetzen. Vor einem Update pausieren und auf die Bestätigung warten.
4. Nach der Schnellanalyse wird das Wissensnetz automatisch aktualisiert. Bei manuellen Änderungen kannst du über **Netz öffnen → Netz aktualisieren** die Quellen ohne Sprachmodell neu verknüpfen.

### Eigener Auftrag

1. Öffne ein Dokument in der Suche. Unter **Analyse → Auftrag planen** wählst du die aktuelle Seite, das ganze PDF oder die gesamte Bibliothek. Die letzte Option umfasst auch Normen und ignoriert Suchfilter.
2. Kombiniere die Aufgaben nach Bedarf. **Inhalte erschliessen** erstellt durchsuchbare KI-Entwürfe auf dem Mac oder über ChatGPT. **Seiten prüfen** ergänzt fehlende technische Prüfungen ohne Sprachmodell. Für die aktuelle Seite kannst du mit einem lokalen Bildmodell **Handschrift lesen**. Unter **Gesamte Bibliothek** lässt sich ausserdem bei Suchproblemen der Index erneuern.
3. Prüfe Umfang und Aufgaben unter **Freigabe**. Standardmässig verarbeitet Kambium offene Seiten. Aktiviere **Vorhandene Analysen ersetzen** nur für eine bewusste Neuauswertung. Jede erfolgreiche Antwort ersetzt den bisherigen Entwurf der jeweiligen Seite. Bei einem Abbruch bleiben bereits gespeicherte Ergebnisse erhalten. Das Wissensnetz wird nach dem Lauf aktualisiert. Fachrechner, Suche und Verzeichnisse verwenden die gespeicherten Ergebnisse offline. Prüfe KI-Formeln am Original.
4. Vergleiche Vorschläge mit dem Original. Für die ganze Bibliothek kannst du danach Kursmodule vorschlagen lassen. Die Vorschau ist auch über **Bibliothek → Ordner** erreichbar.

## Cloud-Analyse

Unter **Einstellungen → ChatGPT** den gefundenen Pfad prüfen. Bei abweichendem Installationsort über **Installation auswählen** die originale ChatGPT.app, Codex.app oder das ausführbare Programm codex wählen. Kambium erkennt auch die in ChatGPT integrierte Codex CLI. Mit **Automatisch suchen** und **Übernehmen** zur automatischen Erkennung zurückkehren. Falls die App keine CLI enthält und Homebrew installiert ist, im Terminal `brew install --cask codex` ausführen.

Bei einer ChatGPT-App mit integrierter Codex CLI entfällt die separate Installation der [Codex CLI](https://developers.openai.com/codex/cli/). Ein ChatGPT-Konto mit Codex-Zugriff ist erforderlich. Unter **Einstellungen → ChatGPT** den Anmeldelink anfordern. Über **Anmeldelink kopieren** unten im Fenster den Link kopieren und in einem Browser auf demselben Mac öffnen. Den Link vertraulich behandeln. Nach der Anmeldung kehrt Kambium zum Auftrag zurück. Das Modell wählst du bei der Freigabe im Assistenten. Die Auswahl stammt vom Codex-Client. Zugriff und Nutzungslimits hängen vom Konto ab. Der frühere Schlüsselzugang für OpenAI und Gemini entfällt. Über **Konto trennen** meldest du die separate Codex-Sitzung wieder ab. Codex verwaltet die Anmeldung unter `~/Library/Application Support/Kambium/ChatGPT` ausserhalb der Bibliothek. Zugangsdaten gehören nicht in einen Export.

Eine Seite oder eine ganze PDF auswählen. Für alle PDFs **Analyse → Auftrag planen → Gesamte Bibliothek** verwenden. Erst nach Zustimmung erhält OpenAI pro Seite den erfassten Text einschliesslich bestätigter Ergänzungen. Optional werden bei bildfähigen Modellen Seitenbilder samt sichtbaren Notizen übertragen. Ohne Bilder werden textlose Seiten übersprungen. Übermittle nur freigegebene Inhalte. Es gelten die Datenverarbeitungsbedingungen deines Kontos. Jede Seite nutzt eine eigene temporäre Sitzung. Grosse Aufträge können das Codex-Kontingent ausschöpfen. Bei einem Modellfehler stoppt der Lauf.

Für den ersten Durchlauf empfiehlt Kambium **GPT-5.4 mini**, sofern das Konto es anbietet. Lass **Vorhandene KI-Entwürfe behalten** aktiv und Seitenbilder ausgeschaltet. Bei reiner Textanalyse verwendet Kambium die niedrige Denkstufe, falls das Modell sie unterstützt. Prüfe anschliessend gezielt Scans, Zeichnungen und Handschriften mit Seitenbildern. Für eine bereits analysierte Seite wähle nur diese Seite und deaktiviere das Behalten der Entwürfe.

Bei mehreren Seiten ist **Bis zu drei Seiten gleichzeitig analysieren** voreingestellt. Kambium prüft zuerst Konto und Modell für alle Verbindungen. Die Geschwindigkeit in Seiten pro Minute zählt gespeicherte Ergebnisse. Bei einem gemeldeten Nutzungslimit sichert Kambium fertige Antworten und wartet auf die Freigabe. Lass Kambium geöffnet. Ohne bekannte Freigabezeit versucht es die erste offene Seite nach 5 Minuten erneut, danach mit wachsendem Abstand bis zu einer Stunde. Vor dem Fortsetzen werden Konto und Modell geprüft. Nach einem Abbruch oder Neustart starte den Auftrag mit **Vorhandene KI-Entwürfe behalten** erneut.

Gespeicherte Entwürfe lassen sich offline ohne weitere KI durchsuchen. Die Originalseite bleibt massgebend. Import, Suche und Bestandsprüfung lösen keine Cloud-Analyse aus.

## Bibliothek aufbauen

Über **Bibliothek → Importieren** öffnet sich auf dem Mac die native Dateiauswahl für Hauptordner oder einzelne Dateien.

1. Über **PDFs importieren** eine oder mehrere Dateien auswählen. Die Originale bleiben unverändert. Optionale Kopien und der Seitenindex liegen in `~/Library/Application Support/Kambium/Bibliothek/`. Identische Dateien werden anhand von SHA-256 übersprungen.
2. SIA-, DIN-, ISO- und SN_-Dateinamen werden als Normen vorbelegt. Die Auswahl oben links auf ein Dokument setzen und bei Bedarf **Typ ändern**. Zurück auf **Alle Dokumente** wechseln.
3. **Klebstoffe** priorisiert Unterlagen, **Normen Klebstoffe** priorisiert Normen. Beide Gruppen zeigen die Anzahl Dokumente. Menü und Ergebnisse lassen sich über die Trennlinie verbreitern. Goldgelbe Markierungen liegen über der Vorschau.
4. Optional **Einstellungen → Hermes** oder **Einstellungen → ChatGPT** einrichten. Die Suche funktioniert auch ohne Modell.
5. **Bibliothek exportieren** erzeugt eine unverschlüsselte Datei mit Endung `.kambium`. Sie enthält alle PDFs und KI-Entwürfe. Ausschliesslich auf eigene, vertrauenswürdige Geräte kopieren.

## Technik und Grenzen

PDFium extrahiert Text und Wortpositionen. Bei grossen Bildflächen, fehlendem Text mit Grafikinhalt oder auffälligen Steuerzeichen nutzt die App eingebettete Tesseract-OCR auf Deutsch und Englisch. Kleine eingebettete Bilder, mehrspaltige Tabellen, getrennte Wörter und Handschrift können unvollständig sein. Bei einem lokalen Bildmodell wird die Seite einschliesslich Anmerkungen als Bild mitgegeben. Bei Ollama ist PDF-Text auf 10 000 Zeichen pro KI-Aufruf begrenzt. Modellantworten können Fehler enthalten. Zahlen und Normziffern am Original prüfen.

Die Suche nutzt SQLite FTS5 und Wortanfänge. Sie findet auch KI-Entwürfe, die getrennt vom Original angezeigt werden.

## Datenaustausch v1

ZIP mit manifest.json (Version, Dokumente, Prüfsumme des Index), library.sqlite (Tabellen documents und pages, UTF-8, FTS5) und pdf/&lt;sha256&gt;.pdf. Seitenzahlen beginnen bei 1. boxes enthält JSON-Listen aus Wort und vier normierten Koordinaten links, oben, rechts, unten nach Seitendrehung. KI-Entwürfe stehen in notes mit Modellbezeichnung in model. Vor dem künftigen Import müssen Pfade, Formatversion und Prüfsummen geprüft werden. Für die Windows-Anwendung ist kein Modell für die reine Indexsuche erforderlich.

## Entwicklung

Die [Komponentenbibliothek](Komponenten.md) beschreibt Design, Navigation und wiederverwendbare Bausteine.

`QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v` verwendet synthetische PDFs. OCR-Sprachdaten vorab mit prepare.py laden. Abhängigkeiten vor Weitergabe lizenzrechtlich prüfen, insbesondere PDFium samt Abhängigkeiten, Qt/PySide6 und Tesseract-Sprachdaten aus tessdata_fast (Apache 2.0). Keine Nutzerdaten einchecken.

## Ordnerimport ab 0.3.0

**Ordner importieren** liest alle PDFs aus dem ausgewählten Hauptordner und seinen Unterordnern ein. Versteckte Dateien und Ordner, symbolische Links und die eigene Bibliothek werden ausgelassen. Der sichtbare Dokumentname enthält den Pfad ab dem Hauptordner. Identische PDFs behalten den zuerst importierten Namen. Eine geänderte Datei ersetzt nach erfolgreicher Verarbeitung die bisherige Fassung im aktiven Index. Alte lokale PDF-Kopien bleiben im Datenspeicher. KI-Entwürfe der alten Fassung werden nicht auf den neuen Inhalt übertragen. **Import abbrechen** beendet den Vorgang zwischen Seiten oder Dateien. Bereits abgeschlossene Dokumente bleiben erhalten. Einzelne Lesefehler stoppen den Stapel nicht.

## Updates

Ab der ersten öffentlichen PDFium-Version (Apple Silicon, macOS 15 oder neuer) unter **Einstellungen → Updates …** die aktuelle Version prüfen. Der Abruf erfolgt nur auf Wunsch, ohne GitHub-Konto, Browser-Anmeldung oder GitHub-CLI. Kambium kontaktiert das öffentliche Download-Repository per HTTPS und überträgt keine Bibliotheksinhalte. Bei einer neuen Version fragt die App vor dem Download nach. Sie prüft Grösse und SHA-256-Prüfsumme und zeigt den Speicherort an. Öffne die DMG zur Installation selbst.

Version 0.9.1 und älter kennen den neuen Download-Ort noch nicht. Einmalig die erste freigegebene PDFium-Version unter [Kambium-Downloads](https://github.com/abmiS2k/Kambium-Downloads/releases) herunterladen und installieren. Frühere DMGs bleiben privat. Der optionale lokale Quellcode-Build über Update.command benötigt weiterhin Zugriff auf das private Repository.

Vor dem Ersetzen der App Kambium beenden, dann die neue App im Finder nach Programme ziehen und die alte Version ersetzen. Die Bibliothek liegt separat. Beim nächsten Start kann macOS erneut die Freigabe verlangen.

### Bestehende Bibliothek übernehmen

Laufende Importe zuerst abschliessen und die alte App beenden. Beim ersten Öffnen sichert Kambium den bisherigen Index als `vor-0.3.sqlite` im Bibliotheksverzeichnis, übernimmt die vorhandenen Dokumente und legt aus den bisherigen relativen Namen Ordner an. Für das Backup wird vorübergehend zusätzlicher Speicher benötigt. Version 0.2.0 speicherte keine vollständigen Quellpfade. Deshalb jeden bisherigen Hauptordner einmal erneut auswählen, das passende Ziel festlegen und die regelmässige Prüfung aktivieren. Identische Inhalte werden ohne neue OCR verknüpft. Die alte Version sollte danach nicht parallel verwendet werden.

### Eigene Struktur und Quellen

- **Ordner erstellen** legt unter der aktuellen Auswahl einen Ordner an. Mehrere Ebenen sind mit `Holz/Konstruktion` möglich. **Umbenennen** ändert den gesamten virtuellen Pfad, auch für zukünftige Zuordnungen. **PDF verschieben** ordnet die ausgewählte PDF einem Ordner zu. Die Suche im Ordner umfasst seine Unterordner. Der Finder bleibt unverändert.
- Beim Import das Ziel auswählen. Der vorgeschlagene Hauptordner kann durch einen bestehenden Ordner ersetzt werden. Unterordner entstehen mit der ersten PDF. Ein Dokument mit identischem Inhalt hat nur einen Indexeintrag und eine virtuelle Ablage. Manuelle Zuordnungen behalten Vorrang.
- **Lokale Kopie** bleibt ohne Quelllaufwerk nutzbar. **Am Originalort belassen** speichert nur Index, KI-Ergebnisse und Verweise. Bereits bestehende lokale Kopien bleiben bestehen. Bei fehlenden oder geänderten Originalen kann die Vorschau bis zur nächsten erfolgreichen Prüfung fehlen. Verknüpfte Dateien müssen auch für KI und Export erreichbar sein. Der Export enthält sämtliche PDFs, entfernt absolute Quellpfade und übernimmt die virtuelle Struktur.
- **Quellen verwalten …** verwaltet die Prüfung bei geöffneter App. Standard sind 30 Minuten, 0 bedeutet nur manuell. **Quellen jetzt prüfen** prüft die aktivierten Quellen sofort. Während einer Analyse einschliesslich Indexierung und Vernetzung pausiert die automatische Quellenprüfung mit OCR. Startet Hermes während der Prüfung, bleiben bereits abgeschlossene Dokumente erhalten. Die angefangene PDF wird beim nächsten regulären Prüftermin nach der Analyse erneut eingelesen. Während anderer Vorgänge wird der automatische Prüftermin übersprungen. Der Abgleich prüft Dateigrösse, Änderungszeiten und Dateikennung, bevor er betroffene Inhalte erneut liest. Die Anwendung ist während der Prüfung und Indexierung vorübergehend gesperrt. Ein abgebrochener Erstimport pausiert seine Quellen.
- Eine fehlende Quelle oder im Finder entfernte Datei löst keine automatische Löschung aus. Umbenennungen im Finder können als zusätzliche Verknüpfung erkannt werden. Das Entfernen einer Quelle stoppt ihre Überwachung. Gespeicherte Dokumente und für Verknüpfungen benötigte Pfade bleiben erhalten. Bei neuem Inhalt am gleichen Pfad wird der vorherige Indexeintrag nur dann ersetzt, wenn keine weitere Datei darauf verweist.

## Importgeschwindigkeit ab 0.3.1

Kambium verteilt die Textextraktion und OCR auf eigene Prozesse. Die Einstellung **Automatisch** verwendet bis zu acht Prozesse und lässt rechnerisch zwei logische Kerne frei, wenn genug vorhanden sind. **Maximal** erlaubt bis zu zwölf Prozesse. **Reduziert** verwendet zwei, **Einzeln** deaktiviert parallele Verarbeitung. Die Auswahl gilt für diesen Import. Geplante Quellenprüfungen verwenden Automatisch. Einzelne einseitige Dokumente werden direkt verarbeitet.

Die App verarbeitet auch Seiten desselben Dokuments gleichzeitig. Eine begrenzte Warteschlange verhindert das Laden eines gesamten grossen Skripts in den Arbeitsspeicher. Sehr grossformatige Pläne können weiterhin viel Arbeitsspeicher belegen. Bei hoher Speicherauslastung Reduziert wählen. Die OCR bleibt bei 190 dpi mit Deutsch und Englisch. Der Hauptprozess speichert die Ergebnisse in Seitenreihenfolge und bestätigt jede PDF erst nach erfolgreichem Abschluss. Die Fortschrittsanzeige nennt die nächste zu speichernde Seite und die seit Importbeginn verstrichenen Sekunden.

Zum Wechsel aus einer laufenden älteren Version den Import regulär abschliessen oder in Kambium abbrechen und auf das Ende warten. Abgeschlossene PDFs bleiben erhalten. Nach der Installation denselben Ordner mit gleichem Ziel und gleicher Speicherart nochmals auswählen. Bei Abbruch beginnt die unvollständige PDF wieder auf Seite 1. Der manuelle Import prüft bei bereits bekannten Dateien zuerst die Dateikennung, Grösse und Zeitstempel und spart bei unveränderten Dateien die erneute Inhaltsprüfung. Bei der Wiederaufnahme die Option zur periodischen Prüfung erneut aktivieren, sofern gewünscht.

## Dokumentansicht und Importbericht ab 0.3.2

Jede PDF erscheint einmal in der Liste. Die Zähler für Unterlagen und Normen zählen Dokumente. Bei der Suche zeigt Kambium die am besten passende Seite an. Über das Seitenfeld und die Pfeile sind alle Seiten erreichbar, auch solche ohne Treffer. Das Menü Trefferseiten springt zu weiteren Fundstellen. **Vollansicht** zeigt das Original im Hauptfenster. Mit Esc kehrst du zur bisherigen Ansicht zurück. Unter **Hinweise zur Seite → Mit Original vergleichen** kannst du das Original unabhängig zoomen und rechts die Ergänzung prüfen.

Vor einem manuellen Import werden Seiten gezählt. Bekannte unveränderte Dateien und unlesbare PDFs zählen mit je einer Arbeitseinheit. Weitere PDFs zählen gemäss Seitenzahl. Prozentangaben beschreiben abgearbeitete Einheiten inklusive übersprungener Dateien und Fehler. 100 % erscheint erst am Ende. Die geschätzte Restzeit berücksichtigt für die aktuelle Datei deren bisheriges Tempo, für folgende Dateien den Gesamtschnitt. Sie kann bei wechselndem Scananteil stark schwanken. Format Minuten und Sekunden, ab einer Stunde zusätzlich Stunden.

Am Ende des manuellen Imports erscheint der kopierbare Bericht. Er bleibt bis zum nächsten Import oder Schliessen der App über **Importbericht** zugänglich. Er enthält keine Dokumentnamen, Pfade oder PDF-Inhalte. Automatische Quellenprüfungen öffnen keinen Bericht. Die pro Seite gemessene Extraktionszeit umfasst Texterkennung und Wortpositionen. Zeiten paralleler Prozesse überlappen sich. Die Durchsatzmessung berücksichtigt die gesamte verstrichene Zeit einschliesslich Vorbereitung. Die durchschnittlich ausgelasteten Kerne sind das Verhältnis von CPU-Zeit der App samt beendeter Hilfsprozesse zu verstrichener Zeit.

## Lastverteilung ab 0.3.3

Beim Warten auf eine langsame Seite plant Kambium weitere Seiten aus derselben oder den folgenden PDFs ein. Die älteste noch ausstehende Aufgabe erhält Vorrang. Bei weiteren Dateien dient die Dateigrösse pro Seite als grober Hinweis auf mögliche Bilddaten. Die OCR-Entscheidung bleibt unverändert. Bei zwölf Prozessen stehen höchstens 24 Aufträge gleichzeitig zur Bearbeitung an. Einschliesslich bereits berechneter Ergebnisse umfasst der Puffer höchstens 192 Seiten. Die Speicherung folgt weiterhin der ursprünglichen Reihenfolge.

## Qualitätsprüfung und Handschrift ab 0.4.0

Bei neuen Importen prüft Kambium jede Seite automatisch. **Seiten prüfen** untersucht nach einem Update bisher ungeprüfte Seiten in der ganzen Bibliothek. Verknüpfte PDFs müssen verfügbar sein. Der Vorgang lässt sich abbrechen und später fortsetzen. Bereits vollständig geprüfte Dokumente bleiben erhalten. Die Prüfung verändert keine PDF.

- **Prüfen · offen** zeigt mögliche Lücken sowie Stift- und Stempelmarkierungen. Hinweise entstehen bei fehlendem oder sehr kurzem Text, ungewöhnlichen Zeichen, geringer Bildauflösung und starkem Textverlust gegenüber der PDF-Textebene. Grafiken und Titelblätter können solche Hinweise auslösen. Die Prüfung kann fehlenden Text übersehen.
- **Handschrift · offen** grenzt die Auswahl auf mögliche handschriftliche Ergänzungen ein. Kambium setzt die Stift- und Stempelmarkierungen einer Seite zu einem separaten Bild zusammen. Apple Vision versucht lokal, den Text zu lesen. Auch Skizzen oder normale Stempel können hier auftauchen. Im Menü der Trefferseiten lässt sich zwischen Fundstellen wechseln.
- **Handschrift lesen** erzeugt bei Bedarf einen neuen Vorschlag mit dem ausgewählten Hermes-Bildmodell. Aktiviere dafür die Seitenbilder. Ohne separate Stift- oder Stempelmarkierungen verarbeitet es die ganze Seite. So lassen sich auch fest ins Seitenbild eingebettete Ergänzungen gezielt untersuchen. Vorhandene Vorschläge werden bei Erfolg ersetzt.
- **Mit Original vergleichen** zeigt den erfassten Text und ein Feld für die Ergänzung. Zahlen, Einheiten und Fachbegriffe mit dem Original vergleichen. Nur bestätigte Ergänzungen fliessen zusätzlich in den Suchindex ein. Leeres Bestätigen schliesst einen Hinweis ohne Ergänzung und entfernt eine frühere Ergänzung. Die normale Texterkennung und bestehende KI-Notizen bleiben unabhängig davon erhalten. Für manuell ergänzte Wörter liegen keine exakten Markierungspositionen vor.
- **Noch ungeprüft** zeigt Seiten ohne technische Prüfung. **Bestätigt** zeigt manuell geprüfte Seiten. Mit **Alle Seiten** lässt sich der Filter wieder aufheben.

Der Mac-Build kompiliert Vision.swift mit dem macOS SDK. Bei direktem Python-Start ohne kompiliertes Hilfsprogramm bleiben betroffene Seiten zur manuellen Prüfung offen.

## Oberfläche ab 0.5.0

Mit **⌘F** springst du ins Suchfeld. Die Suche aktualisiert sich beim Tippen. Enter führt sie sofort aus. Über **Bibliothek → Importieren** wählst du einen Ordner oder einzelne PDFs aus. In der Bibliothek verwaltest du Ordner und Quellen. Export und Updates findest du in den Einstellungen. Das private Repository ist jetzt unter `abmiS2k/Kambium` erreichbar.

Links kannst du die Bibliothek filtern und zwischen Unterlagen und Normen umschalten. Über **Filter** grenzt du die Seiten nach Prüfstatus ein. Unter **Hinweise zur Seite** vergleichst du eine Ergänzung mit dem Original. **Vollansicht** blendet die Seitenleiste aus. Mit **Esc** kehrst du zurück.

## Abkürzungen

Wähle **Abkürzungen** und tippe ein Kürzel wie MDF oder einen Teil der Langform wie Faserplatte. Rechts siehst du die Bedeutung und die Anzahl der Seiten mit dem Kürzel oder einer Bezeichnung. Bei mehrdeutigen Kürzeln kann die Zahl auch andere Bedeutungen einschliessen. **In Unterlagen suchen** behält die aktuellen Filter bei.

Der Grundwortschatz umfasst unter anderem Holzwerkstoffe, Arbeitssicherheit und Terminplanung. Kambium übernimmt zusätzlich ausdrückliche Definitionen wie «FAZ = Frühester Anfangszeitpunkt» oder «Gesamtpuffer (GP)» aus dem PDF-Text und der OCR. Die Erkennung kann Einträge übersehen oder falsch zuordnen. Prüfe die automatisch erkannten Einträge anhand der bis zu drei verlinkten Fundstellen pro Bedeutung. Ein Klick setzt die Suchfilter zurück und öffnet die Originalseite. Beim Entfernen eines PDFs verschwinden die zugehörigen Nachweise.

## Fachrechner

Neue PDF-Importe und KI-Entwürfe werden nach Gleichungen durchsucht. Wähle für ältere Bestände **Analyse → Auftrag planen → Gesamte Bibliothek → Aufgaben wählen → Formeln erfassen**. Für die rein lokale Erfassung schaltest du «Inhalte erschliessen» aus. Bei schlecht lesbaren Seiten kann ein Bildmodell helfen. Der Rechner sortiert PDF-Fundstellen und Screenshots vor KI-Vorschlägen und Grundformeln. Über «Originalseite öffnen» kannst du Schreibweise und Einheiten prüfen.

Ziehe ein PNG oder JPEG in den Rechner oder kopiere ein Bild und wähle «Screenshot einfügen». Vergleiche die lokale Texterkennung mit dem Bild, berichtige die Formel und speichere sie. Pro Screenshot wird eine Gleichung gespeichert. Über «Entfernen» löschst du Bild und Formel gemeinsam.

Die automatische Erkennung prüft Formelzeichen, Kürzel und bekannte Grössen wie Länge, Zeit und Masse. Wortlisten wie «A = Attraktiv / Akzeptabel / Aktiv» werden beim Öffnen auch aus dem alten Formelindex entfernt. PDFs, Analysen und bestätigte Screenshots bleiben erhalten. Ungewöhnliche Variablennamen können fehlen.

Geeignet sind einzeilige Gleichungen wie `V = l * b * h` mit einer Zielgrösse links und bis zu acht Eingabegrössen rechts. Unterstützt werden die vier Grundrechenarten, Klammern, Quadrat, Kubik, pi und sqrt(). Für Brüche braucht es einen Schrägstrich und bei zusammengesetzten Nennern Klammern. Mehrzeilige Brüche, Tabellen und komplex gesetzte Formeln können fehlen. Bei Abweichungen gilt das Original.

Für Produkte funktionieren unter anderem `×`, `·`, `⋅`, `∙` und `*`. Beispiele sind `m = ρ ⋅ V`, `ΔT = T₂ − T₁` und `A = πr²`. Schreibe Indizes als `F₁` oder `F_1`. `F1` bleibt eine eigene Grösse. Für Buchstaben ohne tiefgestelltes Zeichen verwende den Unterstrich, etwa `v_c`. Im Screenshot-Dialog kannst du über «Zeichen einfügen» die Erkennung korrigieren. Prüfe insbesondere, ob die Texterkennung Indizes und Exponenten erhalten hat.

Links stehen Titel und Grundformel. Auch nach dem Dateinamen kannst du suchen. Bei PDF-Formeln zeigt Kambium über «Originalseite öffnen» den Ausschnitt der Fundstelle, sofern der Ausdruck den erfassten Textpositionen zugeordnet werden kann.

Jede Eingabe und das Ergebnis haben genau eine Einheitenauswahl. Grundformeln und bekannte Zeitformeln bieten passende Einheiten an. Für die Vorgabezeit ergeben 60 s Rüstzeit und 120 min Ausführungszeit zusammen 121 min. Bei anderen Quellenformeln musst du alle Einheiten wählen. Fehlende oder unvereinbare Einheiten sperren die Ausgabe.

Unbekannte Formeln werden mit SI-Einheiten ausgewertet. Kambium behandelt reine Zahlen in diesen Formeln als dimensionslose Faktoren. Prüfe vor der Verwendung, ob die Originalformel eigene Umrechnungsfaktoren für bestimmte Einheiten enthält. Solche Faktoren können das Ergebnis verfälschen.

Wähle die Einheiten deiner Messwerte und die gewünschte Ergebniseinheit. Für die Plattenfläche ergeben 1250 mm mal 60 cm genau 0,75 m² oder 7500 cm². Wählst du eine Nachkommastelle und m², erscheint **≈ 0,8 m²** mit dem Hinweis **Gerundet**. Beim Wechsel zu cm² erscheint **= 7500,0 cm²**. Kambium rundet erst nach der Umrechnung, bei halben Werten weg von null. Automatisch zeigt bis zu zehn Nachkommastellen an.

## Struktur und Prüfung

Importiere die Modulübersicht als PDF mit einem Code und Titel pro Zeile (z. B. «L01 Klebstoffe»). Wähle sie in **Bibliothek → Gliederung → Modulübersicht auswählen**. «Kursmodule vorschlagen» nutzt bei unklaren Zuordnungen die ursprünglichen Ordner und die Leitlinie. Prüfe diese Vorschläge und setze das Häkchen selbst. Die Originale bleiben unverändert.

Unter **Analyse** siehst du den Stand für Seite, PDF oder Bibliothek. Offene KI-Entwürfe schliessen Seiten ohne erkannten Text ein. Diese erfordern gegebenenfalls ein Bildmodell. Das Stiftsymbol am Original öffnet die Prüfung. Bei vorhandenen Koordinaten markiert Kambium die erkannten Stift- oder Stempelbereiche. Ein Vorschlag kann mehrere Markierungen derselben Seite zusammenfassen. «Annehmen» übernimmt ihn in die Suche. Für Korrekturen ändere den Text und bestätige ihn. «Ablehnen» verwirft den Entwurf und behält bestehende Bestätigungen. Bei einem reinen Warnhinweis vergleiche die Seite und wähle «Als geprüft quittieren». «Später» lässt die Prüfung offen.

## Bilder und Grafiken lesen

Beim Import sucht Kambium auch auf Seiten mit digitalem Text nach Beschriftungen in Bildern und Vektorgrafiken. Der zusätzliche OCR-Durchlauf blendet bereits erfasste Wörter aus. Erkannte Beschriftungen lassen sich offline suchen und im Original markieren. Bei kleinen, gedrehten oder kontrastarmen Beschriftungen können Angaben fehlen oder falsch erkannt werden. Vergleiche Massangaben mit dem Original.

**Vorhandene PDFs** – Wähle unter **Analyse** eine Seite, ein PDF oder die gesamte Bibliothek. Aktiviere **Aufgaben wählen → Bilder und Grafiken lesen**. Deaktiviere «Inhalte erschliessen», wenn du nur die Grafik-OCR ausführen möchtest. Die Originale müssen erreichbar sein. Bestehende Entwürfe und bestätigte Ergänzungen bleiben erhalten.

**Einzelbilder** – Ziehe PNG- oder JPEG-Dateien in die Bibliothek oder wähle sie unter **Importieren → PDFs oder Bilder importieren**. Jedes Einzelbild bis 40 Megapixel wird als eigene lokale PDF-Seite gespeichert. Die Quelldatei bleibt unverändert. Auch bei einer gemischten Auswahl gilt «Verknüpfen» nur für PDFs. Der rekursive Ordnerimport berücksichtigt weiterhin ausschliesslich PDFs.

**Bildbeschreibungen** – Für eine inhaltliche Auswertung wähle in den Einstellungen ein lokales Modell mit Bildunterstützung. Aktiviere beim Import oder bei der Grafik-OCR die zusätzliche Bildbeschreibung. Nach der Texterkennung erhält das Modell die gerenderten Seiten mit erkannten Abbildungen. Nutze nur vertrauenswürdige lokale Server ohne externe Weiterleitung. Diese Option gilt für den aktuellen Auftrag. Automatische Quellenprüfungen starten keine KI. Die Beschreibungen sind als KI-Entwürfe durchsuchbar. Die Originalseite bleibt massgebend. Ein reines Textmodell wie das hier eingebundene Apple-Systemmodell kann keine Bilder beschreiben.

### Rapid-MLX über Hermes

Aktiviere im Hermes-Plugin Rapid-MLX das gewünschte MLX-Modell mit **Use** und lass den lokalen Server laufen. Wähle in Kambium unter **Einstellungen → Hermes → Modell wählen** die Laufzeit **Hermes · Rapid-MLX**. Kambium erkennt das aktive Modell und liest den lokalen Schlüssel aus dem Hermes-Profil. Aktiviere Seitenbilder nur bei einem bildfähigen Modell und speichere die Auswahl. Beim Wechsel der Laufzeit musst du die Bildoption neu setzen.

Mit **Hauptmodell vergleichen** misst du bis zu drei feste Seiten der Bibliothek ohne Änderungen an Entwürfen und Verknüpfungen. Bei freigegebenen Seitenbildern testet Kambium automatisch mit und ohne Bild. Fehlt der Seitentext, bleibt der Textversuch ohne gültiges Ergebnis. Die Zeit umfasst Modellanfrage und Auswertung. Vergleiche nur vollständige Durchläufe. Wiederhole den Test mit der anderen Laufzeit und derselben Bildoption. Die Messung schliesst die Indexvorbereitung aus. Einzelne Seiten können stark vom Bibliotheksdurchschnitt abweichen.

### Schnellanalyse mit llama.cpp

1. Zuerst **Einstellungen → Hermes** freigeben. Bei einer neuen Verbindung die nächsten Schritte im Abschnitt unten ausführen. Bei vorhandener Verbindung im Terminal `hermes mcp configure kambium` ausführen, die bisherigen Werkzeuge behalten und `batch` aktivieren. Hermes neu starten. Über **Auftrag für Hermes kopieren** den Skill im Chat aktualisieren lassen und Änderungen prüfen.
2. Hermes Desktop mit lokaler Runtime öffnen. In **Einstellungen → Hermes → Modell wählen** die lokalen Modelle prüfen. Kambium sucht automatisch. Über **Modelle suchen** aktualisierst du die Auswahl. Gewünschtes lokales Chatmodell auswählen und **Für Hermes freigeben und speichern** anklicken. Das Modell kann vom Chatmodell in Hermes abweichen. Die Freigabe gilt für alle importierten Unterlagen.
3. Unter **Analyse → Regler auf 3 Seiten → Starten** testen oder im neuen Hermes-Chat `/kambium-bibliothek Starte die Schnellanalyse per batch für 3 offene Seiten.` Danach **Analyse → Hermes-Ergebnisse** kontrollieren. Mit `/kambium-bibliothek Starte batch für alle offenen Seiten.` fortfahren. Fortschritt unter **Analyse**, alternativ Hermes nach dem batch-Status fragen. Keine laufenden Abfragen nötig.
4. Vor dem Update pausieren. Der Hintergrundprozess läuft nach Schliessen des Fensters und des Chats weiter. Eine laufende Anfrage kann bis zum Timeout nachlaufen. Pausieren kann eine noch ungespeicherte Antwort verwerfen. **Fortsetzen** verarbeitet offene Seiten. Bereits vorhandene Hermes-Entwürfe werden übersprungen. Fehler und unlesbare Seiten bleiben offen. Neue Aufträge beginnen mit eigenen Zählern. Beim Widerruf der Bibliotheksfreigabe wird der Zugriff bei der nächsten Prüfung gestoppt.

**Modell wechseln** — Laufenden Auftrag pausieren, die Pause abwarten, neues Modell wählen und erneut speichern. Bildübergabe nur für geeignete Modelle aktivieren. Bereits gespeicherte Entwürfe bleiben erhalten. Für die Analyse muss das Modell strukturierte JSON-Antworten liefern können. Ein Modell im Dropdown ist keine Garantie dafür.

**Verbindung** — Die automatische Auswahl liest die Routerdaten aus `~/.hermes/runtimes/llamacpp/server.json` oder dem über HERMES_HOME bestimmten Stammverzeichnis. Vor der Übertragung prüft Kambium den lokalen Prozess und den Port. Der Schlüssel bleibt in Hermes und wird für Anfragen im Arbeitsspeicher verwendet. Kambium speichert ihn nicht. Der laufende Hermes-Router lädt auch entladene Modelle bei Bedarf und steuert die Speicherfreigabe. Nach kurzen Unterbrechungen sucht Kambium den Router erneut. Bei längerem Ausfall Hermes starten und **Fortsetzen** wählen.

Bei einem Wechsel von einer früheren manuellen Serververbindung das Modell einmal über **Einstellungen → Hermes → Modell wählen** neu speichern.

Für jede Seite nutzt Kambium vorhandenen PDF- und OCR-Text. Aktivierte Bildübergabe erfordert einen passenden Bildprojektor in llama.cpp. Dann erhält das Modell bei Grafik-, Scan- und markierten Seiten zusätzlich das Originalbild. Bei reinem Textbetrieb bleiben leere Seiten offen. Bei umfangreichen Abschnitten sind mehrere Aufrufe möglich. Das Modell erhält bis zu drei Vergleichsausschnitte pro Quellseite. Zitate werden am Text geprüft. Die fachliche Aussage bleibt ein Vorschlag.

Beim ersten Auftrag wird die ganze Bibliothek lokal indexiert. SQLite speichert Sprachvektoren für die ersten 1440 normalisierten Zeichen, sofern das deutsche oder englische macOS-Satzmodell vorhanden ist. Zusätzlich werden Fachbegriffe, Synonyme und Themen über den gesamten Text indexiert. Ohne Sprachmodell erfolgt die Vorauswahl nur über diese Begriffe. Kein automatischer Download. Die eigentliche Bibliothekssuche bleibt eine Volltextsuche.

Kambium fordert über die Chatvorlage deaktiviertes Denken und Prompt-Caching an. Die Unterstützung hängt vom Server und Modell ab. Die Anzeige zählt die vom Server zurückgemeldeten Tokens im aktuellen Lauf. Hermes-Verbrauch, fehlende Nutzungsangaben und Cache-Effekte sind darin nicht separat ausgewiesen. Die Laufzeit schliesst die Indexierung ein. Für vergleichbare Messungen nach dem ersten Lauf erneut gleichartige Seiten testen.

#### Laufzeit und Restzeit

Kambium berechnet den Gesamtschnitt pro bearbeiteter Seite einschliesslich Start und Indexierung. Die Anzahl gespeicherter Entwürfe wird separat angezeigt. Für 24 bearbeitete Seiten in 814 Sekunden ergibt das 33,92 s/Seite und 106,1 Seiten/h. Der aktuelle Durchsatz und die Prognose beziehen sich auf maximal zwölf zuletzt bearbeitete Seiten nach der Indexierung. Die Restzeit gilt für den gewählten Auftrag. Vor der ersten Gruppe, bei Pause oder überholter Prognose fehlt der Endzeitpunkt.

Text und Bild werden pro Seite gezählt, auch bei Wiederholungen. Eine Seite mit Bild und Text zählt als Bildseite. Seiten ohne verwertbaren Inhalt werden separat ausgewiesen. Bildaufbereitung umfasst die Prüfung auf Grafiken und das Rendern. Modellanfragen umfassen die Wartezeit auf den Router und den Server. Darin enthaltene Inferenzzeit (Prompt und Generierung) sowie die Ausgaberate werden nur aus passenden Servermessungen berechnet. Die Anzeige nennt die Zahl der berücksichtigten Aufrufe. Bei Fortsetzung beginnt ein neuer Messlauf.

Hermes erhält mit `batch` und `action=status` dieselben Werte sowie den fertig formatierten Text im Feld `performance`.

### Kambium aus Hermes steuern

Diese Richtung eignet sich für die Analyse der gesamten Bibliothek. Hermes steuert den Ablauf und verwendet sein konfiguriertes Modell. Kambium liefert den beim Import erkannten Text, Originalseiten und die Suche. Bereits importierte PDFs bleiben verwendbar.

1. Installiere Kambium in Programme und öffne es einmal. Wähle **Einstellungen → Hermes → Einrichten → Zugriff erlauben**. Das erlaubt den Zugriff auf alle importierten PDFs. Die Verbindung läuft lokal über die Standardein- und -ausgabe (MCP), ohne Gateway oder Schlüssel. Ein Cloud-Modell in Hermes kann dennoch Inhalte erhalten. Für vertrauliche Unterlagen ein vertrauenswürdiges lokales Modell ohne Weiterleitung und ein eigenes Hermes-Profil mit möglichst wenigen Werkzeugen verwenden.
2. Wähle **Terminalbefehl kopieren**. Führe ihn im Terminal im gewünschten Hermes-Profil aus und aktiviere alle acht Kambium-Werkzeuge. Bei Standardinstallation lautet der Befehl

   ```sh
   hermes mcp add kambium --command /Applications/Kambium.app/Contents/MacOS/Kambium --args kambium-mcp
   ```

3. Starte eine neue Hermes-Sitzung mit aktivierten Skills. Wähle in Kambium **Auftrag für Hermes kopieren**, füge ihn in den Hermes-Chat ein und bestätige das Erstellen des Skills.

   > Nutze die lokale MCP-Verbindung kambium. Rufe das Werkzeug skill_guide auf. Erstelle mit skill_manage den Skill kambium-bibliothek gemäss Anleitung oder aktualisiere nach meiner Bestätigung den bestehenden Skill für batch. Erhalte eigene Regeln. Prüfe ihn mit skill_view und zeige mir den Bibliotheksstatus. Noch keine PDFs analysieren. Falls ein Werkzeug fehlt, benenne es und stoppe.

4. Öffne einen neuen Hermes-Chat im selben Profil. Teste mit `/kambium-bibliothek Analysiere die nächsten 3 offenen Seiten und verknüpfe passende PDFs.` Für Handschrift und Grafiken muss die Kombination aus Hermes und Modell Bilder aus MCP-Werkzeugen unterstützen. Prüfe **Analyse → Hermes-Ergebnisse** in Kambium. Öffne die Originalseiten über die Verweise. Die Kontrolle der Zitate im Text garantiert keine fachliche Richtigkeit.
5. Mit `/kambium-bibliothek Analysiere alle verbleibenden offenen Seiten in Gruppen von zehn. Melde Fortschritt und Lücken.` fortfahren. Bei Unterbruch denselben Auftrag wiederholen. Gespeicherte Hermes-Entwürfe werden übersprungen. Früher mit anderen Modellen analysierte Seiten zählen bis zum ersten Hermes-Entwurf als offen. Bestehende Notizen bleiben erhalten. Das Modell kann je nach Umfang lange laufen und Kosten verursachen.

**Probleme und Widerruf** — Mit `hermes mcp test kambium` prüfen, ob der App-Pfad stimmt. Bei fehlenden Werkzeugen das aktive Profil prüfen und Hermes neu starten. Wenn der Skill fehlt, die Verfügbarkeit von `skill_manage` und `skill_view` prüfen. Unter **Hermes-Zugriff → Zugriff ausschalten** sperrst du weitere Bibliotheksanfragen. `hermes mcp remove kambium` entfernt die Verbindung aus dem Profil. Bereits gelesene Inhalte im Hermes-Verlauf und eigenständige Dateizugriffe anderer Hermes-Werkzeuge sind davon unabhängig.

## Wissensnetz und Quellenprüfung

**Ab 0.29.0 für macOS.** Bestehende Bibliotheken lassen sich über **Analyse → Wissensnetz → Netz aktualisieren** erschliessen. Dafür brauchst du weder eine Freigabe für Hermes noch eine neue KI-Analyse. Der lokale Index nutzt verfügbare Sprachvektoren und Fachbegriffe. Nach einem Import, einer manuellen Korrektur oder einem externen Hermes-Auftrag das Netz aktualisieren. Die Schnellanalyse startet diesen Schritt automatisch.

### 0.26 · Schnellanalyse

Kambium bereitet die nächste Seitengruppe während der Modellantwort vor. Bei eingeschalteter Bildübergabe erhalten Scans, Markierungen und erkannte technische Darstellungen bis zu 1900 Pixel an der langen Kante. Kleine Randbilder auf langen Textseiten können entfallen. Das betrifft nur die Modellanfrage. Die Originale bleiben unverändert.

Unter **Einstellungen → Hermes → Modell wählen → Kurze Textseiten** kannst du ein zweites, schnelleres Modell wählen. Die Voreinstellung verwendet ausschliesslich das Hauptmodell. Nur kurze Textgruppen ohne Bild, Norm oder erkannte Rechenmerkmale kommen für das zweite Modell infrage. Häufige Modellwechsel können auf Geräten mit knappem Speicher langsamer sein.

Bei gleichem Modell, Quellentyp, normalisiertem Text und identischem übergebenem Bild kann Kambium die Zusammenfassung wiederverwenden. Ohne Bild gilt eine Mindestlänge von 120 Zeichen. Querverweise und Freigaben werden nicht kopiert. Die Statistik weist Wiederverwendungen aus. Die Zeiten für Bildvorbereitung und Modellaufrufe können sich überschneiden.

### 0.27 · Zusammenhänge

Das Wissensnetz zeigt Fundstellen je Seite. Suche nach einem indexierten Begriff oder grenze auf Formeln, Definitionen, Zeichnungen und Beispiele ein. Die Einteilung beruht auf erkannten Formeln, Begriffen und Textmerkmalen. «Gemeinsame Begriffe» ist ein Vorschlag. «Beleg» zeigt einen Querverweis mit Zitaten aus beiden Quellen. Auch dabei kann die vorgeschlagene Interpretation falsch sein. Mit «Originalseite öffnen» wechselst du zur Quelle.

### 0.28 · Suche und Vergleich

Probiere «Wie berechne ich die Holzfeuchte?» oder «Was ist Furnier?». Bei aktivierten Synonymen berücksichtigt die Suche die Absicht und priorisiert passende Inhalte innerhalb derselben Trefferstufe. Explizite Normenanfragen wie «SIA 241» priorisieren weiterhin Normen. Ohne Einschränkung auf Ordner, PDF, Prüfstatus oder Textart kann Kambium bis zu sechs weitere PDFs aus dem Wissensnetz ergänzen. «Ähnlicher Inhalt» beruht auf dem Vektorvergleich mit einer direkten Fundstelle, «Querverweis» auf einer gespeicherten Verbindung. Für die wörtliche Suche Synonyme deaktivieren.

**Analyse → Wissensnetz → Originale vergleichen** zeigt beide verknüpften Seiten im Hauptfenster. Jede Seite lässt sich unabhängig vergrössern. Bei veränderter Quelldatei den Bestand prüfen.

### 0.29 · Werte prüfen

Kambium kennzeichnet OCR, PDF-Text und KI-Entwürfe. Zahlen aus dem Entwurf, die im Seitentext fehlen, sind ein Prüfhinweis. Sie können zum Beispiel in einer Grafik stehen.

**Analyse → Wissensnetz → Werte prüfen** vergleicht einzelne beschriftete Werte aus PDF- und OCR-Text in unterschiedlichen Dokumenten. «Dicke = 12 mm» und «Dicke: 1,2 cm» sind gleichwertig. Abweichende Werte können zu anderen Bauteilen, Bedingungen oder Normenausgaben gehören. Prüfe beide Originale und entscheide «Widerspruch» oder «Anderer Kontext». «Wieder öffnen» nimmt die Entscheidung zurück.

Erkannt werden gleich benannte Grössen auf einer eigenen Zeile mit =, Doppelpunkt oder «beträgt» und unterstützter Einheit. Freitext, Bereiche, komplexe Tabellen und normative Gültigkeit erfordern eine eigene Kontrolle. Ein leerer Prüfbereich garantiert keine Widerspruchsfreiheit.
