# HANDOFF — 2026-08-08 — final bin solved, sealing is next

Written at the end of the session so a fresh session can pick up cold.
Read this first, then `3d/explainers/bin_options.scad` if you need the geometry.

---

## TODO FOR THE NEXT SESSION — these two, in this order

1. **How does the arm pick up the doypacks and put them in the sealer?**
2. **Can our own custom 2D vision system work?**

Also carried over, not urgent: a summary document for Lukas covering all three
stations (double check / sealing / final bin). Saad asked for it, then said skip
it for now. It should mention that he has already contacted the table suppliers,
and that if the supplier quote is too high we build a custom solution.

---

## What Lukas and Saad agreed this session

- **Sealing and final bin are now ONE system, ONE block.** They were separate before.
- Between double check and the robotic arm there may be **our own trained 2D vision
  system**. This is a new possibility, not a decision.
- **From double check to sealing, bags are pushed by a belt to a PAN, and the arm
  picks from the pan.** This supersedes the guide-rail + hard-end-stop lane that was
  designed on 2026-08-07. The pick point is now a pan. That is exactly why TODO #1
  is the next question.
- The final bin is the slowest station, and a gantry would be "super slow."

---

## The final bin — SOLVED as an architecture, open on procurement

### Saad's idea, and it is a good one

Instead of moving the bag to the bin, **move the bin to the bag**. Bags fall from
the sealer onto a belt that runs *along* the bin table with **several drop points**,
not one. A bin drives to its nearest drop point.

Industry name he found: *modular omnidirectional matrix conveyor table*.

### The insight that actually makes it work — keep this, it survives every option

**Predictive, not reactive.** The QR is read upstream (at double check), so the system
knows the destination **8–20 s before the bag lands** and pre-positions the bin during
the seal. This turns bin speed from a specification into a non-issue. It applies to a
EUR 50k matrix table and to a EUR 500 rail identically. **This is the durable part of
the design.**

### Why bins and not bags — confirmed by a vendor spec, not opinion

cellumation's published minimum conveyable object is **150 × 150 × 1 mm and 100 g**.
Our doypacks are **6–115 g** — *below* the minimum. Our bins are well above it.
An omni table physically cannot move our bags. It can move our bins.

### Hard numbers, all calculated and mutation-tested this session

| | |
|---|---|
| South row usable | **7,900 mm** (wall clearance 100 → toilet starts at 8,000) |
| minus B3 check + seal | −3,000 |
| **Free for the bin station** | **4,900 mm** |
| **Max depth** | **1,100 mm** — LOCKED by the 900 mm walkway. This cannot move. |
| Bin (canonical, `3d/engine/params.json`) | 150 W × 200 D × 118 H, lip 45 |
| One slot with clearance | 0.039 m² |

Bin count vs table length (20% of slots kept empty so a bin can shuffle out):
60 → 2,624 mm · 80 → 3,499 · **90 → 4,024** · 100 → 4,374 · 110 → 4,899 (1 mm spare) ·
120 → does not fit.

**Floor cost, must be said to Lukas:** the vertical rack does 117 bins in 2.52 m².
A flat table does 110 in 5.39 m² — **+2.9 m², 18% of the whole 30 m² warehouse.**

### THE question that decides the machine size, and it is software not hardware

Simulated 110 orders / 600 pouches / 200 runs, fixed seed:

| arrival sequence | bins that must be live at once |
|---|---|
| **Fully random** (batched by strain upstream) | **101–110, avg 106** |
| Wave of 30 orders | 30 |
| **Wave of 20** | **20** |
| Wave of 12 | 12 |

A bin is open from its first pouch to its last. Saad spotted this: **a bin fills over
many trips, not one.** So random arrival means every bin is live all day.

**Wave-picking in n8n turns a 106-bin machine into a 20-bin machine.** The bill is
~6× more strain changes at B2.

> ### ★ THE ONE MEASUREMENT THAT DECIDES A FIVE-FIGURE PURCHASE
> **Time a strain changeover at B2 with a stopwatch. Ten readings.**
> Under 1 min → waves are free, build the small machine.
> Over 2 min → waves are dead, build for 110.
> **B2's real throughput and changeover time have NEVER been recorded on this project.**

---

## The four routes for the final bin

