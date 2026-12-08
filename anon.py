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
          "Schüler", "Schülerin", "Schülers", "Ihr", "Ihre", "Ihres", "Ihrer", "Ihren", "Ihrem",
          "Uns", "Wir", "Sie", "Hause", "Zuhause", "Eltern", "Mutter", "Vater"}

# E-Mail-Adressen (auch mit unbekannten Endungen wie .example oder .schule)
MAIL = re.compile(r"\b[\w.%+-]+@[\w-]+(?:\.[\w-]+)+\b")

RULES = [("Mail", MAIL), ("IBAN", IBAN), ("BIC", BIC), ("Strasse", STRASSE), ("Strasse", STRASSE2), ("PLZ_Ort", PLZ_ORT), ("Datum", DATUM)]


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
    for ph, orig in list(mapping.items()):
        kern = orig.rstrip()
        if kern and kern != orig:
            mapping[ph] = kern
            text = text.replace(ph, ph + orig[len(kern):])
    return text, mapping


def _naechste_nr(mapping, art="Name"):
    nummern = [int(k[len(art) + 2:-1]) for k in mapping if re.fullmatch(rf"<{art}_\d+>", k)]
    return max(nummern, default=0) + 1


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
    # Vorname vor erkanntem Nachnamen: "Frau Erika <Name_1>" -> "Erika" ist auch ein Name
    rollen = "|".join(sorted(ROLLEN, key=len, reverse=True))
    vorname = re.compile(r"\b(?:" + rollen + r")\s+([^\W\d_][^\W\d_-]*(?:-[^\W\d_]+)*)(?=\s+<Name_\d+>)")
    for m in list(vorname.finditer(text)):
        wort = m.group(1)
        if wort[0].isupper() and wort not in ROLLEN:
            if wort not in mapping.values():
                mapping[f"<Name_{_naechste_nr(mapping)}>"] = wort
    wert_zu_ph = {}
    for k, v in mapping.items():
        wert_zu_ph.setdefault(v, k)
    teile = set()
    for ph, orig in list(mapping.items()):
        if ph.startswith("<Name_"):
            teile.update(t for t in re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", orig)
                         if t[0].isupper() and t not in ROLLEN and len(t) >= 3)
    for teil in sorted(teile, key=len, reverse=True):
        rx = re.compile(r"(?<![\w<])" + re.escape(teil) + r"(?![\w>])")
        if not rx.search(text):
            continue
        ph = wert_zu_ph.get(teil)
        if ph is None:
            ph = f"<Name_{_naechste_nr(mapping)}>"
            mapping[ph] = teil
            wert_zu_ph[teil] = ph
        text = rx.sub(ph, text)
    return text, mapping


def _modelle():
    """Installierte deutsche Sprachmodelle; ist beides da, laufen beide nacheinander,
    weil jedes Namen findet, die das andere übersieht."""
    import spacy
    return [g for g in ("lg", "sm") if spacy.util.is_package(f"de_core_news_{g}")] or ["sm"]


def _ner_durchlauf(text, mapping, groesse, language):
    from prompt_anonymizer import PromptAnonymizer
    # vorhandene Platzhalter verstecken: die Bibliothek soll sie weder neu ersetzen
    # noch mit ihren eigenen "<Name_1>" verwechseln
    versteckt = {}
    for i, ph in enumerate(sorted(mapping, key=len, reverse=True)):
        versteck = f"<P_{i}>"
        versteckt[versteck] = ph
        text = text.replace(ph, versteck)
    pa = PromptAnonymizer(languages=[language], allow_list=ALLOW + [v.strip("<>") for v in versteckt], model_size=groesse)
    res = pa.anonymize(text, language=language)
    out = res.text
    zaehler = {}
    for ph in mapping:
        art, _, nr = ph.strip("<>").rpartition("_")
        if nr.isdigit():
            zaehler[art] = max(zaehler.get(art, 0), int(nr))
    # Platzhalter der Bibliothek in eigene, fortlaufende Nummern umbenennen
    for ph, orig in sorted(res.mapping.items(), key=lambda kv: len(kv[0]), reverse=True):
        art = ph.strip("<>").rpartition("_")[0].replace("MyNumber", "Telefon")
        zaehler[art] = zaehler.get(art, 0) + 1
        neu = f"<{art}_{zaehler[art]}>"
        out = out.replace(ph, "\0" + neu[1:])  # \0 schützt vor erneutem Ersetzen
        mapping[neu] = orig
    out = out.replace("\0", "<")
    for versteck, ph in versteckt.items():
        out = out.replace(versteck, ph)
        for k, v in mapping.items():
            if versteck in v:  # Treffer, der einen versteckten Platzhalter umschließt
                mapping[k] = v.replace(versteck, ph)
    return out, mapping


def _fehltreffer_zurueck(text, mapping):
    """Als Name erkannte Rollen-/Funktionswörter ("Sohn", "Uns") wieder einsetzen."""
    for ph, orig in list(mapping.items()):
        if ph.startswith("<Name_") and orig.strip() in ROLLEN:
            text = text.replace(ph, orig)
            del mapping[ph]
    return text, mapping


def anonymize(text, language="de"):
    _offline()
    out, mapping = _pre_pass(text)
    for groesse in _modelle():
        out, mapping = _ner_durchlauf(out, mapping, groesse, language)
    out, mapping = _zeilen_trennen(out, mapping)
    out, mapping = _fehltreffer_zurueck(out, mapping)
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
