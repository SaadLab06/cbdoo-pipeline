# TOP-ROOM BIN TABLE + X-Y CARRIAGE — what to buy, how to stand it up, how to make it move

> **SUPERSEDED 2026-08-18** by `pdf/CBDOO_TR_3_Gantry_rev1` (source `scripts/toproom_block_docs.py` + `toproom_handbook_pdf.py` S6) after the
> review in `docs/TR123_REVIEW_2026-08-18.md`: Y stroke **1500** (1200 could not reach rows 4–5), yoke 700 down / 270 forward (not an L-hanger 570 fwd),
> X rail underside **1550** on **floor** legs (the measured 4.2 × 8 m room has no wall there), table board top **500** with 110 loose 60 mm **cell trays**
> in a locating grid instead of bins (LF 221 is 191 × 128 inside; glued lattice dropped 2026-08-28 — trays lift out at pack-out), FR-900 belt top ~800 / bucket rim ~780, one reject cell. Keep this file for the FluidNC / DLC32 notes only.

> **CORRECTION 2026-08-17 (bags lie flat, Saad):** the sealed bag leaves the FR-900
> lying flat, mouth toward the far wall. Consequences for this document (drawings
> `png/TR-6D_*`, `TR-6E`, the .scad and the numbers in §1 are stale on these points):
> - FR-900 is turned round: **conveyor on the aisle side, head/bands on the table
>   side**, head ends exactly at the table front (Y 1535) and 150 mm before the nose;
>   the bucket parks past the nose, so it never passes under the head.
> - Sealer conveyor centre line / bucket park at **Y 1875** (was 1645) → the L-hanger
>   goes **570 forward** from the Y carriage (was 290). Same Y module, same arm end at
>   Y 1455, same sweep rule. Bench-check hanger sway at 1000 mm/s before trusting it.
> - Bucket 200 × 260 keeps a flat 130 × 225 bag flat; it lands flat in the 150 × 235 bin.
> - n8n allocates the 4 front-row bins directly behind the sealer (X 875–1575) last:
>   reachable, but over the sealer body.
> Current placement: `png/TR-7_Room_Sketch.png` (`scripts/tr7_room_sketch.py`).

Companion to `docs/plans/2026-08-15-topstage-CLOSEOUT.md` §2–3 (see the
2026-08-16 correction there). Written 2026-08-16.

