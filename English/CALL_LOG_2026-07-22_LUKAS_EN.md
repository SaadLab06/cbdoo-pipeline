# CBDOO — Call log: Lukas, 2026-07-22 (3h)

*Logged by Saad's assistant right after the call. Source: voice + 3 handwritten sheets (30-sample tare tests, bag dimensions). Status: **draft — needs your check on the numbers I extracted before this becomes the PDF.***

Contact correction: it's **Lukas**, not "ukas."

---

## 0. What changes, in one paragraph

Bin count goes from 40 to ~110-120. Block 1 gets a post-print piling table (sort by variety **and** weight) plus a print-verification scan at block 2 and — maybe — a bag opener. Filling and double-check scales need to actually hit the "don't shortchange the customer" goal, but not by going to 0.001 g (see §4 — that's not the lever that fixes it). Sealing machine is now team-supplied, TBD pending Lukas sending the reference. Block 4 gets a bigger bin table, a "ready-row" queue idea to cut walking distance, and a decision on 50/100 g bags based on real dimensions (§7: **they don't fit the current bins — handle them separately, as you suspected**).

---

## 1. Bins: 40 → 100–120

Confirmed: **100–120 bins**, not 40. (Earlier planning docs had sized the gantry for ~130 — this call supersedes that; 100–120 lands close to it, so no big rework, see §6 for the new table size.)

## 2. Block 1 — piling table + sorting rule

**Rule:** after printing/applying, pouches move to a staging table and get stacked into piles. **One pile = one variety + one weight, never mixed.**

**Proposal — do this passively, don't build a sorter:**
n8n already builds the print queue sorted **variety → gram size** (this was decided back in the original BOM). That means pouches come off the printer already grouped in run — operator (or a diverter) is mostly dropping into the *same* pile and only needs to start a new one when the queue's variety/weight changes.
- Cheapest version: a shelf of labeled cubbies/slots, one active slot per variety×weight combo running that batch. Operator places by hand, no new hardware beyond the table itself.
- If a full auto-diverter turns out to be worth it later: a mini gantry (same idea as the block 4 sorter, scaled down) reading each QR and dropping into the matching slot. Not proposed for v1 — the print queue already does 90% of the sorting for free.

## 3. Table between block 1 and block 2 — auto vertical stacking

**What you're asking:** the piling above, but self-stacking instead of an operator manually squaring pouches.

**Proposal:** a vertical **magazine channel** per active pile — four guide posts (or a boxed channel) sized to the pouch, open top. Pouches dropped in stack themselves vertically under gravity, no motor needed. Add a **fill sensor** (cheap IR break-beam, same family as the photocells already budgeted, ~€8/unit) that flags "pile full — swap tray" so the operator doesn't have to count.
- If in practice the print queue *isn't* strictly grouped (reprints, misprints inserted out of order — see §5), a single-lane magazine won't sort correctly. In that case fall back to the mini-gantry diverter from §2. Recommend starting with the passive magazine — it's near-zero-cost — and only building the diverter if the queue ordering turns out to be unreliable in practice.

## 4. Block 1 — opening the doypacks

This is the hard part of doypack automation — pre-formed stand-up pouches cling shut (static + zipper track) and industrial machines that do this reliably cost €12k–23k (this is most of what the turnkey ADR unit in the original BOM was for).

**Proposal — cheap partial version, not full auto:** two suction cups (venturi, same Airtac-clone pneumatics already in the BOM, ~€30–50 all-in) mounted on a small pivot, pressing onto front and back of the pouch and pulling apart just before the fill step. Operator still guides the bag onto the cups — this is **semi**-automatic, not hands-free. Order **one test unit** first (~€30–50) before building it into the line; if static cling defeats plain suction, the next step up is an air-puff assist between the cups, still well under industrial-machine cost.

## 5. Block 2 tablet — print-verification scan

**Logic (software only, no new hardware):** worker scans the QR right after printing, before filling. Tablet checks: does an **open order** exist matching this (variety, weight)? 
- Match found → proceed to fill instructions.
- No match / already fulfilled → flag as **misprint**, pouch pulled into a small reject tray at the station instead of being filled and wasted.

This slots into the tablet logic already planned for block 2 — just one more scan-and-check step before the fill screen.

## 6. Filling accuracy (block 2) + double-check accuracy (block 3)

### 6a. What the 30-sample tare tests actually show

