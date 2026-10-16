# Decisions, limitations and open work

Why things are the way they are. Each decision names its source; most also have a dated comment in
the code or document it shaped. Read this before "fixing" something that looks odd.

## 1. Live station: key decisions

| # | Decision | Why | Source |
|---|---|---|---|
| S1 | **Every device lives on the laptop; the tablet is only a touch screen** on the same state | Cameras need a secure context: `http://localhost` is one, a LAN address is not. A tablet page over the LAN would get a black camera | `software/SOFTWARE_PLAN.md` 7D; commit ba5a0f8 |
| S2 | **Orders come from CBDOO's Google Sheet, never from WooCommerce or the line's own bins** | Lukas's mockup is the target; the sheet already assigns bins and labels, so "the sheet stays the brain" and the station follows when the sheet changes | `software/SOFTWARE_PLAN.md` section 9; `label_button/button.py` docstring |
| S3 | **The team keeps exporting from WooCommerce by hand**; the button only automates the paste and what follows | The manual export ticks the shop's "État d'export" column the team relies on | `label_button/button.py` docstring |
| S4 | **Version A (pasting into the live sheet) ships only when asked for by name** (`--version-a`) | Writing to the production sheet must never happen by accident; the installer overwrites `config.json`, so the Setup must carry the switch | `software/make_station_setup.py` comments (Saad, 2026-09-26) |
| S5 | **Carrier labels are created by the shop's own carrier plugins, through a small WordPress plugin, once per order**; the station never talks to a carrier | The accounts and plugins already exist; calling a carrier directly would book the same parcel twice; asking the plugin again returns the same label | `software/cbdoo/transporteur.py` docstring; `software/SOFTWARE_PLAN.md` section 4 |
| S6 | **No paper delivery note** | 6 s per parcel and an A4 printer for a copy of an invoice the shop already emails; batch per trolley if B2B ever needs one | `software/SOFTWARE_PLAN.md` section 4 (2026-09-09) |
| S7 | **Remote access is a second port (8001) on 127.0.0.1 behind a key, published by a tunnel**, not a header check on port 8000 | The outside is always shut, the tablet's port is untouched, nothing fails open if a proxy stops sending a header; each key opens only its person's pages | `software/cbdoo/distant.py` docstring; commit 2978fbe (Catherine's key limited, 2026-10-13) |
| S8 | **Catherine's link moved from Tailscale Funnel to a Cloudflare named tunnel, with an outside check once a minute** (Funnel kept as spare) | 16 Oct: the Funnel's public name vanished while every local check stayed green; only Catherine noticed. The check proves that this very process answers from the internet | commit 1023f95, tracker T47 |
| S9 | **The journal goes through an Apps Script, not the service account** | Google gives service accounts no Drive storage (tested 2026-09-15) | `software/cbdoo/journal.py` docstring |
| S10 | **The bench never waits for the network**: journal outbox with retries, recap fallback file, sheet reads with cached state, "no internet" is a known state | A Wi-Fi drop or a slow Google minute must not stop packing (bad days on 9 and 12 Oct) | `software/cbdoo/journal.py`, commit 15eca10, tracker T13 |
| S11 | **A photo is required to finish a parcel, enforced on the server** (first in the line's `can_ship`, kept by the bench: `Poste.valider` refuses without a current photo, and asks again for the label photo or after Jay changed the order) | The photo settles contents disputes; a page-only check can be bypassed | `software/SOFTWARE_PLAN.md` 7D, `software/cbdoo/poste.py` `valider` |
| S12 | **One-folder exe, data outside Program Files, a watchdog, a restart icon** | The one-file exe unpacked 249 MB at every start (16 to 18 s); updates must never touch records; nobody on site should need Task Manager | `software/cbdoo-station.spec`, `software/README.md` Packaging, `software/run_station.py` |
| S13 | **Every Setup is kept and logged with its commit** | Know exactly what is installed and roll back; flag builds containing uncommitted or untracked files | `software/make_station_setup.py` `archiver`, `hors_git` |
| S14 | **The order note has one contract: the station owns CRM lines, the team sheet owns `KDO1:` lines, never both** | From 9 to 12 Oct two systems turned the same line into a sticker (double stickers, wrong names) | `docs/CONTRAT_NOTE_COMMANDE.md` |
| S15 | **The bench keeps the note of the first paste that listed an order** | A hand paste or a sheet restore must not rebuild a packer's list mid-day | commit eeda7ab, `docs/CONTRAT_NOTE_COMMANDE.md` |
| S16 | **Unfinished work of an earlier day stays on the bench; a parcel packed earlier keeps its day** | Parcels were lost across midnight (C13/C25 on 12 Oct) | commits 9b8df5b, c6ad91a, f76bf5a, d20cc4a |
| S17 | **Scanner in USB COM mode and the pedal as a global hot key** | The team needs the laptop for other work while packing; a keyboard-mode scanner typed bin codes into WordPress | `software/cbdoo/douchette.py`, `software/cbdoo/pedale_globale.py`, tracker T30, T42 |
| S18 | **Messages that change nothing for the packer go to the log, not the screen** | Michal, 2026-10-15: workers do not need technical details | commit 958c2d2, tracker T44 |
| S19 | **Stability work in stacked integration branches with independent review before each Setup** | After 9 to 12 Oct, fixes were grouped into Setup 1, 2, 3, each reviewed and smoke-tested | `git log --merges`, `feedback/TRACKER.md` log 12 to 13 Oct |

## 2. Automated line: key decisions

| # | Decision | Why | Source |
|---|---|---|---|
| L1 | **A pouch is a database row with a QR and a status; every station reads the QR; nothing counts sequence**; the state machine is enforced | A pouch pulled out shifts nothing; a pouch cannot be sealed unweighed or shipped unsorted | `software/SOFTWARE_PLAN.md` section 1, `software/cbdoo/domain.py` |
| L2 | **Static weighing at 0.01 g; no dynamic checkweigher** | The best dynamic checkweighers reach about plus or minus 0.08 g | `English/PIPELINE_SCHEMA_EN.md` Station C |
| L3 | **Not 0.001 g; tare each bag instead** | Empty-bag weight varies up to 0.31 g (50 g bag), 300 times the extra digit; mg balances settle slowly and drift on a shop floor. Lukas's sign-off on this pushback was still pending | `English/CALL_LOG_2026-07-22_LUKAS_EN.md` section 6 |
| L4 | **Only 1, 4, 10, 20 g run on the line; 50, 100, 200 g stay manual** | 95 % of volume; 50/100 g bags are 26 to 28.5 cm long and do not fit a 23 cm bin | call log section 10, `domain.py` |
| L5 | **The 1 g (and 2, 8 g) formats are held until a 30-bag tare sample exists** | Inventing a tare would go straight into a customer's net weight | `domain.py` `TARE_STATS`, `SOFTWARE_PLAN.md` 7b |
| L6 | **The existing FR-900 band sealer is kept, used inline** | Continuous belt sealer: nothing to automate inside it, only to present the bag | `English/ADDENDUM_2026-07-22_FOLLOWUP_LUKAS_EN.md` A |
| L7 | **Block 1 piling by a one-motor paddle, not a gantry with a camera** | The print queue is already grouped variety then weight, so only position matters | addendum B |
| L8 | **110 bins, not 130, with wave allocation** | The 22 July call fixed 110; the simulator clears a 130-order Monday in two waves; print labels only for orders that have a bin (rework pouches went from 36 to 0) | `SOFTWARE_PLAN.md` section 5 |
| L9 | **No MQTT broker, no ORM, SQLite, verdict on the PC, station 17 fails closed** | Fewer daemons; a tolerance change is a config edit, not a reflash; an unverified pouch must not reach the sealer | `software/README.md` Design notes |
| L10 | **WooCommerce poller instead of n8n** | The line PC has no inbound route from the internet; pulling needs no tunnel and no second daemon | `SOFTWARE_PLAN.md` section 4 |
| L11 | **Rev F: two-row serpentine, 110-bin vertical rack, X-Z tipping gantry, and nine more fit decisions** | The client's room is 10 x 3 x 3 m and the blocks alone exceeded it; height was the only spare axis | `blueprint/DECISIONS.md` D1 to D12 |
| L12 | **Rev G: mirror the serpentine around the toilet block, 13 x 9 rack (117 bins), packing outside the room** | A toilet in one corner cannot move; layout survives a toilet up to 3230 mm long | `Proposals/revG/HANDOFF.md` |
| L13 | **Final bin: move the bin to the bag, predictively** (QR read upstream gives 8 to 20 s of lookahead); custom "moving bag" route 3 recommended if vendors fail | Bags (6 to 115 g) are below omni-table minimums, bins are not; static bins delete bin tracking | `docs/HANDOFF_2026-08-08_final_bin.md` |
| L14 | **Fixture the part rather than see it; no 3D bin-picking** | Vision cannot find the mouth of a limp bag; 3D picking does not support the Fairino arm and would cost EUR 35 to 45k | same |
| L15 | **Top Room: the second half of the line becomes an unattended batch line upstairs; bags lie flat; electric pushers, no compressor; failed bags are sealed and dropped in a reject cell; no sealer relay or thermocouple** | Worker fills downstairs and returns to full bins; flat bags cannot tip; open bags are never pushed on the mouth edge | `docs/plans/2026-08-15-topstage-CLOSEOUT.md`, `docs/TOPROOM_CONTROL_AND_SOFTWARE.md`, `docs/TR123_REVIEW_2026-08-18.md` |
| L16 | **Top Room bins: a horizontal table of 110 loose trays under an X-Y carriage** (not a vertical rack, not glued cells) | The vertical rack was a carry-over from the 3 m room; trays must lift out at pack-out | `docs/GANTRY_BUY_AND_SETUP.md` banner, `docs/TR123_REVIEW_2026-08-18.md` (2026-08-28 amendment) |
| L17 | **Last variants: "seal first" (2026-08-31) and "split process" with the expedition table behind the gantry (2026-09-01)**; which one was retained: unverified | | `scripts/toproom_sealfirst_pdf.py`, `scripts/toproom_split_docx.py` |
| L18 | **Two document types: engineering sheets for builders, prose proposals for Lukas** | Lukas does not read drawings; Saad rejects assumptions without checked documentation | `docs/HANDOFF_2026-08-08_final_bin.md` "Working rules" |

## 3. Known limitations

### Station

- **Single laptop, single point of failure.** Database, photos, keys and the server all live on it; there is
  no backup and no second machine (no backup code in `software/`).
- **Port 8000 has no authentication**: anyone on the warehouse LAN can drive the bench API
  (`software/cbdoo/distant.py` docstring).
- **Key accounts are personal to Saad or not CBDOO's**: Google service account project, journal Apps
  Script and Drive (quota about 3.5 GB a month of 15 GB), AnyDesk; the Cloudflare account behind
  Catherine's link is signed in with an ExoBoost contact address (tracker T47)
  ([configuration.md](configuration.md#external-accounts)).
- **The laptop must stay awake and online** for Catherine's link (blocker #12).
- **No DHCP reservation**: a router restart moves the laptop and the tablet loses it (T01).
- **Printers are found by queue name only**, and a job accepted by the Windows queue counts as printed
  (blockers #18, #19).
- **Photos and logs are never pruned** (blocker #25).
- **The installer is not code-signed** (SmartScreen warning).
- **Tests fake every external**: Google, WordPress, carriers and printers are only tested on the bench.
- **Two repos for one code line**, synced by hand (last sync d3f78e2 = this repo's 178a45b, which also
  added the build spec to `cbdoo-station`); every release needs a sync or the copy lags
  ([deploy.md](deploy.md#the-cbdoo-station-repo)).
- **Stale docs**: `software/README.md` status, `docs/EXPEDITION_SETUP_GUIDE.md` (old pages, old carrier
  path), `docs/2026-10-06_station_blockers.md` statuses, mentions of `cbdoo-label-endpoint.php`.
- **Times differ**: tracker and WhatsApp in Algeria time, laptop in France time.

### Line

- Nothing built, nothing bought (as far as the repo shows).
- Filling tablet loop not closed (`fill.verdict` never published from the scale path), and the page models
  one pouch for four scales (`SOFTWARE_PLAN.md` 7A).
- No reprint path: an order with a misprinted or rejected pouch can never ship (7B).
- Scale protocol parsers written from documentation, not from bytes of a real unit; every timing in the
  station 17 sketch is a guess; FluidNC machine config cannot exist before the frame.
- Many shop sizes (2, 3, 5, 6, 8, 12 g and more) are not configured; 0.5 g is not representable (7b).
- Top Room PDFs were not rebuilt after the 18 August source fixes (`docs/TR123_REVIEW_2026-08-18.md`).

## Open work

Ordered by urgency. Station items come from `feedback/TRACKER.md` (rows still open on 2026-10-16) and the
handover README; line items from the design notes.

| # | Item | Why it matters | Source |
|---|---|---|---|
| 1 | Move the Google service account and the journal (Apps Script + Drive) to CBDOO accounts, rebuild the Setup | They stop when Saad's account closes or the Drive fills | `_HANDOVER/README.md` item 3, `HANDOVER.md` section 10 |
| 2 | Take over the Cloudflare, Tailscale, AnyDesk, Slack logins; confirm WP admin | Catherine's link and remote support depend on them | [configuration.md](configuration.md#external-accounts) |
| 3 | DHCP reservation for the laptop, random MAC off, Ethernet, Fully Kiosk start URL in Settings | A router restart takes the tablet down (9 Oct) | T01 |
| 4 | A backup of `%LOCALAPPDATA%\CBDOO Station` | No copy exists | [operations.md P10](operations.md#p10-backups-none-exists-today) |
| 5 | Make `main` the live branch again; decide whether `cbdoo-station` stays (and if so, sync it after every release) | Newcomers clone the default branch | [deploy.md](deploy.md#branches-and-versions), [deploy.md](deploy.md#the-cbdoo-station-repo) |
| 6 | Photo speed on the tablet: read the `pedale :` timing lines and fix the slow stage | Packers wait | T29 |
| 7 | Michal: Drive access to the photos, the change summary owed, his screenshot batch of 12 Oct | Promised | T15, T19, T11 |
| 8 | Never restore the live sheet; one owner for the order note | Restores erase station pastes; double stickers | T22, T06 |
| 9 | Polish list for the next Setup | Small UX and robustness items | T23 |
| 10 | Remaining blockers of 6 Oct (statuses never updated) | Re-check each against the code before acting | `docs/2026-10-06_station_blockers.md` |
| 11 | Update the stale docs listed above | Avoid misleading the next reader | this page |
| 12 | Stock management with QR codes | Lukas's next request, waiting on his list | T20 |
| 13 | Line, if it restarts: FR-900 measurements H, D, C, L; strain-changeover time at filling; 1 g tare sample; supplier replies (item24 delivery address, cellumation) | Each decides a purchase or a layout | `docs/HANDOFF_2026-08-08_final_bin.md`, `docs/SUPPLIERS_CONTACTED.md`, `SOFTWARE_PLAN.md` |
| 14 | Line: Lukas's sign-off on 0.01 g plus per-bag taring; 110 bins vs 130; front-row assignment | Open items from the call log and the software plan | `English/CALL_LOG_2026-07-22_LUKAS_EN.md`, `SOFTWARE_PLAN.md` section 8 |
