# Anonymisierer

Ersetzt in Briefen, E-Mails und Dokumenten Namen, Adressen, Telefonnummern, E-Mail-Adressen, Geburtsdaten
und Bankdaten durch Platzhalter wie `<Name_1>`. Den anonymen Text gibst du deiner KI, deren Antwort setzt
das Programm danach wieder mit den echten Namen zusammen. **Alles läuft nur auf deinem Rechner (Windows),
echte Daten verlassen ihn nicht.** Prüfe den anonymen Text immer kurz, bevor du ihn weitergibst.

## ⬇️ Download

### [Anonymisierer.zip herunterladen](https://github.com/rglt/anonymisierer/releases/latest/download/Anonymisierer.zip)

Im ZIP liegt auch eine einseitige Anleitung (Anleitung.docx).

## In 3 Schritten

1. **Entpacken:** ZIP mit Rechtsklick → „Alle extrahieren …“, z. B. in „Dokumente“.
2. **Starten:** Im entpackten Ordner auf `start.bat` doppelklicken. Zeigt Windows „Der Computer wurde durch
   Windows geschützt“: „Weitere Informationen“ → „Trotzdem ausführen“. Beim ersten Start richtet sich das
   Programm selbst ein (Internet nötig, ca. 600 MB, 5 bis 10 Minuten, keine Adminrechte). Danach öffnet sich
   der Browser.
3. **Benutzen:** Text einfügen oder Datei (PDF, Word, E-Mail) wählen → „Anonymisieren“ → kopieren und deiner KI geben.
   Steht noch ein Name im Text: markieren → „Markiertes ersetzen“. Die Antwort deiner KI unten einfügen →
   „Zurückübersetzen“. Mehrere Texte nacheinander sind kein Problem. Zum Beenden das schwarze Fenster schließen,
   dabei wird die Zuordnung der Namen gelöscht.

**Wieder entfernen:** Fenster schließen, `uninstall.bat` doppelklicken und mit J bestätigen. Danach den
Programmordner in den Papierkorb ziehen. Deine Dokumente bleiben unberührt.

---

# Für Entwickler
Basis: prompt-anonymizer (lokal) + eigene Regeln für Adressen, Bankdaten, Telefon, Datum, Nummern und Namen
in Anreden, Listen, Tabellen und Grußformeln, dazu eine Vornamenliste (`vornamen.txt`).

| Datei | Aufgabe |
|---|---|
| `anon.py` | Erkennung, Ersetzen, Zurückübersetzen; auch als Terminal-Befehl |
| `files.py` | Text aus PDF, Word, E-Mail und Textdateien |
| `dienst.py` | Programmlogik und Zuordnung im Arbeitsspeicher, **Versionsnummer** |
| `gui.py` | Oberfläche und Browser-Version (`start.bat`) |
| `app.py` | Version mit eigenem Fenster für den Microsoft Store |
| `store/` | Store-Paket, Symbole, Texte und [Anleitung zum Einreichen](store/ANLEITUNG.md) |

Einrichtung:
  python3 -m venv venv && venv/bin/pip install -r requirements.txt
  venv/bin/python -m spacy download de_core_news_sm
  venv/bin/python -m spacy download de_core_news_lg
  (Beide Modelle laufen nacheinander; jedes findet Namen, die das andere übersieht.)
Nutzung:
  venv/bin/python anon.py anonymize mail.txt -m mapping.json > mail_anon.txt
  (anonymen Text an deine KI geben, Antwort in antwort.txt speichern)
  venv/bin/python anon.py deanonymize antwort.txt -m mapping.json
mapping.json enthält echte Daten: nur lokal aufbewahren, danach löschen.
Alle Fundstellen werden im Originaltext gesammelt und in einem Schritt ersetzt. Wird ein voller Name erkannt
("Sabine Müller"), werden auch seine Teile ("Frau Müller") überall ersetzt; Anreden und Rollen bleiben stehen.
Bekannte Lücken: Schulnamen und manche Orte ohne PLZ bleiben stehen; seltene Namen ohne Anrede können übersehen
werden; gelegentlich wird ein normales Wort ersetzt. Immer per Sichtkontrolle prüfen.

