#!/usr/bin/env python3
"""Anonymisierer als eigenständige Windows-App (Fenster statt Browser), Grundlage der Store-Version.

Oberfläche und Logik sprechen direkt miteinander; es wird kein Netzwerk-Port geöffnet.
Start aus dem Quelltext:  python app.py   (braucht: pip install -r requirements-app.txt)

Prüfläufe für den automatischen Bau (beenden sich selbst, Rückgabewert 0 = in Ordnung):
  Anonymisierer.exe --pruefen ergebnis.json     Erkennung, PDF- und Word-Import ohne Fenster
  Anonymisierer.exe --fenstertest ergebnis.json Fenster öffnen und einmal durchklicken
"""
import io, json, sys, time, traceback

from dienst import Dienst, VERSION
from gui import seite

PROBE = ("Sehr geehrte Frau Keller,\n\nIhr Sohn Finn Berger (geb. 12.05.2013) wohnt in der Lindenstraße 14, "
         "72070 Tübingen. Telefon 0171 2345678.\n\nMit freundlichen Grüßen\nT. Reinhardt")
GEHEIM = ["Keller", "Finn", "Berger", "12.05.2013", "Lindenstraße", "72070", "0171", "Reinhardt"]


class Bruecke:
    """Das Einzige, was die Oberfläche aufrufen kann."""

    def __init__(self, dienst):
        self._dienst = dienst

    def ruf(self, op, daten=None):
        return self._dienst.ruf(op, daten)


def _pruefe(ergebnis, bedingung, name):
    ergebnis[name] = bool(bedingung)


def pruefen():
    """Läuft die fertige App-Datei mit allen Bestandteilen? (ohne Fenster)"""
    import base64
    import docx
    e, d, start = {}, Dienst(), time.time()
    a = d.ruf("anonymize", {"text": PROBE})
    _pruefe(e, "error" not in a and not any(g in a["text"] for g in GEHEIM), "alles ersetzt")
    _pruefe(e, d.ruf("deanonymize", {"text": a.get("text", "")}).get("text") == PROBE, "Rückweg stimmt")
    import anon
    _pruefe(e, anon._modelle() == ["lg", "sm"], "beide Sprachmodelle vorhanden")
    dok, puffer = docx.Document(), io.BytesIO()
    dok.add_paragraph("Hallo Welt")
    dok.save(puffer)
    w = d.ruf("extract", {"name": "a.docx", "inhalt": base64.b64encode(puffer.getvalue()).decode()})
    _pruefe(e, w.get("text") == "Hallo Welt", "Word lesbar")
    from pypdf import PdfWriter
    pdf, puffer = PdfWriter(), io.BytesIO()
    pdf.add_blank_page(100, 100)
    pdf.write(puffer)
    p = d.ruf("extract", {"name": "a.pdf", "inhalt": base64.b64encode(puffer.getvalue()).decode()})
    _pruefe(e, "Kein Text im PDF" in p.get("error", ""), "PDF-Leser vorhanden")
    return e, {"sekunden": round(time.time() - start, 1), "ausgabe": a.get("text", a.get("error"))}


def _durchklicken(fenster, e, info):
    """Bedient die Oberfläche wie ein Mensch: einfügen, klicken, zurückübersetzen."""
    def warte(js, sekunden=120):
        ende = time.time() + sekunden
        while time.time() < ende:
            if fenster.evaluate_js(js):
                return True
            time.sleep(0.3)
        return False
    try:
        _pruefe(e, warte("document.readyState==='complete' && laden.hidden"), "Modelle geladen")
        if sys.platform == "win32":
            _pruefe(e, getattr(fenster.native.browser, "abgesichert", False), "Fenster abgesichert")
        fenster.evaluate_js("orig.value=" + json.dumps(PROBE) + ";b1.click();0")
        _pruefe(e, warte("anon.value.includes('<Name_1>') && !b1.disabled"), "Anonymisieren klappt")
        text = fenster.evaluate_js("anon.value") or ""
        _pruefe(e, text and not any(g in text for g in GEHEIM), "alles ersetzt")
        fenster.evaluate_js("reply.value=anon.value;document.querySelector('[onclick^=\"zurueck\"]').click();0")
        _pruefe(e, warte("final.value.length>0"), "Zurückübersetzen klappt")
        _pruefe(e, fenster.evaluate_js("final.value") == PROBE, "Rückweg stimmt")
        _pruefe(e, fenster.evaluate_js("outerWidth<=screen.width+20 && innerHeight<=screen.availHeight"), "Fenster passt auf den Bildschirm")
        time.sleep(float(info.pop("_pause", 0)))
    except Exception:
        info["fehler"] = traceback.format_exc()
        _pruefe(e, False, "ohne Absturz")
    fenster.destroy()


