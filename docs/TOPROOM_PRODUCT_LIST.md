# TOP ROOM — buy list, gantry supplier email, and the manual steps (all in one)

> **2026-08-18 review (docs/TR123_REVIEW_2026-08-18.md) — this file lags further; the handbook scripts win.** Changed there:
> P2 + reject tray DROPPED (fails are sealed → gantry reject cell); pushers = P1 300, P3 300, P4 100, P5 100 (order 3 × 300 + 3 × 100);
> bins → 110 loose 60 mm cell trays in a locating grid on the table (2026-08-28, Saad: glued lattice rejected — trays must lift out at pack-out; LF 221 bins were 191 × 128 inside — too small); table top 500; gantry **Y 1500** (not 1200), yoke 700 down / 270 fwd,
> X rail underside 1550 on FLOOR legs; heights 900 → pan ~840 → sealer pan ~800 → FR-900 belt ~800 → bucket rim ~780; Belt B ordered WITHOUT side rails;
> DM542 = 2 (+1) for the gantry only (belts bring their own drivers); MCP23017 = 2 (+1); pan plate at u 480–730, end stop face u 540.

Written 2026-08-17 for the room as agreed with Lukas. **Bags lie flat everywhere**
(130 × 225 × 6 mm for the 20 g), mouth toward the far wall. Layout:
`png/TR-7_Room_Sketch.png` (script `scripts/tr7_room_sketch.py`). How it is wired and
talks: `docs/TOPROOM_CONTROL_AND_SOFTWARE.md`. Gantry heights: `docs/GANTRY_BUY_AND_SETUP.md`
(read its 2026-08-17 correction block first).

Prices are estimates ex VAT, ex shipping. Links go to the product or the maker's page;
where a marketplace listing changes weekly the link is a fixed search on that
marketplace with the exact model in it.

> **2026-08-18 — READ THIS FIRST.** The buy list of record is **`pdf/CBDOO_TopRoom_Handbook_rev1.pdf`**
> (rebuilt 2026-08-18 evening) and the TR-1/2/3 block PDFs. This file lags behind it in S2–S4:
> the pushers are **five 24 V rod actuators, 300 mm stroke, on BTS7960 H-bridges** (not belt-drive
> linear modules), slope 1 / slope 2 are 3D-printed, the "fork" and the P1 500-stroke calculation
> below are DEAD. Room **measured 4.2 × 8.0 m** (was drawn 4 × 5): drawing `png/Room_4x8_Layout.png`.
> Where this file and the handbook disagree, the handbook wins.

**Already owned — not in the list:** FR-900 band sealer (used horizontal, bag flat),
NT-90 QR scanner, the line PC + FastAPI software in `software/`, tablets, Fully Kiosk.

**Sourcing vocabulary (project rule):** "belt conveyor customized", "stepper motor",
"precision balance" — never "analytical", never "labeling machine".

---

## PART A — the gantry supplier email (send today, longest lead time)

