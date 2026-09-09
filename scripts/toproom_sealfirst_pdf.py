"""CBDOO Top Room - the SEAL-FIRST change (rev 1, 2026-08-31).

The document for Lukas: what changed in the order of operations, why the old order
could not hold an 80-bag batch, the new flow, the room numbers, the timing, the fit
margins, the two buildability faults found and fixed, and the buy-list delta.

Style helpers reused from toproom_electrical_pdf.py so the whole doc set matches.
Images are the OpenSCAD renders of 3d/explainers/toproom_sealfirst.scad.

Writes ../pdf/CBDOO_TopRoom_SealFirst_rev1.pdf
Run:  python scripts/toproom_sealfirst_pdf.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import toproom_electrical_pdf as E                      # noqa: E402
from reportlab.lib.pagesizes import A4                  # noqa: E402
from reportlab.lib.units import mm                      # noqa: E402
from reportlab.platypus import (Image, PageBreak, SimpleDocTemplate,  # noqa: E402
                                Spacer, Table, TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "pdf", "CBDOO_TopRoom_SealFirst_rev1.pdf")
PNG = os.path.join(HERE, "..", "png")

p, table = E.p, E.table
H1, H2, P, SM = E.H1, E.H2, E.P, E.SM
INK, MUTED, RED, BLUE, GREEN = E.INK, E.MUTED, E.RED, E.BLUE, E.GREEN

W = 180 * mm                                            # usable width inside the margins

# ---------------------------------------------------------------- the numbers, in one place
BAGW, BAGL = 130, 225                                   # 20 g doypack lying flat (worst case)
LANE = 200                                              # lane width on the buffer belts
BELT_LEN = 3450                                         # usable belt length
ACC_U0, ACC_U1 = 870, 3590                              # accumulation belt, across the room
ACC_PITCH = 150                                         # bags ride short-axis-forward
NOSE, NOSE_Z0 = 36, 782                                 # tongue length, tongue underside
BKT_U0, BKT_WALL, BKT_RIM = 3580, 6, 780
MACH_L, MACH_A = 850, 430                               # real FR-900: long x across
CART_U0, CART_U1, CART_V0, CART_V1 = 500, 1200, 2200, 3200
BUF_A_U0 = 2130
T_SEAL, T_GANTRY = 8.5, 10.5                            # s per bag: worker placing / gantry cycle

# ---------------------------------------------------------------- checks (the doc may not print a wrong number)
def rows_at(pitch):
    return (BELT_LEN - BAGL) // pitch + 1


BANK = [(pitch, rows_at(pitch), rows_at(pitch) * 6, pitch - BAGL) for pitch in (258, 242)]
ACC_SLOTS = (ACC_U1 - ACC_U0) // ACC_PITCH
assert BANK[0][2] == 78 and BANK[1][2] == 84, BANK
assert ACC_SLOTS >= 15, ACC_SLOTS
assert ACC_U1 - BKT_U0 == 10, "nose must overhang the bucket by 10, like the frozen FR-900"
assert ACC_U1 - (BKT_U0 + BKT_WALL) == 4, "nose 4 past the inner wall"
assert NOSE_Z0 > BKT_RIM, "tongue must pass above the rim"
assert ACC_U1 - NOSE < BKT_U0, "no full-height frame over the bucket"
assert CART_U1 - CART_U0 >= MACH_A + 100 and CART_V1 - CART_V0 >= MACH_L + 100, "cart takes the FR-900"
assert BUF_A_U0 - CART_U1 >= 900, "walkway past the parked cart"
assert 900 > 840 > 800 > BKT_RIM, "the height chain must fall"

SEAL_MIN = round(84 * T_SEAL / 60, 1)
RUN_MIN = round(84 * T_GANTRY / 60, 1)


def img(name, width=W):
    f = os.path.join(PNG, name)
    assert os.path.exists(f), f
    from PIL import Image as PILImage
    w, h = PILImage.open(f).size
    return Image(f, width=width, height=width * h / w)


def cap(t):
    return p(t, SM)


def rule(col=E.LINE, h=0.8):
    t = Table([[""]], colWidths=[W], rowHeights=[h])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), col)]))
    return t


def box(title, lines, col=BLUE):
    """A callout block: coloured left edge, tinted body."""
    inner = [[p("<b>%s</b>" % title, E.CELLB)]] + [[p(t, E.CELL)] for t in lines]
    t = Table(inner, colWidths=[W - 6 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), E.colors.HexColor("#f4f6fa")),
        ("LINEBEFORE", (0, 0), (0, -1), 2.2, col),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


S = []                                                  # the story


def add(*items):
    S.extend(items)


# ================================================================ 1. cover / the decision
add(p("CBDOO Top Room", H1),
    p("The seal-first change", E.ParagraphStyle("sub", parent=H2, fontSize=14, textColor=MUTED,
                                                spaceBefore=0, spaceAfter=6)),
    cap("rev 1 &middot; 2026-08-31 &middot; supersedes the flow agreed 2026-08-17 for the order of "
        "operations only. Room, belts, cell table, gantry and the expedition table are unchanged. "
        "Model: 3d/explainers/toproom_sealfirst.scad. All dimensions in millimetres."),
    Spacer(1, 5 * mm), rule(), Spacer(1, 4 * mm))

add(p("What changed", H2),
    p("The worker now <b>seals first and the line checks afterwards</b>. He works one session at a "
      "mobile FR-900 cart: take an open bag from the tote, seal it, lay it flat on the buffer belts. "
      "When the belts are full he presses START and leaves. The line then runs unattended exactly as "
      "before: QR read, weight check, accumulation belt, bucket, gantry, cells.", P),
    Spacer(1, 2 * mm),
    box("Why, in one line", [
        "The requirement was that the worker starts sealing with the whole batch ready in front of him. "
        "Banking ~80 <i>checked, open</i> bags does not fit the room. Banking ~80 <i>sealed</i> bags costs "
        "nothing, because the buffer belts already hold that many. Swapping the order is the whole change."],
        GREEN),
    Spacer(1, 4 * mm))

add(p("Why the old order could not hold the batch", H2),
    p("An open doypack cannot be stacked: each one is a wedge, and a pile fails at about sixteen. So a "
      "bank of 80 checked open bags has to be a single layer, roughly 2.5 m&sup2;, which is a third of the "
      "free floor. Shingled trays hold ten to fifteen each, so 80 needs six trays plus a machine to change "
      "the tray under the chute while nobody is standing there. That is the elevator magazine already "
      "rejected earlier in the project. More belts do not rescue it either: 80 open bags is about 12 m of "
      "lane and the free strips hold about 3.5 m.", P),
    Spacer(1, 2 * mm))

REJECTED = [
    ["Option", "Why it was dropped"],
    ["Bank 80 checked open bags in trays",
     "~2.5 m&sup2; single layer; 6 trays; needs an unattended tray changer (the rejected elevator magazine)"],
    ["More belts after the sealer, in line",
     "80 open bags is ~12 m of lane; the free strips hold ~3.5 m"],
    ["A second belt turned 90&deg; down the east side",
     "that strip is the walking corridor for loading belt B, and its far end is outside the gantry rail's reach"],
    ["Keep check-first, buffer the sealed bags instead",
     "works, but the worker is then paced by the balance (~7 s per bag), which is exactly what he asked not to be"],
]
add(table(REJECTED, [58 * mm, W - 58 * mm]), Spacer(1, 3 * mm),
    cap("Each of these was measured before being dropped. Seal-first is the only one that needs no new "
        "storage at all."))

add(PageBreak())

# ================================================================ 2. the flow
add(p("The flow, step by step", H2))
FLOW = [
    ["#", "Who", "Step", "Note"],
    ["1", "worker", "Rolls the FR-900 cart to the belts, tote of filled open bags on its lower shelf",
     "the sealer is a plain wall plug, one cable, castors"],
    ["2", "worker", "Seals each bag at the cart and lays it flat on a buffer-belt lane",
     "nothing paces him: the whole batch is already in the tote"],
    ["3", "worker", "Fills both belts, presses START, leaves the room",
     "78 to 84 bags banked, mouth toward the far wall"],
    ["4", "line", "One row at a time crosses onto the main belt and stops under the QR scanner",
     "QR#1, frozen position u 605 / v 5650"],
    ["5", "line", "P1 pushes the bag down slope 1 onto the balance, weighed to 0.01 g",
     "identical on a sealed bag; a fail is routed to the reject cell"],
    ["6", "line", "P3 pushes it down slope 2 onto the accumulation belt",
     "slope 2 is kept, it now lands on the belt instead of a pan"],
    ["7", "line", "The belt queues the bags and steps forward only when the bucket is ready",
     "photo-eye at the nose: bags wait in a flat line, a pile cannot form"],
    ["8", "line", "The bag topples off the nose into the bucket, 20 mm fall",
     "the nose overhangs the bucket, same as the frozen FR-900 arrangement"],
    ["9", "line", "The gantry carries the bucket over the table and tips it into one cell",
     "gantry, cell table and X rail unchanged"],
]
add(table(FLOW, [7 * mm, 15 * mm, 82 * mm, W - 104 * mm]), Spacer(1, 4 * mm))

add(p("What this deletes from the agreed design", H2),
    p("Because the sealer is no longer fed by the line, its whole feed cluster disappears, and with it "
      "every open-mouth handling rule. Every bag the machine touches is already closed.", P),
    Spacer(1, 2 * mm))
DELTA = [
    ["Dropped", "Kept, unchanged", "New"],
    ["Sealer pan (4.2)<br/>Printed L/R mouth guides (4.3)<br/>Photo-eyes PE5, PE5b, PE6 (4.4)<br/>"
     "Pusher P4 (4.5)<br/>Pusher P5 (4.6)<br/>FR-900 side table<br/>FR-900 fixed in the line",
     "Buffer belts, 3 lanes, no rails on B<br/>Main belt, full length<br/>QR#1, P1, slope 1<br/>"
     "Balance, P3, slope 2<br/>Cell table, 110 trays<br/>Gantry, X rail, bucket<br/>Zone E expedition table",
     "Accumulation belt<br/>~2720 &times; 250, top 800<br/>tapered nose over the bucket<br/>"
     "1 photo-eye at the nose<br/>Mobile sealer cart<br/>700 &times; 1000, top 750, castors"],
]
add(table(DELTA, [60 * mm, 60 * mm, W - 120 * mm]), Spacer(1, 3 * mm),
    cap("Two 100 mm rod actuators (P4, P5) become spares. The main belt keeps its agreed length, so the "
        "belt enquiry already sent to the seller does not change."))

add(PageBreak())

# ================================================================ 3. the room
add(p("The room", H2),
    p("Nothing moved along the room. The middle band simply changed tenants: the sealer feed cluster came "
      "out, the accumulation belt went in, and the band ends 210 mm <i>earlier</i> than the agreed design.", P),
    Spacer(1, 3 * mm))
BANDS = [
    ["Band (v, along the room)", "Agreed 2026-08-17", "Seal-first"],
    ["0 to 1900", "expedition table (zone E)", "unchanged"],
    ["2000 to 5450", "buffer belts, 2 &times; 600 wide", "unchanged (the bank)"],
    ["5500 to 5800", "main belt, 3200 long", "unchanged"],
    ["5800 to 6405 / 6195", "slope 1, balance, slope 2, sealer pan, FR-900, bucket",
     "slope 1, balance, slope 2, accumulation belt, bucket &middot; <b>ends at 6195, 210 shallower</b>"],
    ["6420 to 7670", "cell table, 110 cells", "unchanged"],
    ["7850 to 7930", "gantry X rail", "unchanged"],
]
add(table(BANDS, [46 * mm, 66 * mm, W - 112 * mm]), Spacer(1, 4 * mm))
add(img("TopRoom_SealFirst_Plan.png", 150 * mm), Spacer(1, 1.5 * mm),
    cap("Plan view. The room is 4200 across by 8000 along, door at the bottom, WC corner top right of the "
        "door strip. The sealer cart is the object in the aisle; it is on castors and rolls along the belts "
        "while he loads, so this is only its parked position."),
    Spacer(1, 4 * mm))

add(p("Heights: the chain still falls all the way", H2))
HEIGHTS = [
    ["Face", "Top (mm AFL)", "Fall to the next"],
    ["Buffer belts and main belt", "900", "60 down slope 1"],
    ["Balance pan", "840", "40 down slope 2"],
    ["Accumulation belt", "800", "20 off the nose"],
    ["Bucket rim", "780", "bag drops in"],
]
add(table(HEIGHTS, [70 * mm, 34 * mm, W - 104 * mm]), Spacer(1, 2 * mm),
    cap("Same chain as the agreed design; only the owner of the 800 line changed, from the FR-900 belt to "
        "the accumulation belt."))

add(PageBreak())

# ================================================================ 4. timing
add(p("Timing", H2),
    p("The gantry is the slowest step and always sets the drain rate. The worker is no longer paced by "
      "anything, because the whole batch sits in the tote in front of him.", P), Spacer(1, 3 * mm))
TIMING = [
    ["Phase", "Rate", "Batch of 84", "Who is in the room"],
    ["Seal and load", "~%.1f s per bag (seal, turn, place)" % T_SEAL, "~%.0f min" % SEAL_MIN, "the worker, hands on"],
    ["Line runs", "%.1f s per bag (gantry cycle)" % T_GANTRY, "~%.0f min" % RUN_MIN, "nobody"],
    ["Total per batch", "", "~%.0f min" % (SEAL_MIN + RUN_MIN), "~%.0f min of it is his time" % SEAL_MIN],
]
add(table(TIMING, [34 * mm, 60 * mm, 26 * mm, W - 120 * mm]), Spacer(1, 3 * mm),
    box("One decision still open", [
        "The figures above assume he loads the whole batch, then presses START (the safest reading, and "
        "what the agreed design did). If the belts are allowed to index while he is still laying bags, the "
        "line drains as he works and the batch finishes about %.0f minutes after he stops instead of %.0f. "
        "That is a software choice, not a hardware one, and it can be decided on the built line."
        % (round((84 - SEAL_MIN * 60 / T_GANTRY) * T_GANTRY / 60), RUN_MIN)], BLUE))

add(Spacer(1, 4 * mm), img("TopRoom_SealFirst_SealCart.png"), Spacer(1, 1.5 * mm),
    cap("The sealer cart. FR-900 on a 700 &times; 1000 worktop at 750, tote of open bags on the shelf below, "
        "castors. He seals and lays the bag straight onto the lane beside him."))

add(PageBreak())

# ================================================================ 5. fit
add(p("Does it fit?", H2),
    p("Yes, with more spare room than the agreed design, because the middle band got shallower and the only "
      "new object on the floor is a cart in a 1700 wide aisle. Two faults were found in the first draft by "
      "checking the numbers rather than the picture; both are corrected in this revision and listed below.", P),
    Spacer(1, 3 * mm))

add(p("The bank on the buffer belts", E.ParagraphStyle("h3", parent=H2, fontSize=10.5, spaceBefore=4)))
BANKT = [["Bags banked", "Rows per lane", "Pitch", "Gap between bags", "Comment"]]
for pitch, rows, total, gap in BANK:
    BANKT.append([str(total), str(rows), "%d mm" % pitch, "%d mm" % gap,
                  "the agreed spacing, nothing changes" if pitch == 258 else
                  "works, but 84 placed by hand needs a careful eye"])
BANKT.append(["~90", "15", "%d mm" % BAGL, "touching",
              "<b>do not</b>: touching bags can leave the discharge nose in pairs"])
add(table(BANKT, [22 * mm, 22 * mm, 18 * mm, 26 * mm, W - 88 * mm]), Spacer(1, 2 * mm),
    cap("Lane 200 wide against a %d wide bag leaves %d mm each side. No hardware differs between these rows: "
        "it is only how the bags are laid down. Recommendation: keep the belts exactly as quoted and treat "
        "78 to 84 as the working range. Sealed bags tolerate touching far better than open ones would."
        % (BAGW, (LANE - BAGW) // 2)), Spacer(1, 4 * mm))

add(p("Clearances that were checked", E.ParagraphStyle("h3b", parent=H2, fontSize=10.5, spaceBefore=4)))
CLEAR = [
    ["What", "Number", "Verdict"],
    ["Accumulation belt length", "%d to %d = %d long" % (ACC_U0, ACC_U1, ACC_U1 - ACC_U0),
     "%d sealed bags queue at %d pitch" % (ACC_SLOTS, ACC_PITCH)],
    ["Belt nose over the bucket", "reaches %d; bucket outer %d, inner %d"
     % (ACC_U1, BKT_U0, BKT_U0 + BKT_WALL), "overhangs by 10, same as the frozen FR-900 nose"],
    ["Tongue underside vs bucket rim", "%d against %d" % (NOSE_Z0, BKT_RIM), "clears by 2, nothing stands over the bucket"],
    ["Cart against the real FR-900", "cart %d &times; %d, machine %d &times; %d"
     % (CART_U1 - CART_U0, CART_V1 - CART_V0, MACH_A, MACH_L), "fits with 270 across and 150 along to spare"],
    ["Walkway past the parked cart", "%d to %d = %d mm" % (CART_U1, BUF_A_U0, BUF_A_U0 - CART_U1),
     "one clear walkway, no dead slot"],
    ["Middle band depth", "ends at 6195, agreed design ended at 6405", "210 mm shallower"],
]
add(table(CLEAR, [46 * mm, 62 * mm, W - 108 * mm]), Spacer(1, 4 * mm))

add(p("The two faults found and fixed", E.ParagraphStyle("h3c", parent=H2, fontSize=10.5, spaceBefore=4)),
    box("1. The belt nose stopped short of the bucket", [
        "The first draft ended the belt at u 3560 with the bucket inner wall at 3586, so a bag had to fly a "
        "26 mm gap and would have caught its edge on the wall. The project rule from the agreed design is "
        "that the nose <i>overhangs</i> the bucket by 10 mm. Corrected: the belt now reaches 3590 and its "
        "last 36 mm is a thin tongue at 782 to 792 that passes over the rim at 780, with no leg under it."], RED),
    Spacer(1, 2 * mm),
    box("2. The sealer cart was too small for the FR-900", [
        "Drawn 600 &times; 800 against a machine that is about 850 long by 430 across, so it overhung by 50 mm. "
        "Corrected to 700 &times; 1000 and moved to the wall side, which also turned a useless 370 mm slot into "
        "a single 930 mm walkway."], RED),
    Spacer(1, 4 * mm))

add(img("TopRoom_SealFirst_Nose.png"), Spacer(1, 1.5 * mm),
    cap("The corrected nose. The thin tongue reaches over the bucket rim so the bag topples in with a 20 mm "
        "fall, exactly the arrangement already agreed for the FR-900 nose."))

add(PageBreak())

# ================================================================ 6. buy + open
add(p("What to buy that is not already on the list", H2))
BUY = [
    ["#", "Item", "Spec", "Est. EUR"],
    ["A1", "Accumulation belt", "~2720 &times; 250 band, belt top 800, flush frame (no side rails), "
     "tapered nose: last ~36 mm at 782 to 792 so it passes over the bucket rim. Same seller and same "
     "order as the other belts, add to the enquiry already drafted.", "400 to 700"],
    ["A2", "Photo-eye at the nose", "one more of the type already specified (PE series), sees the bag "
     "arrive at the nose so the belt only steps when the bucket is ready", "4 to 12"],
    ["A3", "Mobile sealer cart", "700 &times; 1000 worktop at 750, lockable castors, one lower shelf for the "
     "tote. A heavy workshop trolley is fine; it must not rock when the band grips the bag.", "120 to 250"],
    ["", "<b>Total added</b>", "", "<b>~520 to 960</b>"],
]
add(table(BUY, [10 * mm, 34 * mm, W - 74 * mm, 30 * mm]), Spacer(1, 3 * mm),
    cap("Against this, the sealer pan, the printed mouth guides, three photo-eyes, two pusher modules and "
        "the FR-900 side table all come off the list, so the net change is close to zero."))

add(Spacer(1, 4 * mm), p("Open items", H2))
OPEN = [
    ["Item", "Who decides", "When"],
    ["Belts indexing while he loads, or strictly load then START", "Lukas + software", "on the built line"],
    ["Batch size in the working range 78 to 84", "Lukas", "before the first run"],
    ["Exact cart height against his own working posture (750 drawn)", "the worker", "on the built line"],
    ["Rework route for a bag that fails the weight check once sealed", "Lukas", "before the first run"],
    ["Ceiling height, still not measured (tallest fixed part is the X rail at 1630)", "Saad", "next site visit"],
]
add(table(OPEN, [86 * mm, 40 * mm, W - 126 * mm]), Spacer(1, 4 * mm))

add(box("Correction: rework does not get worse", [
    "An earlier draft of this document said the price of sealing first is that a failed bag arrives at the "
    "reject cell already sealed. Checking the control document, that is <b>already true in the agreed "
    "design</b>: the reject pusher P2 and its tray were dropped on 2026-08-18, and a failed bag simply "
    "carries on through the sealer to the reject cell. So rework is cut open and refill either way, and "
    "seal-first costs nothing here. The one genuine software consequence is the state order, below."], GREEN))

add(Spacer(1, 3 * mm), box("The one software change", [
    "The pouch state machine in domain.py enforces PRINTED to WEIGHED_OK to SEALED to SORTED, and refuses "
    "to let a bag reach SEALED without a WEIGHED_OK. Seal-first swaps the middle two, so that order has to "
    "become PRINTED to SEALED to WEIGHED_OK to SORTED. It is a small edit in one file, but it must be made "
    "before the first run or every bag will be refused."], E.ORANGE))

add(Spacer(1, 5 * mm), img("TopRoom_SealFirst_Overview.png"), Spacer(1, 1.5 * mm),
    cap("The room with the change in place: sealer cart in the aisle, sealed bags banked on the buffer "
        "belts, and the check line, accumulation belt and gantry running on their own behind him."))

# ---------------------------------------------------------------- build
os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                        topMargin=14 * mm, bottomMargin=14 * mm,
                        title="CBDOO Top Room - the seal-first change, rev 1",
                        author="CBDOO")


def stamp(canvas, d):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.2)
    canvas.setFillColor(MUTED)
    canvas.drawString(15 * mm, 8 * mm, "CBDOO Top Room  |  seal-first change  |  rev 1, 2026-08-31")
    canvas.drawRightString(A4[0] - 15 * mm, 8 * mm, "page %d" % d.page)
    canvas.restoreState()


doc.build(S, onFirstPage=stamp, onLaterPages=stamp)

# ---------------------------------------------------------------- check: it really wrote a document
import fitz                                              # noqa: E402
d = fitz.open(OUT)
text = "".join(pg.get_text() for pg in d)
assert d.page_count >= 5, d.page_count
for must in ("seal-first", "accumulation belt", "overhangs", "78", "84"):
    assert must in text, must
assert "—" not in text, "em dash slipped into the document"
# layout check by geometry, not by eye: nothing may sit outside the printable area
PW, PH = A4
for i, pg in enumerate(d):
    assert pg.get_text().strip(), "page %d came out blank" % (i + 1)
    for blk in pg.get_text("blocks"):
        x0, y0, x1, y1 = blk[:4]
        assert x0 >= 14 * mm - 1 and x1 <= PW - 14 * mm + 1, ("text off the side, page %d" % (i + 1), blk[:4])
        assert y0 >= 10 * mm - 1 and y1 <= PH - 6 * mm + 1, ("text off the top/bottom, page %d" % (i + 1), blk[:4])
    for r in [pg.get_image_bbox(im) for im in pg.get_images(full=True)]:
        assert r.x0 >= 14 * mm - 1 and r.x1 <= PW - 14 * mm + 1, ("image off the side, page %d" % (i + 1), r)
        assert r.height > 40, ("image squashed flat, page %d" % (i + 1), r)
print("wrote %s, %d pages, %d images, layout inside the margins on every page"
      % (os.path.abspath(OUT), d.page_count, sum(len(pg.get_images()) for pg in d)))
d.close()
