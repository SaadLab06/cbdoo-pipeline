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
 * And « ▶ Tout faire » (Lukas, 2026-11-13): one question at the start, then steps 2 to 5 by themselves (the
 * carrier labels 5 by 5 in bin order), a step-2 question waits for its « Continuer », a refused order or
 * « Arrêter » ends the run on that step's own screen, never aborting the request in flight, and « Reprendre
 * l'automatique » asks again before booking.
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

// one window of the page; routes: {prefix: (url, opts) => {status, body} or a promise of it (an answer held back),
// the first matching prefix answers; confirm: the page's confirm() (default: every question answered no)
function ouvrir(routes, {confirm = () => false} = {}) {
  const ids = {}, appels = [], envois = [], minuteurs = new Map();
  let seq = 0;
  const el = (id) => ids[id] || (ids[id] = new Noeud('div'));
  const document = {
    getElementById: el, createElement: (t) => new Noeud(t), querySelectorAll: () => [],
    addEventListener() {}, activeElement: null, visibilityState: 'visible',
  };
  const fetch = async (url, opts = {}) => {
    appels.push(url);
    if (opts.method === 'POST') envois.push({url, corps: JSON.parse(opts.body || 'null')});
    const p = Object.keys(routes).find((k) => url.startsWith(k));
    const rep = await (p ? routes[p](url, opts) : {status: 200, body: {ok: true}});
    const texte = typeof rep.body === 'string' ? rep.body : JSON.stringify(rep.body);
    return {ok: rep.status < 400, status: rep.status, json: async () => JSON.parse(texte), text: async () => texte};
  };
  const planifier = (fn, ms, chaque) => { minuteurs.set(++seq, {fn, ms, chaque}); return seq; };
  const ctx = vm.createContext({
    console, document, fetch, Event: class { constructor(t) { this.type = t; } },
    window: {addEventListener() {}, scrollTo() {}},
    setTimeout: (fn, ms) => planifier(fn, ms, false), setInterval: (fn, ms) => planifier(fn, ms, true),
    clearTimeout: (id) => minuteurs.delete(id), clearInterval: (id) => minuteurs.delete(id),
    confirm,
  });
  vm.runInContext(SRC, ctx, {filename: PAGE});
  return {
    el, appels, envois,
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
  assert.strictEqual(f.el('toutPile').hidden, true, 'no export yet: no « ▶ Tout faire »');
  reponse = horsLigne({version: null});   // the server did not know it this time
  f.el('verifier').onclick();
  await vider();
  assert.strictEqual(f.lire('versionA'), true, 'the version the page knew stays');
  assert.strictEqual(f.el('faireB').hidden, true);
  assert.ok(f.el('etat1').textContent.includes("Le PC n'a pas internet"));
  assert.strictEqual(f.el('toutPile').hidden, true, 'an export that cannot be read: no « ▶ Tout faire »');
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
  assert.strictEqual(f.el('toutPile').hidden, true, 'no « ▶ Tout faire » on a station that pastes by hand');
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

// -- « ▶ Tout faire » (Lukas, 2026-11-13) ------------------------------------------------------
const STOCK = {largeur: 74, hauteur: 58, dpi: 203};
const ORDRES = ['458921', '458922', '458923', '458924', '458925', '458926', '458927'];   // bins C21 to C27
const bacDe = (o) => 'C' + (21 + ORDRES.indexOf(o));
const reserve = (commandes) => ({ok: true, au_scan: false, rien_reserve: false, imprimees: commandes.length,
  imprimante: 'ZDesigner EXPÉDITION', rapport: '', refusees: [], problems: [],
  faites: commandes.map((commande) => ({commande, bac: bacDe(commande), transporteur: 'gls', suivi: 'XT' + commande, nouvelle: true}))});
// a version A station with one fresh export of 7 orders, each with a carrier; s = what it did, as the real one keeps it.
// extra: {route: (corps, s) => body or a promise of it}, asked before the defaults
function station(extra = {}, {actif = true} = {}) {
  const s = {prepare: false, creees: new Set()};
  const corps = (opts) => JSON.parse(opts.body || 'null');
  const repond = (route, defaut) => (url, opts) => {
    const b = extra[route] ? extra[route](corps(opts), s) : defaut(corps(opts));
    return Promise.resolve(b).then((body) => ({status: 200, body}));
  };
  return {s, routes: {
    '/etiquettes/export': repond('export', () => ({ok: true, version: 'A', export: 'orders-2026-11-13-09-12-00.xlsx',
      heure: '13/11 09:12', age_min: 2, commandes: 7, deja: s.prepare ? 7 : 0, deja_liste: [], premier_bac: 'C21',
      dernier_utilise: 'C20', ecartees: [], sav: {derniere: null, apres_export: false, non_verifiees: [], relu: true}})),
    '/etiquettes/apercu': repond('apercu', () => (s.prepare
      ? {etiquettes: ORDRES.map((o) => ({bac: bacDe(o), nom: 'SUPREME', categorie: 'CBD', batch: 4392, poids: 2, cle: bacDe(o), commande: o})),
         cree: '13/11 09:13', copie: '2026-11-13 0913 EXPORT ETIQUETTE.xlsx', imprimante: 'ZDesigner', stock: STOCK}
      : {etiquettes: [], stock: STOCK, cree: null})),
    '/etiquettes/reglages': repond('reglages', () => ({droite_mm: 0, bas_mm: 0})),
    '/etiquettes/tournee': repond('tournee', () => ({ok: true, tournee: null})),
    '/etiquettes/imprimer': repond('imprimer', () => ({ok: true, imprimees: 7})),
    '/etiquettes': repond('preparer', () => {   // last of the /etiquettes routes: the prefix of all of them
      s.prepare = true;
      return {ok: true, etiquettes: 7, commandes: 7, premier_bac: 'C21', dernier_bac: 'C27', site: 'ok', avertissements: [],
              tournee: {id: '2026-11-13 09:13:00', version: 'A'}};
    }),
    '/listing/imprimer': repond('planning', () => ({ok: true, pages: 3, postes: ['A', 'B', 'C'], imprimante: 'Imprimante Logistique'})),
    '/transporteur/etat': repond('etat', () => (!actif ? {ok: true, actif: false} : {ok: true, actif: true,
      imprimante: 'ZDesigner EXPÉDITION', reglages: {taille: 100, droite_mm: 0}, au_scan: false,
      commandes: ORDRES.map((commande) => ({commande, bac: bacDe(commande), transporteur: 'gls', creee: s.creees.has(commande),
                                            suivi: s.creees.has(commande) ? 'XT' + commande : '', statut: 'processing'}))})),
    '/transporteur/imprimer': repond('transporteur', (c) => { c.commandes.forEach((o) => s.creees.add(o)); return reserve(c.commandes); }),
  }};
}
const laisser = async () => { for (let i = 0; i < 300; i++) await new Promise((r) => setImmediate(r)); };
// what may go out only after the question: a paste, a print, a booking
const ACTIONS = ['/etiquettes', '/etiquettes/imprimer', '/listing/imprimer', '/transporteur/imprimer'];
const actions = (f) => f.envois.filter((e) => ACTIONS.includes(e.url));
const lignes = (f) => f.el('piloteListe').enfants.map((li) => li.className).join(' ');

test('« ▶ Tout faire »: one question, then steps 2 to 5 by themselves, 5 by 5 in bin order, to the end screen', async () => {
  const questions = [], {routes} = station();
  const f = ouvrir(routes, {confirm: (q) => { questions.push(q); return true; }});
  await vider();
  assert.strictEqual(f.el('toutPile').hidden, false, 'shown on a fresh export (version A, « pret »)');
  assert.strictEqual(f.el('pilote').hidden, true, 'no panel before a run');
  await f.el('tout').onclick(); await f.el('binOui').onclick();
  await laisser();
  assert.strictEqual(questions.length, 1, 'ONE question for the whole run: ' + questions.join(' | '));
  assert.ok(questions[0].startsWith('Tout lancer pour 7 commandes, premier bac C21 ? Le poste va : préparer les étiquettes, ' +
            'imprimer les étiquettes des sachets, imprimer le planning, puis CRÉER ET PAYER les étiquettes transporteur ' +
            'de ces commandes (Chronopost, Colissimo, GLS) et les imprimer.'), questions[0]);
  assert.deepStrictEqual(actions(f).map((e) => e.url),
    ['/etiquettes', '/etiquettes/imprimer', '/listing/imprimer', '/transporteur/imprimer', '/transporteur/imprimer']);
  const [prep, sachets, planning, lot1, lot2] = actions(f).map((e) => e.corps);
  assert.strictEqual(prep.premier_bac, 'C21');
  assert.strictEqual(prep.page, 2, 'the page that can ask');
  assert.strictEqual(sachets.lignes, null, 'every sticker');
  assert.strictEqual(sachets.copie, '2026-11-13 0913 EXPORT ETIQUETTE.xlsx', 'the file this round prepared');
  assert.strictEqual(planning.export, new Date().toLocaleDateString('fr-FR', {day: '2-digit', month: '2-digit'}), "today's number");
  assert.strictEqual(JSON.stringify(lot1), JSON.stringify({commandes: ORDRES.slice(0, 5), creer: true}));
  assert.strictEqual(JSON.stringify(lot2), JSON.stringify({commandes: ORDRES.slice(5), creer: true}));
  // done as by hand: the end screen, every step green, the station's round closed
  assert.strictEqual(f.lire('etape'), 6);
  assert.strictEqual(f.lire('[...fait].sort().join()'), '1,2,3,4,5');
  assert.strictEqual(f.lire('termine'), true);
  assert.deepStrictEqual(f.envois.filter((e) => e.url === '/etiquettes/tournee').map((e) => JSON.stringify(e.corps)),
                         [JSON.stringify({id: '2026-11-13 09:13:00', fini: true})]);
  // the panel: one line per step, all done, and the summary
  assert.strictEqual(f.el('pilote').hidden, false);
  assert.strictEqual(lignes(f), 'fait fait fait fait fait');
  assert.ok(f.el('piloteListe').textContent.includes('transporteur 7 / 7'), f.el('piloteListe').textContent);
  assert.strictEqual(f.el('piloteEtat').textContent,
                     'Terminé : 7 étiquettes envoyées à la Zebra, planning imprimé (3 pages), transporteur 7 / 7');
  assert.strictEqual(f.el('piloteStop').hidden, true);
  assert.strictEqual(f.el('piloteReprendre').hidden, true);
  assert.strictEqual(f.el('toutPile').hidden, true, 'prepared: no second run on it');
  assert.strictEqual(f.el('manque6').textContent.trim(), '', 'no hole');
});

test('« ▶ Tout faire » on a station without carrier labels: the question says nothing of them, nothing is booked', async () => {
  const questions = [], {routes} = station({}, {actif: false});
  const f = ouvrir(routes, {confirm: (q) => { questions.push(q); return true; }});
  await vider();
  await f.el('tout').onclick(); await f.el('binOui').onclick();
  await laisser();
  assert.strictEqual(questions.length, 1);
  assert.ok(questions[0].endsWith('imprimer les étiquettes des sachets, puis imprimer le planning.') && !questions[0].includes('PAYER'),
            questions[0]);
  assert.deepStrictEqual(actions(f).map((e) => e.url), ['/etiquettes', '/etiquettes/imprimer', '/listing/imprimer']);
  assert.strictEqual(f.lire('etape'), 6);
  assert.strictEqual(lignes(f), 'fait fait fait fait');
});

test('« ▶ Tout faire »: no answer to the question, nothing moves', async () => {
  const {routes} = station();
  const f = ouvrir(routes);   // confirm() says no
  await vider();
  await f.el('tout').onclick(); await f.el('binOui').onclick();
  await laisser();
  assert.deepStrictEqual(actions(f), []);
  assert.strictEqual(f.lire('etape'), 1);
  assert.strictEqual(f.lire('auto'), null);
  assert.strictEqual(f.el('pilote').hidden, true);
});

test('« ▶ Tout faire »: a step-2 question pauses the run on its form, its « Continuer » goes on by itself', async () => {
  const questions = [];
  let fois = 0;
  const {routes} = station({preparer: (c, s) => {
    if (!fois++) return {ok: false, problems: ['Il manque le batch'], avertissements: [],
      completer: [{cle: 'SUPREME|2', produit: 'SUPREME 50%', bacs: ['C21'], champs: ['batch'], proposes: {batch: ''}}]};
    s.prepare = true;
    return {ok: true, etiquettes: 7, commandes: 7, premier_bac: 'C21', dernier_bac: 'C27', site: 'ok', avertissements: [],
            tournee: {id: '2026-11-13 09:13:00', version: 'A'}};
  }});
  const f = ouvrir(routes, {confirm: (q) => { questions.push(q); return true; }});
  await vider();
  await f.el('tout').onclick(); await f.el('binOui').onclick();
  await laisser();
  assert.deepStrictEqual(actions(f).map((e) => e.url), ['/etiquettes'], 'waits: nothing printed, nothing booked');
  assert.strictEqual(f.lire('etape'), 2, "today's form, on step 2");
  assert.strictEqual(f.el('suite').hidden, false);
  assert.ok(f.el('suiteTitre').textContent.includes('Il manque des informations pour 1 produit'));
  assert.strictEqual(f.lire('auto.marche'), true, 'the run still exists, it waits');
  assert.ok(lignes(f).startsWith('fait vous attente'), lignes(f));
  assert.ok(f.el('piloteListe').textContent.includes('« Continuer avec ces informations »'), f.el('piloteListe').textContent);
  assert.strictEqual(f.el('piloteStop').hidden, false, '« Arrêter » while it waits');
  await f.el('continuer').onclick();
  await laisser();
  assert.strictEqual(questions.length, 1, 'no second question');
  assert.deepStrictEqual(actions(f).map((e) => e.url),
    ['/etiquettes', '/etiquettes', '/etiquettes/imprimer', '/listing/imprimer', '/transporteur/imprimer', '/transporteur/imprimer']);
  assert.strictEqual(f.lire('etape'), 6);
  assert.ok(f.el('piloteEtat').textContent.startsWith('Terminé'), f.el('piloteEtat').textContent);
});

test('« ▶ Tout faire »: a refused order stops the run on step 5; « Reprendre l\'automatique » asks again with the count', async () => {
  const questions = [];
  let fois = 0;
  const {routes} = station({transporteur: (c, s) => {
    if (fois++ !== 1) { c.commandes.forEach((o) => s.creees.add(o)); return reserve(c.commandes); }
    s.creees.add('458927');   // the second batch: C26 refused (no route), C27 booked and printed
    return Object.assign(reserve(['458927']), {ok: false, refusees: [{commande: '458926', bac: 'C26', raison: 'CURL error 30312 : Aucune route → rien de réservé'}],
                                               problems: ['C26 · 458926 : CURL error 30312 : Aucune route → rien de réservé']});
  }});
  const f = ouvrir(routes, {confirm: (q) => { questions.push(q); return true; }});
  await vider();
  await f.el('tout').onclick(); await f.el('binOui').onclick();
  await laisser();
  assert.strictEqual(f.lire('etape'), 5, "step 5's own screen");
  assert.strictEqual(f.lire('[...fait].sort().join()'), '1,2,3,4', 'everything done marked done, step 5 not');
  assert.strictEqual(f.lire('auto.marche'), false);
  assert.ok(f.el('piloteEtat').textContent.startsWith("Arrêté à l'étape 5 : vérifiez la liste avant de recommencer (C26 · 458926"),
            f.el('piloteEtat').textContent);
  assert.strictEqual(lignes(f), 'fait fait fait fait pb');
  assert.ok(f.el('tres').textContent.includes('458926'), "today's message: " + f.el('tres').textContent);
  assert.ok(f.el('manque5').textContent.includes('Commande #458926 · Bac C26'), f.el('manque5').textContent);
  assert.strictEqual(f.el('piloteReprendre').hidden, false);
  assert.strictEqual(f.el('piloteStop').hidden, true);
  // fixed on the site: the run goes on from step 5, after a question with what it will book
  await f.el('piloteReprendre').onclick();
  await laisser();
  assert.strictEqual(questions.length, 2);
  assert.strictEqual(questions[1], "Reprendre l'automatique ? Le poste va CRÉER ET PAYER les étiquettes transporteur de " +
                                   '1 commande (Chronopost, Colissimo, GLS) et les imprimer.');
  assert.strictEqual(JSON.stringify(actions(f).pop().corps), JSON.stringify({commandes: ['458926'], creer: true}));
  assert.strictEqual(f.lire('etape'), 6);
  assert.strictEqual(f.lire('fait.has(5)'), true);
  // printed after C27: out of the pile, said on the end screen as after a click
  assert.ok(f.el('piloteEtat').textContent.startsWith('Terminé') && f.el('piloteEtat').textContent.endsWith("Lisez l'écran de fin."),
            f.el('piloteEtat').textContent);
  assert.ok(f.el('manque6').textContent.includes('imprimée à part'), f.el('manque6').textContent);
});

test('« ▶ Tout faire »: « Arrêter » waits for the booking in flight, then books nothing more', async () => {
  let lacher;
  const tenue = new Promise((r) => { lacher = r; });
  const {routes} = station({transporteur: (c, s) => tenue.then(() => { c.commandes.forEach((o) => s.creees.add(o)); return reserve(c.commandes); })});
  const f = ouvrir(routes, {confirm: () => true});
  await vider();
  await f.el('tout').onclick(); await f.el('binOui').onclick();
  await laisser();
  assert.strictEqual(actions(f).filter((e) => e.url === '/transporteur/imprimer').length, 1, 'the first batch is in flight');
  assert.ok(f.el('piloteListe').textContent.includes('transporteur 0 / 7'), f.el('piloteListe').textContent);
  // the orders the run will still book are no holes while it runs
  assert.ok(!f.lire('manquantes5().map((c) => c.commande).join()').includes('458926'));
  f.el('piloteStop').onclick();
  assert.strictEqual(f.lire('auto.stop'), true);
  assert.ok(f.el('piloteEtat').textContent.startsWith('Arrêt demandé'), f.el('piloteEtat').textContent);
  assert.strictEqual(f.el('piloteStop').disabled, true);
  lacher();
  await laisser();
  assert.strictEqual(actions(f).filter((e) => e.url === '/transporteur/imprimer').length, 1, 'no second batch');
  assert.strictEqual(f.lire('enPlace5.size'), 5, 'the batch in flight was never aborted: its labels count');
  assert.strictEqual(f.el('piloteEtat').textContent, "Arrêté à l'étape 5 : arrêté par vous");
  assert.strictEqual(lignes(f), 'fait fait fait fait arret');
  assert.strictEqual(f.lire('etape'), 5);
  assert.strictEqual(f.lire('fait.has(5)'), false);
  assert.strictEqual(f.lire('file5.size'), 0);
  const m = f.el('manque5').textContent;
  assert.ok(m.includes('Commande #458926') && m.includes('Commande #458927') && !m.includes('458925'), 'holes again: ' + m);
  assert.deepStrictEqual(f.lire('aCreer').join(), '458926,458927', 'the list read again: the step\'s own button books the rest');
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

test('« ▶ Tout faire » proposes the first bin: « Oui » takes it, « Changer le bac » asks again before using another', async () => {
  // Saad, 2026-11-17: the run never takes the bin by itself
  const questions = [], {routes} = station();
  const f = ouvrir(routes, {confirm: (q) => { questions.push(q); return true; }});
  await vider();
  await f.el('tout').onclick();
  await laisser();
  assert.strictEqual(f.el('binBox').hidden, false, 'the bin question first');
  assert.ok(f.el('binTexte').textContent.includes('Premier bac proposé par le poste : C21'), f.el('binTexte').textContent);
  assert.strictEqual(f.el('binOui').textContent.trim(), 'Oui, C21');
  assert.strictEqual(questions.length, 0, 'nothing asked, nothing sent before a choice');
  assert.strictEqual(actions(f).length, 0);
  f.el('binChanger').onclick();
  assert.strictEqual(f.el('binAutreLigne').hidden, false, 'the other bin to type');
  f.el('binAutre').value = ' a01 ';
  await f.el('binValider').onclick();
  await laisser();
  assert.strictEqual(questions[0], 'Voulez-vous vraiment changer le premier bac ? Le poste propose C21, vous mettez A01.');
  assert.ok(questions[1].startsWith('Tout lancer pour 7 commandes, premier bac A01 ?'), questions[1]);
  assert.strictEqual(actions(f)[0].corps.premier_bac, 'A01', 'the run pastes with the bin chosen');
  assert.strictEqual(f.el('binBox').hidden, true);
});

test('« Changer le bac » answered no: nothing runs, the proposed bin stays', async () => {
  const questions = [], {routes} = station();
  const f = ouvrir(routes, {confirm: (q) => { questions.push(q); return false; }});
  await vider();
  await f.el('tout').onclick();
  await laisser();
  f.el('binChanger').onclick();
  f.el('binAutre').value = 'A01';
  await f.el('binValider').onclick();
  await laisser();
  assert.deepStrictEqual(questions, ['Voulez-vous vraiment changer le premier bac ? Le poste propose C21, vous mettez A01.']);
  assert.strictEqual(actions(f).length, 0, 'nothing pasted, printed or booked');
  assert.strictEqual(f.el('premier').value, 'C21');
});


test('step 5: « Au poste » reprints a carrier label on the bench Zebra, to compare the two printers', async () => {
  // Lukas, 2026-11-17: "print some in both printers to compare size"
  const deux = {ok: true, actif: true, imprimante: 'ZDesigner EXPEDITION', imprimante_poste: 'ZDesigner EXPEDITION POSTE',
                reglages: {taille: 92, droite_mm: 3}, au_scan: true,
                commandes: [{commande: '461919', bac: 'A48', transporteur: 'gls', creee: true, suivi: 'XT1', statut: 'processing'}]};
  for (const [etat, voulu] of [[deux, true], [{...deux, imprimante_poste: 'ZDesigner EXPEDITION'}, false]]) {
    const {routes} = station({etat: () => etat, transporteur: () => ({ok: true, imprimees: 1, faites: []})});
    const f = ouvrir(routes);
    await vider();
    f.lire('allerA(5)');
    await laisser();
    const boutons = f.el('tliste').enfants.flatMap((tr) => tr.enfants).flatMap((td) => td.enfants)
                      .filter((n) => n.tagName === 'BUTTON');
    const poste = boutons.find((b) => b.textContent.trim() === 'Au poste');
    assert.strictEqual(!!poste, voulu, 'only when the bench has its own Zebra');
    if (!poste) continue;
    await poste.onclick();
    await laisser();
    const envoi = f.envois.filter((e) => e.url === '/transporteur/imprimer').pop();
    assert.deepStrictEqual(envoi.corps, {commandes: ['461919'], creer: false, sur_poste: true});
    await boutons.find((b) => b.textContent.trim() === 'Réimprimer').onclick();
    await laisser();
    assert.deepStrictEqual(f.envois.filter((e) => e.url === '/transporteur/imprimer').pop().corps,
                           {commandes: ['461919'], creer: false}, '« Réimprimer » stays on the main printer');
  }
});

test('step 5: the bench Zebra has its own size and shift line, saved with « Enregistrer »', async () => {
  // Saad, 2026-11-17: 92 % +3 mm is right on the main Zebra, the bench's one leaves space
  const etat = {ok: true, actif: true, imprimante: 'ZDesigner EXPEDITION', imprimante_poste: 'ZDesigner EXPEDITION POSTE',
                reglages: {taille: 92, droite_mm: 3, taille_poste: 92, droite_mm_poste: 3}, au_scan: true, commandes: []};
  for (const [e, voulu] of [[etat, true], [{...etat, imprimante_poste: 'ZDesigner EXPEDITION'}, false]]) {
    const {routes} = station({etat: () => e});
    routes['/transporteur/reglages'] = (url, opts) => ({status: 200, body: {ok: true, ...JSON.parse(opts.body)}});
    const f = ouvrir(routes);
    await vider();
    f.lire('allerA(5)');
    await laisser();
    assert.strictEqual(f.el('rposte').hidden, !voulu, 'only with a second Zebra');
    if (!voulu) continue;
    assert.strictEqual(String(f.el('rtailleP').value), '92');
    f.el('rtailleP').value = '100';
    f.el('rdroiteP').value = '-2';
    await f.el('renreg').onclick();
    await laisser();
    const envoi = f.envois.filter((x) => x.url === '/transporteur/reglages').pop();
    assert.deepStrictEqual(envoi.corps, {taille: 92, droite_mm: 3, taille_poste: 100, droite_mm_poste: -2});
    assert.ok(f.el('rres').textContent.includes('ZDesigner EXPEDITION POSTE : 100 %, -2 mm'), f.el('rres').textContent);
    // each line names the printer it sets (Saad, 2026-11-17: "which one?")
    assert.strictEqual(f.el('rnom').textContent, 'ZDesigner EXPEDITION');
    assert.strictEqual(f.el('rnomP').textContent, 'ZDesigner EXPEDITION POSTE');
  }
});
