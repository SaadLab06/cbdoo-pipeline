/**
 * « Étiquettes du jour » (web/etiquettes.html) with no browser: its script runs in a vm against a fake
 * station (fetch), a fake localStorage and a tiny DOM. Pins bug 6 (Lukas 9 Oct, Michal 12 Oct: a restart or
 * a reload lost the round, and the reloaded page said « Cet export est déjà fait »):
 *   - the station's saved round of today (GET /etiquettes/tournee) is OFFERED at the opening, whatever export
 *     is newest in Downloads, and nothing moves until « Reprendre là où j'en étais » is clicked;
 *   - resuming puts back the step chips, the step the team was on and the carrier refusals (the hole guard),
 *     and never prepares, books nor prints anything by itself;
 *   - the page keeps its own copy in localStorage (the step it was on, a round it finished), a convenience
 *     only: the station's answer wins;
 *   - « Ne fermez pas cette fenêtre pendant une tournée », and « Le poste ne répond pas » never says to close it.
 *
 *   node software/tests/test_etiquettes_reprise_page.js [path/to/etiquettes.html]
 */
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const PAGE = path.resolve(process.argv[2] || path.join(__dirname, '..', 'web', 'etiquettes.html'));
const HTML = fs.readFileSync(PAGE, 'utf8');
const SRC = [...HTML.matchAll(/<script>([\s\S]*?)<\/script>/g)].pop()[1];

// -- a tiny DOM: nodes and text, nothing rendered --------------------------------------------
class Noeud {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.enfants = [];
    this._texte = '';
    this.className = '';
    this.dataset = {};
    this.style = {};
    this.hidden = false;
    this.disabled = false;
    this.value = '';
    this.parent = null;
  }
  get textContent() { return [this._texte, ...this.enfants.map((e) => e.textContent)].join(' '); }
  set textContent(v) { this._texte = String(v); this.enfants = []; }
  get classList() {
    const n = this, les = () => n.className.split(/\s+/).filter(Boolean);
    return {
      contains: (c) => les().includes(c),
      toggle: (c, oui) => {
        const on = oui === undefined ? !les().includes(c) : !!oui;
        n.className = les().filter((x) => x !== c).concat(on ? [c] : []).join(' ');
        return on;
      },
    };
  }
  append(...xs) {
    for (const x of xs) {
      const n = typeof x === 'string' ? Object.assign(new Noeud('#text'), {_texte: x}) : x;
      n.parent = this;
      this.enfants.push(n);
    }
  }
  setAttribute() {}
  addEventListener() {}
  focus() {}
  select() {}
  querySelectorAll() { return []; }
  querySelector() { return null; }
  insertRow() { const r = new Noeud('tr'); r.insertCell = () => { const c = new Noeud('td'); r.append(c); return c; }; this.append(r); return r; }
}

// -- the page, its station, its storage --------------------------------------------------------
const rejets = [];   // each window's list: a rejection nobody caught lands in all of them
process.on('unhandledRejection', (e) => { for (const l of rejets) l.push(e); });
const vider = async () => { for (let i = 0; i < 12; i++) await new Promise((r) => setImmediate(r)); };

function stockage(initial = {}) {   // the Chrome app profile's localStorage, shared by the windows of one test
  const m = new Map(Object.entries(initial));
  return {getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), m};
}