Read from your sheets — **empty bag weight (tare), 30 samples per size, in grams:**

| Bag size | Avg tare | Range (min–max) | Spread |
|---|---|---|---|
| 4 g  | 3.66 g  | 3.58 – 3.70 g  | 0.12 g |
| 10 g | 6.07 g  | 6.04 – 6.10 g  | 0.06 g |
| 20 g | 8.23 g  | 8.17 – 8.29 g  | 0.12 g |
| 50 g | 13.61 g | 13.43 – 13.74 g | **0.31 g** |
| 100 g| 16.85 g | 16.72 – 16.96 g | 0.24 g |

⚠️ **These are hand-read off your photos — some digits are ambiguous (0/6/8, 2/7).** Averages and the fact that 50 g bags swing wider than the rest are solid; don't wire exact mg values into firmware without a re-check against the original sheet.

### 6b. Why 0.001 g is the wrong fix — and what actually is

The bags themselves vary by **up to 0.31 g** just from manufacturing (the 50 g size). That's **300× bigger** than the difference between a 0.01 g and a 0.001 g scale reading. Upgrading scale resolution buys you nothing here — the bag, not the scale, is the noise source.

**What actually fixes "don't give the customer less than they ordered":** tare **each bag individually**, not against a fixed average offset.
1. Empty bag goes on the scale.
2. Scale tares to zero **for that specific bag**.
3. Fill to net target weight.

This gets real accuracy to the scale's own resolution (0.01–0.02 g) regardless of which bag came off the roll — better than any resolution upgrade, and it's a **workflow/firmware change on the scales you already have budgeted**, not a hardware swap. Recommend staying on the 0.01 g scales (KERN PCB 1000-2 / Radwag WTC 600) already in the BOM.

Practical note: mg-resolution (0.001 g) scales are lab analytical balances — draft shield required, vibration-isolated bench, multi-second settle in a still closed environment. Not compatible with a moving line doing 15–20 pouches/min. **Flag this back to Lukas explicitly — this contradicts what he asked for, so it needs his sign-off, not a silent override.**

### 6c. Block 3 double-check — same fix, one more step

Since block 2 now tares per-bag, block 3's verification should compare gross weight against **that same bag's tare** (looked up by QR) rather than a generic constant. That means the per-bag tare value has to be written to the pouch's record at block 2 so block 3 can pull it back — this is exactly what §13 (status tracking) needs to exist for anyway. Keep the Radwag WTC 600 at 0.01 g, same reasoning as §6b.

## 7. Block 3 — sealing machine: **blocked, need Lukas's reference**

Not guessing at a replacement — waiting on the actual unit reference from Lukas. Current 3D model assumes a horizontal pass-through of a VEVOR-style sealer (mouth overhangs the belt, passes flat through the slot). Once the reference comes in, need to know:
1. **Inline-capable or standalone-only?** (belt pass-through vs. a fixed desktop unit the operator has to feed manually)
2. Footprint and mouth clearance
3. Cycle time

If it turns out standalone-only: block 3 stays workable, it just becomes "weigh → operator manually feeds sealer → returns pouch to belt" — an operator-in-the-loop step instead of pure inline. That changes the cycle-time assumption for that station but isn't a blocker on its own.

## 8. Block 4 — new bin table size

At the existing bin pitch (~207 × 200 mm, from the original 130-bin sizing — bins ~150×230×125 mm), two grid options in your 100–120 range:

| Grid | Bin count | Table footprint |
|---|---|---|
| 11 × 10 | 110 | **2.28 m × 2.00 m** |
| 12 × 10 | 120 | **2.48 m × 2.00 m** |

Either is **smaller than or about equal to** the 2.7 × 2.0 m gantry already in the 3D model — no new warehouse space needed. Add the "ready row" from §9 as one extra row: **+0.20 m** on the depth (2.00 → 2.20 m).

## 9. Block 4 — moving bins to the worker automatically

What you're describing is a queue: a bin goes green in row 5, worker is at row 1, don't make him walk. Three ways to get there, in order of what I'd actually build:

