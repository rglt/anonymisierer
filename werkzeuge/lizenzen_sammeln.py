#!/usr/bin/env python3
"""Sammelt die Lizenztexte aller mitgelieferten Bibliotheken in LIZENZEN-DRITTER.txt.

Läuft beim Bau der App in derselben Umgebung wie PyInstaller:  python werkzeuge/lizenzen_sammeln.py
Bricht ab, wenn zu einer Bibliothek kein Lizenztext gefunden wird.
"""
import re, sys, sysconfig
from importlib.metadata import distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# nur zum Bauen und Testen da, nicht in der App enthalten
NUR_WERKZEUG = {"altgraph", "pefile", "pip", "setuptools", "wheel", "pytest", "iniconfig", "pluggy", "pyinstaller-hooks-contrib",
                "pywin32-ctypes", "python-docx", "faker", "tzdata", "cairosvg", "cairocffi", "cssselect2", "tinycss2", "webencodings", "defusedxml", "pillow"}
LIZENZDATEI = re.compile(r"(?i)(^|/)(licen[sc]e|copying|notice|authors)[^/]*$|licenses/")
# Pakete, die keinen Text beilegen: Lizenz laut Paketangabe, Text hier ergänzt
MIT = """Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation
files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify,
merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished
to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE
FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE."""


def main():
    teile, fehlt = [], []
    python = next((p for p in (Path(sys.base_prefix) / "LICENSE.txt", Path(sysconfig.get_path("stdlib")) / "LICENSE.txt") if p.is_file()), None)
    if python:
        teile.append(("Python " + sys.version.split()[0], python.read_text(encoding="utf-8", errors="replace")))
    else:
        fehlt.append("Python")
    for d in sorted(distributions(), key=lambda d: d.metadata["Name"].lower()):
        name = d.metadata["Name"]
        if re.sub(r"[-_.]+", "-", name).lower() in NUR_WERKZEUG:
            continue
        texte = []
        for f in d.files or []:
            pfad = str(f).replace("\\", "/")
            if LIZENZDATEI.search(pfad) and not pfad.endswith((".py", ".pyc", ".pyi")) and Path(d.locate_file(f)).is_file():
                t = Path(d.locate_file(f)).read_text(encoding="utf-8", errors="replace").strip()
                if t and t not in texte:
                    texte.append(t)
        kennung = d.metadata.get("License-Expression") or d.metadata.get("License") or ", ".join(
            c.split("::")[-1].strip() for c in d.metadata.get_all("Classifier") or [] if c.startswith("License"))
        if not texte and re.match(r"(?i)MIT\b", kennung or ""):
            texte = [f"Copyright (c) {d.metadata.get('Author') or d.metadata.get('Author-email') or name}\n\n{MIT}"]
        if not texte:
            fehlt.append(f"{name} ({kennung.splitlines()[0][:60] if kennung else 'keine Angabe'})")
        teile.append((f"{name} {d.version}" + (f"  [{kennung.splitlines()[0][:80]}]" if kennung else ""), "\n\n".join(texte)))
    for datei in ("LICENSE", "LICENSES_SOURCES"):
        f = ROOT / "modell" / datei
        if f.is_file():
            teile.append((f"Sprachmodell de_core_news_lg, von SensIQLabs verkleinert ({datei})", f.read_text(encoding="utf-8", errors="replace")))
    teile.append(("Schriften Red Hat Display und Red Hat Text  [OFL-1.1]", (ROOT / "SCHRIFT-LIZENZ.txt").read_text(encoding="utf-8")))
    if fehlt:
        raise SystemExit("Kein Lizenztext gefunden für: " + ", ".join(fehlt))
    strich = "=" * 100
    kopf = ("Der Anonymisierer enthält Bibliotheken und Sprachmodelle anderer Anbieter. Für sie gelten die folgenden Lizenzen.\n"
            "This product includes third-party libraries and language models under the following licenses.\n\nEnthalten sind:\n"
            + "\n".join("  " + t for t, _ in teile))
    ziel = ROOT / "LIZENZEN-DRITTER.txt"
    ziel.write_text(kopf + "".join(f"\n\n{strich}\n{t}\n{strich}\n\n{text}" for t, text in teile) + "\n", encoding="utf-8")
    print(f"{ziel}: {len(teile)} Einträge, {ziel.stat().st_size / 1000:.0f} kB")


if __name__ == "__main__":
    main()
