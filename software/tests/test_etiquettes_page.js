/**
 * « Étiquettes du jour » (web/etiquettes.html) with no browser: its script runs in a vm against a fake
 * clock, a fake fetch and a tiny DOM. Pins the 2026-10-12 fixes for "a laptop without internet showed
 * « le poste a répondu 500 », then told the team to paste by hand":
 *   - versionA starts unknown (null) and an answer that fails never turns it into B: the paste-by-hand
 *     steps (#faireB) show only when the station said B;
 *   - the station's « pas d'internet » answer (sans_internet) is said as it is, without « envoyez-la à
 *     Saad »; an HTTP error says what the station answered with it;
 *   - step 5 stays in the bar while its state is unknown, and an ok:false from /transporteur/etat asks
 *     again every 15 s instead of waiting for « Actualiser ».
 *
 *   node software/tests/test_etiquettes_page.js [path/to/etiquettes.html]
 */
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const PAGE = path.resolve(process.argv[2] || path.join(__dirname, '..', 'web', 'etiquettes.html'));
const SRC = (() => {
  const scripts = [...fs.readFileSync(PAGE, 'utf8').matchAll(/<script>([\s\S]*?)<\/script>/g)];
  return scripts[scripts.length - 1][1];
})();

// what the station says on a laptop that cannot reach Google (api._hors_ligne + button.SansInternet)
const MESSAGE = "Le PC n'arrive pas à joindre Google : vérifiez son Wi-Fi ou la Livebox (google.fr doit s'ouvrir " +
  "sur ce PC). Rien n'est perdu : ne redémarrez pas le poste et ne collez rien à la main. Quand internet revient, " +
  "cliquez sur « Chercher l'export à nouveau » (ou recliquez sur le même bouton).";
const horsLigne = (extra) => Object.assign({ok: false, sans_internet: true, titre: "Le PC n'a pas internet",
                                            problems: [MESSAGE], version: null}, extra);

// -- a tiny DOM: nodes and text, nothing rendered --------------------------------------------
class Noeud {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.enfants = [];
    this._texte = '';
    this.className = '';
    this.hidden = false;
    this.disabled = false;
    this.value = '';
    this.dataset = {};
    this.style = {};
    this.classList = {toggle() {}, add() {}, remove() {}};
  }
  get textContent() { return [this._texte, ...this.enfants.map((e) => e.textContent)].join(' '); }
  set textContent(v) { this._texte = String(v); this.enfants = []; }
  append(...xs) { for (const x of xs) this.enfants.push(typeof x === 'string' ? Object.assign(new Noeud('#text'), {_texte: x}) : x); }
  setAttribute() {}
  addEventListener() {}
  dispatchEvent() {}
  focus() {}
  select() {}
  querySelector() { return null; }
  querySelectorAll() { return []; }
  insertRow() { const r = new Noeud('tr'); r.insertCell = () => { const c = new Noeud('td'); r.append(c); return c; }; this.append(r); return r; }
}

const vider = async () => { for (let i = 0; i < 5; i++) await new Promise((r) => setImmediate(r)); };

// one window of the page; routes: {prefix: (url, opts) => {status, body}}, the first matching prefix answers
function ouvrir(routes) {
  const ids = {}, appels = [], minuteurs = new Map();
  let seq = 0;
  const el = (id) => ids[id] || (ids[id] = new Noeud('div'));
  const document = {
    getElementById: el, createElement: (t) => new Noeud(t), querySelectorAll: () => [],
    addEventListener() {}, activeElement: null, visibilityState: 'visible',
  };
  const fetch = (url, opts = {}) => {
    appels.push(url);
    const p = Object.keys(routes).find((k) => url.startsWith(k));
    const rep = p ? routes[p](url, opts) : {status: 200, body: {ok: true}};
    const texte = typeof rep.body === 'string' ? rep.body : JSON.stringify(rep.body);
    return Promise.resolve({ok: rep.status < 400, status: rep.status,
                            json: async () => JSON.parse(texte), text: async () => texte});
  };
  const planifier = (fn, ms, chaque) => { minuteurs.set(++seq, {fn, ms, chaque}); return seq; };
  const ctx = vm.createContext({
    console, document, fetch, Event: class { constructor(t) { this.type = t; } },
    window: {addEventListener() {}, scrollTo() {}},
    setTimeout: (fn, ms) => planifier(fn, ms, false), setInterval: (fn, ms) => planifier(fn, ms, true),
    clearTimeout: (id) => minuteurs.delete(id), clearInterval: (id) => minuteurs.delete(id),
    confirm: () => false,
  });
  vm.runInContext(SRC, ctx, {filename: PAGE});
  return {
    el, appels,
    lire: (expr) => vm.runInContext(expr, ctx),   // the page's own `let`s, as its script sees them
    // the pending one-shot timers of `ms` (setInterval's 15 s tick is not one): fire them, as the clock would
    async declencher(ms) {
      const dus = [...minuteurs].filter(([, m]) => !m.chaque && m.ms === ms);
      for (const [id, m] of dus) { minuteurs.delete(id); m.fn(); }
      await vider();
      return dus.length;
    },
  };
}

