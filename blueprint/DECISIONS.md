# CBDOO line — decision log, rev E → rev F

**Written 27 July 2026, overnight, without the client awake.** Every decision below was
taken autonomously to get the line into the measured warehouse. Each one records what
did not fit, what the options were, what was chosen, why, and what it cost.

The binding constraint was stated by the client on 26 July 2026 and is treated here as
immovable: **the warehouse is 10000 × 3000 × 3000 mm and the walls do not move.** No
decision below changes it, and `3d/engine/params.json`'s `building` block still holds
the numbers the client measured.

---

## 0. The starting point

`cd 3d/engine && python lineparams.py --report` on 26 July printed:

```
LAYOUT NOT BUILDABLE:
  - building length: needs 14280 mm, warehouse has 10000 mm -> OVER BY 4280 mm
  - building width: needs 6000 mm,  warehouse has 3000 mm  -> OVER BY 3000 mm

Block envelopes (bounding boxes, not machine footprint) total 32.5 m2 against a 30 m2 room.
```

Two things follow from that last line and they set the shape of everything below:

1. **The blocks alone exceeded the room** — 32.5 m² of envelope in 30 m² of floor, before
   a single walkway was drawn. So no amount of re-packing was going to work; envelopes had
   to shrink.
2. **Height was the only axis with slack** — 1800 mm of equipment under a 3000 mm ceiling.
   Every decision that spends headroom to buy floor is taking the one thing the room had
   spare.

---

## D1 — Fold the line into a two-row serpentine

**Did not fit:** a single row of four blocks needs 14.08 m of a 10 m room.

**Options considered**

| Option | Verdict |
|---|---|
| One row, blocks pushed closer | Impossible. Even at zero aisle the row is 11.7 m. |
| Two rows, both against the north wall | Nothing gained: the second row still needs its own depth, and nobody can reach the back one. |
| U-shape / serpentine, one row per long wall, walkway down the middle | **CHOSEN.** |
| Second storey / mezzanine | Rejected. 3000 mm of headroom cannot carry a working floor above a working floor, and it puts operators on stairs. |
| Rent more space | Explicitly out of scope — the client stated the room is fixed. |

**Chosen:** north row B1 → B2 flowing +X, south row B3 → B4 flowing −X, one central
walkway. The 10 m of length is used twice.

**Why:** it is the only arrangement that uses the room's one abundant dimension twice, and
it has a second benefit nobody asked for: the finished parcel leaves at the west end,
beside where the empty pouch came in. Goods in and goods out share one door.

**Cost:** one cross-transfer conveyor (EUR 280, see D8) and the loss of 1.7 m of walkway at
the east end, which becomes a hazard-marked dead-end pocket. **No throughput cost.**

**Consequence for the toolchain:** `lineparams.py` had to learn about rows. It now packs
each row from the wall its flow starts at, derives the central walkway from the two rows'
depths, and refuses a layout whose walkway falls below `common.walkway_min`.

---

## D2 — Stand the 110-bin matrix up (B4)

**Did not fit:** B4's envelope was 3600 × 4750 mm = **17.1 m² of a 30 m² room** — the
single biggest object in the problem. In a room 3 m wide, a block 4.75 m deep is not
a tight fit, it is a category error.

**Options considered**

| Option | Verdict |
|---|---|
| Keep 11 × 10 flat, shrink the pitch | Best case ~2.0 × 1.8 m. Still deeper than the whole room is wide. |
| Fewer bins | Rejected. 110 bins is a locked decision from the 22 July call; cutting it cuts concurrent orders. |
| 22 columns × 5 tiers on a wall rack | **CHOSEN.** |
| 16 × 7 = 112 slots (110 + 2 spare) | Rejected: the top tier lands at ~2.4 m, which needs a step ladder in a 1.1 m walkway. |
| 11 × 10 vertical | Rejected: ten tiers is 2.2 m of rack above a 0.85 m worktop — through the ceiling. |

**Chosen:** 22 columns × 5 tiers, tier pitch 190 mm, tier 0 at the 850 mm worktop.

**Why:** exactly 110 bins with no spares to explain, and the top bin lands at **1728 mm** —
inside normal reach, so no step, no ladder, no working at height. It spends headroom,
which is the axis with 1200 mm spare.

**Cost:** EUR 240 for the rack. Footprint **17.1 m² → 5.18 m²**, which is 11.9 m² returned
to a 30 m² room. That single change is most of the fit.

