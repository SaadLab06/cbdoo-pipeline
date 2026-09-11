# CBDOO line: the software plan

*Written 26 July 2026. Companion to `English/PIPELINE_SCHEMA_EN.md`, `HARDWARE_BOM_EN.md`,
`CALL_LOG_2026-07-22_LUKAS_EN.md` and `ADDENDUM_2026-07-22_FOLLOWUP_LUKAS_EN.md`.*

Everything discussed so far has been hardware. This document covers the other half: what
software the line actually needs, what has been written, what has deliberately not been
written, and why. Code lives in `software/`.

---

## 1. The idea the whole system rests on

A pouch is a row in a database with a QR code and a status. Every station is the same
three operations: read a QR, apply one rule, advance the status.

```
PRINTED -> PILED -> PRINT_VERIFIED -> FILLED -> WEIGHED_OK -> SEALED -> SORTED -> SHIPPED
                                            \-> WEIGHED_REJECT -> (back to FILLED)
                            \-> MISPRINT                        \-> REJECTED
```

That is the entire architecture. There is no sequence counting anywhere, so a pouch
pulled out of the flow shifts nothing. Nine of the fourteen software components below
are just a different rule applied to that same table.

The state machine is enforced, not documented: a pouch physically cannot be sealed
without having been weighed, or shipped without having been sorted, whatever order the
stations happen to fire in.

---

## 2. Full software inventory

Fourteen components. Nothing else is needed to run the line.

| # | Component | Runs on | Status |
|---|---|---|---|
| 1 | Order intake from WooCommerce | PC | **Built 2026-09-11** (`cbdoo/woo.py`); polls the shop, no n8n |
| 2 | Print queue composer (variety then gram size) | PC | **Built** |
| 3 | Label rendering (ZPL + QR) and printing | PC | **Built**; network *and* USB printers since 2026-09-09, layout still a placeholder |
| 4 | Pouch identity, status tracking, event log | PC | **Built** |
| 5 | Print verification scan | PC + tablet | **Built** |
| 6a | Scale bridge (5 serial scales, continuous stream) | PC | **Built**, protocols need one capture |
| 6b | Filling tablet app + LED verdict logic | PC + tablet | **Built** |
| 7a | Double-check verdict engine | PC | **Built** |
| 7b | Station 17 cycle controller | ESP32 | **Written**, every timing is a guess |
| 8 | Sealer control | none | **Nothing to build**: the FR-900 feeds itself |
| 9 | Block 1 paddle diverter | ESP32 | **Not built** (motor and rail not chosen) |
| 10 | Gantry motion, bin to coordinates | PC + FluidNC | **Built**, machine config pending |
| 11 | Bin LEDs | WLED ESP32 | **Not built** (off-the-shelf, needs wiring order) |
| 12 | Expedition bench app + tablet mirror + parcel photo | laptop + tablet | **Built, wired to real devices, packaged as a .exe**; tablet now shows held items and a tally |
| 13 | Remote double check (Catherine) | browser | **Not built**, but unblocked: photos are now real files at `/photos/<order>.jpg` |
| 14 | Carrier count | PC + tablet | **Built** |

---

## 3. What is built and working tonight

`software/` runs today, on this machine, with no hardware attached.

```
software/
  cbdoo/domain.py    pure rules: formats, tare, verdicts, state machine, bin allocation
  cbdoo/db.py        SQLite schema + append-only event log
  cbdoo/scales.py    protocol parsers, bridge threads, stability latch, fake scale
  cbdoo/zpl.py       label rendering + raw TCP printing
  cbdoo/gantry.py    bin -> G-code, FluidNC client, fake gantry
  cbdoo/service.py   LineService: one call per station, hardware injected
  cbdoo/api.py       FastAPI: REST for stations, WebSocket for tablets
  cbdoo/sim.py       runs a whole simulated production day
  web/fill.html      filling tablet
  web/ship.html      expedition bench: laptop only, owns scanner + pedal + camera
  web/view.html      expedition tablet: read-only mirror, no devices
  web/devices.html   install check: scanner suffix, pedal key, camera, LAN address
  desktop/*.bat      double-click launchers for the expedition laptop
  firmware/station17/ ESP32 cycle controller
  tests/             221 tests
```