// horloge: {t} = the page's clock (a page left open overnight); none = the real one. p.tic(ms): its intervals of ms
async function ouvrir(routes, localStorage = stockage(), horloge = null) {
  const ids = {}, sections = [], tics = [];
  for (const m of HTML.matchAll(/<(\w+)([^>]*?)\sid="([^"]+)"([^>]*)>/g)) {
    const n = new Noeud(m[1]);
    n.id = m[3];
    n.hidden = /\shidden(\s|$)/.test(m[2] + ' ' + m[4]);
    ids[m[3]] = n;
  }
  for (const m of HTML.matchAll(/<section data-etape="(\d)"([^>]*)>/g)) {
    const n = new Noeud('section');
    n.dataset.etape = m[1];
    n.hidden = /hidden/.test(m[2]);
    sections.push(n);
  }
  const p = {appels: [], questions: [], erreurs: []};
  const document = {
    visibilityState: 'visible', activeElement: null,
    getElementById: (id) => ids[id] || null,
    createElement: (tag) => new Noeud(tag),
    addEventListener() {},
    querySelectorAll: (sel) => (sel === '[data-etape]' ? sections : []),
  };
  const fetch = async (url, opts = {}) => {
    const corps = opts.body ? JSON.parse(opts.body) : null;
    p.appels.push({url, methode: opts.method || 'GET', corps});
    const r = routes(url, corps, opts.method || 'GET');
    if (r === undefined) throw new TypeError('Failed to fetch ' + url);   // what fetch throws when nothing answers
    return {ok: true, status: 200, json: async () => JSON.parse(JSON.stringify(r))};
  };
  const Horloge = horloge && class extends Date {
    constructor(...a) { if (a.length) super(...a); else super(horloge.t); }
    static now() { return horloge.t; }
  };
  const ctx = {
    document, fetch, console, Date: Horloge || Date, JSON, Promise, encodeURIComponent, localStorage,
    confirm: (q) => { p.questions.push(q); return true; },
    setInterval: (fn, ms) => { tics.push({fn, ms}); return 0; }, clearInterval() {}, setTimeout: () => 0, clearTimeout() {},
    scrollTo() {}, addEventListener() {},
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  rejets.push(p.erreurs);
  vm.runInContext(SRC, ctx, {filename: PAGE});
  await vider();
  return Object.assign(p, {
    $: (id) => ids[id],
    // the page's own `let`s, as its script sees them (an object copied out of the vm's realm, for deepStrictEqual)
    lire: (expr) => { const v = vm.runInContext(expr, ctx); return v && typeof v === 'object' ? JSON.parse(JSON.stringify(v)) : v; },
    posts: (u) => p.appels.filter((a) => a.methode === 'POST' && (u === undefined || a.url === u)),
    tic: async (ms) => { tics.filter((t) => t.ms === ms).forEach((t) => t.fn()); await vider(); },
  });
}

// -- the station's answers ---------------------------------------------------------------------
const z = (x) => String(x).padStart(2, '0');
const jour = (d) => `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`;
const AUJOURDHUI = jour(new Date()), HIER = jour(new Date(Date.now() - 86400000));
const MATIN = 'orders-2026-10-12-07-27-49.xlsx';
// 12 Oct: prepared at 07:36, stickers and planning at 07:37, the restart at 07:38 (station.log)
const tournee = (extra = {}) => Object.assign({
  id: `${AUJOURDHUI} 07:36:12`, jour: AUJOURDHUI, version: 'A', export: MATIN, heure: '12/10 07:27',
  cle: `${MATIN}|12/10 07:27`, preparee: '07:36', fichier: `${AUJOURDHUI} 0736 EXPORT ETIQUETTE.xlsx`,
  cree: '12/10 07:36', etiquettes: 300, commandes: 4, premier_bac: 'C21', dernier_bac: 'C25', non_note: false,
  etapes: {3: '07:37', 4: '07:37'}, transporteur: {}, echec5: false, fini: ''}, extra);
const STOCK = {largeur: 74, hauteur: 58, dpi: 203, source: 'ZebraDesigner'};
const ETIQ = [{bac: 'C21', nom: 'SUPREME 50%', categorie: 'CBD', batch: 4392, poids: 2, ddm: null, cle: 'C21',
               commande: '', imprimee: 'le 12/10 à 07:37', derniere: 'le 12/10 à 07:37'}];
// a newer export landed in Downloads at 12:08: without the saved round, step 1 would show it and hide the morning
const NOUVEL = {ok: true, version: 'A', export: 'orders-2026-10-12-12-08-40.xlsx', heure: '12/10 12:08', age_min: 2,
                commandes: 2, deja: 0, deja_liste: [], premier_bac: 'A01', dernier_utilise: 'C25', ecartees: [],
                sav: {derniere: null, apres_export: false, non_verifiees: [], relu: true}};
