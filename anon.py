#!/usr/bin/env python3
"""Lokale Anonymisierung deutscher Texte.

Ergänzt prompt-anonymizer (spaCy) um deutsche Regeln für Adressen, Bankdaten,
Telefonnummern, Datumsangaben und Namen in Anreden, Listen und Formularen.
Alles läuft lokal; die Zuordnung (mapping) enthält echte Daten und gehört
nicht in die Cloud.

Ablauf: Alle Treffer werden als Stellen im ORIGINALTEXT gesammelt
(Regeln, Namenserkennung, Namensteile) und am Schluss in einem einzigen
Schritt ersetzt. So kann kein Platzhalter einen anderen zerstören.

Nutzung:
  python anon.py anonymize mail.txt  -m mapping.json > mail_anon.txt
  python anon.py deanonymize antwort.txt -m mapping.json > antwort_final.txt
"""
import argparse, functools, json, re, sys
from pathlib import Path

MONATE = ("Januar|Jänner|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember"
          "|Jan|Feb|Mrz|Apr|Jun|Jul|Aug|Sept|Sep|Okt|Nov|Dez")

# ---------------------------------------------------------------- Bank, Mail, Nummern
IBAN = re.compile(r"\b[A-Z]{2}[ ]?\d{2}(?:\s{0,2}[A-Z0-9]{4}){2,7}(?:\s{0,2}[A-Z0-9]{1,4})?\b"
                  r"|\b[a-zA-Z]{2}[ ]?\d{2}(?:[ .-]?\d{4}){3,7}(?:[ .-]?\d{1,4})?\b")
# BIC: 4 Buchstaben Bank, Ländercode (DACH + Nachbarn), 2 Zeichen Ort, optional 3 Zeichen Filiale
BIC = re.compile(r"\b[A-Z]{4}(?:DE|AT|CH|LU|NL|BE|FR|IT|PL|CZ|DK)[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b")
# E-Mail-Adressen (auch mit unbekannten Endungen wie .example oder .schule)
MAIL = re.compile(r"(?<![\w.%+-])[\w.%+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+\b")
# "Steuer-ID: 12 345 678 901", "Versichertennummer A123456789", "Az. 4 K 123/26"
KENNUNG = re.compile(
    r"\b(?:Steuer-?ID|Steuer-?Id(?:ent)?(?:ifikations)?-?(?:nr|nummer)?|IdNr|Steuernummer|Steuer-?Nr"
    r"|(?:Kranken|Sozial|Renten)?[Vv]ersicher(?:ten|ungs)-?(?:nummer|nr)|(?:Personal)?[Aa]usweis-?(?:nummer|nr)"
    r"|Reisepass-?(?:nummer|nr)|Kunden-?(?:nummer|nr)|Konto-?(?:nummer|nr)|Kto|BLZ|Bankleitzahl"
    r"|Mitglieds-?(?:nummer|nr)|Personal-?(?:nummer|nr)|Akten-?zeichen|Schüler-?(?:nummer|nr|ID))"
    r"\.?[ ]?:?[ ]*(?:lautet[ ]|ist[ ])?(?P<wert>(?=(?:[ ./-]?[A-Z0-9]){0,24}?\d)[A-Z0-9](?:[ ./-]?[A-Z0-9]){3,24})(?!\w)")
KENNZEICHEN = re.compile(r"\b(?!DIN|ISO|EU-|US-)[A-ZÄÖÜ]{1,3}-[A-Z]{1,2}[ -]?\d{1,4}[EH]?\b")
LANGE_NUMMER = re.compile(r"(?<![\w.,/-])\d{8,}(?![\w/-]|[.,]\d)")
# Telefon: beginnt mit +49, 0049, 0… oder (0…); Ziffernzahl prüft _telefon_ok
TELEFON = re.compile(r"(?<![\w.,/+-])(?:\+\d{1,3}|\(?0\d)(?:[ ]?[-–/().]?[ ]?\d)+(?![\w])")

# ---------------------------------------------------------------- Adressen
# "Gartenstraße 12", "Hans-Böckler-Straße 22", "Hauptstr. 5-7", "Lange Straße 5"
_SUFFIX = r"(?:stra(?:ß|ss)e|str\.|weg|platz|allee|gasse|ring|damm|ufer|pfad|steig|chaussee|halde|graben|markt)"
# Hausnummer mit optionalem Buchstaben ("12a", "12 b") und Bereich ("5-7");
# ein Leerzeichen nach der Nummer gehört nicht mehr zur Adresse.
_ZUSATZ = r"(?:[ ]?[a-zA-Z](?![\wäöüß]))?"
_NR = r"[ ]\d{1,4}(?!\d|\.\d|:\d|[ ]?Uhr|[ ]?%|[ ]?Euro)" + _ZUSATZ + r"(?:[ ]?[-–/][ ]?\d{1,4}(?!\d)" + _ZUSATZ + r")?"
_GROSS = r"[A-ZÄÖÜ][\wäöüß\-]{0,60}"  # Längen begrenzt, damit seltsame Eingaben nicht hängen
STRASSE = re.compile(r"\b(?:" + _GROSS + r"\.?[ ]){0,3}(?:[A-ZÄÖÜ][\wäöüß\-]{0,60}(?i:" + _SUFFIX + r")|"
                     r"(?<=[ ])(?:Stra(?:ß|ss)e|Str\.|Weg|Platz|Allee|Gasse|Ring|Damm|Ufer|Markt))" + _NR)
# "Am Rosengarten 14 b", "Im Winkel 3", "Auf dem Berg 5", "An der Alten Mühle 7"
_KEIN_ORT = (r"(?!(?:Jahr|Jahre|Schuljahr|Halbjahr|Raum|Zimmer|Kapitel|Abschnitt|Absatz|Alter|Zeitraum|Fach|Punkt|Klasse|Block"
             r"|Anhang|Artikel|Paragraph|Schnitt|Stand|Stockwerk|Quartal|Band|Teil|Gebäude|Montag|Dienstag|Mittwoch|Donnerstag"
             r"|Freitag|Samstag|Sonntag|" + MONATE + r")\b)")