Verified:

```
209 passed
```

and a simulated 130-order Monday:

```
printed 209 · misprint 1 · rejected 11 · reworked 8 · sealed 205 · sorted 205
waves 2 · shipped_orders 122 · blocked_orders 7 · invariants_ok True
```

The simulator is the important piece. No hardware has been bought, so the only way to
know the logic is right is to push a synthetic day through it and check invariants: no
pouch advances without a tare, nothing ships underweight, no parcel ships with an
unscanned extra, no 50/100 g pouch enters the automated flow. Those four assertions run
on every simulated day.

### Run it

```bash
cd software && pip install -r requirements.txt && python -m pytest tests -q
```

```bash
python -m cbdoo.sim --orders 130 --seed 7 -v
```

```bash
uvicorn cbdoo.api:app --host 0.0.0.0 --port 8000
```

Then the tablets point at `http://<pc>:8000/fill` and `/ship`. There is no app to
install and no APK to sign: Fully Kiosk opens a URL.

---

## 4. What I deliberately did not build

Each of these is blocked on a fact I do not have. Writing them anyway would produce code
that looks finished and is wrong in a way nobody notices until a customer does.

| Not built | The missing fact |
|---|---|
| ~~**n8n WooCommerce workflow**~~ | **Answered and built 2026-09-11** by reading the live shop: size is the `pa_quantite` line-item meta (`"20-grammes"`), variety is the decorated line-item name. Built as a poller in `cbdoo/woo.py` rather than an n8n workflow, because the line PC has no inbound route from the internet and pulling needs neither a tunnel nor a second daemon. |
| ~~**Carrier label printing**~~ | **Answered 2026-09-11 by reading the live shop: the accounts already exist and the labels are already made.** Colissimo (La Poste `lpc` plugin), Chronopost (own plugin + REST namespace) and GLS are all live; 13 of 14 completed orders sampled already carried a parcel number issued by the carrier. Calling a carrier from here would book the SAME parcel a second time, so `cbdoo/carrier.py` only ever reads. The one real gap is that the WooCommerce REST API does not expose the stored label file: `software/wordpress/cbdoo-label-endpoint.php` closes it (add `&probe=1` and it reports where it looked and what it found), and the plugin's label format must be set to ZPL. **Wired 2026-09-11**: set `CBDOO_WOO_URL` and `CBDOO_LABEL_TOKEN` and the real label prints on the bin scan with no code change; `python -m cbdoo.carrier check <order>` proves it before a parcel is packed; a failed fetch prints the placeholder carrying the reason rather than printing nothing, and both screens say `ÉTIQUETTE PROVISOIRE` so a parcel cannot ship on unquestioned paper. |
| **A4 delivery note** | ~~The commercial and legal template.~~ **Decided 2026-09-09: not printing one.** 6 s per parcel and an A4 printer, for a second copy of an invoice the shop already emails. If B2B needs a *bon de livraison*, batch-print per trolley, not per parcel. |
| **Scale protocol byte formats** | Parsers for KERN, Radwag and G&G are written from their documented protocol families, not from bytes off a real unit. `python -m cbdoo.scales capture COM3 --seconds 30` dumps the real lines; paste ten into `SAMPLES` and the tests confirm it. Budget 20 minutes, not a day. |
| **FluidNC machine config** | Steps per mm, homing direction, soft limits. These come from the built frame. |
| **Block 1 paddle firmware** | The motor and rail are not chosen. The logic is trivial once they are: step to the tray for the active run, and only when `run_boundaries()` says the run changed. That function already exists and is tested. |
| **WLED bin mapping** | Which LED index is bin A1. Physical wiring order. |
| **ZPL label layout** | Stock dimensions, Karol's design, the CBD legal text block. The generator works; the coordinates are placeholders expressed in mm so relaying out is arithmetic. |
| **Remote double-check page** | ~~Where parcel photos live~~. Answered 2026-09-09: `data/photos/<order>.jpg`, served at `/photos/<order>.jpg`. The page itself is now an afternoon whenever Catherine needs it. |
| **Station 17 timings** | Settle window, cylinder strokes, gate pulse. Guesses, marked `CALIBRATE` in the sketch. Bring it up with the pusher disconnected. |

