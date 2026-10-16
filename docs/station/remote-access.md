# Remote access: Catherine's check, Jay's SAV page, and admin access to the bench PC

This page explains every way into the packing station from outside the LUMECAV warehouse, how to
bring Catherine's link back when it stops working (what Saad did on 2026-10-16), and how to give,
revoke or rotate access.

> **Michal's question: "how to restart Catherine's access, as you did today?"**
> Go straight to [Procedure A: Catherine's link stopped working](#procedure-a-catherines-link-stopped-working).
> Short version: on the bench PC open the desktop icon **« Vérifier les appareils »**, read card
> **« 6. Lien de Catherine (à distance) »**, do what its fix line says (usually
> `Start-Service Cloudflared` or a restart of the station), then test the link from a phone on 4G.

Related pages (same folder): [README.md](README.md) (index), [it-runbook.md](it-runbook.md)
(start, stop, restart, logs, backups, Setups), [hardware.md](hardware.md),
[operator-guide.md](operator-guide.md), [architecture.md](architecture.md),
[configuration.md](configuration.md), [troubleshooting.md](troubleshooting.md), [faq.md](faq.md),
[codebase.md](codebase.md), [development.md](development.md).

**Times** on this page are France time (the bench PC's clock) unless marked otherwise. Setup names
and commit times come from Saad's build PC, which runs on Algeria time (UTC+1, one hour behind
France until 25 Oct) (`feedback/TRACKER.md`, "How it works").

---

## Contents

1. [At a glance](#1-at-a-glance)
2. [How it works](#2-how-it-works)
3. [The link watchdog (added 2026-10-16)](#3-the-link-watchdog-added-2026-10-16)
4. [Procedure A: Catherine's link stopped working](#procedure-a-catherines-link-stopped-working)
5. [What Saad did on 2026-10-16 (the incident, step by step)](#5-what-saad-did-on-2026-10-16)
6. [Procedure B: Jay's SAV link](#procedure-b-jays-sav-link)
7. [Give, revoke and rotate access](#7-give-revoke-and-rotate-access)
8. [Rebuilding the Cloudflare tunnel from scratch](#8-rebuilding-the-cloudflare-tunnel-from-scratch)
9. [Admin access to the bench PC (AnyDesk)](#9-admin-access-to-the-bench-pc-anydesk)
10. [Accounts and owners](#10-accounts-and-owners)
11. [Security rules and invariants](#11-security-rules-and-invariants)
12. [Where this lives in the code](#12-where-this-lives-in-the-code)
13. [Known gaps and unverified points](#13-known-gaps-and-unverified-points)

---

## 1. At a glance

| Who | What they open | Link form (never write the real key in a doc or chat) | Key file on the bench PC | Through |
|---|---|---|---|---|
| Catherine (remote parcel-photo check, works from the Philippines) | `/controle`, her check page | `https://controle.lume33.cloud/controle?k=<her key>` | `%LOCALAPPDATA%\CBDOO Station\cle_distante.txt` | Cloudflare tunnel `poste-lumecav` (main since 2026-10-16) |
| Catherine, spare link | same page | `https://<laptop>.<tailnet>.ts.net/controle?k=<her key>` (same key) | same file | Tailscale Funnel (the only link until 2026-10-16) |
| Jay (customer service, "SAV") | `/sav`, one box where he types the last order he checked | `https://controle.lume33.cloud/sav?k=<his key>` as printed by `/lien` since Setup 2026.10.16.1312 | `%LOCALAPPDATA%\CBDOO Station\cle_sav.txt` | same tunnel (through Cloudflare: unverified, see [section 13](#13-known-gaps-and-unverified-points)) |
| The packing team (tablet, laptop) | `/poste`, `/etiquettes`, `/devices`... | `http://<laptop LAN address>:8000/poste` | none: **port 8000 has no password at all** | the warehouse Wi-Fi/LAN only |
| Saad or IT (whole PC) | the Windows desktop | AnyDesk | n/a | AnyDesk account (see [section 9](#9-admin-access-to-the-bench-pc-anydesk)) |

Sources: `software/cbdoo/distant.py` (docstring lines 1-31), `software/cbdoo/api.py` (`lien()`,
`LIEN_PUBLIC`), `software/run_station.py` (`porte_distante()`), `feedback/TRACKER.md` row T47.

The full links (with the key) are shown on the bench PC only: page **« Test du poste
d'expédition »** (desktop icon **« Vérifier les appareils »**), card **« 6. Lien de Catherine (à
distance) »**, with the buttons **« Copier le lien »**, **« Copier le lien de Jay »** and **« Copier le
lien de secours »** (`software/web/devices.html` lines 105-112 and 353-398).

---

## 2. How it works

### 2.1 Picture

```mermaid
flowchart LR
  C["Catherine's browser<br/>(Philippines)"] -->|"HTTPS controle.lume33.cloud"| CF["Cloudflare edge<br/>zone lume33.cloud"]
  CF -->|"tunnel poste-lumecav"| CD["Windows service Cloudflared<br/>on the bench PC"]
  CD -->|"http://127.0.0.1:8001"| P8001["Port 8001, loopback only<br/>distant.Porte checks the key"]
  C -.->|"spare: HTTPS laptop.tailnet.ts.net"| TS["Tailscale Funnel<br/>(service Tailscale)"]
  TS -.->|"http://127.0.0.1:8001"| P8001
  J["Jay's browser"] -->|"HTTPS .../sav?k=..."| CF
  P8001 --> APP["Same FastAPI app as port 8000<br/>cbdoo-station.exe"]
  T["Tablet and laptop window<br/>warehouse LAN"] -->|"http://laptop:8000 (no key)"| APP
  APP --> DATA["Data folder: LOCALAPPDATA, CBDOO Station<br/>cbdoo.db, photos, key files"]
```

### 2.2 Two ports, and why

The station's API has **no authentication at all** (`software/HANDOFF_2026-09-20_controle_distant.md`
lines 57-59). So the outside never reaches port 8000. Instead the same application is served a second
time on another port, behind a key (`software/cbdoo/distant.py` lines 8-15,
`software/run_station.py` `porte_distante()`):

| Port | Listens on | Who | Protection |
|---|---|---|---|
| 8000 | `0.0.0.0` (all interfaces) | tablet and laptop window on the warehouse LAN | none; Windows firewall rule "CBDOO Station" allows TCP 8000 on **private** networks only (`software/cbdoo-station.iss` lines 71-73) |
| 8001 | `127.0.0.1` only | whatever runs on the laptop: the Cloudflared service and Tailscale Funnel | `distant.Porte`: each request needs Catherine's or Jay's key |

`CBDOO_PORT_DISTANT=0` turns port 8001 off (`run_station.py` `porte_distante()`). Port 8001 runs in
its own thread and is reopened after any failure, waiting 5 s, then twice as long each time up to
300 s, with a log line `porte distante : le port 8001 ..., nouvel essai dans N s`; it never restarts
port 8000 (`run_station.py` `garder_ouverte()`, `PAUSE_PORTE`, `PAUSE_PORTE_MAX`).

### 2.3 The keys and what they open

- Two keys, two files, next to the database: `cle_distante.txt` (Catherine) and `cle_sav.txt` (Jay)
  in `%LOCALAPPDATA%\CBDOO Station\` (`distant.fichier_cle()`; the folder comes from `CBDOO_DB`,
  set in `run_station.py` `main()`). They are **never** in `Program Files`, so a new Setup keeps them
  and her bookmark survives every update.
- A key is drawn at random (`secrets.token_urlsafe(24)`) the first time the server starts and finds
  no file (`distant.cle()`). Deleting the file and restarting draws a new one: that is the rotation
  procedure ([section 7](#7-give-revoke-and-rotate-access)).
- The key arrives once in the URL (`?k=...`). The door then sets a cookie for one year
  (`cbdoo_cle` for Catherine, `cbdoo_cle_sav` for Jay; `HttpOnly; Secure; SameSite=Lax`), so her
  bookmark keeps working even without the key in the address (`distant.Porte.__call__`).
- **Catherine's key opens her page and nothing else** (since 2026-10-13, commits 2978fbe and
  03fc944): `/controle` and its sub-paths (`/controle/etat`, `/controle/cocher`, `/controle/erreur`,
  `/controle/choisir/<i>`, `/controle/note`, `/controle/repondre`), `/zoom.js`, the bench photos
  (`/photos/<order>_<n>[_etiquette<k>][.apercu].jpg`, regex `distant._PHOTO`), the websocket `/ws` and `/version`
  (`distant.pour_controle()`).
- **Jay's key opens `/sav` and `/sav/...` only** (`distant.pour_sav()`).
- Everything else on port 8001 (`/poste/*`, `/etiquettes/*`, `/transporteur/*`, `/lien`...) answers
  **403** `{"detail":"Lien invalide ou expire"}`, whatever the key (`distant.Porte._refuser()`). A
  websocket without a valid key is closed with code 1008.
- Keys are compared with `secrets.compare_digest` (no timing leak).

### 2.4 The public address: Cloudflare named tunnel (main, since 2026-10-16)

Set up by Saad on 2026-10-16 after the Tailscale outage ([section 5](#5-what-saad-did-on-2026-10-16)).
Facts from `feedback/TRACKER.md` row T47 and the 2026-10-16 session:

| Item | Value |
|---|---|
| Public hostname | `controle.lume33.cloud` (also hard-coded as `LIEN_PUBLIC` in `software/cbdoo/api.py`) |
| DNS zone | `lume33.cloud`, moved on 2026-10-16 from Hostinger's nameservers to Cloudflare (Free plan). The domain itself is still registered at Hostinger. |
| Other records in that zone | `lume33.cloud` and `www` belong to the **Lumecav CRM** (a different project). They were kept **grey ("DNS only")** on purpose: Cloudflare's free proxy refuses uploads over 100 MB and the CRM uploads videos. Do not switch them to orange. |
| Tunnel name | `poste-lumecav` (Cloudflare dashboard: Zero Trust, then Networks, then Tunnels; newer screens say "Connectors") |
| Route ("Published application route" / "Public hostname") | subdomain `controle`, domain `lume33.cloud`, path empty, service type `HTTP`, URL `http://127.0.0.1:8001`. Use `127.0.0.1`, not `localhost`: the station listens on IPv4 loopback only and Windows may resolve `localhost` to IPv6 first. The `controle` record stays orange (proxied); tunnels need that. |
| Connector on the bench PC | Windows service **`Cloudflared`**, installed with `cloudflared.exe service install <token>` in an admin PowerShell. It starts with Windows (no log-on needed) and reconnects by itself. Program path when installed by winget or the MSI: `C:\Program Files (x86)\cloudflared\cloudflared.exe` (path given in the 2026-10-16 session; check on the PC). |
| Checked from outside on 2026-10-16 | `/controle` with key 200, without key 403, `/poste/*` 403, `/ws` 101 (websocket opens), `/controle/etat` 200; the CRM on `lume33.cloud` unchanged (TRACKER T47). |
| Cloudflare account | the account signed in as `Contactexoboost@...` (TRACKER T47): see [section 10](#10-accounts-and-owners) |

The tunnel token is a secret: anyone holding it can attach their own machine to `poste-lumecav`.
It is shown in the Cloudflare dashboard (the `service install` command). It is not stored in the repo.

### 2.5 The spare: Tailscale Funnel

The original mechanism (2026-09-20, `software/HANDOFF_2026-09-20_controle_distant.md`), kept as the
spare:

- Tailscale is installed on the bench PC, signed in as the `production.cbdoo@...` account, machine
  name **`logistique`** (TRACKER T47). The CLI is at `C:\Program Files\Tailscale\tailscale.exe` and is
  **not on PATH** (`distant._tailscale()`), so type the full path.
- Funnel was switched on once with `tailscale funnel --bg 8001`. `--bg` stores it in the node's
  persistent state: it survives closing the terminal and reboots (HANDOFF 09-20 lines 36-41).
- `/lien` only calls the Funnel address ready when `tailscale serve status --json` lists a host with
  `AllowFunnel` true whose handler proxies to `http://127.0.0.1:8001` (`distant.adresse_funnel()`,
  `hote_funnel()`).
- **Known failure (2026-10-16):** overnight the public name `<laptop>.<tailnet>.ts.net` vanished from
  public DNS while `tailscale status` said Running/online and "Funnel on", and the link still opened
  **on the laptop itself** (the laptop reaches its own name privately). Only Catherine could see it.
  `tailscale funnel --bg 8001` again changed nothing; `Restart-Service Tailscale` republished the name
  in about a minute (TRACKER T47). The same trap was seen once at installation on 2026-09-20 (HANDOFF
  09-20 lines 43-46).
- Card 6 labels it « Lien de secours (Tailscale, non vérifié depuis Internet) »: the station only knows
  what Tailscale says about itself, which is exactly what lied on 2026-10-16.
- The handoff of 2026-09-20 asked for **"Disable key expiry"** on this machine in the Tailscale console
  (node keys expire after six months by default, HANDOFF 09-20 lines 144-147). Whether that was done:
  unverified.

### 2.6 The `/lien` endpoint (port 8000 only)

`GET http://localhost:8000/lien` on the bench PC (`software/cbdoo/api.py` `lien()`) returns JSON:

| Field | Meaning |
|---|---|
| `pret` | true when a key exists and a public host is known |
| `hote` | the public host: `lien_public` from `label_button\config.json`, by default `controle.lume33.cloud` in the installed exe; else the Funnel host |
| `url` | Catherine's full link (contains her key) |
| `url_sav` | Jay's full link (contains his key) |
| `secours` | Catherine's Funnel link when the Funnel is up and differs from `hote`, else null |
| `verifie` | what the outside check last saw: null (not asked yet, or cannot tell), else `{"ok": true/false, "depuis": "HH:MM:SS" or null, "erreur": "..."}` |

`/lien` is refused on port 8001 (it holds both keys). **It is open on port 8000 to anyone on the
warehouse LAN**, like every port-8000 route: treat the LAN as trusted, and never paste `/lien` output
into a chat.

---

## 3. The link watchdog (added 2026-10-16)

Commit 1023f95 on `cbdoo-pipeline` branch `setup3/integration` ("Catherine's link is the Cloudflare
tunnel, asked from outside every minute (T47)"), shipped in Setup **2026.10.16.1312 lien-cloudflare**
(`software/setups/versions.txt`), installed on the bench PC on 2026-10-16 at about 15:32 France time
(TRACKER log line "Setup 2026.10.16.1312 lien-cloudflare INSTALLED").

### 3.1 What it does

A daemon thread `cbdoo-lien` (`api._veiller_lien()`), started at server start-up only when a public
host is configured (`api._hote_public()` is not empty):

1. Once a minute (`SANTE_S = 60`), it sends `GET https://controle.lume33.cloud/version` **over the
   internet**, with Catherine's key in the cookie `cbdoo_cle` (never in the URL), User-Agent
   `cbdoo-station (lien de Catherine)` (Cloudflare blocks Python's default User-Agent with its own
   403, error 1010), timeout 15 s (`LIEN_S`) (`api._lire_lien()`).
2. The link counts as alive **only if this very process answers**: `/version` returns the server's
   `pid` and it must equal the probing process's `os.getpid()`. A 200 from another machine is
   reported as « un autre poste repond (pid N) ».
3. A 403 whose body contains « Lien invalide » means a station answered but refused the key:
   « cle refusee par le poste ». Any other HTTP code is reported as « HTTP \<code> » (Cloudflare
   answers 530 when the tunnel is down). No DNS, no internet, timeout or TLS failure is reported with
   the exception name.
4. A response carrying the header `cf-mitigated` (a Cloudflare challenge) means "cannot tell": the
   state goes back to unknown and no alarm is raised.
5. **Two misses in a row** (`LIEN_RATES = 2`) before the link is declared down, so one network blip
   paints nothing. "Down since" is the time of the **first** miss. In practice the band appears about
   2 to 3 minutes after the link dies (Saad's install note of 2026-10-16).
6. When down, it adds the state of the Windows service `Cloudflared`, read with `sc query Cloudflared`
   (works on a French Windows): `RUNNING`, `STOPPED`, `absent` (service not installed, `sc` exit code
   1060), or `? (...)` (`api._service_cloudflared()`).

### 3.2 Where you see it

| Place | Link fine | Link down |
|---|---|---|
| Tablet and laptop window (`/poste`), between parcels | no band | orange band at the top: **« Le lien de Catherine est coupé depuis HH:MM »** (`web/poste.html` `ligneCatherine()`, `.veille` style) |
| Same, while a parcel is open | nothing | the same sentence in red in the footer |
| « Vérifier les appareils », card 6 | badge **ok**, text « Vérifié depuis Internet : il répond. » (with « (depuis HH:MM:SS) » after a recovery) | badge **problème**, text « Coupé depuis HH:MM:SS (vu depuis Internet : \<reason>). » plus a fix line (table below) |
| Day log `logs\station-YYYY-MM-DD.log` | `lien de Catherine : OK` when it comes back | `lien de Catherine : COUPE depuis HH:MM:SS (<reason>, service Cloudflared <STATE>)` |
| Health line (one a minute in the same log) | `..., lien ok` or `lien ok depuis HH:MM:SS` | `..., lien COUPE depuis HH:MM:SS (<reason>)`; `lien ?` when it cannot tell; `lien -` when the check is not running |

The link-down sentence replaces « Catherine ne contrôle plus depuis ... » on the bench, because it is
the cause of her silence. That older message still exists: when her page has asked nothing for 10
minutes (`VEILLE_S = 600` in `software/cbdoo/poste.py`) while parcels wait for her, the bench shows
« Catherine ne contrôle plus depuis N min » or « Catherine n'a pas ouvert sa page depuis le démarrage
du poste », plus the number of parcels waiting (`web/poste.html` `veille()`). Only her requests that
come through port 8001 count as "seen" (`api.controle_etat()`).

### 3.3 Card 6 fix lines (exact text and what it means)

From `software/web/devices.html` lines 363-378:

| Reason contains | Card 6 says | Meaning |
|---|---|---|
| `STOPPED` | « Sur ce portable, PowerShell en administrateur : Start-Service Cloudflared » | the tunnel's service is stopped on this PC |
| `absent` | « Le service Cloudflared n'est plus installé : le réinstaller depuis Cloudflare (tunnel poste-lumecav, commande « service install »). » | the service is gone (uninstalled, new PC) |
| `autre poste` or `cle refusee` | « Le lien arrive sur un autre poste que celui-ci : un deuxième tunnel poste-lumecav tourne ailleurs, à arrêter. » | another machine runs a connector of the same tunnel, or a station with a different key answers |
| anything else (service `RUNNING`) | « Le service Cloudflared tourne : vérifiez Internet, puis redémarrez le poste. » | internet, Cloudflare, or the station's port 8001 |

When a spare exists, the card adds « En attendant, envoyez à Catherine le lien de secours. »

### 3.4 Settings and invariants (for developers and agents)

- `lien_public` in `label_button\config.json` (installed at `C:\Program Files\CBDOO Station\label_button\config.json`)
  overrides the host. Default: `controle.lume33.cloud` in the installed exe (`sys.frozen`), **empty
  when run from source**, so a developer checkout never probes the shop's link with its own key.
  `https://` and a trailing `/` are stripped. Set it to `""` to switch the check off.
- Every Setup **overwrites** that `config.json` with the one it was built with
  (`cbdoo-station.iss` line 51). A hand edit on the PC is lost at the next Setup; put the key in the
  live config used for builds instead (see [configuration.md](configuration.md)).
- The check's own `/version` requests come back in through Cloudflared on `127.0.0.1`, so the log
  filter drops them when they succeed (`software/cbdoo/logs.py` `SONDES`, `SansSondes`).
- The probe never raises and the thread never ends (`_veiller_lien` catches everything).
- The end-to-end smoke test runs the exe with `lien_public=""` so it never probes the shop
  (`software/tests/e2e_poste_exe.py` line 120).
- Tests: `software/tests/test_lien_catherine.py` (the probe, the states, the French `sc` output),
  `software/tests/test_poste_page.js` (the band), `software/tests/test_sante_tailscale.py` (health line).
- If your clone of the repo has no `LIEN_PUBLIC` in `software/cbdoo/api.py`, it predates this change
  (for example Saad's personal copy `SaadLab06/cbdoo-station` at ce6a035, or `cbdoo-pipeline` `main`).
  The bench runs 1023f95, which is in `france-cbdoo/cbdoo-pipeline` `setup3/integration` and
  `france-cbdoo/cbdoo-station` `main`.

---

## Procedure A: Catherine's link stopped working

**Who can do it:** anyone at the warehouse for steps 1 to 4 (no password needed); steps 5 to 7 need
an **administrator PowerShell** on the bench PC (on site or through AnyDesk).

**How you usually find out:** Catherine writes that her page says "This site can't be reached",
« Le poste ne répond pas. La page réessaie toute seule. », or `{"detail":"Lien invalide ou expire"}`;
or the tablet shows **« Le lien de Catherine est coupé depuis HH:MM »** or **« Catherine ne contrôle
plus depuis ... »**.

> **Never test her link on the bench PC itself.** The laptop reaches its own addresses without going
> through the internet, so the link "works" there even when it is dead for her (that is what fooled
> everyone on 2026-10-16). Test from a phone with **Wi-Fi off, on 4G**, or trust card 6's
> « Vérifié depuis Internet ».

### Steps

1. **Is the bench PC on, awake and logged on?** It must be switched on, not asleep (closing the lid
   can put it to sleep), and someone must have logged on to Windows since its last start. Her queue
   and photos are only on this PC: if it sleeps, her link shows nothing
   (`docs/2026-10-06_station_blockers.md` item 12).
   - *If the PC was off or restarted:* log on to Windows and wait one minute. The station starts by
     itself at log-on ([it-runbook.md](it-runbook.md), "Start").

2. **Does the PC have internet?** On the PC, open `google.fr` in a browser.
   - *If not:* fix the Wi-Fi/Ethernet or the Livebox first. Nothing else below can work without it.

3. **Open the check page.** Double-click the desktop icon **« Vérifier les appareils »**. The page
   **« Test du poste d'expédition »** opens. Scroll to card **« 6. Lien de Catherine (à distance) »**.
   - *You should see:* badge **ok** and « Vérifié depuis Internet : il répond. »
     Then the link works from the internet. The problem is on Catherine's side: go to step 8.
   - *You see:* badge **problème** and « Coupé depuis HH:MM:SS (vu depuis Internet : ...) ». Go to
     step 4.
   - *You see no « Vérifié » line at all:* the station started less than a minute ago, or the check
     cannot tell (Cloudflare challenge). Wait one minute, press **F5**, read again.
   - *You see « Serveur injoignable. Est-il démarré ? »:* the station itself is down. Double-click
     the desktop icon **« Redémarrer le poste »**, answer **OK**, wait for « Le poste d'expédition a
     redémarré. », then come back to this step.

4. **Read the last line of card 6 (the fix line) and do what it says** (table in
   [section 3.3](#33-card-6-fix-lines-exact-text-and-what-it-means)). If a spare link is shown, press
   **« Copier le lien de secours »** and send it to Catherine by private WhatsApp message now, so she
   can work while you fix the main link. It may not work either (it is not checked from outside).

5. **If the fix line says `Start-Service Cloudflared`:** open PowerShell as administrator (Start
   menu, type `PowerShell`, right-click **Windows PowerShell**, **Run as administrator**) and type:

   ```powershell
   Start-Service Cloudflared
   sc query Cloudflared        # STATE should say RUNNING
   ```

   If it was already running but the link is still down, `Restart-Service Cloudflared` is the
   standard Windows way to restart it (not used on 2026-10-16; the tunnel was new that day).

6. **If the fix line says the service is running:** check the station's door on port 8001 in the same
   PowerShell:

   ```powershell
   Test-NetConnection 127.0.0.1 -Port 8001     # TcpTestSucceeded should be True
   ```

   - *False:* the station did not open her port. Double-click **« Redémarrer le poste »**, **OK**.
     (The station already retries port 8001 by itself every 5 s to 5 min; look for
     `porte distante :` lines in today's log, see [it-runbook.md](it-runbook.md).)
   - *True:* the PC side is fine. Check the tunnel in the Cloudflare dashboard (Zero Trust, Networks,
     Tunnels): `poste-lumecav` should be **HEALTHY**. If it is down there with the service running,
     the cause is the internet or Cloudflare; wait, and use the spare link.

7. **If you are on the spare (Tailscale) and it is dead too:** this is the exact 2026-10-16 morning
   fix. In the administrator PowerShell:

   ```powershell
   & "C:\Program Files\Tailscale\tailscale.exe" status          # should show the machine online
   Restart-Service Tailscale
   Start-Sleep 30
   & "C:\Program Files\Tailscale\tailscale.exe" funnel status   # should show https://<laptop>.<tailnet>.ts.net -> 127.0.0.1:8001
   ```

   - `status` says "Logged out" or "NeedsLogin": run `& "C:\Program Files\Tailscale\tailscale.exe" up`
     and sign in with the Tailscale account the PC uses (`production.cbdoo@...`).
   - `funnel status` shows nothing: run `& "C:\Program Files\Tailscale\tailscale.exe" funnel --bg 8001`.
     If it prints a `login.tailscale.com/...` link and waits, open it signed in as that account and
     approve Funnel/HTTPS.
   - Still nothing after a few minutes: in the Tailscale admin console (login.tailscale.com) check
     that machine `logistique` shows a **Funnel** badge and that **MagicDNS** and **HTTPS
     Certificates** are on (advice from the 2026-10-16 session).
   - Public DNS may cache the "does not exist" answer for a few minutes: on a test PC run
     `ipconfig /flushdns` and open the link in a **new** tab; on a phone, toggle airplane mode.

8. **Confirm from outside, then tell Catherine.**
   - On a phone with Wi-Fi off (4G), open the link copied from card 6 (**« Copier le lien »**). You
     should see her check page; without the `?k=...` part you should see `Lien invalide ou expire`
     (that is normal).
   - Back on card 6 (press **F5**), wait for « Vérifié depuis Internet : il répond. »
   - If the address did not change, Catherine only reloads her bookmark. If she is on an old link
     (for example the Tailscale one from before 2026-10-16), send her the link from **« Copier le
     lien »** by **private** message (the button reads « Copié » for two seconds when the link is in the
     clipboard; paste it, never retype it). She opens it once; the cookie then keeps her signed in for a year.
   - If Catherine says « Lien invalide ou expire » with the right address: her key was rotated or her
     link was cut while copying. Send the full link again with the copy button, never retyped.

9. **Write it down.** Note the time it broke and came back (the log has both lines:
   `lien de Catherine : COUPE depuis ...` and `lien de Catherine : OK`).

### Decision tree

```mermaid
flowchart TD
  A["Catherine cannot open her page"] --> B{"PC on, awake,<br/>logged on, internet?"}
  B -- no --> B1["Power, log on, fix Wi-Fi/Livebox,<br/>wait 1 min"] --> C
  B -- yes --> C{"Card 6 badge"}
  C -- "ok, Vérifié depuis Internet" --> D["Link works: resend her the link<br/>from Copier le lien"]
  C -- "Serveur injoignable" --> E["Redémarrer le poste, OK"] --> C
  C -- "problème, Coupé depuis" --> F{"Fix line"}
  F -- "Start-Service Cloudflared" --> G["Admin PowerShell:<br/>Start-Service Cloudflared"] --> H
  F -- "service tourne" --> I{"Test-NetConnection<br/>127.0.0.1 -Port 8001"}
  I -- False --> E
  I -- True --> J["Cloudflare dashboard:<br/>poste-lumecav HEALTHY?<br/>else internet or Cloudflare: send spare link"] --> H
  F -- "un autre poste" --> K["Find and stop the other<br/>cloudflared connector"] --> H
  F -- "plus installé" --> L["Reinstall connector,<br/>section 8 step 5"] --> H
  H["Phone on 4G + card 6 Vérifié"] --> M["Tell Catherine"]
```

---

## 5. What Saad did on 2026-10-16

Reconstructed from the session log of 2026-10-16, `feedback/TRACKER.md` row T47 and its log lines, and
commits 1023f95 and 178a45b. Times France time.

**Late morning: getting the Tailscale link back (about 20 minutes)**

1. The tablet footer in Lukas's photo of 16 Oct said « Catherine ne contrôle plus depuis 19 h 40 ».
   That is a **duration**, not a clock time: her page had asked nothing for 19 hours 40 minutes
   (`web/poste.html` `veille()` prints `depuis` minutes as « N h MM »; `poste.py` `_veille()`). The
   session and TRACKER T47 read it as "since 19:40"; with the photo taken late morning of 16 Oct, her
   last request was on the afternoon of 15 Oct (exact time unverified: the photo's time is not
   recorded). Her link died at some point between then and her next working morning.
2. 16 Oct, about 12:10: Michal relayed Catherine's screenshot "This site can't be reached".
3. Through AnyDesk on the bench PC, Saad opened `http://localhost:8000/lien` (it printed her Funnel
   link: the station believed the Funnel was on) and checked `tailscale status` (Running, online,
   signed in as `production.cbdoo@...`, "Funnel on"). The link opened fine **on the laptop**.
4. From outside, the Funnel's public name did not exist in DNS (checked against Google's and
   Cloudflare's resolvers and the `ts.net` authoritative servers). His own PC and his phone on mobile
   data could not open it either.
5. `tailscale funnel --bg 8001` again: "Funnel started and running in the background", but the name
   stayed missing.
6. `Restart-Service Tailscale` in an administrator PowerShell: the public name came back within about
   a minute. One of the three Funnel relays answered at once (page with the key, 403 without), the
   others caught up later. About 12:30 France time the link was back (10:27 UTC in the session log;
   `feedback/TRACKER.md` T47 writes "~12:30" and labels it Algeria time). Catherine's link (same
   address, same key) needed no change.
7. Root cause: Tailscale's servers dropped the public name; the laptop kept believing Funnel was on.
   Trigger (reboot, sleep or internet drop overnight) unproven. The health line's Tailscale field only
   read `BackendState` and `Self.Online` and stayed green all night (TRACKER T47).

**Early afternoon: a permanent link through Cloudflare (from Saad's PC, plus AnyDesk)**

8. Chose `lume33.cloud` (the Lumecav CRM's domain, DNS at Hostinger, no e-mail on it, DNSSEC off) so
   that no shop or mail domain had to move. `cbdoo.fr` was ruled out: live shop and its e-mail.
9. Cloudflare dashboard: added the domain (Free plan), let it import the DNS records, set the CRM
   records `lume33.cloud` and `www` to grey ("DNS only"), copied Cloudflare's two nameservers.
10. Hostinger: Domains, `lume33.cloud`, DNS / Nameservers, Change nameservers, pasted Cloudflare's.
    About 50 minutes later Cloudflare showed the domain connected. The CRM kept working through the
    move (checked from outside: page 200, API 401 without login).
11. Cloudflare: Zero Trust, Networks, Tunnels, **Create a tunnel**, **Cloudflared**, name
    `poste-lumecav`, environment **Windows**; copied the `cloudflared.exe service install <token>`
    command.
12. On the bench PC (AnyDesk, administrator PowerShell): installed cloudflared (the session gave two ways:
    `winget install --id Cloudflare.cloudflared -e`, or the `cloudflared-windows-amd64.msi` linked on the
    Cloudflare page; which one was used: unverified), then in a **new** administrator PowerShell, pasted
    the `service install` command (copied from Saad's PC through AnyDesk's shared clipboard). The tunnel
    turned **HEALTHY**.
13. Added the route: subdomain `controle`, domain `lume33.cloud`, path empty, type `HTTP`, URL
    `http://127.0.0.1:8001` (first typed as `localhost:8001`, corrected).
14. Tested from outside (about 13:40): see the table in [section 2.4](#24-the-public-address-cloudflare-named-tunnel-main-since-2026-10-16).
    Catherine's new link: `https://controle.lume33.cloud/controle?k=<same key as before>`.
15. Saad warned that a screenshot showed the full tunnel token: if it ever leaves the chat, use
    **Refresh token** in the tunnel settings and reinstall with the new one ([section 7.7](#77-rotate-the-cloudflare-tunnel-token)).

**Afternoon: the station learns the new link and watches it**

16. Code change 1023f95 (`/lien` and card 6 give the Cloudflare link first and the Funnel as spare; the
    outside check of [section 3](#3-the-link-watchdog-added-2026-10-16); bench band). Independent review
    approved; 637 Python tests, all page suites and the exe smoke test passed (session log).
17. Setup `2026.10.16.1312 lien-cloudflare` built from a clean tree at 1023f95; 178a45b logged it in
    `software/setups/versions.txt`; branch pushed.
18. About 15:32: the Setup was installed on the bench PC. Seen from outside through Catherine's link:
    `setup` 2026.10.16.1312, new `pid` (TRACKER log). Card 6 then showed the Cloudflare link, the
    Tailscale spare with its own copy button, and « Vérifié depuis Internet : il répond. »

Whether Catherine has switched her bookmark to the Cloudflare link: unverified (TRACKER T47 says
"Send it to Catherine").

---

## Procedure B: Jay's SAV link

Jay's page `/sav` is one box: he types the last order number he checked, and « Étiquettes du jour »
then tells the team which orders are not checked yet (commit 7ba0645). It informs, it never blocks.

1. On the bench PC: **« Vérifier les appareils »**, card 6, button **« Copier le lien de Jay »**. The
   button reads « Copié » for two seconds: the link is now in the clipboard (`software/web/devices.html`).
   Paste it into a private message to Jay only. Since Setup 2026.10.16.1312 this link uses
   `controle.lume33.cloud` (`api.lien()` builds `url_sav` on the same host as Catherine's link). If card 6
   has no « Copier le lien de Jay » button, the keys were not loaded (they are read, or drawn when
   missing, when port 8001 opens: `run_station.porte_distante()`): restart the station once with
   « Redémarrer le poste », then look again.
   - **What Jay should see:** a page titled « CBDOO · VÉRIFICATION SAV » with one box « Numéro de
     commande » and a button « Valider » (`software/web/sav.html`). He bookmarks it; a cookie keeps him in
     for a year (`cbdoo_cle_sav`).
   - If his page says « ce lien n'est plus valable : demandez le nouveau lien à Saad », his key was
     rotated or the link was cut while copying: send the link again with the button (Saad means the
     current IT contact).
2. If his link stops working, it fails for the same reasons as Catherine's (same tunnel, same port
   8001): follow [Procedure A](#procedure-a-catherines-link-stopped-working) steps 1 to 7. The outside
   check only tests Catherine's key, not Jay's.
3. Spare for Jay: the Funnel host with `/sav?k=<his key>` (`software/cbdoo/distant.py` lines 26-28).
   Card 6 has no copy button for it; build it from the « Copier le lien de secours » link by replacing
   `/controle?k=<her key>` with `/sav?k=<his key>`. Prefer asking IT to do this.
4. His key file is `cle_sav.txt`; rotating it is [section 7.3](#73-rotate-jays-key).

---

## 7. Give, revoke and rotate access

All key changes below must be done **in the Windows account that runs the station** (the account
logged on at the bench; `%LOCALAPPDATA%` is per account). An administrator PowerShell started from that
same session is fine; another Windows account sees a different `%LOCALAPPDATA%`.

### 7.1 Give Catherine (or a new checker) the link

1. **« Vérifier les appareils »**, card 6, **« Copier le lien »**.
2. Paste it into a private message to that person only. Never in a group, a document, an e-mail
   thread with others, a screenshot, or a ticket.
3. They open it once and bookmark it.

The station has **one** check key. Every person given this link is "Catherine" to the station: their
answers are indistinguishable, and rotating the key cuts all of them at once. Separate keys per person
need a code change in `software/cbdoo/distant.py` and `software/run_station.py` (see
[development.md](development.md)).

### 7.2 Rotate Catherine's key (the link leaked, someone left, or as routine)

This is the designed procedure (`distant.cle()` docstring; HANDOFF 09-20 lines 78-79 and 153-156).
The old link stops working immediately for everyone who has it, on both the Cloudflare and the Tailscale
address.

1. Do it when Catherine is not checking, or warn her.
2. On the bench PC, in PowerShell (same Windows account as the station):

   ```powershell
   Remove-Item "$env:LOCALAPPDATA\CBDOO Station\cle_distante.txt"
   ```

3. Restart the station: desktop icon **« Redémarrer le poste »**, **OK**, wait for « Le poste
   d'expédition a redémarré. » (the key is read when the server starts, in
   `run_station.porte_distante()`; a new one is drawn when the file is missing).
4. **« Vérifier les appareils »**, card 6: the link now ends with a new key. Press **« Copier le lien »**
   and send it to Catherine privately.
5. Check from a phone on 4G: the old link answers `Lien invalide ou expire`, the new one opens her page.
6. Card 6 should show « Vérifié depuis Internet : il répond. » within a minute or two (the outside
   check reads the new key from memory, `api._lire_lien()`).

Note: the old key also survives in places outside the PC (TRACKER/WhatsApp history, `software/History/`
copies in the handover package). After a rotation those copies are harmless.

### 7.3 Rotate Jay's key

Same as 7.2 with `cle_sav.txt`, then send him the new link with **« Copier le lien de Jay »**.
Catherine is not affected (separate key, separate cookie).

### 7.4 Revoke someone without giving a new link

Rotate the key (7.2 or 7.3) and do not send the new link to that person. Send it to the people who
should keep access.

### 7.5 Close the outside door entirely

Use one or more of these, depending on how long:

| Action | Effect | How to undo |
|---|---|---|
| Stop the tunnel service: `Stop-Service Cloudflared` (admin PowerShell) | main link dead (Cloudflare shows an error page); card 6 turns red with `STOPPED`. It restarts with Windows unless you also set it to Manual (`Set-Service Cloudflared -StartupType Manual`, standard Windows command) | `Start-Service Cloudflared` |
| Turn the Funnel off | spare link dead | `tailscale funnel --bg 8001`. The exact "off" command depends on the Tailscale version: see `tailscale funnel --help` (unverified here) |
| Turn port 8001 off: user environment variable `CBDOO_PORT_DISTANT=0` for the station's Windows account, then log off and on (the watchdog started at log-on passes its environment to the server it starts, `run_station.Veille.demarrer()`). This is the only deliberate exception to [configuration.md rule 7](configuration.md#0-rules-that-bite-read-first); never set any other `CBDOO_*` variable there | both links answer nothing. With port 8001 off the keys are never loaded (`porte_distante()` returns first), so card 6 shows « Aucune adresse publique sur ce portable ... » and the outside check stays "cannot tell" (no band on the bench) | remove the variable, log off and on |
| Delete the tunnel or its route in the Cloudflare dashboard | main link gone for good | recreate ([section 8](#8-rebuilding-the-cloudflare-tunnel-from-scratch)) |

### 7.6 Give a person access to the remote-access accounts

The station itself has no user accounts. People who must be able to fix remote access need:

- the **Cloudflare** account that holds zone `lume33.cloud` and tunnel `poste-lumecav` (today
  `Contactexoboost@...`): either its login, or (better) be added as a member of that Cloudflare
  account. The exact Cloudflare menu for members is not in the sources: unverified.
- the **Tailscale** account `production.cbdoo@...` (or an invitation to that tailnet: unverified).
- **AnyDesk** access to the bench PC ([section 9](#9-admin-access-to-the-bench-pc-anydesk)).
- a **Windows administrator** login on the bench PC (for `Start-Service`, `Restart-Service`, installers).

Remove these the same way when someone leaves, and change any shared password they knew.

### 7.7 Rotate the Cloudflare tunnel token

Do this if the token (the long string in the `cloudflared.exe service install ...` command, or a
screenshot of it) has been seen by anyone who should not have it. Steps from the 2026-10-16 session:

1. Cloudflare dashboard, Zero Trust, Networks, Tunnels, `poste-lumecav`, its settings: **Refresh
   token**.
2. On the bench PC, administrator PowerShell: install the service again with the new command shown by
   Cloudflare (`cloudflared.exe service install <new token>`; with the full path
   `& "C:\Program Files (x86)\cloudflared\cloudflared.exe" service install <new token>` if
   `cloudflared.exe` is "not recognized"). Whether the old service must first be removed with
   `cloudflared.exe service uninstall`: unverified.
3. The tunnel must show **HEALTHY** again, and card 6 « Vérifié depuis Internet : il répond. »

Catherine's link does not change (same hostname, same key).

---

## 8. Rebuilding the Cloudflare tunnel from scratch

For a new bench PC, a reinstalled Windows, or a lost Cloudflare account. This is the 2026-10-16
procedure ([section 5](#5-what-saad-did-on-2026-10-16), steps 8 to 14) in order.

**From any PC (Cloudflare and Hostinger dashboards):**

1. If `lume33.cloud` is still active in the Cloudflare account, skip to step 4. Otherwise: Cloudflare
   dashboard, **Add a domain**, `lume33.cloud`, Free plan, let it scan the DNS records.
2. Check the imported records: `lume33.cloud` and `www` must point at the Lumecav CRM server (as in
   Hostinger's DNS page). Set both to **grey ("DNS only")**. Add by hand any record Hostinger has that
   Cloudflare missed.
3. Hostinger: Domains, `lume33.cloud`, DNS / Nameservers, **Change nameservers**, custom, paste the two
   Cloudflare nameservers, save. Wait for Cloudflare's "active" e-mail (usually under an hour).
4. Cloudflare: Zero Trust (newer screens: Networking), Networks, Tunnels, **Create a tunnel**,
   **Cloudflared**, name `poste-lumecav` (or open the existing one), environment **Windows**. Copy the
   `cloudflared.exe service install ...` command. Keep it private. (Zero Trust may ask for a payment
   card even on the free plan; noted in the 2026-10-16 session.)

**On the bench PC (on site or AnyDesk, administrator PowerShell):**

5. `winget install --id Cloudflare.cloudflared -e` (or download the `cloudflared-windows-amd64.msi`
   offered on the same Cloudflare page and run it).
6. Close that window, open a **new** administrator PowerShell, paste the `service install` command and
   press Enter. If "not recognized": `& "C:\Program Files (x86)\cloudflared\cloudflared.exe" service install <token>`.
7. In Cloudflare the connector shows connected and the tunnel **HEALTHY** within about 30 seconds.

**Back in Cloudflare:**

8. Tunnel `poste-lumecav`, tab **Published application routes** (or **Public Hostname**), **Add a
   published application route**: subdomain `controle`, domain `lume33.cloud`, path empty, service type
   `HTTP`, URL `http://127.0.0.1:8001`. Save.

**Check:**

9. Phone on 4G: `https://controle.lume33.cloud/controle?k=<her key>` opens her page; without `?k=` it
   shows `Lien invalide ou expire`; `https://controle.lume33.cloud/poste/etat` is refused.
10. Card 6 « Vérifié depuis Internet : il répond. » within a minute.

If you must use a **different hostname**, set `"lien_public": "<new host>"` in the live
`label_button` config used for builds and ship a new Setup (or edit the installed
`C:\Program Files\CBDOO Station\label_button\config.json` and restart, knowing the next Setup
overwrites it). Otherwise `/lien`, card 6 and the outside check keep using `controle.lume33.cloud`.

**Emergency only (no account, link changes at every restart):** a Cloudflare "quick tunnel":
`cloudflared tunnel --url http://127.0.0.1:8001` in a PowerShell window prints a random
`https://...trycloudflare.com` address; Catherine's link is that address plus `/controle?k=<her key>`.
It dies when the window closes. Proposed as plan B on 2026-10-16, not used.

---

## 9. Admin access to the bench PC (AnyDesk)

- Saad administered the bench PC remotely with **AnyDesk**: installs of Setups, PowerShell commands,
  copying files (AnyDesk shares the clipboard, used on 2026-10-16 to paste the tunnel command).
- Access depended on a **paid AnyDesk account Saad logs into**. On 2026-10-12 access broke when he was
  logged out of that account; Lukas re-granted it on site (TRACKER T21; `feedback/messages.log`
  2026-10-12 14:57).
- Who owns that AnyDesk account and its licence: unverified. The stability report recommends AnyDesk on
  a **CBDOO-owned account**, with Michal as second line (`feedback/whatsapp_2026-10-09_to_10-12/REPORT.md`
  section 1, "Long-term fix", and section 3 item 3).
- To give someone access: someone on site (Lukas) accepts or grants access in AnyDesk on the bench PC.
  The AnyDesk address of the PC and any unattended-access password are not in the repo and must never be
  written in it.
- To remove someone: remove their access in AnyDesk on the bench PC and change the unattended-access
  password if one is set (standard AnyDesk settings; exact menus unverified).

---

## 10. Accounts and owners

Names and holders only. Passwords, tokens and keys are never in the repo. Credentials that exist as
files are in the offline handover package `_HANDOVER` (the `_SECRETS/CBDOO-LUMECAV-SECRETS.zip` package,
"ask Saad / your manager for it", `_HANDOVER/CBDOO-LUMECAV/README.md`). The Cloudflare, Tailscale and
AnyDesk logins are **not** files: get them from Saad before his access ends.

| Service | Used for | Account / holder (per sources) | Source |
|---|---|---|---|
| Cloudflare (Free plan, Zero Trust) | DNS of `lume33.cloud`, tunnel `poste-lumecav`, Catherine's main link | account signed in as `Contactexoboost@...` (by its name an Exoboost address, not a CBDOO one). Password holder: ask Saad | `feedback/TRACKER.md` T47 |
| Hostinger | registrar of `lume33.cloud` (nameservers now point at Cloudflare); also hosts the Lumecav CRM server | "ask Saad" | `_HANDOVER/CBDOO-LUMECAV/README.md` accounts table |
| Tailscale | Funnel spare link; machine `logistique` | signed in as `production.cbdoo@...`; tailnet owner "ask Saad" | TRACKER T47; README accounts table |
| AnyDesk | remote admin of the bench PC | paid account Saad logs into; owner unverified | TRACKER T21; README accounts table |
| Windows on the bench PC | runs the station; holds `%LOCALAPPDATA%\CBDOO Station` (keys, database) | the local Windows account used at the bench: unverified | `run_station.py` `main()` |
| Livebox (warehouse router) | LAN; the tablet's address | CBDOO/LUMECAV; admin password on site | `cbdoo-pipeline` handover section 9 |
| GitHub `france-cbdoo` | the code (`cbdoo-pipeline`, `cbdoo-station`) | the company organisation | org |

Lukas (LUMECAV) is the decision maker on site and the person who grants AnyDesk access
(`_HANDOVER/CBDOO-LUMECAV/README.md`; TRACKER T21). Michal is the CBDOO manager who asked for this
documentation.

---

## 11. Security rules and invariants

For people:

- **A link with `?k=` is a password.** Never post it in a group, a document, an e-mail with others, a
  ticket or a screenshot. **Never take a screenshot of card 6** (on 2026-09-20 a screenshot burned a key:
  HANDOFF 09-20 lines 151-156). Use the copy buttons, never retype a key.
- Do not paste the output of `http://localhost:8000/lien` anywhere: it contains both keys.
- The tunnel token (`service install eyJ...`) is a secret too.
- The bench PC must stay on and awake while Catherine works (she is about 6 hours ahead of France:
  `docs/2026-10-06_station_blockers.md` item 12). Nothing in the software keeps Windows awake (no
  `SetThreadExecutionState` or `powercfg` anywhere under `software/`).

For developers and agents (do not break these):

- Port 8001 binds `127.0.0.1` only (`run_station.porte_distante()`); never bind it to `0.0.0.0` and
  never publish port 8000 through a tunnel. The tunnel must point at `http://127.0.0.1:8001`.
- `distant.Porte` swallows the ASGI lifespan, so the app is started once by the port-8000 server only;
  starting it twice would double the journal thread and every parcel sent to Google
  (HANDOFF 09-20 lines 116-122).
- Every new route that `web/controle.html` calls must also be allowed by `distant.pour_controle()`, or
  it answers 403 in the Philippines; a test guards this (commit 03fc944).
- Keys live beside the database, never in `Program Files` (`distant.fichier_cle()`).
- Logs mask `?k=<key>` as `?k=***` (`software/cbdoo/logs.py` `masquer()`); the outside check sends the
  key in a cookie, never in a URL.
- The outside check must keep proving "this process answered" (`pid` match), not just "something
  answered 200".
- Cloudflare needs a non-default User-Agent for the probe (`LIEN_UA`).

Known exposure (not fixed): every port-8000 route, `/lien` included, is open to anyone on the warehouse
LAN without a password (`cbdoo-station` handover section 10). Keep the Wi-Fi password private and the
Windows network profile "Private".

---

## 12. Where this lives in the code

Paths are relative to the repo root (`cbdoo-pipeline` or `cbdoo-station`; both have `software/`).

| File | What to read |
|---|---|
| `software/cbdoo/distant.py` | the door: `COOKIE`, `COOKIE_SAV`, `PARAM`, `fichier_cle()`, `cle()`, `pour_controle()`, `pour_sav()`, `adresse_funnel()`, `hote_funnel()`, `Porte` |
| `software/run_station.py` | `porte_distante()` (second server on 127.0.0.1:8001, keys loaded into `api.state`), `garder_ouverte()` (8001 retry loop) |
| `software/cbdoo/api.py` | `lien()` (`GET /lien`), `LIEN_PUBLIC`, `_hote_public()`, `_lire_lien()`, `_service_cloudflared()`, `_veiller_lien()`, `_veiller_tailscale()`, `_ligne_sante()` (health line), `version()` (`GET /version`), `controle_etat()` |
| `software/cbdoo/poste.py` | `Poste.lien` (set by the watchdog), `controle_vu()`, `_veille()`, `VEILLE_S` |
| `software/cbdoo/logs.py` | `masquer()`, `SONDES`, `SansSondes` |
| `software/web/devices.html` | card 6 (lines 105-112, 353-398) |
| `software/web/poste.html` | `veille()`, `ligneCatherine()` (lines 418-432) |
| `software/web/controle.html`, `software/web/sav.html` | Catherine's and Jay's pages |
| `software/tests/test_distant.py`, `test_lien_catherine.py`, `test_sante_tailscale.py`, `test_controle.py`, `test_controle_page.js` | tests of all the above |
| `software/HANDOFF_2026-09-20_controle_distant.md` | the original design (French), Tailscale setup |

---

## 13. Known gaps and unverified points

- **Which repo copy has this code (state on the evening of 2026-10-16, read with `git ls-remote`).**
  `france-cbdoo/cbdoo-pipeline` `setup3/integration` is at 178a45b and `france-cbdoo/cbdoo-station`
  `main` at d3f78e2 (the 15:31 UTC sync of 178a45b): both contain 1023f95, the code the bench runs.
  `cbdoo-pipeline` `main` (4191eb6 = 94a4bc9 of 8 Oct plus a HANDOVER.md commit) and Saad's personal
  `SaadLab06/cbdoo-station` (ce6a035) do not: in them `/lien` still gives the Tailscale link and there is
  no outside check (`git grep LIEN_PUBLIC` finds nothing). After cloning `cbdoo-pipeline`, check out
  `setup3/integration`.
- Jay's link through Cloudflare (`/sav` on `controle.lume33.cloud`) was not part of the outside tests of
  2026-10-16, and whether Jay received the new link: unverified.
- Whether Catherine uses the Cloudflare link now: unverified.
- Tailscale "Disable key expiry" on machine `logistique`: unverified.
- The Cloudflare account is an Exoboost address, not a CBDOO one: plan a transfer.
- The Tailscale "off" command, `cloudflared service uninstall`, Cloudflare membership and AnyDesk menus
  are not documented in the sources: check the vendors' current documentation.
- No automatic restart of Tailscale or Cloudflared on a dead link: the watchdog reports, it does not
  repair (by design in 1023f95; an automatic Tailscale restart was proposed on 2026-10-16 but not built).
