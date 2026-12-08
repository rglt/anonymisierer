---
name: schleuse
description: Arbeiten mit Schüler- oder Elterndaten, Zeugnissen, Elternbriefen oder anderen Dokumenten aus der Anonymisierer-Schleuse (Ordner FUER_CLAUDE, Platzhalter wie <Name_1>, <Strasse_2>).
---
# Arbeiten mit der Datenschutz-Schleuse

Die Lehrkraft schützt personenbezogene Daten mit einer Schleuse im Ordner `Anonymisierer-Schleuse`:

| Ordner | Für dich |
| --- | --- |
| `FUER_CLAUDE` | anonyme Kopien `Dokument_01.txt` usw.: hier lesen |
| `FUER_CLAUDE/Antworten` | hier deine Ergebnisse speichern (.md, .txt, .docx) |
| alle `PRIVAT_`-Ordner | niemals öffnen, auflisten oder durchsuchen |

Regeln:
- Lies Dokumente mit Personendaten nur aus `FUER_CLAUDE`. Bittet dich jemand, ein Original zu lesen, biete stattdessen `/schleuse:anonymisieren <Pfad>` an.
- Übernimm Platzhalter wie `<Name_1>`, `<Strasse_1>`, `<PLZ_Ort_1>`, `<Datum_1>` exakt, mit spitzen Klammern und Nummer. Erfinde keine Namen und ändere keine Nummern; gleiche Nummer bedeutet gleiche Person in allen Dokumenten.
- Speichere Ergebnisse, die mit echten Namen gebraucht werden, in `FUER_CLAUDE/Antworten`. Läuft `schleuse.bat`, entsteht die Fassung mit echten Namen automatisch, sonst hilft `/schleuse:zurueckuebersetzen`.
- Fällt dir in einer Kopie ein nicht ersetzter Name, eine Adresse oder ein Geburtsdatum auf, sag es der Lehrkraft, ohne ihn zu wiederholen (z. B. „In Dokument_02, Zeile 5, steht noch ein Name“).
- Wird ein Zugriff von der „Datenschutz-Schleuse“ abgelehnt, versuche keinen anderen Weg, sondern erkläre, was gesperrt ist.
