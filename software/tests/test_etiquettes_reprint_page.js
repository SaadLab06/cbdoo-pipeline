/**
 * « Étiquettes du jour » (web/etiquettes.html) with no browser: its script runs in a vm against a fake
 * station (fetch), a fake confirm() and a tiny DOM. Pins the 2026-10-12 fixes:
 *   - Bug 7 (458757, 9 Oct: a manual reprint made a sixth bag): a reprint of chosen labels asks first,
 *     each label with when it was first printed, « une réimpression = un sachet de plus », in step 3 and in
 *     « Réimprimer une ancienne commande »; nothing is sent when the answer is no; the ticks are cleared
 *     after a print; this round's own labels never printed yet go without a question;
 *   - Bug 5 (458921, 458883, 12 Oct): step 1 shows the « déjà faites » that still have no carrier label,
 *     with the way to book each one.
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

async function ouvrir(routes) {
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
  ({bac, nom, categorie: 'CBD', batch: 4392, poids, ddm: null, cle: bac.replace('🎁', ''), commande: '', imprimee, derniere});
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