const LISTE = (creees = []) => ({ok: true, actif: true, imprimante: 'ZDesigner EXPÉDITION', reglages: {taille: 100, droite_mm: 0},
  commandes: [['458919', 'C21', 'gls'], ['458921', 'C23', 'colissimo'], ['458923', 'C24', 'chronopost'], ['458924', 'C25', 'gls']]
    .map(([commande, bac, transporteur]) => ({commande, bac, transporteur, creee: creees.includes(commande),
                                             suivi: creees.includes(commande) ? 'XT' + commande : '', statut: 'processing'}))});

function station(extra = {}) {
  return (url, corps, methode) => {
    const k = `${methode} ${url}`;
    if (k in extra) return typeof extra[k] === 'function' ? extra[k](corps) : extra[k];
    if (k === 'GET /etiquettes/export') return NOUVEL;
    if (k === 'GET /etiquettes/apercu') return {etiquettes: ETIQ, cree: '12/10 07:36', imprimante: 'ZDesigner', stock: STOCK};
    if (k === 'GET /transporteur/etat') return LISTE(['458919']);
    if (k === 'GET /etiquettes/reglages') return {droite_mm: 0, bas_mm: 0};
    if (k === 'GET /etiquettes/tournee') return {tournee: tournee()};
    if (k === 'POST /etiquettes/tournee') return {ok: true, tournee: null};
    return undefined;
  };
}
// what may never go out by itself: a paste, a print, a booking
const ACTIONS = ['/etiquettes', '/etiquettes/imprimer', '/listing/imprimer', '/transporteur/imprimer', '/etiquettes/unique'];
const actions = (p) => p.posts().filter((a) => ACTIONS.includes(a.url));

const tests = [];
const test = (nom, f) => tests.push({nom, f});

test('a restart mid-round: the saved round is offered, nothing moves until « Reprendre » is clicked', async () => {
  const p = await ouvrir(station());
  assert.ok(/id="points"[^>]*><\/nav>\s*<p class="garde" id="garde">Ne fermez pas cette fenêtre pendant une tournée\.<\/p>/.test(HTML),
            'said right under the step chips');
  assert.strictEqual(p.$('reprise').hidden, false, 'offered, though a newer export is in Downloads');
  assert.ok(p.$('repriseTitre').textContent.includes("Une tournée n'est pas finie : étiquettes préparées à 07:36"));
  const l = p.$('repriseListe').textContent;
  assert.ok(l.includes('Export de 07:27 · 4 commandes · bacs C21 à C25'), l);
  assert.ok(l.includes('✓ Imprimer les étiquettes : fait à 07:37') && l.includes('✓ Imprimer le planning : fait à 07:37'), l);
  assert.ok(l.includes('✗ Étiquettes transporteur : pas encore fait'), l);
  assert.ok(HTML.includes(`<button id="reprendre" class="btn" type="button">Reprendre là où j'en étais</button>`));
  assert.strictEqual(p.lire('etape'), 1, 'an option, never a jump');
  assert.strictEqual(p.lire('fait.size'), 0);
  assert.deepStrictEqual(actions(p), [], 'nothing sent at the opening');

  p.$('reprendre').onclick();
  await vider();
  assert.strictEqual(p.lire('etape'), 5, 'the first step not done');
  assert.deepStrictEqual(p.lire('[...fait].sort()'), [1, 2, 3, 4]);
  assert.strictEqual(p.lire('prepare'), `${MATIN}|12/10 07:27`, "the round's export, not the newest");
  assert.strictEqual(p.$('reprise').hidden, true, 'the offer is gone once taken');
  assert.deepStrictEqual(actions(p), [], 'resuming prepares, prints and books nothing');
  // step 1: the morning's export is the one prepared, the 12:08 one waits behind « Recommencer »
  assert.ok(p.$('annonce').textContent.includes('Un nouvel export (12:08) est arrivé'), p.$('annonce').textContent);
  assert.ok(p.$('etat1').textContent.includes('✓ Export de 07:27 : étiquettes préparées'), p.$('etat1').textContent);
  assert.ok(p.$('go').disabled && p.$('go').textContent.includes('Étiquettes préparées'), '« Préparer » never runs again');
  assert.ok(p.$('res').textContent.includes("Tournée reprise : rien n'a été refait"), p.$('res').textContent);
  assert.ok(p.$('imp3').textContent.includes('Étiquettes imprimées à 07:37'));
  assert.ok(p.$('imprimer').textContent.startsWith('Réimprimer'), 'printed: a second full print is a reprint');
  assert.ok(p.$('planres').textContent.includes('Planning imprimé à 07:37'));
  // step 5 as the shop has it: the button is there, nobody clicked it
  assert.deepStrictEqual(p.lire('aCreer'), ['458921', '458923', '458924']);
  assert.strictEqual(p.$('tcreer').disabled, false);
  assert.strictEqual(p.$('points').enfants.length, 5, 'the five chips');
  assert.deepStrictEqual(p.erreurs, []);
});

