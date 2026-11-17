/**
 * The bench page's guards against the team's own mistakes (Saad, 2026-11-16, PLAN_2026-11-16_gardes.md), with no
 * browser: web/poste.html runs in a vm against fakes (a fake clock and timers, WebSocket, fetch, cameras with
 * names, enumerateDevices and devicechange, ImageCapture, Web Locks, a canvas whose pixels the test chooses and a
 * tiny DOM), the harness of test_poste_page.js with the devices list added. The station's new fields
 * (E.test_ouvert, E.appareils, E.matin) are fed as the plan writes them. Pins:
 *   1. « Vérifier les appareils » open pauses the bench: both cameras stopped and never reopened, no QR frame,
 *      pedal and keyboard scans ignored, a grey pause screen with « Fermer le test et reprendre le poste »
 *      (POST /poste/test/fermer, qui tablette|portable); the laptop window reloads when the test closes, the
 *      tablet only draws again;
 *   3. one row of chips from E.appareils over the footer, on both devices;
 *   5. a camera down stops the bench (failed more than 3 s while wanted, or its saved id gone), never because
 *      the other camera streams nor while paused; reported (POST /poste/appareils); the red screen on both
 *      devices, « Réparer » (the fix here, POST /poste/appareils/reparer on the tablet, topic "reparer"), a camera
 *      moved to another USB port taken back by its name (never a guess between two), the label camera's
 *      « Continuer sans la caméra de l'étiquette » once « Réparer » failed;
 *   7. the morning check on the scan screen: the pedal press reports the pedal and judges a frame of each camera
 *      (one at a time, no parcel photo), QR frames during its QR line, « Passer » after 30 s with a question,
 *      « Ouvrez « Poste d'expédition » sur le portable » when that window is closed.
 *
 *   node software/tests/test_gardes_page.js [path/to/poste.html]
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
const etat = (commande, extra) => Object.assign({mode: commande ? 'ouverte' : 'attente', commande: commande || null,
  compteur: {fait: 0, total: 3, transporteurs: {}}, chargement: {erreur: null},
  journal: {attente: 0, erreur: null}, bandes: [], bascule: null, flash: null}, extra);
const ligne = (nom, v, extra) => Object.assign({nom, var: v, cadeau: false, sav: null, texte: null, imprimable: false}, extra);
const colis = (extra) => Object.assign({e1: '453615', e2: 'Colissimo', e4: 'B23',
  lignes: [ligne('Amnesia', '5g')], coches: [false], compte: {fait: false, ecart: null},
  photo: null, photo_hd: null, photo_etiquette: null, photo_etiquette_hd: null,
  etiquette_attendue: false, etiquette_manque: false, etiquette: null, correction: false, e9: null,
  termine: false, sav: null, sav_lu: null, note: '', camera: null}, extra);
const PRET = {coches: [true], compte: {fait: true, ecart: null}};   // ticked and counted: the pedal is next
// E.appareils as the plan draws it
const APPAREILS = (extra) => Object.assign({
  fenetre: true,
  douchette: {etat: 'ok', texte: 'COM4'},
  cam1: {etat: 'ok', texte: 'UGREEN 4K', modifie: '14:32'},
  cam2: {etat: 'ok', texte: 'UGREEN 4K', modifie: '15/11'},
  qr: {on: false, modifie: null},
  au_scan: {on: true, modifie: '09:05'},
  pedale: {vu: '14:31'},
}, extra);
const MATIN = (etapes) => ({jour: '2026-11-16', debut: '07:58', t0: 0,
  etapes: Object.assign({scan: null, pedale: false, cam1: false, cam2: null, qr: null}, etapes)});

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

// the canvas: its pixels are nav.image's, the last frame drawn decides ({moy, ecart} in 0-255: a value alternating
// moy - ecart, moy + ecart, so its mean is moy and its standard deviation ecart)
function canevas(nav) {
  const c = new Noeud('canvas');
  c.width = c.height = 0;
  c.getContext = () => ({drawImage() {}, getImageData: (x, y, w, h) => {
    const d = new Uint8ClampedArray(w * h * 4), {moy, ecart} = nav.image;
    for (let k = 0; k < w * h; k++) {
      const v = moy + (k % 2 ? ecart : -ecart);
      d[k * 4] = d[k * 4 + 1] = d[k * 4 + 2] = v;
      d[k * 4 + 3] = 255;
    }
    return {data: d};
  }});
  c.toDataURL = () => 'data:image/jpeg;base64,VIGNETTE';
  c.toBlob = (cb, type) => { Promise.resolve().then(() => cb(new Blob([new Uint8Array(256)], {type}))); };
  return c;
}

// -- Web Locks, one manager for every window of the browser ---------------------------------
function gestionVerrous() {
  const tenus = new Map(), files = new Map();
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
    pour: (fen) => ({
      request(nom, opts, cb) {
        if (typeof opts === 'function') { cb = opts; opts = {}; }
        return new Promise((ok, ko) => {
          const d = {fen, cb, ok, ko};
          if (!tenus.has(nom)) donner(nom, d);
          else (files.get(nom) || files.set(nom, []).get(nom)).push(d);
        });
      },
    }),
  };
}

// -- the browser: one clock, the cameras (by id, with their names), the locks, its windows ---
let courant = null;
process.on('unhandledRejection', (e) => { if (courant) courant.erreurs.push(e); });
const vider = async () => { for (let i = 0; i < 3; i++) await new Promise((r) => setImmediate(r)); };

// nav.appareils: the video devices Chrome lists ({deviceId, label}); getUserMedia refuses an id not in it
function navigateur(appareils) {
  const nav = {
    t: 1e6, seq: 0, minuteurs: new Map(), erreurs: [], fenetres: [],
    cameras: {comportement: () => 'ok', appels: [], flux: []},
    appareils: appareils || [{deviceId: 'c1', label: 'UGREEN 4K'}, {deviceId: 'c2', label: 'UGREEN 4K'},
                             {deviceId: 'w', label: 'Integrated Webcam'}],
    image: {moy: 120, ecart: 40},   // a real picture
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
  // a stream still capturing that no window shows: the camera stays busy for the other one
  nav.orphelins = () => nav.cameras.flux.filter((s) => s.piste.readyState === 'live'
    && !nav.fenetres.some((f) => f.el('#cam').srcObject === s || f.el('#cam2').srcObject === s));
  courant = nav;
  return nav;
}

function flux(nav, a) {
  const dev = nav.appareils.find((d) => d.deviceId === a.id);
  const piste = {readyState: 'live', onended: null, arretA: null, label: dev ? dev.label : 'Integrated Webcam',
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
  if (a.id && !nav.appareils.some((d) => d.deviceId === a.id)) {   // unplugged: Chrome says so
    return Promise.reject(Object.assign(new Error('OverconstrainedError'), {name: 'OverconstrainedError'}));
  }
  const r = nav.cameras.comportement(a);
  if (r === 'jamais') return new Promise(() => {});
  if (r && r.erreur) return Promise.reject(Object.assign(new Error(r.erreur), {name: r.erreur}));
  if (r && r.tard) return new Promise((ok) => nav.planifier(null, () => ok(flux(nav, a)), r.tard));
  return Promise.resolve(flux(nav, a));
}

function fenetre(nav, {appareils = false, stockage = {}, etat: e0 = etat(null)}) {
  const f = {nav, appareils, sockets: [], appels: [], ecouteurs: {}, routes: {}, recharges: 0, etat: e0, stockage};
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
    corps: (p) => f.appelsVers(p).map((a) => JSON.parse(a.opts.body)),   // the JSON bodies posted to p
    les: (cls) => ids.screen.tous((n) => n.className.split(/\s+/).includes(cls)),
    id: (x) => ids.screen.tous((n) => n.id === x)[0] || null,
    clic: (n) => ids.screen.ecouteurs.click.forEach((h) => h({target: n})),
  });

  class FauxWS {
    constructor(url) { this.url = url; this.readyState = 0; this.envoyes = []; f.sockets.push(this); }
    send(x) {   // a live line: the station answers every ping, so a long test keeps its socket
      if (this.readyState !== 1) throw new Error('InvalidStateError');
      this.envoyes.push(x);
      if (x === 'ping') Promise.resolve().then(() => this.message({topic: 'pong'}));
    }
    close() { if (this.readyState < 2) this.readyState = 2; }
    ouvrir() { this.readyState = 1; if (this.onopen) this.onopen({}); }
    message(o) { if (this.onmessage) this.onmessage({data: JSON.stringify(o)}); }
  }
  Object.assign(FauxWS, {CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3});

  // the station: its state for the old routes, {"ok": true} for the guards' own (as the server agent built them)
  const OK = ['/poste/test/fermer', '/poste/appareils', '/poste/qr'];
  const fetch = (url, opts = {}) => {
    const a = {url, opts, t: nav.t};
    f.appels.push(a);
    const route = Object.keys(f.routes).find((p) => url.startsWith(p));
    let rep = route ? f.routes[route](a) : null;
    if (rep == null) rep = {status: 200, body: OK.some((p) => url.startsWith(p)) ? {ok: true} : f.etat};
    return new Promise((ok, ko) => {
      if (opts.signal) opts.signal.addEventListener('abort', () => ko(Object.assign(new Error('aborted'), {name: 'AbortError'})));
      if (rep === JAMAIS) return;
      const repondre = () => ok({ok: rep.status < 400, status: rep.status, statusText: 'statut ' + rep.status,
                                 json: async () => rep.body});
      if (rep.tard) nav.planifier(null, repondre, rep.tard);   // a station slow to answer
      else Promise.resolve().then(repondre);
    });
  };

  class Worker {   // the light copy's maker: answers at once with a small JPEG
    postMessage(m) {
      Promise.resolve().then(() => this.onmessage && this.onmessage({data: {n: m.n, petit: new Blob([new Uint8Array(64)], {type: 'image/jpeg'})}}));
    }
  }

  const usb = [];   // the 'devicechange' listeners: f.usb() = a device plugged or unplugged
  f.usb = () => usb.slice().forEach((h) => h({}));
  const navigator = {
    mediaDevices: {
      getUserMedia: (c) => getUserMedia(nav, f, c),
      enumerateDevices: () => Promise.resolve(nav.appareils.map((d) => ({kind: 'videoinput', groupId: '', ...d}))),
      addEventListener: (t, h) => { if (t === 'devicechange') usb.push(h); },
    },
    locks: nav.verrous.pour(f),
  };
  const sandbox = {
    console: {log() {}, info() {}, warn() {}, error() {}},
    document, navigator,
    location: {search: appareils ? '?appareils=1' : '', origin: 'http://localhost:8000', href: 'http://localhost:8000/poste',
               reload: () => { f.recharges++; }},
    localStorage: {getItem: (k) => (k in stockage ? stockage[k] : null), setItem: (k, v) => { stockage[k] = String(v); }},
    WebSocket: FauxWS, fetch, AbortController, Blob, URLSearchParams, Worker,
    URL: {createObjectURL: () => 'blob:reducteur'},
    Image: class {},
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
    ImageCapture: class {
      constructor(track) { this.track = track; }
      getPhotoCapabilities() { return Promise.resolve({imageWidth: {max: 4000}, imageHeight: {max: 3000}}); }
      takePhoto() { return Promise.resolve(new Blob([new Uint8Array(256)], {type: 'image/jpeg'})); }
    },
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext('Date.now = () => __maintenant();', sandbox);
  nav.fenetres.push(f);
  vm.runInContext(SRC, sandbox, {filename: path.basename(PAGE)});
  return f;
}

const sain = (nav) => assert.deepStrictEqual(nav.erreurs.map(String), [], 'the page threw');
const DEUX = {'cbdoo.camera': 'c1', 'cbdoo.camera_etiquette': 'c2'};   // both cameras chosen on the test page

// a window with its line open (the footer says no « hors ligne »)
async function enLigne(nav, opts) {
  const f = nav.ouvrir(opts);
  await nav.avancer(500);
  f.sockets[0].ouvrir();
  await nav.avancer(100);
  return f;
}
// the scanner types the bin code then Enter
const scanner = (f, code) => [...code, 'Enter'].forEach((k) => f.emettre('keydown',
  {key: k, code: k === 'Enter' ? 'Enter' : /\d/.test(k) ? 'Digit' + k : 'Key' + k, preventDefault() {}}));
const enDirect = (f, i) => { const s = f.el(i ? '#cam2' : '#cam').srcObject; return !!(s && s.piste.readyState === 'live'); };
const dernier = (f, p) => { const c = f.corps(p); return c[c.length - 1]; };

// -- the checks ---------------------------------------------------------------------------
const tests = [];
const test = (nom, f) => tests.push({nom, f});

// -- guard 1: the test page pauses the bench ----------------------------------------------------------------------
test('guard 1, laptop: « Vérifier les appareils » open stops both cameras, no QR frame, no pedal, no keyboard scan; its button closes the test; its end reloads the window', async () => {
  const nav = navigateur();
  const f = await enLigne(nav, {appareils: true, stockage: {...DEUX}, etat: etat(colis())});   // a line to tick: the QR loop reads
  await nav.avancer(2000);
  assert.ok(enDirect(f, 0) && f.appelsVers('/poste/qr').length > 0, 'the bench runs before the test');
  const s1 = f.el('#cam').srcObject;
  f.pousser(etat(colis(), {test_ouvert: '14:32'}));
  await nav.avancer(100);
  assert.ok(!f.el('#cam').srcObject && !f.el('#cam2').srcObject && s1.piste.readyState === 'ended', 'both cameras stopped');
  assert.ok(f.texte().includes('En pause : « Vérifier les appareils » est ouvert sur le portable depuis 14:32'), f.texte());
  const appels = nav.cameras.appels.length, qr = f.appelsVers('/poste/qr').length, rapports = f.appelsVers('/poste/appareils').length;
  f.appuyer();
  f.sockets[0].message({topic: 'pedale'});
  f.el('#pedale-test').onclick();
  scanner(f, 'B24');
  f.usb();   // a camera plugged on the test page: the bench stays out of it
  await nav.avancer(60000);
  assert.strictEqual(nav.cameras.appels.length, appels, 'no camera opened again while paused');
  assert.strictEqual(f.appelsVers('/poste/qr').length, qr, 'no QR frame while paused');
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 0, 'the pedal is ignored');
  assert.strictEqual(f.appelsVers('/poste/scan').length, 0, 'a keyboard scan opens no bin behind the test');
  assert.strictEqual(f.appelsVers('/poste/test/fermer').length, 0, 'a devicechange never closes the test page');
  assert.strictEqual(f.appelsVers('/poste/appareils').length, rapports, 'nothing reported while paused');
  assert.strictEqual(f.les('garde').length, 1, 'the pause is the whole screen');
  assert.ok(!f.texte().includes('Commande 453615'), 'nothing of the parcel is touchable under it');
  f.clic(f.id('b-fermer-test'));
  await nav.avancer(100);
  const [a] = f.appelsVers('/poste/test/fermer');
  assert.ok(a && a.opts.method === 'POST' && a.opts.headers['content-type'] === 'application/json');
  assert.deepStrictEqual(JSON.parse(a.opts.body), {qui: 'portable'});
  assert.strictEqual(f.recharges, 0, 'not reloaded while the test is still open');
  f.pousser(etat(colis(), {test_ouvert: null}));
  await nav.avancer(100);
  assert.strictEqual(f.recharges, 1, 'the test closed: the window reloads to read the cameras chosen meanwhile');
  f.pousser(etat(colis(), {test_ouvert: null}));
  await nav.avancer(100);
  assert.strictEqual(f.recharges, 1, 'once');
  assert.strictEqual(nav.orphelins().length, 0);
  sain(nav);
});

test('guard 1, laptop: a camera stream that arrives after the pause began is stopped at once, never kept', async () => {
  // within getUserMedia's 8 s (3 s), and after it (9 s, the stream a slow camera's late answer would keep): checked
  // right after it comes, before the 5 s tick of accorder could stop it
  for (const tard of [3000, 9000]) {
    const nav = navigateur();
    nav.cameras.comportement = () => ({tard});
    const t0 = nav.t;
    const f = await enLigne(nav, {appareils: true, stockage: {...DEUX}});
    f.pousser(etat(null, {test_ouvert: '14:32'}));   // the camera was being opened
    await nav.avancer(t0 + tard + 400 - nav.t);
    assert.ok(nav.cameras.flux.length === 1, tard + ': the stream came');
    assert.ok(!f.el('#cam').srcObject && nav.cameras.flux[0].piste.readyState === 'ended', tard + ': stopped at once, never kept');
    await nav.avancer(15000);
    assert.ok(nav.cameras.flux.every((s) => s.piste.readyState === 'ended'), 'no camera kept by the bench');
    sain(nav);
  }
});

test('guard 1, tablet: the same pause screen and button (qui tablette); the test closed, it draws again and never reloads', async () => {
  const nav = navigateur();
  const f = await enLigne(nav, {etat: etat(null, {test_ouvert: '08:10', appareils: APPAREILS()})});
  assert.ok(f.texte().includes('En pause : « Vérifier les appareils » est ouvert sur le portable depuis 08:10'));
  assert.ok(f.id('b-fermer-test').textContent.includes('Fermer le test et reprendre le poste'));
  assert.strictEqual(f.les('appareils-barre').length, 1, 'the devices row stays under the pause');
  f.clic(f.id('b-fermer-test'));
  await nav.avancer(100);
  assert.deepStrictEqual(f.corps('/poste/test/fermer'), [{qui: 'tablette'}]);
  f.pousser(etat(null, {test_ouvert: null, appareils: APPAREILS()}));
  await nav.avancer(100);
  assert.strictEqual(f.recharges, 0, 'the tablet never reloads for it');
  assert.ok(f.texte().includes('Scannez un bac') && !f.texte().includes('En pause'));
  sain(nav);
});

test('a scan answered {"ok": true, "test": true} (it went to the test page) never replaces the state', async () => {
  const nav = navigateur();
  const f = await enLigne(nav, {appareils: true, stockage: {...DEUX}});
  f.routes['/poste/scan'] = () => ({status: 200, body: {ok: true, test: true}});
  scanner(f, 'B23');
  await nav.avancer(2000);
  assert.strictEqual(f.appelsVers('/poste/scan').length, 1);
  assert.ok(f.texte().includes('Scannez un bac'), 'the screen still draws the station state');
  sain(nav);
});

// -- guard 3: the status bar ---------------------------------------------------------------------------------------
test('guard 3: one row of chips over the footer on every screen, both devices, colours and « changé à / le »', async () => {
  for (const appareils of [false, true]) {
    const nav = navigateur();
    const a = APPAREILS({douchette: {etat: 'clavier', texte: 'mode clavier'}, cam2: {etat: 'aucune', texte: 'aucune', modifie: '15/11'}});
    const f = await enLigne(nav, {appareils, stockage: {'cbdoo.camera': 'c1'}, etat: etat(null, {appareils: a})});
    await nav.avancer(1000);
    let [barre] = f.les('appareils-barre');
    assert.ok(barre, 'the row is drawn');
    const ecran = f.el('#screen').enfants, k = ecran.indexOf(barre);
    assert.strictEqual(ecran[k + 1].className, 'footer', 'right over the footer');
    // closed (Saad, 2026-11-17): one button on the right, in the colour of the worst chip (the scanner's amber)
    const ferme = barre.enfants.map((p) => [p.className.split(' ').pop(), p.textContent.trim()]);
    assert.deepStrictEqual(ferme, [['p-att', '⚠ Appareils']]);
    f.clic(barre.enfants[0]);
    [barre] = f.les('appareils-barre');
    assert.strictEqual(barre.enfants[barre.enfants.length - 1].textContent.trim(), 'Masquer', 'the button closes them again');
    const puces = barre.enfants.slice(0, -1).map((p) => [p.className.split(' ')[1], p.textContent.trim()]);
    assert.deepStrictEqual(puces, [
      ['p-att', 'Douchette : mode clavier (fenêtre du poste devant)'],
      ['p-ok', 'Caméra colis · changé à 14:32'],
      ['p-off', 'Caméra étiquette : aucune · changé le 15/11'],
      ['p-off', 'Lecture QR : non'],
      ['p-ok', 'Impression au scan · changé à 09:05'],
      ['p-ok', 'Pédale 14:31'],
    ]);
    f.pousser(etat(colis(PRET), {appareils: APPAREILS({fenetre: false, cam1: {etat: 'bloquee', texte: 'x', modifie: null},
                                                      cam2: {etat: 'inconnue', texte: '', modifie: null}, qr: {on: true, modifie: null}})}));
    await nav.avancer(100);
    const p2 = f.les('appareils-barre')[0].enfants.map((p) => [p.className.split(' ')[1], p.textContent.trim()]);
    assert.deepStrictEqual(p2.slice(0, 2), [['p-rouge', 'Fenêtre du poste fermée sur le portable'], ['p-ok', 'Douchette COM4']]);
    assert.deepStrictEqual(p2[3], ['p-att', 'Caméra étiquette : inconnue']);
    assert.deepStrictEqual(p2[4], ['p-ok', 'Lecture QR']);
    if (!appareils) {
      assert.deepStrictEqual(p2[2], ['p-rouge', 'Caméra colis : bloquée'], 'the tablet');
      assert.ok(f.texte().includes('STOP : caméra du colis indisponible'), 'the tablet stops on the station\'s word');
    }
    sain(nav);
  }
  const nav = navigateur();
  const f = await enLigne(nav, {etat: etat(colis())});
  assert.strictEqual(f.les('appareils-barre').length, 0, 'a station before the guards: no row');
  sain(nav);
});

// -- guard 5: a camera down stops the bench -------------------------------------------------------------------------
test('guard 5: camera 1 refused for more than 3 s stops the bench (red screen, report, pedal refused), and it resumes alone when it comes back', async () => {
  const nav = navigateur();
  nav.cameras.comportement = () => ({erreur: 'NotReadableError'});
  const f = await enLigne(nav, {appareils: true, stockage: {...DEUX}, etat: etat(colis(PRET))});
  await nav.avancer(2000);
  assert.ok(!f.texte().includes('STOP'), 'not within 3 s');
  await nav.avancer(3000);
  assert.ok(f.texte().includes('STOP : caméra du colis indisponible'), f.texte());
  assert.ok(f.texte().includes('Caméra du poste occupée (fermez « Test du poste », Teams, Zoom)'), 'the reason, from pourquoiCam');
  assert.ok(f.texte().includes("Le poste reprend tout seul dès qu'elle revient."));
  assert.ok(f.id('b-reparer') && !f.id('b-sans-etiquette'), '« Réparer », and camera 1 never gets « Continuer sans »');
  const r = dernier(f, '/poste/appareils');
  assert.strictEqual(r.cam1.etat, 'bloquee');
  assert.ok(r.cam1.texte.startsWith('Caméra du poste occupée') && r.cam1.nom === '', JSON.stringify(r.cam1));
  assert.strictEqual(r.cam2.etat, 'ok', 'the label camera, not wanted now, is never blocked by it');
  f.appuyer();
  await nav.avancer(2000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 0, 'the pedal is refused while it is stopped');
  scanner(f, 'B24');
  await nav.avancer(100);
  assert.strictEqual(f.appelsVers('/poste/scan').length, 1, 'scans still reach the station');
  nav.cameras.comportement = () => 'ok';
  await nav.avancer(31000);   // its next try (the pause after a refusal)
  assert.ok(enDirect(f, 0) && !f.texte().includes('STOP'), 'back by itself');
  assert.strictEqual(dernier(f, '/poste/appareils').cam1.etat, 'ok');
  f.appuyer();
  await nav.avancer(3000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 1, 'the pedal works again');
  sain(nav);
});

test('guard 5: the station hears the state on every change and every 30 s, never twice in between', async () => {
  const nav = navigateur();
  const f = await enLigne(nav, {appareils: true, stockage: {...DEUX}});
  await nav.avancer(2000);
  const n = f.appelsVers('/poste/appareils').length;
  assert.ok(n >= 1, 'reported at the start');
  assert.deepStrictEqual(dernier(f, '/poste/appareils'), {cam1: {etat: 'ok', texte: 'UGREEN 4K', nom: 'UGREEN 4K'},
                                                          cam2: {etat: 'ok', texte: 'caméra choisie', nom: ''}});
  const a = f.appelsVers('/poste/appareils')[0];
  assert.strictEqual(a.opts.headers['content-type'], 'application/json');
  // the install had no names: camera 1's track label is saved when it first streams; camera 2 has not streamed yet
  assert.strictEqual(f.stockage['cbdoo.camera_nom'], 'UGREEN 4K');
  assert.ok(!('cbdoo.camera_etiquette_nom' in f.stockage));
  await nav.avancer(25000);
  assert.strictEqual(f.appelsVers('/poste/appareils').length, n, 'nothing new, nothing sent');
  await nav.avancer(10000);
  assert.strictEqual(f.appelsVers('/poste/appareils').length, n + 1, 'every 30 s');
  sain(nav);
});

test('guard 5: never blocked because the other camera legitimately streams, nor while paused for the test', async () => {
  const nav = navigateur();
  nav.cameras.comportement = (a) => (a.id === 'c1' ? {erreur: 'NotReadableError'} : 'ok');
  const f = await enLigne(nav, {appareils: true, stockage: {...DEUX}});
  await nav.avancer(6000);
  assert.ok(f.texte().includes('STOP : caméra du colis indisponible'), 'camera 1, wanted, stopped');
  // press 1 was taken (by the station's word): the label camera is the one wanted, it streams; camera 1 off is normal
  f.pousser(etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', etiquette_attendue: true}))));
  await nav.avancer(3000);
  assert.ok(enDirect(f, 1), 'the label camera streams');
  await nav.avancer(60000);
  assert.ok(!f.texte().includes('STOP'), 'camera 1 not streaming while camera 2 does is no fault');
  assert.strictEqual(dernier(f, '/poste/appareils').cam1.etat, 'ok');
  // the label camera refused while wanted, then the test page opens: the pause, never the red screen
  nav.cameras.comportement = () => ({erreur: 'NotReadableError'});
  f.el('#cam2').srcObject.piste.finir();
  f.pousser(etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', etiquette_attendue: true})), {test_ouvert: '15:00'}));
  await nav.avancer(20000);
  assert.ok(f.texte().includes('En pause') && !f.texte().includes('STOP'), 'paused: no red screen');
  sain(nav);
});

test('guard 5: the label camera refused while wanted stops the bench; « Réparer » failed once offers « Continuer sans la caméra de l\'étiquette », which lifts it until it works again', async () => {
  const nav = navigateur();
  nav.cameras.comportement = (a) => (a.id === 'c2' ? {erreur: 'NotReadableError'} : 'ok');
  const attendue = etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', etiquette_attendue: true})));
  const f = await enLigne(nav, {appareils: true, stockage: {...DEUX}, etat: attendue});
  await nav.avancer(6000);
  assert.ok(f.texte().includes("STOP : caméra de l'étiquette indisponible"), f.texte());
  assert.strictEqual(dernier(f, '/poste/appareils').cam2.etat, 'bloquee');
  assert.ok(!f.id('b-sans-etiquette'), 'not before a « Réparer » failed');
  f.appuyer();
  await nav.avancer(1000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 0, 'press 2 refused while it is stopped');
  f.clic(f.id('b-reparer'));
  assert.ok(f.texte().includes('Réparation…'), 'said while it runs');
  await nav.avancer(3000);
  assert.ok(f.texte().includes("STOP : caméra de l'étiquette indisponible"), 'still stopped');
  assert.ok(f.id('b-sans-etiquette') && f.id('b-sans-etiquette').textContent.includes("Continuer sans la caméra de l'étiquette"));
  f.clic(f.id('b-sans-etiquette'));
  await nav.avancer(1500);
  assert.ok(!f.texte().includes('STOP'), 'lifted');
  const r = dernier(f, '/poste/appareils');
  assert.strictEqual(r.cam2.etat, 'aucune');
  assert.ok(/^ignorée à \d\d:\d\d \(« Continuer sans la caméra de l'étiquette »\) : Caméra de l'étiquette occupée/.test(r.cam2.texte), r.cam2.texte);
  f.appuyer();   // press 2: the label camera gives nothing, said as before the guards
  await nav.avancer(5000);
  const [p] = f.appelsVers('/poste/pedale');
  assert.ok(p && p.url.includes('etiquette_seule=1') && p.url.includes('etiquette_manque=NotReadableError'), p && p.url);
  // it works again: the skip ends with it
  nav.cameras.comportement = () => 'ok';
  f.pousser(attendue);   // the station still waits for the label (a new try)
  await nav.avancer(70000);
  assert.ok(enDirect(f, 1), 'the label camera streams again');
  assert.strictEqual(dernier(f, '/poste/appareils').cam2.etat, 'ok', 'back to ok, « Continuer sans » is over');
  sain(nav);
});

test('guard 5: a saved camera id gone stops the bench at the start, a devicechange that brings it back resumes it', async () => {
  const nav = navigateur([{deviceId: 'w', label: 'Integrated Webcam'}]);
  const f = await enLigne(nav, {appareils: true, stockage: {'cbdoo.camera': 'c1', 'cbdoo.camera_nom': 'UGREEN 4K'}});
  await nav.avancer(1500);
  assert.ok(f.texte().includes('STOP : caméra du colis indisponible'), f.texte());
  assert.deepStrictEqual(dernier(f, '/poste/appareils').cam1,
    {etat: 'bloquee', texte: 'Caméra du poste débranchée : branchez-la', nom: 'UGREEN 4K'}, 'no camera of its name: plug it in');
  assert.deepStrictEqual(dernier(f, '/poste/appareils').cam2,
    {etat: 'aucune', texte: 'aucune caméra de l\'étiquette choisie', nom: ''}, 'no label camera chosen: it never counts');
  nav.appareils.push({deviceId: 'c1', label: 'UGREEN 4K'});
  f.usb();
  await nav.avancer(2000);
  assert.ok(enDirect(f, 0) && !f.texte().includes('STOP'), 'plugged back in: resumed at once');
  assert.strictEqual(dernier(f, '/poste/appareils').cam1.etat, 'ok');
  // no name known for it (an install before the names): plugged or not, it says both ways out
  const nav2 = navigateur([{deviceId: 'c2', label: 'UGREEN 4K'}, {deviceId: 'w', label: 'Integrated Webcam'}]);
  const g = await enLigne(nav2, {appareils: true, stockage: {...DEUX}});
  await nav2.avancer(1500);
  assert.strictEqual(dernier(g, '/poste/appareils').cam1.texte,
    'Caméra du poste introuvable : branchez-la, ou choisissez-la sur « Vérifier les appareils »');
  sain(nav);
  sain(nav2);
});

test('guard 5: a camera moved to another USB port is taken back by its name when exactly one device has it and it is not the other camera', async () => {
  const nav = navigateur([{deviceId: 'c2', label: 'UGREEN 4K'}, {deviceId: 'c7', label: 'UGREEN 4K'},
                          {deviceId: 'w', label: 'Integrated Webcam'}]);
  const stockage = {...DEUX, 'cbdoo.camera_nom': 'UGREEN 4K', 'cbdoo.camera_etiquette_nom': 'UGREEN 4K'};
  const f = await enLigne(nav, {appareils: true, stockage});
  await nav.avancer(3000);
  assert.strictEqual(stockage['cbdoo.camera'], 'c7', 'the new id saved');
  assert.strictEqual(stockage['cbdoo.camera_etiquette'], 'c2', 'the other camera untouched');
  assert.ok(enDirect(f, 0) && f.el('#cam').srcObject.appel.id === 'c7', 'camera 1 opened on its new id');
  assert.ok(!f.texte().includes('STOP'));
  const avec = f.corps('/poste/appareils').filter((c) => c.cam1.rebranchee);
  assert.strictEqual(avec.length, 1, 'said once to the station');
  assert.strictEqual(avec[0].cam1.rebranchee, 'caméra du colis retrouvée sur un autre port USB');
  // unplugged and plugged on yet another port while the bench runs: a devicechange takes it back too
  nav.appareils = [{deviceId: 'c2', label: 'UGREEN 4K'}, {deviceId: 'c9', label: 'UGREEN 4K'}];
  f.el('#cam').srcObject.piste.finir();
  f.usb();
  await nav.avancer(3000);
  assert.strictEqual(stockage['cbdoo.camera'], 'c9');
  assert.ok(enDirect(f, 0) && f.el('#cam').srcObject.appel.id === 'c9');
  assert.strictEqual(nav.orphelins().length, 0);
  sain(nav);
});

test('guard 5: a camera found on another USB port is told once even when the station answers slowly; a failed report tells it again (review M6)', async () => {
  const appareils = () => [{deviceId: 'c2', label: 'UGREEN 4K'}, {deviceId: 'c7', label: 'UGREEN 4K'}];
  const stockage = () => ({...DEUX, 'cbdoo.camera_nom': 'UGREEN 4K', 'cbdoo.camera_etiquette_nom': 'UGREEN 4K'});
  const notes = (f) => f.corps('/poste/appareils').filter((c) => c.cam1.rebranchee);
  // the station's lock busy with a photo: every report answered 4 s later
  const nav = navigateur(appareils());
  const f = nav.ouvrir({appareils: true, stockage: stockage()});
  f.routes['/poste/appareils'] = () => ({status: 200, body: {ok: true}, tard: 4000});
  await nav.avancer(40000);
  assert.strictEqual(notes(f).length, 1, 'journaled once, not once a second until the answer came');
  // the station refuses the report that carries it: the note goes again with a later one, then never again
  const nav2 = navigateur(appareils());
  const g = nav2.ouvrir({appareils: true, stockage: stockage()});
  let refus = 0;
  g.routes['/poste/appareils'] = (a) => (JSON.parse(a.opts.body).cam1.rebranchee && refus++ === 0
    ? {status: 500, body: {detail: 'occupé'}} : null);
  await nav2.avancer(40000);
  assert.strictEqual(notes(g).length, 2, 'the failed one, then the one the station took');
  assert.strictEqual(notes(g)[1].cam1.rebranchee, 'caméra du colis retrouvée sur un autre port USB');
  sain(nav);
  sain(nav2);
});

test('guard 5: two devices with the name (or no name known): never a guess, the red screen says to choose it on the test page', async () => {
  const nav = navigateur([{deviceId: 'c7', label: 'UGREEN 4K'}, {deviceId: 'c8', label: 'UGREEN 4K'}]);
  const stockage = {...DEUX, 'cbdoo.camera_nom': 'UGREEN 4K', 'cbdoo.camera_etiquette_nom': 'UGREEN 4K'};
  const f = await enLigne(nav, {appareils: true, stockage});
  await nav.avancer(2000);
  assert.strictEqual(stockage['cbdoo.camera'], 'c1', 'nothing adopted');
  assert.ok(f.texte().includes('Caméra du poste introuvable : choisissez-la sur « Vérifier les appareils »'), f.texte());
  const nav2 = navigateur([{deviceId: 'c7', label: 'UGREEN 4K'}]);
  const g = await enLigne(nav2, {appareils: true, stockage: {'cbdoo.camera': 'c1'}});
  await nav2.avancer(2000);
  assert.ok(g.texte().includes('choisissez-la sur « Vérifier les appareils »'), 'no name known: no guess either');
  sain(nav);
  sain(nav2);
});

test('guard 5: « Réparer » on the laptop runs the fix there; the station\'s "reparer" topic runs it too, and closes a test page left open', async () => {
  const nav = navigateur([{deviceId: 'c2', label: 'UGREEN 4K'}]);
  const stockage = {...DEUX, 'cbdoo.camera_nom': 'UGREEN 4K', 'cbdoo.camera_etiquette_nom': 'UGREEN 4K'};
  const f = await enLigne(nav, {appareils: true, stockage});
  await nav.avancer(2000);
  assert.ok(f.texte().includes('STOP : caméra du colis indisponible'));
  nav.appareils.push({deviceId: 'c5', label: 'UGREEN 4K'});   // plugged with no devicechange heard
  f.clic(f.id('b-reparer'));
  await nav.avancer(2000);
  assert.strictEqual(f.appelsVers('/poste/appareils/reparer').length, 0, 'the laptop fixes itself, it asks nobody');
  assert.ok(enDirect(f, 0) && stockage['cbdoo.camera'] === 'c5' && !f.texte().includes('STOP'));
  nav.appareils = [{deviceId: 'c2', label: 'UGREEN 4K'}, {deviceId: 'c6', label: 'UGREEN 4K'}];
  f.el('#cam').srcObject.piste.finir();
  await nav.avancer(6000);
  assert.ok(f.texte().includes('STOP'), 'gone again, no devicechange heard: stopped by the 30 s or the failed reopen');
  f.sockets[0].message({topic: 'reparer'});   // « Réparer » touched on the tablet
  await nav.avancer(2000);
  assert.ok(enDirect(f, 0) && stockage['cbdoo.camera'] === 'c6' && !f.texte().includes('STOP'));
  f.pousser(etat(null, {test_ouvert: '16:00'}));
  await nav.avancer(100);
  f.sockets[0].message({topic: 'reparer'});
  await nav.avancer(100);
  assert.deepStrictEqual(f.corps('/poste/test/fermer'), [{qui: 'portable'}], '« Réparer » closes a test page left open');
  sain(nav);
});

test('guard 5, tablet: the red screen from E.appareils; « Réparer » asks the station; failed once for the label camera, « Continuer sans » is sent', async () => {
  const nav = navigateur();
  const bloquee = (i) => APPAREILS({['cam' + i]: {etat: 'bloquee', texte: 'Caméra ' + (i === 1 ? 'du poste' : "de l'étiquette") + ' débranchée : branchez-la', modifie: null}});
  const f = await enLigne(nav, {etat: etat(colis(PRET), {appareils: bloquee(1)})});
  assert.ok(f.texte().includes('STOP : caméra du colis indisponible') && f.texte().includes('Caméra du poste débranchée : branchez-la'));
  f.clic(f.id('b-reparer'));
  await nav.avancer(13000);
  assert.deepStrictEqual(f.corps('/poste/appareils/reparer'), [{qui: 'tablette'}]);
  assert.ok(!f.id('b-sans-etiquette'), 'camera 1 never gets « Continuer sans »');
  f.pousser(etat(colis(PRET), {appareils: bloquee(2)}));
  await nav.avancer(100);
  assert.ok(f.texte().includes("STOP : caméra de l'étiquette indisponible") && !f.id('b-sans-etiquette'));
  f.clic(f.id('b-reparer'));
  await nav.avancer(100);
  assert.ok(f.texte().includes('Réparation…'));
  await nav.avancer(12100);
  const b = f.id('b-sans-etiquette');
  assert.ok(b, 'still stopped 12 s later: « Continuer sans » offered');
  f.clic(b);
  await nav.avancer(100);
  assert.deepStrictEqual(f.corps('/poste/appareils/reparer').pop(), {sans_etiquette: true, qui: 'tablette'});
  f.pousser(etat(colis(PRET), {appareils: APPAREILS({cam2: {etat: 'aucune', texte: 'ignorée', modifie: null}})}));
  await nav.avancer(100);
  assert.ok(!f.texte().includes('STOP') && f.texte().includes('Prendre photo'), 'skipped: the parcel is back');
  sain(nav);
});

test('guard 5: the station\'s "reparer" with sans_etiquette lifts the label camera\'s stop on the laptop', async () => {
  const nav = navigateur();
  nav.cameras.comportement = (a) => (a.id === 'c2' ? {erreur: 'NotReadableError'} : 'ok');
  const f = await enLigne(nav, {appareils: true, stockage: {...DEUX},
    etat: etat(colis(Object.assign({}, PRET, {photo: '/photos/1.apercu.jpg', etiquette_attendue: true})))});
  await nav.avancer(6000);
  assert.ok(f.texte().includes("STOP : caméra de l'étiquette indisponible"));
  f.sockets[0].message({topic: 'reparer', sans_etiquette: true});
  await nav.avancer(1500);
  assert.ok(!f.texte().includes('STOP'));
  assert.strictEqual(dernier(f, '/poste/appareils').cam2.etat, 'aucune');
  sain(nav);
});

// -- guard 7: the morning check --------------------------------------------------------------------------------------
test('guard 7, laptop: the pedal press reports the pedal and judges a frame of each camera, one at a time, never a parcel photo', async () => {
  const nav = navigateur();
  const f = await enLigne(nav, {appareils: true, stockage: {...DEUX},
    etat: etat(null, {matin: MATIN({cam2: false}), appareils: APPAREILS()})});
  await nav.avancer(2000);
  const t = f.texte();
  assert.ok(t.includes('Contrôle du matin') && t.includes('Scannez un bac') && t.includes('Appuyez sur la pédale'), t);
  assert.ok(t.includes("Caméra de l'étiquette") && !t.includes('Montrez un QR'), 'no QR line while matin_qr is off');
  assert.ok(enDirect(f, 0));
  let ensemble = 0;
  f.appuyer();
  for (let k = 0; k < 40; k++) {
    await nav.avancer(250);
    if (f.el('#cam').srcObject && f.el('#cam2').srcObject) ensemble++;
  }
  assert.strictEqual(ensemble, 0, 'the two cameras streamed together');
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 0, 'no parcel photo');
  const etapes = f.corps('/poste/matin/etape');
  assert.deepStrictEqual(etapes.map((e) => [e.cle, e.ok]), [['pedale', true], ['cam1', true], ['cam2', true]]);
  assert.ok(nav.cameras.appels.some((a) => a.id === 'c2'), 'the label camera was switched on');
  assert.ok(enDirect(f, 0) && !f.el('#cam2').srcObject, 'camera 1 back for the QRs and the first parcel');
  assert.ok(f.appelsVers('/poste/matin/etape').every((a) => a.opts.headers['content-type'] === 'application/json'));
  f.pousser(etat(null, {matin: MATIN({scan: 'COM4', pedale: true, cam1: true, cam2: true}), appareils: APPAREILS()}));
  await nav.avancer(100);
  const t2 = f.texte();
  assert.ok(t2.includes('Douchette OK (COM4)') && t2.includes('Pédale OK') && t2.includes('Caméra du colis OK')
            && t2.includes("Caméra de l'étiquette OK"), t2);
  const vignettes = f.el('#screen').tous((n) => n.tagName === 'IMG');
  assert.strictEqual(vignettes.length, 2, 'the two frames judged, as thumbnails');
  assert.strictEqual(nav.orphelins().length, 0);
  sain(nav);
});

test('guard 7: camera 2 refusing 4K once still passes the morning check on 1080p, as at a real press 2 (review S3)', async () => {
  const nav = navigateur();
  let refus = 0;   // the 2026-10-04 hub case: the label camera refuses the 4K request, takes 1080p
  nav.cameras.comportement = (a) => (a.id === 'c2' && a.largeur === 3840 && refus++ === 0 ? {erreur: 'NotReadableError'} : 'ok');
  const f = await enLigne(nav, {appareils: true, stockage: {...DEUX}, etat: etat(null, {matin: MATIN({cam2: false})})});
  await nav.avancer(1000);
  f.appuyer();
  await nav.avancer(6000);
  const cam2 = f.corps('/poste/matin/etape').find((e) => e.cle === 'cam2');
  assert.ok(cam2 && cam2.ok === true, 'the label camera step passes: ' + JSON.stringify(cam2));
  assert.deepStrictEqual(nav.cameras.appels.filter((a) => a.id === 'c2').map((a) => a.largeur), [3840, 1920],
    '4K refused, then 1080p, as press 2 does');
  assert.ok(enDirect(f, 0) && !f.el('#cam2').srcObject, 'camera 1 back after the leg');
  assert.ok(!f.texte().includes('STOP'), 'no red screen: camera 2 is not wanted once its leg is over');
  assert.strictEqual(nav.orphelins().length, 0);
  sain(nav);
});

test('guard 7: a black frame or a flat one fails its line (mean luminance > 15/255 and spread > 4)', async () => {
  for (const [image, mot] of [[{moy: 8, ecart: 3}, 'image noire'], [{moy: 128, ecart: 1}, 'image uniforme'],
                              [{moy: 20, ecart: 6}, null]]) {
    const nav = navigateur();
    nav.image = image;
    const f = await enLigne(nav, {appareils: true, stockage: {'cbdoo.camera': 'c1'}, etat: etat(null, {matin: MATIN()})});
    await nav.avancer(1000);
    f.appuyer();
    await nav.avancer(5000);
    const cam1 = f.corps('/poste/matin/etape').find((e) => e.cle === 'cam1');
    assert.strictEqual(cam1.ok, !mot, JSON.stringify(image) + ' ' + JSON.stringify(cam1));
    if (mot) assert.ok(cam1.texte.includes(mot), cam1.texte);
    assert.ok(!f.corps('/poste/matin/etape').some((e) => e.cle === 'cam2'), 'no label camera step when the station expects none');
    sain(nav);
  }
});

test('guard 7: a line already ticked is not done again; a parcel open is never the morning check', async () => {
  const nav = navigateur();
  const f = await enLigne(nav, {appareils: true, stockage: {...DEUX},
    etat: etat(null, {matin: MATIN({pedale: true, cam1: true, cam2: false})})});
  await nav.avancer(1000);
  f.appuyer();
  await nav.avancer(5000);
  assert.deepStrictEqual(f.corps('/poste/matin/etape').map((e) => e.cle), ['cam2'], 'only the label camera, still to do');
  f.pousser(etat(colis(PRET), {matin: MATIN({cam2: false})}));   // a parcel open (left from the night before)
  await nav.avancer(1000);
  assert.ok(!f.texte().includes('Contrôle du matin'), 'shown on the scan screen only');
  f.appuyer();
  await nav.avancer(5000);
  assert.strictEqual(f.appelsVers('/poste/pedale').length, 1, 'with a parcel open the pedal takes its photo');
  sain(nav);
});

test('guard 7: QR frames go to /poste/qr during the QR line only (matin_qr on), with no parcel open', async () => {
  const nav = navigateur();
  const f = await enLigne(nav, {appareils: true, stockage: {'cbdoo.camera': 'c1'}, etat: etat(null, {matin: MATIN({qr: null})})});
  await nav.avancer(3000);
  assert.strictEqual(f.appelsVers('/poste/qr').length, 0, 'matin_qr off: no frame on the scan screen');
  f.pousser(etat(null, {matin: MATIN({qr: false})}));
  await nav.avancer(2000);
  assert.ok(f.appelsVers('/poste/qr').length >= 6, 'frames while the QR line waits');
  assert.ok(f.texte().includes('Montrez un QR de sachet à la caméra'));
  f.pousser(etat(null, {matin: MATIN({qr: true})}));
  await nav.avancer(300);
  const n = f.appelsVers('/poste/qr').length;
  await nav.avancer(2000);
  assert.strictEqual(f.appelsVers('/poste/qr').length, n, 'read: the frames stop');
  assert.ok(f.texte().includes('Lecture QR OK'));
  sain(nav);
});

test('guard 7, tablet: « Passer » after 30 s, asked first, then POST /poste/matin/passer; the laptop window closed is said', async () => {
  const nav = navigateur();
  const f = await enLigne(nav, {etat: etat(null, {matin: MATIN({cam2: false, qr: false}), appareils: APPAREILS({fenetre: false})})});
  const ouvrez = (f.texte().match(/Ouvrez « Poste d'expédition » sur le portable/g) || []).length;
  assert.strictEqual(ouvrez, 4, 'the pedal, both cameras and the QR lines say where to look');
  assert.ok(f.texte().includes('Scannez un bac'), 'the scan line does not need the laptop window');
  await nav.avancer(25000);
  assert.ok(!f.id('b-matin-passer'), 'not before 30 s');
  await nav.avancer(6000);
  f.clic(f.id('b-matin-passer'));
  await nav.avancer(100);
  assert.ok(f.texte().includes('Passer le contrôle ? Ce sera noté au journal.'));
  f.clic(f.id('b-matin-non'));
  await nav.avancer(100);
  assert.ok(!f.texte().includes('Passer le contrôle ?') && f.id('b-matin-passer'), '« Non » goes back');
  assert.strictEqual(f.appelsVers('/poste/matin/passer').length, 0);
  f.clic(f.id('b-matin-passer'));
  f.clic(f.id('b-matin-oui'));
  await nav.avancer(100);
  const [a] = f.appelsVers('/poste/matin/passer');
  assert.ok(a && a.opts.method === 'POST' && a.opts.headers['content-type'] === 'application/json');
  f.pousser(etat(null, {matin: null, appareils: APPAREILS()}));
  await nav.avancer(100);
  assert.ok(!f.texte().includes('Contrôle du matin') && f.texte().includes('Scannez un bac'));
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
      console.log('FAIL  ' + t.nom + '\n        ' + String((e && e.stack) || e).split('\n').slice(0, 3).join('\n        '));
    }
  }
  console.log(`\n${tests.length - echecs}/${tests.length} passed against ${PAGE}`);
  process.exit(echecs ? 1 : 0);
})();
