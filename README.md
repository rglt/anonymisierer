# Anonymisierer (Prototyp)
Basis: prompt-anonymizer (lokal) + eigene Regeln für IBAN, Straße+Hausnummer, PLZ+Ort.
Einrichtung:
  python3 -m venv venv && venv/bin/pip install prompt-anonymizer
  venv/bin/python -m spacy download de_core_news_sm
Nutzung:
  venv/bin/python anon.py anonymize mail.txt -m mapping.json > mail_anon.txt
  (anonymen Text an Claude geben, Antwort in antwort.txt speichern)
  venv/bin/python anon.py deanonymize antwort.txt -m mapping.json
mapping.json enthält echte Daten: nur lokal aufbewahren, danach löschen.
Bekannte Lücken: Anrede/Rolle ("Sohn") landet im Namen-Platzhalter; Familienbezug geht verloren; Namen immer per Sichtkontrolle prüfen.

## Oberfläche (ohne Terminal-Befehle pro Mail)
  venv/bin/python gui.py   -> öffnet http://127.0.0.1:8765 (nur lokal erreichbar)
Feld links oben: Original einfügen -> "Anonymisieren". Rechts den anonymen Text kopieren und an Claude geben.
Unten: Antwort von Claude einfügen -> "Zurückübersetzen". Die Zuordnung liegt nur im Arbeitsspeicher
(wird nie als Datei gespeichert); Strg+C im Terminal beendet das Programm und löscht sie.

## PDF und Word
In der Oberfläche oben links "Datei wählen" (.pdf, .docx, .txt); der Text erscheint im Feld, dann anonymisieren.
Auch per Terminal: `python anon.py anonymize brief.docx -m mapping.json`.
Zusatz: `pip install pypdf python-docx`. Ausgabe ist reiner Text (Layout/Formatierung geht verloren).
Gescannte PDFs ohne Text werden noch nicht gelesen (Texterkennung fehlt).

## Lizenz
MIT, siehe [LICENSE](LICENSE). Verwendete Bibliotheken: prompt-anonymizer, spaCy und die
Sprachmodelle `de_core_news_sm`/`de_core_news_lg` (MIT), python-docx (MIT), pypdf (BSD-3-Clause).

Ohne Gewähr: Die Erkennung übersieht manchmal Namen oder Adressen. Ergebnisse vor der Weitergabe
an eine KI bitte selbst prüfen. Echte Dokumente und Zuordnungsdateien (`mapping*.json`) gehören
nicht in dieses Repository.