**Bins are HORIZONTAL — a flat table of top-open bins**, exactly route 3 of
`docs/HANDOFF_2026-08-08_final_bin.md` ("bins never move, nothing hangs
from the ceiling"). The vertical rack in the 08-14/08-15 sheets was a
carry-over from the 3 m-wide room and is withdrawn.

Drawings: `png/TR-6D_iso_load.png` (whole thing), `png/TR-6D_close_load.png`
(bucket parked under the sealer nose), `png/TR-6D_close_tip.png` (dumping
over a bin), `pdf/TR-6D_Gantry_Elevation.pdf` (every height, mm).
Model: `3d/explainers/toproom_gantry_explainer.scad` (`-D pose=0|1`).
Regenerate the sheet: `python scripts/tr6d_gantry_elevation.py` (it asserts
every clearance below before it draws).

**One sentence:** the sealed doypack runs off the FR-900 nose and drops
80 mm straight into a bucket the X-Y carriage has already parked under it;
the carriage retracts over the table, stops above the target bin, the bucket
dumps 110°, the bag falls into a top-open bin. No chute, no Z axis, nothing
grips the bag, nothing above 1.35 m.

---

## 1. Heights and positions (all mm — same numbers as the .scad and TR-6D)

Frame: X along the far wall, Y from the wall toward the room, Z from the floor.

| What | Where |
|---|---|
| Bin table | 3630 × 1250, top at **550**, back edge 285 off the wall. 22 columns × 5 rows = **110 top-open bins 150 × 235 × 110** on pitch 165 × 250 (a 225 mm bag lies flat). Bin rim 668. |
| X rail | belt module 3600 stroke, 80-series profile, on two wall legs, underside at 1000, Y 20→100. |
| Y arm | belt module body 1385 (stroke ≈1185), cantilevered from the X carriage, Z 900→960, **ends at Y 1405**. Carriage travel Y 120→1305. |
| L-hanger | from the Y carriage down to a plate at Z 826→834, forward 290, then two hangers to the bucket pivots. Ducks 36 mm under the sealer conveyor. |
| Bucket | 200 (X) × 260 (Y) × 120, PTFE inside, floor 700 / rim 820. Pivot axis along X **at rim height, bucket Y-centre**; tip servo on it. Clears the bin rims by 32 when travelling. |
| Park / drop point | bucket centre X 1815 (table middle), Y 1595 (60 past the front edge). |
| Sealer FR-900 (vertical) | runs **parallel to the table** (along X), conveyor on the table side, **conveyor 1505→1685 overhangs the parked bucket**, belt top 900, nose at X 1725; band housing 1685→1935; stand legs at Y ≥ 1765 only (nothing under the overhang). |
| Dump | 110° about the rim pivot: low corner stays at 739, **71 above the bin rim** — nothing enters the bin. |
| Tallest thing | sealer body 1350. **No ceiling requirement.** |
| Sweep rule | the arm sweeps every X out to Y 1405 at Z 900→960; nothing fixed in that box. The bucket goes past 1405 only at park, and always leaves park by −Y first (software). |

Why the table is at 550: the bucket must both clear the bins (rim 668) and
sit under the 900 nose. That closes at floor 700 / rim 820 with the table at
550. Worker pulls full bins from the front at knee height; **n8n allocates
front rows first**, so on a normal day the back rows are empty (bin hook for
the Monday). Far-end zone depth: wall → sealer far edge = **1935**, about
0.4 m more than the rack version — fine in a 4 × 5 or 4 × 6 room; in a
4 × 4 room shorten the buffer belts (3 × 1.6 m still buffers ~90 bags) or
turn the sealer to discharge toward the wall (perpendicular; see §5 note).

Cycle: X ≤ 3.6 s at 1000 mm/s worst, Y ≤ 2.4 s, dump 1 s → **~7 s worst,
~4 s mean**; the batch budget is 16 s/bag. Zero speed engineering.

---

## 2. Exact buy list

Prices are what the pages showed on 2026-08-16 (ex VAT, ex shipping).
Two routes for the axes — pick ONE.

### Route A — one assembled XY cantilever unit (recommended)

| # | Item | Qty | Link | Price |
|---|---|---|---|---|
| A1 | XY 2-axis belt gantry, X 3600 / Y 1200, Y cantilevered, NEMA23, assembled | 1 | FUYU: [2-axis belt-driven XY stage (their page shows X 2000/Y 1500 — ask for 3600/1200)](https://www.fuyumotion.com/belt-driven-actuator-linear-motion-vertical-xy-stage-2-axis-motorized-table-product/) · email fuyl@fuyuautomation.com · or Alibaba: [cartesian gantry robot showroom](https://www.alibaba.com/showroom/cartesian-gantry-robot.html) → Mjunit / Dongguan Maiju "XY axis manipulator module set" | quote, expect €1,000–1,900 |

Send this text to the seller, verbatim:

> 2-axis XY cartesian gantry, belt drive both axes. X stroke 3600 mm
> (80-series profile, mounted horizontally on two end brackets), Y stroke
> 1200 mm **cantilevered** from the X carriage (Y module body must not
> exceed 1400 mm), payload at the Y carriage 3 kg, speed 1000 mm/s on X.
> NEMA23 steppers, closed-loop (encoder) on X. Limit switches both ends of
> both axes, cable chain, delivered assembled and tested. Please state mm of
> travel per motor revolution for each axis. Quote with and without a 2-axis
> stepper controller. Ship to Germany.

### Route B — two single axes, bolt them yourself (cheaper, listed prices)

| # | Item | Qty | Link | Price |
|---|---|---|---|---|
| B1 | X axis: FBL80 belt actuator, 3600 stroke, NEMA34 (or NEMA23 closed-loop) | 1 | [Oyostepper FBL80](https://www.oyostepper.com/goods-1409-FBL80-Linear-Actuator-High-Speed-Belt-Drive-CNC-Linear-Guide-Slide-Rail-with-Nema34-Stepper-Motor.html) — pick 3600 in the stroke menu (max 3900) | ≈ $1,150–1,250 (1500 = $792) |
| B2 | Y axis: FPB50 belt actuator, 1200 stroke, NEMA23 | 1 | [Oyostepper FPB50](https://www.oyostepper.com/goods-1405-FPB50-Linear-Stage-Linear-Motion-Guide-Belt-Drive-Linear-Actuator-Table-with-Nema-23-Stepper-Motor.html) | ≈ $400 |
| B3 | Y-to-X mounting plate, 8 mm alu, drilled to both patterns | 1 | local shop / seller | ~€40 |

### Common to both routes

| # | Item | Qty | Where / exact search | Price |
|---|---|---|---|---|
| C1 | Stepper drivers DM542 (or CL57T + encoder motor for closed-loop X) | 2 | AliExpress / Stepperonline: "DM542 stepper driver 4.2A" | €15–25 ea |
| C2 | 24 V 350 W PSU (Mean Well LRS-350-24) | 1 | "LRS-350-24" | €30 |
| C3 | ESP32 CNC board — MKS DLC32 (3 driver sockets, limit inputs, 24 V in); FluidNC runs on it | 1 | AliExpress: "MKS DLC32" | €20–35 |
| C4 | Limit switches ×4 (X−, X+, Y−, Y+) — usually included with the modules | 4 | "Omron SS-5GL" / "LJ12A3-4-Z/BX" | €2–6 ea |
| C5 | Tip servo RDS3225 25 kg·cm (any 20+ kg·cm 180° servo) | 1 | AliExpress: "RDS3225" | €12 |
| C6 | Bucket 200×260×120 (PETG print or 1.5 mm alu) + PTFE tape; L-hanger 8 mm alu; pivot pins + servo horn | 1 | DIY | €40 |
| C7 | Bin table: 80×40 alu extrusion frame 3630 × 1250 × 520 + 18 mm top | 1 | "aluminium profile 4080" | €250–350 |
| C8 | 110 top-open bins 150 × 235 × 110, flat bottom (Euro-container / storage bins) | 110 | "storage bin 150x235x110" / Auer / Schäfer LF | €2–4 ea |
| C9 | X-rail wall legs: 80×80 extrusion 1100 + brackets + M8 anchors | 2 | "aluminium profile 8080" | €60–90 |
| C10 | E-stop + START + 24 V stack light | 1 | any | €40–60 |
| C11 | Cable chain (if not supplied), shielded 4-core motor cable, 24 V wire, ferrules | — | any | €40 |
| C12 | Photo-eye at the drop point (PE9), "bag in bucket" | 1 | Omron E3F-DS30C4 class | €5 |

Totals: Route A ≈ **€2,000–3,000** incl. table + bins; Route B ≈ **€2,100–2,500**.

---

## 3. Stand it up (1 day, two people)

1. **Table.** Build the 3630 × 1250 frame, top at 550, back edge 285 off the wall, centred on the far wall (0.19 m spare each side in a 4 m room). Level it. Drop the 110 bins in on the 165 × 250 grid; a printed grid sheet on the top makes this idiot-proof.
2. **Wall legs + X rail.** Two 80×80 legs at X −100 and 3730, Y 20, tied to the wall; X rail across them, underside 1000, parallel to the table front edge ±2 mm end to end.
3. **Y arm.** Route A: already on the X carriage. Route B: bolt the Y body to the X carriage through plate B3, motor at the wall end, body from Y 20 to 1405. Check it's level: sag at the tip is calculated ≈0.4 mm, so if you see more, the plate is flexing.
4. **L-hanger + bucket.** Bolt the L-hanger to the Y carriage: plate at Z 826→834, forward 290; hang the bucket on the two rim-height pivots; servo on one pivot. Push the Y carriage by hand from 120 to 1305: bucket floor must clear every bin rim (32 mm) and reach the drop point.
5. **Sealer.** Roll the FR-900 in parallel to the table, conveyor on the table side, **conveyor 1505→1685 overhanging the parked bucket**, belt top 900 (its own crank), nose at X 1725. Its stand legs sit at Y ≥ 1765 — nothing under the overhang. Check: arm end (1405) to conveyor edge (1505) = 100 clear; a bag standing on the belt is 140 clear of the arm.
6. **Wire.** Drivers + PSU in a box on the wall; motor cables through the chain. Limits: X− at the left end (home), X+, Y− at the wall (home), Y+. Servo signal + PE9 to the ESP32. E-stop breaks driver enable.

---

## 4. Make it move (half a day)

### 4a. Firmware — FluidNC (free GRBL for ESP32; the project's chosen pattern)

1. Browser install: <https://installer.fluidnc.com> → flash the ESP32 over USB.
2. Join its Wi-Fi AP, open the WebUI, upload `config.yaml` below, reboot.
3. `$H` homes Y first (to the wall), then X. `$J=G91 X100 F3000` jogs.

```yaml
name: cbdoo-bin-table
board: MKS DLC32          # pins below are for a generic ESP32 — adjust to your board's pin map
stepping: {engine: RMT, idle_ms: 255, pulse_us: 4, dir_delay_us: 1, disable_delay_us: 0}
axes:
  x:                      # along the wall, 0 = left end
    steps_per_mm: 13.333  # = 200 × 8 microsteps / mm-per-rev (ask seller; FBL80 ≈ 120 mm/rev)
    max_rate_mm_per_min: 60000      # 1000 mm/s
    acceleration_mm_per_sec2: 2000
    max_travel_mm: 3600
    soft_limits: true
    homing: {cycle: 2, positive_direction: false, mpos_mm: 0, feed_mm_per_min: 500, seek_mm_per_min: 4000, settle_ms: 250}
    motor0:
      limit_neg_pin: gpio.35
      limit_pos_pin: gpio.34
      hard_limits: true
      pulloff_mm: 3
      stepstick: {step_pin: gpio.26, direction_pin: gpio.27}
  y:                      # out from the wall, 0 = home at the wall (carriage), bucket = carriage + 290
    steps_per_mm: 20.0    # = 1600 / mm-per-rev (FPB50 ≈ 80 mm/rev — ask)
    max_rate_mm_per_min: 30000      # 500 mm/s
    acceleration_mm_per_sec2: 1500
    max_travel_mm: 1200
    soft_limits: true
    homing: {cycle: 1, positive_direction: false, mpos_mm: 0, feed_mm_per_min: 500, seek_mm_per_min: 3000, settle_ms: 250}
    motor0:
      limit_neg_pin: gpio.39
      limit_pos_pin: gpio.36
      hard_limits: true
      pulloff_mm: 3
      stepstick: {step_pin: gpio.14, direction_pin: gpio.12}
  a:                      # the tip servo, driven as an axis: A0 = level, A110 = dumped
    steps_per_mm: 100
    max_rate_mm_per_min: 8000
    acceleration_mm_per_sec2: 800
    max_travel_mm: 120
    soft_limits: false
    homing: {cycle: 0}
    motor0:
      rc_servo: {output_pin: gpio.25, pwm_hz: 50, min_pulse_us: 1000, max_pulse_us: 2000}
control:
  estop_pin: gpio.33:low
```
Calibrate steps/mm once per axis: command 1000 mm, measure with a tape,
scale the number. Then jog the bucket over bin (col 0, row 0) and (col 21,
row 4), note the machine coordinates, and put the two offsets in the formula.

### 4b. The whole "program" — 6 lines per bag

```
G0 Y1185 X1815            ; park: bucket under the sealer nose (carriage Y = 1595-290-120 home offset ≈ 1185)
   ...PE9 sees the bag land in the bucket...
G0 Y{yrow}                ; ALWAYS retract first (bucket back over the table, clear of the sealer)
G0 X{82+col*165+dx}       ; column centre (bucket is centred on the carriage in X)
G0 A110                   ; dump  (G4 P1 = wait 1 s)
G0 A0                     ; level
G0 Y1185 X1815            ; back to park (X move happens over the table, then Y out)
   where yrow = 285+row*250+125 − 290 − 120 + dy   (row centre → carriage coordinate)
```

Who sends it: **n8n**, directly. FluidNC listens on Telnet port 23 / WebSocket
81; n8n already knows the bag's target bin from the QR read on the cross-belt
(~25 s earlier). A 15-line n8n Function node turns (col, row) into those
lines. No custom firmware, no Arduino sketch. Interlocks:
- P2 (push to sealer) fires only when FluidNC status is `Idle` at park
  **and** PE7 clear **and** sealer at temperature.
- The bin move fires only on PE9 "bag in bucket".
- Leaving park is always a pure −Y move first — put it in the macro, not in
  anyone's head.
- E-stop → driver enable off. (No Z, so nothing falls.)

If Lukas prefers zero firmware: buy the seller's 2-axis controller + pendant,
teach park + 110 bin positions once (30 min), n8n sends position numbers
over RS-485/Modbus instead of G-code. Same result, less elegant.

---

## 5. Bench tests before the bucket and hanger are made in metal

1. **Nose → bucket.** Cardboard bucket 200×260 parked with its rim 80 under the FR-900 nose, conveyor overhanging it, real sealed 20 g bag 20 times: bag must land inside every time. If it overshoots in X: park the bucket 30 further downstream (it's a number in the macro).
2. **Dump.** Bucket on a hinge at rim height, tipped 110° over a bin 32 mm below: 20/20 clean drops, nothing touches the bin. If the bag clings: PTFE tape, then 120°.
3. **Sweep.** With the sealer running a bag through, jog the carriage full X at Y max: nothing touches (arm ↔ conveyor 100, arm ↔ standing bag 140).

Note on the 4 × 4 m room: if the 1935 far-end zone is too deep, the FR-900
can instead stand **perpendicular** to the table, discharging toward the wall
over the front row (drop point above row 4); that pulls the zone back to
~1.6 m but rotates the whole check line (TR-6B) 90° — decide after the room
is measured, not before.

## 6. Videos that show exactly these steps

- What an assembled XY cantilever looks like: [FUYU factory Z-axis/gantry assembly](https://www.youtube.com/watch?v=gIC9JiOdQoc) · [Plug-and-play XY/XYZ gantries](https://www.youtube.com/watch?v=yElA7GaP7SQ) · [XYZ gantry pick-and-place demo](https://www.youtube.com/watch?v=BuV_ikbM1Vc)
- Cartesian robot in 60 s: [short](https://www.youtube.com/shorts/j9LWGCOnOR8) · igus getting-started (their software, same idea, XY over a table): [assemble and program a cartesian robot](https://www.youtube.com/watch?v=yJAsCEb5Y0s)
- Wiring a NEMA23 to a driver: [TB6600 + NEMA23 — wiring, DIP switches, code](https://www.youtube.com/watch?v=zFW4Bfg0FoY) · [quick tutorial](https://www.youtube.com/watch?v=FggSRQqB_a4)
- FluidNC on ESP32: [beginner tutorial](https://www.youtube.com/watch?v=RSuW-UMqJsY) · [connect hardware, limits, motors](https://www.youtube.com/watch?v=RVehtzwMaMI) · [wiring basics](https://www.youtube.com/watch?v=FOTfTvitJkk) · [servo as an axis](https://www.youtube.com/watch?v=mBn_ktAaM_M)
