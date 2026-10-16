# Station hardware: every device at the packing bench, and how it connects

This page describes the physical side of the CBDOO "Poste d'expédition" (the packing bench at the
LUMECAV warehouse): the station laptop, the tablet(s), the scanners, the foot pedal, the two cameras,
the three printers, the network and the power. For each device it says how it is connected, how to
replace it, and what to check when it is not recognised.

- **If you only have one question, it is probably this one:** [How do I connect the tablet to the
  computer?](#3-the-tablets-how-to-connect-a-tablet-to-the-station) Short answer: **there is no cable.**
  The tablet is a screen that reaches the laptop over the warehouse Wi-Fi, by opening one web address.
- Day-to-day use of the bench (scanning, ticking, photos, labels): [operator-guide.md](operator-guide.md).
- Catherine's remote link (Cloudflare tunnel, Tailscale spare) and restoring it: [remote-access.md](remote-access.md).
- Restarts, updates, logs, backups: [it-runbook.md](it-runbook.md). Symptoms and fixes: [troubleshooting.md](troubleshooting.md).
- Config keys named below (`douchette_port`, `pedale_globale`, printer names): [configuration.md](configuration.md).
- How the pieces fit in software: [architecture.md](architecture.md). Index of all station docs: [README.md](README.md).

**Conventions.** Paths in `code` are relative to the repository root (both `cbdoo-pipeline` and
`cbdoo-station` have the same `software/` and `label_button/` folders and the station's `docs/*.md`).
Screen texts are quoted
exactly as they appear, in French, with an English gloss. "Unverified" means no file read for this page
proves it. Secret values (keys, passwords, full links with a key) are never written here: the page says
where they live instead. Things kept out of GitHub (credentials, installers, raw data, the feedback
tracker) are in the offline handover package `_HANDOVER`.

**Where the cited files are.**

- `software/`, `label_button/` and the station's Markdown notes (`docs/EXPEDITION_SETUP_GUIDE.md`,
  `docs/EXPEDITION_TABLE.md`, `docs/EXPEDITION_OPERATOR_GUIDE_FR.md`, `docs/CONTRAT_NOTE_COMMANDE.md`,
  `docs/2026-10-06_station_blockers.md`) are in both repos.
- The Word guides (`docs/*.docx`), the other `docs/*.md` (Top Room, gantry, suppliers), `pdf/`, `png/`
  and `scripts/` are only in `cbdoo-pipeline`.
- `feedback/` (the tracker `feedback/TRACKER.md`, the chat log `feedback/messages.log`, the photos
  `feedback/images/*.jpg`, the 9 to 12 Oct incident report) is gitignored in both repos. A copy is in the
  `cbdoo-pipeline` zip of `_HANDOVER`, but that zip was made on 13 Oct at about 11:00: it has no tracker
  row after T30, no message after 13 Oct 10:06 and no photo after `lukas_10-13_1005_*`. The 14 Oct photos
  cited below (`lukas_10-14_*`) and rows T31 to T47 were only on Saad's PC on 16 Oct
  ([README.md](README.md#other-documentation-in-the-repository)).
- `REPORT.md` on this page always means `feedback/whatsapp_2026-10-09_to_10-12/REPORT.md`, the incident
  report of 9 to 12 Oct 2026.
- "Session transcript" means Saad's Claude Code session logs. They are not in any repo and are cited
  only to say where a fact comes from.

**Which version this page describes.** It describes Setup `2026.10.16.1312 lien-cloudflare` (commit
1023f95 on `cbdoo-pipeline` branch `setup3/integration`, logged in `software/setups/versions.txt`),
installed on the bench laptop on 16 Oct 2026 at 15:32 (`feedback/TRACKER.md`, log of 2026-10-16). Both
org repositories carry it: `france-cbdoo/cbdoo-pipeline` branch `setup3/integration` (178a45b) and
`france-cbdoo/cbdoo-station` `main` (d3f78e2, the 16 Oct 15:31 UTC sync of 178a45b). Only Saad's
personal copy `SaadLab06/cbdoo-station` (ce6a035, pipeline commit 958c2d2) and `cbdoo-pipeline` `main`
predate commit 1023f95: they lack Catherine's link checked from the internet, the bench message « Le
lien de Catherine est coupé depuis HH:MM », and card 6 giving the Cloudflare link first. If your
`software/web/poste.html` has no function `ligneCatherine`, your copy predates 1023f95.

---

## 0. Quick answers

| Question | Answer | Details |
|---|---|---|
| How do I plug the tablet into the computer? | You don't. The tablet opens `http://<laptop IP>:8000/poste` over Wi-Fi. Today that is `http://192.168.1.12:8000/poste`. | [§3](#3-the-tablets-how-to-connect-a-tablet-to-the-station) |
| Where do the scanner and the pedal plug in? | Into the **laptop** (USB), never into the tablet. | [§4](#4-barcode-scanners), [§5](#5-foot-pedal) |
| The scanner beeps but nothing happens | It may have lost USB COM mode, or the bin is not in today's sheet. | [§4.4](#44-when-the-scanner-does-nothing) |
| The tablet says « hors ligne » (offline) | Laptop asleep/off, Wi-Fi down, or the laptop changed IP address. | [§3.5](#35-when-the-tablet-shows-nothing-or-says-hors-ligne) |
| The camera is black / « Caméra du poste débranchée » | Camera unplugged, used by another window, or USB port overloaded. | [§6.4](#64-when-a-camera-fails) |
| A label printer prints nothing | Printer off/out of paper, or its Windows queue is not named as the station expects. | [§7.5](#75-when-a-printer-prints-nothing) |
| What must be switched on first after a power cut? | Livebox, then laptop (log on), then the station, then tablets. | [§9](#9-power-and-power-on-order) |
| How do I check every device at once? | Desktop icon « Vérifier les appareils » (Check the devices). | [§11](#11-the-check-page-vérifier-les-appareils-card-by-card) |

---

## 1. The devices at a glance

| Device | Model (as recorded) | Connected to | How | Used by | Source |
|---|---|---|---|---|---|
| Station laptop ("the Lumecav laptop") | Windows laptop, French AZERTY keyboard; model unverified | Livebox | Wi-Fi (no Ethernet yet) | everything: runs `cbdoo-station.exe` | `feedback/TRACKER.md` T01; `software/HANDOFF_2026-09-15_bench_golive.md` §1 |
| Tablet(s) | Android tablet, 16:10 screen; model and count unverified | Livebox | Wi-Fi, web page in Fully Kiosk Browser | packer: ticks, « Valider la photo » | `software/TODO_2026-09-24_table_test.md` |
| Station barcode scanner | **Eyoyo EY-5500P** presentation scanner (round head on a stand, wired). `feedback/TRACKER.md` writes "EY-5500"; the "P" comes from Saad's 13 Oct session and is not checked against the device's own label (unverified) | laptop | USB cable, **USB COM mode** | bin QR scan | `feedback/TRACKER.md` T30, T42; `software/cbdoo/douchette.py`; photo `feedback/images/lukas_10-13_0949_3A8FA37DBC.jpg` |
| Earlier scanner (handheld gun) | **Inateck BCST-23**, wireless, 2.4G USB dongle | laptop | USB dongle, keyboard mode only (no COM mode) | the bench scanner on 8 Oct; probably the one the Eyoyo replaced on 13 Oct (unverified); where it is now: unverified | Saad's Claude Code project notes, entry of 2026-10-08, seen in the session transcripts of 13 and 16 Oct (not in any repo); Saad on 13 Oct: "the handheld scanner not possible" (`feedback/messages.log` 10:17) |
| Replacement scanner (ordered) | **NETUM C750**, wired 2D, has a COM mode | laptop | USB | ordered about 8 Oct; arrival unverified | session transcripts 2026-10-08 and 2026-10-13 |
| Foot pedal | **PCsensor FootSwitch** (device `FS2007U1SW_V5.7`) | laptop | USB, types the key **F13** | takes the photos | `software/HANDOFF_2026-09-15_bench_golive.md` §1 |
| Camera 1 (parcel) | **UGREEN 4K** USB webcam | laptop | USB | parcel photo (and doypack QR reading) | comments in `software/web/poste.html` and `software/web/devices.html` |
| Camera 2 (shipping label) | **UGREEN 4K** USB webcam (same model as camera 1) | laptop | USB, on a different port from camera 1 | photo of the carrier label | same |
| Doypack sticker printer | Zebra, Windows queue **"ZDesigner ETIQUETTE CBDOO"**; model unverified | laptop | Windows print queue (cable type unverified) | « Étiquettes du jour » step 3, bench « Imprimer l'étiquette » | `software/cbdoo/zpl.py` (`EQUIPE_IMPRIMANTE`) |
| Carrier label printer | Zebra, Windows queue **"ZDesigner EXPEDITION"** (no accent in Windows' printer list on 14 Oct, `feedback/images/lukas_10-14_0756_3ABDE1388E.jpg`; the code ignores accents); model unverified | laptop | Windows print queue | step 5, bench « Réimprimer l'étiquette transporteur » | `software/cbdoo/transporteur.py` |
| A4 planning printer | **HP LaserJet Pro MFP 4102fdn** (labelled « IMPRIMANTE LOGISTIQUE » on its front), Windows queue **"IMPRIMANTE LOGISTIQUE"**, the default printer (photos of 14 Oct, `feedback/images/lukas_10-14_0756_*.jpg`, `_0757_*.jpg`) | laptop | Windows print queue | step 4 « Imprimer le planning » | `software/cbdoo/planning.py` |
| Router | **Livebox** (admin page `192.168.1.1`) | internet | | LAN + internet | `feedback/whatsapp_2026-10-09_to_10-12/REPORT.md` |

The laptop also runs these background programs that the bench depends on: **Cloudflared** (Windows
service, Catherine's link), **Tailscale** (spare link), **AnyDesk** (remote admin), **Google Chrome** (the
station's windows; Microsoft Edge is used only if Chrome is not installed, and the variable
`CBDOO_BROWSER` can name another browser, `software/run_station.py` `BROWSERS`). See
[§8](#8-network-internet-and-remote-access).

---

## 2. Wiring and connection diagrams

### 2.1 What plugs into what (physical)

```mermaid
flowchart LR
  subgraph BENCH["Packing bench"]
    SCN["Eyoyo EY-5500P scanner<br/>(USB COM mode)"]
    PED["PCsensor foot pedal<br/>(sends F13)"]
    CAM1["Camera 1: parcel<br/>UGREEN 4K"]
    CAM2["Camera 2: shipping label<br/>UGREEN 4K"]
    ZEB["Zebra 'ZDesigner ETIQUETTE CBDOO'<br/>doypack stickers 74 x 58 mm"]
    EXP["Zebra 'ZDesigner EXPÉDITION'<br/>carrier labels, 98 mm roll"]
    TAB["Tablet(s), Android<br/>Fully Kiosk Browser"]
  end
  LAP["Station laptop (Windows)<br/>cbdoo-station.exe<br/>port 8000 (LAN), 8001 (local only)"]
  LOG["'Imprimante Logistique'<br/>A4 planning"]
  BOX["Livebox router<br/>Wi-Fi + internet"]
  PWR["Mains power"]

  SCN -- "USB cable" --> LAP
  PED -- "USB cable" --> LAP
  CAM1 -- "USB port A" --> LAP
  CAM2 -- "USB port B<br/>(not the same hub as camera 1)" --> LAP
  LAP -- "Windows print queue" --> ZEB
  LAP -- "Windows print queue" --> EXP
  LAP -- "Windows print queue" --> LOG
  LAP -. "Wi-Fi" .-> BOX
  TAB -. "Wi-Fi: http://192.168.1.12:8000/poste" .-> BOX
  PWR --- LAP
  PWR --- BOX
  PWR --- TAB
```

Rules that follow from this diagram:

1. **Every USB device goes into the laptop.** The tablet has no USB device at all (only its charger).
   Saad's install instructions of 2026-09-15: "Plug the scanner and the pedal into the laptop (not the
   tablet)" (session transcript 2026-09-15).
2. **The tablet never talks to a device.** It is a web page that shows what the laptop's station
   decides. The cameras must run on the laptop because a browser only allows a camera on a "secure
   context", which `http://localhost` is and `http://192.168.1.x` is not
   (`docs/EXPEDITION_SETUP_GUIDE.md` §1, `software/web/poste.html` header comment).
   **Invariant: one page, two addresses.** The laptop's « Poste d'expédition » window opens
   `http://localhost:8000/poste?appareils=1` (the `?appareils=1` part means "this window runs the scanner,
   the pedal and the cameras"; `software/run_station.py`, default page of `--app`). The tablet opens
   `http://<laptop IP>:8000/poste` **without** `?appareils=1`. Both draw the same state from the laptop,
   so a tick on the tablet shows on the laptop and a scan on the laptop shows on the tablet.
3. **The printers are Windows print queues on the laptop.** The station finds each one by a word in
   its queue name ([§7](#7-printers)). Whether each printer is on a USB cable or on the network is
   unverified; it does not matter to the software as long as the queue exists on the laptop.

### 2.2 Who talks to whom over the network

```mermaid
flowchart TB
  subgraph LAN["Warehouse LAN (Livebox, 192.168.1.x)"]
    LAP["Station laptop<br/>:8000 bench, tablet, labels (no password)<br/>:8001 remote pages (key required, 127.0.0.1 only)"]
    TAB1["Tablet 1<br/>/poste"]
    TAB2["Tablet 2 (optional)<br/>/poste"]
  end
  TAB1 -- "HTTP + WebSocket :8000" --> LAP
  TAB2 -- "HTTP + WebSocket :8000" --> LAP
  LAP -- "Google Sheets API (read/paste)" --> GS["Google Sheet<br/>'Préparation Commande'"]
  LAP -- "carrier labels plugin" --> WOO["cbdoo.fr (WooCommerce)"]
  LAP -- "parcel journal + photos" --> GAS["Apps Script web app<br/>+ Google Drive"]
  LAP -- "18:00 recap" --> SLK["Slack #expedition"]
  CF["Cloudflare tunnel<br/>service 'Cloudflared'"] -- "to 127.0.0.1:8001" --> LAP
  CAT["Catherine (Philippines)<br/>/controle"] -- "https" --> CF
  JAY["Jay<br/>/sav"] -- "https" --> CF
  TS["Tailscale Funnel<br/>(spare link)"] -. "to 127.0.0.1:8001" .-> LAP
  ADK["AnyDesk<br/>(remote admin)"] -.-> LAP
```

Sources: ports and keys `software/run_station.py` (`porte_distante`), `software/cbdoo/distant.py`,
`software/HANDOFF_2026-09-20_controle_distant.md`; Cloudflare tunnel `feedback/TRACKER.md` T47 and commit
1023f95; journal `software/HANDOFF_2026-09-15_bench_golive.md` §7; recap `software/cbdoo/recap.py`.

---

## 2b. Where things stand on the bench (design positions)

The bench was designed as one 2300 x 700 mm standing bench (worktop 900 mm above the floor) at the door
end of the room, worked **right to left**: 1 scan bin, 2 mailer, 3 photo, 4 label + seal, 5 done into
the carrier sack (`docs/EXPEDITION_TABLE.md` §2 and §4, `docs/CBDOO_Expedition_Table.docx`). Design
positions, as drawn (the as-built bench was not measured for these docs, so treat them as
**unverified on site**):

| Item | Design position | Note |
|---|---|---|
| Scanner on a gooseneck | right end of the bench, head about 1150 mm above the floor | hands-free: present the bin's QR, no trigger |
| Tablet on a stand/arm | near the scan end, screen about 1340 mm above the floor | tilted toward the packer |
| Photo mat | middle of the bench, 560 x 350 mm | the parcel lies open here for the photo |
| Camera boom | post standing on the bench, lens 650 mm above the worktop, pointing straight down | the docs of 2026-09-04 advised about 500 mm for the 85° UGREEN camera then considered (session transcript); real height unverified |
| LED bar | on the camera boom, 5000 K, diffused | specified; whether fitted is unverified |
| Label printer | left part of the bench | |
| Foot pedal | on the floor where the packer stands | |
| Trolley of bins | at the packer's right elbow, top shelf at bench height | |
| Carrier sack on castors | at the packer's left | |

The same five stations, the trolley at the right elbow and the sack at the left are repeated in section 7
« THE EXPEDITION TABLE » of `docs/CBDOO_Access_Fix.docx` (2026-08-28), which also gives the design timing:
29.4 s per parcel at the bench, 37.7 s all in. **Note for readers looking for Catherine's access:** despite
its name, `docs/CBDOO_Access_Fix.docx` is about walking access in the Top Room (the room planned for the
automated belts, gantry and cell table), not about Catherine's remote link. Her link is in [remote-access.md](remote-access.md).

---

## 3. The tablets: how to connect a tablet to the station

### 3.0 Short version (for a manager reading this on the bench)

There is **no cable** between the tablet and the laptop. "Connecting the tablet" means making the
tablet open one web address on the laptop, over the warehouse Wi-Fi:

1. Laptop on, logged on, « Poste d'expédition » window open (it shows « Scannez un bac »).
2. On the laptop, double-click « Vérifier les appareils »; card « 5. Adresse pour la tablette » shows the
   address, for example `http://192.168.1.12:8000/poste`.
3. Tablet on the same Wi-Fi as the laptop.
4. On the tablet, in **Fully Kiosk Browser** (unpin it first with the tablet PIN if it is pinned): Settings ›
   Web Content Settings › **Start URL** = that address. Save, then pin Fully again.
5. The tablet now shows « Scannez un bac » and the footer « Aujourd'hui : X / Y colis ». Scan a bin with the
   scanner on the laptop: the order appears on the tablet within about a second.

Details, reasons and fixes are in §3.1 to §3.6 below. The scanner, the pedal and the cameras are never
plugged into the tablet: they go into the laptop ([§2.1](#21-what-plugs-into-what-physical)).

### 3.1 What the tablet is

- An Android tablet in landscape, showing the bench page **`/poste`** in **Fully Kiosk Browser** (free
  version), full screen (`software/TODO_2026-09-24_table_test.md`, "Tablet").
- It has **no cable to the laptop and no devices**. It shows the open order, the products to tick, the
  photos, and the buttons the packer touches (« Valider la photo », « Ne part pas aujourd'hui », etc.).
- The page keeps itself in step with the laptop: a WebSocket that pings every 5 s, a fresh read when the
  tablet wakes, and a full refresh every 15 s as a backstop (`software/web/poste.html`, "staying in step").
  A connection with no word from the laptop for 12 s is replaced; a closed one is retried every 3 s.
- The tablet stores nothing: every tick and photo is held by the laptop. A Wi-Fi drop in the middle of a
  parcel loses at most the one tap made while it was down (`REPORT.md` §2, "Already handled"). The parcel
  is still open on the laptop when the tablet comes back.
- After a new station version (Setup) is installed, the tablet page **reloads itself once**, but only
  while it shows « Scannez un bac » with nothing open (since the 2026-10-12/13 Setups;
  `software/web/poste.html` `suivreVersion`). Before that, someone had to reload the tablet by hand.
- More than one tablet can show the bench at the same time. The code guards against two tablets acting
  on the same parcel ("Two tablets on one bench", `software/cbdoo/poste.py` `pour()`). How many tablets
  the warehouse uses: unverified (the question was asked in `feedback/whatsapp_2026-10-09_to_10-12/REPORT.md` §7).
- The laptop itself also shows the bench in its « Poste d'expédition » window. If the Wi-Fi or the
  tablet fails, **the team can pack on the laptop's own window**, which needs no network
  (`REPORT.md`, plan item 3, "LAN backup").

### 3.2 Before you start: what must already be true

1. The laptop is on, logged on to Windows, and **not asleep**.
2. The station is running: the desktop icon « Poste d'expédition » opens a window that shows
   « Scannez un bac » (Scan a bin).
3. The laptop and the tablet are on **the same Wi-Fi** (the warehouse Livebox; the incident report names
   the laptop's network `Livebox-29F0`, `REPORT.md` bug 1. Its password is not in any repo).
4. Windows treats the laptop's network as **Private**. The installer opens TCP port 8000 for private
   networks only (`software/cbdoo-station.iss`, `[Run]`: firewall rule `CBDOO Station`). On a network
   marked Public the tablet cannot reach the laptop. On 2026-09-15 the tablet did not load until Saad
   fixed "the Windows firewall / network profile" (`software/HANDOFF_2026-09-15_bench_golive.md` §1).

### 3.3 Find the address the tablet must open

The address is `http://<the laptop's IP address on the Wi-Fi>:8000/poste`. **Do not guess it; read it
from the laptop:**

1. On the laptop, double-click the desktop icon **« Vérifier les appareils »** (Check the devices).
2. A page titled « Test du poste d'expédition » opens. Find card **« 5. Adresse pour la tablette »**
   (Address for the tablet).
3. It reads « Sur la tablette, ouvrez : http://192.168.1.12:8000/poste » (On the tablet, open: ...).
   If it lists two addresses separated by « ou » (or), the laptop is on two networks (for example Wi-Fi
   and a cable): use the one that starts like the tablet's own Wi-Fi address (`192.168.1.`).
   **Never use an address that starts with `100.`**: that is the laptop's Tailscale address (the spare
   remote link), which a tablet on the Wi-Fi cannot use. The card lists every IPv4 address of the laptop
   except `127.x` and `169.254.x`, so a Tailscale address can appear there (`software/cbdoo/api.py`
   `net()`; `REPORT.md` bug 1, "Long-term fix").
4. Same list without the page: open `http://localhost:8000/net` in Chrome on the laptop. It answers
   `{"host": ..., "urls": [...]}`; add `/poste` to the right URL.

Since the router crash of 9 October 2026 the laptop's address is **`192.168.1.12`** (it was `.11`
before). It has no fixed reservation in the Livebox yet, so it can change again after a Livebox restart
(`feedback/TRACKER.md` T01, status "Still to do on site"). Fixing that is in [§8.3](#83-give-the-laptop-a-fixed-address-to-do-on-site).

### 3.4 Set up a tablet (new tablet, reset tablet, or new address)

Steps from Saad's instructions to Lukas (session transcript 2026-09-24) and the 9-12 Oct incident report
(`REPORT.md` bug 1).

1. **Connect the tablet to the warehouse Wi-Fi** (Android Settings > Wi-Fi). It must be the same network
   as the laptop.
2. **Install Fully Kiosk Browser** from the Play Store. The **free** version is enough. Do not turn on
   any option marked **PLUS** (the paid part): a PLUS option puts a watermark on the screen.
3. Open Fully Kiosk. Go to **Settings > Web Content Settings > Start URL** (written "Fully Settings › Web
   Content › Start URL" in `REPORT.md` §1 bug 1) and type the address from
   [§3.3](#33-find-the-address-the-tablet-must-open), for example `http://192.168.1.12:8000/poste`. Save.
   - On a tablet already set up, Fully is pinned and full screen: first unpin it with the tablet PIN
     (step 5 below), then open Fully's settings. How to open Fully's settings menu from its full-screen page
     is not written in any source: see Fully Kiosk's own help if the menu does not show.
   - **Important:** type it in the **Start URL setting**, not only in the address bar. An address typed
     only in the bar is lost when the tablet restarts, and Fully goes back to the old one
     (`feedback/TRACKER.md` log 2026-10-12 23:10).
   - Check the digits: on 2026-09-24 the tablet had `192.168.1.1` (the router) instead of
     `192.168.1.11`, and the page timed out (session transcript 2026-09-24).
4. In Fully's settings, turn on **Fullscreen mode**, **Keep screen on**, and **Start on boot** (so the
   tablet opens the bench by itself after a restart or a flat battery). If the free version offers
   "reload on page error" or "reload on network reconnect", turn them on too (whether the free version
   has them is unverified).
5. **Lock the tablet on Fully (optional, recommended):** Android Settings > Security > **App pinning**
   (in French: « Épingler l'application ») ON, with a PIN. Then open Fully, open the recent-apps view,
   tap Fully's icon and choose **Pin**. To change a setting later you must unpin with the PIN first.
   Who holds the tablet PIN: unverified (asked in `REPORT.md` §7).
6. Do not use "Add to home screen" in Chrome instead: Chrome only allows that on `https`, and the
   tablet uses plain `http` (`software/TODO_2026-09-24_table_test.md`).

**What you should see on the tablet:**

- A white band at the top: « Scannez un bac » (Scan a bin), with under it « Une commande ? Tapez son
  numéro sur le portable, puis Entrée : le poste dit son bac » (An order? Type its number on the laptop,
  then Enter: the station tells you its bin).
- A footer with « Aujourd'hui : X / Y colis › » (Today: X / Y parcels), « À garder : N », and one block
  per carrier, for example « Colissimo 9/25 » with « contrôlés 7 » under it.
- **No** red « hors ligne » (offline) in the footer.
- The layout fills the whole screen (it is a 1024 x 768 design stretched to the tablet's shape,
  `software/web/poste.html` `fit()`).

**Test it:** scan any bin of today's sheet with the scanner on the laptop. Within about a second the
tablet shows that order (bin code, « Commande ... », carrier, list of products).

### 3.5 When the tablet shows nothing or says hors ligne

| What you see on the tablet | Most likely cause | What to do |
|---|---|---|
| Fully's error page « Page Web non disponible » with `http://192.168.1.11:8000/poste` and `net::ERR_CONNECTION_REFUSED` | The laptop changed address (this is exactly what happened on 9 Oct 2026, `REPORT.md` bug 1) | Read the current address on card 5 ([§3.3](#33-find-the-address-the-tablet-must-open)) and put it in Fully's **Start URL** setting ([§3.4](#34-set-up-a-tablet-new-tablet-reset-tablet-or-new-address) step 3). Then get the address fixed in the Livebox ([§8.3](#83-give-the-laptop-a-fixed-address-to-do-on-site)). |
| An error page right after a power cut | The tablet started before the Livebox and the laptop, and Fully's error page does not retry by itself (`REPORT.md` §2, "Power-cut boot order") | Wait until the laptop shows « Scannez un bac », then reload the page in Fully or restart the tablet. |
| Red « hors ligne » in the footer | The tablet lost the laptop: laptop asleep or off, Wi-Fi down, station stopped | Check the laptop first: awake, Wi-Fi connected, « Poste d'expédition » window shows the bench. The tablet reconnects by itself a few seconds after the laptop answers: a closed connection is retried every 3 s, a silent one is replaced after 12 s (`software/web/poste.html`, `connecter`). |
| « Connexion… » (Connecting) that never goes away | The station answers the page but cannot build the bench (for example a broken config) | See [troubleshooting.md](troubleshooting.md); `docs/2026-10-06_station_blockers.md` #24. |
| The page loads on the laptop but never on the tablet | Windows firewall or network profile | Network profile must be Private; the firewall rule « CBDOO Station » (TCP 8000, private) must exist. Running the Setup again recreates the rule. See [it-runbook.md](it-runbook.md). |
| The tablet shows an old screen (missing buttons) | An old page kept from before an update | It reloads itself between parcels on recent Setups. Otherwise reload the page in Fully once. |

### 3.6 Replacing a tablet

1. Charge the new tablet and connect it to the warehouse Wi-Fi.
2. Do [§3.4](#34-set-up-a-tablet-new-tablet-reset-tablet-or-new-address) completely (Fully Kiosk, Start
   URL, fullscreen, keep screen on, start on boot, app pinning).
3. Test with a bin scan. Nothing has to change on the laptop: the station does not know or care which
   tablet is showing it.

---

## 4. Barcode scanners

### 4.1 What the scanner does

The packer holds the bin up to the scanner. The scanner reads the bin's QR code (a short code such as
`A12`: shelf letter plus number) and the station opens the order that the Google Sheet put in that bin.
The bins carry printed QR labels, made once from `pdf/CBDOO_Bin_Labels_A.pdf` and `_B.pdf` (in the
`cbdoo-pipeline` repo only; built by `scripts/bin_labels_pdf.py`, which takes the shelf letters,
`software/HANDOFF_2026-09-15_bench_golive.md` §5). The Word guide says: print on the
Zebra with the 9.8 x 15 cm labels, at **actual size** (« taille réelle », never "fit to page"), two bin
labels of 8.5 x 6.8 cm per printed label, cut on the grey lines, stick each over the same code already on
the bin (`docs/CBDOO_Expedition_Setup_Guide.docx` §1).

The scanner can also be used to type an **order number** (5 to 9 digits): the bench then says which bin
that order is in (`software/cbdoo/poste.py` `scan()` and `quel_bac()`).

On 13 Oct 2026 Lukas plugged in an Eyoyo presentation scanner that had been used elsewhere in the warehouse, in place of
the one on the bench (Saad: "just unplug the old and plug this one", `feedback/messages.log` 2026-10-13 09:49, photo
`feedback/images/lukas_10-13_0949_3A8FA37DBC.jpg` in the handover package). That Eyoyo is the unit that was put in USB
COM mode on 14 Oct. Which scanner it replaced is unverified.

### 4.2 The two modes: USB COM (wanted) and keyboard (fallback)

| | **USB COM mode** (the normal mode since 14 Oct 2026) | **Keyboard mode** (factory default) |
|---|---|---|
| What Windows sees | a serial port, "USB Serial Device (COMx)" under « Ports (COM & LPT) » in Device Manager | a keyboard |
| Who reads the codes | the station itself, `software/cbdoo/douchette.py`, at 9600 baud | whatever window is in front |
| Works with another window in front (WordPress, Excel) | **yes** | **no**: codes go into the window in front (a bin code once landed in WordPress, `software/cbdoo/douchette.py` docstring) |
| Typing a test into Notepad | types **nothing** | types the code |
| Shows on « Vérifier les appareils » card 2 | **no** (card 2 only sees keyboards); test on the bench instead | yes |

Why it matters: Lukas wanted to use the laptop while someone packs ("So we can't work on computer + one
worker in tablets", `feedback/messages.log` 2026-10-14 10:25). Only COM mode allows that for the scanner.

How the station finds the scanner in COM mode (`software/cbdoo/douchette.py`):

- With no setting, it takes **the PC's only USB serial port** and looks again **every 5 seconds**, so a
  scanner plugged in or switched later is found **without restarting** anything.
- If there are **several** USB serial ports, it cannot choose. Then set `"douchette_port": "COM5"` (the
  real port number) in the station's `config.json` (see [configuration.md](configuration.md)).
  `"douchette_port": ""` switches COM reading off. **Caution:** the installed `config.json`
  (`C:\Program Files\CBDOO Station\label_button\config.json`) is **replaced by every Setup** with the
  config built into it (`software/cbdoo-station.iss`, `[Files]`), so a hand edit on the laptop is lost at
  the next update unless it is also put in the build config.
- A code ends at CR or LF (any suffix), or after 0.2 s of silence if the scanner sends no suffix.
- In keyboard mode the bench window still works as before: it reads keystrokes ending with Enter, and it
  corrects a scanner set to a US layout on the French AZERTY laptop (which typed `Qà&` for `A01`,
  `software/HANDOFF_2026-09-15_bench_golive.md` §1 and §6; `software/web/poste.html` `clavier`).

**How to know which mode it is in right now:** on the laptop, open `http://localhost:8000/version` in
Chrome. The `"douchette"` field says one of (`software/cbdoo/douchette.py`, commit aacf456):

- `lue sur COM5 (mode USB COM) : marche même fenêtre du poste derrière` → COM mode, working (any window can be in front).
- `aucune douchette en mode USB COM : mode clavier, le poste ne lit les codes que si sa fenêtre est devant` → the scanner is in keyboard mode (or unplugged).
- `plusieurs ports USB série (COM3, COM5), réglez "douchette_port" dans config.json ...` → set the port.
- `COM5 indisponible (...)` → the port exists but is busy or vanished (unplugged, another program holds it).

The day's log (`%LOCALAPPDATA%\CBDOO Station\logs\station-YYYY-MM-DD.log`) says the same once, for
example `[cbdoo] douchette lue sur COM5 (mode COM)` or `[cbdoo] douchette : COM5 indisponible (...)`
(`software/cbdoo/douchette.py` `_boucle`). When the COM reader never started (`"douchette_port": ""` or
`false`, or the station run from source), `/version` says `arrêtée (config.json ou exécution hors
station)`.

### 4.3 Put the Eyoyo EY-5500P into USB COM mode (once)

This is the procedure that worked on 14 Oct 2026 (`feedback/TRACKER.md` T42 "CONFIRMED", log
2026-10-14 15:20; steps from the session transcript 2026-10-14):

1. Take the scanner's **paper manual** (the one that came in the box). Find the barcode labelled
   **« USB COM »** (Saad's notes say page 11; Lukas found the paper manual on 13 Oct, `feedback/messages.log`
   2026-10-13 12:52). Where the manual is kept now: unverified. Keep it next to the bench.
2. Scan that **« USB COM »** barcode with the scanner.
3. **Unplug the scanner's USB cable and plug it back in.** The manual says the new mode only takes
   effect after a restart of the scanner. Skipping this step is why the first attempt seemed to do nothing.
4. Check: open Notepad and scan a bin label. **Nothing should be typed.** In Windows Device Manager a new
   port appears under « Ports (COM & LPT) ». The manual says Windows 10 installs the driver by itself; if it
   shows as an unknown device instead, the driver did not install.
5. Real test: put another window (for example WordPress) in front of the bench window, then scan a bin.
   **The tablet must open that order anyway.** No restart of the station is needed.

**Do not use** the images `png/Eyoyo_EY5500_USB_COM.png` and `png/Eyoyo_EY5500_USB_COM_HD.png`. They are
not on the `main` branch of either repo; they exist in Saad's working copy and in the `cbdoo-pipeline`
branch `handover/uncommitted-2026-10-16` (the snapshot of his uncommitted files). Saad made that QR sheet
on 13 Oct from the USB COM code given in an online Eyoyo EY-5500 FAQ (`feedback/TRACKER.md` T30 and log
2026-10-13 11:30). On 14 Oct he wrote that it is **wrong**: the scanner reads it as plain text instead of
a setting (`feedback/TRACKER.md` T42). Use the paper manual for both the « USB COM » code and the
« Restore Defaults » code (which puts the scanner back to keyboard mode).

If you ever go back to **keyboard mode**, the scanner must also send an **Enter (CR) suffix** after each
code, and the bench window must be in front when scanning. Old setup notes ask for "presentation /
auto-sense mode" so it fires without a trigger (`docs/EXPEDITION_SETUP_GUIDE.md` §3). Card 2 of the
check page tests keyboard mode ([§11](#11-the-check-page-vérifier-les-appareils-card-by-card)).

### 4.4 When the scanner does nothing

Work down this list, stop at the first thing that is wrong:

1. **Is a parcel already open?** Scanning another bin while a parcel is open asks first: « Passer au bac X ? »
   (Move to bin X?) on the tablet. That is normal ([operator-guide.md](operator-guide.md)).
2. **Is the bin in today's sheet?** A bin the station does not know does **nothing at all**, by design.
   The station re-reads the Google Sheet (at most every 10 s) and tries again, then gives up silently
   (`software/cbdoo/poste.py` `scan()`, `_deja_emballee()`; known gap `docs/2026-10-06_station_blockers.md` #8).
   If the footer shows « Feuille : ... » (Sheet: ...), the station cannot read the sheet: see
   [troubleshooting.md](troubleshooting.md).
3. **Does the scanner beep and light?** If not: USB cable, try another USB port of the laptop.
4. **Which mode?** Open `http://localhost:8000/version` and read `"douchette"` ([§4.2](#42-the-two-modes-usb-com-wanted-and-keyboard-fallback)).
   - « mode clavier » (keyboard) → the scanner lost COM mode (a factory reset, or a different scanner):
     redo [§4.3](#43-put-the-eyoyo-ey-5500p-into-usb-com-mode-once). Until then, click once on the bench
     window so it is in front, and scanning works in keyboard mode.
   - « plusieurs ports USB série » → another USB serial device is plugged in; unplug it or set
     `douchette_port` ([configuration.md](configuration.md)).
   - « indisponible » → unplug and replug the scanner; wait 5 s.
5. **After a reboot or a replug** the scanner can come back on a different COM number. With one USB
   serial port the station follows it by itself; with a fixed `douchette_port` you must update it
   (session transcript 2026-10-16).
6. Still nothing: restart the station with the desktop icon « Redémarrer le poste » (Restart the station),
   never with Task Manager ([it-runbook.md](it-runbook.md)).

### 4.5 Replacing the scanner

1. Unplug the old scanner from the laptop, plug the new one into a laptop USB port.
2. If the new scanner has a COM mode (Eyoyo EY-5500P, NETUM C750): put it in COM mode from **its own**
   manual, then unplug/replug it ([§4.3](#43-put-the-eyoyo-ey-5500p-into-usb-com-mode-once)).
3. If it has no COM mode (the Inateck BCST-23 has none: its manuals only list the 2.4G dongle, USB cable and
   Bluetooth keyboard modes, session transcript 2026-10-08), it works in keyboard mode only: Enter suffix
   on, and the bench window must be in front.
4. Test: Notepad (COM mode: types nothing), then a real bin scan with another window in front.
5. Only one COM-mode scanner per laptop is supported by the automatic search (`software/cbdoo/douchette.py`
   `port_auto`; `REPORT.md` K09).

---

## 5. Foot pedal

### 5.1 What it does

The packer presses the pedal with the parcel open on the photo mat. **Press 1** takes the parcel photo
(camera 1). If a shipping-label camera is configured, **press 2** takes the label photo (camera 2)
(`software/web/poste.html` `photo()`, `photoEtiquette()`).

The pedal is a USB keyboard that types **F13**, a key no normal keyboard has, so nothing else on the PC
reacts to it (`docs/EXPEDITION_SETUP_GUIDE.md` §3).

Since the Setups of 13 Oct 2026 the station registers F13 as a **Windows hot key**: the pedal works
**whichever window is in front**, so the laptop can be used while someone packs
(`software/cbdoo/pedale_globale.py`, commit 98c850f). Shift/Ctrl/Alt + F13 also count, in case someone is
typing at the same moment. Conditions:

- The **« Poste d'expédition » window must be open** on the laptop (it can be behind other windows or
  minimised). If it is closed, the tablet says « Pédale : la fenêtre du poste est fermée sur le portable.
  Ouvrez « Poste d'expédition » » (Pedal: the station window is closed on the laptop. Open it)
  (`software/cbdoo/api.py` `_appui_pedale`).
- If another program already holds F13, the log says `pedale : F13 deja prise par un autre programme`
  and the pedal only works with the bench window in front (`software/cbdoo/pedale_globale.py`).
- Config `"pedale_globale": false` turns the hot key off ([configuration.md](configuration.md)).

On the laptop's bench window there is also a small **« Pédale (test) »** button at the top right that does
exactly what the pedal does (`software/web/poste.html`).

### 5.2 Program the pedal to send F13 (new pedal, or a pedal that sends the wrong key)

A new PCsensor pedal sends the letter **"b"** (seen on 2026-09-15, `software/HANDOFF_2026-09-15_bench_golive.md` §1).
Steps used on 2026-09-15 (session transcript 2026-09-15; download link from `docs/CBDOO_Expedition_Setup_Guide.docx` §8):

1. Download the PCsensor configuration tool from `https://pcsensor.com/download/` (the bench used
   **FootSwitch 7.4.4**). It runs without installing. Plug the pedal in first.
2. Click the green box under **Key1** (it shows the current key, for example "b").
3. On the **Keyboard** tab, leave Alt, Ctrl, Windows and Shift **unticked** on both sides.
4. Open the **"Special keys"** list and choose **F13**.
5. **Action Setting:** choose **Single trigger** (not "Continuous trigger", which repeats the key while the
   foot stays down and would take several photos). Keep **Single key**.
6. Click **Save to key**. The box under Key1 now shows **F13** and "Single trigger".
7. Test: double-click « Vérifier les appareils », press the pedal: card 3 must say « F13 reçu. La pédale
   est correctement mappée. » If it still shows "b", unplug and replug the pedal and test again.

### 5.3 When the pedal does nothing

| What happens | Cause | Fix |
|---|---|---|
| Tablet flashes « Scannez un bac d'abord » (Scan a bin first) | No order open | Scan the bin first. |
| « Validez les produits de la commande d'abord ! » / « Comptez les produits du bac d'abord ! » | Lines not all ticked, or the count not done | Finish the list and the count first ([operator-guide.md](operator-guide.md)). |
| « Pédale : la fenêtre du poste est fermée sur le portable ... » | Bench window closed | Open « Poste d'expédition » on the laptop. |
| Nothing at all, not even a message | Pedal unplugged or remapped | Check card 3 of « Vérifier les appareils »: it names the key it received (« Touche reçue : « b » (attendu F13). » (for a function key it names it: « Touche reçue : F5 (attendu F13). »)). Remap ([§5.2](#52-program-the-pedal-to-send-f13-new-pedal-or-a-pedal-that-sends-the-wrong-key)). |
| « La photo n'a pas abouti : appuyez de nouveau sur la pédale » | A camera call hung for 30 s; the pedal was freed | Press again. If it repeats, see cameras [§6.4](#64-when-a-camera-fails). |

### 5.4 Replacing the pedal

Plug the new pedal into the laptop, program it to F13 ([§5.2](#52-program-the-pedal-to-send-f13-new-pedal-or-a-pedal-that-sends-the-wrong-key)),
test on card 3. Nothing to change in the station.

---

## 6. Cameras

### 6.1 Two cameras, one at a time

| | Camera 1: **parcel** (« Caméra du poste (colis) ») | Camera 2: **shipping label** (« Caméra de l'étiquette d'expédition ») |
|---|---|---|
| Takes | the photo of the open parcel on the mat (pedal press 1) | the photo of the carrier label (pedal press 2) |
| Also used for | reading doypack QR codes live, when stickers carry one ([§6.5](#65-the-doypack-qr-reading-mostly-dormant)) | nothing else |
| Resolution asked | 4K (3840 x 2160) first, then 1920 x 1080 at 15 fps | 4K, then 1080p at 15 fps, then 720p at 10 fps |
| Model | UGREEN 4K | the same UGREEN 4K model ("two UGREEN 4K", 2026-10-07) |

Sources: `software/web/poste.html` (cameras section), `software/web/devices.html` card 4.

Facts that shape the setup:

- **Only one camera streams at a time.** Two USB cameras streaming together did not fit on the bench
  laptop (2026-10-04: camera 2 refused with `NotReadableError`, then both went black). So press 1 uses
  camera 1, then camera 2 switches on and waits; press 2 takes the label, then camera 1 comes back
  (`software/web/poste.html`, comment above `couper`).
- **Plug the two cameras into different USB ports of the laptop, not the same hub.** That is the fix the
  station itself prints when Windows refuses a camera (« branchez-la sur un autre port USB du portable (pas
  le même hub que la caméra du colis) », `software/web/devices.html`).
- The laptop's **built-in webcam was disabled in Windows Device Manager** on 2026-09-24, because with the
  USB camera unplugged Chrome silently used the built-in one (`software/TODO_2026-09-24_table_test.md`).
  The station now asks for the chosen camera **by its id** and says when it is missing, so this is a
  belt-and-braces setting.
- Cameras only work in the laptop's own windows (`http://localhost:8000/...`), never on the tablet
  ([§2.1](#21-what-plugs-into-what-physical) rule 2).
- **A camera serves one window at a time.** If « Vérifier les appareils » (or Teams, Zoom) holds a camera,
  the bench cannot use it. Close the check page before packing.
- Photos are real stills at the sensor's full photo resolution (`takePhoto`), sent untouched; the laptop
  also makes a lighter 2560 px copy for the screens (`software/web/poste.html` `cliche`, `apercu`).
  They are stored in `%LOCALAPPDATA%\CBDOO Station\photos\` as `<order>_<n>.jpg`, `<order>_<n>.apercu.jpg`
  and `<order>_<n>_etiquette.jpg` (`software/cbdoo/poste.py` `pedale`). Nothing deletes old photos
  (`docs/2026-10-06_station_blockers.md` #25): watch the disk ([it-runbook.md](it-runbook.md)).

### 6.2 Choose which physical camera is which (after plugging or replacing)

1. Close the « Poste d'expédition » window (a camera serves one window at a time).
2. Double-click **« Vérifier les appareils »**. Card **« 4. Caméra »**.
3. **« Caméra du poste (colis) »**: pick the camera that looks down at the mat. The page reloads and shows
   its live picture with « Flux actif : 3840 × 2160 px, photo : ... » (Live stream ... px).
4. **« Caméra de l'étiquette d'expédition »**: pick the other camera. Choose « (aucune : une seule photo) »
   (none: one photo only) if there is no label camera. If you pick the same camera as the parcel one, the
   page says « C'est la même que la caméra du colis : choisissez l'autre. »
5. Click **« Tester la caméra de l'étiquette »** to see camera 2's picture and frame the shipping label.
6. Close the check page, then open « Poste d'expédition » again.

The choice is stored in the station's own Chrome profile (`%LOCALAPPDATA%\cbdoo-station`, local storage
keys `cbdoo.camera` and `cbdoo.camera_etiquette`). It survives updates of the station. It is **lost** if
that Chrome profile is deleted, and then must be redone. Two cameras of the same model have the same name
in the list; the page marks the parcel one « (caméra du colis) ».

The same Chrome profile also holds the "localhost may use the camera" permission. If Chrome asks for camera
permission, click **Allow** (`docs/EXPEDITION_SETUP_GUIDE.md` §3).

### 6.3 Mounting and framing

- Pointing straight down at the photo mat. The design height is 650 mm above the worktop with a 1080p 65°
  webcam (`docs/EXPEDITION_TABLE.md` §4); for a wider (85°) camera Saad advised about 500 mm (session
  transcript 2026-09-04). The real mounting height is unverified: frame it so the whole mat is in the
  picture on card 4.
- Prefer fixed focus (autofocus hunts on a flat mat), and even light (LED bar, 5000 K, diffused) because
  the photo is the proof of what was in the parcel (`docs/EXPEDITION_TABLE.md` §4).
- The shipping-label camera must see the carrier label well enough for Catherine to read the order number
  on it; 720p left the label unreadable on 2026-09-24, which is why the station asks for 4K
  (`software/web/poste.html`, cameras comment).

### 6.4 When a camera fails

The bench retries a refused camera by itself (after 5, 15, 30 s, then every 60 s), at every pedal press,
and when a USB device is plugged in (`software/web/poste.html` `ouvrirCam`). The messages it shows, and what
to do (`pourquoiCam` in the same file):

| Message on the tablet / laptop | Meaning | What to do |
|---|---|---|
| « Caméra du poste occupée (fermez « Test du poste », Teams, Zoom) ou port USB saturé (branchez-la sur un autre port du portable) » | Windows refused to start it (`NotReadableError`) | Close the check page and any video app; move the camera to another laptop USB port (not the other camera's hub). |
| « Caméra du poste ne répond pas : débranchez-la puis rebranchez-la » | No answer in 8 s | Unplug and replug the camera. |
| « Caméra du poste débranchée : branchez-la » | The chosen camera is not connected | Plug it in; if it is a new camera, choose it on card 4 ([§6.2](#62-choose-which-physical-camera-is-which-after-plugging-or-replacing)). |
| « Caméra du poste refusée par Chrome : autorisez-la » | Camera permission denied | Allow the camera for `localhost:8000` in the station window. |
| « Caméra indisponible : ouvrez http://localhost:8000/poste?appareils=1 » | The bench page was opened through a network address, not `localhost` | Close it and open « Poste d'expédition » from the desktop icon. |
| « Pas de photo de l'étiquette (caméra 2 ...), puis appuyez de nouveau sur la pédale » | Camera 2 gave nothing at press 2 | Fix camera 2 as above; press again. « Valider » is allowed without the label photo; Catherine then sees « pas de photo de l'étiquette ». |
| « Le poste est déjà ouvert dans une autre fenêtre : utilisez l'autre fenêtre ou fermez-la » | A second bench window was opened | Use the first window, close the extra one. Only one window may run the cameras and the pedal. |

If photos are slow to appear on the tablet: since 13 Oct every press writes a line like
`pedale : colis photo 1840 ms, copie 310 ms, envoi+poste 45 ms` in the day's log, so the slow step can be
read, not guessed (`feedback/TRACKER.md` T29, commit 98c850f). Saad's suspects were the switch between
the two cameras (1 to 3 s each) and the 4K still (session transcript 2026-10-13).

### 6.5 The doypack QR reading (mostly dormant)

While an order still has unticked lines, the laptop sends a grey frame from camera 1 to the station every
250 ms; the station looks for doypack QR codes of the form `<order>-<bag>/<bags in the order>` and ticks
every line by itself when all bags of the order are seen (`software/cbdoo/qrcam.py`, `software/cbdoo/poste.py`
`camera()`). The tablet then shows « 📷 Caméra : N / M sachets lus ». A bag of another order in view flashes
« Sachet de la commande X : il n'est pas de ce colis ! » (Bag of order X: it is not from this parcel!).

**In production the stickers do not carry this QR today**: `software/cbdoo/zpl.py` says "only the camera
test labels carry a QR today". So the packer ticks by hand. The test page `http://localhost:8000/camera`
(`software/web/camera.html`) checks the reading with the test labels and sets the frame width the bench
sends (« Garder pour le poste »).

### 6.6 Replacing a camera

1. Plug the new camera into the laptop (into a different USB port from the other camera).
2. Close the bench window, open « Vérifier les appareils », choose it on card 4 ([§6.2](#62-choose-which-physical-camera-is-which-after-plugging-or-replacing)).
3. Check the resolution printed on card 4 (a parcel camera should give 3840 × 2160 or at least 1920 × 1080).
4. Frame the mat (camera 1) or the label spot (camera 2). Close the check page, reopen the bench, take one
   test photo (« Pédale (test) »). Remove a test parcel afterwards with card 8 ([§11](#11-the-check-page-vérifier-les-appareils-card-by-card)).

---

## 7. Printers

### 7.1 The three printers the station uses

| Windows queue name (as found on the laptop) | What it prints | Paper | Printed from | How the station finds it | Override in `config.json` |
|---|---|---|---|---|---|
| **ZDesigner ETIQUETTE CBDOO** (Zebra) | doypack stickers: bin, name, category, batch, weight, DDM (best-before), « CADEAU » for a gift, « Commande N » on a reprint | pre-printed doypack labels, 74 x 58 mm, 203 dpi | « Étiquettes du jour » step 3; « Imprimer une étiquette produit »; the bench's « Imprimer l'étiquette » for a bag Jay added | a queue whose name contains both "etiquette" and "cbdoo" (accents ignored) | `etiquettes_imprimante` |
| **ZDesigner EXPEDITION** (Zebra; written without the accent in Windows on 14 Oct) | carrier labels (Colissimo, Chronopost, GLS) as the shop's own PDF, printed at 92 % and turned 180° | 98 mm wide roll, 150 mm labels (the driver hands a 150 x 100 mm page) | « Étiquettes du jour » step 5 « Créer et imprimer »; « Réimprimer une ancienne commande »; the tablet's « Réimprimer l'étiquette transporteur » | a queue whose name contains "expedition" | `transporteur_imprimante` (plus `transporteur_echelle`, `transporteur_rotation`, `transporteur_decalage_mm`) |
| **IMPRIMANTE LOGISTIQUE** (an HP LaserJet Pro MFP 4102fdn, the Windows default printer, per the 14 Oct photos `feedback/images/lukas_10-14_0756_*.jpg` and `_0757_*.jpg`) | the order planning: A4 landscape, one page per poste (A, B, C...), "Export \<n> - Poste X" on top | A4 | « Étiquettes du jour » step 4 « Imprimer le planning »; « Réimprimer le planning » for an older export | a queue whose name contains "logistique" | `planning_imprimante` |

Sources: `software/cbdoo/zpl.py` (`EQUIPE_IMPRIMANTE`, `DOYPACK`, `EQUIPE_DPI`, `imprimante_equipe`),
`software/cbdoo/transporteur.py` (module docstring, `imprimante_expedition`, `placement`),
`software/cbdoo/planning.py`, `software/web/etiquettes.html` (steps 3 to 5), `software/cbdoo/api.py`
messages « Imprimante ... introuvable sur ce PC ».

Facts and invariants:

- **The station prints only through these Windows queues, found by name.** If a queue is renamed, deleted,
  or added twice, the station either cannot find it (message « Imprimante Zebra introuvable sur ce PC (un
  nom avec « ETIQUETTE » et « CBDOO ») », « Imprimante EXPÉDITION introuvable sur ce PC : rien n'est
  créé », « Imprimante Logistique introuvable sur ce PC ... ») or may pick the wrong one
  (`docs/2026-10-06_station_blockers.md` #19). Fix: keep the names, or put the exact name in the
  matching `config.json` key ([configuration.md](configuration.md); remember a Setup replaces the
  installed `config.json`).
- **A job accepted by Windows counts as printed.** A printer that is off, out of paper or stuck in the
  spooler can show green on the page while nothing comes out (`docs/2026-10-06_station_blockers.md` #18).
  The labels page therefore always says « Comptez les étiquettes sorties : il doit y en avoir N » (count
  the labels that came out). A label in your hand is the only proof.
- The doypack sticker is drawn as a picture and sent RAW to the Zebra (no driver in the way); the team's
  earlier manual route (open `EXPORT ETIQUETTE.xlsx` in ZebraDesigner and print) still works with the same
  file (`software/cbdoo/zpl.py`, `docs/Button Guide.docx`).
- The carrier label PDF is printed through the EXPÉDITION driver (`software/cbdoo/transporteur.py`).
- **Never book a carrier label twice.** Step 5 creates a real, paid parcel at the carrier for each label.
  If a label is lost, use a reprint button (they never book), never « Créer » again and never WordPress
  ([operator-guide.md](operator-guide.md)).

### 7.2 Print position adjustments (for the person in charge)

Both are on the « Étiquettes du jour » page, inside « Réglage de l'impression (pour le responsable) »
(Print adjustment, for the manager), and win over the defaults in code (`software/web/etiquettes.html`):

- **Doypack stickers (step 3):** « Décalage ... mm vers la droite · ... mm vers le bas » (shift right / down,
  minus = left / up), then « Enregistrer ». Default 3 mm to the right, measured on the bench Zebra on
  2026-10-04 (`software/cbdoo/zpl.py` `DECALAGE_SACHETS_MM`). To test: change, « Enregistrer », click one
  sticker in the preview, « Imprimer la sélection ».
- **Carrier labels (step 5):** « Taille ... % » (size) and « décalage ... mm en travers du rouleau » (shift
  across the roll), then « Enregistrer ». Defaults 92 % and +3 mm, tuned on the bench on 2026-10-03
  (`software/cbdoo/transporteur.py`). To test: change, save, then « Réimprimer » a label already created
  (nothing is booked).

If a label prints with its left or right edge cut off: in Windows open the printer's **Printing
Preferences** and set the label size to **9.8 x 15 cm** (not 10 x 15), push the roll guides in until they
touch the roll, then run the printer's calibration (`docs/EXPEDITION_SETUP_GUIDE.md` §9).

### 7.3 Check-page card 7 (Imprimante) is not these printers

Card « 7. Imprimante » of « Vérifier les appareils » sets a **different, older target** (saved in
`%LOCALAPPDATA%\CBDOO Station\printer.txt`): the printer for a carrier label printed automatically at the
bin scan, a "v2" feature that is built but switched off (`docs/EXPEDITION_SETUP_GUIDE.md` §4,
`software/web/devices.html`). Its « Imprimer une étiquette de test » button only tests that target. The
three queues of [§7.1](#71-the-three-printers-the-station-uses) do not use it.

### 7.4 Paper and supplies

- Doypack stickers: the Zebra overprints **pre-printed doypack labels** (CBDOO logo, "THC < 0,2%", a BATCH
  box and a "g" box), 74 x 58 mm (`software/cbdoo/zpl.py`). Supplier and part number: unverified.
- Carrier labels: the roll is **98 mm wide by 150 mm tall**, not the more common 100 x 150. Order that
  exact size (`docs/EXPEDITION_SETUP_GUIDE.md` §4, `docs/CBDOO_Expedition_Setup_Guide.docx` §6).
- A4 paper for « Imprimante Logistique ».

### 7.5 When a printer prints nothing

1. Is it **on**, with paper, lid closed, no blinking error light?
2. In Windows « Imprimantes et scanners », is the queue **online** (not "Hors connexion" / offline, not
   paused), with no stuck job? Cancel stuck jobs.
3. Is the queue **name** still what the station looks for ([§7.1](#71-the-three-printers-the-station-uses))?
4. Print again from the page. For the A4 printer, the page says « Vérifiez que l'Imprimante Logistique est
   allumée, puis recliquez. »
5. Known incident: on 14 Oct 2026 the station could not find « Imprimante Logistique » although the printer
   was on, and Lukas had to reboot the computer (`feedback/messages.log` 2026-10-14 07:55 to 08:11). The
   cause was not found; whether that printer is on USB or on the network is unverified.
6. A stuck or offline queue may print the waiting jobs **later**, all at once (`REPORT.md` §2). Before
   reprinting, check the tray and the queue, or you get duplicates (a reprinted doypack sticker means one
   more bag in a parcel).

### 7.6 Replacing a printer

1. Install the new printer in Windows on the laptop with its manufacturer's driver (Zebra: ZDesigner driver).
2. **Name the queue exactly** like the old one: "ZDesigner ETIQUETTE CBDOO", "ZDesigner EXPEDITION" or
   "Imprimante Logistique" (or set the matching `config.json` key, then put it in the build config so the
   next Setup keeps it). What counts is a word in the name: "etiquette" **and** "cbdoo", "expedition", or
   "logistique", accents and capitals ignored ([§7.1](#71-the-three-printers-the-station-uses)). Keep only
   **one** queue per word: two queues containing "expedition" and the station may pick the wrong one
   (`docs/2026-10-06_station_blockers.md` #19).
   - **To read the exact queue names Windows has** without Python: open « Vérifier les appareils », card
     **« 7. Imprimante »**. The line **« Détectées sur ce PC : »** shows every printer queue of the laptop
     as a button (`software/web/devices.html`, `zpl.windows_printers()`). Only read it: clicking a name and
     « Enregistrer » there changes card 7's own target, which the bench does not use ([§7.3](#73-check-page-card-7-imprimante-is-not-these-printers)).
3. Load the right paper; for the Zebras set the label size in Printing Preferences and run a calibration.
4. Test: doypack Zebra, « Imprimer une étiquette produit » with one label; EXPÉDITION, « Réimprimer » a
   label already created; Logistique, « Réimprimer le planning » of an older export.
5. Check the position and use the adjustments of [§7.2](#72-print-position-adjustments-for-the-person-in-charge).

---

## 8. Network, internet and remote access

### 8.1 The local network

- Router: a **Livebox**, admin page `http://192.168.1.1` (`REPORT.md` §3, Day 0). The admin password
  is not in any repo; someone on site has it (unverified who).
- Laptop on **Wi-Fi**, no Ethernet cable (`REPORT.md` §2 cause 1). Address `192.168.1.12` since 9 Oct
  (`feedback/TRACKER.md` T01).
- Port **8000** on the laptop: the bench, the tablet, « Étiquettes du jour », the check page.
  **No password**: anyone on the warehouse network can use it (`software/HANDOFF_2026-09-20_controle_distant.md`,
  "Deux ports"). Windows firewall rule « CBDOO Station », TCP 8000, **private networks only**, created by
  the installer.
- Port **8001**: Catherine's and Jay's pages, bound to `127.0.0.1` only, so nothing on the LAN reaches it;
  it is published to the internet by the Cloudflare tunnel ([§8.4](#84-catherines-and-jays-links-and-remote-admin)).

### 8.2 What needs the internet

| Function | Needs internet | Source |
|---|---|---|
| Reading the day's orders and bins (Google Sheet) | yes | `software/cbdoo/poste.py` |
| « Étiquettes du jour » steps 2 to 5 (paste into the sheet, carrier labels from cbdoo.fr) | yes | `software/web/etiquettes.html` |
| Parcel journal (photos to Google Drive) | yes, but queued and retried (30 s after a failure, then 60, 120, 240 s, at most every 5 min); the footer shows « Journal : N colis pas encore envoyé(s) » when stuck | `software/cbdoo/journal.py`; `software/HANDOFF_2026-09-15_bench_golive.md` §7 |
| Catherine's and Jay's links | yes | [remote-access.md](remote-access.md) |
| Packing itself (scan, ticks, photo, « Valider ») for bins already read | no, local | `software/cbdoo/poste.py` |

When the internet is down, the pages show a clear "no internet" message instead of a raw error (since the Setup of 12 Oct, `feedback/TRACKER.md` T13). The recovery
advice written after the 12 Oct outage: open `google.fr` on the laptop; if it does not open, repair the
Wi-Fi or the Livebox; **restarting the station does not help**; never paste the export by hand
(`REPORT.md` bug 4, "Fix now" card line, and §3 "Quick wins"). A backup idea, not set up: USB-tether a 4G phone to the
laptop (`REPORT.md` plan item 3).

Every minute the station writes a health line in the day's log, for example
`sante : ..., internet ok, tailscale ..., lien ok` (`software/cbdoo/api.py` `_ligne_sante`): it tells
whether the internet, Tailscale and Catherine's public link were working at that minute.

### 8.3 Give the laptop a fixed address (to do on site)

This is open item T01 in `feedback/TRACKER.md` ("Still to do on site", about 15 to 30 minutes with the
Livebox admin password and the tablet PIN). The plan, from `REPORT.md` §1 bug 1 and §3 Day 0:

1. **Decide Ethernet or Wi-Fi first.** Moving to Ethernet later gives the laptop a new network card address
   (MAC), and every tablet breaks again.
2. In Windows, on the laptop's Wi-Fi network: **random hardware addresses Off**, network profile **Private**,
   "connect automatically" **On**.
3. In the Livebox admin page (`192.168.1.1`), give the laptop's adapter a **static DHCP lease** at its current
   address (`.12`). **Never type a manual IP in the Windows adapter**: a wrong gateway or DNS breaks every
   Google call and looks exactly like the 12 Oct outage.
4. On every tablet: Fully Kiosk **Start URL** = `http://192.168.1.12:8000/poste` (in the settings, see [§3.4](#34-set-up-a-tablet-new-tablet-reset-tablet-or-new-address)).
5. Test both orders: reboot the Livebox then check the tablet; and start the tablet before the laptop. The
   bench page must come back with nobody touching it.
6. Write the reserved address and the MAC on a card at the bench. A Livebox factory reset or firmware update
   wipes the lease.

### 8.4 Catherine's and Jay's links, and remote admin

- **Catherine** (who checks every parcel photo from the Philippines) and **Jay** (SAV) reach the laptop's port
  8001 through a **Cloudflare named tunnel** running as the Windows service **Cloudflared** on the laptop
  (tunnel `poste-lumecav`, routed to `http://127.0.0.1:8001`), since 16 Oct 2026. A **Tailscale Funnel** on the
  same port is kept as a spare link (`feedback/TRACKER.md` T47; `software/web/devices.html` card 6). Each link
  contains a key; the key files are `cle_distante.txt` (Catherine) and `cle_sav.txt` (Jay) in
  `%LOCALAPPDATA%\CBDOO Station` (`software/run_station.py`). Never post a screenshot of card 6: the link is the
  password (`software/HANDOFF_2026-09-20_controle_distant.md`, "Une règle").
- The bench says when her link is broken: « Le lien de Catherine est coupé depuis HH:MM » (Catherine's link is
  down since HH:MM), checked from the internet once a minute (commit 1023f95).
- The full procedure to check and restore her access, as done on 16 Oct 2026, is in [remote-access.md](remote-access.md).
- **AnyDesk** is installed on the laptop for remote administration (`feedback/TRACKER.md` T21). Whose account it
  is: unverified ([it-runbook.md](it-runbook.md)).
- Her page and the photos are on the laptop's disk: **if the laptop sleeps or is off, her link shows nothing**
  (`software/HANDOFF_2026-09-20_controle_distant.md`, "Ce qui n'est pas vérifié"). See [§9](#9-power-and-power-on-order).

---

## 9. Power and power-on order

### 9.1 What starts by itself

- The installer puts a shortcut `CBDOO Station` (`cbdoo-station.exe --service`) in the Windows **Startup**
  folder for all users (`software/cbdoo-station.iss`, `[Icons]`). It starts **when a user logs on to
  Windows**: a watchdog that starts the station server and restarts it if it stops or stops answering for
  about a minute (`software/run_station.py` `Veille`).
- So after a reboot **nothing listens on port 8000 or 8001 until someone logs on** (`REPORT.md` §2, "Unattended
  reboot"). Whether the laptop logs on automatically is unverified (an explicit decision was recommended in
  `REPORT.md` §3 Day 0).
- Cloudflared and Tailscale are Windows services (start with Windows), but they only forward to port 8001,
  which exists only while the station runs.
- Fully Kiosk starts on tablet boot ("Start on boot").

### 9.2 Power-on order (after a power cut, or a Monday morning)

```mermaid
flowchart TD
  A["1. Livebox on<br/>wait until its internet light is steady"] --> B["2. Laptop on, plugged into mains<br/>log on to Windows"]
  B --> C["3. Wait about 1 minute<br/>(the watchdog starts the station)"]
  C --> D["4. Double-click « Poste d'expédition »<br/>window shows « Scannez un bac »"]
  D --> E["5. Tablets on (or reload Fully)<br/>no « hors ligne » in the footer"]
  E --> F["6. Printers on, paper loaded<br/>(before « Étiquettes du jour »)"]
  F --> G["7. Optional check: « Vérifier les appareils »<br/>cards 1, 4, 5, 6 ok; card 3 after a pedal press"]
```

Why this order: a tablet that starts before the Livebox and the laptop stays on Fully's error page
(`REPORT.md` §2, "Power-cut boot order"); the scanner and pedal are found at any time (the scanner every 5 s,
`software/cbdoo/douchette.py`); right after a log-on, opening « Poste d'expédition » waits up to 30 s for the
watchdog so that only one server runs (`software/run_station.py` `attendre_veille`). After any reboot also check:
Wi-Fi connected, `google.fr` opens, the station page loads (`REPORT.md` §3, card lines).

### 9.3 Laptop power settings (required)

The laptop is the server for the tablets and for Catherine, so it must never sleep during the working day,
and preferably never while Catherine may be checking (she works in the Philippines' daytime). Settings
recommended in `REPORT.md` §3 Day 0 and `software/HANDOFF_2026-09-20_controle_distant.md`:

1. Windows power plan: **never sleep when plugged in**.
2. **Closing the lid: "Do nothing"** (closing the lid sleeps the laptop whatever the plan says, `REPORT.md` §2).
3. Keep the laptop **plugged into mains**.
4. Windows Update **active hours 06:00-20:00**, so updates do not reboot it during work.
5. Tailscale service: Automatic, with "Restart the service" on failure; node key expiry disabled (only matters
   for the spare link).

Whether these were applied: unverified. The station itself does nothing to keep the laptop awake
(`docs/2026-10-06_station_blockers.md` #12). Reboots during working days were observed on 9 and 12 Oct, and one
sleep on Sunday 11 Oct (`REPORT.md` §2 cause 1).

### 9.4 End of day

Do **not** shut the laptop down and do not close its lid: Catherine may still be checking parcels from the
Philippines, and the 18:00 recap is posted by the running station (`software/cbdoo/recap.py`). Tablets can be
put on charge; they reconnect by themselves. See [operator-guide.md](operator-guide.md), end of day.

---

## 10. Replacing a device: summary

| Device | Steps | Anything to change in software? |
|---|---|---|
| Tablet | Wi-Fi, Fully Kiosk free, Start URL from card 5, fullscreen/keep on/start on boot, app pinning ([§3.6](#36-replacing-a-tablet)) | no |
| Scanner | plug into the laptop, COM mode from its manual + replug, Notepad test, bin scan with another window in front ([§4.5](#45-replacing-the-scanner)) | only `douchette_port` if several USB serial ports |
| Pedal | plug into the laptop, map to F13 with the PCsensor tool, card 3 test ([§5.4](#54-replacing-the-pedal)) | no |
| Camera | plug into a different USB port from the other camera, choose it on card 4, frame it ([§6.6](#66-replacing-a-camera)) | no (choice stored in the station's Chrome profile) |
| Printer | install in Windows, name the queue exactly as before, paper + calibration, test print ([§7.6](#76-replacing-a-printer)) | only if the queue name changes (`config.json` key) |
| Router (Livebox) | same Wi-Fi name and password if possible; check the laptop's address on card 5; update every tablet's Start URL if it changed; recreate the static lease ([§8.3](#83-give-the-laptop-a-fixed-address-to-do-on-site)) | no |
| Laptop | a new installation: Chrome, the station Setup, printers, cameras, Cloudflared, Tailscale, AnyDesk, the keys and config. Follow [it-runbook.md](it-runbook.md) and [development.md](development.md). The data to carry over is the folder `%LOCALAPPDATA%\CBDOO Station` (database, photos, logs, `cle_distante.txt`, `cle_sav.txt`, `printer.txt`) | yes: see the runbook |

---

## 11. The check page Vérifier les appareils, card by card

Desktop icon « Vérifier les appareils » (`cbdoo-station.exe --app /devices`) opens `http://localhost:8000/devices`
(`software/web/devices.html`). Close the bench window first if you want to test the cameras (a camera serves one
window at a time). Each card shows « ok » (green), « problème » (red) or « en attente » (waiting).

| Card | What it checks | What "good" looks like | If not |
|---|---|---|---|
| **1. Page ouverte correctement** | the page runs on `localhost` (needed for cameras) | « Contexte sécurisé (http://localhost:8000). La caméra est autorisée. » | You opened it over the network: open it from the desktop icon on the laptop. |
| **2. Douchette** (scanner) | a scanner in **keyboard** mode: speed and Enter suffix | « Lu : A12 (35 ms, suffixe Entrée présent). » | « ... mais sans Entrée à la fin » → set the Enter suffix. **A scanner in COM mode types nothing, so this card stays « en attente »: that is normal.** Test COM mode on the bench ([§4.2](#42-the-two-modes-usb-com-wanted-and-keyboard-fallback)). |
| **3. Pédale** | the key the pedal sends | « F13 reçu. La pédale est correctement mappée. » | « Touche reçue : « b » (attendu F13). » → remap ([§5.2](#52-program-the-pedal-to-send-f13-new-pedal-or-a-pedal-that-sends-the-wrong-key)). |
| **4. Caméra** | live picture, resolution, which camera is which | « Flux actif : 3840 × 2160 px, photo : ... » | See [§6.4](#64-when-a-camera-fails). |
| **5. Adresse pour la tablette** | the laptop's LAN addresses | « Sur la tablette, ouvrez : http://192.168.1.12:8000/poste » | « Aucune adresse réseau détectée » → the laptop is not on the network. |
| **6. Lien de Catherine (à distance)** | Catherine's and Jay's public links and whether they answer **from the internet** | « Vérifié depuis Internet : il répond », buttons « Copier le lien », « Copier le lien de Jay », « Copier le lien de secours » | Follow the card's text and [remote-access.md](remote-access.md). Never screenshot this card. |
| **7. Imprimante** | the legacy v2 scan-time printer target only | not needed today | See [§7.3](#73-check-page-card-7-imprimante-is-not-these-printers). |
| **8. Colis de test** | today's finished parcels, with « Supprimer » (delete) | | Use « Supprimer » only for a test parcel; if it was already sent to the journal sheet, delete its row and photo there by hand. |

Other read-only checks on the laptop:

- `http://localhost:8000/version`: which Setup is installed (`setup`), when the server started (`demarre`), and the
  scanner mode (`douchette`) (`software/cbdoo/api.py` `version`).
- `software/sonde_poste.ps1`: a read-only PowerShell probe (build, boot time, processes, ports 8000/8001, Wi-Fi
  signal, Windows events for USB, Wi-Fi and display, memory, disk, photo folder size) that samples once a minute
  for 30 minutes into a CSV in `%TEMP%`. Paste it into PowerShell on the laptop when the station is slow.

---

## 12. What is not in GitHub

Kept in the offline handover package `_HANDOVER` (or only on the laptop), never in the repos:

- Installers `CBDOO-Station-Setup*.exe` (`software/setups/`, gitignored), the built exe. The 13 Oct
  `_HANDOVER` zip has them only up to `2026.10.13.1053`; the newer ones, including the installed
  `2026.10.16.1312 lien-cloudflare`, were only on Saad's build PC on 16 Oct.
- The station's `config.json`, the Google service-account key, the shop token (`label_button/private/`, and inside
  every Setup): in the `_SECRETS` package.
- Catherine's and Jay's keys (`cle_distante.txt`, `cle_sav.txt`): only on the laptop.
- The feedback tracker and WhatsApp exports (`feedback/`), cited above as sources.
- The Livebox admin password, the tablet PIN, AnyDesk and Cloudflare/Tailscale account logins: not written in any
  file read for these docs; ask the company (see [faq.md](faq.md)).

---

## 13. Open items about the hardware (as of 16 Oct 2026)

1. **Fixed address for the laptop** in the Livebox (T01): not done ([§8.3](#83-give-the-laptop-a-fixed-address-to-do-on-site)).
2. **Laptop power settings** (no sleep, lid, update hours): not verified ([§9.3](#93-laptop-power-settings-required)).
3. **NETUM C750** scanner ordered about 8 Oct: arrival and setup unverified.
4. Exact models of the laptop, the tablets and the two Zebras, and how each printer is connected (USB or network): unverified. (The A4 printer is an HP LaserJet Pro MFP 4102fdn, [§1](#1-the-devices-at-a-glance).)
5. How many tablets are in use, and who holds the tablet PIN: unverified.
6. The cause of « Imprimante Logistique » not being found on 14 Oct: unknown.
