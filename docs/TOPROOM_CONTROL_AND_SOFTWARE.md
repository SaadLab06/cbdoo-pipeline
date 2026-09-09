# TOP ROOM — how the machines talk to each other, and what software runs it

Written 2026-08-17, after Saad + Lukas agreed the top room. **Bags lie FLAT everywhere
(130 × 225 × 6 mm for the 20 g), mouth toward the far wall; see §8 for what that forces.** Companion to
`docs/plans/2026-08-15-topstage-CLOSEOUT.md` (design), `docs/GANTRY_BUY_AND_SETUP.md`
(gantry BOM) and `software/SOFTWARE_PLAN.md` (what code already exists). Nothing here
is a new architecture — it is the station-17 pattern that is already written in
`software/`, applied to the whole top room.

---

## 1. Four boxes, one brain

```
                 WooCommerce ──► n8n ──REST──►┐
                                              │
   tablets (fill / ship) ◄──WebSocket──►  PC  ◄──USB/RS232── 0.01 g balance
                                    (FastAPI + SQLite)
                                       ▲          ▲
                              HTTP/WiFi│          │telnet (G-code)
                                       │          │
                                  ESP32-A     ESP32-B (FluidNC on MKS DLC32)
                             belts, pushers,   X-Y gantry + bucket servo
                             photo-eyes, QR
```

| Box | What it is | What it decides | What it never does |
|---|---|---|---|
| **PC** | the same PC that already runs `cbdoo.api` (FastAPI + SQLite) | pass/fail weight, which bin, pouch status, order progress, logs | touch a wire |
| **ESP32-A** | one board in the cabinet, same firmware pattern as `firmware/station17/` | the *reflexes*: photo-eye → stop belt → scan → ask PC → push | judge a weight or pick a bin |
| **ESP32-B** | MKS DLC32 running FluidNC (off-the-shelf CNC firmware) | nothing — it executes G-code lines it is sent | know what a pouch is |
| **n8n** | already in the plan for order intake | composes the batch (which orders, which bins) | talk to any machine |

Star topology: everything talks to the PC, nothing talks to each other. Add a box later
(bin LEDs, remote double-check) and it plugs into the same star.

**Why the brain is the PC and not the ESP32:** a tolerance change is a config edit,
not a reflash of a board bolted inside a cabinet. And the ESP32 fails closed: if the
network drops, the pouch is flagged FAIL and the gantry puts it in the reject cell — it never gets a "PASS" it did not earn.

---

## 2. Physical wiring — three kinds of wire

| Wire | Carries | From → to |
|---|---|---|
| **24 V I/O** | photo-eyes (NPN, 24 V) in; stepper drivers, relays out | field devices ↔ ESP32-A / DLC32 |
| **Serial** | balance weight stream (RS232→USB); NT-90 QR (UART or USB) | balance → PC; NT-90 → ESP32-A UART (or PC USB, either works) |
| **Network** | HTTP (ESP32-A ↔ PC), telnet G-code (PC → FluidNC), REST (n8n → PC), WebSocket (tablets) | one WiFi AP or a €15 switch; PC on a fixed IP |

Everything a human touches (E-stop, START, stack light) is 24 V hardware into ESP32-A;
the E-stop *also* breaks the stepper-driver enable line directly — not through software.

Photo-eye inventory (top room): PE1/PE2 row-full at the load spot · PE3 bag at main-belt
end (stop + scan position) · PE4 bag on pan · PE5 bag landed on the plate before the
sealer · PE5b mouth edge at the guide rail · PE6 sealer infeed clear · PE7 sealer nose "bag
exited" · PE8 "bag in bucket". Nine, plus spares.

---

## 3. One bag, start to finish — who says what to whom

Times are the design numbers (balance settle is the pace-setter at ~5.5 s/bag).

