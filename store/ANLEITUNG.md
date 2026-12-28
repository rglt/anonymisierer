# In den Microsoft Store bringen

Der Bau läuft automatisch auf GitHub. Von Hand bleiben nur die Schritte, die ein Konto oder deine Angaben brauchen.

**Stand 28.12.2026:** Version 1.0.0 ist unter SensIQLabs eingereicht (Store-ID 9P1PTZJN7W7V) und wird nach bestandener
Prüfung automatisch veröffentlicht. Version 1.1.1 (Pro, Word-Ausgabe, kleineres Paket) ist vorbereitet, siehe unten.

## 1. Paket bauen lassen

1. GitHub > **Actions** > **Store-Paket** > **Run workflow**.
2. Nach etwa 15 bis 25 Minuten den fertigen Lauf öffnen und unten **Anonymisierer-Store-Paket** herunterladen.
3. ZIP entpacken. Darin liegt `Anonymisierer.msix`. Eine Signatur ist nicht nötig, das übernimmt Microsoft.

Zum Ausprobieren ohne Store: **Anonymisierer-Testversion** herunterladen, entpacken, `Anonymisierer.exe` starten.

## 2. Einreichen

Im Partner Center **Start submission** wählen. Die Texte zum Kopieren stehen in [STORE-EINTRAG.md](STORE-EINTRAG.md).

| Abschnitt | Eintragen |
|---|---|
| Pricing and availability | Alle Märkte, Preis 0 (kostenlos) |
| Properties | Kategorie „Productivity“. Frage nach persönlichen Daten: **Ja**. Datenschutzerklärung als Text |
| Age ratings | Fragebogen ausfüllen: keine Gewalt, digitale Käufe ja (Pro), kein Austausch mit anderen Nutzern |
| Packages | `Anonymisierer.msix` hochladen |
| Store listings | Sprache Deutsch, Texte und Bilder aus `store/bilder` |
| Submission options | Begründung für `runFullTrust` und Hinweise für die Prüfer einfügen |

Dann **Submit for certification**. Der Hinweis, dass `runFullTrust` eine Freigabe braucht, ist bei Desktop-Programmen normal.

## Pro-Version freischalten (ab 1.1.1)

Die App fragt den Store nach zwei Add-ons. Ohne sie lässt sich Pro nicht kaufen, und die Grenze von 2.500 Zeichen hätte
keinen Ausweg. Darum: erst die Add-ons, dann Version 1.1.1.

| Produkt-ID | Store-ID | Typ | Preis |
|---|---|---|---|
| `anonymisierer_pro` | 9P5B0FBTDC8W | Gebrauchsartikel (dauerhaft), läuft nie ab | 28,99 EUR einmalig |
| `anonymisierer_pro_monat` | 9NGTCXHVB45P | Abonnement, monatlich, keine Testversion | 2,99 EUR im Monat |

Beide sind seit 28.12.2026 als Entwurf angelegt und noch nicht übermittelt. Glatte 29,00 EUR gibt es nicht als Preisstufe.
Sichtbar sind sie nur in der App, damit niemand Pro kauft, solange im Store noch Version 1.0.0 liegt.

**Vorsicht beim Abo:** Nach der Veröffentlichung lässt sich der Preis nur noch senken, nie erhöhen. Abrechnungszeitraum
und Testphase sind dann ebenfalls fest.

1. Partner Center > Kontoeinstellungen > **Auszahlung und Steuern**: Auszahlungskonto und Steuerprofil ausfüllen.
2. `store/datenschutz.html` auf den Webserver laden, erreichbar unter https://sensiqlabs.de/anonymisierer/datenschutz.html.
   Diese Adresse steht in beiden Add-ons und muss vor dem Übermitteln funktionieren.
3. Anonymisierer > **Add-Ons**: beide Entwürfe prüfen und **An Store übermitteln**.
4. Altersfragebogen der App neu ausfüllen: Es gibt jetzt **digitale Käufe**.
5. Store-Beschreibung und Datenschutzerklärung durch die neuen Texte ersetzen.
6. Paket 1.1.1 als **Paket-Flight** nur für dein eigenes Konto einreichen, aus dem Store installieren und beide Wege testen.
   Einen Test-Kauf ohne Veröffentlichung bietet Microsoft nicht an. Für den einmaligen Kauf geht ein Promo-Code, für das
   Abo nicht: Es kostet beim Test 2,99 EUR und wird danach im Microsoft-Konto gekündigt.
7. Klappt beides, auch nach einem Neustart ohne Internet, 1.1.1 für alle einreichen.

## Neue Version

1. In `dienst.py` die Zeile `VERSION = "1.1.1"` erhöhen. Jede Einreichung braucht eine höhere Nummer.
2. Schritt 1 wiederholen und im Partner Center **Update** wählen.
