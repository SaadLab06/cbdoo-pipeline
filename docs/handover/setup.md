# Development setup, from zero (Windows first)

Goal: a machine that can run the tests, run the station from source against a copy of the Google
Sheet, build the exe and the installer, and regenerate the design documents. Commands come from
`software/README.md`, `software/requirements.txt`, `label_button/PLAN.md`,
`docs/EXPEDITION_SETUP_GUIDE.md` and the script headers. None were executed for this handover.
For the station-only developer guide see [../station/development.md](../station/development.md).

## 1. Prerequisites

| Tool | Version | Needed for | Source |
|---|---|---|---|
| Windows 10/11 | Builds were made on Windows 11 | Everything: USB printing (`windows:<queue>`), the installer, `%LOCALAPPDATA%` paths, the F13 hot key are Windows-only | `logs/build_14oct.log` (PyInstaller's own header lines; `logs/` is gitignored, and this log is only in Saad's working copy: the `_HANDOVER` zip of 13 Oct has build logs up to 3 Oct) |
| Git | any | Clone, `make_station_setup.py` calls `git` to log the commit | `software/make_station_setup.py` |
| Python | 3.11 or newer; Saad built with **3.14.0** at `C:\Python314` | Station, tests, generators | `docs/EXPEDITION_SETUP_GUIDE.md` line 76; `logs/build_14oct.log` |
| pip packages | `software/requirements.txt` (FastAPI 0.115+, uvicorn, pydantic 2.7+, pyserial, openpyxl, Pillow, zxing-cpp, pypdfium2, google-api-python-client, google-auth, pytest, httpx, pyinstaller 6.10+) | Station and tests | `software/requirements.txt` |
| pywin32 | any | USB printing, planning print, bundled into the exe at build time | `software/requirements.txt` comment, `software/README.md` |
| PyInstaller | 6.10+ (builds used 6.22.2) | Building `cbdoo-station.exe` | `software/requirements.txt`, `logs/build_14oct.log` |
| Inno Setup 6 | installed at `C:\Program Files (x86)\Inno Setup 6\ISCC.exe` (path hardcoded) | Building the Setup | `software/make_station_setup.py` (`ISCC`) |
| Node.js | version unverified (the page tests use only `assert`, `fs`, `path`, `vm`) | Page tests `software/tests/*.js` | the tests' `require` lines |
| Chrome or Edge | any | The station opens its windows in `--app` mode | `software/run_station.py` (`BROWSERS`) |
| Design extras (optional) | | | |
| `reportlab`, `python-docx`, `PyMuPDF`, `svglib`, `segno`, `numpy` | not pinned | `scripts/*.py` generators | imports in `scripts/` |
| OpenSCAD | CLI; Saad's was `E:/OpenSCAD/openscad.exe` | Rendering the 3D models | `Proposals/revG/HANDOFF.md` |
| npm `playwright` 1.62.0 | `npm install` at the repo root | `blueprint/make_pdfs.mjs`, `Proposals/revG/topdf.cjs`, `scripts/render_summary.mjs` | `package.json`, `package-lock.json` |
| Docker | any | Only `software/wordpress/localtest/` (plugin test against a shop copy) | `software/wordpress/localtest/run.sh` |

## 2. Get the code

```bash
git clone https://github.com/france-cbdoo/cbdoo-pipeline.git
cd cbdoo-pipeline
git checkout setup3/integration
git log --oneline -3
```