### Route 0 — keep the existing gantry, EUR 1,650
The X-Z gantry over the 117-bin vertical rack. Cheapest, smallest footprint.
**Its unproven step is the reason we are looking elsewhere:** it must slide a limp bag
through a 139 mm front opening, and our own notes still say that must be bench-proven
with a 1 g bag before fabrication.

### Route 1 — buy an omni matrix table. QUOTES REQUESTED, awaiting reply.
**Only cellumation's published minimum accepts our bin as-is.**

| vendor | published | verdict |
|---|---|---|
| **celluveyor** — cellumation, Bremen DE | min 150×150×1 mm / 100 g; 400 kg/m²; 1.15 m/s; needs 300 mm build height + 100 cabling | **only confirmed fit**; true cell matrix |
| **F-RAT-NX75** — Itoh Denki Europe, France | **min package 225 × 225 mm**; 50 kg; 24 VDC; 125 mm height | **our bin is too small.** Also a junction module, not a matrix |
| **Omni Conveyor** — BIFA, Kunshan CN | 2×2 m/unit; 50 m/min; 50 kg/m²; 24–480 V; RS485 | cheapest class; **v-belts and chains suggest zoned drive, not per-cell** |
| Omnia Wheel, US | 30 parcels/min, 30 kg | US only, no EU presence found |
| Beckhoff XPlanar, DE | tile 240×240; movers 0.6/1.8/4.5 kg | true matrix but one mover per bin = 110 movers |

**Nobody publishes a price.** In capital equipment that always means project-priced.

**Structural distinction no vendor website makes clearly:** Itoh/BIFA/Omnia sell
*junction modules* — one box at a time on a shared drive. Only celluveyor and XPlanar
are *true matrices*. Saad's use case is a **parked grid with random access**, which is
not the normal application for any of them.

**Saad has already sent enquiries** (forms filled with our help):
- **cellumation** book-demo — ticked **cv.GOTO, cmile.SORT, cv.CROSSDOCK** only.
  Killer question asked: *"Can the celluveyor do random access on a parked matrix, or
  is it only for objects flowing across the surface?"*
- **BIFA** enquiry — Documentation only. Killer question asked: *"Can your omni
  conveyor move ONE box independently while the other boxes stay still?"* Plus a line
  pointing out their own video shows one carton on an empty table.

**From BIFA's video, wheel density looks ~50–70 mm, so our 150 × 200 bin would sit on
6–12 wheels — fine.** The open question is drive granularity, not wheel size.

### Route 2 — CUSTOM, "moving row". 1 axis. Needs wave picking.
24 bins on one rail, 6 fixed drop paddles every 698 mm. Worst row shift 349 mm = 0.9 s.
Row 4,187 mm on a 4,885 mm rail. **Depth only 640 mm** — 430 mm shallower than route 3.
Completed bins pushed onto a gravity roller lane (no motor) at the front.
Parts ~EUR 1,090 (my estimate, **not a sourced quote**).

### Route 3 — CUSTOM, "moving bag". RECOMMENDED CUSTOM ROUTE.
**Bins never move.** 110 static top-open bins, 22 × 5, pitch 165 × 215, table
3,627 × 1,070 = 3.88 m². A carriage rides an X rail along the back, **catches the bag
off the belt wherever it stands**, runs out on a cantilevered Y arm, and tips it into
the bin from above.

Heights — **nothing hangs from the ceiling**, tallest part 1,140 mm:
table top 700 · bin rim 818 · belt 950 (own legs) · X rail 1,140 (two legs at the back
wall, like a shelf bracket) · Y arm cantilever 1,050 mm, **calculated sag 0.14 mm**.

Cycle: catch 0.5 + Y out 1.3 + tip 0.5 + Y back 1.3 = **3.6 s of the 6.0 s** between bags.
**The X move is off the cycle** — it happens during the seal. That is the lookahead paying.

X speed matters: at 0.6 m/s **15% of bags would be late** with random order; at 1.0 m/s
**0%**. Free fix on top: n8n sorts each strain batch by bin position so the carriage
sweeps (60–120 mm per step) instead of jumping.

**Why this beats route 2 despite costing the same (~EUR 1,020 est):**
- Handles **110 bins with no wave picking** — no upstream compromise at all.
- **Deletes bin tracking entirely.** Bins are static, so addresses are fixed forever.
  This is what Saad was worried about and why he reached for 2D vision.
