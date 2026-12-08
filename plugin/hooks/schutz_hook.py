#!/usr/bin/env python3
"""Schutz-Hook für Claude Code: sperrt die privaten Ordner der Schleuse.

Läuft vor jedem Werkzeugaufruf (PreToolUse). Erwähnt ein Aufruf einen
PRIVAT_-Ordner oder den Schleusen-Ordner außerhalb von FUER_CLAUDE, wird er
abgelehnt. Das ist ein Sicherheitsnetz gegen Versehen, keine Schranke:
die eigentliche Sicherheit ist, Claude nur FUER_CLAUDE freizugeben.

Kommt mit dem Claude-Plugin (plugin/) oder per: python schleuse.py hook-einrichten
"""
import json, os, re, sys
from pathlib import Path, PureWindowsPath, PurePosixPath

CONFIG = Path.home() / ".anonymisierer" / "schleuse.json"  # schreibt schleuse.py beim Start
CLAUDE = "fuer_claude"


def _norm(p):
    return str(p).replace("\\", "/").rstrip("/").lower()


def _abs(p, cwd):
    """Pfad gegen cwd auflösen, ohne das Dateisystem zu fragen (auch Windows-Pfade unter Linux)."""
    p = str(p)
    win = re.match(r"^[A-Za-z]:[\\/]", p) or re.match(r"^[A-Za-z]:[\\/]", cwd or "")
    P = PureWindowsPath if win else PurePosixPath
    q = P(p)
    if not q.is_absolute() and cwd:
        q = P(cwd) / q
    teile = []
    for t in q.parts:
        if t == "..":
            if len(teile) > 1:
                teile.pop()
        elif t != ".":
            teile.append(t)
    return _norm(P(*teile)) if teile else ""


def _innerhalb(p, basis):
    return p == basis or p.startswith(basis + "/")


# Dateiinhalte, die Claude schreibt, sind kein Zugriff (z. B. eine Anleitung, die PRIVAT_Ergebnisse erwähnt)
INHALT = {"content", "new_string", "old_string", "new_source", "description", "prompt"}


def _strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            if k not in INHALT:
                yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def entscheide(eingabe, basis):
    """Grund der Ablehnung oder None, wenn der Aufruf erlaubt ist."""
    tool = eingabe.get("tool_name", "")
    ti = eingabe.get("tool_input") or {}
    cwd = eingabe.get("cwd") or ""
    b = _norm(basis)
    claude = b + "/" + CLAUDE
    name = b.rsplit("/", 1)[-1]

    for s in _strings(ti):
        t = s.replace("\\", "/").lower()
        if "privat_" in t:
            return "Zugriff auf einen PRIVAT_-Ordner der Schleuse ist gesperrt."
        for m in re.finditer(re.escape(name), t):
            if not t[m.end():].startswith("/" + CLAUDE):
                return f"Im Schleusen-Ordner ist nur {CLAUDE.upper()} freigegeben."

    for key in ("file_path", "path", "notebook_path"):
        v = ti.get(key)
        if isinstance(v, str) and v:
            p = _abs(v, cwd)
            if _innerhalb(p, b) and not _innerhalb(p, claude):
                return f"Im Schleusen-Ordner ist nur {CLAUDE.upper()} freigegeben."

    c = _norm(_abs(cwd, "")) if cwd else ""
    if tool in ("Grep", "Glob"):
        wurzel = _abs(ti.get("path") or cwd, cwd) if (ti.get("path") or cwd) else ""
        if wurzel and _innerhalb(b, wurzel):
            return "Diese Suche würde den Schleusen-Ordner mit Originalen durchsuchen. Bitte nur in FUER_CLAUDE suchen."
    if tool in ("Bash", "PowerShell") and c and _innerhalb(c, b):
        if not _innerhalb(c, claude):
            return f"Befehle im Schleusen-Ordner nur innerhalb von {CLAUDE.upper()}."
        if ".." in str(ti.get("command", "")):
            return f"'..' ist in {CLAUDE.upper()} gesperrt, damit kein Befehl die privaten Ordner erreicht."
    return None


def main():
    eingabe = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    if not CONFIG.exists():
        return 0  # Schleuse noch nicht eingerichtet
    basis = json.loads(CONFIG.read_text(encoding="utf-8"))["basis"]
    grund = entscheide(eingabe, basis)
    if grund:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": grund + " (Datenschutz-Schleuse des Anonymisierers)",
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
