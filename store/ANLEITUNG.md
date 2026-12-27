# In den Microsoft Store bringen

Der Bau läuft automatisch auf GitHub. Von Hand bleiben nur die Schritte, die ein Konto oder deine Angaben brauchen.

## 1. Entwicklerkonto anlegen (einmalig, kostenlos)

1. <https://storedeveloper.microsoft.com> öffnen und mit einem Microsoft-Konto anmelden.
2. Kontotyp wählen: **Individual** für Privatpersonen, **Company** für ein Unternehmen.
   Ein späterer Wechsel ist nicht möglich. Wer gewerblich handelt, braucht das Unternehmenskonto.
3. Identität bestätigen und warten, bis im Partner Center „Apps & Games“ erscheint.

## 2. Namen reservieren

1. Partner Center > **Apps & Games** > **New product** > **MSIX or PWA app**.
2. „Anonymisierer“ reservieren. Ist der Name vergeben, einen eigenen wählen, z. B. „Anonymisierer für Schulen“.

## 3. Paket-Identität eintragen

1. In der App links **Product management** > **Product identity** öffnen.
2. Auf GitHub `store/identitaet.json` öffnen (Stift-Symbol) und die drei Werte genau übernehmen:

   | Partner Center | in der Datei |
   |---|---|
   | Package/Identity/Name | `Name` |
   | Package/Identity/Publisher (beginnt mit `CN=`) | `Publisher` |
   | Package/Properties/PublisherDisplayName | `PublisherDisplayName` |

3. Weicht der reservierte Name ab, auch `AppName` ändern.
4. In `DATENSCHUTZ.md` Name und E-Mail-Adresse eintragen.

## 4. Paket bauen lassen

1. GitHub > **Actions** > **Store-Paket** > **Run workflow**.
2. Nach etwa 15 bis 25 Minuten den fertigen Lauf öffnen und unten **Anonymisierer-Store-Paket** herunterladen.
3. ZIP entpacken. Darin liegt `Anonymisierer.msix`. Eine Signatur ist nicht nötig, das übernimmt Microsoft.

Zum Ausprobieren ohne Store: **Anonymisierer-Testversion** herunterladen, entpacken, `Anonymisierer.exe` starten.

## 5. Einreichen

Im Partner Center **Start submission** wählen. Die Texte zum Kopieren stehen in [STORE-EINTRAG.md](STORE-EINTRAG.md).

| Abschnitt | Eintragen |
|---|---|
| Pricing and availability | Märkte: Deutschland, Österreich, Schweiz (die App erkennt nur deutsche Texte). Preis: kostenlos |
| Properties | Kategorie „Productivity“. Frage nach persönlichen Daten: **Ja**. Datenschutz-URL siehe STORE-EINTRAG.md |
| Age ratings | Fragebogen ausfüllen: keine Gewalt, keine Käufe, kein Austausch mit anderen Nutzern |
| Packages | `Anonymisierer.msix` hochladen |
| Store listings | Sprache Deutsch, Texte und Bilder aus `store/bilder` |
| Submission options | Begründung für `runFullTrust` und Hinweise für die Prüfer einfügen |

Dann **Submit for certification**. Der Hinweis, dass `runFullTrust` eine Freigabe braucht, ist bei Desktop-Programmen normal.

## Neue Version

1. In `dienst.py` die Zeile `VERSION = "1.0.0"` erhöhen. Jede Einreichung braucht eine höhere Nummer.
2. Schritt 4 wiederholen und im Partner Center **Update** wählen.
