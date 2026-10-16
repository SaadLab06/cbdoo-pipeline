# CBDOO order-preparation line and expedition station (cbdoo-pipeline): handover

> **About this repo copy** (GitHub org `france-cbdoo`, 2026-10-16): copied from `SaadLab06/cbdoo-pipeline` with all branches and tags.
> Work that existed only on Saad's machine was pushed to: `handover/uncommitted-2026-10-16`.
> Credentials, raw customer data and large binaries are NOT in this repo; they are in the offline handover package (`_HANDOVER` zips; `_SECRETS` is shared separately). Wherever this doc says "this zip" or "SECRETS.zip", it means that package.

> Design work for an automated CBD-pouch order-preparation line, plus the "Poste d'expédition" software (Windows app, tablet pages, label button) that the packing team uses every day. Client: CBDOO (cbdoo.fr), station installed at the LUMECAV warehouse. Status: live (expedition station in daily production); the automated line itself is design only. Last activity: 2026-10-13 (last commit 3d11b28, 07:49 +01:00; uncommitted edits were still being made at about 10:30, see section 2).

## Read this first: credentials and customer data travel inside this zip

None of this project's secret files match the SECRETS.zip patterns (`service_account.json` uses an underscore, the other secrets are plain `.json`, `.txt`, `.gs`, `.zip` and `.exe` files). **SECRETS.zip holds no file from this project**: the only pattern match in the folder is `software/dist/cbdoo-station/_internal/certifi/cacert.pem`, a public CA bundle with no private key. Unless the packager moved them by hand, **the secrets below are inside the project zip**:

