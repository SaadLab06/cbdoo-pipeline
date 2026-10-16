# Architecture

This repo has three architectures: the **live station** (section 1), the **automated line's
control software** as designed (section 2), and the **design toolchain** that produces the
drawings and documents (section 3). The station's own deep version is
[../station/architecture.md](../station/architecture.md).

## 1. The live station

### 1.1 Components

| Component | Code | Runs on |
|---|---|---|
| Station server (FastAPI + uvicorn, one process) | `software/cbdoo/api.py` and the modules it imports | Bench laptop, port 8000 (LAN) and port 8001 (127.0.0.1 only) |
| Watchdog | `software/run_station.py --service` | Bench laptop, started at Windows log-on by the installer's Startup shortcut |
| Bench window (scanner, pedal, cameras) | `software/web/poste.html` opened as `/poste?appareils=1` in Chrome/Edge `--app` mode, own profile `%LOCALAPPDATA%\cbdoo-station` | Bench laptop |
| Tablet screen | Same page, `http://<laptop>:8000/poste`, in Fully Kiosk Browser | Android tablet on the Wi-Fi |
| Label button « Étiquettes du jour » | `software/web/etiquettes.html` + `label_button/button.py` (imported by the server) | Bench laptop |
| Install check « Vérifier les appareils » ("Test du poste") | `software/web/devices.html` | Bench laptop |
| Catherine's check | `software/web/controle.html`, served on port 8001 behind her key | Her browser in the Philippines |
| Jay's SAV page | `software/web/sav.html`, port 8001 behind his key | His browser |
| Port 8001 door | `software/cbdoo/distant.py` (`Porte`, key in a cookie after the first `?k=` visit) | Inside the server process |
| Shop plugin | `software/wordpress/cbdoo-etiquettes-transporteur/` | cbdoo.fr (WordPress) |
| Parcel journal script | `software/google/journal_colis.gs` | Google Apps Script web app |
| Installer | `software/cbdoo-station.spec` (PyInstaller one-folder) + `software/cbdoo-station.iss` (Inno Setup 6) | Built on a dev PC, run on the laptop |

### 1.2 Runtime topology

```mermaid
flowchart LR
    subgraph LAPTOP["Bench laptop (Windows), LUMECAV"]
        WD["cbdoo-station.exe --service<br/>(watchdog, Startup shortcut)"]
        SRV["cbdoo-station.exe server<br/>FastAPI, port 8000 on 0.0.0.0<br/>port 8001 on 127.0.0.1"]
        WIN["Chrome/Edge --app window<br/>/poste?appareils=1, /etiquettes, /devices"]
        DATA[("%LOCALAPPDATA%/CBDOO Station<br/>cbdoo.db, photos, logs, keys")]
        OUT[("Desktop/Étiquettes du jour<br/>EXPORT ETIQUETTE.xlsx, journals,<br/>historique, exports")]
        CF["Windows service Cloudflared<br/>tunnel poste-lumecav"]
        TS["Tailscale + Funnel (spare)"]
        WD -->|starts, restarts| SRV
        WIN <-->|HTTP + WebSocket /ws| SRV
        SRV --- DATA
        SRV --- OUT
        CF -->|127.0.0.1:8001| SRV
        TS -->|127.0.0.1:8001| SRV
    end
    subgraph USB["USB devices on the laptop"]
        SCAN["Scanner Eyoyo EY-5500<br/>(USB COM, or keyboard)"]
        PED["Foot pedal PCsensor (F13)"]
        CAM["2 cameras (parcel, label)"]
    end
    subgraph PRN["Windows print queues on the laptop<br/>(cable or network: unverified)"]
        ZEB["ZDesigner ETIQUETTE CBDOO:<br/>doypack labels"]
        EXP["ZDesigner EXPÉDITION:<br/>carrier labels"]
        LOG["Imprimante Logistique:<br/>A4 planning"]
    end
    TAB["Tablet, Fully Kiosk<br/>http://laptop:8000/poste"]
    CATH["Catherine (Philippines)<br/>/controle?k=..."]
    JAY["Jay /sav?k=..."]
    SCAN --> SRV
    PED --> WIN
    PED -.global hot key.-> SRV
    CAM --> WIN
    SRV --> ZEB
    SRV --> EXP
    SRV --> LOG
    TAB <-->|Wi-Fi LAN, port 8000| SRV
    CATH -->|HTTPS| CFE["Cloudflare edge"] --> CF
    JAY -->|HTTPS, link from /lien| CFE
    JAY -.->|older Funnel link, if he still uses it| TSE["Tailscale Funnel edge"] --> TS
```

