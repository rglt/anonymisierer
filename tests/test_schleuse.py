"""Schleuse mit einer einfachen Ersatz-Anonymisierung (ohne spaCy), nur erfundene Daten."""
import io
import json
import re

import pytest

import schleuse

NAMEN = ["Erika Beispiel", "Jonas Beispiel", "Probeallee 7"]


def fake_anon(text):
    mapping, n = {}, {}
    for wert in NAMEN:
        if wert in text:
            label = "Strasse" if "allee" in wert else "Name"
            n[label] = n.get(label, 0) + 1
            ph = f"<{label}_{n[label]}>"
            mapping[ph] = wert
            text = text.replace(wert, ph)
    return text, mapping


@pytest.fixture
def basis(tmp_path, monkeypatch):
    monkeypatch.setattr(schleuse, "CONFIG", tmp_path / "config.json")
    b = tmp_path / "Anonymisierer-Schleuse"
    schleuse.einrichten(b)
    return b


def lauf(basis, stand=None):
    log = []
    schleuse.durchlauf(basis, fake_anon, {} if stand is None else stand, ruhezeit=0, ausgabe=log.append)
    return log


def test_ordner_und_config(basis):
    o = schleuse.ordner(basis)
    assert all(p.is_dir() for p in o.values())
    assert json.loads(schleuse.CONFIG.read_text(encoding="utf-8"))["basis"] == str(basis.resolve())


def test_original_wird_anonym_und_neutral_benannt(basis):
    o = schleuse.ordner(basis)
    (o["originale"] / "Zeugnis_Erika_Beispiel.txt").write_text("Erika Beispiel wohnt Probeallee 7.", encoding="utf-8")
    lauf(basis)
    kopien = list(o["claude"].glob("*.txt"))
    assert [k.name for k in kopien] == ["Dokument_01.txt"]
    text = kopien[0].read_text(encoding="utf-8")
    assert "Erika" not in text and "Probeallee" not in text
    assert text == "<Name_1> wohnt <Strasse_1>."


def test_gleiche_person_gleicher_platzhalter_ueber_dokumente(basis):
    o = schleuse.ordner(basis)
    (o["originale"] / "a.txt").write_text("Erika Beispiel schreibt.", encoding="utf-8")
    (o["originale"] / "b.txt").write_text("Jonas Beispiel und Erika Beispiel kommen.", encoding="utf-8")
    lauf(basis)
    a = (o["claude"] / "Dokument_01.txt").read_text(encoding="utf-8")
    b = (o["claude"] / "Dokument_02.txt").read_text(encoding="utf-8")
    assert a == "<Name_1> schreibt."
    assert b == "<Name_2> und <Name_1> kommen."


def test_bekannter_wert_wird_auch_ohne_erkennung_ersetzt(basis):
    o = schleuse.ordner(basis)
    z = schleuse.Zuordnung(o["zuordnung"] / "zuordnung.json")
    z.platzhalter["<Name_1>"] = "Musterfrau"
    z.speichern()
    (o["originale"] / "c.txt").write_text("Frau Musterfrau fehlt.", encoding="utf-8")
    lauf(basis)
    assert (o["claude"] / "Dokument_01.txt").read_text(encoding="utf-8") == "Frau <Name_1> fehlt."


def test_antwort_wird_zurueckuebersetzt(basis):
    o = schleuse.ordner(basis)
    (o["originale"] / "a.txt").write_text("Erika Beispiel wohnt Probeallee 7.", encoding="utf-8")
    stand = {}
    lauf(basis, stand)
    (o["antworten"] / "brief.md").write_text("Liebe <Name_1>, Ihre Adresse <Strasse_1> stimmt.", encoding="utf-8")
    lauf(basis, stand)
    assert (o["ergebnisse"] / "brief.md").read_text(encoding="utf-8") == "Liebe Erika Beispiel, Ihre Adresse Probeallee 7 stimmt."


def test_docx_antwort_auch_ueber_formatgrenzen(basis):
    docx = pytest.importorskip("docx")
    o = schleuse.ordner(basis)
    z = schleuse.Zuordnung(o["zuordnung"] / "zuordnung.json")
    z.platzhalter["<Name_1>"] = "Erika Beispiel"
    z.speichern()
    d = docx.Document()
    p = d.add_paragraph("Hallo ")
    p.add_run("<Name")
    p.add_run("_1>!")
    d.add_table(rows=1, cols=1).cell(0, 0).text = "Tabelle: <Name_1>"
    buf = io.BytesIO()
    d.save(buf)
    (o["antworten"] / "antwort.docx").write_bytes(buf.getvalue())
    lauf(basis)
    erg = docx.Document(str(o["ergebnisse"] / "antwort.docx"))
    assert erg.paragraphs[0].text == "Hallo Erika Beispiel!"
    assert erg.tables[0].cell(0, 0).text == "Tabelle: Erika Beispiel"


def test_unveraenderte_datei_nur_einmal(basis):
    o = schleuse.ordner(basis)
    (o["originale"] / "a.txt").write_text("Erika Beispiel.", encoding="utf-8")
    stand = {}
    assert len(lauf(basis, stand)) == 1
    assert lauf(basis, stand) == []


def test_fehler_stoppt_ueberwachung_nicht(basis):
    o = schleuse.ordner(basis)
    (o["originale"] / "kaputt.pdf").write_bytes(b"kein pdf")
    (o["originale"] / "gut.txt").write_text("Erika Beispiel.", encoding="utf-8")
    log = lauf(basis)
    assert any(l.startswith("FEHLER bei kaputt.pdf") for l in log)
    assert any("gut.txt" in l and "anonymisiert" in l for l in log)


def test_aufraeumen(basis):
    o = schleuse.ordner(basis)
    (o["originale"] / "a.txt").write_text("Erika Beispiel.", encoding="utf-8")
    lauf(basis)
    schleuse.aufraeumen(basis)
    assert not list(o["claude"].glob("*.txt"))
    assert not (o["zuordnung"] / "zuordnung.json").exists()
    assert (o["originale"] / "a.txt").exists()


def test_hook_einrichten_ersetzt_alten_eintrag(tmp_path):
    s = tmp_path / "settings.json"
    s.write_text(json.dumps({"model": "x", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo"}]}]}}))
    schleuse.hook_einrichten(s)
    schleuse.hook_einrichten(s)
    d = json.loads(s.read_text(encoding="utf-8"))
    assert d["model"] == "x"
    gruppen = d["hooks"]["PreToolUse"]
    assert len(gruppen) == 2
    h = gruppen[1]["hooks"][0]
    assert h["onFailure"] == "block" and h["args"][0].endswith("schutz_hook.py")
    assert (tmp_path / "settings.json.bak").exists()
