"""Grenze der kostenlosen Version, Kauf und Word-Ausgabe über die Programmlogik (ohne Store und ohne Sprachmodell)."""
import base64, io, zipfile

import pytest

import anon
import app
from dienst import GRENZE, Dienst
from kauf import Pro


class Laden:
    """Ersatz für den Microsoft Store."""

    def __init__(self, gekauft=False, ergebnis="gekauft"):
        self.gekauft, self.ergebnis = gekauft, ergebnis

    def stand(self):
        return self.gekauft, "29,00 €"

    def kaufen(self):
        if self.ergebnis == "gekauft":
            self.gekauft = True
        return self.ergebnis


@pytest.fixture(autouse=True)
def nur_regeln(monkeypatch):
    def finden(text, language="de", bestand=None, trenner=()):
        st = anon.Stellen(text)
        anon._regeln(st)
        return anon._zuordnen(st, bestand)
    monkeypatch.setattr(anon, "finden", finden)


@pytest.fixture
def abgelegt():
    return {}


def dienst(tmp_path, abgelegt, **laden):
    pro = Pro(Laden(**laden), tmp_path / "pro.json")
    pro.pruefen()
    return Dienst(pro=pro, speichern=lambda name, daten: abgelegt.update({name: daten}) or name)


def b64(daten):
    return base64.b64encode(daten).decode()


def test_grenze_genau_und_nichts_halb_anonymisiert(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt)
    adresse = "12345 Musterstadt "
    assert GRENZE == 2500
    passt = adresse + "x" * (GRENZE - len(adresse))
    assert "<PLZ_Ort_1>" in d.ruf("anonymize", {"text": passt + "  \n"})["text"]  # Leerraum am Ende zählt nicht
    zu_lang = d.ruf("anonymize", {"text": passt + "x"})
    assert zu_lang["pro"] and "2.501 Zeichen" in zu_lang["error"] and "text" not in zu_lang
    assert "text" in d.ruf("deanonymize", {"text": "<PLZ_Ort_1> " * 5000})  # Rückweg ist nie begrenzt


def test_pro_hebt_die_grenze_auf(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt, gekauft=True)
    assert d.ruf("status")["grenze"] is None and d.ruf("status")["aktiv"]
    assert "text" in d.ruf("anonymize", {"text": "12345 Musterstadt, " * 60_000})  # über 1 Million Zeichen


def test_browser_version_ohne_grenze_und_ohne_kauf():
    d = Dienst()
    s = d.ruf("status")
    assert s["grenze"] is None and not s["shop"] and not s["word"]
    assert "text" in d.ruf("anonymize", {"text": "wort " * 2000})
    assert "error" in d.ruf("word_speichern", {}) and "error" in d.ruf("kaufen", {})


def test_kaufen_merken_und_offline(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt)
    antwort = d.ruf("kaufen", {})
    assert antwort["aktiv"] and "freigeschaltet" in antwort["meldung"]

    class Offline:
        def stand(self):
            return None, None
    spaeter = Pro(Offline(), tmp_path / "pro.json")
    assert spaeter.pruefen()  # gemerkt, auch ohne Verbindung
    erstattet = Pro(Laden(gekauft=False), tmp_path / "pro.json")
    assert not erstattet.pruefen() and not (tmp_path / "pro.json").exists()


@pytest.mark.parametrize("ergebnis,wort", [("abgebrochen", "abgebrochen"), ("nicht erreichbar", "nicht erreichbar"), ("nicht verfügbar", "nicht verfügbar")])
def test_kauf_ohne_erfolg(tmp_path, abgelegt, ergebnis, wort):
    antwort = dienst(tmp_path, abgelegt, ergebnis=ergebnis).ruf("kaufen", {})
    assert not antwort["aktiv"] and wort in antwort["meldung"]


def test_kaputte_merkdatei_stoert_nicht(tmp_path):
    for inhalt in ("", "[]", "kaputt", '{"pro": 1}'):
        (tmp_path / "pro.json").write_text(inhalt)
        assert not Pro(Laden(), tmp_path / "pro.json").aktiv


