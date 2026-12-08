"""Weiterleitung für ältere Hook-Einträge; der Schutz-Hook liegt jetzt in plugin/hooks/."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent / "plugin" / "hooks" / "schutz_hook.py"), run_name="__main__")