## Oberfläche (ohne Terminal-Befehle pro Mail)
Windows: Doppelklick auf `start.bat`. Beim ersten Start installiert sie ein eigenes Python 3.12 und alle Pakete
nach `%LOCALAPPDATA%\Anonymisierer` (ohne Adminrechte), danach öffnet sich der Browser. Fenster schließen beendet das Programm und löscht die Zuordnung.
Entfernen: Doppelklick auf `uninstall.bat` (fragt nach). Löscht das eigene Python, `%LOCALAPPDATA%\Anonymisierer`
und, falls eingerichtet, den Schutz-Hook in `%USERPROFILE%\.claude\settings.json`. Einen Schleusen-Ordner löscht es nur
nach eigener Rückfrage. Den Programmordner danach von Hand löschen.
Manuell:
  venv/bin/python gui.py   -> öffnet http://127.0.0.1:8765 (nur lokal erreichbar)
Feld links oben: Original einfügen -> "Anonymisieren". Rechts den anonymen Text kopieren und an deine KI geben.
Unten: Antwort deiner KI einfügen -> "Zurückübersetzen". Die Zuordnung liegt nur im Arbeitsspeicher
(wird nie als Datei gespeichert) und gilt für alle Texte seit dem Start; Strg+C im Terminal beendet das Programm
und löscht sie. Andere Webseiten können nicht zugreifen: Der Server prüft Host und einen Schlüssel je Start.

## App mit eigenem Fenster und Microsoft Store
  venv/bin/pip install -r requirements-app.txt && venv/bin/python app.py   (unter Windows)
Das Fenster öffnet keinen Netzwerk-Port, und die Anzeige-Komponente WebView2 startet ohne Internetzugang.
Der Ablauf `.github/workflows/store.yml` baut das Paket, installiert es auf einem Windows-Rechner bei GitHub, klickt
es einmal durch und prüft auf Netzwerkverbindungen. Einreichen: siehe [store/ANLEITUNG.md](store/ANLEITUNG.md).

## PDF und Word
In der Oberfläche oben links "Datei wählen" (.pdf, .docx, .eml, .txt); der Text erscheint im Feld, dann anonymisieren.
Auch per Terminal: `python anon.py anonymize brief.docx -m mapping.json`.
(pypdf und python-docx sind in requirements.txt enthalten.) Ausgabe ist reiner Text (Layout/Formatierung geht verloren).
Gescannte PDFs ohne Text werden noch nicht gelesen (Texterkennung fehlt).

## Entwicklung und Tests
  venv/bin/pip install -r requirements-dev.txt
  venv/bin/pytest
Die Tests verwenden ausschließlich erfundene Beispieldaten. Echte Dokumente, Testdaten
und jede `mapping*.json` sind per `.gitignore` ausgeschlossen und gehören nie ins Repository.
Die Tests der Namenserkennung werden übersprungen, wenn die deutschen spaCy-Modelle fehlen.

## Weitergabe an Kolleginnen und Kollegen
Neue Version veröffentlichen: auf GitHub unter „Releases“ → „Draft a new release“, neuen Tag (z. B. `v0.2.0`)
anlegen und „Publish release“ klicken. Der Ablauf `.github/workflows/release.yml` baut die ZIP und hängt sie
nach etwa einer Minute selbst an. Nichts hochladen nötig.
Lokal bauen:
  venv/bin/python werkzeuge/paket_bauen.py   -> dist/Anonymisierer.zip
Die ZIP enthält nur die Programmdateien, `start.bat` und eine einseitige `Anleitung.docx`.
Entpacken, `start.bat` doppelklicken, fertig. Zum vollständigen Entfernen den Programmordner und
`%LOCALAPPDATA%\Anonymisierer` löschen (Python ist dort für den Benutzer installiert und taucht
auch unter „Apps“ als Python 3.12 auf).

## Lizenz
Copyright (c) 2026 SensIQLabs, alle Rechte vorbehalten, siehe [LICENSE](LICENSE). Versionen bis einschließlich 1.0.0
standen unter der MIT-Lizenz.

Verwendete Bibliotheken mit eigenen Lizenzen: prompt-anonymizer, spaCy und die
Sprachmodelle `de_core_news_sm`/`de_core_news_lg` (MIT), python-docx (MIT), pypdf und pywebview (BSD-3-Clause).

Ohne Gewähr: Die Erkennung übersieht manchmal Namen oder Adressen. Ergebnisse vor der Weitergabe
an eine KI bitte selbst prüfen. Echte Dokumente und Zuordnungsdateien (`mapping*.json`) gehören
nicht in dieses Repository.
