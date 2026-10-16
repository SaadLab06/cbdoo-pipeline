# Station configuration and credentials

Every setting the expedition station ("Poste d'expédition") reads, where each one lives, which
credential unlocks what, which account owns it, and what to rotate or move after Saad leaves.

> **No secret value is written anywhere in this page.** It gives names, file paths and owners only.
> Credential files are on the bench PC, on the build machine, and in the offline handover package
> `_HANDOVER` (`_HANDOVER/_SECRETS/CBDOO-LUMECAV-SECRETS.zip`, under `cbdoo-pipeline/...` paths).
> Logins that are not files (Cloudflare, Tailscale, AnyDesk, Slack, WordPress, Google) must be
> handed over by Saad or the account holder.

State described: 16 Oct 2026. The bench PC runs Setup `2026.10.16.1312 lien-cloudflare`, built from
`cbdoo-pipeline` commit 1023f95 on branch `setup3/integration` (`software/setups/versions.txt`;
installed at 15:32 France time per `feedback/TRACKER.md`, log of 2026-10-16).

Related pages: [README.md](README.md) (index), [architecture.md](architecture.md),
[remote-access.md](remote-access.md), [hardware.md](hardware.md), [it-runbook.md](it-runbook.md),
[development.md](development.md), [troubleshooting.md](troubleshooting.md).

## Contents