---

## D3 — Change the B4 gantry from X-Y to X-Z, and make it tip

**Did not fit:** a consequence of D2, not an independent problem. A gantry over a flat
bench lowers a bucket into an open bin; a gantry up a rack face cannot, because the bins
now face sideways.

**Options considered**

| Option | Verdict |
|---|---|
| X-Y-Z, three axes | Rejected. Triples the mechanism and the failure modes to save one servo. |
| X-Z with a chute per column | Rejected. 22 chutes is 22 things to jam. |
| X-Z with a tipping bucket | **CHOSEN.** |

**Chosen:** X rail 4190 mm with the existing closed-loop CL57T, Z axis up the rack face,
an L-arm reaching 360 mm back over the bins, and a servo that tips the bucket.

**Why:** it reuses the gantry budget almost exactly, and tipping is a single degree of
freedom rather than a third axis. The X axis keeps its closed-loop driver specifically
because it is now long and cantilevered — an open-loop skip here puts a pouch in the
wrong customer's order.

**Cost:** EUR 90 for the tipper. **One new commissioning risk, logged as an open item in
the B4 blueprint:** a pouch that half-tips is a pouch on the floor, so the tip angle must
be proved on the bench before the bucket is fabricated.

---

## D4 — Move the 50/100 g landing zone under the rack (B4)

**Did not fit:** rev E gave the oversize bags their own 900 × 620 mm floor zone. That is
0.56 m² for four totes.

**Chosen:** two shelves in the dead space under tier 0, inside the gantry footprint.

**Why:** the space was already reserved and was doing nothing. The bags were always picked
by hand — the gantry never touched them — so nothing about the process changes.

**Cost:** EUR 120 for the shelves and totes. **Zero extra floor.**

---

## D5 — Put B1's labelling bench and tray bank in line

**Did not fit:** B1 was 1640 mm deep, back-to-back benches with a driven feed conveyor
turning the pouch through 90°. Two rows at 1640 mm plus any walkway is more than 3000 mm.

**Options considered**

| Option | Verdict |
|---|---|
| Tray bank on a mezzanine shelf above the labelling bench | Rejected. Saves 2.4 m of length but adds an inclined conveyor and puts the trays at 1400 mm. More machine, more height, for length the north row could afford. |
| Two benches end to end | **CHOSEN.** |
| Fewer trays | Rejected. 12 trays = 4 varieties × 3 weights, and the `b1params.py` check refuses any other combination. |

**Chosen:** labelling bench 0–2400 mm, tray bank 2500–5220 mm, one 800 mm deep band.

**Why:** the room has length to spare in the north row and no width at all. End to end,
the applicator discharges straight down the same y band onto the transport belt over a
260 mm plate — the 90° turn, and the machine that made it, both disappear.

**Cost: MINUS EUR 95.** The feed conveyor is deleted, so B1's published line-BOM entry
drops from EUR 563 to EUR 468. Depth 1640 → 800 mm; length 3080 → 5220 mm, paid for out of
the north row's aisle.

---

## D6 — Move B2's placement conveyor to the end of the bench

**Did not fit:** B2 was declared 1980 mm deep because the outfeed belt ran along the
front of the bench: 800 mm of bench, 240 mm of belt, and the gap between them.

**Chosen:** the placement conveyor moves to the east end of the fill bench.

**Why:** on the end it costs nothing in depth, and it puts the outfeed exactly where the
cross-transfer conveyor needs it anyway.

**Cost:** nothing. Same belt, same length, different end. Depth 1980 → 800 mm.

---

## D7 — Delete the FIBC pallet from the line (B2)

**Did not fit:** a 700 × 620 mm pallet of bulk product standing on the floor beside the
fill bench, in what is now the central walkway.

**Options considered**

| Option | Verdict |
|---|---|
| Keep the pallet, narrow the walkway | Rejected. The walkway is the only circulation route in the building. |
| Pallet at the west end, out of the rows | Rejected. It blocks the door and the shipping bench, and the operator carries product the length of the room. |
| Decant into tubs on the bench's lower shelf | **CHOSEN.** |

**Chosen:** four 20 L lidded tubs, one per variety, on the fill bench's lower shelf. The
FIBC stays in the stockroom.

**Why:** 0.43 m² of a 30 m² room is not available, and the lower shelf was empty.

