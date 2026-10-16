# Codebase walkthrough

A file-by-file map of the station code, the full HTTP API, what every test covers, and step-by-step
recipes for the changes people usually ask for. Read [architecture.md](architecture.md) first for the
big picture; [development.md](development.md) explains how to run, test, build and release.

All paths are relative to the repository root. Line numbers are those of `cbdoo-pipeline` branch
`setup3/integration` at `178a45b` (16 Oct 2026); they drift, so search for the function name.
The `cbdoo-station` repository holds the same `software/` and `label_button/` trees (byte-identical to
`178a45b` since its sync commit `d3f78e2` of 16 Oct, spec included) and five of the `docs/` guides plus this
folder: see [development.md](development.md) section 10.

Quick links (present in both repositories): [run_station.py](../../software/run_station.py),
[api.py](../../software/cbdoo/api.py), [poste.py](../../software/cbdoo/poste.py),
[distant.py](../../software/cbdoo/distant.py), [journal.py](../../software/cbdoo/journal.py),
[transporteur.py](../../software/cbdoo/transporteur.py), [zpl.py](../../software/cbdoo/zpl.py),
[button.py](../../label_button/button.py), [poste.html](../../software/web/poste.html),
[etiquettes.html](../../software/web/etiquettes.html), [controle.html](../../software/web/controle.html),
[cbdoo-station.iss](../../software/cbdoo-station.iss), [make_station_setup.py](../../software/make_station_setup.py),
[versions.txt](../../software/setups/versions.txt), [journal_colis.gs](../../software/google/journal_colis.gs),
[the WordPress plugin](../../software/wordpress/cbdoo-etiquettes-transporteur/etiquettes.php),
[requirements.txt](../../software/requirements.txt), [tests](../../software/tests/).

Language note: code comments and docstrings are in English, every string the team sees is in
French, and many identifiers are French (`poste` = bench, `bac` = bin, `colis` = parcel,
`commande` = order, `étiquette` = label, `douchette` = scanner, `pédale` = pedal, `contrôle` = check,
`tournée` = label round, `journal` = parcel log, `lien` = link, `clé` = key, `veille` = watchdog).

---

## 1. Repository layout (station part)

```
software/
  run_station.py              entry point of cbdoo-station.exe (--app, --service, --redemarrer)
  cbdoo/                      the Python package (FastAPI app and everything behind it)
  web/                        the pages, plain HTML/JS, no build step
  tests/                      pytest suites, Node page tests, exe smoke scripts
  cbdoo-station.spec          PyInstaller spec (edit it, never regenerate it: development.md section 6.1)
  cbdoo-station.iss           Inno Setup script of CBDOO-Station-Setup.exe
  make_station_setup.py       builds the Setup around dist/cbdoo-station/, logs it in setups/versions.txt
  make_plugin_zip.py          builds the WordPress plugin zip with the shared token
  make_a_coller.py            writes the paste-ready Apps Script with the real journal secret
  setups/versions.txt         one line per Setup ever built (the .exe files are gitignored)
  google/journal_colis.gs     Apps Script of the parcel journal (secret placeholder __JETON__)
  wordpress/cbdoo-etiquettes-transporteur/   the shop plugin (token placeholder __CBDOO_TOKEN__)
  wordpress/localtest/        Docker rig to test the plugin on a local copy of the shop
  desktop/                    cbdoo.ico, start-expedition.bat and check-devices.bat (dev launchers)
  sonde_poste.ps1             read-only health probe to paste on the bench laptop
  firmware/station17/         ESP32 sketch of the automated line (never deployed)
  requirements.txt            Python dependencies
  README.md, SOFTWARE_PLAN.md, HANDOFF_*.md, TODO_2026-09-24_table_test.md   older notes, see section 7
label_button/
  button.py                   reads and writes the Google Sheet, builds the label list (imported by the station)
  compare.py                  compares the team's EXPORT ETIQUETTE with the button's
  test_button.py, test_compare.py
  config.example.json         template of config.json
  PLAN.md, HANDOFF_2026-09-15.md
  config.json, private/, out/ gitignored: live config, keys, test output
docs/
  EXPEDITION_SETUP_GUIDE.md, EXPEDITION_OPERATOR_GUIDE_FR.md, EXPEDITION_TABLE.md,
  CONTRAT_NOTE_COMMANDE.md, 2026-10-06_station_blockers.md, station/ (this folder)
  (cbdoo-pipeline only: the Word versions of the guides, *.docx, and the automated-line research)
```

`software/` and `label_button/` must stay side by side: the station imports `button` from
`../label_button` (`software/cbdoo/poste.py` top, `pathex=['../label_button']` in the spec).

Gitignored but present on a working machine: `software/build/`, `software/dist/`,
`software/setups/*.exe`, `software/CBDOO-Station-Setup.exe`, `software/data/` (dev database),
`label_button/config.json`, `label_button/private/`, `label_button/out/`, `feedback/`, `logs/`
(`.gitignore`). The secrets and real data are in the offline `_HANDOVER` package, never in git.

---

## 2. `software/run_station.py`

The exe entry point (539 lines). Modes, from its docstring:

| Command | Who runs it | What it does |
|---|---|---|
| `cbdoo-station.exe` | the watchdog, `start-expedition.bat`, smoke tests | serve only (8000 + 8001) |
| `--app [/page]` | desktop icons | data in `%LOCALAPPDATA%\CBDOO Station`; open a Chrome/Edge app window on `/poste?appareils=1` (or the page given); serve only if no watchdog runs |
| `--service` | Startup folder shortcut | the watchdog `veiller()`: one per log-on (mutex), starts the server as a child, probes it, restarts it |
| `--redemarrer` | « Redémarrer le poste » icon | stops only the `cbdoo-station.exe` holding port 8000 (after an OK/Cancel box), lets the watchdog restart it |