---

## 5. Five things the software work surfaced

These change decisions, so they are worth reading even if the code is not.

**1. 110 bins is smaller than a 130-order Monday.**
Every order needs at least one bin. The call log settled on 110 bins (11x10) against a
documented Monday peak of about 130 orders. Those numbers cannot both hold at once, so
the matrix is not a day's storage, it is work in flight: bins have to empty and refill.
The simulator clears a 130-order day in **two waves**. The software now allocates in
waves and reports a backlog rather than silently dropping orders. What this needs from
the floor: shipping has to keep pace, or the line stalls waiting for a free bin. If
Lukas wants one wave, the matrix needs about 130 bins after all.

**2. Only print labels for orders that have a bin.**
Printing ahead of allocation manufactures pouches the gantry cannot deliver, which all
end up in the rework bin. Before this rule the 130-order simulation put 36 pouches in
rework. After it, zero. Free fix, and it only exists because the simulation ran.

**3. The 1 g format cannot run yet.**
The 30-bag tare test covers 4, 10, 20, 50 and 100 g. There is no 1 g sample, so the code
raises rather than guessing a constant that would go straight into a customer's net
weight. Already flagged as open item #4 in the call log; it is now a hard block in
software, not a footnote.

**4. Call log §9 as literally written would break parcel pickup.**
"Assign that pouch's drop to a reserved front-row bin" splits a live order across two
bins mid-flight, and the shipping table depends on one bin being one order. Implemented
instead: small orders get front rows at allocation time, since a one-pouch order
completes almost immediately and that is where walking is actually saved. Same benefit,
no split. Flagging rather than silently substituting.

**5. Dropped MQTT from the stack.**
The BOM planned Mosquitto between the PC and the tablets. At 300 pouches a day with one
PC and two tablets, the WebSocket FastAPI already provides carries the same messages
with one less daemon to install, monitor and restart. Add the broker the day a third
independent subscriber shows up. Saves nothing in money and a real amount in things that
can be broken at 8am on a Monday.

---

## 6. Sequencing

The software order follows the hardware purchase order already in the BOM, so nothing
waits on anything it does not have to.

**Now, no hardware needed.** Already done: domain logic, database, verdicts, bin
allocation, both tablet apps, the simulator, the WooCommerce intake, the expedition
bench end to end, 221 tests. Nothing is left in this bracket: what remains needs either
the real devices on the bench or three actions inside WordPress (item 11 below).

**Week 1, as the first units land.** Capture 30 seconds from whichever scale arrives and
finalise the parser. Print a real label and check the QR reads off glossy film at 15
degrees off perpendicular; adjust magnification if not. Run the filling tablet against
one real scale.

**Week 2 to 3, station 17 prototype.** Flash the ESP32, bring the cycle up with the
pusher disconnected, calibrate the settle window against the real Radwag, then connect
the pneumatics.

**Then, gantry.** Write the FluidNC config against the built frame, map WLED indices to
bin ids, run the sorting prototype on the ACRO 1515 before scaling to 2.7 x 2.0 m.

**Last, the printouts.** Delivery note template and carrier label integration. They are
last because they are the only components where a wrong guess costs a reprint rather
than a wrong parcel.

---

## 7. Known defects, found by reviewing the code after writing it

Two of these correct claims made in the first version of this document.

