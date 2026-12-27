# In den Microsoft Store bringen

Der Bau läuft automatisch auf GitHub. Von Hand bleiben nur die Schritte, die ein Konto oder deine Angaben brauchen.

**Stand 27.12.2026:** Konto (SensIQLabs), Name „Anonymisierer“ (Store-ID 9P1PTZJN7W7V) und Paket-Identität sind
eingerichtet. Preis, Eigenschaften, Datenschutz, Altersfreigabe und deutscher Eintrag sind im Entwurf ausgefüllt.
Es fehlen: Paket hochladen, Begründung für `runFullTrust`, Einreichen.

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
| Age ratings | Fragebogen ausfüllen: keine Gewalt, keine Käufe, kein Austausch mit anderen Nutzern |
| Packages | `Anonymisierer.msix` hochladen |
| Store listings | Sprache Deutsch, Texte und Bilder aus `store/bilder` |
| Submission options | Begründung für `runFullTrust` und Hinweise für die Prüfer einfügen |

Dann **Submit for certification**. Der Hinweis, dass `runFullTrust` eine Freigabe braucht, ist bei Desktop-Programmen normal.

## Neue Version

1. In `dienst.py` die Zeile `VERSION = "1.0.0"` erhöhen. Jede Einreichung braucht eine höhere Nummer.
2. Schritt 1 wiederholen und im Partner Center **Update** wählen.
