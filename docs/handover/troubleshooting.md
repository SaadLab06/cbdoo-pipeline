# Troubleshooting

Symptom, likely cause, how to confirm, fix. Built from the code's error paths, the feedback tracker
(`feedback/TRACKER.md`: the `_HANDOVER` zip holds its 13 Oct copy, the current one is in Saad's working
copy), `docs/2026-10-06_station_blockers.md`,
`software/SOFTWARE_PLAN.md` section 7, `docs/EXPEDITION_SETUP_GUIDE.md` section 9, the handoff notes and
the git history. The station's operator-facing version is [../station/troubleshooting.md](../station/troubleshooting.md).

Where to look first, on the bench laptop:

| Source | Path or URL | Tells you |
|---|---|---|
| Health line | `%LOCALAPPDATA%\CBDOO Station\logs\station-YYYY-MM-DD.log`, lines `sante :` every minute | memory, threads, journal backlog, last sheet read, event-loop delay, internet, Tailscale, Catherine's link |
| Version | `http://localhost:8000/version` | which Setup answers, since when (`demarre`, `pid`), scanner mode |
| Install check | icon « Vérifier les appareils » (`/devices`) | scanner, pedal, cameras, printers, LAN address, Catherine's link (card 6) |
| Label clicks | `logs\evenements-YYYY-MM-DD.jsonl`, `Desktop\Étiquettes du jour\journal.csv`, `impressions.csv`, `transporteur_journal.csv` | what each « Préparer » did, every sticker printed, every carrier outcome |
| Probe | `software\sonde_poste.ps1` from the repo, copied to the laptop or pasted into PowerShell (the Setup does not install it) | timings over 30 minutes, read-only, CSV in `%TEMP%` |
| Line events | `http://localhost:8000/events?limit=50` | the line's append-only event log (`docs/EXPEDITION_SETUP_GUIDE.md` section 9) |

## Station: bench and tablet

