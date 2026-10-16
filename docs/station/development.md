# Development guide: from a fresh Windows PC to a released Setup

How to set up a development machine, run the station locally, run every test, build
`cbdoo-station.exe` and `CBDOO-Station-Setup.exe`, log a release, and keep the two repositories in
step. For what the code does, see [architecture.md](architecture.md) and [codebase.md](codebase.md);
for installing a Setup on the bench laptop and daily operations, see [it-runbook.md](it-runbook.md).

Commands are for Windows (the station is Windows-only: USB printing, the installer, the watchdog use
Win32 APIs). `cmd` and PowerShell syntax are shown where they differ. Every fact cites the file it comes
from; "unverified" means no source confirmed it.

---

## 1. The rules that protect production

Read these before running anything. Each one comes from an incident or a design decision recorded in
the repository.

1. **Never point a development config at the live sheet with `"allow_live_sheet": true`.** That is
   version A: the station pastes into CBDOO's real Google Sheet and overwrites the team's work
   (`label_button/PLAN.md` "Safety rules"). Use a copy whose title starts with "Copy of" or "Copie
   de" (`button.guard_copy`).
2. **Never set `"transporteur": true` in a development config with a real `woo.json`.** Step 5 of
   « Étiquettes du jour » and `python -m cbdoo.transporteur creer` book **real, paid** parcels
   (`software/cbdoo/transporteur.py` docstring, `api._boutique_etiquettes`).
3. **Never run the station from source on the bench laptop.** `--app` and `--service` use
   `%LOCALAPPDATA%\CBDOO Station`, which on that laptop is the production database, photos and keys
   (`software/run_station.py` `main`).
4. **Never commit secrets or customer data.** `label_button/config.json`, `label_button/private/`,
   `label_button/out/`, `*.db`, `logs/`, `feedback/`, Setups and exports are gitignored (`.gitignore`).
   Before every commit run `git status --short` and look for `private/`, `.json` keys, `.xlsx`, `.db`,
   `.exe`, `.zip`.
5. **A Setup is three steps, in order** (section 6). `make_station_setup.py` does not rebuild the exe:
   on 2026-10-13 four Setups were built from a stale exe and shipped nothing new (`software/setups/versions.txt`,
   the line starting with `!!`).
