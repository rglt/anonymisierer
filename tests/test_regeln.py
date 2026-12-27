"""Tests der eigenen Regeln mit erfundenen Beispieldaten (keine echten Personen)."""
import pytest

from anon import _pre_pass, deanonymize, ergaenzen, unbekannte_platzhalter

BEISPIEL = (
    "Familie Muster wohnt in der Beispielstraße 12a, 12345 Musterstadt.\n"
    "Geboren am 01.02.2015. Konto: DE00 1234 5678 9012 3456 78.\n"
    "Zweitwohnsitz: Am Testweg 3, 54321 Probedorf."
)


def test_iban_wird_ersetzt():
    out, m = _pre_pass("IBAN: DE00 1234 5678 9012 3456 78 bitte nutzen")
    assert "<IBAN_1>" in out
    assert m["<IBAN_1>"] == "DE00 1234 5678 9012 3456 78"


@pytest.mark.parametrize("adresse", [
    "Beispielstraße 12",
    "Beispielstrasse 12",
    "Probe-Muster-Straße 22",
    "Testgasse 5-7",
    "Hauptstr. 5",
])
def test_strasse_wird_ersetzt(adresse):
    out, m = _pre_pass(f"Sie wohnt in der {adresse} seit Jahren")
    assert out == "Sie wohnt in der <Strasse_1> seit Jahren"
    assert adresse not in out
    assert adresse in m.values()


def test_strasse_mit_praeposition():
    out, m = _pre_pass("Adresse: Im Probewinkel 3")
    assert "Im Probewinkel 3" in m.values()
    assert "Probewinkel" not in out


def test_plz_ort():
    out, m = _pre_pass("Ort: 12345 Musterstadt")
    assert out == "Ort: <PLZ_Ort_1>"
    assert m["<PLZ_Ort_1>"] == "12345 Musterstadt"


@pytest.mark.parametrize("datum", ["01.02.2015", "1.2.15", "3. Mai 2014"])
def test_datum(datum):
    out, m = _pre_pass(f"Geburtstag {datum}.")
    assert datum in m.values()


def test_gleicher_wert_gleicher_platzhalter():
    out, m = _pre_pass("12345 Musterstadt und nochmal 12345 Musterstadt")
    assert out.count("<PLZ_Ort_1>") == 2
    assert len(m) == 1


def test_hin_und_zurueck_ergibt_original():
    out, m = _pre_pass(BEISPIEL)
    for wert in m.values():
        assert wert not in out
    assert deanonymize(out, m) == BEISPIEL


def test_deanonymize_laengere_platzhalter_zuerst():
    m = {"<Person_1>": "Anna Beispiel", "<Person_10>": "Ben Probe"}
    assert deanonymize("<Person_10> und <Person_1>", m) == "Ben Probe und Anna Beispiel"


def test_ohne_personendaten_unveraendert():
    text = "Die Klassenkonferenz findet am Montag statt."
    out, m = _pre_pass(text)
    assert out == text and m == {}


@pytest.mark.parametrize("adresse", ["Beispielweg 12a", "Beispielweg 12 b"])
def test_hausnummer_mit_buchstabe(adresse):
    out, m = _pre_pass(f"Neu: {adresse}, ab Montag")
    assert m == {"<Strasse_1>": adresse}


@pytest.mark.parametrize("bic", ["MUSTDE00XXX", "TESTDEFF", "PROBATWW123"])
def test_bic(bic):
    out, m = _pre_pass(f"BIC: {bic}\nDanke")
    assert out == "BIC: <BIC_1>\nDanke"


def test_grossgeschriebene_woerter_sind_kein_bic():
    text = "SCHULLEITUNG und BERATUNG und KLASSENFAHRT"
    assert _pre_pass(text) == (text, {})


@pytest.mark.parametrize("mail", ["m.muster@schule-probe.de", "info@beispiel.example"])
def test_mail(mail):
    out, m = _pre_pass(f"E-Mail: {mail}\n")
    assert out == "E-Mail: <Mail_1>\n"