def _webview2_fehlt():
    """Auf sehr alten Windows-10-Rechnern kann die WebView2-Komponente von Microsoft fehlen."""
    if sys.platform != "win32":
        return False
    from webview.platforms.winforms import _is_chromium
    if _is_chromium():
        return False
    import ctypes
    ctypes.windll.user32.MessageBoxW(
        None, "Für die Anzeige fehlt die Microsoft-Komponente „WebView2 Runtime“.\n\nBitte über Windows Update oder von "
        "microsoft.com installieren und den Anonymisierer danach erneut starten.", "Anonymisierer", 0x30)
    return True


# Der Browser-Baustein von Windows (WebView2) zeigt nur die Oberfläche an. Diese Schalter nehmen ihm
# jede Namensauflösung und alle Hintergrunddienste: Er kann keine Internetadresse mehr erreichen.
OHNE_INTERNET = ('--host-resolver-rules="MAP * ~NOTFOUND" --disable-background-networking --disable-component-update '
                 '--disable-domain-reliability --disable-sync --no-pings --disable-breakpad')
MENUE = {"undo", "redo", "cut", "copy", "paste", "pasteAndMatchStyle", "selectAll"}


def _fenster_absichern():
    """WebView2 einstellen: offline, kein Autofill, Rechtsklick nur mit Bearbeiten-Befehlen."""
    from webview.platforms.edgechromium import EdgeChrome
    # pywebview bietet für eigene Startschalter keine Einstellung an. Darum wird die eine feste Zeichenkette
    # in dessen Fensterklasse ergänzt (Version in requirements-app.txt festgelegt). Fehlt sie, startet die App nicht.
    alt, code = "--disable-features=ElasticOverscroll", EdgeChrome.__init__.__code__
    if alt not in code.co_consts:
        raise RuntimeError("Das Fenster konnte nicht vom Internet getrennt werden (unbekannte pywebview-Version).")
    EdgeChrome.__init__.__code__ = code.replace(
        co_consts=tuple(f"{alt} {OHNE_INTERNET}" if c == alt else c for c in code.co_consts))
    vorher = EdgeChrome.on_webview_ready

    def menue(sender, args):
        for i in reversed(range(args.MenuItems.Count)):
            if args.MenuItems[i].Name not in MENUE:  # z. B. "Im Web suchen" gar nicht erst anbieten
                args.MenuItems.RemoveAt(i)
        if not args.MenuItems.Count:
            args.Handled = True

    def bereit(self, sender, args):
        vorher(self, sender, args)
        if not args.IsSuccess:
            return
        kern = sender.CoreWebView2
        for name, wert in (("AreDefaultContextMenusEnabled", True), ("IsPasswordAutosaveEnabled", False),
                           ("IsGeneralAutofillEnabled", False), ("IsReputationCheckingRequired", False)):
            if hasattr(kern.Settings, name):
                setattr(kern.Settings, name, wert)
        kern.ContextMenuRequested += menue
        self.abgesichert = True

    EdgeChrome.on_webview_ready = bereit


def _kleiner_bildschirm(breite, hoehe):
    """Passt das Fenster bei der eingestellten Skalierung nicht auf den Bildschirm?"""
    if sys.platform != "win32":
        return False
    import ctypes
    u = ctypes.windll.user32
    try:
        faktor = u.GetDpiForSystem() / 96
    except AttributeError:
        faktor = 1
    return u.GetSystemMetrics(0) / faktor < breite + 40 or u.GetSystemMetrics(1) / faktor < hoehe + 80


def fenster_oeffnen(test=None):
    import webview
    if _webview2_fehlt():
        return
    if sys.platform == "win32":
        _fenster_absichern()
    dienst = Dienst()
    dienst.vorladen()
    webview.settings["ALLOW_FILE_URLS"] = False
    breite, hoehe = 1240, 900
    f = webview.create_window("Anonymisierer", html=seite(fenster=True), js_api=Bruecke(dienst),
                              width=breite, height=hoehe, min_size=(420, 560), text_select=True, on_top=bool(test))
    if _kleiner_bildschirm(breite, hoehe):  # erst wenn das Fenster sichtbar ist, vorher ignoriert Windows es
        f.events.shown += lambda: f.maximize()
    # private_mode: Das Fenster legt keine Eingaben, Cookies oder Verläufe auf der Festplatte ab
    if test:
        webview.start(_durchklicken, (f, *test), private_mode=True)
    else:
        webview.start(private_mode=True)


def main():
    argumente = sys.argv[1:]
    if argumente and argumente[0] in ("--pruefen", "--fenstertest"):
        e, info = {}, {}
        try:
            if argumente[0] == "--pruefen":
                e, info = pruefen()
            else:
                info["_pause"] = argumente[2] if len(argumente) > 2 else 0
                fenster_oeffnen((e, info))
        except Exception:
            info["fehler"] = traceback.format_exc()
        ok = bool(e) and all(e.values()) and "fehler" not in info
        with open(argumente[1], "w", encoding="utf-8") as f:
            json.dump({"ok": ok, "version": VERSION, "pruefungen": e, **info}, f, ensure_ascii=False, indent=2)
        sys.exit(0 if ok else 1)
    fenster_oeffnen()


if __name__ == "__main__":
    main()