| File | What is in it |
|---|---|
| `label_button/private/service_account.json` | Google service-account private key (the robot's address is its `client_email`; it is also named in `software/HANDOFF_2026-09-15_bench_golive.md` line 63) |
| `label_button/private/woo.json` | WooCommerce REST key and secret for cbdoo.fr, and `etiquettes_token` (the shared secret of the shop plugin) |
| `label_button/private/config_live.json` | `journal_jeton`, the Apps Script web-app URL, the Slack incoming-webhook URL |
| `label_button/private/journal_colis_A_COLLER.gs` | the journal script with the real secret baked in |
| `label_button/private/cbdoo-etiquettes-transporteur.zip` | the WordPress plugin with `etiquettes_token` baked in |
| `software/History/cle_distante.txt`, `cle_sav.txt` | Catherine's and Jay's access keys, copied from the bench laptop |
| `software/History/station.log`, `feedback/whatsapp_2026-10-09_to_10-12/michal.txt` | contain Catherine's full access link (the link is the key) |
| `software/CBDOO-Station.zip` | old package: contains `label_button/private/service_account.json` |
| `software/CBDOO-Station-Setup.exe`, every `software/setups/*.exe`, `software/CBDOO-Station-Setup.zip`, `software/CBDOO-Station-Setup (2).zip` | each installer bundles `config.json` (live config), `service_account.json` and `woo.json` (see `software/cbdoo-station.iss` lines 50-54) |

Customer personal data (names, addresses, emails, phones) is in: `software/orders-2026-10-05-22-31-31.xlsx`, `software/sheets/*.xlsx` (raw WooCommerce exports), `software/test.pdf` (a real Chronopost label), `software/History/` (copy of the bench database, photos journal, exports), `label_button/out/`, `label_button/private/sheet_downloads/`, `feedback/` (WhatsApp transcripts and screenshots from the client team).

No secret was found in the git history: `git log --all -S` for each live value (WooCommerce key and secret, `etiquettes_token`, `journal_jeton`, the Apps Script URL, the Slack webhook, the service-account key id, both access keys) returns 0 commits, and no commit contains a private key. `label_button/private/`, `software/History/`, `feedback/`, `label_button/out/` and `logs/` are gitignored, so they exist **only in this zip's working tree**, never in a commit. The ID of the live Google Sheet (an identifier, not a credential: access depends on Google sharing) appears in 2 commits and in `software/HANDOFF_2026-09-15_bench_golive.md`, `logs/build_*.log`, `feedback/whatsapp_2026-10-09_to_10-12/run*.json` and `Sources_FR/PROCESS_CBDOO_original.pdf`.

## 1. What it is

Two things live in this folder:

1. **The automated line (design only).** A proposed machine that takes a WooCommerce order and returns a sealed, weighed, photographed parcel: belts, filling scales, a check-and-seal station ("station 17", ESP32), a gantry that drops pouches into ~110 bins. Deliverables: proposals (Rev D to Rev G), BOM, supplier research, OpenSCAD models, drawings, and a Python "line service" (state machine + simulator) in `software/cbdoo/`. **The automated line is not built**: `software/SOFTWARE_PLAN.md` section 3 (written 26 July 2026) says no hardware has been bought, and section 7A says the filling station does not work on real hardware. Whether any hardware was bought since: unverified.
2. **The expedition station ("Poste d'expédition", live).** Software for the packing bench at LUMECAV, where the CBDOO team packs orders by hand:
   - **"Étiquettes du jour"** (label button, `label_button/button.py` + `software/web/etiquettes.html`): takes the team's WooCommerce export, pastes it into CBDOO's Google Sheet "Préparation Commande", reads back bins/labels and writes `EXPORT ETIQUETTE.xlsx` for the Zebra label printer.
   - **The bench** (`/poste`, `software/cbdoo/poste.py`, `software/web/poste.html`): scan a bin QR, tick products on a tablet, foot-pedal photo of the parcel, validate. Can create the carrier label (Colissimo, Chronopost, GLS) through the shop's own plugins via a custom WordPress plugin.
   - **Catherine's remote check** (`/controle`): a remote checker (in the Philippines) reviews parcel photos over a Tailscale Funnel link on port 8001.
   - **Jay's SAV page** (`/sav`), the **parcel journal** (Google Sheet + Drive photos via Apps Script) and the **18:00 Slack recap**.

People named in the docs: Lukas (also written Lukasz; agrees the specs and receives the daily recap), Michal (client side: team sheet, labelling machines; asked for code access), Catherine (remote checker), Jay (customer service: uses the CRM's « Modifier », which appends lines to the WooCommerce order note), Karol (labels, sizes, process; owns the CRM note wording per `docs/CONTRAT_NOTE_COMMANDE.md`; `software/HANDOFF_2026-09-15_bench_golive.md` section 5 has him uploading WordPress code), Lucho (process on the floor).

Times: WhatsApp and `feedback/TRACKER.md` use Algeria time (UTC+1); the bench laptop and its logs use France time (UTC+2 until 25 Oct). Add 1 hour when matching a message to the log (`feedback/TRACKER.md`, "How it works").

## 2. Status: where it stands

- **Production:** the station runs on the bench laptop at LUMECAV (called "the Lumecav laptop" in the docs), installed from a Setup .exe. **Which Setup is installed right now is unverified**: `feedback/TRACKER.md` row T24 says Saad installed "the second" Setup plus a fix on 2026-10-13 08:09 and asked Lukas to click install, "confirm which build is live". Candidates: `2026.10.13.0120 suivi-13oct` (commit bfd0bdb) or `2026.10.13.0748 parti-a-la-main` (commit 72d5216). Check with `curl http://127.0.0.1:8000/version` on the laptop, or `software/sonde_poste.ps1`.
- **Current branch:** `setup3/integration` at 3d11b28. **No upstream, never pushed.** 69 commits on it are not on `origin/main`.
- **Branch model:** `setup1/integration` then `setup2/integration` then `setup3/integration`, each a stacked integration branch of feature branches. `setup3/integration` contains everything (all `setup1/*`, `setup2/*`, `setup3/polish` and `main` are merged into it). **Treat `setup3/integration` as the production code line**; merge it into `main` when convenient.
- `main` (94a4bc9) is 2 commits ahead of `origin/main` (93c65ba, 94a4bc9; both already in `setup3/integration`). `origin/main` last updated 2026-10-08.
- `setup1/catherine` (eedf5cb) is the only branch not merged into HEAD. It is superseded by `setup1/catherine-fix` (a40c8e9, same commit subject, merged): `git diff setup1/catherine setup1/catherine-fix` is empty, so the two trees are identical. Safe to delete.
- 26 branches `worktree-wf_*` all point at a9a312e, which is `origin/main` (2026-10-08 14:21): leftovers of automated worktrees, no unique commits. Safe to delete.
- **Git worktrees:** 26 worktrees under `.claude/worktrees/` (excluded from the zip), each checked out on one of the `setup1/*`, `setup2/*` or `setup3/polish` branches. All 26 have **0 uncommitted changes**; their branches are in `.git`. After unzipping, run `git worktree prune` to clear the dangling entries.
- No stashes.
- **Uncommitted changes in the main folder.** Saad was still working when this was reviewed (2026-10-13 about 10:30), so the zip may hold a later state; run `git status` after unzipping.
  - **Work in progress (modified, not committed, still changing during the review):** `software/cbdoo/api.py`, `software/run_station.py`, `software/web/poste.html`, `software/tests/test_poste_page.js` and the new untracked module `software/cbdoo/pedale_globale.py`: the foot pedal (F13) registered as a Windows global hot key so it works whichever window is in front (Lukas's request of 2026-10-13, per the module's docstring), switched off by config key `pedale_globale: false`. Not in any Setup, not in the tracker, tests not run for this handover.
  - `pdf/CBDOO_Bin_Labels_C.pdf`: QR bin labels for shelf C (output of `scripts/bin_labels_pdf.py`).
  - `software/CBDOO-Station-Setup (2).zip`: a second copy of a zipped Setup (bundles credentials).
  - `software/orders-2026-10-05-22-31-31.xlsx`: raw WooCommerce order export (customer data).
  - `software/sheets/orders-2026-10-08-*.xlsx` (3 files): raw WooCommerce order exports (customer data).
  - `software/test.pdf`: a real Chronopost carrier label (customer name and address).
- Tests: the tracker log entry of 2026-10-13 07:50 (the build of Setup parti-a-la-main) reports "612 + 94 + 82 tests" passing and both exe smoke tests passing. Not re-run for this handover.
- A second GitHub repo, `SaadLab06/cbdoo-station`, was split from this one for Michal's code access (`feedback/whatsapp_2026-10-09_to_10-12/REPORT.md` section 5.7: its `software/` tree matched the installed 93c65ba as commit 864118c there; its only local clone was in a temporary folder, without `private/`). Its current content is unverified; this folder's `.git` is the full history.
- **Not in git, only in this zip:** `feedback/` (including `TRACKER.md`, the to-do list), `software/History/`, `label_button/config.json`, `label_button/private/`, `label_button/out/`, `logs/` and the build outputs are gitignored (`.gitignore`, `software/.gitignore`). A fresh clone of the repo will not have them.

## 3. Where it lives

- **Bench laptop (production):** installed under Program Files by `CBDOO-Station-Setup.exe`; data, photos, `printer.txt`, keys and logs in `%LOCALAPPDATA%\CBDOO Station` (`software/README.md`, Packaging). Desktop icons: "Poste d'expédition", "Étiquettes du jour", "Vérifier les appareils", "Redémarrer le poste". A `--service` watchdog starts at log-on (`software/cbdoo-station.iss` line 68, `software/run_station.py`).
- **The production database** is SQLite: `%LOCALAPPDATA%\CBDOO Station\cbdoo.db` on the bench laptop (`software/run_station.py`, `main()`: `os.environ.setdefault("CBDOO_DB", ...)`), next to `photos\`, `logs\` (`station-YYYY-MM-DD.log`, `evenements-YYYY-MM-DD.jsonl`), `cle_distante.txt` and `cle_sav.txt`. The label files the team prints go to `Desktop\Étiquettes du jour` by default (config key `etiquettes_dir`, read in `software/cbdoo/api.py`). **No backup exists**: there is no backup code in `software/cbdoo/` or `run_station.py`; an off-laptop copy is only proposed (`feedback/whatsapp_2026-10-09_to_10-12/REPORT.md` section 3, "Later", item 15; tracker T09 "off-laptop copy still later"). `software/History/` is a one-off copy, not a backup.
- **LAN:** port 8000. **The API on port 8000 has no authentication at all** (`software/HANDOFF_2026-09-20_controle_distant.md` line 57): anyone on the warehouse network can drive it; only port 8001 is behind a key. Tablet (Fully Kiosk) start URL `http://192.168.1.12:8000/poste` (tracker log 2026-10-12 23:10). The laptop was .11 until the router crash of 9 Oct; no DHCP reservation yet (T01).
- **Internet:** port 8001 (bound to 127.0.0.1) published by Tailscale Funnel, `https://<laptop>.<tailnet>.ts.net/controle?k=<key>` for Catherine and `https://<laptop>.<tailnet>.ts.net/sav?k=<key>` for Jay (`software/cbdoo/distant.py` lines 17-28, `software/HANDOFF_2026-09-20_controle_distant.md`). Catherine's full link is on the "Test du poste" page (`/devices`), card 6.
- **Remote admin of the laptop:** AnyDesk (tracker T21).
- **Shop:** https://cbdoo.fr (WordPress/WooCommerce), custom plugin "CBDOO Étiquettes transporteur" (`software/wordpress/`). Every Setup since 2026-10-08 is built with the `transporteur` flag (`software/setups/versions.txt`), so the plugin is presumably installed on the shop: unverified.
- **Google:** CBDOO's live sheet ("Préparation Commande - Template - Version OK"), the parcel journal sheet and Drive photos folder, an Apps Script web app (see section 9).
- **Git remote:** `origin` = https://github.com/SaadLab06/cbdoo-pipeline.git. This is **Saad's personal private repo**: the employer has no access and it may be deleted. The `.git` folder in this zip is your copy of the history. No company (`pmzidna`) remote exists for this project.
- No CI, no cloud hosting, no Dockerfile for the station (the only Dockerfile is `software/wordpress/localtest/`, a local WordPress test rig).

## 4. Tech stack

- Python (build logs: Python 3.14.0, PyInstaller 6.22.2, `logs/build_station_2026-10-03e.log`; `.pyc` for 3.12 also present). FastAPI, uvicorn, pydantic, SQLite (hand-written SQL), pyserial, openpyxl, Pillow, zxing-cpp, pypdfium2, google-api-python-client, google-auth, pytest, httpx, pyinstaller (`software/requirements.txt`); pywin32 for USB printing is a separate manual install (commented in `requirements.txt`).
- Front end: plain HTML/JS pages in `software/web/`, no build step.
- Packaging: PyInstaller one-folder build (`software/cbdoo-station.spec`) wrapped by Inno Setup 6 (`software/cbdoo-station.iss`, `software/make_station_setup.py`).
- Google Apps Script (`software/google/journal_colis.gs`), Google Sheets API via a service account.
- WordPress plugin, PHP 8.0+ (`software/wordpress/cbdoo-etiquettes-transporteur/`).
- ESP32 Arduino sketch for station 17 (`software/firmware/station17/station17.ino`, not deployed).
- Node.js: JS page tests run with plain `node` (no npm packages); root `package.json` only has `playwright` ^1.62.0 (used by `scripts/shot_*.cjs`, `scripts/render_summary.mjs` and `Proposals/revG/*.mjs/*.cjs`).
- OpenSCAD models (`3d/`), Python generators for PDF/DOCX/SVG/XLSX deliverables (`scripts/`). These need packages that are **not** in `software/requirements.txt`: reportlab, python-docx (`docx`), PyMuPDF (`fitz`), svglib, segno, numpy (from the imports in `scripts/*.py`).

## 5. Folder map

- `README.md`: entry point, links to the main docs. `CLAUDE.md`: folder rule (where each file type goes).
- `software/`: the station and line service.
  - `cbdoo/`: Python package. `api.py` (FastAPI, all routes), `poste.py` (bench state machine), `service.py` (line service), `domain.py` (rules), `db.py` (SQLite), `woo.py` (WooCommerce intake), `transporteur.py` / `carrier.py` (carrier labels), `journal.py` (Apps Script outbox), `recap.py` (Slack recap), `distant.py` (port 8001 key gate), `logs.py`, `zpl.py` (labels), `scales.py`, `gantry.py`, `qrcam.py`, `douchette.py`, `planning.py`, `sim.py` (simulator).
  - `web/`: pages (`poste.html`, `etiquettes.html`, `controle.html`, `devices.html`, `sav.html`, `fill.html`, ...).
  - `run_station.py`: exe entry point (`--app`, `--service`, `--redemarrer`).
  - `cbdoo-station.spec`, `cbdoo-station.iss`, `make_station_setup.py`: build and installer.
  - `make_plugin_zip.py`, `make_a_coller.py`: build the WordPress plugin zip and the paste-ready Apps Script (both bake secrets into `label_button/private/`).
  - `tests/`: pytest suites, JS page tests, exe smoke tests (`e2e_poste_exe.py`, `e2e_service_exe.py`).
  - `wordpress/`: the shop plugin and a Docker-based local test rig. `google/journal_colis.gs`: the journal script (placeholder secret).
  - `setups/`: every Setup ever built (29 installers, 1.1 GB) + `versions.txt` (version, commit, contents). Rollback = run an older one.
  - `History/`: copies taken from the bench laptop (database, logs, keys, exports). Sensitive.
  - `SOFTWARE_PLAN.md`, `README.md`, `HANDOFF_*.md`, `TODO_2026-09-24_table_test.md`: software docs and session handoffs.
  - `sonde_poste.ps1`: read-only health probe to paste on the bench laptop.
  - `dist/`, `build/`, `cbdoo-station.exe`, `CBDOO-Station*.zip`, `CBDOO-Station-Setup.exe`: build outputs.
- `label_button/`: `button.py` (sheet reader/writer), `compare.py`, tests, `config.json` (points at Saad's copy of the sheet), `config.example.json`, `private/` (live config and keys), `out/` (test exports), `PLAN.md`, `HANDOFF_2026-09-15.md`.
- `docs/`: setup guide (`EXPEDITION_SETUP_GUIDE.md`), operator guide (French), order-note contract (`CONTRAT_NOTE_COMMANDE.md`), `2026-10-06_station_blockers.md` (29 blockers), gantry/top-room hardware research, buy lists, b3arm document versions.
- `feedback/`: `TRACKER.md` (every client issue and its status: **the current to-do list**), `messages.log`, WhatsApp transcripts and screenshots, `REPORT.md` and `VERIFY_ROUND2.md`.
- `English/`, `Sources_FR/`, `Deliverables_FR/`, `Proposals/`: client-facing documents (see section 11).
- `3d/`, `blueprint/`, `svg/`, `png/`, `pdf/`, `html/`, `xlsx/`, `images/`: models, drawings and their outputs.
- `scripts/`: generators for the drawings and documents, `bin_labels_pdf.py`, `check_sheet_readonly.py`, `wa_watch.py` (WhatsApp watcher, see section 9; useless without Saad's personal WhatsApp bridge).
- `logs/`: old build and smoke-test logs.

## 6. Run it locally

Prerequisites: Windows (USB printing, installer and paths are Windows-specific), Python 3.14 (what the builds used), Node.js for the JS page tests. Versions of Node: unverified. Commands below were checked against the files (`software/README.md`, `software/requirements.txt`, the argparse options of `cbdoo/sim.py`, the usage lines of the tests) but not executed for this handover.

```bash
cd software
pip install -r requirements.txt
python -m pytest tests -q                       # no hardware needed
cd ..
python -m pytest label_button -q
node software/tests/test_poste_page.js          # same for the other software/tests/*_page.js and test_journal_gs.js
cd software
python -m cbdoo.sim --orders 130 --seed 7 -v    # simulated production day (automated line)
uvicorn cbdoo.api:app --host 0.0.0.0 --port 8000
```

On a dev machine `software/desktop/start-expedition.bat` starts the station and opens `http://localhost:8000/poste?appareils=1`. The bench reads orders from the Google Sheet named in `label_button/config.json` (copy `config.example.json`, put a sheet ID and the key at `label_button/private/service_account.json`), or `CBDOO_FEUILLE` pointing at another config. Hardware bring-up commands (scale capture, printer test): `software/README.md`, "Before going live".

## 7. Deploy

There is no server deploy. Production = a Setup .exe installed by hand on the bench laptop (in the evening, never during the working day: tracker log 2026-10-13 02:20).

1. Build the exe on a Windows build machine (PyInstaller is already in `software/requirements.txt`; also run `pip install pywin32`, which PyInstaller bundles for USB printing: `software/README.md`, Packaging). Build from a clean checkout of `setup3/integration` (or know what uncommitted changes you ship: `versions.txt` records them):
   `cd software` then `python -m PyInstaller cbdoo-station.spec --noconfirm --clean` (about 9 minutes). Edit the spec, never regenerate it.
2. Smoke it: `python tests/e2e_poste_exe.py` (every line must say PASS).
3. Build the installer (Inno Setup 6 at `C:\Program Files (x86)\Inno Setup 6\ISCC.exe`):
   `python make_station_setup.py --config ../label_button/private/config_live.json --version-a --transporteur --nom <short-name>`
   The flags must agree with the config (`allow_live_sheet` and `transporteur` are both on in the live config; every Setup since 2026-10-08 is "version A, transporteur"); the script refuses to build otherwise. It also needs `label_button/private/service_account.json` (and bundles `woo.json` if present: `software/cbdoo-station.iss` lines 51-54). Output: `software/CBDOO-Station-Setup.exe`, archived in `software/setups/` with a line in `versions.txt`.
4. Copy the Setup to the laptop (AnyDesk), run it over the old one (SmartScreen: More info, Run anyway; one admin prompt for the firewall rule). Then reload the tablet and ask Catherine to refresh `/controle`.
5. Rollback: run the previous Setup from `software/setups/`.

Other pieces, only when they change:
- Journal Apps Script: `python software/make_a_coller.py --config label_button/private/config_live.json`, paste `label_button/private/journal_colis_A_COLLER.gs` into the Apps Script project, Deploy > Manage deployments > New version (same URL). Details: `software/HANDOFF_2026-09-15_bench_golive.md` section 7.
- Shop plugin: `python software/make_plugin_zip.py`, then wp-admin > Extensions > Ajouter > Téléverser `label_button/private/cbdoo-etiquettes-transporteur.zip`.
- Catherine's link: on the laptop, `tailscale funnel --bg 8001` once (it survives reboots: `software/cbdoo/distant.py`); rotate her key by deleting `cle_distante.txt` next to the database and restarting the station (a new key is drawn when the file is missing, `distant.cle()`). Same for Jay with `cle_sav.txt`.

## 8. Configuration and credentials

There are no `.env` files: configuration is JSON. Values are only in the files listed. As noted at the top, these files are **not** caught by the SECRETS.zip patterns and SECRETS.zip holds nothing from this project, so the paths below are inside the **project zip** at `cbdoo-pipeline/<path>` (only if the packager moved them by hand would they be at the same `cbdoo-pipeline/<path>` inside SECRETS.zip).

| Variable (JSON key) | What it is for | File (project zip) |
|---|---|---|
| `spreadsheet_id` | Live CBDOO "Préparation Commande" sheet | `label_button/private/config_live.json` |
| `spreadsheet_id` | Saad's "Copy of" test sheet | `label_button/config.json` |
| `credentials` | Path to the Google key (`private/service_account.json`) | both configs |
| `journal_url` | Apps Script web app that writes the parcel journal and uploads photos | `label_button/private/config_live.json` |
| `journal_jeton` | Shared secret between the station and the Apps Script | `label_button/private/config_live.json` (also baked into `journal_colis_A_COLLER.gs`) |
| `recap_slack` | Slack incoming webhook for the 18:00 recap (#expedition) | `label_button/private/config_live.json` |
| `allow_live_sheet`, `transporteur`, `box_suffixes`, `downloads`, `out_dir` | Feature switches (paste into real sheet, create carrier labels), box codes, folders | `label_button/private/config_live.json` (all but `transporteur` also in `label_button/config.json`) |
| `planning_imprimante`, `etiquettes_imprimante`, `etiquettes_dpi`, `etiquettes_dir`, `transporteur_imprimante`, `transporteur_decalage_mm`, `recap_controle_avant`, `pedale_globale` (work in progress) | Optional printer names, label folder, recap cut-off, global pedal switch; not set in the live config, defaults in code | read by `software/cbdoo/api.py`, `transporteur.py`, `recap.py` |
| `url`, `key`, `secret` | WooCommerce REST read access to cbdoo.fr | `label_button/private/woo.json` |
| `etiquettes_token` | Shared secret between the station and the WordPress plugin (`X-Cbdoo-Token`) | `label_button/private/woo.json` (also baked into `cbdoo-etiquettes-transporteur.zip`) |
| Google service account (`private_key`, `client_email`, ...) | Robot that reads/writes the Google Sheet | `label_button/private/service_account.json` |
| Catherine's key | Opens `/controle` on port 8001 | on the laptop: `%LOCALAPPDATA%\CBDOO Station\cle_distante.txt` (old copy: `software/History/cle_distante.txt`) |
| Jay's key | Opens `/sav` | on the laptop: `cle_sav.txt` (old copy: `software/History/cle_sav.txt`) |

Environment variables read by the code (grep of `os.getenv` / `os.environ`): `CBDOO_DB`, `CBDOO_PHOTOS`, `CBDOO_PRINTER`, `CBDOO_GANTRY_HOST`, `CBDOO_DRY_RUN`, `CBDOO_BIN_UNITS` (`cbdoo/service.py`), `CBDOO_SCALES`, `CBDOO_FEUILLE` (`cbdoo/api.py`), `CBDOO_WOO_URL`, `CBDOO_WOO_KEY`, `CBDOO_WOO_SECRET`, `CBDOO_WOO_POLL_SECONDS` (`cbdoo/woo.py`), `CBDOO_LABEL_TOKEN`, `CBDOO_LABEL_TIMEOUT` (`cbdoo/carrier.py`, old carrier path), `CBDOO_PORT` (8000), `CBDOO_PORT_DISTANT` (8001), `CBDOO_BROWSER` (`run_station.py`), `CBDOO_LOGS` (`cbdoo/logs.py`). None holds a secret in any file. The installed station sets only `CBDOO_DB` and `CBDOO_PHOTOS` itself (to `%LOCALAPPDATA%\CBDOO Station`, `run_station.py`); the dev launcher `software/desktop/start-expedition.bat` sets `CBDOO_DB`, `CBDOO_PHOTOS` and `CBDOO_PORT` (it has `CBDOO_WOO_URL` / `CBDOO_LABEL_TOKEN` lines commented out, no value).

**Hardcoded credentials in files that go into the project zip** (rotate them, or move them out of the zip into a secret store):

| File (project zip) | Line | Kind |
|---|---|---|
| `label_button/private/service_account.json` | 4-5 | Google service-account private key id and private key: rotate (new key in a CBDOO-owned project) |
| `label_button/private/woo.json` | 3, 4 | WooCommerce REST consumer key and secret for cbdoo.fr: revoke in WooCommerce > Settings > Advanced > REST API and issue a new read key |
| `label_button/private/woo.json` | 5 | `etiquettes_token` shared with the WordPress plugin: rotate (empty it, rerun `make_plugin_zip.py`, reinstall the plugin, rebuild the Setup) |
| `label_button/private/config_live.json` | 10, 11 | `journal_jeton` (Apps Script shared secret) and the Apps Script web-app URL |
| `label_button/private/config_live.json` | 13 | Slack incoming-webhook URL: regenerate in Slack |
| `label_button/private/journal_colis_A_COLLER.gs` | 27 | the same `journal_jeton`, baked in |
| `label_button/private/cbdoo-etiquettes-transporteur.zip` | (compressed) | `etiquettes_token` baked into `etiquettes.php` |
| `software/History/cle_distante.txt`, `software/History/cle_sav.txt` | 1 | Catherine's and Jay's access keys (copies from the laptop): rotate on the laptop |
| `software/History/station.log` | 79 occurrences | Catherine's full access link |
| `feedback/whatsapp_2026-10-09_to_10-12/michal.txt` | 96 | Catherine's full access link |
| `software/CBDOO-Station.zip` | (archive) | contains `label_button/private/service_account.json` |
| `software/CBDOO-Station-Setup.exe`, `software/setups/*.exe` (29), `software/CBDOO-Station-Setup.zip`, `software/CBDOO-Station-Setup (2).zip` | (installer) | each bundles the live `config.json`, `service_account.json` and `woo.json` |

No other credential was found by pattern search (private-key headers, `ck_`/`cs_`, Slack hooks, Apps Script URLs, `sk-`, `AIza`, `ghp_`, `xox`, `password=`, `secret=`, `token=`, `Bearer`) over the zip-bound files; the only other hits are test placeholders (`software/tests/e2e_carrier_label.py` line 33, `__CBDOO_TOKEN__` in the plugin source) and base64 image data.

## 9. External services and accounts

| Service | Used for | Whose account |
|---|---|---|
| WooCommerce / WordPress, cbdoo.fr | Orders (manual export + REST read key), carrier plugins (Colissimo `lpc`, Chronopost, GLS), custom plugin "CBDOO Étiquettes transporteur" | CBDOO. Who holds WP admin: unverified (`software/HANDOFF_2026-09-15_bench_golive.md` section 5 has Karol uploading WordPress code). The plugin detects Colissimo by shipping methods starting with `lpc_` (`etiquettes.php`) |
| Google Sheet "Préparation Commande - Template - Version OK" | Bins and labels; the station pastes exports into it (version A) | CBDOO's sheet; Saad has Editor access; the robot must be Editor for version A (`label_button/PLAN.md`) |
| Google Cloud project (its id is `project_id` in `label_button/private/service_account.json`) | Service account `label-button@<project>.iam.gserviceaccount.com` | **Saad's personal Google project** (`software/HANDOFF_2026-09-15_bench_golive.md` section 5): must be replaced by a CBDOO-owned key; do not delete Saad's key while the bench uses it |
| Google Apps Script web app + Drive folder "CBDOO - Journal des colis" (sheet "Journal des colis", folder "Photos") | Parcel journal and photos (photos since 5 Oct show customer names/addresses) | **Saad's personal Gmail** ("Execute as Me", `software/google/journal_colis.gs` lines 15-25), shared with Lukas; sharing with Michal's personal Gmail was decided (T15, address in the tracker). Saad's Drive fills at about 3.5 GB a month against 15 GB free (`REPORT.md` section 2): if that account fills, is closed or suspended, the journal and photo upload stop. Must be transferred before Saad leaves (`REPORT.md` 5.5) |
| Slack incoming webhook, #expedition | 18:00 daily recap | Workspace unverified |
| Tailscale (Funnel) | Catherine's (`/controle`) and Jay's (`/sav`) internet links to port 8001 | Tailnet owner unverified. Docs ask to disable key expiry for the laptop node (`software/HANDOFF_2026-09-20_controle_distant.md` line 144) |
| AnyDesk | Remote access to the bench laptop | A paid account Saad logs into (`feedback/messages.log` 2026-10-12 14:57, T21); whose account it is: unverified. `REPORT.md` recommends AnyDesk on a CBDOO-owned account |
| GitHub `SaadLab06/cbdoo-pipeline`, `SaadLab06/cbdoo-station` | Code | Saad's personal; Michal was invited to cbdoo-station |
| Livebox (warehouse router) | LAN; needs a fixed lease for the laptop | CBDOO/LUMECAV; admin password needed on site |
| Fully Kiosk Browser | Tablet kiosk start URL | On the tablets |
| Hardware | Zebra printers (ZDesigner queues incl. "ZDesigner EXPÉDITION"), PCsensor foot pedal (remapped to F13 in FootSwitch 7.4.4), QR scanner (COM mode), cameras, tablet(s) | On site |
| WhatsApp | Client feedback channel; `scripts/wa_watch.py` reads Saad's personal WhatsApp bridge (`E:\Saad\whatsapp-mcp`, not part of this handover) and fills `feedback/messages.log` | Saad's personal: stops when Saad leaves; the successor needs their own channel with Michal and Lukas |
| Jay's CRM (crm-cbdoo) | Writes the WooCommerce order note the station parses (`docs/CONTRAT_NOTE_COMMANDE.md`) | See project crm-sav |

## 10. Known issues, open tasks, next steps

The live list is `feedback/TRACKER.md` (last checked 2026-10-13 09:06). Open items at handover:

- **Confirm which Setup is installed** on the laptop (T24). Setup `parti-a-la-main` (72d5216) is built and smoke-tested; T25 fixes are "not installed yet".
- **Move the Google pieces off Saad's personal accounts:** new CBDOO-owned service account (share it on the live sheet as Editor, update `service_account.json`, rebuild the Setup), transfer the journal folder and its contents to a CBDOO account and redeploy the Apps Script from there (new `journal_url`, rebuild the Setup).
- **T01:** fixed DHCP lease for the laptop on the Livebox, random MAC off, Ethernet, Fully Kiosk Start URL in its settings. Still to do on site.
- **T22 (NEW, P1):** Michal used "Restore this version" on the live sheet, which erases the station's pastes. Ask him to make a copy instead.
- **T15, T10, T19 (IN PROGRESS):** Drive access for Michal, code access for Michal, the full change summary owed to Michal.
- **T05 (SHIPPED, waiting):** Michal still has to confirm there are no more double gift stickers.
- **T06 (TRIAGED):** one owner for the CRM order-note lines; the agreed rule is `docs/CONTRAT_NOTE_COMMANDE.md`.
- **T07, T08 (IN PROGRESS in the tracker):** resume « Étiquettes du jour » after a restart or a network break. The resume branch (`setup1/round-resume`) and `setup1/net-state` are merged into `setup3/integration`; whether that closes both rows: unverified.
- **T11 (TRIAGING):** Michal's screenshot batch of 12 Oct, never closed in the tracker.
- **T20 (WAITING):** stock management with QR codes, waiting on Lukas's list.
- **T23 (NEW):** polish items.
- **Uncommitted global-pedal work** (section 2): finish, test, commit, or discard.
- Rotate Catherine's key (tracker log 2026-10-12 23:10), and rotate every credential listed at the top if this zip is shared widely.
- `docs/2026-10-06_station_blockers.md`: 29 blockers found 2026-10-06; how many are fixed since is unverified (several match later fixes in the tracker).
- The laptop must stay awake for Catherine's link; photos and logs are never pruned (blocker 25).
- No backup of the station database and photos (section 3). The port-8000 API has no authentication (LAN only).
- Automated line: filling station does not work on real hardware (`attach_scales()` is never called, SOFTWARE_PLAN 7A), no reprint path for misprinted pouches (7B), 1 g tare sample missing, many shop sizes not configured (7b), paddle diverter and bin LEDs not built (SOFTWARE_PLAN section 2).
- Housekeeping: merge `setup3/integration` into `main`, delete the `worktree-wf_*` branches and `setup1/catherine`, `git worktree prune`, push to a CBDOO-owned remote (`origin` is Saad's personal repo).

## 11. Non-code files in this folder

- `English/`: call log and follow-up with Lukas (2026-07-22), status 2026-08-08, pipeline schema, hardware BOM, process tables, setup guide (docx).
- `Sources_FR/`: the client's original process documents (`PROCESS_CBDOO_original.pdf`, `Process_traitement_commandes_CBDOO_actuel.docx`, `abc_préparation_de_commande-final.xlsx`) and a reconstitution.
- `Deliverables_FR/`: French pipeline schema, BOM, summary, B3 doc.
- `Proposals/`: automated-line proposals Rev D (`proposale-finallv4.*`) and Rev G (`revG/CBDOO_revG_proposal.pdf`), warehouse layout options, QA.
- `docs/`: setup/operator guides, gantry and top-room supplier research and buy lists, `b3arm v3..v10` docx/pdf versions, block 2 docs, guides for the team (Button Guide, Étiquettes test, Access Fix).
- `html/`: Lukas's mockups (`poste-expedition-lot1-6.html`, `table-expedition-lumecav-v12.html`, `table-export-etiquettes-lumecav-v1.html`, `D-expedition-pipeline-v13.html`) and station guides.
- `3d/`, `blueprint/`, `svg/`, `png/`, `pdf/`: OpenSCAD models, Excalidraw schemas, drawings, bin-label PDFs (`pdf/CBDOO_Bin_Labels_*.pdf`).
- `xlsx/`: expedition process and label-button spreadsheets.
- `feedback/`: WhatsApp exchanges with Michal and Lukas (9 to 13 Oct), screenshots, bug report and verification reports. Contains phone numbers and personal data.
- `software/History/`, `software/sheets/`, `label_button/out/`, `label_button/private/sheet_downloads/`, `label_button/private/from_lukas/`: real exports and bench data (customer data).
- `logs/`: build and smoke-test logs (regenerable, safe to delete).

## 12. Related projects

- **Lumecav** (`lumecav-crm`): CRM for LUMECAV, the CBD wholesale operation where the bench laptop sits.
- **crm-sav** (contains `crm-cbdoo`): Jay's CRM that rewrites the WooCommerce order note the station parses.
- **CBD** (`cbd-storefront`): cbdoo.fr WordPress plugins (product page, B2B).
- **cbdoo**: Microsoft Clarity triage for cbdoo.fr.

## 13. Open questions for Saad

- Which Setup is installed on the bench laptop right now (suivi-13oct or parti-a-la-main)?
- Which CBDOO Google account should own the service account and the journal Drive folder, and when will the transfer happen (before your Google account is closed)?
- Whose AnyDesk account, Tailscale tailnet and Slack workspace are these? Who gets the logins?
- Is the "CBDOO Étiquettes transporteur" plugin installed and active on cbdoo.fr, and who has WP admin?
- What is the state of `SaadLab06/cbdoo-station` and should Michal's access move to a CBDOO-owned repo?
- Can `software/setups/` old installers, `software/CBDOO-Station.zip` and the order exports be deleted instead of handed over (they carry live keys and customer data)? Should `label_button/private/`, `software/History/cle_*.txt` and the Setup files be moved into SECRETS.zip by hand, since no SECRETS pattern catches them?
- The tracker mentions a Google account "cotactexoboost" as an alternative owner (log 2026-10-12 15:00): whose is it?
- The uncommitted global-pedal change (`software/cbdoo/pedale_globale.py` + edits to `api.py`, `run_station.py`, `poste.html`): finished and meant to ship, or to be discarded? Was any Setup built or installed from it?
- Is there any backup of `%LOCALAPPDATA%\CBDOO Station` on the bench laptop (database, photos), and who should own one?
- Who on the CBDOO side receives the WooCommerce admin, Slack, Tailscale and AnyDesk credentials, and who becomes the on-duty contact for Michal, Lukas and Catherine once your WhatsApp is gone?
- Should `SaadLab06/cbdoo-pipeline` be transferred to the company GitHub (`pmzidna`) or a CBDOO organisation before you delete it?

## 14. Packaging notes

_Added automatically when the zip was built._

- Left out of this zip as rebuildable or tool state: node_modules, virtualenvs (.venv, venv), caches (__pycache__, .pytest_cache, .next, .cache...), Rust/Tauri target/ build folders, AI-tool state folders (.claude, .omc, .tokensave, .serena, .playwright-mcp, .impeccable) and excalidraw.log.
- Moved to `_SECRETS/CBDOO-LUMECAV-SECRETS.zip` (same relative paths; credentials or raw customer data, share privately):
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 083401.xlsx`
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 083726.xlsx`
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 084748.xlsx`
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 090730.xlsx`
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 090953.xlsx`
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 091131.xlsx`
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 093213.xlsx`
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 093606.xlsx`
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 093734.xlsx`
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 093947.xlsx`
  - `cbdoo-pipeline/label_button/out/EXPORT ETIQUETTE 2026-09-15 094628.xlsx`
  - `cbdoo-pipeline/label_button/out/listing.html`
  - `cbdoo-pipeline/label_button/out/2026-09-15_print_test/EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/label_button/out/2026-09-15_real/button.log`
  - `cbdoo-pipeline/label_button/out/2026-09-15_real/sheet.log`
  - `cbdoo-pipeline/label_button/out/2026-09-15_real/button/EXPORT ETIQUETTE 2026-09-15 34 commandes TEST 2 lignes a corriger.xlsx`
  - `cbdoo-pipeline/label_button/out/2026-09-15_real/sheet/EXPORT ETIQUETTE 2026-09-15 34 commandes TEST 2 lignes a corriger.xlsx`
  - `cbdoo-pipeline/label_button/out/2026-09-28_test/EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/label_button/out/2026-09-28_test/listing.html`
  - `cbdoo-pipeline/label_button/private/cbdoo-etiquettes-transporteur.zip`
  - `cbdoo-pipeline/label_button/private/config_live.json`
  - `cbdoo-pipeline/label_button/private/journal_colis_A_COLLER.gs`
  - `cbdoo-pipeline/label_button/private/service_account.json`
  - `cbdoo-pipeline/label_button/private/woo.json`
  - `cbdoo-pipeline/label_button/private/from_lukas/EXPORT ETIQUETTE AUTOMATIQUE.nlbl`
  - `cbdoo-pipeline/label_button/private/from_lukas/EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/label_button/private/sheet_downloads/Preparation_Commande_2026-09-15.xlsx`
  - `cbdoo-pipeline/software/orders-2026-10-05-22-31-31.xlsx`
  - `cbdoo-pipeline/software/test.pdf`
  - `cbdoo-pipeline/software/History/9A88AD00`
  - `cbdoo-pipeline/software/History/cbdoo.db`
  - `cbdoo-pipeline/software/History/cbdoo.db-shm`
  - `cbdoo-pipeline/software/History/cbdoo.db-wal`
  - `cbdoo-pipeline/software/History/cle_distante.txt`
  - `cbdoo-pipeline/software/History/cle_sav.txt`
  - `cbdoo-pipeline/software/History/etiquettes_a_la_main.csv`
  - `cbdoo-pipeline/software/History/etiquettes_imprimees.json`
  - `cbdoo-pipeline/software/History/EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/journal.csv`
  - `cbdoo-pipeline/software/History/recap_envoye.txt`
  - `cbdoo-pipeline/software/History/station.log`
  - `cbdoo-pipeline/software/History/transporteur_reglages.json`
  - `cbdoo-pipeline/software/History/historique/2026-09-25 1537 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-09-26 1711 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-09-26 1729 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-09-28 1839 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-09-29 1601 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-09-30 1731 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-09-30 1810 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-04 1403 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-05 0927 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-05 1147 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-05 1332 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-05 1423 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-06 0747 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-06 1009 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-06 1247 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-06 1402 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-07 0755 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-07 1009 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-07 1215 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-07 1327 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-07 1400 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-08 0746 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-08 1054 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-08 1306 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-08 1402 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-09 0816 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-09 1135 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-09 1334 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-09 1405 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-12 0736 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-12 1210 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-12 1336 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/History/historique/2026-10-12 1408 EXPORT ETIQUETTE.xlsx`
  - `cbdoo-pipeline/software/sheets/orders-2026-10-08-07-45-03.xlsx`
  - `cbdoo-pipeline/software/sheets/orders-2026-10-08-10-52-28.xlsx`
  - `cbdoo-pipeline/software/sheets/orders-2026-10-08-10-52-36.xlsx`
- Left out as Saad's personal files (not work):
  - `cbdoo-pipeline/feedback/.watch_state`
  - `cbdoo-pipeline/scripts/wa_watch.py`
- The Setup installers in `software/` (including the 29 in `software/setups/`) still bundle the live Google service-account key and WooCommerce key. Rotate those keys if this zip is shared beyond the people who run the station.