1. **Predictive front-row assignment (software, zero new hardware, do this first).** n8n already knows how many pouches an order has left. When an order is down to its last pouch, assign that pouch's drop to a small pool of **reserved front-row bins** instead of wherever the order originally landed. Free, ships with the software, no mechanical risk.
2. **Per-row pop-forward slide (cheap hardware, the literal "move the bin" ask).** Each row sits on drawer-style slide rails (~€3–5/rail), spring- or small-solenoid-released, normally pushed back and popping forward toward the operator when that row's active bin turns green. ~€150 for the full 10–12 rows. This shortens *reach*, not full relocation — the bin stays in its row, just slides forward on it.
3. **Full motorized shelving / carousel (not recommended).** This is what real AS/RS warehouse systems do — technically possible, but it's tens of thousands of euros of infrastructure for a problem this project's whole design philosophy has otherwise solved with a €50 FluidNC gantry. Flagging it so it's on record as considered and rejected, not missed.

Proposed default: **1 + 2 together** — predictive assignment reduces how often a worker reaches deep rows at all, and the pop-forward slide handles the rest cheaply when it does happen.

## 10. 50 g / 100 g doypacks — do they fit the bins?

Read off your dimension sheet (both strains, values in cm, L/l/H = length/width/gusset depth at full fill):

| Size | Strawberry (L × l × H) | Mobydick (L × l × H) |
|---|---|---|
| 4 g | 14.0 × 7.5 × 4.0 | 14.0 × 7.5 × 2.5 |
| 10 g | 17.5 × 10.5 × 4.0 | 17.5 × 9.0 × 4.0 |
| 20 g | 22.2 × 12.0 × 4.0 | 21.7 × 10.1 × 5.5 |
| **50 g** | **26.4 × 14.5 × 5.5** | **26.0 × 12.7 × 7.0** |
| **100 g** | **28.5 × 15.5 × 9.0** | **28.6 × 17.0 × 9.5** |

Current bin: **150 × 230 × 125 mm** (15.0 × 23.0 × 12.5 cm) internal.

**Verdict: your instinct was right, they don't fit.**
- **100 g bags are ~28.5 cm long — 5.5 cm longer than the bin's longest side (23 cm).** No orientation lays them flat.
- **50 g bags are ~26–26.4 cm long — still 3–3.4 cm over the 23 cm bin.** Same problem, smaller margin.
- Width is also tight: 100 g bags run up to 17 cm wide against a 15 cm bin dimension.

Forcing either size into a small bin means folding/bending the pouch — risks product damage, blocks the onboard QR read, and complicates the block 3 re-weigh.

**Recommendation:** handle 50 g and 100 g **off the small-bin matrix**, exactly as you suggested. The 3D model already has an XL/rework bin concept sketched in block 4 — reuse that as the dedicated 50/100 g landing zone rather than designing a new one.

## 11. Block 4 tablet — 50/100 g reminder

Software-only, rides on the same shipping-table scan already planned: when the worker scans the order/bin, if the order's manifest includes a 50 g or 100 g line item, the tablet adds it to the checklist — *"+ grab 1× 100 g Mobydick from XL zone"* — alongside the bin's own contents. No new hardware.

## 12. Doypack status tracking (all blocks)

Give every pouch (via its QR) a status field, updated by the scan that's already happening at each station — no new scans, just logging what's already being read:

```
PRINTED → PILED → PRINT_VERIFIED → FILLED (+ per-bag tare logged, §6c)
        → WEIGHED_OK / WEIGHED_REJECT → SEALED → SORTED (bin id) → SHIPPED
```
Plus terminal states `MISPRINT` (§5) and `REJECTED` (§6c fail). Lives in the same DB/table n8n already writes order state to — this is a schema + logging addition on the QR backbone, not new infrastructure. Also what makes §6c's per-bag tare lookup possible.

---

## Open items — need Lukas before finalizing

1. **0.001 g scale request** — recommending we stay at 0.01 g + per-bag taring instead (§6b). Needs his sign-off since it's a direct pushback on what he asked for.
2. **Sealer reference** — pending from Lukas (§7). Nothing else in block 3 finalizes until this arrives.
3. **Bin count** — confirm 100–120 (call it 110) supersedes the earlier ~130 figure, or if that was a typo for 130.
4. **Handwritten tare numbers** — re-verify §6a against the original sheet before it goes into the PDF or gets wired into scale firmware.
5. **Queue mechanism (§9)** — confirm predictive-assignment + pop-forward slide is enough, or if he specifically wants full bin relocation.

---

## Next: PDF, then 3D

Per your sequencing — this log first, PDF next, 3D update after that. 3D touches: bin matrix resize (§8), piling table + magazine (§2–3), bag opener mount (§4), XL zone for 50/100 g (§10), ready-row slides (§9).