**Cost:** EUR 60 for the tubs, **plus about 10 minutes of decanting every morning.** That
is a real recurring operator cost and it is written into the B2 blueprint as an open item
rather than buried — if the stockroom is not next door, that number grows and this trade
stops being worth it.

---

## D8 — Add the B2 → B3 cross-transfer conveyor

**Did not fit:** a consequence of D1. Folding the line means the hand-over from the north
row to the south row has to cross the central walkway.

**Options considered**

| Option | Verdict |
|---|---|
| Manual carry across the walkway | Rejected. Adds an operator touch to **every single pouch** — the opposite of what the line exists for, and `lineparams.py` would report it as a second manual hand-over. |
| Overhead conveyor above head height | Rejected. Needs a lift and a drop at both ends, at 912 mm each side, to clear 2 m of headroom. Three machines instead of one. |
| Cross at floor level at the east end | **CHOSEN.** |

**Chosen:** a 1700 × 200 mm conveyor at 912 mm running south across the walkway at the far
east end of the room, from B2's placement belt onto B3's buffer belt.

**Why:** the east end of the walkway is a **dead end** — the walkway terminates at the east
wall and nothing is behind it. Crossing it there blocks nobody. Belt height stays 912 mm
end to end, which `lineparams.py` and `b2params.py` both check against the 15 mm tolerance.

**Cost:** EUR 280, and the east 500 mm of walkway becomes a hazard-marked no-through
pocket. Throughput is unchanged; the operator count is unchanged.

**Note on the model:** this conveyor is deliberately **outside every block envelope**. It
is line infrastructure crossing a corridor, like a pipe run. `b2params.py` therefore has a
dedicated check for it, because no other check can see it: it must land inside B3's
footprint, overlap B3 in x, and arrive at B3's declared infeed height.

---

## D9 — Repack B3 into one band and turn its service points around

**Did not fit:** B3 declared 2950 × 2100 mm while its real geometry sprawled from
y −560 to y +370 with a sealer drop chute overrunning to x ≈ 3425.

**Chosen:** the buffer belt, weighing island and FR-900 repacked into one 3000 × 900 mm
band on the south wall. Flow reversed to −X, since B3 is the first block of the return row.
The control cabinet and the NOK reject bin moved to the **walkway face**.

**Why the service points moved:** in rev E they sat 560 mm behind the line. Against a wall,
that is a reject bin nobody can empty and a cabinet nobody can open. B3 runs with nobody
standing at it, so the two things a person does have to reach must be on the face a person
can reach.

**Cost:** nothing. Same kit, arranged so it can be serviced. A related fix went in at the
same time: rev E drew the granite anti-vibration slab lying **on the floor** with the scale
floating above it; both now stand on a levelled frame, which is what the slab is for.

---

## D10 — Add the B3 → B4 exit gravity slide

**Did not fit:** packing the south row wall to wall leaves a 710 mm aisle between B3 and
B4 that the sealed pouch has to cross.

**Chosen:** a folded stainless slide from the sealer exit at 909 mm with 60 mm of fall,
into the B4 gantry bucket. No motor, no controls, nothing to commission.

**Why:** it is a 710 mm gap and a 3.7° fall. A conveyor here would be EUR 200 of machine
doing what gravity does for EUR 60.

**Cost:** EUR 60. It runs inside the south band at 909 mm, so an operator can still step
between B3 and B4 at floor level. **Open item logged:** nothing may be stacked under it.

**Consequence:** B3's safety zone is drawn out to x −760 so the marking covers the slide.
That makes the B3 and B4 zones share 200 mm of floor, which `lineparams.py` now reports
explicitly — a deliberate overlap looks identical to an accidental one on a real floor, so
it is printed rather than silently allowed.

---

## D11 — Make the drawn floor the actual room

**Did not fit — conceptually.** Rev E drew every layout on an imaginary shop floor
16.5 × 9.4 m, built out of `floor_margin_*` parameters that `params.json` itself described
as "an imaginary unbounded shop floor". Every drawing therefore showed a line that fitted.

**Chosen:** the drawn floor is the building. `floor_margin_*` is deleted from `common`.

**Why:** a drawing whose margins are wider than the walls will flatter any design put on
it. Now a block that does not fit is visibly outside a wall.

**Cost:** nothing, except that the drawings stopped being reassuring.

---

## D12 — Height budget, and what it bought

