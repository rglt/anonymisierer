#!/usr/bin/env python3
"""Baut dist/Anonymisierer.zip zum Weitergeben an Kolleginnen und Kollegen.

Inhalt: Programmdateien, start.bat und eine einseitige Anleitung (Word).
Aufruf:  python werkzeuge/paket_bauen.py
"""
import io
import zipfile
from pathlib import Path

import docx
from docx.shared import Pt, Cm

ROOT = Path(__file__).resolve().parent.parent
DATEIEN = ["start.bat", "uninstall.bat", "anon.py", "files.py", "word.py", "kompakt.py", "kauf.py", "dienst.py", "gui.py", "schrift.py", "SCHRIFT-LIZENZ.txt", "vornamen.txt", "requirements.txt"]

# Mit beigelegtem kleinem Sprachmodell (Ordner modell/) lädt der erste Start nur Python und die Pakete
DOWNLOAD = 100 if (ROOT / "modell" / "config.cfg").is_file() else 600

ANLEITUNG = [
    ("h", "Anonymisierer – Kurzanleitung"),
    ("p", "Das Programm ersetzt in Briefen, E-Mails und Dokumenten Namen, Adressen, Telefonnummern, "
          "E-Mail-Adressen, Geburtsdaten und Bankdaten durch Platzhalter wie <Name_1>. Den anonymen Text "
          "kannst du deiner KI geben. Deren Antwort setzt das Programm danach wieder mit den "
          "echten Namen zusammen. Alles läuft nur auf deinem Rechner, echte Daten verlassen ihn nicht."),
    ("h2", "Einmalige Einrichtung"),
    ("n", "ZIP-Datei mit Rechtsklick → „Alle extrahieren …“ entpacken, z. B. in „Dokumente“."),
    ("n", "Im entpackten Ordner auf start.bat doppelklicken."),
    ("n", "Zeigt Windows „Der Computer wurde durch Windows geschützt“: auf „Weitere Informationen“ "
          "und dann „Trotzdem ausführen“ klicken."),
    ("n", f"Beim ersten Start richtet sich das Programm selbst ein (Internet nötig, etwa {DOWNLOAD} MB, "
          "5 bis 10 Minuten). Das schwarze Fenster dabei nicht schließen. Adminrechte sind nicht nötig."),
    ("h2", "Benutzen"),
    ("n", "start.bat doppelklicken. Der Browser öffnet sich mit dem Anonymisierer."),
    ("n", "Links den Originaltext einfügen oder mit „Datei wählen“ ein PDF, Word-Dokument oder eine E-Mail laden, "
          "dann „Anonymisieren“ klicken."),
    ("n", "Den anonymen Text rechts durchlesen: Steht noch ein Name im Klartext? Markieren und "
          "„Markiertes ersetzen“ klicken. Danach „Kopieren“ und in die KI einfügen."),
    ("n", "Links in der Leiste auf „Zurück“ klicken, die Antwort der KI einfügen und „Zurückübersetzen“ klicken. Rechts steht der fertige "
          "Text mit den echten Namen."),
    ("n", "Zum Beenden das schwarze Fenster schließen. Dabei wird die Zuordnung der Namen gelöscht."),
    ("h2", "Wieder entfernen"),
    ("n", "Das schwarze Anonymisierer-Fenster schließen."),
    ("n", "Im Programmordner auf uninstall.bat doppelklicken und mit J bestätigen. Entfernt werden das "
          "eigene Python, die Programmpakete und die Sprachmodelle (zusammen etwa 1 GB). Deine Dokumente "
          "bleiben unberührt."),
    ("n", "Zum Schluss den Programmordner selbst in den Papierkorb ziehen."),
    ("h2", "Gut zu wissen"),
    ("b", "Das Programm findet die allermeisten, aber nicht garantiert alle Namen. Ein kurzer Blick vor dem "
          "Weitergeben ist Pflicht."),
    ("b", "Schulnamen, Beträge und manche Ortsnamen ohne Postleitzahl bleiben stehen."),
    ("b", "Der Platzhalter-Text funktioniert nur, solange das Fenster offen ist. Nach dem Schließen lässt "
          "sich eine KI-Antwort nicht mehr zurückübersetzen."),
    ("b", "Bei einer Fehlermeldung im schwarzen Fenster: abfotografieren und an die Person schicken, "
          "von der du das Programm bekommen hast."),
]


def anleitung_docx() -> bytes:
    d = docx.Document()
    for s in d.sections:
        s.top_margin = s.bottom_margin = Cm(1.8)
        s.left_margin = s.right_margin = Cm(2.0)
    d.styles["Normal"].font.size = Pt(10.5)
    nr = 0
    for art, text in ANLEITUNG:
        if art == "h":
            d.add_heading(text, level=1)
        elif art == "h2":
            d.add_heading(text, level=2)
            nr = 0  # Nummerierung je Abschnitt neu beginnen
        elif art == "n":
            nr += 1
            p = d.add_paragraph(f"{nr}.\t{text}")
            p.paragraph_format.left_indent = Cm(0.75)
            p.paragraph_format.first_line_indent = Cm(-0.75)
            p.paragraph_format.tab_stops.add_tab_stop(Cm(0.75))
        elif art == "b":
            d.add_paragraph(text, style="List Bullet")
        else:
            d.add_paragraph(text)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def main():
    ziel = ROOT / "dist" / "Anonymisierer.zip"
    ziel.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(ziel, "w", zipfile.ZIP_DEFLATED) as z:
        for f in DATEIEN:
            z.write(ROOT / f, f"Anonymisierer/{f}")
        z.write(ROOT / "LICENSE", "Anonymisierer/LIZENZ.txt")
        # Kleine Fassung des Sprachmodells beilegen, falls gebaut (werkzeuge/modell_verkleinern.py): spart den Download von 550 MB
        for f in sorted((ROOT / "modell").rglob("*")):
            if f.is_file():
                z.write(f, "Anonymisierer/" + f.relative_to(ROOT).as_posix())
        z.writestr("Anonymisierer/Anleitung.docx", anleitung_docx())
    print(ziel)


if __name__ == "__main__":
    main()
