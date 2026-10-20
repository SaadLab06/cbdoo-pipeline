# AGENTS.md: cbdoo-pipeline

Entry point for AI coding agents and for any developer new to this repository. Read this file
first, then follow "Read in this order". Every fact here comes from a file in this repo or from
the handover package; anything not verified is marked "unverified".

## What this repo is

- **Two projects in one repo**, both for CBDOO (CBD shop cbdoo.fr), whose orders are packed at the
  LUMECAV warehouse.
- **1. The automated order line (design only, never built).** Proposals, BOM, supplier research,
  OpenSCAD models, drawings and a Python "line service" plus simulator for a machine that turns a
  WooCommerce order into a sealed, weighed, sorted CBD pouch (folders `3d/`, `blueprint/`,
  `Proposals/`, `English/`, `docs/`, `scripts/`, the line modules of `software/cbdoo/`).
- **2. The live packing station "Poste d'expédition"** (in daily production since 2026-09-15):
  Windows app on the bench laptop, tablet page, label button « Étiquettes du jour », Catherine's
  remote photo check, carrier labels, parcel journal (folders `software/`, `label_button/`).
- The station code is also published, by hand, as the separate repo `france-cbdoo/cbdoo-station`.
  This repo (`cbdoo-pipeline`, branch `setup3/integration`) is the source of truth. Last sync:
  `cbdoo-station` commit d3f78e2 (2026-10-16) = this repo's 178a45b; its `software/` and
  `label_button/` are byte-identical to 178a45b (checked by comparing git blob hashes for this
  handover). Details: [docs/handover/deploy.md](docs/handover/deploy.md#the-cbdoo-station-repo).

## STOP: check out the live branch first

The default branch `main` is **not** the live code. It stops on 2026-10-08 (94a4bc9) plus the
handover commit 4191eb6 that added `HANDOVER.md`; it is 87 commits behind `setup3/integration`
(`git rev-list --count main..setup3/integration`), and 4191eb6 is the only commit of `main` that
`setup3/integration` lacks.

```bash
git clone https://github.com/france-cbdoo/cbdoo-pipeline.git
cd cbdoo-pipeline
git checkout setup3/integration          # the code the bench laptop runs
git log --oneline -5                     # newest: 178a45b "Setups: lien-cloudflare logged" (2026-10-16)
git show main:HANDOVER.md | less         # HANDOVER.md exists only on main
```

On 2026-10-16 the org's `setup3/integration` head was 178a45b (checked with
`git ls-remote https://github.com/france-cbdoo/cbdoo-pipeline.git` for this handover). If `git log` shows
7c66def "Setups: batch-solero logged" on top instead, you are on a stale copy that lacks 1023f95
(Catherine's Cloudflare link and its watchdog, which is what the bench runs) and 178a45b; fetch again
before changing anything. A copy unzipped from the offline `_HANDOVER` package is older still: its
`.git` stops at 3d11b28 (2026-10-13 07:49), see "The offline package is a 13 October snapshot" below.

**Where these docs live.** This file, `docs/handover/` and `docs/station/` were written for the
handover of 2026-10-16. If you checked out `setup3/integration` and they are gone, they were committed
on `main` only: read them there without switching branches, for example
`git show main:AGENTS.md` or `git show main:docs/handover/deploy.md` (or open a second worktree on
`main`). Which branch received them: unverified at the time of writing.

Three more branches matter: `handover/uncommitted-2026-10-16` (Saad's last uncommitted files:
`pdf/CBDOO_Bin_Labels_C.pdf` and two `png/Eyoyo_EY5500_USB_COM*.png`), and the stacked
integration branches `setup1/integration` and `setup2/integration` (already merged into
`setup3/integration`). Details: [docs/handover/deploy.md](docs/handover/deploy.md#branches-and-versions).

## Michal's two questions, answered first

| Question | Where the answer is |
|---|---|
| How do I plug the tablet (and the other devices) into the computer? | [docs/station/hardware.md](docs/station/hardware.md). Short version: the tablet is **not** cabled; it is a browser (Fully Kiosk) on the warehouse Wi-Fi opening `http://<laptop LAN address>:8000/poste` (today `http://192.168.1.12:8000/poste`). Scanner, foot pedal and both cameras are USB on the laptop, never on the tablet. The three printers are Windows print queues on the laptop, found by name ("ZDesigner ETIQUETTE CBDOO", "ZDesigner EXPÉDITION", "Imprimante Logistique"); whether each one is on a USB cable or on the network is unverified. |
| How do I restart Catherine's access, as Saad did on 2026-10-16? | [docs/station/remote-access.md](docs/station/remote-access.md). Short version in [docs/handover/operations.md](docs/handover/operations.md#p4-catherines-link-is-down). |

## Ship a new station version (the usual way)

Saad never built versions by hand: he asked Claude Code to do it. Do the same.

**Build (on the Windows build PC).** Open this repo in Claude Code (or another coding agent) on branch
`setup3/integration` and say:

> Read AGENTS.md and docs/handover/deploy.md. Then release a new station version named `<short-name>`:
> run the preflight tests, build the exe from the spec, run the exe smoke tests, build the Setup with the
> live config, log it in software/setups/versions.txt, commit and push. Stop and tell me if any step fails.

The agent follows [docs/handover/deploy.md](docs/handover/deploy.md#release-procedure-the-station),
steps 1 to 5. What the build PC needs once: Python 3.14, pywin32, PyInstaller, Inno Setup 6 at its default
path, and the 4 files of `label_button/private/` from `_SECRETS/CBDOO-LUMECAV-SECRETS.zip`. The result is
`software\CBDOO-Station-Setup.exe`. Agent rules: never skip the exe build (four empty Setups shipped on
2026-10-13 that way), never send the Setup through a public link (it contains live keys).

**Install (on the bench laptop): like any Windows app.** Outside packing hours, copy the Setup to the
laptop, double-click it, click "More info" > "Run anyway" if Windows warns (the app is not signed),
"Yes" on the admin prompt, then Install and Finish. It replaces the old version, restarts the station
and keeps all data. Check: `http://localhost:8000/version` shows the new version. If it misbehaves,
reinstall the previous Setup ([deploy.md, Rollback](docs/handover/deploy.md#8-rollback)).

## Read in this order

| # | Document | Read it when |
|---|---|---|
| 1 | This file | Always, first |
| 2 | [docs/handover/README.md](docs/handover/README.md) | To pick a reading path by role (manager, operator, IT, developer, agent) |
| 3 | [docs/handover/overview.md](docs/handover/overview.md) | To understand the business, the two projects, who is who, what is live, the history |
| 4 | [docs/station/README.md](docs/station/README.md) | Before touching anything about the live bench: index of the deep station docs |
| 5 | [docs/handover/architecture.md](docs/handover/architecture.md) | To see components, data flows, external services and storage (both projects) |
| 6 | [docs/handover/codebase.md](docs/handover/codebase.md) | Before editing code or design files: folder by folder, module by module, recipes |
| 7 | [docs/handover/setup.md](docs/handover/setup.md) | To get a working dev machine (Windows first) |
| 8 | [docs/handover/configuration.md](docs/handover/configuration.md) | To find every config key, env var, secret file and external account |
| 9 | [docs/handover/deploy.md](docs/handover/deploy.md) | Before building or installing a Setup on the bench laptop |
| 10 | [docs/handover/operations.md](docs/handover/operations.md) | For day-to-day running, monitoring, restarts, backups, renewals |
| 11 | [docs/handover/troubleshooting.md](docs/handover/troubleshooting.md) | When something is broken: symptom, cause, check, fix |
| 12 | [docs/handover/decisions.md](docs/handover/decisions.md) | Before re-opening a design choice; known limits and open work |
| 13 | `HANDOVER.md` (repo root, on `main` only) | Saad's handover, status as of 2026-10-13 (committed 2026-10-16): secrets inventory, status, open questions. Partly superseded by the docs above: its installed Setup, "never pushed" branch, Tailscale-only link for Catherine and "SECRETS.zip holds no file from this project" lines are out of date |
| 14 | [software/SOFTWARE_PLAN.md](software/SOFTWARE_PLAN.md), [software/README.md](software/README.md) | The software's own plan and run notes (the README status block of 2026-09-11 is stale) |
| 15 | [English/PIPELINE_SCHEMA_EN.md](English/PIPELINE_SCHEMA_EN.md), [blueprint/DECISIONS.md](blueprint/DECISIONS.md), [3d/CLAUDE.md](3d/CLAUDE.md) | Only for the automated-line design |
| 16 | [docs/CONTRAT_NOTE_COMMANDE.md](docs/CONTRAT_NOTE_COMMANDE.md) | Before changing how the order note is parsed (shared with the CRM and the team sheet) |

Station deep docs (same folder, all written for this handover): [README](docs/station/README.md),
[hardware](docs/station/hardware.md), [operator guide](docs/station/operator-guide.md),
[remote access](docs/station/remote-access.md), [IT runbook](docs/station/it-runbook.md),
[architecture](docs/station/architecture.md), [codebase](docs/station/codebase.md),
[development](docs/station/development.md), [configuration](docs/station/configuration.md),
[troubleshooting](docs/station/troubleshooting.md), [FAQ](docs/station/faq.md).

## Quick reference

All commands are copied from the repo's own files (`software/README.md`, `software/make_station_setup.py`,
`software/cbdoo-station.spec`, test file headers, `3d/CLAUDE.md`, `blueprint/make_pdfs.mjs`).
Windows, on `setup3/integration`. Each group says the folder it runs from. None were run for this handover.

```bash
# --- from software/ : install (Python 3.11+ per docs/EXPEDITION_SETUP_GUIDE.md line 76; builds used 3.14.0)
pip install -r requirements.txt
pip install pywin32                         # only on the machine that builds the exe (USB printing)

# --- from software/ : tests, run, simulator, build, printers
python -m pytest tests -q                   # 28 files, 565 test functions, no hardware needed
                                            # (last reported run, 1023f95: "637 py + all page suites
                                            #  + e2e ALL PASS", feedback/TRACKER.md row T47)
uvicorn cbdoo.api:app --host 0.0.0.0 --port 8000      # then http://localhost:8000/poste?appareils=1
python run_station.py                       # same plus port 8001 (Catherine's door), as the exe does
desktop\start-expedition.bat                # dev launcher: data\ folder, Chrome/Edge --app window
python -m cbdoo.sim --orders 130 --seed 7 -v           # automated-line simulator (design project)
python -m PyInstaller cbdoo-station.spec --noconfirm --clean      # ~9 min, writes dist\cbdoo-station\
python tests/e2e_poste_exe.py                                     # every line must say PASS
python make_station_setup.py --config ../label_button/private/config_live.json --version-a --transporteur --nom <short-name>
python -m cbdoo.zpl printers
python -m cbdoo.zpl test --to "windows:<queue name>"
python -m cbdoo.transporteur etat <order>       # reads only
# python -m cbdoo.transporteur creer <order>    # BOOKS A REAL, PAID PARCEL. Never in tests.

# --- from the repo root
python -m pytest label_button -q            # 70 test functions
node software/tests/test_poste_page.js      # page tests: plain node, no npm packages
node software/tests/test_poste_maj_page.js
node software/tests/test_controle_page.js
node software/tests/test_etiquettes_page.js
node software/tests/test_etiquettes_reprint_page.js
node software/tests/test_etiquettes_reprise_page.js
node software/tests/test_journal_gs.js
python software/make_plugin_zip.py                                           # shop plugin zip (only when it changes)
python software/make_a_coller.py --config label_button/private/config_live.json   # journal Apps Script
python scripts/<generator>.py               # each script's docstring names its output
npm install                                 # playwright, only for the PDF scripts

# --- design project
cd 3d/engine && python lineparams.py --report      # exits non-zero with LAYOUT NOT BUILDABLE if the line stops fitting
cd 3d/block1 && python b1params.py                 # same for block2..block4
cd blueprint && python master.py && node make_pdfs.mjs

# --- on the bench laptop: read-only health probe. The Setup does NOT install this file: copy
#     software/sonde_poste.ps1 to the laptop (or paste its text into PowerShell, as its header says)
powershell -ExecutionPolicy Bypass -File sonde_poste.ps1
```

## Repo map

| Path | What it is |
|---|---|
| `software/` | Station and line service. Start at `software/README.md`. |
| `software/cbdoo/` | Python package: `api.py` (FastAPI, all routes, ~3,240 lines), `poste.py` (bench state), `distant.py` (port 8001 key door), `transporteur.py` (carrier labels), `journal.py`, `recap.py`, `planning.py`, `logs.py`, `zpl.py`, `douchette.py`, `pedale_globale.py`, `qrcam.py`; line modules `domain.py`, `db.py`, `service.py`, `scales.py`, `gantry.py`, `woo.py`, `sim.py`, `carrier.py` (old carrier path) |
| `software/web/` | Plain HTML/JS pages, no build step: `poste.html` (bench and tablet), `etiquettes.html`, `controle.html` (Catherine), `sav.html` (Jay), `devices.html` (install check), `camera.html`, `zoom.js`; line pages `fill.html`, `ship.html`, `view.html`, `check.html` |
| `software/run_station.py` | Exe entry point: `--app`, `--app /etiquettes`, `--app /devices`, `--service` (watchdog), `--redemarrer` |
| `software/cbdoo-station.spec`, `cbdoo-station.iss`, `make_station_setup.py` | PyInstaller spec (source of truth for the exe), Inno Setup script, installer builder |
| `software/setups/versions.txt` | One line per Setup ever built (version, name, commit). The `.exe` files are gitignored |
| `software/tests/` | pytest suites, Node page tests (`*.js`), exe smoke tests (`e2e_*.py`, not collected by pytest) |
| `software/wordpress/` | Shop plugin "CBDOO Étiquettes transporteur" and a Docker local test rig |
| `software/google/journal_colis.gs` | Apps Script of the parcel journal (secret placeholder `__JETON__`) |
| `software/firmware/station17/` | ESP32 sketch for the line's double-check station (never deployed) |
| `software/desktop/` | Icon, `start-expedition.bat` (dev launcher), `check-devices.bat` |
| `software/HANDOFF_*.md`, `TODO_2026-09-24_table_test.md` | Session notes, dated |
| `label_button/` | « Étiquettes du jour » reader/writer of the Google Sheet (`button.py`, imported by the station), `compare.py`, tests, `config.example.json`, `PLAN.md` |
| `docs/` | Station guides (`EXPEDITION_*.md`, `CONTRAT_NOTE_COMMANDE.md`, `2026-10-06_station_blockers.md`), line research (gantry, Top Room, suppliers, buy lists), Word versions, `plans/` |
| `docs/station/` | Deep station docs for this handover (see above) |
| `docs/handover/` | Whole-repo handover docs (this set) |
| `3d/` | OpenSCAD line model: `engine/` (params, checks), `blocks/`, `line/`, `explainers/`, `block1..4/` blueprint packages, `_archive/`, `sample/` |
| `blueprint/` | Whole-line blueprint generator (`master.py`, `make_pdfs.mjs`), `DECISIONS.md` (rev E to rev F), Excalidraw schemas, PDFs |
| `scripts/` | Python/Node generators for every PDF, SVG, PNG, DOCX, XLSX deliverable; `bin_labels_pdf.py`; `check_sheet_readonly.py`; `wa_watch.py` |
| `Proposals/` | Client proposals Rev D (`proposale-finallv4.*`) and Rev G (`revG/`), warehouse options |
| `English/`, `Deliverables_FR/`, `Sources_FR/` | Client-facing and client-supplied documents (process, schema, BOM, call log) |
| `html/`, `pdf/`, `svg/`, `png/`, `xlsx/`, `images/` | Generated outputs and Lukas's mockups (`html/poste-expedition-lot1-6.html` is the bench's reference mockup) |
| `CLAUDE.md` | Folder rule: nothing loose at the root |
| `package.json` | Only `playwright` (used by the PDF/screenshot scripts) |
| Not in git | `feedback/` (tracker, WhatsApp logs), `label_button/private/`, `label_button/config.json`, `label_button/out/`, `software/History/`, `software/setups/*.exe`, `logs/`, build output. Their 2026-10-13 state is in the offline `_HANDOVER` package; anything newer is only in Saad's working copy (see the next section) |
| Org-only branch | `handover/uncommitted-2026-10-16` (5307448, on top of 7c66def): `pdf/CBDOO_Bin_Labels_C.pdf`, `png/Eyoyo_EY5500_USB_COM.png`, `png/Eyoyo_EY5500_USB_COM_HD.png` (the last one is the wrong scanner code, see gotcha 14) |

## The offline package is a 13 October snapshot

The `_HANDOVER` package was built on 2026-10-13 at about 11:00 (file dates of
`_HANDOVER/CBDOO-LUMECAV/cbdoo-pipeline.zip` and of `_HANDOVER/_SECRETS/`; read for this handover).
Three days of work happened after it. What that means, file by file:

| In the package | State it holds | Newer state (as of 2026-10-16) |
|---|---|---|
| `CBDOO-LUMECAV/cbdoo-pipeline.zip`, its `.git` | `setup3/integration` at 3d11b28 (2026-10-13 07:49) | GitHub `france-cbdoo/cbdoo-pipeline`, `setup3/integration` at 178a45b |
| same zip, `feedback/TRACKER.md` | Saved 2026-10-13 10:54: no rows T43 to T47, no log entry after the morning of 13 Oct | Only in Saad's working copy (`E:\Saad\cbdoo-pipeline\feedback\`); facts cited from it in these docs (T43 to T47, the 14 and 16 Oct log) are not in the zip |
| same zip, `software/setups/*.exe` | Setups up to `2026.10.13.1053 pedale-fond`, which is one of the four **empty** Setups (it carries the 07:48 exe; `versions.txt`, the `!!` line). Never install it | `13oct-complet`, `message-doublon`, `photos-planning`, `batch-solero` and the installed `lien-cloudflare` are only in Saad's `software/setups/` |
| same zip, `logs/` | Build logs up to 2026-10-03 | `logs/build_14oct*.log` only in Saad's working copy |
| `_SECRETS/CBDOO-LUMECAV-SECRETS.zip` | `label_button/private/*`, `software/History/*`, raw exports, `label_button/out/` | The key files in Saad's working copy were last changed before 13 Oct (file dates), so these copies are current |

If the package is not refreshed before Saad leaves, ask him for the newer files listed above, at
least the installed Setup and the one before it (for a rollback) and the current `feedback/TRACKER.md`.

## Rules and gotchas for agents

1. **Branch.** Work on `setup3/integration` (or a branch off it). Never assume `main` is current.
2. **Never commit secrets or customer data.** Gitignored on purpose (`.gitignore`, `software/.gitignore`):
   `label_button/private/` (Google key, shop keys, live config, plugin zip with token, paste-ready Apps
   Script), `label_button/config.json`, `label_button/out/`, `software/History/`, `feedback/`, `logs/`,
   `software/setups/*.exe`, `software/CBDOO-Station.zip`, `software/CBDOO-Station-Setup.zip`,
   `software/CBDOO-Station-Setup.exe`, `*.db`. Every Setup `.exe` bundles the live `config.json`,
   `service_account.json` and `woo.json` (`software/cbdoo-station.iss`, `[Files]`): never upload a
   Setup anywhere public. `feedback/messages.log` and the WhatsApp exports contain credentials and phone
   numbers: never copy from them.
   **Not covered by `.gitignore`** (seen as untracked by `git status` in Saad's working copy, checked
   with `git check-ignore`): `software/CBDOO-Station-Setup (2).zip` (bundles the keys; it is in the
   `_HANDOVER` project zip), `software/orders-2026-10-05-22-31-31.xlsx`, `software/sheets/*.xlsx` (raw
   WooCommerce exports) and `software/test.pdf` (a real carrier label) (these three were moved to the
   `_SECRETS` zip). In a working tree unzipped from `_HANDOVER`, or after copying the secrets back in,
   never run `git add -A` or `git add .`; add files by name.
3. **Where secrets live:** `_SECRETS/CBDOO-LUMECAV-SECRETS.zip` of the offline `_HANDOVER` package,
   under `cbdoo-pipeline/` inside the zip (for example
   `cbdoo-pipeline/label_button/private/service_account.json`, `.../woo.json`, `.../config_live.json`,
   `cbdoo-pipeline/software/History/cle_distante.txt`); copies also travel inside every Setup in
   `software/` of the project zip `CBDOO-LUMECAV/cbdoo-pipeline.zip` (`label_button/config.json` is in that
   project zip too, not in the secrets zip). On the bench laptop:
   `Program Files\CBDOO Station\label_button\` (`config.json`, `private\service_account.json`,
   `private\woo.json`) and `%LOCALAPPDATA%\CBDOO Station\` (`cle_distante.txt`, `cle_sav.txt`). The
   Cloudflare tunnel token is held by the Windows service "Cloudflared" on the laptop. Names only in docs.
4. **Tests never book parcels.** `python -m cbdoo.transporteur creer` and the bench's carrier button
   create real, paid labels through the live shop. Tests use fakes; keep it that way.
5. **The real Google Sheet is production.** Version A (`allow_live_sheet: true`) pastes into it. On a
   dev machine point `label_button/config.json` at a copy of the sheet and keep
   `allow_live_sheet: false`. Never "Restore this version" on the live sheet (tracker T22).
6. **Generated files are never edited by hand:** `3d/engine/params.scad` (from `lineparams.py`),
   everything in `pdf/`, `svg/`, `png/` that a `scripts/*.py` or `blockN/*.py` writes,
   `3d/blockN/renders/`, `blueprint/CBDOO_Line_Master.html`, `blueprint/pdf/`. Edit the source
   (`params.json`, the script) and regenerate.
7. **The exe is a snapshot.** `make_station_setup.py` does **not** rebuild it: it wraps whatever is in
   `software/dist/cbdoo-station/`. On 2026-10-13 four Setups shipped the previous exe because
   PyInstaller was not re-run (`software/setups/versions.txt`, the `!!` line). Always PyInstaller,
   then `e2e_poste_exe.py`, then `make_station_setup.py`.
8. **Edit `software/cbdoo-station.spec`, never regenerate it** from a `pyinstaller` command line
   (`software/README.md`, Packaging). A new `googleapiclient.build()` needs its discovery document
   added to `DOCUMENTS` in the spec, or it fails only on the bench (`tests/test_build.py`).
9. **`make_station_setup.py` flags must match the config:** `--version-a` iff `allow_live_sheet`,
   `--transporteur` iff `"transporteur": true`, or it refuses. Every Setup since 2026-10-08 is
   "version A, transporteur".
10. **After a Setup is built, commit its `versions.txt` line** as `Setups: <name> logged` (the
    history shows this pattern for every build since 2026-10-08).
11. **UI text is French and exact.** Operators and the docs quote labels such as « Valider la photo »,
    « Ne part pas aujourd'hui », « Parti à la main », « Fin de journée ». Tests in `software/tests/*.js`
    and `test_poste.py` assert on them. Code comments and commit messages are English.
12. **Port 8000 has no authentication** (LAN only, `software/cbdoo/distant.py` docstring). Anything
    reachable from the internet must go through port 8001 and a key (`distant.py`). Do not publish 8000.
13. **The order note has three parsers and one contract:** `docs/CONTRAT_NOTE_COMMANDE.md`. Any change
    to note parsing is announced to Michal, Karol and Lukas first.
14. **`docs/CBDOO_Access_Fix.docx` is about physical access to the Top Room design**, not about
    Catherine's link. `png/Eyoyo_EY5500_USB_COM_HD.png` is a **wrong** scanner code sheet (the scanner
    read it as text); use the scanner's paper manual page 11 « USB COM » (`feedback/TRACKER.md` T42).
15. **Stale docs:** `software/README.md` status block (2026-09-11), `docs/EXPEDITION_SETUP_GUIDE.md`
    (describes `/view`, `/check`, `start-expedition.bat` startup and `cbdoo-label-endpoint.php`, all
    superseded), `docs/2026-10-06_station_blockers.md` statuses (never updated), and the
    `cbdoo-label-endpoint.php` mentions in `software/SOFTWARE_PLAN.md` and `software/cbdoo/carrier.py`.
    The code and the git log win.
16. **Folder rule** (`CLAUDE.md`): nothing loose at the root; `.pdf` to `pdf/`, `.svg` to `svg/`, etc.
    In `3d/`, never overwrite a block file the assembly uses: copy to `_v(N+1)` (`3d/CLAUDE.md`).
17. **`scripts/shot_*.cjs`** load HTML from Saad's old session scratchpad paths: they will not run
    elsewhere without editing the path. `software/wordpress/localtest/run.sh` needs `E:\Saad\CBD\`
    (the shop mirror from the `cbdoo-storefront` handover), not in this repo.
18. **Install Setups outside working hours** (`feedback/TRACKER.md` log 2026-10-13 02:20), then reload
    the tablet and ask Catherine to refresh her page.
19. **Times:** WhatsApp and `feedback/TRACKER.md` use Algeria time (UTC+1); the bench laptop and its
    logs use France time (UTC+2 until 25 Oct 2026). Add 1 hour to match a message to a log line.
20. **No em dashes** in anything Saad's team reads (his standing rule, also in
    `docs/HANDOFF_2026-08-08_final_bin.md` "Working rules"). Customer data never goes in a commit,
    a doc or a test fixture.
21. **`france-cbdoo/cbdoo-station` is downstream.** After each release, copy `software/`,
    `label_button/` and the five station files of `docs/` (plus `docs/station/`) into it and commit
    "Sync with cbdoo-pipeline setup3/integration <hash>". Build Setups only from this repo:
    `make_station_setup.py` writes the current repo's `git log -1` hash into `versions.txt`, so a build
    from `cbdoo-station` would log a hash that does not exist here. Procedure:
    [docs/handover/deploy.md](docs/handover/deploy.md#the-cbdoo-station-repo).

## Glossary

| Term | Meaning |
|---|---|
| CBDOO | The CBD shop (cbdoo.fr, WordPress/WooCommerce) whose orders are packed here |
| LUMECAV | The warehouse/operating company where the bench sits; "the Lumecav laptop" is the bench laptop |
| Poste d'expédition | The packing bench and its software (this repo's live part) |
| Poste A, B, C | Picking positions on the floor; the printed planning has one page per poste (`software/cbdoo/planning.py`) |
| Bac | Bin on the picking shelves, coded unit letter + level 0 (top) to 4 + position 1 to 8, e.g. `A11`, `A48` (`software/cbdoo/domain.py`, `bin_id`) |
| Doypack, sachet | Stand-up pouch holding the product (1 to 200 g) |
| Colis | Parcel |
| Transporteur | Carrier: Colissimo, Chronopost, GLS |
| Douchette | The barcode/QR scanner (Eyoyo EY-5500 in USB COM mode, `software/cbdoo/douchette.py`) |
| Pédale | USB foot pedal (PCsensor), remapped to send F13; takes the parcel photo |
| « Étiquettes du jour » | The label button: WooCommerce export into the Google Sheet, labels back out, printed on the Zebra (`label_button/button.py`, `software/web/etiquettes.html`) |
| Export 2, Export 3 | Lukas's names: Export 2 = the doypack label run (`docs/Export2_process_a_confirmer.docx`); Export 3 = carrier labels (`software/cbdoo/transporteur.py`) |
| Préparation Commande | CBDOO's Google Sheet that assigns bins and computes labels; "the live sheet" |
| Base produit | The product base Google Sheet (batch, category, name, DDM per product), pulled into the live sheet by IMPORTRANGE |
| Batch / lot, DDM | Production batch number and best-before date printed on the doypack sticker |
| KDO, cadeau | Gift bag; `KDO1:` lines in the order note belong to the team's sheet |
| BOX | A box product made of several bags; its label is a heading on the tablet, its bags are counted |
| SAV | After-sales service (Jay); `/sav` is his page; his CRM writes lines into the order note |
| Note de commande | WooCommerce `customer_note`; grammar in `docs/CONTRAT_NOTE_COMMANDE.md` |
| Contrôle | Catherine's remote photo check: OK, Erreur, Corrigé (`software/web/controle.html`) |
| « Valider la photo » | Bench button that finishes a parcel after the pedal photo |
| « Ne part pas aujourd'hui », « Parti à la main » | Reasons a parcel is not validated today / was sent outside the station |
| « Pas validés », « À garder », « Fin de journée » | Bench lists and the end-of-day button (tells Catherine no more parcels today) |
| « Redémarrer le poste », « Vérifier les appareils » | Desktop icons: restart the station server; open the install check (`/devices`, "Test du poste") |
| Setup | One installer build, `CBDOO-Station-Setup <YYYY.MM.DD.HHMM> <name>.exe`, logged in `software/setups/versions.txt` |
| Version A / version B | Setup that pastes into the real sheet (`allow_live_sheet`) / reads only |
| Funnel | Tailscale Funnel, the original (now spare) public route to port 8001 |
| Tunnel, Cloudflared | Cloudflare named tunnel `poste-lumecav`, Windows service "Cloudflared", Catherine's link since 2026-10-16 |
| Clé, lien | Access key and link (Catherine's `cle_distante.txt`, Jay's `cle_sav.txt`) |
| Zone E | The expedition table zone in the Top Room drawings (`docs/EXPEDITION_TABLE.md`) |
| Top Room | The upstairs room (measured about 4.2 x 8 m on 2026-08-18) where the automated line's second half was designed to go |
| B1 to B4 | Line blocks: B1 Labelling, B2 Filling, B3 Double check + sealing, B4 Sorting + shipping |
| Station 17 | Step 17 of the client's 30-step process: static double-check weighing; ESP32 sketch `software/firmware/station17/` |
| FR-900 | The client's existing continuous band sealer (VEVOR style) |
| Rev D, E, F, G | Successive line layout revisions (`Proposals/`, `blueprint/DECISIONS.md`, `Proposals/revG/HANDOFF.md`) |
| CALIBRATE, NOT FINAL | Markers on every guessed constant in the line code (`software/README.md`) |
| Tare | Empty-pouch weight; measured for 4, 10, 20, 50, 100 g (`TARE_STATS` in `domain.py`); 1 g never sampled |
| `_HANDOVER` | Saad's offline handover package, built 2026-10-13 (project zip with `.git`, `feedback/`, `logs/` and the Setups up to that morning; `_SECRETS/CBDOO-LUMECAV-SECRETS.zip` with `label_button/private/`, `software/History/` and raw exports). See "The offline package is a 13 October snapshot" |
