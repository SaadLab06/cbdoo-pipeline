"""Top Room 3D (seal first) - the short Word doc, same shape as 'top room 3d.docx'.

Direct and simple: a picture, then one table per zone, one line per part.
No reasoning, no alternatives, no buy list. That material lives in
pdf/CBDOO_TopRoom_SealFirst_rev1.pdf if it is ever wanted.

Writes ../docs/Top Room 3D seal first.docx
Run:  python scripts/toproom_sealfirst_docx.py
"""
import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "Top Room 3D seal first.docx")
PNG = os.path.join(HERE, "..", "png")

doc = Document()
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(10.5)


def h(text, level=1):
    p = doc.add_heading(text, level=level)
    for r in p.runs:
        r.font.color.rgb = RGBColor(0x1F, 0x29, 0x33)
    return p


def para(text, size=10.5, italic=False, grey=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.italic = italic
    if grey:
        r.font.color.rgb = RGBColor(0x61, 0x6E, 0x7C)
    return p


def picture(name, caption, width=6.4):
    doc.add_picture(os.path.join(PNG, name), width=Inches(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    c = para(caption, size=9, italic=True, grey=True)
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER


def table(headers, rows, widths):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, txt in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        r = cell.paragraphs[0].add_run(txt)
        r.bold = True
        r.font.size = Pt(9.5)
    for row in rows:
        cells = t.add_row().cells
        for i, txt in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(txt)
            r.font.size = Pt(9.5)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return t


# ================================================================
h("Top Room 3D (seal first)", 0)

para("How to read positions: the room has a fixed origin at the corner where the LEFT wall meets the "
     "ENTRY wall (the wall with the door), on the floor. u runs across the room (0 at the left wall, 4200 "
     "at the right). v runs along the room (0 at the door wall, 8000 at the far wall). Z is height above "
     "the floor. So 'u 480-730, Z 740-840' means: 480 to 730 mm from the left wall, 740 to 840 mm above "
     "the floor.")

para("What is different from the last version: the worker SEALS FIRST. He seals at a mobile cart and lays "
     "the sealed bags on the buffer belts, then presses START and leaves. The line checks and sorts them "
     "afterwards. So the sealer is no longer inside the line: the sealer pan, the printed mouth guides, "
     "pushers P4 and P5 and the side table are all gone, and a new accumulation belt takes their place.")

h("The whole room in one picture", 1)
picture("TopRoom_SealFirst_FullRoom.png",
        "The full room, door at the bottom left through to the gantry at the far wall: expedition table in "
        "the near strip, sealing cart, the two buffer belts holding the batch, the check corner and the "
        "accumulation belt, then the 110 cells under the gantry rail.", 6.1)

h("Closer, from the door end", 1)
picture("TopRoom_SealFirst_Overview.png", "The worker seals at the cart on the left; the line behind him runs on its own.")

h("The floor plan, to scale", 1)
picture("TopRoom_SealFirst_Plan.png", "Room 4200 across by 8000 along. Door at the bottom, expedition table in the near strip.", 5.4)

# ---------------------------------------------------------------- sealing station
h("The sealing station", 1)
table(["part", "size / position", "details"], [
    ["Sealer cart",
     "700 x 1000 worktop at 750, parked at u 500-1200, v 2200-3200",
     "Workshop trolley on lockable castors carrying the owned FR-900 (about 850 long x 430 across). "
     "Tote of filled open bags on the shelf underneath. He rolls it along the belts as he fills them, so "
     "the position above is only where it parks. 930 mm of clear walkway is left to belt A."],
    ["FR-900",
     "head on the cart, band line at about 785-820",
     "Same owned band sealer, same plain 230 V wall plug, not wired into the controls. It is now hand-fed: "
     "he holds the bag mouth to the bands and the machine carries it through."],
    ["Reject cell",
     "one designated cell of the 110",
     "Unchanged, and rework does not get worse. A failed bag was already being sealed in the agreed "
     "design too, because the reject pusher and its tray were dropped on 2026-08-18 and fails simply "
     "carry on to the reject cell. Either way it is cut open and refilled."],
], [1.1, 1.9, 3.4])

# ---------------------------------------------------------------- belts
h("The three belts", 1)
table(["belt", "size / position", "details"], [
    ["Buffer belt A",
     "600 wide x 3450 long, at u 2130-2730, v 2000-5450, belt top at 900",
     "Unchanged belt. PVC on an aluminium frame, 40 mm side rails, two lane dividers making 3 lanes of "
     "200 mm; a 130 mm bag has 35 mm of air each side. Now holds SEALED bags: 3 x 13 = 39 at the agreed "
     "258 spacing, 3 x 14 = 42 if laid at 242. Discharge nose at v 5450."],
    ["Buffer belt B",
     "identical, at u 2760-3360",
     "Same belt, same lanes, same nose. Two belts, never a third. Together they are the batch bank: "
     "78 bags at the agreed spacing, up to 84 if laid tighter."],
    ["Main belt",
     "300 wide x 3200 long, at u 380-3580, v 5500-5800, belt top at 900",
     "Unchanged. Runs ACROSS the room, no side rails, indexes one row at a time and stops the bag at "
     "u 540-670 under the QR scanner."],
], [1.1, 1.9, 3.4])

# ---------------------------------------------------------------- check corner
h("The check corner", 1)
table(["part", "position (u / v / Z)", "what it is and does"], [
    ["QR scanner", "over u 605, v 5650, head at Z 1150-1250",
     "Unchanged. Reads the QR of the stopped bag so the PC knows the target weight."],
    ["P1 pusher", "body u 530-680, v 5040-5490, Z 890-940",
     "Unchanged. 300 mm rod actuator, pushes the bag over the far edge of the main belt onto slope 1."],
    ["Slope 1", "u 480-730, v 5800-5940, top from 900 down to 840",
     "Unchanged printed PETG ramp, 140 long, drops 60, onto the balance pan."],
    ["Balance", "u 480-730, v 5940-6190, pan top at 840",
     "Unchanged. 0.01 g precision balance on its own floor stand, RS232 to the PC. It weighs a SEALED bag "
     "now, which changes nothing about the reading."],
    ["P3 pusher", "body u 30-480, v 5990-6140, Z 845-880",
     "Unchanged. Second 300 mm actuator, pushes the weighed bag off the pan down slope 2."],
    ["Slope 2", "u 780-860, v 5940-6190, top from 840 down to 800",
     "Kept, retargeted: it used to land on the sealer pan, it now lands on the accumulation belt."],
], [1.1, 1.9, 3.4])

para("The double check is fully automatic and nobody is in the room for it. The scanner tells the PC which "
     "bag this is, the PC compares the balance reading against that bag's own target, and the verdict "
     "decides which cell the gantry uses: its own cell if it passes, the reject cell if it fails. The "
     "balance re-zeroes itself every time the pan goes empty. About 5.5 seconds per bag, so the check is "
     "never what holds the line up.", size=9.5, italic=True, grey=True)
doc.add_paragraph()

# ---------------------------------------------------------------- accumulation belt
h("The accumulation belt (new)", 1)
table(["part", "numbers", "details"], [
    ["Accumulation belt",
     "about 2720 long x 250 band, at u 870-3590, v 5940-6190, belt top at 800",
     "Takes the whole band where the sealer pan and the FR-900 conveyor used to stand. Flat flush frame, "
     "no side rails. Sealed bags land on it from slope 2 and ride short side forward, so it queues about "
     "18 of them at 150 mm spacing."],
    ["Photo-eye",
     "just before the nose, Z 780-840",
     "The belt only steps forward when the bucket is parked and empty. That is what stops bags piling up: "
     "they wait flat in a line instead of arriving on top of each other."],
    ["The nose",
     "last 36 mm is a thin tongue at Z 782-792",
     "The tongue reaches 10 mm OVER the bucket, passing 2 mm above the rim at 780, so the bag topples "
     "straight in with a 20 mm fall. Nothing stands under it: no leg, no frame. Same arrangement as the "
     "old FR-900 nose."],
], [1.1, 1.9, 3.4])

picture("TopRoom_SealFirst_Nose.png", "The nose reaching over the bucket, with the queue waiting behind the photo-eye.")

# ---------------------------------------------------------------- gantry
h("The gantry, the bucket and the 110 cells", 1)
table(["part", "numbers", "details"], [
    ["X rail", "u 85-3915 along v 7850-7930, underside 1550, top 1630",
     "Unchanged. Belt-driven rail on two 80 x 80 floor legs, 70 mm off the far wall."],
    ["Y arm", "50 wide, at Z 1450-1510, reaching from v 7930 to v 6230",
     "Unchanged cantilever, passes 40 mm under the rail. It no longer has to clear a sealer head, because "
     "the sealer left the line, so it has more room above than before, not less."],
    ["Y carriage + yoke", "carriage stroke 1500; yoke 700 down, 270 forward",
     "Unchanged. The park column moved across to u 3680 so the bucket sits at the accumulation belt nose "
     "instead of the old sealer nose."],
    ["Bucket", "200 x 260 PP box, floor at 660, rim at 780, parks at u 3580-3780, v 5935-6195",
     "Unchanged box, one bag per trip, servo tips it 110 degrees over the target cell. One movement rule: "
     "leave the park along v first, then travel across in u, or the bucket would run into the "
     "accumulation belt."],
    ["Cell table", "u 185-3815, v 6420-7670; board top 500, cell walls to 560",
     "Unchanged. 22 columns of 165 x 5 rows of 250 = 110 cells, each holding one flat 130 x 225 bag, "
     "as 110 lift-out trays in a low locating grid."],
], [1.1, 1.9, 3.4])

# ---------------------------------------------------------------- heights
h("Heights, so the bag always slides downhill", 1)
table(["face", "top (mm above the floor)", "fall to the next"], [
    ["Buffer belts and main belt", "900", "60, down slope 1"],
    ["Balance pan", "840", "40, down slope 2"],
    ["Accumulation belt", "800", "20, off the nose"],
    ["Bucket rim", "780", "the bag drops in"],
], [2.2, 2.0, 2.2])

para("Same chain as before. The only change is who owns the 800 line: it used to be the FR-900 conveyor, "
     "it is now the accumulation belt.", size=9.5, italic=True, grey=True)

picture("TopRoom_SealFirst_SealCart.png", "The sealing station: FR-900 on the cart, tote below, belts to his right.")

# ---------------------------------------------------------------- write + check
os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)

d = Document(OUT)
text = "\n".join(p.text for p in d.paragraphs)
text += "\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
assert len(d.tables) == 6, len(d.tables)
assert "—" not in text, "em dash slipped in"
for must in ("SEALS FIRST", "accumulation belt", "u 870-3590", "photo-eye", "110 cells"):
    assert must in text, must
assert len(d.inline_shapes) == 5, len(d.inline_shapes)
words = len(text.split())
assert words < 1400, ("too long, keep it direct", words)
print("wrote %s | %d tables, %d images, %d words"
      % (os.path.abspath(OUT), len(d.tables), len(d.inline_shapes), words))