**A. The filling tablet's feedback loop is not closed. Blocking.**
`web/fill.html` enables its VALIDER button only when it receives a `fill.verdict`
message, and nothing publishes one: the scale bridge emits `scale.reading` and
`scale.settled`, and `fill_verdict()` is only reached by an explicit POST to
`/station/fill/live` that nothing makes. The simulator misses it because it calls
`svc.fill_verdict()` directly in Python rather than going through the event flow. On
real hardware the button would never enable.

Underneath it is a design gap, not a wiring bug: `fill.html` models **one** active pouch
while the station has **four** scales. The right fix is a per-scale pouch slot, and the
layout needs 20 minutes with Lucho at the real bench rather than a guess from here. Not
patched for that reason.

*Amended 2026-09-11, after testing the packaged binary over real HTTP rather than
reading the code.* The break is one link earlier than described above, and worse.
**`LineService.attach_scales()` is never called from anywhere** (`grep -rn attach_scales
--include=*.py` returns only its own definition). So no bridge thread ever starts, and
the whole chain is dead from the first link: no `scale.reading` reaches `fill.html`, so
its four scale cards stay on `—` forever; `GET /scales` returns `{}`; and `GET
/scale/1` returns `-1`, which the station-17 firmware treats as a reject **every
cycle**. Confirmed against the running exe, not inferred. The simulator stays green
because it calls `svc.fill_verdict()` directly in Python and never touches the HTTP or
event path at all, so it cannot see any of this. The fix still needs the same bench
visit (which COM port, which protocol, which scale is which), so it stays unpatched,
but "the VALIDER button will not enable" understates it: **the filling station does not
function on real hardware at all.**

**C. Found 2026-09-11 by end-to-end testing the packaged exe. All three fixed.**

None of these were visible from the source or from the test suite; each needed the
real binary answering real HTTP with the hardware absent, which is the state the bench
will actually be in on day one.