STRASSE2 = re.compile(r"\b(?:Am|An der|An den|An dem|Im|In der|In den|Auf dem|Auf der|Zum|Zur|Unter den|Unter der|Hinter dem|Hinter der|Beim|Vor dem)"
                      r"[ ]" + _KEIN_ORT + _GROSS + r"(?:[ ]" + _GROSS + r"){0,2}" + _NR)
PLZ_ORT = re.compile(r"(?:\b(?:D|DE|A|CH)[- ])?\b\d{5}[ ](?!(?:Euro|EUR|Schüler|Schülerinnen|Kinder|Personen|Stück|Menschen|Teilnehmer|Mitglieder|Einwohner)\b)"
                     r"(?:(?:Bad|Sankt|St\.|Markt|Groß|Klein|Ober|Unter|Hohen)[ ])?[A-ZÄÖÜ][\wäöüß\-]+"
                     r"(?:[ ](?:am|an der|an den|im|in der|bei|ob der|unter|auf der|vor der|a\.|i\.|b\.)[ ]?[A-ZÄÖÜ][\wäöüß\-]+)?")

# ---------------------------------------------------------------- Datum
# 12.05.2011, 3.11.10, 12.05., 2011-05-12, 12/05/2011, 12. Mai (2011)
_TAG, _MON = r"(?:0?[1-9]|[12]\d|3[01])", r"(?:0?[1-9]|1[0-2])"
DATUM = re.compile(
    r"\b\d{1,2}\.\s?\d{1,2}\.\s?(?:\d{4}|\d{2})\b"
    r"|\b(?:19|20)\d{2}-" + _MON + "-" + _TAG + r"\b"
    r"|(?<![\w/])" + _TAG + "/" + _MON + r"/(?:\d{4}|\d{2})(?![\w/])"
    r"|\b" + _TAG + r"\.[ ]?(?:" + MONATE + r")\b\.?(?:[ ](?:\d{4}|['’]\d{2}|\d{2}(?![\d.:]|[ ]Uhr)))?"
    r"|(?<![\w.])" + _TAG + r"\.[ ]?" + _MON + r"\.(?![\d\w])")

# ---------------------------------------------------------------- Wortlisten
# Anreden/Rollen, die nie als eigener Name gelten
ROLLEN = {"Herr", "Herrn", "Frau", "Hr", "Hrn", "Fr", "Dr", "Prof", "Dipl", "Mag", "Familie", "Fam", "Eheleute", "Sohn", "Sohnes", "Tochter", "Kind", "Kindes",
          "Schüler", "Schülerin", "Schülers", "Ihr", "Ihre", "Ihres", "Ihrer", "Ihren", "Ihrem",
          "Uns", "Wir", "Sie", "Hause", "Zuhause", "Eltern", "Mutter", "Vater"}

# Weitere Wörter, die die Namenserkennung fälschlich als Name oder Ort meldet.
# Nur Wörter aufnehmen, die praktisch nie Nachname sind (also nicht "Koch" oder "Schulz").
STOPP = ROLLEN | set("""
Elternbrief Elternbriefe Elternabend Elternvertreter Elternvertreterin Elternbeirat Nachteilsausgleich Klassenkonferenz
Schulleitung Schulleiter Schulleiterin Konrektor Konrektorin Rektor Rektorin Direktor Direktorin Sekretariat
Klassenlehrer Klassenlehrerin Klassenlehrers Klassenleitung Klassenleiter Klassenleiterin Fachlehrer Fachlehrerin
Lehrerin Lehrkraft Lehrkräfte Schulsozialarbeit Schulsozialarbeiter Schulsozialarbeiterin Schulbegleitung Klassenliste
Schülerliste Teilnehmerliste Notenliste Betreff Anlage Anlagen Datum Uhrzeit Ort Klasse Klassen Schule Gemeinschaftsschule
Grundschule Realschule Werkrealschule Gymnasium Hauptschule Gesamtschule Berufsschule Förderschule Kindergarten
Überprüfung Förderplan Förderziel Maßnahme Maßnahmen Beobachtung Beschluss Ergebnis Thema Themen Frage Antwort Pausenhof Hochachtungsvoll
Betrifft Cc Bcc Büro Vorfall Zeugin Zeuge Handys Mensa Kiosk Pausenhof Antrag Antragsteller Antragstellerin Rechnung Kunde Kundin
Kreditinstitut Kontoinhaber Kontoinhaberin Verwendungszweck Bankverbindung IBAN BIC Bank Konto
Gespräch Gesprächs Gespräche Protokoll Zeugnis Zeugnisse Klassenarbeit Klassenfahrt Schulausflug Ausflug Unterricht
Schulordnung Hausaufgaben Entschuldigung Einladung Information Hinweis Rückmeldung Termin Termine Anmeldung Abmeldung
Name Namen Vorname Vornamen Nachname Nachnamen Familienname Geburtsname Geburtsdatum Geburtsort Geburtstag Adresse
Anschrift Straße Hausnummer Wohnort Postleitzahl PLZ Telefon Telefonnummer Tel Mobil Handy Handynummer Fax E-Mail Email
Mail Erziehungsberechtigte Erziehungsberechtigter Erziehungsberechtigten Sorgeberechtigte Sorgeberechtigten
Ansprechpartner Ansprechpartnerin Unterschrift Bemerkung Bemerkungen Notiz Status Nummer Nr Kennzeichen Steuer-ID
Versichertennummer Kundennummer Wohnhaft Geboren Hallo Hi Hey Liebe Lieber Liebes Guten Tag Morgen Abend Moin Servus Sehr
Geehrte Geehrter Mit Freundlichen Freundliche Viele Beste Herzliche Schöne Grüße Grüßen Gruß Danke Vielen Dank Bitte LG VG MfG
Damen Herren Kollege Kollegen Kollegin Kolleginnen Kollegium Kinder Mädchen Jungen Team Alle Zusammen Freunde
Schülerinnen Lehrer Bruder Schwester Bruders Geschwister Oma Opa Tante Onkel Großeltern Mama Papa Mutti Vati
Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag Heute Gestern Morgen Deutsch Mathe Mathematik Englisch
Französisch Sport Musik Kunst Biologie Chemie Physik Geschichte Informatik Technik Religion Ethik Deutschland
Ich Du Er Es Ihnen Ihn Ihm Mein Meine Meinen Meinem Meiner Dein Deine Unser Unsere Unseren Unserem Der Die Das Den Dem Des
Ein Eine Einen Einem Einer Und Oder Aber Auch Wenn Weil Dass Als Am Im In An Auf Zu Zum Zur Von Vom Vor Nach Seit Bei Beim
Für Gegen Ohne Über Unter Wie Was Wer Wo Wann Warum Dies Diese Dieser Dieses Ja Nein Nicht Noch Nun Leider Gerne
""".split()) | set(MONATE.split("|")) - {"August", "Jan", "April", "Juli", "Mai"}
_STOPP_KLEIN = {w.lower() for w in STOPP} - {"jan", "mai"}
# Zusammensetzungen aus dem Schulalltag: "Elterngespräch", "Klassenfahrten", "Schulsozialarbeiterin"
_SCHULWORT = re.compile(
    r"(?:Klassen|Schul|Schüler|Eltern|Lehrer|Fach|Sport|Zeugnis|Förder|Lern|Unterrichts|Prüfungs|Noten|Kurs|Jahrgangs|Berufs|Telefon|Haus|Beratungs)"
    r"\w*?(?:gespräche?s?|abende?s?|liste|listen|briefe?s?|konferenz(?:en)?|leitung(?:en)?|leiter(?:in|innen|s)?|lehrer(?:in|innen|s|n)?|lehrkr[aä]fte?"
    r"|fahrt(?:en)?|arbeit(?:en)?|arbeiter(?:in|innen|s)?|vertretung|vertreter(?:in|innen)?|plan|pläne|stunden?|zimmer|raum|sprecher(?:in|innen)?|hof"
    r"|unterricht(?:s)?|jahr(?:es)?|ordnung|amt|berat(?:er|erin|ung)|bericht|plätze?|begleit(?:er|erin|ung)|psycholog(?:e|in)|aufgaben?|notizen?)")

