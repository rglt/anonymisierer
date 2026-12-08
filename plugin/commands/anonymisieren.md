---
description: Datei oder Ordner mit Schüler-/Elterndaten anonymisiert für Claude bereitstellen
argument-hint: <Datei oder Ordner>
---
Schleuse die Datei oder den Ordner `$ARGUMENTS` ein, ohne den Inhalt selbst zu lesen.

1. Lies, durchsuche oder öffne `$ARGUMENTS` NICHT mit Read, Grep, cat oder ähnlichem. Die Originale enthalten echte Personendaten.
2. Führe genau diesen Befehl aus:
   `py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/schleuse_cmd.py" aufnehmen "$ARGUMENTS"`
3. Die Ausgabe nennt die anonymen Kopien (z. B. `FUER_CLAUDE/Dokument_03.txt`) und den Ordner, in dem sie liegen. Arbeite ab jetzt nur mit diesen Kopien.
4. Melde kurz, welche Kopien entstanden sind, und erinnere daran, die Kopien vor der Weiterarbeit kurz auf übersehene Namen zu prüfen.

Wenn der Befehl meldet, dass die Schleuse nicht eingerichtet ist, gib diesen Hinweis weiter und höre auf.