| What happened | Why it mattered | Fix |
|---|---|---|
| `devices.html` section 5 painted **"Serveur injoignable"** over a check that had just succeeded | `mark()` dereferenced `#f-net`, which that check does not have. The `TypeError` was swallowed by the page's own `.catch()`, which then ran the failure branch. The installer sees "server unreachable" while the server is fine and the tablet URL it just computed is thrown away | `mark()` returns early when a check has no fix line |
| Every endpoint returned **HTTP 500 with a raw traceback** when the `data\` folder did not exist | The app depended on `start-expedition.bat` having created it. Run the exe any other way, or put it somewhere it cannot write, and the whole station is dead with no readable cause | `db.connect()` creates its own parent folder, as `save_photo()` already did |
| Printing with no printer reachable returned **HTTP 500 after a 5 s socket timeout** | The 500's HTML body then broke the page's `await r.json()`, so the operator got a JSON parse error rather than "check the printer". The gantry path already handled the identical failure mode correctly; printing did not | `StationError` → 409 with the address to check. Nothing advances status in `print_queue()`, so a refusal wastes no labels and the same queue reprints |

Two regression tests cover the print path. The `devices.html` and `db.connect` fixes
are covered by the end-to-end run, not by pytest: neither is reachable from the source
with fakes injected, which is exactly why they survived 102 passing tests.

**B. A misprinted or rejected pouch strands its whole order. Blocking.**
`order_progress()` counts every pouch of an order in `total` but only SORTED and SHIPPED
in `done`, so an order containing a MISPRINT or REJECTED pouch can never satisfy the
shipping gate. There is no reprint path anywhere in the system.

This is the real cause of the `blocked_orders` figure in the simulator, which the first
version of this document described as "correctly refused". That was wrong. The refusal
is correct; the absence of any way to recover is not. A reprint needs a decision first:
does the replacement pouch reuse the original QR, or get a new sequence number? Reusing
it keeps the order arithmetic simple but breaks the "one QR, one physical pouch"
guarantee the traceability log depends on. Recommend a new sequence plus a
`replaces` column. Not implemented pending that call.

**C. Fixed in this pass.**

| Defect | Was | Now |
|---|---|---|
| `parse_generic` reported *stable* for any line not starting with `?`, contradicting its own docstring | a moving reading could be accepted as settled and the pouch passed | defaults to unstable; `StableLatch(require_flag=False)` covers scales with no stability marker |
| 1 g pouches were queued, binned and printed, then raised an uncaught `MissingTareSample` at the scale (HTTP 500) | wasted label, stalled order, unreadable error | held at composition via `is_runnable()` and reported in `session["held"]`; the station also refuses readably as defence in depth |
| Bin spill divided by a hard-coded 3 points/pouch instead of `FORMAT_POINTS` | an order of 1 g pouches spilled after 4 instead of 12 and could run past its own allocation | uses the same points `allocate_bins()` sized the order with |
| Importing `cbdoo.api` opened the database | a stray `cbdoo.db` appeared in whatever directory ran a test or script | connection is lazy |
| Dead `if/pass` branch in `confirm_fill` | noise implying a special case that the state machine already handles | removed |

Test count went from 79 to 82; the three new ones pin defect C so it cannot come back.

**D. Fixed 2026-09-09, when the expedition hardware arrived.**

Two defects, both only visible once there was a real bench to point at.

| Defect | Was | Now |
|---|---|---|
| `ship.html` built the photo as a data URL and set `photo = "photos/<order>.jpg"`, a filename it invented. Nothing was ever uploaded. | "photo taken" was a claim the server had no way to check, and the file it named did not exist. The parcel photo, the one artefact that settles a contents dispute, was fiction. | the pedal uploads the JPEG to `POST /ship/photo/{order}` as a raw body; the server checks the magic bytes, writes `data/photos/<order>.jpg` and serves it back at `/photos/<order>.jpg` |
| The gate was on the carrier label, and no photo was required to ship. | A parcel could reach SHIPPED unphotographed, which is exactly the case you need the photo for. | `can_ship()` requires the photo file to exist. The label is free to print early; **nothing becomes SHIPPED without a picture.** Enforced server-side, so bypassing the page does not bypass the rule. |

The photo test is `Path.exists()` rather than a column, so it survives a service restart
mid-batch, needs no migration, and cannot drift out of step with what is on disk. The
simulator now presses a stub pedal on every parcel, so the gate is exercised on the one
path that runs a whole day end to end rather than only in unit tests.

**One thing the hardware decided for us.** All three devices are plugged into the
laptop, so the bench page has to run there: `getUserMedia` requires a secure context,
`http://localhost` is one and `http://192.168.x.x` is not. A tablet loading `/ship` over
the LAN would have got a silent black rectangle. Hence `/view`: the tablet is a mirror,
not a second operator position. Setup: `docs/EXPEDITION_SETUP_GUIDE.md`.

## 7b. The shop sells sizes the line was never designed to run

Found 2026-09-11, the moment real orders could be read instead of imagined.

> **Corrected the same day, and the correction matters more than the finding.** None of
> the automated line is built. Work starts at the expedition table and the bins are
> filled by hand, so **a 2 g bag is not a problem: a human puts it in the bin like
> every other bag.** Everything below is a question for whenever the filling line is
> actually built, not a blocker on anything being deployed. What it did expose is real
> and is fixed: the shipping gate counted pouches the LINE had produced, which in a
> world with no line is always zero, so it refused every parcel. The gate now counts
> what the ORDER calls for against what a human has ticked off (`db.order_progress`).

The line is built around **1, 4, 10, 20 g automated** and **50, 100, 200 g manual**.
The shop's own `pa_quantite` attribute offers far more than that. By how many products
carry each term:

| Size | Products | On the line today |
|---|---|---|
| 1 g | 430 | automated, but **no tare sample**, so held |
| 2 g | **206** | **not configured** |
| 4 g | 436 | runs |
| 10 g | 433 | runs |
| 20 g | 436 | runs |
| 50 g | 424 | manual XL |
| 100 g | 419 | manual XL |
| 12 g | 57 | **not configured** |
| 3 g | 45 | **not configured** |
| 8 g | 38 | **not configured** |
| 200 g | 23 | manual XL |
| 5 g | 21 | **not configured** |
| 6 g | 20 | **not configured** |
| 0,5 g | 9 | **not representable**: `format_g` is an integer |
| 7, 11, 14, 15, 16, 40, 80 g | 1-4 each | **not configured** |

