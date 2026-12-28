// Store-Bilder mit echter Erkennung aufnehmen (3200 x 1800).
// Vorher in einem zweiten Fenster starten:  python gui.py      Dann:  node werkzeuge/store_bilder.js
const { chromium } = require('playwright');
const ZIEL = require('path').join(__dirname, '..', 'store', 'bilder') + '/';
const URL = process.env.ADRESSE || 'http://127.0.0.1:8765';
const BRIEF = `Sehr geehrte Frau Keller,

Ihr Sohn Finn Berger (geb. 12.05.2013, Klasse 7b) hat am Montag gefehlt. Seine Klassenlehrerin, Frau Öztürk, hat Sie unter 0171 2345678 nicht erreicht.

Bitte bestätigen Sie auch die neue Adresse: Lindenstraße 14, 72070 Tübingen.

Mit freundlichen Grüßen
Thomas Reinhardt`;
const LISTE = `Klassenfahrt 7b, Notfallkontakte

Name; Geburtsdatum; Telefon; E-Mail
Lena Hoffmann; 03.02.2013; 0151 23456789; familie.hoffmann@example.org
Emre Yılmaz; 17.09.2012; 0160 98765432; a.yilmaz@example.org
Sophie Wagner; 28.11.2012; 07071 445566; wagner@example.org
Jonas Brandt; 09.06.2013; 0172 5556677; brandt.jonas@example.org`;
(async () => {
  const b = await chromium.launch();
  const neu = async dunkel => {
    const p = await b.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2, colorScheme: dunkel ? 'dark' : 'light', bypassCSP: true });
    await p.route('**/status', async r => { // wie in der kostenlosen Store-Version
      const a = await r.fetch(), j = await a.json();
      await r.fulfill({ json: { ...j, shop: true, word: true, aktiv: dunkel, grenze: dunkel ? null : 2500, art: dunkel ? 'kauf' : '', preise: {} } });
    });
    await p.goto(URL); await p.waitForFunction('laden.hidden', null, { timeout: 40000 });
    await p.evaluate(() => { const f = document.querySelector('footer'); f.textContent = f.textContent.replace('das schwarze Programmfenster', 'das Fenster'); });
    return p;
  };
  const los = async (p, text) => {
    await p.fill('#orig', text); await p.click('#b1');
    await p.waitForFunction("anon.value && !b1.disabled"); await p.mouse.move(800, 5);
    await p.evaluate(() => { orig.scrollTop = 0; document.activeElement.blur(); });
    return p.inputValue('#anon');
  };
  const bild = async (p, name) => { await p.waitForTimeout(3200); await p.screenshot({ path: ZIEL + name }); };
  let p = await neu(false);
  const anonym = await los(p, BRIEF); console.log(anonym); await bild(p, '1_anonymisieren.png');
  await p.click('nav [data-ansicht="2"]');
  await p.fill('#reply', anonym.replace('Sehr geehrte Frau', 'Guten Tag, Frau').replace('hat am Montag gefehlt', 'war am Montag leider nicht im Unterricht'));
  await p.click('#ansicht2 .haupt'); await p.waitForFunction('final.value'); await p.mouse.move(800, 5);
  console.log(await p.inputValue('#final')); await bild(p, '2_zurueckuebersetzen.png');
  await p.evaluate(() => ruf('clear')); p = await neu(false);
  console.log(await los(p, LISTE)); await bild(p, '3_listen.png');
  await p.evaluate(() => ruf('clear')); p = await neu(true);
  await los(p, BRIEF); await bild(p, '4_dunkel.png');
  await b.close();
})();
