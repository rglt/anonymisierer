# PyInstaller-Bauplan für die App-Version (wird von .github/workflows/store.yml benutzt).
# Vorher: python werkzeuge/modell_verkleinern.py  (baut die kleine Fassung des großen Sprachmodells in modell/)
# Ergebnis: dist/Anonymisierer/Anonymisierer.exe samt Python, Paketen und beiden Sprachmodellen.
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).parent
datas, binaries, hiddenimports = [(str(ROOT / "vornamen.txt"), "."), (str(ROOT / "LICENSE"), ".")], [], []
if not (ROOT / "modell" / "config.cfg").is_file():
    raise SystemExit("Der Ordner modell/ fehlt. Erst 'python werkzeuge/modell_verkleinern.py' ausführen.")
if not (ROOT / "LIZENZEN-DRITTER.txt").is_file():
    raise SystemExit("LIZENZEN-DRITTER.txt fehlt. Erst 'python werkzeuge/lizenzen_sammeln.py' ausführen.")
datas.append((str(ROOT / "LIZENZEN-DRITTER.txt"), "."))
datas += [(str(f), str(f.parent.relative_to(ROOT))) for f in (ROOT / "modell").rglob("*") if f.is_file()]
for paket in ("de_core_news_sm", "spacy", "thinc", "presidio_analyzer", "prompt_anonymizer",
              "spacy_legacy", "spacy_loggers", "srsly", "blis", "cymem", "preshed", "murmurhash", "confection"):
    d, b, h = collect_all(paket, filter_submodules=lambda n: ".tests" not in n, exclude_datas=["**/tests/**"])
    datas += d; binaries += b; hiddenimports += h
datas += collect_data_files("tldextract")
# Telefonnummern: nur die Nummernregeln, nicht die Verzeichnisse mit Orten, Anbietern und Zeitzonen (20 MB, ungenutzt)
hiddenimports += collect_submodules("phonenumbers", filter=lambda n: n.split(".")[1:2] not in (["geodata"], ["carrierdata"], ["tzdata"]))
if sys.platform == "win32":  # Kauf über den Microsoft Store, wird erst beim Start des Fensters geladen
    hiddenimports += ["winrt.runtime.interop", "winrt.windows.foundation", "winrt.windows.foundation.collections", "winrt.windows.services.store"]
for paket in ("de_core_news_sm", "spacy", "thinc", "spacy-legacy", "spacy-loggers", "catalogue"):
    datas += copy_metadata(paket)

a = Analysis([str(ROOT / "app.py")], pathex=[str(ROOT)], datas=datas, binaries=binaries, hiddenimports=hiddenimports,
             excludes=["tkinter", "matplotlib", "IPython", "pytest", "torch", "tensorflow", "transformers", "PIL", "pip", "setuptools",
                       "docx", "faker", "phonenumbers.geodata", "phonenumbers.carrierdata", "phonenumbers.tzdata", "numpy.f2py",
                       "spacy.tests", "thinc.tests"])
a.datas = [d for d in a.datas if not d[0].endswith((".pyx", ".pxd", ".cpp", ".c", ".hh", ".h"))]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Anonymisierer", console=False,
          icon=str(ROOT / "store" / "app.ico"), manifest=str(ROOT / "store" / "app.exe.manifest"))
coll = COLLECT(exe, a.binaries, a.datas, name="Anonymisierer")