Notes on the diagram, each from the code:

- The scanner in USB COM mode is read by the server itself (`software/cbdoo/douchette.py`, config
  `douchette_port`); in keyboard mode it types into the bench window instead.
- The pedal is a keyboard sending F13. Since 2026-10-13 the server registers F13 as a Windows global
  hot key and tells the bench window over the WebSocket, so the pedal works whatever window is in
  front (`software/cbdoo/pedale_globale.py`, config `pedale_globale`).
- Cameras need a secure context, which `http://localhost` is and a LAN address is not, so every
  device lives on the laptop and the tablet is a touch screen on the same state
  (`software/SOFTWARE_PLAN.md` section 7D, `software/web/poste.html` header).
- Jay's link is documented on the Tailscale Funnel host (`software/cbdoo/distant.py` docstring), but
  `GET /lien` (`software/cbdoo/api.py` `lien()`) builds `url_sav` on the same host as Catherine's
  `url`, which in the installed exe is the Cloudflare host (`_hote_public()`), and the tunnel forwards
  every path to port 8001. So the link that `/devices` card 6 « Copier le lien de Jay » copies today is
  the Cloudflare one. Whether Jay was sent that new link, or still uses a Funnel link: unverified.
- The printers are reached as Windows print queues found by a word in their name
  (`software/cbdoo/zpl.py`, `transporteur.py`, `planning.py`); the software does not care whether a
  printer is on USB or on the network.

### 1.3 Data flows

**Labels round (« Étiquettes du jour »)**

```mermaid
sequenceDiagram
    participant T as Team (laptop)
    participant P as /etiquettes page
    participant S as Station server
    participant W as WooCommerce (cbdoo.fr)
    participant G as Google Sheet "Préparation Commande"
    participant Z as Printers
    T->>W: Export the day's orders (XLSX) by hand
    T->>P: « Préparer » (first bin)
    P->>S: POST /etiquettes
    S->>W: read each order's current note, check the orders exist (REST read key, woo.json)
    S->>G: paste the export + first bin (version A only, service account)
    G-->>S: bins, label lines, boxes, gift notes (tabs read by label_button/button.py)
    S->>S: apply Jay's CRM lines, drop the sheet's echoes, write EXPORT ETIQUETTE.xlsx + journal.csv
    S->>Z: doypack stickers to the Zebra (ZPL image, RAW queue)
    S->>Z: planning to "Imprimante Logistique" (A4, GDI)
    S->>W: carrier labels: POST admin-post.php action=cbdoo_label, header X-Cbdoo-Token
    W-->>S: carrier PDF (created once per order by the shop's own carrier plugin)
    S->>Z: PDF rendered and printed on "ZDesigner EXPÉDITION"
```

Sources: `label_button/button.py` docstring and `TABS`, `software/cbdoo/api.py` (`POST /etiquettes`
and the `/etiquettes/*`, `/listing/*`, `/transporteur/*` routes), `software/cbdoo/transporteur.py`,
`software/cbdoo/planning.py`, `software/cbdoo/zpl.py`, `docs/CONTRAT_NOTE_COMMANDE.md`. The round's
progress is saved in `tournee_du_jour.json` so « Reprendre là où j'en étais » survives a restart
(commit ae5c2d7).

