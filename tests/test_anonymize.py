"""Gesamtablauf mit Namenserkennung. Läuft nur, wenn das spaCy-Modell installiert ist."""
import pytest

pytest.importorskip("prompt_anonymizer")
spacy = pytest.importorskip("spacy")
if not (spacy.util.is_package("de_core_news_lg") or spacy.util.is_package("de_core_news_sm")):
    pytest.skip("kein deutsches spaCy-Modell (python -m spacy download de_core_news_lg)", allow_module_level=True)

from anon import anonymize, deanonymize

TEXT = "Sehr geehrte Frau Erika Beispiel, Ihre Tochter wohnt laut Akte in der Probeallee 7, 12345 Musterstadt."


def test_name_und_adresse_verschwinden_und_kommen_zurueck():
    out, m = anonymize(TEXT)
    for geheim in ["Erika Beispiel", "Probeallee 7", "12345 Musterstadt"]:
        assert geheim not in out
    assert deanonymize(out, m) == TEXT


def test_nachname_allein_wird_ersetzt():
    text = "Liebe Frau Erika Mustermann, Ihr Sohn Jonas fehlt heute. Frau Mustermann, bitte melden Sie sich."
    out, m = anonymize(text)
    assert "Mustermann" not in out
    assert deanonymize(out, m) == text


def test_eigene_platzhalter_bleiben_heil():
    text = "Gespräch am 14. Dezember 2026 in der Probestraße 3, 12345 Musterstadt."
    out, m = anonymize(text)
    assert "<<" not in out and ">>" not in out
    assert deanonymize(out, m) == text


def test_nicht_deutsche_namen_werden_nachgezogen():
    text = "Herr Kerem Yıldız und Frau Ana Petrović. Sehr geehrter Herr Yıldız, liebe Frau Petrović."
    out, m = anonymize(text)
    assert "Yıldız" not in out and "Petrović" not in out
    assert deanonymize(out, m) == text


def test_namen_in_liste_ohne_satz():
    text = "Klassenliste 7b\nMüller, Lena\nYilmaz, Emre\nvon der Heide, Paul"
    out, m = anonymize(text)
    for name in ["Müller", "Lena", "Yilmaz", "Emre", "Heide", "Paul"]:
        assert name not in out
    assert out.startswith("Klassenliste 7b\n")
    assert deanonymize(out, m) == text


def test_tabelle_mit_kopfzeile():
    text = "Name | Vorname | Klasse\nKoch | Ben | 7b\nSommer | Mia | 7b"
    out, m = anonymize(text)
    assert out == "Name | Vorname | Klasse\n<Name_1> | <Name_2> | 7b\n<Name_3> | <Name_4> | 7b"
    assert deanonymize(out, m) == text


def test_nachname_der_auch_ein_wort_ist():
    text = "Frau Koch kocht heute. Herr Lang und Herr Klein kommen."
    out, m = anonymize(text)
    assert out == "Frau <Name_1> kocht heute. Herr <Name_2> und Herr <Name_3> kommen."


def test_genitiv_behaelt_sein_s():
    out, m = anonymize("Lena ist krank. Lenas Mutter hat angerufen.")
    assert out == "<Name_1> ist krank. <Name_1>s Mutter hat angerufen."


def test_mehrere_texte_teilen_eine_zuordnung():
    a, m = anonymize("Sehr geehrte Frau Sabine Keller, danke.")
    b, m = anonymize("Sehr geehrter Herr Markus Hoffmann, danke.", bestand=m)
    assert deanonymize(a, m) == "Sehr geehrte Frau Sabine Keller, danke."
    assert deanonymize(b, m) == "Sehr geehrter Herr Markus Hoffmann, danke."
    c, m2 = anonymize("Sehr geehrte Frau Sabine Keller, danke.", bestand=m)
    assert c == a and m2 == m  # gleiche Person, gleicher Platzhalter


def test_text_ohne_personen_bleibt():
    text = "Liebe Eltern,\nam Freitag findet die Klassenkonferenz statt. Im Jahr 2026 gibt es zwei Termine.\nMit freundlichen Grüßen\nIhre Schulleitung"
    assert anonymize(text)[0] == text


def test_leerer_text():
    assert anonymize("") == ("", {})
