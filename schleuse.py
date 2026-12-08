#!/usr/bin/env python3
"""Schleuse: Ordner, deren Dokumente Claude nur anonymisiert sieht.

Aufbau (Standard: %USERPROFILE%\\Anonymisierer-Schleuse, bewusst NICHT in OneDrive):

  PRIVAT_Originale\\      echte Dokumente hier ablegen (.pdf, .docx, .txt)
  PRIVAT_Ergebnisse\\     Claudes Antworten mit echten Namen
  PRIVAT_Zuordnung\\      zuordnung.json (Platzhalter -> echte Daten)
  FUER_CLAUDE\\           NUR diesen Ordner für Claude freigeben
  FUER_CLAUDE\\Antworten\\  hier speichert Claude seine Ergebnisse

Solange das Programm läuft, wird jedes Dokument in PRIVAT_Originale
anonymisiert nach FUER_CLAUDE kopiert (Dateiname neutral: Dokument_01.txt),
und jede Datei in FUER_CLAUDE\\Antworten mit echten Daten nach
PRIVAT_Ergebnisse zurückübersetzt. Alle Dokumente teilen eine Zuordnung:
dieselbe Person hat in jedem Dokument denselben Platzhalter.

Nutzung:
  python schleuse.py                   Ordner anlegen und überwachen
  python schleuse.py --einmal          nur einen Durchlauf
  python schleuse.py aufnehmen PFAD    Datei/Ordner einschleusen (Ausgabe ohne Originalnamen)
  python schleuse.py hook-einrichten   Schutz-Hook in Claude Code eintragen
  python schleuse.py aufraeumen        Zuordnung und anonyme Kopien löschen
"""
import argparse, io, json, os, re, shutil, sys, time
from pathlib import Path

HIER = Path(__file__).resolve().parent
# Gemeinsam mit dem Schutz-Hook und dem Claude-Plugin (plugin/), daher im Benutzerordner
CONFIG = Path.home() / ".anonymisierer" / "schleuse.json"
HOOK = HIER / "plugin" / "hooks" / "schutz_hook.py"
STANDARD_BASIS = Path.home() / "Anonymisierer-Schleuse"

ORIGINALE = "PRIVAT_Originale"
ERGEBNISSE = "PRIVAT_Ergebnisse"
ZUORDNUNG = "PRIVAT_Zuordnung"
FUER_CLAUDE = "FUER_CLAUDE"
ANTWORTEN = "Antworten"

EINGABE = (".pdf", ".docx", ".txt", ".md", ".eml")
ANTWORT = (".txt", ".md", ".csv", ".html", ".json", ".docx")
PH = re.compile(r"<([A-Za-z][A-Za-z_]*)_(\d+)>")


def ordner(basis):
    basis = Path(basis)
    return {
        "originale": basis / ORIGINALE,
        "ergebnisse": basis / ERGEBNISSE,
        "zuordnung": basis / ZUORDNUNG,
        "claude": basis / FUER_CLAUDE,
        "antworten": basis / FUER_CLAUDE / ANTWORTEN,
    }


def einrichten(basis):
    for p in ordner(basis).values():
        p.mkdir(parents=True, exist_ok=True)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps({"basis": str(Path(basis).resolve()), "programm": str(HIER),
                                  "python": str(Path(sys.executable).resolve())}, ensure_ascii=False, indent=2),
                      encoding="utf-8")


def _grenze(wert):
    return re.compile(r"(?<![\wäöüß<])" + re.escape(wert) + r"(?![\wäöüß>])")