# Wörter, auf die nach "Frau/Herr" noch der eigentliche Name folgt (oder gar keiner)
AMT = {"Rektor", "Rektorin", "Konrektor", "Konrektorin", "Direktor", "Direktorin", "Doktor", "Professor", "Professorin",
       "Kollege", "Kollegen", "Kollegin", "Präsident", "Präsidentin", "Minister", "Ministerin", "Bürgermeister",
       "Bürgermeisterin", "Oberbürgermeister", "Oberbürgermeisterin", "Schulleiter", "Schulleiterin", "Klassenlehrer",
       "Klassenlehrerin", "Vater", "Mutter", "Nachbar", "Nachbarin", "Mag", "Ing", "Dipl", "Prof", "Dr", "Studienrat",
       "Studienrätin", "Oberstudienrat", "Oberstudienrätin", "Studiendirektor", "Studiendirektorin", "Pfarrer", "Pfarrerin"}

# Namen/Ausdrücke, die die Bibliothek gar nicht erst melden soll
ALLOW = ["Ihres Sohnes", "Ihrer Tochter", "Ihres Kindes"]

_PARTIKEL = r"(?:von|vom|van|de|der|den|dem|zu|zum|zur|al|el|bin|ibn|ten|ter|di|da|dos|del|della|la|le|du)"
_WORT = r"[^\W\d_](?:[\w'’]*[\w])?(?:-[^\W\d_][\w'’]*)*"
_GWORT = r"(?=[^\W\d_])(?-i:(?![a-zäöüß]))" + _WORT  # großgeschriebenes Wort, auch É, Ş, Ö …
_NAME = r"(?:" + _PARTIKEL + r"[ ]){0,3}" + _GWORT

ANREDE = re.compile(r"\b(?:Frau|Herrn?|Hr\.|Fr\.|Fam\.|Familie|Eheleuten?|Fräulein|Dr\.|Prof\.)(?=\s)")
_TITEL = re.compile(r"(?:Dr|Prof|Dipl|Mag|Ing|med|phil|rer|nat|jur|h|c|dent|vet|paed|theol|habil)\.(?:-Ing\.)?[ ]?")
# "Mit freundlichen Grüßen\nT. Reinhardt", "LG Thomas"
GRUSS = re.compile(r"(?:Grüßen|Grüssen|Grüße|Grüsse|Gruß|Gruss|\bLG|\bVG|\bMfG|\blg|\bvg)[ ]?[,!.]?(?:[ ]*\n\s*|[ ]+)"
                   r"(?:i\.[ ]?[AV]\.[ ]?)?(?P<wert>(?:(?:[A-ZÄÖÜ][a-z]?\.[ ]?)|(?:" + _NAME + r"[ ]?)){1,4})(?=[ ]*(?:\n|$|,|\())")
GRUSS_KLEIN = re.compile(r"\b(?:lg|vg|LG|VG|gruß|grüße)[ ]?,?[ \n]+(?P<wert>[a-zäöüß]{3,})[ ]*(?=\n|$)")
# "Hallo Lena,", "Liebe Mia und lieber Jonas,"
GRUSSANREDE = re.compile(r"\b(?:Hallo|Hi|Hey|Liebe[rs]?|liebe[rs]?|Guten (?:Tag|Morgen|Abend)|Moin|Servus)[ ](?P<wert>" + _GWORT
                         + r"(?:[ ]" + _GWORT + r")?)(?=[ ]*[,!\n]|[ ]und[ ])")
# "Name: Lena Müller", "Mutter: Keller, Sabine"
_FELDNAME = (r"(?:Name|Vorname|Nachname|Familienname|Geburtsname|Vor- und Nachname|Name,? Vorname|Name des Kindes|Name der Schülerin"
             r"|Name des Schülers|Schüler|Schülerin|Schüler/in|Schüler\*in|Schüler:in|Schüler\(in\)|Kind|Mutter|Vater|Eltern"
             r"|Klassenlehrer|Klassenlehrerin|Klassenlehrkraft|Lehrer|Lehrerin|Lehrkraft|Schulleiter|Schulleiterin|Schulleitung"
             r"|Erziehungsberechtigter?n?|Erziehungsberechtigte\(r\)|Sorgeberechtigter?n?|Ansprechpartner|Ansprechpartnerin|Kontaktperson"
             r"|Unterschrift|Kontoinhaber|Kontoinhaberin|Patient|Patientin|Teilnehmer|Teilnehmerin|Protokollant|Protokollantin|Protokoll"
             r"|Teilnehmende|Anwesend|Anwesende|Absender|Empfänger|Von|An|Cc)")
