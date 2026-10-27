/**
 * CBDOO - Journal des colis. An Apps Script web app.
 *
 * The expedition station (software/cbdoo/journal.py) POSTs every finished parcel here: the photo
 * goes into a Drive folder (one sub-folder per day), one row goes into the carrier's tab. Since
 * 2026-10-05 the bench has a second camera on the shipping label: its photo goes beside the
 * parcel's, "<order>_<bin>_etiquette.jpg", linked in the last column "Photo étiquette". It runs
 * as the Google account that deploys it, so photos use that account's storage: the station's robot
 * account has none (Google gives service accounts 0 bytes of Drive).
 *
 * One tab per carrier: "Colissimo", "Chronopost", "GLS", plus "Autres" for a shipping method that
 * is none of the three (never drop a parcel). "Résumé" counts them all per day.
 *
 * Set up once, signed in to the Google account that should own the photos:
 *   1. Open https://script.new and replace the code with this file
 *      (label_button/private/journal_colis_A_COLLER.gs has the real JETON in it). Save.
 *   2. Pick the function "installer", Run, allow access. It creates in My Drive the folder
 *      "CBDOO - Journal des colis" holding the sheet "Journal des colis" and a "Photos" folder,
 *      and prints their links in the Execution log. Share that one folder with Lukas.
 *      (Pasted into an existing sheet's Extensions > Apps Script instead, it uses that sheet.)
 *   3. Deploy > New deployment > Web app: Execute as "Me", Who has access "Anyone".
 *      The Web app URL goes into the station's config as journal_url.
 * Changing the code later: Deploy > Manage deployments > edit > New version (same URL), then run
 * "installer" again: it is idempotent, and it splits an older single "Colis" tab per carrier.
 */

const JETON = '__JETON__';   // the station's journal_jeton
// "Photo étiquette" is LAST: added 2026-10-05, after the hidden Réf, so no existing row moves
const ENTETES = ['Date', 'Heure', 'Commande', 'Bac', 'Transporteur', 'Statut', 'Produits',
  'Articles', 'Cadeau', 'Photo', 'Photos prises', 'Raison', 'Contrôle', "Note d'erreur", 'Réf',
  'Photo étiquette'];
const LARGEURS = [90, 70, 85, 50, 100, 95, 300, 65, 60, 105, 95, 140, 90, 260, 60, 120];
const COL = {transporteur: 5, photo: 10, controle: 13, ref: 15, etiquette: 16};
const AUTRES = 'Autres';
const ONGLETS = ['Colissimo', 'Chronopost', 'GLS', AUTRES];
const COULEURS = {Colissimo: '#1d4ed8', Chronopost: '#b91c1c', GLS: '#ca8a04', Autres: '#6b7280'};
// Bump when the tabs change: the next parcel rebuilds the sheet by itself. Deploying a new version
// runs nothing, so a change that only lives in installer() never happens until someone clicks Run.
const VERSION = 4;   // 4: the shipping label's own photo, second camera (2026-10-05)
// The station's nightly backup (2026-10-27), no sheet change so VERSION stays (bumping it rebuilds every
// tab's formats). doGet says "sauvegarde": the station sends only then, an older script would make it a row.
const SAUVEGARDE = 1;
const GARDER = 30;   // nightly backups kept in « Sauvegardes »; older ones go to the Drive trash (30 days)
const NOM_SAUVEGARDE = /^poste-\d{4}-\d\d-\d\d-[A-Za-z0-9-]{1,30}\.zip$/;

function installer() {
  const props = PropertiesService.getScriptProperties();
  if (!props.getProperty('FEUILLE')) {
    // one folder holds the sheet and the photos: share it with Lukas and both open for him
    const racine = DriveApp.createFolder('CBDOO - Journal des colis');
    const neuve = SpreadsheetApp.getActiveSpreadsheet() || SpreadsheetApp.create('Journal des colis');
    DriveApp.getFileById(neuve.getId()).moveTo(racine);
    props.setProperties({FEUILLE: neuve.getId(), DOSSIER: racine.createFolder('Photos').getId(),
      RACINE: racine.getId()});
  }
  const ss = SpreadsheetApp.openById(props.getProperty('FEUILLE'));
  batir(ss);
  props.setProperty('VERSION', String(VERSION));

  Logger.log('1. Folder to share with Lukas: ' + DriveApp.getFolderById(props.getProperty('RACINE')).getUrl());
  Logger.log('2. Journal sheet: ' + ss.getUrl());
  Logger.log('3. Photos: ' + DriveApp.getFolderById(props.getProperty('DOSSIER')).getUrl());
}

