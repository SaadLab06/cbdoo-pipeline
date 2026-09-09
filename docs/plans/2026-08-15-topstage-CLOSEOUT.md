# TOP ROOM — CLOSEOUT (design frozen 2026-08-15)

> **CORRECTION 2026-08-17 — bags lie FLAT (Saad).** Everything below that says or
> implies upright bags is stale: the 90 mm pitch, the 2-lane 450 mm belts, the fit
> table in §1, the "vertical FR-900 = standing pouches" in §3. Flat 20 g bag = 130 ×
> 225 × 6 mm. Buffer belts are **600 mm wide, 4 lanes, 245 mm pitch** → 3 belts ×
> 9 rows × 4 = **108 bags** in a 5 m room (6 m: 13 rows → 156). Main belt 300 wide.
> Bags travel mouth toward the far wall; the FR-900 is used with the bag lying flat,
> mouth edge overhanging into the bands (head on the table side); nothing ever
> pushes a bag on its mouth edge. Room placement: `png/TR-7_Room_Sketch.png`;
> corner detail + comms: `docs/TOPROOM_CONTROL_AND_SOFTWARE.md`; buy list:
> `docs/TOPROOM_PRODUCT_LIST.md`.

Room: **4.0 m wide × 4.0–6.0 m long**, door in the **top-LEFT** corner
(corrected by Saad 2026-08-15 — earlier sheets drew it top-right; the whole
plan is mirrored, load spot stays 3 steps from the door, rack on the far
right wall). Floor stage does printing / labeling / filling. The top room
does everything else, unattended, in batches.

Drawings: **`pdf/TR-6_Belts_Check_Plan.pdf` (+ `_BW`) — CURRENT explainer
set, door left: 6A belts, 6B check/sealer, 6C room plan; regenerate with
`python scripts/tr6_drawings_pdf.py [bw]`.** Older: `svg/TR-5A_Plan_4m.svg`
(same design, drawn door top-right — read it mirrored) ·
`svg/TR-4B_Elevation.svg` (heights, still valid) · `svg/TR-4C_Sequence.svg`
(cycle, still valid) · `html/TR_How_It_Works.html` (visual doc for Lukas,
door top-right). Earlier design narrative:
`docs/plans/2026-08-14-topstage-buffer-layout-design.md`.

---

## 1. Does it fit? Yes, at every length.

Belts run along the room from the door end; rack + sealer at the far end.
2 lanes per belt, 90 mm pitch, 240 mm pulley/nose allowance.

| Room | Belt length | Belts | Bags buffered | Aisle |
|---|---|---|---|---|
| 4.0 × 4.0 m | 2.0 m | **3** | 114 | 2.1 × 2.5 m |
| 4.0 × 5.0 m | 3.0 m | 2 | 120 | 3.1 × 3.0 m |
| 4.0 × 6.0 m | 4.0 m | 2 | 164 (or shorter belts) | 4.1 × 3.0 m |

Ceiling: rack 1.9 m + gantry 0.3 m → **need ≥ 2.3 m clear**. Measure it.

## 2. How the bins work — CORRECTED 2026-08-16: HORIZONTAL, not a wall

> The vertical rack below was a carry-over from the 3 m-wide room (08-14)
> and was never the agreed design; route 3 of 2026-08-08 is a FLAT table.
> Restored: **110 top-open bins on a 3.63 × 1.25 m table at 550 mm**, an
> **X-Y carriage** (X rail on the far wall, cantilever Y arm) parks a bucket
> under the FR-900 nose, the sealed bag drops 80 mm in, carriage runs over
> the table, bucket dumps 110° into the bin. No chute, no Z, no ceiling
> requirement. Nothing upstream of the sealer changes. Far-end zone is
> 1.94 m deep (was 1.5). Everything: `docs/GANTRY_BUY_AND_SETUP.md`,
> `pdf/TR-6D_Gantry_Elevation.pdf`, `png/TR-6D_*.png`,
> `3d/explainers/toproom_gantry_explainer.scad`. The paragraph below is
> kept only for history.

## 2. How the bins work (settled — reuses the rev G design)