test('labels printed on the bin scan: step 5 only books, says so, and a booked order is never a hole', async () => {
  const faites = [];
  const p = await ouvrir(station({
    'GET /transporteur/etat': () => Object.assign(LISTE(['458919', ...faites]), {au_scan: true}),
    'POST /transporteur/imprimer': (c) => {
      faites.push(...c.commandes);
      return {ok: true, au_scan: true, imprimees: c.commandes.length, imprimante: 'ZDesigner EXPÉDITION', problems: [], refusees: [],
              faites: c.commandes.map((commande) => ({commande, bac: 'C25', transporteur: 'gls', suivi: 'XT1', nouvelle: true}))};
    }}));
  p.$('reprendre').onclick();
  await vider();
  assert.ok(p.$('ttitre').textContent.includes('Créez'), p.$('ttitre').textContent);
  assert.strictEqual(p.$('tmot').textContent.trim(), 'Créer');
  assert.ok(p.$('tcreer').textContent.startsWith('Créer les 3'), p.$('tcreer').textContent);
  assert.ok(p.$('tinfo').textContent.includes('sort au scan de son bac'), p.$('tinfo').textContent);
  // the LAST bin booked first: with a pile, the two before it would then read « imprimée à part »
  p.lire("creer(['458924'], true)");
  await vider();
  assert.ok(p.$('tres').textContent.includes('rien ne sort maintenant'), p.$('tres').textContent);
  const m = p.$('manque5').textContent;
  assert.ok(m.includes('Commande #458921') && m.includes('« Créer »') && !m.includes('Créer et imprimer'), m);
  assert.ok(!m.includes('458924') && !m.includes('pile imprimée'), m);
  p.lire("creer(['458921', '458923'], true)");
  await vider();
  assert.strictEqual(p.lire('manquantes5().length'), 0, 'all booked: no hole, whatever the order they were booked in');
  assert.strictEqual(p.lire('apart5.size'), 0);
  assert.deepStrictEqual(p.erreurs, []);
});

test('labels printed on the bin scan: an order that timed out then booked asks for no reprint and holds nothing open', async () => {
  // a reprint here prints it now, and the bin scan prints it again: the same label twice
  const creees = ['458919', '458923', '458924'];
  const p = await ouvrir(station({
    'GET /transporteur/etat': () => Object.assign(LISTE(creees), {au_scan: true}),
    'POST /transporteur/imprimer': () => {
      creees.push('458921');   // PHP went on booking after the station gave up
      return {ok: false, au_scan: true, rien_reserve: false, imprimees: 0, imprimante: 'ZDesigner EXPÉDITION', faites: [],
              refusees: [{commande: '458921', bac: 'C23', raison: 'timed out → PEUT-ÊTRE'}],
              problems: ['C23 · 458921 : timed out → PEUT-ÊTRE']};
    }}));
  p.$('reprendre').onclick();
  await vider();
  p.lire("creer(['458921'], true)");
  await vider();
  p.lire('transporteurs()');
  await vider();
  assert.strictEqual(p.lire('manquantes5().length'), 0);
  assert.strictEqual(p.lire('aReimprimer()'), false, 'no reprint asked for');
  assert.strictEqual(p.lire('fini5()'), true, 'step 5 can close');
  const boutons = p.lire('boutonsLigne.map((b) => b.className)');
  assert.ok(boutons.length && boutons.every((c) => c === 'btn sec'), 'no reprint button highlighted: ' + boutons);
  assert.deepStrictEqual(p.erreurs, []);
});

