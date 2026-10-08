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
 *     while hidden (the laptop's screen asleep), at 1 frame/s instead of 4.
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
const colis = (extra) => Object.assign({e1: '453615', e2: 'Colissimo', e4: 'B23',
  lignes: [{nom: 'Amnesia', var: '5g'}], coches: [false], compte: {fait: false, ecart: null},
  photo: null, photo_hd: null, photo_etiquette: null, photo_etiquette_hd: null,
  etiquette_attendue: false, etiquette_manque: false, etiquette: null, correction: false,
  termine: false, sav: null, note: '', camera: null}, extra);
const PRET = {coches: [true], compte: {fait: true, ecart: null}};   // ticked and counted: the pedal is next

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
  const f = {nav, appareils, sockets: [], appels: [], images: [], ecouteurs: {}, routes: {}, recharges: 0,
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
    if (rep == null) rep = {status: 200, body: url.startsWith('/poste/qr') ? {} : f.etat};
    return new Promise((ok, ko) => {
      if (opts.signal) {
        opts.signal.addEventListener('abort', () => {
          a.abandonne = true;
          ko(Object.assign(new Error('aborted'), {name: 'AbortError'}));
        });
      }
      if (rep === JAMAIS) return;
      Promise.resolve().then(() => ok({ok: rep.status < 400, status: rep.status, statusText: 'statut ' + rep.status,
                                       json: async () => rep.body}));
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
    zoomPhoto: Object.assign(() => {}, {garder() {}}),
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

test('the QR loop keeps reading while the window is hidden (screen asleep mid-parcel), at 1 frame/s', async () => {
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
  assert.ok(caches >= 3 && caches <= 5, 'about 1 frame/s while hidden, got ' + caches + ' in 4 s');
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

// 2026-10-08, Lukas's video: two of Catherine's bands pushed « Valider la photo » under the bottom row
test('a parcel open: the other orders\' red bands are one short line; the scan screen keeps them whole and touchable', async () => {
  const nav = navigateur();
  const bandes = [{e1: '458620', e4: 'B31', client: 'Anthony LE GOFF', e9: 'Missing 1g WeNeed'},
                  {e1: '458632', e4: 'C07', client: 'Nuno Oliveira', e9: 'Photo not clearly visible'}];
  const ouvert = Object.assign(etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg'}))), {bandes});
  const f = nav.ouvrir({etat: ouvert});
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(100);
  const ecran = f.el('#screen'), les = (cls) => ecran.tous((n) => n.className.split(' ').includes(cls));
  assert.strictEqual(les('bande').length, 1, 'one line for the other orders');
  assert.ok(les('courte').length === 1 && /2 colis à corriger.*B31 \(458620\), C07 \(458632\)/.test(les('courte')[0].textContent));
  assert.strictEqual(les('pb').length, 0, 'their notes wait for the scan screen');
  f.pousser(Object.assign(etat(null), {bandes}));   // back to the scan screen
  await nav.avancer(100);
  assert.strictEqual(les('touchable').length, 2, 'each band whole, touchable to correct');
  assert.strictEqual(les('pb').length, 2);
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