| # | Physical event | Message | Who decides |
|---|---|---|---|
| 0 | Worker loads 4 flat bags per row, bottom toward them, presses START | ESP32-A: `POST /session/start` | PC checks the batch is composed and the gantry is homed |
| 1 | Buffer belt indexes a row onto the main belt (nose transfer) | none — ESP32-A local | ESP32-A |
| 2 | Bag reaches main-belt end, **PE3** → belt stops | none | ESP32-A |
| 3 | NT-90 reads the QR (bag stationary) | ESP32-A: `POST /station/arrive {qr}` | PC: known pouch? → replies `ok` + **pre-tells the gantry** its target bin (lookahead ~25 s) |
| 4 | P1 pushes the bag (on its **bottom edge**) across the main belt onto the balance pan, **PE4** | none | ESP32-A |
| 5 | 2 s settle | ESP32-A: `GET /scale/check` → grams (balance is on the PC's serial port, `scales.py` bridge) | PC |
| 6 | verdict | ESP32-A: `POST /station/doublecheck {qr, grams}` → `PASS` / `FAIL` | **PC** (`domain.py` tolerance table; logs weight; status → WEIGHED_OK / WEIGHED_REJECT) |
| 7a | FAIL → nothing mechanical happens here (P2 dropped 2026-08-18): the PC keeps the verdict against the QR and will send the gantry to the **reject cell** in step 10 | none | PC |
| 7b | PASS or FAIL → **P3** (300, behind the balance) pushes the bag (side seam) off the pan onto slope 2; it slides onto the sealer pan between the printed L/R guides, **PE5** (bag on the pan); **P5** (100, hanging over the main belt) pushes the bottom edge until **PE5b** (mouth edge on the guide, 22 mm over the band line) → firmware drops P5's lines (mid-stroke stop); no PE5b within the timeout → retract, retry twice, then feed anyway and mark for the reject cell | none | ESP32-A |
| 8 | (before the sealer part of the stroke) wait for **PE6** clear AND bucket parked | ESP32-A: `GET /gantry/ready` (or the PC piggy-backs `sealer_go` on the verdict reply) | PC knows where the bucket is. No "sealer ready" term — the FR-900 is on and hot all shift (§6) |
| 9 | **P4** (100, table side of the pan, L-bar on the side seam) pushes the bag onto the FR-900 belt, mouth edge already on the band line; the FR-900 belt drags it in | none | ESP32-A |
| 10 | Bag exits the nose (**PE7**), drops into the bucket (**PE8**) | ESP32-A: `POST /station/seal {qr}` | PC: status → SEALED, then immediately sends the gantry `move_to_bin` G-code over telnet |
| 11 | Gantry: X-Y to the bin, dwell 0.3 s, servo dumps 110°, returns to park | PC polls FluidNC `?` until `Idle` | FluidNC executes; PC marks SORTED, sets bucket = parked |
| 12 | Next bag may enter the sealer (step 8 gate opens) | — | — |

Two things worth noticing:

- **The lookahead is free.** The QR is read at step 3, the bag reaches the bucket at
  step 10, ~25 s later. The gantry only needs ~4 s mean / 7 s worst per bin round trip,
  so it is always parked when the bag drops. No speed engineering.
- **The pouch is a database row.** `PRINTED → … → WEIGHED_OK → SEALED → SORTED` is
  enforced in `domain.py`; a bag physically cannot reach `SEALED` without a `WEIGHED_OK`
  event, whatever the boards do. Same rule as downstairs.

---

## 4. Interlocks and what happens when something goes wrong

| Case | Behaviour | Where |
|---|---|---|
| QR no-read (2 tries) | sealed and sent to the reject cell (the gantry knows no target → reject cell); status stays FILLED → cut below the seal and topped up downstairs | ESP32-A + PC |
| PC unreachable | bag is sealed and parked in the reject cell (fail closed) | ESP32-A |
| Door opened (optional reed switch, added 2026-08-18 — the room has a door) | belts + gantry pause, START resumes | ESP32-A |
| Weight FAIL | sealed, reject cell (P2 + tray dropped 2026-08-18) | PC verdict |
| Bucket not parked | bag waits on the sealer pan (P4 held) | PC gate |
| PE8 never sees the bag after PE7 | line pauses, amber lamp — bag fell outside the bucket | ESP32-A |
| Lost steps on the gantry | closed-loop X driver + `$H` re-home at every batch start | FluidNC |
| Balance drift | auto-zero whenever PE4 says the pan is empty | ESP32-A + PC |
| E-stop | hard-wired: driver enable + pusher power; software just notices | wiring |

---

## 5. What already exists in `software/` and what is new

Existing, reused as-is:

| Piece | File | Note |
|---|---|---|
| Verdict engine, tolerances, state machine, bin allocation | `cbdoo/domain.py` | table geometry constants must change to the 22 × 5 table (pitch 165 × 250, park at X 1815 / **Y 1875** (2026-08-17 flat-bag correction)) |
| Balance bridge (serial → `GET /scale/{name}`) | `cbdoo/scales.py`, `api.py` | one 30 s capture from the real Radwag/Kern to pin the parser |
| `POST /station/doublecheck`, `/station/seal`, `/station/sort` | `cbdoo/api.py`, `service.py` | unchanged |
| Bin → G-code, FluidNC telnet client, `home()`, `park()` | `cbdoo/gantry.py` | `_dump_lines` uses M62/M63 digital out; with a servo on the DLC32 use FluidNC's `M3 Sxxx`/`M5` on a PWM pin instead — one function |
| ESP32 station firmware (HTTP pattern, CALIBRATE block) | `firmware/station17/station17.ino` | becomes ESP32-A: same skeleton, more pins (belt steppers, P1–P4, PE1–PE8, NT-90 UART) |
| n8n → `POST /orders`, `POST /session/compose` | `api.py` | unchanged; still blocked on the WooCommerce product mapping |

New (small):

1. `POST /station/arrive {qr}` — the lookahead hook (PC pre-computes the bin, returns `ok`/`unknown`).
2. `GET /gantry/ready` — "bucket parked" flag (PC sets it after FluidNC reports Idle at park).
3. FluidNC machine config for the real axes (steps/mm, homing, soft limits) — written on the built frame, half a day.
4. ESP32-A firmware = station17.ino + belt indexing + 4 pushers + 8 PEs; every timing in a `CALIBRATE` block, brought up with the pushers disconnected first.

Nothing else. The tablets, order logic, shipping and printing are untouched.

---

## 6. FR-900 facts that matter for S4/S5 (checked 2026-08-17)

Published specs for the vertical FR-900 (values vary a little by reseller):

- Seal centre height above its conveyor: **145–290 mm** adjustable → a 225 mm bag
  sealed ~10 mm below the top edge (seal centre ≈ 215 mm) fits with margin. Set once.
- Conveyor: PTFE belt **~100 mm wide**, max load 3 kg, runs continuously at 6–12 m/min
  (100–200 mm/s), same motor as the bands → the moment the bag's base touches the belt
  it is carried. So P4 must push the bag **fully** onto the belt in one stroke; half-on
  drags and rotates it.
- The bag's base is ~70 mm deep (20 g worst case) → centred on a 100 mm belt is fine,
  which is what the alignment rail + V-mouth guides do.
- Seal width 6–15 mm, 0–300 °C digital controller, ~500–700 W, ~860 × 420 × 365 mm.
- No external I/O on the temperature controller — and none is needed. **Decided 2026-08-18
  (Saad): no thermocouple, no relay K1.** The FR-900 holds its own setpoint and runs
  non-stop, so it stays plugged into its own wall socket. The earlier design had K1
  switching the sealer off nightly, which is the only reason a "is it hot again?" sensor
  was ever needed — the relay created the problem the thermocouple solved. Removing both
  also spares 5–10 min of warm-up per cold start and thermal cycling of the PTFE bands.
  The residual risk (a cold seal nobody notices) is covered by the FR-900's own 0–300 °C
  display in front of the worker who is already double-checking there, and by the fact
  that an unsealed doypack stays visibly open at the nose.
- Bench test still owed: an open, standing 20 g bag on the short slope and into the
  V-mouth. If it leans, the fix is a lower slope angle and a PTFE face, not a belt.

Sources: [MJ Equipment FR-900V](https://www.mjequipmentexpress.com/continuous-band-sealing-machines/heat-sealer-bag-sealer-fr900-vertical),
[VEVOR FR-900 vertical](https://www.vevor.com/sealing-machine-c_10462/stainless-steel-fr900-vertical-horizontal-110volt-continuous-band-bag-sealer-p_010456157195),
[FactoryPure FR-900](https://factorypure.com/products/vevor-continuous-band-sealer-fr-900-vertical-automatic-sealing-machine-with-temp-control-new).

---

## 7. Pushers: electric, no compressor — and never on the mouth

Rule that shapes the whole corner: a flat doypack can be pushed on its **bottom edge**
or its **side seams**, never on its **mouth edge** (two layers of film, ~0.4 mm — the
edge buckles under the ~0.15 N it takes to slide the bag; real machines never do it).
So bags travel with the mouth toward the far wall from the load spot onward ("bottom
toward you" when the worker loads), P1 pushes toward the far wall (bottom edge), the
fork pushes left/right (side seams), and the sealer's bands are on the far-wall side.

| Pusher | Stroke | Type |
|---|---|---|
| P1 main belt → slope 1 | 300 mm, toward the far wall (bottom edge) | 24 V rod actuator, BTS7960 H1, MCP #2 GPB0/1, end to end |
| P3 pan → slope 2 | 300 mm, toward the sealer (side seam) | 24 V rod actuator, H3, GPB2/3, end to end |
| P5 mouth to the guide | 100 mm, toward the bands (bottom edge) | 24 V rod actuator hanging over the main belt, H5, GPB6/7, extend until PE5b then lines off |
| P4 sealer pan → FR-900 belt | 100 mm, toward the sealer entrance (side seam, L-bar) | 24 V rod actuator on the table side, H4, GPB4/5, end to end |
| ~~P2 reject~~ | — | dropped 2026-08-18: fails are sealed and the gantry drops them in the reject cell |

The compressor was in the list only because pushers were assumed pneumatic. Open bags
want slow, smooth strokes; electric slides do it natively off the same drivers/PSU as
the belts. Section S7 is deleted.

## 8. Mouth alignment at the sealer ("track the position") — how it is guaranteed

1. **Orientation** is fixed by the worker's loading rule and never changes: the nose
   transfer keeps it, P1 and the fork move the bag without rotating it, and on the pan
   the bag's centre line is already the sealer's centre line (both at 3125 mm from the
   door wall). After the pan the bag never moves toward or away from the far wall.
2. **Registration** is mechanical, not measured: on the dead plate a converging guide
   rail on the mouth side takes the mouth edge from wherever it landed (±10 mm) to
   exactly the band line — a 22 mm overhang past the FR-900 conveyor edge into the
   bands — the same thing the infeed guides on any band sealer do. Bag heights differ
   (145 / 185 / 225 for 1-4 / 10 / 20 g) which is why the **mouth** edge is registered,
   not the bottom.
3. **Confirmation** is a photo-eye (PE5b) looking along the rail line: if the mouth edge
   is not against the rail before the sealer part of the stroke, the fork backs off
   50 mm and re-pushes; twice → reject, event logged. Cost €5, one input.
4. **Hold**: the FR-900's PTFE belt then owns the bag (a flat bag lying on a running
   belt is dragged in straight); the head's own guides finish the job. Aisle-side
   overhang of the bag rides on a small dead plate along the FR-900 belt.

FR-900 facts still hold (§6); horizontal use, bag flat, seal 6–15 mm wide, band line
~20 mm in from the bag's top edge — set the guide rail's end position once with a real
bag and it stays.

Room sketch with all of this placed: `png/TR-7_Room_Sketch.png`; buy list:
`docs/TOPROOM_PRODUCT_LIST.md`.