test('a reload after a carrier run: its refusals come back, a « PEUT-ÊTRE » is held, a printed one is no hole', async () => {
  const maintenant = Date.now() / 1000;
  const t = tournee({echec5: true, transporteur: {
    '458919': {tente: true, imprimee: true, raison: '', doute: false, quand: '09:36', t: maintenant - 60},
    '458921': {tente: true, raison: 'CURL error: (400) 30312 : Aucune route n\'est disponible → rien de réservé',
               doute: false, quand: '09:36', t: maintenant - 60},
    '458923': {tente: true, raison: 'la boutique ne répond plus (timed out). Arrêté ici → PEUT-ÊTRE en cours de réservation',
               doute: true, quand: '09:36', t: maintenant - 60},
    '458924': {tente: true}}});
  const p = await ouvrir(station({'GET /etiquettes/tournee': {tournee: t}}));
  await vider();
  // held from the opening, resumed or not: the shop may still be booking it
  assert.deepStrictEqual(p.lire('aCreer'), ['458921', '458924'], 'the PEUT-ÊTRE order is not offered again');
  assert.ok(p.$('repriseListe').textContent.includes('Sans étiquette transporteur : commandes 458921, 458923'));
  p.$('reprendre').onclick();
  await vider();
  assert.strictEqual(p.lire('etape'), 5);
  const m = p.$('manque5').textContent;
  assert.ok(m.includes('Commande #458921 · Bac C23') && m.includes('30312'), m);
  assert.ok(m.includes('Commande #458923 · Bac C24') && m.includes('NE RIEN RECRÉER'), m);
  assert.ok(m.includes('Commande #458924 · Bac C25'), m);
  assert.ok(!m.includes('458919'), 'printed before the restart: in the pile, never a hole');
  assert.strictEqual(p.$('suivant').disabled, false, 'a failed run lets the team finish, as before the restart');
  assert.ok(p.$('tres').textContent.includes('1 étiquette transporteur imprimée avant'), p.$('tres').textContent);
  assert.ok(p.lire('enPlace5.has("458919") && rang5 === 0'), 'the pile so far: a retry printed before its end is « à part »');
  assert.deepStrictEqual(actions(p), []);
  assert.deepStrictEqual(p.erreurs, []);
});

test("the page's own copy: back to the step it was on; a round it finished is not offered again", async () => {
  const ls = stockage();
  const p = await ouvrir(station(), ls);
  p.$('reprendre').onclick();
  await vider();
  p.$('retour').onclick();   // back to the planning, then the window is closed
  assert.strictEqual(p.lire('etape'), 4);
  const copie = JSON.parse(ls.getItem('cbdoo-etiquettes-tournee'));
  assert.strictEqual(copie.sauvee.id, `${AUJOURDHUI} 07:36:12`);
  assert.strictEqual(copie.etape, 4);

  const p2 = await ouvrir(station(), ls);
  assert.strictEqual(p2.$('reprise').hidden, false);
  p2.$('reprendre').onclick();
  await vider();
  assert.strictEqual(p2.lire('etape'), 4, 'where this window was, not only the first step not done');

  // all done: « Terminer » ends the round, and the station is told so
  const fini = tournee({etapes: {3: '07:37', 4: '07:37', 5: '09:36'},
                        transporteur: Object.fromEntries(['458919', '458921', '458923', '458924']
                          .map((o) => [o, {tente: true, imprimee: true}]))});
  const tout = station({'GET /etiquettes/tournee': {tournee: fini},
                        'GET /transporteur/etat': LISTE(['458919', '458921', '458923', '458924'])});
  const p3 = await ouvrir(tout, stockage());
  p3.$('reprendre').onclick();
  await vider();
  assert.strictEqual(p3.lire('etape'), 5, 'every step done: the last one, never the end screen by itself');
  p3.$('suivant').onclick();
  await vider();
  assert.strictEqual(p3.lire('etape'), 6);
  assert.strictEqual(p3.lire('termine'), true);
  assert.deepStrictEqual(p3.posts('/etiquettes/tournee').map((a) => a.corps), [{id: `${AUJOURDHUI} 07:36:12`, fini: true}]);
  assert.deepStrictEqual(actions(p3), []);
  // the station still says it unfinished (its write failed): this window's copy says it is done
  const ls4 = stockage({'cbdoo-etiquettes-tournee': JSON.stringify({sauvee: fini, etape: 6, fait: [1, 2, 3, 4, 5], termine: true})});
  assert.strictEqual((await ouvrir(tout, ls4)).$('reprise').hidden, true);
  // the station says it finished
  const p5 = await ouvrir(station({'GET /etiquettes/tournee': {tournee: tournee({fini: '09:40'})}}));
  assert.strictEqual(p5.$('reprise').hidden, true);
  assert.deepStrictEqual(p.erreurs.concat(p2.erreurs, p3.erreurs, p5.erreurs), []);
});

