"""Aufbau des Claude-Plugins und Einschleusen per Befehl."""
import json
from pathlib import Path

import schleuse
import schleuse_cmd
from test_schleuse import fake_anon

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugin"


def test_manifeste_gueltig_und_verweise_stimmen():
    plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    markt = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert markt["plugins"][0]["name"] == plugin["name"] == "schleuse"
    assert (ROOT / markt["plugins"][0]["source"]).resolve() == PLUGIN
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    h = hooks["hooks"]["PreToolUse"][0]["hooks"][0]
    skript = h["args"][-1].replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN))
    assert Path(skript).exists()
    assert not (PLUGIN / "bin").exists()  # sonst verweigern claude.ai und Cowork die Installation


def test_befehle_verweisen_auf_vorhandenes_skript():
    for md in (PLUGIN / "commands").glob("*.md"):
        text = md.read_text(encoding="utf-8")
        assert text.startswith("---\ndescription:")
        assert "${CLAUDE_PLUGIN_ROOT}/scripts/schleuse_cmd.py" in text
    skill = (PLUGIN / "skills" / "schleuse" / "SKILL.md").read_text(encoding="utf-8")
    assert skill.startswith("---\nname: schleuse\n")


def test_schleuse_cmd_liest_config(tmp_path):
    assert schleuse_cmd.befehl(["--einmal"], tmp_path / "fehlt.json") is None
    cfg = tmp_path / "schleuse.json"
    cfg.write_text(json.dumps({"basis": "x", "programm": str(ROOT), "python": "py.exe"}))
    cmd = schleuse_cmd.befehl(["aufnehmen", "a b.pdf"], cfg)
    assert cmd == ["py.exe", str(ROOT / "schleuse.py"), "aufnehmen", "a b.pdf"]


def test_aufnehmen_ohne_originalnamen_in_ausgabe(tmp_path, monkeypatch):
    monkeypatch.setattr(schleuse, "CONFIG", tmp_path / "config.json")
    basis = tmp_path / "Anonymisierer-Schleuse"
    schleuse.einrichten(basis)
    quelle = tmp_path / "Eingang"
    quelle.mkdir()
    (quelle / "Zeugnis_Jonas_Beispiel.txt").write_text("Jonas Beispiel, Note 2.", encoding="utf-8")
    (quelle / "Brief_Erika_Beispiel.txt").write_text("Erika Beispiel schreibt.", encoding="utf-8")
    (quelle / "bild.png").write_bytes(b"x")
    assert schleuse.aufnehmen(quelle, basis) == 2
    log = []
    schleuse.durchlauf(basis, fake_anon, {}, ruhezeit=0, ausgabe=log.append, neutral=True)
    assert len(log) == 2
    assert not any("Beispiel" in zeile for zeile in log)
    assert sorted(p.name for p in schleuse.ordner(basis)["claude"].glob("*.txt")) == ["Dokument_01.txt", "Dokument_02.txt"]


def test_aufnehmen_ueberschreibt_kein_anderes_original(tmp_path, monkeypatch):
    monkeypatch.setattr(schleuse, "CONFIG", tmp_path / "config.json")
    basis = tmp_path / "S"
    schleuse.einrichten(basis)
    a = tmp_path / "brief.txt"
    a.write_text("eins", encoding="utf-8")
    schleuse.aufnehmen(a, basis)
    schleuse.aufnehmen(a, basis)  # gleiche Datei: keine Kopie
    a.write_text("zwei", encoding="utf-8")
    schleuse.aufnehmen(a, basis)
    namen = sorted(p.name for p in schleuse.ordner(basis)["originale"].iterdir())
    assert namen == ["brief.txt", "brief_2.txt"]


def test_config_enthaelt_programm_und_python(tmp_path, monkeypatch):
    monkeypatch.setattr(schleuse, "CONFIG", tmp_path / "c" / "schleuse.json")
    schleuse.einrichten(tmp_path / "S")
    c = json.loads((tmp_path / "c" / "schleuse.json").read_text(encoding="utf-8"))
    assert Path(c["programm"]) == ROOT and c["python"]
