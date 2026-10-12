/**
 * Catherine's page (web/controle.html) with no browser: its script runs in a vm against a tiny DOM
 * built from the page's own markup, a fake fetch and fake timers. Pins the 2026-10-12 changes:
 *   - one question per product with its total, « 5 × NOM »; her « Erreur » picker still names each
 *     bag, and two of five picked read « 2 × NOM » in the note she is about to send (as the server);
 *   - a « Corrigé » parcel says what she flagged the first time and tags that product, a bag Jay
 *     added after the export included (its own question, « (ajouté par Jay) »);
 *   - « Fin de journée » tapped on the bench: her empty page says no more parcels are coming today.
 *
 *   node software/tests/test_controle_page.js [path/to/controle.html]
 */
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const PAGE = path.resolve(process.argv[2] || path.join(__dirname, '..', 'web', 'controle.html'));
const HTML = fs.readFileSync(PAGE, 'utf8');
const SRC = [...HTML.matchAll(/<script>([\s\S]*?)<\/script>/g)].pop()[1];   // the inline one, after zoom.js

// -- a tiny DOM: the page's markup as nodes, nothing rendered ---------------------------------
class Noeud {
  constructor(tag, attrs = {}) {
    this.tagName = String(tag).toUpperCase();
    this.enfants = [];
    this.parent = null;
    this._texte = '';
    this.id = attrs.id || '';
    this.className = attrs.class || '';
    this.hidden = 'hidden' in attrs;
    this.disabled = 'disabled' in attrs;
    this.dataset = {};
    this.attributs = {};
    this.value = '';
    this.title = '';
    for (const [k, v] of Object.entries(attrs)) if (k.startsWith('data-')) this.dataset[k.slice(5)] = v;
    const moi = this;
    this.classList = {
      contains: (c) => moi.className.split(/\s+/).includes(c),
      toggle: (c, on) => {
        const s = new Set(moi.className.split(/\s+/).filter(Boolean));
        if (on === undefined ? !s.has(c) : on) s.add(c); else s.delete(c);
        moi.className = [...s].join(' ');
      },
    };
  }
  get textContent() { return [this._texte, ...this.enfants.map((e) => e.textContent)].join(''); }
  set textContent(v) { this._texte = String(v); this.enfants = []; }
  get firstChild() { return this.enfants[0] || null; }
  appendChild(n) { n.parent = this; this.enfants.push(n); return n; }
  removeChild(n) { this.enfants = this.enfants.filter((e) => e !== n); n.parent = null; return n; }
  setAttribute(k, v) { this.attributs[k] = String(v); }
  focus() {}
  setSelectionRange() {}
  closest(sel) {   // "button" or "[data-x]", the two forms the page asks
    const m = String(sel).match(/^\[data-(\w+)\]$/);
    for (let n = this; n; n = n.parent) if (m ? n.dataset[m[1]] != null : n.tagName === String(sel).toUpperCase()) return n;
    return null;
  }
  tous(pred) {
    const r = [];
    const voir = (n) => { if (pred(n)) r.push(n); n.enfants.forEach(voir); };
    voir(this);
    return r;
  }
}