@pytest.mark.parametrize("text, erwartet", [
    ("D-72070 Tübingen", "<PLZ_Ort_1>"),
    ("72574 Bad Urach", "<PLZ_Ort_1>"),
    ("73230 Kirchheim unter Teck", "<PLZ_Ort_1>"),
    ("Lange Straße 5", "<Strasse_1>"),
    ("An der Alten Mühle 7", "<Strasse_1>"),
    ("Wohnhaft Marktplatz 3", "Wohnhaft <Strasse_1>"),
    ("de89 3704 0044 0532 0130 00", "<IBAN_1>"),
    ("Kennzeichen TÜ-AB 123", "Kennzeichen <Kennzeichen_1>"),
    ("Steuer-ID 12 345 678 901", "Steuer-ID <Nummer_1>"),
    ("Tel. (07071) 123456", "Tel. <Telefon_1>"),
    ("Tel. +49 7071 99887-0", "Tel. <Telefon_1>"),
    ("Tel. 0171/2345678", "Tel. <Telefon_1>"),
])
def test_weitere_schreibweisen(text, erwartet):
    out, m = _pre_pass(text)
    assert out == erwartet
    assert deanonymize(out, m) == text


@pytest.mark.parametrize("datum", ["2013-05-12", "12/05/2013", "12. Mai", "12. Mai 2013", "14.06.", "3. Sept. 2014"])
def test_weitere_datumsformen(datum):
    out, m = _pre_pass(f"Termin {datum} notiert")
    assert out == "Termin <Datum_1> notiert"
    assert deanonymize(out, m) == f"Termin {datum} notiert"


@pytest.mark.parametrize("text", [
    "Im Jahr 2026 gibt es zwei Termine.",
    "Am Montag 14 Uhr in Raum 203.",
    "Der Ausflug kostet 25 Euro, insgesamt 12000 Euro.",
    "Die Entfernung beträgt 4,2 km, der Schnitt 2.5 ist gut.",
    "Bitte auf DIN-A 4 ausdrucken.",
])
def test_harmloses_bleibt_stehen(text):
    assert _pre_pass(text) == (text, {})


def test_vorhandene_platzhalter_werden_nicht_doppelt_vergeben():
    text = "Neu: 12345 Musterstadt, alt: <PLZ_Ort_1>"
    out, m = _pre_pass(text)
    assert out == "Neu: <PLZ_Ort_2>, alt: <PLZ_Ort_1>"
    assert deanonymize(out, m) == text


@pytest.mark.parametrize("schreibweise", [
    "<Name_1>", "<name_1>", "< Name_1 >", "\\<Name\\_1\\>", "&lt;Name_1&gt;", "[Name_1]", "Name_1",
])
def test_von_der_ki_veraenderte_platzhalter(schreibweise):
    assert deanonymize(f"Liebe {schreibweise}, danke", {"<Name_1>": "Mia Probe"}) == "Liebe Mia Probe, danke"


def test_unbekannte_platzhalter_werden_gemeldet():
    m = {"<Name_1>": "Mia Probe"}
    assert unbekannte_platzhalter("<Name_1> und <Name_7>", m) == ["<Name_7>"]
    assert deanonymize("<Name_1> und <Name_7>", m) == "Mia Probe und <Name_7>"


def test_eingesetzte_werte_werden_nicht_noch_einmal_ersetzt():
    m = {"<Name_1>": "<Name_2>", "<Name_2>": "Mia"}
    assert deanonymize("<Name_1>", m) == "<Name_2>"


def test_ergaenzen_von_hand():
    out, m = ergaenzen("Im Schwanennest mit <Name_1>. Schwanennestbau.", "Schwanennest", {"<Name_1>": "Mia"})
    assert out == "Im <Zusatz_1> mit <Name_1>. Schwanennestbau."
    assert m["<Zusatz_1>"] == "Schwanennest"
    with pytest.raises(ValueError):
        ergaenzen("a", "  ", {})


@pytest.mark.parametrize("muster", ["A-", "a.", "Aa ", "0 ", "DE12 ", "Kto A A A ", "Straße ", "(0"])
def test_seltsame_eingaben_haengen_nicht(muster):
    import time
    start = time.time()
    _pre_pass(muster * 10000)
    assert time.time() - start < 5
