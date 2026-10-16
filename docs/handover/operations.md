# Operations: running it day to day

Numbered procedures for the live station, then the feedback loop, then the (dormant) design project.
The station's own versions, with screenshots-free step lists for staff, are
[../station/it-runbook.md](../station/it-runbook.md), [../station/operator-guide.md](../station/operator-guide.md)
and [../station/remote-access.md](../station/remote-access.md). When the two disagree, the station docs
are the more detailed source; tell the next maintainer so one of them gets fixed.

Times: the bench laptop and its logs are on France time. WhatsApp and `feedback/TRACKER.md` are on
Algeria time (UTC+1), one hour behind France until 25 Oct 2026 (`feedback/TRACKER.md`, "How it works").

## Daily rhythm (what normally happens, nobody needs to do anything special)

| When | What | Who |
|---|---|---|
| Laptop log-on | Windows starts `cbdoo-station.exe --service` from the Startup folder; it starts the server and restarts it if it stops or stops answering | Automatic (`software/cbdoo-station.iss` `[Icons]`, `software/run_station.py`) |
| Morning, each export (3 to 4 a day per `software/HANDOFF_2026-09-18_controle.md`) | WooCommerce export, then « Étiquettes du jour »: paste, labels, planning, carrier labels | Team |
| All day | Pick into bins, pack at the bench: scan, tick, pedal, « Valider la photo » | Packers |
| All day | Catherine checks parcels from her link; errors come back as red bands | Catherine |
| Every minute | Health line in the day's log; Catherine's link checked from outside | Automatic (`software/cbdoo/api.py`) |
| End of packing | « Fin de journée » on the bench (Catherine is told) | Team |
| 18:00 | Recap posted to Slack #expedition (or a text file in `Desktop\Étiquettes du jour` without a webhook) | Automatic (`software/cbdoo/recap.py`) |

## P1. Morning check (2 minutes)

1. Tablet: the bench screen shows, no « hors ligne » in the footer.
2. Laptop: icon « Vérifier les appareils » (`software/web/devices.html`). Cards 1 to 4 are green
   (« Page ouverte correctement », « Douchette », « Pédale », « Caméra » with both cameras); card 6
   « Lien de Catherine (à distance) » shows her link and what the outside check last saw. Card 7
   « Imprimante » only concerns the line service's printer; the three label and planning queues are
   checked by printing from « Étiquettes du jour ». **Never screenshot card 6: the link is the
   password** (`software/HANDOFF_2026-09-20_controle_distant.md`, "Une règle").
3. If anything is red, go to [troubleshooting.md](troubleshooting.md) or [../station/troubleshooting.md](../station/troubleshooting.md).

## P2. Restart the station

1. Desktop icon **« Redémarrer le poste »**. It stops only the server on port 8000 and lets the watchdog
   start a new one (or starts `--service` if none runs) (`software/README.md`, `run_station.py --redemarrer`).
2. Wait about a minute, then open « Poste d'expédition ».
3. **Never** end it from Task Manager (`software/README.md`). If the icon does not help, restart Windows:
   the Startup shortcut brings everything back.
4. Reload the tablet.

## P3. After a power cut or a Windows restart

1. Log on to the laptop. The station starts by itself (Startup shortcut).
2. Wait a minute, open « Poste d'expédition », reload the tablet.
3. Check Catherine's link (P1 step 2). The Cloudflared service starts with Windows; the Tailscale Funnel
   should come back by itself, but after the 16 Oct incident do not assume it (P4).

## P4. Catherine's link is down

What happened on 2026-10-16 (`feedback/TRACKER.md` T47, commit 1023f95): overnight the Tailscale
Funnel's public name disappeared while the laptop still said "Funnel on" and the link still opened
**on the laptop itself** (it reaches itself without the internet). Saad brought it back at about 12:30
(Algeria) with `Restart-Service Tailscale`, then moved her link to a Cloudflare named tunnel and added
an outside check. Full procedure: [../station/remote-access.md](../station/remote-access.md). Short version:

1. **Confirm from outside.** Open her link on a phone with Wi-Fi off (mobile data) and no Tailscale app
   running. Testing on the laptop proves nothing.
2. **Read what the station says.** The bench and tablet show « Le lien de Catherine est coupé depuis
   HH:MM »; the health line in `%LOCALAPPDATA%\CBDOO Station\logs\station-<today>.log` ends with
   `lien COUPE depuis ... (<reason>, service Cloudflared <STATE>)`.
