#!/usr/bin/env python3
"""Einfache lokale Oberfläche. Start: python gui.py  -> http://127.0.0.1:8765
Nur auf diesem Rechner erreichbar. Die Zuordnung bleibt im Arbeitsspeicher
und wird nie auf die Festplatte geschrieben; Beenden des Programms löscht sie."""
import json, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from anon import anonymize, deanonymize
from files import extract_text
from urllib.parse import unquote

MAPPING = {}
PAGE = """<!doctype html><meta charset=utf-8><title>Anonymisierer</title>
<style>body{font:15px system-ui;max-width:1100px;margin:20px auto;padding:0 12px}
textarea{width:100%;height:260px;font:14px/1.4 ui-monospace,monospace}
.row{display:grid;grid-template-columns:1fr 1fr;gap:16px}button{padding:8px 14px;margin:6px 6px 6px 0}
pre{background:#f4f4f4;padding:8px;white-space:pre-wrap}.warn{background:#fff4d6;padding:8px}</style>
<h2>Anonymisierer (lokal)</h2>
<p class=warn>Alles läuft auf diesem Rechner. Prüfe den anonymisierten Text, bevor du ihn weitergibst.</p>
<h3>1. Original &rarr; anonymisiert</h3><div class=row>
<div><input type=file id=file accept=".pdf,.docx,.txt" onchange="load()"> <small>PDF, Word oder Text</small><textarea id=orig placeholder="Text mit echten Daten hier einfügen oder Datei wählen"></textarea>
<button onclick="run('anonymize','orig','anon')">Anonymisieren</button></div>
<div><textarea id=anon placeholder="Anonymisierter Text (an deine KI geben)"></textarea>
<button onclick="navigator.clipboard.writeText(anon.value)">Kopieren</button></div></div>
<h4>Kontrolle: Das wurde ersetzt</h4><pre id=check>–</pre>
<h3>2. Antwort deiner KI &rarr; wieder mit echten Daten</h3><div class=row>
<div><textarea id=reply placeholder="Antwort deiner KI mit Platzhaltern einfügen"></textarea>
<button onclick="run('deanonymize','reply','final')">Zurückübersetzen</button></div>
<div><textarea id=final placeholder="Fertige Antwort"></textarea>
<button onclick="navigator.clipboard.writeText(final.value)">Kopieren</button>
<button onclick="fetch('/clear',{method:'POST'}).then(()=>{check.textContent='Zuordnung gelöscht'})">Zuordnung löschen</button></div></div>
<script>
async function load(){const f=file.files[0];if(!f)return;const r=await fetch('/extract',{method:'POST',headers:{'X-Filename':encodeURIComponent(f.name)},body:await f.arrayBuffer()});const j=await r.json();orig.value=j.text||'';if(j.error)check.textContent='Fehler: '+j.error}
async function run(op,src,dst){const r=await fetch('/'+op,{method:'POST',body:document.getElementById(src).value});
const j=await r.json();document.getElementById(dst).value=j.text;
if(j.mapping)check.textContent=Object.entries(j.mapping).map(([k,v])=>k.padEnd(16)+' <- '+v).join('\\n')||'nichts erkannt'}
</script>"""

class H(BaseHTTPRequestHandler):
    def _send(self, body, ctype):
        b = body.encode("utf-8")
        self.send_response(200); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        self._send(PAGE, "text/html; charset=utf-8")
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        if self.path == "/extract":
            try:
                out = {"text": extract_text(unquote(self.headers.get("X-Filename", "")), raw)}
            except Exception as e:
                out = {"text": "", "error": str(e)}
            return self._send(json.dumps(out), "application/json")
        text = raw.decode("utf-8")
        if self.path == "/anonymize":
            out, m = anonymize(text); MAPPING.clear(); MAPPING.update(m)
            self._send(json.dumps({"text": out, "mapping": m}), "application/json")
        elif self.path == "/deanonymize":
            self._send(json.dumps({"text": deanonymize(text, MAPPING)}), "application/json")
        elif self.path == "/clear":
            MAPPING.clear(); self._send("{}", "application/json")
    def log_message(self, *a): pass

if __name__ == "__main__":
    srv = HTTPServer(("127.0.0.1", 8765), H)
    print("Läuft auf http://127.0.0.1:8765  (Strg+C beendet und löscht die Zuordnung)")
    try: webbrowser.open("http://127.0.0.1:8765")
    except Exception: pass
    srv.serve_forever()
