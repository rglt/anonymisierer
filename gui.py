#!/usr/bin/env python3
"""Lokale Oberfläche im Browser (Design angelehnt an sensiqlabs.de, ohne externe Ressourcen).
Start: python gui.py  -> http://127.0.0.1:8765
Nur auf diesem Rechner erreichbar; andere Webseiten werden abgewiesen (Host- und Schlüsselprüfung).
Die Zuordnung bleibt im Arbeitsspeicher und wird nie auf die Festplatte geschrieben;
Beenden des Programms löscht sie. Das eigene App-Fenster (Store-Version) startet app.py."""
import hmac, json, os, secrets, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from dienst import GRENZE, Dienst, VERSION

PORT = 8765
MAX_BYTES = 80_000_000
# spellcheck=false ist Absicht: Die erweiterte Rechtschreibprüfung von Chrome und Edge schickt Eingaben ins Internet.
PAGE = """<!doctype html><html lang=de translate=no><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'__EVAL__; img-src data:; connect-src __CONNECT__; base-uri 'none'; form-action 'none'">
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
td:last-child{text-align:right}
button.klein{padding:3px 10px;font-size:.85rem;border-color:var(--rand);color:var(--leise)}
.warnung{background:var(--hinweis);border-left:5px solid var(--hinweis-rand);border-radius:10px;padding:10px 14px;margin:14px 0 0}
.warnung ul{margin:0;padding-left:18px}
.kopf .platz{flex:1}
button.pro{background:transparent;border-color:var(--cyan);color:var(--cyan);white-space:nowrap}button.pro:hover{background:rgba(39,211,245,.14)}
.marke,.marke:hover{background:transparent;border:1px solid var(--cyan);color:var(--cyan);border-radius:999px;padding:4px 14px;font-weight:700;font-size:.9rem}
.wahl{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:16px 0 8px}
.wahl>div{border:1px solid var(--rand);border-radius:12px;padding:14px 16px;display:flex;flex-direction:column}
.wahl .preis{font-size:1.45rem;font-weight:700;line-height:1.25;margin:2px 0}.wahl small{color:var(--leise);flex:1;margin-bottom:12px}
@media(max-width:460px){.wahl{grid-template-columns:1fr}}
.zaehler{margin-left:auto;align-self:center;color:var(--leise);font-size:.9rem;font-variant-numeric:tabular-nums}
.zaehler.voll{color:#a33b00;font-weight:600}
dialog{border:0;border-radius:var(--radius);padding:26px 28px;max-width:530px;width:calc(100% - 32px);color:var(--text);box-shadow:0 24px 70px rgba(16,25,68,.35)}
dialog::backdrop{background:rgba(16,25,68,.55)}
dialog h2{margin:0 0 6px;font-size:1.4rem}dialog ul{margin:12px 0;padding-left:20px}dialog li{margin:5px 0}
dialog .grund{background:var(--hinweis);border-left:5px solid var(--hinweis-rand);border-radius:10px;padding:10px 14px;margin:0 0 14px}
#lizenztext{white-space:pre-wrap;max-height:340px;overflow:auto;font:12px/1.45 Consolas,ui-monospace,monospace;background:#fbfcff;border:1px solid var(--rand);border-radius:10px;padding:12px}
[hidden]{display:none!important}
td code{background:var(--akzent-hell);padding:1px 6px;border-radius:6px}
#check{color:var(--leise);margin:8px 0 0}
#toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%) translateY(20px);background:var(--text);color:#fff;padding:10px 18px;border-radius:999px;opacity:0;transition:.25s;pointer-events:none}
#toast.an{opacity:1;transform:translateX(-50%)}
footer .recht{max-width:760px;margin:10px auto 0;border:0;padding:0;text-align:left}footer .recht summary{text-align:center}
footer{max-width:1140px;margin:auto;padding:0 20px 30px;color:var(--leise);font-size:.9rem;text-align:center}
</style>
<header><div class=kopf>
<svg width=44 height=44 viewBox="0 0 24 24" aria-hidden=true><path fill="#27d3f5" d="M12 2 4 5v6c0 5 3.4 9.7 8 11 4.6-1.3 8-6 8-11V5z"/><path fill="none" stroke="#101944" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m8.5 12 2.5 2.5 4.5-5"/></svg>
<div><span class=kicker>Datenschutz für die Schule</span><h1>Anonymisierer</h1><p>Personenbezogene Daten schützen, bevor ein Text an deine KI geht.</p></div>
<span class=platz></span><button class=pro id=proknopf onclick="proZeigen()" hidden>Pro holen</button><button class=marke id=promarke onclick="proZeigen()" title="Pro ist freigeschaltet" hidden>Pro</button></div></header>
<main>
<p class=hinweis><span aria-hidden=true>🔒</span><span>Alles läuft nur auf diesem Rechner, echte Daten verlassen ihn nicht. Prüfe den anonymisierten Text trotzdem kurz, bevor du ihn weitergibst.</span></p>

<section class=karte><h2><span class=nr>1</span>Original anonymisieren</h2>
<p class=unter>Text einfügen oder eine Datei laden, dann auf „Anonymisieren“ klicken. Du kannst mehrere Texte nacheinander anonymisieren.</p>
<div class=row><div>
<label class=datei id=zone><input type=file id=file accept=".pdf,.docx,.txt,.eml,.csv,.md" onchange="load(this.files[0]);this.value=''"><span aria-hidden=true>📄</span><span><b>Datei wählen</b> oder hierher ziehen <small>(PDF, Word, E-Mail oder Text)</small></span></label>
<label class=titel for=orig>Original mit echten Daten</label>
<textarea spellcheck=false autocomplete=off data-gramm=false id=orig placeholder="Text mit echten Daten hier einfügen …"></textarea>
<div class=aktionen><button class=haupt id=b1 onclick="anonymisieren(this)">Anonymisieren</button><span id=laden class=unter style="margin:0;align-self:center" hidden>Sprachmodelle werden geladen …</span><span class=zaehler id=zaehler hidden></span></div></div>
<div><label class=titel for=anon>Anonymisierter Text (für deine KI)</label>
<textarea spellcheck=false autocomplete=off data-gramm=false id=anon placeholder="Hier erscheint der Text mit Platzhaltern wie <Name_1>"></textarea>
<div class=aktionen><button onclick="kopieren(anon)">Kopieren</button>
<button id=wordraus onclick="wordSpeichern(this)" title="Dieselbe Word-Datei mit Platzhaltern speichern, Layout bleibt gleich" hidden>Als Word speichern</button>
<button class=leise onclick="markiertes()" title="Einen übersehenen Namen im Text markieren und hier klicken">Markiertes ersetzen</button></div></div></div>
<div class=warnung id=wordhinweis role=status hidden></div>
<details id=kontrolle><summary>Kontrolle: Das wurde ersetzt</summary>
<p class=unter style="margin:8px 0 0">Steht rechts noch ein Name? Markieren und „Markiertes ersetzen“ klicken. Wurde etwas zu viel ersetzt, hole es mit „Stehen lassen“ zurück.</p><div id=check>Noch nichts anonymisiert.</div></details>
</section>

<section class=karte><h2><span class=nr>2</span>Antwort deiner KI zurückübersetzen</h2>
<p class=unter>Antwort mit Platzhaltern einfügen, dann auf „Zurückübersetzen“ klicken. Die echten Namen werden wieder eingesetzt.</p>
<div class=row><div><label class=titel for=reply>Antwort deiner KI</label>
<textarea spellcheck=false autocomplete=off data-gramm=false id=reply placeholder="Antwort deiner KI mit Platzhaltern hier einfügen …"></textarea>
<div class=aktionen><button class=haupt onclick="zurueck(this)">Zurückübersetzen</button>
<button id=wordrein onclick="wordfile.click()" title="Word-Datei mit Platzhaltern wählen. Das Layout bleibt gleich." hidden>Word-Datei zurückübersetzen</button>
<input type=file id=wordfile accept=".docx" hidden onchange="wordZurueck(this.files[0]);this.value=''"></div></div>
<div><label class=titel for=final>Fertiger Text mit echten Daten</label>
<textarea spellcheck=false autocomplete=off data-gramm=false id=final placeholder="Hier erscheint der fertige Text"></textarea>
<div class=aktionen><button onclick="kopieren(final)">Kopieren</button>
<button class=leise id=weg onclick="loeschen()">Alles löschen</button></div></div></div>
<p class=warnung id=offen role=alert hidden></p>
</section>
</main>
<footer>Die Zuordnung der Namen liegt nur im Arbeitsspeicher. Schließt du __FENSTERNAME__, wird sie gelöscht.<br>Anonymisierer __VERSION__ · ohne Gewähr
<details class=recht><summary>Datenschutz</summary><p>Dieses Programm verarbeitet deine Texte ausschließlich auf diesem Rechner. Es sendet nichts ins Internet, legt keine Texte, Namen oder Zuordnungen auf der Festplatte ab, braucht kein Konto und enthält weder Werbung noch Nutzungsstatistik. Texte, die du kopierst, liegen wie immer in der Windows-Zwischenablage.</p>
<p id=shoptext hidden>Pro kaufst oder abonnierst du bei Microsoft: Windows zeigt das Kauffenster und verbindet sich dafür mit dem Microsoft Store. Wir sehen keine Zahlungsdaten. Die App merkt sich auf diesem Rechner nur, dass Pro freigeschaltet ist, beim Abo mit dem Ablaufdatum. Word-Dateien speichert sie nur dort, wo du es auswählst.</p>
<p>Texte mit Platzhaltern sind rechtlich meist noch pseudonymisierte Daten: Wer den Zusammenhang kennt, kann Personen manchmal trotzdem erraten. Prüfe deshalb auch Angaben wie besondere Vorfälle, Diagnosen oder Funktionen, bevor du einen Text weitergibst.</p></details>
<details class=recht ontoggle="lizenzen(this)"><summary>Lizenzen</summary><div id=lizenztext tabindex=0>Wird geladen …</div></details></footer>
<dialog id=pro aria-labelledby=protitel><p class=grund id=progrund hidden></p><h2 id=protitel>Anonymisierer Pro</h2>
<p class=unter id=prostand>Kaufen oder monatlich zahlen: Beides kann dasselbe.</p>
<ul><li><b>Beliebig lange Texte</b> statt __GRENZE__ Zeichen pro Text</li><li><b>Word rein, Word raus:</b> Die Datei behält ihr Layout, auch Kopfzeilen, Fußnoten und Kommentare werden bearbeitet</li></ul>
<div class=wahl id=wahl><div id=wahlkauf><b>Einmalig</b><span class=preis id=preiskauf>Einmal zahlen</span><small>Gehört dir dauerhaft, kein Abo</small><button class=haupt onclick="kaufen(this,'kauf')">Kaufen</button></div>
<div id=wahlabo><b>Monatlich</b><span class=preis id=preisabo>Monatsabo</span><small>Verlängert sich jeden Monat, jederzeit kündbar</small><button onclick="kaufen(this,'abo')">Abo starten</button></div></div>
<p class=unter id=vergleich hidden></p>
<p class=unter id=profrei>Erkennung und Zurückübersetzen sind in beiden Versionen gleich.</p>
<div class=aktionen><button class="leise klein" onclick="pro.close()">Schließen</button><button class="leise klein" id=abokonto onclick="mit(this,()=>ruf('abo_verwalten'))" hidden>Abo verwalten oder kündigen</button>
<button class="leise klein" id=kaufpruefen onclick="kaufen(this)">Schon gekauft? Prüfen</button></div></dialog>
<div id=toast role=status></div>
<script>
function zeige(t,ms=2400){toast.textContent=t;toast.classList.add('an');clearTimeout(zeige.t);zeige.t=setTimeout(()=>toast.classList.remove('an'),ms)}
function kopieren(el){if(!el.value){zeige('Das Feld ist noch leer');return}
(navigator.clipboard?navigator.clipboard.writeText(el.value):Promise.reject()).catch(()=>{el.focus();el.select();document.execCommand('copy')}).then(()=>zeige('Kopiert ✓'))}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
const FENSTER=__FENSTER__,SCHLUESSEL="__SCHLUESSEL__";
const bruecke=!FENSTER?null:new Promise(ok=>{if(window.pywebview&&window.pywebview.api&&window.pywebview.api.ruf)ok();else window.addEventListener('pywebviewready',()=>ok())});
async function ruf(op,daten={}){let j;
try{if(FENSTER){await bruecke;j=await window.pywebview.api.ruf(op,daten)}
else j=await(await fetch('/'+op,{method:'POST',headers:{'Content-Type':'application/json','X-Anonymisierer':SCHLUESSEL},body:JSON.stringify(daten)})).json()}
catch(e){throw Error(FENSTER?'Das Programm antwortet nicht.':'Läuft das Programmfenster noch? Falls ja, diese Seite neu laden.')}
if(j.error){const f=Error(j.error);f.pro=j.pro;throw f}return j}
async function mit(btn,tu){const alt=btn&&btn.textContent;if(btn){btn.disabled=true;btn.textContent='Bitte warten …'}
try{return await tu()}catch(e){if(e.pro)proZeigen(e.message);else zeige(e.message,6000)}finally{if(btn){btn.disabled=false;btn.textContent=alt}}}
function base64(f){return new Promise((ok,nein)=>{const l=new FileReader();l.onload=()=>ok(String(l.result).split(',')[1]||'');l.onerror=()=>nein(Error('Datei konnte nicht gelesen werden'));l.readAsDataURL(f)})}
let stand={grenze:null,aktiv:true,shop:false,word:false};
const zahl=n=>n.toLocaleString('de-DE');
function zaehlen(){const n=orig.value.trim().length,g=stand.grenze;zaehler.hidden=!g;if(g){zaehler.textContent=zahl(n)+' von '+zahl(g)+' Zeichen';zaehler.classList.toggle('voll',n>g)}}
function uebernehmen(j){stand=j;proknopf.hidden=!j.shop||j.aktiv;promarke.hidden=!j.shop||!j.aktiv;shoptext.hidden=!j.shop;wordrein.hidden=!j.word;
wordraus.textContent=j.shop&&!j.aktiv?'Als Word speichern (Pro)':'Als Word speichern';if(j.shop)angebote(j);zaehlen()}
function angebote(j){const p=j.preise||{},abo=j.art==='abo',kauf=j.art==='kauf';
preiskauf.textContent=p.kauf||'Einmal zahlen';preisabo.textContent=p.abo?p.abo+' pro Monat':'Monatsabo';
wahl.hidden=kauf;wahlabo.hidden=abo;abokonto.hidden=!abo&&!j.abo_laeuft;kaufpruefen.hidden=j.aktiv;profrei.hidden=j.aktiv;
prostand.textContent=kauf?(j.abo_laeuft?'Pro gehört dir dauerhaft. Dein Abo läuft trotzdem noch: Kündige es im Microsoft-Konto, sonst zahlst du weiter.':'Pro gehört dir dauerhaft. Danke!')
:abo?'Dein Abo ist bezahlt bis '+j.bis+' und verlängert sich, wenn du es nicht kündigst. Du kannst jederzeit auf den einmaligen Kauf wechseln.':'Kaufen oder monatlich zahlen: Beides kann dasselbe.';
vergleich.hidden=!j.guenstiger_ab||kauf||abo;vergleich.textContent='Ab dem '+j.guenstiger_ab+'. Monat ist der einmalige Kauf günstiger.'}
function hinweise(liste){wordhinweis.hidden=!liste||!liste.length;wordhinweis.innerHTML=liste&&liste.length?'<ul>'+liste.map(h=>'<li>'+esc(h)+'</li>').join('')+'</ul>':''}
function load(f){if(!f)return;if(f.size>50e6){zeige('Die Datei ist zu groß (höchstens 50 MB).',5000);return}zeige('Datei wird gelesen …');
return mit(null,async()=>{const j=await ruf('extract',{name:f.name,inhalt:await base64(f)});orig.value=j.text;anon.value='';wordraus.hidden=true;hinweise(j.hinweise);zaehlen();zeige('Datei geladen: '+f.name)})}
function wordSpeichern(btn){return mit(btn,async()=>{const j=await ruf('word_speichern',{original:orig.value,anonym:anon.value});hinweise(j.hinweise);zeige(j.gespeichert?'Gespeichert: '+j.gespeichert:'Nicht gespeichert',4000)})}
function wordZurueck(f){if(!f)return;zeige('Word-Datei wird zurückübersetzt …',8000);
return mit(wordrein,async()=>{const j=await ruf('word_zurueck',{name:f.name,inhalt:await base64(f)});offeneZeigen(j.offen);zeige(j.gespeichert?'Gespeichert: '+j.gespeichert:'Nicht gespeichert',4000)})}
function proZeigen(grund){progrund.hidden=!grund;progrund.textContent=grund||'';if(!pro.open)pro.showModal();ruf('status').then(uebernehmen).catch(()=>{})}
function kaufen(btn,art){return mit(btn,async()=>{const j=await ruf('kaufen',art?{art}:{nur_pruefen:true});uebernehmen(j);
if(j.aktiv&&!j.abo_laeuft)pro.close();progrund.hidden=false;progrund.textContent=j.meldung;if(j.aktiv)zeige(j.meldung,5000)})}
function lizenzen(d){if(d.open&&!d.dataset.da)ruf('lizenzen').then(j=>{d.dataset.da=1;lizenztext.textContent=j.text}).catch(e=>{lizenztext.textContent=e.message})}
orig.addEventListener('input',()=>{zaehlen();wordraus.hidden=true});
function tabelle(j){anon.value=j.text;const e=Object.entries(j.ersetzt);
check.innerHTML=e.length?'<table><tr><th>Platzhalter</th><th>Ersetzt</th><th></th></tr>'+e.map(([k,v])=>'<tr><td><code>'+esc(k)+'</code></td><td>'+esc(v)+'</td><td><button class=klein data-ph="'+esc(k)+'">Stehen lassen</button></td></tr>').join('')+'</table>':'Nichts erkannt. Bitte den Text selbst prüfen.';
kontrolle.open=true;return e.length}
function anonymisieren(btn){if(!orig.value.trim()){zeige('Bitte zuerst einen Text einfügen');return}
return mit(btn,async()=>{const j=await ruf('anonymize',{text:orig.value}),n=tabelle(j);wordraus.hidden=!j.word;zeige(n===1?'1 Angabe ersetzt':n+' Angaben ersetzt')})}
function markiertes(){const w=anon.value.slice(anon.selectionStart,anon.selectionEnd).trim();
if(!w){zeige('Erst im rechten Feld den Namen markieren');return}
return mit(null,async()=>{tabelle(await ruf('ergaenzen',{text:anon.value,wert:w}));zeige('„'+w+'“ ersetzt')})}
check.addEventListener('click',e=>{const ph=e.target.dataset&&e.target.dataset.ph;if(ph)mit(null,async()=>{tabelle(await ruf('zuruecknehmen',{text:anon.value,platzhalter:ph}));zeige('Bleibt im Klartext stehen')})});
function zurueck(btn){if(!reply.value.trim()){zeige('Bitte zuerst die Antwort einfügen');return}
return mit(btn,async()=>{const j=await ruf('deanonymize',{text:reply.value});final.value=j.text;offeneZeigen(j.offen);
zeige(j.offen.length?'Fertig, bitte Hinweis beachten':'Fertig ✓')})}
function offeneZeigen(l){offen.hidden=!l.length;offen.textContent=l.length?'Ohne echten Wert geblieben: '+l.join(', ')+'. Diese Platzhalter hat die KI erfunden oder sie stammen aus einer früheren Sitzung. Bitte im Text prüfen.':''}
function loeschen(){if(!weg.dataset.sicher){weg.dataset.sicher=1;weg.textContent='Wirklich alles löschen?';setTimeout(()=>{delete weg.dataset.sicher;weg.textContent='Alles löschen'},3500);return}
return mit(null,async()=>{await ruf('clear');for(const f of [orig,anon,reply,final])f.value='';check.textContent='Noch nichts anonymisiert.';offen.hidden=true;wordraus.hidden=true;hinweise();zaehlen();zeige('Texte und Zuordnung gelöscht')})}
(async function warten(){try{const j=await ruf('status');uebernehmen(j);laden.hidden=j.bereit;
if(!j.bereit)setTimeout(warten,700);else if(j.shop&&!j.aktiv&&(warten.n=(warten.n||0)+1)<6)setTimeout(warten,5000)}catch(e){laden.hidden=false;laden.textContent=e.message}})();
['dragenter','dragover'].forEach(ev=>zone.addEventListener(ev,e=>{e.preventDefault();zone.classList.add('ziehen')}));
['dragleave','drop'].forEach(ev=>zone.addEventListener(ev,e=>{e.preventDefault();zone.classList.remove('ziehen')}));
zone.addEventListener('drop',e=>load(e.dataTransfer.files[0]));
</script>
"""