3. **On the laptop** (AnyDesk, PowerShell as administrator):

   ```powershell
   sc.exe query Cloudflared                 # STATE: RUNNING / STOPPED / not installed
   Start-Service Cloudflared                # if STOPPED
   Test-NetConnection 127.0.0.1 -Port 8001  # must be True; if False use « Redémarrer le poste »
   ```

   The code reads the service the same way: RUNNING points at Cloudflare or the internet, STOPPED at
   the laptop, absent at a reinstall (`software/cbdoo/api.py` `_service_cloudflared`). If the service is
   absent, reinstall `cloudflared` and the tunnel's service from the Cloudflare dashboard (tunnel
   `poste-lumecav`): steps in [../station/remote-access.md](../station/remote-access.md).
4. **If the service runs and port 8001 answers,** look at the tunnel in the Cloudflare dashboard
   (connected or down) and at the laptop's internet (`internet ok` in the health line).
5. **Spare route while you fix it:** the Tailscale Funnel. `http://localhost:8000/lien` on the laptop
   returns `secours` (the Funnel link) when the Funnel is up. If its public name is missing again:

   ```powershell
   & "C:\Program Files\Tailscale\tailscale.exe" status
   & "C:\Program Files\Tailscale\tailscale.exe" funnel status
   Restart-Service Tailscale
   & "C:\Program Files\Tailscale\tailscale.exe" funnel --bg 8001   # only if funnel status shows nothing
   ```

   (the commands Saad's Claude Code session gave him to run in an admin PowerShell on the laptop on 16 Oct;
   `Restart-Service Tailscale` is the one that brought the name back within about a minute, per tracker
   T47. `tailscale.exe` is not on PATH; `C:\Program Files\Tailscale\` is where `software/cbdoo/distant.py`
   `_tailscale()` looks for it).
6. **Confirm from outside again** (step 1), then ask Catherine to refresh her page.
7. Keep the laptop awake: when Windows sleeps her link answers nothing (`docs/2026-10-06_station_blockers.md`
   #12, `software/HANDOFF_2026-09-20_controle_distant.md`).

## P5. Rotate Catherine's or Jay's key (a link leaked, or someone left)

1. On the laptop, delete `%LOCALAPPDATA%\CBDOO Station\cle_distante.txt` (Catherine) or `cle_sav.txt` (Jay).
2. « Redémarrer le poste ». A new key is drawn when the file is missing (`software/cbdoo/distant.py` `cle()`).
3. Copy the new link from `/devices` card 6 (or `http://localhost:8000/lien`) and send it privately. The old
   link is refused at once.

## P6. The tablet cannot reach the bench

Seen as « hors ligne » in the tablet footer, or "ERR_CONNECTION_REFUSED" in Fully Kiosk.

Cause seen on 9 Oct: the router (Livebox) crashed and gave the laptop another address (.11 to .12); the
tablet's Fully Kiosk start URL still pointed at the old one (`feedback/TRACKER.md` T01, T02).

1. On the laptop, `/devices` shows the tablet address to use (from `/net`), or run `ipconfig`.
2. On the tablet, Fully Kiosk **Settings** > Start URL = `http://<laptop address>:8000/poste` (setting it in
   the address bar alone is lost at reboot, tracker log 2026-10-12 23:10). Reload.
3. Permanent fix, still to do on site (T01): a fixed DHCP lease for the laptop on the Livebox, random MAC
   address off on the laptop's Wi-Fi, Ethernet if possible. Needs the Livebox admin password.

## P7. The scanner types into the wrong window, or scanning does nothing

1. `http://localhost:8000/version`, field `douchette`: says whether the scanner is read in COM mode or why
   not (commit aacf456).
2. COM mode is the right one (works whatever window is in front). To switch: scan the « USB COM » code on
   page 11 of the scanner's **paper manual**, then unplug and replug the scanner (`feedback/TRACKER.md` T42).
   `png/Eyoyo_EY5500_USB_COM_HD.png` in this repo is the wrong code; do not use it.
3. Config `douchette_port` can force a port (`"COM5"`), `"auto"` finds the only USB serial port, `""` turns
   COM reading off (`software/cbdoo/douchette.py`).

## P8. The pedal does nothing

The PCsensor pedal must send F13 with **Single trigger** (continuous repeats the photo), set once in the
PCsensor FootSwitch utility (7.4.4 was used) (`software/SOFTWARE_PLAN.md` section 9). `/devices` names the
key it actually received. Since 2026-10-13 F13 works with any window in front (global hot key); config
`pedale_globale: false` turns that off.

## P9. Install a new Setup

Follow [deploy.md](deploy.md#release-procedure-the-station). Outside working hours; reload the tablet and
ask Catherine to refresh afterwards.

## P10. Backups (none exists today)

There is no backup code and no backup job (`HANDOVER.md` section 3; no backup code in `software/cbdoo/` or
`software/run_station.py`). The only off-laptop record is the parcel journal (Google Sheet + Drive photos
of validated parcels). Recommended until something better exists (a recommendation, not an existing
practice):

1. Once a week, after « Fin de journée », with nobody packing.
2. Copy `%LOCALAPPDATA%\CBDOO Station\` (database, photos, logs, keys) and `Desktop\Étiquettes du jour\`
   to an external disk or a CBDOO-owned cloud folder. The keys make the copy sensitive.
3. `cbdoo.db` runs in WAL mode (`software/cbdoo/db.py`): always copy `cbdoo.db`, `cbdoo.db-wal` and
   `cbdoo.db-shm` together, at a quiet moment (after « Fin de journée », nobody packing). A copy taken while
   the server writes may be inconsistent; whether that ever matters here is unverified.
4. Keep at least the last four weekly copies. Restoring = stop the station (the installer itself does it
   with `taskkill /IM cbdoo-station.exe /T /F`, `software/cbdoo-station.iss`), put the files back in
   `%LOCALAPPDATA%\CBDOO Station\`, restart Windows. Never tested: unverified.

## P11. Disk space

Photos and logs are never pruned; when the disk fills, every pedal press answers « Internal Server Error »
(`docs/2026-10-06_station_blockers.md` #25). The journal sends about 1.6 MB per parcel
(`feedback/whatsapp_2026-10-09_to_10-12/REPORT.md`). Check free space on the laptop monthly; move old
`photos\` to the backup disk when needed.

## P12. Google Drive quota (journal photos)

The journal stores photos in the Drive of the account that deployed the Apps Script, today Saad's personal
account: about 3.5 GB a month against 15 GB free (`REPORT.md`, same source). When it fills, photo uploads and
journal rows stop (the bench keeps working; the tablet footer says « Journal : N colis pas encore envoyé(s) »).
Move the journal to a CBDOO account before Saad's account closes ([configuration.md](configuration.md#external-accounts)).

## P13. The live Google Sheet

1. **Never use "Restore this version"** on "Préparation Commande": it erases the station's pastes made after
   that point (`feedback/TRACKER.md` T22). Make a copy instead.
2. If an export asks for « Nom du produit » and « Poids » for one product, a row of tab « Report - Liste
   etiquettes - produits » lost its H/I formulas: copy them down from the row above (T34, fixed by hand on
   2026-10-14).
3. If a sticker has no batch, the product base lost that product's row; the page now pre-fills the batch from
   the last sticker printed (T43, commit 958c2d2), but fix the product base too.

## P14. Changing the order-note wording

Any change to the CRM's note wording (Karol), the sheet's KDO or report formulas (Michal), or the station's
parsing is announced first in the shared group with one example note and the go-live time
(`docs/CONTRAT_NOTE_COMMANDE.md`, "Changing anything").

## P15. Renewals and account hygiene

| Item | What to check | Source |
|---|---|---|
| Tailscale node key of the laptop | "Disable key expiry" in the Tailscale console, or the Funnel stops after six months | `software/HANDOFF_2026-09-20_controle_distant.md`, "Les deux gestes qui restent" |
| Domain `lume33.cloud` | Registered at Hostinger (the nameservers were changed in Hostinger's domain panel), DNS now on Cloudflare (moved 2026-10-16); it also serves the LUMECAV CRM, whose two records stay grey (DNS only) | Saad's session of 2026-10-16; tracker T47 |
| Cloudflare account | Free plan. Signed in with an ExoBoost contact address, not a CBDOO one (tracker T47): move the zone and tunnel to a CBDOO-held login, or share that login | same |
| AnyDesk | Paid account Saad logged into; access was lost once when he logged out (T21) | `feedback/TRACKER.md` T21 |
| Google service account, journal, Slack webhook | Personal to Saad today; move them | [configuration.md](configuration.md#external-accounts) |
| WooCommerce REST key, plugin token | Rotate if a Setup `.exe` or the `_SECRETS` zip ever leaks (every Setup bundles them) | `software/cbdoo-station.iss` |

## The feedback loop

How requests from Michal, Lukas, Catherine and Jay were handled (`feedback/TRACKER.md`, "How it works"):

```mermaid
flowchart LR
    MSG["WhatsApp message<br/>(Michal, Lukas)"] --> LOG["feedback/messages.log<br/>(scripts/wa_watch.py)"]
    LOG --> ROW["TRACKER.md row<br/>NEW"]
    ROW --> TRI["TRIAGING / TRIAGED<br/>(cause found in code or logs)"]
    TRI --> FIX["IN PROGRESS, then FIXED<br/>(commit on a setupN branch)"]
    FIX --> SET["Setup built<br/>versions.txt line"]
    SET --> SHIP["SHIPPED<br/>(installed on the laptop)"]
    SHIP --> OK["CONFIRMED<br/>(client says it works)"]
```

- `feedback/` is **not in git** (gitignored: WhatsApp exports carry an access-key URL and personal data).
  It holds `TRACKER.md` (the to-do list, rows T01 to T47), `messages.log`, `images/`,
  `whatsapp_2026-10-09_to_10-12/` (transcripts, `REPORT.md` with the stability plan, `VERIFY_ROUND2.md`).
  **The copy in the `_HANDOVER` project zip is of 2026-10-13 10:54**: it has no rows T43 to T47 and no log
  after that morning. The current tracker (last updated 2026-10-16 14:32) is only in Saad's working copy,
  `E:\Saad\cbdoo-pipeline\feedback\` (see `AGENTS.md`, "The offline package is a 13 October snapshot").
- Statuses: NEW, TRIAGING, TRIAGED, IN PROGRESS, FIXED, SHIPPED, CONFIRMED, WAITING, WONT FIX, DUPLICATE.
- Rule written at the top of the tracker: read it before acting on any feedback, update it right after;
  nothing is done until its row says so.
- `scripts/wa_watch.py` read Saad's personal WhatsApp bridge (`E:\Saad\whatsapp-mcp`, not handed over), so
  the automatic log stops when Saad leaves. The next owner needs their own channel with Michal and Lukas
  and can keep the tracker by hand.
- `feedback/messages.log` contains credentials pasted in chat and phone numbers: treat the file as secret.

Open rows at handover (from the tracker): T01 (fixed DHCP lease, on site), T06 (one owner for the note),
T07/T08 (resume after restart: code merged, rows not closed), T10/T19 (code access and change summary for
Michal), T11 (Michal's screenshot batch of 12 Oct), T15 (Drive access for Michal), T20 (stock management
with QR codes, waiting on Lukas), T22 (sheet restores), T23 (polish), T29 (photo speed: read the `pedale :`
timing lines), T46 (CRM « Retirer », in the CRM repo, pushed but not deployed per the tracker). Also
never closed: T02 and T03 (TRIAGED, same cause as T01), and rows still marked FIXED rather than SHIPPED
or CONFIRMED: T24, T25, T30 (pedal part), T34 (fixed by hand in the sheet), T45 (repo sync). Check each
against the installed Setup before closing it.

## The design project (dormant)

Nothing runs. Open threads, as of the last notes:

- Gantry RFQ (2026-09-01) to five EU suppliers: one reply (item24, waiting for a German delivery address),
  four without reply (`docs/SUPPLIERS_CONTACTED.md`, 2026-09-07). Contact details are in that file.
- Omni-table vendors: cellumation reply pending, BIFA eliminated (same file).
- Print-and-apply enquiry written, never sent (`docs/VENDOR_ENQUIRY_print_apply.md`).
- Measurements owed by the client: the FR-900 dimensions H, D, C, L (`docs/HANDOFF_2026-08-08_final_bin.md`),
  the strain-changeover time at filling (same), the 1 g tare sample (`software/SOFTWARE_PLAN.md` section 7b).

If the project restarts, read [decisions.md](decisions.md) first.