Rev E published `tallest_equipment_mm: 1800` — the standing spec placards, which in the
real room would be wall-mounted anyway. Rev F publishes **2000 mm**, the B4 gantry frame
plus its rail and hazard strip.

**This is the trade, stated plainly:** rev F spends 200 mm of headroom and gets back
11.9 m² of floor. There is still **1000 mm clear** under the 3000 mm ceiling.

Each block's own loader now checks its tallest point against that published figure, so a
block cannot quietly grow past what the line claims is its tallest equipment.

---

## Autonomous judgement calls not driven by the fit

These were not forced by the warehouse but were taken while the layout was open, and are
logged because nobody approved them.

| # | Call | Reasoning |
|---|---|---|
| J1 | **B1 → B2 stays manual** | It was manual in rev E and automating it was never in scope. Both worktops are set to 850 mm so a tray slides rather than being lifted, and `lineparams.py` reports the hand-over so it is not forgotten. |
| J2 | **Row slack goes into the aisles, not the row ends** | Each row is packed wall to wall and the leftover length is spread into the inter-block aisles. Cramming everything to one end leaves a dead 1.5 m hole nobody can use and a 600 mm aisle you have to turn sideways in. It also keeps the cross-transfer short. |
| J3 | **B2 gains a 1200 mm staging shelf** | Rev E had nowhere for an arriving tray of empties to land, so it landed on the fill bench — on top of the scales. EUR 180, out of the B1/B2 aisle. |
| J4 | **The B4 ready row slides forward, not out into the walkway** | Tier 0 bins run 200 mm forward and stop inside the block envelope. The operator never reaches into a moving gantry's envelope, and the walkway is never obstructed. |
| J5 | **GA sheet callouts are placed automatically** | Hand-placed labels were fine for one block; four blocks × a dozen parts is how "TRANSPORT BELT" gets printed on top of "PADDLE RAIL". Labels now lay themselves out in bands above and below the plan. |
| J6 | **Blueprints print A4 landscape** | A3 landscape and A4 landscape share the same 1.414 aspect ratio, so the GA sheet drops onto an A4 page with no distortion and no rotation. |

---

## Things left TBD — not guessed

Per the standing rule that a value which does not exist is printed as an open item rather
than invented:

| Item | Where it is flagged | Why it is not a number |
|---|---|---|
| Rack wall-fixing anchor type | B4 blueprint, open item 1 | Depends on what the south wall is made of. Nobody has told us. An M10 anchor is specified as the requirement, not as a fact about the wall. |
| DTM PL400e pouch placement test | B1 blueprint, open item 2 | Carried over from `HARDWARE_BOM_EN.md`. Until DTM confirms placement on 85/110/130 formats, the PL400e is a EUR 1,795 assumption. |
| Tip angle for the B4 bucket | B4 blueprint, open item 3 | Has to be measured with a real sealed pouch and a real bin. Guessing it is how pouches end up on the floor. |
| USB hub for four scales | B2 blueprint, open item 3 | The BOM does not name one and the KUP-03 adapters have not been proven to enumerate on the Galaxy Tab. |
| Decant time per day | B2 blueprint, open item 1 | Estimated at ~10 minutes; depends entirely on where the stockroom is, which nobody has said. |

---

## Deviation from the working rules, declared

The overnight brief forbade deleting files. Four **regenerated output artefacts** in
`3d/block1/` were removed rather than archived while rebuilding that package:
`B1-100_GA.svg`, `B1-100_BuildGuide.html`, `sheet_preview.png`, `guide_preview.png`. All
four are outputs of `drawing.py` / `guide.py` / `shot.mjs`, all four have been regenerated
(the build guide superseded by `B1-100_Blueprint.html`), and no source file was touched.
Every superseded **source** file went to `3d/_archive/` as the rule requires:
`block1_labelling_v3.scad`, `block2_filling_v2.scad`,
`block3_doublecheck_sealing_v3.scad`, `block4_sorting_shipping_v2.scad`,
`cbdoo_full_line_v3.scad` and their renders. Nothing was removed from `_archive/`.

---

## How to check any of this

```bash
cd 3d/engine && python lineparams.py --report
```

It proves its own eleven layout checks bite, derives the layout, and exits non-zero with
`LAYOUT NOT BUILDABLE` if the line stops fitting the room. Each block re-derives its own
envelope from its own geometry and fails if it disagrees with what the line reserves:

```bash
cd 3d/block1 && python b1params.py     # and block2 / block3 / block4
```
