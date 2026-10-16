# Overview

## In one paragraph

`cbdoo-pipeline` holds two things for CBDOO, a French CBD shop (cbdoo.fr) whose orders are
packed by hand at the LUMECAV warehouse. The first is the **design of an automated order line**
that would turn an online order into a printed, filled, weighed, sealed and sorted pouch: it went
through successive layout revisions (Rev D to Rev G are in the repo, then the "Top Room" variants),
a hardware BOM, supplier enquiries, an OpenSCAD model and a Python
control service with a simulator, but **nothing was built or bought**. The second grew out of the
first and is **live**: the **"Poste d'expédition"**, the packing-bench software the team has used
every day since 2026-09-15 (a Windows app on the bench laptop, a tablet page, a label button that
drives the team's Google Sheet, carrier-label printing through the shop, and a remote photo check
done from the Philippines).

## Business context

From `English/Process_current_CBDOO_EN.md` (translation of the client's
`Sources_FR/Process_traitement_commandes_CBDOO_actuel.docx`) and `English/RESUME_CBDOO_EN.md`:

- 50 to 200 orders a day Monday to Friday, 10 to 30 on Saturday; Monday peak about 130 orders.
- About 130 products in stock (100 to 140). Sales: flowers 60 %, resins 30 %, ancillary products
  (oil, gummies, accessories) 10 %.
- Flowers and resins are sold in 1, 4, 10, 20, 50, 100 and 200 g variations, packed in six doypack
  (stand-up pouch) formats. The shop actually sells more sizes than that (2, 3, 5, 6, 8, 12 g and
  others were found in the live catalogue on 2026-09-11, `software/SOFTWARE_PLAN.md` section 7b).
- The original process was fully manual: labels applied by hand, one scale per pouch, re-weighing at
  a double check, sealing one by one, dispatch into about 130 numbered bins, a phone photo sent to a
  Signal group, carriers counted by hand.
- The client's control table (`Sources_FR/abc_préparation_de_commande-final.xlsx`, summarised in
  `English/RESUME_CBDOO_EN.md`) set the targets: 300+ pouches a day, 3 operators down to 2, existing
  sealer kept, budget "to be completed".

## People

Names as they appear in the docs and the feedback tracker (no contact details are kept here; they
are in the `_HANDOVER` package).

| Person | Role in this project |
|---|---|
| Lukas (also written Lukasz) | Owner side (CBDOO / LUMECAV). Agrees specifications, drew the bench mockup the station was built to (`html/poste-expedition-lot1-6.html`), receives the 18:00 recap, does installs on site when asked |
| Michal | CBDOO manager. Owns the team's Google Sheet and the labelling process, asked for code access and for this documentation |
| Catherine | Remote checker in the Philippines. Checks every parcel photo on her page (`/controle`, port 8001) |
| Jay | Customer service (SAV). Writes changes into the WooCommerce order note through the CRM; has his own page `/sav` |
| Karol | Labels, sizes, process; owns the CRM's note wording (`docs/CONTRAT_NOTE_COMMANDE.md`) |
| Lucho | Process on the warehouse floor (`English/RESUME_CBDOO_EN.md`) |
| The packers | Use the bench and the tablet all day |
| Saad Labri | Developer of everything in this repo, leaving in October 2026 |

## Part 1: the automated order line (design only)

The client's 30-step process (`English/Process_table_CBDOO_EN.md`) was redesigned as a line of
four blocks:

| Block | Steps | What it does |
|---|---|---|
| B1 Labelling | 1 to 6 | Print-and-apply the front label with a QR, pile pouches by variety and weight |
| B2 Filling | 7 to 15 | Tablet-guided filling on four 0.01 g scales with LED verdicts, per-bag taring |
| B3 Double check + sealing | 16 to 19 | Buffer belt, static weighing at 0.01 g with QR read ("station 17"), the existing FR-900 band sealer |
| B4 Sorting + shipping | 20 to 30 | A gantry drops each sealed pouch into its order's bin; the shipping table, parcel photo, remote check, carrier count |

The founding idea (`software/SOFTWARE_PLAN.md` section 1): a pouch is a database row with a QR code
and a status; every station reads a QR, applies one rule and advances the status, so nothing ever
counts sequence and a pouch pulled out of the flow shifts nothing.

