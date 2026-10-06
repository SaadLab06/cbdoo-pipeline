/**
 * The Apps Script cannot run here, so it runs against a fake Sheets: enough to prove the routing,
 * not to prove Google. Checks one parcel per carrier lands in its own tab, an unknown carrier goes
 * to "Autres", a resend updates its row and keeps the human's Contrôle, a carrier change leaves
 * one row, and the first parcel after an update splits an old single "Colis" tab by itself.
 *
 *   node software/tests/test_journal_gs.js
 */
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const JETON = 'secret-de-test';
const ENTETES = 16;   // 16: « Photo étiquette », last (2026-10-05)

// any method we did not need returns the object itself, so preparer()'s formatting chains work
const chainable = (obj) => {
  const p = new Proxy(obj, {get: (t, k) => (k in t ? t[k] : () => p)});
  return p;
};

function fakeSheet(nom, lignes) {
  const rows = [new Array(ENTETES).fill('')].concat(lignes || []);   // row 1: the header
  const sh = chainable({
    rows,
    getName: () => nom,
    getLastRow: () => rows.length,
    deleteRow: (r) => rows.splice(r - 1, 1),
    getRange(r, c, nr, nc) {
      if (typeof r === 'string') return chainable({});   // getRange('G2:G') and friends: formatting
      nr = nr || 1;
      nc = nc || 1;
      const plage = chainable({
        getRow: () => r,
        getValue: () => (rows[r - 1] || [])[c - 1] || '',
        getValues: () => Array.from({length: nr}, (_, i) =>
          Array.from({length: nc}, (_, j) => (rows[r - 1 + i] || [])[c - 1 + j] || '')),
        setValues(vals) {
          vals.forEach((ligne, i) => {
            while (rows.length < r + i) rows.push(new Array(ENTETES).fill(''));
            ligne.forEach((v, j) => { rows[r - 1 + i][c - 1 + j] = v; });
          });
          return plage;
        },
        copyTo: (dest) => dest.setValues(plage.getValues()),
        setRichTextValue(v) { while (rows.length < r) rows.push(new Array(ENTETES).fill('')); rows[r - 1][c - 1] = v; return plage; },
        getRichTextValue() { const v = (rows[r - 1] || [])[c - 1]; return v && v.url ? {getLinkUrl: () => v.url} : null; },
        createTextFinder(texte) {
          return chainable({
            findNext() {
              for (let i = r - 1; i < r - 1 + nr && i < rows.length; i++) {
                if (String(rows[i][c - 1]) === texte) return chainable({getRow: () => i + 1});
              }
              return null;
            },
          });
        },
      });
      return plage;
    },
  });
  return sh;
}

// Drive as a dict of files: ids long enough for the script's link parser, trash is a flag
function fakeDrive() {
  const fichiers = {};
  let n = 0;
  const fichier = (nom, octets) => {
    const id = 'f'.repeat(24) + (++n), f = {id, nom, octets, jete: false};
    f.api = {getId: () => id, getUrl: () => 'https://drive.google.com/file/d/' + id + '/view', setTrashed: (b) => { f.jete = b; }};
    return (fichiers[id] = f);
  };
  const iter = (xs) => { let i = 0; return {hasNext: () => i < xs.length, next: () => xs[i++]}; };
  const dossiers = {};
  const dossier = (nom) => (dossiers[nom] = dossiers[nom] || {
    getFoldersByName: (d) => iter(dossiers['jour:' + d] ? [dossiers['jour:' + d]] : []),
    createFolder: (d) => dossier('jour:' + d),
    getFilesByName: (x) => iter(Object.values(fichiers).filter((f) => f.nom === x && !f.jete && f.dossier === nom).map((f) => f.api)),
    createFile: (blob) => { const f = fichier(blob.nom, blob.octets); f.dossier = nom; return f.api; },
  });
  return {fichiers, DriveApp: {getFolderById: () => dossier('racine'), getFileById: (id) => fichiers[id].api},
          Utilities: {base64Decode: (b) => b, newBlob: (octets, type, nom) => ({octets, nom})}};
}