/** The tabs this version wants: one per carrier, the old single tab dealt out, the summary.
 *  Idempotent, so both installer() and the first parcel after an update can call it. */
function batir(ss) {
  ONGLETS.forEach(function (nom) { preparer(ss, nom); });
  migrer(ss);
  // a brand-new spreadsheet keeps its empty "Feuille 1": drop what is neither a tab of ours nor used
  ss.getSheets().forEach(function (sh) {
    if (ONGLETS.indexOf(sh.getName()) < 0 && sh.getName() !== 'Résumé' && sh.getLastRow() === 0) {
      ss.deleteSheet(sh);
    }
  });

  const resume = ss.getSheetByName('Résumé') || ss.insertSheet('Résumé');
  const union = ONGLETS.map(function (n) { return "'" + n + "'!A2:F"; }).join(';');
  resume.getRange('A1').setFormula('=QUERY({' + union + '}, "select Col1, count(Col3) ' +
    'where Col6 = \'Expédié\' group by Col1 pivot Col5 order by Col1 desc label Col1 \'Jour\'", 0)');
}

/** One carrier's tab, created and formatted if needed. Safe to call again: same headers, same rules. */
function preparer(ss, nom) {
  const sh = ss.getSheetByName(nom) || ss.insertSheet(nom);
  sh.getRange(1, 1, 1, ENTETES.length).setValues([ENTETES])
    .setFontWeight('bold').setFontColor('#ffffff').setBackground('#0f766e');
  sh.setFrozenRows(1);
  sh.setTabColor(COULEURS[nom] || COULEURS[AUTRES]);
  LARGEURS.forEach(function (w, i) { sh.setColumnWidth(i + 1, w); });
  sh.getRange('G2:G').setWrap(true);
  // Contrôle / Note d'erreur are for people (Lukas's E9, Catherine's check): the station never
  // overwrites them, even when a parcel is validated again.
  sh.getRange('M2:M').setDataValidation(SpreadsheetApp.newDataValidation()
    .requireValueInList(['OK', 'Erreur', 'Corrigé'], true).build());
  const lignes = sh.getRange('A2:P');
  sh.setConditionalFormatRules([
    regle('=$M2="Erreur"', '#fde2e2', lignes),
    regle('=$M2="OK"', '#e3f4ea', lignes),
    regle('=$F2="Ne part pas"', '#fff4ec', lignes),
  ]);
  sh.hideColumns(COL.ref);
  return sh;
}

/** The single "Colis" tab of the first version, dealt out per carrier. Runs once, then never again.
 *  copyTo, not setValues: it keeps the photo link, the colours and the Contrôle already typed. */
function migrer(ss) {
  const vieux = ss.getSheetByName('Colis');
  if (!vieux) return;
  const dernier = vieux.getLastRow();
  for (let r = 2; r <= dernier; r++) {
    const dest = ss.getSheetByName(onglet(vieux.getRange(r, COL.transporteur).getValue()));
    vieux.getRange(r, 1, 1, ENTETES.length).copyTo(dest.getRange(dest.getLastRow() + 1, 1));
  }
  ss.deleteSheet(vieux);
  Logger.log('Ancien onglet « Colis » réparti : ' + Math.max(dernier - 1, 0) + ' ligne(s).');
}

function onglet(transporteur) {
  return ONGLETS.indexOf(transporteur) >= 0 ? transporteur : AUTRES;
}

function chercher(sh, ref) {
  return sh.getRange(1, COL.ref, sh.getLastRow()).createTextFinder(ref).matchEntireCell(true).findNext();
}

function regle(formule, fond, plage) {
  return SpreadsheetApp.newConditionalFormatRule().whenFormulaSatisfied(formule)
    .setBackground(fond).setRanges([plage]).build();
}