class Zuordnung:
    """Gemeinsame Zuordnung aller Dokumente der Schleuse (enthält echte Daten!)."""

    def __init__(self, pfad):
        self.pfad = Path(pfad)
        daten = json.loads(self.pfad.read_text(encoding="utf-8")) if self.pfad.exists() else {}
        self.platzhalter = daten.get("platzhalter", {})
        self.dokumente = daten.get("dokumente", {})

    def speichern(self):
        tmp = self.pfad.with_suffix(".tmp")
        tmp.write_text(json.dumps({"platzhalter": self.platzhalter, "dokumente": self.dokumente},
                                  ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.pfad)

    def _neuer_platzhalter(self, label):
        n = max((int(m.group(2)) for m in map(PH.fullmatch, self.platzhalter) if m and m.group(1) == label), default=0)
        return f"<{label}_{n + 1}>"

    def einbauen(self, text, lokal):
        """Platzhalter eines Dokuments auf die gemeinsame Zuordnung umstellen.

        Zusätzlich werden bereits bekannte echte Werte ersetzt, auch wenn die
        Erkennung sie in diesem Dokument übersehen hat.
        """
        wert_zu_ph = {}
        for k, v in self.platzhalter.items():
            wert_zu_ph.setdefault(v, k)
        umbenennen = {}
        for ph, orig in lokal.items():
            if orig not in wert_zu_ph:
                m = PH.fullmatch(ph)
                neu = self._neuer_platzhalter(m.group(1) if m else "Daten")
                self.platzhalter[neu] = orig
                wert_zu_ph[orig] = neu
            umbenennen[ph] = wert_zu_ph[orig]
        if umbenennen:
            rx = re.compile("|".join(re.escape(k) for k in sorted(umbenennen, key=len, reverse=True)))
            text = rx.sub(lambda m: umbenennen[m.group(0)], text)
        for wert in sorted(wert_zu_ph, key=len, reverse=True):
            if len(wert) >= 3:
                text = _grenze(wert).sub(lambda m, ph=wert_zu_ph[wert]: ph, text)
        return text

    def dokname(self, originalname):
        for k, v in self.dokumente.items():
            if v == originalname:
                return k
        name = f"Dokument_{len(self.dokumente) + 1:02d}"
        self.dokumente[name] = originalname
        return name


def zurueck(text, platzhalter):
    from anon import deanonymize
    return deanonymize(text, platzhalter)


def _docx_zurueck(data, platzhalter):
    import docx
    d = docx.Document(io.BytesIO(data))

    def absaetze(container):
        yield from container.paragraphs
        for t in getattr(container, "tables", []):
            for row in t.rows:
                for c in row.cells:
                    yield from absaetze(c)

    alle = list(absaetze(d))
    for s in d.sections:
        alle += list(absaetze(s.header)) + list(absaetze(s.footer))
    for p in alle:
        if "<" not in p.text:
            continue
        for r in p.runs:
            r.text = zurueck(r.text, platzhalter)
        if p.runs and any(ph in p.text for ph in platzhalter):
            # Platzhalter über mehrere Formatierungsabschnitte verteilt
            p.runs[0].text = zurueck(p.text, platzhalter)
            for r in p.runs[1:]:
                r.text = ""
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


def anonymisiere_datei(src, basis, zuordnung, anon_fn):
    from files import extract_text
    text = extract_text(src.name, src.read_bytes())
    out, lokal = anon_fn(text)
    out = zuordnung.einbauen(out, lokal)
    ziel = ordner(basis)["claude"] / f"{zuordnung.dokname(src.name)}.txt"
    zuordnung.speichern()  # erst Zuordnung sichern, dann Kopie freigeben
    ziel.write_text(out, encoding="utf-8")
    return ziel, len(lokal)


def zurueck_datei(src, basis, zuordnung):
    ziel = ordner(basis)["ergebnisse"] / src.name
    if src.suffix.lower() == ".docx":
        ziel.write_bytes(_docx_zurueck(src.read_bytes(), zuordnung.platzhalter))
    else:
        ziel.write_text(zurueck(src.read_text(encoding="utf-8", errors="replace"), zuordnung.platzhalter), encoding="utf-8")
    return ziel


def _dateien(pfad, endungen):
    if not pfad.is_dir():
        return []
    return sorted(f for f in pfad.iterdir()
                  if f.is_file() and f.suffix.lower() in endungen and not f.name.startswith(("~$", ".")))


def durchlauf(basis, anon_fn, stand, ruhezeit=1.0, ausgabe=print, neutral=False):
    """Ein Durchgang über beide Richtungen. stand merkt sich bearbeitete Dateien.

    neutral=True nennt keine Originalnamen (für Ausgaben, die Claude liest).
    """
    o = ordner(basis)
    zuordnung = Zuordnung(o["zuordnung"] / "zuordnung.json")
    jetzt = time.time()
    for f in _dateien(o["originale"], EINGABE):
        mt = f.stat().st_mtime
        if stand.get(f) == mt or jetzt - mt < ruhezeit:
            continue
        stand[f] = mt
        try:
            ziel, n = anonymisiere_datei(f, basis, zuordnung, anon_fn)
            quelle = "Original" if neutral else f.name
            ausgabe(f"anonymisiert: {quelle} -> {FUER_CLAUDE}/{ziel.name} ({n} Ersetzungen)")
        except Exception as e:
            ausgabe(f"FEHLER bei {'einem Original' if neutral else f.name}: {type(e).__name__}"
                    + ("" if neutral else f": {e}"))
    for f in _dateien(o["antworten"], ANTWORT):
        mt = f.stat().st_mtime
        if stand.get(f) == mt or jetzt - mt < ruhezeit:
            continue
        stand[f] = mt
        try:
            zurueck_datei(f, basis, zuordnung)
            ausgabe(f"zurückübersetzt: {ANTWORTEN}/{f.name} -> {ERGEBNISSE}/{f.name}")
        except Exception as e:
            ausgabe(f"FEHLER bei {f.name}: {e}")


def aufnehmen(pfad, basis):
    """Datei oder Ordner (ohne Unterordner) nach PRIVAT_Originale kopieren.

    Gibt die Zahl der kopierten Dateien zurück. Eine gleichnamige, aber andere
    Datei wird nicht überschrieben, sondern bekommt eine Nummer.
    """
    pfad = Path(pfad)
    dateien = _dateien(pfad, EINGABE) if pfad.is_dir() else [pfad]
    ziel_ordner = ordner(basis)["originale"]
    n = 0
    for f in dateien:
        if f.suffix.lower() not in EINGABE or not f.is_file():
            continue
        ziel, i = ziel_ordner / f.name, 1
        while ziel.exists() and ziel.read_bytes() != f.read_bytes():
            i += 1
            ziel = ziel_ordner / f"{f.stem}_{i}{f.suffix}"
        if not ziel.exists():
            shutil.copy2(f, ziel)
            os.utime(ziel)  # als neu markieren, damit der Durchlauf sie bearbeitet
        n += 1
    return n


def hook_eintrag():
    py = Path(sys.executable).resolve()
    return {"type": "command", "command": py.as_posix(), "args": [HOOK.as_posix()],
            "onFailure": "block", "timeout": 10}


def hook_einrichten(settings=None):
    settings = Path(settings or Path.home() / ".claude" / "settings.json")
    daten = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
    if settings.exists():
        shutil.copy(settings, settings.with_suffix(".json.bak"))
    gruppen = daten.setdefault("hooks", {}).setdefault("PreToolUse", [])
    gruppen[:] = [g for g in gruppen if not any("schutz_hook.py" in " ".join(h.get("args", [])) + h.get("command", "")
                                              for h in g.get("hooks", []))]
    gruppen.append({"matcher": "*", "hooks": [hook_eintrag()]})
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")
    return settings


def aufraeumen(basis):
    o = ordner(basis)
    for f in _dateien(o["claude"], (".txt",)):
        f.unlink()
    z = o["zuordnung"] / "zuordnung.json"
    if z.exists():
        z.unlink()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("befehl", nargs="?", default="ueberwachen", choices=["ueberwachen", "aufnehmen", "hook-einrichten", "aufraeumen"])
    ap.add_argument("pfad", nargs="?", help="bei 'aufnehmen': Datei oder Ordner")
    ap.add_argument("--basis", help=f"Schleusen-Ordner (Standard: {STANDARD_BASIS})")
    ap.add_argument("--einmal", action="store_true", help="nur einen Durchlauf, dann beenden")
    a = ap.parse_args()
    if a.basis:
        basis = Path(a.basis)
    elif CONFIG.exists():
        basis = Path(json.loads(CONFIG.read_text(encoding="utf-8"))["basis"])
    else:
        basis = STANDARD_BASIS
    einrichten(basis)

    if a.befehl == "hook-einrichten":
        print(f"Schutz-Hook eingetragen in {hook_einrichten()} (Sicherung: settings.json.bak).")
        print("Claude Code neu starten, damit er wirkt.")
        return
    if a.befehl == "aufnehmen":
        if not a.pfad or not Path(a.pfad).exists():
            sys.exit("Datei oder Ordner nicht gefunden.")
        if not aufnehmen(a.pfad, basis):
            sys.exit("Keine passenden Dateien (.pdf, .docx, .txt, .md, .eml) gefunden.")
        from anon import anonymize
        durchlauf(basis, anonymize, {}, ruhezeit=0, neutral=True)
        print(f"Anonyme Kopien liegen in: {basis / FUER_CLAUDE}")
        return
    if a.befehl == "aufraeumen":
        if input("Zuordnung und anonyme Kopien wirklich löschen? Danach lassen sich alte Antworten "
                 "nicht mehr zurückübersetzen. (ja/nein) ").strip().lower() == "ja":
            aufraeumen(basis)
            print("Gelöscht. Originale und Ergebnisse sind unverändert.")
        return

    if "onedrive" in str(basis).lower():
        print("WARNUNG: Der Schleusen-Ordner liegt in OneDrive. Zuordnung und Originale werden dann "
              "in die Cloud synchronisiert. Besser einen Ordner außerhalb wählen (--basis).")
    from anon import anonymize
    print(f"Schleuse: {basis}")
    print(f"  Originale hier ablegen:      {basis / ORIGINALE}")
    print(f"  NUR diesen Ordner an Claude: {basis / FUER_CLAUDE}")
    print(f"  Ergebnisse mit echten Daten: {basis / ERGEBNISSE}")
    print("Überwachung läuft. Fenster schließen oder Strg+C beendet sie.\n")
    stand = {}
    while True:
        durchlauf(basis, anonymize, stand, ruhezeit=0 if a.einmal else 1.0)
        if a.einmal:
            return
        try:
            time.sleep(2)
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
