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
