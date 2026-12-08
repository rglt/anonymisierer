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
