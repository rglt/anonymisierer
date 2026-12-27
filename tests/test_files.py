import io

import pytest

from files import extract_text


def test_txt():
    assert extract_text("brief.TXT", "Hallo Welt".encode()) == "Hallo Welt"


def test_unbekanntes_format():
    with pytest.raises(ValueError):
        extract_text("bild.png", b"\x89PNG")


def test_docx_mit_tabelle():
    docx = pytest.importorskip("docx")
    d = docx.Document()
    d.add_paragraph("Liebe Familie Muster,")
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text = "Name"
    t.cell(0, 1).text = "Max Muster"
    buf = io.BytesIO()
    d.save(buf)
    text = extract_text("brief.docx", buf.getvalue())
    assert "Liebe Familie Muster," in text
    assert "Name | Max Muster" in text


def _speichern(d):
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_docx_reihenfolge_und_kopfzeilentabelle():
    docx = pytest.importorskip("docx")
    d = docx.Document()
    d.sections[0].header.add_table(1, 1, docx.shared.Cm(5)).cell(0, 0).text = "Kopf"
    d.sections[0].footer.paragraphs[0].text = "Fuss"
    d.add_paragraph("Vorher")
    d.add_table(rows=1, cols=1).cell(0, 0).text = "Tabelle"
    d.add_paragraph("Nachher")
    assert extract_text("a.docx", _speichern(d)) == "Kopf\nVorher\nTabelle\nNachher\nFuss"


def test_docx_verbundene_zellen_nur_einmal():
    docx = pytest.importorskip("docx")
    d = docx.Document()
    t = d.add_table(rows=1, cols=3)
    t.cell(0, 0).merge(t.cell(0, 1)).text = "breit"
    t.cell(0, 2).text = "schmal"
    assert extract_text("a.docx", _speichern(d)) == "breit | schmal"


@pytest.mark.parametrize("kodierung", ["utf-8", "utf-8-sig", "cp1252", "utf-16"])
def test_txt_umlaute(kodierung):
    assert extract_text("a.txt", "Frau Müller".encode(kodierung)) == "Frau Müller"


def test_eml():
    from email.message import EmailMessage
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = "Mia Probe <mia@probe.example>", "schule@probe.example", "Fehlzeit"
    m.set_content("Liebe Frau Müller,\nMia ist krank.")
    text = extract_text("a.eml", m.as_bytes())
    assert text.startswith("Von: Mia Probe <mia@probe.example>\nAn: schule@probe.example\nBetreff: Fehlzeit")
    assert "Liebe Frau Müller,\nMia ist krank." in text


def test_altes_word_format_erklaert():
    with pytest.raises(ValueError, match="docx"):
        extract_text("a.doc", b"")