**117 bins in a vertical rack** (13 columns × 9 tiers, 2.4 m wide, 0.7 m
deep, 1.9 m tall) against the far wall. An **X-Z gantry** runs in front of
it carrying one bucket. The QR read on the cross-belt tells the gantry the
target bin ~25–30 s before the bag arrives, so the bucket is already parked
under the drop point (rail centre) when the sealed bag slides down a short
chute into it. Bucket travels to the bin, tips 45°, the sealed bag slides
in through the front opening. Static bins = fixed addresses = **no bin
tracking**; the system always knows what is where because it put it there.

Why the old "gantry is too slow" finding no longer applies: it assumed a
6.0 s takt from a worker feeding the sealer. Now the whole batch of ~112
bags only has to finish before the worker returns (~30 min) → **~16 s per
bag budget**. Rev G gantry with the load point at rail centre: **4.9 s mean,
~8.7 s worst** → batch done in ~10 min. Zero speed engineering needed. Two
build notes carried over: pivot ≤ 47 mm above the shelf (tip-clash fix),
and one bench test — a sealed 30 g bag sliding off the tipping bucket
(sealed pillow, low risk; PTFE tape on the tray if it clings).

Bin count is a software lever, not a hardware one: if n8n composes a batch
from ~20 orders (a wave), only ~24 bins are live and the gantry barely
moves. Build the 117-bin rack anyway — it costs floor you have and removes
the constraint from the fill sequence.

Completed bins: worker pulls full bins on his return trip; empties go back
in the same slots.

## 3. How the sealer is automated (nothing to invent)

The FR-900 is a **continuous band sealer**: two heated bands running at
0–16 m/min grip the top ~10 mm of the bag and carry it through; it has its
own PTFE conveyor underneath. Vertical configuration = standing pouches.
The sealer never starts or stops. Automation is only about *presenting* the
bag:

1. P2 pushes the passed bag off the balance pan onto a short **transfer
   belt (M4)** running at the sealer band speed (set both ~6 m/min).
2. **V-mouth converging rails** (bent sheet metal, no actuator) narrow from
   ~140 mm to the band gap over ~450 mm, so the open mouth arrives flat and
   centred between the bands.
3. FR-900's own conveyor takes over; belt tops on one line at 900 mm
   (TR-4B); band height set once on the sealer's own crank for the 225 mm
   bag height (only 1/4/10/20 g bags run here — same height family).
4. Sealed bag exits, drops down a short chute into the gantry bucket.
   **2026-08-16:** no chute after all — the nose overhangs the parked
   bucket of the X-Y carriage (see §2 correction and `docs/GANTRY_BUY_AND_SETUP.md`).

Interlocks (PLC): P2 fires only when PE7 (V-mouth entry) is clear AND the
sealer reports up-to-temp AND the bucket is home. That's the whole
integration.

## 4. What the worker does

Down: print, label, fill ~112 bags (the fill rate is the only number that
sets daily output — measure it). Up: carry the batch (~1 min), place 2 bags
per row at the load spot 3 steps from the door (~6.5 min for 56 rows, belt
auto-indexes on the row-full photo-eyes), press START, go down. Return
~30 min later: bins full, take the reject tray (fails + no-reads, still
open → top up downstairs), pull the completed bins.

## 5. How much it processes

Top-room pace ≈ **max(balance 5.5 s, gantry 4.9 s mean) ≈ 5.5 s/bag → ~110
bags per 10 min**, i.e. capacity ~650 bags/h if it were fed continuously.
It never is: the batch is limited by filling downstairs. Realistic wall
clock per 112-bag batch = fill time + ~7.5 min upstairs handling.

| Fill rate downstairs | Batch cycle | Bags / hour (1 worker) | 300-bag day | 600-bag Monday |
|---|---|---|---|---|
| 10 s/bag | ~26 min | ~255 | 1.2 h | 2.4 h |
| 15 s/bag | ~36 min | ~190 | 1.6 h | 3.2 h |
| 20 s/bag | ~45 min | ~150 | 2.0 h | 4.0 h |

The top room has ~3× headroom at every rate. Line-side bottleneck is
downstairs; upstairs it is the balance settle time (2–3 s), not any belt.

## 6. Full hardware list (top room, new items only)

Owned / already chosen and reused as-is: **FR-900 sealer, NT-90 QR
scanner, ESP32 + PC control pattern (per software/SOFTWARE_PLAN.md), the
rev G rack + gantry design (3d/block4 params — regenerate, internals are
stale)**.

