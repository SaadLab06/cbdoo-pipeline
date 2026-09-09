# CBDOO — Addendum: sealer confirmed + Block 1 auto-sort finalized

*Follow-up to the call log (`CALL_LOG_2026-07-22_LUKAS_EN.md`). Two open items resolved since then: the sealer reference Lukas sent, and the final design for Block 1's automatic piling table.*

---

## A. Sealer confirmed — FR-900 continuous band sealer

This closes **open item #2** from the call log ("sealer reference pending").

The unit Lukas sent is an **FR-900 continuous band sealer** (VEVOR-style: green conveyor belt, brass heat band, cooling, embossing roller, control panel).

**Key point: it's a continuous inline machine — it feeds itself.** There is no cycle button, no per-bag indexing, no gripping. The belt grabs the bag, drags it through heat → cool → emboss, and drops it out sealed at the far end. So there's nothing to *automate* inside the FR-900 — only to *feed* it correctly.

**Integration = 3 things, nothing more:**
1. **Inline placement** right after the Block 3 weighing station, belt-to-belt.
2. **A short stainless guide rail** (two bent strips) that funnels the upright, weighed pouch square into the FR-900's belt nip.
3. **A height crank, set once per batch.** All bags in a print run share the same weight/size (queue is grouped), so the operator adjusts the belt height a handful of times per shift — not per bag. Motorizing this is not worth it unless batches start flipping constantly, which they don't.

Answering the three questions from §7 of the call log:
- **Inline-capable or standalone-only?** Inline. No operator-in-the-loop step needed.
- **Footprint / mouth clearance?** Standard FR-900 footprint, fits the existing Block 3 layout with no rework.
- **Cycle time?** Continuous belt feed — matches line cadence (15–20 pouches/min), no bottleneck.

**FIG. 1:** Block 3 updated with the FR-900 inline, guide rail, and upright pouches passing through.

---

## B. Block 1 — automatic piling table, final design

Answering the ask: automate the hand-off from the printer/applicator to the sorting table, and organize pouches by variety + weight without an operator squaring them by hand.

**Two facts drove the design, not guesswork:**
- **n8n already prints the queue pre-grouped** (variety → gram size) — pouches arrive in runs of the same kind, in order. That turns "sort every pouch" into "know which run is active."
- **Empty doypacks are thin and floppy.** They don't stand up or drop cleanly through a channel — they lie flat, the way they arrive from the manufacturer. So they're never gripped; they're laid down.

**Final mechanism — deliberately the simplest version that works:**
- A **transport belt** carries the pouch from the applicator straight to a bank of **12 flat trays** (4 varieties × 3 weights), replacing the manual hand-off.
- **One motor** slides a small deflector paddle along the belt to the tray for the current run; the pouch is diverted off the belt and slides flat into that tray under gravity.
- The paddle only moves when n8n's queue signals the run changed (new variety or weight) — otherwise it stays parked and pouches keep landing in the same pile.

**What this explicitly avoids, and why:** the first version of this design used a 2-axis gantry + a QR camera to read and route every pouch individually — full machine-vision sortation. That's the wrong tool here: the queue is already sorted, so routing logic isn't needed, only *position*. Cut to one motor, one rail, no camera. (If reprints or misprints ever break the queue's order in practice, that's the trigger to revisit the camera-based version — not before.)

The only place a single pouch is ever picked up individually is at the **fill station**, where a vacuum suction cup (reusing the same venturi pneumatics already budgeted for the §4 bag-opener) lifts one pouch off the flat stack to open and fill it.

**FIG. 2:** Top-down view of the tray bank, belt, and single-axis paddle.
**FIG. 3:** Isometric view of the full Block 1 auto hand-off.

---

## Open items — status update

Reference: call log §13.

| # | Item | Status |
|---|---|---|
| 1 | 0.001 g scale request → 0.01 g + per-bag taring instead | Still pending Lukas's sign-off |
| 2 | Sealer reference | **Resolved this addendum — FR-900 confirmed, inline** |
| 3 | Bin count 100–120 vs. earlier ~130 | Still pending confirmation |
| 4 | Handwritten tare numbers re-verification | Still pending |
| 5 | Queue mechanism (§9) — predictive + pop-forward enough, or full relocation wanted | Still pending |

Nothing needed from Lukas on §A or §B above — both are locked in as designed. Items 1, 3, 4, 5 still need his input before the 3D model and BOM are finalized.

---

*CBDOO — addendum, 22 July 2026 · follow-up to the call log · next: fold into full-line 3D assembly once remaining open items close.*