Measured against a sample of 40 real orders (129 pouch lines), that leaves **74 pouches
printable, 10 manual XL, and 48 held**. Roughly **a third of real pouch volume cannot
run**, and nine orders out of twelve in a single morning's pull contained at least one
held pouch.

Two different problems are stacked here, and they have different owners:

1. **1 g is held for a tare sample.** Already known, already costed: weigh 30 empty
   bags, paste the numbers into `TARE_STATS`. Twenty minutes, no decision required.
2. **2, 3, 5, 6, 8, 12 g are not configured at all.** This is a question for Lukas and
   Michal before it is one for me: does a 2 g doypack physically run through the same
   filler, feeder and sealer, and is its tare stable enough to weigh? If yes, each one
   is a tare sample and one line in `AUTOMATED_FORMATS`. If no, they join the manual
   path with 50/100 g. **Nobody can answer that from a keyboard.**

Until it is answered the software does the safe thing rather than the convenient one:
every unrunnable pouch is imported, held, named in `GET /held` with its size and the
reason, and **counted by the shipping gate**, so the parcel cannot leave without it.

### The bug this uncovered

Before 2026-09-11 a size in neither list matched neither branch of `compose_session`:
no pouch was printed, and nothing was reported. `can_ship()` then counted rows in the
`pouches` table, so the pouch that was never printed was invisible to the gate too.
**The parcel passed every check and shipped short**, on about 15% of line items, with
no trace anywhere. Fixed in two places: composition reports every unrunnable size by
name, and the gate now counts what the *order* calls for rather than what happened to
print. Both directions are covered by tests that fail if either fix is reverted.

---

## 8. Open items

For Lukas, added to the five already open from the call log:

6. **110 bins versus the 130-order peak.** Two waves per Monday, or 130 bins?
7. **Front-row assignment.** Confirm "small orders get front rows" instead of splitting
   an order's last pouch into a reserved bin (§5.4 above).

For Karol / Michal:

8. **Label stock dimensions and the front-label design**, including the legal text block.
9. ~~**How a WooCommerce product encodes variety and gram size.**~~ **Answered
   2026-09-11** from the live store, and component #1 is built. But reading the real
   catalogue raised a bigger question in its place, below.

10. ~~**Is there a thermal printer on the expedition bench?**~~ **Answered
    2026-09-09: yes, they have had one for a while.** `zpl.send_to()` now takes one
    target string covering both wirings: `tcp://<ip>:9100` for a network printer,
    `windows:<queue name>` for a USB one (RAW, so the driver cannot rasterise the ZPL
    into a picture of itself), plus `file:<path>` for bring-up. `python -m cbdoo.zpl
    printers` lists the queue names and `... test --to <target>` prints one label.
    `CBDOO_PRINTER` replaces `CBDOO_PRINTER_HOST` / `_PORT`.

11. **The three WordPress actions for the carrier label. PARKED 2026-09-11 until the
    bench passes its acceptance run against the real scanner, pedal, camera and
    printer** (`docs/EXPEDITION_SETUP_GUIDE.md` section 8). Nothing here is unknown;
    turning a live shop on while the bench hardware is still unproven would just mean
    debugging two things at once. When it is time, paste
    `software/wordpress/cbdoo-label-endpoint.php` into Code Snippets, define
    `CBDOO_LABEL_TOKEN` in `wp-config.php`, set the Colissimo plugin's label format to
    ZPL. Not a decision, and nothing on the bench changes when it lands: two
    environment variables and a restart. It is the last thing between the expedition
    bench and full production.

Not blocking anything tonight: the 1 g tare sample (component already refuses that
format). Photo storage is answered (§4).
