# Configuration and external accounts

There are no `.env` files. The station is configured by **one JSON file**
(`label_button/config.json`, installed from `label_button/private/config_live.json`), a few **secret
files** next to it, a few **runtime files** on the laptop, and **environment variables** that the
installed station mostly does not need. Secret values never appear in this document: only names and
where the value lives. Station-only version: [../station/configuration.md](../station/configuration.md).

## 1. Where configuration lives

| Location | What | In git? |
|---|---|---|
| `label_button/config.example.json` | Template (sheet ID placeholder, `allow_live_sheet: false`) | Yes |
| `label_button/config.json` | The config a dev machine or a source run uses; on the laptop, `Program Files\CBDOO Station\label_button\config.json` | No (gitignored) |
| `label_button/private/config_live.json` | The production config every Setup installs as `config.json` (`make_station_setup.py --config`) | No; in `_SECRETS/CBDOO-LUMECAV-SECRETS.zip`, at `cbdoo-pipeline/label_button/private/config_live.json` inside the zip (the same prefix applies to every secret file below) |
| `label_button/private/service_account.json` | Google service-account key (the "robot") | No; same zip; bundled in every Setup |
| `label_button/private/woo.json` | Shop REST key and the plugin token | No; same zip; bundled in every Setup when present |
| `label_button/private/journal_colis_A_COLLER.gs`, `cbdoo-etiquettes-transporteur.zip` | Paste-ready Apps Script and plugin zip, each with its secret baked in | No; same zip |
| `%LOCALAPPDATA%\CBDOO Station\` on the laptop | Keys of the remote pages, chosen printer, page settings, memos | No; only on the laptop (copies taken on 2026-10-12 are in `_SECRETS/CBDOO-LUMECAV-SECRETS.zip` under `cbdoo-pipeline/software/History/`) |
| `software/cbdoo-station.spec`, `software/cbdoo-station.iss` | Build-time configuration | Yes |
| `3d/engine/params.json`, `3d/blockN/params.json` | The line design's single source of truth | Yes |

**The installer overwrites `config.json` at every Setup** (`software/cbdoo-station.iss` `[Files]`): a value
edited by hand on the laptop is lost at the next update unless it is also in `config_live.json`. Settings
that must survive updates are saved beside the database instead (page settings, `recap_reglages.json`,
`printer.txt`).

## 2. `label_button/config.json` keys

Read by `label_button/button.py` and by the station through `_cfg_etiquettes()` (`software/cbdoo/api.py`);
`CBDOO_FEUILLE` can point the station at another file.

| Key | Purpose | Default when absent | Read in | Real value lives in |
|---|---|---|---|---|
| `spreadsheet_id` | ID of the "Préparation Commande" sheet (live, or a copy for tests) | required | `button.py`, `poste.py`, `api.py` | `config_live.json` (live sheet); your own `config.json` (a copy) |
| `credentials` | Path of the Google key, relative to `label_button/` | `private/service_account.json` (and `make_station_setup.py` requires exactly that) | same | n/a |
| `allow_live_sheet` | Version A: the button pastes the export into the sheet itself | false (version B: the team pastes by hand, the button only reads) | `button.py`, `api.py` | `config_live.json` (true) |
| `transporteur` | The station creates carrier labels through the shop plugin | false | `api.py` | `config_live.json` (true since 2026-10-08) |
| `downloads` | Folder where the newest WooCommerce export is looked for | the user's `Downloads` | `button.py`, `api.py` | usually unset |
| `out_dir` | Output folder of the CLI button | `out` | `button.py` | unset |
| `box_suffixes` | Box name to bin-code suffix, for example `"BOX SIGNATURE": "s"` | initials of the box name | `button.py`, `api.py`, `poste.py` | `config.json` |
| `etiquettes_dir` | Folder of the day's label files | `Desktop\Étiquettes du jour` | `api.py` | unset |
| `etiquettes_imprimante` | Exact Windows queue of the doypack Zebra | a queue whose name contains « ETIQUETTE » and « CBDOO » | `api.py` | unset |
| `etiquettes_dpi` | Zebra resolution | read from the driver | `api.py` | unset |
| `etiquettes_decalage_mm` | `[right, down]` shift of the doypack print | `zpl.DECALAGE_SACHETS_MM`; the page setting wins | `api.py` | unset |
| `etiquettes_vitesse`, `etiquettes_contraste` | Zebra speed and darkness | 3 and 30 | `api.py` | unset |
| `planning_imprimante` | Queue for the A4 planning | « Imprimante Logistique » (`planning.imprimante_logistique`) | `api.py` | unset |
| `transporteur_imprimante` | Queue for carrier labels | the queue with « EXPÉDITION » in its name | `api.py`, `transporteur.py` | unset |
| `transporteur_echelle`, `transporteur_rotation`, `transporteur_decalage_mm` | Carrier label placement on the 98 mm roll | 0.92, 180, `[3, 0]`; the page setting wins | `api.py`, `transporteur.py` | unset |
| `journal_url` | Apps Script web app of the parcel journal; journal off when absent | none | `journal.py` | `config_live.json` |
| `journal_jeton` | Shared secret with that script | "" | `journal.py` | `config_live.json`, and baked into `journal_colis_A_COLLER.gs` |
| `recap_slack` | Slack incoming webhook for the 18:00 recap; text file when absent | none | `recap.py` | `config_live.json` |
| `recap_controle_avant` | Cut-off of « Pas contrôlés à HH:MM » in the recap | 14:00; `recap_reglages.json` beside the database wins | `recap.py` | unset |
| `douchette_port` | Scanner COM port: `"COM5"`, `"auto"`, or `""` to turn COM reading off | `auto` in the exe, off from source | `api.py`, `douchette.py` | unset |
| `pedale_globale` | F13 as a Windows global hot key | on in the exe, off from source | `api.py`, `pedale_globale.py` | unset |
| `lien_public` | Catherine's public host (with or without `https://`) | the Cloudflare host `LIEN_PUBLIC` (`controle.lume33.cloud`) in the exe, none from source | `api.py` `_hote_public` | unset (default used) |