**One parcel at the bench**

```mermaid
sequenceDiagram
    participant K as Packer
    participant L as Laptop window
    participant T as Tablet
    participant S as Station server
    participant G as Google Sheet
    participant J as Journal (Apps Script)
    participant C as Catherine
    K->>S: scan bin QR (COM port or keyboard)
    S->>G: read orders if the bin is unknown (at most every 10 s)
    S-->>T: order lines (WebSocket message 'poste', then GET /poste/etat)
    K->>T: tick each product
    K->>L: press pedal (F13)
    L->>S: photos (parcel + label camera) POST /poste/pedale
    K->>T: « Valider la photo »
    S->>S: poste_commandes.e7 set, photo validated
    S->>J: outbox row (SQLite poste_journal), sender thread POSTs photo + row
    S-->>C: parcel enters her queue (/controle/etat, oldest first)
    C->>S: OK or Erreur (+ products, note) on port 8001
    S-->>T: red band « Erreur » until corrected and re-photographed
```

Sources: `software/cbdoo/poste.py` (tables and state), `software/cbdoo/api.py` (`/poste/*`,
`/controle/*`), `software/cbdoo/journal.py`, `software/SOFTWARE_PLAN.md` section 9.

**Other flows**

| Flow | How | Source |
|---|---|---|
| 18:00 recap | Server posts the day's summary to Slack #expedition via an incoming webhook (`recap_slack`); a station started after 18:00 sends it at start-up the same day; without a webhook it writes a text file in `Desktop\Étiquettes du jour` | `software/cbdoo/recap.py` |
| Catherine's link watchdog | Once a minute, `GET https://<public host>/version` with her key in a cookie; healthy only if this process's pid answers; two misses in a row before the bench says « coupé »; reports the Cloudflared service state | `software/cbdoo/api.py` `_veiller_lien`, commit 1023f95 |
| Open pages after an update | Pages poll `/version` and reload themselves once when a new Setup is detected and the bench is free | commit d8db638, `software/web/poste.html` |
| Note changes after the export | The bench re-reads the shop's note every 60 s; a new CRM line shows as a red band and its sticker is printed from the bench | `docs/CONTRAT_NOTE_COMMANDE.md` |
| Day turn | Parcels not finished on an earlier day stay on the bench until done; a parcel packed on an earlier day says « déjà emballée le JJ/MM à HH:MM » | commits 9b8df5b, bfd0bdb |

### 1.4 External services and how they are called

| Service | Called by | How | Credential (name only) |
|---|---|---|---|
| Google Sheets API (live sheet, product base via IMPORTRANGE inside it) | `label_button/button.py` | `googleapiclient` `build("sheets", "v4")` with a service account | `label_button/private/service_account.json`; sheet ID in `config.json` `spreadsheet_id` |
| WooCommerce REST (cbdoo.fr) | `software/cbdoo/api.py` website check, `software/cbdoo/woo.py` (line only) | HTTPS, read-scoped key | `label_button/private/woo.json` `url`, `key`, `secret` |
| WordPress plugin "CBDOO Étiquettes transporteur" | `software/cbdoo/transporteur.py` | `POST /wp-admin/admin-post.php`, `action=cbdoo_label`, header `X-Cbdoo-Token` | `etiquettes_token` in `woo.json`, baked into the plugin zip |
| Google Apps Script web app (journal) | `software/cbdoo/journal.py` | HTTPS POST JSON with `jeton`; script writes the sheet row and Drive photo as the deploying account | `journal_url`, `journal_jeton` in `config.json` |
| Slack incoming webhook | `software/cbdoo/recap.py` | HTTPS POST | `recap_slack` in `config.json` |
| Cloudflare named tunnel | Windows service Cloudflared on the laptop | Outbound tunnel to Cloudflare; public hostname routed to `http://127.0.0.1:8001` | Tunnel token used once by `cloudflared service install` (Cloudflare dashboard); kept by the service on the laptop |
| Tailscale Funnel (spare) | Tailscale on the laptop | `tailscale funnel --bg 8001` | The tailnet login on the laptop |
| CRM (Jay) | Not called by the station | Writes the WooCommerce order note the station parses | Repo `france-cbdoo/cbdoo-crm-sav` |
| AnyDesk | People, not code | Remote desktop to the laptop | AnyDesk account |