def test_word_nur_mit_pro_rueckweg_frei(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt)
    text = "Ort: 12345 Musterstadt\nMail: mia@probe.example"
    geladen = d.ruf("extract", {"name": "Brief Mia.docx", "inhalt": b64(app._probe_docx(text))})
    assert geladen["word"] and geladen["text"] == text
    a = d.ruf("anonymize", {"text": text})
    assert a["word"] and d.ruf("word_speichern", {"original": text, "anonym": a["text"]})["pro"] and not abgelegt
    d.ruf("kaufen", {})
    s = d.ruf("word_speichern", {"original": text, "anonym": a["text"]})
    assert s == {"gespeichert": "Dokument_anonym.docx", "hinweise": []}  # Vorschlag ohne Namen aus dem Dateinamen
    xml = zipfile.ZipFile(io.BytesIO(abgelegt["Dokument_anonym.docx"])).read("word/document.xml").decode()
    assert "Musterstadt" not in xml and "mia@" not in xml and "<w:b/>" in xml
    d._pro.aktiv = False
    assert d.ruf("word_zurueck", {"name": "x.docx", "inhalt": b64(abgelegt["Dokument_anonym.docx"])})["offen"] == []
    assert d.ruf("extract", {"name": "x.docx", "inhalt": b64(abgelegt["Dokument_fertig.docx"])})["text"] == text


def test_word_mit_stehen_lassen_und_ergaenzen(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt, gekauft=True)
    text = "Ort: 12345 Musterstadt\nTreffen im Schwanennest"
    d.ruf("extract", {"name": "a.docx", "inhalt": b64(app._probe_docx(text))})
    a = d.ruf("anonymize", {"text": text})
    a = d.ruf("zuruecknehmen", {"text": a["text"], "platzhalter": "<PLZ_Ort_1>"})
    monkey = d.ruf("ergaenzen", {"text": a["text"], "wert": "Schwanennest"})
    anon_finden = anon.finden

    def mit_zusatz(text, language="de", bestand=None, trenner=()):  # wie im echten Ablauf: Ergänztes mit ersetzen
        st = anon.Stellen(text)
        anon._regeln(st)
        anon._zusatz(st, bestand)
        return anon._zuordnen(st, bestand)
    anon.finden = mit_zusatz
    try:
        s = d.ruf("word_speichern", {"original": text, "anonym": monkey["text"]})
    finally:
        anon.finden = anon_finden
    xml = zipfile.ZipFile(io.BytesIO(abgelegt["Dokument_anonym.docx"])).read("word/document.xml").decode()
    assert s["hinweise"] == [] and "12345 Musterstadt" in xml and "Schwanennest" not in xml


def test_word_passt_nicht_mehr_zum_text(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt, gekauft=True)
    d.ruf("extract", {"name": "a.docx", "inhalt": b64(app._probe_docx("Ort: 12345 Musterstadt"))})
    assert not d.ruf("anonymize", {"text": "Ein anderer Text"})["word"]
    assert "error" in d.ruf("word_speichern", {"original": "Ein anderer Text"}) and not abgelegt
    s = d.ruf("word_speichern", {"original": "Ort: 12345 Musterstadt", "anonym": "von Hand geändert"})
    assert "von Hand" in s["hinweise"][0]


def test_word_zurueck_ohne_zuordnung_erklaert(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt)
    assert "keine Platzhalter" in d.ruf("word_zurueck", {"name": "a.docx", "inhalt": b64(app._probe_docx("Hallo"))})["error"]
    assert "Zuordnung" in d.ruf("word_zurueck", {"name": "a.docx", "inhalt": b64(app._probe_docx("Hallo <Name_1>"))})["error"]
    assert "docx" in d.ruf("word_zurueck", {"name": "a.pdf", "inhalt": ""})["error"] and not abgelegt


def test_kompakte_worttabelle(tmp_path):
    np = pytest.importorskip("numpy")
    pytest.importorskip("spacy")
    from kompakt import KompakteVektoren
    k = KompakteVektoren(np.array([3, 7, 2**63 + 5], np.uint64), np.array([[1, -2], [127, 0], [5, 5]], np.int8), np.array([0.5, 2], np.float32))
    k.to_disk(tmp_path)
    k = KompakteVektoren().from_disk(tmp_path)
    assert k.get_batch([7, 4, 2**63 + 5, 3]).tolist() == [[63.5, 0], [0, 0], [2.5, 10], [0.5, -4]]
    assert 7 in k and 8 not in k and len(k) == 3


def test_lange_texte_in_abschnitten():
    text = "Zeile mit Wörtern\n" * 9000 + "ohne" * 30000
    teile = list(anon._abschnitte(text))
    assert "".join(t for _, t in teile) == text and max(len(t) for _, t in teile) <= anon.ABSCHNITT
    assert all(text[a:a + len(t)] == t for a, t in teile) and teile[0][1].endswith("\n")
