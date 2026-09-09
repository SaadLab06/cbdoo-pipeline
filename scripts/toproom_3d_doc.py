"""CBDOO Top Room — plain walkthrough document for Michal.

One boring A4 portrait PDF that explains the whole frozen top room with the
3D renders (png/Full_3D_*.png, from 3d/explainers/toproom_full.scad, which composes
the line and the zone E expedition table into one model) and every dimension. The
box table is imported from toproom_3d_reference.py so the numbers can never drift
from the reference sheet.

Renders must exist first — see the header of 3d/explainers/toproom_full.scad.

Writes ../pdf/CBDOO_TopRoom_3D_Walkthrough.pdf
Run:  python scripts/toproom_3d_doc.py   (render the PNGs first if they are stale)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import toproom_3d_reference as R            # noqa: E402  (side effect: rebuilds the reference sheet, fine)
import toproom_electrical_pdf as E          # noqa: E402  (styles only)
from reportlab.lib.pagesizes import A4      # noqa: E402
from reportlab.lib.units import mm          # noqa: E402
from reportlab.platypus import (Image, PageBreak, SimpleDocTemplate, Spacer)  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "pdf", "CBDOO_TopRoom_3D_Walkthrough.pdf")
PNG = os.path.join(HERE, "..", "png")

p, table, H1, H2, P, SM = E.p, E.table, E.H1, E.H2, E.P, E.SM
W = 180 * mm                                   # usable width, portrait A4, 15 mm margins


def img(name, w=W, ratio=1150 / 1800):
    return Image(os.path.join(PNG, name), width=w, height=w * ratio)


def cap(t):
    return p(t, SM)


# ---------------------------------------------------------------- page 1: title + overview
story = [
    p("CBDOO Top Room — 3D walkthrough", H1),
    p("This document explains the 3D model of the sealing room (the 'top room'). The design was frozen on "
      "2026-08-18 after the room was measured at 4.2 x 8 m. Every number in here comes from the master "
      "reference sheet (TR-3D_Reference); the pictures come from the OpenSCAD model built from the same "
      "numbers. All dimensions are millimetres.", P),
    Spacer(1, 2 * mm),
    p("How to read positions: the room has a fixed origin at the corner where the LEFT wall meets the "
      "ENTRY wall (the wall with the door), on the floor. <b>u</b> runs across the room (0 at the left "
      "wall, 4200 at the right). <b>v</b> runs along the room (0 at the door wall, 8000 at the far wall). "
      "<b>Z</b> is height above the floor. So 'u 480-730, Z 740-840' means: 480 to 730 mm from the left "
      "wall, 740 to 840 mm above the floor.", P),
    Spacer(1, 3 * mm),
    p("1. The whole room in one picture", H2),
    img("Full_3D_Overview.png"),
    cap("View from above the door corner. The numbered floor discs: 1 = zone E, the expedition table, "
        "2 = tote stand where filled bags arrive, 3 = the two buffer belts, 4 = scan + weigh corner, "
        "5 = sealing corner, 6 = bucket + cell table under the gantry."),
    Spacer(1, 2 * mm),
    p("The room has two halves. The automatic line lives in the FAR half (v 1900-8000). The 1.9 m strip "
      "behind the door is zone E, where the sealed bags are packed into parcels and leave the building — "
      "it used to be drawn as empty floor and is now the expedition table (section 7). The yellow outlines "
      "mark the two aisles that must stay clear: the line aisle (u 430-2130, v 1900-5500) and the door "
      "aisle (u 300-1300, v 0-1900). The grey block in the near right corner is the WC (450 x 2200) — it "
      "does not move.", P),
    Spacer(1, 2 * mm),
    p("The two figures in the pictures are the SAME worker at two different moments. The line runs "
      "unattended: he loads it, leaves, and comes back to pack. He is never needed at both ends at once.", SM),
    PageBreak(),

    # ------------------------------------------------------------ page 2: the batch story
    p("2. What the room does, one batch, start to finish", H2),
    p("The room takes OPEN filled doypack bags (stand-up pouches), checks their weight, seals them shut, "
      "and drops each one into its own numbered cell so the downstream software knows exactly where every "
      "bag is. One batch = 78 bags. The steps:", P),
    Spacer(1, 1.5 * mm),
    table([
        ("step", "what happens"),
        ("1  load", "A worker comes in the door with a tote of filled, open bags, crosses the empty strip, "
                    "and lays them FLAT on the two buffer belts: 3 lanes per belt, 13 bags per lane, "
                    "2 belts x 3 x 13 = 78 bags. Every bag lies flat on its back, mouth pointing at the far wall."),
        ("2  buffer", "The buffer belts hold the batch and feed it forward one row at a time. Their discharge "
                      "ends ('noses') sit 50 mm before the main belt; each row slides across onto it."),
        ("3  scan", "The main belt carries the bag across the room and stops it under the QR scanner, which "
                    "reads the label so the PC knows which order the bag belongs to."),
        ("4  weigh", "Pusher P1 pushes the bag off the belt edge, down printed slope 1, onto the balance. "
                     "The balance weighs it to 0.01 g and reports to the PC over RS232."),
        ("5  to the sealer", "Pusher P3 pushes it down printed slope 2 onto the sealer pan. Pusher P5 nudges the "
                             "mouth to the right depth, pusher P4 feeds it into the FR-900 band sealer."),
        ("6  seal", "The FR-900 pulls the bag through by its mouth and seals it as it travels. The sealed bag "
                    "rides the sealer's little conveyor to the nose."),
        ("7  drop", "The bag falls 20 mm off the nose into a plastic bucket that is parked right under it."),
        ("8  place", "The gantry carries the bucket over the cell table and tips it 110 degrees over one of the "
                     "110 cells, then parks back under the nose. A bad bag (wrong weight) goes to a designated "
                     "reject cell — same motion, no extra hardware."),
        ("9  ship", "Later, in blocks: the worker wheels a trolley to the cell table, takes 18 completed "
                    "bins, and packs them at the expedition table by the door — scan, mailer, photo, "
                    "label, seal, sack. About 38 s per parcel. Bins go straight back to their own slots."),
    ], [16 * mm, 164 * mm]),
    Spacer(1, 2.5 * mm),
    p("Facts that shaped everything", H2),
    p("- Only the 1 g, 4 g, 10 g and 20 g bags run on this line. The worst case everywhere is the 20 g bag: "
      "flat it is 130 wide x 225 long x roughly 6 thick.<br/>"
      "- Bags lie flat and are NEVER stacked (a filled doypack is a wedge; piles slip).<br/>"
      "- Nothing ever touches the open mouth edge — every pusher acts on the bottom edge or a side seam.<br/>"
      "- Every surface the bag lands on is lower than the one before: belt 900, balance pan 840, sealer pan "
      "800, sealer belt 800, bucket rim 780. A flat bag always slides downhill, never uphill.<br/>"
      "- The FR-900 sealer is used as-is: a plain wall plug, no wiring into our controls.", P),
    PageBreak(),

    # ------------------------------------------------------------ page 3: plan
    p("3. The floor plan, to scale", H2),
    img("Full_3D_Plan.png", w=108 * mm, ratio=1900 / 1200),
    cap("Straight-down view of the model. Door wall at the bottom (green strip = the 600 mm door), far wall "
        "at the top. Bottom to top: the expedition bench with its trolley and sack, the door aisle, the two "
        "long buffer belts with brown bags, the main belt running across, the sealing corner on the left, "
        "the cell table, and the gantry rail along the far wall."),
    Spacer(1, 2 * mm),
    p("Room facts: measured 4200 x 8000 on 2026-08-18. The whole line was slid 1900 mm toward the far "
      "wall, so the free strip is AT THE DOOR (v 0-1900), not at the far end. The door (600 mm, at "
      "u 300-900) and the WC corner (u 3750-4200, v 0-2200) stayed where they are. The X rail of the "
      "gantry ends 70 mm from the far wall. Ceiling height is NOT measured yet — the tallest fixed part "
      "is the rail top at 1630, but nothing overhead should be planned before the ceiling is measured.", P),
    PageBreak(),

    # ------------------------------------------------------------ page 4: belts
    p("4. The three belts", H2),
    img("Full_3D_Belts.png", ratio=1050 / 1700),
    cap("Seen from over the aisle: the two loaded buffer belts (left = A with all 39 bags, right = B mid-load), "
        "their noses meeting the main belt, and the cell table behind."),
    Spacer(1, 2 * mm),
    table([
        ("belt", "size / position", "details"),
        ("Buffer belt A", "600 wide x 3450 long, at u 2130-2730, v 2000-5450, belt top at 900",
         "Food-grade PVC belt on an aluminium frame. 40 mm side rails along both edges. Two thin lane "
         "dividers split it into 3 lanes of 200 mm; a 130 mm bag has 35 mm of air each side. Holds "
         "3 x 13 = 39 flat bags. Discharge nose at v 5450, small-diameter end roller for a clean handover."),
        ("Buffer belt B", "identical, at u 2760-3360", "Same belt, same lanes, same nose position. Two belts, "
         "never a third — 78 bags per batch is the frozen number."),
        ("Main belt", "300 wide x 3200 long, at u 380-3580, v 5500-5800, belt top at 900",
         "Runs ACROSS the room, at right angles to the buffer belts. Deliberately has NO side rails: bags "
         "enter over one long edge (from the buffer noses) and leave over the other (pushed by P1), so "
         "rails would block both. Indexes one row at a time and stops the bag at u 540-670, under the "
         "QR scanner and lined up with the balance."),
    ], [26 * mm, 52 * mm, 102 * mm]),
    Spacer(1, 2 * mm),
    p("All three belts are stepper-driven (motor + yellow guard drawn at the discharge end of each). The "
      "50 mm gap between the buffer noses and the main belt is a plain gravity handover — a flat 225 mm "
      "bag bridges it easily; the old dead-plate idea was dropped.", P),
    PageBreak(),

    # ------------------------------------------------------------ page 5: check + seal
    p("5. The check + seal corner", H2),
    img("Full_3D_CheckSeal.png", ratio=1050 / 1700),
    cap("Looking from the aisle. Left to right: P1's bar over the main belt end, the QR scanner with its red "
        "read beam on the stopped bag, the balance behind the belt, the two white printed slopes, the sealer "
        "pan, and the FR-900 (dark red). Orange parts = position frozen, mounting bracket decided on the "
        "built line (P4, P5 and their stands)."),
    Spacer(1, 2 * mm),
    table([
        ("part", "position (u / v / Z)", "what it is and does"),
        ("QR scanner", "over u 605, v 5650, head at Z 1150-1250",
         "The owned NT-90 scanner on a small mast, about 250 mm above the label of the stopped bag. Reads "
         "the QR, tells the PC which bag this is. The PC then knows the target weight to check against."),
        ("P1 pusher", "body u 530-680, v 5040-5490, Z 890-940",
         "24 V rod actuator, 300 mm stroke, with a 150 x 40 aluminium bar on the rod. Pushes the stopped bag "
         "over the far edge of the main belt. Its body sits in the aisle at bar height; every push ends 'off "
         "the edge, gravity finishes' — no position control needed."),
        ("Slope 1", "u 480-730, v 5800-5940, top from 900 down to 840",
         "3D-printed PETG ramp, 140 long, drops 60. Catches the pushed bag and delivers it onto the balance "
         "pan. 12 mm side lips keep the bag straight."),
        ("Balance", "u 480-730, v 5940-6190, pan top at 840",
         "Precision balance (XY-2C class, 0.01 g) on its OWN floor stand — it must never touch the belt "
         "frames, so vibration cannot reach it. Talks to the PC over RS232. The PC compares the reading "
         "with the target for that QR code."),
        ("P3 pusher", "body u 30-480, v 5990-6140, Z 845-880",
         "Second 300 mm rod actuator. Its bar sweeps 5 mm above the pan and pushes the weighed bag off the "
         "balance, down slope 2. Body stands on its own floor pedestals."),
        ("Slope 2", "u 780-860, v 5940-6190, top from 840 down to 800",
         "Second printed ramp, 80 long, drops 40, from the pan level down to the sealer pan level."),
        ("Sealer pan", "u 860-1060, v 5940-6190, top at 800",
         "Sheet-metal landing pan in front of the sealer, with printed left/right guides that funnel the bag "
         "so it arrives at u 925-1055, square to the sealer."),
        ("P5 pusher", "body u 925-1055, v 5620-5870, Z 960-1040 (orange)",
         "100 mm stroke actuator hanging OVER the main belt on a side bracket, pushing along v with a finger "
         "that reaches down to the bag. Its job: set how deep the mouth sits before sealing, so every bag "
         "enters the band at the same depth."),
        ("P4 pusher", "body u 660-910, v 6200-6250, Z 800-900 (orange)",
         "100 mm stroke actuator on the table side of the pan, pushing along u. Gives the bag its final feed "
         "so the FR-900 belts can grip the mouth."),
        ("FR-900", "conveyor u 1060-1910 top at 800; head u 1060-1760, Z 800-1350",
         "The owned band sealer, mounted horizontal. The bag travels sideways: its mouth strip runs between "
         "the heated bands inside the head while the bag body rides the little PTFE conveyor (about 100 mm "
         "wide) and the side table. Legs are shortened so the conveyor top is exactly 800. The sealer stays "
         "a plain 230 V wall plug — it is not wired into the controls at all."),
        ("Side table", "u 1060-1710, v 5915-5975, top at 800",
         "Narrow table on the aisle side of the sealer conveyor that carries the tail of the bag while the "
         "mouth is inside the bands."),
    ], [24 * mm, 42 * mm, 114 * mm]),
    PageBreak(),

    # ------------------------------------------------------------ page 6: gantry + cells
    p("6. The gantry, the bucket and the 110 cells", H2),
    img("Full_3D_Gantry.png", ratio=1050 / 1700),
    cap("The X rail along the far wall, the carriage with its cantilever Y arm reaching toward the viewer, "
        "the drop rod down to the bucket parked under the sealer nose, and the cell table with the first "
        "sealed bags placed."),
    Spacer(1, 2 * mm),
    table([
        ("part", "numbers", "details"),
        ("X rail", "u 85-3915 along v 7850-7930, underside 1550, top 1630",
         "Belt-driven linear rail on two 80 x 80 floor legs, 70 mm off the far wall. Moves the whole arm "
         "across the room (the X direction = u)."),
        ("Y arm", "50 wide, at Z 1450-1510, reaching from v 7930 to v 6230",
         "Cantilever beam hanging from the X carriage, pointing at the entry. It passes 40 mm UNDER the "
         "rail and clears the sealer head (top 1350) by 100 mm — that is why the arm height is what it is."),
        ("Y carriage + yoke", "carriage stroke 1500; yoke 700 down, 270 forward",
         "The carriage rides along the arm. From it a rod drops 700 and reaches 270 forward to hold the "
         "bucket — the offset lets the bucket sit UNDER the sealer nose while the arm stays clear above."),
        ("Bucket", "200 x 260 PP box, floor at 660, rim at 780",
         "Parks under the nose (bag falls 20 mm from the belt at 800 onto the pile at ~660-680). One bag "
         "per trip. A servo on the side pivot tips it 110 degrees over the target cell."),
        ("Cell table", "u 185-3815, v 6420-7670; board top 500, cell walls to 560",
         "Flat table with a 60 mm lattice on top: 22 columns of 165 mm (along u) x 5 rows of 250 mm "
         "(along v) = 110 cells. A 130 x 225 bag lies flat inside a 161 x 246 cell. The table is LOW on "
         "purpose: the travelling bucket must clear the cell walls and still fit under the nose."),
        ("Reject cell", "one designated cell of the 110",
         "A bag that fails the weight check is carried to the reject cell exactly like a good bag is "
         "carried to its own cell. No reject tray, no extra pusher — that hardware was deleted."),
    ], [26 * mm, 48 * mm, 106 * mm]),
    Spacer(1, 2 * mm),
    p("Why a bucket and not a chute: the nose sits at 800 and the cells top out at 560, spread over a "
      "3.6 x 1.25 m table. Dropping bags straight into cells would need the sealer to move, or a chute "
      "per cell. One bucket on an X-Y gantry visits any cell with two cheap axes, and the software already "
      "knows which cell it filled — that is the whole point of the room.", P),
    PageBreak(),

    # ------------------------------------------------------------ page 7: zone E, the expedition table
    p("7. The expedition table (zone E)", H2),
    p("This is the half of the room that was never designed. It is where a completed order stops being "
      "bags in a bin and becomes a parcel with a carrier label on it. The software for it already exists "
      "(software/web/ship.html: bin scan, extras scan, foot pedal, webcam, carrier-label gate); what was "
      "missing was the furniture and the order of operations.", P),
    Spacer(1, 2 * mm),
    img("Full_3D_ZoneEinRoom.png"),
    cap("Zone E in the foreground, the line behind it. Work runs RIGHT to LEFT along one bench: the "
        "trolley of full bins stands at the right elbow, the carrier sack at the left. The operator "
        "stands in one place and pivots; nothing is carried twice."),
    Spacer(1, 2 * mm),
    p("Why it is at the door and not at the far end: the long walk then falls on the BINS, which are "
      "reusable and travel 18 at a time on a trolley. The parcels travel zero metres. They go from the "
      "bench into a sack that stands beside it, and that sack rolls out the door on its own castors.", P),
    PageBreak(),

    p("The expedition table, part by part", H2),
    img("Full_3D_FromDoor.png"),
    cap("Standing in the doorway, looking down the room: the bench across the foreground, the door aisle "
        "on the left, and the whole line beyond it."),
    Spacer(1, 2 * mm),
    table([
        ("part", "position (u / v / Z)", "what it is and does"),
        ("Bench", "u 1400-3700, v 0-700, worktop at 900",
         "One straight 2300 x 700 packing bench, standing height. It stops 500 mm clear of the door and "
         "never enters the 1000 mm door aisle, so someone can walk in with a tote while packing runs. "
         "Five stations are scored across it, right to left."),
        ("1  scan bin", "station u 3300-3700; scanner at u 3510, v 120, head about 1150",
         "Take the bin off the top shelf of the trolley. It is already at bench height, so bins slide and "
         "are never lifted. Present the QR to a hands-free presentation scanner on a gooseneck. The tablet "
         "loads the order and the label printer fires at once."),
        ("2  mailer", "station u 2900-3300; mailer slot on the lower shelf at Z 300",
         "Pull a flat mailer out of the slot under the bench, pop it open, tip the pouches in. Any extras "
         "come off the shelf above and get scanned."),
        ("3  photo", "station u 2300-2900; mat u 2320-2880, v 150-500, on the worktop",
         "Parcel open on the mat, press the FOOT PEDAL (HID keyboard, F13, which is what the code already "
         "expects). The photo is filed against the order. The server refuses the shot if a pouch or an "
         "extra is missing: that refusal IS the gate on the whole station."),
        ("Camera + light", "boom post at u 2580, v 50; lens at Z 1550 (650 above the worktop)",
         "A 65-degree webcam at that height frames 828 x 466 mm, and still 637 x 358 mm when a 150 mm tall "
         "parcel raises the subject, so the 560 x 350 mat fills the frame at both extremes and the framing "
         "never has to be retuned. An LED bar rides the same boom, 5000 K and diffused: the photo is "
         "evidence of contents, so the light has to be even."),
        ("4  label + seal", "station u 1700-2300; printer at u 1750-2070, v 60-280",
         "Peel the label off the 4x6 thermal printer, stick it on, pull the seal strip. The label reaches "
         "the parcel only AFTER a good photo, because that is the physical order of the bench."),
        ("5  done", "station u 1400-1700",
         "Toss the parcel into the carrier sack, 852 mm away on the left: one arm, no step. Drop the "
         "empty bin on the stack."),
        ("Extras shelf", "u 2900-3700, v 40-340, underside 1500",
         "Open bins of leaflets, samples and stickers, at eye level over stations 1 and 2. It deliberately "
         "stops at u 2900 so it never overhangs the photo mat and shadows it. It stands on two 40 x 40 "
         "posts off the bench. Like the camera boom, nothing is drilled into the wall, so the whole "
         "station is free-standing furniture."),
        ("Trolley", "u 3100-3700, v 1000-1900, top shelf at 900",
         "600 x 900, three shelves, castors. Carries 18 bins in (2 shelves x 9, on the 165 x 250 bin "
         "pitch) and the empties back out. Top shelf set to bench height on purpose."),
        ("Carrier sack", "u 1450-2050, v 900-1500, rim at 700",
         "The sack the courier takes, on a castor frame so the full one rolls out the door instead of "
         "being carried."),
        ("Door aisle", "u 300-1300, v 0-1900, keep clear",
         "1000 mm from the door to the line. Nothing of the station enters it."),
    ], [26 * mm, 44 * mm, 110 * mm]),
    PageBreak(),

    p("What the station costs in time", H2),
    table([
        ("", "seconds"),
        ("bin off the trolley onto the scan spot", "3.0"),
        ("present the bin QR (label prints from cache, no wait)", "1.0"),
        ("pull a flat mailer, pop it open", "4.0"),
        ("tip the pouches into the mailer", "3.0"),
        ("extras: reach the shelf and scan (40% of orders x 6 s)", "2.4"),
        ("pedal, photo taken", "2.0"),
        ("peel the label, apply it", "6.0"),
        ("seal the mailer strip", "4.0"),
        ("toss into the carrier sack", "2.0"),
        ("empty bin onto the stack", "2.0"),
        ("PER PARCEL AT THE BENCH", "29.4"),
        ("plus trolley fetch (150 s shared over 18 bins)", "8.3"),
        ("PER PARCEL, ALL IN", "37.7"),
    ], [150 * mm, 30 * mm]),
    Spacer(1, 2.5 * mm),
    p("At 2.3 pouches per order a 78-bag batch is about 34 orders, so packing a batch takes about 21 "
      "minutes against the roughly 30 minutes the batch itself runs. A full 130-order day is about 82 "
      "minutes of one person.", P),
    Spacer(1, 2 * mm),
    p("But do NOT interleave it with the line. 110 bins divided by 34 orders per batch means three "
      "batches before the bins run out, so pack in TWO BLOCKS a day: one flush after batch 3, one at the "
      "end. The worker stops ping-ponging between the two ends of the room, and the 38-second cycle stops "
      "being a deadline he can miss. This is also what answers the old worry that shipping has to keep "
      "pace or the line stalls waiting for a free bin. It keeps pace precisely BECAUSE it is blocked "
      "rather than trickled.", P),
    Spacer(1, 2 * mm),
    p("The one thing that has to change in software: today the carrier label is blocked until every pouch "
      "and extra is scanned, which puts a 2-5 second carrier API call in the middle of the cycle. Instead, "
      "call the carrier in the BACKGROUND the moment a bin goes complete (the PC already knows) and cache "
      "the label. The scan at station 1 then only spools a local file. The gate moves to the pedal: no "
      "photo, no SHIPPED. A printed label is a piece of paper in a tray, it commits nothing, and unused "
      "carrier labels expire unmanifested.", P),
    PageBreak(),

    # ------------------------------------------------------------ page 8: box table + open items
    p("8. Every object as a box (the master table)", H2),
    p("The same table the 3D model was built from. u/v/Z as defined on page 1; 'note' is the one-line spec. "
      "Rows 20-21 are the two orange pushers: position frozen, bracket decided on the built line.", P),
    Spacer(1, 1.5 * mm),
]

rows = [("#", "object", "u from", "u to", "v from", "v to", "Z bot", "Z top", "note")]
for n, nm, u0, v0, u1, v1, z0, z1, note in R.BOX + R.TBD:
    rows.append((str(n), nm, str(u0), str(u1), str(v0), str(v1), str(z0), str(z1), note))
story += [
    table(rows, [7 * mm, 27 * mm, 12 * mm, 12 * mm, 12 * mm, 12 * mm, 11 * mm, 11 * mm, 76 * mm]),
    Spacer(1, 1.5 * mm),
    p("15  Y arm + yoke — cantilever off the X rail toward the entry at Z 1450-1510, carriage stroke 1500, "
      "yoke 700 down x 270 forward.   22  QR scanner — over u 605, v 5650.", SM),
    Spacer(1, 3 * mm),
    p("9. Still open — the model does not answer these", H2),
    p("- Ceiling height (not measured). Tallest fixed part: rail top at 1630.<br/>"
      "- Exact door position on the entry wall (drawn at u 300-900 — check).<br/>"
      "- Belt frame depth and leg style: the 900 belt top is fixed, the frame under it is the seller's.<br/>"
      "- Pusher body lengths: drawn ~450 retracted for a 300 stroke, ~250 for a 100 stroke — confirm per "
      "the actuator actually bought.<br/>"
      "- P4 and P5 brackets: decided on the built line (that is why they are orange).<br/>"
      "- Bucket: nominal 300 x 200 x 120 PP box, drawn 200 x 260 — confirm before anything is made tight "
      "around it.<br/>"
      "- X rail stands on 80 x 80 floor legs in the model; being 70 mm off the wall, wall brackets may be "
      "the better build.<br/>"
      "- Zone E: the carrier label format (ZPL or PDF), whether a paper delivery note goes in the parcel, "
      "and where the parcel photos are stored. Also check on site that a 600 x 900 trolley clears the "
      "600 mm door and the staircase.", P),
    Spacer(1, 3 * mm),
    p("Model files: 3d/explainers/toproom_full.scad composes toproom_showcase.scad (the line) and "
      "expedition_showcase.scad (zone E); render commands are in its header -> png/Full_3D_*.png. Each "
      "part file runs its own geometry asserts from inside its scene module, so a bad number stops the "
      "render. Master numbers: scripts/toproom_3d_reference.py -> png/TR-3D_Reference.png and "
      "scripts/expedition_layout.py -> png/E_Expedition_Layout.png. Zone E spec: docs/EXPEDITION_TABLE.md.", SM),
]


def footer(c, doc):
    c.saveState()
    c.setFont("Helvetica", 7.5)
    c.setFillColor(E.MUTED)
    c.drawString(15 * mm, 9 * mm, "CBDOO Top Room - 3D walkthrough - line + zone E - 2026-08-28 - room 4.2 x 8 m")
    c.drawRightString(doc.pagesize[0] - 15 * mm, 9 * mm, f"page {doc.page}")
    c.restoreState()


def main():
    doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=12 * mm, bottomMargin=14 * mm, author="Saad Labri")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print("wrote", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
