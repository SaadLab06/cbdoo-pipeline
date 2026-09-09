# Top-Room Line — Buffer, Auto-Check, Seal, Bin (design)

**Date:** 2026-08-14 · **Drawings:** `svg/TR-4A_Plan.svg` + `svg/TR-4B_Elevation.svg` + `svg/TR-4C_Sequence.svg` (engineering style, CURRENT) · earlier: TR-1 (color GA, rev B), TR-2 (6-panel explainer), `html/TR_How_It_Works.html` (visual doc for Lukas)
**Supersedes:** BUF-2 burst belt, BM-1 elevator magazine, the worker double-check station, and the Fairino arm in this chain.

## 1. What this is

The line moves upstairs. Floor stage does printing, labeling, filling only.
The top room (3.0 m wide × **~5.0–6.0 m long — MEASURE**) holds everything
after filling: buffer → QR → weight check → seal → bins.

Batch cycle: the worker fills 100–120 open doypacks downstairs, carries them
up, loads them onto the buffer belts (~6 min), and goes back down. The line
processes the batch unattended (~10–12 min, balance-limited). When the worker
returns with the next batch, the bins are full.

Because the check is now automatic, the old 1.5 s-worker vs 7 s-arm burst
problem no longer exists. Nothing in this room needs to be fast; it only
needs to finish before the worker comes back — and it does, three times over.

## 2. Layout (see TR-1)

- **Bin matrix** 2.0 × 2.0 m, far corner, stood tall. Move-the-bins
  mechanism unchanged and still TBD (cellumation reply pending).
- **Sealer band** (balance → V-mouth → FR-900 → drop point) in the 1.0 m
  strip beside the bins, all centered on one line, y = 2.35 m.
- **Two buffer belts** along the back wall, frames 1.10 m total width.
- **Worker aisle** ~1.8 m deep, door on the long side, fixed load spot at
  the belt tails. Reject tray sits by the wall where the worker can grab it
  from the aisle.
- Width budget closes exactly: bins 2.0 + clearance 0.1 + sealer band 0.4 +
  0.05 + reject 0.3 + wall 0.15 = 3.0 m.

## 3. Buffer belts — why 2 lanes, how they discharge

Each belt is 450 mm wide with one divider rail = **2 lanes**. Worker drops
two bags side by side per row; a photo-eye sees the full row and the belt
indexes back one pitch. Capacity (90 mm pitch, real frame allowances of
2.68 m fixed overhead per the fit table):

| Room length | Belt length | Capacity |
|---|---|---|
| 5.0 m | 2.32 m | 100 bags (bottom of range) |
| 5.5 m | 2.82 m | **120 bags (full target)** |
| 6.0 m | 3.32 m | 144 bags |

Single-lane belts were checked and rejected: 3 belts only reach 108 bags in
a 6.0 m room — the second lane is what makes the room work.

**Discharge (Detail A on the drawing):** no pushers at the belt heads. The
belt indexes its front row (2 bags, side by side) over a 30 mm nose gap onto
the **perpendicular cross-belt**. Side-by-side on the buffer belt IS
one-behind-the-other on a belt running at 90° — the two bags land 225 mm
apart along the cross-belt's travel and are already single file. Belt 1
drains completely, then belt 2; order doesn't matter because the QR
identifies every bag.

**Risk + fallback:** an open floppy bag crossing the nose gap and changing
direction is the one untested motion. Mock it up first (one hour, real bags,
the belts you bought anyway). If bags stall or tip: bolt on one thin blade
per belt that drops into the 20–30 mm inter-row gap and pushes the front row
across deterministically (~€100 in cylinders, same frame, nothing redesigned).

## 4. Check station

Cross-belt carries each bag past the **NT-90 QR read** (identity + expected
weight + starts the ~25–30 s bin-positioning lookahead) to the **balance**
(Radwag-class, 0.01 g checkweigh tolerance — fine dosing already happened
downstairs at 0.001 g). Belts index and sit still during each weigh; the
balance mounts on its own mass bracket, not the belt frame. ~5 s per bag.

- **Pass** → pusher toward the sealer line.
- **Fail or QR no-read** → pusher to the reject tray. Rejects are still
  unsealed, so rework is a top-up downstairs, not cutting bags open.

## 5. Seal and bin

Short transfer belt (not a slope — open bags tip on slopes) with passive
V-mouth converging rails flattens the mouth into the FR-900 bands. Sealed
bags can survive a drop: a small chute lands them at the fixed drop point on
the bin-matrix edge, where the lookahead has already positioned the right bin.

## 6. Bill of materials (new parts only)

| Item | Qty | Source / note | Est. |
|---|---|---|---|
| PVC belt conveyor, alu frame, 450 mm × per fit table, stepper/servo index | 2 | Alibaba "mini PVC belt conveyor", custom W×L is normal business | €300–600 ea |
| Cross-belt 250–300 mm × 2.4 m, indexed | 1 | same category | €250–400 |
| Transfer belt 0.5 m + V-mouth rails | 1 | belt + DIY bent sheet | €150–250 |
| Pneumatic pushers (balance in, pass, fail; +2 optional blades) | 3–5 | Airtac guided/rodless, direct from China | €25–80 ea |
| Valve manifold + small compressor | 1 | nothing else on the line uses air | ~€150–250 |
| Photo-eyes (row-full ×2, tracking, balance, reject) | ~8 | Omron E3F class | €3–10 ea |
| Divider rails, side guides | — | alu extrusion + sheet, DIY | ~€100 |

Reused as-is: NT-90 QR scanner, precision balance, FR-900 band sealer,
bin matrix + mechanism (separate, pending).

Sourcing vocabulary (per project rules): ask for *"food-grade PVC belt
conveyor, customized 450 mm width, stepper motor for indexing"* — not
"conveyor system".

## 7. Open items

1. **Measure the top room** — length picks the belt length (table above);
   also confirm ceiling height ≥ ~2.2 m for the stood-tall bin matrix.
2. **Mock up the nose transfer** with real 20 g bags before finalizing;
   blade fallback already designed if it fails.
3. **Bin-moving mechanism** — unchanged blocker, cellumation reply pending.
4. Confirm the checkweigh tolerance per bag size (1 g bag needs the
   tightest; 0.01 g resolution covers a ±0.05 g check comfortably).