FELD = re.compile(r"(?m)(?:^|(?<=[|;\t]))[ ]*" + _FELDNAME + r"[ ]?:[ \t]*(?P<wert>[^\n|;\t<@]{2,120})")
# "Müller, Lena" / "3. von der Heide, Paul" / "Müller; Lena" als ganze Zeile oder Zeilenanfang einer Tabelle
LISTE = re.compile(r"(?m)^[ ]*(?:[-•*]|\d{1,3}[.)]?)?[ \t]*(?P<nach>" + _NAME + r"(?:[ ]" + _GWORT + r")?)[ ]?(?P<sep>[,;\t])[ ]?"
                   r"(?P<vor>" + _GWORT + r"(?:[ ]" + _GWORT + r"){0,2})[ ]*(?=$|[,;\t|(]|[ ]\d)")
_NAMENSKOPF = re.compile(r"(?i)^(?:(?:vor|nach|familien|geburts|ruf)?name[n]?(?:,? ?vorname)?|schüler(?:in|/in|\*in|:in|\(in\)|innen)?|kind|mutter|vater"
                         r"|eltern(?:teil)?|erziehungsberechtigter?n?|sorgeberechtigter?n?|lehrkraft|lehrer(?:in)?|klassenlehrer(?:in)?"
                         r"|ansprechpartner(?:in)?|teilnehmer(?:in|innen)?|name des kindes)$")

# Reihenfolge = Vorrang: was eine Regel belegt, sehen die folgenden nicht mehr
RULES = [("Mail", MAIL), ("IBAN", IBAN), ("Nummer", KENNUNG), ("BIC", BIC), ("Datum", DATUM), ("Strasse", STRASSE),
         ("Strasse", STRASSE2), ("PLZ_Ort", PLZ_ORT), ("Telefon", TELEFON), ("Kennzeichen", KENNZEICHEN), ("Nummer", LANGE_NUMMER)]
ARTEN = ["Name", "Adresse", "Telefon", "Mail", "IBAN", "BIC", "Strasse", "PLZ_Ort", "Datum", "Kennzeichen", "Nummer",
         "Kreditkarte", "Zusatz"]
PLATZHALTER = re.compile(r"<(?:" + "|".join(ARTEN) + r")_\d+>")
_AUS_BIBLIOTHEK = {"PERSON": "Name", "LOCATION": "Adresse", "PHONE_NUMBER": "Telefon", "EMAIL_ADDRESS": "Mail",
                   "CREDIT_CARD": "Kreditkarte"}


# ---------------------------------------------------------------- Stellen sammeln
class Stellen:
    """Überschneidungsfreie Fundstellen (Anfang, Ende, Art) im Originaltext."""

    def __init__(self, text):
        self.text = text
        self.liste = []
        self.belegt = bytearray(len(text))

    def maskiert(self):
        """Text gleicher Länge, in dem belegte Zeichen für Regeln unsichtbar sind."""
        return "".join("\0" if b else c for c, b in zip(self.text, self.belegt))

    def frei(self, a, e):
        """Teilstücke von a..e, die weder belegt sind noch über ein Zeilenende reichen."""
        start = None
        for i in range(a, e + 1):
            zu = i == e or self.belegt[i] or self.text[i] == "\n"
            if zu and start is not None:
                yield start, i
                start = None
            elif not zu and start is None:
                start = i

    def setzen(self, a, e, art):
        if a < e and not any(self.belegt[a:e]):
            self.liste.append((a, e, art))
            self.belegt[a:e] = b"\1" * (e - a)


def _ist_stopp(wort):
    kern = wort.strip(".,;:!?()\"'„“”»«*_")
    return not kern or kern in STOPP or kern.lower() in _STOPP_KLEIN or _SCHULWORT.fullmatch(kern) is not None


def _telefon_ok(wert):
    ziffern = sum(c.isdigit() for c in wert)
    return 6 <= ziffern <= 15 and not re.fullmatch(r"0\d?[.]\d+", wert)


def _regeln(st):
    for m in PLATZHALTER.finditer(st.text):  # schon vorhandene Platzhalter nicht anfassen
        st.setzen(m.start(), m.end(), None)
    for art, rx in RULES:
        for m in rx.finditer(st.maskiert()):
            a, e = m.span("wert") if "wert" in rx.groupindex else m.span()
            if art == "Telefon" and not _telefon_ok(m.group(0)):
                continue
            if art == "Telefon" and m.group(0).startswith("(") and ")" not in m.group(0):
                a += 1
            if art == "Strasse":  # "Wohnhaft Marktplatz 3" -> nur "Marktplatz 3"
                while (w := re.match(r"(\S+)[ ]", st.text[a:e])) and _ist_stopp(w.group(1)) \
                        and w.group(1) not in ("Am", "An", "Im", "In", "Auf", "Zum", "Zur", "Unter", "Beim", "Vor"):
                    a += w.end()
            st.setzen(a, e, art)


def _namen_in(st, a, e):
    """Aus einem Bereich die reinen Namen setzen: Rollen, Satzzeichen und Zeilenenden trennen."""
    for x, y in list(st.frei(a, e)):
        lauf = None
        for w in re.finditer(r"[^\W_][\w'’.-]*|\S", st.text[x:y]):
            ws, we = x + w.start(), x + w.end()
            wort = w.group(0)
            klein_partikel = re.fullmatch(_PARTIKEL, wort)
            initiale = re.fullmatch(r"[^\W\d_][a-z]?\.", wort) and wort not in ("Dr.", "Hr.", "Fr.", "Ing.", "Nr.")
            gut = wort[0].isalpha() and (klein_partikel or initiale or not _ist_stopp(wort)) \
                and not re.fullmatch(r"(?:und|oder|sowie|mit|für|ist|hat)", wort)
            if gut and not initiale:
                while we > ws and st.text[we - 1] in ".'’-":
                    we -= 1
            if gut:
                lauf = (lauf[0], we) if lauf else (None if klein_partikel and not _folgt_name(st, we, y) else (ws, we))
            if (not gut or we < x + w.end()) and lauf:
                _name_setzen(st, *lauf)
                lauf = None
        if lauf:
            _name_setzen(st, *lauf)