function construire(html) {   // enough of an HTML parser for this page's own markup
  const corps = html.replace(/<!doctype[^>]*>/i, '').replace(/<!--[\s\S]*?-->/g, '')
    .replace(/<style>[\s\S]*?<\/style>/g, '').replace(/<script[\s\S]*?<\/script>/g, '');
  const racine = new Noeud('body'), pile = [racine], vides = new Set(['meta', 'input', 'br', 'img', 'link']);
  for (const m of corps.matchAll(/<(\/?)([a-zA-Z0-9]+)((?:\s+[^\s=>]+(?:="[^"]*")?)*)\s*>|([^<]+)/g)) {
    if (m[4] != null) {
      if (m[4].trim()) pile[pile.length - 1].appendChild(Object.assign(new Noeud('#text'), {_texte: m[4]}));
      continue;
    }
    const tag = m[2].toLowerCase();
    if (m[1]) {
      const i = pile.map((n) => n.tagName).lastIndexOf(tag.toUpperCase());
      if (i > 0) pile.length = i;
      continue;
    }
    const attrs = {};
    for (const a of (m[3] || '').matchAll(/([^\s=]+)(?:="([^"]*)")?/g)) attrs[a[1]] = a[2] == null ? '' : a[2];
    const n = pile[pile.length - 1].appendChild(new Noeud(tag, attrs));
    if (!vides.has(tag)) pile.push(n);
  }
  return racine;
}

// -- the page, against its station ------------------------------------------------------------
async function ouvrir(etat) {
  const racine = construire(HTML), ecouteurs = {}, appels = [];
  const f = {etat, appels, racine};
  const document = {
    activeElement: null,
    getElementById: (id) => racine.tous((n) => n.id === id)[0] || null,
    createElement: (tag) => new Noeud(tag),
    querySelectorAll: (sel) => {   // ".cur button"
      const [, cls, tag] = String(sel).match(/^\.([\w-]+) (\w+)$/);
      return racine.tous((n) => n.classList.contains(cls))
        .flatMap((c) => c.tous((n) => n !== c && n.tagName === tag.toUpperCase()));
    },
    querySelector: (sel) => {   // "[data-a=envoyer]"
      const [, k, v] = String(sel).match(/^\[data-(\w+)=(\w+)\]$/);
      return racine.tous((n) => n.dataset[k] === v)[0] || null;
    },
    addEventListener: (t, h) => { (ecouteurs[t] = ecouteurs[t] || []).push(h); },
  };
  const fetch = (url, opts = {}) => {
    appels.push({url, opts});
    return Promise.resolve({ok: true, status: 200, json: async () => f.etat, text: async () => ''});
  };
  const sandbox = {
    console: {log() {}, info() {}, warn() {}, error() {}},
    document, fetch,
    WebSocket: class { constructor() { this.onmessage = null; this.onclose = null; } },
    location: {origin: 'http://localhost:8000'},
    Image: class {},
    zoomPhoto: Object.assign(() => {}, {garder() {}}),
    setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {},
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(SRC, sandbox, {filename: path.basename(PAGE)});
  Object.assign(f, {
    $: (id) => document.getElementById(id),
    // a new state from the station, as her 5 s refresh fetches it
    recharger: async (e) => { f.etat = e; vm.runInContext('charger()', sandbox); await vider(); },
  });
  await vider();
  return f;
}
const vider = async () => { for (let i = 0; i < 3; i++) await new Promise((r) => setImmediate(r)); };

const ligne = (nom, v, cadeau) => ({nom, var: v, cadeau: !!cadeau});
const debut = (e1, n) => [{q: 'Commande ' + e1 + ' ?', n: ''}, {q: 'Transporteur GLS ?', n: ''},
                          {q: n + ' produit(s) sur la photo ?', n: ''}];
const colis = (extra) => Object.assign({e1: '458779', e2: 'GLS', e4: 'B12', corrige: false, e9: '',
  photo: null, photo_hd: null, photo_etiquette: null, photo_etiquette_hd: null,
  etiquette_manque: false, etiquette_attendue: false}, extra);
const etat = (extra) => Object.assign({attente: 0, colis: null, suivante: null, suivante_etiquette: null,
  etape: 0, erreur: false, sel: [], note: '', en_erreur: [], journal: [], fin_journee: null}, extra);

const FEUILLES = 'FEUILLES KING SIZE SLIM CBDOO';
const cinq = colis({
  lignes: [0, 1, 2, 3, 4].map(() => ligne(FEUILLES, '')).concat([ligne('AMNESIA HAZE', '2 g', true)]),
  etapes: debut('458779', 6).concat([{q: '5 × ' + FEUILLES, n: '', i: [0, 1, 2, 3, 4]},
                                      {q: '🎁 AMNESIA HAZE 2 g', n: '', i: [5]}]),
});

// -- the checks -------------------------------------------------------------------------------
const tests = [];
const test = (nom, f) => tests.push({nom, f});

test('the same product five times is one question, « 5 × NOM »; her « Erreur » picker still names each bag', async () => {
  const f = await ouvrir(etat({attente: 1, colis: cinq, etape: 3}));
  assert.strictEqual(f.$('pas-q').textContent, '5 × ' + FEUILLES);
  assert.strictEqual(f.$('pas-n').textContent, '', 'no « 1 sur 5 » any more');
  await f.recharger(etat({attente: 1, colis: cinq, etape: 3, erreur: true, sel: [0, 3]}));
  const puces = f.$('prods').tous((n) => n.classList.contains('pchip'));
  assert.strictEqual(puces.length, 6, 'one chip per bag: she can say how many are wrong');
  assert.ok(puces.every((p) => p.textContent.includes(p === puces[5] ? 'AMNESIA HAZE' : FEUILLES)), 'each names its product');
  assert.deepStrictEqual(puces.map((p) => p.classList.contains('on')), [true, false, false, true, false, false]);
  assert.strictEqual(f.$('apercu').textContent, 'il manque 2 × ' + FEUILLES, 'two picked read as the server writes them');
  await f.recharger(etat({attente: 1, colis: cinq, etape: 3, erreur: true, sel: [5], note: 'abîmé'}));
  assert.strictEqual(f.$('apercu').textContent, '🎁 AMNESIA HAZE 2 g : abîmé');
});

test('a « Corrigé » parcel says what she flagged and tags that product, on the step, the ticks and the recap', async () => {
  const etapes = debut('453616', 2).concat([{q: 'SEED WEED 10 g', n: '', i: [0]},
    {q: 'OG KUSH 5 g', n: "vous l'aviez signalé", signale: true, i: [1]}]);
  const c = colis({e1: '453616', corrige: true, e9: 'OG KUSH 5 g : pas sur la photo',
                   lignes: [ligne('SEED WEED', '10 g'), ligne('OG KUSH', '5 g')], etapes});
  const f = await ouvrir(etat({attente: 1, colis: c, etape: 4}));
  assert.ok(!f.$('titre-corrige').hidden && !f.$('titre-signale').hidden);
  assert.strictEqual(f.$('titre-signale').textContent, 'Vous aviez signalé : OG KUSH 5 g : pas sur la photo');
  assert.strictEqual(f.$('pas-q').textContent, 'OG KUSH 5 g');
  assert.strictEqual(f.$('pas-n').textContent, "vous l'aviez signalé");
  assert.strictEqual(f.$('pas-n').className, 'n sig');
  const ns = f.$('faites').tous((n) => n.classList.contains('n'));
  assert.strictEqual(ns.length, 0, 'the steps she ticked carry no tag');
  await f.recharger(etat({attente: 1, colis: c, etape: 5}));
  const recap = f.$('recap').tous((n) => n.classList.contains('sig'));
  assert.ok(recap.length === 1 && recap[0].textContent === "vous l'aviez signalé", 'the recap keeps the tag');
  await f.recharger(etat({attente: 1, colis: cinq, etape: 3}));
  assert.ok(f.$('titre-signale').hidden && f.$('titre-corrige').hidden, 'a first check says nothing of the kind');
  assert.strictEqual(f.$('pas-n').className, 'n');
  // a long note: two lines on the title line, the whole of it on hover (one cut line hid most of it)
  assert.ok(/\.signale \{[^}]*-webkit-line-clamp:2/.test(HTML) && !/\.signale \{[^}]*white-space:nowrap/.test(HTML));
});

test('a bag Jay added after the export: its own question, named « (ajouté par Jay) » in her picker\'s note, tagged once corrected', async () => {
  const jay = (extra) => Object.assign(ligne('WHITE WIDOW V3', '4 g'), {sav: 'ajout'}, extra);
  const etapes = debut('453615', 4).concat([{q: '2 × WHITE WIDOW V3 4 g', n: '', i: [0, 1]},
    {q: '2 × WHITE WIDOW V3 4 g (ajouté par Jay)', n: "vous l'aviez signalé", signale: true, i: [2, 3]}]);
  const c = colis({e1: '453615', corrige: true, e9: 'WHITE WIDOW V3 4 g (ajouté par Jay) : pas sur la photo', etapes,
                   lignes: [ligne('WHITE WIDOW V3', '4 g'), ligne('WHITE WIDOW V3', '4 g'), jay(), jay()]});
  const f = await ouvrir(etat({attente: 1, colis: c, etape: 4}));
  assert.strictEqual(f.$('pas-q').textContent, '2 × WHITE WIDOW V3 4 g (ajouté par Jay)');
  assert.strictEqual(f.$('pas-n').className, 'n sig');
  await f.recharger(etat({attente: 1, colis: c, etape: 4, erreur: true, sel: [3, 2]}));
  assert.strictEqual(f.$('apercu').textContent, 'il manque 2 × WHITE WIDOW V3 4 g (ajouté par Jay)', 'as the server writes it');
});

test('« Fin de journée » on the bench: the empty page says no more parcels today; the last ones say so too', async () => {
  const f = await ouvrir(etat({fin_journee: '15:12'}));
  assert.ok(!f.$('vide').hidden && f.$('vide').classList.contains('fin'));
  // she reads it from the Philippines: the bench's clock is said
  assert.strictEqual(f.$('vide').textContent,
    "Fin de journée : plus aucun colis aujourd'hui (le poste a terminé à 15:12, heure de France).");
  await f.recharger(etat({attente: 2, colis: cinq, etape: 3, fin_journee: '15:12'}));
  assert.strictEqual(f.$('reste').textContent, 'reste 2 à contrôler, les derniers du jour');
  await f.recharger(etat());   // reopened (a late parcel), or the next morning
  assert.strictEqual(f.$('vide').textContent, 'Rien à contrôler pour le moment.');
  assert.ok(!f.$('vide').classList.contains('fin'));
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
