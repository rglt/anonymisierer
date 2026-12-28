# PyInstaller-Bauplan für die App-Version (wird von .github/workflows/store.yml benutzt).
# Ergebnis: dist/Anonymisierer/Anonymisierer.exe samt Python, Paketen und beiden Sprachmodellen.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).parent
datas, binaries, hiddenimports = [(str(ROOT / "vornamen.txt"), "."), (str(ROOT / "LICENSE"), ".")], [], []
for paket in ("de_core_news_sm", "de_core_news_lg", "spacy", "thinc", "presidio_analyzer", "prompt_anonymizer",
              "spacy_legacy", "spacy_loggers", "srsly", "blis", "cymem", "preshed", "murmurhash", "confection"):
    d, b, h = collect_all(paket, filter_submodules=lambda n: ".tests" not in n, exclude_datas=["**/tests/**"])
    datas += d; binaries += b; hiddenimports += h
for paket in ("tldextract", "phonenumbers", "docx"):
    datas += collect_data_files(paket)
hiddenimports += collect_submodules("phonenumbers")
for paket in ("de_core_news_sm", "de_core_news_lg", "spacy", "thinc", "spacy-legacy", "spacy-loggers", "catalogue"):
    datas += copy_metadata(paket)

a = Analysis([str(ROOT / "app.py")], pathex=[str(ROOT)], datas=datas, binaries=binaries, hiddenimports=hiddenimports,
             excludes=["tkinter", "matplotlib", "IPython", "pytest", "torch", "tensorflow", "transformers", "PIL", "pip", "setuptools"])
# Ausgepackte Word-Vorlage (enthält "[Content_Types].xml", in MSIX-Paketen verboten) und Quelltexte weglassen
a.datas = [d for d in a.datas if "default-docx-template" not in d[0] and not d[0].endswith((".pyx", ".pxd", ".cpp", ".c", ".hh", ".h"))]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Anonymisierer", console=False,
          icon=str(ROOT / "store" / "app.ico"), manifest=str(ROOT / "store" / "app.exe.manifest"))
coll = COLLECT(exe, a.binaries, a.datas, name="Anonymisierer")