def _folgt_name(st, a, e):
    return re.match(r"[ ](?:" + _PARTIKEL + r"[ ])*" + _GWORT, st.text[a:e]) is not None


def _name_setzen(st, a, e):
    # Partikel oder Initiale am Ende gehören nicht zum Namen
    while (w := re.search(r"[ ]" + _PARTIKEL + r"$", st.text[a:e])):
        e = a + w.start()
    if sum(c.isalpha() for c in st.text[a:e]) >= 2:
        st.setzen(a, e, "Name")


def _anreden(st, wortart):
    """Name nach "Frau", "Herrn", "Familie", "Dr." usw., auch wenn ihn kein Sprachmodell erkennt."""
    t = st.text
    for m in ANREDE.finditer(t):
        anrede = m.group(0)
        pos = m.end()
        pos += re.match(r"[ ]*\n?[ ]*", t[pos:]).end()
        while True:  # Titel und Ämter überspringen
            if (w := _TITEL.match(t, pos)):
                pos = w.end()
            elif (w := re.compile(_GWORT + r"[ ]").match(t, pos)) and w.group(0).strip() in AMT:
                pos = w.end()
            else:
                break
        erst = re.compile(_NAME).match(t, pos)
        if not erst:
            continue
        wort = erst.group(0).split(" ")[-1]
        if wort in AMT or (_ist_stopp(wort) and wort not in {"Schüler", "Lehrer", "Sport", "Kunst", "Morgen", "Abend"}):
            continue
        davor = re.search(r"\b(?:[Dd]ie|[Dd]er|[Ee]ine|[Ee]iner|[Kk]eine|[Mm]eine|[Mm]einer|[Ii]hre|[Ii]hrer|[Dd]eine|[Ss]eine|[Ss]einer|[Jj]ede|[Uu]nsere)[ ]$", t[:m.start()])
        if (davor or anrede in ("Familie", "Eheleute", "Eheleuten")) and wortart(erst.end() - len(wort)) in ("NOUN", "VERB", "ADJ", "ADV"):
            continue
        e = erst.end()
        weiter = re.compile(r"[ ]" + _NAME)
        for _ in range(3):  # weitere Namensteile nur, wenn sie Eigennamen sind
            w = weiter.match(t, e)
            if not w or _ist_stopp(w.group(0).split(" ")[-1]):
                break
            letztes = w.end() - len(w.group(0).split(" ")[-1])
            if wortart(letztes) != "PROPN":
                break
            e = w.end()
        _namen_in(st, pos, e) if not any(st.belegt[pos:e]) else None


@functools.lru_cache(maxsize=None)
def _vornamen():
    zeilen = (Path(__file__).resolve().parent / "vornamen.txt").read_text(encoding="utf-8").splitlines()
    return frozenset(n for z in zeilen if not z.startswith("#") for n in z.split())


def _bekannte_vornamen(st, wortart):
    """Häufige Vornamen aus der Liste, samt direkt folgendem Nachnamen ("Finn Berger")."""
    t = st.text
    for m in re.finditer(r"(?<![\w-])" + _GWORT, t):
        wort = m.group(0)
        if not (wort in _vornamen() or (wort.endswith("s") and wort[:-1] in _vornamen()) or wort.split("-")[0] in _vornamen()):
            continue
        a, e = m.span()
        w = re.compile(r"[ ]" + _NAME).match(t, e)
        if w and wort in _vornamen():
            letztes = w.group(0).split(" ")[-1]
            if not _ist_stopp(letztes) and wortart(w.end() - len(letztes)) == "PROPN":
                e = w.end()
        if wort not in _vornamen() and wort.endswith("s") and wort[:-1] in _vornamen():
            e -= 1  # "Finns Tasche" -> "<Name_1>s Tasche"
        if not any(st.belegt[a:e]):
            st.setzen(a, e, "Name")


def _formular(st, erkannt):
    """Namen in Formularfeldern, Grußformeln, Listen und Tabellenspalten."""
    t = st.text
    for m in FELD.finditer(t):
        wert = m.group("wert")
        if re.match(r"[ ]*" + _NAME, wert):
            ende = re.match(r"[ ]*(?:(?:" + _NAME + r"|[A-ZÄÖÜ]\.|Dr\.|Prof\.)(?:[ ]*(?:,|/|&|und)?[ ]*)){1,12}", wert)
            _namen_in(st, m.start("wert"), m.start("wert") + (ende.end() if ende else len(wert)))
    for m in list(GRUSS.finditer(t)) + list(GRUSS_KLEIN.finditer(t)):
        _namen_in(st, *m.span("wert"))
    zeilen = [m for m in LISTE.finditer(t)
              if not any(_ist_stopp(w) for w in (m.group("nach") + " " + m.group("vor")).split() if not re.fullmatch(_PARTIKEL, w))]
    for m in zeilen:  # einzelne Zeile nur, wenn der Vorname als Name bekannt ist
        if len(zeilen) >= 2 or erkannt(*m.span("vor")):
            _namen_in(st, *m.span("nach"))
            _namen_in(st, *m.span("vor"))
    _spalten(st)


def _spalten(st):
    """Tabellen: Unter einer Kopfzelle wie "Name" oder "Vorname" steht in jeder Zeile ein Name."""
    kopf, trenner, pos = None, None, 0
    for zeile in st.text.split("\n"):
        t = next((z for z in ("|", "\t", ";") if zeile.count(z) >= 1), None)
        if t is None or (trenner and t != trenner):
            kopf = trenner = None
        else:
            zellen = zeile.split(t)
            if kopf is None:
                treffer = [i for i, z in enumerate(zellen) if _NAMENSKOPF.match(z.strip())]
                if treffer:
                    kopf, trenner = treffer, t
            else:
                a = pos
                for i, z in enumerate(zellen):
                    if i in kopf and re.match(r"\s*" + _NAME, z):
                        _namen_in(st, a, a + len(z))
                    a += len(z) + 1
        pos += len(zeile) + 1


