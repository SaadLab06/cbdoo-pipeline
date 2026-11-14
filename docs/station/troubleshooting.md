# Station troubleshooting

The CBDOO "Poste d'expédition" (packing bench) at the LUMECAV warehouse: what goes wrong, how to tell why, and how to fix it.

**Who this is for**

- **The packing team and managers:** go to the [summary table](#3-summary-table), find what you see on the screen, then follow the numbered steps of that entry. Words in « » are exactly what the screen shows.
- **The developer taking over:** every entry says how to confirm the cause (log lines, pages, commands) and names the code or commit behind it.
- **An AI agent:** paths are repo-relative unless they start with `%LOCALAPPDATA%`, `Desktop\` or `C:\`. Commits are on branch `setup3/integration` of `cbdoo-pipeline`. Treat "unverified" as "not proven by any source file".

**State described:** 2026-10-16. Setup `2026.10.16.1312 lien-cloudflare` (commit `1023f95`) was installed on the Lumecav laptop at 15:32 France time (`feedback/TRACKER.md`, Log; the bench's `/version` then said `demarre` 15:31:58). Both org repos hold that code: `france-cbdoo/cbdoo-pipeline` branch `setup3/integration` (`178a45b`) and `france-cbdoo/cbdoo-station` `main` (`d3f78e2`). Only Saad's personal copy `SaadLab06/cbdoo-station` (`ce6a035`, the code of `958c2d2`) and `cbdoo-pipeline` `main` lack `1023f95` (Catherine's Cloudflare link check, see [REM-1](#rem-1-catherines-link-does-not-open)).

**Times:** the laptop, its logs and the label files use France time (UTC+2 until 25 Oct). WhatsApp and `feedback/TRACKER.md` use Algeria time (UTC+1): add 1 hour to match a message to a log line (`feedback/TRACKER.md`, "How it works").

**Where the feedback files are:** `feedback/` (TRACKER.md, messages.log, the WhatsApp transcripts, REPORT.md, VERIFY_ROUND2.md) is git-ignored, so it is in neither GitHub repo. A copy is in the offline handover package `_HANDOVER/CBDOO-LUMECAV/cbdoo-pipeline.zip`, frozen on 13 Oct at about 11:00 (tracker rows T01 to T30, messages to 13 Oct 10:06). The rows T31 to T47 and the 14 to 16 Oct messages cited below were only on Saad's PC on 16 Oct ([README.md](README.md#other-documentation-in-the-repository)).

Related station docs (same folder): [README.md](README.md), [operator-guide.md](operator-guide.md), [hardware.md](hardware.md), [remote-access.md](remote-access.md), [it-runbook.md](it-runbook.md), [configuration.md](configuration.md), [architecture.md](architecture.md), [codebase.md](codebase.md), [development.md](development.md), [faq.md](faq.md).

---

## 1. Five facts that explain most problems

1. **The Lumecav laptop is the server.** The tablet, Catherine's page, the labels page and the parcel journal all depend on that one laptop being on, awake, logged on and running the station (`feedback/whatsapp_2026-10-09_to_10-12/REPORT.md` section 2, cause 1; `software/HANDOFF_2026-09-20_controle_distant.md`, "Le portable doit être allumé et non endormi").
2. **The tablet is only a screen.** It opens `http://<laptop address>:8000/poste` over the warehouse Wi-Fi in Fully Kiosk Browser. Nothing is plugged into it. The scanner, the pedal, the two cameras and the printers are plugged into the **laptop** (`software/README.md`, Packaging; `software/TODO_2026-09-24_table_test.md`). The laptop has been at `192.168.1.12` since the Livebox crash of 9 Oct (it was `.11` before), so the tablet address is `http://192.168.1.12:8000/poste`; on 12 Oct the instruction was to store it as Fully's **Start URL** in its settings (`feedback/TRACKER.md` T01 and Log 2026-10-12 23:10).
3. **Catherine reaches the laptop from the internet.** Since 16 Oct her link goes through a Cloudflare tunnel named `poste-lumecav` (Windows service `Cloudflared`) to port 8001 of the laptop; Tailscale Funnel is kept as a spare link (`feedback/TRACKER.md` T47).
4. **Most data never leaves the laptop.** Database, photos, logs and keys are in `%LOCALAPPDATA%\CBDOO Station`; the label files are in `Desktop\Étiquettes du jour`. There is no backup and no off-laptop copy of the logs (`software/README.md`; `feedback/TRACKER.md` T09 "off-laptop copy still later").
5. **Four rules that prevent the worst incidents:**
   - Never end `cbdoo-station.exe` in Task Manager: use the desktop icon « Redémarrer le poste » (`software/run_station.py`, `redemarrer()`).
   - Never use "Restore this version" on the live Google Sheet: it erases the station's pastes (`feedback/TRACKER.md` T22).
   - Never paste an export into the sheet by hand when the station says it has no internet (`REPORT.md` bug 4, "Fix now").
   - Never test Catherine's link from the laptop itself: the laptop reaches itself without going through the internet. Test from a phone on 4G with Wi-Fi off (`software/web/devices.html` card 6 comment; session of 2026-10-16).

---

## 2. Quick triage

```mermaid
flowchart TD
    A["Something does not work"] --> B{"Is the laptop on, awake and logged on?"}
    B -- "no" --> B1["Wake it or log on, wait 1 minute (the watchdog starts the station at log-on). See SVC-3"]
    B -- "yes" --> C{"On the laptop, does localhost:8000/version answer?"}
    C -- "no" --> C1["Desktop icon Redemarrer le poste. See SVC-1"]
    C -- "yes" --> D{"Who sees the problem?"}
    D -- "only the tablet" --> T["TAB-1 tablet error page, TAB-2 old screen"]
    D -- "only Catherine" --> R["REM-1 her link, REM-4 hors ligne on her page"]
    D -- "labels page, or every screen says no internet" --> N["NET-2 no internet, GS entries"]
    D -- "scanner or pedal" --> S["SCAN-1 to SCAN-6, PH-1 to PH-3"]
    D -- "a printer" --> P["PRN entries, CAR-5"]
    D -- "a parcel or an order" --> O["BENCH entries, CAR entries"]
```

---

## 2b. Where to look (diagnostic tools)

All read-only. Run them on the Lumecav laptop (remote access: AnyDesk, see [remote-access.md](remote-access.md)).

| Tool | How to open it | What it tells you | Source |
|---|---|---|---|
| `/version` | Browser on the laptop: `http://localhost:8000/version` | Which program answers: `setup` (Setup number), `construit` (build time), `pid` and `demarre` (did it restart), `build` (hash of the pages), `douchette` (scanner COM mode or why not) | `software/cbdoo/api.py` `version()`; commit `aacf456` |
| « Test du poste » | Desktop icon « Vérifier les appareils » (`/devices`) | Cards 1 to 8: secure context, scanner, pedal (F13), cameras, **5. Adresse pour la tablette**, **6. Lien de Catherine (à distance)**, printer, test parcels | `software/web/devices.html` |
| `/lien` | `http://localhost:8000/lien` | `hote` (the public host), Catherine's link, Jay's link, the spare link, and `verifie` (what the outside check last saw: `ok`, `depuis`, `erreur`). **Its answer contains Catherine's and Jay's keys: read it on the laptop, never copy or screenshot it** | `software/cbdoo/api.py` `lien()` and `_veiller_lien()` |
| Day log | `%LOCALAPPDATA%\CBDOO Station\logs\station-YYYY-MM-DD.log` | Everything: one health line a minute, watchdog lines, pedal timings, scanner state, carrier runs, Catherine's link state. UTF-8, one file a day since 12 Oct; older builds wrote `station.log` | `software/cbdoo/logs.py`; commits `f772913`, `bf8c257` |
| Click events | `%LOCALAPPDATA%\CBDOO Station\logs\evenements-YYYY-MM-DD.jsonl` | One JSON line per « Préparer les étiquettes » click: what was asked, the answer or the error, duration | commit `f772913` |
| Label folder | `Desktop\Étiquettes du jour\` | `journal.csv` (one line per click), `impressions.csv` (every sticker printed), `transporteur_journal.csv` (every carrier label outcome), `etiquettes_a_la_main.csv` (stickers printed on demand), `historique\` (dated copy of each label file and kept plannings), `exports\` (raw WooCommerce exports) | `software/cbdoo/api.py` (`_etiquettes_out`); commits `884eff9`, `f772913`, `5437ae0` |
| Files beside the database | `%LOCALAPPDATA%\CBDOO Station\` | `cbdoo.db`, `photos\`, `etiquettes_imprimees.json` (memo of prepared orders), `tournee_du_jour.json` (today's labels round), `recap_reglages.json`, `printer.txt`, `cle_distante.txt` and `cle_sav.txt` (Catherine's and Jay's keys: never copy them anywhere) | `software/cbdoo/api.py`; `software/run_station.py` `main()` |
| Probe script | Paste `software/sonde_poste.ps1` into PowerShell | Build, boot time, process tree, ports 8000/8001, Wi-Fi, recent errors, then one sample a minute for 30 minutes into a CSV in `%TEMP%`. Changes nothing | `software/sonde_poste.ps1` |
| Tablet footer | Bottom of the tablet | « hors ligne », « Feuille : \<raison> », « Journal : N colis pas encore envoyé(s) », « Note SAV non vérifiée sur le site », Catherine's lines | `software/web/poste.html` (footer code near the `alerte` variable) |

**The health line.** Once a minute (`SANTE_S = 60`) the station writes one line in the day log. Format (from `_ligne_sante()` in `software/cbdoo/api.py`; values below are invented for illustration):

```
2026-10-16 15:40:00 sante : memoire privee 210 Mo, threads 40, sockets 3, journal 0 en attente, feuille lue 15:39, boucle 12 ms au pire, internet ok, tailscale Running en ligne, lien ok
```

| Field | Healthy | Bad means |
|---|---|---|
| `journal` | `0 en attente` | parcels not yet sent to the Google journal, with the error in brackets ([PH-7](#ph-7-journal-not-sent-and-photos-not-in-drive)) |
| `feuille lue` | a time within the last minute or two | `-` or an old time plus a reason: the Google Sheet cannot be read ([NET-2](#net-2-no-internet-on-the-laptop), [GS-2](#gs-2-google-refuses-the-button-key)) |
| `boucle` | a few ms | hundreds or thousands of ms: something holds the server ([SVC-6](#svc-6-screens-get-slow-during-the-day)) |
| `internet` | `ok` | `KO depuis HH:MM:SS (why)` ([NET-2](#net-2-no-internet-on-the-laptop)) |
| `tailscale` | `Running en ligne` | the spare link may be down ([REM-2](#rem-2-the-spare-tailscale-link-does-not-open)) |
| `lien` | `ok` | `COUPE depuis HH:MM:SS (reason, service Cloudflared STATE)` ([REM-1](#rem-1-catherines-link-does-not-open)) |

The health line is written in ASCII (accents appear escaped), because a cp1252 log once lost whole lines (`software/cbdoo/api.py` `_veiller_sante()`).

**Read-only PowerShell commands** (taken from `software/sonde_poste.ps1` and the 16 Oct session):

```powershell
# today's log, last 50 lines
Get-Content "$env:LOCALAPPDATA\CBDOO Station\logs\station-$(Get-Date -Format yyyy-MM-dd).log" -Tail 50 -Encoding UTF8
# only the health lines
Select-String -Path "$env:LOCALAPPDATA\CBDOO Station\logs\station-$(Get-Date -Format yyyy-MM-dd).log" -Pattern "sante :" | Select-Object -Last 5
# which program answers
curl.exe -s http://127.0.0.1:8000/version
# did the laptop reboot?
(Get-CimInstance Win32_OperatingSystem).LastBootUpTime
# are ports 8000 (tablet) and 8001 (Catherine) open?
Get-NetTCPConnection -LocalPort 8000,8001 -State Listen
# state of the tunnel service
sc.exe query Cloudflared
```

---

## 3. Summary table

| ID | Area | What you see | Most likely cause | First thing to do |
|---|---|---|---|---|
| [TAB-1](#tab-1-the-tablet-shows-an-error-page-instead-of-the-bench) | Tablet | « Page Web non disponible », `ERR_CONNECTION_REFUSED`, blank page | Laptop address changed, or station not running | Card 5 of « Test du poste », compare with Fully's Start URL |
| [TAB-2](#tab-2-the-tablet-shows-an-old-screen-after-an-install) | Tablet | New feature missing after an install | Page loaded before the install | Finish the parcel; it reloads by itself, or reload Fully |
| [TAB-3](#tab-3-hors-ligne-in-the-tablet-footer) | Tablet | « hors ligne » in the footer | Wi-Fi drop, laptop asleep or station down | Wait 15 s; check the laptop |
| [TAB-4](#tab-4-a-tap-is-refused-because-the-parcel-is-no-longer-open) | Tablet | « Le colis N n'est plus ouvert : rien n'est fait, regardez l'écran » | The screen was stale | Look at the screen, rescan the bin |
| [SCAN-1](#scan-1-the-scanner-only-works-when-the-bench-window-is-in-front) | Scanner | Scans only work with the bench window in front, or a bin code lands in WordPress | Scanner in keyboard mode | Switch it to USB COM mode from the paper manual |
| [SCAN-2](#scan-2-scanner-in-com-mode-but-scans-do-nothing) | Scanner | COM mode, scans do nothing | Several USB serial ports, port busy, port changed | Read the `douchette` line of `/version` |
| [SCAN-3](#scan-3-scanning-a-bin-does-nothing-or-says-the-order-is-not-in-todays-bins) | Scanner | Scanning a bin does nothing; typed number « pas dans les bacs du jour » | Sheet not read yet, sheet unreadable, bin not in today's paste | Read the footer « Feuille : … »; wait 30 s |
| [SCAN-4](#scan-4-a-new-or-replaced-scanner) | Scanner | A new or swapped scanner | Factory settings | Redo COM mode and test |
| [SCAN-5](#scan-5-two-or-more-scanners-on-one-laptop) | Scanner | More than one scanner wanted | One COM scanner per PC | Name the port in `config.json` |
| [SCAN-6](#scan-6-the-scanner-types-a-setup-barcode-as-text) | Scanner | A setup barcode is typed as text | Wrong barcode image | Use the paper manual, never `png/Eyoyo_EY5500_USB_COM*.png` |
| [PH-1](#ph-1-the-pedal-does-nothing) | Pedal | Pedal does nothing | Pedal not sending F13 | Card 3 of « Test du poste »; remap to F13 |
| [PH-2](#ph-2-pedal-says-the-bench-window-is-closed) | Pedal | « Pédale : la fenêtre du poste est fermée sur le portable » | Bench window closed on the laptop | Open « Poste d'expédition » on the laptop |
| [PH-3](#ph-3-messages-after-a-pedal-press) | Pedal | « Comptez les produits du bac d'abord ! » and similar | A step is missing | See the message table |
| [PH-4](#ph-4-camera-errors) | Cameras | « Caméra … occupée / ne répond pas / débranchée » | Camera busy, frozen or unplugged | See the camera table |
| [PH-5](#ph-5-photos-are-slow-to-appear-on-the-tablet) | Photos | Photos slow on the tablet | Not measured yet | Collect the `pedale :` log lines |
| [PH-6](#ph-6-a-packed-parcel-is-not-in-drive-and-catherine-never-got-it) | Photos | Parcel packed but not in Drive, Catherine never got it | Parcel never validated | Check the « pas validés » list |
| [PH-7](#ph-7-journal-not-sent-and-photos-not-in-drive) | Photos | « Journal : N colis pas encore envoyé(s) » | Internet, Apps Script or Drive full | Health line `journal`; internet; Drive storage |
| [PH-8](#ph-8-a-packed-parcel-rescanned-shows-no-photo) | Photos | A rescanned packed parcel shows no photo | Old build | Since 14 Oct it shows « Photos validées à HH:MM » |
| [PH-9](#ph-9-internal-server-error-on-every-pedal-press) | Photos | « Internal Server Error » on every pedal press | Disk full (suspected) | Check free space; call the developer |
| [BENCH-1](#bench-1-pas-valide-prompt-and-the-pas-valides-list) | Bench | « PAS VALIDÉ : Catherine ne le recevra pas » | A photographed parcel is being left | Choose one of the three buttons |
| [BENCH-2](#bench-2-the-day-counter-is-lower-than-expected) | Bench | « Aujourd'hui x / y » lower than expected | Parcels not validated | Touch the counter |
| [BENCH-3](#bench-3-red-count-mismatch-compte-x-attendu-y) | Bench | « Compté X, attendu Y » in red | Wrong count, a box, Jay's change | Touch the red band to recount |
| [BENCH-4](#bench-4-a-parcel-was-set-aside-by-mistake) | Bench | Parcel set aside by mistake | « Ne part pas aujourd'hui » chosen | Type its order number on the laptop |
| [BENCH-5](#bench-5-bin-scan-says-the-order-is-already-packed) | Bench | « Commande X déjà emballée … » | The bin's order is already packed | Nothing to redo |
| [BENCH-6](#bench-6-catherines-error-icon-and-corrections) | Bench | Red « ⚠ N » icon top right | Catherine sent parcels back | Correct between two parcels, new photo |
| [BENCH-7](#bench-7-jay-changed-the-order-after-the-export) | Bench | « ajouté par Jay », « retiré par Jay : ne pas mettre » | Jay changed the order in the CRM | Follow the lines, print the sticker from the tablet |
| [BENCH-8](#bench-8-a-sticker-names-a-product-that-is-not-in-the-order) | Bench | A sticker names a product not in the order | Sheet and station both read Jay's line | Stop and ask; never pack it |
| [BENCH-9](#bench-9-a-bag-of-another-order-is-on-the-mat) | Bench | « Sachet de la commande Y : il n'est pas de ce colis ! » | A bag of another order is on the mat | Take it out |
| [BENCH-10](#bench-10-end-of-day-and-day-reopened) | Bench | « Fin de journée », « Journée rouverte » | End of day pressed, then new work | Normal |
| [PRN-1](#prn-1-zebra-printer-not-found) | Printer | « Imprimante Zebra introuvable sur ce PC » | Zebra queue renamed or duplicated | Rename the Windows queue back |
| [PRN-2](#prn-2-planning-printer-not-found-or-offline) | Printer | « Imprimante Logistique introuvable », or Windows says « Hors connexion » | Queue renamed, or printer offline in Windows | See the steps; cause of 14 Oct unverified |
| [PRN-3](#prn-3-green-tick-but-nothing-came-out) | Printer | Green ✓ but no label came out | Windows queue stuck or printer off | Check the queue; do not reclick |
| [PRN-4](#prn-4-stickers-missing-from-the-roll) | Labels | Some stickers missing from the roll | Unconfirmed (12 Oct) | Reprint by number in print order |
| [PRN-5](#prn-5-a-reprint-made-an-extra-bag) | Labels | An extra bag shipped after a reprint | A reprint is one bag more | Read the confirm; check `impressions.csv` |
| [PRN-6](#prn-6-missing-product-information-at-preparer) | Labels | « Il manque des informations pour N produits » | Sheet formula or product base row missing | Fill and check on the jar; fix the sheet |
| [PRN-7](#prn-7-a-label-is-cut-or-the-wrong-size) | Labels | Label edge cut, wrong size | Printer driver settings | 9.8 x 15 cm, guides, calibration |
| [CAR-1](#car-1-a-carrier-label-was-refused) | Carrier | « étiquette de livraison non générée pour … » | Bad address or data in WooCommerce | Fix in WooCommerce, then « Créer et imprimer » again |
| [CAR-2](#car-2-label-maybe-booked-do-not-recreate) | Carrier | « NE RIEN RECRÉER, ni ici ni dans WordPress » | Label booked or maybe booked | Wait; never book twice |
| [CAR-3](#car-3-step-1-says-done-orders-have-no-carrier-label) | Carrier | « N commandes déjà faites n'ont pas d'étiquette transporteur » | A refusal from an earlier round | Create them before the next export |
| [CAR-4](#car-4-reprinting-a-carrier-label-from-the-tablet) | Carrier | Tablet reprint answers « Pas encore d'étiquette… », « encore en route » | No label yet, or one already printing | See the entry |
| [CAR-5](#car-5-expedition-printer-not-found) | Carrier | « Imprimante EXPÉDITION introuvable sur ce PC : rien n'est créé » | Queue renamed | Rename the queue back |
| [CAR-6](#car-6-carrier-labels-in-the-pile-are-one-bin-off) | Carrier | Carrier labels in the pile are one bin off | A refused order left a hole | Place the listed labels by hand |
| [CAR-7](#car-7-gls-did-not-answer) | Carrier | GLS did not answer | Unknown booking state | Check before retrying |
| [GS-1](#gs-1-no-internet-or-google-not-answering) | Labels button | « Le PC n'a pas internet » / « Google ne répond pas » | No internet, or Google slow | [NET-2](#net-2-no-internet-on-the-laptop); never paste by hand |
| [GS-2](#gs-2-google-refuses-the-button-key) | Labels button | « Google refuse la clé du bouton » | Laptop clock wrong | Sync the Windows clock |
| [GS-3](#gs-3-google-refuses-access-403-or-404) | Labels button | « Google refuse l'accès (403) » | Sheet not shared with the robot | Check sharing and the Setup's config |
| [GS-4](#gs-4-no-export-found) | Labels button | « Aucun export trouvé » | Export not in this laptop's Téléchargements | Export again on this laptop |
| [GS-5](#gs-5-export-already-done-after-a-restart) | Labels button | « Cet export (HH:MM) est déjà fait » after a restart | The round was interrupted | « Reprendre là où j'en étais » |
| [GS-6](#gs-6-orders-already-done-before) | Labels button | « (N déjà faites avant, pas refaites) » | Orders already prepared in an earlier export | Read the list under the count |
| [GS-7](#gs-7-a-new-export-arrived-finish-this-one-first) | Labels button | « Un nouvel export (…) est arrivé » | A round is unfinished | Finish, then « Recommencer » |
| [GS-8](#gs-8-bins-refused) | Labels button | « … bacs actifs à partir de … », « n'est pas coché » | Not enough active bins | Pick an earlier bin, or tick the bin |
| [GS-9](#gs-9-the-sheet-has-not-finished-calculating) | Labels button | « la feuille n'a pas fini de calculer » | Sheet slow | Click again |
| [GS-10](#gs-10-a-file-is-open-in-excel) | Labels button | « … est ouvert (Excel ou ZDesigner) » | File open in Excel | Close it |
| [GS-11](#gs-11-sheet-tab-not-found) | Labels button | « onglet « X » introuvable dans la feuille » | A sheet tab was renamed | Rename it back |
| [GS-12](#gs-12-orders-vanished-or-changed-on-the-bench-after-a-sheet-edit) | Sheet | Orders vanished or changed on the bench | Sheet version restored, or hand paste | Never restore the live sheet |
| [GS-13](#gs-13-sav-check-not-done) | Labels button | « N commandes n'ont pas encore été vérifiées » | Jay has not checked them | Information only |
| [GS-14](#gs-14-a-prepared-export-came-out-wrong) | Labels button | A prepared export must be redone | The memo refuses the same orders | Developer only |
| [REM-1](#rem-1-catherines-link-does-not-open) | Remote | Catherine: « This site can't be reached »; bench: « Le lien de Catherine est coupé depuis HH:MM » | Tunnel service stopped, laptop offline | Card 6 says what to do |
| [REM-2](#rem-2-the-spare-tailscale-link-does-not-open) | Remote | Spare Tailscale link dead | Tailscale lost its public name | `Restart-Service Tailscale` |
| [REM-3](#rem-3-invalid-or-expired-link) | Remote | `{"detail":"Lien invalide ou expire"}` (no accent: raw JSON) | Key missing, wrong or rotated | Resend the full link with the copy button |
| [REM-4](#rem-4-hors-ligne-on-catherines-page) | Remote | « Le poste ne répond pas. La page réessaie toute seule. » | Laptop asleep, station down, internet down | Check the laptop |
| [REM-5](#rem-5-catherine-no-longer-checking) | Remote | « Catherine ne contrôle plus depuis … » | Her page asked nothing for 10 min | Tell Michal |
| [REM-6](#rem-6-catherines-link-leaked) | Remote | The link was posted or screenshotted | The link is the key | Rotate the key |
| [REM-7](#rem-7-remote-access-to-the-laptop-anydesk-lost) | Remote | Cannot reach the laptop remotely | AnyDesk session lost | Someone on site grants access |
| [SVC-1](#svc-1-the-station-does-not-answer) | Service | Every screen « Le poste ne répond pas » | Server hung or stopped | « Redémarrer le poste » |
| [SVC-2](#svc-2-the-station-did-not-start) | Service | « Le poste d'expédition n'a pas démarré » | Port 8000 held | Read the day log |
| [SVC-3](#svc-3-nothing-works-after-a-reboot-until-someone-logs-on) | Service | Nothing works after a reboot | Station starts at log-on | Log on |
| [SVC-4](#svc-4-wrong-version-after-an-install) | Service | Fix not there after an install | Empty or wrong Setup | Check `construit` in `/version`; roll back |
| [SVC-5](#svc-5-bench-stuck-on-connexion) | Service | Bench stuck on « Connexion… » | Broken `config.json` or `woo.json` (suspected) | Developer only |
| [SVC-6](#svc-6-screens-get-slow-during-the-day) | Service | Screens slow | Various | Run `sonde_poste.ps1` |
| [SVC-7](#svc-7-the-laptop-went-to-sleep) | Service | Laptop asleep, everything dead remotely | Power settings | Never sleep on AC, lid open |
| [NET-1](#net-1-the-laptop-address-changed-after-a-livebox-restart) | Network | Tablet lost after a Livebox restart | No fixed address for the laptop | Reserve the address in the Livebox |
| [NET-2](#net-2-no-internet-on-the-laptop) | Network | « Le PC n'a pas internet » on several screens | Laptop offline | Fix Wi-Fi or the Livebox; do not restart |
| [NET-3](#net-3-firewall-or-network-profile-blocks-the-tablet) | Network | Tablet never reaches a working laptop | Firewall or network profile Public | Profile Private, firewall rule |

---

## 4. Tablet

### TAB-1 The tablet shows an error page instead of the bench

**What you see:** on the tablet, « Page Web non disponible » with `http://192.168.1.11:8000/poste` (or another address) and `net::ERR_CONNECTION_REFUSED`, or a blank page, while the laptop seems fine. This is exactly what happened on Fri 9 Oct (`REPORT.md` bug 1; screenshots `feedback/whatsapp_2026-10-09_to_10-12/images/lukas_10-09_0936_3A9E358435.jpg`).

**Likely causes, most frequent first**

1. **The laptop's address changed.** A Livebox restart hands out addresses again; on 9 Oct the laptop moved from `.11` to `.12` while Fully Kiosk still opened `.11` at every restart. The station itself ran all day (`REPORT.md` bug 1; `feedback/TRACKER.md` T01).
2. **The station is not running** on the laptop (after a reboot nobody logged on, or it hung): see [SVC-1](#svc-1-the-station-does-not-answer), [SVC-3](#svc-3-nothing-works-after-a-reboot-until-someone-logs-on).
3. **The laptop is asleep or off** ([SVC-7](#svc-7-the-laptop-went-to-sleep)).
4. **The tablet is on another Wi-Fi network** than the laptop (the warehouse network is "Livebox-29F0", `REPORT.md` bug 1).
5. **Power cut boot order:** the tablet booted before the Livebox and the laptop and stayed on the browser's error page, where the bench page's own retry never runs (`REPORT.md` section 2, "Power-cut boot order").

**How to confirm**

1. On the laptop, open the desktop icon « Vérifier les appareils ». Card **5. Adresse pour la tablette** says « Sur la tablette, ouvrez : http://\<address>:8000/poste » (`software/web/devices.html`, card 5).
2. Compare that address with the one in the tablet's error page.
3. If card 5 says « Serveur injoignable. Est-il démarré ? », the station is not running: go to [SVC-1](#svc-1-the-station-does-not-answer).

**Fix (packing team)**

1. Make sure the laptop is on, awake and logged on, and that « Poste d'expédition » opens on it.
2. On the tablet, reload the page in Fully Kiosk. If it comes back, stop here.
3. If the address on card 5 is different from the tablet's: unpin Fully Kiosk with the Android PIN (the tablet is locked with Android « Épingler l'application », `software/TODO_2026-09-24_table_test.md`), open **Fully Settings › Web Content › Start URL** (`REPORT.md` bug 1, "Fix now") and type the address of card 5, ending in `/poste`.
4. Change it in Fully's **settings**, not only in the address bar: an address typed in the bar is lost at the next tablet restart (`feedback/TRACKER.md` Log 2026-10-12 23:10).
5. Reload, check the bench appears and the footer no longer says « hors ligne », then pin the app again.

**Prevention (on site, about 15 to 30 minutes, needs the Livebox admin password):** see [NET-1](#net-1-the-laptop-address-changed-after-a-livebox-restart). As of 13 Oct the Livebox reservation was "still to do on site" (`feedback/TRACKER.md` T01); whether it was done since: unverified.

### TAB-2 The tablet shows an old screen after an install

**What you see:** a feature announced in a new Setup does not appear on the tablet or on Catherine's page.

**Cause:** the page was loaded before the install. Before 12 Oct nothing reloaded open pages (`docs/2026-10-06_station_blockers.md` #1; `VERIFY_ROUND2.md` finding 4).

**How it works now:** since commit `d8db638` (12 Oct) the tablet page and Catherine's page ask `/version` at opening and every 30 s, and reload themselves **once** when the pages' `build` hash changed, but only at a quiet moment: on the bench only on « Scannez un bac » with no parcel, list or question open; on Catherine's page only with no click in flight, no red panel and her checklist not started.

**Fix**

1. Finish the open parcel; the tablet reloads itself within about 30 s once it is back on « Scannez un bac ».
2. If it still shows the old screen after a minute, reload the page in Fully Kiosk by hand. Ask Catherine to press F5.
3. Check on the laptop that the new Setup is really the one running: [SVC-4](#svc-4-wrong-version-after-an-install).

### TAB-3 Hors ligne in the tablet footer

**What you see:** « hors ligne » at the bottom of the tablet (or of the laptop's bench window) (`software/web/poste.html`).

**Cause:** the tablet lost its live connection to the laptop. Since commit `1817b89` (7 Oct) the tablet pings every 5 s, replaces a silent connection by itself and shows « hors ligne » while it does. A Wi-Fi drop in the middle of a parcel loses at most one tap: the page only draws what the server holds (`REPORT.md` section 2, "Already handled").

**Fix**

1. Wait 15 seconds. If it goes away, carry on.
2. If it stays: check the laptop is awake and the station runs ([SVC-1](#svc-1-the-station-does-not-answer)), then check the address ([TAB-1](#tab-1-the-tablet-shows-an-error-page-instead-of-the-bench)).

### TAB-4 A tap is refused because the parcel is no longer open

**What you see:** « Le colis N n'est plus ouvert : rien n'est fait, regardez l'écran » (`software/cbdoo/poste.py`).

**Cause:** the tap came from a screen that showed another parcel than the one now open (for example the laptop opened another bin). Since commit `36ae073` every tablet action carries the order number it shows, and the station refuses a stale one instead of applying it to the wrong parcel.

**Fix:** look at the screen, scan the bin you are packing again, then repeat the tap. Nothing was changed by the refused tap.

**Other tablet notes**

- A long order: a drawn scroll bar shows the list goes on below (commit `98c850f`, T28). More than 20 bags: the count screen pages with « 21 et plus › » (commit `36ae073`).
- « Revoir les produits » goes back from the count to the ticked list; « Nombre de produit » goes the other way (commit `287ccbb`).
- A keyboard-mode scanner plugged into the **tablet** does nothing: the scanner handler only exists in the laptop's bench window (`REPORT.md` section 6, K09). Plug devices into the laptop.

---

## 5. Scanner

The bench scanner is an Eyoyo EY-5500 on the laptop's USB (`feedback/TRACKER.md` T30, T42). On 13 Oct Lukas swapped in a scanner that had been used elsewhere in the warehouse (`feedback/messages.log` 2026-10-13 09:49); which model it replaced is unverified ([hardware.md §4.1](hardware.md#41-what-the-scanner-does)). It can work in two modes (`software/cbdoo/douchette.py`):

| Mode | How the station reads it | Consequence |
|---|---|---|
| Keyboard (factory) | the bench window catches the typed keys | works **only** when the bench window is in front; with WordPress in front, the code is typed into WordPress |
| USB COM (virtual serial) | the station reads the serial port itself, every 5 s it looks for the port | works whichever window is in front; the scanner types **nothing** into other programs |

Since 14 Oct the scanner is in COM mode and confirmed working (`feedback/TRACKER.md` T42 CONFIRMED, Log 2026-10-14 15:20).

### SCAN-1 The scanner only works when the bench window is in front

**What you see:** a bin scan does nothing unless « Poste d'expédition » is the front window, or the bin code appears in WordPress, Notepad or another program (`feedback/messages.log` 2026-10-14 10:25; `REPORT.md` section 6, K09).

**Cause:** the scanner is in keyboard mode (factory default, or it was reset or replaced).

**How to confirm**

1. Open Notepad and scan a bin. If text appears, the scanner is in keyboard mode. In COM mode nothing appears (session of 2026-10-14).
2. Open `http://localhost:8000/version` on the laptop. The `douchette` line says « lue sur COMx (mode USB COM) : marche même fenêtre du poste derrière », or why not, for example « aucune douchette en mode USB COM : mode clavier, le poste ne lit les codes que si sa fenêtre est devant » (`software/cbdoo/douchette.py`; commit `aacf456`).

**Fix (on site)**

1. Take the scanner's **paper manual** and scan its « USB COM » setup barcode (manual page 11, `feedback/TRACKER.md` T42). Do not use any barcode image regenerated from the code text ([SCAN-6](#scan-6-the-scanner-types-a-setup-barcode-as-text)).
2. **Unplug the scanner's USB cable and plug it back in.** The manual says the new mode only takes effect after a restart of the scanner (`feedback/TRACKER.md` T42).
3. Check: scanning into Notepad types nothing; Windows Device Manager shows a new port under « Ports (COM & LPT) » (session of 2026-10-14).
4. Put another window in front of the bench on the laptop and scan a bin: the tablet must open it. No station restart is needed: the station looks for the port every 5 s (`software/cbdoo/douchette.py`, `ATTENTE_S = 5.0`).

**Side effect:** in COM mode the scanner cannot type into WordPress or any other program either (session of 2026-10-14).

### SCAN-2 Scanner in COM mode but scans do nothing

**Causes and how to tell them apart:** read the `douchette` line of `/version`, or the day log, which says it once (`software/cbdoo/douchette.py`):

| `/version` says | Meaning | Fix |
|---|---|---|
| « lue sur COMx (mode USB COM) … » | the station reads it | the problem is the bin itself: [SCAN-3](#scan-3-scanning-a-bin-does-nothing-or-says-the-order-is-not-in-todays-bins) |
| « plusieurs ports USB série (COM3, COM5), réglez "douchette_port" dans config.json … » | another USB serial device is plugged in (a scale, an adapter), so the station cannot tell which one is the scanner | unplug the other device, or name the port (below) |
| « COMx indisponible (…) » | the port is busy (another program opened it) or vanished | close the other program; unplug and replug the scanner |
| « aucune douchette en mode USB COM … » | no USB serial port at all: the scanner is in keyboard mode | [SCAN-1](#scan-1-the-scanner-only-works-when-the-bench-window-is-in-front) |
| « arrêtée (config.json ou exécution hors station) » | the COM reader is switched off (`douchette_port` is `""`) or this is not the installed station | developer: check the config |

After a reboot or a replug, the scanner can come back on another COM port number (session of 2026-10-16). With the default setting `auto` that does not matter as long as it is the only USB serial port.

**Naming the port (developer):** set `"douchette_port": "COM5"` in the station's `label_button\config.json` (`software/cbdoo/douchette.py` docstring; `docs/EXPEDITION_SETUP_GUIDE.md` section 3). A Setup install overwrites `config.json` (`docs/2026-10-06_station_blockers.md` #17 and #19, `software/make_station_setup.py`): put the key into `label_button/private/config_live.json` before building the next Setup, see [configuration.md](configuration.md).

### SCAN-3 Scanning a bin does nothing, or says the order is not in today's bins

**What you see:** the tablet and the laptop stay on « Scannez un bac »; or typing the order number on the laptop answers « Commande N : pas dans les bacs du jour » (`software/cbdoo/poste.py`).

**Likely causes**

1. **The new export is not read yet.** The bench re-reads the Google Sheet every 30 s, and again when an unknown bin is scanned (`software/TODO_2026-09-24_table_test.md`; `software/HANDOFF_2026-09-15_bench_golive.md` section 3).
2. **The sheet cannot be read** (no internet, clock wrong, Google down). The footer then shows « Feuille : \<raison> » and the health line shows `feuille lue` with a reason (`docs/2026-10-06_station_blockers.md` #8; `software/cbdoo/api.py` `_ligne_sante()`).
3. **The bin is not in today's paste:** the export was not prepared, the bin belongs to an older paste, or the sheet was restored to an older version ([GS-12](#gs-12-orders-vanished-or-changed-on-the-bench-after-a-sheet-edit)).
4. **The bin's order was set aside** with « Ne part pas aujourd'hui » ([BENCH-4](#bench-4-a-parcel-was-set-aside-by-mistake)).

**Fix**

1. Wait 30 seconds and scan again.
2. Read the tablet footer. « Feuille : … Le PC n'a pas internet » or a Google message: go to [NET-2](#net-2-no-internet-on-the-laptop) or [GS-2](#gs-2-google-refuses-the-button-key).
3. On the laptop, type the order number in the bench window: it answers which bin the order is in, or that it is not in today's bins.
4. If the order should be there, check « Étiquettes du jour » was run for its export (step 2 « Préparer les étiquettes »).

**Note:** a bin whose order was packed today reopens for a new photo; a bin packed on an earlier day says « déjà emballée » ([BENCH-5](#bench-5-bin-scan-says-the-order-is-already-packed)).

### SCAN-4 A new or replaced scanner

A replacement scanner arrives with factory settings, most likely keyboard mode (the 13 Oct swap: `feedback/messages.log` 2026-10-13 09:49, "just unplug the old and plug this one"; COM mode had to be set again on 13 and 14 Oct, T30 and T42).

1. Plug it into the laptop.
2. In keyboard mode first, open « Vérifier les appareils » and scan any barcode on card **2. Douchette**: it must end with Enter (« suffixe Entrée présent »). If it says « mais sans Entrée à la fin », scan the manual's "Add Enter suffix" code (`software/web/devices.html` card 2).
3. A QWERTY scanner on the French AZERTY laptop types « Qà& » for A01: the station corrects it by itself (`software/web/devices.html`, card 2 message; `software/HANDOFF_2026-09-15_bench_golive.md`).
4. Switch it to COM mode: [SCAN-1](#scan-1-the-scanner-only-works-when-the-bench-window-is-in-front). Card 2 can no longer see a COM-mode scanner (it types nothing): test on the bench instead (`docs/EXPEDITION_SETUP_GUIDE.md` section 3).

### SCAN-5 Two or more scanners on one laptop

Only one COM scanner per laptop: in `auto` mode the station needs **exactly one** USB serial port (`software/cbdoo/douchette.py` `port_auto()`; `REPORT.md` K09). A second COM scanner, or a scale, makes it say « plusieurs ports USB série ». The developer can name one port with `douchette_port` ([SCAN-2](#scan-2-scanner-in-com-mode-but-scans-do-nothing)); reading two scanners at once is not built.

### SCAN-6 The scanner types a setup barcode as text

On 13 Oct a QR image was made from the COM code found online (`png/Eyoyo_EY5500_USB_COM.png`, `png/Eyoyo_EY5500_USB_COM_HD.png`). The scanner read it as **plain text** instead of obeying it: **that image is wrong, never use it** (`feedback/TRACKER.md` T42; session of 2026-10-14). Use only the barcodes printed in the scanner's paper manual. These PNG files are on no code branch: they are in the `cbdoo-pipeline` org branch `handover/uncommitted-2026-10-16` (snapshot of Saad's uncommitted files) and in `_HANDOVER/CBDOO-LUMECAV/cbdoo-pipeline.zip`. Ignore them there too.

---

## 6. Pedal, cameras and photos

### PH-1 The pedal does nothing

**Causes**

1. **The pedal does not send F13.** The PCsensor pedal ships sending another key (it sent "b" at the 15 Sep test) (`software/HANDOFF_2026-09-15_bench_golive.md` section 1).
2. **Another program holds F13** as a global hot key: since 13 Oct the station registers F13 (and its Shift/Ctrl/Alt mixes) as a Windows hot key so the pedal works whichever window is in front, and retries every 5 s while another process holds it (`software/cbdoo/pedale_globale.py`; commit `98c850f`).
3. **The global pedal is switched off** with `pedale_globale: false` in the config: then the pedal only works with the bench window in front (`_HANDOVER` `cbdoo-pipeline-HANDOVER.md` section 2).

**How to confirm:** open « Vérifier les appareils » and press the pedal: card **3. Pédale** says « F13 reçu. La pédale est correctement mappée. » or « Touche reçue : … (attendu F13). » (`software/web/devices.html`). Close « Test du poste » afterwards.

**Fix:** open the PCsensor FootSwitch utility (download page `https://pcsensor.com/download/`, `docs/CBDOO_Expedition_Setup_Guide.docx` section 8), set Key1 to **F13**, **Single trigger**, then **Save to key** (`software/HANDOFF_2026-09-15_bench_golive.md` section 1).

### PH-2 Pedal says the bench window is closed

**Full text:** « Pédale : la fenêtre du poste est fermée sur le portable. Ouvrez « Poste d'expédition » » (`software/cbdoo/api.py`).

**Cause:** the pedal was pressed but no bench window is open on the laptop. The photo is taken by the laptop's bench window (cameras only work there, `docs/EXPEDITION_SETUP_GUIDE.md` section 1), so it must stay **open**; since 13 Oct it no longer needs to be in front (commit `98c850f`).

**Fix:** on the laptop, double-click the desktop icon « Poste d'expédition ». Leave that window open all day (it may sit behind other windows). Only one bench window works at a time (commit `1817b89`, Web Locks).

### PH-3 Messages after a pedal press

| Message (`software/cbdoo/poste.py`) | Meaning | What to do |
|---|---|---|
| « Comptez les produits du bac d'abord ! » | the count step is not done | answer « Nombre de produit ? » first |
| « Prenez d'abord la photo du colis (pédale) » | the parcel photo is missing | press the pedal with the parcel on the mat |
| « Appuyez encore sur la pédale : il manque la photo de l'étiquette » | with a label camera chosen, press 1 = parcel photo, press 2 = shipping label photo | press the pedal a second time (`software/web/devices.html` card 4) |
| « Photo de l'étiquette illisible : appuyez de nouveau sur la pédale » | the label photo could not be read | press again |
| « Correction : prenez une nouvelle photo (pédale), puis validez » | a correction needs a new photo | press the pedal, then « Valider la photo » ([BENCH-6](#bench-6-catherines-error-icon-and-corrections)) |
| « Ce n'est pas une photo JPEG : la caméra tourne-t-elle ? » | the camera sent no picture | see [PH-4](#ph-4-camera-errors) |
| « Scannez un bac d'abord » | pedal pressed with no parcel open (`software/web/poste.html`) | scan a bin first |
| « Photo coupée en route : appuyez de nouveau sur la pédale » | the photo upload from the laptop window arrived shorter than announced (`software/cbdoo/api.py` `_poste_pedale`); nothing was saved | press again; if it repeats, check the laptop's memory and disk ([SVC-6](#svc-6-screens-get-slow-during-the-day)) |
| « La photo n'a pas abouti : appuyez de nouveau sur la pédale » | the press was stuck for 30 s (camera or upload) and the pedal was freed (`software/web/poste.html` `photo()`) | press again; if it repeats, see [PH-4](#ph-4-camera-errors) |

### PH-4 Camera errors

The laptop has two USB cameras: the parcel camera and the shipping-label camera. They never stream at the same time (one USB bandwidth): press 1 uses the parcel camera, press 2 the label camera (`software/web/poste.html` comments of 2026-10-04 and 2026-10-05). Each is chosen once on « Test du poste » card **4. Caméra** and remembered in the station's Chrome profile (`software/web/devices.html`).

| Message on the laptop (`software/web/poste.html` `pourquoiCam()`) | Fix |
|---|---|
| « Caméra … occupée (fermez « Test du poste », Teams, Zoom) ou port USB saturé (branchez-la sur un autre port du portable) » | close « Test du poste » and any video app; a camera serves one window at a time; else move it to another USB port, not the same hub as the other camera |
| « Caméra … ne répond pas : débranchez-la puis rebranchez-la » | unplug and replug that camera |
| « Caméra … débranchée : branchez-la » | plug it in. If it is plugged in, Windows may have given it a new identity after a port change: open « Test du poste », choose the camera again on card 4, then close and reopen the bench window (`docs/2026-10-06_station_blockers.md` #10, status after later commits unverified) |
| « Caméra … refusée par Chrome : autorisez-la » | allow the camera in the station window |
| « Caméra indisponible : ouvrez http://localhost:8000/poste?appareils=1 » | the bench was opened at a network address: cameras only work at `localhost` on the laptop (`docs/EXPEDITION_SETUP_GUIDE.md` section 1). Use the desktop icon |

Replugged cameras are retried at once (commit `1817b89`). Two identical cameras (two UGREEN 4K) show the same name; card 4 marks the parcel one « (caméra du colis) » (commit `f8b71b4`).

### PH-5 Photos are slow to appear on the tablet

**Status:** open (`feedback/TRACKER.md` T29, IN PROGRESS: "no data yet").

**What exists:** the laptop makes a light copy of each 4K still (2560 px at JPEG quality 0.9 since 2026-10-07, 1600 px before) and the screens show that copy; the 4K original is only loaded when someone opens the zoom, and it stays on the laptop. The parcel journal sends the **light copy** to Drive, not the original (`software/web/poste.html`, comment above the photo reducer; `software/cbdoo/journal.py`; commit `f8b71b4`). Since 13 Oct every press writes its timings in the day log (commit `98c850f`; T29):

```
pedale : appui
pedale : colis photo X ms, copie Y ms, envoi+poste Z ms
```

**To collect for the developer:** a morning of these lines from the day log, for example with `Select-String -Path "<day log>" -Pattern "pedale :"`. The slow stage is the biggest of X (camera), Y (light copy) or Z (upload and station).

### PH-6 A packed parcel is not in Drive and Catherine never got it

**What you see:** the team thinks a parcel was done, but it is not in the Drive journal and never reached Catherine. Case of 12 Oct: 458910 (bin C13) and 458922 (bin C25) (`feedback/TRACKER.md` T14; `REPORT.md` bug 3).

**Cause:** the parcel was **never validated**. The packer took the photos, then scanned another bin and answered « Oui » to « Passer au bac X ? ». Only « Valider la photo » sends a parcel to Drive and to Catherine. The Drive and the Google account were fine (`REPORT.md` bug 3).

**Fix now:** since 12 Oct the bench never drops a photographed parcel silently: see [BENCH-1](#bench-1-pas-valide-prompt-and-the-pas-valides-list) and the « pas validés » list. Open the list from the red « ⚠ N pas validés » under the day counter, scan the bin (or type the order number on the laptop) and tap « Valider la photo », or record it « Parti à la main » if it already left.

**How to confirm (developer):** in `cbdoo.db` (copy it first, with its `-wal` and `-shm` files) the parcel row has photos but `e7` (validation time) is NULL and there is no `poste_journal` row (`REPORT.md` bug 3).

### PH-7 Journal not sent and photos not in Drive

**What you see:** the tablet footer says « Journal : N colis pas encore envoyé(s) »; the journal sheet "CBDOO - Journal des colis" stops getting rows and photos.

**How it works:** on « Valider la photo » (and on Catherine's verdict) the station queues the parcel in its database; a thread posts it to a Google Apps Script web app, which saves the photo in Drive (`Photos/<date>/<order>_<bin>.jpg`) and writes one row per parcel in that carrier's tab (Colissimo, Chronopost, GLS, Autres). Packing is never blocked; the queue retries, backing off from 30 s to 5 minutes (`software/HANDOFF_2026-09-15_bench_golive.md` section 7; commit `1817b89`; `software/cbdoo/journal.py`).

**Likely causes**

1. No internet on the laptop ([NET-2](#net-2-no-internet-on-the-laptop)).
2. The Apps Script or its Google account fails. The script runs "as Me" for the account that deployed it, Saad's personal Gmail; its Drive fills at about 3.5 GB a month against 15 GB free (`REPORT.md` 5.5; `_HANDOVER` `cbdoo-pipeline-HANDOVER.md` section 9). If that account is full, closed or suspended, the journal stops.
3. One row that cannot be sent holds back every later row: the queue stops at the first failure on purpose, to keep packing order (`docs/2026-10-06_station_blockers.md` #42, status after later commits unverified).

**How to confirm:** the health line field `journal N en attente (error)` gives the error text ([section 2b](#2b-where-to-look-diagnostic-tools)).

**Fix**

1. Fix the internet if needed; the queue empties by itself.
2. If the error mentions storage or quota: free space in the Drive of the account that owns the script, or move the journal to a CBDOO account (developer: redeploy the script from that account and put the new `journal_url` in the config, then rebuild the Setup; see [it-runbook.md](it-runbook.md)).
3. Do not delete a parcel's local photos to free space while its journal row is not sent: the local file is then the only copy (`docs/2026-10-06_station_blockers.md` #25).

### PH-8 A packed parcel rescanned shows no photo

Fixed 14 Oct (`feedback/TRACKER.md` T37, commit `8c65697`, Setup `2026.10.14.1239 photos-planning`). A packed parcel reopened (its bin scanned again, or Catherine's red band) shows its last validated photos for display only, captioned « Photos validées à HH:MM » (or « le JJ/MM à HH:MM »). They never count for « Valider »: a new photo is needed to validate again. « ← Retour au scan » leaves without changing anything. Typing a packed order's **number** only shows its bin; scan the bin or type the bin code to see the photos (session of 2026-10-14).

### PH-9 Internal Server Error on every pedal press

**What you see:** each pedal press flashes « Internal Server Error »; later ticks and « Valider » fail the same way (`docs/2026-10-06_station_blockers.md` #25).

**Suspected cause:** the disk is full. Photos (3 to 12 MB per 4K still) and logs are never pruned; there is no free-space check (`docs/2026-10-06_station_blockers.md` #25; no `disk_usage` or cleanup code in `software/cbdoo/` as of `1023f95`).

**How to confirm:** `software/sonde_poste.ps1` prints `c_freeGB` and `photos_GB`; or check drive C: in Explorer.

**Fix:** call the developer. Only originals whose journal row was already sent may be removed, and never when the journal is off (`docs/2026-10-06_station_blockers.md` #25).

---

## 7. Bench workflow (parcels)

### BENCH-1 PAS VALIDE prompt and the pas valides list

**What you see:** a red heading « PAS VALIDÉ : Catherine ne le recevra pas » with three buttons, and/or a red « ⚠ N pas validés » under the day counter (`software/web/poste.html`).

**When it appears:** you answer « Passer au bac X ? » or tap « Retour au scan » while the open parcel has a photo but was not validated (commit `48f4a17`, 12 Oct).

**The three choices (`software/web/poste.html`, commit `48f4a17`)**

| Button | Effect |
|---|---|
| « Continuer ce colis » | stays on the parcel |
| « Valider puis passer au bac X » | the normal validation, then opens bin X (offered only when validation would go through) |
| « Ne part pas aujourd'hui » | sets the parcel aside, then opens bin X |

Nothing is ever validated automatically: an automatic validation would skip the packer's own photo check (`REPORT.md` section 3, "Not worth doing").

On a **retake** (a parcel validated once, new photo not validated) the heading says « Nouvelle photo pas validée : Catherine garde la première » and « Ne part pas aujourd'hui » is not offered (commit `bcea69b`).

**The « pas validés » list:** today's (and the last 4 days') parcels photographed and never validated show as a red « ⚠ N pas validés » under the day counter; a touch opens the list (commits `48f4a17`, `9b8df5b`, `da73b68`; `REPORT_JOURS = 4` in `software/cbdoo/poste.py`). Each line says how to reopen it: scan the bin, or « tapez le numéro de commande N » when a later paste gave its bin to another order (commit `bcea69b`).

**« Parti à la main »:** a parcel packed and sent outside the station (a manual day) is recorded with the « Parti à la main » button on its line of the list: first touch asks « Confirmer : parti à la main » for 5 s, second touch records it. The journal then says « Parti à la main » with its photo if one was taken, it leaves the list and it stays out of Catherine's queue (commits `72d5216`, `6f13630`).

### BENCH-2 The day counter is lower than expected

**What you see:** « Aujourd'hui : x / y colis » and per carrier « Colissimo 9/25 … » with fewer done than parcels sent (`feedback/whatsapp_2026-10-09_to_10-12/michal.txt` context 8 Oct 19:15: "is it possible that some processed orders were not counted?").

**Cause:** the counter counts only parcels validated with « Valider la photo » (`REPORT.md` section 6, M24). On 8 Oct the bench stopped being used at 14:48 because two red bands hid « Valider » (fixed by `2a0a11d`), and other parcels were left by bin switches or Jay's changes.

**How to read the footer now (commits `2136213`, `befbd11`, `da73b68`)**

1. Touch « Aujourd'hui : x / y colis › »: the list « Pas comptés dans « Aujourd'hui » » names every order not validated, by sack, with its bin and stage (open, photo taken, k / n ticked, not started).
2. Each sack shows packed over « contrôlés N » (packed and answered OK by Catherine, nothing holding it since).
3. « À garder : N » (red while N > 0) lists the parcels packed today that must **stay out of the sack** at pickup, and why: Catherine's Erreur, Jay's change after packing, not answered yet, carrier unknown (« ? »).

**18:00 recap:** the daily Slack recap (#expedition) has a « Pas validés » line; its « Pas contrôlés à 14h » cutoff can be changed with `{"controle_avant": "HH:MM"}` in `recap_reglages.json` beside the database (commits `2136213`, `9b8df5b`, `5d94bb9`).

### BENCH-3 Red count mismatch Compte X attendu Y

**What you see:** after « Nombre de produit ? », a wrong count is asked again; wrong twice, the list opens with « Compté N, attendu M » in red (`software/TODO_2026-09-24_table_test.md`, count step; `software/cbdoo/poste.py`).

**Causes**

1. The bags were miscounted.
2. **A box:** since 13 Oct a box's own label is a heading over its bags (no checkbox, never counted); the count is every bag, a box's bags one by one. Case A28 / 458925 « Compté 9, attendu 4 » (commit `98c850f`, T31). A box with no catalogue bags stays one line to tick and count (commit `6f13630`).
3. **Jay changed the order** after the export: « Jay a modifié cette commande : recomptez » ([BENCH-7](#bench-7-jay-changed-the-order-after-the-export)).
4. A gift counts as one bag (`software/TODO_2026-09-24_table_test.md`, count step).

**Fix:** touch the red « Compté X, attendu Y » band to count again (only before the photo; two tries again; commit `98c850f`, T32). If the count is right and the expected number is wrong, do not force it: set the bin aside and ask (see [BENCH-8](#bench-8-a-sticker-names-a-product-that-is-not-in-the-order)).

### BENCH-4 A parcel was set aside by mistake

**What you see:** you chose « Ne part pas aujourd'hui » and the bags turned up, or you picked the wrong order. Before 12 Oct this could not be undone (`docs/2026-10-06_station_blockers.md` #31).

**Fix:** on the laptop's bench window, **type the order number**: since commit `9b8df5b` a typed number opens a parcel set aside in the last 4 days (« Ne part pas aujourd'hui » undone). A parcel set aside today also comes back when its bin is scanned again, unless a later paste gave that bin to another order (commits `9b8df5b`, `4913a65`).

### BENCH-5 Bin scan says the order is already packed

| Message (`software/cbdoo/poste.py`) | Meaning |
|---|---|
| « Commande X déjà emballée à HH:MM » (and « contrôlée OK ») | packed today: the bin reopens it for a **new photo only**, the list is read-only (commit `9fce3fa`; `software/TODO_2026-09-24_table_test.md`) |
| « Commande X déjà emballée le JJ/MM à HH:MM : rien à refaire » | packed on an earlier day; the sheet lists it again. Nothing is reopened (commit `bfd0bdb`) |
| « Nouvelle commande dans le bac X : scannez-le à nouveau » | the sheet now gives bin X to a new order: scan again to open it |

### BENCH-6 Catherine's error icon and corrections

**What you see:** a red « ⚠ N » icon top right of the tablet; touching it lists the parcels Catherine sent back, without the words « bac » and « commande » (commit `93c65ba`).

**Steps**

1. Finish the parcel in hand. Corrections can only start between two parcels (« Terminez le colis en cours », `software/HANDOFF_2026-09-18_controle.md`).
2. Touch the icon, then the parcel. Take it out of its carrier sack.
3. Fix the parcel as Catherine's note says; the problem stays written in the orange header.
4. Press the pedal: **a correction needs a new photo**. « Correction : prenez une nouvelle photo (pédale), puis validez » (commit `9fce3fa`). The old photo is never sent back.
5. Tap « Valider la photo ». The parcel goes back to the head of Catherine's queue marked « Corrigé », with her note « Vous aviez signalé : … » (commit `a40c8e9`).

### BENCH-7 Jay changed the order after the export

Since 8 Oct the bench re-reads the shop note every minute and at each scan (commit `93c65ba`; `docs/CONTRAT_NOTE_COMMANDE.md`).

| On the tablet | What to do |
|---|---|
| a line « ajouté par Jay » with « Imprimer l'étiquette » | print its sticker from the tablet, put the bag in, tick it. A second tap is refused while the first sticker is on its way (commit `36ae073`) |
| a line « retiré par Jay : ne pas mettre » | do not put that bag in |
| « Jay a modifié cette commande : recomptez » | count again |
| footer « Note SAV non vérifiée sur le site » | the shop note of the open parcel could not be read yet (shop slow or down): Jay's latest change may be missing |
| a parcel packed today, then changed by Jay | it comes back under the red icon to redo with a new photo |

Jay's comment that is not a product change must be written after the CRM's long dash (Unicode U+2014) or ` -- `, otherwise it can be read as a bag (`docs/CONTRAT_NOTE_COMMANDE.md`; `REPORT.md` K08).

### BENCH-8 A sticker names a product that is not in the order

**Rule:** the packer stops and asks: it is a break of the order-note contract (`docs/CONTRAT_NOTE_COMMANDE.md`, last line).

**Known cause (9 to 12 Oct):** the team's Google Sheet and the station both turned Jay's CRM line « Ajouter N g X » into a sticker; the sheet's copy carried the order's gift name and batch (A13 / 458679 printed AMNESIA HAZE for QUEEN CALI HAZE; also 458741, 458736, 458779) (`REPORT.md` bug 2; T04, T05).

**Fixed in code:** commit `83dfe88` (12 Oct) drops the sheet's copy (a "gift echo") before applying Jay's lines; commit `1fcbc3a` makes sure the guard never leaves a bag without a sticker. Since 16 Oct the drop is written only in that order's `journal.csv` line, not on the page (commit `958c2d2`, T44). The agreed owner of Jay's lines is the station; the sheet only reads `KDO1:` lines (`docs/CONTRAT_NOTE_COMMANDE.md`).

**If it happens again:** keep the sticker and the bag aside, note the order and bin, and check whether someone changed the sheet's gift formulas (Michal) or the CRM wording (Karol) without announcing it (`docs/CONTRAT_NOTE_COMMANDE.md`, "Changing anything").

### BENCH-9 A bag of another order is on the mat

**What you see:** « Sachet de la commande Y : il n'est pas de ce colis ! » (`software/cbdoo/poste.py`).

The QR camera read the doypack QR of a bag that belongs to another order. A doypack QR reads `C<order>X<bag>X<bags in the order><product>`, for example `C453640X2X3K7Q` (stickers printed before 2026-11-14: `453640-2/3-K7Q`, still read) (`software/cbdoo/qrcam.py` docstring; the older `docs/EXPEDITION_OPERATOR_GUIDE_FR.md` still describes one shared QR per order). Take that bag off the mat and put it back in its own bin.

Doypack stickers carry a QR only when « Contrôle des sachets par la caméra » is on (top of « Vérifier les appareils »). Off, only the camera test labels do, so this message then means a test label is lying on the mat.

### BENCH-10 End of day and day reopened

« Fin de journée » (between two parcels, footer) tells Catherine no more parcels come today; it first names orders not validated, parcels she sent back and parcels Jay changed. A parcel validated after it, or a new export, reopens the day by itself and the bench says « Journée rouverte » (orange flash). « Rouvrir la journée » undoes it by hand. The next day starts open (commit `a40c8e9`, T16).

---

## 8. Printers and labels

Windows printer queues seen on the laptop on 14 Oct (`feedback/images/lukas_10-14_0756_3ABDE1388E.jpg`): « IMPRIMANTE LOGISTIQUE » (default printer; an HP LaserJet Pro MFP 4102fdn labelled "IMPRIMANTE LOGISTIQUE", `feedback/images/lukas_10-14_0757_3AA8769B36.jpg`), « ZDesigner ETIQUETTE CBDOO », « ZDesigner EXPEDITION », and a second « IMPRIMANTE PRODUCTION… » (partly hidden in the photo). The station finds its printers **by name** (`software/cbdoo/api.py`, `zpl.py`, `planning.py`, `transporteur.py`):

| Job | Queue the station looks for | Config override (developer) |
|---|---|---|
| Doypack bag stickers, step 3 | a name with « ETIQUETTE » and « CBDOO » | `etiquettes_imprimante` |
| Order planning, step 4 | a name with « Logistique » | `planning_imprimante` |
| Carrier labels, step 5 and reprints | a name with « EXPÉDITION » | `transporteur_imprimante` |

Renaming the Windows queue so it contains the expected words is the fix that survives every Setup; a `config.json` override is overwritten by the next Setup unless it is put into `label_button/private/config_live.json` before the build (`docs/2026-10-06_station_blockers.md` #19).

### PRN-1 Zebra printer not found

**Full text:** « Rien n'est imprimé » / « Imprimante Zebra introuvable sur ce PC (un nom avec « ETIQUETTE » et « CBDOO »). Ajoutez "etiquettes_imprimante": "\<nom exact>" dans label_button\config.json. » / « Vérifiez que la Zebra est allumée, puis recliquez. » (`software/cbdoo/api.py`; `software/web/etiquettes.html`).

**Causes:** the queue was renamed (a driver reinstall names it after the model), or Windows added a duplicate « ZDesigner ETIQUETTE CBDOO (Copie 1) » when the USB cable moved to another port, leaving the original offline. With a duplicate the page may even say ✓ while nothing prints, because the first name match is the dead original (`docs/2026-10-06_station_blockers.md` #19).

**Fix:** in Windows Settings › Bluetooth et appareils › Imprimantes et scanners, find the Zebra that is online and make sure its name contains « ETIQUETTE » and « CBDOO »; remove or rename the dead duplicate. Then click « Imprimer » again. Plug the Zebra back into its usual USB port.

### PRN-2 Planning printer not found or offline

**What you see:** step 4 « Imprimer le planning » answers « Rien n'est imprimé » / « Imprimante Logistique introuvable sur ce PC (un nom avec « Logistique »). Ajoutez "planning_imprimante": "\<nom exact>" dans label_button\config.json. » (`software/cbdoo/api.py`), or the printer simply does not print. On 14 Oct Windows showed « IMPRIMANTE LOGISTIQUE · Par défaut, Hors connexion » while the printer was switched on; Lukas had to reboot the laptop and said it happens often (`feedback/messages.log` 2026-10-14 07:55 to 08:11).

**Cause of the 14 Oct case: unverified.** No log analysis of it exists in the sources. How the HP is connected (USB or network) is unverified. If it is a network printer, a Livebox restart renumbering devices (as on 9 Oct, [NET-1](#net-1-the-laptop-address-changed-after-a-livebox-restart)) is one possible cause: unverified.

**Steps (general Windows steps, not verified on this laptop)**

1. Check the printer is on, has paper and shows no error on its own screen.
2. In Windows Settings › Bluetooth et appareils › Imprimantes et scanners, open « IMPRIMANTE LOGISTIQUE », open its print queue, cancel stuck jobs, and make sure "use printer offline" is not ticked.
3. If it stays « Hors connexion »: switch the printer off and on; then try printing a Windows test page.
4. Rebooting the laptop worked on 14 Oct, but during a labels round use « Ne fermez pas cette fenêtre » and resume afterwards ([GS-5](#gs-5-export-already-done-after-a-restart)).

**Workarounds in the station**

- Without internet, step 4 prints the planning kept for today's export (commit `5437ae0`).
- An older export's planning: « Réimprimer une ancienne commande » › « Réimprimer le planning » or « Voir le planning » (only for plannings printed or viewed after the 14 Oct install) (commit `5437ae0`, T41).
- « Voir le planning à l'écran » opens it in the browser. When printing from Chrome's dialog, pick « Imprimante Logistique » explicitly: Chrome remembers the last printer, which can be a Zebra (`docs/2026-10-06_station_blockers.md` #17).

**To log the next occurrence (for the developer):** the time (France), the Windows status text, and whether the printer was reachable from its own screen.

### PRN-3 Green tick but nothing came out

**What you see:** « ✓ 52 étiquettes envoyées à la Zebra » or the carrier step green, but no label came out.

**Cause:** a job accepted by the Windows queue counts as printed: the station does not read the printer status. A stuck or offline queue shows green; when it unblocks, every retry prints, giving duplicates (`docs/2026-10-06_station_blockers.md` #18, Open; the 2 Oct EXPEDITION incident; status after later commits unverified).

**Fix**

1. Do not click « Imprimer » again and again.
2. Open the Windows queue of that printer, fix the printer (on, paper, error light), clear the stuck job.
3. Reprint only what is missing, by number ([PRN-4](#prn-4-stickers-missing-from-the-roll)).

### PRN-4 Stickers missing from the roll

**Case of 12 Oct:** the stickers at print positions 1 to 3 and 61 were missing from the morning roll; the cause is unconfirmed (a Zebra feed or calibration problem at job start or a roll change fit; an interrupted job does not) (`REPORT.md` bug 7).

**Fix:** « Étiquettes du jour » › « Réimprimer une ancienne commande », switch the view to « Dans l'ordre d'impression » (labels in the order the Zebra prints them, each with its big n°), then use « du n° X au n° Y » to tick a run, and « Imprimer » (commit `9c8bf8b`). A single number or a reversed range works; « 1-3 » typed alone in the first box is that run; anything else answers « Plage impossible » (commit `ae51c01`).

### PRN-5 A reprint made an extra bag

**Case of 9 Oct:** 458757 (bin B34) shipped an extra gift bag after a manual reprint from « Réimprimer une ancienne commande » at 14:14 France (`REPORT.md` bug 7).

**What protects you now (commit `884eff9`):** a reprint of chosen labels asks first, showing each label and when it was first printed, with « Attention : une réimpression = un sachet de plus dans le colis. »; ticks are cleared after a print; every sticker printed is a line of `Desktop\Étiquettes du jour\impressions.csv` (`date;fichier;bac;commande;produit;grammes;motif`). Stickers printed again or on demand carry « Commande N » (commit `03be329`).

**Rule:** never reprint a sticker "to be sure". If a sticker seems missing, count the bags against the planning first.

### PRN-6 Missing product information at Preparer

**What you see:** at step 2 « Préparer », the page asks « Nom du produit », « Poids », batch or category for some products.

**Causes**

1. **A row of the sheet lost its formula.** 14 Oct: tab « Report - Liste etiquettes - produits », row 32 had no formula in columns H and I (name, weight); every product landing on row 32 had no name and weight (SMALL BUD EXTRA 20 g, CANDY OG 10 g). Fixed by copying H31:I31 into H32:I32 (`feedback/TRACKER.md` T34).
2. **A product no longer comes through from the product base.** 15 Oct: the sheet's product base tab no longer had WENEED | SOLERO CREAM (batch 4473); the page asked for its batch, nobody knew it and the sticker printed with no batch (`feedback/TRACKER.md` T43). Saad's session of 16 Oct found the real mechanism: the live sheet's product tab (« Report note -Base de donnée produit - », `label_button/button.py` `PRODUCT_DB_TAB`) is an import of a **separate master file** (tab « Base de donnée ») filtered on its column A checkbox (`where Col1 = TRUE`): only ticked rows come in. Solero's checkbox had been **unticked**, the row was not deleted (TRACKER T43 still says "re-add the row"). A second tab of the live sheet, « Base de donnée produit » (read by the « ContenuBox - pour étiquettes » box tab), imports the same master file with the same `Col1 = TRUE` filter, so an unticked product also drops out of box contents (formulas read in the same session). Since 16 Oct (commit `958c2d2`) the page pre-fills a missing batch or category from the last sticker this station printed for that product, with « Pré-rempli d'après la dernière étiquette imprimée (DATE) : vérifiez sur le pot. » (`software/cbdoo/api.py` `_derniers_imprimes`).
3. A product really missing from the base (a new product).

**Fix (team)**

1. Fill the fields from the jar or the bag. If a value is pre-filled, check it on the jar before « Continuer ».
2. Tell Michal which product; the station's robot account cannot change the master product base (in the 16 Oct session Google refused it access to that file with a 403; TRACKER T43 calls it "Viewer"), so a person must fix it. On 16 Oct Saad chose not to edit the master base himself (his changes to that sheet had broken it before) and asked Michal to do it (session transcript of 2026-10-16; who owns the master file: unverified).

**Fix (sheet owner):** in « Report - Liste etiquettes - produits », show formulas around the row, copy the formula row above into the empty cells. A better long-term fix is one ARRAYFORMULA per column (`feedback/TRACKER.md` T34). For a product missing from the product base: in the master file's « Base de donnée » tab, find the product (Ctrl+F) and **tick its column A checkbox**; re-add the row only if it is really gone. The import then brings it back into the live sheet by itself (how fast: unverified) (session transcript of 2026-10-16).

### PRN-7 A label is cut or the wrong size

In Windows, open the printer's Printing Preferences and set the label size to **9.8 x 15 cm**, not 10 x 15. Push the roll guides until they touch the roll, then run the printer's calibration. Printing a PDF label: choose Fit to page (`docs/EXPEDITION_SETUP_GUIDE.md` section 9). Order 98 x 150 mm rolls (`docs/EXPEDITION_SETUP_GUIDE.md` section 4).

---

## 9. Carrier labels (Colissimo, Chronopost, GLS)

The station asks the shop, through the custom WordPress plugin "CBDOO Étiquettes transporteur", to create the label with the shop's own carrier plugins, then prints the PDF on « ZDesigner EXPÉDITION » (`_HANDOVER` `cbdoo-station` HANDOVER section 1). Every outcome is a line of `Desktop\Étiquettes du jour\transporteur_journal.csv` (`date;export;commande;bac;transporteur;résultat;suivi;raison`) and of the day log (commit `884eff9`).

### CAR-1 A carrier label was refused

**What you see:** on step 5 and the end screen, the warning « ⚠️ Attention : étiquette de livraison non générée pour ces commandes » with each order and its bin (Michal's request of 8 Oct; commit `0bb4dd3`), and the carrier's reason, for example « CURL error: (400) 30312 : Aucune route n'est disponible, veuillez vérifier les données du destinataire et le code produit → rien de réservé » (`REPORT.md` bug 5).

**Cause:** missing or wrong delivery data in WooCommerce (no street number, destination or product code mismatch) (`REPORT.md` bug 5; `feedback/whatsapp_2026-10-09_to_10-12/michal.txt` context 8 Oct).

**Fix**

1. Fix the order's address or data in WooCommerce.
2. If the same round is still open: click « Créer et imprimer » again on step 5, **before** the next export.
3. If a newer export was already prepared: « Réimprimer une ancienne commande », search the order, then « Créer l'étiquette transporteur » (offered for one order the shop says has a carrier and no label yet; confirm; it books, prints and says which bin to place it in by hand) (commit `ee0f2ce`).
4. Never also create it in WordPress: a second booking is a second paid parcel (`REPORT.md` bug 5, "Team rule").

### CAR-2 Label maybe booked, do not recreate

**Full text:** « ⚠️ Étiquette déjà créée (ou PEUT-ÊTRE en cours), pas dans la pile : NE RIEN RECRÉER, ni ici ni dans WordPress » (`software/web/etiquettes.html`).

**Meaning:** the label exists or may be being booked. An uncertain answer holds the order 5 minutes; then the station reads the shop again (commit `ee0f2ce`). Wait, then use the row's reprint; never book again.

### CAR-3 Step 1 says done orders have no carrier label

**What you see:** « ⚠️ N commandes déjà faites n'ont pas d'étiquette transporteur » on step 1 (commit `884eff9`).

**Cause:** an order was prepared (stickers printed) but its carrier label was refused or never made; the next export skips it as « déjà faite » (cases 458921 and 458883, 12 Oct; `REPORT.md` bug 5).

**Fix:** as the box says: still in the sheet, create it at step « Transporteur » (chip at the top) before preparing a new export; out of the sheet, use « Réimprimer une ancienne commande » ([CAR-1](#car-1-a-carrier-label-was-refused)). If the shop did not answer the check, step 1 says so instead of hiding the box (commit `7f01492`).

### CAR-4 Reprinting a carrier label from the tablet

Since 14 Oct an open or corrected parcel has « Réimprimer l'étiquette transporteur » on the tablet: two touches within 5 s; it prints the existing label and never books one (commits `8c65697`, `c65fef8`, T40).

| Answer | Meaning |
|---|---|
| « Pas encore d'étiquette transporteur » / « faites-la depuis Étiquettes du jour » | the label was never made: create it from « Étiquettes du jour » |
| « encore en route » | a reprint of this order is printing |
| « déjà réimprimée » | it was reprinted less than a minute ago: look at the printer |
| « Étiquette pas imprimée (…) : rallumez l'imprimante, puis réimprimez » | the printer failed; nothing was booked |

The button is hidden when carrier labels are off on this station.

### CAR-5 EXPEDITION printer not found

**What you see:** « Imprimante EXPÉDITION introuvable sur ce PC : rien n'est créé. Ajoutez "transporteur_imprimante": "\<nom exact>" dans label_button\config.json. » (`software/cbdoo/api.py`).

The station checks the printer before booking, so nothing was booked (`software/cbdoo/api.py`). Rename the Windows queue so it contains « EXPÉDITION » (see the printer table in [section 8](#8-printers-and-labels)), then click again.

### CAR-6 Carrier labels in the pile are one bin off

**Cause:** an order refused in the middle of a run leaves a hole: every label after it lands one bin early (case A16 / 458527, 8 Oct; commit `0bb4dd3`).

**Fix:** the warning lists, in three groups, the orders not generated, the ones already or maybe booked, and the ones printed apart after the pile: place those labels by hand on their bins (commit `0bb4dd3`).

### CAR-7 GLS did not answer

A lost GLS answer (« GLS n'a rien répondu ») was treated as "nothing booked" in the 12 Oct code, so a retry could pay a second parcel (`REPORT.md` bug 5 and 5.2). Whether a distinct "no answer" code was built since: unverified. Before any retry of that order, check in the shop (WooCommerce order, GLS label) whether a label exists; if it does, reprint it, never book again.

---

## 10. « Étiquettes du jour » and the Google Sheet (label button)

The labels page reads the newest WooCommerce export in the laptop's Téléchargements, pastes it into CBDOO's Google Sheet "Préparation Commande", reads back bins and labels, writes `EXPORT ETIQUETTE.xlsx` and prints (`label_button/button.py`; `software/web/etiquettes.html`). Steps: 1 export found, 2 « Préparer les étiquettes », 3 print stickers, 4 planning, 5 carrier labels, end screen.

### GS-1 No internet or Google not answering

**Cause:** « Le PC n'a pas internet » = Google cannot be reached (no Wi-Fi, Livebox down, no DNS). « Google ne répond pas » = Google answered "too many requests" or its own error (`label_button/button.py`, classes `SansInternet`, `GoogleNeRepondPas`; commits `15eca10`, `1fcbc3a`). Before 12 Oct this showed as « le poste a répondu 500 » and the page switched to the paste-by-hand instructions (12 Oct, 07:41 to 09:31 France, `REPORT.md` bug 4).

**Fix:** see [NET-2](#net-2-no-internet-on-the-laptop). Nothing was pasted, marked or booked: click again once the internet is back. **Never paste the export into the sheet by hand** in the meantime.

### GS-2 Google refuses the button key

**Full text starts:** « Google refuse la clé du bouton. Le plus souvent l'horloge du PC n'est pas à l'heure : Paramètres Windows > Heure et langue > Date et heure > « Définir l'heure … » (`label_button/button.py`).

**Fix:** in Windows, Settings › Heure et langue › Date et heure: set the time automatically and synchronise now. Then click again. (Met on 15 Sep: `docs/2026-10-06_station_blockers.md` #8.)

### GS-3 Google refuses access 403 or 404

**Cause:** the sheet is not shared with the robot (service account) as **Editor**, or the sheet ID in the config is wrong (`label_button/button.py`). Another known cause: a Setup built with the wrong config. The default `--config` of `make_station_setup.py` is a trial copy; production Setups are built with `--config label_button/private/config_live.json --version-a --transporteur` (`REPORT.md` section 3, item 17).

**Fix (developer):** check sharing of the live sheet with the robot's address (it is the `client_email` in `label_button/private/service_account.json`, in the `_SECRETS` package), and check `/version` and `software/setups/versions.txt` that the installed Setup says "(version A, transporteur)". See [configuration.md](configuration.md).

### GS-4 No export found

**Full text:** « aucun export WooCommerce (.xlsx avec « Order Number » en A1) dans \<dossier>. » (`label_button/button.py`).

**Fix:** make the export on **this** laptop: WooCommerce › Commandes › tick the « En cours » orders whose « État d'export » is « - » › Actions groupées › Exporter en XLSX › Appliquer; leave the file in Téléchargements. An export made on another PC must be copied into this laptop's Téléchargements (`docs/Button Guide.docx`, sections 3 and 5). Only the newest export is used (`docs/2026-10-06_station_blockers.md` #29).

### GS-5 Export already done after a restart

**What you see:** after a restart or a reload during a round, step 1 says « Cet export (HH:MM) est déjà fait » while the planning or the carrier labels were not printed yet (`REPORT.md` bug 6; T07).

**Fix (since commit `ae5c2d7`, 12 Oct):** at opening, an unfinished round of **today** is offered with « Reprendre là où j'en étais ». Resuming restores the step chips, the step and the carrier refusals; it never prepares, books or prints by itself. A round from an earlier day is not offered (commit `ae51c01`). You can also click the step chips at the top (4 Planning, 5 Transporteur).

**Prevention:** « Ne fermez pas cette fenêtre pendant une tournée. » (`software/web/etiquettes.html`). The round is saved in `tournee_du_jour.json` beside the database.

### GS-6 Orders already done before

**What you see:** « N commandes à préparer (k déjà faites avant, pas refaites) » with the list under it (commit `95f988e`).

**Meaning:** those orders were prepared in an earlier export (the list names the export and its time, and the bin while the sheet still has it). Typical cause: the order's carrier label failed, so it stayed « En cours » in WooCommerce and was ticked again (case 458527 on 8 Oct). Check its carrier label: [CAR-3](#car-3-step-1-says-done-orders-have-no-carrier-label).

### GS-7 A new export arrived, finish this one first

**Full text:** « Un nouvel export (HH:MM) est arrivé » / « Finissez d'abord celui-ci (étiquettes, planning, transporteur). » / « Ensuite, à la fin, cliquez sur « Recommencer » : le nouvel export sera pris. » (`software/web/etiquettes.html`).

**Fix:** finish the current round (print, planning, carrier labels), then « Terminer » and « Recommencer (nouvel export) ».

### GS-8 Bins refused

| Message (`label_button/button.py`) | Fix |
|---|---|
| « le bac X n'est pas coché dans « Technical - BACS OK ». » | pick an active bin, or tick that bin in the sheet. The message names « Technical - BACS OK », but the tab the code reads the active bins from is « Technical - liste des bacs » (`label_button/button.py` `TABS["active_bins"]`) |
| « N commandes mais seulement M bacs actifs à partir de X. » | start from an earlier bin. If no bin works (more orders than active bins), it cannot be split from the page (`docs/2026-10-06_station_blockers.md` #14): ask the developer |
| « pas de premier bac dans « Paramètre - 1er bac à définir » (B3). » | set the first bin in that tab |

### GS-9 The sheet has not finished calculating

« la feuille n'a pas fini de calculer après N s. Rien n'est produit : relancez le bouton. » (`label_button/button.py`). The sheet was slow; click again with the same export (`docs/CBDOO_Etiquettes_Test_Equipe.docx`).

### GS-10 A file is open in Excel

- « … est ouvert (Excel ou ZDesigner) » or « … est illisible : le renommer, puis recliquer »: close `EXPORT ETIQUETTE.xlsx` (or rename the unreadable file), then click again (`docs/Button Guide.docx`; `label_button/button.py`).
- Do not save `journal.csv` in Excel: French Excel rewrites its dates, and « Réimprimer une ancienne commande » can then no longer find old orders (« Commande N introuvable ») (`docs/2026-10-06_station_blockers.md` #40; status after later commits unverified).

### GS-11 Sheet tab not found

« onglet « X » introuvable dans la feuille : a-t-il été renommé ? » (`label_button/button.py`). A tab of the Google Sheet was renamed; tabs are matched by exact name. Rename it back (ask the sheet owner).

### GS-12 Orders vanished or changed on the bench after a sheet edit

**Causes**

1. **"Restore this version" on the live sheet.** On 9 Oct the live sheet was restored 5 times and on 12 Oct once (13:53 Algeria time, to the 06:37 version). A restore erases every station paste made after the chosen version, so the bench's view of the day changes; it is linked to the 458910 / 458922 case (`feedback/TRACKER.md` T22; `REPORT.md` section 9).
2. **A hand paste** into the live sheet rebuilds what the bench lists (`REPORT.md` bug 2, "Also seen").

**Since 12 Oct:** the bench keeps the note it first saw for each order; a later hand paste or a restored version with another note changes neither that note nor the bench's list (commit `eeda7ab`; `docs/CONTRAT_NOTE_COMMANDE.md`). Parcels photographed and not validated stay listed for up to 4 days (commit `9b8df5b`).

**Rule:** never restore the live sheet; to look at an old version, make a copy of it (`feedback/TRACKER.md` T22).

### GS-13 SAV check not done

« N commandes n'ont pas encore été vérifiées », with the yellow button « Préparer quand même les étiquettes ». This is information from Jay's `/sav` page (he types the last order he checked); it never blocks (commit `7ba0645`).

### GS-14 A prepared export came out wrong

Once « Préparer » succeeded, its orders are in the memo `etiquettes_imprimees.json` and a new export of the same orders is refused (« … ont déjà leurs étiquettes »). As of 6 Oct the only way out was a developer editing that memo (`docs/2026-10-06_station_blockers.md` #34). A later fix: unverified. Call the developer; do not delete the memo.

---

## 11. Remote access (Catherine, Jay, AnyDesk)

How it is set up: [remote-access.md](remote-access.md). Short version (`feedback/TRACKER.md` T47; `software/web/devices.html` card 6; `software/cbdoo/api.py`):

```mermaid
flowchart LR
    C["Catherine, Philippines"] -->|"controle.lume33.cloud/controle with her key"| CF["Cloudflare tunnel poste-lumecav"]
    CF -->|"service Cloudflared on the laptop"| P8001["Station port 8001, key check"]
    C -.->|"spare link"| TS["Tailscale Funnel"]
    TS -.-> P8001
    P8001 --> DB[("Laptop: queue and photos")]
    W["Station, once a minute"] -->|"GET /version through the public link"| CF
```

- Catherine's key is in `%LOCALAPPDATA%\CBDOO Station\cle_distante.txt`; the full link (address plus key) is on « Test du poste » card 6 with a « Copier le lien » button. **The link is the key: never screenshot card 6, never post the link anywhere public** (`software/HANDOFF_2026-09-20_controle_distant.md`, "Une règle").
- Her key opens only her page and its calls; everything else on port 8001 answers 403 (commit `2978fbe`, 13 Oct).
- Since Setup `lien-cloudflare` (16 Oct), the station opens her link **from the internet** once a minute and counts it alive only when this very station answers (commit `1023f95`).

### REM-1 Catherine's link does not open

**What you see**

- Catherine: « This site can't be reached » (browser error) (`feedback/TRACKER.md` T47).
- Bench and tablet (since 16 Oct): « Le lien de Catherine est coupé depuis HH:MM », between parcels or in the footer (`software/web/poste.html` `ligneCatherine()`).
- « Test du poste » card 6 in red: « Coupé depuis HH:MM (vu depuis Internet : \<raison>). »
- Health line: `lien COUPE depuis HH:MM:SS (reason, service Cloudflared STATE)`.

The band appears after two missed checks in a row (about 2 to 3 minutes); a Cloudflare challenge counts as "cannot tell", never as down (commit `1023f95`).

**Fix: follow what card 6 says** (`software/web/devices.html`, the text depends on the reason):

| Card 6 / log reason | Where it broke | Fix |
|---|---|---|
| contains `STOPPED` | the tunnel service on the laptop is stopped | admin PowerShell on the laptop: `Start-Service Cloudflared` |
| contains `absent` | the service is not installed any more | reinstall it from the Cloudflare dashboard: tunnel `poste-lumecav`, its « service install » command (the command carries a secret token: never paste it into a document or a chat) |
| contains `autre poste` or `cle refusee` | the link reaches another station than this one: a second `poste-lumecav` connector runs somewhere else | stop that other connector |
| service `RUNNING` | the problem is past the laptop: internet, or Cloudflare | check the laptop's internet ([NET-2](#net-2-no-internet-on-the-laptop)); then restart the station with « Redémarrer le poste » |
| card 6 red: « Aucune adresse publique sur ce portable : ni le tunnel Cloudflare (« lien_public » dans config.json), ni Tailscale Funnel. » | the station knows no public address at all. The installed exe defaults to `controle.lume33.cloud` (`LIEN_PUBLIC` in `software/cbdoo/api.py`), which a `"lien_public"` key in `label_button\config.json` overrides; an empty value there, with no Tailscale Funnel either, gives this message (a copy run from source has no default) | developer: check `lien_public` in the config ([configuration.md](configuration.md)); spare meanwhile: Tailscale `funnel --bg 8001` ([REM-2](#rem-2-the-spare-tailscale-link-does-not-open)) |
| any | while it is fixed | send Catherine the **spare** link (« Copier le lien de secours » on card 6) |

Card 6 shows neither « Vérifié » nor « Coupé » during the first minute after a start, and while Cloudflare answers the probe with a challenge: the state is then unknown, never "down" (`software/cbdoo/api.py` `_lire_lien()` returns "cannot tell" on a `cf-mitigated` header).

**Also check:** the station runs and port 8001 is open: `Test-NetConnection 127.0.0.1 -Port 8001` must say `True`, otherwise restart the station (session of 2026-10-16). The laptop must be awake ([SVC-7](#svc-7-the-laptop-went-to-sleep)).

**Confirm from outside:** about a minute after the fix, card 6 says « Vérifié depuis Internet : il répond. ». Opening her link on the laptop proves nothing (session of 2026-10-16). To test by hand, use a phone on 4G with Wi-Fi off.

`Restart-Service Cloudflared` is the standard Windows way to restart the service; it is not recorded as tried on this laptop (unverified).

**Code note:** the outside check, the band and the new card 6 are in commit `1023f95`, present in `france-cbdoo/cbdoo-pipeline` `setup3/integration` and in `france-cbdoo/cbdoo-station` `main` (sync `d3f78e2`). An older copy (Saad's personal `SaadLab06/cbdoo-station` at `ce6a035`, or `cbdoo-pipeline` `main`) does not have them: there, card 6 shows the Tailscale link only.

### REM-2 The spare Tailscale link does not open

**What happened on 16 Oct** (`feedback/TRACKER.md` T47; session of 2026-10-16): Catherine's link (then the Tailscale Funnel link) died overnight (on the morning of 16 Oct the tablet said « ne contrôle plus depuis 19 h 40 »: 19 hours 40 minutes without a request from her page, a duration printed by `veille()` in `software/web/poste.html`, not a clock time) and worked again at about 12:30 France time on 16 Oct (10:27 UTC in Saad's session log; the TRACKER log line says "~12:30" in a file whose stated convention is Algeria time, so that line is really France time). On the laptop, the station, port 8001, the Tailscale login and « Funnel on » were all fine, and the link opened on the laptop itself. But the public name did not exist in the internet's DNS. `tailscale funnel --bg 8001` changed nothing. `Restart-Service Tailscale` republished the name within about a minute; one of three relays answered at once, the others caught up later. The station's health line stayed green because it only read Tailscale's own state.

**Fix (admin PowerShell on the laptop)**

```powershell
& "C:\Program Files\Tailscale\tailscale.exe" status      # NeedsLogin or Logged out: run "... tailscale.exe up" and sign in
Restart-Service Tailscale                                  # what fixed it on 16 Oct
& "C:\Program Files\Tailscale\tailscale.exe" funnel status # must show the ts.net address forwarding to 127.0.0.1:8001
& "C:\Program Files\Tailscale\tailscale.exe" funnel --bg 8001   # only if the funnel is missing
```

The Windows installer does not put `tailscale` on the PATH: use the full path (`docs/2026-10-06_station_blockers.md` #23). If the name is still missing, check in the Tailscale admin console (the production account named in T47) that the machine has a Funnel badge and that MagicDNS and HTTPS Certificates are on (session of 2026-10-16). Before re-testing from a PC, run `ipconfig /flushdns` and use a new tab: Windows keeps the "not found" answer a few minutes.

### REM-3 Invalid or expired link

Catherine (or you) sees the raw text `{"detail":"Lien invalide ou expire"}` (HTTP 403 from the station's door; written without the accent, `software/cbdoo/distant.py` `Porte._refuser()`).

**Causes:** the address has no `?k=` key or only part of it (a half-selected link sent on WhatsApp), or the key was rotated and she uses an old bookmark (`software/web/devices.html` copy button comment; `docs/2026-10-06_station_blockers.md` #22).

**Fix:** on « Test du poste » card 6, click « Copier le lien » and send the whole link. Once opened with the key, a cookie keeps her signed in for a year (`software/HANDOFF_2026-09-20_controle_distant.md`).

### REM-4 Hors ligne on Catherine's page

**What she sees:** « hors ligne » and « Le poste ne répond pas. La page réessaie toute seule. » (`software/web/controle.html`).

**Causes:** the laptop is off or asleep, the station is down, or the laptop has no internet. An open page retries by itself (every 5 s) and recovers alone; a fresh load during an outage gives a browser error (`REPORT.md` 5.1). Since 12 Oct a drawing error on her page says « Erreur d'affichage » instead of « hors ligne » (commit `e49201a`).

**Fix:** check the laptop and the station ([SVC-1](#svc-1-the-station-does-not-answer)), the internet ([NET-2](#net-2-no-internet-on-the-laptop)) and the link ([REM-1](#rem-1-catherines-link-does-not-open)). Ask her to keep the page open all day.

### REM-5 Catherine no longer checking

**What you see on the bench:** « Catherine ne contrôle plus depuis 25 min · 3 colis en attente », or « Catherine n'a pas ouvert sa page depuis le démarrage du poste · N colis en attente » (`software/web/poste.html` `veille()`; commit `a40c8e9`).

**Meaning:** parcels wait for her and her page has asked nothing through her link for 10 minutes. A `/controle` tab open on the warehouse network does not count. If the link itself is dead, the bench shows [REM-1](#rem-1-catherines-link-does-not-open)'s band instead (it is the cause).

**Fix:** tell Michal so he can reach Catherine. Remember the time difference: her 10:00 in the Philippines is 04:00 in France (session of 2026-10-16).

### REM-6 Catherine's link leaked

The link was screenshotted or posted (it happened on 20 Sep, and the link was in WhatsApp and in 79 log lines in Oct: `software/HANDOFF_2026-09-20_controle_distant.md`; `REPORT.md` bug 8).

**Rotate the key:** delete `cle_distante.txt` in `%LOCALAPPDATA%\CBDOO Station`, restart the station (« Redémarrer le poste »), copy the new link from card 6 and send it to Catherine. The old link stops working immediately. Same for Jay with `cle_sav.txt` (`software/HANDOFF_2026-09-20_controle_distant.md`). Since 12 Oct the logs mask the key (commit `f772913`).

**Status on 16 Oct: not rotated.** The key in Catherine's link on 16 Oct (Tailscale in the morning, Cloudflare in the afternoon, "same key" per `feedback/TRACKER.md` T47) is the one posted in the WhatsApp chat on 9 Oct (`feedback/whatsapp_2026-10-09_to_10-12/michal.txt` L009; compared by eye, value not copied). Rotation was recommended on 12 Oct (`REPORT.md` bug 8; `VERIFY_ROUND2.md`) and is still to do. Rotating means sending Catherine (and Jay, if his key is rotated too) a new link.

### REM-7 Remote access to the laptop (AnyDesk) lost

On 12 Oct AnyDesk unattended access broke because Saad was logged out of the paid account; Lukas granted access again from the laptop (`feedback/TRACKER.md` T21; `feedback/messages.log` 2026-10-12 14:57). Someone on site must accept the AnyDesk request. Whose AnyDesk account it is: unverified (`_HANDOVER` `cbdoo-pipeline-HANDOVER.md` section 9). See [remote-access.md](remote-access.md).

---

## 12. Station service and crashes

How the station runs (`software/run_station.py`; `software/README.md`): a `--service` watchdog starts at Windows log-on (Startup folder) and keeps the server alive; the desktop icons run `--app` windows; « Redémarrer le poste » runs `--redemarrer`. Data in `%LOCALAPPDATA%\CBDOO Station`, so an install never touches it.

### SVC-1 The station does not answer

**What you see:** every screen says « Le poste ne répond pas » or « hors ligne », or `http://localhost:8000/version` does not load on the laptop.

**Fix (team)**

1. Wait one minute: the watchdog restarts a dead server within seconds (`REPORT.md` section 2, "Already handled").
2. Double-click the desktop icon « Redémarrer le poste ». It asks: « Redémarrer le poste d'expédition ? … Pas pendant « Préparer les étiquettes » ni pendant une impression. » Click OK (`software/run_station.py` `redemarrer()`).
3. Expected: « Le poste d'expédition a redémarré. Les fenêtres ouvertes se reconnectent seules. »
4. On the tablet, scan the bin of the parcel in progress again: its ticks and photos are kept.

**Other answers of the restart icon (`software/run_station.py`)**

| Message | Meaning |
|---|---|
| « Le port 8000 est tenu par \<programme> (PID n) : le poste ne peut pas redémarrer. » | another program holds the port: call the developer with the log path shown |
| « Le poste d'expédition répond : rien n'a été arrêté. S'il reste bloqué, réessayez dans une minute. » | it was answering; try again in a minute |
| « Le poste d'expédition ne répond pas encore. Attendez une minute, puis rouvrez « Poste d'expédition ». » | it is still starting |

**Never** end `cbdoo-station.exe` in Task Manager: ending the wrong one can end the watchdog too (`software/run_station.py`; `REPORT.md` section 3, quick wins). Restarting does **not** fix missing internet or a wrong tablet address (`REPORT.md` section 3, "Not worth doing").

### SVC-2 The station did not start

« Le poste d'expédition n'a pas démarré. Détails : \<chemin du journal> » (`software/run_station.py`): the server could not open port 8000 (another program holds it). Open the log file named in the message; use « Redémarrer le poste »; if a non-station program holds the port, close it.

### SVC-3 Nothing works after a reboot until someone logs on

The watchdog starts from the Startup folder at **log-on**: after a night or Windows Update reboot, nothing listens on 8000 (tablet) or 8001 (Catherine) until someone logs on (`REPORT.md` section 2, "Unattended reboot"). Since 12 Oct an icon clicked in the first minutes after log-on waits up to 30 s for the watchdog instead of starting an unwatched server (commit `bf8c257`). Whether auto-logon was set up on the laptop: unverified.

**Fix:** log on to the laptop, wait a minute, check `/version`.

### SVC-4 Wrong version after an install

**Check:** `http://localhost:8000/version` shows `construit` (build time) and `setup`. `construit` is the modification time of the installed exe, and it keeps the **build PC's clock time**: for `2026.10.16.1312 lien-cloudflare` the bench answered `"construit": "2026-10-16 13:11"`, `"setup": "2026.10.16.1312"`, `"demarre": "2026-10-16 15:31:58"` (read from outside through Catherine's link right after the install, session of 2026-10-16). So compare `construit` with the Setup's version number (`YYYY.MM.DD.HHMM` = build time on the build PC), not with the bench's clock. A `construit` older than the Setup's version means the Setup carried an older exe (on 13 Oct an EMPTY Setup showed `"construit": "2026-10-13 07:48"`).

**Known trap:** on 13 Oct four Setups (1053, 1108, 1116, 1122) were built without rebuilding the exe and carried the previous program; they are marked EMPTY in `software/setups/versions.txt` (commit `3a194a8`). `make_station_setup.py` does not rebuild the exe: always run PyInstaller and the smoke test first (see [development.md](development.md)).

**Roll back:** run the previous Setup over the current one; installers are kept in `software/setups/` of the `cbdoo-pipeline` working copy on Saad's build PC (not in git). The `_HANDOVER` zip only has them up to `2026.10.13.1053` (an EMPTY one): see [it-runbook.md, Procedure 13.1](it-runbook.md#procedure-131-roll-back). Data is kept. Install outside working hours (`feedback/TRACKER.md` Log 2026-10-13 02:20). On 13 Oct an install at 11:30 made Catherine's page drop for a few seconds (`feedback/messages.log` 2026-10-13 11:30).

### SVC-5 Bench stuck on Connexion

**Suspected cause:** a broken `label_button\config.json` (a typo, or a UTF-8 BOM after an edit with PowerShell 5.1 `Set-Content -Encoding UTF8`) or a partial `woo.json`: every bench screen stays on « Connexion… », laptop presses flash « Internal Server Error », and the watchdog sees nothing wrong (`docs/2026-10-06_station_blockers.md` #24, Open; status after later commits unverified).

**Fix:** developer only: restore the config from the last good Setup (reinstall it), never hand-edit `config.json` on the laptop. See [configuration.md](configuration.md).

### SVC-6 Screens get slow during the day

1. Run `software/sonde_poste.ps1` on the laptop when it is slow, and once right after a restart as the baseline; send the CSV it saves in `%TEMP%` (`software/sonde_poste.ps1`).
2. Look at the health line field `boucle … au pire` ([section 2b](#2b-where-to-look-diagnostic-tools)).
3. Known past causes, fixed: a memory leak of about 25 MB per sheet read (commit `dd1b9fd`, 4 Oct); 4K photos re-sent every 30 s while Google answered 404 (commit `f8b71b4`, 7 Oct); dead connections and stuck camera calls (commit `1817b89`, 7 Oct).

### SVC-7 The laptop went to sleep

Nothing in the code keeps the laptop awake (no `SetThreadExecutionState` in `software/` as of `1023f95`; `docs/2026-10-06_station_blockers.md` #12). Asleep, Catherine's link and the tablet answer nothing, and nobody can wake it remotely.

**Prevention (on site):** power plan never sleeps on AC, closing the lid does nothing, the laptop stays plugged in, Windows Update restarts only outside working hours (`REPORT.md` section 3, Day 0 item 1 and quick wins). Whether this was done: unverified.

---

## 13. Network

### NET-1 The laptop address changed after a Livebox restart

**What happened on 9 Oct:** the Livebox (the warehouse internet box, Wi-Fi "Livebox-29F0") dropped twice; addresses were handed out again; the laptop moved from `192.168.1.11` to `.12`; every tablet still opened `.11` (`REPORT.md` bug 1; `feedback/whatsapp_2026-10-09_to_10-12/lukas.txt` L008).

**Fix now:** [TAB-1](#tab-1-the-tablet-shows-an-error-page-instead-of-the-bench).

**Permanent fix (on site, about 15 to 30 min, needs the Livebox admin password, usually on a sticker on the box)** (`REPORT.md` bug 1; `feedback/messages.log` 2026-10-12 21:19; session of 2026-10-12):

1. Decide Ethernet or Wi-Fi first: moving to Ethernet later gives a new hardware address and breaks the reservation.
2. In Windows, on the Wi-Fi network « Livebox-29F0 »: random hardware addresses **Off**, network profile **Private**, « connect automatically » **On**.
3. In the Livebox admin page (`http://192.168.1.1`), give the laptop's adapter a static DHCP lease at its current address (`.12`).
4. **Never** type a fixed IP by hand in the Windows adapter: a wrong gateway or DNS looks exactly like the 12 Oct outage (`REPORT.md` section 3, "Not worth doing").
5. Set the Fully Kiosk Start URL on every tablet ([TAB-1](#tab-1-the-tablet-shows-an-error-page-instead-of-the-bench)).
6. Test: restart the Livebox, then check the tablet comes back with nobody touching it.
7. Write the reserved address and the adapter's hardware address on a card at the bench: a Livebox factory reset wipes the lease.

Status: "Still to do on site" as of 13 Oct (`feedback/TRACKER.md` T01); done since: unverified.

### NET-2 No internet on the laptop

**What you see:** « Le PC n'a pas internet » on « Étiquettes du jour »; footer « Feuille : … »; health line `internet KO depuis HH:MM:SS (why)`; Catherine's link down. Case of Mon 12 Oct, 07:41 to 09:31 France, right after a laptop restart; why the internet was lost is unconfirmed (`REPORT.md` bug 4; commit `15eca10`).

**What still works without internet:** the bench (scan, ticks, photos, validation; the journal queues and sends later), step 4 printing the kept planning (commit `5437ae0`), reprints from local files. **What does not:** reading or pasting the Google Sheet (new exports), Jay's live notes, carrier labels, Catherine's link, the journal upload.

**Fix (team)**

1. On the laptop, open `google.fr` in a browser. If it does not load, the laptop has no internet.
2. Check the Wi-Fi icon and the Livebox (lights, restart it if needed). Restarting the station does not help (`REPORT.md` bug 4, "Fix now").
3. Emergency backup: share a 4G phone's connection with the laptop by USB (`REPORT.md` section 3, Day 0 item 3).
4. **Never paste the export into the sheet by hand.**
5. After a Livebox restart, check the tablet address ([NET-1](#net-1-the-laptop-address-changed-after-a-livebox-restart)).

**For the developer:** the 12 Oct evidence list (Windows System, WLAN-AutoConfig, NCSI events, `ipconfig /all`) is in `REPORT.md` bug 4. Also check `(Get-CimInstance Win32_OperatingSystem).LastBootUpTime`.

**If only the local network is down** (the tablet cannot reach the laptop): pack on the laptop's own « Poste d'expédition » window, which needs no network (`REPORT.md` section 3, Day 0 item 3).

### NET-3 Firewall or network profile blocks the tablet

The installer adds a Windows firewall rule « CBDOO Station », TCP 8000, **Private** networks only (`software/HANDOFF_2026-09-15_bench_golive.md` step 7). If Windows classifies the Wi-Fi as **Public**, the tablet cannot connect. On 15 Sep the tablet did not load until the firewall / network profile was fixed (`software/HANDOFF_2026-09-15_bench_golive.md` section 1). Set the network profile of « Livebox-29F0 » to Private ([NET-1](#net-1-the-laptop-address-changed-after-a-livebox-restart) step 2).

---

## 14. Known gaps (not fixed in code as of 2026-10-16)

| Gap | Source | Effect |
|---|---|---|
| No keep-awake | `docs/2026-10-06_station_blockers.md` #12; no `SetThreadExecutionState` in `software/` | a sleeping laptop kills the tablet and Catherine's link ([SVC-7](#svc-7-the-laptop-went-to-sleep)) |
| Photos and logs never pruned, no disk check | #25; no `disk_usage` in `software/cbdoo/` | disk full eventually ([PH-9](#ph-9-internal-server-error-on-every-pedal-press)) |
| Spooled print counts as printed | #18 | green ✓ with nothing printed ([PRN-3](#prn-3-green-tick-but-nothing-came-out)) |
| No backup, no off-laptop logs | `feedback/TRACKER.md` T09; `_HANDOVER` handovers | a dead laptop loses the database and the photos not yet in Drive |
| Catherine's key posted in WhatsApp on 9 Oct, still in use on 16 Oct | [REM-6](#rem-6-catherines-link-leaked) | anyone holding that chat can open her check page |
| Port 8000 has no authentication | `software/HANDOFF_2026-09-20_controle_distant.md` | anyone on the warehouse network can drive the bench |
| Photos slowness not measured | T29 | [PH-5](#ph-5-photos-are-slow-to-appear-on-the-tablet) |
| Livebox reservation, power settings | T01; `REPORT.md` Day 0 | [NET-1](#net-1-the-laptop-address-changed-after-a-livebox-restart), [SVC-7](#svc-7-the-laptop-went-to-sleep) |
| Journal and Google key on Saad's personal accounts | `REPORT.md` 5.5; `_HANDOVER` handovers | journal and sheet access stop if those accounts close |
| `docs/2026-10-06_station_blockers.md` never updated | `_HANDOVER` `cbdoo-station` HANDOVER section 10 | its "Open" rows include items fixed later; check the git log before trusting a row |

---

## 15. What to send when you escalate

Send the developer (never in a public place):

1. What you saw: a photo of the screen, with the exact words.
2. When: the time on the laptop (France time).
3. The output of `http://localhost:8000/version`.
4. The last 100 lines of the day log `%LOCALAPPDATA%\CBDOO Station\logs\station-YYYY-MM-DD.log` (keys are masked in it since 12 Oct).
5. The order numbers and bins concerned.
6. For a link problem, the text of « Test du poste » card 6 **without** the links (they contain the key).

Never send `cle_distante.txt`, `cle_sav.txt`, the Cloudflare tunnel token, `label_button/private/*` or a link with `?k=`. Credentials are in the offline `_SECRETS` package (`_HANDOVER/_SECRETS/CBDOO-LUMECAV-SECRETS.zip`); see [configuration.md](configuration.md).