Main pieces: `open_window` (browser flags, own profile), `porte_distante` + `garder_ouverte` (port 8001
thread with retry), `Veille` (probe `/poste/etat`, `RATES=3`, `PANNE_S=60`, `PAUSE_MAX=600`; kills only
`cbdoo-station.exe` found through `netstat -ano` + `tasklist`), `attendre_veille` (waits up to 30 s after
boot for the watchdog's mutex), `redemarrer`, `main` (sets `CBDOO_DB` / `CBDOO_PHOTOS` for the app modes,
routes stdout to the day's log via `logs.FichierDuJour`). Tested by `software/tests/test_run_station.py`
(45 tests, everything faked) and `software/tests/e2e_service_exe.py` (the real exe).

---

## 3. The `software/cbdoo/` package

Live modules first, then the automated-line modules kept for history.

### 3.1 `api.py` (3,244 lines): the FastAPI app

Everything HTTP and every background helper of the bench. Sections, in file order:

| Lines (approx.) | Section | Key names |
|---|---|---|
| 1-205 | app setup: `WEB` (pages folder, `sys._MEIPASS` when frozen), `lifespan` (starts health, internet, Tailscale and link threads, scales if `CBDOO_SCALES`, the COM scanner, the global pedal, the Woo poller, `carrier.from_env()`), middleware `_pages_jamais_en_cache`, `line = LineService(...)`, `_fanout` (push to every WebSocket on its own loop), `_appui_pedale`, `StationError` to HTTP 409 | `app`, `line`, `_sockets`, `_bancs` |
| 209-270 | Pydantic payload models | `PosteScanIn`, `ColisIn`, `RaisonIn`, `VerdictIn`... |
| 275-616 | automated-line routes and shared utilities: `/photos/{name}` (bench photos cached for a year when the name matches `_PHOTO_POSTE`), `/printer*`, `/net`, `/lien` (builds Catherine's and Jay's links), `/ws` (ping/pong, `banc` registration), legacy pages | `photo_file`, `lien`, `ws` |
| 618-882 | the bench: `_config_feuille` (where `config.json` is: next to the exe, or `../label_button/config.json` from source, or `CBDOO_FEUILLE`), `_poste()` (lazy builder of `Poste` and its threads: sheet reader, notes reader, journal, recap), every `/poste/*` route | `_poste`, `poste_pedale` |
| 884-1857 | « Étiquettes du jour »: `_etiquettes_setup` (sheet + version A/B), `/listing`, planning kept per export (`_planning_*`), memo path, per-click event log (`_evenement_route`), export archive, Jay's SAV check (`_sav_*`), shop helpers (`_boutique`, `_note_site`, `_notes_site`, `_verifier_site`), `GET /etiquettes/export`, `POST /etiquettes`, the round file (`_tournee_*`, `/etiquettes/tournee`) | `etiquettes`, `etiquettes_export` |
| 1859-1912 | Jay's page `/sav` | `sav_poser` |
| 1914-2425 | stickers: reading `EXPORT ETIQUETTE.xlsx` (`_etiquettes_du_fichier`), history (`_historique`, `_clics` from `journal.csv`), pre-fill of missing batches (`_derniers_imprimes`), preview, print, `impressions.csv`, product base and one sticker on demand (`/etiquettes/produits`, `/etiquettes/unique`, `_imprimer_unique`) | `etiquettes_imprimer` |
| 2429-2790 | carrier labels: `_boutique_etiquettes` (off unless `"transporteur": true`), `_commandes_du_jour` (orders of the sheet in bin order), print settings, `/transporteur/etat`, `/transporteur/imprimer`, `transporteur_journal.csv`, `_reimprimer_transporteur` for the tablet | `transporteur_imprimer` |
| 2792-3175 | health: `_veiller_internet`, `_veiller_tailscale`, `_veiller_lien` (Catherine's link from outside, `LIEN_PUBLIC`, `LIEN_RATES=2`, `_service_cloudflared`), event-loop probe, `_ligne_sante`, `_version_setup` (Inno registry key), `_build_pages` | `version` |
| 3175-3244 | Catherine's page `/controle` and its five actions | `controle_etat`, `controle_repondre` |

### 3.2 `poste.py` (2,195 lines): the bench state machine

All rules of the packing bench, shared by the laptop window, the tablet and Catherine's page. Built
once by `api._poste()` with injected functions (sheet source, push, carrier label, printer, journal,
shop note readers), so tests drive it with a dict as the sheet and a number as the clock.

- **Constants** (top): `TRANSPORTEURS`, `RAISONS` (`Produit manquant`, `Autre`, `Parti à la main`),
  `RECHARGE_S=10`, `RELIRE_S=30`, `NOTES_S=60`, `MAX_PHOTO=30 MB`, `VEILLE_S=600`, `REPORT_JOURS=4`.
- **Schema**: `SCHEMA` (tables `poste_commandes`, `poste_photos`, `poste_numeros`, `poste_jour`) and
  `COLONNES_CONTROLE` added by `_ajouter_colonnes` at every start. Column meanings:
  [architecture.md](architecture.md) section 7.
- **Reading the sheet**: `commandes_de_la_feuille(sheet, box_suffixes)` turns the sheet into
  `[{e1, e2, e4, lignes, titres, attendu, note, client}]` through `button.build_labels` and
  `button.apply_sav`, so the tablet lists exactly the stickers that were printed (a box is a heading
  followed by its bags, a gift note is one bag, bags sorted smallest first). `source_depuis_config`
  binds it to `config.json`.
- **Jay's changes** (customer note lines, grammar in `docs/CONTRAT_NOTE_COMMANDE.md`): `sav_de`,
  `_vue`, `_emballe`, `_controle`, `_prendre_note` (which reading may replace the note the bench keeps).
- **Catherine's checklist**: `_etapes` (order, carrier, count, one step per product, `5 × NOM`),
  `_note_erreur`, `_choisis`.
- **`class Poste`**:
  - reading: `charger` (one reading at a time, upsert of `poste_commandes`), `_remplacer` (a paste that
    reuses bins drops the earlier paste's unfinished orders), `suivre`, `relire_notes`, `suivre_notes`;
  - packer actions: `scan` (an order number of 5 to 9 digits answers « Commande N → bac X » via
    `quel_bac`; a bin opens the parcel; `_choisir` keeps whichever of the typed text and the US-layout
    keys is a bin), `pour` (a tablet action names the parcel it was made for; a stale tap is refused),
    `coche`, `compter`, `recompter`, `pedale`, `pedale_etiquette`, `valider`, `ne_part_pas`,
    `parti_a_la_main`, `quitter`, `basculer`, `corriger`, `imprimer_sav`, `reimprimer_transporteur`,
    `camera` (QR camera bilan), `reimprimer` and `_imprimer_etiquette` (legacy carrier path, off);
  - day logic: `_lot` (today as an ordinal), `_reporter` (carry unfinished work of the last 4 days),
    `fin_journee`, `rouvrir_journee`, `_fin_du_jour`;
  - « Test du poste »: `termines`, `supprimer` (deletes a test parcel, its photos and unsent journal rows);
  - Catherine: `_file`, `controle_etat`, `controle_vu`, `_veille`, `ctrl_cocher`, `ctrl_erreur`,
    `ctrl_choisir`, `ctrl_note`, `ctrl_repondre`;
  - screens: `etat()` (the one JSON both bench pages draw: `mode` scan/ouverte/vert/correction,
    `commande`, `bandes`, `flash`, `compteur`, `garder`, `oublies`, `chargement`, `journal`,
    `fin_journee`, `catherine`, `lien`), `_compteur`, `_a_garder`, `pas_valides`, `_oublies`;
  - `_journal` writes the outbox row through `journal.charge`.
- **Concurrency**: one `RLock` (`self.lock`) around every state change; network calls happen outside
  it; `self.cur` (the open parcel) and `self.ctrl` (Catherine's cursor) live in memory only, by design.

### 3.3 `distant.py` (225 lines): port 8001

`Porte` (raw ASGI gate around the app: key in `?k=` or cookie, `compare_digest`, sets a one-year
`HttpOnly; Secure; SameSite=Lax` cookie, swallows the lifespan), `pour_controle` and `pour_sav` (path
allow-lists), `cle()` and `fichier_cle()` (keys beside the database), `_tailscale()` (finds
`tailscale.exe` in Program Files when it is not on PATH), `adresse_funnel` / `hote_funnel` (Funnel
address from `tailscale serve status --json`). Constants `COOKIE="cbdoo_cle"`,
`COOKIE_SAV="cbdoo_cle_sav"`, `PARAM="k"`.

### 3.4 `journal.py` (202 lines): parcel journal outbox

`charge()` builds one sheet row from a `poste_commandes` row; `poster()` POSTs it with the jeton
(follows Google's redirect, refuses a sign-in page); `Journal` keeps the SQLite table `poste_journal`,
sends oldest first and stops at the first failure, back-off 30 s doubling to 300 s, replaces photo file
names by base64 of the light copies at send time; `journal_depuis_config()` returns None until
`journal_url` is configured. Statuses: `EXPEDIE`, `NEPART`, `A_LA_MAIN`.

### 3.5 `logs.py` (268 lines): daily log files

`dossier()` (logs folder beside the database, or `CBDOO_LOGS`), `chemin_du_jour`, `FichierDuJour`
(stdout/stderr replacement: UTF-8, dated lines, keys masked, new file at midnight), `ouvrir_en_ajout`
(append-only handle shared by several processes), `Masque`, `SansSondes` (drops the station's
self-probes `/carriers`, `/poste/etat`, `/version` from loopback), `SansReset`, `config_uvicorn`,
`configurer`, `evenement` (JSONL line), `archiver` (copy of a raw export).

### 3.6 `recap.py` (159 lines): 18:00 Slack recap

`texte()` builds the message from `poste_commandes`; `controle_avant()` (default `14:00`, then
`recap_controle_avant` in config, then `recap_reglages.json`); `Recap` (`a_faire` after `HEURE=18`,
`tour`, `run` every 300 s); `poster()` for the Slack webhook.

### 3.7 `planning.py` (225 lines): « Imprimer le planning »

`imprimante_logistique()` finds the Windows queue with "Logistique" in its name;
`mise_en_page()` lays out A4 landscape pages, one per poste (bin letter), header repeated, long cells
wrapped; `imprimer()` draws them through GDI (pywin32). `rang_du_jour()` gives « 1er export du jour ».

### 3.8 `transporteur.py` (230 lines): carrier labels through the shop plugin

`Boutique` (`etat`, `etiquette(order, creer)`; POST to `admin-post.php` with `X-Cbdoo-Token`, 90 s
timeout for a booking), `EtiquetteRefusee` (`error` = the plugin's code, `code` = HTTP status),
`depuis_woo_json()`, `imprimante_expedition()`, `placement()`, `rendre()` (PDF pages to 1-bit images
with pypdfium2), `imprimer()` (one job, defaults `ECHELLE=0.92`, `ROTATION=180`, `DECALAGE_MM=3.0`).
CLI: `python -m cbdoo.transporteur etat|pdf|creer <order>` (`creer` books a real, paid parcel).

### 3.9 `zpl.py` (595 lines): labels and printing

`send_to(target, zpl)` with targets `tcp://ip:9100`, `windows:<queue>` (RAW through the spooler,
pywin32) or `file:<path>`; `windows_printers()`; `imprimante_equipe()` (the doypack Zebra: queue name
containing "ETIQUETTE" and "CBDOO"); `dpi_du_pilote()`; `image_sachet()` and
`build_etiquettes_sachets()` (the team's doypack sticker drawn with the Windows fonts as one `^GF`
graphic: `DOYPACK = 74 x 58 mm`, `CHAMPS` field positions, `DECALAGE_SACHETS_MM`, `EQUIPE_DPI=203`);
`TEST_DOYPACKS`; older line labels (`build_label`, `build_bin_label`, `build_carrier_placeholder`).
CLI: `python -m cbdoo.zpl printers`, `python -m cbdoo.zpl test --to <target>`.

### 3.10 `douchette.py` (110 lines): scanner in USB COM mode

`port_auto()` (the only USB serial port), `couper()` (codes end at CR or LF, or 0.2 s of silence),
`lire()`, `demarrer(reglage, scan, exclus)`; `etat` is reported in `/version`. Config `douchette_port`:
`"auto"` (default in the exe), `"COM5"`, or `""` to switch it off.

### 3.11 `pedale_globale.py` (109 lines): F13 from any window

Registers F13 (and Shift/Ctrl/Alt variants) as a Windows hot key with `MOD_NOREPEAT`; each press calls
`api._appui_pedale`, which sends `{"topic": "pedale"}` to the bench windows registered as `banc` on the
WebSocket. Config `pedale_globale` (on by default in the exe only).

### 3.12 `qrcam.py` (46 lines): QR codes in a camera frame

`lire()` (zxing-cpp on raw grey pixels), `bilan()` per order from codes `<order>-<bag>/<n>`.

### 3.13 `woo.py` (273 lines): WooCommerce client

`WooClient._get()` is what the bench uses (read only, through `api._boutique` with `woo.json`).
`OrderPoller`, `order_to_lines`, `parse_grams` belong to the automated line and run only when the
`CBDOO_WOO_*` variables are set (they are not on the bench).

### 3.14 `db.py` (290 lines) and `service.py` (923 lines)

`db.connect()` (creates the folder, WAL, 5 s timeout, line schema) is used by the bench too. The rest of
`db.py` and all of `service.py` (`LineService`, `Config.from_env`) serve the automated line; the bench
only uses `line.cfg.db_path`, `line.cfg.photos_dir` and `line.printer` (the `/devices` printer, legacy).

### 3.15 Legacy, automated line only

`domain.py` (pure rules: formats, tare, verdicts, pouch state machine, bin allocation), `scales.py`
(serial scale parsers, written from documentation, never tested on a real scale), `gantry.py`
(FluidNC G-code), `sim.py` (`python -m cbdoo.sim --orders 130 --seed 7 -v`), `carrier.py` (first carrier
label path through a Code Snippets endpoint; replaced by `transporteur.py`), `__init__.py` (layout list
of the line). `software/SOFTWARE_PLAN.md` explains them.

---

## 4. `label_button/`

### `button.py` (1,654 lines)

The Google Sheet side, imported by the station as module `button` and runnable alone.

| Group | Names |
|---|---|
| Errors | `LabelError` (stop, worded for the team), `SansInternet` (Google unreachable, a known state), `GoogleNeRepondPas` (429/5xx/unreadable) |
| Sheet access | `TABS` (the 7 tab names), `resolve_tab`, `google_call`, `sheets_api` (one client per process + lock), `GoogleSheet` (`get`, `get_many`, `write`, `write_many`, `clear`), `XlsxSheet` (offline replay of a downloaded copy), `robot_email`, `guard_copy` (refuses a sheet whose title does not start with "Copy of"/"Copie de" unless `allow_live_sheet`) |
| Export | `find_export`, `read_export`, `_export_value` (prefixes `'` to text starting with `=`, `+`, `@`, `-`), `orders_in`, `with_live_notes`, `order_notes`, `gift_lines` |
| Paste and read | `run` (paste, `wait_for_sheet`, read, build, check), `from_sheet` (version B, read only), `read_results`, `wait_for_sheet`, `check_first_bin`, `active_bins`, `last_bin`, `next_bin` |
| Label list | `build_labels`, `parse_boxes`, `box_suffix`, `BoxTitle`, `_sort_bags`, `_category`, `type_label`, `accessoire`, `completer`, `_doublons` (drops the sheet's echo of a CRM line), `_noms_sains` |
| Jay's note lines | `sav_lines`, `product_key`, `same_product`, `bags_to_remove`, `apply_sav`, `read_products` |
| Files and memo | `write_label_file` (`EXPORT ETIQUETTE.xlsx`, tab `Feuil1`), `load_printed`, `mark_printed`, `drop_printed`, `export_key`, `journal_rows`, `write_journal`, `check_website` |
| Planning | `read_listing`, `picking_list`, `listing_html` |
| CLI | `main()`: `--export [file]`, `--first-bin A11`, `--offline [file]`, `--who` (prints the robot address), `--listing`, `--config`, `--out` |

### `compare.py` (149 lines)

`python label_button\compare.py TEAM.xlsx [BUTTON.xlsx]`: label-by-label diff of the team's file and the
button's (trial week tool, exit code 0 when identical).

### `config.example.json`

Template: `spreadsheet_id`, `credentials`, `downloads`, `out_dir`, `allow_live_sheet`, `box_suffixes`.
The full key list is in [configuration.md](configuration.md).

---

## 5. `software/web/`: the pages

| File | Lines | Served at | Notes |
|---|---|---|---|
| `poste.html` | 1,395 | `/poste`, `/poste?appareils=1` | one 1024 x 768 screen; `APPAREILS` flag turns on keyboard capture (sends `code` = `e.key` text and `alt` = `e.code` keys), cameras (ImageCapture stills, light copy at 2560 px), QR loop, `banc` WebSocket registration, Web Locks so only one window runs the devices; reloads itself on a new `build` |
| `etiquettes.html` | 2,223 | `/etiquettes` | the guided label round (steps 1 to 5 + end screen), « Réimprimer une ancienne commande », « Chercher une commande », « Imprimer une étiquette produit »; styled like the LUMECAV CRM; links the product base sheet (`BASE_PRODUITS`) |
| `controle.html` | 623 | `/controle` | Catherine's checklist; WebSocket + 5 s poll; phone layout under 700 px |
| `devices.html` | 481 | `/devices` | « Test du poste », cards 1 to 8; card 6 shows Catherine's link and what the outside probe saw |
| `sav.html` | 115 | `/sav` | Jay's one-box page |
| `camera.html` | 151 | `/camera` | QR camera test, sends frames to `/poste/qr` |
| `zoom.js` | 228 | `/zoom.js` | photo viewer shared by the pages |
| `ship.html`, `view.html`, `fill.html`, `check.html` | | `/ship`, `/view`, `/fill`, `/check` | legacy (first bench, line), not used |

Rules the pages follow: every value from the sheet is set as text, never HTML (`poste.html` header);
pages never hold the truth, they draw `etat()`; any `fetch` they add must exist in `api.py` and, for
Catherine's page, be allowed by `distant.pour_controle`.

---

## 6. HTTP API (port 8000, 95 routes)

Callers: **L** = laptop bench window, **T** = tablet, **E** = « Étiquettes du jour », **D** = « Test du
poste », **C** = Catherine (also through 8001), **J** = Jay (also through 8001), **W** = watchdog or
internal probe, **X** = legacy, nobody in production. Errors: a refused action is HTTP 409
`{"detail": "<French message>"}` (`StationError`); most label and carrier routes answer 200 with
`{"ok": false, "problems": [...]}` instead.

### 6.1 Bench (`/poste/*`)

| Method | Path | Purpose | Callers |
|---|---|---|---|
| GET | `/poste` | the bench page | L, T |
| GET | `/poste/etat` | full bench state (`Poste.etat`) | L, T, W (watchdog probe, 4 s) |
| POST | `/poste/scan` | `{code, alt}`: a bin opens its parcel; an order number says its bin | L (keyboard mode) |
| POST | `/poste/coche/{i}` | tick line i (`{e1}` = parcel shown) | T |
| POST | `/poste/compte/{n}` | the packer's bag count | T |
| POST | `/poste/recompter` | ask the count again | T |
| POST | `/poste/pedale` | raw JPEG body(ies): parcel photo (+ light copy), `?etiquette_seule=1` for the label photo, `?ms=` timings | L |
| POST | `/poste/qr?w=&h=` | one grey camera frame, QR codes read | L, camera page |
| POST | `/poste/valider` | validate the open parcel | T |
| POST | `/poste/nepart` | `{raison, e1}` « Ne part pas aujourd'hui » | T |
| POST | `/poste/parti-a-la-main` | `{e1}` from the « Pas validés » list | T |
| GET | `/poste/pas-valides` | today's orders never validated, by sack | T |
| POST | `/poste/quitter` | « Retour au scan » | T |
| POST | `/poste/basculer` | answer to « Passer au bac X ? » (`oui`, `valider`, `e1`) | T |
| POST | `/poste/corriger/{e1}` | open a red-band parcel in correction | T |
| POST | `/poste/sav/etiquette/{i}` | print the sticker of a bag Jay added | T |
| POST | `/poste/etiquette-transporteur` | reprint the carrier label (never books; JSON only) | T |
| POST | `/poste/etiquette` | reprint legacy carrier label (path off) | T |
| POST | `/poste/fin_journee` | `{forcer}` « Fin de journée » | T |
| POST | `/poste/rouvrir` | « Rouvrir la journée » | T |
| GET | `/poste/termines` | today's finished parcels | D |
| POST | `/poste/supprimer` | `{e1}` delete a test parcel | D |
| GET | `/poste/client/{e1}` | customer name of a loaded order | E (reprint search) |

### 6.2 Labels, planning, carrier labels

| Method | Path | Purpose | Callers |
|---|---|---|---|
| GET | `/etiquettes` | the page | E |
| GET | `/etiquettes/export` | newest export, new orders, proposed first bin, SAV status | E |
| POST | `/etiquettes` | `{premier_bac, valeurs, sans, page}`: prepare (version A pastes) | E |
| GET | `/etiquettes/apercu?fichier=` | preview of the label file or a dated copy | E |
| POST | `/etiquettes/imprimer` | `{lignes, fichier, copie}` print stickers to the Zebra | E |
| GET | `/etiquettes/fichiers` | past label files with their orders | E |
| GET, POST | `/etiquettes/reglages` | doypack print shift | E |
| GET, POST | `/etiquettes/tournee` | today's round / mark it finished | E |
| GET | `/etiquettes/produits` | varieties for a sticker on demand | E |
| POST | `/etiquettes/unique` | print N stickers of one variety | E |
| GET | `/etiquettes/planning?fichier=` | a kept planning, drawn | E |
| POST | `/etiquettes/planning/imprimer?fichier=` | reprint a kept planning | E |
| GET | `/listing` | the planning from the sheet (HTML) | E |
| POST | `/listing/imprimer` | `{export, tape}` print the planning | E |
| GET | `/transporteur/etat?commandes=` | carrier and label status per order (books nothing) | E |
| POST | `/transporteur/imprimer` | `{commandes, creer, hors_export}` create (if `creer`) and print carrier labels; JSON content type required | E |
| GET, POST | `/transporteur/reglages` | carrier label size % and shift | E |

### 6.3 Remote pages, links, health

| Method | Path | Purpose | Callers | Through 8001 |
|---|---|---|---|---|
| GET | `/controle` | Catherine's page | C | her key |
| GET | `/controle/etat` | her state; counts as "she is here" only through 8001 | C | her key |
| POST | `/controle/cocher`, `/controle/erreur?ouvrir=`, `/controle/choisir/{i}`, `/controle/note`, `/controle/repondre` | her answers | C | her key |
| GET | `/zoom.js` | photo viewer | all | her key |
| GET | `/photos/{name}` | a photo file (bench names cached one year) | L, T, C | her key (bench names only) |
| WS | `/ws` | pushes `{"topic": "poste"}`, `"pedale"`, line events; text `ping` answers `pong`, `banc` registers a bench window | L, T, C | her key |
| GET | `/version` | build, Setup number, pages hash, pid, scanner state | L, T, C (reload after a new Setup), W (outside link probe), people checking an install | her key |
| GET | `/sav`, `/sav/etat`; POST `/sav` | Jay's page | J | Jay's key |
| GET | `/lien` | Catherine's and Jay's full links, spare link, last outside check | D | no |
| GET | `/net` | LAN URLs for the tablet | D | no |
| GET, POST | `/printer`; POST `/printer/test` | legacy printer target (`printer.txt`) | D | no |
| GET | `/devices`, `/camera` | pages | L | no |

### 6.4 Legacy routes (automated line and first bench), not used in production

`POST /orders`, `/session/compose`, `/print/queue`, `/station/verify`, `/station/misprint`,
`/station/tare`, `/station/fill/live`, `/station/fill/confirm`, `/station/doublecheck`, `/station/seal`,
`/station/sort`; `GET /bin/{bin_id}`; `POST /ship/pick/{line_id}`; `GET /ship/gate/{order_no}`,
`/ship/current`; `POST /ship/photo/{order_no}`, `/ship/complete`; `GET /carriers` (still used by the
watchdog's `answering()` check and the dev `.bat` files); `GET /check/queue`, `POST /check/{order_no}`;
`GET /intake`, `POST /intake/poll`, `GET /held`, `/scale/{name}`, `/scales`, `/pouch/{qr}`, `/events`;
pages `/fill`, `/ship`, `/view`, `/check`.

FastAPI also serves its automatic `/docs` and `/openapi.json` (no route disables them); on port 8001
they are refused by the gate.

---

## 7. Other files worth knowing

| File | What it is | Still accurate? |
|---|---|---|
| `software/README.md` | quick start, packaging | packaging part yes; the 2026-09-11 status block is outdated (the station is in production) |
| `software/SOFTWARE_PLAN.md` | design of the whole line, then the bench v1 (section 9) | history; section 9 explains the bench's origins |
| `software/HANDOFF_2026-09-15_bench_golive.md` | go-live and the journal setup | history; journal section 7 still explains the Apps Script |
| `software/HANDOFF_2026-09-18_controle.md` | Catherine's checklist rules (French) | yes for the rules |
| `software/HANDOFF_2026-09-20_controle_distant.md` | port 8001 and Tailscale (French) | the gate yes; the link is Cloudflare since 2026-10-16 |
| `docs/EXPEDITION_SETUP_GUIDE.md` | device install guide from 2026-09-09 | partly outdated (describes `/view`, `/check`, the bat files) |
| `docs/2026-10-06_station_blockers.md` | 42 found problems with causes and fixes | statuses not updated after later fixes |
| `docs/CONTRAT_NOTE_COMMANDE.md` | who writes which lines of the WooCommerce note | yes |
| `label_button/PLAN.md` | the label button's design and safety rules | yes |
| `software/setups/versions.txt` | every Setup built, with its commit | yes, the release log |

---

## 8. Tests

Run instructions: [development.md](development.md) section 4. No test needs Google, the shop, a printer
or a camera: they use fakes (a dict as the sheet, a number as the clock, 3 bytes as a photo).

### 8.1 pytest, `software/tests/` (about 565 test functions; the tracker reports 637 cases once parametrized, 16 Oct)

| File | Tests | What it pins |
|---|---|---|
| `test_poste.py` | 107 | the bench against Lukas's mockup: sheet grouping into orders, ticks, count, pedal, validate, « Ne part pas », bins reused by a new paste, HTTP routes |
| `test_controle.py` | 27 | Catherine's checklist (French docstrings) |
| `test_distant.py` | 23 | the port 8001 gate: keys, cookies, WebSocket, path allow-lists, every other route refused, Funnel address parsing. The most important file for security |
| `test_lien_catherine.py` | 10 | the outside probe of Catherine's link, `sc query Cloudflared` parsing, the bench band (added by `1023f95`) |
| `test_api.py` | 29 | HTTP surface: 409 not 500, photos stored and served, WebSocket ping/pong, health line, `/version` |
| `test_transporteur.py` | 40 | carrier labels against a fake plugin over real HTTP; never booking twice; the plugin zip |
| `test_etiquettes_concurrence.py` | 7 | two « Étiquettes du jour » windows on one label file |
| `test_tournee.py` | 11 | the saved label round and « Reprendre » |
| `test_jour_suivant.py` | 13 | the day turn: unfinished work carried over |
| `test_poste_actions.py` | 8 | stale taps refused, one sticker per tap, COM reader never waits on Google |
| `test_poste_note.py` | 4 | the bench keeps the note it first saw |
| `test_journal.py` | 15 | the outbox: nothing lost when the network is down |
| `test_logs.py` | 16 | daily files, key masking, self-probes filtered, event lines |
| `test_run_station.py` | 45 | the watchdog, `--app`, `--redemarrer` with a pretend PC |
| `test_sans_internet.py` | 9 | no internet is a known state, never a bare 500 |
| `test_sante_tailscale.py` | 5 | Tailscale in the health line |
| `test_planning.py` | 10 | planning layout with a fake ruler |
| `test_recap.py` | 5 | the 18:00 recap text and once-a-day rule |
| `test_douchette.py` | 4 | COM scanner codes and suffixes |
| `test_qrcam.py` | 2 | QR reading of a real image |
| `test_build.py` | 7 | spec tracked, only pages and the Sheets discovery document bundled, `versions.txt` lines |
| `test_version_build.py` | 2 | `/version` build hash |
| `test_web_pages.py` | 11 | static integrity of the pages (ids, CSS variables) |
| `test_flow.py`, `test_domain.py`, `test_scales.py`, `test_hardware_adapters.py`, `test_woo_intake.py` | 43, 22, 15, 43, 32 | automated line and ZPL output (legacy, still run) |

### 8.2 Node page tests (no npm packages; each runs the page's script in a `vm` with a fake DOM)

`node software/tests/<file>.js` from the repository root: `test_poste_page.js` (bench page: photos,
heartbeat, cameras, pedal), `test_poste_maj_page.js` (reload after a new Setup), `test_controle_page.js`
(Catherine's page), `test_etiquettes_page.js` (offline states), `test_etiquettes_reprint_page.js`
(reprint confirmations), `test_etiquettes_reprise_page.js` (resume a round), `test_journal_gs.js` (the
Apps Script against a fake Sheets). The page tests print one `FAIL  <test>` line per failure and end
with `N/M passed against <page path>`, exit code 1 on any failure (`process.exit(echecs ? 1 : 0)`);
an optional argument tests another copy of the page (`node software/tests/test_poste_page.js
path/to/poste.html`). `test_journal_gs.js` prints `journal_colis.gs: ALL PASS` (it throws on a failure).

### 8.3 Scripts that are not collected by pytest

| Script | Needs | Checks |
|---|---|---|
| `software/tests/e2e_poste_exe.py` | a built `software/dist/cbdoo-station/cbdoo-station.exe` and `label_button/config.json` pointing at a COPY of the sheet with orders in bins A11 and A12 | the real exe over HTTP with a fake WordPress, a file printer and a fake journal; every line must say PASS |
| `software/tests/e2e_service_exe.py` | the built exe | the `--service` watchdog: one instance, restarts a killed server (port 8769) |
| `software/tests/e2e_carrier_label.py` | source tree | legacy carrier path over HTTP |
| `python software/make_a_coller.py --demo` | nothing | the secret replacement keeps the script's guard |
| `label_button/test_button.py`, `test_compare.py` (70 functions) | nothing | the label list, boxes, gifts, Jay's lines, memo, website check |

---

## 9. Recipes for common changes

Every recipe ends the same way: run the suites ([development.md](development.md) section 4), build a
Setup with the three steps (section 6 there), log it in `versions.txt`, install outside working hours.

### 9.1 Change a text the team sees

French strings live where they are produced: tablet and laptop texts in `software/cbdoo/poste.py`
(`_flasher(...)`, `StationError(...)`) or in `software/web/poste.html`; labels page texts in
`software/cbdoo/api.py` (`problems`, `avertissements`) or `software/web/etiquettes.html`; sheet errors in
`label_button/button.py` (`LabelError`). Search the exact French sentence with your editor; several
tests assert on texts, so update them with it.

### 9.2 Add a bench action (a new tablet button)

1. Add the method to `Poste` in `software/cbdoo/poste.py`: take `self.lock`, check `self.mode` and the
   open row (`self._ouverte()`), write in one `with self.conn:` block, finish with `return self._change()`
   (it pushes the new state to every screen).
2. Add the route in the bench section of `software/cbdoo/api.py`. If it acts on the open parcel, take
   `body: ColisIn` and call `p.pour(body.e1, lambda: p.my_action())` so a stale tablet is refused.
3. Call it from `software/web/poste.html` and draw its result from `etat()` only.
4. Add a test in `software/tests/test_poste.py` (and `test_poste_page.js` for the page).

### 9.3 Let Catherine's page call a new route

Add the path to `pour_controle()` in `software/cbdoo/distant.py` (whole paths of plain characters only,
no prefix match) and run `software/tests/test_distant.py`: `test_every_path_her_page_names_is_one_her_key_opens`
fails if her page calls a path her key cannot open, and
`test_every_route_of_the_station_but_hers_is_shut_to_her_key` fails if you opened too much.

### 9.4 Add a column to `poste_commandes` or `poste_photos`

Append `("name", "TYPE")` to `COLONNES_CONTROLE` (or the photos tuple) in `poste._ajouter_colonnes`. It
runs at every start and adds missing columns; existing databases need nothing else. Never rename or
drop a column: old databases on the laptop keep it.

### 9.5 Add a configuration key

Read it with `_cfg_etiquettes().get("key", default)` (no Google needed) in `api.py`, or from the `cfg`
passed around. Remember that `config.json` is overwritten by every Setup (it is copied from
`label_button/private/config_live.json` at build time): a value meant to be set on site must be saved
beside the database instead (pattern: `transporteur_reglages.json`, `etiquettes_reglages.json`). Document
the key in [configuration.md](configuration.md).

### 9.6 Add a page

Put `name.html` in `software/web/` (the spec bundles every `web/*.html` and `web/*.js`), add
`@app.get("/name")` returning `FileResponse(WEB / "name.html")`. The no-cache header and the `build` hash
apply automatically. If the page should open from the desktop, add an `[Icons]` line with
`Parameters: "--app /name"` in `software/cbdoo-station.iss`.

### 9.7 Use a new Google API (another `build()`)

Add its discovery document name to `DOCUMENTS` in `software/cbdoo-station.spec`, or the exe fails on the
bench with `UnknownApiNameOrVersion` (`software/tests/test_build.py`). Build the client once per process
like `button.sheets_api`.

### 9.8 A tab of the sheet was renamed

Update `TABS` (or `PRODUCT_DB_TAB`) in `label_button/button.py`. Matching is exact by design
(`resolve_tab`). Run `python -m pytest label_button -q`.

### 9.9 A printer was renamed or replaced

No code change is needed when the new Windows queue name still contains the expected words ("ETIQUETTE"
and "CBDOO", "EXPÉDITION", "Logistique"). Otherwise either rename the queue in Windows (survives every
Setup) or set `etiquettes_imprimante` / `transporteur_imprimante` / `planning_imprimante` in
`label_button/private/config_live.json` and build a new Setup. See [hardware.md](hardware.md).

### 9.10 Change the carrier label size or position

On site, on the labels page (`/transporteur/reglages`, saved beside the database, 50 to 110 %, -30 to
30 mm). Defaults in code: `transporteur.ECHELLE`, `ROTATION`, `DECALAGE_MM`; config keys
`transporteur_echelle`, `transporteur_rotation`, `transporteur_decalage_mm`.

### 9.11 Change the parcel journal (Apps Script)

Edit `software/google/journal_colis.gs`; if the tabs or columns change, bump `VERSION` (the first parcel
after a redeploy rebuilds the sheet). Run `node software/tests/test_journal_gs.js`. Then
`python software/make_a_coller.py --config label_button/private/config_live.json`, paste
`label_button/private/journal_colis_A_COLLER.gs` into the Apps Script project, Deploy > Manage
deployments > edit > New version (same URL). Open the web app URL in a browser: `version` must be the
new number. No station rebuild unless `journal.charge` changed.

### 9.12 Change the WordPress plugin

Edit `software/wordpress/cbdoo-etiquettes-transporteur/etiquettes.php` (keep `__CBDOO_TOKEN__` exactly
once), test with `software/wordpress/localtest/run.sh` if you have the shop copy, run
`python software/make_plugin_zip.py`, upload `label_button/private/cbdoo-etiquettes-transporteur.zip` in
wp-admin > Extensions > Ajouter > Téléverser. The token stays the same unless you empty
`etiquettes_token` in `woo.json` (then rebuild the Setup too).

### 9.13 Change Jay's note grammar

Announce it first (rule in `docs/CONTRAT_NOTE_COMMANDE.md`), change `button.sav_lines` and friends,
run `python -m pytest label_button -q` and `software/tests/test_poste.py`.

### 9.14 Change a timing (sheet re-read, notes, recap hour)

`RELIRE_S`, `RECHARGE_S`, `NOTES_S`, `VEILLE_S`, `REPORT_JOURS` at the top of `poste.py`; `HEURE` and
`CONTROLE_AVANT` in `recap.py`; `SANTE_S`, `LIEN_RATES` in `api.py`; `PANNE_S`, `RATES`, `PAUSE_MAX` in
`run_station.py`. The robot's Sheets quota is shared by the bench's reading and the labels page, so do
not read the sheet more often than every 30 s without measuring.

### 9.15 Change the doypack sticker layout

First check whether it is a layout change at all. If **every** field is off by the same amount (the
print sits left of the pre-printed boxes, for example), that is the print offset: the person in charge
changes it on « Étiquettes du jour » > « Réglage de l'impression (pour le responsable) », saved in
`etiquettes_reglages.json` beside the database, no code and no Setup
([hardware.md, 7.2](hardware.md#72-print-position-adjustments-for-the-person-in-charge)).

For a real layout change (one field moves, another font or size, a field added):

1. Work in `cbdoo-pipeline`, branch `setup3/integration` ([development.md, 3.1](development.md#31-which-repository-and-branch)).
2. Edit `CHAMPS` in `software/cbdoo/zpl.py`. One entry per field, keyed `bac`, `nom`, `categorie`,
   `batch`, `poids`, `ddm`, `commande`:
   - `police`: a font file name in `C:\Windows\Fonts` (`_police()` raises « police ... absente de ce PC »
     if the bench PC lacks it), optional `variation` (for example `"Bold SemiCondensed"` of Bahnschrift);
   - `pt` (size in points), `gras` (MV Boli has no bold face: drawn as a 1-dot outline), `largeur`
     (horizontal squeeze factor);
   - `ancre` (`"centre"` or `"droite"`) and `x`, `y`: where that anchor sits, in mm from the top-left of
     the 74 x 58 mm label (`DOYPACK`).
   The printed text of a field comes from `_champ()` (adds « DDM : », « CADEAU » before a gift's bin,
   « Commande » before an order number; `commande` shares the DDM line and is skipped when a DDM is set).
   No ink closer than `MARGE_MM` (1 mm) to the edge; a field too wide is squeezed, never cut
   (`image_sachet()`). The stock is **pre-printed** (logo, "THC < 0,2%", a BATCH box and a "g" box): only
   the fields are printed, so a move must keep `batch` and `poids` inside their boxes (comments above
   `CHAMPS`, measured from print tests on 2026-09-28 and 2026-09-29).
3. A **new** field also needs a value: the sticker dicts are built from the columns of
   `EXPORT ETIQUETTE.xlsx` in `api._etiquettes_du_fichier()` (« Emplacement », « Nom produit », « Catégorie
   de produit », « Batch », « Poids », « DDM »), and for a sticker on demand in `api.py` `_imprimer_unique`.
   That file is written by `label_button/button.py` from the sheet's report: follow the field through both.
4. Preview without a printer, from the `cbdoo-pipeline` root (needs the Windows fonts):
   `python scripts/doypack_qr_preview.py` writes `png/Doypack_Label_Preview.png`: ZebraDesigner's sample
   label plus the four test labels, drawn by `zpl.image_sachet()`, the exact picture the Zebra receives,
   at 203 dpi (`scripts/` exists only in `cbdoo-pipeline`). Commit the regenerated PNG with the change, as
   commit 80b6bb1 did.
5. Tests, from `software\`: `python -m pytest tests/test_hardware_adapters.py -q`. Four tests pin the
   layout: `test_doypack_fields_match_the_team_zebradesigner_file` (each field's width within 0.3 mm and
   its position within 0.8 mm across and 0.6 mm down of the team's ZebraDesigner file of 2026-09-28: a
   deliberate move means updating `CHAMPS` and, if the reference changes, this test's expected values),
   `test_a_long_name_fits_what_lands_on_the_label`, `test_a_gift_bag_says_cadeau_left_of_its_bin`,
   `test_a_reprinted_sticker_says_its_order_on_the_ddm_line`. They are skipped on a PC without the
   Windows fonts. Then the full suites ([development.md, 4](development.md#4-install-and-run-the-tests)).
6. Optional real print on the build PC if a Zebra is attached, from `software\`:
   `python -m cbdoo.zpl qrtest --to "windows:<queue>"` prints the four test labels (`TEST_DOYPACKS`, with
   a QR); `--to file:<path>` only writes the ZPL.
7. Commit (subject like `Labels: ...`, or like the older `Doypack ...` subjects listed by
   `git log --oneline -- software/cbdoo/zpl.py`), then release with the three steps of
   [development.md, section 6](development.md#6-build-and-release-a-setup), install after hours.
8. Check on the bench: « Étiquettes du jour » > « Imprimer une étiquette produit », one sticker on a
   pre-printed doypack label ([operator-guide.md, Procedure R2](operator-guide.md#reprints-and-single-stickers-outside-the-steps)).
   Put it against the pre-printed boxes; a remaining global shift is fixed on the page (first paragraph),
   not in code.

The carrier label is not drawn by the station: it is the shop plugin's PDF, only scaled, turned and
shifted ([9.10](#910-change-the-carrier-label-size-or-position)). Bin QR labels are drawn by
`zpl.build_bin_label()` and `scripts/bin_labels_pdf.py` (printed once, [hardware.md, 4.1](hardware.md#41-what-the-scanner-does)).

### 9.16 Change the A4 planning layout

`software/cbdoo/planning.py`: `TAILLE` (font size, 10 pt), the greys `GRIS_ENTETE`, `GRIS_BANDE` and
`NOIR`, `mise_en_page()` (A4 landscape, one page per poste, "Export \<n> - Poste X" on top, header row
repeated on every page, long cells wrap instead of being cut, a quantity above 1 white on black) and
`imprimer()` (draws through the printer's Windows driver with GDI). The screen version is `/listing`
(link « Voir le planning à l'écran » at step 4). Tests: `software/tests/test_planning.py` (10 tests, a fake
ruler). Release as in 9.15 step 7; check on the bench with « Réimprimer une ancienne commande » >
« Réimprimer le planning » of an older export (prints one planning on « Imprimante Logistique », books
nothing).
