"""Tests der eigenen Regeln mit erfundenen Beispieldaten (keine echten Personen)."""
import pytest

from anon import _pre_pass, deanonymize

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


def test_namensteile_werden_nachgezogen():
    from anon import _namen_nachziehen
    text = "Sehr geehrte Frau Probe, Ihre Tochter <Name_1> und <Name_2>. Frau Probe und Herr Beispiel."
    m = {"<Name_1>": "Mia Probe", "<Name_2>": "Herr Bert Beispiel"}
    out, m = _namen_nachziehen(text, m)
    assert "Probe" not in out and "Beispiel" not in out
    assert "Herr <Name_2>" in out and m["<Name_2>"] == "Bert Beispiel"
    assert deanonymize(out, m) == text.replace("<Name_1>", "Mia Probe").replace("<Name_2>", "Herr Bert Beispiel")


def test_rollenwoerter_bleiben_stehen():
    from anon import _namen_nachziehen
    out, m = _namen_nachziehen("wegen Ihres <Name_1>", {"<Name_1>": "Sohnes Tim Muster"})
    assert out == "wegen Ihres Sohnes <Name_1>"
    assert m["<Name_1>"] == "Tim Muster"
