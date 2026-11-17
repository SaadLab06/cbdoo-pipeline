/**
 * The bench page (web/poste.html) with no browser: its script runs in a vm against fakes (a fake
 * clock and timers, WebSocket, fetch, cameras, ImageCapture, Web Locks and a tiny DOM). Pins the
 * 2026-10-07 fixes for "the tablet slows down, then the laptop stops working":
 *   - the photo card shows the sharp light copy (2560 px, 0.9), never a preloaded 4K original;
 *   - the heartbeat says « hors ligne » when it replaces a silent line, and a line stuck
 *     connecting for more than 10 s is replaced;
 *   - a camera or a press can no longer latch the pedal (getUserMedia 8 s, takePhoto 5 s, the
 *     pedal request 30 s, the QR request 5 s, a 30 s watchdog), no stream is orphaned, a refused
 *     camera backs off and is said at once, camera 1 falls back to 1080p, the two cameras never
 *     switch in the same tick;
 *   - the pause ends at once when something changes (a device plugged, the window shown again,
 *     a new parcel), and a camera only slow to start is kept, never next to the other one;
 *   - a second bench window runs nothing and says so; the one bench window keeps reading QRs
 *     while hidden (the laptop's screen asleep, or the window behind someone's work), at full pace.
 * And Jay's changes after the export (2026-10-08): his added bags to tick and print, his removed ones
 * not to tick, his bands short over an open parcel.
 *
 *   node software/tests/test_poste_page.js [path/to/poste.html]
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
const JAMAIS = Symbol('jamais');   // a fake answer that never comes

// -- the station's state, as /poste/etat sends it ------------------------------------------
const etat = (commande) => ({mode: commande ? 'ouverte' : 'attente', commande: commande || null,
  compteur: {fait: 0, total: 3, transporteurs: {}}, chargement: {erreur: null},
  journal: {attente: 0, erreur: null}, bandes: [], bascule: null, flash: null});
const ligne = (nom, v, extra) => Object.assign({nom, var: v, cadeau: false, sav: null, texte: null, imprimable: false}, extra);
const colis = (extra) => Object.assign({e1: '453615', e2: 'Colissimo', e4: 'B23',
  lignes: [ligne('Amnesia', '5g')], coches: [false], compte: {fait: false, ecart: null},
  photo: null, photo_hd: null, photo_etiquette: null, photo_etiquette_hd: null,
  etiquette_attendue: false, etiquette_manque: false, etiquette: null, correction: false, e9: null,
  termine: false, sav: null, sav_lu: null, note: '', camera: null}, extra);
const PRET = {coches: [true], compte: {fait: true, ecart: null}};   // ticked and counted: the pedal is next
// Jay changed the order after the export (2026-10-08): one bag removed, two added (one with grams,
// so its sticker can print), his comment after the CRM's dash in the shop's note
const JAY = {
  lignes: [ligne('SEED WEED', '10 g', {sav: 'retrait', texte: 'Retirer 10 g SEED WEED'}), ligne('SEED WEED', '10 g'),
           ligne('White Widow V3', '4 g', {sav: 'ajout', texte: 'Ajouter 4 g White Widow V3', imprimable: true}),
           ligne('Grinder', '', {sav: 'ajout', texte: 'ajouter Grinder'})],
  coches: [true, false, true, false],   // a removed line comes ticked: nothing to put in
  note: 'Ajouter 4 g White Widow V3. Retirer 10 g SEED WEED ; ajouter Grinder. \u2014 pas de feuilles',
  sav: {lignes: ['Ajouter 4 g White Widow V3', 'Retirer 10 g SEED WEED', 'ajouter Grinder'], delta: 1},
  sav_lu: true,
};

// -- a tiny DOM: nodes and text, nothing rendered --------------------------------------------
class Noeud {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.enfants = [];
    this._texte = '';
    this.className = '';
    this.dataset = {};
    this.style = {};
    this.attributs = {};
    this.hidden = false;
    this.ecouteurs = {};
    this.parent = null;
    this.scrollTop = 0;
  }
  get textContent() { return [this._texte, ...this.enfants.map((e) => e.textContent)].join(' '); }
  get childNodes() { return this.enfants; }
  set textContent(v) { this._texte = String(v); this.enfants = []; }
  append(...xs) {
    for (const x of xs) {
      const n = typeof x === 'string' ? Object.assign(new Noeud('#text'), {_texte: x}) : x;
      n.parent = this;
      this.enfants.push(n);
    }
  }
  replaceChildren(...xs) { this.enfants = []; this.append(...xs); }
  remove() { if (this.parent) this.parent.enfants = this.parent.enfants.filter((e) => e !== this); this.parent = null; }
  setAttribute(k, v) { this.attributs[k] = String(v); }
  addEventListener(t, f) { (this.ecouteurs[t] = this.ecouteurs[t] || []).push(f); }
  removeEventListener() {}
  closest(sel) {   // "button" or "[data-x]", the two forms the page asks
    const m = String(sel).match(/^\[data-(\w+)\]$/);
    for (let n = this; n; n = n.parent) if (m ? n.dataset[m[1]] != null : n.tagName === String(sel).toUpperCase()) return n;
    return null;
  }
  blur() {}
  tous(pred) {
    const r = [];
    const voir = (n) => { if (pred(n)) r.push(n); n.enfants.forEach(voir); };
    voir(this);
    return r;
  }
}

function video() {
  const v = new Noeud('video');
  let flux = null;
  Object.defineProperty(v, 'srcObject', {get: () => flux, set: (s) => { flux = s; }});
  Object.defineProperty(v, 'videoWidth', {get: () => (flux ? flux.largeur : 0)});
  Object.defineProperty(v, 'videoHeight', {get: () => (flux ? flux.hauteur : 0)});
  return v;
}

function canevas(nav) {
  const c = new Noeud('canvas');
  c.width = c.height = 0;
  c.getContext = () => ({drawImage() {}, getImageData: (x, y, w, h) => ({data: new Uint8ClampedArray(w * h * 4)})});
  c.toBlob = (cb, type) => {   // nav.toBlob: one mode per call, 'ok' when empty
    const mode = nav.toBlob.length ? nav.toBlob.shift() : 'ok';
    const blob = () => new Blob([new Uint8Array(256)], {type});
    if (mode === 'jamais') return;
    if (mode.tard) nav.planifier(null, () => cb(blob()), mode.tard);
    else Promise.resolve().then(() => cb(blob()));
  };
  return c;
}

// -- Web Locks, one manager for every window of the browser ---------------------------------
function gestionVerrous() {
  const tenus = new Map(), files = new Map(), demandes = [];
  function donner(nom, d) {
    tenus.set(nom, d);
    Promise.resolve().then(() => d.cb({name: nom}))
      .then((v) => { liberer(nom, d); d.ok(v); }, (e) => { liberer(nom, d); d.ko(e); });
  }
  function liberer(nom, d) {
    if (tenus.get(nom) !== d) return;
    tenus.delete(nom);
    const suivant = (files.get(nom) || []).shift();
    if (suivant) donner(nom, suivant);
  }
  return {
    demandes,
    pour: (fen) => ({
      request(nom, opts, cb) {
        if (typeof opts === 'function') { cb = opts; opts = {}; }
        demandes.push({fen, nom});
        return new Promise((ok, ko) => {
          const d = {fen, cb, ok, ko};
          if (!tenus.has(nom)) donner(nom, d);
          else if (opts.ifAvailable) Promise.resolve().then(() => cb(null)).then(ok, ko);
          else (files.get(nom) || files.set(nom, []).get(nom)).push(d);
        });
      },
    }),
    fermer(fen) {   // a window gone: its waits are dropped, its locks freed
      for (const [nom, f] of files) files.set(nom, f.filter((d) => d.fen !== fen));
      for (const [nom, d] of [...tenus]) if (d.fen === fen) liberer(nom, d);
    },
  };
}

// -- the browser: one clock, the cameras, the locks, its windows ----------------------------
let courant = null;
process.on('unhandledRejection', (e) => { if (courant) courant.erreurs.push(e); });
const vider = async () => { for (let i = 0; i < 3; i++) await new Promise((r) => setImmediate(r)); };

function navigateur() {
  const nav = {
    t: 1e6, seq: 0, minuteurs: new Map(), erreurs: [], fenetres: [],
    cameras: {comportement: () => 'ok', appels: [], flux: []},
    takePhoto: [], toBlob: [],   // one mode per call ('ok' | 'jamais' | {tard: ms}), 'ok' when empty
    verrous: gestionVerrous(),
  };
  nav.planifier = (fen, fn, ms, chaque) => {
    const id = ++nav.seq, d = Math.max(0, +ms || 0);
    nav.minuteurs.set(id, {fen, fn, at: nav.t + d, chaque: chaque ? Math.max(1, d) : 0});
    return id;
  };
  nav.avancer = async (ms) => {   // the clock moves; every timer due fires in order, promises settle between
    const fin = nav.t + ms;
    for (;;) {
      await vider();
      let pris = null;
      for (const [id, m] of nav.minuteurs) {
        if (m.at <= fin && (!pris || m.at < pris[1].at || (m.at === pris[1].at && id < pris[0]))) pris = [id, m];
      }
      if (!pris) break;
      const [id, m] = pris;
      nav.t = Math.max(nav.t, m.at);
      if (m.chaque) m.at = nav.t + m.chaque;
      else nav.minuteurs.delete(id);
      try { m.fn(); } catch (e) { nav.erreurs.push(e); }
    }
    nav.t = fin;
    await vider();
  };
  nav.ouvrir = (opts) => fenetre(nav, opts || {});
  nav.fermer = (f) => {
    f.ferme = true;
    for (const [id, m] of nav.minuteurs) if (m.fen === f) nav.minuteurs.delete(id);
    for (const v of [f.el('#cam'), f.el('#cam2')]) if (v.srcObject) v.srcObject.getTracks().forEach((t) => t.stop());
    nav.verrous.fermer(f);
  };
  // a stream still capturing that no window shows: the camera stays busy for the other one
  nav.orphelins = () => nav.cameras.flux.filter((s) => s.piste.readyState === 'live'
    && !nav.fenetres.some((f) => !f.ferme && (f.el('#cam').srcObject === s || f.el('#cam2').srcObject === s)));
  courant = nav;
  return nav;
}

function flux(nav, a) {
  const piste = {readyState: 'live', onended: null, arretA: null,
    stop() { if (this.readyState === 'live') { this.readyState = 'ended'; this.arretA = nav.t; } },
    finir() { this.readyState = 'ended'; if (this.onended) this.onended(); }};   // unplugged, a USB reset
  const s = {appel: a, piste, largeur: Math.round(a.largeur / 30), hauteur: Math.round(a.hauteur / 30),
    getVideoTracks: () => [piste], getTracks: () => [piste]};
  a.flux = s;
  nav.cameras.flux.push(s);
  return s;
}

function getUserMedia(nav, f, c) {
  const v = c.video || {};
  const a = {t: nav.t, f, largeur: v.width ? v.width.ideal : 640, hauteur: v.height ? v.height.ideal : 480,
             id: v.deviceId ? v.deviceId.exact : ''};
  nav.cameras.appels.push(a);
  const r = nav.cameras.comportement(a);
  if (r === 'jamais') return new Promise(() => {});
  if (r && r.erreur) return Promise.reject(Object.assign(new Error(r.erreur), {name: r.erreur}));
  if (r && r.tard) return new Promise((ok) => nav.planifier(null, () => ok(flux(nav, a)), r.tard));
  return Promise.resolve(flux(nav, a));
}

function fenetre(nav, {appareils = false, locks = true, imageCapture = true, stockage = {}, etat: e0 = etat(null)}) {
  const f = {nav, appareils, sockets: [], appels: [], images: [], zooms: [], ecouteurs: {}, routes: {}, recharges: 0,
             ferme: false, etat: e0, workerBlob: null};
  const ids = {screen: new Noeud('div'), cam: video(), cam2: video(),
               'pedale-test': Object.assign(new Noeud('button'), {hidden: true})};
  const document = {
    hidden: false, body: new Noeud('body'), head: new Noeud('head'),
    querySelector: (s) => {   // "#id", or "#id .classe" (the first descendant with that class)
      const m = String(s).match(/^#([\w-]+)(?: \.([\w-]+))?$/), racine = m && ids[m[1]];
      if (!racine || !m[2]) return racine || null;
      return racine.tous((n) => n !== racine && n.className.split(/\s+/).includes(m[2]))[0] || null;
    },
    createElement: (tag) => (tag === 'canvas' ? canevas(nav) : new Noeud(tag)),
  };
  Object.assign(f, {
    document,
    el: (s) => document.querySelector(s),
    texte: () => ids.screen.textContent,
    emettre: (type, ev) => (f.ecouteurs[type] || []).slice().forEach((h) => h(ev)),
    appuyer: () => f.emettre('keydown', {key: 'F13', code: 'F13', preventDefault() {}}),   // the pedal
    pousser: (e) => { f.etat = e; f.sockets.filter((s) => s.readyState === 1).forEach((s) => s.message({topic: 'poste', etat: e})); },
    appelsVers: (p) => f.appels.filter((a) => a.url.startsWith(p)),
  });

  class FauxWS {
    constructor(url) { this.url = url; this.readyState = 0; this.envoyes = []; this.fermeture = false; f.sockets.push(this); }
    send(x) { if (this.readyState !== 1) throw new Error('InvalidStateError'); this.envoyes.push(x); }
    close() { this.fermeture = true; if (this.readyState < 2) this.readyState = 2; }   // a dead line: its close never ends
    ouvrir() { this.readyState = 1; if (this.onopen) this.onopen({}); }
    message(o) { if (this.onmessage) this.onmessage({data: JSON.stringify(o)}); }
    coupure() { this.readyState = 3; if (this.onclose) this.onclose({}); }   // a close that reaches the page
  }
  Object.assign(FauxWS, {CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3});

  const fetch = (url, opts = {}) => {
    const a = {url, opts, t: nav.t, abandonne: false};
    f.appels.push(a);
    const route = Object.keys(f.routes).find((p) => url.startsWith(p));
    let rep = route ? f.routes[route](a) : null;
    // the bench window's device report (2026-11-16, guard 5) is answered {"ok": true} by the station, not a state
    if (rep == null) rep = {status: 200, body: url.startsWith('/poste/qr') ? {} : url.startsWith('/poste/appareils') ? {ok: true} : f.etat};
    return new Promise((ok, ko) => {
      if (opts.signal) {
        opts.signal.addEventListener('abort', () => {
          a.abandonne = true;
          ko(Object.assign(new Error('aborted'), {name: 'AbortError'}));
        });
      }
      if (rep === JAMAIS) return;
      const repondre = () => ok({ok: rep.status < 400, status: rep.status, statusText: 'statut ' + rep.status,
                                 json: async () => rep.body});
      if (rep.tard) nav.planifier(null, repondre, rep.tard);   // a station slow to answer
      else Promise.resolve().then(repondre);
    });
  };

  class Worker {   // the light copy's maker: answers at once with a small JPEG
    constructor() { f.worker = this; }
    postMessage(m) {
      Promise.resolve().then(() => this.onmessage && this.onmessage({data: {n: m.n, petit: new Blob([new Uint8Array(64)], {type: 'image/jpeg'})}}));
    }
  }

  const usb = [];   // the 'devicechange' listeners: f.usb() = a device plugged or unplugged
  f.usb = () => usb.slice().forEach((h) => h({}));
  const navigator = {mediaDevices: {getUserMedia: (c) => getUserMedia(nav, f, c),
    addEventListener: (t, h) => { if (t === 'devicechange') usb.push(h); }}};
  if (locks) navigator.locks = nav.verrous.pour(f);
  const sandbox = {
    console: {log() {}, info() {}, warn() {}, error() {}},
    document, navigator,
    location: {search: appareils ? '?appareils=1' : '', origin: 'http://localhost:8000', reload: () => { f.recharges++; }},
    localStorage: {getItem: (k) => (k in stockage ? stockage[k] : null), setItem: (k, v) => { stockage[k] = String(v); }},
    WebSocket: FauxWS, fetch, AbortController, Blob, URLSearchParams, Worker,
    URL: {createObjectURL: (b) => { f.workerBlob = b; return 'blob:reducteur'; }},
    Image: class { constructor() { f.images.push(this); } },
    createImageBitmap: () => Promise.resolve({width: 4000, height: 3000, close() {}}),
    zoomPhoto: Object.assign((url) => { f.zooms.push(url); }, {garder() {}}),   // f.zooms: the photos opened full screen
    innerWidth: 1024, innerHeight: 768,
    addEventListener: (t, h) => { (f.ecouteurs[t] = f.ecouteurs[t] || []).push(h); },
    removeEventListener() {},
    setTimeout: (fn, ms, ...args) => nav.planifier(f, () => fn(...args), ms, false),
    setInterval: (fn, ms) => nav.planifier(f, fn, ms, true),
    clearTimeout: (id) => { nav.minuteurs.delete(id); },
    clearInterval: (id) => { nav.minuteurs.delete(id); },
    __maintenant: () => nav.t,
  };
  if (imageCapture) {
    sandbox.ImageCapture = class {
      constructor(track) { this.track = track; }
      getPhotoCapabilities() { return Promise.resolve({imageWidth: {max: 4000}, imageHeight: {max: 3000}}); }
      takePhoto() {
        const mode = nav.takePhoto.length ? nav.takePhoto.shift() : 'ok';
        return mode === 'jamais' ? new Promise(() => {}) : Promise.resolve(new Blob([new Uint8Array(256)], {type: 'image/jpeg'}));
      }
    };
  }
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext('Date.now = () => __maintenant();', sandbox);
  nav.fenetres.push(f);
  vm.runInContext(SRC, sandbox, {filename: path.basename(PAGE)});
  return f;
}

const sain = (nav) => assert.deepStrictEqual(nav.erreurs.map(String), [], 'the page threw');

// -- the checks ---------------------------------------------------------------------------
const tests = [];
const test = (nom, f) => tests.push({nom, f});

test('photo card: the light copy, the 4K original kept for the zoom and never preloaded', async () => {
  for (const appareils of [false, true]) {
    const nav = navigateur();
    const c = colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', photo_hd: '/photos/1.jpg'}));
    const f = nav.ouvrir({appareils, etat: etat(c)});
    await nav.avancer(500);
    f.sockets[0].ouvrir();
    f.pousser(f.etat);   // a redraw
    await nav.avancer(500);
    const imgs = f.el('#screen').tous((n) => n.tagName === 'IMG');
    assert.strictEqual(imgs.length, 1, 'one photo in the card');
    assert.strictEqual(imgs[0].src, '/photos/1.apercu.jpg', 'the card shows the light copy');
    assert.strictEqual(imgs[0].parent.dataset.hd, '/photos/1.jpg', 'the zoom still gets the original');
    assert.deepStrictEqual(f.images.map((i) => i.src), [], (appareils ? 'laptop' : 'tablet') + ': an original was preloaded');
    sain(nav);
  }
});

test('the light copy is 2560 px on its long side at JPEG quality 0.9, never blown up', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({appareils: true});
  await nav.avancer(100);
  const source = await f.workerBlob.text();
  const copie = async (largeur, hauteur) => {
    const vu = {};
    const ctx = vm.createContext({
      createImageBitmap: async () => ({width: largeur, height: hauteur, close() {}}),
      OffscreenCanvas: class {
        constructor(w, h) { this.width = w; this.height = h; vu.taille = [w, h]; }
        getContext() { return {drawImage() {}}; }
        async convertToBlob(o) { vu.options = o; return 'jpeg'; }
      },
      postMessage: (m) => { vu.message = m; },
    });
    vm.runInContext(source, ctx);
    await ctx.onmessage({data: {n: 7, jpeg: 'original'}});
    return vu;
  };
  const k4 = await copie(3840, 2160);
  assert.deepStrictEqual(k4.taille, [2560, 1440]);
  assert.strictEqual(k4.options.type, 'image/jpeg');
  assert.strictEqual(k4.options.quality, 0.9);
  assert.strictEqual(k4.message.n, 7);
  assert.strictEqual(k4.message.petit, 'jpeg');
  assert.deepStrictEqual((await copie(1920, 1080)).taille, [1920, 1080], 'a 1080p still keeps its size');
});

test('heartbeat: a silent line is replaced and the footer says « hors ligne » at once', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({});
  await nav.avancer(10);
  f.sockets[0].ouvrir();
  await nav.avancer(10);
  assert.ok(!f.texte().includes('hors ligne'), 'online once the line opened');
  await nav.avancer(5000);
  assert.ok(f.sockets[0].envoyes.includes('ping'), 'pings every 5 s');
  f.sockets[0].message({topic: 'pong'});   // the station answers: the line is alive
  await nav.avancer(10000);
  assert.strictEqual(f.sockets.length, 1, 'a line heard 10 s ago is kept');
  await nav.avancer(5000);
  assert.strictEqual(f.sockets.length, 2, 'a line silent for 12 s is replaced');
  assert.ok(f.sockets[0].fermeture, 'the silent line is closed');
  assert.ok(f.texte().includes('hors ligne'), 'the footer says « hors ligne » while the new line opens');
  f.sockets[1].ouvrir();
  await nav.avancer(10);
  assert.ok(!f.texte().includes('hors ligne'), 'online again');
  f.sockets[0].coupure();   // the old line's close, late
  await nav.avancer(4000);
  assert.strictEqual(f.sockets.length, 2, "an old line's late close starts no new connection");
  f.sockets[1].coupure();   // a real close
  assert.ok(f.texte().includes('hors ligne'));
  await nav.avancer(3100);
  assert.strictEqual(f.sockets.length, 3, 'a real close reconnects after 3 s');
  sain(nav);
});

test('a line stuck connecting for more than 10 s is closed and replaced', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({});
  await nav.avancer(10500);
  assert.strictEqual(f.sockets.length, 1, 'not given up before 10 s');
  await nav.avancer(5000);
  assert.strictEqual(f.sockets.length, 2, 'given up after 10 s');
  assert.ok(f.sockets[0].fermeture, 'the stuck line is closed');
  f.sockets[1].ouvrir();
  await nav.avancer(10);
  assert.ok(!f.texte().includes('hors ligne'));
  sain(nav);
});

test('latch: a getUserMedia that never settles is given up after 8 s and said; the next press works', async () => {
  const nav = navigateur();
  nav.cameras.comportement = () => 'jamais';
  const f = nav.ouvrir({appareils: true, etat: etat(colis(PRET))});
  await nav.avancer(1000);
  f.appuyer();
  await nav.avancer(8500);
  assert.ok(f.texte().includes('Caméra du poste ne répond pas'), 'the silent camera is said on screen');
  nav.cameras.comportement = () => 'ok';
  f.appuyer();
  await nav.avancer(2000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 1, 'the next press takes and sends its photo');
  sain(nav);
});

test('a camera stream that arrives after the 8 s limit is stopped, never left capturing', async () => {
  const nav = navigateur();
  let n = 0;
  nav.cameras.comportement = () => (n++ === 0 ? {tard: 10000} : 'ok');
  const f = nav.ouvrir({appareils: true});
  await nav.avancer(11000);
  const tard = nav.cameras.appels[0].flux;
  assert.ok(tard, 'the late stream arrived');
  assert.strictEqual(tard.piste.readyState, 'ended', 'the late stream is stopped');
  await nav.avancer(10000);
  const s = f.el('#cam').srcObject;
  assert.ok(s && s.piste.readyState === 'live', 'the camera is asked again and streams');
  assert.strictEqual(nav.orphelins().length, 0, 'no stream capturing outside the page');
  sain(nav);
});

test('latch: a takePhoto that never settles falls back to the video frame after 5 s; the next press works', async () => {
  const nav = navigateur();
  nav.takePhoto = ['jamais'];
  const f = nav.ouvrir({appareils: true, etat: etat(colis(PRET))});
  await nav.avancer(1000);
  f.appuyer();
  await nav.avancer(6000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 1, 'the press sent the video frame instead');
  f.appuyer();
  await nav.avancer(2000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 2, 'and the pedal works again');
  sain(nav);
});

test('latch: the watchdog frees a press stuck 30 s and says so; the stuck press, awake, sends nothing', async () => {
  const nav = navigateur();
  nav.toBlob = [{tard: 39000}];   // the first video frame is encoded 39 s later
  const f = nav.ouvrir({appareils: true, imageCapture: false, etat: etat(colis(PRET))});
  await nav.avancer(1000);
  f.appuyer();   // t = 1 s: stuck in the frame's encoding
  await nav.avancer(19000);
  f.appuyer();   // t = 20 s: busy, a bounce is ignored
  await nav.avancer(1000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 0);
  assert.ok(!f.texte().includes("n'a pas abouti"), 'not before 30 s');
  await nav.avancer(10500);
  assert.ok(f.texte().includes("La photo n'a pas abouti : appuyez de nouveau sur la pédale"), 'said on screen after 30 s');
  f.appuyer();
  await nav.avancer(1000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 1, 'the next press sends its photo');
  await nav.avancer(10000);   // the stuck press woke at 40 s
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 1, 'the stuck press sends nothing late');
  sain(nav);
});

test('latch: a pedal request with no answer is abandoned after 30 s; the pedal works again', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({appareils: true, etat: etat(colis(PRET))});
  let n = 0;
  f.routes['/poste/pedale'] = () => (n++ === 0 ? JAMAIS : null);
  await nav.avancer(1000);
  f.appuyer();
  await nav.avancer(1000);
  const [a] = f.appelsVers('/poste/pedale');
  assert.ok(a && a.opts.signal, 'the pedal request carries a limit');
  await nav.avancer(30500);
  assert.ok(a.abandonne, 'abandoned after 30 s');
  f.appuyer();
  await nav.avancer(1000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 2, 'the next press is sent');
  sain(nav);
});

test('a QR frame the station never takes is dropped after 5 s and the loop goes on', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({appareils: true, etat: etat(colis())});   // a line to tick: the QR loop reads
  let n = 0;
  f.routes['/poste/qr'] = () => (n++ === 0 ? JAMAIS : null);
  await nav.avancer(4000);
  assert.strictEqual(f.appelsVers('/poste/qr').length, 1, 'one frame, still waiting');
  await nav.avancer(2500);
  assert.ok(f.appelsVers('/poste/qr').length > 1, 'the loop reads again after the 5 s limit');
  sain(nav);
});

test('the QR loop keeps reading at full pace while the window is hidden (behind other work, 2026-10-13)', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({appareils: true, etat: etat(colis())});
  await nav.avancer(2000);
  assert.ok(f.appelsVers('/poste/qr').length > 0, 'frames while visible');
  f.document.hidden = true;
  f.emettre('visibilitychange', {});
  await nav.avancer(300);
  const n = f.appelsVers('/poste/qr').length;
  await nav.avancer(4000);
  const caches = f.appelsVers('/poste/qr').length - n;
  assert.ok(caches >= 14 && caches <= 17, 'about 4 frames/s while hidden, got ' + caches + ' in 4 s');
  f.document.hidden = false;
  f.emettre('visibilitychange', {});
  await nav.avancer(1000);   // the frame planned while hidden, 1 s away at most
  const m = f.appelsVers('/poste/qr').length;
  await nav.avancer(2000);
  assert.ok(f.appelsVers('/poste/qr').length - m >= 6, 'back to 4 frames/s once visible');
  sain(nav);
});

test('a camera that ends and is reopened by a push is not opened again on top (no orphan stream)', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({appareils: true, etat: etat(colis(PRET))});
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(500);
  const s1 = f.el('#cam').srcObject;
  assert.ok(s1, 'camera 1 streams');
  s1.piste.finir();   // a USB reset: the source ends
  await nav.avancer(500);
  f.pousser(f.etat);   // a push within the 2 s: accorder reopens it at once
  await nav.avancer(2500);   // the end's 2 s timer has fired too
  assert.strictEqual(nav.orphelins().length, 0, 'no stream left capturing outside the page');
  assert.strictEqual(f.el('#cam').srcObject.piste.readyState, 'live');
  sain(nav);
});

test('a refused camera is asked again after 5, 15, 30 then 60 s, not every 5 s', async () => {
  const nav = navigateur();
  nav.cameras.comportement = () => ({erreur: 'NotReadableError'});
  nav.ouvrir({appareils: true});
  await nav.avancer(120000);
  const debut = nav.cameras.appels[0].t;
  const essais = nav.cameras.appels.filter((a) => a.largeur === 3840).map((a) => Math.round((a.t - debut) / 1000));
  assert.ok(essais.length >= 4 && essais.length <= 6, `asked ${essais.length} times in 2 min, at ${essais.join(', ')} s`);
  sain(nav);
});

test('a camera refused after it was working is said at once, without a pedal press', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({appareils: true});
  await nav.avancer(2000);
  nav.cameras.comportement = () => ({erreur: 'NotReadableError'});
  f.el('#cam').srcObject.piste.finir();   // unplugged, then refused when asked again
  await nav.avancer(2500);
  assert.ok(f.texte().includes('Caméra du poste occupée'), 'the reason is on screen');
  sain(nav);
});

// the scanner types the bin code then Enter, as on the bench (the page posts /poste/scan)
const scanner = (f, code) => [...code, 'Enter'].forEach((k) => f.emettre('keydown',
  {key: k, code: k === 'Enter' ? 'Enter' : /\d/.test(k) ? 'Digit' + k : 'Key' + k, preventDefault() {}}));
// seconds from t0 to the first QR frame sent, after `ms` more on the clock (Infinity: none)
const premierQR = async (nav, f, t0, ms) => {
  await nav.avancer(ms);
  const a = f.appelsVers('/poste/qr').find((x) => x.t >= t0);
  return a ? (a.t - t0) / 1000 : Infinity;
};

test('a camera plugged back in or freed is asked again at once, not after its pause: a QR frame within 6 s', async () => {
  const cas = {
    // refused from load (unplugged), plugged back in at 70 s: Windows says a device came
    'plugged back in': async (nav, f, ok) => { await nav.avancer(70000); ok(); f.usb(); },
    // refused from load, plugged back in and a bin scanned at 70 s (the review's first case)
    'plugged back in, then a scan': async (nav, f, ok) => {
      await nav.avancer(70000); ok(); f.etat = etat(colis()); scanner(f, 'B23');
    },
    // unplugged live at 100 s, plugged back in and a bin scanned at 230 s (the review's second case)
    'unplugged live, back with a scan': async (nav, f, ok, ko) => {
      await nav.avancer(100000); ko(); f.el('#cam').srcObject.piste.finir();
      await nav.avancer(130000); ok(); f.etat = etat(colis()); scanner(f, 'B23');
    },
    // held by « Test du poste » over the bench window; closed at 70 s: the bench window shows again
    'freed, the window shown again': async (nav, f, ok) => {
      await nav.avancer(60000); f.document.hidden = true; f.emettre('visibilitychange', {});
      await nav.avancer(10000); ok(); f.document.hidden = false; f.emettre('visibilitychange', {});
    },
  };
  const lents = [];
  for (const [nom, scenario] of Object.entries(cas)) {
    const nav = navigateur();
    let branche = nom.startsWith('unplugged');
    const erreur = nom.startsWith('freed') ? 'NotReadableError' : 'OverconstrainedError';
    nav.cameras.comportement = () => (branche ? 'ok' : {erreur});
    const e0 = nom.includes('scan') ? etat(null) : etat(colis());   // a scan opens the parcel
    const f = nav.ouvrir({appareils: true, stockage: {'cbdoo.camera': 'cam-colis'}, etat: e0});
    let t0 = 0;
    await scenario(nav, f, () => { branche = true; t0 = nav.t; }, () => { branche = false; });
    const s = await premierQR(nav, f, t0, 10000);
    if (!(s <= 6)) lents.push(`${nom}: ${s} s`);
    sain(nav);
  }
  assert.deepStrictEqual(lents, [], 'first QR frame more than 6 s after the camera came back: ' + lents.join('; '));
});

test('a camera truly absent keeps its pause while the same parcel stays open (a rescan changes nothing)', async () => {
  const nav = navigateur();
  nav.cameras.comportement = () => ({erreur: 'OverconstrainedError'});
  const f = nav.ouvrir({appareils: true, etat: etat(colis())});
  for (let k = 0; k < 40; k++) { await nav.avancer(3000); scanner(f, 'B23'); }   // 2 min, the same bin
  const essais = nav.cameras.appels.filter((a) => a.largeur === 3840).length;
  assert.ok(essais >= 4 && essais <= 6, `asked ${essais} times in 2 min`);
  sain(nav);
});

test('a camera that answers only after 9 s is kept, not thrown away at every try: the press sends its photo', async () => {
  const nav = navigateur();
  nav.cameras.comportement = () => ({tard: 9000});
  const f = nav.ouvrir({appareils: true, etat: etat(colis(PRET))});
  await nav.avancer(30000);
  const s = f.el('#cam').srcObject;
  assert.ok(s && s.piste.readyState === 'live', 'the slow camera streams');
  assert.ok(nav.cameras.appels.some((a) => a.largeur === 1920), '1080p was asked too after the 4K timed out');
  assert.strictEqual(nav.orphelins().length, 0, 'no stream capturing outside the page');
  f.appuyer();
  await nav.avancer(5000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 1, 'the press sends its photo');
  // the label camera, slow the same way: press 2 sends its photo, not « etiquette_manque »
  const nav2 = navigateur();
  nav2.cameras.comportement = (a) => (a.id === 'c2' ? {tard: 9000} : 'ok');
  const g = nav2.ouvrir({appareils: true, stockage: {'cbdoo.camera': 'c1', 'cbdoo.camera_etiquette': 'c2'},
    etat: etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', etiquette_attendue: true})))});
  await nav2.avancer(60000);
  g.appuyer();
  await nav2.avancer(10000);
  const [p] = g.appelsVers('/poste/pedale');
  assert.ok(p && p.url.includes('etiquette_seule=1') && !p.url.includes('etiquette_manque'), 'label photo sent: ' + (p && p.url));
  assert.strictEqual(nav2.orphelins().length, 0);
  sain(nav);
  sain(nav2);
});

// one request at a time per camera, as Chrome does: the first open takes `lent` ms, a request
// queued behind it (or on a camera already open) answers 100 ms after the one before
const enFile = (nav, lent) => {
  const fin = {};
  return (a) => {
    const t = fin[a.id] == null ? nav.t + lent : Math.max(nav.t, fin[a.id]) + 100;
    fin[a.id] = t;
    return {tard: t - nav.t};
  };
};

test('a slow camera kept late keeps its 4K stream: the lighter try answering just after is stopped', async () => {
  // the parcel camera: the first open takes 9 s, the 1080p try queued behind it answers at once
  const nav = navigateur();
  nav.cameras.comportement = enFile(nav, 9000);
  const f = nav.ouvrir({appareils: true, etat: etat(colis(PRET))});
  await nav.avancer(30000);
  const s = f.el('#cam').srcObject;
  assert.ok(nav.cameras.appels.some((a) => a.largeur === 1920), '1080p was asked after the 4K timed out');
  assert.ok(s && s.piste.readyState === 'live' && s.appel.largeur === 3840, 'parcel camera streams ' + (s && s.appel.largeur));
  assert.ok(nav.cameras.flux.every((x) => x === s || x.piste.readyState === 'ended'), 'the lighter streams are stopped');
  assert.strictEqual(nav.orphelins().length, 0);
  // the label camera: the first open takes 18 s, so the 1080p and 720p tries are queued behind it
  const nav2 = navigateur();
  const file = enFile(nav2, 18000);
  nav2.cameras.comportement = (a) => (a.id === 'c2' ? file(a) : 'ok');
  const g = nav2.ouvrir({appareils: true, stockage: {'cbdoo.camera': 'c1', 'cbdoo.camera_etiquette': 'c2'},
    etat: etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', etiquette_attendue: true})))});
  await nav2.avancer(30000);
  const s2 = g.el('#cam2').srcObject;
  assert.ok(nav2.cameras.appels.some((a) => a.largeur === 1280), '720p was asked too');
  assert.ok(s2 && s2.piste.readyState === 'live' && s2.appel.largeur === 3840, 'label camera streams ' + (s2 && s2.appel.largeur));
  assert.strictEqual(nav2.orphelins().length, 0);
  sain(nav);
  sain(nav2);
});

test('a late label-camera stream while the parcel camera is wanted again is stopped: never two streams at once', async () => {
  const nav = navigateur();
  nav.cameras.comportement = (a) => (a.id === 'c2' ? {tard: 9000} : 'ok');
  const f = nav.ouvrir({appareils: true, stockage: {'cbdoo.camera': 'c1', 'cbdoo.camera_etiquette': 'c2'},
    etat: etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', etiquette_attendue: true})))});
  await nav.avancer(2000);   // the label camera is being asked (it answers at 9 s)
  f.etat = etat(colis({e1: '453616', e4: 'B24'}));   // the next parcel: the parcel camera is wanted
  scanner(f, 'B24');
  let ensemble = 0;
  for (let k = 0; k < 80; k++) {
    await nav.avancer(250);
    if (f.el('#cam').srcObject && f.el('#cam2').srcObject) ensemble++;
  }
  assert.strictEqual(ensemble, 0, 'the two cameras streamed together');
  assert.ok(f.el('#cam').srcObject && f.el('#cam').srcObject.appel.id === 'c1', 'the parcel camera streams');
  const c2 = nav.cameras.flux.filter((s) => s.appel.id === 'c2');
  assert.ok(c2.length > 0 && c2.every((s) => s.piste.readyState === 'ended'), 'the late label stream is stopped');
  assert.strictEqual(nav.orphelins().length, 0);
  sain(nav);
});

test('camera 1 asks 4K first, then 1920 x 1080 when 4K is refused', async () => {
  const nav = navigateur();
  nav.cameras.comportement = (a) => (a.largeur === 3840 ? {erreur: 'NotReadableError'} : 'ok');
  const f = nav.ouvrir({appareils: true});
  await nav.avancer(1000);
  assert.strictEqual(nav.cameras.appels[0].largeur, 3840, '4K first');
  const s = f.el('#cam').srcObject;
  assert.ok(s && s.appel.largeur === 1920 && s.appel.hauteur === 1080, 'streams in 1080p');
  sain(nav);
});

test('the two cameras never switch in the same tick: 300 ms between one stop and the other start', async () => {
  const nav = navigateur();
  const stockage = {'cbdoo.camera': 'c1', 'cbdoo.camera_etiquette': 'c2'};
  const photo = Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', photo_hd: '/photos/1.jpg'});
  const f = nav.ouvrir({appareils: true, stockage, etat: etat(colis(photo))});
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(500);
  const s1 = f.el('#cam').srcObject;
  f.pousser(etat(colis(Object.assign({}, photo, {etiquette_attendue: true}))));   // press 2 is next: the label camera
  await nav.avancer(1000);
  const a2 = nav.cameras.appels.find((a) => a.id === 'c2');
  assert.ok(s1 && s1.piste.arretA != null && a2, 'switched to the label camera');
  assert.ok(a2.t - s1.piste.arretA >= 300, `label camera asked ${a2.t - s1.piste.arretA} ms after the parcel camera stopped`);
  const s2 = f.el('#cam2').srcObject;
  f.pousser(etat(colis(photo)));   // the label is taken: the parcel camera comes back
  await nav.avancer(1000);
  const a1 = nav.cameras.appels.filter((a) => a.id === 'c1').pop();
  assert.ok(s2 && s2.piste.arretA != null && a1.t > s2.piste.arretA, 'switched back to the parcel camera');
  assert.ok(a1.t - s2.piste.arretA >= 300, `parcel camera asked ${a1.t - s2.piste.arretA} ms after the label camera stopped`);
  sain(nav);
});

test('press 1: the label camera is switched on while the parcel photo travels, not after the station answers (Lukas, 2026-10-26)', async () => {
  for (const attendue of [true, false]) {   // false: the station did not ask for the label, the parcel camera comes back
    const nav = navigateur();
    const stockage = {'cbdoo.camera': 'c1', 'cbdoo.camera_etiquette': 'c2'};
    const f = nav.ouvrir({appareils: true, stockage, etat: etat(colis(PRET))});
    await nav.avancer(1000);
    const apres = etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', etiquette_attendue: attendue})));
    f.routes['/poste/pedale'] = () => ({status: 200, body: apres, tard: 3000});
    const t0 = nav.t;
    f.appuyer();
    let ensemble = 0;
    for (let k = 0; k < 24; k++) {
      await nav.avancer(250);
      if (f.el('#cam').srcObject && f.el('#cam2').srcObject) ensemble++;
    }
    assert.strictEqual(ensemble, 0, 'the two cameras streamed together');
    const a2 = nav.cameras.appels.filter((a) => a.id === 'c2');
    assert.ok(a2.length && a2[0].t - t0 < 1000, 'label camera asked ' + (a2.length ? a2[0].t - t0 + ' ms' : 'never') + ' after the press');
    f.etat = apres;
    if (attendue) {
      assert.strictEqual(a2.length, 1, 'opened once, not again at the answer');
      assert.ok(f.el('#cam2').srcObject && !f.el('#cam').srcObject, 'the label camera streams, waiting for press 2');
      f.appuyer();
      await nav.avancer(500);   // already live: no 1 s exposure wait
      const p = f.appelsVers('/poste/pedale').pop();
      assert.ok(p.url.includes('etiquette_seule=1') && !p.url.includes('etiquette_manque'), 'label photo sent: ' + p.url);
    } else {
      assert.ok(f.el('#cam').srcObject && !f.el('#cam2').srcObject, 'the parcel camera is back');
    }
    assert.strictEqual(nav.orphelins().length, 0);
    sain(nav);
  }
});

test('no label camera chosen (or the parcel one chosen twice): press 1 says so, never one photo in silence (T57)', async () => {
  const cas = [[{'cbdoo.camera': 'c1'}, 'etiquette_manque=reglage'],
               [{'cbdoo.camera': 'c1', 'cbdoo.camera_etiquette': 'c1'}, 'etiquette_manque=reglage'],
               [{'cbdoo.camera': 'c1', 'cbdoo.camera_etiquette': 'c2'}, 'suite=etiquette']];
  for (const [stockage, attendu] of cas) {
    const nav = navigateur();
    const f = nav.ouvrir({appareils: true, stockage, etat: etat(colis(PRET))});
    await nav.avancer(1000);
    f.appuyer();
    await nav.avancer(5000);
    const [p] = f.appelsVers('/poste/pedale');
    assert.ok(p && p.url.includes(attendu), JSON.stringify(stockage) + ' sent ' + (p && p.url));
    assert.ok(!p.url.includes(attendu.startsWith('suite') ? 'etiquette_manque' : 'suite='), p.url);
    sain(nav);
  }
});

test('one bench window: a second one runs nothing, says so, and reloads to take over once the first closes', async () => {
  const nav = navigateur();
  const e = etat(colis());   // a line to tick: the QR loop reads
  const a = nav.ouvrir({appareils: true, etat: e});
  await nav.avancer(2000);
  assert.ok(nav.cameras.appels.some((x) => x.f === a), 'the first window runs the cameras');
  assert.ok(a.appelsVers('/poste/qr').length > 0, 'and reads the QRs');
  const b = nav.ouvrir({appareils: true, etat: e});
  await nav.avancer(3000);
  assert.strictEqual(nav.cameras.appels.filter((x) => x.f === b).length, 0, 'the second window opens no camera');
  assert.strictEqual((b.ecouteurs.keydown || []).length, 0, 'nor listens to the scanner and the pedal');
  assert.ok(b.el('#pedale-test').hidden, 'nor shows the test pedal');
  assert.strictEqual(b.appelsVers('/poste/qr').length, 0, 'nor sends QR frames');
  const msg = b.document.body.tous((n) => n.className === 'double');
  assert.ok(msg.length === 1 && msg[0].textContent.includes(
    "Le poste est déjà ouvert dans une autre fenêtre : utilisez l'autre fenêtre ou fermez-la"), 'it says so, full screen');
  assert.ok(b.texte().includes('Commande 453615'), 'and still draws the parcel underneath');
  assert.strictEqual(a.document.body.tous((n) => n.className === 'double').length, 0, 'the first window shows no message');
  nav.fermer(a);
  await nav.avancer(100);
  assert.strictEqual(b.recharges, 1, 'the waiting window reloads once the first one closed');
  nav.fermer(b);
  const b2 = nav.ouvrir({appareils: true, etat: e});   // the reloaded page
  await nav.avancer(2000);
  assert.ok(nav.cameras.appels.some((x) => x.f === b2), 'the reloaded window runs the cameras');
  assert.strictEqual(b2.document.body.tous((n) => n.className === 'double').length, 0, 'with no message');
  const t = nav.ouvrir({etat: e});   // the tablet
  await nav.avancer(2000);
  assert.strictEqual(nav.verrous.demandes.filter((d) => d.fen === t).length, 0, 'the tablet asks for no lock');
  assert.ok(t.texte().includes('Commande 453615'));
  sain(nav);
});

test('without Web Locks the bench window runs as before', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({appareils: true, locks: false});
  await nav.avancer(1000);
  assert.ok(nav.cameras.appels.some((x) => x.f === f), 'cameras');
  assert.strictEqual((f.ecouteurs.keydown || []).length, 1, 'scanner and pedal');
  assert.ok(!f.el('#pedale-test').hidden, 'test pedal');
  sain(nav);
});

// 2026-10-08, Lukas: with many products, scrolling down to tick one sent the list back to the top
test('the list keeps its place on a redraw of the same order, a new order starts at the top, a push with no change redraws nothing', async () => {
  const nav = navigateur();
  const lignes = Array.from({length: 14}, (_, i) => ({nom: 'Produit ' + i, var: '1g'}));
  const c = (extra) => colis(Object.assign({lignes, coches: Array(14).fill(false)}, extra));
  const f = nav.ouvrir({etat: etat(c())});
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(100);
  const liste = f.el('#screen .liste');
  assert.ok(liste, 'the list is drawn');
  liste.scrollTop = 640;
  f.pousser(etat(c()));   // the same state again (the 15 s backstop, Catherine's checklist)
  await nav.avancer(100);
  assert.strictEqual(f.el('#screen .liste'), liste, 'a push that changes nothing keeps the very same list');
  f.pousser(etat(c({coches: Array(14).fill(false).map((x, i) => i === 12)})));   // a tick far down
  await nav.avancer(100);
  assert.notStrictEqual(f.el('#screen .liste'), liste, 'a tick redraws');
  assert.strictEqual(f.el('#screen .liste').scrollTop, 640, 'the list stays where the packer scrolled');
  f.pousser(etat(c({e1: '453616', e4: 'B24'})));
  await nav.avancer(100);
  assert.strictEqual(f.el('#screen .liste').scrollTop, 0, 'another order starts at the top');
  sain(nav);
});

// 2026-10-08, Lukas: back from « Nombre de produit ? » to the ticked list; « Valider » as a big button
test('« Nombre de produit ? » goes back to the ticked list and forth; « Valider la photo » is the big button under the list', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({etat: etat(colis({coches: [true]}))});   // all ticked, not counted yet
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(100);
  const ecran = f.el('#screen'), un = (pred) => ecran.tous(pred)[0];
  const clic = (id) => ecran.ecouteurs.click.forEach((h) => h({target: un((n) => n.id === id)}));
  const grille = () => !!un((n) => n.className === 'grille-compte');
  assert.ok(grille() && un((n) => n.id === 'b-revoir'), 'the count, with the way back');
  clic('b-revoir');
  assert.ok(!grille() && f.el('#screen .liste') && un((n) => n.id === 'b-nombre'), 'the ticked list, with the way to the count');
  clic('b-nombre');
  assert.ok(grille(), 'the count again');
  f.pousser(etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg'}))));
  await nav.avancer(100);
  const v = un((n) => n.id === 'b-valider');
  assert.ok(v.className.split(' ').includes('valider') && v.parent.className === 'gauche', 'big, in the list column');
  assert.ok(!v.disabled, 'ticked and counted: it answers');
  sain(nav);
});

// 2026-10-08, Lukas: the full red bands took the screen (his video: « Valider la photo » pushed under
// the bottom row). One icon top right with their number; a touch shows the list, without « bac » and
// « commande »; touched between two parcels a line reopens its parcel
test('Catherine\'s errors: one icon top right with their number, the list on a touch, a line reopens its parcel only between two parcels', async () => {
  const nav = navigateur();
  const bandes = [{e1: '458620', e4: 'B31', client: 'Anthony LE GOFF', e9: 'Missing 1g WeNeed'},
                  {e1: '458632', e4: 'C07', client: 'Nuno Oliveira', e9: 'Photo not clearly visible'}];
  const ouvert = Object.assign(etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg'}))), {bandes});
  const f = nav.ouvrir({etat: ouvert});
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(100);
  const ecran = f.el('#screen'), les = (cls) => ecran.tous((n) => n.className.split(' ').includes(cls));
  const clic = (n) => ecran.ecouteurs.click.forEach((h) => h({target: n}));
  const icone = () => les('alertes')[0];
  assert.strictEqual(les('bande').length, 0, 'no red band over the parcel');
  assert.ok(icone() && icone().textContent.includes('⚠ 2') && icone().tagName === 'BUTTON', 'one icon, the number');
  assert.ok(ecran.enfants[ecran.enfants.length - 1] === icone(), 'drawn over the screen, after it');
  assert.ok(ecran.className.split(' ').includes('alertes-on'), 'the top line keeps clear of it');
  assert.strictEqual(les('a-corriger').length, 0, 'the list waits for a touch');
  assert.ok(!f.texte().includes('Missing 1g WeNeed'));
  clic(icone());
  await nav.avancer(100);
  const lignes = les('a-corriger');
  assert.strictEqual(lignes.length, 2);
  assert.ok(lignes[0].textContent.startsWith('ERREUR · B31 · Anthony LE GOFF · 458620') && lignes[0].textContent.includes('Missing 1g WeNeed'));
  assert.ok(!/BAC|commande/.test(lignes.map((l) => l.textContent).join(' ')), 'without « bac » and « commande »');
  assert.ok(f.texte().includes('Terminez le colis en cours') && !lignes.some((l) => l.className.includes('touchable')),
    'a parcel open: the list only reads');
  clic(lignes[0].enfants.find((x) => x.className === 'pb'));
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/corriger/').length, 0, 'nothing reopens over an open parcel');
  clic(les('valider')[0]);   // a touch beside the open list only closes it
  await nav.avancer(100);
  assert.strictEqual(les('a-corriger').length, 0, 'closed');
  assert.strictEqual(f.appelsVers('/poste/valider').length, 0, 'and does nothing else');
  f.pousser(Object.assign(etat(null), {bandes}));   // back to the scan screen
  await nav.avancer(100);
  clic(icone());
  await nav.avancer(100);
  assert.strictEqual(les('touchable').length, 2, 'between two parcels each line reopens its parcel');
  clic(les('touchable')[1].enfants.find((x) => x.className === 'pb'));
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/corriger/').map((a) => a.url), ['/poste/corriger/458632']);
  assert.strictEqual(les('a-corriger').length, 0, 'the list closes with it');
  clic(icone());
  await nav.avancer(100);
  clic(icone());   // the icon closes it too
  await nav.avancer(100);
  assert.strictEqual(les('a-corriger').length, 0);
  clic(icone());
  await nav.avancer(100);
  f.pousser(etat(colis()));   // another screen: the list closes by itself
  await nav.avancer(100);
  assert.strictEqual(les('a-corriger').length, 0, 'another screen: the list closed');
  f.pousser(etat(null));   // nothing left to correct: no icon
  await nav.avancer(100);
  assert.ok(!icone() && !ecran.className.split(' ').includes('alertes-on'));
  sain(nav);
});

// -- Jay's changes after the export (2026-10-08) ----------------------------------------------
const ecranDe = (f) => {
  const ecran = f.el('#screen');
  const les = (cls) => ecran.tous((n) => n.className.split(/\s+/).includes(cls));
  const clic = (n) => ecran.ecouteurs.click.forEach((h) => h({target: n}));
  return {ecran, les, clic};
};
const ouvrirEnLigne = async (nav, e) => {   // a tablet with its line open: the footer says no « hors ligne »
  const f = nav.ouvrir({etat: e});
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(100);
  return f;
};

test('Jay\'s changes on the list: an added bag is a line to tick « ajouté par Jay », a removed one « retiré par Jay : ne pas mettre », its box off, never crossed out', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, etat(colis(JAY)));
  const {les, clic} = ecranDe(f);
  const lignes = les('ligne'), cases = les('case');
  assert.strictEqual(lignes.length, 4);
  const [retire, , ajoute, grinder] = lignes;
  assert.ok(retire.className.includes('retrait') && !retire.className.split(' ').includes('ok'), 'removed: not drawn as ticked');
  assert.ok(retire.textContent.includes('retiré par Jay : ne pas mettre') && cases[0].disabled && cases[0].textContent.trim() === '');
  assert.ok(ajoute.className.split(' ').includes('ok') && ajoute.textContent.includes('ajouté par Jay') && !cases[2].disabled);
  assert.ok(grinder.textContent.includes('ajouté par Jay') && !cases[3].disabled);
  assert.ok(!lignes[1].textContent.includes('par Jay'), 'the export\'s own line is plain');
  assert.ok(f.texte().includes('2 produit(s) à valider'), 'the removed line counts as done');
  clic(cases[0]);
  clic(cases[3]);
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/coche/').map((a) => a.url), ['/poste/coche/3'], 'only the added line ticks');
  // the band: Jay's words, short (never Catherine's 30 px, « Valider » stays in view); the shop's note
  const [bande] = les('jay').filter((n) => n.className.split(' ').includes('bande'));
  assert.ok(bande && bande.textContent.includes(
    "Jay a modifié cette commande après l'export : Ajouter 4 g White Widow V3 ; Retirer 10 g SEED WEED ; ajouter Grinder"));
  assert.ok(!f.texte().includes("SAV après l'export"), 'the old wording is gone');
  assert.ok(les('notecmd')[0].textContent.includes('\u2014 pas de feuilles'), 'Jay\'s comment shows in the note box');
  f.pousser(etat(colis(Object.assign({}, JAY, {coches: [true, true, true, true]}))));   // his bags ticked too
  await nav.avancer(100);
  assert.strictEqual(les('grille-compte').length, 1, 'every line done: the count comes');
  sain(nav);
});

test('« Imprimer l\'étiquette » on a bag Jay added: one call with its line, a second tap while it prints prints nothing, the answer is said', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, etat(colis(JAY)));
  const {les, clic} = ecranDe(f);
  let n = 0;
  const imprimee = Object.assign(etat(colis(JAY)), {flash: {texte: 'Étiquette imprimée : White Widow V3 4 g', ms: 8000, info: true}});
  f.routes['/poste/sav/etiquette/'] = () => (n++ === 0 ? JAMAIS : {status: 200, body: imprimee});
  const boutons = () => les('imprimer');
  assert.strictEqual(boutons().length, 1, 'only the added bag with grams has the button');
  assert.ok(les('ligne')[2].tous((x) => x === boutons()[0]).length === 1, 'on its own line');
  clic(boutons()[0]);
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/sav/etiquette/').map((a) => a.url), ['/poste/sav/etiquette/2']);
  assert.ok(boutons()[0].disabled && boutons()[0].textContent.includes('Impression'), 'said while it prints');
  clic(boutons()[0]);
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/sav/etiquette/').length, 1, 'a second tap prints nothing');
  await nav.avancer(30500);   // the station never answered: given up, the button back, but the sticker
  // may still be on its way: never « recommencez » (two stickers, 2026-10-08)
  assert.ok(f.texte().includes("Le poste n'a pas encore répondu : regardez l'imprimante avant de réimprimer"));
  assert.ok(!f.texte().includes('recommencez'));
  assert.ok(!boutons()[0].disabled && boutons()[0].textContent.includes("Imprimer l'étiquette"));
  clic(boutons()[0]);
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/sav/etiquette/').length, 2);
  assert.ok(f.texte().includes('Étiquette imprimée : White Widow V3 4 g') && les('bandeau')[0].className.includes('orange'),
    'the answer, not in red');
  sain(nav);
});

test('a parcel Jay changed after its packing: « SAV » in the icon\'s list after Catherine\'s, it reopens the parcel; over an open parcel only the icon', async () => {
  const nav = navigateur();
  const cath = {e1: '458620', e4: 'B31', client: 'Anthony LE GOFF', e9: 'Missing 1g WeNeed'};
  const jay = {e1: '458600', e4: 'B11', client: 'Jean Dupont', sav: ['Cadeau : 2g Lifter USA'],
               e9: "Jay a modifié la commande après l'emballage : Cadeau : 2g Lifter USA"};
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {bandes: [cath, jay]}));
  const {les, clic} = ecranDe(f);
  assert.ok(les('alertes')[0].textContent.includes('⚠ 2'), 'one icon for both');
  clic(les('alertes')[0]);
  await nav.avancer(100);
  const [, b] = les('touchable');
  assert.strictEqual(les('touchable').length, 2, 'ordered like Catherine\'s, after hers');
  assert.ok(b.textContent.startsWith('SAV · B11 · Jean Dupont · 458600') && b.textContent.includes(jay.e9));
  clic(b.enfants.find((x) => x.className === 'pb'));   // a touch anywhere on it
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/corriger/').map((a) => a.url), ['/poste/corriger/458600'], 'it reopens the parcel');
  f.pousser(Object.assign(etat(colis()), {bandes: [cath, jay]}));
  await nav.avancer(100);
  assert.ok(les('bande').length === 0 && les('alertes')[0].textContent.includes('⚠ 2'), 'a parcel open: only the icon');
  // a retake of that very parcel (the pedal on the green screen): its export band says it, once, short
  f.pousser(Object.assign(etat(colis({e1: '458600', e4: 'B11', termine: true, sav: {lignes: jay.sav, delta: 1}})), {bandes: [jay]}));
  await nav.avancer(100);
  assert.ok(les('bande').length === 1 && les('jay').length === 1, 'his export band, never a second one');
  clic(les('alertes')[0]);
  await nav.avancer(100);
  assert.ok(les('a-corriger')[0].textContent.includes('458600 (en cours)'), 'the open one is said in the list');
  sain(nav);
});

test('correction of a parcel Jay changed: only his bag ticks and prints, what changed is in the header, the export band is not drawn twice', async () => {
  const nav = navigateur();
  const e9 = "Jay a modifié la commande après l'emballage : Ajouter 4 g WHITE WIDOW V3";
  const c = colis({correction: true, termine: true, e9: "Jay a modifié la commande après l'emballage : Ajouter 4 g WHITE WIDOW V3",
    lignes: [ligne('OLIVETTE AMNESIA', '6 g'), ligne('WHITE WIDOW V3', '4 g', {sav: 'ajout', texte: 'Ajouter 4 g WHITE WIDOW V3', imprimable: true})],
    coches: [true, false], compte: {fait: true, ecart: null}, photo: '/photos/1.apercu.jpg', sav_lu: true,
    sav: {lignes: ['Ajouter 4 g WHITE WIDOW V3'], delta: 1}});
  const f = await ouvrirEnLigne(nav, Object.assign(etat(c), {mode: 'correction',
    bandes: [{e1: '453615', e4: 'B23', client: 'Marie Curie', sav: ['Ajouter 4 g WHITE WIDOW V3'], e9}]}));
  const {les, clic} = ecranDe(f);
  const cases = les('case');
  assert.ok(cases[0].disabled && !cases[1].disabled, 'the packed list read-only, his bag to tick');
  assert.strictEqual(les('imprimer').length, 1);
  assert.strictEqual(les('bande').length, 0, 'no band: the icon, and what to fix in the header');
  assert.ok(les('alertes')[0].textContent.includes('⚠ 1'));
  assert.ok(les('bandeau')[0].textContent.includes(e9));
  assert.ok(f.texte().includes('1 produit(s) à valider'));
  assert.ok(les('valider')[0].disabled, '« Valider » waits for his bag');
  clic(cases[0]);
  clic(cases[1]);
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/coche/').map((a) => a.url), ['/poste/coche/1']);
  // every bag in, the photo on screen (Lukas's photo, 2026-10-08): what to fix still says why
  f.pousser(Object.assign(etat(Object.assign({}, c, {coches: [true, true]})), {mode: 'correction'}));
  await nav.avancer(100);
  assert.ok(les('bandeau')[0].textContent.includes('Vérifiez la photo, puis validez') &&
    les('bandeau')[0].textContent.includes(e9));
  sain(nav);
});

test('a bag of Jay\'s to take out: « à sortir du colis » in correction, « du bac » on the open parcel, its box live; the icon and its list never push « Valider » down', async () => {
  const nav = navigateur();
  const c = colis({correction: true, termine: true, compte: {fait: true, ecart: null}, sav_lu: true,
    e9: "Jay a modifié la commande après l'emballage : Retirer 10 g SEED WEED",
    lignes: [ligne('SEED WEED', '10 g', {sav: 'sortir'}), ligne('SEED WEED', '10 g')], coches: [false, true]});
  const f = await ouvrirEnLigne(nav, Object.assign(etat(c), {mode: 'correction'}));
  const {les, clic} = ecranDe(f);
  const [sortir] = les('ligne'), cases = les('case');
  assert.ok(sortir.textContent.includes('retiré par Jay : à sortir du colis') && !sortir.textContent.includes('ne pas mettre'));
  assert.ok(!cases[0].disabled && cases[1].disabled, 'his bag to take out is ticked once out, the packed one read-only');
  assert.ok(f.texte().includes('1 produit(s) à valider'), 'not done until it is out');
  clic(cases[0]);
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/coche/').map((a) => a.url), ['/poste/coche/0']);
  f.pousser(etat(colis({lignes: [ligne('Amnesia', '5g'), ligne('WHITE WIDOW V3', '4 g', {sav: 'sortir'})], coches: [true, false]})));
  await nav.avancer(100);
  assert.ok(les('ligne')[1].textContent.includes('retiré par Jay : à sortir du bac') && !les('case')[1].disabled);
  const css = fs.readFileSync(PAGE, 'utf8');
  assert.ok(/\.alertes \{[^}]*position:absolute/.test(css) && /\.liste-alertes \{[^}]*position:absolute[^}]*overflow:auto/.test(css),
    'the icon and its list are over the screen: they never push « Valider » down');
  sain(nav);
});

// -- the icon's review (2026-10-08) -----------------------------------------------------------
const huit = Array.from({length: 8}, (_, i) => ({e1: '45862' + i, e4: 'B3' + i, client: 'Client ' + i, e9: 'Missing 1g WeNeed'}));

test('an open parcel: the bin line first, Jay\'s band and the note under it at full width, with or without the icon', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, Object.assign(etat(colis(JAY)), {bandes: huit.slice(0, 1)}));
  const {ecran} = ecranDe(f);
  const ordre = () => ecran.enfants.slice(0, 3).map((n) => n.className);
  // the bin line is 80-90 px tall with nothing on its right: the icon (y 10-66) never sits on the band
  // or the note, and the 150 px clearance never narrows their lines
  assert.deepStrictEqual(ordre(), ['sous', 'bande jay', 'notecmd']);
  f.pousser(Object.assign(etat(colis(Object.assign({}, JAY, {sav: null}))), {bandes: huit.slice(0, 1)}));   // the note alone
  await nav.avancer(100);
  assert.deepStrictEqual(ordre().slice(0, 2), ['sous', 'notecmd']);
  f.pousser(Object.assign(etat(colis(JAY)), {bandes: huit.slice(0, 1), bascule: 'B24'}));   // « Passer au bac ? »
  await nav.avancer(100);
  assert.deepStrictEqual(ordre(), ['bandeau orange', 'bande jay', 'notecmd']);
  f.pousser(etat(colis(JAY)));   // nothing to correct: the same order, nothing jumps
  await nav.avancer(100);
  assert.deepStrictEqual(ordre(), ['sous', 'bande jay', 'notecmd']);
  sain(nav);
});

test('the laptop: the icon and its list move left of « Pédale (test) », which sits over that corner', async () => {
  const nav = navigateur();
  const e = Object.assign(etat(null), {bandes: huit.slice(0, 2)});
  const portable = nav.ouvrir({appareils: true, etat: e});
  await nav.avancer(1000);
  portable.sockets[0].ouvrir();
  await nav.avancer(100);
  assert.ok(!portable.el('#pedale-test').hidden, 'the test pedal is shown');
  assert.deepStrictEqual(portable.el('#screen').className.split(' ').sort(), ['alertes-on', 'appareils', 'screen']);
  const tablette = await ouvrirEnLigne(nav, e);
  assert.deepStrictEqual(tablette.el('#screen').className.split(' ').sort(), ['alertes-on', 'screen'], 'the tablet keeps its corner');
  const css = fs.readFileSync(PAGE, 'utf8');
  // « Pédale (test) »: fixed, 10 px from the right, ~110 px wide (viewport px): the icon's right edge at
  // 180 screen px clears it down to a scale of 0.66
  assert.ok(/\.test \{[^}]*position:fixed; top:8px; right:10px/.test(css), 'the test pedal where this check assumes it');
  assert.ok(/\.screen\.appareils \.alertes, \.screen\.appareils \.liste-alertes \{ right:180px; \}/.test(css));
  assert.ok(/\.screen\.appareils\.alertes-on > :first-child:not\(\.ecran-vert\) \{ padding-right:320px; \}/.test(css));
  sain(nav);
});

test('a correction says what to fix, never the parcel before it: no count gap in red, no camera count', async () => {
  const nav = navigateur();
  const e9 = "Jay a modifié la commande après l'emballage : Ajouter 4 g WHITE WIDOW V3";
  // what the station sent before its fix: the gap of the parcel validated before, its own packing's QRs
  const c = colis({correction: true, termine: true, e9, sav_lu: true, camera: {vus: [1], n: 1},
    compte: {fait: true, ecart: {compte: 4, attendu: 3}},
    lignes: [ligne('OLIVETTE AMNESIA', '6 g'), ligne('WHITE WIDOW V3', '4 g', {sav: 'ajout', imprimable: true})],
    coches: [true, false]});
  const f = await ouvrirEnLigne(nav, Object.assign(etat(c), {mode: 'correction'}));
  const {les} = ecranDe(f);
  const tete = () => les('bandeau')[0];
  assert.ok(tete().textContent.includes('1 produit(s) à valider') && tete().textContent.includes(e9), tete().textContent);
  assert.ok(!f.texte().includes('Compté 4') && !f.texte().includes('Caméra'));
  assert.ok(!tete().className.includes('rouge'));
  f.pousser(Object.assign(etat(Object.assign({}, c, {coches: [true, true]})), {mode: 'correction'}));   // his bag in, no photo yet
  await nav.avancer(100);
  assert.ok(tete().textContent.includes('Correction : prenez une nouvelle photo') && tete().textContent.includes(e9));
  assert.ok(!f.texte().includes('Compté 4') && !tete().className.includes('rouge'));
  // the open parcel's own gap is still said, in red
  f.pousser(etat(colis({compte: {fait: true, ecart: {compte: 4, attendu: 3}}, coches: [true]})));
  await nav.avancer(100);
  assert.ok(tete().textContent.includes('Compté 4, attendu 3') && tete().className.includes('rouge'));
  sain(nav);
});

test('the open list keeps its place on a redraw; a touch on the photo with the list open only closes it', async () => {
  const nav = navigateur();
  const scan = (a) => Object.assign(etat(null), {bandes: huit, chargement: {erreur: null, a}});
  const f = await ouvrirEnLigne(nav, scan('14:04'));
  const {les, clic} = ecranDe(f);
  clic(les('alertes')[0]);
  await nav.avancer(100);
  const liste = les('liste-alertes')[0];
  liste.scrollTop = 400;   // down to the 7th line
  f.pousser(scan('14:05'));   // the sheet read again: a redraw
  await nav.avancer(100);
  assert.notStrictEqual(les('liste-alertes')[0], liste, 'redrawn');
  assert.strictEqual(les('liste-alertes')[0].scrollTop, 400, 'where he scrolled');
  clic(les('alertes')[0]);   // closed, opened again: from the top
  await nav.avancer(100);
  clic(les('alertes')[0]);
  await nav.avancer(100);
  assert.strictEqual(les('liste-alertes')[0].scrollTop, 0);
  // a parcel with its photo, the list open: a touch on the photo closes the list, nothing else
  f.pousser(Object.assign(etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', photo_hd: '/photos/1.jpg'}))),
    {bandes: huit.slice(0, 2)}));
  await nav.avancer(100);
  clic(les('alertes')[0]);
  await nav.avancer(100);
  assert.strictEqual(les('liste-alertes').length, 1);
  clic(les('photo')[0].enfants[0]);   // its picture
  await nav.avancer(100);
  assert.strictEqual(les('liste-alertes').length, 0, 'the list closed');
  assert.deepStrictEqual(f.zooms, [], 'and the photo did not open');
  clic(les('photo')[0].enfants[0]);
  assert.deepStrictEqual(f.zooms, ['/photos/1.apercu.jpg'], 'the list closed, the photo opens');
  sain(nav);
});

// -- a parcel photographed and not validated is never dropped (2026-10-12) -------------------------
// 458910 and 458922: ticked, counted, both pedal photos, then another bin and « Oui, bac X »: no
// « Valider la photo », so nothing reached Drive nor Catherine
const PHOTOGRAPHIE = colis(Object.assign({}, PRET, {e1: '458910', e4: 'C13', e2: 'GLS',
  photo: '/photos/458910_1.apercu.jpg', photo_etiquette: '/photos/458910_1_etiquette.apercu.jpg'}));
const textes = (n) => n.enfants.map((b) => b.textContent.trim());
const corpsDe = (f) => JSON.parse(f.appels[f.appels.length - 1].opts.body);

test('photographed, not validated, another bin scanned: « PAS VALIDÉ » with three choices, never a plain « Oui »; « Ne part pas » asks its reason there', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, Object.assign(etat(PHOTOGRAPHIE), {bascule: 'A22', avertir: {vers: 'A22', valider: true}}));
  const {les, clic} = ecranDe(f);
  const id = (x) => f.el('#screen').tous((n) => n.id === x)[0];
  const tete = les('bandeau')[0];
  assert.ok(tete.className.includes('rouge') && tete.textContent.includes('PAS VALIDÉ : Catherine ne le recevra pas'));
  assert.ok(tete.textContent.includes('Colis 458910 (bac C13) : photo prise'), tete.textContent);
  assert.ok(!id('b-bascule-oui') && !f.texte().includes('Oui, bac'), 'no « Oui, bac A22 » that leaves it as it is');
  assert.deepStrictEqual(textes(les('trois')[0]), ['Continuer ce colis', 'Valider puis passer au bac A22', "Ne part pas aujourd'hui"]);
  assert.ok(les('trois')[0].enfants.every((b) => b.tagName === 'BUTTON' && b.className.split(' ').includes('btn')), 'big targets');
  clic(id('b-valider-passer'));
  await nav.avancer(100);
  // each with the parcel on screen (bench-states#6): the station refuses it once another is open
  assert.deepStrictEqual(corpsDe(f), {e1: '458910', oui: true, valider: true});
  assert.strictEqual(f.appels[f.appels.length - 1].url, '/poste/basculer');
  clic(id('b-continuer'));
  await nav.avancer(100);
  assert.deepStrictEqual(corpsDe(f), {e1: '458910', oui: false}, '« Continuer ce colis »: the question goes, the parcel stays');
  clic(id('b-nepart'));
  await nav.avancer(100);
  assert.ok(les('bandeau')[0].textContent.includes('PAS VALIDÉ'), 'still the question');
  assert.deepStrictEqual(textes(les('trois')[0]), ['Produit manquant', 'Autre', 'Parti à la main', 'Confirmer', 'Annuler']);
  assert.ok(id('b-confirmer').disabled, 'a reason first');
  clic(les('trois')[0].enfants[1]);
  await nav.avancer(100);
  clic(id('b-confirmer'));
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/nepart').map((a) => JSON.parse(a.opts.body)), [{e1: '458910', raison: 'Autre'}],
    'the same set-aside as the bar under the parcel');
  sain(nav);
});

test('« Retour au scan » on it asks the same; « Valider » only when the station would take it; no photo, the plain question as before', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, etat(PHOTOGRAPHIE));
  const {les, clic} = ecranDe(f);
  const id = (x) => f.el('#screen').tous((n) => n.id === x)[0];
  clic(id('b-retour'));
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/quitter').length, 1);
  clic(id('b-nepart'));   // the « Ne part pas » bar open under the parcel, then the question comes
  await nav.avancer(100);
  assert.ok(les('raisons').length === 1);
  f.pousser(Object.assign(etat(PHOTOGRAPHIE), {avertir: {vers: null, valider: true}}));
  await nav.avancer(100);
  assert.deepStrictEqual(textes(les('trois')[0]), ['Continuer ce colis', 'Valider la photo', "Ne part pas aujourd'hui"],
    'its own three choices, never the bar left open');
  clic(id('b-valider'));
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/valider').length, 1, '« Valider la photo », as the button under the list');
  f.pousser(Object.assign(etat(PHOTOGRAPHIE), {bascule: 'A22', avertir: {vers: 'A22', valider: false}}));   // the label still missing
  await nav.avancer(100);
  assert.deepStrictEqual(textes(les('trois')[0]), ['Continuer ce colis', "Ne part pas aujourd'hui"]);
  f.pousser(Object.assign(etat(colis({coches: [true]})), {bascule: 'A22'}));   // ticked, no photo: as before
  await nav.avancer(100);
  assert.ok(les('bandeau')[0].textContent.includes('Passer au bac A22 ?') && id('b-bascule-oui').textContent.includes('Oui, bac A22'));
  assert.strictEqual(les('trois').length, 0);
  sain(nav);
});

// T25 polish: a retake (validated once, its new photo not validated) asked with « Ne part pas aujourd'hui »,
// which the station ignores for a validated parcel, and « Catherine ne le recevra pas », when she has its
// first photo already
test('« PAS VALIDÉ » on a retake: no « Ne part pas », and Catherine keeps the first photo', async () => {
  const nav = navigateur();
  const REPRISE = colis(Object.assign({}, PRET, {e1: '458910', e4: 'C13', e2: 'GLS', termine: true,
    photo: '/photos/458910_2.apercu.jpg'}));
  const f = await ouvrirEnLigne(nav, Object.assign(etat(REPRISE), {bascule: 'A22', avertir: {vers: 'A22', valider: true}}));
  const {les, clic} = ecranDe(f);
  const id = (x) => f.el('#screen').tous((n) => n.id === x)[0];
  const tete = les('bandeau')[0];
  assert.ok(tete.className.includes('rouge'), 'still the red question');
  assert.ok(tete.textContent.includes('Nouvelle photo pas validée : Catherine garde la première'), tete.textContent);
  assert.ok(!tete.textContent.includes('ne le recevra pas'), 'she has its first photo');
  assert.deepStrictEqual(textes(les('trois')[0]), ['Continuer ce colis', 'Valider puis passer au bac A22']);
  assert.ok(!id('b-nepart'), 'no button that does nothing');
  f.pousser(Object.assign(etat(REPRISE), {avertir: {vers: null, valider: true}}));   // « Retour au scan »
  await nav.avancer(100);
  assert.deepStrictEqual(textes(les('trois')[0]), ['Continuer ce colis', 'Valider la photo']);
  clic(id('b-valider'));
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/valider').length, 1);
  sain(nav);
});

test('the parcels not validated: « ⚠ 2 pas validés » by the counter, the list on a touch, and on the scan screen', async () => {
  const nav = navigateur();
  const oublies = [{e1: '458910', e4: 'C13', e2: 'GLS', client: 'Marie Curie', prise: '14:12'},
                   {e1: '458922', e4: 'C25', e2: 'GLS', client: '', prise: '14:29'}];
  const f = await ouvrirEnLigne(nav, Object.assign(etat(colis()), {oublies}));
  const {les, clic} = ecranDe(f);
  const puce = () => les('oublies-n')[0];
  assert.ok(puce() && puce().tagName === 'BUTTON' && puce().parent.className === 'liens', 'under the day\'s count');
  assert.ok(puce().className.split(' ').includes('rouge'));
  assert.ok(puce().textContent.includes('⚠ 2 pas validés'));
  assert.strictEqual(les('liste-oublies').length, 0, 'the list waits for a touch');
  clic(puce());
  await nav.avancer(100);
  const lignes = les('liste-oublies')[0].tous((n) => n.className === 'a-corriger');
  assert.ok(lignes[0].textContent.startsWith('C13 · Marie Curie · 458910 · GLS') && lignes[0].textContent.includes('Photo prise à 14:12'));
  assert.ok(lignes[1].textContent.startsWith('C25 · 458922 · GLS'));
  assert.ok(les('liste-oublies')[0].textContent.includes('Scannez le bac'), 'what to do');
  clic(lignes[0]);   // a touch on the list keeps it open
  await nav.avancer(100);
  assert.strictEqual(les('liste-oublies').length, 1);
  clic(les('case')[0]);   // a touch beside it only closes it
  await nav.avancer(100);
  assert.strictEqual(les('liste-oublies').length, 0);
  assert.strictEqual(f.appelsVers('/poste/coche/').length, 0);
  f.pousser(Object.assign(etat(null), {oublies}));   // between two parcels: the list is the page
  await nav.avancer(100);
  const scan = les('oublies-scan')[0];
  assert.ok(scan && scan.parent.className === 'corps' && scan.textContent.includes('458922'));
  f.pousser(Object.assign(etat(null), {oublies: oublies.slice(1)}));
  await nav.avancer(100);
  assert.ok(puce().textContent.includes('⚠ 1 pas validé') && !puce().textContent.includes('validés'));
  f.pousser(etat(null));
  await nav.avancer(100);
  assert.ok(!puce() && les('oublies-scan').length === 0, 'none left: nothing said');
  sain(nav);
});

// T25 polish: a later paste gave the bin to another order, and its scan opens that one: « Scannez le bac »
// sent the packer to the wrong parcel. That line says to type the order number instead
test('a bin taken by a later paste: its line says « tapez le numéro de commande », never « Scannez le bac »', async () => {
  const nav = navigateur();
  const oublies = [{e1: '458910', e4: 'C13', e2: 'GLS', client: 'Marie Curie', prise: '14:12', bac_pris: true},
                   {e1: '458922', e4: 'C25', e2: 'GLS', client: '', prise: '14:29', bac_pris: false}];
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {oublies}));
  const {les} = ecranDe(f);
  const liste = les('oublies-scan')[0];
  const lignes = liste.tous((n) => n.className === 'a-corriger');
  assert.ok(!liste.textContent.includes('Scannez le bac'), 'no blanket « Scannez le bac »: ' + liste.textContent);
  assert.ok(lignes[0].textContent.includes('tapez le numéro de commande 458910'), lignes[0].textContent);
  assert.ok(!lignes[0].textContent.includes('scannez le bac'), 'its bin opens another order');
  assert.ok(lignes[1].textContent.includes('scannez le bac C25'), lignes[1].textContent);
  f.pousser(Object.assign(etat(null), {oublies: oublies.slice(0, 1)}));
  await nav.avancer(100);
  assert.ok(les('oublies-scan')[0].textContent.includes('tapez le numéro de commande 458910'));
  assert.ok(!les('oublies-scan')[0].textContent.includes('Scannez le bac'));
  sain(nav);
});

test('the shop\'s note not read yet: a quiet word in the footer, never on a bench with no shop', async () => {
  for (const [lu, dit] of [[false, true], [true, false], [null, false]]) {
    const nav = navigateur();
    const f = await ouvrirEnLigne(nav, etat(colis({sav_lu: lu})));
    assert.strictEqual(f.texte().includes('Note SAV non vérifiée sur le site'), dit, 'sav_lu ' + lu);
    sain(nav);
  }
});

// 2026-10-12, Michal: « Fin de journée » after the last parcel tells Catherine no more parcels come today
test('« Fin de journée »: what is not done is asked about first, « Oui » closes, « Rouvrir » reopens; never with a parcel open', async () => {
  const nav = navigateur();
  const f = nav.ouvrir({});
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(100);
  const ecran = f.el('#screen'), un = (id) => ecran.tous((n) => n.id === id)[0];
  const clic = (id) => ecran.ecouteurs.click.forEach((h) => h({target: un(id)}));
  const corps = (i) => JSON.parse(f.appelsVers('/poste/fin_journee')[i].opts.body);
  assert.ok(un('b-fin'), 'between two parcels the button is there');
  f.routes['/poste/fin_journee'] = (a) => ({status: 200, body: JSON.parse(a.opts.body).forcer
    ? Object.assign(etat(null), {fin_journee: '15:12'})
    : Object.assign(etat(null), {fin_refus: {restes: [{e1: '458801', e4: 'B12'}], corriger: [{e1: '458790', e4: 'B07'}],
                                             jay: [{e1: '458600', e4: 'B11'}]}})});
  clic('b-fin');
  await nav.avancer(100);
  assert.deepStrictEqual(corps(0), {forcer: false});
  assert.ok(/Fin de journée \?/.test(f.texte()), 'asked');
  assert.ok(/1 commande\(s\) pas validée\(s\) : B12 \(458801\)/.test(f.texte()), 'the orders not validated, by bin');
  assert.ok(/1 colis renvoyé\(s\) par Catherine pas corrigé\(s\) : B07 \(458790\)/.test(f.texte()), 'her red bands');
  assert.ok(/1 colis modifié\(s\) par Jay après l'emballage : B11 \(458600\)/.test(f.texte()), 'and Jay\'s');
  f.pousser(etat(null));   // a push meanwhile: the question stays
  await nav.avancer(100);
  assert.ok(un('b-fin-oui') && un('b-fin-non') && !un('b-fin'), 'the question, no footer button under it');
  clic('b-fin-non');
  assert.ok(!un('b-fin-oui') && un('b-fin'), '« Non » goes back, nothing sent');
  assert.strictEqual(f.appelsVers('/poste/fin_journee').length, 1);
  clic('b-fin');
  await nav.avancer(100);
  clic('b-fin-oui');
  await nav.avancer(100);
  assert.deepStrictEqual(corps(2), {forcer: true});
  assert.ok(/Journée terminée à 15:12/.test(f.texte()) && /Catherine est prévenue/.test(f.texte()), 'closed: said');
  clic('b-rouvrir');
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/rouvrir').length, 1, '« Rouvrir la journée »');
  const orange = () => ecran.tous((n) => n.className === 'bandeau orange').length === 1;
  assert.ok(/Journée rouverte : touchez « Fin de journée » après le dernier colis/.test(f.texte()) && orange(),
    'said, as an answer (never in red)');
  // closed again, then a late parcel validated: the day reopened by itself is said over the green screen
  f.pousser(Object.assign(etat(null), {fin_journee: '15:20'}));
  await nav.avancer(6000);
  assert.ok(!/Journée rouverte/.test(f.texte()) && /Journée terminée à 15:20/.test(f.texte()));
  f.pousser(Object.assign(etat(colis()), {mode: 'vert'}));
  await nav.avancer(100);
  assert.ok(/Journée rouverte/.test(f.texte()) && orange() && ecran.tous((n) => n.className === 'ecran-vert').length === 1);
  f.pousser(etat(colis()));
  await nav.avancer(100);
  assert.ok(!un('b-fin') && !un('b-rouvrir'), 'a parcel open: no day button');
  sain(nav);
});

// plan item 14: 9 Oct, Catherine's link was down all morning and nobody at the bench knew
test('Catherine silent 10 min with parcels waiting: one slim line between parcels, the footer while one is open', async () => {
  const nav = navigateur();
  const avec = (e, c) => Object.assign(e, {catherine: c});
  const f = nav.ouvrir({etat: avec(etat(null), {depuis: 25, attente: 3})});
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(100);
  const ecran = f.el('#screen'), les = (cls) => ecran.tous((n) => n.className.split(' ').includes(cls));
  assert.strictEqual(les('veille').length, 1);
  assert.ok(/Catherine ne contrôle plus depuis 25 min · 3 colis en attente/.test(les('veille')[0].textContent));
  f.pousser(avec(etat(null), {depuis: 75, attente: 3}));
  await nav.avancer(100);
  assert.ok(/depuis 1 h 15 /.test(les('veille')[0].textContent));
  f.pousser(avec(etat(null), {depuis: null, attente: 1}));
  await nav.avancer(100);
  assert.ok(/n'a pas ouvert sa page depuis le démarrage du poste/.test(les('veille')[0].textContent));
  // Catherine's errors on the icon, top right over the top line: the slim line goes under that line,
  // so the icon never sits on it
  f.pousser(Object.assign(avec(etat(null), {depuis: 25, attente: 3}),
    {bandes: [{e1: '458620', e4: 'B31', client: 'Anthony LE GOFF', e9: 'Missing 1g WeNeed'}]}));
  await nav.avancer(100);
  assert.deepStrictEqual(ecran.enfants.slice(0, 2).map((n) => n.className), ['bandeau blanc', 'veille']);
  assert.ok(les('alertes').length === 1 && ecran.className.split(' ').includes('alertes-on'));
  f.pousser(avec(etat(colis()), {depuis: 25, attente: 3}));
  await nav.avancer(100);
  assert.strictEqual(les('veille').length, 0, 'a parcel open: nothing above the list');
  assert.ok(/Catherine ne contrôle plus depuis 25 min/.test(les('alerte')[0].textContent), 'the footer says it instead');
  const liste = les('liste')[0];
  f.pousser(avec(etat(colis()), {depuis: 26, attente: 3}));   // a minute later
  await nav.avancer(100);
  assert.strictEqual(les('liste')[0], liste, 'its minutes never redraw the list under a finger');
  // the shop's note of the open parcel not read: that word first, it is about this parcel
  f.pousser(avec(etat(colis({sav_lu: false})), {depuis: 27, attente: 3}));
  await nav.avancer(100);
  assert.ok(/Note SAV non vérifiée sur le site/.test(les('alerte')[0].textContent) && !/Catherine/.test(f.texte()));
  f.pousser(etat(null));
  await nav.avancer(100);
  assert.strictEqual(les('veille').length + les('alerte').length, 0, 'gone once her page asks again');
  sain(nav);
});

// 16 Oct: her link died one night and only she knew; it is now asked from the internet (api._veiller_lien)
test('Catherine\'s link dead seen from outside: said before her silence, between parcels and in the footer', async () => {
  const nav = navigateur();
  const avec = (e, c, l) => Object.assign(e, {catherine: c, lien: l});
  const f = nav.ouvrir({etat: avec(etat(null), {depuis: 25, attente: 3}, {depuis: '04:12'})});
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(100);
  const ecran = f.el('#screen'), les = (cls) => ecran.tous((n) => n.className.split(' ').includes(cls));
  assert.strictEqual(les('veille').length, 1);
  assert.strictEqual(les('veille')[0].textContent, 'Le lien de Catherine est coupé depuis 04:12', 'the cause, not her silence');
  f.pousser(avec(etat(colis()), {depuis: 25, attente: 3}, {depuis: '04:12'}));
  await nav.avancer(100);
  assert.strictEqual(les('veille').length, 0, 'a parcel open: nothing above the list');
  assert.ok(/Le lien de Catherine est coupé depuis 04:12/.test(les('alerte')[0].textContent));
  f.pousser(avec(etat(null), null, {depuis: '04:12'}));   // nothing waiting for her: still said
  await nav.avancer(100);
  assert.strictEqual(les('veille')[0].textContent, 'Le lien de Catherine est coupé depuis 04:12');
  f.pousser(avec(etat(null), {depuis: 25, attente: 3}, null));   // back: her silence again, as before
  await nav.avancer(100);
  assert.ok(/Catherine ne contrôle plus depuis 25 min/.test(les('veille')[0].textContent));
  sain(nav);
});

// -- the dispatch hold and the counter's gap (2026-10-12, KX4 and M24) -----------------------
const GARDER = [
  {transporteur: 'Colissimo', colis: [{e1: '458757', e4: 'B34', e2: 'Colissimo', client: 'Paul Martin',
                                       raisons: ['pas encore contrôlé par Catherine']}]},
  {transporteur: '?', colis: [{e1: '458700', e4: 'A12', e2: '?', client: '', raisons: ['transporteur inconnu']}]}];
const COMPTEUR = {fait: 20, total: 23, controle: 17, transporteurs: {Colissimo: {fait: 19, total: 19, controle: 18},
  Chronopost: {fait: 1, total: 3, controle: 0}, GLS: {fait: 0, total: 1, controle: 0}}};

test('the footer: each sack\'s packed over « contrôlés N », « À garder » red while a parcel must stay out', async () => {
  const nav = navigateur();
  const e = Object.assign(etat(null), {compteur: COMPTEUR, garder: GARDER});
  const f = await ouvrirEnLigne(nav, e);
  const {les} = ecranDe(f);
  const cases = les('pied-c');
  assert.strictEqual(cases.length, 4, 'the day, then one box per sack');
  assert.ok(cases[0].textContent.includes("Aujourd'hui : 20 / 23 colis"));
  assert.ok(cases[1].textContent.includes('Colissimo 19/19') && cases[1].textContent.includes('contrôlés 18'),
    'a full sack with one parcel not checked shows it');
  assert.ok(cases[2].textContent.includes('Chronopost 1/3') && cases[2].textContent.includes('contrôlés 0'));
  const [garder, ...autres] = les('lien');
  assert.ok(garder.textContent.includes('À garder : 2') && garder.className.split(' ').includes('rouge'));
  assert.strictEqual(autres.length, 0, 'the gap has no count of its own: the day\'s count is its button');
  assert.ok(!f.texte().includes('Pas validés'), 'one « pas validés » in the footer at most: the red one of the photos');
  const jour = les('jour')[0];
  assert.ok(jour.tagName === 'BUTTON' && jour.parent === cases[0] && jour.textContent.startsWith("Aujourd'hui : 20 / 23 colis"));
  f.pousser(Object.assign({}, e, {garder: []}));
  await nav.avancer(100);
  assert.ok(les('lien')[0].textContent.includes('À garder : 0') && !les('lien')[0].className.includes('rouge'));
  sain(nav);
});

// Saturday's parcels still listed on Monday (Michal, 2026-10-26): Catherine sick, two never answered, one sent back
const SAMEDI = [{transporteur: 'Colissimo', colis: [
  {e1: '459881', e4: 'B35', e2: 'Colissimo', client: 'Massimo Albini', raisons: ['Erreur de Catherine : buyer name not visible'],
   jour: '2026-10-24', attente: false, corriger: true},
  {e1: '459870', e4: 'B20', e2: 'Colissimo', client: '', raisons: ['pas encore contrôlé par Catherine'],
   jour: '2026-10-24', attente: true, corriger: false},
  {e1: '459990', e4: 'C02', e2: 'Colissimo', client: '', raisons: ['pas encore contrôlé par Catherine'],
   jour: '2026-10-26', attente: true, corriger: false}]},
  {transporteur: 'Chronopost', colis: [{e1: '459871', e4: 'B21', e2: 'Chronopost', client: '', raisons: ['pas encore contrôlé par Catherine'],
                                        jour: '2026-10-24', attente: true, corriger: false}]}];

test('« À garder »: one « Marquer contrôlés » per day Catherine did not check, « Oui / Non » first (Michal, 2026-10-26)', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {garder: SAMEDI}));
  const {les, clic} = ecranDe(f);
  clic(les('lien')[0]);
  await nav.avancer(100);
  assert.deepStrictEqual(les('marquer').map((b) => b.dataset.jour), ['2026-10-24', '2026-10-26'], 'one per day, oldest first');
  assert.ok(f.texte().includes('2 colis du 24/10 pas contrôlés par Catherine'), 'her error is not counted');
  clic(les('marquer')[0]);                          // asks, sends nothing
  await nav.avancer(100);
  assert.ok(f.texte().includes('Marquer les 2 colis du 24/10 comme contrôlés ?'));
  assert.strictEqual(f.appelsVers('/poste/controler-jour').length, 0);
  clic(les('non')[0]);
  await nav.avancer(100);
  assert.strictEqual(les('marquer').length, 2, '« Non »: the button is back');
  clic(les('marquer')[0]);
  await nav.avancer(100);
  clic(les('oui')[0]);
  await nav.avancer(100);
  // the parcels the question counted, never one validated since (review 2026-10-27)
  assert.deepStrictEqual(envoyes(f, '/poste/controler-jour'), [{jour: '2026-10-24', e1s: ['459870', '459871']}]);
  assert.strictEqual(les('panneau').length, 1, 'the list stays open');
  sain(nav);
});

test('« À garder »: an error opens its order on a touch, between two parcels only (Michal, 2026-10-26)', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {garder: SAMEDI}));
  const {les, clic} = ecranDe(f);
  clic(les('lien')[0]);
  await nav.avancer(100);
  const erreur = les('col').find((n) => n.textContent.startsWith('B35'));
  assert.ok(erreur.className.includes('touchable') && erreur.textContent.includes('Ouvrir ›'));
  clic(les('col').find((n) => n.textContent.startsWith('B20')));   // not an error: nothing
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/corriger/').length, 0);
  clic(les('ouvrir')[0]);                           // « Ouvrir › » or anywhere on its line
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/corriger/').map((a) => a.url), ['/poste/corriger/459881']);
  f.pousser(Object.assign(etat(colis()), {garder: SAMEDI}));   // a parcel open: the list only reads
  await nav.avancer(100);
  clic(les('lien')[0]);
  await nav.avancer(100);
  assert.strictEqual(les('ouvrir').length, 0);
  sain(nav);
});

test('« À garder » opens its list from the footer on any screen: by sack, bin · customer · order, then why', async () => {
  const nav = navigateur();
  const bandes = [{e1: '458620', e4: 'B31', client: 'Anthony LE GOFF', e9: 'Missing 1g WeNeed'}];
  const vert = Object.assign(etat(colis({termine: true})), {mode: 'vert', garder: GARDER, bandes});
  const f = await ouvrirEnLigne(nav, vert);
  const {les, clic} = ecranDe(f);
  assert.strictEqual(les('panneau').length, 0, 'closed until touched');
  clic(les('lien')[0]);
  await nav.avancer(100);
  assert.ok(les('panneau')[0].className.includes('garder') && f.texte().includes('À garder hors du sac au passage du transporteur'));
  assert.deepStrictEqual(les('sac').map((n) => n.textContent.trim()), ['Colissimo · 1', '? (transporteur inconnu) · 1']);
  const lignes = les('col');
  assert.ok(lignes[0].textContent.startsWith('B34 · Paul Martin · 458757') && lignes[0].textContent.includes('pas encore contrôlé par Catherine'));
  assert.ok(lignes[1].textContent.startsWith('A12 · 458700') && lignes[1].textContent.includes('transporteur inconnu'));
  clic(lignes[0]);                                 // a touch in the list keeps it, and does nothing
  await nav.avancer(100);
  assert.strictEqual(les('panneau').length, 1);
  assert.strictEqual(f.appels.filter((a) => a.opts.method === 'POST').length, 0, 'reading only');
  clic(les('ecran-vert')[0]);                      // beside it: it closes
  await nav.avancer(100);
  assert.strictEqual(les('panneau').length, 0);
  clic(les('alertes')[0]);                         // Catherine's icon list open: « À garder » takes its place
  await nav.avancer(100);
  clic(les('lien')[0]);
  await nav.avancer(100);
  assert.strictEqual(les('panneau').length, 1);
  assert.strictEqual(les('liste-alertes').length, 0, 'one list open at a time');
  clic(les('alertes')[0]);                         // the icon, the list open: only closes it
  await nav.avancer(100);
  assert.strictEqual(les('panneau').length + les('liste-alertes').length, 0);
  clic(les('lien')[0]);
  await nav.avancer(100);
  f.pousser(Object.assign(etat(colis()), {garder: GARDER}));   // a scan opened a parcel: never under the list
  await nav.avancer(100);
  assert.strictEqual(les('panneau').length, 0);
  f.pousser(Object.assign(etat(null), {garder: []}));
  await nav.avancer(100);
  clic(les('lien')[0]);
  await nav.avancer(100);
  assert.ok(les('panneau')[0].textContent.includes('Rien à garder : tous les colis emballés aujourd\'hui sont contrôlés'));
  sain(nav);
});

test('the day\'s count asks the station for its gap when touched, says how far each order got, again when the count moves', async () => {
  const nav = navigateur();
  const compteur = {fait: 98, total: 101, controle: 98, transporteurs: {}};
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {compteur}));
  const {les, clic} = ecranDe(f);
  assert.strictEqual(f.appelsVers('/poste/pas-valides').length, 0, 'not in every push, not asked before a touch');
  f.routes['/poste/pas-valides'] = () => ({status: 200, body: {total: 3, transporteurs: [
    {transporteur: 'GLS', colis: [{e1: '458883', e4: 'B47', e2: 'GLS', client: '', etape: 'pas commencé'},
                                  {e1: '458910', e4: 'C13', e2: 'GLS', client: 'Jean Petit', etape: 'photo prise, pas validée'}]},
    {transporteur: '?', colis: [{e1: '458922', e4: 'C25', e2: 'Point retrait', client: '', etape: 'pas commencé'}]}]}});
  clic(les('jour')[0]);
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/pas-valides').length, 1);
  assert.ok(f.texte().includes('Pas comptés dans « Aujourd\'hui » : où en est chaque commande'));
  assert.deepStrictEqual(les('sac').map((n) => n.textContent.trim()), ['GLS · 2', '? (transporteur inconnu) · 1']);
  const lignes = les('col');
  assert.ok(lignes[1].textContent.startsWith('C13 · Jean Petit · 458910') && lignes[1].textContent.includes('photo prise, pas validée'));
  assert.ok(lignes[2].textContent.includes('pas commencé (Point retrait)'), 'an unknown carrier says its title');
  f.pousser(Object.assign(etat(null), {compteur, journal: {attente: 2, erreur: null}}));   // the count unchanged
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/pas-valides').length, 1, 'not asked again for nothing');
  f.pousser(Object.assign(etat(null), {compteur: Object.assign({}, compteur, {fait: 99})}));   // C13 validated
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/pas-valides').length, 2, 'the count moved: asked again');
  f.routes['/poste/pas-valides'] = () => ({status: 500, body: {}});
  clic(les('jour')[0]);                            // closes
  await nav.avancer(100);
  clic(les('jour')[0]);                            // opens again: asked again, and the station fails
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/pas-valides').length, 3);
  assert.ok(les('panneau')[0].textContent.includes('Liste indisponible : réessayez'));
  sain(nav);
});

test('the footer\'s lists have a tab per carrier, « Tous » first (Saad, 2026-11-17: "filter tabs by every company")', async () => {
  const nav = navigateur();
  const compteur = {fait: 98, total: 101, controle: 98, transporteurs: {}};
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {compteur}));
  const {les, clic} = ecranDe(f);
  f.routes['/poste/pas-valides'] = () => ({status: 200, body: {total: 3, transporteurs: [
    {transporteur: 'GLS', colis: [{e1: '458883', e4: 'B47', e2: 'GLS', client: '', etape: 'pas commencé'},
                                  {e1: '458910', e4: 'C13', e2: 'GLS', client: '', etape: 'pas commencé'}]},
    {transporteur: '?', colis: [{e1: '458922', e4: 'C25', e2: 'Point retrait', client: '', etape: 'pas commencé'}]}]}});
  clic(les('jour')[0]);
  await nav.avancer(100);
  const onglets = () => les('onglet').map((n) => n.textContent + (n.className.includes(' on') ? ' *' : ''));
  assert.deepStrictEqual(onglets(), ['Tous · 3 *', 'GLS · 2', 'Inconnu · 1']);
  clic(les('onglet')[1]);                          // GLS only, the list stays open
  await nav.avancer(100);
  assert.deepStrictEqual(onglets(), ['Tous · 3', 'GLS · 2 *', 'Inconnu · 1']);
  assert.deepStrictEqual(les('sac').map((n) => n.textContent.trim()), ['GLS · 2']);
  assert.strictEqual(les('col').length, 2);
  clic(les('onglet')[0]);                          // « Tous » again
  await nav.avancer(100);
  assert.strictEqual(les('sac').length, 2);
  clic(les('onglet')[2]);
  await nav.avancer(100);
  clic(les('jour')[0]);                            // closed and opened again: « Tous »
  await nav.avancer(100);
  clic(les('jour')[0]);
  await nav.avancer(100);
  assert.deepStrictEqual(onglets(), ['Tous · 3 *', 'GLS · 2', 'Inconnu · 1']);
  assert.strictEqual(f.appels.filter((a) => a.opts.method === 'POST').length, 0, 'reading only');
  sain(nav);
});

test('one list open at a time: the red « pas validés », « À garder » and the day\'s gap close each other', async () => {
  const nav = navigateur();
  const oublies = [{e1: '458910', e4: 'C13', e2: 'GLS', client: 'Marie Curie', prise: '14:12'}];
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {compteur: COMPTEUR, garder: GARDER, oublies}));
  const {les, clic} = ecranDe(f);
  f.routes['/poste/pas-valides'] = () => ({status: 200, body: {total: 0, transporteurs: []}});
  const ouvertes = () => ({panneau: les('panneau').length, oublies: les('liste-oublies').length});
  clic(les('oublies-n')[0]);
  await nav.avancer(100);
  assert.deepStrictEqual(ouvertes(), {panneau: 0, oublies: 1});
  clic(les('lien')[0]);                            // « À garder » over the oublies list: it takes its place
  await nav.avancer(100);
  assert.deepStrictEqual(ouvertes(), {panneau: 1, oublies: 0}, 'the two open on the same spot: never both');
  clic(les('oublies-n')[0]);                       // a touch beside the open list only closes it
  await nav.avancer(100);
  assert.deepStrictEqual(ouvertes(), {panneau: 0, oublies: 0});
  clic(les('oublies-n')[0]);
  await nav.avancer(100);
  clic(les('jour')[0]);                            // the day's count: its gap takes the oublies list's place
  await nav.avancer(100);
  assert.deepStrictEqual(ouvertes(), {panneau: 1, oublies: 0});
  assert.ok(f.texte().includes('Tous les colis du jour sont validés'));
  sain(nav);
});

test('the footer at 1024 px: its counters leave the alert and « Fin de journée » their room', async () => {
  // what the footer holds side by side: the day's box, three sacks, the alert, the end of the day's button
  // (setup1/catherine). The red « pas validés » rides under the day's count, never a box of its own
  const nav = navigateur();
  const oublies = [{e1: '458910', e4: 'C13', e2: 'GLS', client: '', prise: '14:12'}];
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {compteur: COMPTEUR, garder: GARDER, oublies,
    chargement: {erreur: 'Le PC n\'a pas internet'}}));
  const {les} = ecranDe(f);
  const pied = les('footer')[0];
  assert.deepStrictEqual(pied.enfants.map((n) => n.className),
    ['pied-c', 'pied-c transp', 'pied-c transp', 'pied-c transp', 'alerte', 'btn petit fin']);
  assert.ok(les('alerte')[0].textContent.includes('Feuille : Le PC'));
  const css = fs.readFileSync(PAGE, 'utf8');
  assert.ok(/\.footer \{[^}]*gap:20px/.test(css), 'gaps of 20 px, not 28');
  assert.ok(/\.footer \.alerte \{[^}]*min-width:5em/.test(css), '« hors ligne » always whole');
  assert.ok(/\.footer \.pied-c\.transp \{[^}]*min-width:0[^}]*font-size:18px/.test(css), 'a sack gives way before the alert');
  sain(nav);
});

// -- second verification round, 2026-10-12 ----------------------------------------------------------
// bench-states#6: two tablets on one bench, a tap from a screen the other had moved on landed on the next
// parcel (459101 validated « puis passer au bac A22 », then 459102 set aside by a « Ne part pas » meant for it)
test('every action on the open parcel names it: a tick, the count, « Valider », the sticker, « Ne part pas », « Passer au bac X ? »', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, etat(colis(JAY)));
  const {les, clic} = ecranDe(f);
  const id = (x) => f.el('#screen').tous((n) => n.id === x)[0];
  const corps = (p) => f.appelsVers(p).map((a) => JSON.parse(a.opts.body));
  clic(les('case')[3]);
  await nav.avancer(100);
  assert.deepStrictEqual(corps('/poste/coche/'), [{e1: '453615'}]);
  clic(les('imprimer')[0]);
  await nav.avancer(100);
  assert.deepStrictEqual(corps('/poste/sav/etiquette/'), [{e1: '453615'}]);
  clic(id('b-nepart'));
  await nav.avancer(100);
  clic(les('raisons')[0].tous((n) => n.dataset.raison === 'Autre')[0]);
  await nav.avancer(100);
  clic(id('b-confirmer'));
  await nav.avancer(100);
  assert.deepStrictEqual(corps('/poste/nepart'), [{e1: '453615', raison: 'Autre'}]);
  f.pousser(etat(colis({e1: '453616', coches: [true]})));   // another parcel on screen: the count names it
  await nav.avancer(100);
  clic(les('grille-compte')[0].enfants[0]);
  await nav.avancer(100);
  assert.deepStrictEqual(corps('/poste/compte/'), [{e1: '453616'}]);
  f.pousser(etat(colis(Object.assign({e1: '453616'}, PRET, {photo: '/photos/1.apercu.jpg'}))));
  await nav.avancer(100);
  clic(id('b-valider'));
  await nav.avancer(100);
  assert.deepStrictEqual(corps('/poste/valider'), [{e1: '453616'}]);
  f.pousser(Object.assign(etat(colis({e1: '453616', coches: [true]})), {bascule: 'B24'}));
  await nav.avancer(100);
  clic(id('b-bascule-oui'));
  await nav.avancer(100);
  assert.deepStrictEqual(corps('/poste/basculer'), [{e1: '453616', oui: true}]);
  // the station refuses a stale one and says so: the answer is drawn as any other
  f.routes['/poste/coche/'] = () => ({status: 200, body: Object.assign(etat(colis({e1: '453617'})),
    {flash: {texte: "Le colis 453616 n'est plus ouvert : rien n'est fait, regardez l'écran", ms: 3000, info: false}})});
  f.pousser(etat(colis({e1: '453616'})));
  await nav.avancer(100);
  clic(les('case')[0]);
  await nav.avancer(100);
  assert.ok(f.texte().includes("Le colis 453616 n'est plus ouvert") && f.texte().includes('453617'));
  sain(nav);
});

// bench-states#10: 458422 holds 34 bags; with 1 to 20 only, both tries were wrong and the photo came with a red gap
test('« Nombre de produit ? » beyond 20: « 21 et plus › » shows 21 to 40, « ‹ 1 à 20 » goes back, another order starts at 1', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, etat(colis({coches: [true]})));
  const {les, clic} = ecranDe(f);
  const id = (x) => f.el('#screen').tous((n) => n.id === x)[0];
  const nombres = () => les('grille-compte')[0].enfants.map((b) => b.textContent.trim());
  const de = (a) => Array.from({length: 20}, (_, i) => String(a + i));
  assert.deepStrictEqual(nombres(), de(1));
  assert.ok(!id('b-moins') && id('b-plus').textContent.includes('21 et plus'));
  clic(id('b-plus'));
  await nav.avancer(100);
  assert.deepStrictEqual(nombres(), de(21));
  assert.ok(id('b-moins').textContent.includes('1 à 20') && id('b-plus').textContent.includes('41 et plus'));
  assert.ok(id('b-revoir'), 'the way back to the list stays');
  clic(les('grille-compte')[0].enfants[4]);
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/compte/').map((a) => a.url), ['/poste/compte/25']);
  assert.deepStrictEqual(nombres(), de(21), 'a wrong count asked again: still at 21');
  clic(id('b-moins'));
  await nav.avancer(100);
  assert.deepStrictEqual(nombres(), de(1));
  clic(id('b-plus'));
  await nav.avancer(100);
  f.pousser(etat(colis({e1: '453616', coches: [true]})));
  await nav.avancer(100);
  assert.deepStrictEqual(nombres(), de(1), 'another order: from 1 again');
  sain(nav);
});

// pages-js#3: a list left open sat over « PAS VALIDÉ »'s big buttons, and the first tap only closed it
test('« PAS VALIDÉ » or « Passer au bac X ? » arriving: an open list closes, the first tap on a choice is the choice', async () => {
  const oublies = [{e1: '458922', e4: 'C25', e2: 'GLS', client: '', prise: '14:29'}];
  const base = {bandes: huit.slice(0, 2), garder: GARDER, compteur: COMPTEUR, oublies};
  for (const liste of ['alertes', 'garder', 'oublies']) {
    for (const [question, choix] of [[{bascule: 'A22', avertir: {vers: 'A22', valider: true}}, 'b-valider-passer'],
                                     [{bascule: 'A22'}, 'b-bascule-oui']]) {
      const nav = navigateur();
      const avant = question.avertir ? PHOTOGRAPHIE : colis({coches: [true]});
      const f = await ouvrirEnLigne(nav, Object.assign(etat(avant), base));
      const {les, clic} = ecranDe(f);
      const id = (x) => f.el('#screen').tous((n) => n.id === x)[0];
      const ouvertes = () => les('liste-alertes').length + les('panneau').length + les('liste-oublies').length;
      clic(liste === 'alertes' ? les('alertes')[0] : liste === 'garder' ? les('lien')[0] : les('oublies-n')[0]);
      await nav.avancer(100);
      assert.strictEqual(ouvertes(), 1, liste + ' open');
      f.pousser(Object.assign(etat(avant), base, question));   // a bin scanned on the laptop
      await nav.avancer(100);
      assert.strictEqual(ouvertes(), 0, liste + ': closed under ' + choix);
      clic(id(choix));
      await nav.avancer(100);
      assert.strictEqual(f.appelsVers('/poste/basculer').length, 1, liste + ': the first tap on ' + choix + ' is the choice');
      sain(nav);
    }
  }
});

// -- 2026-10-13: the bench laptop free while packing, and Lukas's tablet layout ----------------
test('the pedal from any window: the station\'s « pedale » message takes the photo on the bench window only, and the press sends its times', async () => {
  const nav = navigateur();
  const banc = nav.ouvrir({appareils: true, etat: etat(colis(PRET))});
  const tab = nav.ouvrir({etat: etat(colis(PRET))});
  await nav.avancer(500);
  banc.sockets[0].ouvrir();
  tab.sockets[0].ouvrir();
  await nav.avancer(1000);
  banc.sockets[0].message({topic: 'pedale'});
  tab.sockets[0].message({topic: 'pedale'});
  await nav.avancer(2000);
  const envois = banc.appelsVers('/poste/pedale');
  assert.strictEqual(envois.length, 1, 'the bench window took and sent the photo');
  assert.ok(/[?&]ms=\d+-\d+(&|$)/.test(envois[0].url), 'with its times for station.log: ' + envois[0].url);
  assert.strictEqual(tab.appelsVers('/poste/pedale').length, 0, 'the tablet takes nothing');
  assert.ok(banc.sockets[0].envoyes.includes('banc'), 'the bench window names itself on its line: the pedal goes to it');
  assert.ok(!tab.sockets[0].envoyes.includes('banc'), 'the tablet never does');
  sain(nav);
});

test('the instruction sits under the products, right above a yellow « Valider la photo » (Lukas)', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, etat(colis(Object.assign({}, PRET, {photo: '/photos/453615_1.apercu.jpg',
                                                                         photo_hd: '/photos/453615_1.jpg'}))));
  const {les} = ecranDe(f);
  const [gauche] = les('gauche');
  const ordre = gauche.enfants.map((n) => n.className.split(/\s+/)[0]);
  assert.deepStrictEqual(ordre, ['defile', 'bandeau', 'btn'], 'list, then the instruction, then the button');
  assert.ok(gauche.enfants[1].textContent.includes('Vérifiez la photo, puis validez'));
  assert.ok(gauche.enfants[2].className.split(/\s+/).includes('jaune'), 'the button is yellow');
  assert.ok(les('defile')[0].enfants.some((n) => n.className === 'piste'), 'the list has its scroll bar');
  assert.strictEqual(les('bandeau').length, 1, 'no instruction left on top');
  sain(nav);
});

test('a box\'s own label is a heading with nothing to tick, and the red « Compté X, attendu Y » is a button that counts again (Lukas)', async () => {
  const nav = navigateur();
  const box = colis({lignes: [ligne('CALIFORNIA DREAM', '1 g'), Object.assign(ligne('BOX WENEED', '5 g'), {titre: true}),
                              ligne('WENEED | TARMAC', '1 g')],
                     coches: [true, true, true], compte: {fait: true, ecart: {compte: 9, attendu: 2}}});
  const f = await ouvrirEnLigne(nav, etat(box));
  const {les, clic} = ecranDe(f);
  const [titre] = les('titre');
  assert.ok(titre && titre.textContent.includes('BOX WENEED'), 'the box is shown');
  assert.ok(!titre.tous((n) => n.tagName === 'BUTTON').length, 'with nothing to touch');
  assert.strictEqual(les('case').length, 2, 'only its bags and the other bag have a box');
  const [gap] = les('bandeau');
  assert.ok(gap.tagName === 'BUTTON' && gap.id === 'b-recompter' && gap.textContent.includes('Compté 9, attendu 2'));
  clic(gap);
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/recompter').length, 1, 'touched: the station asks the count again');
  f.pousser(etat(Object.assign({}, box, {compte: {fait: true, ecart: null}})));
  await nav.avancer(100);
  assert.notStrictEqual(les('bandeau')[0].tagName, 'BUTTON', 'no gap: a plain instruction');
  sain(nav);
});

test('« Parti à la main » on a « pas validés » line: a first touch asks, the second records it (Saad, 2026-10-13)', async () => {
  const nav = navigateur();
  const oublies = [{e1: '458922', e4: 'C25', e2: 'GLS', client: 'Carmelo Di vincenzo', prise: '12/10 14:29', bac_pris: false}];
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {oublies}));
  const {les, clic} = ecranDe(f);
  const bouton = () => les('main')[0];
  assert.ok(bouton() && bouton().tagName === 'BUTTON' && bouton().textContent.includes('Parti à la main'), 'on the line');
  clic(bouton());
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/parti-a-la-main').length, 0, 'not on the first touch');
  assert.ok(bouton().textContent.includes('Confirmer'), 'it asks');
  await nav.avancer(5100);
  assert.ok(!bouton().textContent.includes('Confirmer'), 'not confirmed within 5 s: back to the plain button');
  clic(bouton());
  await nav.avancer(100);
  clic(bouton());
  await nav.avancer(100);
  const [a] = f.appelsVers('/poste/parti-a-la-main');
  assert.ok(a && JSON.parse(a.opts.body).e1 === '458922', 'the second touch records it for that order');
  sain(nav);
});

// -- 2026-10-14 (Lukas): a packed parcel's photos looked up on the tablet, bigger photos, its carrier label again --
const ENVOYEES = {photo: '/photos/458910_1.apercu.jpg', photo_hd: '/photos/458910_1.jpg',
  photo_etiquette: '/photos/458910_1_etiquette.apercu.jpg', photo_etiquette_hd: '/photos/458910_1_etiquette.jpg',
  etiquette_manque: false, etiquette_attendue: false, quand: 'à 11:35'};
const RELU = colis(Object.assign({}, PRET, {e1: '458910', e4: 'C13', correction: true, termine: true, envoyees: ENVOYEES}));

test('a packed parcel reopened: its validated photos to look at, zoomable, never « Valider la photo »; a new photo takes their place', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, Object.assign(etat(RELU), {mode: 'correction'}));
  const {les, clic} = ecranDe(f);
  const id = (x) => f.el('#screen').tous((n) => n.id === x)[0];
  const imgs = () => f.el('#screen').tous((n) => n.tagName === 'IMG').map((i) => i.src);
  const titre = () => f.el('#screen').tous((n) => n.tagName === 'H3')[0];
  assert.deepStrictEqual(imgs(), [ENVOYEES.photo, ENVOYEES.photo_etiquette], 'their light copies');
  assert.ok(titre().textContent.includes('Photos validées à 11:35') && titre().className === 'validees', titre().textContent);
  assert.ok(!id('b-valider'), 'no « Valider la photo » for them: a correction needs a new photo');
  assert.ok(les('bandeau')[0].textContent.includes('Correction : prenez une nouvelle photo'));
  assert.strictEqual(les('photo')[1].dataset.hd, ENVOYEES.photo_etiquette_hd, 'the original kept for the zoom');
  clic(les('photo')[1].enfants[0]);
  assert.deepStrictEqual(f.zooms, [ENVOYEES.photo_etiquette], 'opened full screen like any photo');
  const retour = id('b-retour');
  assert.ok(retour.className.split(' ').includes('moyen') && retour.parent.className === 'pied-actions',
    'the way out at a finger\'s size: ' + retour.className);
  assert.ok(!id('b-transp'), 'carrier labels off on this station: no reprint button');
  f.pousser(Object.assign(etat(Object.assign({}, RELU, {transporteur_actif: true})), {mode: 'correction'}));
  await nav.avancer(100);
  assert.ok(id('b-transp') && id('b-transp').parent === id('b-retour').parent, 'its carrier label too, on that row');
  clic(id('b-retour'));
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/quitter').length, 1);
  f.pousser(Object.assign(etat(Object.assign({}, RELU, {envoyees: null, photo: '/photos/458910_2.apercu.jpg',
                                                        photo_hd: '/photos/458910_2.jpg'})), {mode: 'correction'}));
  await nav.avancer(100);
  assert.deepStrictEqual(imgs(), ['/photos/458910_2.apercu.jpg'], 'the new photo alone');
  assert.ok(titre().textContent.includes('PHOTO COLIS') && !titre().textContent.includes('validée'));
  assert.ok(id('b-valider'), 'and its « Valider la photo »');
  sain(nav);
});

test('the photos take the column\'s height and width: the card grows, each picture whole, the two cameras one above the other', async () => {
  const css = fs.readFileSync(PAGE, 'utf8');
  const regle = (sel) => {
    const m = css.match(new RegExp('\\n\\s*' + sel.replace(/[.]/g, '\\.') + ' \\{([^}]*)\\}'));
    return m ? m[1] : '';
  };
  for (const sel of ['.carte', '.rang', '.photo']) {
    assert.ok(/flex:1;/.test(regle(sel)) && /min-height:0/.test(regle(sel)), sel + ' grows and may shrink: ' + regle(sel));
  }
  assert.ok(/flex-direction:column/.test(regle('.carte')) && /flex-direction:column/.test(regle('.rang')));
  assert.ok(!/height:160px|width:340px/.test(regle('.photo')), 'no fixed thumbnail size left');
  assert.ok(/object-fit:contain/.test(regle('.photo img')) && /inset:0/.test(regle('.photo img')), 'each picture whole');
  assert.ok(/min-height:0/.test(regle('.bas')) && /overflow:hidden/.test(regle('.bas')), 'the column never spills on the buttons');
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg',
                                                                         photo_etiquette: '/photos/1_etiquette.apercu.jpg'}))));
  const {les} = ecranDe(f);
  assert.strictEqual(les('rang')[0].enfants.filter((n) => n.className === 'photo').length, 2, 'both in the growing row');
  assert.deepStrictEqual(les('bas')[0].enfants.map((n) => n.className), ['carte', 'astuce'], 'the hint under the card');
  assert.strictEqual(les('gauche')[0].tous((n) => n.id === 'b-valider').length, 1, '« Valider » in the left column');
  sain(nav);
});

test('« Réimprimer l\'étiquette transporteur »: a first touch asks, the second reprints that order, the answer is said', async () => {
  const nav = navigateur();
  // Lukas's screenshot: a photo taken, the label one awaited
  const ouvert = colis(Object.assign({}, PRET, {photo: '/photos/453615_1.apercu.jpg', etiquette_attendue: true,
                                                transporteur_actif: true}));
  const f = await ouvrirEnLigne(nav, etat(ouvert));
  const {les, clic} = ecranDe(f);
  const id = (x) => f.el('#screen').tous((n) => n.id === x)[0];
  const b = () => id('b-transp');
  assert.ok(b() && b().textContent.includes("Réimprimer l'étiquette transporteur") && b().parent.className === 'pied-actions');
  assert.ok(id('b-retour') && id('b-valider') && id('b-nepart'), 'the other buttons stay');
  clic(b());
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/etiquette-transporteur').length, 0, 'not on the first touch');
  assert.ok(b().textContent.includes('Confirmer') && b().className.split(' ').includes('confirmer'), 'it asks');
  await nav.avancer(5100);
  assert.ok(!b().textContent.includes('Confirmer'), 'not confirmed within 5 s: back to the plain button');
  let n = 0;
  const fait = Object.assign(etat(ouvert),
    {flash: {texte: 'Étiquette transporteur de la commande 453615 réimprimée', ms: 8000, info: true}});
  f.routes['/poste/etiquette-transporteur'] = () => (n++ === 0 ? JAMAIS : {status: 200, body: fait});
  clic(b());
  await nav.avancer(100);
  clic(b());
  await nav.avancer(100);
  const [a] = f.appelsVers('/poste/etiquette-transporteur');
  assert.ok(a && JSON.parse(a.opts.body).e1 === '453615', 'the second touch reprints that order');
  assert.ok(b().disabled && b().textContent.includes('Impression'), 'said while it prints');
  clic(b());
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/etiquette-transporteur').length, 1, 'a tap while it prints prints nothing');
  // another parcel on screen meanwhile: its own button is free (review 2026-10-14), its own again on the way back
  f.pousser(etat(colis(Object.assign({}, PRET, {e1: '453616', e4: 'B24', transporteur_actif: true}))));
  await nav.avancer(100);
  assert.ok(!b().disabled && b().textContent.trim() === "Réimprimer l'étiquette transporteur", b().textContent);
  f.pousser(etat(ouvert));
  await nav.avancer(100);
  assert.ok(b().disabled && b().textContent.includes('Impression'));
  await nav.avancer(60500);   // never answered: given up, the label may still come out
  assert.ok(f.texte().includes("Le poste n'a pas encore répondu : regardez l'imprimante avant de réimprimer"));
  assert.ok(!b().disabled);
  clic(b());
  await nav.avancer(100);
  clic(b());
  await nav.avancer(100);
  assert.ok(f.texte().includes('Étiquette transporteur de la commande 453615 réimprimée')
            && les('bandeau')[0].className.includes('orange'), 'the answer, not in red');
  sain(nav);
});

test('the old scan-time carrier label on (v2): its own « Réimprimer » only, never a second button for the same label', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, etat(colis(Object.assign({}, PRET, {photo: '/photos/453615_1.apercu.jpg',
    transporteur_actif: true, etiquette: {kind: 'carrier', raison: null}}))));
  const id = (x) => f.el('#screen').tous((n) => n.id === x)[0];
  assert.ok(id('b-reimprimer') && !id('b-transp'));
  sain(nav);
});

(async () => {
  let echecs = 0;
  for (const t of tests) {
    try {
      await t.f();
      console.log('ok    ' + t.nom);
    } catch (e) {
      echecs++;
      console.log('FAIL  ' + t.nom + '\n        ' + String((e && e.message) || e).split('\n')[0]);
    }
  }
  console.log(`\n${tests.length - echecs}/${tests.length} passed against ${PAGE}`);
  process.exit(echecs ? 1 : 0);
})();

// Lukas, 2026-10-20 (459476 at A12): a bag the export's note added is a plain line with its sticker button
test('a bag the note added at the export: a plain line, its « Imprimer l\'étiquette » prints line 1', async () => {
  const nav = navigateur();
  const c = colis({lignes: [ligne('MOROCCAN POLLEN', '2 g'), ligne('BIG SKUNK', '2 g', {imprimable: true})],
    coches: [false, false]});
  const f = await ouvrirEnLigne(nav, etat(c));
  const {les, clic} = ecranDe(f);
  assert.strictEqual(les('imprimer').length, 1, 'the paid bag has none');
  assert.strictEqual(les('jay').length, 0, 'never tagged as Jay\'s');
  clic(les('imprimer')[0]);
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/sav/etiquette/').map((a) => a.url), ['/poste/sav/etiquette/1']);
  sain(nav);
});

// Lukas, 2026-10-20: the ⚠ list's errors could not be removed by touching them
const envoyes = (f, p) => f.appelsVers(p).map((a) => JSON.parse(a.opts.body));

test('« Cas réglé » on a parcel opened from its error: « Confirmez-vous… ? », only « Oui » sends (Michal, 2026-10-26)', async () => {
  const nav = navigateur();
  const bandes = [{e1: '459881', e4: 'B35', client: 'Massimo Albini', e9: 'buyer name not visible'}];
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {bandes}));
  const {les, clic} = ecranDe(f);
  clic(les('alertes')[0]);
  await nav.avancer(100);
  assert.strictEqual(f.texte().includes('Enlever'), false, '« Enlever » is gone: the case is closed from its order');
  const correction = colis({e1: '459881', e4: 'B35', correction: true, termine: true, reglable: true, coches: [true],
                            compte: {fait: true, ecart: null}, e9: 'buyer name not visible'});
  f.pousser(Object.assign(etat(correction), {mode: 'correction', bandes}));
  await nav.avancer(100);
  const regler = () => f.el('#screen').tous((n) => n.id === 'b-regler')[0];
  assert.ok(regler(), '« Cas réglé » offered');
  clic(regler());                                   // asks, sends nothing
  await nav.avancer(100);
  assert.ok(f.texte().includes('Confirmez-vous que ce cas a été réglé ?'));
  assert.deepStrictEqual(textes(les('ouinon')[0]).slice(1), ['Oui', 'Non']);
  assert.strictEqual(f.appelsVers('/poste/regler').length, 0);
  clic(les('ouinon')[0].enfants.find((x) => x.id === 'b-regler-non'));
  await nav.avancer(100);
  assert.strictEqual(les('ouinon').length, 0, '« Non »: back to the buttons');
  clic(regler());
  await nav.avancer(100);
  clic(les('ouinon')[0].enfants.find((x) => x.id === 'b-regler-oui'));
  await nav.avancer(100);
  assert.deepStrictEqual(envoyes(f, '/poste/regler'), [{e1: '459881'}]);
  f.pousser(Object.assign(etat(colis()), {bandes}));   // a bin scan, no error behind it: not offered
  await nav.avancer(100);
  assert.ok(!regler());
  sain(nav);
});

test('« Manquant » top right: names the bags not ticked, « Oui » sends, « Non » keeps the order (Michal, 2026-10-26)', async () => {
  const nav = navigateur();
  const c = colis({lignes: [ligne('AMNESIA HAZE', '4 g'), ligne('MALANA CREAM', '20 g'), ligne('MALANA CREAM', '20 g')],
                   coches: [true, false, false], manquants: ['2 × MALANA CREAM 20 g']});
  const f = await ouvrirEnLigne(nav, etat(c));
  const {les, clic} = ecranDe(f);
  assert.strictEqual(les('manquant').length, 1);
  assert.strictEqual(les('manquant')[0].parent.className, 'sous', 'on the bin line, top right');
  clic(les('manquant')[0]);
  await nav.avancer(100);
  assert.ok(f.texte().includes('2 × MALANA CREAM 20 g manquant ?'));
  assert.strictEqual(f.appelsVers('/poste/manquant').length, 0, 'asked first');
  clic(f.el('#screen').tous((n) => n.id === 'b-manquant-non')[0]);
  await nav.avancer(100);
  assert.strictEqual(les('ouinon').length, 0);
  clic(les('manquant')[0]);
  await nav.avancer(100);
  clic(f.el('#screen').tous((n) => n.id === 'b-manquant-oui')[0]);
  await nav.avancer(100);
  assert.deepStrictEqual(envoyes(f, '/poste/manquant'), [{e1: '453615'}]);
  f.pousser(etat(colis(Object.assign({}, PRET, {manquants: []}))));   // all ticked: nothing to call missing
  await nav.avancer(100);
  assert.strictEqual(les('manquant').length, 0);
  sain(nav);
});

test('a footer sack touched opens its report: order, bin, export of the day, where each is (Michal, 2026-10-26)', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {compteur: COMPTEUR, garder: []}));
  f.routes['/poste/rapport/'] = () => ({status: 200, body: {transporteur: 'Chronopost', colis: [
    {e1: '459402', e4: 'A02', client: 'Serena Pepin', export: '1er export (07:05)', etat: 'emballé, contrôlé', emballe: true, controle: true},
    {e1: '459622', e4: 'A01', client: '', export: '1er export du 24/10 (09:00)',
     etat: 'emballé le 24/10, à garder : Erreur de Catherine : clear copy', emballe: true, controle: false},
    {e1: '459403', e4: 'A09', client: '', export: '2e export (11:32)', etat: 'pas emballé', emballe: false, controle: false}]}});
  const {les, clic} = ecranDe(f);
  const chrono = les('transp').find((n) => n.textContent.includes('Chronopost'));
  assert.strictEqual(chrono.tagName, 'BUTTON');
  clic(chrono);
  await nav.avancer(100);
  assert.deepStrictEqual(f.appelsVers('/poste/rapport/').map((a) => a.url), ['/poste/rapport/Chronopost']);
  assert.ok(les('panneau')[0].textContent.includes('Chronopost : 3 commandes · 2 emballés · 1 contrôlés'));
  const lignes = les('col');
  assert.ok(lignes[1].textContent.startsWith('A01 · 459622') && lignes[1].textContent.includes('1er export du 24/10 (09:00) · emballé le 24/10'));
  clic(chrono);                                     // touched again: it closes
  await nav.avancer(100);
  assert.strictEqual(les('panneau').length, 0);
  sain(nav);
});

test('the report says its bins as exact ranges, one line per export (Michal, 2026-10-30)', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, Object.assign(etat(null), {compteur: COMPTEUR, garder: []}));
  const o = (e4, ex) => ({e1: e4 + ex, e4, client: '', export: ex, etat: 'pas emballé', emballe: false, controle: false});
  const un = '1er export (09:12)', inc = 'export inconnu';   // in the report's order: by export, then bin
  f.routes['/poste/rapport/'] = () => ({status: 200, body: {transporteur: 'Chronopost', colis: [
    o('A05', '1er export du 28/10 (09:00)'), o('A5', '1er export du 28/10 (09:00)'),
    o('A11', un), o('A12', un), o('A13', un), o('A15', un), o('A47', un), o('A48', un), o('B01', un), o('B02', un),
    o('B12', '2e export (14:05)'), o('B13', '2e export (14:05)'), o('C14', '2e export (14:05)'),
    o('A20', inc), o('A21', inc), o('', inc)]}});
  const {les, clic} = ecranDe(f);
  clic(les('transp').find((n) => n.textContent.includes('Chronopost')));
  await nav.avancer(100);
  const bacs = les('bacs')[0];
  assert.ok(bacs.textContent.includes('Bacs utilisés : Chronopost'));
  assert.deepStrictEqual(bacs.tous((n) => n.className === 'col').map((l) => l.enfants.map((e) => e.textContent)), [
    ['1er export du 28/10 (09:00) · 2 commandes', 'A05'],                                  // the same bin twice
    ['1er export (09:12) · 8 commandes', 'A11 → A13', 'A15', 'A47 → A48', 'B01 → B02'],   // A14 cut, A into B
    ['2e export (14:05) · 3 commandes', 'B12 → B13', 'C14'],                               // B13 then C14: no run
    ['export inconnu · 3 commandes', 'A20 → A21']]);                                       // a bin-less order counts
  // a long list has the product list's bar beside its lines (Lukas, 2026-11-09), the report too
  for (const p of les('panneau')) {
    assert.deepStrictEqual(p.enfants.map((n) => n.className.split(' ')[0]), ['panneau-l', 'piste']);
  }
  assert.ok(bacs.enfants[0].className.includes('bacs-l') && bacs.enfants[0].textContent.includes('A11 → A13'));
  clic(bacs);                                       // a touch on the box keeps the report open
  await nav.avancer(100);
  assert.strictEqual(les('bacs').length, 1);
  sain(nav);
});

// 2026-11-13, Lukas: no question screen, the same screen of crosses; the packer ticks, the camera says what it saw
test('a line the camera saw shows « 📷 vu » beside its box, ticks nothing, and the frames go on', async () => {
  const nav = navigateur();
  const lignes = [ligne('SEED WEED', '10 g'), ligne('AMNESIA HAZE', '4 g')];
  const f = nav.ouvrir({appareils: true, etat: etat(colis({lignes, coches: [false, false],
    camera: {vus: [2], n: 2, attente: false, lignes: [1]}}))});
  await nav.avancer(2000);
  const {les} = ecranDe(f);
  const vus = les('vu-camera');
  assert.strictEqual(vus.length, 1);
  assert.strictEqual(vus[0].textContent, '📷 vu');
  assert.deepStrictEqual(les('ligne')[1].enfants.slice(-2).map((n) => n.className), ['case', 'vu-camera'],
                         'on the line it saw, right after its box');
  assert.strictEqual(les('ok').length, 0, 'nothing ticked');
  assert.match(f.texte(), /📷 Caméra : 1 \/ 2 sachets lus/);
  assert.doesNotMatch(f.texte(), /est-ce correct/);
  assert.ok(f.appelsVers('/poste/qr').length > 0, 'the frames go on while a line is left to tick');
  sain(nav);
});

// 2026-11-06, Saad: the worker had to touch « ← Revoir les produits » to see the photo the pedal just took
test('the count keypad waits out the camera\'s last two seconds, and comes back if the wait is called off', async () => {
  const nav = navigateur();
  const coche = {coches: [true], compte: {fait: false, ecart: null}};
  const f = await ouvrirEnLigne(nav, etat(colis(Object.assign({}, coche, {camera: {vus: [1], n: 1, attente: true}}))));
  const {les} = ecranDe(f);
  assert.strictEqual(les('n').length, 0, 'no keypad while the camera is about to close the count');
  f.pousser(etat(colis(Object.assign({}, coche, {camera: {vus: [1], n: 1, attente: false}}))));
  await nav.avancer(100);
  assert.strictEqual(les('n').length, 20, 'a wrong bag seen: the packer counts');
  sain(nav);
});

test('a photo taken during « Nombre de produit ? » shows beside the grid, « Valider » only once counted (2026-11-06)', async () => {
  const nav = navigateur();
  const compter = {coches: [true], compte: {fait: false, ecart: null}};
  const f = await ouvrirEnLigne(nav, etat(colis(compter)));
  const {les} = ecranDe(f);
  assert.ok(f.texte().includes('la pédale marche déjà'));
  f.pousser(etat(colis(Object.assign({}, compter, {photo: '/photos/1.apercu.jpg', etiquette_attendue: true}))));
  await nav.avancer(100);
  assert.ok(f.texte().includes('Photo du colis prise : appuyez encore sur la pédale (étiquette), puis comptez'));
  f.pousser(etat(colis(Object.assign({}, compter, {photo: '/photos/1.apercu.jpg', photo_etiquette: '/photos/1e.apercu.jpg'}))));
  await nav.avancer(100);
  assert.ok(f.texte().includes('Photo prise ✓ : comptez les produits dans le bac'));
  assert.strictEqual(les('n').length, 20, 'the count grid stays');
  assert.strictEqual(f.el('#screen').tous((n) => n.tagName === 'IMG').length, 2, 'both photos beside the grid, no back and forth');
  assert.strictEqual(f.el('#b-valider'), null, '« Valider » waits for the count');
  assert.strictEqual(les('carte').length, 1);
  f.pousser(etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', photo_etiquette: '/photos/1e.apercu.jpg'}))));
  await nav.avancer(100);
  assert.strictEqual(f.el('#screen').tous((n) => n.tagName === 'IMG').length, 2, 'counted: both photos, then « Valider »');
  sain(nav);
});

test('a photo taken before any tick shows beside the list, « Valider » waits for the ticks (Saad, 2026-11-17)', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, etat(colis({coches: [false], compte: {fait: false, ecart: null},
                                                 photo: '/photos/1.apercu.jpg', photo_etiquette: '/photos/1e.apercu.jpg'})));
  const {les} = ecranDe(f);
  assert.ok(f.texte().includes('1 produit(s) à valider'));
  assert.strictEqual(les('carte').length, 1, 'the photo card beside the list');
  assert.ok(f.el('#screen').tous((n) => n.id === 'b-valider')[0].disabled, '« Valider » waits for the ticks');
  sain(nav);
});

test('the scan screen says « Scannez un bac », nothing more (Michal, 2026-10-26)', async () => {
  const nav = navigateur();
  const f = await ouvrirEnLigne(nav, etat(null));
  assert.ok(f.texte().includes('Scannez un bac'));
  assert.ok(!f.texte().includes('Tapez son numéro'));
  sain(nav);
});