function doGet() {
  const props = PropertiesService.getScriptProperties();
  // "version" is the code that is deployed, "feuille" the shape the sheet has: open the Web app URL
  // in a browser to see whether a redeploy really took.
  // "jeton" says whether the pasted file is the one with the real secret in it
  // (label_button/private/journal_colis_A_COLLER.gs) or the repo copy, which still holds the
  // placeholder and refuses every parcel. The secret itself is never returned.
  return reponse({ok: true, service: 'CBDOO journal des colis', pret: !!props.getProperty('DOSSIER'),
    version: VERSION, feuille: Number(props.getProperty('VERSION') || 0), onglets: ONGLETS, sauvegarde: SAUVEGARDE,
    jeton: JETON === '__JETON__' ? 'ABSENT' : 'en place', empreinte: JETON.slice(0, 4)});
}

function doPost(e) {
  try {
    return ecrire(e);
  } catch (err) {   // uncaught, an anonymous caller only gets Google's "cannot open the file" page
    console.error(err);
    return reponse({ok: false, erreur: String((err && err.stack) || err).slice(0, 300)});
  }
}

function ecrire(e) {
  let d;
  try {
    d = JSON.parse(e.postData.contents);
  } catch (err) {
    return reponse({ok: false, erreur: 'JSON illisible'});
  }
  if (JETON === '__JETON__' || d.jeton !== JETON) return reponse({ok: false, erreur: 'jeton refusé'});
  const props = PropertiesService.getScriptProperties();
  if (!props.getProperty('DOSSIER')) return reponse({ok: false, erreur: 'lancez installer une fois'});
  if (d.test) return reponse({ok: true, test: true});
  if (d.sauvegarde) return sauvegarder(props, d);

  const verrou = LockService.getScriptLock();
  verrou.waitLock(30000);
  try {
    const ss = SpreadsheetApp.openById(props.getProperty('FEUILLE'));
    if (Number(props.getProperty('VERSION') || 0) < VERSION) {   // first parcel after an update
      batir(ss);
      props.setProperty('VERSION', String(VERSION));
    }
    const nom = onglet(d.transporteur);
    const sh = ss.getSheetByName(nom) || preparer(ss, nom);
    // the same ref again (a resend, the parcel validated again, a retake) updates its row; a row
    // deleted by hand is simply written again
    const trouve = chercher(sh, d.ref);
    const lienDe = function (col) {   // the link a cell of this parcel's row holds now
      const rt = trouve ? sh.getRange(trouve.getRow(), col).getRichTextValue() : null;
      return rt ? rt.getLinkUrl() : null;
    };
    let lien = '', lienEtq = '';
    if (d.photo || d.photo_etiquette) {
      const racine = DriveApp.getFolderById(props.getProperty('DOSSIER'));
      const jours = racine.getFoldersByName(d.date);
      const jour = jours.hasNext() ? jours.next() : racine.createFolder(d.date);
      if (d.photo) lien = deposer(jour, d.commande + '_' + d.bac + '.jpg', d.photo, lienDe(COL.photo));
      if (d.photo_etiquette) {
        lienEtq = deposer(jour, d.commande + '_' + d.bac + '_etiquette.jpg', d.photo_etiquette, lienDe(COL.etiquette));
      }
    }
    // a new parcel photo without its label (retaken with one camera): the old label photo was the
    // previous press's, it goes to the trash with it
    if (d.photo && !d.photo_etiquette) jeter(lienDe(COL.etiquette));
    const r = trouve ? trouve.getRow() : sh.getLastRow() + 1;
    const garde = trouve ? sh.getRange(r, COL.controle, 1, 2).getValues()[0] : ['', ''];
    // the control station sends its verdict; anything else keeps what the row already had
    const ctrl = d.controle ? [d.controle, d.note_erreur || ''] : garde;
    sh.getRange(r, 1, 1, ENTETES.length).setValues([[
      d.date, d.heure, d.commande, d.bac, d.transporteur, d.statut, d.produits, d.articles,
      d.cadeau ? 'oui' : '', '', d.photos_prises || '', d.raison || '', ctrl[0], ctrl[1], d.ref,
      d.etiquette_manque ? 'pas de photo' : '']]);
    if (lien) {
      sh.getRange(r, COL.photo).setRichTextValue(
        SpreadsheetApp.newRichTextValue().setText('Voir la photo').setLinkUrl(lien).build());
    }
    if (lienEtq) {
      sh.getRange(r, COL.etiquette).setRichTextValue(
        SpreadsheetApp.newRichTextValue().setText("Voir l'étiquette").setLinkUrl(lienEtq).build());
    }
    // a parcel that changed carrier between two sends would leave a twin behind: one ref, one row
    ONGLETS.forEach(function (autre) {
      const sh2 = autre === nom ? null : ss.getSheetByName(autre);
      const jumeau = sh2 ? chercher(sh2, d.ref) : null;
      if (jumeau) sh2.deleteRow(jumeau.getRow());
    });
    return reponse({ok: true, onglet: nom, ligne: r, photo: lien});
  } finally {
    verrou.releaseLock();
  }
}