- [0. Rules that bite (read first)](#0-rules-that-bite-read-first)
- [1. Map: where every setting lives](#1-map-where-every-setting-lives)
- [2. `label_button/config.json`, key by key](#2-label_buttonconfigjson-key-by-key)
- [3. The `label_button/private/` folder](#3-the-label_buttonprivate-folder)
- [4. Files beside the database](#4-files-beside-the-database)
- [5. Output and input folders](#5-output-and-input-folders)
- [6. Environment variables](#6-environment-variables)
- [7. Command-line flags](#7-command-line-flags)
- [8. Windows settings on the bench PC](#8-windows-settings-on-the-bench-pc)
- [9. Settings outside the bench PC](#9-settings-outside-the-bench-pc)
- [10. Built-in constants (code changes, not settings)](#10-built-in-constants-code-changes-not-settings)
- [11. Credentials and accounts register](#11-credentials-and-accounts-register)
- [12. What to rotate or move after Saad leaves](#12-what-to-rotate-or-move-after-saad-leaves)
- [13. Configuration recipes](#13-configuration-recipes)
- [14. Which repo has which version of these settings](#14-which-repo-has-which-version-of-these-settings)
- [15. Unverified points](#15-unverified-points)
- [16. Sources](#16-sources)

---

## 0. Rules that bite (read first)

These are the invariants a person or an AI agent must respect before changing any setting.

1. **Every Setup overwrites the installed `config.json` and the keys.** `CBDOO-Station-Setup.exe`
   copies the config it was built with to `C:\Program Files\CBDOO Station\label_button\config.json`,
   plus `label_button\private\service_account.json` and (if present) `label_button\private\woo.json`
   (`software/cbdoo-station.iss`, section `[Files]`). A hand edit of those files on the bench PC works
   until the next Setup, then it is gone (`software/make_station_setup.py`, comment on `--version-a`:
   "a switch set by hand on the laptop dies at the next Setup unless the Setup carries it too").
   Permanent change = edit `label_button/private/config_live.json` on the build machine, then build and
   install a new Setup.
2. **Settings made on the pages win over `config.json` and survive every Setup.** The doypack print
   offset, the carrier-label size and offset, and the recap cut-off time are stored in small JSON files
   beside the database (section 4). They are read after `config.json` and override it
   (`software/cbdoo/api.py` `_decalage_sachets`, `_reglages`; `software/cbdoo/recap.py` `controle_avant`).
3. **The data folder is never touched by a Setup.** `%LOCALAPPDATA%\CBDOO Station` (database, photos,
   logs, Catherine's and Jay's keys, page settings) survives updates and uninstalls
   (`software/cbdoo-station.iss` header comment; `software/run_station.py` `main()`).
4. **`config.json` must be valid JSON, saved as UTF-8 without a BOM.** The station reads it with
   `json.loads(path.read_text(encoding="utf-8"))` (`api.py` `_cfg_etiquettes`, `poste.py`
   `source_depuis_config`, `journal.py` `journal_depuis_config`); Python's JSON reader refuses a leading
   BOM. A broken file makes the bench fail on every start: the watchdog comment in
   `software/run_station.py` (`Veille.tour`) names "a 500 from a bad config.json" as the case a restart
   cannot cure. Windows PowerShell 5.1 saves files with a BOM (`software/cbdoo/recap.py`, comment in
   `controle_avant`), so do not write `config.json` with PowerShell; use an editor that saves "UTF-8"
   without BOM, and check the JSON before restarting.
5. **Two keys are production switches.** `"allow_live_sheet": true` lets « Étiquettes du jour » paste
   into the real Google Sheet ("version A"). `"transporteur": true` lets the station book **real, paid**
   carrier parcels through the shop. `make_station_setup.py` refuses to build unless `--version-a` and
   `--transporteur` match these two keys exactly.
6. **`make_station_setup.py` does not rebuild the program.** It wraps whatever is in
   `software/dist/cbdoo-station/`. Rebuild with PyInstaller first, or the Setup ships the old exe (this
   happened four times on 13 Oct; `software/setups/versions.txt`, line starting `!!`).
7. **Never set `CBDOO_*` environment variables system-wide on the bench PC.** The installed station only
   sets `CBDOO_DB` and `CBDOO_PHOTOS` with `os.environ.setdefault` (`run_station.py` `main()`), so a value
   already present in Windows would win and move the database somewhere else. The one documented
   exception is a temporary `CBDOO_PORT_DISTANT=0` to close the outside door
   ([remote-access.md, 7.5](remote-access.md#75-close-the-outside-door-entirely)); remove it afterwards.
8. **Catherine's and Jay's keys are the passwords of the outside door.** The full link (`...?k=<key>`)
   opens the page. Never screenshot card 6 of « Vérifier les appareils », never paste the full link into
   a ticket, a doc or a chat log (`software/HANDOFF_2026-09-20_controle_distant.md`, "Une règle").
   The station masks `?k=` in its own logs (`software/cbdoo/logs.py` `masquer`).
9. **After rotating the Google key, the WooCommerce key or `etiquettes_token`, old Setups are no longer
   safe rollbacks.** Each Setup in `software/setups/` carries the keys it was built with (rule 1), so
   installing an older one puts the revoked keys back. This follows from `cbdoo-station.iss` `[Files]`;
   it has not been tried. To roll back code after a rotation, rebuild the old commit with the new
   `label_button/private/` files.

---

## 1. Map: where every setting lives

| Where | What it holds | Survives a new Setup? | In git? |
|---|---|---|---|
| Build machine: `label_button/private/config_live.json` | the production config (installed as `config.json`) | it is the source of every Setup | no (gitignored) |
| Build machine: `label_button/private/service_account.json`, `woo.json` | Google key; shop key and plugin token | source of every Setup | no |
| Build machine: `label_button/config.json` | Saad's **test** config, pointing at his "Copy of" sheet (`allow_live_sheet` false, no journal, recap or carrier keys) | n/a | no; not in the `_SECRETS` zip either: recreate it from `label_button/config.example.json` (section 13) |
| Bench PC: `C:\Program Files\CBDOO Station\label_button\config.json` | the config the station reads | **no, overwritten** | n/a |
| Bench PC: `C:\Program Files\CBDOO Station\label_button\private\` | `service_account.json`, `woo.json` | **no, overwritten** | n/a |
| Bench PC: `%LOCALAPPDATA%\CBDOO Station\` | database, photos, logs, keys of port 8001, page settings | yes | n/a |
| Bench PC: `%LOCALAPPDATA%\cbdoo-station\` | the station's own Chrome or Edge profile (camera permission) | yes | n/a |
| Bench PC: `%USERPROFILE%\Desktop\Étiquettes du jour\` | label files, history, raw exports, carrier journal | yes | n/a |
| Bench PC: Windows | firewall rule, startup shortcut, services `Cloudflared` and `Tailscale`, uninstall registry key | yes | n/a |
| Tablet | Fully Kiosk Browser "Start URL" | yes | n/a |
| Livebox router | the bench PC's LAN address (no fixed lease yet) | n/a | n/a |
| Cloud dashboards | Cloudflare tunnel route, Tailscale Funnel, Google sharing, Apps Script deployment, Slack app, WordPress plugin | n/a | n/a |
| `_HANDOVER/_SECRETS/CBDOO-LUMECAV-SECRETS.zip` | copies of every `label_button/private/` file and the old key copies under `software/History/` | n/a | no |

How a setting travels from the build machine to the bench:

```mermaid
flowchart LR
  subgraph BUILD["Build machine (developer PC, Windows)"]
    CL["label_button/private/config_live.json"]
    SA["label_button/private/service_account.json"]
    WJ["label_button/private/woo.json"]
    PI["python -m PyInstaller cbdoo-station.spec"]
    MS["python make_station_setup.py --config ../label_button/private/config_live.json --version-a --transporteur --nom NAME"]
  end
  PI --> MS
  CL --> MS
  SA --> MS
  WJ --> MS
  MS --> SETUP["CBDOO-Station-Setup.exe<br/>(also archived in software/setups/)"]
  subgraph BENCH["Bench PC at LUMECAV"]
    PF["C:/Program Files/CBDOO Station/<br/>cbdoo-station.exe, _internal/,<br/>label_button/config.json + private/"]
    LA["%LOCALAPPDATA%/CBDOO Station/<br/>cbdoo.db, photos/, logs/, cle_*.txt, *_reglages.json"]
  end
  SETUP -->|"overwrites at every install"| PF
  SETUP -.->|"never touches"| LA
  PAGES["Pages: Étiquettes du jour, Vérifier les appareils"] -->|"print offsets, printer, recap cut-off"| LA
```

---

## 2. `label_button/config.json`, key by key

### 2.1 Which file is read, and when

- **Installed station:** `<folder of cbdoo-station.exe>\label_button\config.json`, that is
  `C:\Program Files\CBDOO Station\label_button\config.json` (`api.py` `_config_feuille`).
- **From source:** `<repo root>/label_button/config.json` (same function: two folders above
  `software/cbdoo/api.py`).
- **Override:** the environment variable `CBDOO_FEUILLE` names another file. The key file
  (`credentials`) and `private\woo.json` are then looked for next to **that** file
  (`api.py` `_boutique`, `_boutique_etiquettes`).
- The label button's own command line (`label_button/button.py`) reads `label_button/config.json`, or
  `--config <path>`.
- One file serves both tools on purpose: "one place for both tools" (`poste.py` `source_depuis_config`).

Most keys are read again at each use (`api.py` `_cfg_etiquettes` opens the file each time). A few are
read **once, when the station starts**, so changing them needs « Redémarrer le poste »:

| Read at start-up only | Read at each use |
|---|---|
| `douchette_port`, `pedale_globale` (station start, `api.py` lifespan) | `spreadsheet_id`, `credentials`, `allow_live_sheet`, `box_suffixes` for « Préparer les étiquettes » (`_etiquettes_setup`, each click) |
| `spreadsheet_id`, `credentials`, `box_suffixes` for the **bench's** reading of the sheet (`_poste()` builds the bench once) | printers and print offsets, `etiquettes_dir`, `downloads` |
| `journal_url`, `journal_jeton` (the journal sender is built once in `_poste()`) | `transporteur` for the label round (`_boutique_etiquettes`, each call) |
| whether the tablet shows « Réimprimer l'étiquette transporteur » (`transporteur_actif`, set when the bench is built) | `recap_slack`, `recap_controle_avant` (each recap check, every 5 minutes) |
| `private\woo.json` for the bench's readers of Jay's notes (`_note_site`, `_notes_site`, built once in `_poste()`) | `private\woo.json` for « Étiquettes du jour » (shop check, live notes) and the carrier labels (`_boutique`, `_boutique_etiquettes`, each call) |
| whether the outside check of Catherine's link runs at all (`lien_public` empty means no thread) | the host the outside check probes (`_hote_public`, each probe) |

When in doubt, restart after any edit.

### 2.2 Google Sheet and the label round

| Key | Type | Default when absent | Read by | What it does |
|---|---|---|---|---|
| `spreadsheet_id` | string | none: required | `api.py` `_etiquettes_setup`; `poste.py` `source_depuis_config`; `button.py` `main` | ID of the Google Sheet the station reads and (version A) pastes into. Live value: CBDOO's sheet "Préparation Commande - Template - Version OK". Missing: « Étiquettes du jour » says « feuille non configurée » or « pas d'ID de feuille », and the bench has no orders. |
| `credentials` | string (path) | `private/service_account.json` | same | Path of the Google service-account key, **relative to the folder of `config.json`**. `make_station_setup.py` refuses any other value. |
| `allow_live_sheet` | bool | `false` | `button.guard_copy`, `api.py` `_etiquettes_setup`, `_version_connue` | `true` = version A: the button pastes the export into the real sheet. `false` = it only writes to a sheet whose title starts with "Copy of" or "Copie de"; on the real sheet the page falls back to version B (the team pastes by hand, the station only reads). Live: `true`. Needs the robot shared as **Editor** on the sheet (`label_button/PLAN.md`, "Version A in the station"). |
| `box_suffixes` | object `{box title: code}` | built-in `BOX_CODES` in `button.py`, else initials | `button.build_labels`, via `api.py` and `poste.py` | Code typed after the bin on a box's label (for example `C26.BSD`). Live value has two entries: `BOX SIGNATURE` and `BOX DÉCOUVERTE`. Wins over `BOX_CODES`. |
| `downloads` | string (folder) | `%USERPROFILE%\Downloads` | `api.py` `_downloads`; `button.py` | Where « Étiquettes du jour » looks for the newest WooCommerce export. Live: empty, so Downloads. |
| `out_dir` | string (folder) | `out` (that is `label_button/out`) | `button.py` command line only | Output folder of the button **when run from the command line**. The station ignores it and uses `etiquettes_dir`. |
| `etiquettes_dir` | string (folder) | `%USERPROFILE%\Desktop\Étiquettes du jour` | `api.py` `_etiquettes_out` | Where the station writes `EXPORT ETIQUETTE.xlsx`, `historique\`, `exports\`, the CSV journals and the recap file (section 5). Not set in the live config. |

### 2.3 Shop and carrier labels

| Key | Type | Default | Read by | What it does |
|---|---|---|---|---|
| `transporteur` | bool | `false` | `api.py` `_boutique_etiquettes`; `make_station_setup.py` | `true` = the station creates and prints Colissimo, Chronopost and GLS labels through the shop plugin "CBDOO Étiquettes transporteur". **Each creation books a real, paid parcel.** Also needs `label_button\private\woo.json` with `url` and an `etiquettes_token` of 20 characters or more (`transporteur.py` `depuis_woo_json`), otherwise the carrier block is hidden. Live: `true`; every Setup since 2026-10-08 is built "version A, transporteur" (`setups/versions.txt`). |
| `transporteur_imprimante` | string | the Windows printer queue whose name contains `EXPÉDITION` (accent ignored), on the bench "ZDesigner EXPEDITION" | `transporteur.py` `imprimante_expedition` | Printer of the carrier labels. Set it only if the queue is renamed. |
| `transporteur_echelle` | number | `0.92` | `api.py` `_reglages` | Size of the carrier PDF on the 98 mm roll (share of the largest size that fits). The page value in `transporteur_reglages.json` wins. |
| `transporteur_rotation` | int (degrees) | `180` | `api.py` (carrier print) | Rotation of the carrier label. |
| `transporteur_decalage_mm` | `[across, along]` mm | `[3.0, 0]` | `api.py` `_reglages` and carrier print | Shift of the carrier label. The "across" value set on the page (`droite_mm` in `transporteur_reglages.json`) wins. |

The shop address and the keys are **not** in `config.json`: they are in `label_button\private\woo.json`
(section 3).

### 2.4 Doypack labels and the planning printer

| Key | Type | Default | Read by | What it does |
|---|---|---|---|---|
| `etiquettes_imprimante` | string | the Windows queue whose name contains both `etiquette` and `cbdoo` (accents ignored), for example "ZDesigner ETIQUETTE CBDOO" | `zpl.py` `imprimante_equipe` | Printer of the doypack stickers. A name without `:` becomes `windows:<name>`. If no queue matches, printing says « Imprimante Zebra introuvable sur ce PC ... Ajoutez "etiquettes_imprimante" » (`api.py` `_imprimer_sachets`). |
| `etiquettes_dpi` | int | the driver's resolution, else `203` | `api.py` `_stock_equipe`; `zpl.py` `dpi_du_pilote` | Printer resolution used to draw the sticker. |
| `etiquettes_decalage_mm` | `[right, down]` mm | `[3.0, 0.0]` (`zpl.DECALAGE_SACHETS_MM`) | `api.py` `_decalage_sachets` | Where the print sits on the pre-printed stock. The page value in `etiquettes_reglages.json` wins. |
| `etiquettes_vitesse` | int | `3` | `api.py` `_imprimer_sachets` | Print speed sent to the Zebra (the team's ZebraDesigner setting, `zpl.py` `build_etiquettes_sachets`). |
| `etiquettes_contraste` | int 0 to 30 | `30` | same | Darkness (`~SD` command). |
| `planning_imprimante` | string | the Windows queue whose name contains `logistique`, for example "Imprimante Logistique" | `planning.py` `imprimante_logistique` | A4 printer of the order planning (picking list per poste). |

See [hardware.md, section 7.2](hardware.md#72-print-position-adjustments-for-the-person-in-charge) for
how the team adjusts print positions on the page, and
[section 7.3](hardware.md#73-check-page-card-7-imprimante-is-not-these-printers) for why card 7 of the
check page is a different printer setting.

### 2.5 Parcel journal and daily recap

| Key | Type | Default | Read by | What it does |
|---|---|---|---|---|
| `journal_url` | string (URL) | absent = journal off | `journal.py` `journal_depuis_config` | URL of the Apps Script web app that writes one row per parcel to the "Journal des colis" sheet and uploads the photos to Drive. **Treat as confidential**: together with `journal_jeton` it lets anyone write rows. |
| `journal_jeton` | string | `""` | same | Shared secret checked by the script (`software/google/journal_colis.gs`, `const JETON`). Must equal the value baked into the deployed script. |
| `recap_slack` | string (URL) | absent = recap written to a file | `recap.py` `Recap.tour` | Slack incoming-webhook URL for the 18:00 recap in `#expedition`. **Secret**: anyone with it can post in the channel. Without it the recap goes to `<etiquettes_dir>\recap-YYYY-MM-DD.txt`. |
| `recap_controle_avant` | string `"HH:MM"` (also `"14h40"`) | `14:00` | `recap.py` `controle_avant` | Cut-off of the recap line « Pas contrôlés à ... ». `recap_reglages.json` beside the database wins (section 4). Invalid values are ignored. |

### 2.6 Catherine's public link

| Key | Type | Default | Read by | What it does |
|---|---|---|---|---|
| `lien_public` | string (host) | `controle.lume33.cloud` in the installed exe (`api.py` constant `LIEN_PUBLIC`); empty when run from source | `api.py` `_hote_public` | Host of Catherine's main link (the Cloudflare tunnel). Used by `/lien`, card 6 of « Vérifier les appareils », and the once-a-minute outside check. `https://` and a trailing `/` are stripped. `""` turns the outside check off. Not set in the live config. Exists only from commit 1023f95 (section 14). Details: [remote-access.md, section 3.4](remote-access.md#34-settings-and-invariants-for-developers-and-agents). |

### 2.7 Bench input devices

| Key | Type | Default | Read by | What it does |
|---|---|---|---|---|
| `douchette_port` | string or `false` | `"auto"` in the installed exe, `""` (off) from source | `api.py` lifespan; `douchette.py` | Scanner in USB COM mode. `"COM5"` names the port; `"auto"` (or missing in the exe) takes the PC's only USB serial port and looks again every 5 s; `""` or `false` turns the serial reader off (keyboard mode only). `/version` field `douchette` says which mode is live. Setup of the scanner: [hardware.md, section 4.3](hardware.md#43-put-the-eyoyo-ey-5500p-into-usb-com-mode-once). |
| `pedale_globale` | bool | `true` in the installed exe, `false` from source | `api.py` lifespan; `pedale_globale.py` | Registers the pedal key F13 as a Windows hot key, so the pedal works whichever window is in front. `false` = the pedal only works while the bench window is in front. |

### 2.8 The live configuration today (key names only)

`label_button/private/config_live.json` on Saad's build machine (copy in the `_SECRETS` zip) contains
exactly these keys: `spreadsheet_id`, `credentials` (`private/service_account.json`), `downloads`
(empty), `out_dir` (`out`), `box_suffixes` (two boxes), `journal_jeton`, `journal_url`,
`allow_live_sheet` (`true`), `recap_slack`, `transporteur` (`true`). Every other key in this section
is at its default. Checked by listing the file's key names on 2026-10-16.

### 2.9 Example with placeholder values

```json
{
  "spreadsheet_id": "PASTE-THE-SHEET-ID",
  "credentials": "private/service_account.json",
  "downloads": "",
  "out_dir": "out",
  "allow_live_sheet": false,
  "transporteur": false,
  "box_suffixes": { "BOX SIGNATURE": "s", "BOX DÉCOUVERTE": "d" },
  "journal_url": "",
  "journal_jeton": "",
  "recap_slack": ""
}
```

`label_button/config.example.json` in the repo is the minimal version (no journal, recap or carrier
keys). Never commit a real `config.json`: `label_button/config.json` and `label_button/private/` are
gitignored (root `.gitignore`).

---

## 3. The `label_button/private/` folder

Gitignored everywhere. On the bench PC only `service_account.json` and `woo.json` are installed
(`C:\Program Files\CBDOO Station\label_button\private\`). Copies of all of them:
`_HANDOVER/_SECRETS/CBDOO-LUMECAV-SECRETS.zip`, path `cbdoo-pipeline/label_button/private/`.

| File | Fields (names only) | Used for | Made by |
|---|---|---|---|
| `service_account.json` | `type`, `project_id`, `private_key_id`, `private_key`, `client_email`, `client_id`, `auth_uri`, `token_uri`, `auth_provider_x509_cert_url`, `client_x509_cert_url`, `universe_domain` | the "robot" Google identity that reads and writes the sheet | Google Cloud console, Keys > Add key > JSON (`label_button/PLAN.md`, section B) |
| `woo.json` | `url`, `key`, `secret`, `etiquettes_token` | `url`+`key`+`secret`: WooCommerce REST access to cbdoo.fr (customer notes, order checks); `url`+`etiquettes_token`: the shop plugin that creates carrier labels | key and secret: WooCommerce admin; token: `software/make_plugin_zip.py` (creates one if missing or shorter than 20 characters) |
| `config_live.json` | see section 2.8 | the production config, installed as `config.json` | by hand |
| `journal_colis_A_COLLER.gs` | the Apps Script with the real `JETON` line | paste into the Apps Script project | `software/make_a_coller.py` |
| `cbdoo-etiquettes-transporteur.zip` | the WordPress plugin with the real token in `etiquettes.php` | upload in wp-admin | `software/make_plugin_zip.py` |
| `sheet_downloads/`, `from_lukas/` | downloaded sheets and the team's label files | tests only; contain customer data | by hand |

How `woo.json` is used:

- The shop is read only through `url`, `key`, `secret` (`api.py` `_boutique`; `woo.py` `WooClient`,
  "Read-only REST client. Only ever GETs orders"). The station never writes to WooCommerce through the
  REST API. It reads customer notes (Jay's changes) and order data for the check of each export.
- `WooClient._get` sends the key and the secret as the query parameters `consumer_key` and
  `consumer_secret` of `https://cbdoo.fr/wp-json/wc/v3/...`. A full request URL copied from a debugger
  or a proxy log therefore contains the key: never paste one.
- `etiquettes_token` is sent as the HTTP header `X-Cbdoo-Token` to
  `https://cbdoo.fr/wp-admin/admin-post.php` with `action=cbdoo_label`
  (`software/wordpress/cbdoo-etiquettes-transporteur/etiquettes.php`). The plugin answers 403
  « Clé du poste absente ou fausse. » when the token differs, or when the installed plugin still has
  the placeholder `__CBDOO_TOKEN__`.
- The token exists in **three places that must match**: `woo.json` on the build machine, the Setup
  installed on the bench, and the plugin file `etiquettes.php` on cbdoo.fr.

---

## 4. Files beside the database

Folder: `%LOCALAPPDATA%\CBDOO Station\` on the bench PC (for the Windows account that runs the station).
From source, the folder of `CBDOO_DB` (section 6). A Setup never touches this folder. Deeper
description: [architecture.md, section 7.2](architecture.md#72-small-state-files-beside-the-database).

| File | What it is | Written by | If deleted |
|---|---|---|---|
| `cbdoo.db` (+ `cbdoo.db-wal`, `cbdoo.db-shm`) | SQLite: parcels, ticks, journal outbox, line tables | the station | **all bench history lost.** No backup exists (`_HANDOVER/CBDOO-LUMECAV/README.md`, "Outside the zips"). |
| `photos\` | parcel and carrier-label photos | the station | photos lost (copies of validated ones are in the Drive journal) |
| `logs\station-YYYY-MM-DD.log` | one log a day, UTF-8, dated lines, `?k=` keys masked | server and watchdog (`cbdoo/logs.py`) | safe |
| `logs\evenements-YYYY-MM-DD.jsonl` | one JSON line per « Préparer les étiquettes » click | `cbdoo/logs.py` | safe |
| `station.log` | the old single log (before 12 Oct 2026); may contain Catherine's full link | old builds | safe, and better deleted after rotating her key |
| `cle_distante.txt` | **Catherine's key** (opens `/controle` on port 8001) | drawn by `distant.cle()` when missing | a new key is drawn at the next start; her old link stops working |
| `cle_sav.txt` | **Jay's key** (opens `/sav` only) | same | same for Jay |
| `printer.txt` | printer target of the old "line service" (card 7 « Imprimante » of the check page) | `/devices` page (`LineService.set_printer`) | falls back to `CBDOO_PRINTER` or `tcp://192.168.1.50:9100` (`service.py` `Config`). Not used by the bench today (see [hardware.md, 7.3](hardware.md#73-check-page-card-7-imprimante-is-not-these-printers)). |
| `etiquettes_imprimees.json` | which orders already had their doypack labels made (stops a second click on the same export) | label round | the next click could produce the same orders again |
| `tournee_du_jour.json` | today's label round, for « Reprendre là où j'en étais » after a restart | label round | resume offer lost for today |
| `etiquettes_reglages.json` | doypack offset set on the page: `droite_mm`, `bas_mm` | « Étiquettes du jour » page (`/etiquettes/reglages`) | back to `etiquettes_decalage_mm` or the default |
| `transporteur_reglages.json` | carrier label size (`taille`, %) and `droite_mm` set on the page | `/transporteur/reglages` | back to config or defaults |
| `recap_reglages.json` | `{"controle_avant": "HH:MM"}` | by hand (no page writes it) | back to `recap_controle_avant` or 14:00 |
| `recap_envoye.txt` | date of the last recap sent | recap thread | a recap may be sent again the same day |
| `verification_sav.json` | the last order Jay marked as checked on `/sav` | `/sav` page | Jay retypes it |

---

## 5. Output and input folders

| Folder | Content | Notes |
|---|---|---|
| `%USERPROFILE%\Downloads` (or `downloads`) | WooCommerce exports `orders-YYYY-MM-DD-HH-MM-SS.xlsx` that the team downloads | read by « Étiquettes du jour »: it takes the newest one |
| `<etiquettes_dir>\EXPORT ETIQUETTE.xlsx` | the current label file (team's layout, tab `Feuil1`) | replaced at each click |
| `<etiquettes_dir>\historique\` | dated copies `YYYY-MM-DD HHMMSS EXPORT ETIQUETTE.xlsx` and `... planning.json` | used by « Réimprimer une ancienne commande » (40 newest) |
| `<etiquettes_dir>\exports\` | a copy of each raw export a click read | **customer personal data** (names, addresses) |
| `<etiquettes_dir>\journal.csv` | one line per order per click | |
| `<etiquettes_dir>\impressions.csv` | when each sticker was printed | |
| `<etiquettes_dir>\etiquettes_a_la_main.csv` | stickers made with « Imprimer une étiquette produit » | |
| `<etiquettes_dir>\transporteur_journal.csv` | every carrier-label attempt and result | |
| `<etiquettes_dir>\recap-YYYY-MM-DD.txt` | the 18:00 recap when `recap_slack` is not set | |

`<etiquettes_dir>` defaults to `%USERPROFILE%\Desktop\Étiquettes du jour` (`api.py` `_etiquettes_out`).
Nothing prunes these folders or the photos (`docs/2026-10-06_station_blockers.md`, blocker 25).

---

## 6. Environment variables

The installed station needs **none** set by hand. All are read with `os.environ` / `os.getenv`
(full grep of `software/` on 2026-10-16).

| Variable | Default | Read in | Set on the bench by | Effect |
|---|---|---|---|---|
| `CBDOO_DB` | `cbdoo.db` in the current folder (`service.py`); `data/cbdoo.db` for the key and log paths (`distant.py`, `logs.py`) | `service.Config.from_env`, `distant.fichier_cle`, `logs.dossier`, several `api.py` paths | `run_station.py` `main()`: `%LOCALAPPDATA%\CBDOO Station\cbdoo.db` when started with `--app`, `--service` or `--redemarrer` | the database; **its folder is the data folder** for keys, logs and page settings. From source, set it, or the database and the keys end up in different folders. |
| `CBDOO_PHOTOS` | `photos` | `service.Config.from_env` | same, `%LOCALAPPDATA%\CBDOO Station\photos` | photo folder |
| `CBDOO_LOGS` | `<folder of CBDOO_DB>\logs` | `logs.dossier` (`logs.ENV`) | the `--service` watchdog sets it for the server it starts | log folder; when set, the process writes to the day's file instead of the console |
| `CBDOO_PORT` | `8000` | `run_station.py` | not set | LAN port (tablet, bench window). The firewall rule is for 8000 only. |
| `CBDOO_PORT_DISTANT` | `8001` | `run_station.py` `porte_distante`; `api.py` `/lien`, `/controle/etat` | not set | loopback port behind the keys, published by Cloudflare and Tailscale. `0` turns it off (used by `tests/e2e_service_exe.py`). |
| `CBDOO_BROWSER` | Chrome, then Edge, in their usual install paths | `run_station.py` `open_window` | not set | browser for the station windows |
| `CBDOO_FEUILLE` | `<exe folder>\label_button\config.json` | `api.py` `_config_feuille` | not set | use another `config.json` (its folder also holds `private\`) |
| `CBDOO_PRINTER` | `printer.txt`, else `tcp://192.168.1.50:9100` | `service.py` | not set | printer of the old line service (not the bench printers) |
| `CBDOO_SCALES` | none | `api.py` `_scale_ports_from_env` | not set | automated line only, for example `1=COM3:kern,2=COM4:radwag` |
| `CBDOO_GANTRY_HOST` | `192.168.1.60` | `service.py` | not set | automated line only |
| `CBDOO_DRY_RUN` | off | `service.py` | not set | automated line: stub printer and gantry |
| `CBDOO_BIN_UNITS` | `1` | `service.py` | not set | automated line: number of shelving units |
| `CBDOO_WOO_URL`, `CBDOO_WOO_KEY`, `CBDOO_WOO_SECRET`, `CBDOO_WOO_POLL_SECONDS` | unset, `60` | `woo.py` `from_env` | **must stay unset** | order poller of the automated line (imports paid orders into the line tables) |
| `CBDOO_LABEL_TOKEN`, `CBDOO_LABEL_TIMEOUT` (with `CBDOO_WOO_URL`) | unset | `carrier.py` `from_env` | **must stay unset** | an older carrier-label path through `wp-json/cbdoo/v1/label`, an endpoint that was replaced by the plugin and is not on the shop (`software/desktop/start-expedition.bat` still mentions it in comments) |
| `LOCALAPPDATA`, `WINDIR` | Windows | `run_station.py`, `zpl.py` | Windows | data root; fonts folder for drawing stickers. The exe smoke tests point `LOCALAPPDATA` at a scratch folder. |

---

## 7. Command-line flags

### 7.1 `cbdoo-station.exe` (or `python software/run_station.py`)

| Command | Who runs it | Does |
|---|---|---|
| `cbdoo-station.exe` | the watchdog, the smoke tests | serves only (ports 8000 and 8001), no window |
| `cbdoo-station.exe --app` | icon « Poste d'expédition » | data in `%LOCALAPPDATA%\CBDOO Station`; opens `/poste?appareils=1` in an app window. If the station already answers, it only opens the window. If a `--service` watchdog runs (in the first 10 minutes after Windows starts or after log-on it waits up to 30 s for one), it waits for the watchdog's server and serves nothing itself. Only when no watchdog runs does it start a server of its own (`run_station.py` `main`, `attendre_veille`) |
| `cbdoo-station.exe --app /etiquettes` | icon « Étiquettes du jour » | same, opens the labels page |
| `cbdoo-station.exe --app /devices` | icon « Vérifier les appareils » | same, opens the check page (heading « Test du poste d'expédition », window title « CBDOO : test du poste ») |
| `cbdoo-station.exe --service` | Windows Startup shortcut "CBDOO Station" | the watchdog: no window, one per log-on (named mutex), probes `/poste/etat` every 5 s, restarts a server silent for 60 s after 3 missed probes, doubles the wait up to 600 s when restarts cure nothing |
| `cbdoo-station.exe --redemarrer` | icon « Redémarrer le poste » | asks for confirmation, stops only the `cbdoo-station.exe` holding port 8000, lets the watchdog start a new one (or starts `--service`), waits up to 90 s and says the result |

Source: `software/run_station.py` docstring, `Veille`, `redemarrer`, `main`; `software/cbdoo-station.iss`
`[Icons]`.

### 7.2 Build and maintenance scripts (build machine)

| Command | Flags | Notes |
|---|---|---|
| `python -m PyInstaller cbdoo-station.spec --noconfirm --clean` (in `software/`) | none | builds `software/dist/cbdoo-station/`. About 9 minutes. Edit the spec, never regenerate it (`software/README.md`). The spec is on `cbdoo-pipeline` `setup3/integration` and, since 16 Oct, on `cbdoo-station` `main`; not on `cbdoo-pipeline` `main` (section 14). |
| `python tests/e2e_poste_exe.py` (in `software/`) | none | smoke test of the built exe; every line must say PASS |
| `python make_station_setup.py` (in `software/`) | `--config PATH` (default `../label_button/config.json`, which is the **test** config: always pass `../label_button/private/config_live.json` for production), `--version-a` (must equal `allow_live_sheet`), `--transporteur` (must equal `transporteur`), `--nom NAME` (short name in `setups/`) | needs Inno Setup 6 at `C:\Program Files (x86)\Inno Setup 6\ISCC.exe`; writes `software/CBDOO-Station-Setup.exe`, a copy `software/setups/CBDOO-Station-Setup <version> <nom>.exe` and a line in `setups/versions.txt` (version `YYYY.MM.DD.HHMM`, commit, subject, flags, "+ uncommitted changes", "+ not in git: ..."). |
| `python software/make_plugin_zip.py` | none | writes `label_button/private/cbdoo-etiquettes-transporteur.zip` with the token from `woo.json` (creates the token if missing or under 20 characters) |
| `python software/make_a_coller.py` | `--config PATH` (default `label_button/private/config_live.json`), `--demo` (self-test) | writes `label_button/private/journal_colis_A_COLLER.gs` with the real `journal_jeton`, replacing only the declaration line |
| `python label_button/button.py` | `--export [FILE]`, `--first-bin A11`, `--offline [FILE]`, `--who` (prints the robot's e-mail address), `--listing`, `--config PATH`, `--out DIR` | the label button outside the station; `--who` is how you learn which address to share the sheet with |
| `python -m cbdoo.transporteur etat|pdf|creer ORDER... [--save FILE] [--woo PATH]` (in `software/`) | | `etat` and `pdf` change nothing; **`creer` books a real, paid parcel** if none exists |
| `python -m cbdoo.zpl printers` / `python -m cbdoo.zpl test --to TARGET` (in `software/`) | | lists Windows printer queues; prints a test label (`software/README.md`, "Before going live") |

---

## 8. Windows settings on the bench PC

Most are made by the Setup (`software/cbdoo-station.iss`). Admin rights are needed once per install,
for the firewall rule.

| Setting | Value | Made by |
|---|---|---|
| Install folder | `C:\Program Files\CBDOO Station\` (`cbdoo-station.exe`, `_internal\`, `label_button\`) | Setup |
| Desktop and Start-menu icons | « Poste d'expédition » (`--app`), « Étiquettes du jour » (`--app /etiquettes`), « Vérifier les appareils » (`--app /devices`), « Redémarrer le poste » (`--redemarrer`) | Setup |
| Startup shortcut (all users) | "CBDOO Station" runs `--service` at every log-on | Setup |
| Firewall rule | "CBDOO Station": inbound TCP 8000, **Private** network profile only | Setup (deleted and recreated at each install) |
| Uninstall registry key | `{8F3C2A51-6D1E-4B7A-9C2F-CBD000057A71}_is1`, value `DisplayVersion` = the Setup version; `/version` returns it as `setup` | Setup |
| Station browser profile | `%LOCALAPPDATA%\cbdoo-station` (Chrome or Edge, remembers the camera permission) | first `--app` start |
| Windows service `Cloudflared` | runs the tunnel `poste-lumecav` that publishes `controle.lume33.cloud` to `http://127.0.0.1:8001` | installed by hand on 2026-10-16 (`cloudflared.exe service install <token>`); the token is stored by that service on the PC |
| Windows service `Tailscale` | signed in, machine name `logistique`; Funnel on port 8001 (`tailscale funnel --bg 8001`, persists across reboots) | installed by hand; spare link |
| Power options | the PC must not sleep while Catherine works (`software/HANDOFF_2026-09-20_controle_distant.md`) | by hand; see [hardware.md, 9.3](hardware.md#93-laptop-power-settings-required) |
| Time zone | France (logs are in France time; WhatsApp and `feedback/TRACKER.md` use Algeria time, one hour behind until 25 Oct) | Windows |
| AnyDesk | installed, for remote admin | by hand; see [remote-access.md, section 9](remote-access.md#9-admin-access-to-the-bench-pc-anydesk) |

Python is **not** installed on the bench PC; the exe carries everything (`software/README.md`).

---

## 9. Settings outside the bench PC

| Where | Setting | Value or rule | Details |
|---|---|---|---|
| Tablet (Fully Kiosk Browser) | **Start URL** in Fully's Settings (the address bar alone resets at reboot) | `http://<bench PC LAN address>:8000/poste`; since 9 Oct the bench PC is `192.168.1.12` (it was `.11` before a Livebox restart) | [hardware.md, section 3.4](hardware.md#34-set-up-a-tablet-new-tablet-reset-tablet-or-new-address); `feedback/TRACKER.md` T01 and log 2026-10-12 23:10 |
| Livebox (warehouse router) | DHCP reservation (fixed lease on the bench PC's MAC), random MAC off, Ethernet if possible | **not done yet** (T01). Needs the Livebox admin password, on site | [hardware.md, section 8.3](hardware.md#83-give-the-laptop-a-fixed-address-to-do-on-site) |
| Cloudflare (account `Contactexoboost@...`) | zone `lume33.cloud` (nameservers moved from Hostinger on 2026-10-16), records `lume33.cloud` and `www` kept grey (DNS only) for the Lumecav CRM; tunnel `poste-lumecav`, route `controle.lume33.cloud` to `http://127.0.0.1:8001` | **Changing the zone affects the Lumecav CRM at `https://lume33.cloud`** | `feedback/TRACKER.md` T47; [remote-access.md, section 8](remote-access.md#8-rebuilding-the-cloudflare-tunnel-from-scratch) |
| Tailscale admin console (login `production.cbdoo@...`) | HTTPS and Funnel allowed; "Disable key expiry" on the machine `logistique` (asked in `HANDOFF_2026-09-20_controle_distant.md`; whether done: unverified) | spare link only since 16 Oct | [remote-access.md, section 2.5](remote-access.md#25-the-spare-tailscale-funnel) |
| Google Sheet "Préparation Commande - Template - Version OK" (CBDOO's) | the robot's address shared as **Editor** (version A pastes) | Saad also has Editor access | `label_button/PLAN.md`; `software/HANDOFF_2026-09-15_bench_golive.md` section 3 |
| Google product base sheet | read by the station only through the live sheet's `IMPORTRANGE` tab `Report note -Base de donnée produit -` (`button.py` `PRODUCT_DB_TAB`); a product base sheet is linked from the labels page (`software/web/etiquettes.html`, constant `BASE_PRODUITS`). The import keeps only the master rows whose **column A checkbox is ticked** (`where Col1 = TRUE`): an unticked product silently disappears from the labels (the Solero case of 15 Oct, session transcript of 2026-10-16) | the station's robot cannot change the master file (403 in the 16 Oct session; "robot is Viewer", T43) | owner unverified (Saad asked Michal to edit it) |
| Google Apps Script "CBDOO - Journal des colis" | Deploy > Web app, Execute as "Me", Who has access "Anyone"; Script Properties hold the sheet and folder IDs | deployed from **Saad's personal Gmail** | `software/google/journal_colis.gs` header |
| Slack | an app with Incoming Webhooks on, posting to channel `#expedition` in the company workspace | Saad's instructions of 2026-09-29 (session transcript) named the app « CBDOO Expédition »; its real name and who created it: unverified (the live config has a `recap_slack` URL, so a webhook exists) | workspace owner unverified |
| WordPress / WooCommerce, cbdoo.fr | plugin "CBDOO Étiquettes transporteur" 1.0.0 active; a REST API key (Read is enough) whose key and secret are in `woo.json` | wp-admin admin: per `_HANDOVER/CBDOO-LUMECAV/README.md` the admin e-mail is at the agency Taketik; Saad's own WP user unverified | `software/wordpress/cbdoo-etiquettes-transporteur/` |
| Pedal (PCsensor) | programmed to send **F13** with the PCsensor FootSwitch tool | stored in the pedal | [hardware.md, section 5.2](hardware.md#52-program-the-pedal-to-send-f13-new-pedal-or-a-pedal-that-sends-the-wrong-key) |
| Scanner (Eyoyo EY-5500) | **USB COM** mode from the paper manual's code, then unplug and replug. The image `png/Eyoyo_EY5500_USB_COM_HD.png` is wrong (the scanner typed it as text, T42) | stored in the scanner | [hardware.md, section 4.3](hardware.md#43-put-the-eyoyo-ey-5500p-into-usb-com-mode-once) |
| Windows printer queue names | the station finds printers by name: `ETIQUETTE`+`CBDOO` (doypack Zebra), `EXPÉDITION` (carrier Zebra), `Logistique` (A4 planning) | rename a queue and printing stops unless the matching `*_imprimante` key is set | section 2.4 |

---

## 10. Built-in constants (code changes, not settings)

Changing any of these means editing code, running the tests, building a new exe and a new Setup
(see [development.md](development.md)).

| Constant | Value | File |
|---|---|---|
| Recap time | 18:00 (`HEURE = 18`) | `software/cbdoo/recap.py` |
| Recap retry | every 300 s | `recap.py` `Recap.run` |
| Watchdog probe, silence, max pause | every 5 s; `RATES = 3`, `PANNE_S = 60`, `PAUSE_MAX = 600` | `software/run_station.py` |
| « Redémarrer le poste » wait | `REDEMARRAGE_S = 90` | `run_station.py` |
| `--app` wait for the watchdog after boot | `ATTENTE_VEILLE_S = 30` within `DEMARRAGE_S = 600` of log-on | `run_station.py` |
| Port 8001 restart backoff | 5 s doubling to 300 s | `run_station.py` `garder_ouverte` |
| Health line and outside link check | every 60 s (`SANTE_S`); probe timeout 15 s (`LIEN_S`); 2 misses before « coupé » (`LIEN_RATES`) | `software/cbdoo/api.py` |
| Catherine's main host | `LIEN_PUBLIC = "controle.lume33.cloud"` (overridable by `lien_public`) | `api.py` |
| Key length and cookie | `secrets.token_urlsafe(24)`; cookies `cbdoo_cle`, `cbdoo_cle_sav`, one year; URL parameter `k` | `software/cbdoo/distant.py` |
| What Catherine's key opens | `/controle...`, `/zoom.js`, `/version`, bench photos, `/ws` | `distant.py` `pour_controle` |
| Journal retry | 30 s doubling to 300 s | `software/cbdoo/journal.py` |
| Scanner port re-check | 5 s | `software/cbdoo/douchette.py` |
| Carrier booking timeout | 90 s; reprint 30 s | `software/cbdoo/transporteur.py`; `api.py` `REIMPRIME_S` |
| Doypack label stock | 74 x 58 mm, 203 dpi default, fonts from `C:\Windows\Fonts` | `software/cbdoo/zpl.py` |
| Carrier label defaults | 92 %, 180 degrees, +3 mm | `transporteur.py` |
| History kept for reprints | the 40 newest copies in `historique\` | `api.py` |

---

## 11. Credentials and accounts register

Everything that grants access to something, by **name**. "Exposure" says where copies exist, so you
know what a leak would mean. "Rotate?" is the recommendation for the handover; section 12 gives the
steps.

| # | Credential (name) | Unlocks | Where the value lives | Owner / account | Exposure | Rotate or move? |
|---|---|---|---|---|---|---|
| 1 | Google service-account key `service_account.json` (robot address `label-button@<project_id>.iam.gserviceaccount.com`) | read and write the live "Préparation Commande" sheet | build machine `label_button/private/`; bench `C:\Program Files\CBDOO Station\label_button\private\`; inside **every** Setup `.exe` and old zips in `software/` | Google Cloud project in **Saad's personal Google account** (`software/HANDOFF_2026-09-15_bench_golive.md` section 5) | `_SECRETS` zip; 29+ Setups in the `cbdoo-pipeline` project zip | **Move (priority 1)**: new key in a CBDOO-owned project, then delete Saad's key |
| 2 | Apps Script web app URL (`journal_url`) | write rows to the parcel journal and upload photos | `config.json` / `config_live.json`; every Setup | deployed "Execute as Me" from **Saad's personal Gmail**; Drive folder "CBDOO - Journal des colis" in his Drive, shared with Lukas | `_SECRETS` zip; Setups | **Move (priority 1)**: transfer folder and contents, redeploy from a CBDOO account |
| 3 | `journal_jeton` | the script accepts rows only with it | `config_live.json`, `journal_colis_A_COLLER.gs`, the deployed script, Setups | same as 2 | same | Rotate when redeploying (2) |
| 4 | WooCommerce REST key and secret (`woo.json` `key`, `secret`) | read orders and customer notes on cbdoo.fr (Read permission is enough) | `woo.json` on build machine and bench; Setups | the WP user who created it: unverified. The handover README asks to revoke a 'saad automatisation' read_write key; whether it is this one: unverified | `_SECRETS` zip; Setups | **Rotate**: revoke in WooCommerce > Settings > Advanced > REST API (French admin: Réglages > Avancé > API REST), create a Read key |
| 5 | `etiquettes_token` | create (book) and fetch carrier labels through the shop plugin | `woo.json`; plugin zip; installed plugin file `etiquettes.php` on cbdoo.fr; Setups | shared secret, no account | `_SECRETS` zip; Setups | **Rotate** (plugin and Setup together) |
| 6 | Slack incoming-webhook URL (`recap_slack`) | post in `#expedition` | `config_live.json`; Setups | Slack app "CBDOO Expédition" in the company workspace (owner unverified) | `_SECRETS` zip; Setups; session transcript of 2026-09-29 | Rotate (regenerate the webhook) |
| 7 | Catherine's key `cle_distante.txt` | her page `/controle` from the internet | bench `%LOCALAPPDATA%\CBDOO Station\` only | the station | in WhatsApp history, old `station.log`, `software/History/` copy (`_SECRETS` zip) | **Rotate** (open item since 12 Oct) |
| 8 | Jay's key `cle_sav.txt` | `/sav` from the internet | same | the station | `software/History/` copy (`_SECRETS` zip) | Rotate (recommended, copy is in the handover) |
| 9 | Cloudflare account login | DNS of `lume33.cloud` (also the Lumecav CRM), tunnel `poste-lumecav` | not a file | `Contactexoboost@...` (an Exoboost address, `feedback/TRACKER.md` T47) | n/a | **Secure**: CBDOO must hold the login or be a member |
| 10 | Cloudflare tunnel token | attach a machine to the tunnel `poste-lumecav` | stored by the `Cloudflared` service on the bench PC | Cloudflare account above | was visible in a screenshot during the 2026-10-16 session | **Rotate**: "Refresh token" ([remote-access.md, 7.7](remote-access.md#77-rotate-the-cloudflare-tunnel-token)) |
| 11 | Hostinger account (registrar of `lume33.cloud`, Lumecav VPS) | nameservers of the domain | not a file | "ask Saad" (`_HANDOVER/CBDOO-LUMECAV/README.md`) | n/a | Secure |
| 12 | Tailscale login | the spare link (Funnel) and the tailnet | not a file | signed in as `production.cbdoo@...` on the bench PC (T47); tailnet owner unverified | n/a | Secure; disable key expiry |
| 13 | AnyDesk account and the bench PC's AnyDesk access | remote control of the bench PC | not a file | a paid account Saad logs into (T21); owner unverified | n/a | **Move** to a CBDOO-owned account; remove Saad |
| 14 | WordPress admin of cbdoo.fr | install or update the plugin; manage REST keys | not a file | admin e-mail at the agency Taketik; Saad's user unverified | n/a | Remove Saad's user if he has one |
| 15 | Google accounts with Editor on the live sheet | edit the sheet the station pastes into | Google sharing | CBDOO's sheet; Saad has Editor | n/a | Remove Saad after the move (1) |
| 16 | Livebox admin password | DHCP reservation | on site | CBDOO / LUMECAV | n/a | none |
| 17 | GitHub | the code | `france-cbdoo` org (company); `SaadLab06/cbdoo-pipeline`, `SaadLab06/cbdoo-station` (Saad's personal) | company org | n/a | Work only in `france-cbdoo`; Michal was invited to `SaadLab06/cbdoo-station` (T10) |
| 18 | Windows account on the bench PC | runs the station; owns `%LOCALAPPDATA%\CBDOO Station` | on site | unverified | n/a | none |
| 19 | WhatsApp feedback bridge (`scripts/wa_watch.py`, left out of the handover) | filled `feedback/messages.log` | Saad's personal | Saad | n/a | Stops when Saad leaves; set up your own channel |
| 20 | Lumecav CRM user logins (`lume33.cloud`; not the station, listed because they leaked through the station's feedback files) | the team's CRM accounts | the CRM's own user store | the CRM (see its handover) | sent in clear in the Lukas WhatsApp chat on 14 Oct 21:01 (Algeria time), so they are in `feedback/messages.log` on Saad's PC; never copy that file | **Rotate** (change those passwords in the CRM), and treat `messages.log` as a secret |

Things that look like credentials but are not: the Google Sheet IDs, the Drive folder ID and the
service-account address in `software/HANDOFF_2026-09-15_bench_golive.md` and
`label_button/HANDOFF_2026-09-15.md` (access depends on Google sharing); the Tailscale host names in
`software/tests/test_distant.py` and `test_sante_tailscale.py` (test fixtures); `test-token-123` in
`software/tests/e2e_carrier_label.py`; the placeholders `__CBDOO_TOKEN__` and `__JETON__`. The git
history was scanned for real secrets on 2026-10-16 and none was found
(`_HANDOVER/_docs/cbdoo-station/HANDOVER.md` section 8).

---

## 12. What to rotate or move after Saad leaves

Do it in this order. Steps 12.2 to 12.6 change files that go into the Setup, so **collect all of them
first and build one Setup at the end** (12.7). Do the work outside packing hours: installing a Setup
stops the station (`cbdoo-station.iss` `PrepareToInstall`), and the team installs "in the evening, never
during the working day" (`cbdoo-pipeline` handover, section 7).

```mermaid
flowchart TD
  A["12.2 New Google key (CBDOO project)<br/>share live sheet as Editor"] --> G
  B["12.3 Journal: transfer Drive folder,<br/>redeploy script, new journal_url + jeton"] --> G
  C["12.4 New WooCommerce Read key"] --> G
  D["12.5 New etiquettes_token<br/>+ upload plugin zip"] --> G
  E["12.6 New Slack webhook"] --> G
  G["12.7 Rebuild exe, smoke test,<br/>build ONE Setup, install after hours"] --> H["12.11 Verify on the bench"]
  F["12.8 Catherine's and Jay's keys<br/>(no Setup needed)"] --> H
  I["12.9 Cloudflare, Tailscale, AnyDesk, Hostinger<br/>(accounts, no Setup)"] --> H
  G --> J["12.10 Revoke the old Google key,<br/>old Woo key; delete old Setups"]
```

### 12.0 At a glance (manager checklist)

One line per thing to secure, in priority order. "Before Saad goes" means it needs Saad (his accounts or
his PC). Rows refer to the register in section 11.

| # | What | Why it matters | Who acts | When | Steps |
|---|---|---|---|---|---|
| 1 | Get the logins (or membership) of Cloudflare (`Contactexoboost@...`), Tailscale (`production.cbdoo@...`), AnyDesk, Hostinger, Slack app, WordPress admin | without them nobody can repair Catherine's link or reach the laptop remotely | Michal with Saad | before Saad goes | 12.9; rows 9 to 14 |
| 2 | Copy every Setup `.exe` of `E:\Saad\cbdoo-pipeline\software\setups\` (and `software\CBDOO-Station-Setup.exe`) to a CBDOO-controlled place, treated as secret | the installed Setup and every rollback newer than 13 Oct exist only on Saad's PC | Saad or IT | before Saad goes | [it-runbook.md, 13](it-runbook.md#13-rolling-back-to-an-older-setup) |
| 3 | Get a refreshed `_HANDOVER` package (tracker rows after T30, messages after 13 Oct) and the `_SECRETS` zip | the 13 Oct package misses the last three days | Saad | before Saad goes | [README.md](README.md#other-documentation-in-the-repository) |
| 4 | Move the Google robot key to a CBDOO Google Cloud project | today it lives in Saad's personal Google account | developer + Michal (CBDOO Google account) | first | 12.2; row 1 |
| 5 | Move the parcel journal (Drive folder + Apps Script) to a CBDOO account | the photos and journal rows run on Saad's personal Gmail | Michal + developer | first | 12.3; rows 2, 3 |
| 6 | New WooCommerce Read key, new `etiquettes_token`, new Slack webhook, then **one** Setup | all three are inside every old Setup | developer, WordPress admin, Slack owner | same evening as the Setup | 12.4 to 12.7 |
| 7 | Rotate Catherine's and Jay's keys | Catherine's key was posted in the WhatsApp chat on 9 Oct and is in old copies ([troubleshooting.md REM-6](troubleshooting.md#rem-6-catherines-link-leaked)); Jay's is in the handover copy (row 8) | IT on the laptop | any evening | 12.8 |
| 8 | Refresh the Cloudflare tunnel token | it was visible in a screenshot on 16 Oct | Cloudflare account holder + IT | after item 1 | [remote-access.md, 7.7](remote-access.md#77-rotate-the-cloudflare-tunnel-token) |
| 9 | GitHub: make sure a CBDOO person is an **owner** of the `france-cbdoo` organisation; stop or move Saad's 20:00 sync task | who owns the org is not written in any source (unverified); the sync runs only on Saad's PC | Michal | before Saad goes | [development.md, 10.2 and 10.3](development.md#102-the-automatic-sync-until-saad-leaves) |
| 10 | Name the new on-duty contact and change the on-screen "Saad" texts in the next Setup | screens still tell the team to call Saad | Michal; developer for the texts | soon | [README.md](README.md#who-to-call-now-that-saad-has-left) |
| 11 | Clean up: revoke the old Google and WooCommerce keys, remove Saad from the sheet and the journal folder, delete pre-rotation Setups | old Setups reinstall revoked keys (rule 9) | developer + Michal | after the new Setup works | 12.10 |

### 12.1 Before you start

- Get from Saad (or the `_SECRETS` zip) the current `label_button/private/` folder. It is the only
  source for building a Setup that works.
- Have a Windows build machine with the repo (`cbdoo-pipeline`, branch `setup3/integration`), Python,
  `pip install -r software/requirements.txt pywin32`, and Inno Setup 6 (see [development.md](development.md)).
- Note the installed version: open `http://localhost:8000/version` on the bench PC and read `setup`.

### 12.2 Google service account (move to a CBDOO-owned project)

1. Signed in with a **CBDOO** Google account: `console.cloud.google.com`, create a project, then
   APIs & Services > Library > **Google Sheets API** > Enable.
2. APIs & Services > Credentials > Create credentials > **Service account**, name `label-button`,
   Done. Open it > **Keys** > Add key > Create new key > **JSON** (`label_button/PLAN.md`, section B).
3. Replace `label_button/private/service_account.json` on the build machine with the downloaded file.
4. `python label_button/button.py --who` prints the new robot address.
5. In the live sheet "Préparation Commande - Template - Version OK": Share > that address > **Editor**,
   untick "Notify". (Version A needs Editor.)
6. Keep Saad's old key working until the new Setup is installed and checked; then delete the old key
   (or the old project) and remove the old robot from the sheet's sharing.

### 12.3 Parcel journal (Apps Script and Drive)

1. Transfer the Drive folder "CBDOO - Journal des colis" **and its contents** to the CBDOO account
   (in a consumer Drive the folder and the files must both be transferred;
   `feedback/whatsapp_2026-10-09_to_10-12/REPORT.md` section 5.5, in the `cbdoo-pipeline` project zip).
2. Optionally choose a new `journal_jeton` (a long random string without `'`) and put it in
   `config_live.json`.
3. `python software/make_a_coller.py --config label_button/private/config_live.json` writes
   `label_button/private/journal_colis_A_COLLER.gs`.
4. Signed in as the CBDOO account: open the script (or `script.new` if starting over), paste the file,
   Save, run `installer`, allow access, then Deploy > New deployment > Web app, Execute as "Me", Who has
   access "Anyone" (`software/google/journal_colis.gs` header). A redeploy of the **same** project keeps
   the URL (Deploy > Manage deployments > edit > New version); a new project or account gives a new URL.
5. Put the Web app URL in `config_live.json` as `journal_url`.
6. Share the folder with Lukas (and Michal if decided, T15).

### 12.4 WooCommerce REST key

1. wp-admin of cbdoo.fr > WooCommerce > Settings > Advanced > REST API (French admin: Réglages >
   Avancé > API REST): create a key with **Read**
   permission for a CBDOO user.
2. Put the new key and secret in `label_button/private/woo.json` (`key`, `secret`; keep `url`).
3. After the new Setup is installed and checked, revoke the old key in the same screen.

### 12.5 `etiquettes_token` (shop plugin)

1. In `label_button/private/woo.json`, empty `etiquettes_token` (`""`).
2. `python software/make_plugin_zip.py`: it draws a new 48-character token, writes it to `woo.json`
   and builds `label_button/private/cbdoo-etiquettes-transporteur.zip`.
3. **At the time you install the new Setup** (12.7): wp-admin > Extensions > Ajouter > Téléverser the zip,
   replace the existing plugin, activate. Between the plugin upload and the Setup install the carrier
   labels fail with 403 « Clé du poste absente ou fausse. », so do both in the same evening.

### 12.6 Slack webhook

1. `api.slack.com/apps` > app "CBDOO Expédition" > Incoming Webhooks: add a new webhook to `#expedition`
   and remove the old one (or create a new app in a CBDOO-owned workspace).
2. Put the new URL in `config_live.json` as `recap_slack`.

### 12.7 Build and install one Setup

On the build machine, in `software/`:

1. `python -m PyInstaller cbdoo-station.spec --noconfirm --clean`
2. `python tests/e2e_poste_exe.py` (every line PASS)
3. `python make_station_setup.py --config ../label_button/private/config_live.json --version-a --transporteur --nom keys-cbdoo`
4. Copy `software/CBDOO-Station-Setup.exe` to the bench PC (AnyDesk or USB stick), run it after packing
   hours: SmartScreen "Windows protected your PC" > More info > Run anyway; accept the admin prompt.
5. Upload the plugin zip (12.5) the same evening.

Full procedure: [it-runbook.md](it-runbook.md) and [development.md](development.md).

### 12.8 Catherine's and Jay's keys (no Setup needed)

Delete `cle_distante.txt` (Catherine) or `cle_sav.txt` (Jay) in `%LOCALAPPDATA%\CBDOO Station\`, then
« Redémarrer le poste ». A new key is drawn at start; the old link stops at once. Send the new link from
card 6 of « Vérifier les appareils » with « Copier le lien » (never a screenshot). Step by step:
[remote-access.md, 7.2](remote-access.md#72-rotate-catherines-key-the-link-leaked-someone-left-or-as-routine)
and [7.3](remote-access.md#73-rotate-jays-key). Afterwards, delete the old `station.log` beside the
database: it may hold her old link.

### 12.9 Accounts with no file in the Setup

- **Cloudflare**: make sure a CBDOO person holds the `Contactexoboost@...` login or is added as a member;
  refresh the tunnel token ([remote-access.md, 7.7](remote-access.md#77-rotate-the-cloudflare-tunnel-token)).
  Remember the zone also serves the Lumecav CRM.
- **Hostinger** (registrar of `lume33.cloud`): get the login ("ask Saad").
- **Tailscale**: get the `production.cbdoo@...` login; check "Disable key expiry" on `logistique`.
- **AnyDesk**: move to a CBDOO-owned account, change any unattended-access password, remove Saad.
- **WordPress**: remove Saad's admin user if he has one.
- **GitHub**: check in the `france-cbdoo` organisation's settings that a CBDOO account is an owner before
  Saad's account is removed (the org's owners are not written in any source: unverified). Saad's personal
  repos `SaadLab06/cbdoo-pipeline` and `SaadLab06/cbdoo-station` are not needed once you work in
  `france-cbdoo` (`_HANDOVER/README.md`, "Before Saad's access ends" item 7).
- **The daily sync** ("france-cbdoo daily sync", 20:00, on Saad's PC) stops with his PC; afterwards sync
  `cbdoo-station` by hand ([development.md, 10.3](development.md#103-syncing-by-hand-after-saad-leaves)).

### 12.10 Clean-up after the new Setup works

- Revoke the old Google key and the old WooCommerce key (12.2 step 6, 12.4 step 3).
- Every older Setup in `software/setups/` and the old `software/CBDOO-Station*.zip` files carry the old
  keys: once revoked they are useless as rollbacks (rule 9). Keep only Setups built after the rotation,
  or rebuild old commits with the new `private/` files.
- Remove Saad's Editor access on the live sheet and his access to the journal folder.

### 12.11 Verify

On the bench PC (or through AnyDesk):

1. `http://localhost:8000/version`: `setup` shows the new version, `construit` the build time.
2. « Étiquettes du jour » opens and shows « Dernier export trouvé ». (A Google error here means the
   new robot is not shared on the sheet.)
3. Pack one parcel: after « Valider la photo » the row appears in the journal sheet within a minute
   (tablet footer « Journal : N colis pas encore envoyé(s) » appears only if it is stuck).
4. On an order with a carrier label already made, « Réimprimer l'étiquette transporteur » prints it
   (reprint never books a parcel). A 403 « Clé du poste ... » means plugin and Setup tokens differ.
5. Card 6 of « Vérifier les appareils » says « Vérifié depuis Internet : il répond » within about a
   minute (`software/web/devices.html`).
6. Next day at 18:00, the recap arrives in `#expedition`.

---

## 13. Configuration recipes

**A printer queue was renamed or replaced.** Either rename the Windows queue so it again contains the
words the station looks for (section 9, last row), or add `etiquettes_imprimante`,
`transporteur_imprimante` or `planning_imprimante` with the exact queue name to `config_live.json` and
ship a Setup. Quick test without a Setup: add the key to the installed `config.json` (lost at the next
Setup).

**The carrier pickup is later than 14:00.** Create `%LOCALAPPDATA%\CBDOO Station\recap_reglages.json`
containing `{"controle_avant": "14:40"}` (UTF-8; a BOM is accepted for this file). No restart: it is read
at each recap check.

**Stop booking carrier labels for a while.** Ship a Setup built from a config with
`"transporteur": false` and without `--transporteur`. The page then hides the carrier block.

**Go back to version B (the team pastes by hand).** Ship a Setup from a config with
`"allow_live_sheet": false` and without `--version-a`. The button then refuses to paste into a sheet
whose title does not start with "Copy of".

**Work from source against a copy of the sheet (developer).** Copy `label_button/config.example.json`
to `label_button/config.json`, put the ID of a sheet whose title starts with "Copy of", share that copy
with the robot as Editor, set `CBDOO_DB=data\cbdoo.db` and `CBDOO_PHOTOS=data\photos` (or use
`software/desktop/start-expedition.bat`, which does). Never point a dev checkout at the live sheet with
`allow_live_sheet: true`, and never set `transporteur: true` on a dev machine: `creer` books real parcels.

**Catherine's link must move to another hostname.** Route the new host to `http://127.0.0.1:8001` in
Cloudflare, then set `"lien_public": "<new host>"` in `config_live.json` and ship a Setup; otherwise
card 6 and the outside check keep using `controle.lume33.cloud`
([remote-access.md, section 8](remote-access.md#8-rebuilding-the-cloudflare-tunnel-from-scratch)).

**A second scanner or another USB serial device is plugged in.** `"auto"` then finds several ports, the
serial reader stays off, and `http://localhost:8000/version` (field `douchette`) says « plusieurs ports
USB série (...), réglez "douchette_port" dans config.json » followed by « mode clavier ... »
(`software/cbdoo/douchette.py` `port_auto`). Set `"douchette_port": "COMn"` (the scanner's port in
Device Manager) and restart.

---

## 14. Which repo has which version of these settings

These docs are copied into both `france-cbdoo/cbdoo-pipeline` and `france-cbdoo/cbdoo-station`. The
branch heads below were read from GitHub (`gh api repos/<org>/<repo>/branches/<branch>`, read-only) on
the evening of 16 Oct 2026, after the 15:31 UTC sync of `cbdoo-station`:

| Repo / branch | Commit | `lien_public` and `LIEN_PUBLIC` | `software/cbdoo-station.spec` |
|---|---|---|---|
| `france-cbdoo/cbdoo-pipeline`, `setup3/integration` (**the production line**) | 178a45b (its parent 1023f95 is the code of the installed Setup) | yes | yes (tracked) |
| `france-cbdoo/cbdoo-pipeline`, `main` (the **default branch**: a plain `git clone` lands here) | 4191eb6 = 94a4bc9 of 8 Oct + `HANDOVER.md`; 87 commits behind `setup3/integration` | **no** | **no** |
| `france-cbdoo/cbdoo-pipeline`, `handover/uncommitted-2026-10-16` | 5307448 = 7c66def + files that were untracked on Saad's PC (a bin-label PDF, two Eyoyo images) | no | yes |
| `france-cbdoo/cbdoo-station`, `main` (default branch) | d3f78e2 "Sync with cbdoo-pipeline setup3/integration 178a45b"; `software/cbdoo/api.py`, `distant.py`, `run_station.py`, `web/devices.html`, `cbdoo-station.iss`, `make_station_setup.py`, `label_button/button.py` and `setups/versions.txt` are byte-identical to 178a45b (blob hashes compared) | yes | yes (added in d3f78e2, although its `.gitignore` still lists `software/*.spec`; a tracked file stays tracked, so edits to it are committed normally) |
| `SaadLab06/cbdoo-station` (Saad's personal copy), `main` | ce6a035 (station code of 958c2d2, before the Cloudflare link) | no | no |

So: after cloning `cbdoo-pipeline`, run `git checkout setup3/integration`; `cbdoo-station` `main` is
usable as is. Everything else in this page applies to every branch that has `LIEN_PUBLIC`. If your
clone has no `LIEN_PUBLIC` in `software/cbdoo/api.py`, it predates the Cloudflare link (section 2.6
does not apply to it); the bench runs 1023f95. When another page of this folder mentions `ce6a035`, it
means Saad's personal copy `SaadLab06/cbdoo-station`, or the org copy as it was before the 15:31 UTC sync.

---

## 15. Unverified points

- Which WooCommerce REST key `woo.json` holds (its description in WooCommerce) and which WP user made it.
- Who owns the Slack workspace, the Tailscale tailnet, the AnyDesk account, and who can sign in to the
  Cloudflare account `Contactexoboost@...`.
- Whether "Disable key expiry" was clicked for `logistique` in Tailscale.
- Whether the laptop's power plan prevents sleep.
- Whether removing the old `Cloudflared` service is needed before installing it with a new token.
- Who owns the product base Google Sheet.
- That old Setups reinstall revoked keys (rule 9) is deduced from `cbdoo-station.iss`, not tested.

---

## 16. Sources

Code and config (paths from the repo root): `software/run_station.py`, `software/cbdoo/api.py`,
`software/cbdoo/distant.py`, `software/cbdoo/logs.py`, `software/cbdoo/service.py`,
`software/cbdoo/transporteur.py`, `software/cbdoo/journal.py`, `software/cbdoo/recap.py`,
`software/cbdoo/douchette.py`, `software/cbdoo/pedale_globale.py`, `software/cbdoo/zpl.py`,
`software/cbdoo/planning.py`, `software/cbdoo/poste.py`, `software/cbdoo/woo.py`,
`software/cbdoo/carrier.py`, `label_button/button.py`, `label_button/config.example.json`,
`software/make_station_setup.py`, `software/cbdoo-station.iss`, `software/cbdoo-station.spec`,
`software/make_plugin_zip.py`, `software/make_a_coller.py`, `software/google/journal_colis.gs`,
`software/wordpress/cbdoo-etiquettes-transporteur/*.php`, `software/desktop/*.bat`,
`software/sonde_poste.ps1`, `software/setups/versions.txt`, `.gitignore`.

Docs: `software/README.md`, `software/HANDOFF_2026-09-15_bench_golive.md`,
`software/HANDOFF_2026-09-20_controle_distant.md`, `label_button/PLAN.md`,
`docs/2026-10-06_station_blockers.md`; handover docs `_HANDOVER/_docs/cbdoo-station/HANDOVER.md`,
`_HANDOVER/_docs/cbdoo-pipeline/HANDOVER.md`, `_HANDOVER/CBDOO-LUMECAV/README.md`.

Not in git: `feedback/TRACKER.md` (T01, T10, T15, T21, T42, T43, T47), `feedback/messages.log`,
`feedback/whatsapp_2026-10-09_to_10-12/REPORT.md`. The `cbdoo-pipeline` project zip of `_HANDOVER` holds
a copy frozen on 13 Oct (tracker rows T01 to T30 only); T42, T43 and T47 were only on Saad's PC on 16 Oct
([README.md](README.md#other-documentation-in-the-repository)).
Key names of `label_button/private/*.json` were listed on Saad's build machine on 2026-10-16 (values
not read into this document). Saad's Claude Code session transcripts of 2026-09-29 (Slack app) and
2026-10-16 (Tailscale outage, Cloudflare tunnel).