### 1.5 Storage and data model

Everything is local to the bench laptop. There is no server database and no backup
(no backup code exists in `software/cbdoo/` or `software/run_station.py`).

`%LOCALAPPDATA%\CBDOO Station\` (set by `run_station.py` `main()`; an update or uninstall never touches it):

| File | Content |
|---|---|
| `cbdoo.db` (+ `-wal`, `-shm`) | SQLite, WAL mode. Station tables `poste_commandes` (one row per order: `e1` order, `e2` carrier, `e4` bin, `lignes` JSON, `coches`, `lot` day, `e7` validated at, `e10` reason, `e8`/`e9` Catherine's verdict and note, plus later columns added at start-up by `_ajouter_colonnes`), `poste_photos`, `poste_numeros`, `poste_jour` (« Fin de journée »), `poste_journal` (journal outbox). Line tables `orders`, `order_lines`, `pouches`, `bins`, `events` (append-only), `checks` (`software/cbdoo/db.py`) |
| `photos\` | Parcel and label photos, `<order>_<n>.jpg` plus `.apercu.jpg` light copies |
| `logs\station-YYYY-MM-DD.log` | One UTF-8 log a day, Catherine's key masked (`software/cbdoo/logs.py`) |
| `logs\evenements-YYYY-MM-DD.jsonl` | One JSON line per « Préparer les étiquettes » click |
| `printer.txt` | Printer chosen on `/devices` |
| `cle_distante.txt`, `cle_sav.txt` | Catherine's and Jay's keys (a new one is drawn when the file is missing) |
| `etiquettes_imprimees.json`, `verification_sav.json`, `tournee_du_jour.json`, `etiquettes_reglages.json`, `transporteur_reglages.json`, `recap_reglages.json`, `recap_envoye.txt` | Memos and page settings (`software/cbdoo/api.py`) |

`Desktop\Étiquettes du jour\` (config `etiquettes_dir`): `EXPORT ETIQUETTE.xlsx`, `journal.csv`
(one line per order of the run), `impressions.csv` (every sticker printed), `etiquettes_a_la_main.csv`,
`transporteur_journal.csv` (carrier outcomes), `historique\` (dated copies and kept plannings),
`exports\` (each raw WooCommerce export).

Google side: the parcel journal sheet (tabs Colissimo, Chronopost, GLS, Autres, Résumé) and the Drive
folder "CBDOO - Journal des colis" with dated photo sub-folders
(`software/HANDOFF_2026-09-15_bench_golive.md` section 7).

## 2. The automated line (designed, not built)

### 2.1 The pouch state machine

Enforced in code (`software/cbdoo/domain.py` `TRANSITIONS`, checked on every write by `db.py`):

```mermaid
stateDiagram-v2
    [*] --> PRINTED
    PRINTED --> PILED
    PRINTED --> MISPRINT
    PILED --> PRINT_VERIFIED
    PILED --> MISPRINT
    PRINT_VERIFIED --> FILLED
    PRINT_VERIFIED --> MISPRINT
    FILLED --> WEIGHED_OK
    FILLED --> WEIGHED_REJECT
    WEIGHED_REJECT --> FILLED
    WEIGHED_REJECT --> REJECTED
    WEIGHED_OK --> SEALED
    SEALED --> SORTED
    SORTED --> SHIPPED
    SHIPPED --> [*]
    MISPRINT --> [*]
    REJECTED --> [*]