6. **Install Setups outside working hours** and tell the team first (`feedback/TRACKER.md` log of
   2026-10-13, in `_HANDOVER`; `docs/CONTRAT_NOTE_COMMANDE.md` "A station change ships in an announced
   evening Setup").

---

## 2. Prerequisites (fresh Windows 10 or 11, 64-bit)

| Tool | Version | Why | Source |
|---|---|---|---|
| Git for Windows | any recent | clone, history; Git Bash also runs `software/wordpress/localtest/run.sh` | |
| Python | **3.14.0** to match the builds | the station, tests, PyInstaller | `logs/build_14oct.log` ("Python: 3.14.0"; `logs/` is gitignored and this log was only on Saad's build PC, `E:\Saad\cbdoo-pipeline\logs\`, newer than the 13 Oct `_HANDOVER` zip). `docs/EXPEDITION_SETUP_GUIDE.md` section 2 says 3.11 or newer; on 16 Oct the station modules parsed under 3.12.8, but the suites were only run on 3.14 (older versions unverified) |
| pywin32 | 311 on the build PC | USB printing (`windows:` targets), GDI planning, bundled into the exe | `software/requirements.txt` comment; `software/README.md` "Packaging" |
| PyInstaller | 6.22.2 on the build PC (`>=6.10` required) | builds the exe | `software/requirements.txt`, `logs/build_14oct.log` |
| Inno Setup 6 | default path `C:\Program Files (x86)\Inno Setup 6\ISCC.exe` (hardcoded) | builds the Setup | `software/make_station_setup.py` `ISCC` |
| Node.js | v24.11.1 on Saad's PC (`node --version`, 16 Oct); any recent version should do (unverified) | page tests, no npm packages | `software/tests/*.js` headers (they only `require` Node's own `assert`, `fs`, `path`, `vm`) |
| Google Chrome or Microsoft Edge | any | station windows (`--app` mode) | `software/run_station.py` `BROWSERS` |
| Docker Desktop | optional | only for the WordPress plugin test rig | `software/wordpress/localtest/run.sh` |

Package versions installed on the build PC (Saad's PC) on 2026-10-16 (read with `importlib.metadata`, for
reproducing a build; `requirements.txt` only pins minimums): fastapi 0.128.0, uvicorn 0.40.0, pydantic
2.12.5, openpyxl 3.1.5, Pillow 12.1.0, zxing-cpp 3.1.1, pypdfium2 5.5.0, google-api-python-client
2.190.0, google-auth 2.48.0, pyserial 3.5, pytest 9.0.2, httpx 0.28.1, pyinstaller 6.22.2, pywin32 311.

---

## 3. Get the code and the private files

### 3.1 Which repository and branch

| Repository (GitHub org `france-cbdoo`) | Branch to use | Notes |
|---|---|---|
| `cbdoo-pipeline` | **`setup3/integration`** | the code line production is built from. The default branch `main` is stale (code of 2026-10-08, plus the root `HANDOVER.md`) and lacks a week of fixes, so a plain `git clone` lands on the wrong code. Also holds the full `docs/` (Word versions of the guides, automated-line research) and every branch of the 12 to 13 Oct fix rounds |
| `cbdoo-station` | `main` | a published copy of `software/`, `label_button/`, five `docs/` guides and `docs/station/`, rebuilt from `cbdoo-pipeline` `setup3/integration` (section 10). Since its commit `d3f78e2` (16 Oct) it includes `software/cbdoo-station.spec`, so it can build a Setup too |

```bat
git clone https://github.com/france-cbdoo/cbdoo-pipeline.git
cd cbdoo-pipeline
git checkout setup3/integration
git log -1 --oneline
```

The newest commits on 16 Oct 2026 are `1023f95` (Catherine's link on the Cloudflare tunnel) and
`178a45b` (its `versions.txt` line). Checked with `git ls-remote` on 16 Oct: `france-cbdoo/cbdoo-pipeline`
`setup3/integration` is at `178a45b`, `main` at `4191eb6` ("Add HANDOVER.md for the 2026-10-16 handover",
on top of `94a4bc9`). The org copy also has a branch `handover/uncommitted-2026-10-16` (`5307448`): a
snapshot, on top of `7c66def`, of three files that were never committed in Saad's clone
(`pdf/CBDOO_Bin_Labels_C.pdf`, plus `png/Eyoyo_EY5500_USB_COM.png` and its `_HD` twin, the Eyoyo
EY-5500P setup codes « USB COM » and « Restore Defaults »: see [hardware.md](hardware.md)). It is not a
code branch; do not build from it.

### 3.2 Files that are not in git

| File | Needed for | Where to get it |
|---|---|---|
| `label_button/config.json` | running the station or the label button from source | copy `label_button/config.example.json`, set `spreadsheet_id` to **a copy** of the sheet (File > Make a copy) |
| `label_button/private/service_account.json` | any Google Sheet access | the `_SECRETS` package of `_HANDOVER`, or create a CBDOO-owned service account (steps in `label_button/PLAN.md` "B. Real run on a copy") and share your sheet copy with its address as Editor |
| `label_button/private/woo.json` | website check, Jay's notes, carrier labels (`url`, `key`, `secret`, `etiquettes_token`) | `_SECRETS` package. Optional: without it those features are simply off |
| `label_button/private/config_live.json` | building a production Setup only | `_SECRETS` package. Holds the live sheet ID, `journal_url`, `journal_jeton`, `recap_slack` |

`python label_button\button.py --who` prints the service account's address (the one to share a sheet
with). The real account currently lives in Saad's personal Google Cloud project
(`software/HANDOFF_2026-09-15_bench_golive.md` section 5); moving it to a CBDOO-owned project is an open
handover task.

---

## 4. Install and run the tests

### 4.1 Virtual environment

```bat
cd cbdoo-pipeline\software
py -3.14 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pip install pywin32
```

`.venv/` is gitignored (`.gitignore`). PowerShell may need `Set-ExecutionPolicy -Scope CurrentUser
RemoteSigned` once to run `Activate.ps1`.

### 4.2 Python suites

```bat
rem from software\
python -m pytest tests -q

rem from the repository root
cd ..
python -m pytest label_button -q
```

- `software/tests`: about 565 test functions, reported as 637 passing on 2026-10-16 (`feedback/TRACKER.md`
  T47). `label_button`: 70 functions, reported as 94 passing (T43). No network, printer or camera needed.
- `python -m pytest` must start in `software\` so `import cbdoo` works; there is no `conftest.py` or
  `pytest.ini`. If a shell wrapper strips the current folder from `sys.path` (Saad's PC ran commands
  through a token-saving proxy, `rtk`, that did), set it explicitly: from `software\`, `PYTHONPATH=.`;
  from the repository root, `PYTHONPATH=software python -m pytest software/tests -q` (Git Bash syntax;
  source: Saad's Claude Code notes for this project, not in the repository).
- The suites build their databases in pytest's temporary folders (`tmp_path`, for example the `client`
  fixture of `software/tests/test_api.py`) and fake every process, clock and network call; the watchdog
  tests drive a pretend PC (`software/tests/test_run_station.py` docstring).

### 4.3 Page tests (Node, no npm install)

From the repository root:

```bat
node software\tests\test_poste_page.js
node software\tests\test_poste_maj_page.js
node software\tests\test_controle_page.js
node software\tests\test_etiquettes_page.js
node software\tests\test_etiquettes_reprint_page.js
node software\tests\test_etiquettes_reprise_page.js
node software\tests\test_journal_gs.js
python software\make_a_coller.py --demo
```

The six page tests end with `N/M passed against <page>` (one `FAIL  <test>` line per failure, exit code
1 on any failure); `test_journal_gs.js` prints `journal_colis.gs: ALL PASS`; `make_a_coller.py --demo`
prints `make_a_coller: ALL PASS`. What each one pins: [codebase.md](codebase.md) section 8.

### 4.4 Full check before a Setup

The order Saad used before every Setup (`feedback/TRACKER.md` log entries "N + 94 + page suites pass,
smoke ALL PASS"): both pytest suites, all Node page tests, then after the build the two exe smoke tests
(section 6.2).

---

## 5. Run the station locally

### 5.1 Three ways to start it

| Command (from `software\`) | Ports | Data folder | Use it for |
|---|---|---|---|
| `python -m uvicorn cbdoo.api:app --host 127.0.0.1 --port 8000` | 8000 only, no remote door, no watchdog | `cbdoo.db` and `photos\` in the current folder unless `CBDOO_DB` / `CBDOO_PHOTOS` are set | quick work on pages and routes |
| `desktop\start-expedition.bat` | 8000 on all interfaces | `software\data\` (gitignored) | the bench with its laptop window, as before the installer existed |
| `python run_station.py` | 8000 and 8001, like the exe | `CBDOO_DB` if set, else `cbdoo.db` in the current folder; the keys and `logs\` go beside `CBDOO_DB`, or into `data\` when it is not set (`distant.fichier_cle`, `logs.dossier`) | testing the remote door and the logs |

Set a scratch data folder first, so the database, the photos, the keys and the logs all land in one
place (cmd: `set CBDOO_DB=C:\temp\cbdoo\cbdoo.db` and
`set CBDOO_PHOTOS=C:\temp\cbdoo\photos`; PowerShell: `$env:CBDOO_DB="C:\temp\cbdoo\cbdoo.db"`).
`python run_station.py --app` would use `%LOCALAPPDATA%\CBDOO Station` instead (rule 3 above).

`start-expedition.bat` binds `0.0.0.0`, so Windows Firewall asks once: answer "Private networks" only.
It also has two commented lines for the legacy carrier path (`CBDOO_WOO_URL`, `CBDOO_LABEL_TOKEN`):
leave them commented.

### 5.2 What differs from the installed exe

Running from source, these are off by default so they never grab the developer's machine
(`software/cbdoo/api.py` `lifespan` and `_hote_public`):

- the COM scanner reader (`douchette_port` defaults to `""` from source, `"auto"` in the exe);
- the global F13 pedal hot key (`pedale_globale` defaults to off from source);
- the outside probe of Catherine's link (`lien_public` defaults to `""` from source; the exe defaults to
  the Cloudflare host `LIEN_PUBLIC`).

Set them in your `label_button/config.json` to test them. The station finds that file at
`../label_button/config.json` relative to `software/` (or at `CBDOO_FEUILLE`; `api._config_feuille`).

### 5.3 Pages to open

| URL | What |
|---|---|
| `http://localhost:8000/poste?appareils=1` | the laptop bench window: type a bin code (for example `A11`) and Enter to scan; « Pédale (test) » button takes the photo |
| `http://localhost:8000/poste` | the tablet view (open it in a second window or on a phone on the same network) |
| `http://localhost:8000/etiquettes` | « Étiquettes du jour » |
| `http://localhost:8000/devices` | « Test du poste » (camera choice, test parcel deletion) |
| `http://localhost:8000/controle` | Catherine's page, no key needed on port 8000 |
| `http://127.0.0.1:8001/controle?k=<key>` | the same through the gate, with the key from `cle_distante.txt` beside `CBDOO_DB` (`run_station.py` only) |
| `http://localhost:8000/version` | which build answers |
| `http://localhost:8000/docs` | FastAPI's automatic API explorer |

The bench needs orders: they come from the Google Sheet named in `config.json` (bins in tab "DB - Order /
emplacement"). With no `config.json` the bench shows « feuille non configurée » and stays empty
(`Poste.chargement`). For the camera use any webcam, chosen on `/devices`; the camera works only on
`localhost` (secure context).

### 5.4 Useful command-line tools

| Command (from `software\` unless said) | Effect |
|---|---|
| `python -m cbdoo.zpl printers` | list Windows printer queues |
| `python -m cbdoo.zpl test --to "windows:<queue>"` | print one test label (raw ZPL) |
| `python -m cbdoo.transporteur etat <order> [<order>...]` | carrier label status from the shop plugin, changes nothing (needs `woo.json`) |
| `python -m cbdoo.transporteur pdf <order> --save x.pdf` | download a label already made, never books |
| `python -m cbdoo.transporteur creer <order>` | **books a real paid parcel** if none exists. Do not run it to "try" |
| `python label_button\button.py --who` (repo root) | the robot's address |
| `python label_button\button.py --offline --first-bin A11` (repo root) | replay a downloaded copy of the sheet, no Google |
| `python label_button\compare.py TEAM.xlsx [BUTTON.xlsx]` (repo root) | compare two label files |
| `python -m cbdoo.sim --orders 130 --seed 7 -v` | legacy automated-line simulator |

---

## 6. Build and release a Setup

### 6.1 Step 1: build the exe (PyInstaller)

```bat
cd software
python -m PyInstaller cbdoo-station.spec --noconfirm --clean
```

- Output: `software\dist\cbdoo-station\` = `cbdoo-station.exe` + `_internal\` (one-folder build since
  2026-09-24, because the one-file exe unpacked 249 MB into `%TEMP%` at every start:
  `software/README.md`, `software/cbdoo-station.spec`).
- Duration: about 2.5 minutes on 2026-10-14 (`logs/build_14oct.log`: "Build complete" at 151 s). Older
  notes say 9 minutes for the one-file build.
- **Edit the spec, never regenerate it** from a `pyinstaller` command line (`software/README.md`). What it
  fixes: `pathex=['../label_button']` (bundles `button`), hidden imports for uvicorn, googleapiclient,
  google.oauth2 and pyserial, `EXCLUDES` for heavy optional packages, only `web/*.html` and `web/*.js` as
  data, only the `sheets.v4.json` discovery document (`DOCUMENTS`), `console=False`, `upx=False`, icon
  `desktop/cbdoo.ico`. `software/tests/test_build.py` checks these.
- Stop any `cbdoo-station.exe` started from `dist\` before rebuilding, or the build fails with WinError 5
  (`software/HANDOFF_2026-09-15_bench_golive.md` section 6).
- Check the build is fresh: the date of `dist\cbdoo-station\cbdoo-station.exe` is now, and a string you
  just changed is inside `dist\cbdoo-station\_internal\web\poste.html` (or the page you changed).

### 6.2 Step 2: smoke the built exe

```bat
python tests\e2e_poste_exe.py
python tests\e2e_service_exe.py
```

- `e2e_poste_exe.py` starts the built exe on port 8767 with a scratch data folder, a fake WordPress, a file
  standing in for the printer and a fake journal. It reads the sheet named in `label_button/config.json`,
  which must be **a copy** holding orders in bins A11 and A12 (Saad's copy holds the 34 orders of
  2026-09-15). It forces `lien_public` to `""` so it never probes the production link, points
  `journal_url` at its fake journal, and runs from a scratch config folder with no `private\woo.json`, so
  it only reads the sheet: it never pastes, never books a carrier label, never writes to the real journal.
  It also runs the exe once in `--app` mode with a fake browser. Every line must say `PASS`, last line
  `ALL PASS`.
- `e2e_service_exe.py` checks the watchdog on port 8769: one instance only, a killed server comes back.

### 6.3 Step 3: wrap it in the Setup (Inno Setup)

```bat
python make_station_setup.py --config ..\label_button\private\config_live.json --version-a --transporteur --nom <short-name>
```

- `--config` is the file installed as `label_button\config.json` on the laptop. The script refuses to
  build if `--version-a` does not match `allow_live_sheet`, if `--transporteur` does not match
  `transporteur`, if `credentials` is not `private/service_account.json`, or if
  `dist\cbdoo-station\cbdoo-station.exe` is missing. Production Setups since 2026-10-08 are "version A,
  transporteur" (`software/setups/versions.txt`).
- The Setup bundles the exe folder, that config, `label_button\private\service_account.json` and, if
  present, `woo.json` (`software/cbdoo-station.iss` `[Files]`). **Every Setup therefore contains live
  credentials: never publish one.**
- `--nom` is a short kebab-case name describing the change (`batch-solero`, `lien-cloudflare`).
- Output: `software\CBDOO-Station-Setup.exe` (the one to install) and a copy
  `software\setups\CBDOO-Station-Setup <version> <nom>.exe`; the version is the build time
  `YYYY.MM.DD.HHMM`. Both are gitignored.

What the installer does on the laptop (`software/cbdoo-station.iss`): asks for admin (for the firewall
rule), stops `cbdoo-station.exe` and the station's own Chrome/Edge windows (profile `cbdoo-station`),
deletes the old `{app}\_internal`, installs to `Program Files\CBDOO Station`, creates the icons
« Poste d'expédition », « Étiquettes du jour », « Vérifier les appareils », « Redémarrer le poste » and the
Startup shortcut (`--service`), recreates the firewall rule "CBDOO Station" (TCP 8000, private profile),
starts `--service` and offers to open the bench. It is not code-signed: SmartScreen says "Windows protected
your PC", click "More info" then "Run anyway" (`software/README.md`).

### 6.4 Step 4: log the release

`make_station_setup.py` appends one line to `software/setups/versions.txt`:

```
<version>  <nom padded to 24>  <commit>  <commit subject, 70 chars> (<version A|B>[, transporteur])[ + uncommitted changes][ + not in git: ...]
```

- `+ uncommitted changes` appears when a tracked file under `software/` or `label_button/button.py`
  differs from the commit; `+ not in git: ...` names files the build took that git does not have
  (`hors_git()`). Aim for neither: commit first, then build.
- Commit the new line on its own, with the subject `Setups: <nom> logged` (the convention in `git log`, for
  example `178a45b Setups: lien-cloudflare logged (carries batch-solero)`).
- If a Setup turns out wrong, do not delete its line: add a line starting with `!!` that says why, as for
  the four empty Setups of 2026-10-13.

### 6.5 Step 5: install and verify

Copy `software\CBDOO-Station-Setup.exe` to the bench laptop (Saad used AnyDesk's file transfer:
`feedback/TRACKER.md` T21) and run it over the old version, outside working hours. Then check
`http://127.0.0.1:8000/version` on the laptop (or through Catherine's link from outside, as Saad did on
2026-10-16): `setup` must be the new version and `construit` the build time of step 1. Open pages reload by
themselves when the pages' `build` hash changes. `construit` keeps the build PC's clock time (the bench
showed `2026-10-16 13:11` for Setup `2026.10.16.1312`), so compare it with the version number. Full
procedure and rollback (run the previous Setup from `software\setups\` of the build PC; the 13 Oct
`_HANDOVER` zip only has Setups up to `2026.10.13.1053`): [it-runbook.md](it-runbook.md).

### 6.6 The other deployables

| Piece | When | How |
|---|---|---|
| Apps Script journal | `software/google/journal_colis.gs` changed | `python software\make_a_coller.py --config label_button\private\config_live.json`, paste `label_button\private\journal_colis_A_COLLER.gs` into the Apps Script project, Deploy > Manage deployments > edit > New version (same URL). Check the web app URL answers the new `version`. A deploy runs no code: the first parcel (or running `installer`) rebuilds the tabs (`software/HANDOFF_2026-09-15_bench_golive.md` section 7) |
| WordPress plugin | `software/wordpress/cbdoo-etiquettes-transporteur/` changed | `python software\make_plugin_zip.py`, then wp-admin > Extensions > Ajouter > Téléverser `label_button\private\cbdoo-etiquettes-transporteur.zip` (it contains the token: never share it) |
| Access keys | a link leaked | delete `cle_distante.txt` (Catherine) or `cle_sav.txt` (Jay) beside the database on the laptop, restart the station, send the new link from « Test du poste » card 6. See [remote-access.md](remote-access.md) |

---

## 7. Branch model and commit conventions

- **History.** Development started on `main` (from 2026-09-09). On 12 to 13 Oct, fixes were built on one
  branch per topic (`setup1/net-state`, `setup2/door-8001`, ...) merged into stacked integration branches
  `setup1/integration`, then `setup2/integration`, then `setup3/integration`, each feeding one Setup
  (`git branch -a`, `feedback/TRACKER.md` log of 12 to 13 Oct). `setup3/integration` contains all of them
  and `main` (the `cbdoo-pipeline` `HANDOVER.md`, section 2).
- **Today.** `setup3/integration` is the live code line; production Setups are built from it.
  `main` (`94a4bc9`, 2026-10-08) is stale. Checked on 16 Oct with `git merge-base --is-ancestor`: every
  `setup1/*`, `setup2/*` and `setup3/*` branch and `main` are contained in `setup3/integration`, except
  `setup1/catherine` (1 commit of its own, superseded by `setup1/catherine-fix`). The org copy has
  `main`, 13 `setup1/*`, 14 `setup2/*`, `setup3/integration`, `setup3/polish` and
  `handover/uncommitted-2026-10-16` (section 3.1). Saad's local clone also has 28 `worktree-agent-*` and
  `worktree-wf_*` branches, leftovers of automated worktrees with no commit outside `setup3/integration`;
  they were not pushed to the org. All topic branches can be deleted once `main` is brought up to date.
- **Recommended next step** (not done, a decision for the new owner): bring `main` up to
  `setup3/integration`, then work on short feature branches off `main` and build Setups only from a clean
  `main`. In Saad's clone `main` is an ancestor of `setup3/integration` (87 commits behind on 16 Oct), so
  `git checkout main && git merge --ff-only setup3/integration` works; in the `france-cbdoo` copy `main` has
  one extra commit (the root `HANDOVER.md`), so use a normal merge there.
- **Commit subjects** start with the area and say the behaviour in plain words: `Bench: ...`,
  `Labels: ...`, `Day turn: ...`, `Door 8001: ...`, `Logs: ...`, `Setups: <nom> logged`. Bodies explain
  the incident that caused the change, with the date (see `git log`).
- **Code style.** No formatter configuration is in the repository. Comments explain why, with the date
  and who asked ("Lukas, 2026-10-13"); `ponytail:` marks a deliberate simplification. Team-facing
  strings are French.

---

## 8. Working on specific parts

### 8.1 The pages (`software/web/`)

No build step: edit the HTML and reload. The server sends `Cache-Control: no-cache`. Pages are tested in
Node with a fake DOM (`software/tests/*_page.js`), never in a real browser by the test suite. Keep every
`fetch` path in `api.py`, and for `controle.html` in `distant.pour_controle` (`test_distant.py` checks it).

### 8.2 The label button (`label_button/button.py`)

Runs inside the station and alone. Offline replay of a downloaded sheet copy:
`python label_button\button.py --offline --first-bin A11`. A real run against your copy:
`python label_button\button.py --export --first-bin A11` (`label_button/PLAN.md` "Test today").

### 8.3 The WordPress plugin

`sh software/wordpress/localtest/run.sh` (Git Bash) runs the plugin against a Docker copy of the shop. It
needs `E:\Saad\CBD\local` and writes into `E:\Saad\CBD\_extracted\theme_plugins\plugins\` (paths in the
script); those folders come from the `cbdoo-storefront` project's handover package and contain a copy of
the shop with customer data. Without them, `software/tests/test_transporteur.py` covers the station side
against a fake plugin.

### 8.4 The Apps Script

`node software/tests/test_journal_gs.js` runs it against a fake Sheets. Google itself is only tested by
sending one real parcel after a redeploy.

---

## 9. Pitfalls met during development

| Symptom | Cause | What to do | Source |
|---|---|---|---|
| Server memory climbs by hundreds of MB | a Google API client built per call | one client per process (`button.sheets_api`) | comment above `sheets_api` in `label_button/button.py` |
| The exe fails on the bench with `UnknownApiNameOrVersion` | a new `build()` whose discovery document is not in the spec | add it to `DOCUMENTS` | `software/cbdoo-station.spec` |
| A Setup ships old behaviour | step 1 skipped | rebuild, re-smoke, rebuild the Setup | `software/setups/versions.txt` `!!` line |
| Pages on the laptop and tablet keep the old code after an install | cached pages | fixed: `no-cache` and the `build` reload; if it happens, F5 | `api._pages_jamais_en_cache`, `api._build_pages` |
| `pytest` cannot import `cbdoo` | run from the wrong folder | run from `software\`, or `PYTHONPATH=.` | section 4.2 |
| Google refuses the key | PC clock off by minutes | resync Windows time | `docs/2026-10-06_station_blockers.md` item 8 |
| Sheets "429" during heavy testing | the robot's read quota is shared with the live bench | test on a copy with your own service account | `poste.py` comment on `RELIRE_S` ("~6 Sheets calls a minute of 60") |
| The Apps Script refuses every parcel with « jeton refusé » | the secret replaced everywhere, including the guard | always use `make_a_coller.py` | `software/make_a_coller.py` docstring |
| A label driver prints a picture of the ZPL text | the queue is not used RAW | use `windows:<queue>` targets (RAW), never the driver's own port | `docs/EXPEDITION_SETUP_GUIDE.md` section 4 |

---

## 10. Keeping `cbdoo-station` in step with `cbdoo-pipeline`

### 10.1 What the two repositories are

`cbdoo-station` was split out of `cbdoo-pipeline` on 2026-10-12 with `git-filter-repo` (history kept,
`software/` + `label_button/` + the expedition docs; `cbdoo-station` `README.md`). Since then
**`cbdoo-pipeline` branch `setup3/integration` is where the code changes**, and `cbdoo-station` `main` is
rebuilt from it. History of `cbdoo-station`:

| Commit | Date (UTC) | What |
|---|---|---|
| `535804f` and older | to 2026-10-08 | path-filtered copy of `cbdoo-pipeline` history up to `94a4bc9` |
| `6ee71f8` | 2026-10-12 | root `README.md` and `.gitignore` of the split |
| `ce6a035` | 2026-10-16 08:30 | "Sync with production": one squashed commit equal to `cbdoo-pipeline` `958c2d2` (84 pipeline commits; their detail exists only in `cbdoo-pipeline`, `git log 94a4bc9..958c2d2` there) |
| `af59538` | 2026-10-16 09:54 | root `HANDOVER.md` (org copy only) |
| `d3f78e2` | 2026-10-16 15:31 | "Sync with cbdoo-pipeline setup3/integration 178a45b": adds `1023f95` (Catherine's link on Cloudflare), the `batch-solero` and `lien-cloudflare` lines of `versions.txt`, and `software/cbdoo-station.spec` |

Sources: `_HANDOVER/_docs/cbdoo-station/HANDOVER.md` section 2, the GitHub API commit list of
`france-cbdoo/cbdoo-station` and `_HANDOVER/_tools/daily_org_sync.log`. Checked on 16 Oct: the
`software/` and `label_button/` trees of `cbdoo-station` `d3f78e2` have the same git tree hashes as
`cbdoo-pipeline` `178a45b`, so the code is byte-identical. The five `docs/*.md` guides of
`cbdoo-station` are also identical to `178a45b`'s; the Word guides (`docs/*.docx`) and the
automated-line research exist only in `cbdoo-pipeline`.

**Rule while both exist: change code only in `cbdoo-pipeline` (`setup3/integration`).** The sync below
replaces `software/`, `label_button/` and `docs/station/` of `cbdoo-station` wholesale, so a commit made
directly in `cbdoo-station` under those folders is silently reverted by the next sync. Only the root
files of `cbdoo-station` (`README.md`, `.gitignore`, `HANDOVER.md`, an `AGENTS.md` if one is added) are
its own. Deciding which repository stays the single source of truth is an open handover question
(`_HANDOVER/_docs/cbdoo-station/HANDOVER.md` section 12).

### 10.2 The automatic sync (until Saad leaves)

`E:\Saad\_HANDOVER\_tools\daily_org_sync.py` on Saad's PC, run by the Windows scheduled task
"france-cbdoo daily sync" every day at 20:00 (created on 16 Oct; log in `daily_org_sync.log` beside the
script). It runs only on Saad's PC, because it reads his local clone `E:\Saad\cbdoo-pipeline`, so it
stops when that PC or his access goes away. What it does (script docstring and code):

1. Pushes every local branch whose name starts with `setup` to `france-cbdoo/cbdoo-pipeline`, never with
   force. A branch that diverged on GitHub is logged `REJECTED (diverged, left as is)` and not touched:
   if you commit on the org's `setup3/integration` while it still runs, Saad's later pushes of that branch
   stop. `worktree-*` branches stay local.
2. Rebuilds `france-cbdoo/cbdoo-station` `main` from the org's `setup3/integration`, in a bare clone
   (`_tools\.sync\cbdoo-station.git`) and without a working tree: `software/`, `label_button/` and
   `docs/station/` are replaced by the pipeline's trees; every other `docs/` file that already exists in
   both repositories is refreshed; the rest of the station tree is kept. When the result differs from
   `main`, it commits on top of `main` with the message
   `Sync with cbdoo-pipeline setup3/integration <sha>: station code, label button and docs` and pushes.
   Nothing changed means no commit (`station: already in sync`).

Because it copies git trees (only committed files), nothing gitignored or uncommitted can leak, and
the spec comes along even though `cbdoo-station`'s `.gitignore` lists `software/*.spec` (a tracked file
is never ignored).

### 10.3 Syncing by hand (after Saad leaves)

Option A, reuse the script: copy `daily_org_sync.py` (it is in the `_HANDOVER` folder, not in git), set
`PIPELINE` to your own clone of `cbdoo-pipeline` and run `python -I daily_org_sync.py`. It needs push
rights on both org repositories and `git` on PATH.

Option B, the overlay Saad used for `ce6a035` (from his Claude Code session transcript of 16 Oct;
his note says never to use `git-filter-repo` again for later syncs):

```bash
# Git Bash, in a fresh clone of cbdoo-station
git clone https://github.com/france-cbdoo/cbdoo-station.git && cd cbdoo-station
git rm -r -q --cached software label_button docs/station
rm -rf software label_button docs/station
( cd /path/to/cbdoo-pipeline && git archive <commit> software label_button docs/station \
    docs/2026-10-06_station_blockers.md docs/CONTRAT_NOTE_COMMANDE.md \
    docs/EXPEDITION_OPERATOR_GUIDE_FR.md docs/EXPEDITION_SETUP_GUIDE.md docs/EXPEDITION_TABLE.md ) | tar -x -C .
git add -A software label_button docs
git add -f software/cbdoo-station.spec   # the station's .gitignore would otherwise drop the spec
git status --short                        # expect only software/, label_button/, docs/ paths
git status --short | grep -i "private\|\.xlsx\|\.json\|\.db\|\.exe\|\.zip\|key\|secret\|woo"
git commit -m "Sync with cbdoo-pipeline setup3/integration <commit>: <what changed>"
git push origin main
```

- `<commit>` is the `setup3/integration` commit you want published, normally the one of the installed
  Setup (column 3 of `software/setups/versions.txt`). `git archive` exports only committed files.
- The grep line may only print files that are meant to be in the repository. On the whole tree of
  `178a45b` it matches exactly three: `label_button/config.example.json`, `software/cbdoo/woo.py` and
  `software/tests/test_woo_intake.py` (`git status` lists only changed files, so usually fewer). Stop at
  anything else, above all a path under `private/` or any `.xlsx`, `.db`, `.exe`, `.zip`.
- The original `ce6a035` command archived only `software`, `label_button` and two guides; the list above
  matches what the script mirrors today.
- Afterwards compare the trees: `git rev-parse HEAD:software` in `cbdoo-station` must equal
  `git rev-parse <commit>:software` in `cbdoo-pipeline` (same for `label_button`).

### 10.4 State on 16 Oct 2026 (evening)

Both org repositories carry the code of the installed Setup `2026.10.16.1312 lien-cloudflare`
(`cbdoo-pipeline` `setup3/integration` = `178a45b`, which logs that Setup built from `1023f95`;
`cbdoo-station` `main` = `d3f78e2`). `docs/station/` (this folder) reaches `cbdoo-station` through the
same sync once it is committed on `cbdoo-pipeline` branch **`setup3/integration`**. Two traps while the
sync still runs (`daily_org_sync.py`, `MIRRORED = ["software", "label_button", "docs/station"]`):

- A `docs/station/` committed only to `cbdoo-station` (or only to `cbdoo-pipeline` `main`) is removed
  from `cbdoo-station` by the next 20:00 run, because the sync replaces that folder with the one of the
  org's `setup3/integration` and deletes it when that branch has none.
- A commit made directly on the org's `setup3/integration` makes Saad's local branch fall behind, and
  the script's next push of it is logged `REJECTED (diverged, left as is)`. Commit in Saad's local clone
  `E:\Saad\cbdoo-pipeline` (then the script pushes it), or stop the scheduled task first.
