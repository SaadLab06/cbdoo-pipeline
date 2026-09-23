# Bench go-live handoff (2026-09-15 evening)

Start here in the next session. Goal of that session: the expedition bench (`/poste`) reads the
REAL Google Sheet every day, read only, and Lukas installs the new version.

## 1. Where things stand

**Tested at the local on 2026-09-15 (Saad on a call with Lukas, remote session). Lukas: happy,
all worked.**

- **Label button:** Lukas printed the button's `EXPORT ETIQUETTE.xlsx` (team layout) through
  ZDesigner.
- **Bench, whole parcel flow on the real hardware:** bin typed by hand, ticks on the tablet,
  photo, "Valider la photo", green carrier screen, day counter 1 / 34.
- **Pedal** (PCsensor FootSwitch 7.4.4, device FS2007U1SW_V5.7): was sending "b". Remapped Key1
  to F13, **Single trigger**, "Save to key". Works.
- **Scanner:** factory US layout on the French AZERTY laptop, so A01 typed "Qà&". Workaround on
  the day: laptop keyboard switched to ENG. Fixed in software since (section 2), not delivered.
- **Camera** 1920 x 1080 OK.
- **Tablet** address `http://192.168.1.11:8000/poste`. It did not load at first; Saad fixed the
  Windows firewall / network profile. NOT re-tested on the tablet yet.
- **Zebra:** the check page's test print works, "kind of wrong size" (label stock not measured).
  The printer target saved on the bench (check page section 6, `data\printer.txt`) is not
  written down anywhere: ask for it.
- **Bin QR labels: CONFIRMED WORKING (Saad, 2026-09-16).** Scanning a real bin's QR opened its
  order correctly, both scanner and pedal proven on real hardware. Corrects the note this
  handoff had earlier (only A01, a level-0 bin, was available at the first test): that was true
  Sunday evening, a further test since then used a real sheet bin and it worked.
- **Carrier label printing on the scan:** built but off; postponed by Saad ("keep it for later").

**Builds**

| File | What | State |
|---|---|---|
| `software/dist/cbdoo-station.exe` | latest (17:30 rebuild): carrier label on scan (off), team-layout button, AZERTY scanner fix, check page fixes, pedal-with-no-order flash | built, `e2e_poste_exe.py` ALL PASS (16 checks), NOT zipped (waits for the live config) |
| `software/cbdoo-station.exe` + `software/CBDOO-Station.zip` | 13:50 build: carrier label on scan (off) + team-layout button, WITHOUT the AZERTY fix | sent to Saad; unclear whether Lukas runs it or the 10:55 one |

Tests: `software/tests` 263 pass, `label_button` 28 pass. Nothing from 2026-09-15 is committed.

## 2. What changed in the code today

- `cbdoo/poste.py`: `etiquette` / `imprimer`, `reimprimer()`, `_imprimer_etiquette()` (the shop's
  carrier label on the scan, off until `CBDOO_WOO_URL` + `CBDOO_LABEL_TOKEN`); `scan(code, alt)`
  and `_choisir()` (keeps whichever of the typed text and the physical keys is a bin).
- `cbdoo/api.py`: the station gets `carrier.from_env()` and `line.printer`; `POST
  /poste/etiquette`; `PosteScanIn.alt`.
- `web/poste.html`: label status + "Réimprimer"; the keyboard handler sends `code` (e.key) and
  `alt` (e.code).
- `web/devices.html`: a 3-character bin counts as a scan; step 2 explains a US scanner on AZERTY;
  step 3 names a lone key (the pedal's factory "b").
- `desktop/start-expedition.bat`: two commented lines for the carrier label.
- `label_button/button.py`: the team's layout (`EXPORT ETIQUETTE.xlsx`, tab `Feuil1`, L1:M1 last
  bin, gift notes "bin.nt", boxes last with codes BSD / BWN); `label_button/compare.py`.
- New tools: `software/tests/e2e_poste_exe.py` (smoke the built exe over real HTTP with a fake
  WordPress and a file printer) and `software/make_station_zip.py`.

## 3. The go-live plan (agreed with Saad)

**Lukas's rule: never export from WooCommerce and never paste into the real sheet for tests,
"it will be a mess".** So:

- The bench only READS the real sheet ("🛠️ - Préparation Commande - Template - Version OK").
  The robot `label-button@civil-epigram-508708-c2.iam.gserviceaccount.com` is shared on it as
  **Viewer**, so Google refuses any write, even by mistake. Saad shares it himself (he has Editor
  access; his decision, 2026-09-15). Editing the sheet's content stays off limits.