def _namensteile(st, bekannte=()):
    """Teile erkannter Namen auch einzeln ersetzen.

    Wird "Sabine Müller" erkannt, bleibt sonst "Frau Müller" an anderer Stelle
    stehen. Der Genitiv ("Lenas") behält sein s: "<Name_1>s Mutter".
    """
    werte = {st.text[a:e] for a, e, art in st.liste if art == "Name"} | set(bekannte)
    teile = set()
    for wert in werte:
        if len(wert) >= 3:
            teile.add(wert)
        teile.update(t for t in re.findall(_WORT, wert) if t[0].isupper() and len(t) >= 3 and not _ist_stopp(t))
        for t in re.findall(_WORT, wert):  # Doppelnamen: "Schneider-Vogt" -> auch "Vogt"
            if "-" in t:
                teile.update(h for h in t.split("-") if len(h) >= 4 and h[0].isupper() and not _ist_stopp(h))
    # Genitiv zurückschneiden, wenn die Grundform auch bekannt ist
    neu = []
    for a, e, art in st.liste:
        w = st.text[a:e]
        if art == "Name" and w.endswith("s") and w[:-1] in teile:
            st.belegt[e - 1] = 0
            e -= 1
        neu.append((a, e, art))
    st.liste = neu
    teile = {t for t in teile if not (t.endswith("s") and t[:-1] in teile)}
    for a, e in _vorkommen(st.maskiert(), teile, genitiv=True):
        st.setzen(a, e, "Name")


def _vorkommen(text, begriffe, genitiv=False):
    """Alle Stellen, an denen einer der Begriffe als ganzes Wort steht, längste zuerst.

    Ein Durchgang über den Text, damit auch lange Texte mit vielen Namen schnell bleiben.
    """
    nach_anfang, rest = {}, []
    for b in begriffe:
        m = re.match(r"\w+", b)
        if m:
            nach_anfang.setdefault(m.group(0), []).append(b)
        else:
            rest.append(b)
    funde = []
    for m in re.finditer(r"\w+", text):
        wort, a = m.group(0), m.start()
        kandidaten = nach_anfang.get(wort, ())
        if genitiv:  # "Lenas" enthält "Lena"; "Müller2" ist oft "Müller" mit Fußnotenzeichen
            ohne = wort.rstrip("0123456789")
            for kurz in {ohne, ohne[:-1] if ohne.endswith("s") else ohne} - {wort, ""}:
                kandidaten = [*kandidaten, *(b for b in nach_anfang.get(kurz, ()) if b == kurz)]
        for b in kandidaten:
            e = a + len(b)
            if text.startswith(b, a) and _wortende(text, e, genitiv):
                funde.append((a, e))
    for b in rest:  # beginnt mit einem Satzzeichen, z. B. von Hand markiert
        funde += [(m.start(), m.end()) for m in re.finditer(re.escape(b), text) if _wortende(text, m.end(), genitiv) or not b[-1].isalnum()]
    return sorted(funde, key=lambda f: (f[0] - f[1], text[f[0]:f[1]], f[0]))


def _wortende(text, e, genitiv):
    if genitiv and text[e:e + 1] == "s" and not _wortzeichen(text, e + 1, True):
        return True
    return not _wortzeichen(text, e, genitiv)


def _wortzeichen(text, i, ziffer_trennt=False):
    if i >= len(text) or (ziffer_trennt and text[i].isdigit() and not text[i - 1].isdigit()):
        return False
    return text[i].isalnum() or text[i] == "_"


# ---------------------------------------------------------------- Sprachmodelle
def _offline():
    """E-Mail-Erkennung (tldextract) soll keine Liste aus dem Internet laden."""
    import tldextract
    if not getattr(tldextract, "_anon_offline", False):
        tldextract.extract = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)
        tldextract._anon_offline = True


def _modelle():
    """Vorhandene deutsche Sprachmodelle; ist beides da, laufen beide,
    weil jedes Namen findet, die das andere übersieht."""
    import kompakt
    import spacy
    da = {"klein": kompakt.vorhanden(), **{g: spacy.util.is_package(f"de_core_news_{g}") for g in ("lg", "sm")}}
    if da["klein"]:  # verkleinerte Fassung des großen Modells (App-Version), ersetzt "lg"
        da["lg"] = False
    return [g for g, ok in da.items() if ok] or ["sm"]


@functools.lru_cache(maxsize=None)
def _analysator(groesse, language="de"):
    """Lädt ein Sprachmodell einmal und behält es im Arbeitsspeicher."""
    from prompt_anonymizer import PromptAnonymizer
    _offline()
    optionen = dict(languages=[language], allow_list=ALLOW, entities=list(_AUS_BIBLIOTHEK))
    if groesse == "klein":
        import kompakt

        class Klein(PromptAnonymizer):
            def _model_name(self, language):
                return str(kompakt.ORDNER)

            def _ensure_models(self):
                pass

        pa = Klein(**optionen)
    else:
        pa = PromptAnonymizer(model_size=groesse, **optionen)
    pa.anonymize("Probe", language=language)  # Modell jetzt laden, nicht erst beim ersten Text
    pa.analyzer.nlp_engine.nlp[language] = _Merker(pa.analyzer.nlp_engine.nlp[language])
    return pa


class _Merker:
    """Merkt sich das letzte Ergebnis, damit ein Modell denselben Text nicht zweimal liest."""

    def __init__(self, nlp):
        self._nlp, self._text, self._dok = nlp, None, None

    def __call__(self, text, *a, **k):
        if text != self._text:
            self._dok, self._text = self._nlp(text, *a, **k), text
        return self._dok

    def vergessen(self):
        self._text = self._dok = None

    def __getattr__(self, name):
        return getattr(self._nlp, name)


ABSCHNITT = 60_000  # Zeichen, die ein Modell auf einmal liest (hält den Arbeitsspeicher klein)


