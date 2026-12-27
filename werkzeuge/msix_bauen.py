#!/usr/bin/env python3
"""Packt dist/Anonymisierer (aus PyInstaller) zu dist/Anonymisierer.msix für den Microsoft Store.

Läuft nur unter Windows mit Windows SDK (im GitHub-Ablauf "Store-Paket" vorhanden).
Die Paket-Identität kommt aus store/identitaet.json. Eine Signatur ist nicht nötig:
Microsoft signiert das Paket nach der Prüfung selbst.

  python werkzeuge/msix_bauen.py           Paket für den Store
  python werkzeuge/msix_bauen.py --test    gleiches Paket mit Test-Identität (dist/Anonymisierer-Test.msix)
"""
import json, re, shutil, subprocess, sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
APP, STORE = ROOT / "dist" / "Anonymisierer", ROOT / "store"
TEST = {"Name": "Anonymisierer.Test", "Publisher": "CN=Anonymisierer-Test", "PublisherDisplayName": "Test", "AppName": "Anonymisierer"}


def version():
    v = re.search(r'^VERSION = "(\d+)\.(\d+)\.(\d+)"', (ROOT / "dienst.py").read_text(encoding="utf-8"), re.M)
    teile = [int(t) for t in v.groups()]
    if not 1 <= teile[0] <= 65535 or max(teile) > 65535:
        raise SystemExit("Der Store verlangt eine Version ab 1.0.0.")
    return "{}.{}.{}.0".format(*teile)  # die vierte Stelle gehört dem Store


def identitaet():
    return json.loads((STORE / "identitaet.json").read_text(encoding="utf-8"))


def ausgefuellt(ident):
    return not any("HIER" in ident[k] for k in ("Name", "Publisher", "PublisherDisplayName"))


def pruefe_identitaet(ident):
    if not re.fullmatch(r"[A-Za-z0-9.-]{3,50}", ident["Name"]):
        raise SystemExit(f"store/identitaet.json: 'Name' ist ungültig: {ident['Name']}")
    if not ident["Publisher"].startswith("CN="):
        raise SystemExit("store/identitaet.json: 'Publisher' muss mit CN= beginnen.")


def manifest(ident):
    text = (STORE / "AppxManifest.xml").read_text(encoding="utf-8")
    werte = {**ident, "Version": version()}
    return re.sub(r"\{(\w+)\}", lambda m: escape(werte[m.group(1)], {'"': "&quot;"}), text)


def sdk(name):
    kits = Path(r"C:\Program Files (x86)\Windows Kits\10\bin").glob(f"10.*/x64/{name}")
    try:
        return str(max(kits, key=lambda p: [int(t) for t in p.parts[-3].split(".")]))
    except ValueError:
        raise SystemExit(f"{name} nicht gefunden. Bitte das Windows SDK installieren.")


def main():
    test = "--test" in sys.argv
    ident = TEST if test else identitaet()
    pruefe_identitaet(ident)
    if not test and not ausgefuellt(ident):
        raise SystemExit("store/identitaet.json ist noch nicht ausgefüllt (siehe store/ANLEITUNG.md).")
    if not (APP / "Anonymisierer.exe").exists():
        raise SystemExit("Erst 'pyinstaller store/anonymisierer.spec' ausführen.")
    (APP / "AppxManifest.xml").write_text(manifest(ident), encoding="utf-8")
    shutil.copytree(STORE / "Assets", APP / "Assets", dirs_exist_ok=True)
    # Ressourcenverzeichnis: Windows wählt damit je nach Bildschirm das passende Symbol
    pri = ROOT / "build" / "priconfig.xml"
    pri.parent.mkdir(exist_ok=True)
    (APP / "resources.pri").unlink(missing_ok=True)
    symbole = ROOT / "build" / "pri"
    shutil.rmtree(symbole, ignore_errors=True)
    shutil.copytree(STORE / "Assets", symbole / "Assets")
    subprocess.run([sdk("makepri.exe"), "createconfig", "/cf", str(pri), "/dq", "de-DE", "/o"], check=True)
    # nicht nach Skalierung aufteilen, sonst fehlen Größen im Einzelpaket
    pri.write_text(re.sub(r"(?s)<packaging>.*?</packaging>", "", pri.read_text(encoding="utf-8-sig")), encoding="utf-8")
    subprocess.run([sdk("makepri.exe"), "new", "/pr", str(symbole), "/cf", str(pri), "/in", ident["Name"],
                    "/of", str(APP / "resources.pri"), "/o"], check=True)
    ziel = ROOT / "dist" / ("Anonymisierer-Test.msix" if test else "Anonymisierer.msix")
    lauf = subprocess.run([sdk("makeappx.exe"), "pack", "/d", str(APP), "/p", str(ziel), "/o", "/h", "SHA256"],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if lauf.returncode:
        raise SystemExit("makeappx ist gescheitert:\n" + "\n".join(lauf.stdout.splitlines()[-15:]))
    print(f"{ziel}  ({ziel.stat().st_size / 1e6:.0f} MB, Version {version()})")


if __name__ == "__main__":
    main()
