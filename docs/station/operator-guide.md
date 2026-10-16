# Operator guide: using the packing bench day to day

For the people who use the CBDOO "Poste d'expédition" (packing bench) at the LUMECAV warehouse:

| Who | Uses | Sections |
|---|---|---|
| **Packers** (« préparateurs ») | the tablet, the scanner, the foot pedal | [3](#3-start-of-the-day), [5](#5-packing-one-parcel-screen-by-screen), [6](#6-situations-during-packing), [7](#7-a-parcel-catherine-sent-back-red-icon), [8](#8-the-footer-counters-and-the-carrier-pickup), [9](#9-end-of-the-day) |
| **Lukas / the person who prepares the exports** | « Étiquettes du jour » on the laptop | [4](#4-preparing-an-export-étiquettes-du-jour) |
| **Catherine** (remote parcel check, from the Philippines) | her « Contrôle des colis » page | [10](#10-catherine-the-control-page-contrôle-des-colis) |
| **Jay** (customer service, SAV) | his « Vérification SAV » page and the CRM notes | [11](#11-jay-the-sav-page-and-his-changes) |
| **Managers** (Michal) | everything above, to know what "normal" looks like | [2](#2-the-day-at-a-glance), [12](#12-messages-and-what-to-do) |

Related pages: devices, cables, tablet set-up, power-on order: [hardware.md](hardware.md). Catherine's link and how to
restore it: [remote-access.md](remote-access.md). Restarts and updates: [it-runbook.md](it-runbook.md). Problems:
[troubleshooting.md](troubleshooting.md), [faq.md](faq.md). Index: [README.md](README.md).

**Conventions.** Every button and message is quoted **exactly as it appears on screen, in French**, followed by an
English gloss in parentheses. Paths in `code` are relative to the repository root; they show where each behaviour
is written, for a developer or an AI agent who needs to check it. "Unverified" means no file read for this guide
proves it. The older one-page French sheet `docs/EXPEDITION_OPERATOR_GUIDE_FR.md` (2026-09-09) describes an earlier
version (extras scanned, no count, no Catherine page): this guide replaces it.

**Sources and version.** `REPORT.md` means `feedback/whatsapp_2026-10-09_to_10-12/REPORT.md` (the 9 to 12 Oct incident
report). `feedback/` (that report, `feedback/TRACKER.md`, `feedback/messages.log`) is not in git: a copy frozen on
13 Oct is in the `cbdoo-pipeline` zip of the offline handover package `_HANDOVER` (newer rows and messages: see
[README.md](README.md#other-documentation-in-the-repository)). The Word guides (`docs/*.docx`) are only in the
`cbdoo-pipeline` repo. This guide describes Setup `2026.10.16.1312 lien-cloudflare`, installed on the bench laptop on
16 Oct 2026, whose code (commit 1023f95) is in both org repos (`cbdoo-pipeline` `setup3/integration`, `cbdoo-station`
`main`). An older copy (for example Saad's personal `SaadLab06/cbdoo-station` at `ce6a035`) lacks only the bench
message « Le lien de Catherine est coupé depuis HH:MM » and the Cloudflare link on card 6 of « Vérifier les
appareils »; see [hardware.md](hardware.md), "Which version this page describes".

---

## 1. Words on the screens (French → English)

| On screen | Meaning |
|---|---|
| bac | bin (a plastic tray on the shelves, coded like `A12`) |
| commande | order |
| colis | parcel |
| sachet / doypack | bag (the CBD pouch) |
| produit(s) | product(s): every bag or item of the order |
| cadeau (🎁) | gift bag |
| box (📦) | a box product; its bags are listed under it |
| étiquette (sachet / produit) | the sticker on a bag, printed by the Zebra |
| étiquette transporteur / d'expédition / de livraison | the carrier (shipping) label: Colissimo, Chronopost or GLS |
| sac (transporteur) | the carrier's sack the finished parcels go into |
| pédale | the foot pedal (takes the photos) |
| douchette | the barcode scanner |
| portable | the station laptop |
| tablette | the tablet |
| Valider | validate / confirm |
| Ne part pas aujourd'hui | does not leave today |
| Parti à la main | sent by hand (outside the station) |
| Retour au scan | back to scanning |
| pas validé(s) | not validated |
| À garder | keep back (out of the sack) |
| contrôlé(s) | checked (by Catherine) |
| Corrigé | corrected |
| Fin de journée | end of the day |
| hors ligne / en ligne | offline / online |
| Jay a modifié ... | Jay (customer service) changed ... |

---

## 2. The day at a glance

```mermaid
flowchart TD
  A["Morning: laptop on, station open,<br/>tablet shows « Scannez un bac »"] --> B["Lukas: WooCommerce export<br/>(Téléchargements folder)"]
  B --> C["« Étiquettes du jour »<br/>1 export · 2 prepare · 3 doypack stickers<br/>4 A4 planning · 5 carrier labels"]
  C --> D["Team fills the bins<br/>from the planning, stickers on the bags,<br/>carrier label in each bin"]
  D --> E["Packer at the bench:<br/>scan bin · tick products · count ·<br/>pedal photo(s) · « Valider la photo »"]
  E --> F["Green screen: parcel into<br/>the carrier's sack"]
  F --> G["Catherine checks each parcel<br/>from her page: OK or Erreur"]
  G -- "Erreur" --> H["Red ⚠ icon on the tablet:<br/>take the parcel out, fix, new photo"]
  H --> G
  G -- "OK" --> I["Carrier pickup: hand over<br/>the sack, keep « À garder » parcels"]
  I --> J["After the last parcel:<br/>« Fin de journée »<br/>18:00 recap posted automatically"]
  C -. "3-4 exports a day" .-> B
```

Facts behind this picture: the team exports 3 or 4 times a day, each export holds only the new orders
(`software/HANDOFF_2026-09-18_controle.md` §1); an order stays scannable until it is packed or the day turns, and
unfinished work of the last 4 days comes back by itself (`software/cbdoo/poste.py`, `_lot`, `_reporter`,
`REPORT_JOURS = 4`); the bench never prints anything at the bin scan today: carrier labels are printed in bulk at
step 5 of « Étiquettes du jour » (`software/web/etiquettes.html`; `software/setups/versions.txt`, "version A,
transporteur").

---

## 3. Start of the day

Done by the first person in. Hardware details and the power-on order after a power cut are in
[hardware.md §9](hardware.md#9-power-and-power-on-order).

1. **Laptop:** it should already be on (it is not shut down at night). If it was off: switch it on, plugged into
   mains, and log on to Windows. Wait about one minute: the station starts by itself at log-on.
2. **Open the bench window:** double-click the desktop icon **« Poste d'expédition »** (Shipping station).
   - You should see a full-screen window with a white band **« Scannez un bac »** (Scan a bin) and a small button
     **« Pédale (test) »** at the top right.
   - Leave this window open all day. It can be behind other windows or minimised: the scanner (in USB COM mode)
     and the pedal still work ([hardware.md §4.2](hardware.md#42-the-two-modes-usb-com-wanted-and-keyboard-fallback),
     [§5.1](hardware.md#51-what-it-does)). **Only one** such window: a second one says « Le poste est déjà ouvert
     dans une autre fenêtre : utilisez l'autre fenêtre ou fermez-la » (already open in another window).
3. **Tablet:** switch it on (Fully Kiosk opens the bench by itself).
   - You should see the same « Scannez un bac » band and a footer with « Aujourd'hui : X / Y colis › ».
   - If you see **« hors ligne »** (offline) in the footer or an error page, see
     [hardware.md §3.5](hardware.md#35-when-the-tablet-shows-nothing-or-says-hors-ligne). A new or reset tablet
     is connected as in [hardware.md §3.0](hardware.md#30-short-version-for-a-manager-reading-this-on-the-bench)
     (no cable: one web address over the Wi-Fi).
   - **Tablet or Wi-Fi down and parcels waiting?** Pack on the laptop's own « Poste d'expédition » window: it is the
     same screen, touched with the mouse, and needs no network between tablet and laptop (`REPORT.md` §3, Day 0,
     card line "LAN backup").
4. **Printers** (needed for « Étiquettes du jour »): switch on the Zebra for bag stickers, the Zebra « EXPÉDITION »
   for carrier labels and the « Imprimante Logistique » (A4); check paper.
5. **Look at the tablet for warnings between parcels** (thin line under the top band, or in the footer):
   - « Le lien de Catherine est coupé depuis HH:MM » (Catherine's link is down since HH:MM): tell the manager;
     the fix is in [remote-access.md](remote-access.md).
   - « Catherine ne contrôle plus depuis ... · N colis en attente » (Catherine has not checked for ...,
     N parcels waiting; the time is a **duration**, « 25 min » or « 2 h 05 », not a clock time) or « Catherine n'a pas ouvert sa page depuis le démarrage du poste »: normal at night or
     before she starts; tell the manager if it lasts during her working hours.
   - « Feuille : ... » (Sheet: ...): the station cannot read the Google Sheet (often no internet): see
     [§12](#12-messages-and-what-to-do).
6. **Unfinished work from earlier days** shows by itself: parcels photographed but not validated appear in a list
   on the scan screen (« Pas validés : Catherine ne les recevra pas »), see [§6.10](#610-the-pas-validés-list-and-parti-à-la-main).
7. Optional device check: desktop icon **« Vérifier les appareils »** (Check the devices), cards 3 to 6
   ([hardware.md §11](hardware.md#11-the-check-page-vérifier-les-appareils-card-by-card)). Close that page before
   packing (it can hold a camera).

---

## 4. Preparing an export: Étiquettes du jour

For Lukas or whoever prepares the orders. Desktop icon **« Étiquettes du jour »** (Today's labels) opens
`http://localhost:8000/etiquettes` (`software/web/etiquettes.html`). The page is a guided screen:

- At the top: the steps as dots, a title, and the arrows **«←»** / **«→»**. Yellow = what to do now, green = done.
- At the bottom: **« ← Étape précédente »** (Previous step) and **« Étape suivante → »** (Next step). If a step is not
  finished, a short reason appears next to the button.
- The line « Ne fermez pas cette fenêtre pendant une tournée. » (Do not close this window during a round.)
- Top right tools: **« Imprimer une étiquette produit »** (Print one product sticker),
  **« Réimprimer une ancienne commande »** (Reprint an older order), **« ↻ Actualiser »** (Refresh).

Each export goes through steps 1 to 5, then the end screen. Do the steps **in order, one at a time**.

### The label button and the Google Sheet

Older notes, the Word guide `docs/Button Guide.docx` and the folder `label_button/` call this page **"the label
button"** (`label_button/PLAN.md`: "Doypack label button"). There is **no button inside the Google Sheet**: the
desktop icon « Étiquettes du jour » is the button. The station writes into CBDOO's Google Sheet "Préparation
Commande" through Google's API, signed in as the robot account ([configuration.md, section 11](configuration.md#11-credentials-and-accounts-register),
row 1).

**What it changes in the sheet** (production runs "version A" since 8 Oct, `software/setups/versions.txt`):

1. When you click « Préparer les étiquettes » (step 2), and only then, it writes **in one go** (`label_button/button.py` `run()`):
   - the first bin into cell **B3** of tab « Paramètre - 1er bac à définir »;
   - the WooCommerce export from cell A1 of tab « Commande du jour - export commande - » (columns A to AR), with blank
     rows over whatever was left of a longer older paste.
2. It never touches a formula. The sheet calculates the bins, batches and gifts exactly as when the team pasted by hand
   ("the sheet stays the brain", `label_button/PLAN.md`; `docs/Button Guide.docx` section 5).
3. It waits until the sheet has finished (up to 2 minutes), reads the results back (tabs listed in
   [architecture.md, 7.3](architecture.md#73-the-google-sheet-préparation-commande-read-and-written-in-version-a)) and
   builds `EXPORT ETIQUETTE.xlsx` in `Desktop\Étiquettes du jour`.
4. The bench reads the same sheet about every 30 seconds, so the new bins reach the tablet within about 30 seconds
   (`docs/Button Guide.docx` section 1; comment in `button.run()`).

**What the team must not do in the sheet:**

- Do not paste an export by hand into the live sheet, and never use "Restore this version" on it: it erases the
  station's pastes (`feedback/TRACKER.md` T22; [section 13](#13-never-do-this) rule 6).
- Do not rename any tab the station reads: it looks for exact names ([architecture.md, 7.3](architecture.md#73-the-google-sheet-préparation-commande-read-and-written-in-version-a)).
- If the number of active bins changes, fix the bins tab first, as before (`docs/Button Guide.docx` section 3; the
  message names « Technical - BACS OK », see [troubleshooting.md GS-8](troubleshooting.md#gs-8-bins-refused)).
- A product whose box in column A of the product base is unticked disappears from the stickers
  ([configuration.md, section 9](configuration.md#9-settings-outside-the-bench-pc)).

**Version B** (the team pastes, the station only reads) exists, but only through a Setup built with
`"allow_live_sheet": false` ([configuration.md, section 13](configuration.md#13-configuration-recipes)); it is not a
switch on this page. In version B the page says « l'onglet « Commande du jour - export commande - » est vide : collez
d'abord l'export du jour dans la feuille. » or « pas de premier bac dans « Paramètre - 1er bac à définir » (B3). » when
the hand paste is missing (`label_button/button.py` `from_sheet()`).

Developers can run the same code from the command line (`python label_button\button.py`, never against the live sheet):
[development.md, 8.2](development.md#82-the-label-button-label_buttonbuttonpy). Problems with the sheet:
[troubleshooting.md, section 10](troubleshooting.md#10--étiquettes-du-jour--and-the-google-sheet-label-button).

### Step 1: export the orders from WooCommerce

The page lists the steps (exact text from `software/web/etiquettes.html`, section 1; same as `docs/Button Guide.docx` §3):

1. In Chrome, open the CBDOO site: **WooCommerce › Commandes**.
2. At the top of the list, click **« En cours »** (Processing).
3. Tick the orders whose column **« État d'export »** (Export state) is **« - »**.
4. Menu **« Actions groupées »** (Bulk actions): choose **« Exporter en XLSX »**, then click **« Appliquer »** (Apply).
5. The file downloads by itself into **Téléchargements** (Downloads). Do not move it.
6. Come back to the page: it finds the export by itself.

What you should see: « ✓ Export trouvé : \<date heure> » (Export found), then « Cliquez sur le bouton jaune « Étape
suivante » ». Click **« Étape suivante → »**.

If not:

| Message | Meaning | What to do |
|---|---|---|
| « Pas encore d'export dans Téléchargements » | no export file found | Do the export (above). The page finds it by itself. The page reads the **laptop's** Downloads folder: an export made on another PC must be copied into the laptop's Téléchargements (`docs/Button Guide.docx` §5). |
| « Cet export (HH:MM) est déjà fait » | that file was already prepared | « Aucune commande avec « - » dans « État d'export » sur WooCommerce ? Alors il n'y a rien à faire pour le moment. » Otherwise make a new export. To print its stickers again: « Réimprimer les étiquettes de cet export ». |
| buttons « ↻ Chercher l'export à nouveau » / « Utiliser quand même cet export » | the page is unsure the newest file is the right one | Look for the export again, or use it if your manager says so. |
| « ⚠️ N commandes n'ont pas encore été vérifiées par le SAV. » | Jay has not yet checked all orders of this export ([§11](#11-jay-the-sav-page-and-his-changes)) | « Pour attendre Jay : quand il a fini, cliquez sur « Préparer » (ses notes sont relues sur le site). Sinon, continuez : rien n'est bloqué, ses notes d'après s'affichent sur la tablette. » |
| « ⚠️ 1 commande déjà faite n'a pas d'étiquette transporteur » | an order of an earlier export never got its carrier label | Follow the text: create it at the « Transporteur » step before a new export, never in WordPress as well. |

### Step 2: prepare the labels (« Préparez les étiquettes »)

1. Check the field **« Premier bac »** (First bin). The page has already filled the right bin: « Le poste a déjà mis
   le bon bac. Ne le changez pas, sauf si votre responsable vous donne un autre bac. » (Do not change it unless
   your manager gives you another bin.)
2. Click the big yellow **« Préparer les étiquettes »** (Prepare the labels) **once**.
3. Wait. The page says « Ne touchez à rien et ne fermez pas la page. Le sheet calcule (jusqu'à 2 minutes) »
   (Touch nothing, do not close the page, the sheet is calculating, up to 2 minutes). The station pastes the export
   into the Google Sheet "Préparation Commande", the sheet computes the bins, then the station builds the sticker
   file `EXPORT ETIQUETTE.xlsx` in `Desktop\Étiquettes du jour` (`docs/Export2_process_a_confirmer.docx` §3).
4. **Success:** « ✓ C'est prêt : N étiquettes ... · bacs A01 à B12 » (Ready: N stickers, bins ... to ...).
   Click **« Étape suivante → »**.

If the sheet or the site needs something from you:

- A frame asks for a missing value (for example a **batch** or a **category** for a product the product base does not
  know): « Tapez ce qui doit être imprimé sur l'étiquette, puis cliquez sur « Continuer ». Ça va seulement sur les
  étiquettes de cet export. Une case laissée vide sort vide. » (Type what must be printed, then « Continuer »; it
  only goes on this export's stickers; an empty box prints empty.) Since 16 Oct 2026 a missing batch or category
  is **pre-filled from the last sticker printed** for that product, with a hint to check it on the jar
  (`feedback/TRACKER.md` T43, commit 958c2d2). Check the value on the product before continuing.
- **« Continuer sans cette commande »** (Continue without this order) leaves one problem order out; the others get
  their stickers. « Une fois corrigée sur le site, une commande écartée se refait : cochez-la dans WooCommerce même si
  son « État d'export » n'est plus « - », et exportez-la. » (Once fixed on the site, tick it in WooCommerce even if
  its export state is no longer « - », and export it again.)
- « Le site ne correspond pas à l'export : rien n'a été collé » (The site does not match the export: nothing was
  pasted): make a fresh export.
- « Le poste prépare déjà ces étiquettes (une autre fenêtre est ouverte) »: another window is already preparing;
  wait 2 minutes, then « ↻ Actualiser ».
- « Ça n'a pas marché : lisez ce cadre » (It did not work: read this frame): fix what the frame says, then click
  again. Older messages listed in `docs/Button Guide.docx` §4 still apply: « ... batch, catégorie, poids manquant »
  (add the batch or weight in the stock sheet), « le bac ... n'est pas coché dans Technical - BACS OK » (pick an
  active bin), « N commandes mais seulement M bacs actifs à partir de ... » (start from an earlier bin),
  « ... est ouvert (Excel ou ZDesigner) » (close `EXPORT ETIQUETTE.xlsx`, then click again), « Google refuse
  l'accès » (tell IT support).

### Step 3: print the bag stickers (« Imprimez les étiquettes des sachets »)

1. Check that the **Zebra for stickers** is on and has labels.
2. Click the yellow **« Imprimer »** button (it shows how many stickers).
3. **Count the stickers that come out.** The page says « Comptez les étiquettes sorties : il doit y en avoir N. »
   The printer never confirms anything; a sticker in your hand is the only proof
   ([hardware.md §7.1](hardware.md#71-the-three-printers-the-station-uses)).
4. A spoiled sticker or a jam: click that sticker in the **« Aperçu des étiquettes »** (preview) below (it turns
   yellow), then the button **« ... la sélection »** that appears above it (print the selection). The page warns:
   « Attention : une réimpression = un sachet de plus dans le colis. Seulement pour une étiquette perdue, déchirée
   ou mal imprimée. » (A reprint = one more bag in the parcel: only for a lost, torn or badly printed sticker.)
5. Nothing came out: « Rien n'est imprimé. Vérifiez que la Zebra est allumée, puis recliquez. »
6. All good: « Étape suivante → ».

Stickers come out in this order: résines, CBD, hydro, AAAA+, small bud (then TRIM, CBN, CBG), then by variety and
weight. A gift bag prints « CADEAU A24 » left of the bin (`docs/Export2_process_a_confirmer.docx` §4). Print
position adjustments for the manager: [hardware.md §7.2](hardware.md#72-print-position-adjustments-for-the-person-in-charge).

### Step 4: print the planning (« Imprimez le planning des commandes »)

The planning is the A4 sheets with the list of orders, one sheet per poste (A, B, C...).

1. Check that the **« Imprimante Logistique »** (A4) is on and has paper.
2. **« Numéro d'export (la date) »** (Export number, the date): written at the top of each sheet. Leave today's date
   unless told otherwise.
3. Click the yellow **« Imprimer le planning »** (Print the planning). Take the sheets from the printer.
   « ✓ Planning imprimé : N pages ».
4. Link **« Voir le planning à l'écran »** (See the planning on screen) shows it without printing.
5. Printer not found or not printing: « Vérifiez que l'Imprimante Logistique est allumée, puis recliquez. » See
   [hardware.md §7.5](hardware.md#75-when-a-printer-prints-nothing).

The planning of each export is kept: an older export's planning can be printed again later from « Réimprimer une
ancienne commande » › « Réimprimer le planning » (`feedback/TRACKER.md` T41).

### Step 5: carrier labels (« Imprimez les étiquettes transporteur »)

**Every label created here books a real, paid parcel at Chronopost, Colissimo or GLS.** The page says it in a box:
« Chaque étiquette crée un vrai colis, payé chez Chronopost, Colissimo ou GLS. Ne cliquez qu'une fois. »

1. Check that the printer **« EXPÉDITION »** is on and has labels.
2. Click **once** on the yellow **« Créer et imprimer »** (Create and print; the button names how many), then **OK**.
3. Wait: about **5 seconds per order**.
4. Put each carrier label **in its bin**. The labels come out in bin order. Read the messages under the button:
   - « ⚠️ Étiquettes imprimées à part, après la pile : ... Posez chacune à la main dans son bac. Ne les réimprimez
     pas. » (Printed separately after the pile: put each one in its bin by hand; do not reprint.)
   - « Ces bacs n'ont pas d'étiquette dans la pile imprimée : sautez-les en rangeant les étiquettes. » (These bins
     have no label in the pile: skip them when putting labels away.)
   - « ⚠️ Attention : étiquette de livraison non générée pour ... Veuillez vérifier ... dans WooCommerce. » (No label
     for ...: check that order in WooCommerce.)
5. **If the page says « PEUT-ÊTRE » (MAYBE) or that the station did not answer:** a label may have been created anyway.
   **Never create it again, neither here nor in WordPress.** Wait 5 minutes, click « ↻ Actualiser », then follow the
   list of this step. Creating twice means two paid shipments for one order (`software/cbdoo/transporteur.py`).

### End screen and the next export

- The end screen sums up what was done. **« Recommencer (nouvel export) »** (Start again, new export) starts the next
  round.
- If a newer export arrives in Downloads during a round, the page says « Un nouvel export (...) est arrivé.
  Finissez d'abord celui-ci (étiquettes, planning, transporteur). Ensuite, à la fin, cliquez sur « Recommencer » :
  le nouvel export sera pris. » (Finish this one first; then « Recommencer » takes the new one.)
- If the window was closed or the PC restarted in the middle of a round, the page offers **« Reprendre là où j'en
  étais »** (Resume where I was). « Reprendre » only puts the steps back where they were; nothing is redone (no
  prepare, no carrier label, no printing).

### Reprints and single stickers (outside the steps)

Which tool for which reprint:

| You need | Use | Books a parcel? |
|---|---|---|
| the bag stickers of one order (or one sticker of it) that was prepared earlier | Procedure R1 below | no |
| one sticker of a product, for a replacement or an extra bag | Procedure R2 below | no |
| the carrier label of an order whose label already exists, from the laptop | Procedure R3 below | no |
| the carrier label of the parcel open on the tablet | [§6.8](#68-reprint-the-carrier-label-from-the-tablet) | no |
| a sticker for a bag Jay added after the export | button « Imprimer l'étiquette » on that line of the tablet ([§6.7](#67-jays-changes-ajouté-par-jay-retiré-par-jay)) | no |
| the A4 planning of an older export | Procedure R1 steps 1 and 2, then « Réimprimer le planning » under the export list (only for an export whose planning was kept, since 14 Oct, `feedback/TRACKER.md` T41) | no |

Before any reprint, **look at the printer tray and the Windows queue first**: a stuck job can come out later, and a
reprinted bag sticker means one more bag in a parcel ([hardware.md §7.5](hardware.md#75-when-a-printer-prints-nothing)).
Nothing below pastes into the Google Sheet or moves the day's steps (`software/web/etiquettes.html`, section
« Réimprimer une ancienne commande »).

**Procedure R1: reprint the bag stickers of an earlier order** (`software/web/etiquettes.html`, `#anciens`)

1. On the laptop, open « Étiquettes du jour ». Top right, click **« Réimprimer une ancienne commande »**.
   You should see the title « Réimprimer une ancienne commande » and « Pour refaire un test ou remplacer une étiquette
   perdue. Rien n'est recollé dans la feuille, aucun colis n'est créé, les étapes du jour ne bougent pas. »
2. In **« Numéro de commande »** type the order number (digits only) and press **Enter** (or click **« Chercher »**).
   The page finds the export that order was in, shows its bin and ticks its stickers. (Or pick the export in the list
   under « Ou choisissez l'export », the 40 newest are kept.)
3. Under **« Cochez les commandes »**: a ticked order = all its stickers. To print only one, click that sticker (it turns
   yellow). « Tout désélectionner » clears the choice.
4. Click the button « Imprimer l'étiquette cochée » or « Imprimer les N étiquettes cochées » (it reads « Imprimer (rien de
   coché) » and cannot be clicked while nothing is ticked).
5. A box asks « Réimprimer cette étiquette ? » (or « Réimprimer ces N étiquettes ? ») and lists, for each sticker, when it
   was first printed, then « Attention : une réimpression = un sachet de plus dans le colis. Seulement pour une
   étiquette perdue, déchirée ou mal imprimée. » Click **OK** only if that is your case.
6. **You should see** « ✓ 1 étiquette envoyée à la Zebra » (or « ✓ N étiquettes envoyées à la Zebra ») and « Vérifiez
   qu'elle est bien sortie. » Take it from the Zebra.
   - « Rien n'est imprimé » and « Vérifiez que la Zebra est allumée, puis recliquez. »: switch the Zebra on, check the
     labels, click again ([hardware.md §7.5](hardware.md#75-when-a-printer-prints-nothing)).
7. **« ← Retour aux étapes »** goes back to the day's round.

**Procedure R2: one product sticker on demand** (`software/web/etiquettes.html`, `#unique`)

1. « Étiquettes du jour », top right, **« Imprimer une étiquette produit »**. Title « Imprimer une étiquette produit ».
2. **« Variété »**: type the start of the name and choose it in the list. While « Imprimer » cannot be clicked, the reason is
   written next to it, for example « Variété inconnue de la base produit : choisissez-la dans la liste. » (a name the
   product base does not have) or « La base produit n'est pas lue : cliquez sur « ↻ Actualiser » en haut. »
3. **« Grammes »**: the weight, for example `4`. **« Étiquettes »**: how many (1 to 20).
4. Optional: **« Bac »** (printed top right) and **« Commande »** (printed at the bottom). The order fills itself from the
   bin: check it, or type the right one.
5. Check the preview, then click **« Imprimer »**.
6. **You should see** « ✓ Imprimé : 1 étiquette NAME 4 g · batch NNNN ». The batch and the category come from the product
   base; « batch vide » means the base has none for that product: fix the base first
   ([troubleshooting.md PRN-6](troubleshooting.md#prn-6-missing-product-information-at-preparer)). Each sticker made here is
   written to `Desktop\Étiquettes du jour\etiquettes_a_la_main.csv`.

**Procedure R3: reprint a carrier label from the laptop** (`software/web/etiquettes.html`, `aTransp`)

1. Do Procedure R1 steps 1 to 3 for that order (one order ticked).
2. Click **« Réimprimer l'étiquette transporteur (1 commande) »**. It sends the label the shop already made to the
   « EXPÉDITION » printer; it **never books** a parcel (`creer: false`).
3. **You should see** « ✓ 1 étiquette transporteur sur ... » followed by the printer's name, and a line with the
   order, the carrier and the tracking number. « Rien n'est imprimé » plus a reason: read it; « Imprimante EXPÉDITION introuvable » is
   [troubleshooting.md CAR-5](troubleshooting.md#car-5-expedition-printer-not-found).
4. If the button says **« Créer l'étiquette transporteur (commande N) »** instead, that order has **no** carrier label
   yet: clicking it (then OK on « Créer l'étiquette transporteur de la commande N ? Le colis est réservé et payé chez
   ... ») **books and pays a real parcel**. Do it only if you are sure no label exists, never also in WordPress. If it
   answers « PEUT-ÊTRE » or nothing, never click again: the button shows « Étiquette transporteur en vérification :
   « ↻ Actualiser » dans 5 minutes » ([step 5](#step-5-carrier-labels--imprimez-les-étiquettes-transporteur-) rule 5).

---

## 5. Packing one parcel, screen by screen

**Look at the tablet, not the laptop.** The tablet always says the one thing to do next. The scanner and the pedal
are on the laptop side; the finger is on the tablet.

```mermaid
stateDiagram-v2
  [*] --> Scan: « Scannez un bac »
  Scan --> List: scan the bin's QR
  List --> List: touch ✓ as each product goes in
  List --> Count: all lines ticked
  Count --> List: « ← Revoir les produits »
  Count --> Photo1: right number (or wrong twice)
  Photo1 --> Photo2: pedal press 1 (parcel photo)
  Photo2 --> Check: pedal press 2 (shipping label photo)
  Photo1 --> Check: no label camera configured
  Check --> Photo1: blurred: press the pedal again
  Check --> Green: « Valider la photo »
  Green --> Scan: parcel into the carrier's sack, scan the next bin
  List --> Scan: « ← Retour au scan » (nothing lost)
  List --> Scan: « Ne part pas aujourd'hui » + reason
```

### 5.1 Scan the bin

1. Take a bin from the trolley. Hold its QR label under the scanner (no trigger to pull).
2. **You should see** on the tablet, within about a second:
   - the **bin code** in large type (for example `A12`), « **Commande** 123456 » (Order) and the **carrier** in a pill
     (Colissimo, Chronopost or GLS);
   - a progress line **« Produits › Nombre › Photo › Valider »** (Products › Count › Photo › Validate), with « Photo 1/2 »
     when there is a shipping-label camera;
   - the **list of products** of the order, one line each, with an empty ✓ box on the right;
   - under the list, an instruction box: « N produit(s) à valider » (N products to validate).
3. Sometimes there is more at the top (read it before packing):
   - « Note de commande : ... » (Order note): the customer's or the team's note.
   - An orange/red band « Jay a modifié cette commande après l'export : ... » (Jay changed this order after the export):
     see [§6.7](#67-jays-changes-ajouté-par-jay-retiré-par-jay).

If nothing happens when you scan, see [§12](#12-messages-and-what-to-do) and
[hardware.md §4.4](hardware.md#44-when-the-scanner-does-nothing).

### 5.2 What the lines mean

| Line looks like | Meaning | What you do |
|---|---|---|
| `AMNESIA HAZE   2 g` with an empty box | a bag to put in | put it in the parcel, touch its ✓ |
| `🎁 NAME   4 g` | a gift bag | same: it counts as a product |
| `📦 BOX ...` heading, no box | a box; its bags are the lines under it | nothing to tick on the heading: tick each bag (`feedback/TRACKER.md` T31) |
| tag « ajouté par Jay » (added by Jay) | Jay added this bag after the export | put it in and tick it; if it has no sticker, button « Imprimer l'étiquette » prints one ([§6.7](#67-jays-changes-ajouté-par-jay-retiré-par-jay)) |
| tag « retiré par Jay : ne pas mettre » (removed by Jay: do not put in) | Jay removed it | **do not** put it in; its box is greyed |
| tag « retiré par Jay : à sortir du bac » (removed: take it out of the bin) | it was already in the bin | take it out; tick its box once it is out |

The list on the tablet is the list of stickers printed for this order, so a gift bag or a box's bags cannot be
forgotten (`software/cbdoo/poste.py` module docstring). Bags are **touched, not scanned**, because a scanner cannot tell
which bag of the order just went in (`docs/EXPEDITION_TABLE.md`, 2026-09-11 note).

### 5.3 Tick each product as it goes in

1. Open a mailer (pochette). Put the products in **one at a time**.
2. **Touch the ✓ box of each line at the moment that product goes into the parcel**, never before. The tick is the
   only record that it is really in (`docs/EXPEDITION_OPERATOR_GUIDE_FR.md`, "Ce qui est obligatoire").
3. A long order scrolls: a grey scroll bar appears at the right of the list when there is more below (`feedback/TRACKER.md` T28).
4. Touched the wrong line? Touch it again to untick it.

### 5.4 Count the products (« Nombre de produit ? »)

When every line is ticked, the tablet asks **« Nombre de produit ? »** (How many products?) with « Tout est coché :
comptez les produits dans le bac » (All ticked: count the products in the bin) and buttons **1 to 20**.

1. Count the bags you packed (a gift counts as one; a box's label does not count, its bags do).
2. Touch the number. More than 20: **« 21 et plus › »** (21 and more), and **« ‹ 1 à 20 »** to go back.
3. Want to look at the list again first: **« ← Revoir les produits »** (Review the products), then
   **« Nombre de produit → »** to come back to the count.
4. **Right number:** the next step (photo) comes at once.
5. **Wrong number once:** « N ne correspond pas : recomptez les produits du bac » (N does not match: recount).
6. **Wrong twice:** the photo is allowed anyway, with a red box **« Compté X, attendu Y »** (Counted X, expected Y) and
   « Touchez ici pour recompter, ou vérifiez puis appuyez sur la pédale » (Touch here to count again, or check, then
   press the pedal). A bag is really missing or extra: check the bin and the parcel. Catherine will see the photo.

Source: `software/cbdoo/poste.py` `compter()`, `recompter()`; `software/web/poste.html` `ouverte()`.

### 5.5 Take the photo(s) with the pedal

1. The tablet says **« Prendre photo »** (Take the photo) and « Produits sous la caméra, appuyez sur la pédale »
   (Products under the camera, press the pedal).
2. Put the parcel **open** on the photo mat, products visible. **Press the pedal once.**
3. **You should see** the photo appear on the tablet (card « PHOTO COLIS »). The light copy appears first, the sharp
   original loads when you touch the photo.
4. **If a shipping-label camera is set up** (this is the case on the bench since 2026-10-04/05), the tablet then says
   **« APPUYEZ ENCORE SUR LA PÉDALE »** (PRESS THE PEDAL AGAIN) with « 2e photo : l'étiquette d'expédition, sous la
   caméra 2 » (2nd photo: the shipping label, under camera 2). Put the carrier label (it came in the bin) under
   camera 2 and **press the pedal again**. The card becomes « PHOTOS COLIS + ÉTIQUETTE ». (Whether the label is stuck
   on the parcel before this photo or shown loose is up to the team: unverified.)
5. The pedal does nothing? Read the tablet: « Scannez un bac d'abord » (scan a bin first), « Validez les produits de la
   commande d'abord ! » (tick the products first), « Comptez les produits du bac d'abord ! » (count first). Other
   cases: [hardware.md §5.3](hardware.md#53-when-the-pedal-does-nothing).

### 5.6 Check the photo, then validate

1. The tablet says **« Vérifiez la photo, puis validez »** (Check the photo, then validate).
2. Touch a photo to enlarge it (« 🔍 Agrandir »): pinch or double-tap to zoom, « ✕ » to close.
3. Blurred or badly framed? **Press the pedal again**: a new photo replaces it (« Photo floue ? Appuyez de nouveau sur
   la pédale »; with two cameras both photos are taken again).
4. Label unreadable? « Étiquette lisible ? Touchez-la pour la revoir. Floue : pédale, les 2 photos se refont ».
5. Touch the big yellow **« Valider la photo »** (Validate the photo).
   - If it is pale and answers « Appuyez encore sur la pédale : il manque la photo de l'étiquette » (press again, the
     label photo is missing): take the second photo first.
   - If the label camera failed, the tablet says « Pas de photo de l'étiquette (...), puis appuyez de nouveau sur la
     pédale »; « Valider » is then allowed and Catherine sees "pas de photo de l'étiquette".

**Nothing becomes "shipped" without a photo.** The station refuses « Valider » if a line is unticked, the count is not
done, or there is no photo (`software/cbdoo/poste.py` `valider()`). The photo is the only proof of what was in the
parcel if a customer complains weeks later.

### 5.7 Green screen: into the sack

1. **You should see** a full green screen with the carrier's name in large letters (for example **COLISSIMO**) and
   « Emballez, puis déposez dans le sac Colissimo » (Seal it, then put it in the Colissimo sack).
2. Close the mailer and put the parcel into **that carrier's sack**. Put the empty bin on the empties stack.
3. The footer counter goes up by one (« Aujourd'hui : X / Y colis »).
4. Scan the next bin. (Pressing the pedal on the green screen reopens the photo screen of the same parcel, for a retake.)

At validation the parcel goes into Catherine's queue with its photo(s), and a row with the photo is written to the
parcel journal (Google Sheet "Journal des colis" and its Drive folder, one tab per carrier) in the background
(`software/HANDOFF_2026-09-15_bench_golive.md` §7). If the journal cannot send, the footer shows « Journal : N colis pas
encore envoyé(s) » and it retries by itself (after 30 s, then longer waits up to 5 minutes, `software/cbdoo/journal.py`):
packing is not blocked.

---

## 6. Situations during packing

### 6.1 You scan another bin while a parcel is open (« Passer au bac X ? »)

Orange band **« Passer au bac X ? »** (Move to bin X?) with « Le colis 123456 (bac A12) reste tel quel, vous le
reprendrez en scannant son bac » (the parcel stays as it is; scan its bin to pick it up again).

- **« Oui, bac X »** (Yes, bin X): the current parcel is left as it is (ticks and photo kept), X opens.
- **« Non, je reste »** (No, I stay): back to the current parcel.

### 6.2 « PAS VALIDÉ : Catherine ne le recevra pas »

Red band (NOT VALIDATED: Catherine will not get it) when you try to leave a parcel that **has a photo but was not
validated**: « Colis 123456 (bac A12) : photo prise, mais « Valider la photo » pas touché ». This exists because two
parcels left that way on 12 Oct were never checked (`feedback/TRACKER.md` T14). Choose:

- **« Continuer ce colis »** (Continue this parcel): back to it.
- **« Valider puis passer au bac X »** (Validate, then move to bin X) or **« Valider la photo »**: validates it with the
  same checks, then goes on; the next screen reminds « Colis ... validé : déposez-le dans le sac ... ».
- **« Ne part pas aujourd'hui »** (Does not leave today): pick the reason, then « Confirmer » ([§6.4](#64-ne-part-pas-aujourdhui-a-parcel-that-does-not-leave)).

For a parcel validated earlier and photographed again (a retake), the band reads « Nouvelle photo pas validée :
Catherine garde la première » (New photo not validated: Catherine keeps the first one).

### 6.3 « ← Retour au scan » (back to scanning)

Bottom left on the order screen. Closes the parcel **without recording anything**: its ticks and photos stay in the
database, and scanning its bin again picks it up where it was (`software/cbdoo/poste.py` `quitter()`). If the parcel has
an unvalidated photo, you get the « PAS VALIDÉ » question first.

### 6.4 Ne part pas aujourd'hui (a parcel that does not leave)

Button on the order screen (not shown for a parcel already validated). Use it when a product is missing or the
parcel must wait:

1. Touch **« Ne part pas aujourd'hui »**.
2. Choose a reason: **« Produit manquant »** (product missing), **« Autre »** (other), or **« Parti à la main »** (sent by
   hand, outside the station).
3. Touch **« Confirmer »** (or **« Annuler »** to cancel).

The order is set aside: it is not counted as shipped, appears in the 18:00 recap as « Pas expédiées », and the journal
records the reason (« Parti à la main » keeps its photo if one was taken) (`software/cbdoo/poste.py` `ne_part_pas()`).
A parcel with a doubt should be set aside: a late parcel costs much less than a wrong one
(`docs/EXPEDITION_OPERATOR_GUIDE_FR.md`).

**To take a set-aside order up again** (the missing bag arrived): **scan its bin again**. On the same day this
takes the set-aside order back, unless a later export gave that bin to another order (then the scan opens the new
order) (`software/cbdoo/poste.py` `_par_bac()` docstring; blocker #31 of `docs/2026-10-06_station_blockers.md` is
older than this code). If the bin now belongs to another order, or the order was set aside on an earlier day,
**type its order number on the laptop keyboard and press Enter** (bench window in front): the tablet says
« Commande 123456 (bac A12) mise de côté (Produit manquant) : reprise » and opens it (`software/cbdoo/poste.py`
`quel_bac()`; earlier days' unfinished work is kept for 4 days, `REPORT_JOURS = 4`).

### 6.5 Which bin is this order in? (type the order number)

On the laptop, with the bench window in front, type the **order number** (digits only) and press **Enter**. The tablet
shows for 8 seconds « Commande 123456 → bac B23 » (Order → bin), with « (déjà emballée) » (already packed),
« (ne part pas aujourd'hui) » or « (photo prise, pas validée) » when relevant. Nothing is opened, except an order that
was photographed and not validated or set aside, which opens directly. « Commande 123456 : pas dans les bacs du jour »
means the order is not in today's bins (`software/cbdoo/poste.py` `quel_bac()`).

### 6.6 A bin that was already packed

- **Packed today:** the tablet says « Commande 123456 déjà emballée à 10:35 [et contrôlée OK] : « Retour au scan »,
  ou une nouvelle photo si elle n'était pas bonne » (already packed at ...; back to scan, or a new photo if it was not
  good). The parcel opens in **correction** mode with its validated photos shown as « Photos validées à 10:35 » (look
  only). To retake: press the pedal, then « Valider la photo ». To leave: **« ← Retour au scan »** (`feedback/TRACKER.md` T37).
- **Packed on an earlier day:** « Commande 123456 déjà emballée le 14/10 à 09:12 : rien à refaire » (nothing to redo).
  It left that day.

### 6.7 Jay's changes (ajouté par Jay, retiré par Jay)

Jay (customer service) can add or remove bags in an order through the CRM, which writes the change into the shop's
order note. A change written **before** the export is already in the stickers. A change written **after** the export
shows on the tablet (`docs/Export2_process_a_confirmer.docx` §2; `software/web/poste.html` `sav()`):

- a band « Jay a modifié cette commande après l'export : ... » at the top;
- lines tagged « ajouté par Jay » (to put in and tick), « retiré par Jay : ne pas mettre » or « retiré par Jay : à
  sortir du bac » ([§5.2](#52-what-the-lines-mean));
- a bag Jay added usually has **no sticker**: the line has a button **« Imprimer l'étiquette »** (Print the sticker).
  Touch it **once**; it shows « Impression… », then « Étiquette imprimée : NAME 4 g ». A second touch within a minute is
  refused with « Étiquette déjà envoyée : regardez l'imprimante avant de réimprimer » (already sent: look at the
  printer before reprinting). If the product is unknown: « « NAME » n'est pas dans la base produit : pas d'étiquette, à
  faire à la main » (not in the product base: do it by hand).
- If Jay changes an order **after its photo**, the station asks to count again or retake the photo (« Jay a modifié
  cette commande : recomptez », « Reprenez la photo : Jay a modifié la commande »).
- Footer « Note SAV non vérifiée sur le site » (SAV note not checked on the site): the shop was too slow to answer for
  the open parcel; Jay's latest change may be missing. Check with Jay if in doubt.

### 6.8 Reprint the carrier label from the tablet

On an open or corrected parcel, button **« Réimprimer l'étiquette transporteur »** (Reprint the carrier label) at the
bottom. **Two touches:** the first turns it red **« Confirmer : réimprimer l'étiquette transporteur »**, the second
(within 5 s) prints it on the « EXPÉDITION » printer. It **never books** a new parcel (`feedback/TRACKER.md` T40). Answers:

- « Étiquette transporteur de la commande 123456 réimprimée » (reprinted).
- « Pas encore d'étiquette transporteur pour la commande 123456 : faites-la depuis « Étiquettes du jour » » (no label
  yet: create it from « Étiquettes du jour », step 5 or « Réimprimer une ancienne commande »).
- « Étiquette transporteur déjà réimprimée : regardez l'imprimante avant de réimprimer » (already reprinted: look at the
  printer first).

### 6.9 Something is wrong with the bin

| Situation | What to do |
|---|---|
| A product on the list is **not in the bin** | Do not close this parcel. « Ne part pas aujourd'hui » › « Produit manquant », or put the bin aside and come back to it ([§6.4](#64-ne-part-pas-aujourdhui-a-parcel-that-does-not-leave)). |
| An extra bag in the bin that is not on the list | Check its sticker (order number, bin). Do not pack it. If the doypack QR camera reads it, the tablet says « Sachet de la commande X : il n'est pas de ce colis ! » (bag of order X: not from this parcel). |
| The bin's QR does nothing | See [§12](#12-messages-and-what-to-do). |

### 6.10 The Pas validés list and Parti à la main

Parcels **photographed but never validated** today (or on the last days) are not sent to Catherine nor to the journal.
They show:

- in the footer as a red link **« ⚠ N pas validé(s) »**, and
- between parcels, on the scan screen, as a list headed « Pas validés : Catherine ne les recevra pas. Scannez le bac ou
  tapez le numéro sur le portable, puis « Valider la photo » ou « Ne part pas aujourd'hui » ».

Each line shows bin, customer, order, carrier and « Photo prise à HH:MM, jamais validée ». For each one:

1. **It is still here:** scan its bin (or type its order number if the line says the bin now belongs to another order),
   check, and « Valider la photo » or « Ne part pas aujourd'hui ».
2. **It already left by hand:** touch **« Parti à la main »** on its line; it turns red **« Confirmer : parti à la
   main »**; touch again within 5 s. The journal records it as sent by hand with its photo, and it leaves the list
   (`software/cbdoo/poste.py` `parti_a_la_main()`).

---

## 7. A parcel Catherine sent back (red icon)

When Catherine finds a problem she clicks « Erreur » on her page. On the tablet a **red icon « ⚠ N »** appears at the top
right (N = parcels to correct). Parcels Jay changed **after** their packing also appear there, marked « SAV »
(`software/web/poste.html` `alertes()`).

1. **Finish the parcel you are on** first (with a parcel open, the list says « Terminez le colis en cours, puis
   touchez-en un pour le corriger »).
2. Touch the red icon. A list opens: « Touchez-en un pour le corriger » (Touch one to correct it). Each line reads
   « ERREUR · bin · customer · order », with Catherine's note under it (or « (pas de note) »).
3. Touch the parcel. It opens in **correction** mode: « en correction (bac libéré) » (in correction, bin freed), no bin
   code, the list read-only (except Jay's changes), and the instruction **« Correction : prenez une nouvelle photo »**
   with her note.
4. **Take the parcel back out of the carrier's sack**, fix it (add or remove what her note says).
5. Press the pedal for a **new photo** (a correction always needs a new photo), then **« Valider la photo »**.
6. The parcel goes back **first** in Catherine's queue, marked « Corrigé », with her note (« Vous aviez signalé : ... »).
   The red icon count goes down. Put the parcel back in its sack.

Source: `software/HANDOFF_2026-09-18_controle.md` §2; `software/cbdoo/poste.py` `corriger()`, `valider()`.

---

## 8. The footer: counters and the carrier pickup

The footer is at the bottom of every tablet screen (`software/web/poste.html` `footer()`):

| Footer item | Meaning | Touch it to |
|---|---|---|
| « Aujourd'hui : X / Y colis › » (Today: X / Y parcels) | X parcels validated today out of Y orders of the day | open « Pas comptés dans « Aujourd'hui » : où en est chaque commande » (not counted yet: where each order stands, by carrier): « pas commencé » (not started), « commencé : n / m coché(s) » (started), « photo prise, pas validée » (photo taken, not validated)... |
| « À garder : N » (Keep back: N), red when N > 0 | parcels packed today that must **stay out of the carrier's sack at pickup**, with the reason (not yet checked by Catherine, sent back by her, changed by Jay after packing, unknown carrier) | open « À garder hors du sac au passage du transporteur » |
| « ⚠ N pas validé(s) » | photographed, never validated ([§6.10](#610-the-pas-validés-list-and-parti-à-la-main)) | open that list |
| « Colissimo 9/25 » + « contrôlés 7 » (one block per carrier) | packed / expected for that carrier, and how many Catherine checked OK | |
| red text on the right | a warning: « hors ligne », « Feuille : ... », « Journal : N colis pas encore envoyé(s) », « Note SAV non vérifiée sur le site », Catherine's status | see [§12](#12-messages-and-what-to-do) |
| « Fin de journée » / « Rouvrir la journée » (between parcels) | end the day / reopen it | [§9](#9-end-of-the-day) |

**At carrier pickup:** a carrier's sack is complete when its block shows packed = expected (for example « GLS 5/5 »).
It is fully checked when « contrôlés » equals the packed number. **Keep the « À garder » parcels out of the sack**
(`feedback/TRACKER.md` T12; `software/cbdoo/recap.py` notes Colissimo left at 15:12 on 9 Oct while packing ran to 14:55).

---

## 9. End of the day

1. After the last parcel, between two parcels, touch **« Fin de journée »** (End of day) in the footer.
2. If something is not finished, the tablet asks **« Fin de journée ? »** and lists it: « N commande(s) pas validée(s) :
   A12 (123456), ... », « N colis renvoyé(s) par Catherine pas corrigé(s) : ... », « N colis modifié(s) par Jay après
   l'emballage : ... ». Choose **« Oui, fin de journée »** (Yes, end of day) or **« Non, je continue »** (No, I go on).
   Nothing is validated or set aside for you.
3. **You should see** « Journée terminée à HH:MM » (Day finished at ...) with « Catherine est prévenue : plus aucun colis
   aujourd'hui. Un colis validé rouvre la journée » (Catherine is told no more parcels today; a validated parcel reopens
   the day). Her page then says « Fin de journée : plus aucun colis aujourd'hui (le poste a terminé à HH:MM, heure de
   France). »
4. Tapped too early? **« Rouvrir la journée »** (Reopen the day). A parcel validated afterwards, or a new export, reopens it
   by itself, and the tablet says « Journée rouverte : touchez « Fin de journée » après le dernier colis ».
5. At **18:00** the station posts the day's recap to Slack `#expedition` (parcels per carrier, errors and corrections,
   parcels not checked by the cut-off time (14:00 by default), parcels not shipped with their reason, parcels not
   validated). Without Slack it writes a text file in `Desktop\Étiquettes du jour` (`software/cbdoo/recap.py`).
6. **Leave the laptop on, lid open, plugged in.** Catherine may still be checking from the Philippines and her queue and
   photos are on the laptop ([hardware.md §9.4](hardware.md#94-end-of-day)). Put the tablet on charge.

Source: `software/cbdoo/poste.py` `fin_journee()`, `rouvrir_journee()`; `software/web/poste.html` `pasFini()`.

---

## 10. Catherine: the control page Contrôle des colis

Catherine checks every validated parcel from her own computer, from the Philippines, through **her link** (a bookmark
that contains her key: never share or screenshot it). The first time she opens it a cookie is set for a year, so the
bookmark keeps working (`software/HANDOFF_2026-09-20_controle_distant.md`, "La clé"). If her link stops working, see
[remote-access.md](remote-access.md). The page is `software/web/controle.html`.

### 10.1 What the page shows

- Top bar: « Contrôle des colis », « reste N à contrôler » (N left to check), a status **« en ligne »** (green) or
  **« hors ligne »** (red), and two buttons: « En erreur : N » (in error) and « Contrôlés aujourd'hui : N » (checked today).
  Either button opens a drawer « Aujourd'hui » (Today) with « En erreur, en attente de correction » (in error, waiting for
  correction) and the list of parcels checked today with OK / Erreur; « Fermer » closes it.
- One parcel at a time, **oldest first**; a corrected parcel comes back **first**. Title: bin, « Commande N », the carrier,
  and « Corrigé » plus « Vous aviez signalé : ... » (You had reported ...) on a corrected parcel.
- The parcel photo and, if taken, the shipping-label photo (« Étiquette »). Click a photo (« 🔍 Agrandir ») to zoom:
  pinch, double-tap or mouse wheel, « + » / « − » / « Ajuster », « ✕ » or Escape to close.
- A band « Jay a modifié cette commande après l'export : ... » when relevant.
- « Rien à contrôler pour le moment. » (Nothing to check for now) when the queue is empty.

### 10.2 Checking one parcel

The page asks **one question at a time** (`software/cbdoo/poste.py` `_etapes()`):

1. « Commande 123456 Name ? » (is it this order? the customer's name helps when the order number on the label is blurred)
2. « Transporteur Colissimo ? » (right carrier?)
3. « N produit(s) sur la photo ? » (N products on the photo?)
4. then **one question per product**; the same product several times is one question, « 5 × NAME »; a gift or a bag Jay
   added is its own question.

For each question click **✓** (yes) or **« Erreur »**. Answered questions stay listed with a ✓. After the last one the
page shows a summary « Vérifié » and asks **« Tout est bon ? »**: click **« Valider le colis »** (Validate the parcel), or
« Erreur ».

### 10.3 Reporting an error

1. Click **« Erreur »** (at any step). A red panel **« Produit(s) en erreur »** opens; the product you were on is already
   ticked.
2. Tick the products concerned (a product present twice shows « 1 sur 2 », « 2 sur 2 »), and optionally type a note in
   **« Note (facultatif) »** (for example « sachet abîmé », damaged bag). « Note envoyée : ... » previews the sentence the
   packer will read.
3. Click **« Envoyer »** (Send). An empty error (no product and no note at the summary) is refused. **« Annuler »** closes
   the panel and leaves the checklist where it was; nothing is written.
4. The parcel goes to the bench as a red « ⚠ » item ([§7](#7-a-parcel-catherine-sent-back-red-icon)). When the packer has
   fixed it and taken a new photo, it comes back first, marked « Corrigé »; it goes through the whole checklist again.

Her verdict is written to the « Contrôle » and « Note d'erreur » columns of the parcel journal sheet (same row, never
duplicated) (`software/HANDOFF_2026-09-18_controle.md`, "Ce que ça écrit").

### 10.4 If her page misbehaves

| She sees | Meaning | What to do |
|---|---|---|
| « Le poste ne répond pas. La page réessaie toute seule. » and « hors ligne » | the page cannot reach the laptop: laptop asleep/off, warehouse internet down, or the tunnel down | Wait a minute. If it lasts, tell the warehouse; IT follows [remote-access.md](remote-access.md). The bench shows « Le lien de Catherine est coupé depuis HH:MM » when the link is down from the internet. |
| "This site can't be reached" in the browser | her link's address does not answer at all (what happened on 16 Oct 2026, `feedback/TRACKER.md` T47) | Same: [remote-access.md](remote-access.md). Use the spare link only if IT sends it. |
| « Erreur d'affichage : ... Appuyez sur F5 ; si elle revient, prévenez Saad. » | a display error in the page | Press F5. If it comes back, tell IT support (Saad has left: see [README.md](README.md) for the current contact). |
| An old-looking page after an update | old page in memory | It reloads itself after an update; otherwise press F5. |

---

## 11. Jay: the SAV page and his changes

- **His page « Vérification SAV »** (his own link, which opens only this page; `software/web/sav.html`): after checking the
  latest orders and adding the gifts in the WooCommerce notes, he types the **number of the last order he checked** in
  « Numéro de commande » and clicks **« Valider »**. The station stamps the time. « Étiquettes du jour » then tells Lukas how
  many orders of his export Jay has not seen yet ([§4](#step-1-export-the-orders-from-woocommerce)).
- **His changes to orders** are written by the CRM into the shop's order note. Before the export they change the stickers;
  after the export they show on the tablet ([§6.7](#67-jays-changes-ajouté-par-jay-retiré-par-jay)). The exact note format the
  station reads is a contract shared with the CRM: `docs/CONTRAT_NOTE_COMMANDE.md` (see [codebase.md](codebase.md)).
- A parcel Jay changes **after it was packed** appears in the tablet's red « ⚠ » list as « SAV » and in « À garder »: the
  packer corrects it like a parcel Catherine sent back ([§7](#7-a-parcel-catherine-sent-back-red-icon)).

---

## 12. Messages and what to do

| Where | Message (French) | Meaning | What to do |
|---|---|---|---|
| tablet | **« hors ligne »** | the tablet lost the laptop | Laptop awake and on Wi-Fi? Bench window open? It reconnects by itself. [hardware.md §3.5](hardware.md#35-when-the-tablet-shows-nothing-or-says-hors-ligne). |
| tablet | « Connexion… » that never ends | the station is not answering properly | Restart the station with the desktop icon « Redémarrer le poste » ([it-runbook.md](it-runbook.md)). |
| tablet | nothing happens at a bin scan | bin not in today's sheet, scanner in the wrong mode, or a sheet read failing | Scan again after 10 s (the station re-reads the sheet). Footer « Feuille : ... »? See the « Feuille » row below. Otherwise [hardware.md §4.4](hardware.md#44-when-the-scanner-does-nothing). Ask whoever prepared the export whether this bin is in it. |
| tablet footer | « Feuille : ... » | cannot read the Google Sheet (usually no internet) | Open `google.fr` on the laptop. If it does not open, fix the Wi-Fi / Livebox; restarting the station does not help (`REPORT.md` bug 4, "Fix now"). |
| tablet | « Scannez un bac d'abord » | pedal pressed with no order open | Scan the bin first. |
| tablet | « Validez les produits de la commande d'abord ! » | pedal pressed before every line is ticked | Tick the remaining lines. |
| tablet | « Comptez les produits du bac d'abord ! » | pedal or « Valider » before the count | Do « Nombre de produit ? ». |
| tablet | « N ne correspond pas : recomptez les produits du bac » | wrong count (first try) | Count again. |
| tablet | « Compté X, attendu Y » (red) | wrong count twice | Check the bin and parcel; touch the red box to count again. |
| tablet | « APPUYEZ ENCORE SUR LA PÉDALE » | the label photo (press 2) is still missing | Label under camera 2, press the pedal. |
| tablet | « La photo n'a pas abouti : appuyez de nouveau sur la pédale » | the camera did not answer in 30 s | Press again; if it repeats, [hardware.md §6.4](hardware.md#64-when-a-camera-fails). |
| tablet | « Caméra du poste ... » messages | camera unplugged, busy or refused | [hardware.md §6.4](hardware.md#64-when-a-camera-fails). |
| tablet | « Pédale : la fenêtre du poste est fermée sur le portable. Ouvrez « Poste d'expédition » » | bench window closed on the laptop | Open « Poste d'expédition ». |
| tablet | « Le colis 123456 n'est plus ouvert : rien n'est fait, regardez l'écran » | a tap from a screen that was out of date (two tablets) | Look at the screen again; nothing was changed. |
| tablet | « Correction : prenez une nouvelle photo (pédale), puis validez » | « Valider » in correction without a new photo | Press the pedal first. |
| tablet | « Nouvelle photo du colis 123456 pas validée : « Valider la photo », ou « Retour au scan » encore pour la laisser » | leaving a retake without validating | Validate, or touch « Retour au scan » again to keep the first photo. |
| tablet | « Le lien de Catherine est coupé depuis HH:MM » | Catherine's link does not answer from the internet | Tell the manager / IT: [remote-access.md](remote-access.md). Packing continues normally. |
| tablet | « Catherine ne contrôle plus depuis ... » | her page has asked nothing for 10 min while parcels wait | Normal outside her hours; otherwise check with her. |
| tablet | « Journal : N colis pas encore envoyé(s) » | parcel rows/photos not yet sent to Google | Nothing to do at once; it retries by itself (30 s, then up to every 5 min). If it lasts, check the internet and tell IT. |
| labels page | « Le poste ne répond pas » / « Ne fermez pas cette fenêtre : attendez une minute, puis cliquez sur « ↻ Actualiser » en haut. » | the station is restarting or busy | Wait a minute, then « ↻ Actualiser ». Never use Task Manager. |
| labels page | « Vous ne savez pas quoi faire ? Faites une capture d'écran (touches Windows + Maj + S) et envoyez-la à Saad. » | generic help line | Take the screenshot and send it to the **current** IT contact (Saad has left; see [README.md](README.md)). |
| laptop | « Le poste est déjà ouvert dans une autre fenêtre : utilisez l'autre fenêtre ou fermez-la » | a second bench window | Close the extra window. |
| laptop pop-up | « Redémarrer le poste d'expédition ? » | you clicked « Redémarrer le poste » | OK restarts the station; the open parcel's ticks and photos are kept, rescan its bin. Not during « Préparer les étiquettes » or a print (`software/run_station.py` `redemarrer`). |

---

## 13. Never do this

1. **Never create a carrier label twice** (step 5, « Créer l'étiquette transporteur », or WordPress): each one is a real,
   paid shipment. Lost label → a **reprint** button.
2. **Never reprint a bag sticker "just in case"**: one more sticker means one more bag in a parcel.
3. **Never tick a product before it is in the parcel.**
4. **Never end `cbdoo-station.exe` in Task Manager.** Use the desktop icon « Redémarrer le poste »
   (`software/run_station.py` `redemarrer`).
5. **Never close « Étiquettes du jour » during a round**, and never click « Préparer les étiquettes » twice.
6. **Never paste an export into the live Google Sheet by hand during an outage**, and never use "Restore this version" on
   the live sheet: it erases the station's pastes (`feedback/TRACKER.md` T22; `REPORT.md` §1).
7. **Never shut down the laptop or close its lid** at the end of the day.
8. **Never photograph or share card 6** of « Vérifier les appareils », or Catherine's / Jay's links: the link is the key.
9. **Never leave a parcel photographed and not validated**: either « Valider la photo » or « Ne part pas aujourd'hui ».
10. **Never install a station update (Setup) during the working day** ([it-runbook.md](it-runbook.md)).