| # | Item | Qty | Spec | Where / how to ask | Est. € ex VAT |
|---|---|---|---|---|---|
| 1 | Buffer belt conveyor | 2 (3 if room is 4 m) | food-grade PVC, alu frame, **450 mm wide**, length per fit table, **stepper drive** for indexing, top at 900 mm | Alibaba "mini PVC belt conveyor customized" — ask *"450 mm wide, X m long, stepper motor for indexing"* | 400–600 ea |
| 2 | Cross-belt | 1 | 250 mm × ~3.5 m, stepper | same sellers | 350–450 |
| 3 | Transfer belt (M4) | 1 | 300 × 500 mm, variable speed, speed-matched to FR-900 | same sellers | 150–250 |
| 4 | V-mouth rails + divider rails + side guides | — | bent SS sheet + 20×20 alu extrusion | local sheet-metal shop / DIY | ~150 |
| 5 | Pushers P1 P2 P3 (+B1 B2 optional blades) | 3–5 | Airtac guided/rodless, 350–400 mm stroke ([RMT type](https://trimantec.com/products/airtac-rmtguided-rodless-air-cylinder-rmt20x300)); or electric belt slides if you want no air | Airtac direct / AliExpress | 25–80 ea (US resale ~490) |
| 6 | Valve manifold + 24 L compressor + tubing | 1 | 5/2 solenoids, 6 bar | any | 200–300 |
| 7 | Check balance | 1 | **0.01 g**, 600 g, RS232/USB, e.g. [RADWAG PS 600.R2.1](https://radwag.com/en/ps-600r21-precision-balance,w1,HRY,101-102-126-101) or Kern PCB class; own mass bracket + 810 plinth | Radwag / Kern dealer | 500–900 |
| 8 | Photo-eyes PE1–PE8 | 10 | Omron E3F-DS30C4 class, NPN, 30 cm | AliExpress | 3–10 ea |
| 9 | Gantry axes | 2 | belt-driven linear modules, **X 2400 mm, Z 1600 mm**, NEMA23, e.g. [FUYU FBL series](https://www.fuyumotion.com/long-stroke-belt-driven-actuator-aluminum-linear-motion-guide-rail-product/) / [FPB50 100–2000 mm](https://www.oyostepper.com/goods-1405-FPB50-Linear-Stage-Linear-Motion-Guide-Belt-Drive-Linear-Actuator-Table-with-Nema-23-Stepper-Motor.html); or V-slot DIY per rev G BOM (~€1,650 all-in earlier) | FUYU / Oyostepper / OpenBuilds | 800–1,700 |
| 10 | Bucket + tip servo + drop chute | 1 | 3D-printed / sheet, 45° tip, PTFE-lined | DIY | ~100 |
| 11 | Bin rack + 117 bins | 1 | alu extrusion rack 2.4 × 0.7 × 1.9 m; front-open bins ~180 × 190 pitch (rev G) | extrusion + plastic bins | 600–900 |
| 12 | Controllers | 2 ESP32 + drivers | 1× belts/pushers/balance/QR, 1× gantry; TB6600/DM542 stepper drivers ×6, 24 V PSU | same as station 17 pattern | 150–250 |
| 13 | Stack light + START button + E-stop | 1 | 24 V | any | ~60 |
| | **Total new (excl. owned)** | | | | **≈ €4,600 – 7,700** |

Sourcing vocabulary reminders (project rule): "belt conveyor customized",
"stepper motor", "precision balance" — never "analytical", never
"labeling machine".

## 7. Software (fits the existing plan)

- ESP32-A: buffer/cross/transfer belts, PE1–PE8, P1–P3, balance serial,
  NT-90 serial → publishes "bag ID X passed/failed" over the same
  bridge station 17 uses.
- ESP32-B: gantry XZ + tip; receives "bag X → bin (col, tier)" from n8n
  the moment the QR is read.
- n8n: composes the batch, holds bin ↔ order map, decides wave vs random
  (the 24-vs-117 lever), logs weights.

## 8. Open before ordering (all measurements, no design work)

1. Room **length** (picks belt length + 2 vs 3 belts) and **ceiling ≥ 2.3 m**.
2. Bench test: sealed 20 g bag sliding off the tipping bucket at 45°.
3. Nose transfer with real open bags (blade fallback already designed).
4. Fill rate downstairs (sets the daily-output row you'll actually live in).
