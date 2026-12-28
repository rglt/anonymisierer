"""Word rein, Word raus: Namen überall ersetzen, Layout behalten (nur erfundene Personen)."""
import io
import re
import zipfile

import pytest

docx = pytest.importorskip("docx")
pytest.importorskip("de_core_news_sm", reason="spaCy-Modell nicht installiert")

import anon
from docx.oxml import parse_xml
from word import WordDatei

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
ALLES = W + (' xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
             ' xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"'
             ' xmlns:v="urn:schemas-microsoft-com:vml" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')


def _bytes(d):
    puffer = io.BytesIO()
    d.save(puffer)
    return puffer.getvalue()


def anonym(daten, mapping=None):
    return WordDatei(daten).anonymisieren(lambda t, m, tr: anon.finden(t, "de", m, tr), anon.finden_bekannte, mapping or {})


def zurueck(daten, mapping):
    return WordDatei(daten).zurueckuebersetzen(lambda t: (anon.finden_platzhalter(t, mapping), anon.unbekannte_platzhalter(t, mapping)))


def inhalt(daten):
    """Der gesamte Inhalt aller Teile als ein Text, auch Versteckte."""
    with zipfile.ZipFile(io.BytesIO(daten)) as z:
        return "\n".join(z.read(n).decode("utf-8", "replace") for n in z.namelist())


def absatz(d, xml):
    d.element.body.insert(len(d.element.body) - 1, parse_xml(f"<w:p {ALLES}>{xml}</w:p>"))


def brief():
    d = docx.Document()
    d.core_properties.author, d.core_properties.title, d.core_properties.last_modified_by = "Sabine Kessler", "Brief Finn Berger", "Kessler"
    d.sections[0].header.paragraphs[0].text = "Schule am Fluss, Frau Kessler"
    d.sections[0].footer.paragraphs[0].text = "Bearbeitet: Sabine Kessler"
    p = d.add_paragraph("Sehr geehrte Frau ")
    p.add_run("Ber").bold = True
    p.add_run("ger").italic = True
    p.add_run(",")
    d.add_paragraph("Ihr Sohn Finn Berger (geb. 12.05.2013) wohnt in der Lindenstraße 14, 72070 Tübingen.").runs[0].font.size = docx.shared.Pt(13)
    t = d.add_table(rows=3, cols=3)
    for i, zeile in enumerate([("Name", "Klasse", "Note"), ("Berger, Finn", "7b", "2"), ("Yılmaz, Elif", "7b", "1")]):
        for j, wert in enumerate(zeile):
            t.cell(i, j).text = wert
    d.add_paragraph("Mit freundlichen Grüßen\nSabine Kessler")
    return d


def test_ueberall_ersetzt_und_layout_gleich():
    original = _bytes(brief())
    aus, text, m = anonym(original)
    alles = inhalt(aus)
    for geheim in ("Kessler", "Berger", "Finn", "Yılmaz", "Elif", "12.05.2013", "Lindenstraße", "Tübingen"):
        assert geheim not in alles, geheim
    assert "Sehr geehrte Frau <Name_" in text and "| 7b | 2" in text
    a, b = docx.Document(io.BytesIO(original)), docx.Document(io.BytesIO(aus))
    assert [p.style.name for p in a.paragraphs] == [p.style.name for p in b.paragraphs]
    assert b.paragraphs[1].runs[0].font.size == docx.shared.Pt(13)
    assert len(b.tables[0].rows) == 3 and b.tables[0].cell(1, 1).text == "7b"
    assert b.core_properties.author == "" and b.core_properties.title == ""


def test_rueckweg_stellt_text_und_format_wieder_her():
    original = _bytes(brief())
    aus, _, m = anonym(original)
    fertig, offen = zurueck(aus, m)
    assert offen == []
    a, b = docx.Document(io.BytesIO(original)), docx.Document(io.BytesIO(fertig))
    assert [p.text for p in a.paragraphs] == [p.text for p in b.paragraphs]
    assert [[z.text for z in r.cells] for r in a.tables[0].rows] == [[z.text for z in r.cells] for r in b.tables[0].rows]
    assert a.sections[0].header.paragraphs[0].text == b.sections[0].header.paragraphs[0].text