| Symptom | Likely cause | How to confirm | Fix |
|---|---|---|---|
| Tablet: « hors ligne », "ERR_CONNECTION_REFUSED", or the app "does not launch" | Laptop got a new LAN address (router restart), tablet still on the old one | `/devices` or `ipconfig` on the laptop vs the tablet's start URL | Fully Kiosk Settings > Start URL = new address; DHCP reservation on the Livebox (T01, T02). [operations.md P6](operations.md#p6-the-tablet-cannot-reach-the-bench) |
| Nothing answers on port 8000 at all | Server down, or watchdog not started after log-on | `http://localhost:8000/version` fails; no `sante :` line in the last minutes | « Redémarrer le poste »; if still dead, restart Windows. Never Task Manager |
| Scanning a bin does nothing | Scanner in keyboard mode with another window in front, or no Enter suffix, or the bin is unknown to the sheet | `/version` field `douchette`; `/devices` step 2 | Switch the scanner to USB COM (paper manual p.11, then replug) (T42); unknown bin: the sheet has not listed that order yet |
| Scanning types into WordPress or another window | Keyboard mode | same | USB COM mode (T30, T42) |
| Pedal does nothing | Not remapped to F13, or "continuous" trigger, or F13 taken by another program | `/devices` step 3 names the key received; log line about F13 at start-up | PCsensor FootSwitch: F13, Single trigger (`software/SOFTWARE_PLAN.md` section 9) |
| Camera area black | Another app holds the camera, page opened over the LAN instead of localhost, camera moved to another USB port | `/devices` camera step shows the real error | Close Teams/Zoom; open « Poste d'expédition » (localhost); re-pick the camera (`docs/EXPEDITION_SETUP_GUIDE.md` section 9; blocker #10) |
| « Photo coupée en route : appuyez de nouveau sur la pédale » | The pedal upload arrived truncated | `software/cbdoo/api.py` `_poste_pedale` raises it | Press again |
| Every pedal press answers « Internal Server Error » | Disk full (photos and logs are never pruned) | Free space on C: | Free space, move old `photos\` to a backup (blocker #25) |
| Photos slow on the tablet | Unknown; timing logged since 2026-10-13 | `pedale : colis photo X ms, copie Y ms, envoi+poste Z ms` lines in the day's log | Read a morning of lines, fix the slow stage (T29, open) |
| « Compté X, attendu Y » in red | Products counted on the camera do not match the order | the band itself | Tap the band to count again (T32) |
| A validated parcel has no photo in Drive and Catherine never saw it | Old builds dropped a photographed parcel; or the journal is stuck | « Pas validés » list on the bench; tablet footer « Journal : N colis pas encore envoyé(s) » | Since 2026-10-12 the bench asks before dropping (T14). A stuck journal: see the next rows |
| Tablet footer « Journal : N colis pas encore envoyé(s) » | Apps Script unreachable, wrong `journal_jeton`, Drive full, script deployment stale | Open the `journal_url` in a browser: `{"ok":true,...,"pret":true}` and its `version` | Fix the cause; the outbox resends by itself (30 s up to 5 min). Redeploy the script as a New version if it returns Google's 404 page (`software/HANDOFF_2026-09-15_bench_golive.md` section 7) |
| « déjà emballée le JJ/MM à HH:MM : rien à refaire » | That bin's order was packed on an earlier day | message itself | Nothing to do (commit bfd0bdb) |
| A parcel from yesterday is still on the bench | Unfinished work of an earlier day stays until done | « Pas validés » list | Finish it, or « Ne part pas aujourd'hui » / « Parti à la main » (commit 9b8df5b, 72d5216) |
| After a Setup, a page behaves like the old version | Old JavaScript cached in an open page | `/version` `build` vs what the page shows | Open pages reload once by themselves since d8db638; otherwise reload the tablet and the bench window |

## Station: labels round (« Étiquettes du jour »)

| Symptom | Likely cause | How to confirm | Fix |
|---|---|---|---|
| Google refuses with `invalid_grant: Invalid JWT` | PC clock off by minutes | Windows clock vs internet time | Sync the clock (`label_button/HANDOFF_2026-09-15.md` section 7; the code now says it in French) |
| Google refuses: no access to the sheet | Service account not shared on the sheet (Editor needed for version A) | The message names the address to share with | Share the sheet with that address |
| « Nom du produit » and « Poids » asked for one product | A row of tab « Report - Liste etiquettes - produits » lost its H/I formulas | Look at that row in the sheet | Copy H:I from the row above (T34) |
| Sticker printed without batch, error about a batch | The product base lost the product's row | The product base sheet | Page pre-fills from the last sticker since 958c2d2 (« vérifiez sur le pot »); restore the row (T43) |
| Two stickers for one gift or one CRM line | The team sheet and the station both turned the same note line into a sticker | `journal.csv` line of that order | Station drops the sheet's echo since 83dfe88 (T04, T05); keep to `docs/CONTRAT_NOTE_COMMANDE.md` |
| Orders the bench knew are gone after someone restored the sheet | "Restore this version" on the live sheet | Sheet version history | Never restore the live sheet (T22); re-run « Préparer » for the missing export if needed |
| State lost after a restart in the middle of a round | Fixed: progress kept in `tournee_du_jour.json` | « Reprendre là où j'en étais » appears | Use it (T07, commit ae5c2d7) |
| « Cet export est déjà fait » / « Finissez d'abord celui-ci » loops | Round model edge cases | `docs/2026-10-06_station_blockers.md` #6, #13 | #6 fixed; #13 open: finish or skip the last step as the page offers |
| Planning of an older export lost | Fixed: plannings kept per export in `historique\` | past exports screen | « Réimprimer / Voir le planning » (T41) |
| Printer shows green but nothing came out | A job accepted by the Windows queue counts as printed | Windows print queue | Clear the queue; blocker #18 open |
| A printer is not found | Printers are found by queue name only (Zebra, « Imprimante Logistique », « ZDesigner EXPÉDITION ») | Windows printer names | Rename back, or set `etiquettes_imprimante`, `planning_imprimante`, `transporteur_imprimante` in `config.json` (blocker #19) |
| Carrier label cut at an edge | Driver label size or offsets | Print a test | Windows printer preferences 9.8 x 15 cm; or `transporteur_echelle` / `transporteur_decalage_mm` / page settings (`software/cbdoo/transporteur.py`) |
| Carrier label refused | Plugin not active, token mismatch, carrier plugin error | `transporteur_journal.csv`, `python -m cbdoo.transporteur etat <order>` (read only) | Check the plugin in wp-admin and `etiquettes_token` in `woo.json`; never retry with `creer` blindly (it books a paid parcel) |

## Station: Catherine and Jay

| Symptom | Likely cause | How to confirm | Fix |
|---|---|---|---|
| Her link: "This site can't be reached" | Tunnel or Funnel down, laptop asleep or offline | Bench band « Le lien de Catherine est coupé depuis HH:MM »; test from a phone on mobile data | [operations.md P4](operations.md#p4-catherines-link-is-down) |
| The link works on the laptop but not for her | The laptop reaches itself without the internet (MagicDNS or loopback) | Same link from outside fails | Same P4 (16 Oct incident, T47) |
| HTTP 403 `{"detail":"Lien invalide ou expire"}` | Link opened without its key, or the key was rotated, or the path is not one her key opens | URL has no `?k=`; `software/cbdoo/distant.py` (`Porte`, `pour_controle`) | Send the current link from `/devices` card 6 privately |
| Log line `lien de Catherine : impossible a verifier`, health line `lien ?` | No public address or key, or Cloudflare challenged the probe | `software/cbdoo/api.py` `_veiller_lien` | Not an outage by itself; test from outside |
| Health line `lien COUPE ... service Cloudflared STOPPED` | Tunnel service stopped | `sc.exe query Cloudflared` | `Start-Service Cloudflared` |
| ... `service Cloudflared absent` | cloudflared uninstalled | same | Reinstall from the Cloudflare dashboard ([../station/remote-access.md](../station/remote-access.md)) |
| ... `un autre poste repond (pid N)` | Another station answers the public name (a second install or a test machine) | `/version` `pid` on the laptop | Stop the other one |
| Her page "ne contrôle plus depuis 19 h 40" on the tablet | Her page went silent (normal at night, or her link is down) | Time of day | Check P4 if during her working hours |
| Her flagged item still listed after « Corrigé » | Fixed in Setup 2026.10.12.2028 | | (T17) |

## Build and release

| Symptom | Likely cause | How to confirm | Fix |
|---|---|---|---|
| New Setup installed but nothing changed | `make_station_setup.py` wrapped an old exe | `/version` `construit` older than the Setup | Rebuild with PyInstaller, smoke, rebuild Setup (four empty Setups on 2026-10-13, `software/setups/versions.txt`) |
| `make_station_setup.py` refuses: "must agree" | Flags vs config `allow_live_sheet` / `transporteur` | The message | Pass `--version-a` / `--transporteur` to match the config |
| Refuses: "no dist/cbdoo-station/cbdoo-station.exe" | Exe not built (or an old one-file build) | | `python -m PyInstaller cbdoo-station.spec --noconfirm --clean` |
| Exe fails on the bench with `UnknownApiNameOrVersion` | A new Google API used without its discovery document in the spec | `software/tests/test_build.py` | Add it to `DOCUMENTS` in `cbdoo-station.spec` |
| Exe does not start after building from a pyinstaller command line | The old `--onefile` form, no `button`, a console | | Build from the spec only (`software/README.md`) |
| Build fails with WinError 5 | A previous exe still running | Task list | `taskkill /PID <pid> /T /F` (`software/HANDOFF_2026-09-15_bench_golive.md` section 6) |
| `versions.txt` says "+ not in git: ..." | The build took a file git does not track (for example agent state in `web/`) | the line itself | Commit or remove the file and rebuild |
| A PDF no longer opens after a checkout | Line-ending conversion | `.gitattributes` | Keep binary types listed there |
| ISCC not found | Inno Setup 6 not at `C:\Program Files (x86)\Inno Setup 6\ISCC.exe` | | Install it there or edit `ISCC` in `make_station_setup.py` |
| Accents wrong in the installer | `cbdoo-station.iss` saved without its UTF-8 BOM | | Save it as UTF-8 with BOM (the file's header says so) |
| SmartScreen "Windows protected your PC" | Installer not code-signed | | More info, Run anyway |

## Development

| Symptom | Likely cause | Fix |
|---|---|---|
| Tests write a stray `cbdoo.db` in the working folder | Old behaviour, fixed (lazy connection) | Pull; set `CBDOO_DB` when running the server by hand |
| HTTP 500 with a traceback when `data\` is missing | Old behaviour, fixed (`db.connect()` creates the folder) | Pull (`software/SOFTWARE_PLAN.md` 7C) |
| A normal Chrome tab at `/poste` ignores the scanner | That is the tablet page; devices work only in `/poste?appareils=1` | Use the bench window |
| On an AZERTY laptop the scanner types `Qà&` for `A01` | Scanner in US layout | The station reads both typed text and physical keys (`Poste._choisir`, `software/SOFTWARE_PLAN.md` section 9) |
| openpyxl fixture value starting with `=` becomes a formula | openpyxl behaviour | Set `data_type = "s"` in fixtures (`label_button/HANDOFF_2026-09-15.md`) |
| `e2e_poste_exe.py` fails at A11/A12 | Its sheet has no orders in those bins | Point `label_button/config.json` at a sheet copy that has them |
| `localtest/run.sh` fails | Hard-coded `E:\Saad\CBD\...` paths | Get the shop mirror from the `cbdoo-storefront` handover and edit the paths |

## Automated line software (simulation)

| Symptom | Cause | Fix |
|---|---|---|
| `MissingTareSample` for 1 g, or 2/8 g pouches "held" | No 30-bag tare sample for those formats | Weigh 30 empty bags, add to `TARE_STATS` (and `AUTOMATED_FORMATS`) in `software/cbdoo/domain.py` |
| `GET /scale/1` returns `-1`, `/scales` is `{}` | `CBDOO_SCALES` not set, so no scale bridge starts (`api.py` calls `attach_scales()` only then, since a63f933) | Set `CBDOO_SCALES=1=COM3:kern,...`; capture a real stream first (`python -m cbdoo.scales capture`) |
| Filling tablet's VALIDER never enables | `web/fill.html` waits for `fill.verdict`, which only `POST /station/fill/live` publishes; nothing calls it from the scale path; one pouch modelled for four scales | Known blocking design gap (`software/SOFTWARE_PLAN.md` 7A); needs a per-scale pouch slot and a bench visit |
| An order with a misprinted or rejected pouch never ships | No reprint path | Known defect 7B; needs a decision on QR reuse |
| `IllegalTransition` | A station fired out of order | Intended: the state machine refuses it |

## Design tooling

| Symptom | Cause | Fix |
|---|---|---|
| `lineparams.py` prints `LAYOUT NOT BUILDABLE` and exits non-zero | A change makes the line not fit the room or overlap the obstacle | Read the failing check in its report (`3d/engine/lineparams.py`, `blueprint/DECISIONS.md`) |
| `bNparams.py` fails | A block's derived envelope disagrees with what the line reserves | Fix the block's `params.json`, never the derived numbers |
| `render_steps.py` raises on identical images | A `stage` gate never fired | Fix the `.scad` stage gates (`3d/CLAUDE.md`) |
| A placeholder like `{env_x1}` survives into a blueprint | Missing derived value | Check fails on purpose; add the value (`3d/CLAUDE.md`) |
| `scripts/shot_*.cjs` cannot find its HTML | Points at Saad's old scratchpad | Edit the path |
| A `.docx` from Saad differs from its generator | He edits delivered `.docx` in place | Read his file first; generators write a new version (`docs/HANDOFF_2026-08-08_final_bin.md`) |