// what the page reads at its opening, besides the export and the carrier state
const COMMUNES = {
  '/etiquettes/apercu': () => ({status: 200, body: {etiquettes: [], stock: {largeur: 74, hauteur: 58, dpi: 203}, cree: null}}),
  '/etiquettes/reglages': () => ({status: 200, body: {droite_mm: 0, bas_mm: 0}}),
};

const tests = [];
const test = (nom, f) => tests.push({nom, f});

test('a page opened on a laptop without internet: never the version B steps, the cause said plainly, step 5 kept', async () => {
  const f = ouvrir(Object.assign({}, COMMUNES, {
    '/etiquettes/export': () => ({status: 200, body: horsLigne()}),   // a version B station's config: unknown
    '/transporteur/etat': () => ({status: 200, body: horsLigne({actif: true})}),
  }));
  await vider();
  assert.strictEqual(f.lire('versionA'), null, 'versionA stays unknown, never B for want of an answer');
  assert.strictEqual(f.el('faireB').hidden, true, '« Collez l\'export dans la feuille » never shows');
  assert.strictEqual(f.el('faireA').hidden, false);
  const e = f.el('etat1');
  assert.strictEqual(e.className, 'msg err');
  assert.ok(e.textContent.includes("Le PC n'a pas internet") && e.textContent.includes('Livebox'), e.textContent);
  assert.ok(!e.textContent.includes('envoyez-la à Saad'), 'nobody can fix the internet from afar');
  assert.strictEqual(f.el('verifier').hidden, false, '« Chercher l\'export à nouveau », as the message says');
  assert.strictEqual(f.el('go').disabled, true, '« Préparer » never runs blind');
  // step 5: in the bar, said, and asked again by itself every 15 s while the station says it is on
  assert.strictEqual(f.lire('etapes().length'), 5);
  assert.ok(f.el('numero').textContent.includes('/ 5'), f.el('numero').textContent);
  assert.ok(f.el('terr').textContent.includes("Le PC n'a pas internet"), f.el('terr').textContent);
  assert.ok(f.el('terr').textContent.includes('toute seule') && !f.el('terr').textContent.includes('Saad'));
  const avant = f.appels.filter((u) => u === '/transporteur/etat').length;
  assert.strictEqual(await f.declencher(15000), 1, 'one retry pending');
  assert.strictEqual(f.appels.filter((u) => u === '/transporteur/etat').length, avant + 1, 'asked again');
  assert.strictEqual(await f.declencher(15000), 1, 'and again while it fails');
});

test('a station that said A keeps its steps when the next read fails, and comes back by itself', async () => {
  let reponse = {ok: true, version: 'A', export: null, problems: ['aucun export'], sav: null};
  let transp = horsLigne({actif: true});
  const f = ouvrir(Object.assign({}, COMMUNES, {
    '/etiquettes/export': () => ({status: 200, body: reponse}),
    '/transporteur/etat': () => ({status: 200, body: transp}),
  }));
  await vider();
  assert.strictEqual(f.lire('versionA'), true);
  reponse = horsLigne({version: null});   // the server did not know it this time
  f.el('verifier').onclick();
  await vider();
  assert.strictEqual(f.lire('versionA'), true, 'the version the page knew stays');
  assert.strictEqual(f.el('faireB').hidden, true);
  assert.ok(f.el('etat1').textContent.includes("Le PC n'a pas internet"));
  transp = {ok: true, actif: true, imprimante: 'ZDesigner EXPÉDITION', reglages: {taille: 100, droite_mm: 0},
            commandes: [{commande: '458910', bac: 'C13', transporteur: 'gls', creee: false, suivi: '', statut: ''}]};
  await f.declencher(15000);   // internet is back: step 5 fills in with nobody touching it
  assert.ok(f.el('tinfo').textContent.includes('1 commande dans la feuille'), f.el('tinfo').textContent);
  assert.strictEqual(f.el('terr').textContent.trim(), '');
  assert.strictEqual(await f.declencher(15000), 0, 'no retry once it answers');
});

