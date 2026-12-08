#!/usr/bin/env python3
"""Lokale Anonymisierung deutscher Texte (Prototyp).

Ergänzt prompt-anonymizer um deutsche Regeln für IBAN, Straße + Hausnummer
und PLZ + Ort. Alles läuft lokal; die Zuordnung (mapping) enthält echte
Daten und gehört nicht in die Cloud.

Nutzung:
  python anon.py anonymize mail.txt  -m mapping.json > mail_anon.txt
  python anon.py deanonymize antwort.txt -m mapping.json > antwort_final.txt
"""
import argparse, json, re, sys

IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s{0,2}[A-Z0-9]{4}){2,7}(?:\s{0,2}[A-Z0-9]{1,4})?\b")
# "Gartenstraße 12", "Hans-Böckler-Straße 22", "Hauptstr. 5-7"
_SUFFIX = r"(?:stra(?:ß|ss)e|str\.|weg|platz|allee|gasse|ring|damm|ufer|pfad|steig|chaussee)"
# Hausnummer mit optionalem Buchstaben ("12a", "12 b") und Bereich ("5-7");
# ein Leerzeichen nach der Nummer gehört nicht mehr zur Adresse.
_ZUSATZ = r"(?:[ ]?[a-zA-Z](?![\wäöüß]))?"
_NR = r"[ ]\d{1,4}(?!\d)" + _ZUSATZ + r"(?:[ ]?[-–/][ ]?\d{1,4}(?!\d)" + _ZUSATZ + r")?"
STRASSE = re.compile(r"\b(?:[A-ZÄÖÜ][\wäöüß.\-]*[ ])*[A-ZÄÖÜ][\wäöüß\-]*(?i:" + _SUFFIX + ")" + _NR)
# "Am Rosengarten 14 b", "Im Winkel 3", "Auf dem Berg 5"
STRASSE2 = re.compile(r"\b(?:Am|An der|An den|Im|Auf dem|Auf der|Zum|Zur|Unter den|Hinter dem)[ ][A-ZÄÖÜ][\wäöüß\-]+" + _NR)
PLZ_ORT = re.compile(r"\b\d{5}[ ][A-ZÄÖÜ][\wäöüß\-]+(?:[ ](?:am|an der|im|bei)[ ][A-ZÄÖÜ][\wäöüß\-]+)?")
# Geburtsdaten / Datumsangaben: 12.05.2011, 3.11.10, 12. Mai 2011
DATUM = re.compile(r"\b\d{1,2}\.\s?\d{1,2}\.\s?(?:\d{4}|\d{2})\b|\b\d{1,2}\.\s?(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s\d{4}\b")

# Wörter, die die Namenserkennung fälschlich als Ort/Adresse maskiert
ALLOW = ["Elternbrief", "Elternvertreterin", "Elternvertreter", "Nachteilsausgleich", "Klassenkonferenz", "Schulleitung"]

RULES = [("IBAN", IBAN), ("Strasse", STRASSE), ("Strasse", STRASSE2), ("PLZ_Ort", PLZ_ORT), ("Datum", DATUM)]


def _pre_pass(text):
    mapping, counts = {}, {}
    for label, rx in RULES:
        def sub(m, label=label):
            for ph, orig in mapping.items():
                if orig == m.group(0):
                    return ph
            counts[label] = counts.get(label, 0) + 1
            ph = f"<{label}_{counts[label]}>"
            mapping[ph] = m.group(0)
            return ph
        text = rx.sub(sub, text)
    return text, mapping


def anonymize(text, language="de"):
    from prompt_anonymizer import PromptAnonymizer
    text, mapping = _pre_pass(text)
    pa = PromptAnonymizer(languages=[language], allow_list=ALLOW)
    res = pa.anonymize(text, language=language)
    out = res.text
    for ph, orig in res.mapping.items():
        new = ph.replace("MyNumber", "Telefon")  # Bibliothek nennt Telefonnummern 'MyNumber'
        out = out.replace(ph, new)
        mapping[new] = orig
    return out, mapping


def deanonymize(text, mapping):
    for ph in sorted(mapping, key=len, reverse=True):
        text = text.replace(ph, mapping[ph])
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["anonymize", "deanonymize"])
    ap.add_argument("file", help="Textdatei ('-' für stdin)")
    ap.add_argument("-m", "--mapping", required=True, help="mapping.json (enthält echte Daten!)")
    a = ap.parse_args()
    if a.file == "-":
        text = sys.stdin.read()
    else:
        from files import extract_text
        text = extract_text(a.file, open(a.file, "rb").read())
    if a.mode == "anonymize":
        out, mapping = anonymize(text)
        json.dump(mapping, open(a.mapping, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(out)
        print("\n--- Kontrolle: ersetzt wurde ---", file=sys.stderr)
        for k, v in mapping.items():
            print(f"{k:16} <- {v}", file=sys.stderr)
    else:
        mapping = json.load(open(a.mapping, encoding="utf-8"))
        print(deanonymize(text, mapping))


if __name__ == "__main__":
    main()