**Status:** design only. `software/SOFTWARE_PLAN.md` section 3 (26 July 2026) says no hardware had
been bought; section 7b (11 September) says "None of the automated line is built". The line
service in `software/cbdoo/` runs in simulation only. Its filling tablet would not work on real hardware
as written: the scale bridge does start when `CBDOO_SCALES` is set (wired in `api.py` by a63f933,
2026-09-11, after `SOFTWARE_PLAN.md` 7A found it never started), but `web/fill.html` still waits for a
`fill.verdict` message that only `POST /station/fill/live` publishes, and it models one pouch for four
scales (7A). Nothing has run against a real scale. The last design activity in the repo is
the Top Room gantry RFQ of 2026-09-01 (`docs/SUPPLIERS_CONTACTED.md`). Whether anything was bought
since: unverified. Cost estimates: EUR 7,700 to 9,300 for the complete line
(`English/HARDWARE_BOM_EN.md`), EUR 8,598 for the Rev G layout (`Proposals/revG/HANDOFF.md`).

Main deliverables: proposals Rev D (`Proposals/proposale-finallv4.pdf`, 2026-07-24) and Rev G
(`Proposals/revG/CBDOO_revG_proposal.pdf`), the line master blueprint
(`blueprint/pdf/CBDOO_00_Line_Master.pdf` and one PDF per block), the Top Room handbook and block
documents (`pdf/CBDOO_TopRoom_Handbook_rev1.pdf`, `pdf/CBDOO_TR_1_Belts_rev1.pdf`,
`pdf/CBDOO_TR_2_Check_Sealing_rev1.pdf`, `pdf/CBDOO_TR_3_Gantry_rev1.pdf`), the gantry drawing for
suppliers (`pdf/CBDOO_Gantry_For_Supplier.pdf`), and the Block 3 robot-arm studies
(`docs/b3arm v3.docx` to `docs/b3arm v10 final.docx`).

## Part 2: the packing station "Poste d'expédition" (live)

What a working day looks like (details in [../station/operator-guide.md](../station/operator-guide.md)):

1. **Labels.** The team exports the day's orders from WooCommerce as usual. On the laptop,
   « Étiquettes du jour » takes the newest export from Downloads, pastes it into CBDOO's Google
   Sheet "Préparation Commande" with the first bin, waits for the sheet to compute bins and labels,
   adds boxes, gifts and Jay's note changes, writes `EXPORT ETIQUETTE.xlsx`, prints the doypack
   stickers on the Zebra, prints the picking planning on "Imprimante Logistique", and can create the
   carrier labels (Colissimo, Chronopost, GLS) through the shop's own plugins and print them on
   "ZDesigner EXPÉDITION" (`label_button/button.py`, `software/web/etiquettes.html`,
   `software/cbdoo/transporteur.py`, `software/cbdoo/planning.py`).
2. **Picking** happens on the floor into numbered bins (A11, B24, ...), as before.
3. **Packing at the bench.** The packer scans the bin's QR; the tablet shows the order (read from the
   Google Sheet); the packer ticks each product, presses the foot pedal to photograph the parcel
   (two cameras: parcel and shipping label), and taps « Valider la photo » (`software/cbdoo/poste.py`,
   `software/web/poste.html`).
4. **Remote check.** Catherine, in the Philippines, sees each validated parcel's photo with its
   expected contents and answers OK or Erreur; an error shows on the tablet as a red band until the
   parcel is corrected (`software/web/controle.html`, port 8001 behind a key).
5. **Journal and recap.** Every validated parcel becomes a row in a Google Sheet with its photo in
   Drive (`software/cbdoo/journal.py` and the Apps Script `software/google/journal_colis.gs`). At
   18:00 a summary goes to Slack #expedition (`software/cbdoo/recap.py`).
6. **End of day.** « Fin de journée » tells Catherine nothing more is coming; parcels not validated
   stay listed (« Pas validés ») for the next day.

### What is live right now (2026-10-16)

- **Installed Setup:** `2026.10.16.1312 lien-cloudflare` (commit 1023f95, which carries 958c2d2
  batch-solero), installed on the bench laptop and seen from outside at 15:32 France time
  (`feedback/TRACKER.md` log, 2026-10-16). Branch `setup3/integration` at 178a45b only adds its
  `versions.txt` line.
- **Bench laptop** at LUMECAV ("the Lumecav laptop"), Windows, station installed under
  `Program Files\CBDOO Station`, data in `%LOCALAPPDATA%\CBDOO Station`. Tablet on the Wi-Fi at
  `http://192.168.1.12:8000/poste` (tracker log 2026-10-12 23:10; the laptop was `.11` before the
  router crash of 9 Oct and still has no DHCP reservation, tracker T01).
