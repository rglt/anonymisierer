#!/usr/bin/env python3
"""Lokale Oberfläche im Browser (weiches Relief-Design in Hell und Dunkel, ohne externe Ressourcen).
Start: python gui.py  -> http://127.0.0.1:8765
Nur auf diesem Rechner erreichbar; andere Webseiten werden abgewiesen (Host- und Schlüsselprüfung).
Die Zuordnung bleibt im Arbeitsspeicher und wird nie auf die Festplatte geschrieben;
Beenden des Programms löscht sie. Das eigene App-Fenster (Store-Version) startet app.py."""
import hmac, json, os, secrets, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import schrift
from dienst import GRENZE, Dienst, VERSION

PORT = 8765
MAX_BYTES = 80_000_000
# spellcheck=false ist Absicht: Die erweiterte Rechtschreibprüfung von Chrome und Edge schickt Eingaben ins Internet.
PAGE = """<!doctype html><html lang=de translate=no><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'__EVAL__; img-src data:; font-src data:; connect-src __CONNECT__; base-uri 'none'; form-action 'none'">
<title>Anonymisierer</title>
<link rel=icon href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath fill='%23f4602a' d='M12 2 4 5v6c0 5 3.4 9.7 8 11 4.6-1.3 8-6 8-11V5z'/%3E%3C/svg%3E">
<style>
@font-face{font-family:"Red Hat Display";src:url(data:font/woff2;base64,__SCHRIFT_DISPLAY__) format("woff2");font-weight:300 900}
@font-face{font-family:"Red Hat Text";src:url(data:font/woff2;base64,__SCHRIFT_TEXT__) format("woff2");font-weight:300 700}
/* Farben zentral: zum Anpassen an ein anderes Design nur diese Werte ändern. Grafik darf --akzent nutzen,
   Schrift und Knöpfe mit weißer Schrift --akzent-text bzw. --knopf (sonst reicht der Kontrast nicht). */
:root{color-scheme:light;--grund:#e3e5ea;--karte:#eceef2;--feld:#e6e8ed;--text:#1f2228;--leise:#565b66;--rand:#d3d6de;
--akzent:#f4602a;--akzent2:#ff9a3d;--akzent-text:#b83a0b;--knopf:#c9410c;--knopf2:#d4490f;--saeule:#a3a8b8;--strich:#c9ccd5;
--licht:#fff;--schatten:#c3c7d0;--innen:#c6c9d2;--hinweis:#f7e6da;--schein:rgba(244,96,42,.32);--radius:26px}
:root[data-thema=dunkel]{color-scheme:dark;--grund:#22252b;--karte:#2a2d34;--feld:#24272d;--text:#eceef2;--leise:#a9aebb;--rand:#3a3e47;
--akzent:#ff6d36;--akzent2:#ffa04a;--akzent-text:#ff9a6b;--saeule:#6d7383;--strich:#434852;
--licht:#343841;--schatten:#17191d;--innen:#1a1c21;--hinweis:#43322a;--schein:rgba(255,109,54,.28)}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;background:var(--grund);color:var(--text);font:400 15.5px/1.5 "Red Hat Text","Segoe UI",system-ui,sans-serif;display:grid;grid-template-columns:auto minmax(0,1fr)}
h1,h2,.gross{font-family:"Red Hat Display","Segoe UI",system-ui,sans-serif}
.hoch{box-shadow:10px 10px 24px var(--schatten),-8px -8px 20px var(--licht)}
.tief,textarea,.datei{box-shadow:inset 4px 4px 9px var(--innen),inset -4px -4px 9px var(--licht)}
/* Leiste links */
nav{position:sticky;top:0;height:100vh;padding:22px 0 22px 22px}
nav>div{height:100%;width:92px;border-radius:32px;background:var(--karte);padding:18px 8px;display:flex;flex-direction:column;align-items:center;gap:10px}
nav .logo{width:52px;height:52px;border-radius:50%;display:grid;place-items:center;margin-bottom:12px}
nav button{width:76px;padding:10px 2px 8px;border-radius:20px;background:none;box-shadow:none;color:var(--leise);font-size:.8rem;font-weight:500;display:flex;flex-direction:column;align-items:center;gap:4px}
nav button:hover{color:var(--text);background:none}
nav button[aria-current=page]{color:var(--akzent-text);font-weight:600;box-shadow:inset 4px 4px 9px var(--innen),inset -4px -4px 9px var(--licht)}
nav .unten{margin-top:auto}
svg.zeichen{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;flex:none}
/* Kopf */
main{padding:26px 34px 22px;max-width:1500px;width:100%;margin:0 auto;display:flex;flex-direction:column;min-height:100vh}
.kopf{display:flex;align-items:flex-start;gap:14px;margin-bottom:20px}
.kopf h1{margin:0;font-weight:300;font-size:2.35rem;line-height:1.15;letter-spacing:-.02em}
.kopf p{margin:4px 0 0;color:var(--leise)}.kopf p b{color:var(--text);font-weight:600}
.kopf .platz{flex:1}
.ansicht{display:grid;gap:24px;flex:1;align-content:start}
.karte{background:var(--karte);border-radius:var(--radius);padding:20px 24px 22px;min-width:0}
.karte h2{margin:0;font:500 1.02rem/1.4 "Red Hat Text","Segoe UI",sans-serif;color:var(--leise)}
.row{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px}
.zahlen{display:grid;grid-template-columns:250px minmax(300px,1fr) minmax(0,1.5fr);gap:24px}
.zahlen.ohnegrenze{grid-template-columns:minmax(300px,1fr) minmax(0,1.6fr)}
label.titel{display:block;font-weight:500;color:var(--leise);font-size:1.02rem}
.oben{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:12px;min-height:42px}
textarea{display:block;width:100%;height:clamp(210px,calc(100vh - 622px),900px);padding:16px 18px;border:1px solid var(--rand);border-radius:18px;background:var(--feld);color:var(--text);font:14.5px/1.55 "Red Hat Text","Segoe UI",sans-serif;resize:vertical}
#ansicht2 textarea{height:clamp(260px,calc(100vh - 370px),1100px)}
textarea::placeholder{color:var(--leise);opacity:1}
:focus-visible,.datei:focus-within{outline:2px solid var(--akzent-text);outline-offset:2px}
.aktionen{display:flex;flex-wrap:wrap;gap:12px;margin-top:16px;align-items:center}
.unter{margin:0;color:var(--leise)}
/* Knöpfe */
button{font:500 .97rem/1.3 "Red Hat Text","Segoe UI",sans-serif;cursor:pointer;border-radius:999px;padding:11px 20px;border:1px solid transparent;background:var(--karte);color:var(--text);box-shadow:4px 4px 10px var(--schatten),-4px -4px 10px var(--licht)}
button:hover{color:var(--akzent-text)}
button:active{box-shadow:inset 3px 3px 7px var(--innen),inset -3px -3px 7px var(--licht)}
button.haupt{background:linear-gradient(135deg,var(--knopf2),var(--knopf));color:#fff;font-weight:600;padding:12px 24px;box-shadow:0 6px 18px var(--schein),4px 4px 10px var(--schatten),-4px -4px 10px var(--licht)}
button.haupt:hover{color:#fff;filter:brightness(.94)}
button.haupt::after{content:" →"}
button.leise{color:var(--leise)}button.leise:hover{color:var(--text)}
button:disabled{opacity:.65;cursor:wait}
button.klein{padding:5px 13px;font-size:.86rem;color:var(--leise);box-shadow:2px 2px 6px var(--schatten),-2px -2px 6px var(--licht)}
button.rund{width:46px;height:46px;padding:0;display:grid;place-items:center;flex:none}
button.pro{color:var(--akzent-text);font-weight:600;white-space:nowrap}
.marke{color:var(--akzent-text);font-weight:700}
.datei{display:inline-flex;align-items:center;gap:9px;border:1px solid var(--rand);border-radius:999px;padding:8px 16px;cursor:pointer;color:var(--leise);font-size:.93rem;background:var(--feld)}
.datei:hover{border-color:var(--akzent);color:var(--text)}
.datei input{position:absolute;width:1px;height:1px;opacity:0}.datei b{color:var(--akzent-text);font-weight:600}.datei svg{width:18px;height:18px}.datei span{white-space:nowrap}
.karte.ziehen{outline:2px dashed var(--akzent);outline-offset:-8px}
/* Anzeige für die Textlänge */
.uhr{position:relative;width:166px;height:166px;margin:4px auto 6px}
.uhr svg{display:block;width:166px;height:166px;filter:drop-shadow(5px 6px 9px var(--schatten))}
.uhr .teller{fill:var(--karte)}
.uhr line{stroke:var(--strich);stroke-width:3.4;stroke-linecap:round;transition:stroke .25s}
.uhr line.an{stroke:url(#verlauf)}
.uhr.voll line.an{stroke:var(--akzent-text)}
.uhr .mitte{position:absolute;inset:36px;border-radius:50%;background:var(--karte);display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
.gross{font-weight:300;font-size:1.5rem;line-height:1.1;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.mitte small{color:var(--leise);font-size:.74rem;line-height:1.2}
.zaehler{color:var(--leise);font-size:.88rem;text-align:center;display:block;font-variant-numeric:tabular-nums}
.zaehler.voll{color:var(--akzent-text);font-weight:600}
/* Säulen: Wie viel wurde ersetzt? */
.saeulen{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-top:14px;text-align:center}
.saeulen b{display:block;font:300 1.4rem/1.2 "Red Hat Display","Segoe UI",sans-serif;font-variant-numeric:tabular-nums}
.saeulen i{display:flex;align-items:flex-end;width:42px;height:104px;margin:6px auto;border-radius:21px;padding:5px;background:var(--feld)}
.saeulen i::before{content:"";width:100%;height:var(--h,0);min-height:var(--m,0);border-radius:16px;background:var(--saeule);transition:height .5s cubic-bezier(.2,.8,.2,1)}
.saeulen .top i::before{background:linear-gradient(var(--akzent2),var(--akzent));box-shadow:0 0 12px var(--schein)}
.saeulen span{font-size:.82rem;color:var(--leise)}
/* Kontrolle */
#kontrolle{display:flex;flex-direction:column}
#check{color:var(--leise);margin-top:8px;overflow:auto;max-height:176px;padding-right:6px;flex:1}
table{border-collapse:collapse;width:100%;font-size:.94rem;color:var(--text)}
th,td{text-align:left;padding:7px 8px 7px 0;border-bottom:1px solid var(--rand);overflow-wrap:anywhere}th{display:none}
td:last-child{text-align:right;white-space:nowrap;padding-right:4px}
td code{font:500 .86rem "Red Hat Text","Segoe UI",sans-serif;color:var(--akzent-text);white-space:nowrap}
.warnung,dialog .grund{background:var(--hinweis);border-radius:16px;padding:12px 18px;margin:0}
.warnung ul{margin:0;padding-left:18px}
/* Info */
.info p{margin:8px 0 0;max-width:75ch}
summary{cursor:pointer;font-weight:500;color:var(--leise)}
#lizenztext{white-space:pre-wrap;max-height:340px;overflow:auto;font:12px/1.45 Consolas,ui-monospace,monospace;background:var(--feld);border-radius:14px;padding:14px;margin-top:12px}
footer{margin-top:20px;color:var(--leise);font-size:.86rem}
/* Pro-Fenster */
.wahl{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:18px 0 12px}
.wahl>div{border-radius:20px;padding:16px 18px;display:flex;flex-direction:column;align-items:flex-start;background:var(--feld);box-shadow:inset 4px 4px 9px var(--innen),inset -4px -4px 9px var(--licht)}
.wahl .preis{font:300 1.55rem/1.2 "Red Hat Display","Segoe UI",sans-serif;margin:4px 0}.wahl small{color:var(--leise);flex:1;margin-bottom:14px}
dialog{border:0;border-radius:var(--radius);padding:28px 30px;max-width:560px;width:calc(100% - 32px);background:var(--karte);color:var(--text);box-shadow:0 24px 70px rgba(20,22,28,.4)}
dialog::backdrop{background:rgba(40,43,52,.5)}
dialog h2{margin:0 0 6px;font-weight:300;font-size:1.8rem;letter-spacing:-.02em}dialog ul{margin:12px 0;padding-left:20px}dialog li{margin:5px 0}
dialog .grund{margin:0 0 16px}
[hidden]{display:none!important}
#toast{position:fixed;left:50%;bottom:26px;transform:translateX(-50%) translateY(20px);background:var(--text);color:var(--karte);padding:11px 22px;border-radius:999px;opacity:0;transition:.25s;pointer-events:none}
#toast.an{opacity:1;transform:translateX(-50%)}
@media(max-width:1180px){.ziehtext{display:none}.zahlen{grid-template-columns:250px minmax(0,1fr)}.zahlen #kontrolle{grid-column:1/-1}.zahlen.ohnegrenze{grid-template-columns:minmax(0,1fr)}}
@media(max-width:820px){.row,.zahlen,.zahlen.ohnegrenze{grid-template-columns:minmax(0,1fr)}
body{display:block}nav{height:auto;padding:12px 14px;z-index:2}nav>div{width:100%;height:auto;flex-direction:row;padding:8px 14px;gap:6px}nav .logo{margin:0 6px 0 0;width:44px;height:44px}nav .unten{margin:0 0 0 auto}
main{padding:10px 16px 20px;min-height:0}.kopf{flex-wrap:wrap}.kopf>div{flex-basis:100%}.kopf .platz{display:none}.kopf h1{font-size:1.8rem}}
@media(max-width:460px){.wahl{grid-template-columns:1fr}.oben{flex-wrap:wrap}.saeulen{gap:4px}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
@media(forced-colors:active){.karte,nav>div,button,.saeulen i{border:1px solid}.saeulen i::before{background:Highlight}.uhr line.an{stroke:Highlight}}
</style>
<nav aria-label="Bereiche"><div class=hoch>
<span class="logo tief" aria-hidden=true><svg width=26 height=26 viewBox="0 0 24 24"><path fill="#f4602a" d="M12 2 4 5v6c0 5 3.4 9.7 8 11 4.6-1.3 8-6 8-11V5z"/><path fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="m8.5 12 2.5 2.5 4.5-5"/></svg></span>
<button data-ansicht=1 aria-current=page><svg class=zeichen viewBox="0 0 24 24" aria-hidden=true><path d="M5 4h9l5 5v11H5z"/><path d="M14 4v5h5M8.5 13h7M8.5 16.5h4"/></svg>Ersetzen</button>
<button data-ansicht=2><svg class=zeichen viewBox="0 0 24 24" aria-hidden=true><path d="M9 7 4 12l5 5"/><path d="M4 12h11a5 5 0 0 1 5 5v1"/></svg>Zurück</button>
<button data-ansicht=3 class=unten><svg class=zeichen viewBox="0 0 24 24" aria-hidden=true><path d="M12 3 5 6v5.5c0 4.3 2.9 8 7 9.5 4.1-1.5 7-5.2 7-9.5V6z"/><path d="M12 11v5M12 8v.01"/></svg>Info</button>
</div></nav>
<main>
<div class=kopf><div><h1 id=kopftitel>Anonymisierer</h1><p id=kopftext></p></div><span class=platz></span>
<button class=pro id=proknopf onclick="proZeigen()" hidden>Pro holen</button><button class=marke id=promarke onclick="proZeigen()" title="Pro ist freigeschaltet" hidden>Pro</button>
<button class=rund id=themaknopf onclick="themaWechseln()" aria-label="Helle oder dunkle Darstellung" title="Hell oder dunkel"><svg class=zeichen viewBox="0 0 24 24" aria-hidden=true><path d="M19.5 14.5A8 8 0 0 1 9.5 4.5a8 8 0 1 0 10 10z"/></svg></button></div>

<section class=ansicht id=ansicht1>
<div class=row><div class="karte hoch" id=ablage><div class=oben>
<label class=titel for=orig>Original mit echten Daten</label>
<label class=datei id=zone title="PDF, Word, E-Mail oder Text"><input type=file id=file accept=".pdf,.docx,.txt,.eml,.csv,.md" onchange="load(this.files[0]);this.value=''"><svg class=zeichen viewBox="0 0 24 24" aria-hidden=true><path d="M12 16V5M7.5 9.5 12 5l4.5 4.5M5 19h14"/></svg><span><b>Datei wählen</b><span class=ziehtext> oder ziehen</span></span></label></div>
<textarea spellcheck=false autocomplete=off data-gramm=false id=orig placeholder="Text mit echten Daten hier einfügen oder eine Datei laden (PDF, Word, E-Mail, Text)"></textarea>
<div class=aktionen><button class=haupt id=b1 onclick="anonymisieren(this)">Anonymisieren</button><span id=laden class=unter hidden>Sprachmodelle werden geladen …</span></div></div>
<div class="karte hoch"><div class=oben><label class=titel for=anon>Anonymisierter Text für deine KI</label></div>
<textarea spellcheck=false autocomplete=off data-gramm=false id=anon placeholder="Hier erscheint der Text mit Platzhaltern wie <Name_1>"></textarea>
<div class=aktionen><button onclick="kopieren(anon)">Kopieren</button>
<button id=wordraus onclick="wordSpeichern(this)" title="Dieselbe Word-Datei mit Platzhaltern speichern, Layout bleibt gleich" hidden>Als Word speichern</button>
<button class=leise onclick="markiertes()" title="Einen übersehenen Namen im Text markieren und hier klicken">Markiertes ersetzen</button></div></div></div>
<div class=warnung id=wordhinweis role=status hidden></div>
<div class="zahlen ohnegrenze" id=zahlen>
<div class="karte hoch" id=laenge hidden><h2>Textlänge</h2><div class=uhr id=uhr><svg viewBox="0 0 200 200" aria-hidden=true><defs><linearGradient id=verlauf gradientUnits=userSpaceOnUse x1=20 y1=180 x2=180 y2=20><stop offset=0 stop-color="#ffa53d"/><stop offset=1 stop-color="#f4602a"/></linearGradient></defs><circle class=teller cx=100 cy=100 r=92 /><g id=striche></g></svg><div class="mitte tief"><span class=gross id=prozent>0 %</span><small>genutzt</small></div></div><span class=zaehler id=zaehler hidden></span></div>
<div class="karte hoch"><h2 id=summe>Ersetzte Angaben</h2><div class=saeulen id=saeulen></div></div>
<div class="karte hoch" id=kontrolle><h2>Kontrolle</h2><div id=check tabindex=0 aria-label="Ersetzte Angaben">Noch nichts anonymisiert.</div></div>
</div>
</section>

<section class=ansicht id=ansicht2 hidden>
<div class=row><div class="karte hoch"><div class=oben><label class=titel for=reply>Antwort deiner KI</label></div>
<textarea spellcheck=false autocomplete=off data-gramm=false id=reply placeholder="Antwort deiner KI mit Platzhaltern hier einfügen"></textarea>
<div class=aktionen><button class=haupt onclick="zurueck(this)">Zurückübersetzen</button>
<button id=wordrein onclick="wordfile.click()" title="Word-Datei mit Platzhaltern wählen. Das Layout bleibt gleich." hidden>Word-Datei zurückübersetzen</button>
<input type=file id=wordfile accept=".docx" hidden onchange="wordZurueck(this.files[0]);this.value=''"></div></div>
<div class="karte hoch"><div class=oben><label class=titel for=final>Fertiger Text mit echten Daten</label></div>
<textarea spellcheck=false autocomplete=off data-gramm=false id=final placeholder="Hier erscheint der fertige Text"></textarea>
<div class=aktionen><button onclick="kopieren(final)">Kopieren</button>
<button class=leise id=weg onclick="loeschen()">Alles löschen</button></div></div></div>
<p class=warnung id=offen role=alert hidden></p>
</section>

<section class="ansicht info" id=ansicht3 hidden>
<div class="karte hoch"><h2>Datenschutz</h2><p>Dieses Programm verarbeitet deine Texte ausschließlich auf diesem Rechner. Es sendet nichts ins Internet, legt keine Texte, Namen oder Zuordnungen auf der Festplatte ab, braucht kein Konto und enthält weder Werbung noch Nutzungsstatistik. Texte, die du kopierst, liegen wie immer in der Windows-Zwischenablage.</p>
<p id=shoptext hidden>Pro kaufst oder abonnierst du bei Microsoft: Windows zeigt das Kauffenster und verbindet sich dafür mit dem Microsoft Store. Wir sehen keine Zahlungsdaten. Die App merkt sich auf diesem Rechner nur, dass Pro freigeschaltet ist, beim Abo mit dem Ablaufdatum. Word-Dateien speichert sie nur dort, wo du es auswählst.</p>
<p>Texte mit Platzhaltern sind rechtlich meist noch pseudonymisierte Daten: Wer den Zusammenhang kennt, kann Personen manchmal trotzdem erraten. Prüfe deshalb auch Angaben wie besondere Vorfälle, Diagnosen oder Funktionen, bevor du einen Text weitergibst.</p></div>
<div class="karte hoch"><h2>Über das Programm</h2><p>Anonymisierer __VERSION__ von SensIQLabs, ohne Gewähr.</p>
<details style="margin-top:12px" ontoggle="lizenzen(this)"><summary>Lizenzen</summary><div id=lizenztext tabindex=0>Wird geladen …</div></details></div>
</section>
<footer>Die Zuordnung der Namen liegt nur im Arbeitsspeicher. Schließt du __FENSTERNAME__, wird sie gelöscht.</footer>
</main>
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
const KOPF={1:['Original anonymisieren','<b>Echte Daten bleiben auf diesem Rechner.</b> Lies den Text rechts kurz durch, bevor du ihn weitergibst.'],
2:['Antwort zurückübersetzen','Füge die Antwort deiner KI ein. <b>Die echten Angaben kommen wieder an ihren Platz.</b>'],3:['Info','Datenschutz, Version und Lizenzen']};
function ansicht(n){for(const i of [1,2,3])document.getElementById('ansicht'+i).hidden=i!=n;kopftitel.textContent=KOPF[n][0];kopftext.innerHTML=KOPF[n][1];
document.querySelectorAll('nav button').forEach(b=>{if(b.dataset.ansicht==n)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')});scrollTo(0,0)}
document.querySelectorAll('nav button').forEach(b=>b.addEventListener('click',()=>ansicht(b.dataset.ansicht)));ansicht(1);
function thema(t){document.documentElement.dataset.thema=t}
function themaWechseln(){thema(document.documentElement.dataset.thema==='dunkel'?'hell':'dunkel')}
thema(matchMedia('(prefers-color-scheme:dark)').matches?'dunkel':'hell');
const STRICHE=49;striche.innerHTML=Array.from({length:STRICHE},(_,i)=>{const w=(135+270*i/(STRICHE-1))*Math.PI/180,c=Math.cos(w),n=Math.sin(w);
return '<line x1='+(100+66*c).toFixed(1)+' y1='+(100+66*n).toFixed(1)+' x2='+(100+82*c).toFixed(1)+' y2='+(100+82*n).toFixed(1)+' />'}).join('');
const GRUPPEN=[['Namen',['Name']],['Orte',['Strasse','PLZ_Ort','Adresse']],['Kontakt',['Telefon','Mail']],['Daten',['Datum']],['Sonstige',null]];
function zaehleArten(liste){const z=GRUPPEN.map(()=>0);for(const ph of liste){const art=ph.slice(1).replace(/_\\d+>$/,'');const i=GRUPPEN.findIndex(g=>g[1]&&g[1].includes(art));z[i<0?4:i]++}
const m=Math.max(...z);if(!saeulen.children.length)saeulen.innerHTML=GRUPPEN.map(g=>'<div><b>0</b><i class=tief></i><span>'+g[0]+'</span></div>').join('');
z.forEach((n,i)=>{const d=saeulen.children[i],b=d.querySelector('i');d.querySelector('b').textContent=n;d.className=n&&n===m&&z.indexOf(m)===i?'top':'';b.style.setProperty('--h',m?100*n/m+'%':'0');b.style.setProperty('--m',n?'22px':'0')});
summe.textContent=liste.length===1?'1 Angabe ersetzt':liste.length?liste.length+' Angaben ersetzt':'Ersetzte Angaben'}
zaehleArten([]);
function zaehlen(){const n=orig.value.trim().length,g=stand.grenze;zaehler.hidden=!g;laenge.hidden=!g;zahlen.classList.toggle('ohnegrenze',!g);if(g){
const teil=n/g,an=n?Math.max(1,Math.round(Math.min(1,teil)*STRICHE)):0;[...striche.children].forEach((l,i)=>l.classList.toggle('an',i<an));uhr.classList.toggle('voll',n>g);prozent.textContent=zahl(n&&teil<.01?1:n>g?Math.ceil(100*teil):Math.floor(100*teil))+' %';zaehler.textContent=zahl(n)+' von '+zahl(g)+' Zeichen';zaehler.classList.toggle('voll',n>g)}}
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
function tabelle(j){anon.value=j.text;const e=Object.entries(j.ersetzt);zaehleArten(e.map(x=>x[0]));
check.innerHTML=e.length?'<table><tr><th>Platzhalter</th><th>Ersetzt</th><th></th></tr>'+e.map(([k,v])=>'<tr><td><code>'+esc(k)+'</code></td><td>'+esc(v)+'</td><td><button class=klein data-ph="'+esc(k)+'">Stehen lassen</button></td></tr>').join('')+'</table>':'Nichts erkannt. Bitte den Text selbst prüfen.';
return e.length}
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
return mit(null,async()=>{await ruf('clear');for(const f of [orig,anon,reply,final])f.value='';zaehleArten([]);check.textContent='Noch nichts anonymisiert.';offen.hidden=true;wordraus.hidden=true;hinweise();zaehlen();zeige('Texte und Zuordnung gelöscht')})}
(async function warten(){try{const j=await ruf('status');uebernehmen(j);laden.hidden=j.bereit;
if(!j.bereit)setTimeout(warten,700);else if(j.shop&&!j.aktiv&&(warten.n=(warten.n||0)+1)<6)setTimeout(warten,5000)}catch(e){laden.hidden=false;laden.textContent=e.message}})();
['dragenter','dragover'].forEach(ev=>ablage.addEventListener(ev,e=>{e.preventDefault();ablage.classList.add('ziehen')}));
['dragleave','drop'].forEach(ev=>ablage.addEventListener(ev,e=>{e.preventDefault();if(ev==='drop'||!ablage.contains(e.relatedTarget))ablage.classList.remove('ziehen')}));
ablage.addEventListener('drop',e=>load(e.dataTransfer.files[0]));
</script>
"""


def seite(fenster=False, schluessel=""):
    """Die Oberfläche als HTML. Im App-Fenster läuft alles über die eingebaute Brücke, ohne Netzwerk."""
    return (PAGE.replace("__FENSTERNAME__", "das Fenster" if fenster else "das schwarze Programmfenster")
            .replace("__FENSTER__", "true" if fenster else "false").replace("__SCHLUESSEL__", schluessel)
            .replace("__EVAL__", " 'unsafe-eval'" if fenster else "").replace("__CONNECT__", "'none'" if fenster else "'self'")
            .replace("__VERSION__", VERSION).replace("__SCHRIFT_DISPLAY__", schrift.DISPLAY).replace("__SCHRIFT_TEXT__", schrift.TEXT).replace("__GRENZE__", f"{GRENZE:,}".replace(",", ".")))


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
