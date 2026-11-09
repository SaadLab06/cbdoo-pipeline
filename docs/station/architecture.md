# Architecture of the CBDOO expedition station ("Poste d'expédition")

This page explains every moving part of the packing bench software at the LUMECAV warehouse, how
data travels between them, what is stored where, and which outside services it depends on.

- **For a developer:** read it top to bottom once, then use [codebase.md](codebase.md) for the
  module-by-module walkthrough and [development.md](development.md) to build and release.
- **For an AI agent:** section 9 ("Invariants") lists the rules the code relies on. Do not break
  them without reading the linked code first. File paths are relative to the repository root
  (`software/...`, `label_button/...`); from this folder they are `../../software/...`.
- **For a manager:** sections 1 and 2 are enough to understand what the system is.

Facts here were read from the code on branch `setup3/integration` of `cbdoo-pipeline` at commit
`178a45b` (16 Oct 2026), which is the code of the Setup installed on the bench laptop that day
(`2026.10.16.1312 lien-cloudflare`, built from `1023f95`; installed 15:32 France time per
`feedback/TRACKER.md`, a gitignored file: the copy in the offline `_HANDOVER` package dates from
13 Oct and stops at row T30, see [README.md](README.md#other-documentation-in-the-repository)). The
`france-cbdoo/cbdoo-station` repository holds the same `software/` and `label_button/` trees (synced from
`178a45b` on 16 Oct as its commit `d3f78e2`; how the two repositories are kept in step:
[development.md](development.md), section 10).

Other pages in this folder: [README.md](README.md) (index), [hardware.md](hardware.md),
[operator-guide.md](operator-guide.md), [remote-access.md](remote-access.md),
[it-runbook.md](it-runbook.md), [configuration.md](configuration.md),
[troubleshooting.md](troubleshooting.md), [faq.md](faq.md).

---

## 1. What the system does, in one paragraph

CBDOO sells CBD products on a WooCommerce shop (cbdoo.fr). The LUMECAV team packs the orders by
hand. Every morning (and 3 or 4 times a day) the team exports the new orders from WooCommerce; the
station's « Étiquettes du jour » page pastes that export into CBDOO's Google Sheet "Préparation
Commande", lets the sheet assign a bin (A11, B23...) to each order, then prints the bag stickers
(doypack labels), the picking list ("planning") and the carrier labels (Colissimo, Chronopost,
GLS). The team fills the bins. At the packing bench, the packer scans a bin's QR code, ticks each
product on a tablet as it goes into the parcel, counts the bags, presses a foot pedal to photograph
the parcel (and the shipping label), and validates. Each validated parcel goes into the queue of
Catherine, a remote checker in the Philippines, who compares the photo with the order from a web
link and answers OK or Erreur. Every parcel is also written to a Google Sheet journal with its photos
in Google Drive, and a recap is posted to Slack at 18:00.

Sources: `software/SOFTWARE_PLAN.md` section 9, `software/cbdoo/poste.py` (module docstring),
`label_button/PLAN.md`, `docs/Button Guide.docx`, `software/HANDOFF_2026-09-18_controle.md`.

---

## 2. System context

```mermaid
flowchart LR
  subgraph Shop["cbdoo.fr (WordPress + WooCommerce)"]
    WOO["WooCommerce REST API (read key)"]
    PLUG["Plugin CBDOO Étiquettes transporteur (admin-post.php)"]
    CARR["Carrier plugins: Colissimo lpc, Chronopost, GLS"]
    PLUG --> CARR
  end
  CRM["Jay's CRM (crm-cbdoo, org repo cbdoo-crm-sav)"] -- "appends lines to the order customer note" --> WOO
  subgraph Google
    SHEET["Sheet Préparation Commande (bins, labels, planning)"]
    BASE["Product base sheet (via IMPORTRANGE tab)"]
    GAS["Apps Script web app (parcel journal)"]
    JSHEET["Sheet Journal des colis + Drive Photos"]
    BASE --> SHEET
    GAS --> JSHEET
  end
  subgraph Warehouse["LUMECAV warehouse LAN"]
    LAPTOP["Bench laptop: cbdoo-station.exe (ports 8000 and 8001)"]
    TABLET["Tablet (Fully Kiosk) /poste"]
    PRN["3 printers: ZDesigner ETIQUETTE CBDOO, ZDesigner EXPÉDITION, Imprimante Logistique"]
    DEV["USB: QR scanner (COM mode), foot pedal (F13), 2 cameras"]
    TABLET -- "HTTP + WebSocket :8000" --> LAPTOP
    DEV --> LAPTOP
    LAPTOP --> PRN
  end
  LAPTOP -- "Sheets API (service account)" --> SHEET
  LAPTOP -- "REST GET orders, notes" --> WOO
  LAPTOP -- "POST cbdoo_label (token header)" --> PLUG
  LAPTOP -- "POST JSON + photos (jeton)" --> GAS
  LAPTOP -- "incoming webhook at 18:00" --> SLACK["Slack channel expedition"]
  CF["Cloudflare tunnel poste-lumecav"] -- "to 127.0.0.1:8001" --> LAPTOP
  TS["Tailscale Funnel (spare)"] -. "to 127.0.0.1:8001" .-> LAPTOP
  CATH["Catherine's browser (Philippines)"] -- "https /controle?k=key" --> CF
  JAY["Jay's browser"] -- "https /sav?k=key" --> CF
  ADMIN["Developer / IT"] -- "AnyDesk" --> LAPTOP
```

Notes on the diagram:

- Jay's `/sav` link: `/lien` builds `url_sav` on the same public host as Catherine's link
  (`software/cbdoo/api.py`, function `lien`), so since Setup `2026.10.16.1312` it is offered on the
  Cloudflare host; `software/cbdoo/distant.py` (docstring) still documents the older Tailscale Funnel
  address, which remains a spare. Which link Jay actually bookmarked: unverified. The outside probe only
  tests Catherine's key.
- AnyDesk is how Saad reached the laptop (`feedback/TRACKER.md` T21, in `_HANDOVER`). It is not
  part of the software. See [remote-access.md](remote-access.md).

---

## 3. What runs on the bench laptop

### 3.1 Installed files and data

| What | Where | Source |
|---|---|---|
| Program (PyInstaller one-folder build: `cbdoo-station.exe` + `_internal\`) | `C:\Program Files\CBDOO Station\` | `software/cbdoo-station.iss` (`DefaultDirName={autopf}\CBDOO Station`) |
| The installed config (copy of `label_button/private/config_live.json`) | `C:\Program Files\CBDOO Station\label_button\config.json` | `software/cbdoo-station.iss` `[Files]` |
| Google service-account key, shop key | `C:\Program Files\CBDOO Station\label_button\private\service_account.json`, `woo.json` | same |
| Database, photos, logs, keys, small state files | `%LOCALAPPDATA%\CBDOO Station\` | `software/run_station.py` `main()` |
| Label files, history, CSV journals | `Desktop\Étiquettes du jour\` (config key `etiquettes_dir`) | `software/cbdoo/api.py` `_etiquettes_out` |
| Chrome profile of the station windows (camera permission) | `%LOCALAPPDATA%\cbdoo-station\` | `software/run_station.py` `open_window` |

A new Setup replaces Program Files (including `config.json`) and never touches
`%LOCALAPPDATA%\CBDOO Station`, so the parcels, photos and access keys survive updates
(`software/cbdoo-station.iss` header comment; `software/cbdoo/distant.py` `fichier_cle`).

### 3.2 Processes

```mermaid
flowchart TB
  subgraph S["Server process: cbdoo-station.exe"]
    U8000["uvicorn 0.0.0.0:8000 : FastAPI app cbdoo.api:app"]
    U8001["thread cbdoo-porte-distante: uvicorn 127.0.0.1:8001 : distant.Porte wrapping the same app"]
    BG["background threads (table 3.3)"]
  end
  START["Windows log-on: Startup shortcut 'CBDOO Station'"] --> W
  W["cbdoo-station.exe --service (watchdog, named mutex CBDOO-Station-Veille)"]
  W -- "starts the child server (exe with no argument)" --> S
  W -- "probe GET /poste/etat every 5 s (4 s timeout)" --> S
  ICON1["Desktop icon 'Poste d'expédition' : --app"] -- "opens a Chrome app window on /poste?appareils=1" --> U8000
  ICON2["'Étiquettes du jour' : --app /etiquettes"] --> U8000
  ICON3["'Vérifier les appareils' : --app /devices"] --> U8000
  ICON4["'Redémarrer le poste' : --redemarrer"] -- "taskkill the exe holding :8000, never the watchdog" --> S
```

Rules from `software/run_station.py`:

- `--service` is the only process that starts servers while it runs. One per log-on (mutex
  `CBDOO-Station-Veille`). If 3 probes in a row fail and the station stayed silent for 60 s
  (`PANNE_S`), it kills whichever `cbdoo-station.exe` holds port 8000 and starts a new one; each
  restart that cures nothing doubles the wait, up to 600 s (`PAUSE_MAX`). It never kills a program
  that is not `cbdoo-station.exe`.
- `--app` only opens a browser window when a station answers; while a watchdog exists it waits for
  the watchdog's server (up to 30 s right after a boot, `ATTENTE_VEILLE_S`). Without a watchdog it
  serves by itself.
- `--redemarrer` (« Redémarrer le poste ») stops only the exe that holds port 8000; the watchdog
  starts a new one. If no watchdog runs it starts `--service`.
- Port 8001 runs in a retry loop (`garder_ouverte`): if it stops it is reopened after 5 s, doubling
  up to 300 s, and port 8000 is never restarted for it.
- The browser windows are Chrome (or Edge) in `--app` mode with flags that stop background
  throttling, so the bench window keeps its cameras and pedal working when another window is in
  front (`open_window`).

### 3.3 Threads inside the server process

| Thread | What it does | Period | Code |
|---|---|---|---|
| main | uvicorn on `0.0.0.0:8000` | | `run_station.py` `main` |
| `cbdoo-porte-distante` | uvicorn on `127.0.0.1:8001` behind `distant.Porte` | retry loop | `run_station.py` `porte_distante`, `garder_ouverte` |
| sheet reader | `Poste.suivre`: reads the Préparation sheet | every 30 s (`RELIRE_S`), and on an unknown bin at most every 10 s (`RECHARGE_S`) | `cbdoo/poste.py` |
| shop notes reader | `Poste.suivre_notes`: customer notes of the day's orders, 100 per call | every 60 s (`NOTES_S`), only if `woo.json` exists | `cbdoo/poste.py`, `api._notes_site` |
| journal sender | `Journal.run`: sends the SQLite outbox to the Apps Script | immediately, then 30 s, 60, 120, 240, max 300 s after failures | `cbdoo/journal.py` |
| recap | `Recap.run`: posts the day's recap | checks every 300 s, sends once after 18:00 | `cbdoo/recap.py` |
| `cbdoo-sante` | writes one health line to the day's log | every 60 s | `api._veiller_sante` |
| `cbdoo-internet` | resolves `oauth2.googleapis.com` | every 60 s | `api._veiller_internet` |
| `cbdoo-tailscale` | runs `tailscale status --json` | every 60 s | `api._veiller_tailscale` |
| `cbdoo-lien` | GET `https://<public host>/version` with Catherine's key in a cookie, checks the answering pid | every 60 s, only in the exe (or when `lien_public` is set) | `api._veiller_lien` |
| scanner reader | reads the QR scanner in USB COM (virtual serial) mode | looks for the port every 5 s | `cbdoo/douchette.py` |
| pedal hot key | registers F13 as a Windows global hot key, tells the bench window over the WebSocket | event driven | `cbdoo/pedale_globale.py` |
| WooCommerce poller | automated line only: imports paid orders into the line tables | only if `CBDOO_WOO_URL/KEY/SECRET` are set (they are not on the bench) | `cbdoo/woo.py` |

The bench object (`Poste`) and its reader, notes, journal and recap threads are built lazily on the
first call that needs them (`api._poste`), normally the watchdog's first `/poste/etat` probe after
start (`run_station.py` `Veille.demarrer`). The scanner and pedal threads start in the app's
lifespan (`api.lifespan`), and only by default inside the frozen exe (`douchette_port` defaults to
`auto` and `pedale_globale` to on only when `sys.frozen`), so running from source never grabs the
developer's serial ports or F13.

---

## 4. The pages and who uses them

All pages are plain HTML and JavaScript in `software/web/`, served by `cbdoo/api.py` with
`Cache-Control: no-cache` (middleware `_pages_jamais_en_cache`). There is no build step and no
framework.

| URL (port 8000 unless said) | File | Who, where | Purpose |
|---|---|---|---|
| `/poste?appareils=1` | `web/poste.html` | bench laptop window (Chrome app mode) | owns the scanner (keyboard mode), the pedal, both cameras, the QR camera loop |
| `/poste` | `web/poste.html` | tablet on the bench (Fully Kiosk) | the packer's touch screen: ticks, count, « Valider la photo », « Ne part pas aujourd'hui », red bands |
| `/etiquettes` | `web/etiquettes.html` | bench laptop (« Étiquettes du jour » icon) | steps 1 to 5 of the label round, plus « Réimprimer une ancienne commande » and « Imprimer une étiquette produit » |
| `/listing` | built by `button.listing_html` | laptop | the planning on screen (print fallback) |
| `/devices` | `web/devices.html` | laptop (« Vérifier les appareils ») | install check « Test du poste »: cards 1 to 8 (page, scanner, pedal, camera, tablet address, Catherine's link, printer, test parcel) |
| `/camera` | `web/camera.html` | laptop | QR camera test |
| `/controle` (port 8001 via the tunnel, or 8000 on the LAN) | `web/controle.html` | Catherine | the parcel check, one question at a time |
| `/sav` (port 8001 or 8000) | `web/sav.html` | Jay | types the last order number he checked |
| `/zoom.js` | `web/zoom.js` | all photo pages | shared photo viewer |
| `/fill`, `/ship`, `/view`, `/check` | `web/fill.html`, `ship.html`, `view.html`, `check.html` | nobody | pages of the automated line and of the first bench (before 2026-09-15); kept, not used (`software/SOFTWARE_PLAN.md` section 9, `software/HANDOFF_2026-09-18_controle.md`) |

The state of the bench lives on the server (`Poste`), not in a page: the laptop window and the
tablet both draw `GET /poste/etat` and redraw on every `{"topic": "poste"}` WebSocket message
(`web/poste.html` header comment). Open pages poll `GET /version` and reload themselves once when
the `build` hash of the served pages changes after a new Setup (`api._build_pages`,
`tests/test_poste_maj_page.js`, `tests/test_version_build.py`).

Why two places for one page: `getUserMedia` (the camera) only works in a secure context, which
`http://localhost` is and `http://192.168.x.x` is not, so the devices are plugged into the laptop and
the tablet is a touch display (`docs/EXPEDITION_SETUP_GUIDE.md` section 1).

---

## 5. Data flows

### 5.1 The label round (« Étiquettes du jour »), version A

"Version A" means the station pastes into the real sheet itself. It is active when the installed
`config.json` has `"allow_live_sheet": true`; otherwise the page falls back to "version B" where the
team pastes by hand and the station only reads (`api._etiquettes_setup`, `button.guard_copy`). Every
Setup since 2026-10-08 is built as version A with carrier labels on (`software/setups/versions.txt`:
"(version A, transporteur)").

```mermaid
sequenceDiagram
  autonumber
  actor Team as Team (laptop)
  participant Woo as WooCommerce admin
  participant Page as /etiquettes page
  participant API as Station API (api.py)
  participant Btn as label_button/button.py
  participant Sheet as Google Sheet Préparation
  participant Shop as WooCommerce REST + plugin
  participant Zebra as ZDesigner ETIQUETTE CBDOO
  participant Logi as Imprimante Logistique
  participant Exp as ZDesigner EXPÉDITION
  Team->>Woo: tick En cours orders whose État d'export is a dash, export XLSX to Downloads
  Page->>API: GET /etiquettes/export
  API->>Btn: find_export (newest one-tab xlsx with Order Number in A1)
  API-->>Page: export, new orders, proposed first bin, Jay's SAV check
  Team->>Page: Enter on the first bin
  Page->>API: POST /etiquettes (premier_bac)
  API->>Shop: check the export against the shop (read only)
  API->>Btn: run(): paste export + first bin
  Btn->>Sheet: write paste tab and first-bin tab
  Btn->>Sheet: read until stable (bins, report, KDO gifts, boxes)
  API->>API: write EXPORT ETIQUETTE.xlsx, dated copy, memo of printed orders
  API-->>Page: N labels for M orders, first and last bin
  Page->>API: POST /etiquettes/imprimer (step 3)
  API->>Zebra: one raw ZPL job (labels drawn as images)
  Page->>API: POST /listing/imprimer (step 4)
  API->>Logi: planning per poste, A4 landscape via GDI
  Page->>API: GET /transporteur/etat then POST /transporteur/imprimer (step 5)
  API->>Shop: do=make per order (books once), receives the carrier PDF
  API->>Exp: one print job, 92 percent, rotated 180 degrees
```

Details that matter (all in `software/cbdoo/api.py` and `label_button/button.py`):

- **Memo of printed orders**: `etiquettes_imprimees.json` beside the database. A second click on the
  same export only prepares orders not done yet (`button.drop_printed`); an order left out with
  « Continuer sans » is remembered per export file (`ecartees`).
- **The shop check** (`_verifier_site`): orders requested 100 at a time, plus open "processing"
  orders; differences block the paste and the page offers to continue without them. A shop that does
  not answer only warns.
- **Live notes**: when `woo.json` exists, the customer notes are read from the shop at the click and
  replace the export's (`button.with_live_notes`), so Jay's changes made after the download are on the
  stickers.
- **Missing fields**: when the sheet leaves a batch, category, name or weight empty, the page asks for
  it (`button.completer`); a missing batch or category is pre-filled from the last sticker this station
  printed for that product (`api._derniers_imprimes`, commit `958c2d2`).
- **Files written** in `Desktop\Étiquettes du jour\`: `EXPORT ETIQUETTE.xlsx` (tab `Feuil1`, the
  team's ZDesigner layout), `historique\YYYY-MM-DD HHMMSS EXPORT ETIQUETTE.xlsx` (dated copy) and
  `... planning.json` (the planning kept per export), `exports\` (raw WooCommerce exports archived),
  `journal.csv` (one line per order per click), `impressions.csv` (every sticker printed),
  `transporteur_journal.csv` (every carrier run), `etiquettes_a_la_main.csv` (stickers printed on
  demand).
- **Round state**: `tournee_du_jour.json` beside the database records which steps of today's round
  were printed, so a reloaded page or a rebooted laptop offers « Reprendre » (`_tournee_*`,
  `tests/test_tournee.py`).
- **Printers are found by name**: the doypack Zebra is the Windows queue whose name contains
  "ETIQUETTE" and "CBDOO" (`zpl.imprimante_equipe`), the carrier printer the queue containing
  "EXPÉDITION" (`transporteur.imprimante_expedition`), the planning printer the queue containing
  "Logistique" (`planning.imprimante_logistique`). Config keys `etiquettes_imprimante`,
  `transporteur_imprimante`, `planning_imprimante` override them. Details: [hardware.md](hardware.md),
  [configuration.md](configuration.md).

### 5.2 The carrier label (never booked twice)

The station never talks to a carrier. The WordPress plugin `software/wordpress/cbdoo-etiquettes-transporteur/`
runs, inside WordPress, the same code the team clicks by hand in wp-admin (Chronopost > Expédition,
WooCommerce > Colissimo, WooCommerce > GLS Étiquettes), so the tracking number, the customer's
tracking email and the "Terminée" status land where they always did (`etiquettes.php` header).

| Call (POST `https://cbdoo.fr/wp-admin/admin-post.php`, header `X-Cbdoo-Token`) | Effect |
|---|---|
| `action=cbdoo_label&do=status&order=A,B` | JSON per order: carrier, booked, tracking, status. Changes nothing. |
| `action=cbdoo_label&do=pdf&order=A` | the label already made, never books |
| `action=cbdoo_label&do=make&order=A` | books once if needed (lock + re-check), then returns the PDF with headers `X-Cbdoo-Carrier`, `X-Cbdoo-Tracking`, `X-Cbdoo-New` |

The station side is `software/cbdoo/transporteur.py` (`Boutique`, `imprimer`) and
`api.transporteur_imprimer`. The printer is found before anything is booked; a failure after the
carrier's web service is re-checked with `do=status` before the team is told « RÉSERVÉE »,
« PEUT-ÊTRE » or « rien de réservé ». The tablet's « Réimprimer l'étiquette transporteur »
(`POST /poste/etiquette-transporteur`) only ever reprints (`creer=False`). The plugin is only used
when `config.json` has `"transporteur": true` (`api._boutique_etiquettes`).

An older path, `software/cbdoo/carrier.py` (environment variables `CBDOO_WOO_URL` +
`CBDOO_LABEL_TOKEN`, Code Snippets endpoint), is still wired into the bench scan but is **off**
(nothing sets those variables on the bench). Do not confuse the two.

### 5.3 Packing one parcel at the bench

```mermaid
sequenceDiagram
  autonumber
  participant Sheet as Google Sheet
  participant Srv as Station (Poste, api.py)
  participant Lap as Laptop window /poste?appareils=1
  participant Tab as Tablet /poste
  participant Shop as WooCommerce REST
  participant Out as SQLite outbox poste_journal
  loop every 30 s
    Srv->>Sheet: commandes_de_la_feuille (bins, lines per bin, carrier, note)
    Srv->>Srv: upsert poste_commandes, lot = today
  end
  Lap->>Srv: bin QR via COM reader or POST /poste/scan
  Srv-->>Tab: WebSocket topic poste, parcel opened
  Srv->>Shop: read this order's customer note (Jay's changes)
  Tab->>Srv: POST /poste/coche/i for each product
  Tab->>Srv: POST /poste/compte/n (bags counted in the bin)
  Lap->>Srv: pedal press 1, POST /poste/pedale (parcel photo, light copy + original)
  Lap->>Srv: pedal press 2, POST /poste/pedale?etiquette_seule=1 (shipping label photo)
  Tab->>Srv: POST /poste/valider
  Srv->>Srv: e7 = validation time, into Catherine's queue
  Srv->>Out: row order-expedie (photos as file names)
  Srv-->>Tab: green screen, next bin
```

Rules enforced by `cbdoo/poste.py` (server side, so no page can bypass them):

- **One parcel at a time.** Another bin scanned while a parcel is open asks « Passer au bac X ? ».
- **The pedal is refused** until every line is ticked and the count is done
  (`Validez les produits de la commande d'abord !`, `Comptez les produits du bac d'abord !`).
- **« Valider » needs a photo** taken under the current note: if Jay changed the order after the
  photo, a new photo is required (`_photo_vue`). With a label camera configured, the second press is
  required too.
- **The bin comes from the sheet**, never from the station. A paste that reuses a bin still holding
  an unfinished order of an earlier paste moves that earlier paste out of the day (`_remplacer`),
  except parcels already photographed or set aside.
- **The day turn**: unfinished work of the last 4 days (`REPORT_JOURS`) is carried into today
  (`_reporter`), so nothing photographed and not validated is lost overnight.
- **« Ne part pas aujourd'hui »** records a reason (`Produit manquant`, `Autre`, `Parti à la main`)
  in `e10`; the journal gets a `-nepart` row, or `-main` for « Parti à la main ».
- **Jay's changes after the export** (lines « Ajouter 4 g X », « Retirer ... » in the WooCommerce
  customer note, grammar in `docs/CONTRAT_NOTE_COMMANDE.md`) show as a band on the tablet; an added
  bag can get its sticker from the tablet (`POST /poste/sav/etiquette/{i}`).
- The **camera QR loop** (`POST /poste/qr`, `cbdoo/qrcam.py`) ticks each line of the open order when
  its doypack QR (`<order>-<bag>/<n>-<product>`) is seen. Real stickers carry the QR only while
  « Contrôle des sachets par la caméra » is on (`/devices`, saved in `poste_options.json` beside the
  database); otherwise only the camera test labels do. While « Demander avant de cocher » is on (the
  default), the camera ticks nothing: all bags seen for 2 s, the tablet shows them against the order and
  asks « est-ce correct ? » (`POST /poste/camera-reponse`, one line in station.log per answer). « Non »
  leaves the parcel to the hand. Turned off, the camera ticks and closes the count by itself.

### 5.4 Catherine's remote check

```mermaid
sequenceDiagram
  autonumber
  actor C as Catherine (browser)
  participant CF as Cloudflare tunnel
  participant D as Port 8001 distant.Porte
  participant P as Poste (same process)
  participant T as Tablet /poste
  participant J as Journal outbox
  C->>CF: https /controle?k=key (once, then cookie cbdoo_cle for 1 year)
  CF->>D: http 127.0.0.1:8001
  D->>D: key ok and path allowed by pour_controle, else 403
  D->>P: GET /controle/etat (every 5 s plus WebSocket /ws)
  P-->>C: head of the queue, photos, current question
  C->>P: POST /controle/cocher per step (order, carrier, count, each product)
  alt OK at the recap
    C->>P: POST /controle/repondre OK
    P->>J: same row updated, Contrôle = OK
  else Erreur
    C->>P: POST /controle/erreur, /controle/choisir/i, /controle/note
    C->>P: POST /controle/repondre Erreur
    P-->>T: red band "ERREUR bac, commande, note"
    T->>P: POST /poste/corriger/e1, new photo, POST /poste/valider
    P->>P: prio = 1, corrige = 1, back at the head of her queue
  end
```

- Her queue (`Poste._file`): validated parcels with no verdict yet, corrected ones first, then
  oldest first. Her cursor lives in memory: a restart restarts her checklist on the same parcel and
  nothing is written before she answers (`software/HANDOFF_2026-09-18_controle.md`).
- The bench says « Catherine ne contrôle plus depuis ... » when her page has not asked anything
  through port 8001 for 10 minutes while parcels wait (`VEILLE_S`, `Poste._veille`), and « Le lien de
  Catherine est coupé depuis HH:MM » when the outside probe fails twice in a row (`api._veiller_lien`,
  `Poste.lien`).
- « Fin de journée » (`POST /poste/fin_journee`) tells her page that no more parcels come today; a
  late parcel or a new export reopens the day (`poste_jour` table).

### 5.5 The parcel journal (Google Sheet + Drive)

```mermaid
flowchart LR
  V["Valider / Ne part pas / verdict"] --> O["SQLite poste_journal (ref = order-expedie, -nepart or -main)"]
  O -- "Journal.run thread, oldest first, stops at first failure" --> P["POST journal_url, JSON with jeton and base64 light copies"]
  P --> G["Apps Script doPost (software/google/journal_colis.gs)"]
  G --> D["Drive: CBDOO - Journal des colis / Photos / day / order_bin.jpg and _etiquette.jpg"]
  G --> S["Sheet Journal des colis: tab per carrier (Colissimo, Chronopost, GLS, Autres) + Résumé"]
```

- Why an Apps Script: a Google service account has no Drive storage, so the robot cannot upload
  photos; the script runs as the Google account that deployed it (`software/cbdoo/journal.py`
  docstring, `software/HANDOFF_2026-09-15_bench_golive.md` section 7).
- One row per `ref`; a resend updates the same row and keeps the human-typed « Contrôle »
  (`tests/test_journal_gs.js`). Columns: Date, Heure, Commande, Bac, Transporteur, Statut, Produits,
  Articles, Cadeau, Photo, Photos prises, Raison, Contrôle, Note d'erreur, Réf (hidden), Photo étiquette
  (`ENTETES` in `journal_colis.gs`).
- The station sends the light copies (`.apercu.jpg`), the 4K originals stay on the laptop
  (`Journal.envoyer_tout`).
- Off when `journal_url` is missing from `config.json` (`journal_depuis_config`).

### 5.6 Jay's SAV check and the 18:00 recap

- **Jay** opens `/sav` and types the last order number he checked. It is stored with the time in
  `verification_sav.json` beside the database (last 50 entries). « Étiquettes du jour » then tells the
  team how many orders of its export Jay has not seen yet (`api.sav_poser`, `_sav_non_verifiees`).
  It informs, it never blocks.
- **The recap** (`software/cbdoo/recap.py`) is posted once a day after 18:00 to the Slack incoming
  webhook `recap_slack`: parcels finished per carrier, errors and corrections, parcels not checked by
  the pickup cut-off (default 14:00, `recap_controle_avant` in config or `recap_reglages.json`), parcels
  not shipped, parcels not validated. Without a webhook it writes `recap-YYYY-MM-DD.txt` in
  `Desktop\Étiquettes du jour\`. The day sent is remembered in `recap_envoye.txt`.

### 5.7 Monitoring and logs

- `logs\station-YYYY-MM-DD.log` (beside the database): everything the watchdog and servers print,
  UTF-8, dated, `?k=` keys masked, the station's own probes left out; `logs\evenements-YYYY-MM-DD.jsonl`:
  one JSON line per « Préparer » click (`software/cbdoo/logs.py`).
- One **health line** a minute: private memory, threads, sockets, journal backlog, last sheet
  reading, event-loop lateness, internet, Tailscale, Catherine's link (`api._ligne_sante`).
- `GET /version`: exe path, build time, Setup number (from the Inno uninstall registry key), pages
  hash, pid, start time, scanner status. It is the way to check which build really runs.
- `software/sonde_poste.ps1`: a read-only PowerShell probe to paste on the laptop when it is slow.

How to read them during an incident: [troubleshooting.md](troubleshooting.md), [it-runbook.md](it-runbook.md).

---

## 6. Remote access architecture

```mermaid
flowchart LR
  subgraph Laptop["Bench laptop"]
    A["FastAPI app (one instance in memory)"]
    P0["uvicorn 0.0.0.0:8000, no authentication"] --> A
    P1["uvicorn 127.0.0.1:8001"] --> G["distant.Porte: key check and path allow-list"] --> A
    CFD["Windows service Cloudflared"] --> P1
    TSF["Tailscale Funnel (tailscale funnel --bg 8001)"] -.-> P1
  end
  LAN["Tablet, laptop windows (warehouse LAN)"] --> P0
  Net["Internet: Catherine, Jay"] --> CFD
  Net -.-> TSF
```

- **Port 8000** listens on all interfaces, has **no authentication at all**, and is only reachable on
  the warehouse LAN; the installer opens TCP 8000 for the Windows "private" network profile only
  (`software/cbdoo-station.iss` `[Run]`). Anyone on that LAN can drive the bench.
- **Port 8001** listens on 127.0.0.1 only, so the only way in from outside is a tunnel. `distant.Porte`
  (raw ASGI) checks the key from `?k=` or a cookie with `secrets.compare_digest`, and only lets each key
  reach its own paths: Catherine's key (`cle_distante.txt`) opens `/controle`, `/controle/...`,
  `/zoom.js`, `/version`, the bench photos and `/ws` (`pour_controle`); Jay's key (`cle_sav.txt`) opens
  `/sav` and `/sav/...` (`pour_sav`). Everything else answers 403 `{"detail":"Lien invalide ou expire"}`.
  It also swallows the ASGI lifespan so the app's background threads are not started twice.
- **Keys** are drawn by `distant.cle()` the first time (`secrets.token_urlsafe(24)`) and stored beside
  the database. Rotating a key: delete the file and restart the station; the old link stops at once.
  The full link is shown on « Test du poste » card 6 (`GET /lien`). A link with `?k=` is a password:
  never send it in a screenshot (`software/HANDOFF_2026-09-20_controle_distant.md`).
- **Cloudflare tunnel** (since 2026-10-16): tunnel `poste-lumecav`, Windows service `Cloudflared` on the
  laptop, public hostname `LIEN_PUBLIC` in `software/cbdoo/api.py` routed to `http://127.0.0.1:8001`
  (commit `1023f95`; `feedback/TRACKER.md` T47). The tunnel's configuration lives in the Cloudflare
  account and in the service on the laptop, not in this repository; which account owns it is recorded
  in the `_HANDOVER` package.
- **Tailscale Funnel** (from 2026-09-20 to 2026-10-16 the primary path, now the spare): `tailscale funnel
  --bg 8001`, address found by `distant.adresse_funnel` (`tailscale serve status --json`). On 16 Oct its
  public DNS name vanished while `tailscale status` said online; that is why the link moved to Cloudflare
  and why the station now probes the link from outside (`tests/test_lien_catherine.py` docstring).

Procedures (restart the tunnel, rotate a key, restore Catherine's access): [remote-access.md](remote-access.md).

---

## 7. Data model

### 7.1 SQLite database `%LOCALAPPDATA%\CBDOO Station\cbdoo.db`

One file, WAL mode, opened with a 5 s busy timeout (`software/cbdoo/db.py` `connect`). Every write of
the bench and the journal commits or rolls back on its own. Tables are created with
`CREATE TABLE IF NOT EXISTS` at start-up and new columns are added by `poste._ajouter_colonnes`
(no migration tool). The column names `e1`...`e10` follow Lukas's field numbering of the bench mockup
(E1 order, E2 carrier, E3 products, E4 bin, E5 ticks, E6 photo, E7 time, E8 check, E9 error note,
E10 reason: `software/SOFTWARE_PLAN.md` section 9, `software/cbdoo/journal.py` docstring).

```mermaid
erDiagram
  poste_commandes ||--o{ poste_photos : "e1"
  poste_commandes ||--o| poste_numeros : "e1"
  poste_commandes ||--o{ poste_journal : "ref = e1-expedie, -nepart, -main"
  poste_photos ||--o| poste_photos : "de = parcel photo id of a label still"
  poste_commandes {
    TEXT e1 PK "order number"
    TEXT e2 "carrier sack"
    TEXT e4 "bin"
    TEXT lignes "JSON lines"
    TEXT coches "JSON ticks"
    INTEGER lot "day ordinal"
    TEXT e7 "first validation time"
    TEXT e10 "not shipped reason"
    TEXT e8 "check verdict"
    TEXT e9 "error note"
  }
  poste_photos {
    INTEGER id PK
    TEXT e1
    TEXT fichier
    TEXT prise
    INTEGER validee
    INTEGER de
    INTEGER sans_etiquette
    TEXT note
  }
  poste_numeros {
    TEXT e1 PK
    INTEGER n "last photo number"
  }
  poste_jour {
    TEXT jour PK
    TEXT fin
    TEXT commandes
  }
  poste_journal {
    TEXT ref PK
    TEXT charge "JSON for the script"
    TEXT envoye
    TEXT erreur
  }
```

`poste_commandes`, all columns (`software/cbdoo/poste.py` `SCHEMA` and `COLONNES_CONTROLE`):

| Column | Meaning |
|---|---|
| `e1` | order number (primary key) |
| `e2` | carrier sack: Colissimo, Chronopost, GLS, or the raw shipping title (`poste.transporteur`; a "(24h)" title counts as Chronopost, unconfirmed by CBDOO) |
| `e4` | bin, as the sheet gave it |
| `lignes` | JSON `[[name, variation, gift], ...]`, one line per unit |
| `coches` | JSON `[bool, ...]`, the ticks |
| `lot` | the day the sheet last listed the order (`date.toordinal()`); 0 = left the day |
| `e7` | time of the first validation (packed) |
| `e10`, `e10_jour` | « Ne part pas » reason and its day |
| `e8`, `e9`, `e8_a` | Catherine's verdict (NULL = in her queue, `OK`, `Erreur`), note, time |
| `file_t`, `prio`, `corrige` | when it entered her queue, 1 = corrected (front of queue), shown as « Corrigé » |
| `lu` | number of the sheet reading that last listed it |
| `attendu` | bags the packer must count (a box's bags one by one, a gift note one) |
| `note_export` | the customer note as the first paste carried it |
| `client` | customer name on the parcel (personal data) |
| `note_site`, `sav_coches`, `note_emballe` | the shop's note as last read, ticks of Jay's added bags, the note the parcel was packed with |
| `e9_sel` | JSON names of the products Catherine flagged |
| `titres` | JSON `[[place, bags], ...]`: a box's own label shown as a heading |

`poste_photos`: every press is kept; `validee` = the one validated; `de` links a shipping-label still
to its parcel photo; `sans_etiquette` 1 = label camera gave nothing, 2 = waiting for the second press;
`note` = the note the photo was taken under. Files are in `photos\` as `<order>_<n>.jpg`,
`<order>_<n>.apercu.jpg` (light copy for screens and Drive) and `<order>_<n>_etiquette[k].jpg`
(`Poste.pedale`, `api._PHOTO_POSTE`).

The same file also holds the tables of the **automated line** (`orders`, `order_lines`, `pouches`,
`bins`, `events`, `checks`, from `software/cbdoo/db.py`), created empty because the line service shares
the connection settings. The bench does not use them.

### 7.2 Small state files beside the database

| File | Written by | Content |
|---|---|---|
| `cle_distante.txt`, `cle_sav.txt` | `distant.cle` | Catherine's and Jay's keys (secrets) |
| `etiquettes_imprimees.json` | `button.mark_printed` | orders already prepared, last bin used, orders left out per export |
| `tournee_du_jour.json` | `api._tournee_noter` | today's label round and its steps |
| `verification_sav.json` | `api.sav_poser` | Jay's checks |
| `recap_envoye.txt`, `recap_reglages.json` | `recap.Recap` | last recap day, pickup cut-off |
| `transporteur_reglages.json` | `POST /transporteur/reglages` | carrier label size % and right shift |
| `etiquettes_reglages.json` | `POST /etiquettes/reglages` | doypack print shift |
| `printer.txt` | `/devices` printer card (`LineService.set_printer`) | target of the legacy ZPL path (unused by the label round) |
| `logs\` | `logs.py` | daily logs and event lines |
| `station.log` | builds before 2026-10-12 | old single log, left in place |

These files are why "settings set on a page" survive a new Setup while `config.json` does not
(`config.json` is overwritten by every Setup: `software/make_station_setup.py` docstring).

### 7.3 The Google Sheet "Préparation Commande" (read, and written in version A)

Tab names the code depends on (`label_button/button.py` `TABS`; renaming any of them breaks the station):

| Key | Tab | Use |
|---|---|---|
| `paste` | `Commande du jour - export commande -` (with the trailing " -") | where the export is pasted (A:AR, 44 columns) |
| `first_bin` | `Paramètre - 1er bac à définir` | first bin typed |
| `active_bins` | `Technical - liste des bacs` | active bins |
| `report` | `Report - Liste etiquettes` | one row per label (read as `A1:M`, `button.RESULT_RANGES`) |
| `kdo` | `Report - Liste etiquettes - KDO notes commande` | gift lines from notes (QUERY from A6) |
| `boxes` | `ContenuBox - pour étiquettes` | box catalogue |
| `order_bins` | `DB - Order / emplacement` | order to bin |

Also read: `Report note -Base de donnée produit -` (the product base pulled by IMPORTRANGE; batch,
VT, types, name, DDM: `button.PRODUCT_DB_TAB`, `read_products`) and the planning pivot
(`button.read_listing`). "The sheet stays the brain": the station never recalculates a bin, batch or
gift (`label_button/PLAN.md`).

---

## 8. External services and dependencies

| Service | Used for | How the station reaches it | Credential name and where it lives | If it fails |
|---|---|---|---|---|
| Google Sheets API | read the sheet every 30 s; paste in version A; product base | `googleapiclient` Sheets v4, one shared client per process (`button.sheets_api`) | service-account JSON `label_button/private/service_account.json` (gitignored; in the `_SECRETS` package). The service account lives in Saad's personal Google Cloud project (`software/HANDOFF_2026-09-15_bench_golive.md` section 5) | bench keeps its last reading; pages say « pas d'internet » (`button.SansInternet`) |
| WooCommerce REST API (cbdoo.fr) | website check, customer notes, Jay's number check | `WooClient` GET only (`cbdoo/woo.py`) | `url`, `key`, `secret` in `label_button/private/woo.json` (read-scoped key) | warning only, labels follow the export |
| WordPress plugin "CBDOO Étiquettes transporteur" | create and reprint carrier labels | POST `admin-post.php`, header `X-Cbdoo-Token` | `etiquettes_token` in `woo.json`, baked into the plugin zip by `software/make_plugin_zip.py` | step 5 explains per order; nothing booked twice |
| Carrier plugins in WordPress (Colissimo `lpc`, Chronopost, GLS) | the actual booking | only through the plugin above | carrier accounts in WordPress | n/a |
| Google Apps Script web app | parcel journal + Drive photos | POST JSON (`journal.poster`) | `journal_url`, `journal_jeton` in `config.json`; the script's own copy of the jeton is pasted by hand (`software/make_a_coller.py`) | outbox keeps rows, retried with back-off, footer says how many wait |
| Slack incoming webhook | 18:00 recap to #expedition | POST `{"text": ...}` | `recap_slack` in `config.json` | retried every 5 min; without a URL a text file is written |
| Cloudflare tunnel | Catherine's public link | service `Cloudflared` to 127.0.0.1:8001 | Cloudflare account (see `_HANDOVER`); keys in `cle_*.txt` | bench band « Le lien de Catherine est coupé depuis HH:MM »; spare: Tailscale |
| Tailscale Funnel | spare public link | `tailscale funnel --bg 8001` | Tailscale login on the laptop | probed every minute in the health line |
| Windows print spooler | the three printers | raw ZPL (`zpl.send_to` `windows:` targets), PDF rendered with pypdfium2, GDI for the planning (pywin32) | none | page shows « Rien n'est imprimé » |
| Chrome or Edge | the station windows | `--app` mode, profile `%LOCALAPPDATA%\cbdoo-station` | none | `CBDOO_BROWSER` names another browser |
| Fully Kiosk Browser | the tablet | start URL `http://<laptop LAN address>:8000/poste` | none | see [troubleshooting.md](troubleshooting.md) |
| AnyDesk | remote administration of the laptop | outside the software | AnyDesk account (see `_HANDOVER`) | n/a |

Configuration keys and environment variables, with defaults: [configuration.md](configuration.md).

---

## 9. Invariants (read before changing code)

1. **Never book a carrier parcel twice.** Only the plugin books (`do=make`), under its own lock, and
   only an order "En cours" without a label. A reprint never books (`creer=False`). Keep the JSON
   content-type guard on `/transporteur/imprimer` and `/poste/etiquette-transporteur`.
2. **Port 8001 stays loopback-only, behind `distant.Porte`.** Any new route Catherine's page needs must be
   added to `pour_controle` and covered in `software/tests/test_distant.py`. Never add authentication
   bypasses on 8001; never publish port 8000.
3. **The bench never waits for Google or the shop.** Sheet readings, note readings, the journal and
   the recap run in their own threads; the scan answers first (`Poste.scan`, `_verifier_sav` in a
   thread, `api._poste_pedale` uses `run_in_threadpool`).
4. **Background threads never die.** Every loop catches everything and logs (`Journal.run`,
   `Poste.suivre`, `_veiller_*`, `run_station.veiller`). A dead thread is a silent outage.
5. **One Google API client per process** (`button.sheets_api`), and one Sheets request at a time
   (httplib2 is not thread-safe). Building a client per call left about 25 MB of garbage each time
   and took the server to 1.9 GB on 2026-10-04 (comment above `sheets_api` in
   `label_button/button.py`).
6. **The sheet decides bins, batches and gifts**; the station reads them. Bins are never invented.
7. **A parcel cannot be validated without its photo**, and Catherine checks that photo. Do not add a
   « valider sans photo » path (`docs/2026-10-06_station_blockers.md` item 10).
8. **Data outside Program Files.** Anything that must survive an update goes beside the database, never
   in `{app}`.
9. **Nothing secret in git.** `label_button/config.json`, `label_button/private/`, `*.db`, logs, exports
   are gitignored (`.gitignore`); placeholders `__CBDOO_TOKEN__` and `__JETON__` are replaced only in
   files written to `label_button/private/`.
10. **Errors are words for the team.** A refused action raises `StationError`, which the API turns into
    HTTP 409 with a French message the pages show as is (`api._station_error`); a background failure is
    a state the page says, never a bare 500.

---

## 10. What is in the repository but not in production

The repository started as the software of a proposed automated filling line (scales, a check-and-seal
station "station 17", a gantry sorting pouches into bins). That line was never built
(`software/SOFTWARE_PLAN.md` sections 3 and 7, `docs/EXPEDITION_SETUP_GUIDE.md` scope note). Its code
is still served by the same app: `cbdoo/service.py`, `domain.py`, `db.py`, `scales.py`, `gantry.py`,
`sim.py`, `woo.py`, `carrier.py`, the routes `/orders`, `/session/compose`, `/print/queue`,
`/station/*`, `/bin/*`, `/ship/*`, `/check/*`, `/intake*`, `/held`, `/scale*`, `/pouch/*`, `/events`, and
`software/firmware/station17/`. Section 7A of `SOFTWARE_PLAN.md` states the filling station does not
work on real hardware. Treat these as legacy; [codebase.md](codebase.md) marks them.

Known open problems of the live station are listed in `docs/2026-10-06_station_blockers.md` (its
"Open" statuses were not all updated after later fixes) and in `feedback/TRACKER.md` (gitignored; the
`_HANDOVER` copy stops at row T30 of 13 Oct, rows T31 to T47 were only on Saad's PC on 16 Oct).
