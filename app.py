#!/usr/bin/env python3
"""Anonymisierer als eigenständige Windows-App (Fenster statt Browser), Grundlage der Store-Version.

Oberfläche und Logik sprechen direkt miteinander; es wird kein Netzwerk-Port geöffnet.
Start aus dem Quelltext:  python app.py   (braucht: pip install -r requirements-app.txt)

Prüfläufe für den automatischen Bau (beenden sich selbst, Rückgabewert 0 = in Ordnung):
  Anonymisierer.exe --pruefen ergebnis.json     Erkennung, PDF- und Word-Import ohne Fenster
  Anonymisierer.exe --fenstertest ergebnis.json Fenster öffnen und einmal durchklicken
"""
import base64, io, json, sys, threading, time, traceback
from pathlib import Path

from dienst import Dienst, VERSION
from gui import seite
from kauf import GRENZE, Pro, StoreLaden, merkdatei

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


def _probe_docx(text):
    """Kleinste gültige Word-Datei, Zeile für Zeile ein Absatz."""
    import zipfile
    from xml.sax.saxutils import escape
    w, p = "http://schemas.openxmlformats.org/wordprocessingml/2006/main", "http://schemas.openxmlformats.org/package/2006/"
    absaetze = "".join(f"<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>{escape(z)}</w:t></w:r></w:p>" for z in text.split("\n"))
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        z.writestr("[Content_Types].xml", f'<Types xmlns="{p}content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels", f'<Relationships xmlns="{p}relationships"><Relationship Id="r1" Target="word/document.xml" '
                   'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"/></Relationships>')
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body>{absaetze}</w:body></w:document>')
    return puffer.getvalue()


