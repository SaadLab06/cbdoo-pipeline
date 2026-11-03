/**
 * The bench page (web/poste.html) after a new Setup (verify2 upgrade-db#1, 2026-10-12): the tablet (Fully Kiosk)
 * kept the old page after the install, so the evening's « à garder », « pas validés » and the three-choice
 * question stayed invisible until someone thought of reloading it. The page now asks /version for the `build`
 * of the pages the station serves and reloads itself ONCE when it changes, only on « Scannez un bac » with
 * nothing open or showing: never in the middle of a parcel, a photo, a print or a question.
 * Its script runs in a vm against a fake clock and timers, WebSocket, fetch and a tiny DOM.
 *
 *   node software/tests/test_poste_maj_page.js [path/to/poste.html]
 */
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const PAGE = path.resolve(process.argv[2] || path.join(__dirname, '..', 'web', 'poste.html'));
const SRC = (() => {
  const scripts = [...fs.readFileSync(PAGE, 'utf8').matchAll(/<script>([\s\S]*?)<\/script>/g)];
  return scripts[scripts.length - 1][1];   // the inline one, after <script src="/zoom.js">
})();

const etat = (commande, extra) => Object.assign({mode: commande ? 'ouverte' : 'scan', commande: commande || null,
  compteur: {fait: 0, total: 3, transporteurs: {}}, chargement: {erreur: null}, journal: {attente: 0, erreur: null},
  bandes: [], bascule: null, flash: null, garder: [], oublies: []}, extra);
const colis = {e1: '458910', e2: 'GLS', e4: 'C13', lignes: [{nom: 'Amnesia', var: '5 g', cadeau: false, sav: null}],
  coches: [false], compte: {fait: false, ecart: null}, photo: null, photo_hd: null, photo_etiquette: null,
  photo_etiquette_hd: null, etiquette_attendue: false, etiquette_manque: false, etiquette: null, correction: false,
  e9: null, termine: false, sav: null, sav_lu: null, note: '', camera: null};

// -- a tiny DOM: nodes and text, nothing rendered --------------------------------------------
class Noeud {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.enfants = []; this._texte = ''; this.className = ''; this.dataset = {}; this.style = {};
    this.attributs = {}; this.hidden = false; this.parent = null; this.scrollTop = 0;
  }
  get textContent() { return [this._texte, ...this.enfants.map((e) => e.textContent)].join(' '); }
  set textContent(v) { this._texte = String(v); this.enfants = []; }
  append(...xs) {
    for (const x of xs) {
      const n = typeof x === 'string' ? Object.assign(new Noeud('#text'), {_texte: x}) : x;
      n.parent = this; this.enfants.push(n);
    }
  }
  replaceChildren(...xs) { this.enfants = []; this.append(...xs); }
  setAttribute(k, v) { this.attributs[k] = String(v); }
  addEventListener() {}
  closest() { return null; }
  tous(pred) { const r = []; const voir = (n) => { if (pred(n)) r.push(n); n.enfants.forEach(voir); }; voir(this); return r; }
}

const vider = async () => { for (let i = 0; i < 4; i++) await new Promise((r) => setImmediate(r)); };

