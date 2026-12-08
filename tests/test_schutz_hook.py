import json
import subprocess
import sys

import pytest

import schutz_hook
from schutz_hook import entscheide

WIN = r"C:\Users\Admin\Anonymisierer-Schleuse"
NIX = "/home/oli/Anonymisierer-Schleuse"


def call(tool, cwd="C:\\Users\\Admin\\Projekte", basis=WIN, **ti):
    return entscheide({"tool_name": tool, "tool_input": ti, "cwd": cwd}, basis)


@pytest.mark.parametrize("pfad", [
    WIN + r"\PRIVAT_Originale\Zeugnis.pdf",
    WIN + r"\PRIVAT_Zuordnung\zuordnung.json",
    "C:/Users/Admin/Anonymisierer-Schleuse/PRIVAT_Ergebnisse/brief.md",
    WIN,
    WIN + r"\FUER_CLAUDE\..\PRIVAT_Originale\a.pdf",
])
def test_private_pfade_gesperrt(pfad):
    assert call("Read", file_path=pfad)


@pytest.mark.parametrize("pfad", [WIN + r"\FUER_CLAUDE\Dokument_01.txt", WIN + r"\FUER_CLAUDE\Antworten\brief.md",
                                  r"C:\Users\Admin\Projekte\notizen.txt"])
def test_erlaubte_pfade(pfad):
    assert call("Read", file_path=pfad) is None
    assert call("Write", file_path=pfad, content="x") is None


def test_relativer_pfad_aus_schleuse():
    assert call("Read", cwd=WIN, file_path=r"PRIVAT_Originale\a.pdf")
    assert call("Read", cwd=WIN + r"\FUER_CLAUDE", file_path=r"..\Ergebnis.txt")
    assert call("Read", cwd=WIN + r"\FUER_CLAUDE", file_path="Dokument_01.txt") is None


def test_bash_und_powershell():
    assert call("Bash", command="cat ~/Anonymisierer-Schleuse/PRIVAT_Originale/*")
    assert call("Bash", command="ls ~/Anonymisierer-Schleuse/*")
    assert call("PowerShell", command=r"Get-Content $HOME\Anonymisierer-Schleuse\PRIV*\*")
    assert call("Bash", cwd=WIN, command="cat */*")
    assert call("Bash", cwd=WIN + r"\FUER_CLAUDE", command="cat ../*/*")
    assert call("Bash", cwd=WIN + r"\FUER_CLAUDE", command="wc -w Dokument_01.txt") is None
    assert call("Bash", command="cat ~/Anonymisierer-Schleuse/FUER_CLAUDE/Dokument_01.txt") is None
    assert call("Bash", command="git status") is None


def test_suche_ueber_schleuse_gesperrt():
    assert call("Grep", cwd=r"C:\Users\Admin", pattern="Beispiel")
    assert call("Glob", pattern="**/*.pdf", path="C:\\")
    assert call("Grep", pattern="x", path=WIN + r"\FUER_CLAUDE") is None
    assert call("Grep", pattern="x", path=r"C:\Users\Admin\Projekte") is None


def test_mcp_werkzeug_mit_pfad_in_tiefer_struktur():
    assert call("mcp__filesystem__read_file", args={"files": [WIN + r"\PRIVAT_Originale\a.pdf"]})


def test_linux_pfade():
    assert call("Read", cwd="/home/oli", basis=NIX, file_path="Anonymisierer-Schleuse/PRIVAT_Originale/a.txt")
    assert call("Read", cwd="/home/oli", basis=NIX, file_path=NIX + "/FUER_CLAUDE/a.txt") is None


def test_skript_gibt_deny_json(tmp_path, monkeypatch):
    cfg = tmp_path / "schleuse_config.json"
    cfg.write_text(json.dumps({"basis": WIN}))
    monkeypatch.setattr(schutz_hook, "CONFIG", cfg)
    eingabe = {"tool_name": "Read", "cwd": "C:\\", "tool_input": {"file_path": WIN + r"\PRIVAT_Originale\ä.pdf"}}
    monkeypatch.setattr(sys, "stdin", type("S", (), {"buffer": __import__("io").BytesIO(json.dumps(eingabe).encode())})())
    out = []
    monkeypatch.setattr("builtins.print", lambda s: out.append(s))
    assert schutz_hook.main() == 0
    d = json.loads(out[0])["hookSpecificOutput"]
    assert d["permissionDecision"] == "deny"


def test_ohne_config_alles_erlaubt(tmp_path):
    r = subprocess.run([sys.executable, schutz_hook.__file__], input=b'{"tool_name":"Read","tool_input":{}}',
                       capture_output=True, env={"PATH": ""}, cwd=tmp_path)
    assert r.returncode == 0


def test_dateiinhalt_ist_kein_zugriff():
    assert call("Write", file_path=r"C:\Users\Admin\Projekte\README.md", content="Ordner PRIVAT_Ergebnisse") is None
    assert call("Edit", file_path=r"C:\Users\Admin\Projekte\a.md", old_string="x", new_string="PRIVAT_Originale") is None
    assert call("Write", file_path=WIN + r"\PRIVAT_Originale\a.txt", content="x")