- The label button stays on Saad's COPY for the trial week: `label_button/config.json` keeps the
  copy's ID. Its copy guard also refuses any sheet whose title does not start with "Copy of".
- Nothing changes for the team: they export, paste, set the first bin and print by hand. The
  bench reads the sheet at start-up and again when a scanned bin is unknown (at most every 10 s).

## 4. Steps for the next session, in order

**Steps 1 to 4 DONE (2026-09-15, 17:50):** Saad shared the real sheet with the robot as Viewer;
`label_button/private/config_live.json` holds ID `1A-CuVYQJXyFyhC7ZPMZZNapj7lTpUi65dnrGX-iEfQE`
(confirmed as typed text, the screenshot read was right); `scripts/check_sheet_readonly.py` on
it: real title, robot canEdit False, 7 tabs, 6 orders A11..A16, none empty.

1. **Get the real sheet link as text from Saad.** An ID read off a screenshot was
   `1A-CuVYQJXyFyhC7ZPMZZNapj7lTpUi65dnrGX-iEfQE`: do not trust it (look-alike characters).
2. **Confirm Saad shared it with the robot as Viewer.**
3. **Create `label_button/private/config_live.json`**: the real ID,
   `"credentials": "private/service_account.json"` (relative to `label_button\`, where the file
   lands in the zip), no `allow_live_sheet`, plus `box_suffixes` if `config.json` has any.
4. **Read-only check from Saad's PC** with `button.GoogleSheet(real_id, key)`: the title (no
   "Copy of"), every `button.TABS` name resolves, the `order_bins` count, and
   `poste.commandes_de_la_feuille(sheet)` returns orders with carriers and lines. Never call
   `button.run()` or any write on the real sheet.
5. **Small changes from the call** (before the rebuild):
   - DONE: "Pédale (test)" with no order open flashes "Scannez un bac d'abord" (`poste.html`
     `photo()`; smoke check added). Read-only sheet check:
     `scripts/check_sheet_readonly.py <config>` (PYTHONIOENCODING=utf-8), proven on the copy (34 orders,
     robot canEdit True there; it must say False on the real sheet).
   - A finished bin scanned again is silent (as in the mockup): a "colis déjà terminé" flash
     needs Lukas's OK.
   - "Scannez le bac suivant" under the green screen: Lukas's call.
   Any code change means a rebuild: `cd software`, `python -m PyInstaller cbdoo-station.spec
   --noconfirm --clean` (about 9 minutes; run it in the background and check "Build complete").
6. **Smoke the built exe:** `python software/tests/e2e_poste_exe.py`. It reads Saad's copy through
   `label_button/config.json` and needs bins A11 and A12. Every line must say PASS.
7. **Installer with the live config** (replaced the zip, 2026-09-15 evening, Saad: "a respectable
   app, not this messy thing"): `python software/make_station_setup.py --config
   label_button/private/config_live.json` builds `software/CBDOO-Station-Setup.exe` (Inno Setup 6,
   `software/cbdoo-station.iss`). Send it to Saad. DONE 18:40: exe smoke ALL PASS (19, incl. 4
   `--app` checks), Setup 91.8 MB, test-installed with `/CURRENTUSER /VERYSILENT /DIR=<scratch>`
   (files, identical exe hash, live sheet ID, shortcuts + args, no firewall step without admin)
   and uninstalled clean; sent to Saad. ADMIN PATH VERIFIED 18:39: Saad ran that Setup himself
   on his PC: firewall rule "CBDOO Station" TCP 8000 Private Allow, Public desktop + ProgramData
   Start menu shortcuts with `--app`, data + station.log in his %LOCALAPPDATA%, station read the
   REAL sheet (6 orders, 0 / 6). That install (pre-journal build) is still running on his PC.
   19:06: journal exe rebuilt, `e2e_poste_exe.py` ALL PASS (22 checks, incl. a parcel packed end to
   end with its journal rows); the "no exe left running" check now ignores an installed station.
   Setup NOT rebuilt yet: waits for `journal_url` (the Setup already sent is the same app with the
   journal off).
8. **Lukas installs:** run `CBDOO-Station-Setup.exe` (SmartScreen: More info, Run anyway; one admin
   prompt, for the firewall rule), Finish with "Ouvrir le poste" ticked; delete the old unzipped
   CBDOO-Station folder; check the tablet at `http://192.168.1.11:8000/poste`. The installer
   stops the old station itself. The installed one starts EMPTY in `%LOCALAPPDATA%\CBDOO Station`
   (the old folder's test ticks stay behind, nothing to delete by hand) and keeps the old camera
   permission (same Chrome profile). Not carried over: the old `data\printer.txt`, only needed
   once the carrier label is on. The keyboard can go back to FRA (the scanner works on both).
9. **ANSWERED (Saad, 2026-09-15): no**, the team never pastes a new export while bins from the
   previous one still wait. Was the question: does the team ever paste a new export while bins
   from the previous one still wait to be packed? The bench always shows what the sheet says now, so a reassigned bin would
   show the new order.

## 5. Still open after go-live

- **Bin QR labels** for the bins in use (shelves A to D): `pdf/CBDOO_Bin_Labels_A.pdf` has shelf A
  (A01..A48); `scripts/bin_labels_pdf.py` takes the shelf letters.
- **Label button trial week** on the copy with `label_button/compare.py`. Lukas's answers: grinder
  label or not, a gift with no batch (COOKIE KUSH FROZEN 3 g), the other box codes, the folder of
  `EXPORT ETIQUETTE.xlsx` on the production PC.
- **Station defaults to confirm:** "(24h)" shipping = Chronopost; a box = its own line then one
  line per bag.
- **Carrier label on the scan:** Karol uploads `software/wordpress/cbdoo-label-endpoint.php`
  (SOFTWARE_PLAN item 11), then set `CBDOO_WOO_URL` + `CBDOO_LABEL_TOKEN` where the INSTALLED
  station reads them (it no longer runs the bat: needs a small change then); measure the Zebra's label
  roll (earlier notes say 98 mm wide; the test print came out the wrong size).
- **Google key:** the robot lives in Saad's personal Google project. Move it to a CBDOO-owned
  key later, and do NOT delete Saad's key while the bench uses it.
- **Commit** only when Saad asks; never commit keys, `config.json`, `private/` or `out/`.

## 6. Gotchas met today

- A security hook rejects any Edit or Write whose text holds the JS regex "exec" method
  followed by a parenthesis: write String.match instead.
- A one-file PyInstaller exe runs as parent + child: stop smoke runs with
  `taskkill /PID <pid> /T /F`, or the next build fails with WinError 5.
- "Pédale (test)" with no order open does nothing, and a finished bin scanned again does nothing
  (by design): both looked like bugs on the call.
- A normal Chrome tab at `/poste` on the laptop is the TABLET page and ignores the keyboard. The
  scanner and pedal only work in the station window (`/poste?appareils=1`, with the "Pédale
  (test)" button).
- In ENG layout on an AZERTY keyboard the key marked Q types A.

## 7. Parcel journal: the sheet where the photos go (built 2026-09-15 evening)

Saad: "we need a sheet where the photos go, get creative with the columns". `cbdoo/journal.py`:
on "Valider la photo" and on "Ne part pas" the station writes the parcel to a SQLite outbox
(`poste_journal`); a thread POSTs it to an Apps Script web app, `software/google/journal_colis.gs`,
which saves the photo in Drive (`CBDOO - Photos colis/<date>/<order>_<bin>.jpg`, folder next to
the sheet) and writes one row per ref **in that carrier's tab** ("Colissimo", "Chronopost", "GLS",
and "Autres" for a shipping method that is none of the three): Date, Heure, Commande, Bac,
Transporteur, Statut (Expédié / Ne part pas), Produits ("2 × SEED WEED 10 g"), Articles, Cadeau,
Photo (link), Photos prises, Raison, Contrôle (OK / Erreur / Corrigé dropdown, never overwritten),
Note d'erreur (E9), Réf (hidden). A "Résumé" tab counts shipped parcels per day per carrier,
across the four tabs.

- **Why a script, not the robot:** the robot has 0 bytes of Drive. Tested 2026-09-15: folder
  create OK, 1 KB upload 403 "Service Accounts do not have storage quota", spreadsheet create 403
  (test folder trashed). The script runs as the account that deploys it, with its storage.
- **Never blocks the packer:** retried every 30 s, oldest first; a resend or a re-validation
  updates the same row. Tablet footer "Journal : N colis pas encore envoyé(s)" only when stuck.
- **Off until** `journal_url` is in the config. `journal_jeton` is already in
  `label_button/private/config_live.json`; the paste-ready script with that secret is
  `label_button/private/journal_colis_A_COLLER.gs` (never commit it).
- **Saad's one-time setup:** signed in to the account that should own the photos, open
  https://script.new > paste > Save > run `installer` > allow. It creates the Drive folder
  "CBDOO - Journal des colis" (sheet "Journal des colis" + folder "Photos", day sub-folders) and
  logs the 3 links > Deploy > New deployment > Web app, Execute as Me, access Anyone > send the
  Web app URL and the folder link. Share that one folder with Lukas (sheet AND photos).
- **DEPLOYED by Saad 2026-09-15 ~20:00:** folder
  https://drive.google.com/drive/folders/1M6I72NYJN2DyFFdAvkHyh89L6mCiDa7y, sheet
  https://docs.google.com/spreadsheets/d/1plwczvbdS5MdUSYcaKct7Oj5fhZDDS3BKwqsPCbpR0Q (Web app
  URL in `config_live.json` as `journal_url`). Live test: GET ok (`pret` true), wrong secret
  refused, test call ok, station sender follows the redirect; ONE parcel with a plain grey JPEG
  wrote row 2 + its photo (32 s). But other parcel POSTs (3-byte photo, and TEST-1001 from the
  station code with a real photo) came back as Google's anonymous 404 page "Impossible d'ouvrir
  le fichier", i.e. the script threw. Cause unknown when this was written; script v3 catches
  and returns the error as JSON, waiting for Saad to redeploy it as a New version (same URL).
  Test rows in the sheet (TEST-1001...) and test photos must be deleted before go-live.
- **RESOLVED 2026-09-16 ~10:20:** Saad redeployed the script as a New version (same URL, no
  code change on our side beyond the v3 error-catching sent the night before). Live test rerun
  clean: wrong secret refused, real secret ok, 3 parcels through the station's actual code
  (TEST-1001 shipped, TEST-1002 shipped THEN retaken — same row, no duplicate, both photos
  linked — TEST-1003 "Ne part pas"), each row in 4-8 s. Cause of the earlier 404s not confirmed
  (Google hides script exceptions from anonymous callers as a generic Drive error page; the
  redeploy alone fixed it, so most likely a stale authorization on the first deployment).
  Exe rebuilt (unchanged code), `e2e_poste_exe.py` ALL PASS (22 checks) including the journal
  rows, `CBDOO-Station-Setup.exe` rebuilt with the journal ON. Sent to Saad. Saad must delete
  the 3 TEST rows (sheet) and TEST photos (Drive, Photos/<today>/) before Lukas gets the sheet. Then: add `journal_url` to
  config_live, check it (GET the URL: `{"ok":true,...,"pret":true}`; POST `{"jeton":..,"test":true}`
  writes nothing), rebuild ONLY the Setup (`make_station_setup.py`, the exe does not change),
  send it. Share the journal sheet with Lukas from that account.
- **SPLIT PER CARRIER 2026-09-18 (Saad):** the journal was one "Colis" tab; it is now one tab per
  carrier. `ONGLETS = Colissimo, Chronopost, GLS, Autres` in `journal_colis.gs`; `ecrire` routes on
  the row's Transporteur (the station already sends it, `journal.py` unchanged, no exe rebuild).
  A shipping method that is none of the three goes to "Autres" with its real name kept: a parcel is
  never dropped. The ref still means one row: writing a ref deletes a twin left in another tab if
  the carrier changed between two sends. `installer()` is idempotent and **migrates**: an existing
  "Colis" tab is dealt out row by row (`copyTo`, so the photo link, the colours and any Contrôle
  already typed survive), then deleted. "Résumé" now queries the four tabs.
  **Saad's two steps:** paste `label_button/private/journal_colis_A_COLLER.gs` (regenerated with
  the real JETON) over the script > Save > run `installer` (this is what splits the existing rows)
  > Deploy > Manage deployments > edit > New version, same URL. Nothing to send the station.
  **A deploy runs no code** (Saad did one 2026-09-18 and still saw the single "Colis" tab): the
  tabs only exist once something calls `installer`. So the script now carries `VERSION` and
  rebuilds the sheet itself on the first parcel after an update (`batir`, guarded by the script
  property, then never again), and `doGet` returns `version` (the deployed code) and `feuille`
  (the shape the sheet has): open the Web app URL in a browser to see whether a redeploy took.
  Running `installer` is still the way to see the tabs before any parcel arrives.
  Checked by `node software/tests/test_journal_gs.js` (routing, Autres, resend keeps Contrôle,
  carrier change leaves one row, wrong secret writes nothing): ALL PASS. Google itself is not
  tested by that: after the redeploy, send one real parcel and look at the tab.