// one window of the bench page; f.version = what GET /version answers (an Error = the station is restarting)
function ouvrir({etat: e0 = etat(null), version = {}} = {}) {
  const f = {etat: e0, version, appels: [], recharges: 0, sockets: [], t: 1e6, seq: 0, minuteurs: new Map(), erreurs: [],
             zoom: false};
  const ids = {screen: new Noeud('div'), cam: new Noeud('video'), cam2: new Noeud('video'), 'pedale-test': new Noeud('button')};
  const document = {
    hidden: false, body: new Noeud('body'), head: new Noeud('head'),
    querySelector: (s) => {   // "#id", "#id .classe", or zoom.js's viewer while it is open
      if (s === '.zp:not([hidden])') return f.zoom ? new Noeud('div') : null;
      const m = String(s).match(/^#([\w-]+)(?: \.([\w-]+))?$/), racine = m && ids[m[1]];
      if (!racine || !m[2]) return racine || null;
      return racine.tous((n) => n !== racine && n.className.split(/\s+/).includes(m[2]))[0] || null;
    },
    createElement: (tag) => new Noeud(tag),
  };
  class FauxWS {
    constructor(url) { this.url = url; this.readyState = 0; f.sockets.push(this); }
    send(x) { if (x === 'ping') Promise.resolve().then(() => this.message({topic: 'pong'})); }   // a live line
    close() { this.readyState = 3; }
    ouvrir() { this.readyState = 1; if (this.onopen) this.onopen({}); }
    message(o) { if (this.onmessage) this.onmessage({data: JSON.stringify(o)}); }
  }
  Object.assign(FauxWS, {CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3});
  const fetch = (url, opts = {}) => {
    f.appels.push({url, opts});
    if (f.pageKO && url === 'http://192.168.1.20:8000/poste') return Promise.reject(new Error('Failed to fetch'));
    if (f.pageLente && url === 'http://192.168.1.20:8000/poste') {   // a slow Wi-Fi: the page comes when f.lacher()
      return new Promise((r) => { f.lacher = () => r({ok: true, status: 200, json: async () => ({})}); });
    }
    const corps = url === '/version' ? f.version : f.etat;
    if (corps instanceof Error) return Promise.reject(corps);
    return Promise.resolve({ok: true, status: 200, json: async () => corps});
  };
  const planifier = (fn, ms, chaque) => {
    const id = ++f.seq, d = Math.max(0, +ms || 0);
    f.minuteurs.set(id, {fn, at: f.t + d, chaque: chaque ? Math.max(1, d) : 0});
    return id;
  };
  f.avancer = async (ms) => {   // the clock moves; every timer due fires in order, promises settle between
    const fin = f.t + ms;
    for (;;) {
      await vider();
      let pris = null;
      for (const [id, m] of f.minuteurs) if (m.at <= fin && (!pris || m.at < pris[1].at)) pris = [id, m];
      if (!pris) break;
      const [id, m] = pris;
      f.t = Math.max(f.t, m.at);
      if (m.chaque) m.at = f.t + m.chaque; else f.minuteurs.delete(id);
      try { m.fn(); } catch (e) { f.erreurs.push(e); }
    }
    f.t = fin;
    await vider();
  };
  f.pousser = (e) => { f.etat = e; f.sockets.filter((s) => s.readyState === 1).forEach((s) => s.message({topic: 'poste', etat: e})); };
  f.texte = () => ids.screen.textContent;
  f.ecran = () => ids.screen;
  const sandbox = {
    console: {log() {}, info() {}, warn() {}, error() {}},
    document, navigator: {},
    location: {search: '', origin: 'http://192.168.1.20:8000', href: 'http://192.168.1.20:8000/poste',
               reload: () => { f.recharges++; }},
    localStorage: {getItem: () => null, setItem() {}},
    WebSocket: FauxWS, fetch, AbortController, Blob, URLSearchParams,
    // f.garde: the photos the page last told the viewer to keep open (any other closes it)
    Image: class {}, zoomPhoto: Object.assign(() => {}, {garder: (l) => { f.garde = l; }}),
    innerWidth: 1024, innerHeight: 768, addEventListener() {}, removeEventListener() {},
    setTimeout: (fn, ms, ...args) => planifier(() => fn(...args), ms, false),
    setInterval: (fn, ms) => planifier(fn, ms, true),
    clearTimeout: (id) => { f.minuteurs.delete(id); }, clearInterval: (id) => { f.minuteurs.delete(id); },
    __maintenant: () => f.t,
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext('Date.now = () => __maintenant();', sandbox);
  process.on('unhandledRejection', (e) => f.erreurs.push(e));
  vm.runInContext(SRC, sandbox, {filename: path.basename(PAGE)});
  return f;
}

async function enLigne(opts) {
  const f = ouvrir(opts);
  await f.avancer(100);
  f.sockets[0].ouvrir();
  await f.avancer(100);
  return f;
}

const tests = [];
const test = (nom, f) => tests.push({nom, f});

test('new pages on the station: the bench reloads itself once, between two parcels only', async () => {
  const f = await enLigne({etat: etat(colis), version: {build: 'aaa'}});
  await f.avancer(60000);   // /version every 30 s: the same pages
  assert.strictEqual(f.recharges, 0);
  assert.ok(f.appels.filter((a) => a.url === '/version').length >= 2, 'asked at the opening, then every 30 s');
  f.version = new Error('Failed to fetch');   // the Setup runs: the station is down for a minute
  await f.avancer(60000);
  assert.strictEqual(f.recharges, 0, 'a station that does not answer is no new Setup');
  f.version = {build: 'bbb'};   // back, with new pages
  await f.avancer(60000);
  assert.strictEqual(f.recharges, 0, 'a parcel open: it waits');
  f.pousser(etat(Object.assign({}, colis, {coches: [true], compte: {fait: true, ecart: null}}), {mode: 'vert'}));
  await f.avancer(10000);
  assert.strictEqual(f.recharges, 0, 'the green screen (packing it): it waits');
  f.pousser(etat(null, {fin_refus: {restes: [{e4: 'C14', e1: '458911'}], corriger: [], jay: []}}));
  await f.avancer(10000);
  assert.ok(f.texte().includes('Fin de journée ?'), f.texte());
  assert.strictEqual(f.recharges, 0, '« Fin de journée ? » asked: it waits for the answer');
  f.pousser(etat(colis));   // a bin scanned: the question goes, a parcel opens
  await f.avancer(1000);
  f.pousser(etat(null, {flash: {texte: 'Commande 458912 → bac B23', ms: 8000, info: true}}));
  f.etat = etat(null);   // the station says a message once: the next reads have none
  await f.avancer(3000);
  assert.strictEqual(f.recharges, 0, 'a message showing: it waits until it is read');
  await f.avancer(9000);
  assert.strictEqual(f.recharges, 1, '« Scannez un bac », nothing showing: reloaded');
  await f.avancer(120000);
  assert.strictEqual(f.recharges, 1, 'once');
  const recharge = f.appels.filter((a) => a.url === 'http://192.168.1.20:8000/poste');
  assert.ok(recharge.length === 1 && recharge[0].opts.cache === 'reload', 'the page fetched past the cache first');
  assert.deepStrictEqual(f.erreurs.map(String), []);
});

test('idle when the new pages arrive: reloaded at once; the photo open full screen waits; an older station never', async () => {
  const f = await enLigne({version: {build: 'aaa'}});
  f.version = {build: 'bbb'};
  await f.avancer(30000);
  assert.strictEqual(f.recharges, 1, 'nothing on the bench: at the first check that sees it');
  const g = await enLigne({version: {build: 'aaa'}});
  g.zoom = true;
  g.version = {build: 'bbb'};
  await g.avancer(40000);
  assert.strictEqual(g.recharges, 0, 'a photo open full screen: it waits');
  g.zoom = false;
  await g.avancer(3000);
  assert.strictEqual(g.recharges, 1);
  // a station that names no build (before this Setup): nothing to compare, nothing reloaded
  const h = await enLigne({version: {pid: 1, demarre: '2026-10-12 20:28:00'}});
  h.version = {pid: 2, demarre: '2026-10-13 06:55:00'};
  await h.avancer(120000);
  assert.strictEqual(h.recharges, 0);
  assert.deepStrictEqual(f.erreurs.concat(g.erreurs, h.erreurs).map(String), []);
});

test('the tablet reloads itself after 45 min, at a free moment, and only once the station sent the page', async () => {
  const f = await enLigne({etat: etat(colis), version: {build: 'aaa'}});
  await f.avancer(46 * 60000);
  assert.strictEqual(f.recharges, 0, 'a parcel open: it waits');
  f.pageKO = true;   // the Wi-Fi drops just as the parcel ends
  f.pousser(etat(null));
  await f.avancer(10000);
  assert.strictEqual(f.recharges, 0, 'the page did not come: no reload onto an error page');
  f.pageKO = false;
  await f.avancer(3000);
  assert.strictEqual(f.recharges, 1, 'the next tick, the page came: reloaded');
  assert.deepStrictEqual(f.erreurs.map(String), []);
});

test('a bin scanned while the page is on its way: no reload under the parcel, the next free moment then', async () => {
  const f = await enLigne({version: {build: 'aaa'}});
  f.pageLente = true;
  await f.avancer(45 * 60000 + 3000);
  assert.ok(f.lacher, 'free at 45 min: the page is asked');
  f.pousser(etat(colis));   // the scan opens a parcel before the page arrives
  await f.avancer(100);
  f.lacher();
  await f.avancer(100);
  assert.strictEqual(f.recharges, 0, 'a parcel is open now: no reload');
  f.pageLente = false;
  f.pousser(etat(null));
  await f.avancer(3000);
  assert.strictEqual(f.recharges, 1, 'free again: reloaded');
  assert.deepStrictEqual(f.erreurs.map(String), []);
});

test('a redraw keeps the same photo <img>: the 2560 px copy is never decoded again for a tick', async () => {
  const avecPhoto = Object.assign({}, colis, {coches: [true], compte: {fait: true, ecart: null},
                                              photo: '/photos/a.jpg', photo_hd: '/photos/a_hd.jpg'});
  const f = await enLigne({etat: etat(avecPhoto)});
  const img = () => f.ecran().tous((n) => n.tagName === 'IMG')[0];
  const avant = img();
  assert.ok(avant && avant.src === '/photos/a.jpg', 'the photo is drawn (a station with no card copy: the light one)');
  f.pousser(etat(Object.assign({}, avecPhoto, {note: 'fragile'})));   // Jay's note comes in: the screen redraws
  await f.avancer(100);
  assert.ok(f.texte().includes('fragile') && img() === avant, 'the same node, moved into the new screen');
  avant.complete = true; avant.naturalWidth = 0;   // it failed on a Wi-Fi blip: the next redraw asks again
  f.pousser(etat(Object.assign({}, avecPhoto, {note: 'fragile, 2'})));
  await f.avancer(100);
  assert.ok(img() !== avant && img().src === '/photos/a.jpg', 'a failed photo gets a new node, same address');
  f.pousser(etat(Object.assign({}, avecPhoto, {photo: '/photos/b.jpg'})));
  await f.avancer(100);
  assert.ok(img().src === '/photos/b.jpg', 'a new photo: its own node');
  assert.deepStrictEqual(f.erreurs.map(String), []);
});

test('the card shows the small copy made by the station; the zoom opens on it, then the original', async () => {
  const avecPhoto = Object.assign({}, colis, {coches: [true], compte: {fait: true, ecart: null},
    photo: '/photos/a.apercu.jpg', photo_hd: '/photos/a.jpg', photo_carte: '/photos/a.carte.jpg'});
  const f = await enLigne({etat: etat(avecPhoto)});
  const img = f.ecran().tous((n) => n.tagName === 'IMG')[0];
  assert.strictEqual(img.src, '/photos/a.carte.jpg');
  // already on screen, so the viewer opens at once; the 2560 px light copy is never fetched on the bench
  assert.ok(img.parent.dataset.photo === '/photos/a.carte.jpg' && img.parent.dataset.hd === '/photos/a.jpg');
  assert.strictEqual(img.parent.dataset.secours, '/photos/a.apercu.jpg', 'the original fails: the light copy');
  // opened on the card, the viewer stays open across redraws: the card is in the list the page keeps
  assert.ok(f.garde && f.garde.includes('/photos/a.carte.jpg'), JSON.stringify(f.garde));
  assert.deepStrictEqual(f.erreurs.map(String), []);
});

test('the speed line: every 5 min the tablet sends its redraws, then counts again', async () => {
  const f = await enLigne();
  await f.avancer(300000);
  const v = f.appels.filter((a) => a.url === '/poste/vitesse');
  assert.strictEqual(v.length, 1);
  const b = JSON.parse(v[0].opts.body);
  assert.strictEqual(b.qui, 'tablette');
  assert.ok(b.rendus >= 1 && b.depuis_min === 5 && b.tas_mo === null && b.coupures === 0, v[0].opts.body);
  await f.avancer(300000);
  const b2 = JSON.parse(f.appels.filter((a) => a.url === '/poste/vitesse')[1].opts.body);
  assert.strictEqual(b2.rendus, 0, 'nothing redrawn in the second window');
  assert.deepStrictEqual(f.erreurs.map(String), []);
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
  console.log(`\n${tests.length - echecs}/${tests.length} passed against ${PAGE}`);
  process.exit(echecs ? 1 : 0);
})();
