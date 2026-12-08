#!/usr/bin/env python3
"""Startet schleuse.py aus der lokalen Installation des Anonymisierers.

Wird von den Plugin-Befehlen aufgerufen. Läuft mit jedem Python 3 (nur
Standardbibliothek); die Anonymisierung selbst läuft in der venv des
Anonymisierers, die schleuse.bat beim ersten Start in
%USERPROFILE%\\.anonymisierer\\schleuse.json einträgt.
"""
import json, subprocess, sys
from pathlib import Path

CONFIG = Path.home() / ".anonymisierer" / "schleuse.json"


def befehl(args, config=CONFIG):
    if not config.exists():
        return None
    c = json.loads(config.read_text(encoding="utf-8"))
    return [c["python"], str(Path(c["programm"]) / "schleuse.py"), *args]


def main(argv):
    cmd = befehl(argv)
    if cmd is None:
        print("Die Schleuse ist noch nicht eingerichtet: bitte einmal schleuse.bat im Ordner des "
              "Anonymisierers per Doppelklick starten.")
        return 1
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