```

### 2.2 Control topology (Top Room version)

From `docs/TOPROOM_CONTROL_AND_SOFTWARE.md` section 1: a star around one PC, nothing talks to
anything else.

```mermaid
flowchart TD
    WOO["WooCommerce"] -->|"poll (cbdoo/woo.py)<br/>n8n in the early plan"| PC
    PC["PC: FastAPI + SQLite<br/>cbdoo.api / service / domain<br/>decides verdicts, bins, status"]
    TABS["Tablets (fill / ship)"] <-->|WebSocket| PC
    BAL["0.01 g balance(s)"] -->|"RS232/USB, scales.py bridge"| PC
    A["ESP32-A (station17.ino pattern)<br/>belts, pushers, photo-eyes, QR"] <-->|"HTTP: /station/arrive, /station/doublecheck,<br/>/station/seal, GET /scale/name"| PC
    PC -->|"telnet G-code (gantry.py)"| B["ESP32-B: FluidNC on MKS DLC32<br/>X-Y gantry + bucket servo"]
    STOP["E-stop (hard-wired to driver enable)"] -.-> A
    STOP -.-> B
```

Rules recorded there and in `software/README.md` "Design notes": the verdict lives on the PC (a
tolerance change is a config edit, not a reflash); station 17 fails closed (no network means reject);
no MQTT broker (FastAPI WebSocket carries the messages); SQLite with hand-written SQL, no ORM.

### 2.3 Line service API (exists in `software/cbdoo/api.py`)

`POST /orders`, `/session/compose`, `/print/queue`, `/station/verify`, `/station/misprint`,
`/station/tare`, `/station/fill/live`, `/station/fill/confirm`, `/station/doublecheck`, `/station/seal`,
`/station/sort`; `GET /bin/{bin_id}`, `/pouch/{qr}`, `/events`, `/scale/{name}` (plain text for the
ESP32), `/scales`, `/intake`, `/held`; pages `/fill`, `/ship`, `/view`, `/check`. The Top Room design
adds two routes that do not exist yet: `POST /station/arrive` and `GET /gantry/ready`
(`docs/TOPROOM_CONTROL_AND_SOFTWARE.md` section 5).

## 3. The design toolchain

```mermaid
flowchart LR
    PJ["3d/engine/params.json<br/>(human decisions, rev G)"] --> LP["3d/engine/lineparams.py<br/>12 layout checks"]
    LP --> PS["3d/engine/params.scad<br/>(generated)"]
    PS --> BL["3d/blocks/*.scad, 3d/line/*.scad"]
    BL --> OS["OpenSCAD CLI<br/>renders PNG"]
    BJ["3d/blockN/params.json"] --> BP["bNparams.py<br/>(imports lineparams)"]
    BP --> DR["drawing.py -> GA .svg"]
    BP --> GU["guide.py -> Blueprint .html"]
    BP --> RS["render_steps.py -> renders/"]
    LP --> MA["blueprint/master.py -> CBDOO_Line_Master.html"]
    GU --> MP["blueprint/make_pdfs.mjs (Playwright)"]
    MA --> MP
    MP --> BPDF["blueprint/pdf/*.pdf"]
    SC["scripts/*.py<br/>reportlab, python-docx, PyMuPDF, svglib, segno"] --> OUTS["pdf/, svg/, png/, docs/*.docx, xlsx/"]
    RG["Proposals/revG/*.html"] --> TP["topdf.cjs (Playwright)"] --> RPDF["CBDOO_revG_proposal.pdf"]
```

Sources: `3d/CLAUDE.md`, `3d/engine/lineparams.py` docstring, `blueprint/master.py`,
`blueprint/make_pdfs.mjs`, `Proposals/revG/HANDOFF.md`, script docstrings. The OpenSCAD CLI was at
`E:/OpenSCAD/openscad.exe` on Saad's machine (`Proposals/revG/HANDOFF.md`). `3d/sample/render.py`
uses Blender's `bpy` (the CV-100 reference template, read-only).
