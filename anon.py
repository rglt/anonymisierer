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
# BIC: 4 Buchstaben Bank, Ländercode (DACH + Nachbarn), 2 Zeichen Ort, optional 3 Zeichen Filiale
BIC = re.compile(r"\b[A-Z]{4}(?:DE|AT|CH|LU|NL|BE|FR|IT|PL|CZ|DK)[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b")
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
ALLOW = ["Elternbrief", "Elternvertreterin", "Elternvertreter", "Nachteilsausgleich", "Klassenkonferenz", "Schulleitung",
         "Betreff", "Gemeinschaftsschule", "Grundschule", "Realschule", "Werkrealschule", "Gymnasium",
         "Ihres Sohnes", "Ihrer Tochter", "Ihres Kindes",
         "Kreditinstitut", "Kontoinhaber", "Verwendungszweck", "Bankverbindung",
         "Gespräch", "Gesprächs", "Gespräche"]

# Anreden/Rollen, die nie als eigener Name gelten (siehe _namen_nachziehen)
ROLLEN = {"Herr", "Herrn", "Frau", "Dr", "Familie", "Sohn", "Sohnes", "Tochter", "Kind", "Kindes",
          "Schüler", "Schülerin", "Schülers", "Ihr", "Ihre", "Ihres", "Ihrer", "Ihren", "Ihrem"}

RULES = [("IBAN", IBAN), ("BIC", BIC), ("Strasse", STRASSE), ("Strasse", STRASSE2), ("PLZ_Ort", PLZ_ORT), ("Datum", DATUM)]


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


def _offline():
    """E-Mail-Erkennung (tldextract) soll keine Liste aus dem Internet laden."""
    import tldextract
    if not getattr(tldextract, "_anon_offline", False):
        tldextract.extract = tldextract.TLDExtract(suffix_list_urls=())
        tldextract._anon_offline = True


def _zeilen_trennen(text, mapping):
    """Ein erkannter Wert reicht nie über ein Zeilenende hinaus.

    Die Namenserkennung fasst sonst z. B. "Musterbank Neustadt" und das
    "IBAN" der nächsten Zeile zusammen; die Zeilenstruktur ginge verloren.
    """
    for ph, orig in list(mapping.items()):
        if "\n" in orig:
            vorn, rest = orig.split("\n", 1)
            mapping[ph] = vorn
            text = text.replace(ph, ph + "\n" + rest)
    return text, mapping


def _namen_nachziehen(text, mapping):
    """Teile erkannter Namen auch einzeln ersetzen.

    Wird "Sabine Müller" erkannt, bleibt sonst "Frau Müller" an anderer Stelle
    im Klartext stehen. Jeder Namensteil bekommt einen Platzhalter; ist ein Teil
    schon allein erkannt worden, wird dessen Platzhalter wiederverwendet.
    """
    # Anrede/Rolle vorn ("Herr Markus Hoffmann", "Sohnes Leon") gehört nicht zum Namen
    for ph, orig in list(mapping.items()):
        if not ph.startswith("<Name_"):
            continue
        woerter = orig.split(" ")
        i = 0
        while i < len(woerter) - 1 and woerter[i].rstrip(".") in ROLLEN:
            i += 1
        if i:
            text = text.replace(ph, " ".join(woerter[:i]) + " " + ph)
            mapping[ph] = " ".join(woerter[i:])
    wert_zu_ph = {}
    for k, v in mapping.items():
        wert_zu_ph.setdefault(v, k)
    n = sum(1 for k in mapping if k.startswith("<Name_"))
    teile = set()
    for ph, orig in list(mapping.items()):
        if ph.startswith("<Name_"):
            teile.update(t for t in re.findall(r"[A-ZÄÖÜ][a-zäöüß]+(?:-[A-ZÄÖÜ][a-zäöüß]+)*", orig)
                         if t not in ROLLEN and len(t) >= 3)
    for teil in sorted(teile, key=len, reverse=True):
        rx = re.compile(r"(?<![\wäöüß<])" + re.escape(teil) + r"(?![\wäöüß>])")
        if not rx.search(text):
            continue
        ph = wert_zu_ph.get(teil)
        if ph is None:
            n += 1
            ph = f"<Name_{n}>"
            mapping[ph] = teil
            wert_zu_ph[teil] = ph
        text = rx.sub(ph, text)
    return text, mapping


def anonymize(text, language="de"):
    from prompt_anonymizer import PromptAnonymizer
    _offline()
    text, mapping = _pre_pass(text)
    pa = PromptAnonymizer(languages=[language], allow_list=ALLOW)
    res = pa.anonymize(text, language=language)
    out = res.text
    for ph, orig in res.mapping.items():
        new = ph.replace("MyNumber", "Telefon")  # Bibliothek nennt Telefonnummern 'MyNumber'
        out = out.replace(ph, new)
        mapping[new] = orig
    out, mapping = _zeilen_trennen(out, mapping)
    return _namen_nachziehen(out, mapping)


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
