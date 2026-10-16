# Codebase walkthrough

Folder by folder, then module by module, then conventions, recipes and tests. Line counts are from
the working tree of 2026-10-16 (`setup3/integration` at 178a45b). For the station modules in more
depth (function by function, page by page) read [../station/codebase.md](../station/codebase.md).

The repo has 858 tracked files on `setup3/integration` (`git ls-tree -r --name-only setup3/integration | wc -l`).
By top-level folder: `3d/` 263, `png/` 104, `software/` 99, `Proposals/` 82, `svg/` 78, `scripts/` 48,
`docs/` 46, `pdf/` 41, `blueprint/` 28, `html/` 17, `English/` 15, `images/` 9, `Sources_FR/` 9,
`label_button/` 7, `Deliverables_FR/` 4, `xlsx/` 2, plus 6 root files. Most of what you will edit lives
in `software/`, `label_button/`, `scripts/` and `3d/engine/`.

## 1. Root

| File | Purpose |
|---|---|
| `README.md` | Entry: the idea (pouch = DB row with a QR and a status), layout, how to run the software |
| `CLAUDE.md` | Folder rule: nothing loose at the root, each file type has a folder (`pdf/`, `html/`, `svg/`, `png/`, `scripts/`, `docs/`, `logs/`) |
| `.gitignore` | Keeps secrets, runtime data, build output, Setups, logs and `feedback/` out of git (read it once: it explains each rule) |
| `.gitattributes` | Marks `*.pdf *.png *.jpg *.docx *.xlsx *.zip *.exe` binary so a checkout never rewrites their line endings |
| `package.json`, `package-lock.json` | Only `playwright` 1.62.0, for the PDF and screenshot scripts |
| `AGENTS.md` | Entry point for agents (this handover). A deliberate exception to the `CLAUDE.md` root rule, because agents look for it at the root |

## 2. `software/`: the station and the line service

### 2.1 `software/cbdoo/` modules

"Live" = used by the installed station. "Line" = the automated line's control software (runs in
tests and in the simulator only).