## 3. Secret files (names only)

| File | Holds | Used by | Rotate by |
|---|---|---|---|
| `label_button/private/service_account.json` | Google service-account private key and its `client_email` | `button.py` (Sheets API) | New key in Google Cloud, share the sheet with its address, replace the file, rebuild the Setup |
| `label_button/private/woo.json` | `url`, `key`, `secret` (read-scoped WooCommerce REST key for cbdoo.fr), `etiquettes_token` | `api.py` website check, `transporteur.py` | WooCommerce > Settings > Advanced > REST API (revoke, new read key); token: empty it, `python software/make_plugin_zip.py`, reinstall the plugin, rebuild the Setup |
| `label_button/private/config_live.json` | The live sheet ID plus `journal_jeton`, `journal_url`, `recap_slack` | Setup builds | Per key (journal: redeploy; Slack: regenerate the webhook) |
| `%LOCALAPPDATA%\CBDOO Station\cle_distante.txt` | Catherine's key (her link is the password) | `distant.py` | Delete the file and restart the station ([operations.md P5](operations.md#p5-rotate-catherines-or-jays-key-a-link-leaked-or-someone-left)) |
| `%LOCALAPPDATA%\CBDOO Station\cle_sav.txt` | Jay's key | `distant.py` | Same |
| Cloudflare tunnel token | Used once by `cloudflared service install` on the laptop | Windows service Cloudflared | Cloudflare dashboard (tunnel `poste-lumecav`): refresh the token and reinstall the service |

