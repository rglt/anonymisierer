# Anonymisierer (Prototyp)
Basis: prompt-anonymizer (lokal) + eigene Regeln für IBAN, Straße+Hausnummer, PLZ+Ort.
Einrichtung:
  python3 -m venv venv && venv/bin/pip install -r requirements.txt
  venv/bin/python -m spacy download de_core_news_sm
  venv/bin/python -m spacy download de_core_news_lg
  (Beide Modelle laufen nacheinander; jedes findet Namen, die das andere übersieht.)
Nutzung:
  venv/bin/python anon.py anonymize mail.txt -m mapping.json > mail_anon.txt
  (anonymen Text an Claude geben, Antwort in antwort.txt speichern)
  venv/bin/python anon.py deanonymize antwort.txt -m mapping.json
mapping.json enthält echte Daten: nur lokal aufbewahren, danach löschen.
Wird ein voller Name erkannt ("Sabine Müller"), werden auch seine Teile ("Frau Müller") überall ersetzt;
Anreden und Rollen ("Herr", "Sohnes") bleiben im Text stehen.
Bekannte Lücken: Schulnamen und Orte ohne PLZ bleiben stehen; Namen immer per Sichtkontrolle prüfen.

## Oberfläche (ohne Terminal-Befehle pro Mail)
Windows: Doppelklick auf `start.bat`. Beim ersten Start richtet sie alles ein (Python 3 muss installiert sein),
danach öffnet sich der Browser. Fenster schließen beendet das Programm und löscht die Zuordnung.
Manuell:
  venv/bin/python gui.py   -> öffnet http://127.0.0.1:8765 (nur lokal erreichbar)
Feld links oben: Original einfügen -> "Anonymisieren". Rechts den anonymen Text kopieren und an Claude geben.
Unten: Antwort von Claude einfügen -> "Zurückübersetzen". Die Zuordnung liegt nur im Arbeitsspeicher
(wird nie als Datei gespeichert); Strg+C im Terminal beendet das Programm und löscht sie.

## PDF und Word
In der Oberfläche oben links "Datei wählen" (.pdf, .docx, .txt); der Text erscheint im Feld, dann anonymisieren.
Auch per Terminal: `python anon.py anonymize brief.docx -m mapping.json`.
(pypdf und python-docx sind in requirements.txt enthalten.) Ausgabe ist reiner Text (Layout/Formatierung geht verloren).
Gescannte PDFs ohne Text werden noch nicht gelesen (Texterkennung fehlt).

## Entwicklung und Tests
  venv/bin/pip install -r requirements-dev.txt
  venv/bin/pytest
Die Tests verwenden ausschließlich erfundene Beispieldaten. Echte Dokumente, Testdaten
und jede `mapping*.json` sind per `.gitignore` ausgeschlossen und gehören nie ins Repository.
Der Test des Gesamtablaufs (Namenserkennung) wird übersprungen, wenn kein deutsches spaCy-Modell installiert ist.

## Schleuse: Ordner, den Claude nur anonymisiert sieht
Für Claude Desktop, Cowork und Claude Code: Claude bekommt nur einen Ordner mit anonymisierten Kopien,
die Originale bleiben in Ordnern, die Claude nie freigegeben werden.

Windows: Doppelklick auf `schleuse.bat` (vorher einmal `start.bat`). Es entsteht
`%USERPROFILE%\Anonymisierer-Schleuse` mit:

| Ordner | Inhalt | Für Claude? |
| --- | --- | --- |
| `PRIVAT_Originale` | echte Dokumente hier ablegen (.pdf, .docx, .txt) | nein |
| `FUER_CLAUDE` | anonyme Kopien `Dokument_01.txt`, `Dokument_02.txt` … | **ja, nur dieser** |
| `FUER_CLAUDE\Antworten` | Claude speichert hier seine Ergebnisse (.txt, .md, .docx …) | ja |
| `PRIVAT_Ergebnisse` | Claudes Ergebnisse mit echten Namen | nein |
| `PRIVAT_Zuordnung` | `zuordnung.json`: Platzhalter → echte Daten | nein |

Solange das Fenster offen ist, wird jedes neue oder geänderte Dokument automatisch übersetzt.
Alle Dokumente teilen eine Zuordnung: dieselbe Person heißt in jedem Dokument gleich (`<Name_1>`),
und ein schon bekannter Name wird auch dann ersetzt, wenn die Erkennung ihn in einem Dokument übersieht.
Dateinamen werden neutral (`Dokument_01.txt`), weil Dateinamen oft Schülernamen enthalten.

