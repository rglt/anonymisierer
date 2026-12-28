"""Grenze der kostenlosen Version, Kauf und Word-Ausgabe über die Programmlogik (ohne Store und ohne Sprachmodell)."""
import base64, io, zipfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest

import anon
import app
from dienst import GRENZE, Dienst
import kauf
from kauf import Pro, Stand, StoreLaden


class Laden:
    """Ersatz für den Microsoft Store."""

    def __init__(self, gekauft=False, abo_bis=None, ergebnis="gekauft"):
        self.gekauft, self.abo_bis, self.ergebnis = gekauft, abo_bis, ergebnis

    def stand(self):
        art = "kauf" if self.gekauft else "abo" if self.abo_bis else ""
        return Stand(art, self.abo_bis if art == "abo" else None, {"kauf": ("29,00 €", 29.0), "abo": ("2,99 €", 2.99)}, bool(self.abo_bis))

    def kaufen(self, art):
        if self.ergebnis == "gekauft":
            if art == "kauf":
                self.gekauft = True
            else:
                self.abo_bis = in_tagen(31)
        return self.ergebnis


class Offline:
    def stand(self):
        return Stand()

    def kaufen(self, art):
        return "nicht erreichbar"


def in_tagen(n):
    return datetime.now(timezone.utc) + timedelta(days=n)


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
    assert "error" in d.ruf("word_speichern", {}) and "error" in d.ruf("kaufen", {"art": "kauf"}) and "error" in d.ruf("abo_verwalten", {})


def test_abo_mit_ablauf_und_kulanz(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt)
    assert d.ruf("status")["preise"] == {"kauf": "29,00 €", "abo": "2,99 €"} and d.ruf("status")["guenstiger_ab"] == 10
    a = d.ruf("kaufen", {"art": "abo"})
    assert a["aktiv"] and a["art"] == "abo" and a["bis"] == in_tagen(31).astimezone().strftime("%d.%m.%Y") and a["grenze"] is None
    datei = tmp_path / "pro.json"
    assert Pro(Offline(), datei).pruefen()  # offline im bezahlten Monat
    for tage, gilt in ((-6, True), (-8, False)):  # offline kurz nach dem Verlängerungstag, dann nicht mehr
        p = Pro(Laden(abo_bis=in_tagen(tage)), datei)
        p.pruefen()
        assert Pro(Offline(), datei).pruefen() is gilt
    gekuendigt = Pro(Laden(), datei)  # der Store sagt klar: kein Abo mehr
    assert not gekuendigt.pruefen() and not datei.exists()


def test_vom_abo_zum_kauf(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt, abo_bis=in_tagen(10))
    assert "schon" in d.ruf("kaufen", {"art": "abo"})["meldung"]  # kein zweites Abo
    a = d.ruf("kaufen", {"art": "kauf"})
    assert a["art"] == "kauf" and a["abo_laeuft"] and "kündigst" in a["meldung"] and a["bis"] is None
    assert "schon" in d.ruf("kaufen", {"art": "kauf"})["meldung"]
    assert "error" in d.ruf("kaufen", {"art": "geschenkt"})


def _store(lizenzen=(), produkte=(), fehler=0):
    """StoreLaden mit nachgebauten Antworten von Windows.Services.Store."""
    def vorgang(wert):
        return N(wert=wert)
    kontext = N(get_app_license_async=lambda: vorgang(N(add_on_licenses={str(i): l for i, l in enumerate(lizenzen)})),
                get_associated_store_products_async=lambda arten: vorgang(N(extended_error=N(value=fehler), products={p.store_id: p for p in produkte})))
    laden = StoreLaden(None)
    laden._kontext, laden._warten = kontext, lambda v, sekunden: v.wert
    return laden


def _produkt(art, store_id, gekauft=False):
    abo = art == "abo"
    return N(in_app_offer_token=kauf.ANGEBOTE[art], store_id=store_id, is_in_user_collection=gekauft,
             price=N(formatted_price="0,00 €" if abo else "29,00 €", unformatted_price="0.00" if abo else "29.00",
                     formatted_recurrence_price="2,99 €" if abo else "", unformatted_recurrence_price="2.99" if abo else ""))