test('a bare 500 from an older station: what it answered is said, and still no version B steps', async () => {
  const f = ouvrir(Object.assign({}, COMMUNES, {
    '/etiquettes/export': () => ({status: 500, body: 'Internal Server Error'}),
    '/transporteur/etat': () => ({status: 500, body: {detail: 'TransportError'}}),
  }));
  await vider();
  assert.strictEqual(f.lire('versionA'), null);
  assert.strictEqual(f.el('faireB').hidden, true);
  assert.ok(f.el('etat1').textContent.includes('le poste a répondu 500 : Internal Server Error'), f.el('etat1').textContent);
  assert.strictEqual(f.lire('etapes().length'), 5, 'never answered: step 5 stays');
  assert.strictEqual(await f.declencher(15000), 1, 'and it is asked again');
});

test('step 5 before the station has said whether it makes carrier labels: said, never an empty button; « off » then lands on the last step', async () => {
  // verify2 pages-js#4: an empty disabled button and no word; then actif:false gave « Étape 0 / 4 » and
  // « Étape suivante » went back to step 1
  let transp = {status: 500, body: {detail: 'Internal Server Error'}};
  const f = ouvrir(Object.assign({}, COMMUNES, {
    '/etiquettes/export': () => ({status: 200, body: {ok: true, version: 'A', export: null, problems: ['aucun export'], sav: null}}),
    '/transporteur/etat': () => transp,
  }));
  await vider();
  f.lire('allerA(5)');   // the « 5 · Transporteur » chip
  assert.strictEqual(f.lire('etape'), 5);
  assert.strictEqual(f.el('tcreer').textContent, 'Créer et imprimer', 'the button says what it is');
  assert.strictEqual(f.el('tcreer').disabled, true);
  const t = f.el('terr').textContent;
  assert.ok(t.includes("Le poste n'a pas encore répondu pour les étiquettes transporteur") && t.includes('Actualiser'), t);
  assert.ok(t.includes('500'), 'what the station answered: ' + t);
  // it answers: no carrier labels on this station, so step 5 does not exist; the last step, never step 1
  transp = {status: 200, body: {ok: true, actif: false}};
  await f.declencher(15000);
  assert.strictEqual(f.lire('etapes().length'), 4);
  assert.strictEqual(f.lire('etape'), 4);
  assert.strictEqual(f.el('numero').textContent, 'Étape 4 / 4');
  assert.strictEqual(f.el('suivant').textContent, 'Terminer ✓');
  assert.strictEqual(f.el('terr').textContent.trim(), '', 'the waiting line goes');
});

test('a station that says B still gets the paste-by-hand steps, and one without carrier labels 4 steps', async () => {
  const f = ouvrir(Object.assign({}, COMMUNES, {
    '/etiquettes/export': () => ({status: 200, body: {ok: true, version: 'B'}}),
    '/transporteur/etat': () => ({status: 200, body: {ok: true, actif: false}}),
  }));
  await vider();
  assert.strictEqual(f.lire('versionA'), false);
  assert.strictEqual(f.el('faireB').hidden, false);
  assert.strictEqual(f.el('faireA').hidden, true);
  assert.strictEqual(f.lire('etapes().length'), 4);
  assert.strictEqual(await f.declencher(15000), 0, 'off: nothing to ask again');
});

test('a step that needs Google says « pas d\'internet », never « vérifiez l\'imprimante »', async () => {
  const f = ouvrir(Object.assign({}, COMMUNES, {
    '/etiquettes/export': () => ({status: 200, body: {ok: true, version: 'A', export: null, problems: [], sav: null}}),
    '/transporteur/etat': () => ({status: 200, body: {ok: true, actif: false}}),
    '/listing/imprimer': () => ({status: 200, body: horsLigne({version: 'A', problems: ['Planning impossible : ' + MESSAGE]})}),
  }));
  await vider();
  await f.el('plan').onclick();
  await vider();
  const t = f.el('planres').textContent;
  assert.ok(t.includes("Le PC n'a pas internet") && t.includes('Planning impossible'), t);
  assert.ok(!t.includes('Imprimante Logistique est allumée') && !t.includes('Saad'), t);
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