Wichtig:
- In Claude **nur `FUER_CLAUDE` freigeben**, nie den ganzen Schleusen-Ordner oder einen Ordner darüber.
- Der Schleusen-Ordner liegt bewusst nicht in OneDrive, damit Originale und Zuordnung nicht in die Cloud gelangen.
  Anderer Ort: `schleuse.bat --basis D:\Irgendwo\Anonymisierer-Schleuse` (Name möglichst eindeutig lassen).
- Vor der Arbeit mit Claude die Kopien in `FUER_CLAUDE` kurz ansehen: Die Erkennung ist nicht perfekt.
- Nach Abschluss: `venv\Scripts\python schleuse.py aufraeumen` löscht Zuordnung und anonyme Kopien.

### Schutz-Hook (Claude Code, Desktop-Tab „Code“)
Beim ersten Start trägt `schleuse.bat` einen Hook in `%USERPROFILE%\.claude\settings.json` ein
(Sicherung: `settings.json.bak`; erneut: `venv\Scripts\python schleuse.py hook-einrichten`).
Er lehnt vor jedem Werkzeugaufruf alles ab, was einen `PRIVAT_`-Ordner oder den Schleusen-Ordner außerhalb
von `FUER_CLAUDE` berührt, auch Terminal-Befehle und Suchen über den Ordner. Fällt der Hook aus, wird der Aufruf
blockiert statt durchgelassen.

Grenzen: Der Hook ist ein Sicherheitsnetz gegen Versehen, keine Schranke. Ein geschickt gebauter Befehl
(z. B. über Umgebungsvariablen) kann ihn umgehen. Im normalen Chat wirkt er nicht, in Cowork-Aufgaben ist er nicht getestet;
dort schützt allein, dass Claude nur `FUER_CLAUDE` freigegeben bekommt.
Angehängte Dateien im Chat laufen nie durch die Schleuse.

## Claude-Plugin „schleuse“
Das Plugin im Ordner `plugin/` bündelt die Schleuse für Claude:
- **Schutz-Hook**: sperrt die `PRIVAT_`-Ordner, sobald das Plugin aktiv ist.
- **`/schleuse:anonymisieren <Datei oder Ordner>`**: kopiert Originale in die Schleuse und legt sofort
  anonyme Kopien in `FUER_CLAUDE` an. Claude sieht dabei weder Inhalt noch Originalnamen, nur `Dokument_03.txt`.
- **`/schleuse:zurueckuebersetzen`**: übersetzt alles in `FUER_CLAUDE\Antworten` nach `PRIVAT_Ergebnisse`
  (nötig nur, wenn `schleuse.bat` gerade nicht läuft).
- **Skill**: Claude arbeitet mit Platzhaltern wie `<Name_1>` korrekt, speichert Ergebnisse in `Antworten`
  und meldet übersehene Namen, ohne sie zu wiederholen.

Voraussetzung: einmal `start.bat`, dann einmal `schleuse.bat` (trägt den Pfad des Anonymisierers ein).

### Installation in Claude Code (Windows, auch Desktop-Tab „Code“)
In einer Claude-Code-Sitzung eingeben (Pfad zum eigenen Anonymisierer-Ordner anpassen):

    /plugin marketplace add "C:\Users\Admin\OneDrive - Schulzentrum Buchen\Projekte\Anonymisierung\anonymisierer"
    /plugin install schleuse@anonymisierer

Danach Claude Code neu starten. Nach einem Update des Ordners: `/plugin marketplace update anonymisierer`.
Ohne Anmeldung bei GitHub geht es so aus dem lokalen Ordner; mit GitHub-Zugang alternativ
`/plugin marketplace add rglt/anonymisierer`.

### Cowork
In der Claude-App unter Anpassen → Plugins → Hinzufügen → „Plugin hochladen“ die Datei `schleuse-plugin.zip` wählen
(ZIP des Ordners `plugin/`). Der Skill wirkt dort sicher. Hook und Befehle rufen Python auf dem PC auf
(`py`); ob Cowork sie dort ausführt, ist noch nicht getestet. In Cowork daher `schleuse.bat` laufen lassen
und der Aufgabe nur den Ordner `FUER_CLAUDE` geben.

### Hinweise
- Der Plugin-Hook braucht den Python-Launcher `py` (Teil der Installation von python.org). Fehlt er, lässt
  der Plugin-Hook Aufrufe durch. Der Hook, den `schleuse.bat` zusätzlich einträgt, blockiert dagegen bei einem Ausfall.
- Der Hook prüft Pfade und Befehle, nicht den Text, den Claude in Dateien schreibt.