def test_antworten_des_stores():
    beide = [_produkt("kauf", "9AAA"), _produkt("abo", "9BBB")]

    def lizenz(store_id, token="", aktiv=True):
        return N(in_app_offer_token=token, sku_store_id=store_id + "/0010", is_active=aktiv, expiration_date=datetime(2027, 1, 28, tzinfo=timezone.utc))
    s = _store([], beide).stand()
    assert s.art == "" and s.preise == {"kauf": ("29,00 €", 29.0), "abo": ("2,99 €", 2.99)}
    assert _store([lizenz("9AAA")], beide).stand().art == "kauf"  # nur an der Store-ID erkennbar
    s = _store([lizenz("9BBB")], beide).stand()
    assert s.art == "abo" and s.bis.year == 2027 and s.abo_laeuft
    s = _store([lizenz("9AAA"), lizenz("9BBB")], beide).stand()
    assert s.art == "kauf" and s.abo_laeuft
    assert _store([lizenz("9BBB", aktiv=False)], [_produkt("abo", "9BBB", gekauft=True)]).stand().art == ""  # abgelaufenes Abo
    assert _store([], [_produkt("kauf", "9AAA", gekauft=True)]).stand().art == "kauf"
    assert _store([], []).stand().art is None  # noch keine Angebote veröffentlicht: unklar
    offline = _store([lizenz("9BBB", kauf.ANGEBOTE["abo"])], [], fehler=-2143330041)
    assert offline.stand().art == "abo" and offline.fehler  # Lizenz bekannt, Produktliste nicht erreichbar
    assert _store([], [], fehler=-1).stand().art is None


def test_kaufen_merken_und_offline(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt)
    antwort = d.ruf("kaufen", {"art": "kauf"})
    assert antwort["aktiv"] and antwort["art"] == "kauf" and "freigeschaltet" in antwort["meldung"]
    spaeter = Pro(Offline(), tmp_path / "pro.json")
    assert spaeter.pruefen()  # gemerkt, auch ohne Verbindung
    erstattet = Pro(Laden(gekauft=False), tmp_path / "pro.json")
    assert not erstattet.pruefen() and not (tmp_path / "pro.json").exists()


@pytest.mark.parametrize("ergebnis,wort", [("abgebrochen", "abgebrochen"), ("nicht erreichbar", "nicht erreichbar"), ("nicht verfügbar", "nicht verfügbar")])
def test_kauf_ohne_erfolg(tmp_path, abgelegt, ergebnis, wort):
    antwort = dienst(tmp_path, abgelegt, ergebnis=ergebnis).ruf("kaufen", {"art": "abo"})
    assert not antwort["aktiv"] and wort in antwort["meldung"]


def test_kaputte_merkdatei_stoert_nicht(tmp_path):
    for inhalt in ("", "[]", "kaputt", '{"pro": 1}', '{"pro": true}', '{"pro": "abo"}', '{"pro": "abo", "bis": 5}', '{"pro": "abo", "bis": "morgen"}'):
        (tmp_path / "pro.json").write_text(inhalt)
        assert not Pro(Laden(), tmp_path / "pro.json").aktiv


def test_word_nur_mit_pro_rueckweg_frei(tmp_path, abgelegt):
    d = dienst(tmp_path, abgelegt)
    text = "Ort: 12345 Musterstadt\nMail: mia@probe.example"
    geladen = d.ruf("extract", {"name": "Brief Mia.docx", "inhalt": b64(app._probe_docx(text))})
    assert geladen["word"] and geladen["text"] == text
    a = d.ruf("anonymize", {"text": text})
    assert a["word"] and d.ruf("word_speichern", {"original": text, "anonym": a["text"]})["pro"] and not abgelegt
    d.ruf("kaufen", {"art": "abo"})
    s = d.ruf("word_speichern", {"original": text, "anonym": a["text"]})
    assert s == {"gespeichert": "Dokument_anonym.docx", "hinweise": []}  # Vorschlag ohne Namen aus dem Dateinamen
    xml = zipfile.ZipFile(io.BytesIO(abgelegt["Dokument_anonym.docx"])).read("word/document.xml").decode()
    assert "Musterstadt" not in xml and "mia@" not in xml and "<w:b/>" in xml
    d._pro.art = ""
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
