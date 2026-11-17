/**
 * « Étiquettes du jour » (web/etiquettes.html) with no browser: its script runs in a vm against a fake
 * station (fetch), a fake confirm() and a tiny DOM. Pins the 2026-10-12 fixes:
 *   - Bug 7 (458757, 9 Oct: a manual reprint made a sixth bag): a reprint of chosen labels asks first,
 *     each label with when it was first printed, « une réimpression = un sachet de plus », in step 3 and in
 *     « Réimprimer une ancienne commande »; nothing is sent when the answer is no; the ticks are cleared
 *     after a print; this round's own labels never printed yet go without a question;
 *   - Bug 5 (458921, 458883, 12 Oct): step 1 shows the « déjà faites » that still have no carrier label,
 *     with the way to book each one;
 *   - Bug 7 / M14 (12 Oct: the first stickers of the roll were missing, "je peux pas les voir"): « Réimprimer
 *     une ancienne commande » shows the file « Par bac » or « Dans l'ordre d'impression » (file order, each
 *     label's n°), remembered on this PC; « du n° … au n° … » ticks a run and « Imprimer » still asks first;
 *   - Lukas, 2026-10-14 (the planning was gone after a reboot): an export whose planning the station kept offers
 *     « Réimprimer le planning » and « Voir le planning », one without shows neither.
 *
 *   node software/tests/test_etiquettes_page.js [path/to/etiquettes.html]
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
    this.attributs = {};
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
  setAttribute(k, v) { this.attributs[k] = String(v); }
  addEventListener() {}
  focus() {}
  select() {}
  // the simple selectors the page asks: ".classe", "tag", "tag[data-x]"
  correspond(sel) {
    const m = String(sel).match(/^(\.)?([\w-]+)(?:\[data-([\w-]+)\])?$/);
    if (!m) throw new Error('selector not faked: ' + sel);
    if (m[1]) return this.classList.contains(m[2]);
    return this.tagName === m[2].toUpperCase() && (!m[3] || this.dataset[m[3]] != null);
  }
  tous(pred) {
    const r = [];
    const voir = (n) => { for (const e of n.enfants) { if (pred(e)) r.push(e); voir(e); } };
    voir(this);
    return r;
  }
  querySelectorAll(sel) { return this.tous((n) => n.correspond(sel)); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  closest(sel) {
    for (let n = this; n; n = n.parent) if (n.tagName !== '#TEXT' && n.correspond(sel)) return n;
    return null;
  }
}

// -- the page, its station and its confirm() ---------------------------------------------------
const vider = async () => { for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r)); };
process.setMaxListeners(50);   // each window opened adds its unhandledRejection listener

async function ouvrir(routes, memoire) {   // memoire: this PC's localStorage, as {key: value}; none = a private window
  const ids = {}, sections = [];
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
  const p = {appels: [], questions: [], reponses: [], erreurs: []};
  const document = {
    visibilityState: 'visible', activeElement: null,
    getElementById: (id) => ids[id] || null,
    createElement: (tag) => new Noeud(tag),
    addEventListener() {},
    querySelectorAll: (sel) => {   // "[data-etape]", or "#id <simple selector>"
      if (sel === '[data-etape]') return sections;
      const m = String(sel).match(/^#([\w-]+) (.+)$/);
      if (!m || !ids[m[1]]) throw new Error('selector not faked: ' + sel);
      return ids[m[1]].querySelectorAll(m[2]);
    },
  };
  const fetch = async (url, opts = {}) => {
    const corps = opts.body ? JSON.parse(opts.body) : null;
    p.appels.push({url, methode: opts.method || 'GET', corps});
    const r = routes(url, corps);
    if (r === undefined) throw new Error('route not faked: ' + url);
    return {ok: true, status: 200, json: async () => JSON.parse(JSON.stringify(r))};
  };
  const ctx = {
    document, fetch, console, Date, JSON, Promise, encodeURIComponent,
    confirm: (q) => { p.questions.push(q); return p.reponses.length ? p.reponses.shift() : true; },
    setInterval: () => 0, clearInterval() {}, setTimeout: () => 0, clearTimeout() {},
    scrollTo() {}, addEventListener() {},
  };
  if (memoire === 'bloque') Object.defineProperty(ctx, 'localStorage', {get() { throw new Error('SecurityError'); }});
  else if (memoire) ctx.localStorage = {getItem: (k) => (k in memoire ? memoire[k] : null), setItem: (k, v) => { memoire[k] = String(v); }};
  ctx.window = ctx;
  vm.createContext(ctx);
  process.on('unhandledRejection', (e) => p.erreurs.push(e));
  vm.runInContext(SRC, ctx, {filename: PAGE});
  await vider();
  return Object.assign(p, {
    $: (id) => ids[id],
    posts: (u) => p.appels.filter((a) => a.methode === 'POST' && a.url.startsWith(u)),
    carte: (racine, i) => ids[racine].tous((n) => n.classList.contains('etq') && String(n.dataset.i) === i)[0],
  });
}

// -- the station's answers ---------------------------------------------------------------------
const STOCK = {largeur: 74, hauteur: 58, dpi: 203, source: 'ZebraDesigner'};
const etq = (bac, nom, poids, imprimee = '', derniere = imprimee) =>
  ({bac, nom, categorie: 'CBD', batch: 4392, poids, ddm: null, cle: bac.replace('🎁', '').split('.')[0], commande: '', imprimee, derniere});
// B34 as the 13:34 click wrote it (History, 2026-10-09 1334): printed at 13:36, its gift sticker again at 14:14
const B34 = [etq('B34', 'ICE O LATOR HASH', 4, 'le 09/10 à 13:36'),
             etq('B34🎁', 'AMNESIA HAZE', 8, 'le 09/10 à 13:36', 'le 09/10 à 14:14'),
             etq('B35', 'SNOW WHITE', 10)];
const EXPORT = {ok: true, version: 'A', export: 'orders-2026-10-12-14-03-28.xlsx', heure: '12/10 14:03', age_min: 1,
  commandes: 3, deja: 2, premier_bac: 'C30', dernier_utilise: 'C29', ecartees: [],
  sav: {derniere: null, apres_export: false, non_verifiees: [], relu: true},
  deja_liste: [
    {commande: '458883', quand: 'le 12/10 à 07:36', bac: 'B47', ecartee: false, sans_etiquette: true, transporteur: 'gls',
     dans_feuille: true},
    {commande: '458919', quand: 'le 12/10 à 13:36', bac: '', ecartee: false},
    {commande: '458921', quand: 'le 12/10 à 13:36', bac: '', ecartee: false, sans_etiquette: true, transporteur: 'colissimo',
     dans_feuille: false}]};

function station(extra = {}) {
  return (url, corps) => {
    if (url in extra) return typeof extra[url] === 'function' ? extra[url](corps) : extra[url];
    if (url === '/etiquettes/export') return EXPORT;
    if (url === '/etiquettes/apercu') return {etiquettes: B34, cree: '12/10 07:36', imprimante: 'ZDesigner', stock: STOCK};
    if (url === '/transporteur/etat') return {ok: true, actif: false};
    if (url === '/etiquettes/reglages') return {droite_mm: 0, bas_mm: 0};
    if (url === '/etiquettes/imprimer') return {ok: true, imprimees: (corps.lignes || B34).length, imprimante: 'ZDesigner'};
    return undefined;
  };
}

const tests = [];
const test = (nom, f) => tests.push({nom, f});

test('step 1 lists the orders done before that still have no carrier label, and how to book each', async () => {
  const p = await ouvrir(station());
  const t = p.$('transp1').textContent;
  assert.ok(p.$('transp1').className.includes('note'), 'an orange box');
  assert.ok(t.includes("2 commandes déjà faites n'ont pas d'étiquette transporteur"), t);
  assert.ok(t.includes('Commande #458921 · Colissimo') && t.includes('Commande #458883 · bac B47 · Gls · encore dans la feuille'), t);
  assert.ok(!t.includes('458919'), 'a booked one is not listed');
  assert.ok(t.includes("Encore dans la feuille : créez-la à l'étape « Transporteur »"), t);
  assert.ok(t.includes("« Réimprimer une ancienne commande » › « Créer l'étiquette transporteur »"), t);
  assert.ok(p.$('etat1').textContent.includes('Commande 458921 : déjà préparée') &&
            p.$('etat1').textContent.includes('Sans étiquette transporteur'), 'said in the list too');
  // « Préparer »: the paste replaced the sheet, so both are out of it now: only the old-order screen books them
  const p2 = await ouvrir(station({'/etiquettes': {ok: true, etiquettes: 3, commandes: 1, site: 'OK', premier_bac: 'C30',
                                                   dernier_bac: 'C30', avertissements: []}}));
  p2.$('go').onclick();
  await vider();
  assert.strictEqual(p2.posts('/etiquettes').filter((a) => a.url === '/etiquettes').length, 1, 'prepared');
  const t2 = p2.$('transp1').textContent;
  assert.ok(t2.includes('Commande #458883 · bac B47 · Gls') && !t2.includes('encore dans la feuille'), t2);
  assert.ok(!t2.includes('Encore dans la feuille :') && t2.includes('Plus dans la feuille'), t2);
  // the shop did not answer: nothing marked, no box
  const p3 = await ouvrir(station({'/etiquettes/export': Object.assign({}, EXPORT,
    {deja_liste: EXPORT.deja_liste.map(({commande, quand, bac, ecartee}) => ({commande, quand, bac, ecartee}))})}));
  assert.strictEqual(p3.$('transp1').textContent.trim(), '');
  assert.deepStrictEqual(p.erreurs.concat(p2.erreurs, p3.erreurs), []);
});

test('step 3: a reprint of chosen labels asks with when each first printed; no means nothing sent', async () => {
  const p = await ouvrir(station());
  p.$('grille').onclick({target: p.carte('grille', '1')});   // the gift sticker, ticked
  assert.ok(!p.$('selection').hidden);
  p.reponses.push(false);
  await p.$('selection').onclick();
  await vider();
  assert.strictEqual(p.questions.length, 1);
  const q = p.questions[0];
  assert.ok(q.startsWith('Réimprimer cette étiquette ?'), q);
  assert.ok(q.includes('• CADEAU B34 · AMNESIA HAZE 8 g : déjà imprimée le 09/10 à 13:36, et encore le 09/10 à 14:14'), q);
  assert.ok(q.includes('une réimpression = un sachet de plus'), q);
  assert.ok(q.includes('Un cadeau ?'), 'the gift hint');
  assert.deepStrictEqual(p.posts('/etiquettes/imprimer'), [], 'no: nothing goes to the Zebra');
  // yes: sent, and nothing stays ticked for a second click
  await p.$('selection').onclick();
  await vider();
  assert.deepStrictEqual(p.posts('/etiquettes/imprimer').map((a) => a.corps), [{lignes: [1]}]);
  assert.ok(p.$('selection').hidden && !p.carte('grille', '1').classList.contains('on'), 'ticks cleared');
  // a label with no print on record, of a file this round did not prepare: its file's time
  p.$('grille').onclick({target: p.carte('grille', '2')});
  p.reponses.push(false);
  await p.$('selection').onclick();
  assert.ok(p.questions[2].includes('• B35 · SNOW WHITE 10 g : préparée le 12/10 à 07:36, sans doute déjà imprimée'),
            p.questions[2]);
  assert.deepStrictEqual(p.erreurs, []);
});

test("step 3: this round's own labels never printed go without a question, a printed one asks", async () => {
  const neuves = B34.map((e) => Object.assign({}, e, {imprimee: '', derniere: ''}));
  neuves[0].imprimee = neuves[0].derniere = 'le 12/10 à 14:05';   // printed once already, by hand
  const p = await ouvrir(station({
    '/etiquettes': {ok: true, etiquettes: 3, commandes: 1, site: 'OK', premier_bac: 'C30', dernier_bac: 'C30', avertissements: []},
    '/etiquettes/apercu': {etiquettes: neuves, cree: '12/10 14:04', imprimante: 'ZDesigner', stock: STOCK}}));
  p.$('go').onclick();   // « Préparer »: this round's file
  await vider();
  p.$('grille').onclick({target: p.carte('grille', '2')});   // a test label before the roll
  await p.$('selection').onclick();
  await vider();
  assert.strictEqual(p.questions.length, 0, 'no question: ' + p.questions[0]);
  assert.deepStrictEqual(p.posts('/etiquettes/imprimer').map((a) => a.corps), [{lignes: [2]}]);
  p.$('grille').onclick({target: p.carte('grille', '0')});
  p.$('grille').onclick({target: p.carte('grille', '2')});   // printed a moment ago, on this page
  p.reponses.push(false);
  await p.$('selection').onclick();
  const q = p.questions[0] || '';
  assert.ok(q.startsWith('Réimprimer ces 2 étiquettes ?') && q.includes('• B34 · ICE O LATOR HASH 4 g : déjà imprimée le 12/10 à 14:05'), q);
  assert.ok(/• B35 · SNOW WHITE 10 g : déjà imprimée le \d\d\/\d\d à \d\d:\d\d/.test(q), q);
  assert.strictEqual(p.posts('/etiquettes/imprimer').length, 1);
  assert.deepStrictEqual(p.erreurs, []);
});

test('step 3 names the file it previewed; step 1 says when the shop could not check the carrier labels', async () => {
  // verify 2: another window's « Préparer » replaced the file under this page; the station prints this page's file by it
  // and the shop did not answer step 1's check: an orange box says the « déjà faites » are not checked
  const copie = '2026-10-12 073605 EXPORT ETIQUETTE.xlsx';
  const avis = "La boutique n'a pas répondu (timed out) : le poste n'a pas pu vérifier si les commandes déjà faites ont leur étiquette transporteur.";
  const p = await ouvrir(station({
    '/etiquettes/export': Object.assign({}, EXPORT, {transporteur_non_verifie: avis,
      deja_liste: EXPORT.deja_liste.map(({commande, quand, bac, ecartee}) => ({commande, quand, bac, ecartee}))}),
    '/etiquettes/apercu': {etiquettes: B34, cree: '12/10 07:36', copie, imprimante: 'ZDesigner', stock: STOCK}}));
  const t = p.$('transp1').textContent;
  assert.ok(p.$('transp1').className.includes('note'), 'an orange box');
  assert.ok(t.includes('Étiquettes transporteur non vérifiées') && t.includes(avis), t);
  p.$('grille').onclick({target: p.carte('grille', '2')});
  await p.$('selection').onclick();
  await vider();
  await p.$('imprimer').onclick();
  await vider();
  assert.deepStrictEqual(p.posts('/etiquettes/imprimer').map((a) => a.corps), [{lignes: [2], copie}, {lignes: null, copie}]);
  assert.deepStrictEqual(p.erreurs, []);
  // this page's own unhandledRejection listener: the file stays within Node's 10 (no MaxListeners warning)
  process.removeListener('unhandledRejection', process.listeners('unhandledRejection').pop());
});

test('« Réimprimer une ancienne commande »: always asked, ticks cleared after the print', async () => {
  const nom = '2026-10-09 1334 EXPORT ETIQUETTE.xlsx';
  const anciennes = B34.slice(0, 2).map((e) => Object.assign({}, e, {imprimee: '', derniere: '', commande: '458757'}));
  const p = await ouvrir(station({
    '/etiquettes/fichiers': {fichiers: [{nom, quand: '09/10 13:34', export: 'orders-2026-10-09-13-34-07.xlsx',
                                         commandes: 1, bacs: {B34: '458757'}}]},
    ['/etiquettes/apercu?fichier=' + encodeURIComponent(nom)]: {etiquettes: anciennes, cree: '09/10 13:36',
                                                                imprimante: 'ZDesigner', stock: STOCK}}));
  p.$('ancien').onclick();
  await vider();
  const coche = p.$('aListe').tous((n) => n.tagName === 'INPUT' && n.dataset.cle === 'B34')[0];
  coche.checked = true;
  p.$('aListe').onchange({target: coche});   // the whole order: its two labels
  assert.ok(p.$('aImprimer').textContent.includes('2 étiquettes cochées'));
  p.reponses.push(false);
  await p.$('aImprimer').onclick();
  await vider();
  const q = p.questions[0];
  assert.ok(q.startsWith('Réimprimer ces 2 étiquettes ?'), q);
  assert.ok(q.includes('• CADEAU B34 · AMNESIA HAZE 8 g : préparée le 09/10 à 13:34, sans doute déjà imprimée'), q);
  assert.deepStrictEqual(p.posts('/etiquettes/imprimer'), [], 'no: nothing sent');
  await p.$('aImprimer').onclick();
  await vider();
  assert.deepStrictEqual(p.posts('/etiquettes/imprimer').map((a) => a.corps), [{lignes: [0, 1], fichier: nom}]);
  assert.ok(p.$('aImprimer').disabled && p.$('aImprimer').textContent.includes('rien de coché'), 'ticks cleared');
  assert.ok(!coche.checked && !p.carte('aListe', '1').classList.contains('on'));
  assert.ok(p.$('aRes').textContent.includes("Plus rien n'est coché"));
  // ticked again: now it says when it just printed
  p.$('aListe').onclick({target: p.carte('aListe', '1')});
  p.reponses.push(false);
  await p.$('aImprimer').onclick();
  assert.ok(/• CADEAU B34 · AMNESIA HAZE 8 g : déjà imprimée le \d\d\/\d\d à \d\d:\d\d/.test(p.questions[2]), p.questions[2]);
  assert.strictEqual(p.posts('/etiquettes/imprimer').length, 1);
  assert.deepStrictEqual(p.erreurs, []);
});

test('« Réimprimer une ancienne commande »: an export with a kept planning reprints or shows it, one without has no planning button', async () => {
  // Lukas, 2026-10-14: "when the app is closed and the PC reboots it was not available anymore"
  const avec = '2026-10-13 070512 EXPORT ETIQUETTE.xlsx', sans = '2026-10-09 1334 EXPORT ETIQUETTE.xlsx';
  const route = '/etiquettes/planning/imprimer?fichier=' + encodeURIComponent(avec);
  let reponse = {ok: true, imprimante: 'Imprimante Logistique', pages: 2, postes: ['A', 'B']}, pendant = null;
  const p = await ouvrir(station({
    '/etiquettes/fichiers': {fichiers: [
      {nom: avec, quand: '13/10 07:05', export: 'orders-2026-10-13-07-04-10.xlsx', commandes: 1, bacs: {B34: '459001'}, planning: true},
      {nom: sans, quand: '09/10 13:34', export: 'orders-2026-10-09-13-34-07.xlsx', commandes: 1, bacs: {B34: '458757'}, planning: false}]},
    ['/etiquettes/apercu?fichier=' + encodeURIComponent(avec)]: {etiquettes: B34, cree: '13/10 07:05', imprimante: 'ZDesigner', stock: STOCK},
    ['/etiquettes/apercu?fichier=' + encodeURIComponent(sans)]: {etiquettes: B34, cree: '09/10 13:36', imprimante: 'ZDesigner', stock: STOCK},
    [route]: () => { if (pendant) pendant(); return reponse; }}));
  assert.ok(p.$('aPlanning').hidden, 'nothing before the screen opens');
  p.$('ancien').onclick();
  await vider();
  assert.strictEqual(p.$('aFichier').value, avec);
  assert.ok(!p.$('aPlanning').hidden, 'its planning was kept: both buttons');
  assert.strictEqual(p.$('aPlanVoir').href, '/etiquettes/planning?fichier=' + encodeURIComponent(avec));
  assert.ok(/<a id="aPlanVoir" class="lnk" target="_blank">Voir le planning<\/a>/.test(HTML), 'shown in its own tab, as step 4');
  await p.$('aPlan').onclick();
  await vider();
  assert.deepStrictEqual(p.posts('/etiquettes/planning/imprimer').map((a) => [a.url, a.corps]), [[route, {}]]);
  const t = p.$('aPlanRes').textContent;
  assert.ok(p.$('aPlanRes').className.includes('ok') && t.includes('Planning imprimé : 2 pages') && t.includes('Postes : A, B'), t);
  assert.ok(t.includes('Export du 13/10 à 07:05'), 'the answer names its export: ' + t);
  assert.deepStrictEqual(p.posts('/listing'), [], "never the sheet's planning of the day");
  assert.deepStrictEqual(p.posts('/etiquettes/tournee'), [], "today's steps do not move");
  assert.ok(!p.$('aPlan').disabled, 'ready for another copy');
  // the printer said no: in the words of step 4
  reponse = {ok: false, problems: ['Imprimante Logistique introuvable sur ce PC (un nom avec « Logistique »).']};
  await p.$('aPlan').onclick();
  await vider();
  const e = p.$('aPlanRes').textContent;
  assert.ok(p.$('aPlanRes').className.includes('err') && e.includes("Rien n'est imprimé") && e.includes('introuvable sur ce PC'), e);
  assert.ok(e.includes("Vérifiez que l'Imprimante Logistique est allumée"), e);
  // an export without a kept planning: no button, and the last answer leaves with the export it was about
  p.$('aFichier').value = sans;
  p.$('aFichier').onchange();
  await vider();
  assert.ok(p.$('aPlanning').hidden && p.$('aPlanVoir').href === '');
  assert.strictEqual(p.$('aPlanRes').textContent.trim(), '');
  await p.$('aPlan').onclick();   // a click left over from before: nothing sent for an export with no planning
  await vider();
  assert.strictEqual(p.posts('/etiquettes/planning/imprimer').length, 2);
  // review of 5437ae0: another export chosen while the printer answers: the answer still says which export it was
  p.$('aFichier').value = avec;
  p.$('aFichier').onchange();
  await vider();
  reponse = {ok: true, imprimante: 'Imprimante Logistique', pages: 1, postes: ['A']};
  pendant = () => { p.$('aFichier').value = sans; p.$('aFichier').onchange(); };
  await p.$('aPlan').onclick();
  await vider();
  const tard = p.$('aPlanRes').textContent;
  assert.ok(tard.includes('Planning imprimé : 1 page') && tard.includes('Export du 13/10 à 07:05'), tard);
  assert.ok(p.$('aPlanning').hidden && !p.$('aPlan').disabled, 'the screen follows the export chosen now');
  // a list with no planning at all (exports from before 14 Oct): no button either
  const p2 = await ouvrir(station({
    '/etiquettes/fichiers': {fichiers: [{nom: sans, quand: '09/10 13:34', export: '', commandes: 1, bacs: {B34: '458757'}}]},
    ['/etiquettes/apercu?fichier=' + encodeURIComponent(sans)]: {etiquettes: B34, cree: '09/10 13:36', imprimante: 'ZDesigner', stock: STOCK}}));
  p2.$('ancien').onclick();
  await vider();
  assert.ok(p2.$('aPlanning').hidden);
  assert.deepStrictEqual(p.erreurs.concat(p2.erreurs), []);
});

// the 12 Oct 07:36 roll (n° 1 to 3 never came out): file order, which is print order, is not bin order
const NOM12 = '2026-10-12 0736 EXPORT ETIQUETTE.xlsx';
const BACS12 = {B34: '458901', A36: '458902', A46: '458903', A34: '458904'};
const ROULEAU = [etq('B34', 'SUPREME 50%', 2), etq('A36', 'SUPREME 50%', 4), etq('A46.nt', 'SUPREME 50%', 4),
                 etq('B34🎁', 'AMNESIA HAZE', 8), etq('A34', 'TROPICAL LEMON', 20)]
  .map((e) => Object.assign(e, {commande: BACS12[e.cle]}));
function roulement() {
  return station({
    '/etiquettes/fichiers': {fichiers: [{nom: NOM12, quand: '12/10 07:36', export: 'orders-2026-10-12-07-35-10.xlsx',
                                         commandes: 4, bacs: BACS12}]},
    ['/etiquettes/apercu?fichier=' + encodeURIComponent(NOM12)]: {etiquettes: ROULEAU, cree: '12/10 07:36',
                                                                  imprimante: 'ZDesigner', stock: STOCK},
    '/poste/client/458901': {client: 'Jean D.'}, '/poste/client/458904': {client: ''}});
}
const cartes = (p) => p.$('aListe').tous((n) => n.classList.contains('etq'));
const champ = (c, cls) => c.enfants.find((x) => x.className === cls)._texte;
const rangs = (p) => cartes(p).map((c) => String(c.dataset.i));
const numeros = (p) => cartes(p).map((c) => champ(c, 'num'));
const cochees = (p) => cartes(p).filter((c) => c.classList.contains('on')).map((c) => champ(c, 'num'));
const chercher = async (p, num) => { p.$('aNum').value = num; await p.$('aRecherche').onsubmit({preventDefault() {}}); await vider(); };

test("« Dans l'ordre d'impression » shows the labels as they leave the roll, each with its n°, and is remembered", async () => {
  const memoire = {};
  const p = await ouvrir(roulement(), memoire);
  p.$('ancien').onclick();
  await vider();
  // « Par bac » first: one box per order, A34 before B34, the gift with its bin
  assert.ok(p.$('aVueBac').className === 'cur' && p.$('aVueBac').attributs['aria-pressed'] === 'true');
  assert.deepStrictEqual(rangs(p), ['4', '1', '2', '0', '3']);
  assert.strictEqual(p.$('aListe').tous((n) => n.tagName === 'INPUT').length, 4, 'a box per order');
  assert.ok(p.$('aPlage').hidden, 'no « du n° … au n° … » by bin');
  // the print order: the file's order, each label with its n°, its bin and its order
  p.$('aVueOrdre').onclick();
  assert.deepStrictEqual(rangs(p), ['0', '1', '2', '3', '4']);
  assert.deepStrictEqual(numeros(p), ['n° 1', 'n° 2', 'n° 3', 'n° 4', 'n° 5']);
  assert.deepStrictEqual(cartes(p).map((c) => champ(c, 'b')), ['B34', 'A36', 'NT A46', 'CADEAU B34', 'A34']);   // a note's bag: NT
  // no « Commande N » line: the sticker no longer prints it, and the card draws the sticker (Saad, 2026-11-17)
  assert.ok(!cartes(p)[3].enfants.some((x) => x.className === 'o'));
  assert.strictEqual(p.$('aListe').className, 'ordre', 'the n° drawn big');
  assert.strictEqual(p.$('aListe').tous((n) => n.tagName === 'INPUT').length, 0, 'one run, no box per order');
  assert.ok(!p.$('aPlage').hidden && p.$('aVueOrdre').className === 'cur' && p.$('aVueBac').className === '');
  assert.ok(p.$('aVueOrdre').attributs['aria-pressed'] === 'true' && p.$('aVueBac').attributs['aria-pressed'] === 'false');
  assert.ok(p.$('aAide').textContent.includes('le n° 1 en premier'), p.$('aAide').textContent);
  assert.strictEqual(memoire['cbdoo.reimpression_vue'], 'ordre', 'kept on this PC');
  // a tick survives the switch, both ways
  p.$('aListe').onclick({target: p.carte('aListe', '3')});
  p.$('aVueBac').onclick();
  assert.ok(p.carte('aListe', '3').classList.contains('on') && p.$('aImprimer').textContent.includes("l'étiquette cochée"));
  assert.strictEqual(memoire['cbdoo.reimpression_vue'], 'bac');
  assert.deepStrictEqual(rangs(p), ['4', '1', '2', '0', '3']);
  // the next opening on this PC is in print order straight away
  memoire['cbdoo.reimpression_vue'] = 'ordre';
  const p2 = await ouvrir(roulement(), memoire);
  p2.$('ancien').onclick();
  await vider();
  assert.deepStrictEqual(numeros(p2), ['n° 1', 'n° 2', 'n° 3', 'n° 4', 'n° 5']);
  // a search in print order: its order alone, at its places in the roll, ticked
  await chercher(p2, '458901');
  assert.deepStrictEqual(numeros(p2), ['n° 1', 'n° 4']);
  assert.deepStrictEqual(cochees(p2), ['n° 1', 'n° 4']);
  assert.ok(p2.$('aTrouve').textContent.includes('Commande 458901 → bac B34'));
  // storage refused (a private window): « Par bac », and the switch still works
  const p3 = await ouvrir(roulement(), 'bloque');
  p3.$('ancien').onclick();
  await vider();
  assert.deepStrictEqual(rangs(p3), ['4', '1', '2', '0', '3']);
  p3.$('aVueOrdre').onclick();
  assert.deepStrictEqual(rangs(p3), ['0', '1', '2', '3', '4']);
  assert.deepStrictEqual(p.erreurs.concat(p2.erreurs, p3.erreurs), []);
});

test('« du n° … au n° … » ticks that run of the roll; « Imprimer » still asks first, then sends those lines', async () => {
  const p = await ouvrir(roulement(), {'cbdoo.reimpression_vue': 'ordre'});
  p.$('ancien').onclick();
  await vider();
  const plage = (du, au) => { p.$('aDu').value = du; p.$('aAu').value = au; p.$('aPlage').onsubmit({preventDefault() {}}); };
  p.$('aListe').onclick({target: p.carte('aListe', '4')});   // n° 5 picked by hand first (12 Oct's n° 61)
  plage('1', '3');
  assert.deepStrictEqual(cochees(p), ['n° 1', 'n° 2', 'n° 3', 'n° 5'], 'added to the tick already there');
  assert.ok(p.$('aImprimer').textContent.includes('4 étiquettes cochées'), p.$('aImprimer').textContent);
  assert.ok(p.$('aRes').textContent.includes('3 étiquettes cochées : du n° 1 au n° 3'), p.$('aRes').textContent);
  // wave 1's confirm still fires: no = nothing goes to the Zebra
  p.reponses.push(false);
  await p.$('aImprimer').onclick();
  await vider();
  assert.strictEqual(p.questions.length, 1);
  const q = p.questions[0];
  assert.ok(q.startsWith('Réimprimer ces 4 étiquettes ?'), q);
  assert.ok(q.includes('• B34 · SUPREME 50% 2 g : préparée le 12/10 à 07:36, sans doute déjà imprimée'), q);
  assert.ok(q.includes('• A34 · TROPICAL LEMON 20 g') && q.includes('une réimpression = un sachet de plus'), q);
  assert.deepStrictEqual(p.posts('/etiquettes/imprimer'), [], 'no: nothing sent');
  // yes: one job of the named file, in file order (the station writes impressions.csv from this call)
  await p.$('aImprimer').onclick();
  await vider();
  assert.strictEqual(p.questions.length, 2);
  assert.deepStrictEqual(p.posts('/etiquettes/imprimer').map((a) => a.corps), [{lignes: [0, 1, 2, 4], fichier: NOM12}]);
  assert.deepStrictEqual(cochees(p), [], 'ticks cleared after the print');
  // ticked again by a range: the confirm now says when they just went out
  plage('2', '2');
  p.reponses.push(false);
  await p.$('aImprimer').onclick();
  assert.ok(/^Réimprimer cette étiquette \?/.test(p.questions[2]), p.questions[2]);
  assert.ok(/• A36 · SUPREME 50% 4 g : déjà imprimée le \d\d\/\d\d à \d\d:\d\d/.test(p.questions[2]), p.questions[2]);
  assert.strictEqual(p.posts('/etiquettes/imprimer').length, 1);
  p.$('aAucune').onclick();
  // one n° alone, a range typed backwards, and ranges outside the file
  plage('4', '');
  assert.deepStrictEqual(cochees(p), ['n° 4']);
  p.$('aAucune').onclick();
  plage('3', '2');
  assert.deepStrictEqual(cochees(p), ['n° 2', 'n° 3']);
  p.$('aAucune').onclick();
  for (const [du, au] of [['2', '9'], ['0', '2'], ['', '']]) {
    plage(du, au);
    assert.deepStrictEqual(cochees(p), [], `${du}-${au}`);
    assert.ok(p.$('aRes').textContent.includes('Plage impossible') && p.$('aRes').textContent.includes('de 1 à 5'));
  }
  // a search narrowed the screen: a range shows the whole roll again, nothing ticked stays out of sight
  await chercher(p, '458904');
  assert.deepStrictEqual(numeros(p), ['n° 5']);
  plage('1', '1');
  assert.deepStrictEqual(numeros(p), ['n° 1', 'n° 2', 'n° 3', 'n° 4', 'n° 5']);
  assert.deepStrictEqual(cochees(p), ['n° 1', 'n° 5']);
  assert.strictEqual(p.$('aTrouve').textContent.trim(), '');
  assert.deepStrictEqual(p.erreurs, []);
});

test('« du n° … au n° … » reads a whole number per box: « 1 - 3 » alone is that run, « 2,5 » or « 1.5 » is refused, never n° 25', async () => {
  // verify2 pages-js#5: every non-digit was stripped, so « 1-3 » ticked n° 13 and « 2,5 » n° 25 without a word,
  // and the next « Imprimer » made one more sticker, one more bag. A roll of 30, so those numbers exist.
  const nom = '2026-10-12 1404 EXPORT ETIQUETTE.xlsx';
  const trente = Array.from({length: 30}, (_, i) => Object.assign(etq('A' + (i + 1), 'SUPREME 50%', 2), {commande: String(458000 + i)}));
  const p = await ouvrir(station({
    '/etiquettes/fichiers': {fichiers: [{nom, quand: '12/10 14:04', export: 'orders-2026-10-12-14-03-28.xlsx', commandes: 30,
                                         bacs: Object.fromEntries(trente.map((e) => [e.cle, e.commande]))}]},
    ['/etiquettes/apercu?fichier=' + encodeURIComponent(nom)]: {etiquettes: trente, cree: '12/10 14:04', imprimante: 'ZDesigner', stock: STOCK},
  }), {'cbdoo.reimpression_vue': 'ordre'});
  p.$('ancien').onclick();
  await vider();
  const plage = (du, au) => { p.$('aDu').value = du; p.$('aAu').value = au; p.$('aPlage').onsubmit({preventDefault() {}}); };
  for (const [du, voulu] of [['1 - 3', ['n° 1', 'n° 2', 'n° 3']], ['2-4', ['n° 2', 'n° 3', 'n° 4']], ['28 à 30', ['n° 28', 'n° 29', 'n° 30']]]) {
    plage(du, '');
    assert.deepStrictEqual(cochees(p), voulu, `« ${du} » in the first box alone is that run`);
    p.$('aAucune').onclick();
  }
  plage(' 7 ', ' 9 ');
  assert.deepStrictEqual(cochees(p), ['n° 7', 'n° 8', 'n° 9'], 'spaces around a number are fine');
  p.$('aAucune').onclick();
  for (const [du, au] of [['2,5', ''], ['1.5', ''], ['-3', ''], ['3', 'abc'], ['abc', '3'], ['1-3', '5'], ['1 2', ''], ['3', '1,2']]) {
    plage(du, au);
    assert.deepStrictEqual(cochees(p), [], `« ${du} » / « ${au} » ticks nothing`);
    assert.ok(p.$('aRes').textContent.includes('Plage impossible'), `${du} / ${au}: ` + p.$('aRes').textContent);
  }
  assert.deepStrictEqual(p.posts('/etiquettes/imprimer'), []);
  assert.deepStrictEqual(p.erreurs, []);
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