test("the station's answer wins: no round today means nothing offered; no answer, today's copy is offered", async () => {
  const copie = (t) => stockage({'cbdoo-etiquettes-tournee': JSON.stringify({sauvee: t, etape: 5, fait: [1, 2, 3, 4], termine: false})});
  const vide = await ouvrir(station({'GET /etiquettes/tournee': {tournee: null}}), copie(tournee()));
  assert.strictEqual(vide.$('reprise').hidden, true, 'the station has no round of today: the page copy is stale');
  const muette = await ouvrir(station({'GET /etiquettes/tournee': undefined}), copie(tournee()));
  assert.strictEqual(muette.$('reprise').hidden, false, "no answer: the page's copy of today");
  muette.$('reprendre').onclick();
  await vider();
  assert.strictEqual(muette.lire('etape'), 5);
  const hier = await ouvrir(station({'GET /etiquettes/tournee': undefined}), copie(tournee({jour: HIER})));
  assert.strictEqual(hier.$('reprise').hidden, true, "yesterday's copy: never");
  // no storage at all (a private window): the page works as before
  const sans = await ouvrir(station(), {getItem() { throw new Error('denied'); }, setItem() { throw new Error('denied'); }});
  assert.strictEqual(sans.$('reprise').hidden, false);
  sans.$('reprendre').onclick();
  await vider();
  assert.strictEqual(sans.lire('etape'), 5);
  assert.deepStrictEqual(vide.erreurs.concat(muette.erreurs, hier.erreurs, sans.erreurs), []);
});

test('« Préparer » on this page starts a new round: the old offer goes, the new round is kept', async () => {
  const ls = stockage();
  const neuve = tournee({id: `${AUJOURDHUI} 12:09:30`, export: NOUVEL.export, heure: NOUVEL.heure,
                         cle: `${NOUVEL.export}|${NOUVEL.heure}`, preparee: '12:09', cree: '12/10 12:09', etapes: {}});
  const p = await ouvrir(station({
    'POST /etiquettes': {ok: true, etiquettes: 3, commandes: 2, site: 'OK', premier_bac: 'A01', dernier_bac: 'A02',
                         avertissements: [], tournee: neuve},
    'GET /etiquettes/apercu': {etiquettes: ETIQ, cree: '12/10 12:09', imprimante: 'ZDesigner', stock: STOCK}}), ls);
  assert.strictEqual(p.$('reprise').hidden, false);
  p.$('go').onclick();
  await vider();
  assert.strictEqual(p.posts('/etiquettes').length, 1, 'the click the team made, once');
  assert.strictEqual(p.$('reprise').hidden, true, 'the morning round is replaced, not offered beside the new one');
  assert.strictEqual(JSON.parse(ls.getItem('cbdoo-etiquettes-tournee')).sauvee.id, `${AUJOURDHUI} 12:09:30`);
  assert.deepStrictEqual(p.erreurs, []);
});