function harnais(onglets, drive) {
  onglets = onglets || {};
  const proprietes = {FEUILLE: 'f', DOSSIER: 'd', RACINE: 'r'};
  const ss = chainable({
    getSheetByName: (n) => onglets[n] || null,
    insertSheet: (n) => (onglets[n] = fakeSheet(n)),
    getSheets: () => Object.values(onglets).map((sh, i) => Object.assign(sh, {i})),
    deleteSheet: (sh) => { delete onglets[sh.getName()]; },
  });
  const sandbox = {
    console,
    PropertiesService: {getScriptProperties: () => ({
      getProperty: (k) => (k in proprietes ? proprietes[k] : null),
      setProperty: (k, v) => { proprietes[k] = v; },
      setProperties: (o) => Object.assign(proprietes, o),
    })},
    SpreadsheetApp: chainable({openById: () => ss, newRichTextValue: () => {
      const v = {}; const b = {setText: (t) => { v.text = t; return b; }, setLinkUrl: (u) => { v.url = u; return b; }, build: () => v};
      return b;
    }}),
    DriveApp: drive ? drive.DriveApp : chainable({}),
    LockService: {getScriptLock: () => ({waitLock: () => {}, releaseLock: () => {}})},
    ContentService: chainable({createTextOutput: (t) => chainable({texte: t})}),
    Utilities: drive ? drive.Utilities : chainable({}),
    Logger: {log: () => {}},
  };
  const code = fs.readFileSync(path.join(__dirname, '..', 'google', 'journal_colis.gs'), 'utf8')
    .replace("'__JETON__'", JSON.stringify(JETON));
  const api = vm.runInNewContext(code + '\n;({ecrire, doGet, onglet, batir, ONGLETS, VERSION})', sandbox);
  return {api, onglets, proprietes};
}

const colis = (o) => ({postData: {contents: JSON.stringify(Object.assign({
  jeton: JETON, ref: '453615-expedie', statut: 'Expédié', date: '2026-09-18', heure: '10:00:00',
  commande: '453615', bac: 'A11', transporteur: 'GLS', produits: '1 × X', articles: 1,
  cadeau: false, photos_prises: 1, raison: '', photo: null}, o))}});

const lu = (rep) => JSON.parse(rep.texte);
const lignes = (sh) => sh.rows.length - 1;

// one tab per carrier, and only that tab. The tabs are built by the first parcel, not by a deploy.
{
  const {api, onglets} = harnais();
  assert.deepStrictEqual([...api.ONGLETS], ['Colissimo', 'Chronopost', 'GLS', 'Autres']);
  lu(api.ecrire(colis({transporteur: 'GLS'})));
  lu(api.ecrire(colis({ref: '453614-expedie', commande: '453614', transporteur: 'Chronopost'})));
  lu(api.ecrire(colis({ref: '453613-nepart', commande: '453613', transporteur: 'Colissimo',
    statut: 'Ne part pas', raison: 'Client injoignable'})));
  assert.deepStrictEqual(Object.keys(onglets).sort(),
    ['Autres', 'Chronopost', 'Colissimo', 'GLS', 'Résumé']);
  assert.strictEqual(lignes(onglets.GLS), 1);
  assert.strictEqual(lignes(onglets.Chronopost), 1);
  assert.strictEqual(lignes(onglets.Colissimo), 1);
  assert.strictEqual(lignes(onglets.Autres), 0);
  assert.strictEqual(onglets.GLS.rows[1][2], '453615');   // Commande
  assert.strictEqual(onglets.Colissimo.rows[1][5], 'Ne part pas');
}

// the old single "Colis" tab: the first parcel after the update deals it out and deletes it
{
  const vieilles = [
    ['2026-09-17', '09:00:00', '453600', 'A11', 'GLS', 'Expédié', '1 × X', 1, '', '', 1, '', 'OK', 'rien', '453600-expedie'],
    ['2026-09-17', '09:05:00', '453601', 'A12', 'Colissimo', 'Expédié', '1 × Y', 1, '', '', 1, '', '', '', '453601-expedie'],
    ['2026-09-17', '09:09:00', '453602', 'A13', 'Mondial Relay', 'Expédié', '1 × Z', 1, '', '', 1, '', '', '', '453602-expedie'],
  ];
  const {api, onglets, proprietes} = harnais({Colis: fakeSheet('Colis', vieilles)});
  assert.strictEqual(proprietes.VERSION, undefined);   // a deploy runs nothing: the sheet is still v1
  api.ecrire(colis({transporteur: 'Chronopost'}));
  assert.strictEqual(onglets.Colis, undefined);
  assert.strictEqual(lignes(onglets.GLS), 1);          // the old GLS row
  assert.strictEqual(onglets.GLS.rows[1][12], 'OK');   // its Contrôle came along
  assert.strictEqual(lignes(onglets.Colissimo), 1);
  assert.strictEqual(lignes(onglets.Autres), 1);       // Mondial Relay
  assert.strictEqual(lignes(onglets.Chronopost), 1);   // the new parcel
  assert.strictEqual(Number(proprietes.VERSION), api.VERSION);
  api.ecrire(colis({ref: '453616-expedie', commande: '453616', transporteur: 'GLS'}));
  assert.strictEqual(lignes(onglets.GLS), 2);          // built once, not on every parcel
}