def seite(fenster=False, schluessel=""):
    """Die Oberfläche als HTML. Im App-Fenster läuft alles über die eingebaute Brücke, ohne Netzwerk."""
    return (PAGE.replace("__FENSTERNAME__", "das Fenster" if fenster else "das schwarze Programmfenster")
            .replace("__FENSTER__", "true" if fenster else "false").replace("__SCHLUESSEL__", schluessel)
            .replace("__EVAL__", " 'unsafe-eval'" if fenster else "").replace("__CONNECT__", "'none'" if fenster else "'self'")
            .replace("__VERSION__", VERSION).replace("__GRENZE__", f"{GRENZE:,}".replace(",", ".")))


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # unter Windows könnten sonst zwei Programme denselben Port nutzen

    def __init__(self, port=PORT, dienst=None):
        self.dienst = dienst or Dienst()
        self.schluessel = secrets.token_urlsafe(24)  # neu bei jedem Start, steht nur in der eigenen Seite
        super().__init__(("127.0.0.1", port), H)


class H(BaseHTTPRequestHandler):
    def _send(self, body, ctype, code=200):
        b = body.encode("utf-8")
        self.send_response(code)
        for k, v in (("Content-Type", ctype), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"),
                     ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(b)

    def _nein(self, code, text):
        self.close_connection = True
        self._send(json.dumps({"error": text}), "application/json", code)

    def _eigener_host(self):
        """Nur Aufrufe unter der eigenen Adresse: verhindert Zugriff fremder Seiten per DNS-Rebinding."""
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        if not self._eigener_host():
            return self._nein(403, "Zugriff verweigert.")
        if self.path.split("?")[0] != "/":
            return self._nein(404, "Nicht gefunden.")
        self._send(seite(schluessel=self.server.schluessel), "text/html; charset=utf-8")

    def do_POST(self):
        gleich = hmac.compare_digest(self.headers.get("X-Anonymisierer", "").encode(), self.server.schluessel.encode())
        if not self._eigener_host() or not gleich:
            return self._nein(403, "Zugriff verweigert. Bitte die Seite neu laden.")
        try:
            n = int(self.headers.get("Content-Length", 0))
        except ValueError:
            n = -1
        if not 0 <= n <= MAX_BYTES:
            return self._nein(413, "Die Datei ist zu groß.")
        try:
            daten = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._nein(400, "Ungültige Anfrage.")
        self._send(json.dumps(self.server.dienst.ruf(self.path[1:], daten)), "application/json")

    def log_message(self, *a):
        pass


def main():
    url = f"http://127.0.0.1:{PORT}"
    try:
        srv = Server()
    except OSError:
        print(f"Der Anonymisierer läuft offenbar schon: {url}")
        webbrowser.open(url)
        return
    srv.dienst.vorladen()
    print(f"Läuft auf {url}  (Strg+C beendet und löscht die Zuordnung)")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
