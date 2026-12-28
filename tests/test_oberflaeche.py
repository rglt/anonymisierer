"""Zugriffsschutz und Ablauf der Oberfläche, ohne Sprachmodell (nur feste Regeln)."""
import base64, http.client, json, threading

import pytest

import anon
import gui
from dienst import Dienst


@pytest.fixture
def nur_regeln(monkeypatch):
    def ersatz(text, language="de", bestand=None):
        st = anon.Stellen(text)
        anon._regeln(st)
        return anon._ersetzen(st, bestand)
    monkeypatch.setattr(anon, "anonymize", ersatz)


@pytest.fixture
def server(nur_regeln):
    srv = gui.Server(port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def _ruf(srv, methode, pfad, daten=None, **kopf):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
    c.request(methode, pfad, json.dumps(daten) if daten is not None else None, {k.replace("_", "-"): v for k, v in kopf.items()})
    r = c.getresponse()
    return r.status, r.read().decode()


def test_seite_enthaelt_schluessel_und_keine_fremden_adressen(server):
    status, html = _ruf(server, "GET", "/")
    assert status == 200 and server.schluessel in html and "__" not in html.replace("__proto__", "")
    assert "connect-src 'self'" in html


def test_fremder_host_wird_abgewiesen(server):
    assert _ruf(server, "GET", "/", Host="boese.example:8765")[0] == 403
    assert _ruf(server, "POST", "/deanonymize", {"text": "x"}, Host="boese.example", X_Anonymisierer=server.schluessel)[0] == 403


def test_ohne_schluessel_kein_zugriff(server):
    server.dienst.ruf("anonymize", {"text": "Ort: 12345 Musterstadt"})
    assert _ruf(server, "POST", "/deanonymize", {"text": "<PLZ_Ort_1>"})[0] == 403
    assert _ruf(server, "POST", "/clear", {}, Origin="https://boese.example")[0] == 403
    status, antwort = _ruf(server, "POST", "/deanonymize", {"text": "<PLZ_Ort_1>"}, X_Anonymisierer=server.schluessel)
    assert status == 200 and json.loads(antwort)["text"] == "12345 Musterstadt"


def test_antwort_zu_aelterem_text(nur_regeln):
    d = Dienst()
    a = d.ruf("anonymize", {"text": "Ort: 12345 Musterstadt"})
    b = d.ruf("anonymize", {"text": "Ort: 54321 Probedorf"})
    assert a["text"] == "Ort: <PLZ_Ort_1>" and b["text"] == "Ort: <PLZ_Ort_2>"
    assert b["ersetzt"] == {"<PLZ_Ort_2>": "54321 Probedorf"}  # Kontrolle zeigt nur den aktuellen Text
    assert d.ruf("deanonymize", {"text": a["text"]})["text"] == "Ort: 12345 Musterstadt"


def test_stehen_lassen_und_ergaenzen(nur_regeln):
    d = Dienst()
    a = d.ruf("anonymize", {"text": "Ort: 12345 Musterstadt, Schwanennest"})
    a = d.ruf("zuruecknehmen", {"text": a["text"], "platzhalter": "<PLZ_Ort_1>"})
    assert a["text"] == "Ort: 12345 Musterstadt, Schwanennest"
    assert d.ruf("anonymize", {"text": "Ort: 12345 Musterstadt"})["text"] == "Ort: 12345 Musterstadt"
    assert d.ruf("ergaenzen", {"text": a["text"], "wert": "Schwanennest"})["text"].endswith(", <Zusatz_1>")


def test_clear_loescht_alles(nur_regeln):
    d = Dienst()
    d.ruf("anonymize", {"text": "Ort: 12345 Musterstadt"})
    d.ruf("clear")
    antwort = d.ruf("deanonymize", {"text": "<PLZ_Ort_1>"})
    assert antwort == {"text": "<PLZ_Ort_1>", "offen": ["<PLZ_Ort_1>"]}


def test_fehler_kommen_als_meldung():
    d = Dienst()
    assert "error" in d.ruf("extract", {"name": "bild.png", "inhalt": ""})
    assert "error" in d.ruf("extract", {"name": "a.docx", "inhalt": base64.b64encode(b"kaputt").decode()})
    assert "error" in d.ruf("__init__")


def test_app_fenster_braucht_kein_netzwerk():
    html = gui.seite(fenster=True)
    assert "connect-src 'none'" in html and "const FENSTER=true" in html
    assert "__SCHRIFT" not in html and "http" not in html.split("</style>")[0].replace("http-equiv", "").replace("http://www.w3.org/2000/svg", "")


def test_paket_enthaelt_alle_module():
    import importlib.util
    from pathlib import Path
    root = Path(gui.__file__).parent
    spec = importlib.util.spec_from_file_location("pb", root / "werkzeuge" / "paket_bauen.py")
    pb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pb)
    assert {"anon.py", "files.py", "dienst.py", "gui.py", "schrift.py", "vornamen.txt"} <= set(pb.DATEIEN)