test("a page left open overnight: yesterday's unfinished round is no longer offered, nor resumed, the next morning", async () => {
  // verify2 pages-js#2: offered at 23:50, still on screen at 07:05, and « Reprendre » locked today's « Préparer »
  const SOIR = new Date(2026, 9, 12, 23, 50).getTime(), MATIN = new Date(2026, 9, 13, 7, 5).getTime();
  const hier = tournee({id: '2026-10-12 16:01:00', jour: '2026-10-12', preparee: '16:01', etapes: {3: '16:02', 4: '16:05'}});
  for (const comment of ['a click right after the night', 'the 15 s tick']) {
    const horloge = {t: SOIR};
    // the station keeps only today's round (_tournee_lire), as the page now does for the one it offered
    const p = await ouvrir(station({'GET /etiquettes/tournee': () => ({tournee: jour(new Date(horloge.t)) === hier.jour ? hier : null})}),
                           stockage(), horloge);
    assert.strictEqual(p.$('reprise').hidden, false, 'offered the same evening');
    horloge.t = MATIN;
    if (comment === 'the 15 s tick') {
      await p.tic(15000);
      assert.strictEqual(p.$('reprise').hidden, true, comment + ': gone from the screen');
    }
    p.$('reprendre').onclick();
    await vider();
    assert.strictEqual(p.$('reprise').hidden, true, comment);
    assert.strictEqual(p.lire('sauvee'), null, comment + ': nothing resumed');
    assert.strictEqual(p.lire('etape'), 1, comment);
    assert.strictEqual(p.lire('fait.size'), 0, comment + ': « Préparer » stays free for today');
    assert.strictEqual(p.lire('prepare'), '', comment);
    assert.deepStrictEqual(actions(p), []);
    assert.deepStrictEqual(p.erreurs, []);
  }
});

test("resumed with no internet: step 4 prints the planning kept for the round's export, and says it is that one", async () => {
  // Lukas, 2026-10-14: the PC rebooted and the planning was gone. With the sheet out of reach the station prints the
  // planning it kept when it was built; the page puts its warning above the usual lines, and step 4 is done
  const avis = "Pas d'internet : c'est le planning gardé le 12/10 à 07:37, tel qu'il était.";
  const p = await ouvrir(station({
    'GET /etiquettes/tournee': {tournee: tournee({etapes: {3: '07:37'}})},
    'POST /listing/imprimer': {ok: true, imprimante: 'Imprimante Logistique', pages: 3, postes: ['A', 'C'], avertissements: [avis]}}));
  p.$('reprendre').onclick();
  await vider();
  assert.strictEqual(p.lire('etape'), 4, 'step 4 still to print');
  await p.$('plan').onclick();
  await vider();
  const t = p.$('planres').textContent;
  assert.ok(p.$('planres').className.includes('ok') && t.includes('Planning imprimé : 3 pages'), t);
  assert.ok(t.includes('⚠ ' + avis) && t.includes('Postes : A, C'), t);
  assert.ok(t.indexOf(avis) < t.indexOf('Postes : A, C'), 'the warning first');
  assert.strictEqual(p.lire('fait.has(4)'), true);
  // the day's date the page filled in by itself: not typed, so the station keeps the planning's own number
  assert.deepStrictEqual(p.posts('/listing/imprimer').map((a) => a.corps), [{export: p.$('exp').value, tape: false}]);
  // a number typed by hand says so
  p.$('exp').value = '2';
  p.lire('tape = exp.value.trim() !== aujourdhui()');   // what the field's input listener does
  await p.$('plan').onclick();
  await vider();
  assert.deepStrictEqual(p.posts('/listing/imprimer')[1].corps, {export: '2', tape: true});
  assert.deepStrictEqual(p.erreurs, []);
});

test('« Le poste ne répond pas » says to keep the window open', async () => {
  const p = await ouvrir(station());
  const [titre, lignes] = p.lire('panne(new TypeError("Failed to fetch"))');
  assert.strictEqual(titre, 'Le poste ne répond pas');
  assert.ok(lignes.join(' ').includes('Ne fermez pas cette fenêtre'), lignes.join(' '));
  assert.ok(!/(^|[^e] )Fermez cette fenêtre/.test(lignes.join(' ')), 'never « fermez cette fenêtre »');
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