/** One photo of a parcel in Drive: a retake (the first was not sharp enough, 2026-09-24) or a
 *  resend replaces it. The old files are the same name in the day's folder, plus whatever the row
 *  still links to; they go to the Drive trash (30 days), only after the new one is saved. */
function deposer(jour, nom, base64, ancienLien) {
  const vieux = [];
  const memes = jour.getFilesByName(nom);
  while (memes.hasNext()) vieux.push(memes.next());
  const neuf = jour.createFile(Utilities.newBlob(Utilities.base64Decode(base64), 'image/jpeg', nom));
  vieux.forEach(function (f) { f.setTrashed(true); });
  const ancienId = ancienLien && (ancienLien.match(/[-\w]{25,}/) || [])[0];
  if (ancienId && !vieux.some(function (f) { return f.getId() === ancienId; })) jeter(ancienLien, neuf.getId());
  return neuf.getUrl();
}

/** The station's nightly backup (software/cbdoo/sauvegarde.py): its database, logs and journal.csv zipped,
 *  "poste-YYYY-MM-DD-<machine>.zip", in « Sauvegardes » beside « Photos ». The same name again replaces it;
 *  only the newest GARDER backups stay. Anything else in the folder is never touched nor counted, and the new
 *  file is never trashed (a laptop clock in the past would sort it last). Never a row in the sheet. */
function sauvegarder(props, d) {
  const nom = String(d.nom || '');
  if (!NOM_SAUVEGARDE.test(nom) || !d.fichier) return reponse({ok: false, erreur: 'sauvegarde illisible'});
  // RACINE since installer(); a script pasted into an older sheet: the folder holding « Photos »
  const racine = props.getProperty('RACINE') ? DriveApp.getFolderById(props.getProperty('RACINE'))
    : DriveApp.getFolderById(props.getProperty('DOSSIER')).getParents().next();
  const ici = racine.getFoldersByName('Sauvegardes');
  const dossier = ici.hasNext() ? ici.next() : racine.createFolder('Sauvegardes');
  const vieux = [];
  const memes = dossier.getFilesByName(nom);
  while (memes.hasNext()) vieux.push(memes.next());
  const neuf = dossier.createFile(Utilities.newBlob(Utilities.base64Decode(d.fichier), 'application/zip', nom));
  vieux.forEach(function (f) { f.setTrashed(true); });
  const tous = [];
  const fichiers = dossier.getFiles();
  while (fichiers.hasNext()) {
    const f = fichiers.next();
    if (NOM_SAUVEGARDE.test(f.getName()) && !f.isTrashed() && f.getId() !== neuf.getId()) tous.push(f);
  }
  tous.sort(function (a, b) { return a.getName() < b.getName() ? 1 : -1; });   // the newest day first
  tous.slice(GARDER - 1).forEach(function (f) { f.setTrashed(true); });          // + the new one = GARDER
  return reponse({ok: true, sauvegarde: neuf.getUrl()});
}

function jeter(lien, sauf) {
  const id = lien && (lien.match(/[-\w]{25,}/) || [])[0];
  if (!id || id === sauf) return;
  try { DriveApp.getFileById(id).setTrashed(true); } catch (err) { /* already gone */ }
}

function reponse(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}