The default branch `main` is 87 commits behind; never develop on it
([deploy.md](deploy.md#branches-and-versions)).

## 3. Python environment

```bat
py -3.14 -m venv .venv
.venv\Scripts\activate
cd software
pip install -r requirements.txt
pip install pywin32
cd ..
```

`.venv/` is gitignored. Any Python 3.11+ works for development; use the same version as the last
builds (3.14) on the machine that builds Setups, so the exe does not change under you.

## 4. Run the tests

```bat
cd software
python -m pytest tests -q
cd ..
python -m pytest label_button -q
node software\tests\test_poste_page.js
node software\tests\test_poste_maj_page.js
node software\tests\test_controle_page.js
node software\tests\test_etiquettes_page.js
node software\tests\test_etiquettes_reprint_page.js
node software\tests\test_etiquettes_reprise_page.js
node software\tests\test_journal_gs.js
```

No hardware, no Google, no shop needed: every external is faked. Reported runs (`feedback/TRACKER.md`,
not re-run for this handover): 626 pytest + 94 label-button + 7 page suites for Setup `photos-planning`
(log 2026-10-14 12:40); "627 + 94 pass" for 958c2d2 (row T43); "637 py + all page suites + e2e ALL PASS"
for 1023f95, the code now installed (row T47). The counts are test cases as pytest reports them
(parametrised tests count more than once), so they exceed the 565 + 70 test functions in the files.
If anything fails on a fresh checkout, fix that before changing code.

## 5. Secrets you need for a real run (and where they are)

Nothing secret is in git. For a run against Google you need, from `_SECRETS/CBDOO-LUMECAV-SECRETS.zip`
(same relative paths as the repo) or newly created:

| File | Needed for | Make your own instead |
|---|---|---|
| `label_button/private/service_account.json` | Reading/writing a Google Sheet | Yes, and recommended: steps below |
| `label_button/private/woo.json` | Shop website check, carrier labels | Only with WooCommerce admin on cbdoo.fr; do not use the live token for development |
| `label_button/private/config_live.json` | Building production Setups only | No: it points at the live sheet |

Never copy the live `config_live.json` into `label_button/config.json` on a dev machine.

### Your own Google service account and sheet copy (from `label_button/PLAN.md`, test B)

1. console.cloud.google.com, a CBDOO-owned Google account: create a project, enable **Google Sheets API**.
2. APIs & Services > Credentials > Create credentials > **Service account** (for example `label-button`),
   then Keys > Add key > JSON. Save it as `label_button\private\service_account.json` (create `private`).
3. `python label_button\button.py --who` prints the robot's address.
4. Open "Préparation Commande" > File > **Make a copy** into your Drive. In the copy: Share > the robot's
   address > **Editor** > untick Notify.
5. Copy `label_button\config.example.json` to `label_button\config.json`; set `spreadsheet_id` to the copy's
   ID (between `/d/` and `/edit` in its address). Keep `"allow_live_sheet": false`.
6. Try it without WooCommerce: `python label_button\button.py --export --first-bin A11` uses the sheet copy in
   Downloads as the export (its first tab is a pasted export), so no real order is ticked as exported.
   Output in `label_button\out\`.

Offline, with no Google at all: `python label_button\button.py --offline --first-bin A11` replays a
downloaded copy of the sheet from Downloads.

## 6. Run the station from source

```bat
cd software
desktop\start-expedition.bat
```

It creates `software\data\`, sets `CBDOO_DB=data\cbdoo.db`, `CBDOO_PHOTOS=data\photos`, `CBDOO_PORT=8000`,
starts uvicorn (or a `cbdoo-station.exe` placed next to it) and opens
`http://localhost:8000/poste?appareils=1` in Chrome/Edge `--app` mode with its own profile
(`software/desktop/start-expedition.bat`). Equivalent by hand:

```bat
cd software
set CBDOO_DB=data\cbdoo.db
set CBDOO_PHOTOS=data\photos
uvicorn cbdoo.api:app --host 0.0.0.0 --port 8000
```

Then open:

| URL | What |
|---|---|
| `http://localhost:8000/poste?appareils=1` | Bench window (scanner, pedal F13, cameras) |
| `http://localhost:8000/poste` | Tablet view |
| `http://localhost:8000/etiquettes` | « Étiquettes du jour » |
| `http://localhost:8000/devices` | Install check |
| `http://localhost:8000/version` | Build and health in JSON |

Behaviour that differs from the installed exe (from the code):

- Port 8001 (Catherine's door) is opened by `run_station.py`, not by uvicorn alone. Run
  `python run_station.py` from `software/` to get both ports as the exe does.
- From source, `lien_public` has no default, so the outside link check stays off unless you set it
  (`software/cbdoo/api.py` `_hote_public`: the Cloudflare host is the default only in the frozen exe).
- The global pedal hot key is on by default only in the exe (`software/cbdoo/pedale_globale.py`).
- Reading the scanner on its COM port is also exe-only by default: `douchette_port` defaults to `"auto"`
  in the exe and to `""` (off) from source (`software/cbdoo/api.py`), so from source the scanner works
  only in keyboard mode with the bench window in front, unless you set `douchette_port` in `config.json`.
- The bench reads its orders from the sheet in `label_button/config.json`, or the config named by
  `CBDOO_FEUILLE`.

Printer checks without a real Zebra: `python -m cbdoo.zpl printers` lists Windows queues;
`python -m cbdoo.zpl test --to file:out.zpl` writes a label to a file (`file:` target,
`software/SOFTWARE_PLAN.md` item 10).

## 7. The automated-line software (simulation)

```bat
cd software
python -m cbdoo.sim --orders 130 --seed 7 -v
```

Prints a day's totals and `invariants_ok`. Options: `--orders`, `--reject-rate`, `--misprint-rate`,
`--seed`, `-v` (`software/cbdoo/sim.py`). The line pages `/fill`, `/ship`, `/view`, `/check` are served
by the same uvicorn. Scales are opt-in: `set CBDOO_SCALES=1=COM3:kern,2=COM4:radwag`; capture a real
stream with `python -m cbdoo.scales capture COM3 --seconds 30 --out kern_raw.txt` (`software/README.md`).

## 8. Build the exe and the installer locally

Only after the tests pass. Full procedure and the release rules in [deploy.md](deploy.md).

```bat
cd software
python -m PyInstaller cbdoo-station.spec --noconfirm --clean
python tests\e2e_poste_exe.py
```

`e2e_poste_exe.py` needs `label_button/config.json` pointing at a sheet with orders in bins A11 and A12
(its header). A Setup for your own testing (reads only, no carrier labels):

```bat
python make_station_setup.py --config ..\label_button\config.json --nom test-local
```

That still appends a line to `software/setups/versions.txt`: do not commit a line for a Setup that
never went to the bench (or revert it).

## 9. Design tooling

```bat
cd 3d\engine
python lineparams.py --report
cd ..\block1
python b1params.py
cd ..\..\blueprint
python master.py
cd ..
npm install
node blueprint\make_pdfs.mjs
python scripts\toproom_handbook_pdf.py
```

Each `scripts/*.py` names its output in its docstring (mostly `pdf/`, `svg/`, `png/`, `docs/`, `xlsx/`).
The Node scripts `scripts/render_summary.mjs`, `scripts/iso_b3.mjs` and `scripts/shot_*.cjs` write into
`../html`, `../pdf`, `../png`, `../svg` relative to their own folder (`CLAUDE.md`, "Scripts note").
OpenSCAD renders: `openscad -o out.png --camera x,y,z,rx,ry,rz,dist
--imgsize W,H --projection p --colorscheme Tomorrow -D stage=N <file>.scad` (pattern in
`Proposals/revG/HANDOFF.md`).

## 10. The WordPress plugin test rig (optional)

`software/wordpress/localtest/run.sh` builds a Docker WordPress with the plugin against a copy of the
shop. It expects `E:\Saad\CBD\local` and writes into `E:\Saad\CBD\_extracted\theme_plugins\plugins\`
(lines 3, 10, 28 per the station handover); those folders come from the `cbdoo-storefront` handover zip
and contain a shop dump with customer data. Adjust the paths before using it.

## 11. Editor and agent notes

- Read `CLAUDE.md` (folder rule) and `3d/CLAUDE.md` before creating files.
- `.omc/`, `.claude/settings.local.json`, `.vscode/`, `.idea/` are gitignored.
- Keep `software/` and `label_button/` side by side: the station imports `../label_button/button.py`.