- **Catherine's link** goes through a Cloudflare named tunnel (`poste-lumecav`, Windows service
  "Cloudflared") since 2026-10-16; the Tailscale Funnel it used before stays as a spare. The station
  checks her link from outside once a minute and shows « Le lien de Catherine est coupé depuis HH:MM »
  on the bench when it fails (commit 1023f95).
- **Shop plugin** "CBDOO Étiquettes transporteur" 1.0.0 on cbdoo.fr: every Setup since 2026-10-08 is
  built with the `transporteur` flag (`software/setups/versions.txt`). Its installed state on the shop
  was not checked for this handover: unverified.
- **Parcel journal and Drive photos** run under Saad's personal Google account; the Google service
  account the station uses lives in Saad's personal Google Cloud project. Both must move to a CBDOO
  account (see [configuration.md](configuration.md#external-accounts)).

## Scope

In this repo:

- the station's code, installer recipe, tests and docs (`software/`, `label_button/`, `docs/`);
- the automated line's design, documents, generators and models;
- client-facing documents (proposals, guides, process tables).

Not in this repo (and where it is):

- credentials, the live config, customer exports, bench data copies, every built Setup `.exe`, the
  feedback tracker and WhatsApp logs: the offline `_HANDOVER` package (`CBDOO-LUMECAV/cbdoo-pipeline.zip`
  and `_SECRETS/CBDOO-LUMECAV-SECRETS.zip`), in their state of 2026-10-13 (newer Setups and the current
  tracker are only in Saad's working copy, see the table at the end of this page);
- the CRM that writes the order note: repo `france-cbdoo/cbdoo-crm-sav`;
- the shop's other plugins and a local mirror of cbdoo.fr: `france-cbdoo/cbdoo-storefront`;
- the LUMECAV CRM (its domain `lume33.cloud` now carries Catherine's tunnel hostname):
  `france-cbdoo/lumecav-crm`;
- the published station-only copy: `france-cbdoo/cbdoo-station` (see [deploy.md](deploy.md#the-cbdoo-station-repo)).

## History

July and August come from the dated documents (the git history starts on 2026-09-09 with one commit
that imported everything before it). September and October come from `git log` and
`feedback/TRACKER.md`.

| Date (2026) | What happened | Source |
|---|---|---|
| Jul 18 | Client's three documents read; first BOM and line schema | `English/RESUME_CBDOO_EN.md`, `English/HARDWARE_BOM_EN.md`, `English/PIPELINE_SCHEMA_EN.md` |
| Jul 22 | 3-hour call with Lukas: 110 bins, per-bag taring, FR-900 sealer, 50/100 g handled apart | `English/CALL_LOG_2026-07-22_LUKAS_EN.md`, `English/ADDENDUM_2026-07-22_FOLLOWUP_LUKAS_EN.md` |
| Jul 24 | Proposal Rev D | `Proposals/proposale-finallv4.docx` (created date) |
| Jul 26 | Software plan written; warehouse stated as 10 x 3 x 3 m | `software/SOFTWARE_PLAN.md`, `3d/engine/params.json` |
| Jul 27 | Rev F (two-row serpentine, 12 decisions), then Rev G (toilet block in a corner) | `blueprint/DECISIONS.md`, `Proposals/revG/HANDOFF.md` |
| Aug 3 to 8 | Block 2 buy list; Block 3 robot-arm studies (Fairino FR3, b3arm v3 to v10); final-bin study (omni tables, custom routes); enquiries to cellumation and BIFA | `docs/block2 FINAL.docx`, `docs/b3arm v10 final.docx`, `docs/HANDOFF_2026-08-08_final_bin.md` |
| Aug 14 to 18 | "Top Room": the line's second half moves upstairs as an unattended batch line; room measured about 4.2 x 8 m; bags lie flat; TR-1/2/3 documents reviewed and fixed | `docs/plans/2026-08-14-topstage-buffer-layout-design.md`, `docs/plans/2026-08-15-topstage-CLOSEOUT.md`, `docs/TOPROOM_CONTROL_AND_SOFTWARE.md`, `docs/TR123_REVIEW_2026-08-18.md` |
| Aug 28 to Sep 1 | Top Room access fix, seal-first variant, expedition table placed; gantry RFQ emailed to five EU suppliers | `docs/CBDOO_Access_Fix.docx`, `scripts/toproom_sealfirst_pdf.py`, `docs/SUPPLIERS_CONTACTED.md` |
| Sep 9 | First git commit; expedition hardware on site (laptop, tablet, pedal, camera, scanner, printer) | commit ba5a0f8 |
| Sep 11 | Station packaged as an exe; WooCommerce intake; real shop sizes found | commits 6a714fc, a63f933; `software/SOFTWARE_PLAN.md` 7b |
| Sep 13 | v1 rules agreed with Lukas: no carrier label on the scan, bin codes match the shelves | `software/SOFTWARE_PLAN.md` sections 4 and 5 |
| Sep 15 | Bench rebuilt to Lukas's mockup, first run on the real bench, go-live in the evening; parcel journal; label button | `software/HANDOFF_2026-09-15_bench_golive.md`, `label_button/HANDOFF_2026-09-15.md` |
| Sep 18 to 20 | Catherine's check page; then from the Philippines via Tailscale Funnel on port 8001 | `software/HANDOFF_2026-09-18_controle.md`, `software/HANDOFF_2026-09-20_controle_distant.md` |
| Sep 23 to 25 | Table test; one-folder exe; label button pastes the export itself (version A) | `software/TODO_2026-09-24_table_test.md`, commits 57b991b, ec5e2aa |
| Sep 29 to 30 | Starts with Windows, watchdog, 18:00 recap; "Export 2" label order, gifts, planning print, Jay's notes; Funnel set up on the bench laptop | commits 68568d1, 7ccc7da, 9a62fab, 3740210, ccd3aec |
| Oct 2 | Carrier labels through an uploadable WordPress plugin | commit 064d0c7 |
| Oct 4 to 8 | About 25 Setups; scanner in USB COM mode; Setups archived in `software/setups/` | `software/setups/versions.txt` |
| Oct 6 | Station-wide blocker hunt: 42 findings | `docs/2026-10-06_station_blockers.md` |
| Oct 9 | Router crash: laptop moved from .11 to .12, tablets lost; bad day for the team | `feedback/TRACKER.md` T01 to T05 |
| Oct 12 | Feedback tracker and WhatsApp watcher; stability plan; Setup `stabilite-12oct` installed; station repo split for Michal; order-note contract | `feedback/TRACKER.md`, commit c52462e, `cbdoo-station` README |
| Oct 13 | Setups 2 and 3 (corrections, « Parti à la main », global pedal, box counting); four empty Setups by mistake, replaced by `13oct-complet` | `software/setups/versions.txt`, tracker log |
| Oct 14 | Setup `photos-planning` installed (validated photos on the tablet, carrier-label reprint, plannings kept per export) | tracker log 2026-10-14 15:20 |
| Oct 16 | Batch pre-filled from the last sticker; Catherine's link down overnight (Funnel name vanished), restored by restarting Tailscale about 12:30 Algeria time, then moved to a Cloudflare tunnel with an outside watchdog; Setup `lien-cloudflare` installed (seen from outside at 15:32 France time); repos copied to the `france-cbdoo` GitHub org; `cbdoo-station` synced twice (ce6a035 = 958c2d2, then d3f78e2 = 178a45b) | commits 958c2d2, 1023f95, tracker T43 to T47 and its log, `cbdoo-station` history |

## Where everything is

| What | Where |
|---|---|
| Code, design files, docs | GitHub `france-cbdoo/cbdoo-pipeline`, branch `setup3/integration` (copied from Saad's personal `SaadLab06/cbdoo-pipeline` on 2026-10-16) |
| Station-only copy | GitHub `france-cbdoo/cbdoo-station`, branch `main` (last synced 2026-10-16 to this repo's 178a45b, its commit d3f78e2) |
| Secrets, customer data, Setups, tracker, bench data copies | Offline `_HANDOVER` package, packed on 2026-10-13 at about 11:00: `CBDOO-LUMECAV/cbdoo-pipeline.zip` (about 1.9 GB: the working copy with `.git`, `feedback/`, `logs/`, the Setups up to that morning) and `_SECRETS/CBDOO-LUMECAV-SECRETS.zip` (keys, live config, `software/History/`, raw exports, under `cbdoo-pipeline/` inside the zip). Newer Setups (including the installed one) and the current tracker are only in Saad's working copy: see `AGENTS.md`, "The offline package is a 13 October snapshot" |
| Production | The bench laptop at LUMECAV (remote admin by AnyDesk) |
| Shop | https://cbdoo.fr (WordPress, WooCommerce) |
| Google | The live "Préparation Commande" sheet, the product base sheet, the parcel journal sheet and Drive folder, the service account's Cloud project |
