/**
 * The photo viewer (web/zoom.js), 2026-11-03: the tablet slow with time. Closing the viewer while the 4K original
 * is still on its way drops it: no more Wi-Fi for it, never decoded (33 MB on a tablet), never swapped in.
 * Its script runs in a vm against a tiny DOM and a fake Image that never loads by itself.
 *
 *   node software/tests/test_zoom_page.js [path/to/zoom.js]
 */
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const SRC = fs.readFileSync(path.resolve(process.argv[2] || path.join(__dirname, '..', 'web', 'zoom.js')), 'utf8');

function ouvrir() {
  const images = [];   // every new Image(): the originals asked for
  class Noeud {
    constructor() { this.style = {}; this.attributs = {}; this.hidden = false; }
    append() {}
    addEventListener() {}
    setAttribute(k, v) { this.attributs[k] = String(v); if (k === 'src') this.src = String(v); }
    removeAttribute(k) { delete this.attributs[k]; if (k === 'src') this.src = ''; }
  }
  class FausseImage extends Noeud {
    constructor() { super(); this.decodes = 0; images.push(this); }
    decode() { this.decodes++; return Promise.resolve(); }
  }
  const ecoute = {};   // the window's listeners: the phone's back button closes the viewer (popstate)
  const crees = [];    // every element the viewer made: its own <img> is the one of class zp-img
  const sandbox = {
    document: {createElement: () => { const n = new Noeud(); crees.push(n); return n; }, head: new Noeud(), body: new Noeud()},
    Image: FausseImage, matchMedia: () => ({matches: true}), addEventListener: (t, f) => { ecoute[t] = f; },
    history: {pushState() {}, back() { ecoute.popstate(); }},
    setTimeout, Promise, Map,
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(SRC, sandbox, {filename: 'zoom.js'});
  return {zoom: sandbox.zoomPhoto, images, vue: () => crees.find((n) => n.className === 'zp-img')};
}

const vider = async () => { for (let i = 0; i < 4; i++) await new Promise((r) => setImmediate(r)); };

const tests = [];
const test = (nom, f) => tests.push({nom, f});

test('closed while the original loads: dropped, never decoded, never shown', async () => {
  const {zoom, images} = ouvrir();
  zoom('/photos/1.apercu.jpg', '/photos/1.jpg');
  assert.strictEqual(images.length, 1);
  const h = images[0];
  assert.strictEqual(h.src, '/photos/1.jpg', 'the original is asked for at once');
  zoom.garder(['/photos/2.apercu.jpg']);   // a new pedal shot: the viewer closes (history.back, popstate)
  const onload = h.onload;
  assert.ok(h.src === '' && h.onload === null && h.onerror === null, 'its download dropped');
  if (onload) onload();   // a load already queued still runs: it must not decode
  await vider();
  assert.strictEqual(h.decodes, 0);
});

test('left open: the original is decoded, then swapped in', async () => {
  const {zoom, images, vue} = ouvrir();
  zoom('/photos/1.carte.jpg', '/photos/1.jpg', '/photos/1.apercu.jpg');
  assert.strictEqual(vue().src, '/photos/1.carte.jpg', 'opened at once on what the card shows');
  const h = images[0];
  h.onload();
  await vider();
  assert.ok(h.decodes === 1 && vue().src === '/photos/1.jpg', vue().src);
});

test('the original fails (Wi-Fi): the light copy takes its place, never the card alone', async () => {
  const {zoom, images, vue} = ouvrir();
  zoom('/photos/1.carte.jpg', '/photos/1.jpg', '/photos/1.apercu.jpg');
  images[0].onerror();
  assert.strictEqual(vue().src, '/photos/1.apercu.jpg');
  const autre = ouvrir();   // Catherine's page: opened on the light copy, no fallback, it stays
  autre.zoom('/photos/2.apercu.jpg', '/photos/2.jpg');
  autre.images[0].onerror();
  assert.strictEqual(autre.vue().src, '/photos/2.apercu.jpg');
});

test('another photo opened while the first original loads: the first one is dropped', async () => {
  const {zoom, images} = ouvrir();
  zoom('/photos/1.apercu.jpg', '/photos/1.jpg');
  zoom('/photos/1_etiquette.apercu.jpg', '/photos/1_etiquette.jpg');
  assert.ok(images[0].src === '' && images[0].onload === null);
  assert.strictEqual(images[1].src, '/photos/1_etiquette.jpg');
});

(async () => {
  let echecs = 0;
  for (const t of tests) {
    try {
      await t.f();
      console.log('ok    ' + t.nom);
    } catch (e) {
      echecs++;
      console.log('FAIL  ' + t.nom + '\n        ' + String((e && e.stack) || e).split('\n').slice(0, 3).join('\n        '));
    }
  }
  console.log(`\n${tests.length - echecs}/${tests.length} passed`);
  process.exit(echecs ? 1 : 0);
})();