// a shipping method that is none of the three is kept, never dropped
{
  const {api, onglets} = harnais();
  const rep = lu(api.ecrire(colis({transporteur: 'Mondial Relay'})));
  assert.strictEqual(rep.onglet, 'Autres');
  assert.strictEqual(lignes(onglets.Autres), 1);
  assert.strictEqual(onglets.Autres.rows[1][4], 'Mondial Relay');   // the real name is kept
}

// the same ref again updates its row and leaves the human's Contrôle alone
{
  const {api, onglets} = harnais();
  api.ecrire(colis({}));
  onglets.GLS.rows[1][12] = 'OK';
  onglets.GLS.rows[1][13] = 'rien à signaler';
  api.ecrire(colis({bac: 'A12'}));
  assert.strictEqual(lignes(onglets.GLS), 1);
  assert.strictEqual(onglets.GLS.rows[1][3], 'A12');
  assert.deepStrictEqual(onglets.GLS.rows[1].slice(12, 14), ['OK', 'rien à signaler']);
}

// carrier changed between two sends: one ref, one row, in the new tab
{
  const {api, onglets} = harnais();
  api.ecrire(colis({transporteur: 'GLS'}));
  api.ecrire(colis({transporteur: 'Colissimo'}));
  assert.strictEqual(lignes(onglets.GLS), 0);
  assert.strictEqual(lignes(onglets.Colissimo), 1);
}

// a wrong secret writes nothing
{
  const {api, onglets} = harnais();
  const rep = lu(api.ecrire({postData: {contents: JSON.stringify({jeton: 'non'})}}));
  assert.strictEqual(rep.ok, false);
  assert.deepStrictEqual(Object.keys(onglets), []);
}

// the Web app URL says which code is deployed and which shape the sheet has
{
  const {api} = harnais();
  const g = lu(api.doGet());
  assert.strictEqual(g.version, 4);
  assert.strictEqual(g.feuille, 0);
  assert.strictEqual(g.pret, true);
  // et si le fichier colle est celui du depot, le secret manque : la page le dit
  assert.strictEqual(g.jeton, 'en place');
  assert.strictEqual(g.empreinte, JETON.slice(0, 4));
}

// le verdict du contrôle : écrit quand il arrive, gardé quand le colis est renvoyé sans lui
{
  const {api, onglets} = harnais();
  api.ecrire(colis({}));
  const sh = onglets.GLS;
  assert.deepStrictEqual(sh.rows[1].slice(12, 14), ['', '']);   // Contrôle, Note d'erreur

  api.ecrire(colis({controle: 'Erreur', note_erreur: 'il manque X'}));
  assert.strictEqual(lignes(sh), 1);                            // toujours une seule ligne
  assert.deepStrictEqual(sh.rows[1].slice(12, 14), ['Erreur', 'il manque X']);

  // une nouvelle photo après correction repart sans verdict : la note ne doit pas s'effacer
  api.ecrire(colis({photos_prises: 2}));
  assert.deepStrictEqual(sh.rows[1].slice(12, 14), ['Erreur', 'il manque X']);

  api.ecrire(colis({controle: 'OK', note_erreur: ''}));
  assert.deepStrictEqual(sh.rows[1].slice(12, 14), ['OK', '']);
}

// two cameras (2026-10-05): the parcel and its shipping label, two files, two links; a retake replaces
// both; a new parcel photo without a label drops the old label; a label camera that failed says so
{
  const drive = fakeDrive();
  const {api, onglets} = harnais({}, drive);
  const rep = lu(api.ecrire(colis({photo: 'COLIS1', photo_etiquette: 'ETQ1'})));
  assert.ok(rep.ok);
  const ligne = () => onglets.GLS.rows[1];
  const vivants = () => Object.values(drive.fichiers).filter((f) => !f.jete).map((f) => f.nom + '=' + f.octets).sort();
  assert.deepStrictEqual(vivants(), ['453615_A11.jpg=COLIS1', '453615_A11_etiquette.jpg=ETQ1']);
  assert.strictEqual(ligne()[9].text, 'Voir la photo');
  assert.strictEqual(ligne()[15].text, "Voir l'étiquette");
  api.ecrire(colis({photo: 'COLIS2', photo_etiquette: 'ETQ2', photos_prises: 2}));   // a retake
  assert.deepStrictEqual(vivants(), ['453615_A11.jpg=COLIS2', '453615_A11_etiquette.jpg=ETQ2']);
  assert.strictEqual(lignes(onglets.GLS), 1);
  api.ecrire(colis({photo: 'COLIS3', photos_prises: 3, etiquette_manque: true}));      // label camera failed
  assert.deepStrictEqual(vivants(), ['453615_A11.jpg=COLIS3']);
  assert.strictEqual(ligne()[15], 'pas de photo');
}

console.log('journal_colis.gs: ALL PASS');