- **Deletes the gantry's unproven placement step** — top-open bins, drop from above.

**Two unproven steps, both cheap to bench-test in one afternoon:**
1. **The catch** — a paddle sweeping a 6 g limp bag off a belt edge into a tray 70 mm below.
2. **The tip** — a 6 g bag may cling to a tilting plastic tray instead of sliding (static).

**Safety, not yet budgeted:** the arm sweeps at chest height across the table while
running. Needs a rule or an interlock, and it belongs in the budget now, not at CE time.

---

## Bin design changes needed for ANY table route

- **Top-open, not front-open.** The front opening existed only because the rack stood up.
- **Flat rigid bottom.** Moulded ribs or feet do not drive on wheels.
- **50 g / 100 g bags are 264 / 285 mm long and do not fit a 200 mm bin** — they need a
  ~320 × 200 bin. On a table this is free (no fixed pitch); on the rack it forced a
  separate XL landing.

## Bin tracking — settled, and 2D vision was NOT the answer

Saad proposed a 2D vision system to track bin positions. Pushed back, and he accepted
the reasoning: **the table moves the bins, so it already knows where they are.** Dead
reckoning is free and exact.

- Normal running → **one reader per drop point**, confirms the right bin arrived before
  the paddle fires. 6 × EUR 25. Same NETUM NT-90 already used at B1/B2/B3.
- Human interference is the only thing that breaks dead reckoning → operator scans a bin
  when lifting it off, which closes the order anyway.
- **Overhead camera earns its place only for re-syncing the whole table in one frame
  after someone moves several bins.** Recovery tool. Do not buy up front.
- Completed bins go to a **gravity roller lane beside the table, not on it** — every slot
  on the powered surface is expensive.

---

## What is already known about SEALING — read before TODO #1

- Machine is the **horizontal FR-900 with the green belt conveyor** (VEVOR). Saad supplied
  photos and a video. **The band sits ABOVE the belt, so the bag HANGS from the band and
  drapes forward over the conveyor's front edge. It does not lie flat.**
- **"Place and let go"** — Saad's own observation: once the sealer has the bag, the arm
  releases. This deleted belt encoders and conveyor tracking from the design.
- **Arm: Fairino FR3, EUR 4,600 ex VAT ex works Belgium (TMC Robotics), EU stock 1–2 days.**
  622 mm / 3 kg / ±0.02 mm. **Programmed by Blockly drag-and-drop compiled to Lua — not
  SDK-only.** Flange carries 2 DI / 2 DO / 24 V, which deleted the Arduino.
- **Gripper: FAIRINO EPG40-050, EUR 435**, 40 mm stroke, Modbus RTU, adapter plate included,
  interchangeable fingertips.
- **Stop lip inside the fingers, 6 mm.** Accuracy chain ≈ 2 mm worst case against a
  6–15 mm seal band. Gripping the TOP EDGE makes the grip point the pendulum pivot, so
  the mouth does not move. Block 3's vacuum cup does NOT carry over — a cup grips one
  face and leaves the mouth loose.
- Costed ~EUR 5,755–6,005 ex VAT including guarding (EUR 150–400, mandatory — the hazard
  is the 200 °C heater block, not the cobot). Cycle ~6 s/bag.
- **FOUR MEASUREMENTS STILL OWED BY LUKAS, asked three times, never supplied:**
  **H** band height above the belt · **D** how far the mouth sits into the band ·
  **C** conveyor depth front-to-back · **L** conveyor length. **C alone decides whether
  the flat plate exists.** Also owed: the EPG40-050 fingertip bolt pattern.
- **THE LIMIT, repeat it every time:** this makes the POSITION exact, not the SEAL.
  FR-900 temperature drifts ~10 °C per shift and the belts foul with resin within hours.
  A cold seal and a dirty seal both look perfectly placed and both leak.

### What changed today and breaks part of the above
The pick point was designed as a **lane with guide rails at bag width + 5 mm and a hard
end stop** (~EUR 70, fixture-not-vision). **Lukas and Saad have now agreed the bags go
by belt to a PAN and the arm picks from the pan.** So TODO #1 is genuinely open.

## What is known about the 2D VISION question — read before TODO #2

