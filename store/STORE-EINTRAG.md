# Texte für den Store-Eintrag

## Kurzbeschreibung

Ersetzt Namen, Adressen und andere persönliche Angaben in deinen Texten durch Platzhalter, bevor du sie einer KI gibst. Alles bleibt auf deinem Rechner.

## Beschreibung

Du möchtest dir von einer KI beim Schreiben helfen lassen, aber im Text stehen echte Namen? Der Anonymisierer ersetzt sie vorher durch Platzhalter wie „Name_1“ und setzt sie in der Antwort wieder ein.

So geht es:
1. Text einfügen oder eine Datei laden (PDF, Word, E-Mail, Text).
2. Auf „Anonymisieren“ klicken und das Ergebnis kurz prüfen.
3. Den Text mit Platzhaltern kopieren und deiner KI geben.
4. Die Antwort einfügen und auf „Zurückübersetzen“ klicken. Die echten Angaben stehen wieder an ihrem Platz.

Ersetzt werden Namen, Adressen, Telefonnummern, E-Mail-Adressen, Datumsangaben, Bankdaten, Kennzeichen und Nummern wie Steuer-ID oder Versichertennummer. Übersehene Wörter markierst du und ersetzt sie mit einem Klick. Was zu viel ersetzt wurde, lässt du einfach stehen.

Deine Daten bleiben bei dir: Die App arbeitet ohne Internetverbindung, ohne Konto, ohne Werbung und ohne Nutzungsstatistik. Texte und Zuordnungen liegen nur im Arbeitsspeicher und verschwinden beim Schließen.

Bitte beachten: Die Erkennung ist für deutsche Texte gemacht und übersieht manchmal etwas. Prüfe jeden Text, bevor du ihn weitergibst. Texte mit Platzhaltern sind rechtlich meist pseudonymisiert und nicht vollständig anonym. Gescannte PDFs ohne Textebene kann die App nicht lesen.

## Funktionen (einzeln eintragen)

- Erkennt Namen auch in Anreden, Listen, Tabellen und Grußformeln
- Liest PDF, Word, E-Mail und Textdateien
- Mehrere Texte nacheinander, Antworten in beliebiger Reihenfolge
- Kontrollliste mit allen ersetzten Angaben
- Arbeitet vollständig ohne Internet

## Suchbegriffe

Anonymisieren, Pseudonymisieren, Datenschutz, Schwärzen, KI, Schule, Elternbrief

## Datenschutz

Steht im Partner Center unter „Eigenschaften“ direkt als Text, inhaltlich wie `DATENSCHUTZ.md`.

## Website und Support

https://sensiqlabs.de
info@sensiqlabs.de

## Begründung für runFullTrust (auf Englisch, höchstens 500 Zeichen)

Packaged Win32 desktop app (Python, Windows.FullTrustApplication entry point). Such apps cannot run without runFullTrust. It loads native language-model libraries in its own desktop process and shows its UI in a WebView2 window. It replaces personal details in German texts with placeholders, locally in memory. It reads only pasted text and files the user selects. No admin rights, no services or drivers, no system changes, no background activity, no network connections.

## Hinweise für die Prüfer (auf Englisch einfügen)

No account or internet connection is required. How to test: 1. Start the app and wait a few seconds until the note "Sprachmodelle werden geladen" (loading language models) disappears. 2. Paste this text into the first text field: "Sehr geehrte Frau Keller, Ihr Sohn Finn Berger wohnt in der Lindenstraße 14, 72070 Tübingen." 3. Click "Anonymisieren". The field on the right shows the text with placeholders such as <Name_1>. 4. Copy that text into the field "Antwort deiner KI" and click "Zurückübersetzen". The original names appear again. The app processes text locally only; nothing is stored on disk or transmitted. All names above are fictitious.