To: FUYU — fuyl@fuyuautomation.com ([their XY belt stage page](https://www.fuyumotion.com/belt-driven-actuator-linear-motion-vertical-xy-stage-2-axis-motorized-table-product/)) —
and, in parallel, 2–3 sellers from the Alibaba
[cartesian gantry showroom](https://www.alibaba.com/showroom/cartesian-gantry-robot.html)
(search "XY axis manipulator module belt drive", e.g. Mjunit, Dongguan Maiju).
Attach `png/TR-7_Room_Sketch.png` and `pdf/TR-6D_Gantry_Elevation.pdf` (heights).

> Subject: Quote request — 2-axis XY belt gantry, X 3600 / Y 1200 cantilevered
>
> Hello,
>
> My name is Saad Labri; I am building an automated packing line for CBDOO in
> Germany. We need one 2-axis cartesian XY gantry, belt drive on both axes, for a light
> pick-and-drop task in a packaging room (indoor, dry, 20 °C, ~10 hours/day).
>
> - **X axis:** 3600 mm stroke, 80-series (or larger) aluminium profile, mounted
>   horizontally on two end brackets that bolt to wall legs we build (80×80 profile).
>   Please also quote your own floor stand as an option. Tell us whether the X body ships
>   in one piece (3.9 m crate) or in two joined sections — we have to carry it up a
>   staircase and assemble it in the room.
> - **Y axis:** 1200 mm stroke, **cantilevered** from the X carriage (Y body length must
>   not exceed 1400 mm), motor at the X-carriage end. Nothing may hang below the Y body
>   except our own bracket at the Y carriage.
> - **Payload:** 3 kg hanging 570 mm in front of the Y carriage (moment ≈ 17 N·m at
>   the carriage), plus 1 kg on the carriage. Please confirm the allowable static and
>   dynamic moment of the Y carriage ≥ 30 N·m.
> - **Speed / accel:** X 1000 mm/s, Y 800 mm/s, 2 m/s². Repeatability ±0.2 mm is enough.
> - **Motors:** NEMA23 steppers; **closed-loop (encoder) on X**, open-loop OK on Y.
>   Please state mm of travel per motor revolution for each axis, and the belt type.
> - **Included:** limit switches at both ends of both axes (NPN or mechanical), cable
>   chain for the Y motor and our 6-wire signal cable, all mounting hardware, delivered
>   **assembled and tested**.
> - **Controller:** quote (a) without controller (we run our own step/dir drivers), and
>   (b) with your 2-axis stepper controller/drivers, 24–48 V.
> - **Delivery:** DAP Germany, please state lead time and warranty. Please send a STEP
>   or DXF of the assembly with the quote so we can check it against our room drawing.
>
> Thank you and best regards,
>
> Saad Labri
> Automation project engineer, for CBDOO (Germany)
> saadlabri123@gmail.com · [phone]

DIY fallback if quotes come back high: [Oyostepper FBL80 belt actuator, 3600 stroke, NEMA34](https://www.oyostepper.com/goods-1409-FBL80-Linear-Actuator-High-Speed-Belt-Drive-CNC-Linear-Guide-Slide-Rail-with-Nema34-Stepper-Motor.html)
(≈ $1,150–1,250) + [Oyostepper FPB50 belt actuator, 1200 stroke, NEMA23](https://www.oyostepper.com/goods-1405-FPB50-Linear-Stage-Linear-Motion-Guide-Belt-Drive-Linear-Actuator-Table-with-Nema-23-Stepper-Motor.html)
(≈ $400) + an 8 mm alu plate to bolt Y onto X.

---

## PART B — the buy list (ordering sheet for Lukas)

**Who does what:** Saad searches and sends the links → they are filed in the rows below
next to the spec → **Lukas contacts the sellers and orders.** Rows that need a
conversation have a "Lukas must confirm" list: those points are in no listing, they only
come out in the chat, and getting one wrong is what breaks the build.

Rows with a link = found and vetted. Rows without = still to search; the **platform + the
exact words to type** are given instead (type what is in quotes). Marketplace links die
within weeks, so a link here is a *candidate seller*, not a shopping cart.

### B0 — Which lane each item comes from

| Lane | What comes from it | Why | Lead |
|---|---|---|---|
| **Alibaba** (made to order) | the 3 conveyor belts (2 buffer + main), the XY gantry | nobody stocks a 600 × 3450 mm stepper-driven belt; it is built for you | 3–8 weeks |
| **AliExpress** (catalogue parts) | linear modules, photo-eyes, drivers, ESP32/DLC32, servo, relays, drag chain, small profile | same factories, single units, no negotiation | 1–3 weeks |
| **EU shops** (buy local, arrives fast, real warranty) | Kern balance + weight, Mean Well PSU, E-stop / stack light / enclosure, bins, structural profile, cable | safety parts and anything heavy: shipping and returns from CN cost more than the saving | 2–7 days |

Rule of thumb: **if it is heavy, safety-related, or you would hate to wait 6 weeks for a
replacement — buy it in the EU.** Everything else, CN.

### B1 — The two Alibaba enquiries

Only two things are custom. Send both today; everything else can be bought in an afternoon.

**Enquiry 1 — the belts. PHASED: quote 2 now (1 buffer + 1 main), the 2nd buffer belt later — never a 3rd.** Search words to try, in this order:
"belt conveyor customized aluminium frame", "PVC belt conveyor food grade customized",
"mini belt conveyor stepper motor", "small conveyor belt machine customized size".
Pick 4–6 sellers: Verified Supplier, Trade Assurance, ≥ 3 years, and whose photo gallery
shows **small aluminium-frame belts** (not roller conveyors, not mining belts). Send:

Hello, I need 2 small PVC belt conveyors, aluminium frame, food grade white belt, for a
packaging room in Germany. Belt A: 600 mm wide × 3450 mm long. Belt B: 300 mm wide × 3200 mm long.
(If it works I will order 1 more of Belt A later.) All with: NEMA23 stepper motor + driver (I need to index the
belt step by step, not run it continuously), belt surface height 900 mm on adjustable
legs, 40 mm side rails, and a **small diameter end pulley (25–30 mm) at the discharge end**
so a flat bag can transfer across a 25 mm gap onto the next belt. Please quote both,
DAP Germany, and tell me the crate sizes and the lead time. Please confirm the end pulley
diameter and send a drawing.

Check before you pay: end pulley diameter is stated in mm (this is the one spec that
kills the design if wrong), stepper + driver included, 230 V 50 Hz, DAP Germany price.

**Enquiry 2 — the XY gantry.** That is the email in **Part A** — send it as written.
Alibaba search words: "XY axis linear module gantry robot", "cartesian robot XY belt
drive", "linear module manipulator XY axis customized stroke", "belt driven linear
actuator 3600mm". EU alternative if you want zero risk and a real warranty: search
**"igus drylin linear gantry ZLW"** (igus.de, quotes in a day, roughly 2× the price).

### S1 — Load spot + buffer belts

| # | Item | Qty | Spec | Where + what to type | Est. € |
|---|---|---|---|---|---|
| 1.1 | Buffer belt conveyor | **1 first, then 1 more — never a 3rd** (1 belt = 3 lanes × 13 rows = 39 bags per trip upstairs, 2 belts = 78; buy 1, prove the line, then order the 2nd identical from the same seller) | food-grade PVC belt, alu frame, **600 mm wide × 3450 mm long** (DECIDED 2026-08-18: room measured 4.2 × 8 m), NEMA23 stepper + driver, legs adjustable to 900 mm belt top, 40 mm side rails, **end pulley Ø 25–30 mm at the discharge end** | **Candidate A** (found 2026-08-17): [Custom Size Food Grade PVC Adjustable conveyor](https://www.alibaba.com/product-detail/Custom-Size-Food-Grade-PVC-Adjustable_1601885523234.html) · **Candidate B:** [LANGLE Automated Conveyor, non-standard production](https://www.alibaba.com/product-detail/LANGLE-Automated-Conveyor-Non-standard-Production_1601060547314.html) | 450–700 ea |
| 1.2 | Lane dividers + side guides | 2 sets | 20×20 alu profile + angle brackets; 2 dividers per belt = **3 lanes × 200 mm** (DECIDED 2026-08-18 — 4 lanes × 150 left 5 mm round the 130 mm bag once 20 mm dividers are in; 3 lanes leaves 57 mm) | **EU:** motedis.com or dold-mechatronik.de → "Aluprofil 20x20 Nut 6" · **AliExpress:** "2020 aluminum extrusion profile slot 6" + "2020 corner bracket" | ~90 |
| 1.3 | Photo-eyes PE1, PE2 (row full) | 2 | diffuse, M18, NPN NO, 24 V, 30 cm | **CHOSEN 2026-08-17 (covers every PE in S1–S8 + spares, order 15):** [Successpower E3F-DS30C4, NPN/PNP, DC 6–36 V, 30 cm, €3.49, MOQ 5 (Zhejiang Aotoro, 17 yrs, verified, 4.9/5 (953))](https://www.alibaba.com/product-detail/Successpower-E3F-DS30C4-Proximity-Switch-Photoelectric_1601772416538.html) — pick **NPN NO** · **EU:** automation24.de → "Omron E3F2 diffuse M18" — *check: NPN (not PNP), **6–36 V DC — NOT the "5V DC MCU-friendly" variant** (Domenzi's 5 V listing seen 2026-08-17 was rejected for that reason; the seller itself, Wenzhou Dongmenzi, verified 5/5 (190), is fine if it has the 6–36 V one), cable ≥ 1 m* — order 15 for all PEs + spares | 2–12 ea |
| 1.4 | START button | 1 | green, 22 mm, 24 V LED, momentary, 1 NO | **AliExpress:** "22mm push button green LED 24V momentary 1NO" · **EU:** conrad.de → "Drucktaster 22mm grün 24V" | ~6 |
| 1.5 | Tote stand at the load spot | 1 | small table at 800 mm for the tote of bags | local / DIY | ~20 |
| | **S1 subtotal** | | | | **~1,500–2,300** |

**Lukas must confirm with the belt seller (covers 1.1 + 2.1), before paying:**
1. **End pulley diameter in mm at the discharge end — must be 25–30 mm.** This one spec
   decides whether a flat bag can cross the 25 mm gap onto the next belt. If the seller
   only builds 50 mm+ pulleys, ask instead for a **knife-edge / nose-bar transfer**.
2. **NEMA23 stepper motor + driver included** — not an AC gear motor, not a speed
   controller. The belt must move a fixed 245 mm step and stop, ~100 times per batch.
3. Belt top **900 mm** on adjustable legs · 230 V 50 Hz · food-grade white PVC.
4. **Price DAP Germany** (delivered, duty paid) + crate dimensions + lead time.
5. A **drawing before production**, and the price for **1 more 600 × 3450 belt** later.

Capacity with flat bags at 245 mm pitch (DECIDED 2026-08-18): 2 belts × 13 rows × 3 lanes = **78 bags** per
batch on the 3450 belts (room 4.2 × 8 m). 4 lanes would give 104 but leaves only 5 mm of slack per
lane with profile dividers — rejected. Layout: png/Room_4x8_Layout.png.

### S2 — Main belt + QR + P1

| # | Item | Qty | Spec | Where + what to type | Est. € |
|---|---|---|---|---|---|
| 2.1 | Main belt conveyor | 1 | **300 mm wide × 3200 mm long** (was 3600 — with two buffer belts ending at u 3360 the belt only has to reach u ~3580; 3600 is fine if already quoted), PVC, alu frame, NEMA23 stepper + driver (indexes one row at a time, stops on PE3), belt top 900, side rails | **same seller, same order as 1.1** (candidate A / B above) | 380–480 |
| 2.2 | End stop + PE3 | 1 | bent 2 mm alu stop at the belt end + photo-eye | DIY + photo-eye as 1.3 | ~15 |
| 2.3 | NT-90 bracket | 1 | 20×20 profile arm, scanner ~150 mm above the label | DIY, profile as 1.2 | ~15 |
| 2.4 | Pusher **P1** (belt → pan) | 1 | belt-drive linear module, **500 mm effective stroke** (corrected 2026-08-17 from 400 — see the stroke calculation under this table), NEMA23, blade **150 × 40** pushing the bag's **bottom edge**, 40–80 mm/s out / 300 mm/s back, one limit switch = home (retracted) | **Preferred:** [YIDI STM100 / HM90B belt-drive linear module, effective travel 200–1000 mm, ~€70–436](https://www.alibaba.com/product-detail/YIDI-New-High-Speed-400MM-STM100_1601210932135.html) — pick *effective travel 500 mm*, profile HM90B (Hebei Yidi, 3 yrs, 4.6/5, 393 reviews, verified) · **Cheaper:** [MF45 synchronous belt linear module, effective stroke 100–1000 mm, ~€41–70](https://www.alibaba.com/product-detail/MF45-Synchronous-Belt-Linear-Module-Silent_1601882986478.html) (Wuxi Yiqianyuan, only 1 yr old) | 60–150 |
| 2.5 | Side guides | — | 20×20 profile | as 1.2 | ~20 |
| | **S2 subtotal** | | | | **~490–680** |

**P1 stroke — why 500 and not 400** (all v from TR-7, `scripts/tr7_room_sketch.py`):

| | v (mm) | |
|---|---|---|
| blade parked, clear of the indexing bags | 2580 | main belt near edge is 2600 |
| main belt | 2600 → 2900 | 300 wide, the bag lies **across** it (225 long in v, 75 mm of slack) |
| gap (balance stands on its own plinth) | 2900 → 3000 | 100 mm, needs a bridge tongue — see below |
| pan plate | 3000 → 3250 | centre 3125 = the sealer centre line |
| blade at end of push = bag's bottom edge | **3012.5** | bag then sits 3012.5 → 3237.5, centred on the pan |
| **travel needed** | **432.5 mm** | → buy the next size up, **500 mm** |

At 400 mm the blade stops at v 2980 and leaves the bag 20 mm short of the pan plate,
hanging over the gap. Three things follow from this table:

- **The blade face is the datum.** Wherever the bag started in the 75 mm of belt slack,
  it ends where the blade ends — so P1's end position is what sets the 22 mm mouth
  overhang at the sealer bands. Home on the limit switch and always drive the push from
  home; never count steps from wherever it happens to be.
- **Blade 150 mm wide, not 200.** The fork blades sit at u 400 and 610 (210 mm apart) and
  the bag + P1 blade must pass between them: 150 covers the 130 mm bag with 10 mm each
  side and still leaves 30 mm to each fork blade. 200 would leave 5 mm.
- **Bridge the 100 mm gap.** The mouth edge cantilevers over it before the bottom edge
  leaves the belt. A 2 mm PTFE-faced tongue bolted to the **belt** frame (never to the
  balance) reaching to ~5 mm short of the pan plate, top flush at 900, fixes it and keeps
  the balance isolated.

### S3 — Slope 1 + balance / double check + pushers P2 P3 + reject

**Layout agreed 2026-08-18 (Saad):** main belt end → **slope 1** (3D printed) → balance pan → **P2 faces the main belt** (reject) / **P3 faces the sealer slope** (pass) → **slope 2** (3D printed) → **sealer pan** with **left + right printed guides** → **P4 faces the sealer ENTRANCE**, **P5 faces the sealer FRONT** → FR-900. The pan and the sealer pan sit lower than the belt (each one slope-fall down); the two slopes and the L/R guides are printed in-house **after** the belts and the FR-900 are placed and the real gaps are measured (Saad designs them once the belt pulley diameter is known).

| # | Item | Qty | Spec | Where + what to type | Est. € |
|---|---|---|---|---|---|
| 3.0 | **Slope 1** (3D printed) | 1 | chute from the main-belt discharge edge down to the balance pan; fall 20–30° (bench-test which angle a flat bag slides at on PTFE tape), PTFE tape on the running face, two low side walls. PLA is fine (no heat). Top edge follows the belt end-pulley radius → **design after the belt is here** | printed in-house | ~5 filament |
| 3.1 | Precision balance — **CHOSEN 2026-08-17 (Saad): XINGYUN XY-2C**, replaces the Kern PFB 600-2 | 1 | 0.01 g, 1100 g, Ø 130 mm pan, LCD, external calibration; same family as the one already used at the filling station | [XINGYUN XY-2C 1100 g / 0.01 g precision balance, €69.76 (Himmel Changzhou Scientific Instruments, 8 yrs, verified, 4.9/5 (60), 42 sold)](https://www.alibaba.com/product-detail/1100g-0-01g-XY-2C-Precision_1601118363628.html) — **RS232 is OPTIONAL on this listing → Lukas must order it WITH the RS232 interface**, ask for continuous-output mode and the protocol / command sheet (baud, frame format), and a DB9 cable · fallback if the RS232 version can't be had: Kern PFB 600-2, kern-sohn.com, ~€350 | ~70–90 |
| 3.2 | ~~Calibration weight~~ | — | **DROPPED 2026-08-17 (Saad).** Keep any known 100–200 g object (a weight from downstairs, or a bag weighed once on a good scale) for the 10-s morning check — cheap balances drift more than Kern, so do the check | 0 |
| 3.3 | Plinth + anti-vibration pads | 1 | 40×40 profile frame on its own feet (never on a belt frame). **Pan top is no longer 900** — one slope-fall below the main belt (~830 if slope 1 falls 70); legs adjustable, height fixed on the built line | profile as 1.2 · **AliExpress:** "anti vibration rubber mount M8 30x30" | ~90 |
| 3.4 | Pan plate + PTFE tape | 1 | 250 × 250 × 2 mm alu, PTFE tape on top, small lip on the slope-1 side so the arriving bag stops on the pan | DIY · **AliExpress:** "PTFE adhesive tape glass fiber 50mm high temperature" | ~15 |
| 3.5 | Pusher **P2** (reject) | 1 | belt-drive linear module, **800 mm effective stroke**, NEMA23. Mounted on the far side of the balance, **facing the main belt**: pushes a failed bag off the pan toward the main-belt side, into the reject tray beside slope 1. Blade on the bag's **bottom edge**. 800 mm kept — it still reaches if the tray ends up on the other side | **same seller and same order as 2.4** — pick *effective travel 800 mm*, HM90B | 100–200 |
| 3.5b | Pusher **P3** (pass → sealer slope) | 1 | belt-drive linear module, **500 mm effective stroke**, NEMA23, mounted **behind the balance** with the blade reaching over the pan, **facing slope 2**. Pushes a passed bag off the pan onto slope 2, on the bag's **side seam** | **same seller and same order as 2.4** — pick *effective travel 500 mm*, HM90B | 70–150 |
| 3.6 | Reject tray | 1 | 250 × 260 open box, PTFE lip, ~10 flat bags. On the **main-belt side** of the balance, beside slope 1, below pan level | DIY sheet / local shop | ~15 |
| 3.7 | Photo-eye PE4 (bag on pan) | 1 | as 1.3 | as 1.3 | 4–12 |
| 3.8 | USB–RS232 adapter | 1 | genuine FTDI chip (Prolific clones drop bytes) | **Example 2026-08-17:** [Mindpure industrial USB to RS232 DB9 cable](https://www.alibaba.com/product-detail/Mindpure-Industrial-USB-to-RS232-DB9_1600750477698.html) — **buy the same thing locally instead** (any electronics shop / amazon.de → "USB RS232 FTDI"), faster; check the balance's port is DB9 male or female, €2 gender changer if needed | ~12 |
| | **S3 subtotal** | | | | **~690–900** |

**Lukas must confirm with the linear-module seller (covers 2.4, 3.5, 3.5b, 4.5, 4.6 — FIVE modules in one order), before paying:**
1. **Belt drive, not ball screw.** A ball screw at 800 mm is slow and whips; the two
   ball-screw listings that came up in the search are the wrong product for this.
2. **Is the NEMA23 stepper motor included in that price, and the driver?** These modules
   are usually quoted bare. If bare, we already buy DM542 drivers (8.4) — then just order
   the module **with a NEMA23 motor, without controller**.
3. **"Effective stroke / effective travel" = the travel of the carriage**, not the length
   of the body. We need **500, 800, 500, 500 and 300 mm** of *travel* (P1, P2, P3, P4, P5).
4. Speed at least 300 mm/s (we run 40–80 mm/s, so anything sold as "high speed" is fine),
   horizontal load ≥ 5 kg, one limit switch each end if they offer it.
5. Same profile family (HM90B) for all five → **one spare belt fits every module**.
6. Price **DAP Germany**, lead time. (Listed shipping on these was €28–30 per piece,
   40–50 days by sea — ask for air if that matters.)

### S4 — Slope 2 + sealer pan + printed L/R guides + pushers P4 P5 (no belt)

| # | Item | Qty | Spec | Where + what to type | Est. € |
|---|---|---|---|---|---|
| 4.1 | **Slope 2** (3D printed) | 1 | chute from the balance pan down to the sealer pan, same build as 3.0 (fall 20–30°, PTFE tape face, low side walls). **PETG or ABS, not PLA** — it ends next to the FR-900 heater block. Printed once the heights are fixed on the built line | printed in-house | ~8 filament |
| 4.2 | Sealer pan | 1 | flat 300 × 250 × 2 mm alu/SS tray at the foot of slope 2, PTFE tape face, 2 mm lip on the far edge so the bag stops square. The bag waits here for P4 / P5. Top one slope-fall below the balance pan (~760 if slope 2 falls 70) — **the FR-900 belt top comes down to match** (adjustable legs / blocks; check the range) | local sheet-metal shop (bring TR-7 + one real bag) | ~35 |
| 4.3 | Printed guide, **LEFT + RIGHT** parts | 2 | two-piece V sitting on the sealer pan: the bag lands between them, they square it and lead its mouth into the band gap so the mouth edge arrives 22 mm over the band line. Slotted mounting so the opening is tuned on the line for 145 / 185 / 225 mm bags. **PETG or ABS** (heat) | printed in-house — design after the FR-900 is placed and slope 2 is measured | ~10 filament |
| 4.4 | Photo-eyes PE5, PE5b, PE6 | 3 | PE5 bag on the sealer pan · PE5b mouth against the printed guide · PE6 bag entered the bands | as 1.3 | 4–12 ea |
| 4.5 | Pusher **P4** (into the sealer) | 1 | belt-drive linear module, **500 mm effective stroke**, NEMA23. **Faces the ENTRANCE side of the FR-900** — the main stroke: pushes the bag off the pan, between the printed guides, into the bands. Exact mounting fixed on the built line | **same seller and same order as 2.4** — pick *effective travel 500 mm*, HM90B | 70–150 |
| 4.6 | Pusher **P5** (front side of the sealer) | 1 | belt-drive linear module, **300 mm effective stroke**, NEMA23. **Faces the FRONT side of the FR-900**, across P4's stroke — squares the bag against the printed guide and sets how deep the mouth sits, before P4 feeds it in. Stroke order fixed on the built line | **same seller and same order as 2.4** — pick *effective travel 300 mm*, HM90B | 60–120 |
| 4.7 | Filament | — | 1 kg PETG (slope 2 + L/R guides, near the sealer) + 1 kg PLA (slope 1). Print the running faces solid, then PTFE-tape them | any EU filament shop | ~40 |
| | **S4 subtotal** | | | | **~250–420** |

Sheet-metal visit now covers only 4.2 (sealer pan) + 3.6 (reject tray). Slope 1, slope 2 and the L/R guides are Saad's prints, designed **after** the belts arrive (pulley diameter → slope-1 top edge) and the FR-900 is standing (belt-top height → slope-2 length, band gap → guide opening).

### S5 — Sealer (owned FR-900) — add-ons only

| # | Item | Qty | Spec | Where + what to type | Est. € |
|---|---|---|---|---|---|
| 5.1 | ~~"Sealer ready" sensor~~ | — | **DROPPED 2026-08-18 (Saad).** Was a K-type thermocouple + MAX6675 on ESP32-A, M6 probe screwed into the heater block. It existed only to tell the PC when the sealer was hot again *after 5.2 switched it off* — and 5.2 is gone too, so the question never gets asked. The FR-900 regulates itself and runs all shift; its own 0–300 °C display is the "is it hot" check, and an unsealed doypack is visible at the nose. Also drops the ESP32 SPI bus (SCK 18 / SO 19 / CS 5) and spares drilling a probe into a working machine. ~~ **CHOSEN 2026-08-17:** [OKY3076 MAX6675 module + K-type M6 screw probe, €0.86–2.46, MOQ 20 pcs (Okystar, HK)](https://www.alibaba.com/product-detail/OKY3076-MAX6675-Temperature-Measurement-Module-K_1601763674316.html)~~ | 0 |
| 5.2 | ~~Sealer power relay K1~~ | — | **DROPPED 2026-08-18 (Saad).** Was a 24 V / 30 A relay switching the FR-900 mains. Cycling a 500–700 W band heater off every evening only bought a 5–10 min warm-up at each cold start and needless thermal cycling of the PTFE bands — the wear item. The sealer now stays plugged into its own wall socket; the worker switches it on in the morning. **K2 and K3 (8.14) are unaffected — order 2 of these, not 3.** ~~ **CHOSEN 2026-08-17:** [Aizesion 1-channel 30 A relay module, optocoupler, €1.23–2.01, MOQ 1 (Shenzhen Aizesheng, 4 yrs, 4.7/5)](https://www.alibaba.com/product-detail/Aizesion-1-Channel-30A-Relay-Module_1601060601098.html)~~ | 0 |
| 5.3 | Photo-eye PE7 (bag exited the nose) | 1 | as 1.3 | as 1.3 | 4–12 |
| 5.4 | FR-900 spares | — | ~~2 PTFE bands + PTFE belt + heating element~~ **DROPPED from the buy list 2026-08-17** (Saad: sealer is owned, no need now). Wear item — when the bands glaze/wear (months), ask the FR-900 seller | 0 |
| 5.5 | Stand / feet | — | FR-900 **horizontal, bag flat**: belt on the aisle side, head + bands on the table side, belt top 900, head ending at the table front, nose past the parked bucket, no leg under the nose | — | ~0 |
| | **S5 subtotal** | | | | **~4–10** (was ~40–70 before 5.1 + 5.2 were dropped) |

Checked 2026-08-17: belt ~100 mm wide (hence 4.3), 3 kg max, 6–12 m/min, seal 6–15 mm, no external I/O (hence 5.1).

### S6 — Gantry + bucket + bin table

| # | Item | Qty | Spec | Where + what to type | Est. € |
|---|---|---|---|---|---|
| 6.1 | XY belt gantry, assembled | 1 | **X 3600 / Y 1200 cantilevered**, NEMA23, closed-loop X | **Candidate A (ask first):** [JUFENGJK WDT5050A 3-axis belt-driven gantry, custom length, 15 kg horizontal / 10 kg side, ≤2000 mm/s, from €435, MOQ 1](https://www.alibaba.com/product-detail/JUFENGJK-Xyz-3-Axis-Gantry-Robot_1601639678915.html) — Shenzhen Jufeng Jingke Automation (4 yrs, 5/5 (9), 60% reorder) — photo shows dual X rails + Y bridge, good for 3.6 m; send it the **Part A email** · **Candidate B (2026-08-17):** [RYK50M XY two-axis belt gantry, stroke 50–6000 mm, 3 kg, ≤2000 mm/s, ±0.04 mm, base price ~€600 (Dongguan Jiayi Intelligent Equipment, 4 yrs)](https://www.alibaba.com/product-detail/RYK50M-China-Made-Customized-Length-High_1601695802552.html) — Y cantilevered on X like our sketch; ask: price at 3600 × 1200, X support feet spacing, motor + driver included or bare · **Candidate C:** [FUYU XYZ stage, customized stroke 50–3900 mm, belt or ball screw, 3–100 kg, ±0.02–0.05 mm, list €1,076 (Chengdu Fuyu, 13 yrs, verified, 4.4/5 (137), 1.5 yr warranty, test report + video inspection)](https://www.alibaba.com/product-detail/FUYU-XYZ-Stage-3-Axis-Motorized_1600469175290.html) — listing is generic and shows MOQ 2: the email must say **belt drive, XY only, ONE unit**; expect the highest quote · **EU alternative:** igus.de → "drylin linear gantry ZLW" — **send Part A to all three, take the best DAP-Germany quote** | 1,000–1,900 |
| 6.2 | Stepper drivers X, Y | 2 | DM542 class (or CL57T + encoder motor for closed-loop X) | **same order as 8.4** (Jkongmotor DM542, 8 pcs total) — skip if the gantry seller includes drivers · **EU stock:** omc-stepperonline.com → "DM542T" | 5–13 ea |
| 6.3 | Motion controller | 1 | **MKS DLC32 V2.1** (ESP32 CNC board, runs FluidNC, G-code over WiFi) | **Preferred:** AliExpress "MKS DLC32 V2.1" from the seller named **"Makerbase Official Store"** (~€25–30, genuine) · **Fallback found 2026-08-17:** [MKS DLC32 V2.1 board only, €8.72–9.60 (Yiqi Innovation Shenzhen, 1 yr, no reviews)](https://www.alibaba.com/product-detail/Makerbase-MKS-DLC32-V2-1-Laser_1601876310085.html) — price says clone; if used, order 2 | 9–35 |
| 6.4 | Limit switches | 4 | usually included with the gantry | **AliExpress:** "SS-5GL micro limit switch" or "LJ12A3-4-Z/BX inductive proximity switch NPN" | 2–6 ea |
| 6.5 | Tip servo | 1 | ≥ 20 kg·cm, metal gear, 180° | **CHOSEN 2026-08-17:** [DSSERVO RDS3225 digital servo, 180/270°, metal gear, €7.85, MOQ 1 (Shenzhen Keyongbang, 4 yrs, 4.5/5 (322))](https://www.alibaba.com/product-detail/RDS3225-Robot-specific-Servo-with-180_1600867399238.html) — pick **180°**; photo shows the 20 kg sister model, 20 or 25 kg both fine | ~8 |
| 6.6 | Bucket + L-hanger + pivots | 1 | **off-the-shelf box** (Saad, 2026-08-17: buy one that fits, don't print): inside ≥ 240 × 140, height 100–120, smooth PP, ≤ 0.5 kg → a **Eurobox 300 × 200 × 120** (inside ~265 × 165 × 115) fits a flat 130 × 225 bag with margin; drill 2 pivot holes; 8 mm alu L-hanger **570 mm forward** of the Y carriage stays DIY | **Alibaba:** "plastic stackable storage box 300x200x120 PP" · **EU / local:** amazon.de → "Eurobox 30x20x12" or any Sichtlagerkasten of that size | ~5–15 |
| 6.7 | Bin table | 1 | 40×80 profile frame **3630 × 1250**, top at 550, 18 mm board with a printed 22 × 5 grid, 6 adjustable feet | **EU:** motedis.com / dold-mechatronik.de → "Aluprofil 40x80 Nut 8" (they cut to length) + local board | 250–350 |
| 6.8 | Cell trays (replace the bins AND the glued lattice) | **110** (+5) | loose open trays, 3 mm HDF/PP, outer ~160 × 245 × 60, inner ~154 × 239 (a 130 × 225 bag lies flat), QR label on the front wall; they sit in a low glued locating grid (~20 mm) on the board, 22 × 5 pitch 165 × 250, and lift straight out for pack-out (2026-08-28 — the LF 221 bin pick was 191 × 128 inside, too small; the glued lattice couldn't be lifted) | local laser/CNC shop (DXF on request) | ~1.5–2.5 ea |
| 6.9 | X-rail wall legs | 2 | 80×80 profile 1100 + brackets + M10 anchors (skip if you take the supplier's floor stand) | **EU:** as 6.7 → "Aluprofil 80x80" | 60–90 |
| 6.10 | Photo-eye PE8 (bag in bucket) | 1 | as 1.3 | as 1.3 | 4–12 |
| 6.11 | Drag chain + cable | — | 15×30 chain 4 m, 4-core shielded motor cable, 6-core signal | **Chain CHOSEN 2026-08-17:** [Bridge-type nylon drag chain, €1.92/m (Shandong Zhongde, 9 yrs, verified, 4.7/5 (534))](https://www.alibaba.com/product-detail/Bridge-Type-Plastic-Cable-Drag-Chain_1600823319768.html) — pick **15×30** if offered, else **15×20**; 4 m + end brackets; skip if the gantry seller includes one · cable: **AliExpress** "4 core shielded cable 0.5mm2" or local wholesaler (8.11) | ~50 |
| | **S6 subtotal** | | | | **~1,900–3,100** |

The 3.63 m table and the 3.6 m X rail do not fit through a door: profile is cut to length and bolted in the room; ask the gantry seller whether the X body ships in one piece or two.

### S8 — Control cabinet + electrics + network

| # | Item | Qty | Spec | Where + what to type | Est. € |
|---|---|---|---|---|---|
| 8.1 | ESP32-A | 1 (+1 spare) | ESP32 DevKitC, WROOM-32, 38 pin | **CHOSEN 2026-08-17:** [ESP32 WROOM-32 38-pin dev board, CP2102, €2.71, MOQ 2 (Shenzhen Shengtaixin, 5 yrs, 4.8/5 (913), 214 sold)](https://www.alibaba.com/product-detail/Type-C-Micro-38Pins-ESP32-ESP_1601305074524.html) — pick option **"ESP32 38P CP2102 TYPE C"**, qty 2 | ~6 |
| 8.2 | 24 V input boards | 2 | 8-channel optocoupler isolation, 24 V → 3.3 V, DIN mount | **CHOSEN 2026-08-17:** [Hualian HL-OI-VT-8 8-channel optocoupler isolation board, DIN rail, €6.98, MOQ 1 (Shenzhen Hualian, 13 yrs, 5/5 (51))](https://www.alibaba.com/product-detail/1-8V-3-3V-5V-12V_1600463016284.html) — options: **Input 24V**, **Output 3.3V**, the **-N (NPN)** variant, qty 2 | ~7 ea |
| 8.3 | Relay board | 1 | 4-channel, 24 V coil, optocoupler input | **CHOSEN 2026-08-17:** [Relay module with optocoupler, 1/2/4/6/8-way, 5/12/24 V, €1.84 (Southern Electronics Tech, 7 yrs, verified, 4.8/5 (327))](https://www.alibaba.com/product-detail/Factory-wholesale-5V-12V-24V-Relay_1600313532705.html) — pick **4-way, 24V** | ~2 |
| 8.4 | Stepper drivers | 5 (+1 spare) | DM542 class: 2 buffer belts, main belt, gantry X, gantry Y (the five pushers are 24 V rod actuators on BTS7960 — no stepper driver) | **CHOSEN 2026-08-17 (covers 6.2 too, order 8):** [Jkongmotor DM542 microstep driver, €5.24–13.08, MOQ 1 (Changzhou Jkongmotor, 13 yrs, verified, 4.9/5 (271), CE)](https://www.alibaba.com/product-detail/Wholesale-Price-Original-Microstep-DM860H-DM860_1600281006562.html) — listing bundles DM860/DM556/DM542: pick the **DM542** option. Same seller sells NEMA23 motors if a belt/pusher arrives bare | 5–13 ea |
| 8.5 | 24 V PSU | 2 | **Mean Well LRS-350-24** (one belts/pushers, one gantry) — buy **genuine in the EU**, clones are the classic mystery-fault | **EU:** reichelt.de / voelkner.de / amazon.de → "Mean Well LRS-350-24" | ~30 ea |
| 8.6 | E-stop | 1 | mushroom, 22 mm, **2 NC**, latching — breaks driver enable + pusher power in hardware | **EU:** conrad.de / reichelt.de → "Not-Aus Schalter 22mm 2 Öffner" | ~10 |
| 8.7 | Stack light | 1 | 24 V, green/amber/red + buzzer, above the door on the inside, visible from the corridor when it opens (the room **has a 60 cm door** — measured 2026-08-18) | **Candidate 2026-08-17 (not screenshotted, Lukas checks options):** [Warning tower light, 1/2/3 layer](https://www.alibaba.com/product-detail/Warning-Tower-Light-1-2-3_1601112388751.html) — pick **3 layer, DC 24V, with buzzer**, red/amber/green · **EU:** conrad.de → "Signalsäule 24V" | 20–35 |
| 8.8 | Door switch (optional, recommended) | 1 | **BACK ON THE LIST 2026-08-18 — the room has a 60 cm door** (was dropped 08-17 on the "no door" assumption). Magnetic reed contact (NC) on the door → spare input opto board 2 / IN4: door opens = belts + gantry pause, START resumes | **EU:** reichelt.de → "Reedkontakt Magnetkontakt Aufputz" · any MC-38 alarm contact | ~5 |
| 8.9 | Enclosure + DIN rail + terminals | 1 | **800 × 600 × 250** (corrected 2026-08-17 by the electrical guide: 8 drivers + 2 PSUs + I/O boards need ~720 mm of plate), IP54+, 2 m DIN rail, ~40 terminals, 3 m 40×40 duct, ferrule kit, glands, 2-pole main switch 16 A, C10 + C6 breakers | **EU:** reichelt.de / conrad.de → "Schaltschrank 800x600x250" (heavy — do not ship from CN) | 100–150 |
| 8.14 | E-stop power relays K2, K3 | 2 | Aizesion 30 A module, 24 V coil — E-stop NC1 drops both coils → all 8 drivers lose 24 V (hardware, no software) | [same Aizesion listing](https://www.alibaba.com/product-detail/Aizesion-1-Channel-30A-Relay-Module_1601060601098.html), **order qty 2** (was 3 — the third was K1, dropped with 5.2), "ordinary version 24V" | ~2 ea |
| 8.15 | MCP23017 I2C GPIO expander | 1 (+1) | 16 IO: the 9 photo-eyes, START, E-stop monitor in; relay board out. The ESP32's ~19 usable pins are used up by 8 STEP/DIR + 3 ENA + UART + I2C | **AliExpress:** "MCP23017 module I2C 16 bit" | ~2 |
| 8.16 | Buck 24 V → 5 V 3 A | 1 | ESP32-A supply from the 24 V rail | **AliExpress:** "LM2596 buck 24V to 5V 3A" | ~2 |
| 8.17 | Buck 24 V → 6 V 5 A | 1 | bucket servo supply (RDS3225 4.8–8.4 V, up to 3 A stall — never from the DLC32 5 V pin) | **AliExpress:** "DC-DC buck converter 24V to 6V 5A adjustable" | ~3 |
| 8.10 | Network | 1 | 8-port gigabit switch + Cat6; PC on a fixed IP; small WiFi AP if the room has no coverage | any EU shop → "8 port gigabit switch" | 20–40 |
| 8.11 | Cabling | — | 0.75 mm² 24 V wire (blue/brown), 4-core shielded motor cable **25 m**, 3-core sensor cable **40 m**, 40×40 duct **12 m**, labels (room 4.2 × 8 m: cabinet → X rail ~3.5 m, belts 3450) | local electrical wholesaler | ~80 |
| 8.12 | PC + screen | owned | 2 USB + Ethernet; 22" screen at the door showing the batch page | owned | 0 |
| 8.13 | Spare photo-eyes + fuses | 3 + set | as 1.3; 5 × 20 glass fuses | as 1.3 | ~25 |
| | **S8 subtotal** | | | | **~450–620** |

### S7 — Pneumatics — DELETED (all pushers electric)

### Totals (new items only)

| Section | Low € | High € |
|---|---|---|
| S1 buffer belts (3 × 600 mm) | 1,500 | 2,300 |
| S2 main belt + QR + P1 | 490 | 680 |
| S3 balance + fork + reject | 620 | 750 |
| S4 slope 2 / sealer pan / printed guides | 120 | 150 |
| S5 sealer add-ons | 40 | 70 |
| S6 gantry + table + bins | 1,900 | 3,100 |
| S8 cabinet + electrics + network | 450 | 620 |
| **Total** | **≈ 5,100** | **≈ 7,700** |

Ask every CN seller for **DAP Germany** in the first message — shipping is the line that surprises.

### EU shop links — verified 2026-08-17 (page fetched, name + price seen)

| Row | Item | Link | Price seen |
|---|---|---|---|
| 8.5 | Mean Well LRS-350-24 | [meltbro.de](https://meltbro.de/mean-well-lrs-350-24-netzteil-350w-24v-ultraflach-30mm-zb-ender-3-cr-10.html) (reichelt does not stock it; alt amazon.de B07F45JCQP) | €45.99 |
| 8.6 | E-stop 22 mm 2 NC, Schneider XB4BS8444 | [reichelt.de](https://www.reichelt.de/de/de/shop/produkt/pilzdrucktaster_not-aus_2_effner_fuer_22_mm-221641) (generic on conrad.de ~€10–15) | €35.80 |
| 8.9 | Cabinet, steel, Rittal AX 800×600×300 (preferred) | [reichelt.de](https://www.reichelt.de/de/de/shop/produkt/kompakt-schaltschrank_ax_800_x_600_x_300mm-327970) | €268.80 |
| 8.9 | Cabinet, plastic ABS, Fleet Pro 800×600×260 | [reichelt.de](https://www.reichelt.de/de/de/shop/produkt/schaltschrank_-_fleet_pro_800_x_600_x_260_mm_ip67_grau-439651) | €174.00 |
| 8.9 | Terminals Phoenix UT 2,5 (per piece) | [reichelt.de](https://www.reichelt.de/de/de/shop/produkt/universal-terminal_0_14_-_2_5_mm_grau-55942) | €0.99 from 50 |
| 8.9 | MCB C10 Siemens 5SL6110-7 | [reichelt.de](https://www.reichelt.de/de/de/shop/produkt/leitungsschutzschalter_char_c_10_a_1_polig-155579) | €10.90 |
| 8.9 | Wiring duct 40×40, 1 m (buy 3) | [reichelt.de](https://www.reichelt.de/de/de/shop/produkt/verdrahtungskanal_40x40_mm_1000_mm-338227) | €3.80 |
| 6.8 | Bins LF 221, pack of 5 (110 = 22 packs) | [schaefer-shop.de](https://www.schaefer-shop.de/p/4-sichtlagerkaesten-lf-221-1-sichtlagerkasten-gratis-2-6-l) | €17.79 net / 5 |
| 6.7 / 6.9 / 1.2 | Alu profile 40x80L Nut 8 · 80x80L Nut 8 · 20x20 Nut 6, cut to length | [motedis 40x80](https://www.motedis.com/de/Aluprofil-40x80L-I-Typ-Nut-8) · [80x80](https://www.motedis.com/de/Aluprofil-80x80L-I-Typ-Nut-8) · [20x20](https://www.motedis.com/de/Aluprofil-20x20-B-Typ-Nut-6) | on site |
| 6.6 | Bucket box 300×200×120 PP, pack of 5 | [kaiserkraft.de](https://www.kaiserkraft.de/behaelter-zum-aufbewahren/stapelkaesten-und-kisten/industriebehaelter/volumen-5-l-lxbxh-300-x-200-x-120-mm-ve-5-stk/p/M1007885/) (or amazon.de "Eurobox 30x20x12" ~€8) | €54.90 net / 5 |
| 3.8 | FTDI USB–RS232 DB9 socket 1.8 m, DELOCK 67382 (plug version 66461 €17.20) | [reichelt.de](https://www.reichelt.de/de/de/shop/produkt/usb_konverter_a_zu_rs-232_sub-d_9_buchse_ftdi_1_8_m-420502) | €18.22 |
| 1.4 | START button green LED 24 V 1NO+1NC, Schneider XB5AW33B5 | [reichelt.de](https://www.reichelt.de/de/de/shop/produkt/leuchtdrucktaster_harmony_xb5_kunststoff_gruen_22mm_1s_1_-382268) | €25.22 |
| 8.10 | TP-Link TL-SG108 | [reichelt.de](https://www.reichelt.de/de/de/shop/produkt/switch_8-port_gigabit_ethernet-130389) | €22.90 |
| 6.1 alt | igus DLE-LG-0002 belt gantry (quote) | [igus.de](https://www.igus.de/product/dle-lg-0002) | quote |
| 6.2 alt | OMC DM542T EU warehouse (RatRig) | [ratrig.com](https://ratrig.com/stepper-driver-omc-dm542t.html) | €46.49 |

Not verified (search only): 2-pole 16 A main switch, C6 breaker — any brand at reichelt/conrad.
EU prices came in above the early guesses: S8 is ~€650–850, not ~500.

### Order sequence

1. **Alibaba enquiry 2 — the gantry** (Part A email). 4–8 weeks. Send today.
2. **Alibaba enquiry 1 — the 4 belts**, one seller, one order. 3–5 weeks.
3. **XY-2C balance WITH RS232** (Alibaba, 2–3 weeks) and one AliExpress basket with every small part (S2.4, S3.5, S5, S6.2–6.5, S6.10–6.11, S8.1–8.4, 8.7–8.8).
4. **EU shops**: PSU, E-stop, enclosure, switch, profile, bins.
5. **Local**: sheet-metal visit (S4), table board, cable.

### Measure / test before clicking buy

- ~~Room length~~ measured 2026-08-18: **4.2 × 8 m → 3450 belts.** Still open: the **staircase** and the **60 cm door** for a 3.9 m crate.
- Downstairs **fill rate** — the batch size you will actually run.
- **Bench, one afternoon with your FR-900:** a flat open 20 g bag pushed on its side seam off a pan plate, along a converging mouth guide, onto the FR-900 belt (horizontal, head on the far side); and 4 flat bags over a 25 mm nose onto a stopped 300 mm belt.

### B-sellers found so far (2026-08-17)

Belts — two candidates from Saad's search, both custom manufacturers, ask both:
"Custom Size Food Grade PVC Adjustable" (alibaba 1601885523234) and
"LANGLE Automated Conveyor Non-standard Production" (alibaba 1601060547314).
Rejected: portable/incline conveyors, desktop mini conveyors (too short).
Linear actuators — **Changzhou Jkongmotor** (13 yrs, 4.9/5, ball-screw + custom,
alibaba 1600484501429) came up in the belt search: wrong for belts, **keep for the
pushers (2.4 / 3.5)** — but ask for **belt drive**, not ball screw, at 400/800 mm.

## PART C — the manual steps (what a human still does)

### C1. Every batch — the worker (~8 min of hands-on time upstairs)

1. Downstairs: print, label, fill the batch (~100 bags). Put them flat in a tote,
   label up.
2. Carry the tote up, set it on the stand at the load spot (3 steps from the door).
3. Look at the stack light: **green** = sealer hot, gantry homed, ready. (Amber =
   warming up, wait; red = fault, read the screen.)
4. Load the belts: **3 flat bags per row, label up, bottom toward you** (mouth toward
   the far wall). When the row photo-eyes see 3 bags the belt steps back one row by
   itself. Fill belt 1, then 2 (26 rows total). Any bag that will not lie
   flat (bulged, mis-sealed label) stays in the tote and goes back downstairs.
5. Press **START** and leave. (The stack light above the door tells whoever comes in; with the door switch fitted, opening the door pauses the line — press START again. Old text: no door — the stack light at the stair
   opening tells whoever comes up whether the line is running.)
6. Come back ~30 min later. Green steady = batch done. Amber = paused, screen shows why
   (bag outside the bucket, PC unreachable) — clear it and press START again.
7. Take the **reject tray** (weight fails and QR no-reads, still open) back down for
   top-up; they go through the same top room again with the next batch.
8. **Pull completed bins**: the screen (later: bin LEDs) lists which bins are complete →
   carry to shipping; put the empty bins back in the **same slots**. Bins behind the
   sealer (4 in the front row) are allocated last, reach over the sealer body.
9. Next batch.

### C2. Every day (5 min)

- Morning: switch the FR-900 on at its own switch and let it come up to temperature
  (5–10 min, watch its own 0–300 °C display). Nothing else — no relay, no interlock.
- Evening: switch the sealer off at its own switch, empty the reject tray, wipe the pan plate, both slopes,
  the sealer pan and the printed guides with a dry cloth (PTFE surfaces), glance at the fault log on the
  screen. E-stop or main switch off.

### C3. Every week (15 min)

- Balance: put the **known check object** (any 100–200 g weight, or a bag weighed once on a
  good scale) on the pan plate, run the check on the screen; the PC logs it and refuses START
  if it drifts > 0.03 g. Wipe the pan. (Formal F1 weight dropped 2026-08-17.)
- Bands: check the two PTFE sealing bands and the FR-900 conveyor belt for wear; when they
  glaze or fray, order spares from the FR-900 seller (5.4 — not bought up front). Wipe the
  heater blocks cold.
- Photo-eyes: wipe all lenses. Guide rail: run one bag by hand along it, mouth edge
  must land on the band line (the slotted holes are for this, then leave them).
- Bucket: PTFE tape intact; a sealed bag slides out when tipped 110°.
- Belts: tension by hand (a 600 mm PVC belt should deflect ~10 mm under a thumb).

### C4. When something is wrong (the screen says which)

| Message | What you do |
|---|---|
| "Bag outside bucket" | pick it up, drop it in the bucket by hand, START |
| Seals look weak or open | check the FR-900 is switched on and its display is at the set temperature; if the bands are glazed or frayed, replace them (5.4) |
| "PC unreachable" | line rejects everything by design; check the switch/WiFi, START again |
| "Gantry lost home" | press HOME on the screen (it re-homes on every batch anyway) |
| "Balance drift" | run the check-object test; if it fails twice, recalibrate (external cal) or call the seller |

---

## PART D — commissioning: one-time manual steps, in order (≈ 3 working days, 2 people)

1. **Table.** Cut and bolt the 3630 × 1250 × 520 frame, top board with the printed
   22 × 5 grid at 550, back edge 285 mm off the far wall, centred (185 mm spare each
   side). Level it. Drop in 110 bins.
2. **Wall legs + X rail.** Legs at u = 85 and 3915, tied to the wall; X rail underside at
   1000, parallel to the table front ±2 mm end to end.
3. **Y arm** (Route A: already on the X carriage). Check level and sag at the tip.
4. **L-hanger + bucket.** Plate 570 forward, bucket floor 700 / rim 820, servo on one
   pivot. Push the carriage by hand from Y 120 to 1305 and out to park: the bucket must
   clear every bin rim and sit under the FR-900 nose.
5. **FR-900.** Horizontal, belt on the aisle side, head on the table side, head ending
   at the table front (v ~4505 in the 4.2 × 8 layout), nose at u 1910, nothing under the nose. Belt top comes
   DOWN to the sealer-pan level (~760, not 900) once the heights in step 7 are set.
6. **Belts.** 2 buffer belts along the right wall (u 2130–3360, 3450 long), noses at v 3550; main
   belt v 3600–3900 across the room, end stop at u 380 (room 4.2 × 8 m; png/Room_4x8_Layout.png). Belt tops 900 ±2. Nose gap
   25–30 mm onto the main belt.
7. **Check station.** Heights first: main belt 900 → slope 1 → balance pan (~830) →
   slope 2 → sealer pan (~760) → FR-900 belt. Set the three heights with a level and one
   real bag, THEN Saad prints slope 1, slope 2 and the L/R guides to the measured gaps.
   Balance plinth (own feet), centre u 505 / v 4165 (4.2 × 8 layout); reject tray on the main-belt side
   beside slope 1; five pusher slides: P1 over the main belt end, P2 far side of the
   balance facing the main belt, P3 behind the balance facing slope 2, P4 facing the
   sealer entrance, P5 facing the sealer front.
8. **Cabinet.** PSUs, drivers, ESP32-A, input/relay boards, DLC32 on DIN rail; E-stop
   wired to K2/K3 (driver 24 V power); stack light above the door, door switch on a spare input; motor cables
   through chains; label every wire.
9. **Network.** Switch, PC on a fixed IP, DLC32 on WiFi or wired; ping everything.
10. **FluidNC.** Steps/mm from the seller's mm/rev, homing X− / Y− at the wall, soft
    limits, park position; jog to 4 corner bins and to park; set the servo dump angle.
11. **ESP32-A firmware.** Flash station17-derived firmware; with pushers **disconnected**
    calibrate: belt index distance (245 mm), main-belt stop position vs PE3, settle
    time vs the real balance, then P1 stroke, then fork strokes (reject / plate /
    sealer). Every timing is a `CALIBRATE` constant.
12. **Balance capture** (`python -m cbdoo.scales capture COM3 --seconds 30`), paste 10
    lines, tests green. QR read test on a real label at 150 mm.
13. **Bench tests, real bags:** 4 flat bags over the nose onto the stopped main belt ·
    P1 push onto the pan · fork push to reject and to the sealer · mouth edge on the
    band line (adjust the rail once) · sealed bag off the nose into the bucket · dump
    into a bin (front row and back row).
14. **Dry run** with 20 bags, then a full 78-bag batch with the worker doing C1 and a
    stopwatch on each step. Fix, then hand over.