def pruefen():
    """Läuft die fertige App-Datei mit allen Bestandteilen? (ohne Fenster)"""
    gespeichert = {}
    d = Dienst(speichern=lambda name, daten: gespeichert.update({name: daten}) or name)
    e, start = {}, time.time()
    a = d.ruf("anonymize", {"text": PROBE})
    _pruefe(e, "error" not in a and not any(g in a["text"] for g in GEHEIM), "alles ersetzt")
    _pruefe(e, d.ruf("deanonymize", {"text": a.get("text", "")}).get("text") == PROBE, "Rückweg stimmt")
    import anon
    _pruefe(e, anon._modelle() == ["klein", "sm"], "beide Sprachmodelle vorhanden")
    w = d.ruf("extract", {"name": "a.docx", "inhalt": base64.b64encode(_probe_docx(PROBE)).decode()})
    _pruefe(e, w.get("text") == PROBE and w.get("word"), "Word lesbar")
    a = d.ruf("anonymize", {"text": w.get("text", "")})
    s = d.ruf("word_speichern", {"original": w.get("text", ""), "anonym": a.get("text", "")})
    anonym = gespeichert.get("Dokument_anonym.docx", b"")
    gelesen = d.ruf("extract", {"name": "b.docx", "inhalt": base64.b64encode(anonym).decode()}).get("text", "")
    _pruefe(e, s.get("hinweise") == [] and gelesen == a.get("text") and not any(g in gelesen for g in GEHEIM), "Word raus: alles ersetzt")
    z = d.ruf("word_zurueck", {"name": "b.docx", "inhalt": base64.b64encode(anonym).decode()})
    fertig = d.ruf("extract", {"name": "c.docx", "inhalt": base64.b64encode(gespeichert.get("Dokument_fertig.docx", b"")).decode()})
    _pruefe(e, z.get("offen") == [] and fertig.get("text") == PROBE, "Word zurück: Rückweg stimmt")
    from pypdf import PdfWriter
    pdf, puffer = PdfWriter(), io.BytesIO()
    pdf.add_blank_page(100, 100)
    pdf.write(puffer)
    p = d.ruf("extract", {"name": "a.pdf", "inhalt": base64.b64encode(puffer.getvalue()).decode()})
    _pruefe(e, "Kein Text im PDF" in p.get("error", ""), "PDF-Leser vorhanden")
    _pruefe(e, len(d.ruf("lizenzen").get("text", "")) > 50_000, "Lizenztexte dabei")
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
        # Grenze: zu langer Text wird abgelehnt, nichts wird halb anonymisiert, das Pro-Fenster erscheint
        _pruefe(e, warte("!proknopf.hidden && zaehler.textContent.includes('von 2.500')", 10), "Zähler und Pro-Knopf sichtbar")
        fenster.evaluate_js("anon.value='';orig.value=" + json.dumps(PROBE * (GRENZE // len(PROBE) + 1)) + ";b1.click();0")
        _pruefe(e, warte("pro.open && !b1.disabled", 30) and not fenster.evaluate_js("anon.value"), "Grenze greift")
        time.sleep(float(info.pop("_pause_pro", 0)))
        fenster.evaluate_js("pro.close();0")
        # Word über die Oberfläche, mit freigeschaltetem Pro und ohne Speichern-Dialog
        dienst, abgelegt = info.pop("_dienst"), {}
        dienst._pro.aktiv, dienst._speichern = True, lambda name, daten: abgelegt.update({name: daten}) or name
        fenster.evaluate_js("orig.value='';ruf('status').then(uebernehmen);load(new File([Uint8Array.from(atob('" + base64.b64encode(_probe_docx(PROBE)).decode()
                            + "'),c=>c.charCodeAt(0))],'Brief.docx'));0")
        _pruefe(e, warte("orig.value.startsWith('Sehr geehrte') && proknopf.hidden", 30), "Word laden klappt")
        fenster.evaluate_js("b1.click();0")
        _pruefe(e, warte("!wordraus.hidden && !b1.disabled", 60), "Word-Knopf erscheint")
        fenster.evaluate_js("wordraus.click();0")
        ende = time.time() + 60
        while not abgelegt and time.time() < ende:
            time.sleep(0.2)
        _pruefe(e, abgelegt and not any(g.encode() in _entpackt(abgelegt["Dokument_anonym.docx"]) for g in GEHEIM), "Word speichern klappt")
        dienst._pro.aktiv = False
        # Der Store kennt nur veröffentlichte Apps; beim Test-Paket gehört 0x803F6107 (-2143330041) als Antwort dazu
        info["store"] = {"preis": dienst._pro.preis, "meldung": getattr(dienst._pro._laden, "fehler", None)}
        _pruefe(e, fenster.evaluate_js("outerWidth<=screen.width+20 && innerHeight<=screen.availHeight"), "Fenster passt auf den Bildschirm")
        time.sleep(float(info.pop("_pause", 0)))
    except Exception:
        info["fehler"] = traceback.format_exc()
        _pruefe(e, False, "ohne Absturz")
    fenster.destroy()


def _entpackt(daten):
    import zipfile
    with zipfile.ZipFile(io.BytesIO(daten)) as z:
        return z.read("word/document.xml")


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


def _im_fenster(fenster):
    """Führt etwas im Thread des Fensters aus; das Kauffenster von Windows verlangt das."""
    def ausfuehren(funktion):
        from System import Func, Type
        ergebnis = {}

        def tun():
            try:
                ergebnis["wert"] = funktion(fenster.native.Handle.ToInt64())
            except Exception as fehler:
                ergebnis["fehler"] = fehler
        fenster.native.Invoke(Func[Type](tun))
        if "fehler" in ergebnis:
            raise ergebnis["fehler"]
        return ergebnis["wert"]
    return ausfuehren


def _speichern_unter(fenster):
    def speichern(name, daten):
        import webview
        ordner = ""
        if sys.platform == "win32":
            from System import Environment
            ordner = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments)
        ziel = fenster.create_file_dialog(webview.FileDialog.SAVE, directory=ordner, save_filename=name, file_types=("Word Dokument (*.docx)",))
        if not ziel:
            return None
        pfad = Path(ziel if isinstance(ziel, str) else ziel[0])
        if pfad.suffix.lower() != ".docx":
            pfad = pfad.with_name(pfad.name + ".docx")
        try:
            pfad.write_bytes(daten)
        except OSError:
            raise ValueError("Die Datei konnte nicht gespeichert werden. Ist sie noch in Word geöffnet?")
        return pfad.name
    return speichern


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
    pro = dienst._pro = Pro(StoreLaden(_im_fenster(f)), merkdatei())
    dienst._speichern = _speichern_unter(f)
    f.events.shown += lambda: threading.Thread(target=pro.pruefen, daemon=True).start()
    if test:
        test[1]["_dienst"] = dienst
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
                info["_pause"] = info["_pause_pro"] = argumente[2] if len(argumente) > 2 else 0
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