Known places where secrets also sit (from `HANDOVER.md` "Read this first" and `_HANDOVER/README.md`,
names only): every Setup `.exe` and zipped Setup (they bundle `config.json`, `service_account.json`,
`woo.json`), which travel in `software/` of the project zip `CBDOO-LUMECAV/cbdoo-pipeline.zip`;
`software/History/` (copies of both keys, a `station.log` containing Catherine's link), now in the
`_SECRETS` zip under `cbdoo-pipeline/software/History/`; `feedback/whatsapp_2026-10-09_to_10-12/michal.txt`
and `feedback/messages.log` (links and passwords pasted in chat). `HANDOVER.md` says "SECRETS.zip holds
no file from this project": that was true when it was written, but the packaged
`_SECRETS/CBDOO-LUMECAV-SECRETS.zip` does hold `label_button/private/*`, `software/History/*` and the raw
exports (its file list was read for this handover). No secret was found in the git history
(`HANDOVER.md`, and the org copy's secret scan in its staging metadata reported no hits).

## 4. Runtime files on the laptop (`%LOCALAPPDATA%\CBDOO Station\`)

| File | Set by | Purpose |
|---|---|---|
| `printer.txt` | `/devices` (`LineService.set_printer`) | Printer target of the line service; `CBDOO_PRINTER` wins |
| `recap_reglages.json` | by hand, `{"controle_avant": "14:40"}` | Recap cut-off that survives updates (read with or without a BOM) |
| `etiquettes_reglages.json` | « Étiquettes du jour » page | Doypack print shift |
| `transporteur_reglages.json` | same page | Carrier label size and position |
| `etiquettes_imprimees.json` | the station | Orders already produced (a second click on the same export is refused) |
| `tournee_du_jour.json` | the station | Progress of the current labels round (resume after restart) |
| `verification_sav.json` | `/sav` | The last order Jay checked |
| `recap_envoye.txt` | `recap.py` | The day the recap was last sent |

## 5. Environment variables

The installed station sets `CBDOO_DB` and `CBDOO_PHOTOS` itself (`run_station.py` `main()` with `--app`,
`--service` or `--redemarrer`) and the watchdog passes `CBDOO_LOGS` to its server. Nothing else is needed
on the laptop. All of them, from `os.getenv`/`os.environ` in the code:

| Variable | Purpose | Default | Read in |
|---|---|---|---|
| `CBDOO_DB` | SQLite database path; its folder holds photos' siblings, logs, keys, memos | `cbdoo.db` (service), `data/cbdoo.db` (logs); `%LOCALAPPDATA%\CBDOO Station\cbdoo.db` in the installed exe | `service.py`, `api.py`, `distant.py`, `logs.py`, `run_station.py` |
| `CBDOO_PHOTOS` | Photo folder | `photos` | `service.py`, `run_station.py` |
| `CBDOO_LOGS` | Logs folder | `logs\` beside the database | `logs.py` |
| `CBDOO_PORT` | LAN port | 8000 | `run_station.py` |
| `CBDOO_PORT_DISTANT` | Remote port on 127.0.0.1; `0` turns it off | 8001 | `run_station.py`, `api.py` |
| `CBDOO_BROWSER` | Browser path when Chrome and Edge are not in their usual places | Chrome, then Edge | `run_station.py` |
| `CBDOO_FEUILLE` | Another `config.json` for the station | `label_button/config.json` | `api.py` |
| `CBDOO_PRINTER` | Line service printer: `tcp://<ip>:9100`, `windows:<queue>`, `file:<path>` | `printer.txt`, else `tcp://192.168.1.50:9100` | `service.py` |
| `CBDOO_DRY_RUN` | Stub printer and gantry | off | `service.py` |
| `CBDOO_BIN_UNITS` | Shelving units the line allocator may use | 1 (shelf A) | `service.py` |
| `CBDOO_GANTRY_HOST` | FluidNC gantry address | `192.168.1.60` (placeholder) | `service.py` |
| `CBDOO_SCALES` | Scales, `1=COM3:kern,2=COM4:radwag` | none | `api.py` |
| `CBDOO_WOO_URL`, `CBDOO_WOO_KEY`, `CBDOO_WOO_SECRET`, `CBDOO_WOO_POLL_SECONDS` | Line order poller (read-scoped key) | off; 60 s | `woo.py` (`CBDOO_WOO_URL` also `carrier.py`) |
| `CBDOO_LABEL_TOKEN`, `CBDOO_LABEL_TIMEOUT` | Old carrier path | off | `carrier.py` |

None of these holds a secret in any tracked file; `software/desktop/start-expedition.bat` has the
`CBDOO_WOO_URL` and `CBDOO_LABEL_TOKEN` lines commented out with no value.

## 6. Build-time configuration

| Setting | Where | Notes |
|---|---|---|
| What goes into the exe | `software/cbdoo-station.spec` | `pathex=['../label_button']`, hidden imports, `datas` = `web/*.html`, `web/*.js` and the Sheets v4 discovery document only, `EXCLUDES`, `console=False`, one folder |
| Installer identity | `software/cbdoo-station.iss` `AppId={8F3C2A51-6D1E-4B7A-9C2F-CBD000057A71}` | `/version` reads the installed Setup number from this uninstall key; never change it or updates install side by side |
| Install folder, icons, firewall rule, Startup shortcut | `software/cbdoo-station.iss` | `{autopf}\CBDOO Station`; TCP 8000 private profile; `--service` at log-on |
| ISCC path | `software/make_station_setup.py` `ISCC` | `C:\Program Files (x86)\Inno Setup 6\ISCC.exe` |
| Flags | `make_station_setup.py --config --version-a --transporteur --nom` | Must match the config |

## 7. Design configuration

| File | Content |
|---|---|
| `3d/engine/params.json` | `meta` (rev G, 2026-07-27, sources), `building` (10000 x 3000 x 3000 mm, wall clearance, the toilet `obstacle` assumed 2000 x 1200), `canonical_sources` (current block files), `common` (bench 850, conveyor 912, walkway min 900), `blocks`, `superseded` (rev E numbers). Rule: nothing derivable belongs here |
| `3d/blockN/params.json` | Block geometry plus the prose its blueprint prints (`open_items`, `interfaces`, `parts`, `build_steps`, ...) |
| `software/cbdoo/domain.py` | Line constants: `AUTOMATED_FORMATS = (1, 4, 10, 20)`, `XL_FORMATS = (50, 100, 200)`, `TARE_STATS`, `Tolerance` (`under_noise_g` 0.03, `topup_window_g` 0.50, `over_g` 0.10, `over_pct` 0.02), `FORMAT_POINTS`, `MatrixSpec` |
| `software/firmware/station17/station17.ino` | `CALIBRATE` block: Wi-Fi name, empty password, line host, pins and timings, all placeholders |

## External accounts

Every account the station depends on, and whose it is today. Several are Saad's personal accounts:
**move them before his access ends** (`_HANDOVER/README.md`, "Before Saad's access ends", item 3).

| Service | Used for | Whose account today | Action |
|---|---|---|---|
| WordPress / WooCommerce, cbdoo.fr | Orders (manual export), REST read key, carrier plugins (Colissimo `lpc_`, Chronopost, GLS), plugin "CBDOO Étiquettes transporteur" | CBDOO; `_HANDOVER/README.md` says the WP admin e-mail is at the web agency Taketik and Saad's own WP user is unverified | Confirm who has WP admin and that the plugin is active |
| Google Sheet "Préparation Commande" (live) | Bins and labels; the station pastes into it | CBDOO's sheet (Michal edits it); the robot must be Editor for version A | Keep the robot shared; never restore versions |
| Google Sheet "product base" | Batch, category, name, DDM per product (IMPORTRANGE into the live sheet; linked from `software/web/etiquettes.html`) | Owner unverified | Find the owner |
| Google Cloud project with the service account | The robot that reads/writes the sheet | **Saad's personal Google project** (`software/HANDOFF_2026-09-15_bench_golive.md` section 5) | New key in a CBDOO project, share the sheet, rebuild the Setup; only then delete Saad's key |
| Google Apps Script + Drive folder "CBDOO - Journal des colis" | Parcel journal and photos | **Saad's personal Gmail** ("Execute as Me"), shared with Lukas | Redeploy from a CBDOO account, transfer the folder, new `journal_url`, rebuild the Setup |
| Slack incoming webhook (#expedition) | 18:00 recap | Workspace unverified | Confirm the workspace; regenerate the webhook under a CBDOO admin |
| Cloudflare (zone `lume33.cloud`, tunnel `poste-lumecav`, Free plan) | Catherine's link since 2026-10-16 | Created by Saad on 2026-10-16, signed in with an ExoBoost contact address, not a CBDOO one (`feedback/TRACKER.md` T47); password holder: ask Saad | Make sure CBDOO holds the login (the zone also serves the LUMECAV CRM) |
| Hostinger (registrar of `lume33.cloud`) | Domain renewal; nameservers now point to Cloudflare | LUMECAV CRM project (see `france-cbdoo/lumecav-crm`); login: "ask Saad" (`_HANDOVER/README.md`) | Keep it renewed |
| Tailscale (tailnet of the laptop, Funnel spare) | Spare public route to port 8001 | Laptop logged in with a CBDOO "production" login (named in `feedback/TRACKER.md` T47) | Disable key expiry for the laptop node |
| AnyDesk | Remote access to the laptop | Paid account Saad logs into; whose: unverified | Move to a CBDOO-owned account |
| Livebox (warehouse router) | LAN; the laptop needs a fixed lease | CBDOO/LUMECAV; admin password on site | Set the DHCP reservation (T01) |
| Fully Kiosk Browser | Tablet kiosk, start URL | On the tablets; PLUS licence budgeted at about EUR 7.90 per tablet (`English/HARDWARE_BOM_EN.md`), bought: unverified | Keep the start URL in Settings |
| GitHub `france-cbdoo` | Code (`cbdoo-pipeline`, `cbdoo-station`) | CBDOO org; copied from Saad's personal `SaadLab06/*` on 2026-10-16 | Use the org; `SaadLab06` repos may disappear |
| WhatsApp | Feedback channel with Michal and Lukas | Saad's personal; `scripts/wa_watch.py` reads his local bridge | Successor sets up their own channel |
| CRM (Jay) | Writes the order note the station parses | Repo `france-cbdoo/cbdoo-crm-sav` | Respect `docs/CONTRAT_NOTE_COMMANDE.md` |