def _abschnitte(text):
    """Langen Text an Zeilenenden (zur Not an Leerzeichen) teilen: (Anfang, Stück)."""
    a = 0
    while a < len(text):
        e = min(a + ABSCHNITT, len(text))
        if e < len(text):
            e = max(text.rfind("\n", a + ABSCHNITT // 2, e), text.rfind(" ", a + ABSCHNITT - 500, e) if "\n" not in text[a + ABSCHNITT // 2:e] else -1) + 1 or e
        yield a, text[a:e]
        a = e


def vorladen():
    for groesse in _modelle():
        _analysator(groesse)


def _modell_treffer(text, language):
    """Fundstellen beider Modelle; überlappende werden vereinigt (lieber zu viel als zu wenig)."""
    roh, arten = [], {}
    for groesse in reversed(_modelle()):  # das große Modell zuletzt: es hat bei den Wortarten das letzte Wort
        pa = _analysator(groesse, language)
        nlp = pa.analyzer.nlp_engine.nlp[language]
        for ab, stueck in _abschnitte(text):
            if not stueck.strip():
                continue
            for s in pa.anonymize(stueck, language=language).entities:
                if s.entity_type in _AUS_BIBLIOTHEK:
                    roh.append([ab + s.start, ab + s.end, _AUS_BIBLIOTHEK[s.entity_type]])
            arten.update({ab + tok.idx: tok.pos_ for tok in nlp(stueck)})
        nlp.vergessen()  # keine Textreste im Speicher behalten
    vereint = []
    for a, e, art in sorted(roh, key=lambda r: (r[0], -r[1])):
        if vereint and a < vereint[-1][1]:
            alt = vereint[-1]
            if "Name" in (art, alt[2]):
                alt[2] = "Name"
            alt[1] = max(alt[1], e)
        else:
            vereint.append([a, e, art])
    return vereint, lambda pos: arten.get(pos, "PROPN")


# ---------------------------------------------------------------- Ersetzen
def _naechste_nr(mapping, art="Name"):
    nummern = [int(k[len(art) + 2:-1]) for k in mapping if re.fullmatch(rf"<{art}_\d+>", k)]
    return max(nummern, default=0) + 1


def _zuordnen(st, bestand=None):
    """Jeder Fundstelle ihren Platzhalter geben. Bekannte Werte behalten ihren.
    Gibt ([(Anfang, Ende, Platzhalter)], Zuordnung) zurück."""
    mapping = dict(bestand or {})
    wert_zu_ph, zaehler = {}, {}
    # Platzhalter, die schon im Text stehen, dürfen nicht neu vergeben werden
    for ph in list(mapping) + PLATZHALTER.findall(st.text):
        art, _, nr = ph[1:-1].rpartition("_")
        zaehler[art] = max(zaehler.get(art, 0), int(nr))
    for ph, wert in mapping.items():
        wert_zu_ph.setdefault((ph[1:].rpartition("_")[0], wert), ph)
    stellen = []
    for a, e, art in sorted(st.liste, key=lambda s: s[0]):
        if art is None:
            continue
        wert = st.text[a:e]
        ph = wert_zu_ph.get((art, wert))
        if ph is None:
            zaehler[art] = zaehler.get(art, 0) + 1
            ph = wert_zu_ph[(art, wert)] = f"<{art}_{zaehler[art]}>"
            mapping[ph] = wert
        stellen.append((a, e, ph))
    return stellen, mapping


def einsetzen(text, stellen):
    """Stellen (Anfang, Ende, neuer Text) in einem Schritt austauschen."""
    teile, pos = [], 0
    for a, e, neu in stellen:
        teile += [text[pos:a], neu]
        pos = e
    return "".join(teile) + text[pos:]


def _ersetzen(st, bestand=None):
    stellen, mapping = _zuordnen(st, bestand)
    return einsetzen(st.text, stellen), mapping


def _pre_pass(text):
    """Nur die festen Regeln, ohne Sprachmodell."""
    st = Stellen(text)
    _regeln(st)
    return _ersetzen(st)


def anonymize(text, language="de", bestand=None):
    """Text anonymisieren. Gibt (anonymer Text, Zuordnung) zurück.

    bestand: Zuordnung aus früheren Texten. Sie bleibt gültig und wird erweitert,
    damit sich auch Antworten zu älteren Texten richtig zurückübersetzen lassen.
    """
    text = text.replace("\r\n", "\n")
    stellen, mapping = finden(text, language, bestand)
    return einsetzen(text, stellen), mapping


def finden(text, language="de", bestand=None, trenner=()):
    """Wie anonymize, gibt aber die Fundstellen zurück: ([(Anfang, Ende, Platzhalter)], Zuordnung).

    trenner: Positionen, über die keine Fundstelle reichen darf (Word: Tabulatoren, Zellgrenzen).
    """
    st = Stellen(text)
    if text.strip():
        _regeln(st)
        treffer, wortart = _modell_treffer(text, language)
        namen = [(a, e) for a, e, art in treffer if art == "Name"]
        _anreden(st, wortart)
        for m in GRUSSANREDE.finditer(text):
            if wortart(m.start("wert")) == "PROPN":
                _namen_in(st, *m.span("wert"))
        _formular(st, lambda a, e: any(x < e and a < y for x, y in namen))
        for a, e, art in treffer:
            if art == "Name":
                _namen_in(st, a, e)
        _bekannte_vornamen(st, wortart)
        for a, e, art in treffer:
            if art != "Name":
                for x, y in list(st.frei(a, e)):
                    if art != "Adresse" or " " in text[x:y].strip() or wortart(x) != "NOUN":
                        _sonstiges(st, x, y, art)
        _namensteile(st, [w for ph, w in (bestand or {}).items() if ph.startswith("<Name_")])
        _zusatz(st, bestand)
    if trenner:
        _teilen(st, trenner)
    return _zuordnen(st, bestand)


def finden_bekannte(text, bestand):
    """Technische Zeichenketten (Linkziele, Feldbefehle): nur Mail, Telefon und schon bekannte Werte."""
    st = Stellen(text)
    for m in PLATZHALTER.finditer(text):
        st.setzen(m.start(), m.end(), None)
    for m in MAIL.finditer(st.maskiert()):
        st.setzen(m.start(), m.end(), "Mail")
    for m in TELEFON.finditer(st.maskiert()):
        if _telefon_ok(m.group(0)):
            st.setzen(m.start(), m.end(), "Telefon")
    _zusatz(st, bestand)
    arten = {w: ph[1:].rpartition("_")[0] for ph, w in reversed(list(bestand.items())) if len(w) >= 3}
    for a, e in _vorkommen(st.maskiert(), arten, genitiv=True):
        st.setzen(a, e, arten[text[a:e]])
    return _zuordnen(st, bestand)


def _zusatz(st, bestand):
    """Von Hand ergänzte Begriffe weiter ersetzen."""
    werte = {w for ph, w in (bestand or {}).items() if ph.startswith("<Zusatz_")}
    for a, e in _vorkommen(st.maskiert(), werte) if werte else ():
        st.setzen(a, e, "Zusatz")


def _teilen(st, trenner):
    trenner, liste = set(trenner), []
    for a, e, art in st.liste:
        von = a
        for i in range(a, e + 1):
            if i == e or i in trenner:
                stueck = st.text[von:i]
                von += len(stueck) - len(stueck.lstrip())
                if stueck.strip():
                    liste.append((von, von + len(stueck.strip()), art))
                von = i + 1
    st.liste = liste


def _sonstiges(st, a, e, art):
    """Fund der Bibliothek, der kein Name ist: Ränder säubern, Allerweltswörter stehen lassen."""
    stueck = st.text[a:e]
    while (m := re.match(r"\W+|(\S+)(?:\s+|$)", stueck)) and (m.group(1) is None or _ist_stopp(m.group(1))):
        a += m.end()
        stueck = st.text[a:e]
        if not stueck:
            return
    while (m := re.search(r"\s+(\S+)$|[^\w)]+$", stueck)) and (m.group(1) is None or _ist_stopp(m.group(1))):
        e -= len(m.group(0))
        stueck = st.text[a:e]
    if art == "Adresse" and not any(c.isalpha() for c in stueck):
        return
    if len(stueck) >= 2:
        st.setzen(a, e, art)


# ---------------------------------------------------------------- Zurückübersetzen
def _tolerant(mapping):
    """Findet Platzhalter auch, wenn die KI sie leicht verändert hat:
    <name_1>, < Name_1 >, \\<Name\\_1\\>, &lt;Name_1&gt;, [Name_1], Name_1"""
    arten = sorted({k[1:].rpartition("_")[0] for k in mapping} | set(ARTEN), key=len, reverse=True)
    art = "(" + "|".join(re.escape(a).replace("_", r"[\\ ]?_") for a in arten) + ")"
    kern = art + r"[\\ ]{0,2}_?[ ]?(\d+)"
    return re.compile(r"(?:\\?<|&lt;|\[)[ ]?" + kern + r"[ ]?(?:\\?>|&gt;|\])|(?<![\w<\[])" + art + r"\\?_(\d+)(?!\w)", re.I)


def _schluessel(m, mapping):
    art = (m.group(1) or m.group(3)).replace("\\", "").replace(" ", "")
    nr = m.group(2) or m.group(4)
    genau = f"<{art}_{int(nr)}>"
    if genau in mapping:
        return genau
    return next((k for k in mapping if k.lower() == genau.lower()), None)


def finden_platzhalter(text, mapping):
    """Fundstellen bekannter Platzhalter: [(Anfang, Ende, echter Wert)]"""
    funde = []
    for m in _tolerant(mapping).finditer(text):
        k = _schluessel(m, mapping)
        if k:  # "\\<Name\\_1>" kommt von der KI, in "C:\\<Name_1>" gehört der Schrägstrich zum Text
            a = m.start() + (m.group(0).startswith("\\") and "\\" not in m.group(0)[1:])
            funde.append((a, m.end(), mapping[k]))
    return funde


def deanonymize(text, mapping):
    return einsetzen(text, finden_platzhalter(text, mapping))


def unbekannte_platzhalter(text, mapping):
    """Platzhalter in einer KI-Antwort, zu denen es keinen echten Wert gibt."""
    return sorted({m.group(0) for m in _tolerant(mapping).finditer(text) if _schluessel(m, mapping) is None})


def ergaenzen(text, wert, mapping, art="Zusatz"):
    """Einen übersehenen Begriff von Hand ersetzen: überall im (schon anonymen) Text."""
    wert = wert.strip()
    if not wert or PLATZHALTER.search(wert):
        raise ValueError("Bitte ein Wort markieren, das noch im Klartext steht.")
    mapping = dict(mapping)
    ph = next((k for k, v in mapping.items() if v == wert), None)
    if ph is None:
        ph = f"<{art}_{_naechste_nr(mapping, art)}>"
        mapping[ph] = wert
    links = r"(?<!\w)" if wert[0].isalnum() else ""
    rechts = r"(?!\w)" if wert[-1].isalnum() else ""
    stuecke = re.split("(" + PLATZHALTER.pattern + ")", text)
    rx = re.compile(links + re.escape(wert) + rechts)
    return "".join(s if i % 2 else rx.sub(lambda m: ph, s) for i, s in enumerate(stuecke)), mapping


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
        with open(a.file, "rb") as f:
            text = extract_text(a.file, f.read())
    if a.mode == "anonymize":
        out, mapping = anonymize(text)
        with open(a.mapping, "w", encoding="utf-8") as f:
            json.dump(mapping, f, ensure_ascii=False, indent=2)
        print(out)
        print("\n--- Kontrolle: ersetzt wurde ---", file=sys.stderr)
        for k, v in mapping.items():
            print(f"{k:16} <- {v}", file=sys.stderr)
    else:
        with open(a.mapping, encoding="utf-8") as f:
            mapping = json.load(f)
        print(deanonymize(text, mapping))
        for ph in unbekannte_platzhalter(text, mapping):
            print(f"Achtung: {ph} ist nicht in der Zuordnung.", file=sys.stderr)


if __name__ == "__main__":
    main()
