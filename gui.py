#!/usr/bin/env python3
"""Lokale Oberfläche (Design angelehnt an sensiqlabs.de, ohne externe Ressourcen). Start: python gui.py  -> http://127.0.0.1:8765
Nur auf diesem Rechner erreichbar. Die Zuordnung bleibt im Arbeitsspeicher
und wird nie auf die Festplatte geschrieben; Beenden des Programms löscht sie."""
import json, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from anon import anonymize, deanonymize
from files import extract_text
from urllib.parse import unquote

MAPPING = {}
PAGE = """<!doctype html><html lang=de><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Anonymisierer</title>
<link rel=icon href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath fill='%23101944' d='M12 2 4 5v6c0 5 3.4 9.7 8 11 4.6-1.3 8-6 8-11V5z'/%3E%3C/svg%3E">
<style>
/* Farben zentral: zum Anpassen an ein anderes Design nur diese Werte ändern */
:root{--akzent:#2f6bff;--akzent-dunkel:#1d4fe0;--akzent-hell:#e8eeff;--cyan:#27d3f5;--navy:#101944;--navy2:#18245c;
--hinweis:#fff6e0;--hinweis-rand:#f0c869;--grund:#f1f5ff;--karte:#fff;--text:#121833;--leise:#4d5677;--rand:#d5dcf0;--radius:14px}
*{box-sizing:border-box}
body{margin:0;background:var(--grund);color:var(--text);font:16px/1.55 Inter,"Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif}
header{background:linear-gradient(135deg,var(--navy),var(--navy2));color:#fff}
h1,h2{font-family:"Space Grotesk",Inter,"Segoe UI",system-ui,sans-serif;font-weight:700;letter-spacing:-.01em}
.kicker{display:block;text-transform:uppercase;letter-spacing:.08em;font-size:.78rem;font-weight:600;color:var(--cyan)}
.kopf{max-width:1140px;margin:auto;padding:28px 20px 30px;display:flex;gap:14px;align-items:center}
.kopf svg{flex:none}.kopf h1{margin:0;font-size:2rem;color:#eef2ff}.kopf p{margin:4px 0 0;color:#c9d3f5}
main{max-width:1140px;margin:auto;padding:20px}
.hinweis{background:var(--hinweis);border-left:5px solid var(--hinweis-rand);border-radius:10px;padding:12px 16px;margin-bottom:20px;display:flex;gap:10px;align-items:flex-start}
.karte{background:var(--karte);border:1px solid var(--rand);border-radius:var(--radius);padding:22px 24px;margin-bottom:22px}
.karte h2{margin:0 0 4px;font-size:1.25rem;display:flex;align-items:center;gap:10px}
.nr{background:var(--cyan);color:#06123a;font-weight:700;border-radius:50%;width:30px;height:30px;display:inline-grid;place-items:center;font-size:1rem;flex:none}
.unter{margin:0 0 14px;color:var(--leise)}
.row{display:grid;grid-template-columns:1fr 1fr;gap:20px}
@media(max-width:820px){.row{grid-template-columns:1fr}}
label.titel{display:block;font-weight:600;margin-bottom:6px}
textarea{width:100%;height:260px;padding:12px;border:1px solid var(--rand);border-radius:10px;background:#fbfcff;color:var(--text);font:14px/1.5 Consolas,ui-monospace,monospace;resize:vertical}
textarea:focus,button:focus-visible,.datei:focus-within{outline:3px solid rgba(39,211,245,.35);border-color:var(--akzent)}
.aktionen{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
button{font:inherit;cursor:pointer;border-radius:10px;padding:10px 18px;border:1px solid var(--akzent);background:#fff;color:var(--akzent);font-weight:600}
button:hover{background:var(--akzent-hell)}
button.haupt{background:var(--cyan);border-color:var(--cyan);color:#06123a}button.haupt:hover{background:#12bfe2;border-color:#12bfe2}
button.leise{border-color:var(--rand);color:var(--leise)}
button:disabled{opacity:.6;cursor:wait}
.datei{display:flex;align-items:center;gap:12px;border:2px dashed var(--rand);border-radius:10px;padding:10px 14px;margin-bottom:10px;cursor:pointer;color:var(--leise)}
.datei:hover,.datei.ziehen{border-color:var(--akzent);background:var(--akzent-hell)}
.datei input{display:none}.datei b{color:var(--akzent)}
details{margin-top:16px;border-top:1px solid var(--rand);padding-top:12px}
summary{cursor:pointer;font-weight:600}
table{border-collapse:collapse;margin-top:10px;width:100%;font-size:.95rem}
th,td{text-align:left;padding:6px 10px;border-bottom:1px solid var(--rand)}th{color:var(--leise);font-weight:600}
td code{background:var(--akzent-hell);padding:1px 6px;border-radius:6px}
#check{color:var(--leise);margin:8px 0 0}
#toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%) translateY(20px);background:var(--text);color:#fff;padding:10px 18px;border-radius:999px;opacity:0;transition:.25s;pointer-events:none}
#toast.an{opacity:1;transform:translateX(-50%)}
footer{max-width:1140px;margin:auto;padding:0 20px 30px;color:var(--leise);font-size:.9rem;text-align:center}
</style>
<header><div class=kopf>
<svg width=44 height=44 viewBox="0 0 24 24" aria-hidden=true><path fill="#27d3f5" d="M12 2 4 5v6c0 5 3.4 9.7 8 11 4.6-1.3 8-6 8-11V5z"/><path fill="none" stroke="#101944" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m8.5 12 2.5 2.5 4.5-5"/></svg>
<div><span class=kicker>Datenschutz für die Schule</span><h1>Anonymisierer</h1><p>Personenbezogene Daten schützen, bevor ein Text an deine KI geht.</p></div></div></header>
<main>
<p class=hinweis><span aria-hidden=true>🔒</span><span>Alles läuft nur auf diesem Rechner, echte Daten verlassen ihn nicht. Prüfe den anonymisierten Text trotzdem kurz, bevor du ihn weitergibst.</span></p>

<section class=karte><h2><span class=nr>1</span>Original anonymisieren</h2>
<p class=unter>Text einfügen oder eine Datei laden, dann auf „Anonymisieren“ klicken.</p>
<div class=row><div>
<label class=datei id=zone><input type=file id=file accept=".pdf,.docx,.txt" onchange="load(this.files[0])"><span aria-hidden=true>📄</span><span><b>Datei wählen</b> oder hierher ziehen <small>(PDF, Word oder Text)</small></span></label>
<label class=titel for=orig>Original mit echten Daten</label>
<textarea id=orig placeholder="Text mit echten Daten hier einfügen …"></textarea>
<div class=aktionen><button class=haupt id=b1 onclick="run('anonymize','orig','anon',this)">Anonymisieren</button></div></div>
<div><label class=titel for=anon>Anonymisierter Text (für deine KI)</label>
<textarea id=anon placeholder="Hier erscheint der Text mit Platzhaltern wie <Name_1>"></textarea>
<div class=aktionen><button onclick="kopieren(anon)">Kopieren</button></div></div></div>
<details id=kontrolle><summary>Kontrolle: Das wurde ersetzt</summary><div id=check>Noch nichts anonymisiert.</div></details>
</section>

<section class=karte><h2><span class=nr>2</span>Antwort deiner KI zurückübersetzen</h2>
<p class=unter>Antwort mit Platzhaltern einfügen, dann auf „Zurückübersetzen“ klicken. Die echten Namen werden wieder eingesetzt.</p>
<div class=row><div><label class=titel for=reply>Antwort deiner KI</label>
<textarea id=reply placeholder="Antwort deiner KI mit Platzhaltern hier einfügen …"></textarea>
<div class=aktionen><button class=haupt onclick="run('deanonymize','reply','final',this)">Zurückübersetzen</button></div></div>
<div><label class=titel for=final>Fertiger Text mit echten Daten</label>
<textarea id=final placeholder="Hier erscheint der fertige Text"></textarea>
<div class=aktionen><button onclick="kopieren(final)">Kopieren</button>
<button class=leise onclick="loeschen()">Zuordnung löschen</button></div></div></div>
</section>
</main>
<footer>Die Zuordnung der Namen liegt nur im Arbeitsspeicher. Schließt du das schwarze Programmfenster, wird sie gelöscht.</footer>
<div id=toast role=status></div>
<script>
function zeige(t){toast.textContent=t;toast.classList.add('an');clearTimeout(zeige.t);zeige.t=setTimeout(()=>toast.classList.remove('an'),2200)}
function kopieren(el){if(!el.value){zeige('Das Feld ist noch leer');return}
(navigator.clipboard?navigator.clipboard.writeText(el.value):Promise.reject()).catch(()=>{el.select();document.execCommand('copy')}).then(()=>zeige('Kopiert ✓'))}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
async function load(f){if(!f)return;zeige('Datei wird gelesen …');
const r=await fetch('/extract',{method:'POST',headers:{'X-Filename':encodeURIComponent(f.name)},body:await f.arrayBuffer()});
const j=await r.json();orig.value=j.text||'';if(j.error){check.textContent='Fehler: '+j.error;kontrolle.open=true;zeige('Datei konnte nicht gelesen werden')}else zeige('Datei geladen: '+f.name)}
async function run(op,src,dst,btn){btn.disabled=true;const alt=btn.textContent;btn.textContent='Bitte warten …';
try{const r=await fetch('/'+op,{method:'POST',body:document.getElementById(src).value});
const j=await r.json();document.getElementById(dst).value=j.text;
if(j.mapping){const e=Object.entries(j.mapping);
check.innerHTML=e.length?'<table><tr><th>Platzhalter</th><th>Ersetzt</th></tr>'+e.map(([k,v])=>'<tr><td><code>'+esc(k)+'</code></td><td>'+esc(v)+'</td></tr>').join('')+'</table>':'Nichts erkannt. Bitte den Text selbst prüfen.';
kontrolle.open=true;zeige(e.length+' Angaben ersetzt')}else zeige('Fertig ✓')}
catch(e){zeige('Fehler: Läuft das Programmfenster noch?')}finally{btn.disabled=false;btn.textContent=alt}}
function loeschen(){fetch('/clear',{method:'POST'}).then(()=>{check.textContent='Zuordnung gelöscht.';zeige('Zuordnung gelöscht')})}
['dragenter','dragover'].forEach(ev=>zone.addEventListener(ev,e=>{e.preventDefault();zone.classList.add('ziehen')}));
['dragleave','drop'].forEach(ev=>zone.addEventListener(ev,e=>{e.preventDefault();zone.classList.remove('ziehen')}));
zone.addEventListener('drop',e=>load(e.dataTransfer.files[0]));
</script>
"""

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