| Module | Lines | Use | What it holds | Called by |
|---|---|---|---|---|
| `api.py` | 3,244 | Live | The FastAPI app: every route (about 95), page serving, the labels round (`POST /etiquettes`), reprints, planning, carrier printing, `/version`, `/lien`, Catherine's link watchdog (`_veiller_lien`), the station's config reader (`_cfg_etiquettes`) | uvicorn via `run_station.py` |
| `poste.py` | 2,195 | Live | The bench: SQLite tables `poste_*`, class `Poste` (`scan`, `coche`, `compter`, `recompter`, `pedale`, `valider`, `ne_part_pas`, `parti_a_la_main`, `corriger`, `fin_journee`, `rouvrir_journee`, `ctrl_*` for Catherine, `etat`, `pas_valides`), `commandes_de_la_feuille()` (orders from the Google Sheet through `label_button/button.py`), the order-note parsing for Jay's lines | `api.py` (`/poste/*`, `/controle/*`) |
| `distant.py` | 225 | Live | Port 8001: `Porte` (key check, cookie), `pour_controle()` (exactly what Catherine's key opens), `pour_sav()` (Jay), `cle()` (key file read or drawn), `adresse_funnel()` (Tailscale host) | `run_station.py`, `api.py` |
| `transporteur.py` | 230 | Live | Carrier labels through the shop plugin: `Boutique.etat`, `Boutique.etiquette`, `imprimer`, `placement` (scale 0.92, rotation 180 by default). CLI `python -m cbdoo.transporteur etat|pdf|creer` | `api.py` |
| `journal.py` | 202 | Live | Parcel journal outbox (`poste_journal`) and sender thread to the Apps Script, retry 30 s up to 5 min | `api.py`, `poste.py` |
| `recap.py` | 159 | Live | 18:00 Slack recap, `controle_avant()` cut-off (14:00 default, `recap_reglages.json`) | `api.py` |
| `planning.py` | 225 | Live | A4 picking planning per poste, printed by GDI to "Imprimante Logistique" | `api.py` |
| `logs.py` | 268 | Live | One dated log a day, key masking, probe and reset noise filters, `evenement()` JSON lines, export archiving | `run_station.py`, `api.py` |
| `zpl.py` | 595 | Both | Label rendering: doypack sticker drawn with Pillow and the team's fonts (`image_sachet`, `build_etiquettes_sachets`), bin labels, carrier placeholder, printing to `tcp://`, `windows:<queue>` (RAW, pywin32) or `file:`. CLI `python -m cbdoo.zpl printers|test` | `api.py`, `service.py` |
| `douchette.py` | 110 | Live | Scanner in USB COM mode (pyserial), port from `douchette_port` or auto | `api.py` |
| `pedale_globale.py` | 109 | Live | F13 as a Windows global hot key, told to the bench window | `api.py` |
| `qrcam.py` | 46 | Live | zxing-cpp reading of doypack QRs (`<order>-<bag>/<total>`) in a camera frame | `api.py` |
| `domain.py` | 444 | Line (+ bin codes) | Pure rules: formats, `TARE_STATS`, `Tolerance`, verdicts, `Status` and `TRANSITIONS`, QR format `CB...`, print queue, `allocate_bins`, `bin_id` (shelf codes A01 to A48) | `service.py`, `db.py`, `sim.py` |
| `db.py` | 290 | Line | SQLite schema (`orders`, `order_lines`, `pouches`, `bins`, `events`, `checks`), WAL, append-only event log, `order_progress` | `service.py` |
| `service.py` | 923 | Line (+ printer setting) | `LineService`: one method per station (`import_order`, `compose_session`, `print_queue`, `verify_print`, `record_tare`, `confirm_fill`, `double_check`, `seal`, `sort`, `open_bin`, `can_ship`, `complete_order`, `record_check`), and `set_printer`/`test_printer` used by `/devices` | `api.py`, `sim.py` |
| `scales.py` | 290 | Line | Serial parsers (KERN, Radwag, G&G, generic), `StableLatch`, `ScaleBridge` thread, `FakeScale`; `python -m cbdoo.scales capture COM3 --seconds 30` | `service.py` `attach_scales()`, called by `api.py` at start-up only when `CBDOO_SCALES` is set |
| `gantry.py` | 109 | Line | Bin to G-code, FluidNC telnet client, `FakeGantry` | `service.py`, `sim.py` |
| `woo.py` | 273 | Line | WooCommerce order poller (`pa_quantite` size, variety from the line name) | `api.py` (`/intake`), only when `CBDOO_WOO_*` are set |
| `sim.py` | 266 | Line | A simulated production day with invariant checks: `python -m cbdoo.sim --orders N --reject-rate R --misprint-rate M --seed S -v` | CLI, tests |
| `carrier.py` | 159 | Old | First carrier path (read the label the shop already made, via `cbdoo-label-endpoint.php`); superseded by `transporteur.py` | Wired into `LineService` by `api.py` (`carrier.from_env()`), reached only by the old `/ship` bin scan |

### 2.2 `software/web/` pages

Plain HTML with inline JS, no framework, no build. Served by `api.py`.

| Page | Route | For | Notes |
|---|---|---|---|
| `poste.html` (1,395 lines) | `/poste` | Bench: tablet (touch) and laptop (`?appareils=1`: scanner, pedal, cameras) | WebSocket `/ws` + `/poste/etat`, polls `/version` to reload after a Setup |
| `etiquettes.html` (2,223) | `/etiquettes` | « Étiquettes du jour »: 5 guided steps, reprints, past exports, carrier labels | Links the product base sheet |
| `controle.html` (623) | `/controle` (port 8001) | Catherine | Works on a phone since 2026-10-07 |
| `sav.html` (115) | `/sav` (port 8001) | Jay | He types the last order he checked |
| `devices.html` (481) | `/devices` | Install check "Test du poste" | Card 6 shows Catherine's link and what the outside check saw |
| `camera.html` (151) | `/camera` | Camera framing check | |
| `zoom.js` | `/zoom.js` | Photo zoom used by the pages | |
| `fill.html`, `ship.html`, `view.html`, `check.html` | `/fill`, `/ship`, `/view`, `/check` | Line and first-version bench pages | Not used by the bench since 2026-09-15 (`software/SOFTWARE_PLAN.md` section 9) |

### 2.3 Entry point, build and installer

| File | Purpose |
|---|---|
| `run_station.py` (539) | Entry point frozen into `cbdoo-station.exe`. Modes: no flag (serve), `--app [/page]` (open the window, waiting for the watchdog's server), `--service` (watchdog: keeps a server alive, restarts it when it stops answering, keeps port 8001 open in its own thread), `--redemarrer` (stop only the server on the port). Sets `CBDOO_DB`/`CBDOO_PHOTOS` under `%LOCALAPPDATA%\CBDOO Station` |
| `cbdoo-station.spec` | PyInstaller spec, the source of truth for the exe: one folder, `../label_button` on the path, hidden imports, only `web/*.html` and `web/*.js`, only the Sheets v4 discovery document, `console=False`. Edit it, never regenerate it |
| `cbdoo-station.iss` | Inno Setup 6 script: installs `dist\cbdoo-station\*`, the chosen `config.json`, `service_account.json` and (if present) `woo.json`; desktop and Start-menu icons; Startup shortcut `--service`; firewall rule TCP 8000 private networks; stops the running station and its browser windows first |
| `make_station_setup.py` | Runs ISCC, checks flags against the config, archives the Setup in `setups/` and appends `setups/versions.txt` (commit, "+ uncommitted changes", "+ not in git: ...") |
| `setups/versions.txt` | Every Setup built since 2026-10-04, newest last |
| `make_plugin_zip.py` | Builds the WordPress plugin zip with the token into `label_button/private/` |
| `make_a_coller.py` | Writes the paste-ready Apps Script with the real `journal_jeton` into `label_button/private/` |
| `sonde_poste.ps1` | Read-only health probe for the laptop (one sample a minute for 30 minutes, CSV in `%TEMP%`) |
| `requirements.txt` | Runtime and dev dependencies, each with the reason it is there |
| `desktop/start-expedition.bat`, `check-devices.bat`, `cbdoo.ico` | Dev launchers (the bench uses the installer's icons) |

### 2.4 Other folders in `software/`

| Folder | Content |
|---|---|
| `tests/` | 28 pytest files (about 565 test functions), 7 Node page tests (`*.js`, run with plain `node`), 3 end-to-end scripts run by hand and not collected by pytest (`e2e_poste_exe.py`, `e2e_service_exe.py`, `e2e_carrier_label.py`) |
| `wordpress/cbdoo-etiquettes-transporteur/` | The shop plugin: `cbdoo-etiquettes-transporteur.php` (loader: does nothing unless `POST action=cbdoo_label`), `etiquettes.php` (creates or returns the carrier label through the shop's own Chronopost, Colissimo `lpc_`, GLS plugins; token placeholder `__CBDOO_TOKEN__`) |
| `wordpress/localtest/` | Docker WordPress rig to test the plugin against a copy of the shop (`run.sh`, `Dockerfile`, `setup.php`, `check.php`, `gls_die.php`, `nocarrier.yml`); needs the shop mirror from the `cbdoo-storefront` handover |
| `google/journal_colis.gs` | Apps Script of the parcel journal (`installer`, `doGet`, `doPost`, tabs per carrier, `VERSION`) |
| `firmware/station17/station17.ino` | ESP32 cycle controller for the line's double check; every constant in a `CALIBRATE` block; never ran on hardware |
| `HANDOFF_2026-09-15_bench_golive.md`, `HANDOFF_2026-09-18_controle.md`, `HANDOFF_2026-09-20_controle_distant.md`, `TODO_2026-09-24_table_test.md` | Dated session notes (the 09-18 and 09-20 ones are in French) |
| Not in git | `data/`, `History/` (copies from the laptop), `dist/`, `build/`, `setups/*.exe`, `sheets/`, exports |

## 3. `label_button/`

| File | Purpose |
|---|---|
| `button.py` (1,654) | Reads and writes CBDOO's sheet: pastes the WooCommerce export into tab "Commande du jour - export commande -", sets "Paramètre - 1er bac à définir", reads "Report - Liste etiquettes", the KDO tab, "ContenuBox - pour étiquettes", "DB - Order / emplacement" (names in `TABS`), applies Jay's lines (`apply_sav`), writes `EXPORT ETIQUETTE.xlsx` and `journal.csv`. CLI: `python label_button/button.py --export <export>.xlsx`, `--offline <sheet>.xlsx --first-bin A11`, `--who`, `--listing`, `--config`, `--out` |
| `compare.py` | Compares the team's label file with the button's (`python label_button/compare.py <team.xlsx> [<button.xlsx>]`) |
| `test_button.py`, `test_compare.py` | 70 test functions |
| `config.example.json` | Template of `config.json` (sheet ID placeholder, `allow_live_sheet: false`) |
| `PLAN.md`, `HANDOFF_2026-09-15.md` | How the button works, safety rules, the sheet as read, decisions not to reopen |
| Not in git | `config.json`, `private/` (keys, live config, plugin zip, paste-ready script), `out/` |

The station imports `button.py` from `../label_button` (`cbdoo-station.spec` `pathex`), so
`software/` and `label_button/` must stay side by side.

## 4. `docs/`

| Group | Files |
|---|---|
| Station | `EXPEDITION_SETUP_GUIDE.md` (partly stale), `EXPEDITION_OPERATOR_GUIDE_FR.md`, `EXPEDITION_TABLE.md` (Zone E spec), `CONTRAT_NOTE_COMMANDE.md`, `2026-10-06_station_blockers.md`, Word: `CBDOO_Expedition_Setup_Guide.docx`, `CBDOO_Expedition_Table.docx`, `Button Guide.docx`, `CBDOO_Etiquettes_Test_Equipe.docx`, `Export2_process_a_confirmer.docx` |
| Line: gantry and suppliers | `GANTRY_BUY_AND_SETUP.md` (superseded except FluidNC notes), `GANTRY_EU_SUPPLIERS.md`, `SUPPLIERS_CONTACTED.md`, `Suppliers_Gantry_RFQ.xlsx`, `VENDOR_ENQUIRY_print_apply.md` |
| Line: Top Room | `TOPROOM_CONTROL_AND_SOFTWARE.md`, `TOPROOM_PRODUCT_LIST.md`, `TOPROOM_TO_GET_LIST.md`, `TR123_REVIEW_2026-08-18.md`, `plans/2026-08-14-topstage-buffer-layout-design.md`, `plans/2026-08-15-topstage-CLOSEOUT.md`, `Top Room 3D split.docx`, `Top Room 3D seal first.docx`, `Top Room buy list.docx`, `CBDOO_Access_Fix.docx` (physical access in the Top Room) |
| Line: blocks | `HANDOFF_2026-08-08_final_bin.md`, `B3_buy_list_RESERVED.md`, `b3.docx`, `b3arm v3` to `v10 final` (`.docx` + `.pdf`), `block 2.docx`, `block2 FINAL.docx` |
| This handover | `handover/` (these docs), `station/` (station docs) |

## 5. `3d/` (OpenSCAD line model)

Rules in `3d/CLAUDE.md`. Layout:

| Folder | Content |
|---|---|
| `engine/` | `params.json` (human decisions, rev G, the building and its obstacle), `lineparams.py` (loader, 12 layout checks, writes `params.scad`, `--report` prints layout and BOM), `params.scad` (generated), `cbdoo_lib.scad` (shared modules), `params_revF_frozen.scad` (only for the rev F "before" picture) |
| `blocks/` | Current block models: `block1_labelling_v6.scad`, `block2_filling_v4.scad`, `block3_doublecheck_sealing_v4.scad`, `block4_sorting_shipping_v4.scad` and `_v5.scad` (rev G, canonical per `params.json` `canonical_sources`) |
| `line/` | Full-line assemblies `cbdoo_full_line_v4.scad`, `cbdoo_full_line_v5.scad` (rev G with the toilet), `revF_clash.scad` |
| `explainers/` | Stand-alone diagrams: buffer zone, omni bin table, final-bin options, Top Room gantry, seal-first, split, showcase, access |
| `block1/` to `block4/` | Blueprint packages: `params.json`, `bNparams.py` (validator), `drawing.py` (GA sheet SVG), `guide.py` (Blueprint HTML), `render_steps.py` (stage renders), `shot.mjs`; block 1 also `detail.py` (B1-200 detail set) and `visual.py` (B1-300 client guide) |
| `sample/` | The CV-100 reference template the pattern was copied from; read-only |
| `_archive/` | Superseded versions; never delete without asking |

## 6. `blueprint/`

`master.py` builds `CBDOO_Line_Master.html` from `3d/engine/params.json` and each block's params;
`make_pdfs.mjs` prints the five HTML files to `blueprint/pdf/` with Playwright; `changes.json` holds
the rev E to rev F change list; `DECISIONS.md` is the decision log D1 to D12 and J1 to J6;
`CBDOO_Hardware_Schema*.excalidraw` and PNGs are hand-drawn schemas; `verify.mjs` and `verify/` are
page checks of the PDFs.

## 7. `scripts/`

Each script's docstring names its output and how to run it. Groups:

| Group | Scripts | Outputs |
|---|---|---|
| Station documents | `expedition_setup_docx.py`, `expedition_doc.py`, `expedition_station_pdf.py`, `expedition_screens.py`, `expedition_swimlane_xlsx.py`, `expedition_pc_vs_tablet.py`, `expedition_layout.py`, `label_button_guide_docx.py`, `label_button_team_test_docx.py`, `label_export_button_xlsx.py`, `lukas_button_picture.py`, `export2_examples.py`, `export2_process_doc.py`, `doypack_qr_preview.py` | `docs/*.docx`, `pdf/`, `png/`, `xlsx/`, `html/CBDOO_Expedition_Screens.html` |
| Station tools | `bin_labels_pdf.py` (bin QR labels per shelf unit, `python scripts/bin_labels_pdf.py A B C`), `check_sheet_readonly.py` (proves the robot is read-only on a sheet) | `pdf/CBDOO_Bin_Labels_<units>.pdf` |
| Top Room | `toproom_*.py`, `tr6_drawings_pdf.py`, `tr6d_gantry_elevation.py`, `tr6e_topview.py`, `tr7_room_sketch.py`, `room_4x8_layout.py`, `bag_mouth_path.py`, `access_fix_doc.py`, `render_tr2_diagram.py`, `update_tr_docx.py`, `update_tr3_docx_r2.py` | `pdf/CBDOO_TopRoom_*`, `pdf/CBDOO_TR_*`, `pdf/TR-*`, `svg/`, `png/`, `docs/Top Room*.docx` |
| Gantry and layout options | `gantry_supplier_drawing.py`, `gantry_supplier_pdf.py`, `option_d_behind_bins.py`, `table_position_options.py`, `where_is_the_table.py`, `flip_physics.py` | `pdf/CBDOO_Gantry_For_Supplier.pdf`, `svg/`, `png/` |
| Node | `render_summary.mjs`, `iso_b3.mjs`, `shot_bp12.cjs`, `shot_wiring.cjs`, `shot_wiring_parts.cjs` | PDFs and screenshots; the `shot_*.cjs` files point at Saad's old scratchpad paths |
| Feedback | `wa_watch.py` | Appends `feedback/messages.log` from Saad's personal WhatsApp bridge; useless without it |

Python packages they need that are **not** in `software/requirements.txt`: `reportlab`, `python-docx`
(`docx`), `PyMuPDF` (`fitz`), `svglib`, `segno`, `numpy` (imports counted across `scripts/*.py`).

## 8. Client documents and outputs

| Folder | Content |
|---|---|
| `Proposals/` | `proposale-finallv2.html`, `v3` (`.html`, `.pdf`), `v4` (`.html`, `.pdf`, `.docx`; v4 is the Rev D proposal), `revG/` (Rev G proposal, web version, `HANDOFF.md`, `topdf.cjs`, `inline.py`, `shoot_web.mjs`), `warehouse_options/` (layout options for the toilet, `MESSAGE_TO_LUKAS.md`), `img/` hardware photos used in the proposals (Zebra, scales, scanner, pedal, sealer, gantry parts), `_archive/`, `_qa/` |
| `English/` | Process (as-is) and process table, pipeline schema, schemas by step, hardware BOM, call log and addendum of 22 July, status of 8 August, setup guide (docx) |
| `Deliverables_FR/` | French versions of the schema, BOM, summary; `b3 vers bac final FR.docx` |
| `Sources_FR/` | The client's own documents: process PDF and DOCX, process table XLSX, step schemas PDF, a reconstitution in Markdown |
| `html/` | Lukas's mockups (`poste-expedition-lot1-6.html`, `table-expedition-lumecav-v12.html`, `table-export-etiquettes-lumecav-v1.html`, `D-expedition-pipeline-v13.html`, `C-export-pipeline-v2.html`) and block guides |
| `pdf/`, `svg/`, `png/` | Generated outputs; bin labels `pdf/CBDOO_Bin_Labels_*.pdf` |
| `xlsx/` | `CBDOO_Expedition_Process.xlsx`, `CBDOO_Label_Export_Button.xlsx` |
| `images/` | Nine hardware component photos (sorting trays, DS3225 servo, ESP32-S3, KERN board, Logitech C920s, NEMA17, transport belt, bellows cup, Samsung tablet); which document uses them: unverified |

## 9. Conventions

- **Code comments explain why, with a date and often a name**: `(Lukas, 2026-10-13)`, `(verdict #10,
  2026-10-13)`. When a rule looks strange, its comment usually names the incident that created it.
  Keep doing this.
- **UI strings are French** and quoted exactly in tests and docs. Identifiers mix French and English
  (`poste`, `valider`, `douchette`, `transporteur` alongside `LineService`, `can_ship`).
- **Commit messages**: `Area: what changed, in plain words`, area being `Bench`, `Labels`, `Setups`,
  `Door 8001`, `Logs`, `Build`, `Day turn`, `Planning`, `Scanner`, `Catherine's page`. Each Setup build is
  followed by a `Setups: <name> logged` commit. Tracker IDs appear in brackets (`(T47)`).
- **Branches** (October): one branch per fix (`setupN/<topic>`), merged into `setupN/integration`, the
  next integration branch built on top of the previous one. See [deploy.md](deploy.md#branches-and-versions).
- **Guessed constants are marked** `CALIBRATE` or `NOT FINAL` (`software/README.md`).
- **The station never blocks on the network**: journal, recap, sheet reads and carrier calls are
  outboxes or threads with retries; a laptop without internet is a known state (commit 15eca10).
- **No em dashes** in documents, and engineering drawings in monochrome with one accent colour
  (`docs/HANDOFF_2026-08-08_final_bin.md`, "Working rules").
- **Delivered `.docx` are edited by Saad in place**: generators write a new version number rather than
  overwrite (same source).

## 10. Recipes

### Change something the packer sees on the bench

1. Find the text in `software/web/poste.html` (layout, buttons) or `software/cbdoo/poste.py` (messages
   built by the server, `Poste.etat`).
2. Change it; keep the French wording exact if a test asserts it.
3. Update `software/tests/test_poste.py` and `software/tests/test_poste_page.js`.
4. Run `python -m pytest software/tests -q` and `node software/tests/test_poste_page.js`.
5. Build and ship a Setup ([deploy.md](deploy.md)).

### Add a setting read from `config.json`

1. Read it where needed with a default, the way the others are: `_cfg_etiquettes().get("<key>", <default>)`
   in `software/cbdoo/api.py`, or the module's own reader (`journal_depuis_config`, `controle_avant`).
2. Add it to `label_button/private/config_live.json` on the build machine (the installer overwrites
   `config.json` on the laptop at every Setup, so a value typed by hand on the laptop is lost).
3. Document it in [configuration.md](configuration.md) and [../station/configuration.md](../station/configuration.md).
4. Rebuild the Setup. If the key is used by a flag check (`allow_live_sheet`, `transporteur`), pass the
   matching `make_station_setup.py` flag.

### Add a route Catherine or Jay must reach

1. Add the route in `software/cbdoo/api.py`.
2. Allow it in `software/cbdoo/distant.py`: `pour_controle()` (her key) or `pour_sav()` (his). Anything
   not listed is refused on port 8001.
3. Add a case to `software/tests/test_distant.py` and `test_controle.py`.

### Change the doypack sticker

1. Edit `software/cbdoo/zpl.py` (`image_sachet`, `build_etiquettes_sachets`).
2. Preview without printing: `python scripts/doypack_qr_preview.py` writes `png/Doypack_Label_Preview.png`.
3. Print one test label from `/etiquettes` on the real Zebra before shipping.

### Move a carrier label on the paper

No code: config keys `transporteur_echelle`, `transporteur_rotation`, `transporteur_decalage_mm`,
`transporteur_imprimante`, or the size and left/right settings on the « Étiquettes du jour » page
(saved in `transporteur_reglages.json`; the page wins) (`software/cbdoo/transporteur.py` docstring).

### Change how the order note is read

1. Read `docs/CONTRAT_NOTE_COMMANDE.md` first; announce the change to Michal, Karol and Lukas.
2. Parsing lives in `label_button/button.py` (`apply_sav`) and `software/cbdoo/poste.py` (`_note`,
   `_changements`, `_prendre_note`).
3. Tests: `label_button/test_button.py`, `software/tests/test_poste_note.py`, `test_poste.py`.

### Use a new Google API

Add its discovery document to `DOCUMENTS` in `software/cbdoo-station.spec`, or the exe fails on the
bench with `UnknownApiNameOrVersion` (`software/tests/test_build.py` checks the spec).

### Print bin labels for a new shelf unit

`python scripts/bin_labels_pdf.py D` writes `pdf/CBDOO_Bin_Labels_D.pdf` (two 87 x 70 mm labels per
98 x 150 mm roll label), printed through the Zebra's Windows driver at 9.8 x 15 cm, actual size.

### Change the line design

Follow `3d/CLAUDE.md`: copy `blocks/blockN_xxx_vK.scad` to `_v(K+1)`, point
`line/cbdoo_full_line_vM.scad` and `engine/params.json` `canonical_sources` at it, move the old file
to `_archive/`, then `cd 3d/engine && python lineparams.py --report`.

### Regenerate a design PDF

Run the script that writes it (its docstring says so), for example
`python scripts/toproom_handbook_pdf.py`. `docs/TR123_REVIEW_2026-08-18.md` notes that the Top Room
PDFs were not rebuilt after the last source fixes.

## 11. Tests

| Suite | Command (repo root unless said) | What it covers |
|---|---|---|
| Station + line, Python | `cd software && python -m pytest tests -q` | 28 files: bench (`test_poste*.py`), Catherine (`test_controle.py`, `test_distant.py`, `test_lien_catherine.py`), labels (`test_tournee.py`, `test_etiquettes_concurrence.py`), carrier (`test_transporteur.py`), journal, recap, planning, logs, day turn (`test_jour_suivant.py`), no-internet (`test_sans_internet.py`), Tailscale health, build spec, the line (`test_domain.py`, `test_flow.py`, `test_hardware_adapters.py`, `test_woo_intake.py`, `test_api.py`) |
| Label button | `python -m pytest label_button -q` | `button.py`, `compare.py` |
| Pages | `node software/tests/<file>.js` (7 files) | Each page's script in a Node `vm` against a fake DOM; `test_journal_gs.js` runs the Apps Script against a fake Sheets |
| Built exe | `python software/tests/e2e_poste_exe.py` (after PyInstaller) | Real HTTP against `dist\cbdoo-station\cbdoo-station.exe`, fake WordPress, file printer; needs `label_button/config.json` pointing at a sheet copy with orders in bins A11 and A12 |
| Watchdog exe | `python software/tests/e2e_service_exe.py` | `--service` mode |
| Old carrier path | `cd software && python tests/e2e_carrier_label.py` | By hand only: stands a fake WordPress (the old `cbdoo-label-endpoint.php` shape), binds port 23 for a gantry stub and spawns uvicorn; covers `carrier.py`, not the current plugin path |

Reported results (`feedback/TRACKER.md`, not re-run for this handover): 626 pytest + 94 label-button +
7 page suites passing for Setup `photos-planning` (log 2026-10-14 12:40); "637 py + all page suites + e2e
ALL PASS" for 1023f95, Setup `lien-cloudflare`, the code installed since 2026-10-16 15:32 (row T47).
