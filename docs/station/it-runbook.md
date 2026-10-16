# IT runbook: the station on the bench PC

How to run, watch, back up, update and recover the packing-station software ("CBDOO Station", the
« Poste d'expédition ») on the bench laptop at the LUMECAV warehouse (called "the Lumecav laptop" in
the sources).

Every procedure is numbered, gives the exact command or on-screen label, says what you should see,
and what to do if you do not. Commands are **PowerShell** on the bench PC unless marked otherwise.

Related pages (same folder): [README.md](README.md) (index), [remote-access.md](remote-access.md)
(Catherine's and Jay's links, Cloudflare, Tailscale, AnyDesk), [hardware.md](hardware.md) (tablet,
scanner, pedal, cameras, printers), [operator-guide.md](operator-guide.md),
[architecture.md](architecture.md), [configuration.md](configuration.md) (`config.json` keys,
environment variables), [development.md](development.md) (building a Setup), [codebase.md](codebase.md),
[troubleshooting.md](troubleshooting.md), [faq.md](faq.md).

**Times:** the bench PC and its logs use France time. Setup names (`2026.10.16.1312`) and commit times
use the build PC's clock (Saad's PC, Algeria time, UTC+1) (`feedback/TRACKER.md`, "How it works").

---

## Contents

0. [Quick reference](#0-quick-reference)
1. [What runs on the bench PC](#1-what-runs-on-the-bench-pc)
2. [Folders and files](#2-folders-and-files)
3. [Start](#3-start)
4. [Stop](#4-stop)
5. [Restart](#5-restart)
6. [Autostart and the --service watchdog](#6-autostart-and-the---service-watchdog)
7. [Logs](#7-logs)
8. [The database (cbdoo.db)](#8-the-database-cbdoodb)
9. [Photos](#9-photos)
10. [Backups and restore](#10-backups-and-restore)
11. [Health checks](#11-health-checks)
12. [Installing a new Setup](#12-installing-a-new-setup)
13. [Rolling back to an older Setup](#13-rolling-back-to-an-older-setup)
14. [Updating Windows and the PC safely](#14-updating-windows-and-the-pc-safely)
15. [Recovery after a crash or a power cut](#15-recovery-after-a-crash-or-a-power-cut)
16. [Known risks and open items](#16-known-risks-and-open-items)
17. [Where this lives in the code](#17-where-this-lives-in-the-code)

---

## 0. Quick reference

| I want to... | Do this | Section |
|---|---|---|
| Restart the station (frozen, slow, after a key change) | desktop icon **« Redémarrer le poste »**, answer **OK** | [5](#5-restart) |
| Start it when nothing runs | same icon (it starts the watchdog when none runs), or log off and on | [3](#3-start) |
| Stop everything | `taskkill /IM cbdoo-station.exe /T /F` | [4](#4-stop) |
| See which version runs | open `http://localhost:8000/version` on the PC | [11](#11-health-checks) |
| Check devices, tablet address, Catherine's link | desktop icon **« Vérifier les appareils »** | [11](#11-health-checks) |
| Read today's log | `Get-Content "$env:LOCALAPPDATA\CBDOO Station\logs\station-$(Get-Date -Format yyyy-MM-dd).log" -Tail 100 -Encoding UTF8` | [7](#7-logs) |
| Back up the data | stop, copy `%LOCALAPPDATA%\CBDOO Station` and `Desktop\Étiquettes du jour`, restart | [10](#10-backups-and-restore) |
| Install a new version | run the new `CBDOO-Station-Setup ... .exe` in the evening | [12](#12-installing-a-new-setup) |
| Go back to the previous version | run the previous Setup `.exe` over it | [13](#13-rolling-back-to-an-older-setup) |
| Catherine's link is down | [remote-access.md, Procedure A](remote-access.md#procedure-a-catherines-link-stopped-working) | |

**Never** end `cbdoo-station.exe` with Task Manager's « Fin de tâche » as a routine fix: there are two
processes with that name (the watchdog and the server), and ending the wrong one leaves nobody to restart
the station. Use « Redémarrer le poste » (`run_station.py` `redemarrer()` docstring;
`feedback/whatsapp_2026-10-09_to_10-12/REPORT.md` section 3, "Not worth doing").

---

## 1. What runs on the bench PC

```mermaid
flowchart TB
  subgraph Logon["Started at Windows log-on (all-users Startup folder, shortcut CBDOO Station)"]
    W["cbdoo-station.exe --service<br/>the watchdog: probes, never serves"]
  end
  W -->|"starts and restarts"| S["cbdoo-station.exe (no argument)<br/>the server"]
  S -->|"0.0.0.0:8000, no password"| LAN["Tablet (Fully Kiosk) and the laptop's<br/>Chrome/Edge app windows"]
  S -->|"127.0.0.1:8001, key required"| D["Remote door"]
  CFD["Windows service Cloudflared<br/>(starts at boot)"] --> D
  TSS["Windows service Tailscale<br/>(Funnel, spare)"] -.-> D
  S --> F["Data: LOCALAPPDATA, CBDOO Station"]
  S --> L["Labels: Desktop, Étiquettes du jour"]
  S -->|"internet"| G["Google Sheet, Apps Script journal,<br/>cbdoo.fr (WooCommerce, carrier plugin), Slack"]
  I1["Desktop icons: Poste d'expédition, Étiquettes du jour,<br/>Vérifier les appareils (cbdoo-station.exe --app ...)"] -->|"open a window on"| S
  I2["Desktop icon: Redémarrer le poste<br/>(cbdoo-station.exe --redemarrer)"] -->|"stops the server only"| S
```

| Process / service | Command line | Role | Source |
|---|---|---|---|
| Watchdog | `"C:\Program Files\CBDOO Station\cbdoo-station.exe" --service` | one per Windows log-on (named mutex `CBDOO-Station-Veille`); probes the server every 5 s; starts it, restarts it when it is silent; never serves | `run_station.py` `veiller()`, `Veille` |
| Server | `"C:\Program Files\CBDOO Station\cbdoo-station.exe"` (no argument) | FastAPI app on port 8000 (LAN) and 8001 (loopback, remote door), background threads (sheet reader, journal, recap, health line, link check) | `run_station.py` `main()` |
| Window launchers | `cbdoo-station.exe --app`, `--app /etiquettes`, `--app /devices` | open a Chrome or Edge `--app` window with its own profile `%LOCALAPPDATA%\cbdoo-station`, then exit (when no watchdog runs, `--app` serves by itself instead: [section 3](#3-start)) | `run_station.py` `main()`, `open_window()` |
| Restart icon | `cbdoo-station.exe --redemarrer` | stops the server that holds port 8000, lets the watchdog start a new one | `run_station.py` `redemarrer()` |
| `Cloudflared` service | Windows service | Catherine's main link (tunnel `poste-lumecav` to `127.0.0.1:8001`) | [remote-access.md](remote-access.md) |
| `Tailscale` service | Windows service | spare link (Funnel) | [remote-access.md](remote-access.md) |

Ports: **8000** on all interfaces (firewall rule "CBDOO Station", TCP 8000, private profile only,
`software/cbdoo-station.iss` lines 71-73) and **8001** on `127.0.0.1` only. `CBDOO_PORT` and
`CBDOO_PORT_DISTANT` change them (`0` turns 8001 off).

The installed program needs no Python (`software/README.md`, "Packaging").

---

## 2. Folders and files

### 2.1 Program (replaced by every Setup)

`C:\Program Files\CBDOO Station\` (Inno Setup `{autopf}\CBDOO Station`, 64-bit, `cbdoo-station.iss`):

| Path | What |
|---|---|
| `cbdoo-station.exe`, `_internal\` | the PyInstaller one-folder build (pages in `_internal\web\`) |
| `label_button\config.json` | the live configuration, **overwritten by every Setup** with the one it was built with |
| `label_button\private\service_account.json`, `woo.json` | Google robot key and shop key: **secrets** (bundled in every Setup) |

Admin rights are needed to change anything here. Hand edits are lost at the next Setup.

### 2.2 Data (kept by updates and uninstalls)

`%LOCALAPPDATA%\CBDOO Station\` of the Windows account that runs the station
(`run_station.py` `main()` sets `CBDOO_DB` and `CBDOO_PHOTOS` there for `--app`, `--service`,
`--redemarrer`; `cbdoo-station.iss` header: "an update or an uninstall never touches the records").

| File / folder | What | Sensitive |
|---|---|---|
| `cbdoo.db`, `cbdoo.db-wal`, `cbdoo.db-shm` | SQLite database in WAL mode: the bench, Catherine's queue and verdicts, the journal queue ([section 8](#8-the-database-cbdoodb)) | customer names and orders |
| `photos\` | parcel and label photos ([section 9](#9-photos)) | customer parcels and labels |
| `logs\station-YYYY-MM-DD.log` | one log file a day since 2026-10-12 ([section 7](#7-logs)) | keys masked |
| `logs\evenements-YYYY-MM-DD.jsonl` | one JSON line per « Préparer les étiquettes » click | order data |
| `station.log` | the old single log, before 2026-10-12, left where it was | may contain Catherine's old link with key |
| `cle_distante.txt`, `cle_sav.txt` | Catherine's and Jay's access keys | **secrets** |
| `printer.txt` | printer target saved from « Vérifier les appareils » card 7 (`service.py`) | no |
| `etiquettes_imprimees.json` | memo of orders whose labels were printed (`api._memo_etiquettes()`) | order numbers |
| `tournee_du_jour.json` | the day's labels round, for « Reprendre là où j'en étais » (`api._tournee_path()`) | order data |
| `verification_sav.json` | Jay's last checks (`/sav`) | order numbers |
| `recap_envoye.txt`, `recap_reglages.json` (optional) | 18:00 recap memo and pickup cut-off (`api.py` `_poste()`, about lines 661-668) | no |
| `etiquettes_reglages.json`, `transporteur_reglages.json` | label and carrier print settings saved from the pages | no |

### 2.3 Label files (on the Desktop)

`%USERPROFILE%\Desktop\Étiquettes du jour\` by default, or `etiquettes_dir` in `config.json`
(`api._etiquettes_out()`): `EXPORT ETIQUETTE.xlsx`, `journal.csv`, `impressions.csv`,
`transporteur_journal.csv`, `etiquettes_a_la_main.csv`, `historique\` (dated copies of each export's
label file and its `planning.json`), `exports\` (raw WooCommerce exports copied at each click),
`recap-<date>.txt` (the 18:00 recap when no Slack webhook is set, commit 68568d1). Contains customer
data.

### 2.4 Browser profile

`%LOCALAPPDATA%\cbdoo-station\` is the Chrome/Edge profile of the station's windows. It remembers that
`localhost` may use the camera and which camera is the parcel camera (`run_station.py` `open_window()`,
`web/devices.html` card 4). **Do not delete it**; if you do, open « Vérifier les appareils », allow the
camera and pick the cameras again (see [hardware.md](hardware.md)).

### 2.5 Not on the bench PC

- Setup `.exe` files: on the build PC, `software/setups/` ([section 12](#12-installing-a-new-setup)). Their log
  `software/setups/versions.txt` is also in git.
- The live build config `label_button/private/config_live.json` and keys: in the `_SECRETS` package of
  the offline handover `_HANDOVER` (`_SECRETS/CBDOO-LUMECAV-SECRETS.zip`).

---

## 3. Start

Normally nothing to do: **the station starts when someone logs on to Windows** (shortcut "CBDOO
Station" in the all-users Startup folder runs `cbdoo-station.exe --service`, `cbdoo-station.iss` line
68). It does **not** start at boot before a log-on (REPORT section 2, "Unattended reboot").

### Procedure 3.1: start the station (non-technical)

1. Log on to Windows on the bench PC with the usual account.
2. Wait about one minute.
3. Double-click **« Poste d'expédition »** on the desktop.
   - *You should see:* the bench window opens (no address bar).
   - *You see the box « Le poste d'expédition redémarre. Rouvrez-le dans une minute. »:* the watchdog
     is starting the server; wait a minute, open the icon again.
   - *Nothing opens after 2 minutes:* go to 3.2.

### Procedure 3.2: start it when it is not running

1. Double-click **« Redémarrer le poste »**. A box asks « Redémarrer le poste d'expédition ? ». Click
   **OK**.
2. *You should see* « Le poste d'expédition a redémarré. » within 90 seconds. When no watchdog runs,
   this icon starts one (`redemarrer()`: « pas de veille, démarrage de --service » in the log).
3. *You see « Le poste d'expédition ne répond pas encore. »:* wait one more minute, then open
   « Poste d'expédition ». Still nothing: read the log ([section 7](#7-logs)).
4. *You see « Le port 8000 est tenu par ... : le poste ne peut pas redémarrer. »:* another program
   uses port 8000. See [section 15.4](#154-the-station-does-not-start).

Equivalent command (IT): `Start-Process "C:\Program Files\CBDOO Station\cbdoo-station.exe" -ArgumentList "--service"`.
Run it in the session of the Windows account that normally runs the station: the data folder is that
account's `%LOCALAPPDATA%`, and a station started from another account would use an empty folder with
new keys.

Note: in the first 10 minutes after a boot or log-on, « Poste d'expédition » waits up to 30 s for the
watchdog before deciding none runs (`ATTENTE_VEILLE_S`, `DEMARRAGE_S`). Later, with no watchdog, it
serves by itself in its own process, **unwatched** (nobody restarts it if it hangs). That is why 3.2
prefers the restart icon.

---

## 4. Stop

There is no stop icon. Stop only for maintenance (backup, disk work), outside working hours, and tell
Catherine (her link goes dark).

### Procedure 4.1: stop everything

1. In PowerShell or cmd: `taskkill /IM cbdoo-station.exe /T /F` (what the installer and the
   uninstaller do, `cbdoo-station.iss` lines 78 and 106).
2. Check: `Get-CimInstance Win32_Process -Filter "Name='cbdoo-station.exe'"` returns nothing, and
   `Get-NetTCPConnection -LocalPort 8000,8001 -State Listen -ErrorAction SilentlyContinue` returns
   nothing.
3. The station windows (Chrome/Edge) stay open and show « hors ligne »; close them or leave them, they
   reconnect when the station is back.

This also stops the watchdog: the station stays down until [Procedure 3.2](#procedure-32-start-it-when-it-is-not-running)
or the next log-on. The Cloudflared and Tailscale services keep running (Catherine gets an error page
from Cloudflare instead of her page).

---

## 5. Restart

### Procedure 5.1: restart the station (anyone)

Use it when the bench is frozen, after rotating a key, or when IT asks. **Not** while « Préparer les
étiquettes » runs or during a print (the dialog says so).

1. Double-click **« Redémarrer le poste »** on the desktop.
2. Read the box « Redémarrer le poste d'expédition ? Les fenêtres se reconnectent seules. Sur la
   tablette, rescannez le bac du colis en cours : ses coches et ses photos sont gardées. Pas pendant
   « Préparer les étiquettes » ni pendant une impression. » Click **OK** (or **Annuler** to give up).
3. *You should see* « Le poste d'expédition a redémarré. Les fenêtres ouvertes se reconnectent
   seules. » within 90 s (`REDEMARRAGE_S`).
4. On the tablet, **rescan the bin of the parcel that was open**: its ticks and photos are in the
   database, the open parcel itself was in memory (`redemarrer()` docstring).
5. If « Étiquettes du jour » was in the middle of a round, it offers « Reprendre là où j'en étais »
   (round saved in `tournee_du_jour.json`).

Other answers of the icon:

| Box | Meaning | Do |
|---|---|---|
| « Le poste d'expédition répond : rien n'a été arrêté. S'il reste bloqué, réessayez dans une minute. » | no server found on the port, but something answers | wait a minute, try again |
| « Le port 8000 est tenu par \<program> (PID n) : le poste ne peut pas redémarrer. » | another program holds port 8000; the icon never stops it | [15.4](#154-the-station-does-not-start) |
| « Le poste d'expédition ne répond pas encore. Attendez une minute, puis rouvrez « Poste d'expédition ». » | the new server did not answer within 90 s | wait, then read the log |

What it does exactly: stops only the `cbdoo-station.exe` that listens on port 8000 (never the
watchdog, never another program), with no `/T` so the bench window survives and reconnects; starts
`--service` if no watchdog runs; waits for a **new** server to answer (`run_station.py` `redemarrer()`).

### Procedure 5.2: full restart (IT)

1. [Procedure 4.1](#procedure-41-stop-everything) (stop everything).
2. [Procedure 3.2](#procedure-32-start-it-when-it-is-not-running) (start).

---

## 6. Autostart and the --service watchdog

All from `software/run_station.py`.

### 6.1 Rules

| Rule | Value |
|---|---|
| How it starts | all-users Startup folder shortcut "CBDOO Station" -> `cbdoo-station.exe --service` (`cbdoo-station.iss` line 68); also started by the installer at the end of a Setup (`[Run]`, `runasoriginaluser`) |
| One per log-on | named mutex `CBDOO-Station-Veille` (`CBDOO-Station-Veille-<port>` for a test port); a second watchdog quits |
| Probe | `GET http://127.0.0.1:8000/poste/etat`, 4 s timeout, every 5 s (`sonde()`) |
| Nobody listening on 8000 | starts a server at once (`demarrer()`), waits up to 60 s for it to answer, then builds the bench |
| Server silent | after 3 missed probes in a row (`RATES`) **and** 60 s of silence (`PANNE_S`): stops the `cbdoo-station.exe` holding the port, then starts a new one |
| Restart that cures nothing | the allowed silence doubles each time, up to 600 s (`PAUSE_MAX`), until a good answer resets it |
| Never stops | itself, or any program that is not `cbdoo-station.exe` (logs « le port 8000 est tenu par X (PID n), on n'y touche pas ») |
| Crash in the watchdog loop | logged once (« erreur, la veille continue » + traceback), the loop goes on |
| Logs | tells its server `CBDOO_LOGS=<logs folder>` so both write the same day file |
| Port 8001 | not watched by the watchdog; the server's own thread reopens it after a failure (5 s, doubling to 300 s, `garder_ouverte()`) |

### 6.2 What the watchdog cannot do

- It cannot start anything before a Windows log-on. After a night reboot (Windows Update, power cut),
  the station and Catherine's link stay down until someone logs on (REPORT section 2). Decide on
  automatic log-on or a morning log-on routine (REPORT section 3, item 1: "decide explicitly on
  auto-logon"; status unverified).
- It cannot cure missing internet, a wrong tablet address or a bad `config.json`: it restarts, then waits
  longer and longer (REPORT section 3, "Not worth doing").
- It does not watch Catherine's link: the link check does ([remote-access.md](remote-access.md#3-the-link-watchdog-added-2026-10-16)).

---

## 7. Logs

### 7.1 Where

| File | Content | Source |
|---|---|---|
| `%LOCALAPPDATA%\CBDOO Station\logs\station-YYYY-MM-DD.log` | everything the watchdog and the server print: dated lines, UTF-8, keys masked as `?k=***`; successful self-probes from `127.0.0.1` (`/carriers`, `/poste/etat`, `/version`) left out | `software/cbdoo/logs.py` |
| `%LOCALAPPDATA%\CBDOO Station\logs\evenements-YYYY-MM-DD.jsonl` | one JSON line per `POST /etiquettes` (« Préparer les étiquettes »): `quand`, `quoi`, `duree_s`, `demande`, `export`, answer or `erreur` | `api._evenement_route()`, `logs.evenement()` |
| `%LOCALAPPDATA%\CBDOO Station\station.log` | old single log (until 2026-10-12) | `logs.py` docstring |
| `Desktop\Étiquettes du jour\journal.csv`, `impressions.csv`, `transporteur_journal.csv`, `etiquettes_a_la_main.csv` | business journals of labels, prints, carrier labels, hand stickers | `api.py` |
| `%TEMP%\cbdoo-sonde-YYYYMMDD-HHMM.csv` | written by `sonde_poste.ps1` only | `software/sonde_poste.ps1` |

A new day file starts at midnight; files are **never deleted** (no rotation of old days:
`docs/2026-10-06_station_blockers.md` item 25 for the disk risk).

### 7.2 Read them

```powershell
$d = "$env:LOCALAPPDATA\CBDOO Station"
$log = "$d\logs\station-$(Get-Date -Format yyyy-MM-dd).log"

Get-ChildItem "$d\logs" | Sort-Object Name | Select-Object -Last 6        # newest files
Get-Content $log -Tail 100 -Encoding UTF8                                  # last 100 lines
Get-Content $log -Tail 20 -Wait -Encoding UTF8                             # follow live (Ctrl+C to stop)

# watchdog, remote door, restarts, Catherine's link, crashes
Select-String -Path $log -Encoding UTF8 -Pattern 'veille :|porte distante :|redémarrage :|lien de Catherine|Traceback|Exception in|database is locked|MemoryError' |
  Select-Object -Last 40 | ForEach-Object { $_.Line }

# the minute health lines
Select-String -Path $log -Encoding UTF8 -Pattern ' sante : ' | Select-Object -Last 10 | ForEach-Object { $_.Line }
```

When you copy a log off the PC to send it, the keys are already masked, but the log still contains order
numbers and customer-related lines: share it privately.

### 7.3 Line catalogue (what to look for)

| Line (prefix after the date) | Meaning | Source |
|---|---|---|
| `veille : démarrage du poste` | the watchdog starts a server | `Veille.demarrer()` |
| `veille : poste bloqué, redémarrage` | the server was silent: stopped and restarted | `Veille.arreter()` |
| `veille : s'il reste muet, prochain redémarrage après N s` | backoff after a restart that did not help | `Veille.tour()` |
| `veille : le port 8000 est tenu par X (PID n), on n'y touche pas` | another program holds port 8000 | `Veille.arreter()` |
| `veille : erreur, la veille continue` + traceback | bug in the watchdog loop, it continues | `veiller()` |
| `porte distante : le port 8001 a échoué (...), nouvel essai dans N s` | port 8001 could not open; retried | `garder_ouverte()` |
| `redémarrage : demandé depuis l'icône du bureau` | someone used « Redémarrer le poste » | `redemarrer()` |
| `redémarrage : pas de veille, démarrage de --service` | the icon started a watchdog | `redemarrer()` |
| `--app : le poste ne répond pas, la veille le redémarre` | a window icon waited for a server in vain | `main()` |
| `sante : memoire privee N Mo, threads N, sockets N, journal N en attente (...), feuille lue HH:MM (...), boucle N ms au pire, internet ok/KO depuis ..., tailscale Running en ligne, lien ok/COUPE depuis ...` | one health line a minute | `api._ligne_sante()` |
| `lien de Catherine : OK` / `COUPE depuis HH:MM:SS (...)` / `impossible a verifier (...)` | outside check of Catherine's link | `api._dire_lien()` |
| `etiquettes : ...`, `transporteur : commande N bac B ... : <result>`, `planning : ...`, `tournee : ...` | labels, carrier labels, planning, round | `api._noter()` |
| `10048` in a traceback | port already in use (Windows socket error) | `sonde_poste.ps1` filter list |

Health line fields: `memoire privee` (process private memory), `threads`, `sockets` (open websockets:
tablet, laptop, Catherine), `journal` (rows waiting to be sent to Google, with the last error),
`feuille lue` (time of the last Google Sheet read, with its error), `boucle` (worst event-loop delay
in the last minute), `internet` (whether `oauth2.googleapis.com` resolves), `tailscale` (state of the
spare), `lien` (Catherine's link from outside) (`api._ligne_sante()`).

---

## 8. The database (cbdoo.db)

### 8.1 What it is

- SQLite, `%LOCALAPPDATA%\CBDOO Station\cbdoo.db`, opened with `PRAGMA journal_mode = WAL`
  (`software/cbdoo/db.py` line 23). **The three files `cbdoo.db`, `cbdoo.db-wal`, `cbdoo.db-shm` belong
  together**: never delete the `-wal` or `-shm` file, and copy all three together (REPORT section 3,
  item 5). Writers wait at most 5 s for a lock (`db.connect()`).
- Bench tables (`software/cbdoo/poste.py` `SCHEMA`, `COLONNES_CONTROLE`):

| Table | One row per | Key columns |
|---|---|---|
| `poste_commandes` | order on the bench | `e1` order number, `e2` carrier, `e4` bin, `lignes` (JSON products), `coches` (ticks), `lot` (day), `e7` time of first validation, `e10` « ne part pas » reason, `e8` Catherine's verdict (NULL = in her queue, `OK`, `Erreur`), `e9` her error note, `e8_a` when she answered, `file_t` entered her queue, `prio`, `corrige`, `client` (customer name), `note_export`, `note_site`, ... |
| `poste_photos` | photo taken | `e1`, `fichier`, `prise`, `validee`, `de` (label photo of which parcel photo), `note` |
| `poste_numeros` | order | last photo number used |
| `poste_jour` | day | « Fin de journée » time and the day's orders |
| `poste_journal` | journal row to send to Google | `ref` (`<order>-expedie`, `-nepart`, `-main`), `charge` (JSON), `envoye` (NULL = not sent yet), `erreur` (`software/cbdoo/journal.py`) |

- The other tables (`orders` and the line tables in `db.py`) belong to the automated line that was never
  built ([architecture.md](architecture.md)).

### 8.2 Read it without touching production

The bench PC has no Python and no SQLite tool installed (unverified for the SQLite tool; Python:
`software/README.md` says the laptop needs none). Two safe ways:

**A. Through the running station (read-only routes, on the bench PC or the LAN):**

| URL | Gives |
|---|---|
| `http://localhost:8000/poste/etat` | the bench state the tablet shows |
| `http://localhost:8000/poste/termines` | today's finished parcels |
| `http://localhost:8000/poste/pas-valides` | today's orders never validated, by sack |
| `http://localhost:8000/version` | which build answers ([section 11](#11-health-checks)) |

**B. On a copy, on another PC with Python 3:**

1. Make a copy ([Procedure 10.1](#procedure-101-manual-backup-cold-copy)) and move it to the other PC.
2. Open it read-only, for example:

   ```bash
   python -c "import sqlite3; c=sqlite3.connect('file:cbdoo.db?mode=ro', uri=True); print(c.execute('select count(*) from poste_journal where envoye is null').fetchone())"
   ```

3. Useful queries:

   ```sql
   -- last validated parcels
   SELECT e1, e2, e4, e7, e8, e8_a FROM poste_commandes WHERE e7 IS NOT NULL ORDER BY e7 DESC LIMIT 20;
   -- Catherine's queue (validated, not answered yet)
   SELECT e1, e4, file_t FROM poste_commandes WHERE e7 IS NOT NULL AND e8 IS NULL ORDER BY prio DESC, file_t;
   -- parcels she sent back
   SELECT e1, e4, e9, e8_a FROM poste_commandes WHERE e8 = 'Erreur' ORDER BY e8_a DESC;
   -- photos of one order
   SELECT fichier, prise, validee FROM poste_photos WHERE e1 = '<order>' ORDER BY id;
   -- journal rows not yet in Google (the health line's "journal N en attente")
   SELECT ref, erreur FROM poste_journal WHERE envoye IS NULL;
   ```

   The exact ordering the bench uses for her queue is in `poste.py` (`_file()`); the query above is an
   approximation.

**Never** edit `cbdoo.db` while the station runs, and never edit it by hand in production at all
without a copy: the bench, the journal thread and Catherine's page all write to it.

---

## 9. Photos

- Folder: `%LOCALAPPDATA%\CBDOO Station\photos\` (`CBDOO_PHOTOS`).
- Names: `<order>_<n>.jpg` (parcel photo number n), `<order>_<n>_etiquette.jpg` (shipping-label
  camera), and light copies `<name>.apercu.jpg` used by the pages (`distant._PHOTO`, `poste._apercu()`).
  A 4K original weighs about 3 to 12 MB (blockers item 25).
- Every finished parcel's photo is also uploaded to the Google Drive folder « CBDOO - Journal des colis »
  by the Apps Script journal, with one row in the journal sheet (`software/cbdoo/journal.py`). That Drive
  folder runs on Saad's personal Google account (`_HANDOVER/CBDOO-LUMECAV/README.md`, "Before Saad's
  access ends" item 2): move it.
- **Nothing ever deletes photos** (blockers item 25). When the disk fills, every pedal press answers
  « Internal Server Error » and SQLite fails with "database or disk is full"; there is no free-space
  check in the code. Watch the size:

  ```powershell
  Get-ChildItem "$env:LOCALAPPDATA\CBDOO Station\photos" -File | Measure-Object Length -Sum   # bytes
  [math]::Round((Get-PSDrive C).Free / 1GB, 1)                                                  # free GB on C:
  ```

- If you must free space: do not delete photos of parcels whose journal row is not sent yet
  (`poste_journal.envoye IS NULL`), or the Drive copy is lost (the journal sends a missing file as
  nothing); keep the `.apercu.jpg` copies (the pages use them). **Never prune at all when the journal is
  off** (`journal_url` empty in `config.json`, `software/cbdoo/journal.py` line 200): the local file is
  then the only proof for a customer claim. These are the safe rules written in blockers item 25
  (`docs/2026-10-06_station_blockers.md`); no tool implements them. Prefer moving old photos to a backup
  disk after a full backup.

---

## 10. Backups and restore

**There is no automatic backup.** No backup code exists in `software/cbdoo/` or `run_station.py`
(`cbdoo-station` handover section 10; `cbdoo-pipeline` handover section 3). The only off-PC copies are
the photos and journal rows in Google Drive/Sheets (Saad's personal Google account) and old one-off
copies in `software/History/` inside the handover's secrets package. The stability report proposed a
nightly off-laptop copy under a CBDOO account (Google Drive for desktop or rclone, `logs\`,
`Étiquettes du jour\` and a nightly SQLite `backup()`, never the `cle_*.txt` files): not done
(REPORT section 3, item 15; TRACKER T09 "off-laptop copy still later").

### Procedure 10.1: manual backup (cold copy)

Do it in the evening, after the team and Catherine have finished.

1. Plug in a USB disk (or choose a network folder). Here `E:\Backup` is an example.
2. Stop the station: `taskkill /IM cbdoo-station.exe /T /F` ([Procedure 4.1](#procedure-41-stop-everything)).
3. Copy the data and the label folder:

   ```powershell
   $dest = "E:\Backup\CBDOO $(Get-Date -Format yyyy-MM-dd)"
   Copy-Item "$env:LOCALAPPDATA\CBDOO Station" "$dest\CBDOO Station" -Recurse
   Copy-Item "$env:USERPROFILE\Desktop\Étiquettes du jour" "$dest\Etiquettes du jour" -Recurse
   ```

4. Start the station again: **« Redémarrer le poste »**, **OK** ([Procedure 3.2](#procedure-32-start-it-when-it-is-not-running)).
5. Check the copy: `cbdoo.db`, `cbdoo.db-wal` (if it existed), `photos\` and `logs\` are in `$dest`.
6. Treat the copy as **personal data** (customer names, addresses on labels, photos) and as **secret**
   (`cle_distante.txt`, `cle_sav.txt`). Keep it encrypted or locked away. For a copy that leaves the
   company's control, leave the two `cle_*.txt` files out (REPORT section 3, item 15).

Why cold: a copy taken while the station writes may catch `cbdoo.db` and `cbdoo.db-wal` at different
moments. Stopping first makes the three files consistent.

### Procedure 10.2: restore onto the same or a new PC (not tested)

Derived from the code; never performed in the sources.

1. Install the **same or a newer** Setup ([section 12](#12-installing-a-new-setup)). It creates the
   program, icons, firewall rule and starts the station, which creates an empty data folder and **new
   keys**.
2. Stop the station: `taskkill /IM cbdoo-station.exe /T /F`.
3. Copy the backed-up `CBDOO Station` folder content into `%LOCALAPPDATA%\CBDOO Station\` of the Windows
   account that will run the station (replace files). Include `cle_distante.txt` and `cle_sav.txt` if you
   want Catherine's and Jay's existing links to keep working; otherwise new keys are drawn and you send
   new links ([remote-access.md section 7](remote-access.md#7-give-revoke-and-rotate-access)).
4. Copy `Etiquettes du jour` back to `Desktop\Étiquettes du jour`.
5. Start: **« Redémarrer le poste »**, **OK**.
6. On a **new PC** also redo: the Cloudflared connector ([remote-access.md section 8](remote-access.md#8-rebuilding-the-cloudflare-tunnel-from-scratch)),
   Tailscale (spare), the printer, cameras and scanner on « Vérifier les appareils »
   ([hardware.md](hardware.md)), the tablet's start URL with the new PC's address (card 5), AnyDesk.
7. Check with [section 11](#11-health-checks).

---

## 11. Health checks

### Procedure 11.1: daily quick check (2 minutes, anyone)

1. Double-click **« Vérifier les appareils »**. Page « Test du poste d'expédition ».
2. Cards **1** (page opened correctly), **4** (camera), **5** (tablet address) and **6** (Catherine's
   link: « Vérifié depuis Internet : il répond. ») should show **ok**. Cards 2 and 3 wait until you
   scan a code and press the pedal (a scanner in USB COM mode types nothing, so card 2 stays « en
   attente »: normal). Card **7** (« Imprimante ») stays « en attente »: it is the old scan-time printer
   setting, not used by the bench ([hardware.md, 7.3](hardware.md#73-check-page-card-7-imprimante-is-not-these-printers)).
3. On the tablet: no orange band at the top, the footer shows today's count.
4. Anything red: [troubleshooting.md](troubleshooting.md), or for card 6
   [remote-access.md](remote-access.md#procedure-a-catherines-link-stopped-working).

### Procedure 11.2: what version runs

Open `http://localhost:8000/version` on the PC, or in PowerShell `curl.exe -s http://127.0.0.1:8000/version`
(`api.version()`):

| Field | Meaning |
|---|---|
| `exe` | path of the program answering (should be `C:\Program Files\CBDOO Station\cbdoo-station.exe`) |
| `construit` | modification time of that exe = build time, as the **build PC's clock** showed it (the installer keeps the file time). After the 16 Oct install the bench answered `"construit": "2026-10-16 13:11"` for Setup 2026.10.16.1312 (session of 2026-10-16), although the bench runs on France time. Compare it with the Setup's version number, not with the bench clock; an older `construit` means an EMPTY Setup |
| `installe` | true for the installed exe, false from source |
| `setup` | installed Setup number, from the uninstall registry key of AppId `{8F3C2A51-6D1E-4B7A-9C2F-CBD000057A71}` |
| `build` | hash of the served pages; open pages reload themselves when it changes |
| `pid`, `demarre` | server process id and start time: a new pid means the server restarted |
| `controle`, `pages` | Catherine's page present, list of pages |
| `douchette` | scanner mode (COM or keyboard) and why |

Last installed (2026-10-16 about 15:32): **2026.10.16.1312 lien-cloudflare**, commit 1023f95
(`feedback/TRACKER.md` log; `/version` then said `demarre` 2026-10-16 15:31:58). Check it, do not assume it.

### Procedure 11.3: deeper checks (IT)

```powershell
# processes: one with --service (watchdog), one without (server)
Get-CimInstance Win32_Process -Filter "Name='cbdoo-station.exe'" | Select-Object ProcessId, ParentProcessId, CreationDate, CommandLine | Format-List

# ports: 8000 on 0.0.0.0, 8001 on 127.0.0.1, both owned by the server pid
Get-NetTCPConnection -LocalPort 8000,8001 -State Listen -ErrorAction SilentlyContinue | Select-Object LocalAddress, LocalPort, OwningProcess

# installed Setup (registry) and last boot
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{8F3C2A51-6D1E-4B7A-9C2F-CBD000057A71}_is1' -ErrorAction SilentlyContinue | Select-Object DisplayVersion, InstallDate
(Get-CimInstance Win32_OperatingSystem).LastBootUpTime

# remote access services
sc query Cloudflared
& "C:\Program Files\Tailscale\tailscale.exe" status

# disk
[math]::Round((Get-PSDrive C).Free / 1GB, 1)
```

### Procedure 11.4: the 30-minute probe (`sonde_poste.ps1`)

`software/sonde_poste.ps1` is a **read-only** probe (it kills nothing, restarts nothing, changes no
setting). Run it when the station is slow, and once right after a restart as a baseline.

1. Copy `software/sonde_poste.ps1` from the repo to the bench PC (for example through AnyDesk).
2. Run `powershell -ExecutionPolicy Bypass -File sonde_poste.ps1` (or paste the whole file into a
   PowerShell window).
3. It prints, once: `/version`, the installed Setup, last boot, the station processes, listeners on
   8000/8001, network adapters, Wi-Fi, the last watchdog/door/restart/traceback lines of the day log,
   and Windows errors of the last 8 hours (memory, crashes, Wi-Fi, USB, display).
4. Then one sample a minute for 30 minutes: memory and handles of the server and of the station's
   Chrome, response times of `/zz-sonde`, `/version`, `/carriers`, `/poste/etat` (local and LAN), journal
   backlog, last sheet read, TCP connections, Wi-Fi signal, free memory, free disk, photo count and size,
   log size. Saved to `%TEMP%\cbdoo-sonde-<date>.csv`. Ctrl+C stops it.
5. Send the CSV to the developer privately.

---

## 12. Installing a new Setup

### 12.1 Where Setups come from

- A Setup is `CBDOO-Station-Setup <version> <name>.exe`, built on a Windows build PC by
  `python software/make_station_setup.py --config ../label_button/private/config_live.json --version-a --transporteur --nom <name>`
  **after** rebuilding the exe with PyInstaller and passing the smoke test. Full procedure:
  [development.md](development.md). Never run `make_station_setup.py` without rebuilding first: on
  2026-10-13 four "empty" Setups shipped the previous exe (`software/setups/versions.txt` line 38).
- Each build adds a line to `software/setups/versions.txt`:
  `version  name  commit  subject (version A, transporteur)` plus `+ uncommitted changes` or
  `+ not in git: ...` when the build was not clean. The `.exe` files themselves are **not in git**
  (`.gitignore`: `software/setups/*.exe`, `software/CBDOO-Station-Setup.exe`).
- The newest one is also `software/CBDOO-Station-Setup.exe` on the build PC.
- **Every Setup contains the live `config.json`, the Google robot key and the shop key**
  (`cbdoo-station.iss` lines 50-54): treat Setup files as secrets.

### Procedure 12.2: install

When: **in the evening, never during the working day**, and not in the 24 hours before a day off
(`cbdoo-pipeline` handover section 7; REPORT section 3, item 3). The station is down for a few seconds
during the install (about 5 to 10 s per Saad, `feedback/messages.log` 2026-10-13 11:31), and Catherine's
page shows it. Announce it to the team and to Catherine.

1. Copy the Setup `.exe` to the bench PC (AnyDesk file transfer, or a USB stick).
2. Note the current version: open `http://localhost:8000/version`, write down `setup`.
3. Double-click the Setup. Windows SmartScreen says "Windows protected your PC" (the installer is not
   code-signed): click **More info**, then **Run anyway** (`software/README.md`, "Packaging"). On the
   bench PC's French Windows the box reads « Windows a protégé votre ordinateur »: click **« Informations
   complémentaires »**, then **« Exécuter quand même »** (Saad's install plan of 2026-09-26, session
   transcript).
4. Accept the administrator prompt (**« Oui »**; needed for the firewall rule, `PrivilegesRequired=admin`).
   **Through AnyDesk this prompt may need someone on site:** on 2026-09-26 Saad's plan said "Lukas clicks
   « Oui » on the admin prompt. You can't click it through free AnyDesk" (session transcript). On
   2026-10-16 Saad installed the Cloudflare connector in an administrator PowerShell on the laptop
   through AnyDesk (session of 2026-10-16; the paid AnyDesk account is `feedback/TRACKER.md` T21), so it
   probably works now; for the installer it is unverified: have someone at the laptop the first time.
   Never install with the `/CURRENTUSER` command-line switch (allowed for tests by
   `PrivilegesRequiredOverridesAllowed=commandline`): the firewall lines of `[Run]` only run in admin
   mode (`Check: IsAdminInstallMode`), so the tablet could no longer reach port 8000.
5. The installer may first ask the language (« Langue de l'assistant d'installation »: choose
   Français, **OK**; `[Languages]` fr and en, `ShowLanguageDialog=auto`). It does not ask for a folder
   (`DisableDirPage=yes`). On the page « Prêt à installer » click **« Installer »** (if a page with
   **« Suivant > »** comes first, click it). It stops `cbdoo-station.exe` and the station's own browser
   windows by itself (`PrepareToInstall`, `FermerFenetresPoste`), replaces `C:\Program Files\CBDOO
   Station`, overwrites `label_button\config.json`, recreates the icons and the firewall rule, and starts
   the watchdog (`--service`). (French wizard texts: Inno Setup 6 `Languages\French.isl` on the build
   PC; the setup script is `software/cbdoo-station.iss`.)
6. On the last page, « Fin de l'installation de CBDOO Station », leave **« Ouvrir le poste
   d'expédition »** ticked and click **« Terminer »**. The bench window opens.
7. Verify:
   - `http://localhost:8000/version`: `setup` is the new number, `construit` the new build time, `pid`
     new.
   - The tablet and Catherine's page reload themselves when they see the new `build` (commit d8db638).
     If the tablet still shows an old screen, reload it.
   - « Vérifier les appareils »: cards ok; card 6 shows « Vérifié depuis Internet : il répond. » about a
     minute after the start.
   - Today's log has `veille : démarrage du poste` at the install time and no traceback after it.
8. Your data (`%LOCALAPPDATA%\CBDOO Station`, `Desktop\Étiquettes du jour`) is untouched.
9. Write down in the team channel which Setup is now installed and when (the tracker did this:
   `feedback/TRACKER.md` log lines "Saad INSTALLED Setup ...").

### Procedure 12.3: uninstall (only to retire the PC)

Windows Settings > Apps > "CBDOO Station" > Uninstall. What the uninstaller does
(`software/cbdoo-station.iss` `[UninstallRun]` and `CurUninstallStepChanged`): `taskkill /IM
cbdoo-station.exe /T /F`, deletes the firewall rule "CBDOO Station", removes `C:\Program Files\CBDOO
Station`, the icons and the Startup shortcut, then closes the station's own browser windows. It does
**not** touch `%LOCALAPPDATA%\CBDOO Station` (database, photos, logs, keys), `Desktop\Étiquettes du jour`,
the Chrome profile `%LOCALAPPDATA%\cbdoo-station`, nor the `Cloudflared` and `Tailscale` services: back
up and remove those by hand ([Procedure 10.1](#procedure-101-manual-backup-cold-copy),
[remote-access.md section 7.5](remote-access.md#75-close-the-outside-door-entirely)).

---

## 13. Rolling back to an older Setup

Install history known from `feedback/TRACKER.md` (log times Algeria time unless marked):

| Installed | Setup | Commit |
|---|---|---|
| 2026-10-12 evening | 2026.10.12.2028 stabilite-12oct | 9dc0679 |
| 2026-10-13 12:35 | 2026.10.13.1132 13oct-complet | 15ad03c |
| 2026-10-14 15:20 | 2026.10.14.1239 photos-planning | 2bd41b1 |
| 2026-10-16 15:32 (France) | 2026.10.16.1312 lien-cloudflare (carries batch-solero) | 1023f95 |

The previous good one before today's is therefore **2026.10.14.1239 photos-planning**.

### Procedure 13.1: roll back

1. Pick the Setup to go back to in `software/setups/versions.txt`. **Skip the lines marked EMPTY**
   (2026.10.13.1053 pedale-fond, 1108 box-recompter, 1116 box-jay, 1122 parti-main-bouton: they carry an
   older exe; line 38).
2. Find the `.exe`:
   - on the build PC in `software/setups/` (Saad's PC: `E:\Saad\cbdoo-pipeline\software\setups\`);
   - in the offline handover zip `_HANDOVER/CBDOO-LUMECAV/cbdoo-pipeline.zip` (built 2026-10-13): it holds
     the Setups **up to 2026.10.13.1053 only**, and 1053 pedale-fond is one of the EMPTY ones, so the
     newest usable Setup in that zip is **2026.10.13.0748 parti-a-la-main**. 13oct-complet,
     message-doublon, photos-planning, batch-solero and lien-cloudflare are only on the build PC (checked
     against the zip listing on 2026-10-16). Copy them somewhere safe before that PC goes.
   - If the `.exe` is gone: rebuild it from its commit (versions.txt column 3) with
     [development.md](development.md); the live config is in the `_SECRETS` package.
3. Run it over the current install, exactly as [Procedure 12.2](#procedure-122-install) (same AppId, it
   replaces the program; data kept).
4. Check `/version` shows the older `setup`.

What changes when you go back before **2026.10.16.1312**:

- `/lien`, card 6 and the bench no longer know the Cloudflare link: card 6 shows the Tailscale link (or
  "Aucune adresse publique" when the Funnel is off) and there is no outside check. **Catherine's
  Cloudflare link keeps working** (the Cloudflared service and port 8001 do not depend on the Setup), but
  nothing warns when it dies.
- Before 2026.10.12.2028: one `station.log` instead of daily files, no « Redémarrer le poste » icon.

Database compatibility when going back: the schema only ever adds tables and columns
(`CREATE TABLE IF NOT EXISTS`, `poste._ajouter_colonnes()`), so an older build should ignore newer
columns. Not tested: unverified.

---

## 14. Updating Windows and the PC safely

### 14.1 Rules

1. **Choose the time.** The team works in the French daytime; Catherine checks from the Philippines,
   about 6 hours ahead (her 10:00 was 04:00 in France on 2026-10-16), so her day overlaps the French night
   and morning; the recap counts parcels she has not checked before 14:00 France time
   (`software/cbdoo/recap.py`, blockers item 12). The safest window is the **French evening** after the
   team leaves. Set Windows Update active hours so it never restarts during these hours (the report
   proposed 06:00-20:00 active hours; status unverified, REPORT section 3, item 1).
2. **After any restart someone must log on**, or the station and Catherine's link stay down
   ([section 6.2](#62-what-the-watchdog-cannot-do)).
3. **Keep the PC awake and plugged in.** Power plan "never sleep" on mains power, closing the lid
   "do nothing" (closing the lid sleeps the laptop otherwise). The software does not keep Windows awake
   (no `SetThreadExecutionState`/`powercfg` in `software/`; blockers item 12; REPORT section 3, item 1).
   Status on the PC: unverified.
4. **Do not uninstall or "clean up"**: Cloudflared, Tailscale, Chrome/Edge, the profile
   `%LOCALAPPDATA%\cbdoo-station`, the folder `%LOCALAPPDATA%\CBDOO Station`, the Zebra drivers and the
   PCsensor FootSwitch utility ([hardware.md](hardware.md)).
5. **Network profile stays "Private"**, or the firewall rule (private only) blocks the tablet.
6. **Router (Livebox)**: the tablet points at a fixed address (`http://192.168.1.12:8000/poste`; the
   PC has been at `.12` since 9 Oct); the PC has no DHCP reservation yet, so a Livebox restart can move it (TRACKER T01, still
   to do on site). After any router work, check card 5 « Adresse pour la tablette » and fix the tablet's
   start URL if it changed ([hardware.md](hardware.md)).
7. Do not install a station Setup and Windows updates in the same evening without checking between the
   two.

### Procedure 14.2: before and after a Windows update or any PC maintenance

Before:

1. Evening, team gone, Catherine finished (ask her).
2. Note `http://localhost:8000/version` (`setup`, `pid`).
3. Optional but recommended: [Procedure 10.1](#procedure-101-manual-backup-cold-copy) (backup).

After the restart:

1. Log on with the usual account. Wait one minute.
2. The PC has internet: open `google.fr`.
3. `http://localhost:8000/version` answers (new `pid`, same `setup`).
4. **« Vérifier les appareils »**: cards 1, 4, 5 and 6 ok (card 6 « Vérifié depuis Internet » after
   about a minute; card 7 is not used by the bench).
5. `sc query Cloudflared` says RUNNING.
6. Tablet: reload, it shows the bench.
7. Scanner: if it was replugged or Windows changed its COM port, check card 2 and `/version`
   `douchette` ([hardware.md](hardware.md)).
8. If anything fails: [section 15](#15-recovery-after-a-crash-or-a-power-cut).

---

## 15. Recovery after a crash or a power cut

### Procedure 15.1: after a power cut

1. Power on in this order: **Livebox first**, then the **bench PC**, then the **tablet** (a tablet that
   boots before the network stays on its error page: REPORT section 2, "Power-cut boot order").
2. Log on to Windows on the bench PC. Wait one minute.
3. Check internet (`google.fr`), then **« Vérifier les appareils »** (cards 5 and 6).
4. Tablet: reload the page (Fully Kiosk). If it shows an error, check its start URL against card 5.
5. If a parcel was open: the packer rescans its bin (ticks and photos are kept).
6. « Étiquettes du jour »: if a round was in progress, use « Reprendre là où j'en étais ».
7. Tell Catherine it is back; card 6 « Vérifié depuis Internet » confirms her link.

### Procedure 15.2: the bench is frozen or very slow

1. Wait one minute: the watchdog restarts a silent server by itself after about a minute
   ([section 6](#6-autostart-and-the---service-watchdog)).
2. Still frozen: [Procedure 5.1](#procedure-51-restart-the-station-anyone) (« Redémarrer le poste »).
3. « 500 » errors on every click: check internet first (`google.fr`). A restart does not cure missing
   internet (REPORT section 3, card text « 500 partout = google.fr d'abord »).
4. Slow again after a restart: run [Procedure 11.4](#procedure-114-the-30-minute-probe-sonde_posteps1) and
   send the CSV and today's log to the developer.

### Procedure 15.3: Windows crashed or rebooted by itself

1. Log on. Wait one minute.
2. Find when and why: `(Get-CimInstance Win32_OperatingSystem).LastBootUpTime`, and the Windows events
   section of `sonde_poste.ps1` (Kernel-Power, Resource-Exhaustion, Application Error).
3. Continue with [Procedure 15.1](#procedure-151-after-a-power-cut) steps 3 to 7.

### 15.4 The station does not start

| You see | Cause | Do |
|---|---|---|
| Box « Le poste d'expédition n'a pas démarré. Détails : \<log path> » | the server could not bind port 8000 (`main()`) | look in the log for `10048`; find the owner: `Get-NetTCPConnection -LocalPort 8000 -State Listen` then `Get-Process -Id <OwningProcess>`; close that program |
| « Le port 8000 est tenu par ... » | another program on 8000 | same as above; the station never stops another program |
| Log repeats `veille : poste bloqué, redémarrage` and `s'il reste muet, prochain redémarrage après N s` | the server starts but fails every request, for example "a 500 from a bad config.json" (`run_station.py` `Veille.tour()` comment) | check `C:\Program Files\CBDOO Station\label_button\config.json` is valid JSON; reinstall the last good Setup ([section 13](#13-rolling-back-to-an-older-setup)) |
| Every pedal press says « Internal Server Error » | disk full (blockers item 25) | free space ([section 9](#9-photos)), then restart |
| Tablet « hors ligne », bench window fine | tablet on the wrong address, or Wi-Fi | card 5, tablet start URL ([hardware.md](hardware.md)) |
| Nothing in the log at all for today | the station never started (nobody logged on, or the Startup shortcut is missing) | [Procedure 3.2](#procedure-32-start-it-when-it-is-not-running); reinstall the Setup to recreate the shortcut |

### 15.5 If the database is damaged

Not seen in the sources. Do not delete `cbdoo.db-wal` or `cbdoo.db-shm` (they hold the latest writes,
SQLite merges them when it opens the database). Stop the station, copy the three files somewhere safe,
then restore the last backup ([Procedure 10.2](#procedure-102-restore-onto-the-same-or-a-new-pc-not-tested)).
Today there is no backup ([section 10](#10-backups-and-restore)): set one up.

---

## 16. Known risks and open items

| Risk | Status | Source |
|---|---|---|
| No backup of the database, photos and label files | open | [section 10](#10-backups-and-restore) |
| Photos and logs never pruned; a full disk breaks the pedal | open | blockers item 25 |
| Nothing keeps the PC awake | open (power plan on the PC: unverified) | blockers item 12 |
| Station starts only after a Windows log-on | open (auto-logon not decided) | REPORT section 2 |
| No DHCP reservation for the PC; tablet on a fixed IP | open, to do on site | TRACKER T01 |
| Port 8000 has no password (anyone on the LAN) | by design, LAN only | `software/cbdoo/distant.py` |
| Setups embed live keys; installer not code-signed | open | `cbdoo-station.iss`; `software/README.md` |
| Journal photos and Google robot on Saad's personal accounts | open: move before his access ends | `_HANDOVER/CBDOO-LUMECAV/README.md` |
| Newest Setups only on Saad's build PC | open: copy them | [section 13](#13-rolling-back-to-an-older-setup) |
| The PC is a single point of failure (data, LAN server, Catherine's link) | known | REPORT section 2, cause 1 |

---

## 17. Where this lives in the code

| File | What |
|---|---|
| `software/run_station.py` | `main()` (modes `--app`, `--service`, `--redemarrer`), `Veille`, `veiller()`, `redemarrer()`, `porte_distante()`, `garder_ouverte()`, constants `PANNE_S`, `PAUSE_MAX`, `RATES`, `REDEMARRAGE_S`, `ATTENTE_VEILLE_S`, `DEMARRAGE_S` |
| `software/cbdoo/logs.py` | day files, `FichierDuJour`, `ouvrir_en_ajout()` (safe concurrent appends), `masquer()`, `SansSondes`, `SansReset`, `evenement()` |
| `software/cbdoo/api.py` | `version()`, `_ligne_sante()`, `_veiller_internet()`, `_veiller_tailscale()`, `_veiller_lien()`, `_noter()`, `_evenement_route()` |
| `software/cbdoo/db.py`, `software/cbdoo/poste.py`, `software/cbdoo/journal.py` | database connection and schemas |
| `software/cbdoo-station.iss` | installer: paths, icons, Startup shortcut, firewall, stop-before-install |
| `software/make_station_setup.py`, `software/setups/versions.txt` | building and logging Setups |
| `software/sonde_poste.ps1` | read-only probe |
| `software/desktop/start-expedition.bat`, `check-devices.bat` | **developer** launchers only (data in `software\data\`); the bench uses the installer's icons |
| `software/tests/test_run_station.py`, `test_logs.py`, `e2e_service_exe.py`, `e2e_poste_exe.py` | tests of the watchdog, logs and the built exe |

Older documents describe an earlier layout: `docs/EXPEDITION_SETUP_GUIDE.md` sections 2 and 6 (data in
`software\data\`, a Startup shortcut to `start-expedition.bat`) predate the installer. Trust this page,
`software/README.md` ("Packaging") and the code.