- A **3D bin-picking system was rejected**: Pickit supports 18 robot brands and
  **Fairino is not one of them**, so a camera would change the arm too — EUR 4,600 becomes
  EUR 35–45k. A bare 3D camera (FRAMOS D415e ~EUR 1,060) is **not** a bin-picking system
  (Pickit M-HD from EUR 10,150 — the gap is grasp-pose software, not optics).
- Cheap 2D route that exists as a ready bundle: igus ReBeL EUR 4,970 + ifm O2D502 2D
  sensor ~USD 1,436 + Schmalz gripper ≈ EUR 6,500. **2D finds a flat bag in ONE layer;
  it cannot do a pile.**
- **★ The finding that governs TODO #2: VISION DOES NOT REPLACE THE FINGERS.** Bags are
  2–37% full and limp. A camera can locate the bag but **cannot locate the MOUTH**, and
  the mouth is what enters the sealer. The stop lip is needed either way.
- Established project principle: **you either FIXTURE the part or you SEE it, and
  fixturing wins whenever the part can be made to arrive the same way.** Vision is for
  castings tipped in a heap.
- Honest place vision could earn its keep, already flagged: a ~EUR 1,400 2D sensor
  answering only **"right way round, yes/no"**.

---

## Files produced this session

| file | what |
|---|---|
| `3d/explainers/omni_bin_table.scad` + `.png` + `_top.png` | the omni-table concept, 90 bins on 4200 × 1100 |
| `3d/explainers/bin_options.scad` | both custom routes, `-D opt=1` / `-D opt=2` |
| `3d/explainers/opt1_moving_row.png` | route 2 render |
| `3d/explainers/opt2_moving_bag.png` | route 3 render |
| `svg/OPT2-1_how_it_stands.svg` | side view, the height chain, answers "is it in the sky" |
| `svg/OPT2-2_plan.svg` | plan, what moves in X and Y |
| `svg/OPT2-3_cycle.svg` | the 5-step cycle + where the 6 s goes |

Checkers live in the session scratchpad (`check_omni.py`, `check_options.py`,
`opt2draw.py`). All were **mutation-tested** — 11/11 and 10/10 injected faults caught.
`opt2draw.py`'s text-collision checker was self-tested with a deliberately over-wide line.

---

## Working rules for this project — do not relearn these the hard way

- **Verify diagrams by calculation, exactly two passes. Never render screenshots to check.
  Never use Playwright.** OpenSCAD CLI at `E:/OpenSCAD/openscad.exe` is the allowed
  renderer when a 3D image is explicitly asked for.
- **Self-test any checker that reports zero.** A checker that silently does nothing
  reports "0 failures" exactly like a clean run. This has bitten twice.
- **Saad rejects:** long answers, named products with no links, solutions built on
  assumption rather than checked capability, em dashes, arrows as callouts (use numbered
  balloons). He said explicitly: *"do not suggest anything without checking documentation."*
- **Two audiences, two document types.** Engineering sheets (panels, dimensions, balloons)
  are for Saad and the builder. **Anything going to Lukas is a PROPOSAL: pure prose, no
  drawings, no dimensions** — what it is, why it works, what it costs, what we need from
  him, what it does not fix, how to judge it.
- **Drawing style:** monochrome — black `#1a1a1a`, mid grey `#6e6e6e`, light grey `#b4b4b4`,
  fills `#f4f4f4`/`#e6e6e6`, and **ONE accent** `#a8241b` for warnings and critical dims only.
- **Folder rule:** `.scad` → `3d/explainers/` for standalone diagrams · `.svg` → `svg/` ·
  `.pdf` → `pdf/` · loose `.md` → `docs/` · generator scripts stay in the session scratchpad.
- Saad edits delivered `.docx` in place and leaves them open in Word. Always read his
  on-disk version as the base and write to a NEW version number.

## Open questions carried forward

1. **B2 strain-changeover time — never measured.** Decides waves, decides the machine.
2. **Supplier replies from cellumation and BIFA** — the pass/fail is random access on a
   parked matrix.
3. **The four sealer measurements owed by Lukas** (H, D, C, L).
4. Pass/fail band at the balance: readability is settled at **0.01 g**, but the tolerance
   on the fill is still not stated. Do not conflate them.
5. Block numbering collided — B4 has always meant the gantry, Saad now calls the sealer
   "block 4". Get this answered before relabelling any file.
