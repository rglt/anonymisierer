"""Schultypische Beispieltexte. Alle Personen, Adressen und Nummern sind frei erfunden.

Je Beispiel: (Text, was verschwinden muss, was stehen bleiben soll). Übersehene Angaben
sind ein Fehler; zu viel Ersetztes ist nur lästig und wird darum großzügiger geprüft.
"""
import re

import pytest

pytest.importorskip("prompt_anonymizer")
spacy = pytest.importorskip("spacy")
if not all(spacy.util.is_package(f"de_core_news_{g}") for g in ("lg", "sm")):
    pytest.skip("braucht beide deutschen spaCy-Modelle", allow_module_level=True)

from anon import anonymize, deanonymize

BEISPIELE = [
("""Sehr geehrte Frau Dr. Schneider-Vogt,

Ihr Sohn Emil (geb. 12.05.2013, Klasse 7b) hat am Montag gefehlt. Emils Klassenlehrerin, Frau Öztürk, hat Sie unter 0171 2345678 nicht erreicht.
Emil wohnt in der Lindenstraße 14, 72070 Tübingen. Bitte schreiben Sie an sekretariat@probe-schule.de.

Mit freundlichen Grüßen
Thomas Reinhardt
Schulleiter""", ["Schneider", "Vogt", "Emil", "12.05.2013", "Öztürk", "0171", "Lindenstraße", "72070", "Tübingen", "sekretariat@", "Thomas", "Reinhardt"],
 ["Sehr geehrte Frau Dr.", "Ihr Sohn", "Klassenlehrerin", "Schulleiter", "Klasse 7b", "Montag"]),
("Tel. 07071 123456, mobil 0171/2345678, +49 7071 99887-0, 07071-123456, (07071) 123456, 0049 171 2345678", ["07071", "0171", "99887", "123456", "2345678"], ["Tel.", "mobil"]),
("Geboren 2013-05-12, am 12. Mai, 12/05/2013, 12.05.13 und 3. März 2014, Abgabe am 14.06. in Raum 12.", ["2013", "12. Mai", "12/05", "12.05.13", "3. März", "14.06."], ["Raum 12", "Abgabe", "Geboren"]),
("IBAN DE89370400440532013000 und de89 3704 0044 0532 0130 00, AT61 1904 3002 3457 3201", ["3704", "0130", "1904", "de89"], ["IBAN"]),
("Wohnhaft Marktplatz 3, Am Kirchberg 12, Lange Straße 5, An der Alten Mühle 7, D-72070 Tübingen, 72574 Bad Urach, 73230 Kirchheim unter Teck", ["Marktplatz", "Kirchberg", "Lange", "Mühle", "72070", "Tübingen", "Urach", "Kirchheim", "Teck"], ["Wohnhaft"]),
("Klassenliste 7b\nMüller, Lena\nYilmaz, Emre\nNguyen, Thi Mai\nvon der Heide, Paul\nKaya, Elif", ["Müller", "Lena", "Yilmaz", "Emre", "Nguyen", "Thi", "Heide", "Paul", "Kaya", "Elif"], ["Klassenliste 7b"]),
("hallo frau schneider, der emil und die lena haben sich gestritten. lg thomas", ["schneider", "emil", "lena", "thomas"], ["hallo", "gestritten"]),
("Lenas Mutter hat angerufen. Lena ist krank. Herr Müllers Auto steht da. Frau Lena Müller.", ["Lena", "Müller"], ["Mutter hat angerufen", "krank", "Auto"]),
("Frau Koch kocht heute. Herr Lang und Herr Klein kommen später. Frau Weber hat Fragen zum Zeugnis.", ["Frau Koch", "Lang", "Klein", "Weber"], ["kocht heute", "kommen später", "Fragen zum Zeugnis"]),
("Versichertennummer A123456789, Steuer-ID 12 345 678 901, Kennzeichen TÜ-AB 123", ["A123456789", "345 678", "TÜ-AB"], ["Versichertennummer", "Steuer-ID", "Kennzeichen"]),
("Name | Vorname | Geburtsdatum\nKoch | Ben | 01.02.2014\nSommer | Mia | 03.04.2014\nFischer | Ali | 05.06.2014", ["Koch", "Ben", "Sommer", "Mia", "Fischer", "Ali", "2014"], ["Name | Vorname | Geburtsdatum"]),
("Name: Jonas Becker\nKlasse: 6a\nMutter: Keller, Sandra\nTelefon: 07123 4455\nKlassenlehrer: Hr. Baum", ["Jonas", "Becker", "Keller", "Sandra", "4455", "Baum"], ["Name:", "Klasse: 6a", "Mutter:", "Klassenlehrer:"]),
("Hallo Mia,\nkannst du Finn und Noah sagen, dass der Ausflug am Freitag ausfällt?\nViele Grüße\nK. Brandt", ["Mia", "Finn", "Noah", "Brandt"], ["Hallo", "Ausflug am Freitag", "Viele Grüße"]),
("Liebe Eltern,\nam Freitag findet die Klassenkonferenz statt. Im Jahr 2026 gibt es zwei Termine. Bitte bringen Sie 25 Euro mit.\nMit freundlichen Grüßen\nIhre Schulleitung", [], ["Liebe Eltern", "Klassenkonferenz", "Im Jahr 2026", "25 Euro", "Schulleitung", "Freitag"]),
("Die Frau Direktorin Hartmann und Herr Rektor Vogel haben Familie Schuster eingeladen. Die Familie Hilfe anbieten zu lassen war ihr Wunsch.", ["Hartmann", "Vogel", "Schuster"], ["Direktorin", "Rektor", "Hilfe anbieten", "Wunsch"]),
("Protokoll Elterngespräch\nTeilnehmende: Frau Yıldız, Herr Petrović, Samira El-Amin (Schulsozialarbeit)\nSamira berichtet, dass Can im Sportunterricht verletzt wurde.", ["Yıldız", "Petrović", "Samira", "Amin", "Can "], ["Protokoll", "Schulsozialarbeit", "Sportunterricht"]),
("Der Schüler Max Mustermann, geboren am 3.4.2012 in Reutlingen, besucht die Klasse 8c. Max hat eine Lese-Rechtschreib-Schwäche.", ["Max", "Mustermann", "3.4.2012"], ["Klasse 8c", "Lese-Rechtschreib-Schwäche"]),
("Herrn\nKarl-Heinz Wolf\nObere Gasse 9\n72764 Reutlingen", ["Karl", "Wolf", "Obere Gasse", "72764", "Reutlingen"], ["Herrn"]),

("""Guten Tag Frau Hoppe,

wie telefonisch besprochen (0157 / 33 44 556) melde ich meinen Sohn Bjarne Tiedemann ab dem 7.9.2026 in Ihrer Klasse an. Wir ziehen von der Kastanienallee 21b in 24937 Flensburg in den Mühlenweg 4, 24975 Husby. Sein Bruder Lasse bleibt bis zu den Ferien bei Herrn Quast.

Herzliche Grüße
Wiebke Tiedemann""", ["Hoppe","0157","Bjarne","Tiedemann","7.9.2026","Kastanienallee","Flensburg","Mühlenweg","Husby","Lasse","Quast","Wiebke"], ["Guten Tag Frau","meinen Sohn","Sein Bruder","Ferien","Herzliche Grüße"]),
("""Protokoll der Klassenkonferenz 9a vom 18. November 2026
Anwesend: Hr. Dorn (Vorsitz), Fr. Maurer, Fr. Papadopoulou, Hr. Stich
TOP 1: Verhalten von Dustin K. im Chemieunterricht. Fr. Maurer schildert, dass Dustin mehrfach den Bunsenbrenner manipuliert hat. Hr. Stich schlägt ein Gespräch mit der Mutter vor.
TOP 2: Nachteilsausgleich für Aaliyah Osei. Beschluss: 25 % Zeitzuschlag in Deutsch.""", ["18. November","Dorn","Maurer","Papadopoulou","Stich","Dustin","Aaliyah","Osei"], ["Klassenkonferenz 9a","TOP 1","Chemieunterricht","Bunsenbrenner","TOP 2","Nachteilsausgleich","25 % Zeitzuschlag","Deutsch","Beschluss"]),
("""Sehr geehrter Herr Winter,
Ihre Tochter Frieda hat heute im Sportunterricht umgeknickt. Die Kollegin Sommer hat gekühlt. Frieda wartet im Sekretariat. Herr Winter, bitte rufen Sie zurück: 07071/55-1234.
Freundliche Grüße
i. A. Berg""", ["Herr Winter","Sommer","Frieda","07071","Berg"], ["Ihre Tochter","Sportunterricht","Sekretariat","Freundliche Grüße","gekühlt"]),
("""Nr.;Nachname;Vorname;Telefon
1;Abendroth;Leni;0176 1112223
2;El Khatib;Yousef;0176 2223334
3;Stein;Jule;0176 3334445
4;Zimmermann;Kim;0176 4445556""", ["Abendroth","Leni","Khatib","Yousef","Stein","Jule","Zimmermann","Kim","0176"], ["Nachname;Vorname;Telefon"]),
("""Rechnung Nr. 2026-118
Kunde: Malerbetrieb Rolf Hagedorn, Industriestr. 8, 78462 Konstanz
Bitte überweisen Sie 1.250,00 Euro auf das Konto DE12 5001 0517 0648 4898 90, BIC INGDDEFFXXX.
Zahlbar bis 31.12.2026. Ansprechpartnerin: Jelena Marković, j.markovic@hagedorn-maler.example""", ["Rolf","Hagedorn","Industriestr","Konstanz","0517","INGDDEFF","31.12.2026","Jelena","Marković","j.markovic"], ["Rechnung Nr. 2026-118","1.250,00 Euro","Zahlbar bis","Ansprechpartnerin"]),
("""Hi Olaf,
ich hab gestern mit Schmitti und Torben über die Projektwoche geredet. Torben kann die 3D-Drucker übernehmen, Schmitti macht Fotos. Frag bitte noch Nadja Wiesner, ob sie Zeit hat.
LG Malte""", ["Olaf","Schmitti","Torben","Nadja","Wiesner","Malte"], ["Projektwoche","3D-Drucker","Fotos","Zeit hat"]),
("""Zeugnisbemerkung: Annika arbeitet im Unterricht aufmerksam mit. Annikas mündliche Beiträge sind durchdacht. In Mathematik hat sie sich seit dem Halbjahr deutlich verbessert.""", ["Annika"], ["Unterricht aufmerksam","mündliche Beiträge","Mathematik","Halbjahr"]),
("""Die Schulordnung regelt das Verhalten auf dem Schulgelände. Handys bleiben im Unterricht ausgeschaltet. Bei Verstößen informiert die Klassenleitung die Eltern. Die Mensa öffnet um 12 Uhr, der Kiosk schließt um 13.30 Uhr. Im Winter dürfen die Schülerinnen und Schüler in den Pausen im Foyer bleiben. Am Montag 14 Uhr tagt der Schulrat in Raum 203.""", [], ["Schulordnung","Schulgelände","Handys","Klassenleitung","Mensa","12 Uhr","Kiosk","13.30 Uhr","Im Winter","Foyer","Am Montag 14 Uhr","Raum 203","Pausen"]),
("""Betrifft: Antrag auf Schülerbeförderung
Antragsteller: Mehmet-Can Aydoğan, geb. 30.06.1981
Kind: Zeynep Aydoğan, Klasse 5c
Wohnung: Zum Alten Bahnhof 17, 88212 Ravensburg
Das Kind Zeynep besucht seit September die Schule. Die Entfernung beträgt 4,2 km.""", ["Mehmet","Aydoğan","30.06.1981","Zeynep","Bahnhof 17","Ravensburg"], ["Antrag auf Schülerbeförderung","Antragsteller","Klasse 5c","4,2 km","September"]),
("""Herr Prof. Dr. med. Anselm Freytag und Frau von Bülow haben die Diagnose am 2. Februar bestätigt. Der Bericht von Professor Freytag liegt der Schule vor. Familie Kuhn wurde informiert.""", ["Anselm","Freytag","Bülow","2. Februar","Kuhn"], ["Diagnose","Bericht","der Schule vor","informiert"]),
("""Von: Petra Sauer <p.sauer@mail.example>
An: Klaus Dietrich
Cc: Büro
Betreff: Vertretungsplan KW 48

Lieber Klaus, kannst du am Dienstag die 6b übernehmen? Sauer ist sonst allein. Gruß Petra""", ["Petra","Sauer","p.sauer","Klaus","Dietrich"], ["Betreff: Vertretungsplan KW 48","am Dienstag die 6b"]),
("""Vorfall am 11.11.: Gegen 10 Uhr stieß Leandro (8d) Tim-Luca Pohl vom Stuhl. Zeugin war Hatice Demir. Pohl klagte über Kopfschmerzen; Demir holte Frau Ernst.""", ["11.11.","Leandro","Tim","Pohl","Hatice","Demir","Frau Ernst"], ["Vorfall","10 Uhr","(8d)","Stuhl","Zeugin","Kopfschmerzen"]),
("""Hallo Herr Wendt,

unsere Tochter Marlene hatte am Wochenende einen Fahrradunfall und liegt in der Kinderklinik. Ihre Freundin Suri Balakrishnan bringt ihr die Hausaufgaben mit. Sie erreichen meine Frau Ilka unter 0162-9988776 oder mich im Büro (0711 / 445 566).

Beste Grüße
Gero Albrecht
Rosenstr. 3
70182 Stuttgart""", ["Wendt","Marlene","Suri","Balakrishnan","Ilka","0162","0711","Gero","Albrecht","Rosenstr","Stuttgart"], ["unsere Tochter","Fahrradunfall","Kinderklinik","Hausaufgaben","meine Frau"]),
("""Förderplan
Schülerin: Tabea Lindqvist
Geburtsdatum: 09.02.2015
Klassenlehrkraft: Frau Moser-Aydin
Förderschwerpunkt: Lernen
Ziel 1: Tabea liest einen Text mit 100 Wörtern flüssig vor.
Verantwortlich: Hr. Brückner
Überprüfung: bis 15. März""", ["Tabea","Lindqvist","09.02.2015","Moser","Aydin","Brückner","15. März"], ["Förderplan","Schülerin:","Förderschwerpunkt: Lernen","100 Wörtern","Überprüfung"]),
("""Sehr geehrte Damen und Herren,
hiermit kündige ich meinen Vertrag Nr. 4711-0815 zum 31.03.2027. Bitte erstatten Sie das Guthaben auf mein Konto bei der Volksbank, IBAN DE02 1203 0000 0000 2020 51.
Hochachtungsvoll
Edeltraud Nowak""", ["31.03.2027","1203 0000","Edeltraud","Nowak"], ["Sehr geehrte Damen und Herren","Vertrag","Guthaben","Hochachtungsvoll"]),
("""Notiz: Anruf von Mutter Ferreira. Joao kommt heute nicht, er hat Fieber. Rückruf erbeten bis 12 Uhr. Kollege Haas übernimmt die Aufsicht, Nils P. und Leyla S. gehen mit.""", ["Ferreira","Joao","Haas","Nils","Leyla"], ["Notiz","Fieber","Rückruf","12 Uhr","Aufsicht"]),
("""Am 24.10.2026 kam es auf dem Pausenhof zu einem Streit zwischen Emre Can Şahin und Phil Gärtner. Şahin schubste Gärtner gegen die Tischtennisplatte. Die Aufsicht führende Lehrerin Frau Busch trennte beide. Beide Eltern wurden telefonisch informiert, zuerst Herr Gärtner um 10.15 Uhr.""", ["24.10.2026","Emre","Şahin","Phil","Gärtner","Busch"], ["Pausenhof","Tischtennisplatte","Aufsicht","10.15 Uhr","Eltern"]),
("""1. Abel, Jonathan
2. Bauer, Selma
3. Celik, Aras
4. Dreher, Pia-Marie
5. Engel, Taro
6. Frank, Oskar""", ["Abel","Jonathan","Bauer","Selma","Celik","Aras","Dreher","Pia","Engel","Taro","Frank","Oskar"], []),
("""Liebe Kolleginnen und Kollegen,
die Fachkonferenz Technik trifft sich am Donnerstag um 14 Uhr im Werkraum. Themen: neue Lötstationen, 3D-Druck, Sicherheitsunterweisung. Bitte bringt eure Vorschläge mit. Für Kaffee ist gesorgt.
Viele Grüße
Ingolf""", ["Ingolf"], ["Kolleginnen und Kollegen","Fachkonferenz Technik","Donnerstag um 14 Uhr","Werkraum","Lötstationen","3D-Druck","Sicherheitsunterweisung","Kaffee"]),
("""Gutachten über Hr. Tilo Kranz, wohnhaft Am Sonnenhang 22 a, 79098 Freiburg im Breisgau. Herr Kranz arbeitet seit 2019 als Elektriker bei der Firma Steinhauer. Sein Arzt Dr. Okonkwo bescheinigt Rückenbeschwerden.""", ["Tilo","Kranz","Sonnenhang","Freiburg","Breisgau","Okonkwo"], ["Gutachten","seit 2019","Elektriker","Rückenbeschwerden"]),
]


@pytest.mark.parametrize("text, geheim, bleibt", BEISPIELE, ids=range(len(BEISPIELE)))
def test_nichts_geheimes_bleibt_stehen(text, geheim, bleibt):
    out, m = anonymize(text)
    klar = re.sub(r"<[A-Za-z_]+_\d+>", "", out)
    assert [g for g in geheim if re.search((r"(?<!\w)" if g[0].isalnum() else "") + re.escape(g), klar)] == []
    assert deanonymize(out, m) == text


def test_kaum_unnoetige_ersetzungen():
    alle = [(b, b in anonymize(text)[0]) for text, _, bleibt in BEISPIELE for b in bleibt]
    zu_viel = [b for b, da in alle if not da]
    assert len(zu_viel) <= len(alle) * 0.05, zu_viel