def test_versteckte_stellen():
    d = docx.Document()
    d.add_paragraph("Frau Dagmar Lohfink hat mit Herrn Ottokar Wendelstein gesprochen.")
    absatz(d, '<w:ins w:id="1" w:author="Dagmar Lohfink" w:date="2026-01-01T00:00:00Z"><w:r><w:t>Neu.</w:t></w:r></w:ins>'
              '<w:del w:id="2" w:author="Ottokar Wendelstein" w:date="2026-01-01T00:00:00Z"><w:r><w:delText>Herr Wendelstein war krank.</w:delText></w:r></w:del>')
    absatz(d, '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> HYPERLINK "mailto:d.lohfink@schule.example" </w:instrText></w:r>'
              '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>Mail</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>')
    # Textfeld in beiden Fassungen, wie Word es speichert; dazu Bildbeschreibung und Dateiname
    feld = '<w:txbxContent><w:p><w:r><w:t>Kontakt: Dagmar Lohfink</w:t></w:r></w:p></w:txbxContent>'
    absatz(d, '<w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing><wp:inline><wp:docPr id="7" name="Foto Lohfink.jpg" descr="Foto von Dagmar Lohfink"/>'
              f'<a:graphic><a:graphicData uri="x"><wps:wsp><wps:txbx>{feld}</wps:txbx></wps:wsp></a:graphicData></a:graphic></wp:inline></w:drawing></mc:Choice>'
              f'<mc:Fallback><w:pict><v:shape alt="Foto von Dagmar Lohfink"><v:textbox>{feld}</v:textbox></v:shape></w:pict></mc:Fallback></mc:AlternateContent></w:r>')
    d.element.body.insert(0, parse_xml(f'<w:sdt {W}><w:sdtPr><w:alias w:val="Lohfink"/><w:dropDownList><w:listItem w:displayText="Ottokar Wendelstein" w:value="Wendelstein"/></w:dropDownList>'
                                       '<w:dataBinding w:xpath="/x" w:storeItemID="{1}"/></w:sdtPr><w:sdtContent><w:p><w:r><w:t>Lehrkraft: Ottokar Wendelstein</w:t></w:r></w:p></w:sdtContent></w:sdt>'))
    d.part.relate_to("mailto:d.lohfink@schule.example?subject=Hallo", docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    d.part.relate_to("file:///C:/Users/Lohfink/Vorlage.docx", docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    daten = _bytes(d)
    assert "Lehrkraft: Ottokar Wendelstein" in WordDatei(daten).text and WordDatei(daten).text.count("Kontakt: Dagmar") == 1
    aus, text, m = anonym(daten)
    alles = inhalt(aus)
    assert not re.search("lohfink|wendelstein", alles, re.I), re.findall(r".{60}(?:[Ll]ohfink|[Ww]endelstein).{20}", alles)
    assert "dataBinding" not in alles and "file:" not in alles and "Autor 1" in alles
    assert WordDatei(aus).klartext_reste(m.values()) == []
    fertig, offen = zurueck(aus, m)
    assert not offen and "mailto:d.lohfink@schule.example?subject=Hallo" in inhalt(fertig)
    assert inhalt(fertig).count("Kontakt: Dagmar Lohfink") == 2


def test_getrennte_teile_bleiben_getrennt():
    """Tabulator und Trennzeichen sind eigene Elemente und dürfen nicht im Platzhalter verschwinden."""
    d = docx.Document()
    absatz(d, '<w:r><w:t>Frau Kessler</w:t></w:r><w:r><w:ptab w:relativeTo="margin" w:alignment="center" w:leader="none"/></w:r><w:r><w:t>Herr Wagner</w:t></w:r>')
    absatz(d, '<w:r><w:t>Name:</w:t><w:tab/><w:t>Lena</w:t><w:tab/><w:t>Hartwig</w:t></w:r>')
    absatz(d, '<w:r><w:t>Frau Schnei\u00adder</w:t></w:r><w:r><w:noBreakHyphen/><w:t>Vogt</w:t></w:r>')
    aus, text, m = anonym(_bytes(d))
    assert re.search(r"Frau <Name_\d>\tHerr <Name_\d>", text)
    assert not re.search("Lena|Hartwig|Schnei|Vogt|Kessler|Wagner", inhalt(aus)) and inhalt(aus).count("<w:tab/>") >= 2 and "noBreakHyphen" in inhalt(aus)
    fertig, _ = zurueck(aus, m)
    assert WordDatei(fertig).text == WordDatei(_bytes(d)).text


def test_ki_antwort_mit_veraenderten_platzhaltern():
    m = {"<Name_1>": "Finn Berger", "<Mail_1>": "finn@probe.example"}
    d = docx.Document()
    p = d.add_paragraph("Hallo <Na")
    p.add_run("me_1").bold = True
    p.add_run(">, schreib an &lt;Mail_1&gt;. Gruß <Name_9>")
    fertig, offen = zurueck(_bytes(d), m)
    assert WordDatei(fertig).text == "Hallo Finn Berger, schreib an finn@probe.example. Gruß <Name_9>" and offen == ["<Name_9>"]


def test_hinweise_und_fehler():
    d = docx.Document()
    d.add_paragraph("Text")
    daten = _bytes(d)
    with zipfile.ZipFile(io.BytesIO(daten)) as z:
        dateien = {n: z.read(n) for n in z.namelist()}
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        for n, b in dateien.items():
            z.writestr(n, b)
        z.writestr("word/media/bild1.png", b"x")
        z.writestr("word/embeddings/Mappe1.xlsx", b"x")
    hinweise = " ".join(WordDatei(puffer.getvalue()).hinweise)
    assert "1 Bild im" in hinweise and "Eingebettete Dateien" in hinweise
    for kaputt, meldung in ((b"PK\x03\x04kaputt", "keine lesbare"), (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"0" * 600, "Kennwort"), (b"", "keine lesbare")):
        with pytest.raises(ValueError, match=meldung):
            WordDatei(kaputt)


def test_nichts_gefunden_laesst_text_unveraendert():
    d = docx.Document()
    d.add_paragraph("Am Freitag findet kein Unterricht statt.")
    aus, text, m = anonym(_bytes(d))
    assert text == "Am Freitag findet kein Unterricht statt." and m == {}
