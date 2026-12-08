"""Gesamtablauf mit Namenserkennung. Läuft nur, wenn das spaCy-Modell installiert ist."""
import pytest

pytest.importorskip("prompt_anonymizer")
spacy = pytest.importorskip("spacy")
if not spacy.util.is_package("de_core_news_sm"):
    pytest.skip("de_core_news_sm fehlt (python -m spacy download de_core_news_sm)", allow_module_level=True)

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
