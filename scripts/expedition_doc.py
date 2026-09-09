"""Expedition table, same shape as the Top Room 3D doc: pictures then position tables.

No title page, no paragraphs, no em dashes. Just where each part sits.

Writes ../docs/CBDOO_Expedition_Table.docx
Run:  python scripts/expedition_doc.py
"""
import os
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Inches, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
PNG = os.path.join(HERE, "..", "png")
OUT = os.path.join(HERE, "..", "docs", "CBDOO_Expedition_Table.docx")
BLACK = RGBColor(0, 0, 0)

d = Document()
for s in d.sections:
    s.left_margin = s.right_margin = Inches(0.7)
    s.top_margin = s.bottom_margin = Inches(0.6)
nrm = d.styles["Normal"]
nrm.font.name = "Arial"
nrm.font.size = Pt(10)
nrm.font.color.rgb = BLACK


def line(t, size=10, bold=False, after=4):
    p = d.add_paragraph()
    r = p.add_run(t)
    r.bold = bold
    r.font.size = Pt(size)
    r.font.color.rgb = BLACK
    p.space_after = Pt(after)
    return p


def img(name, cap, w=6.8):
    d.add_picture(os.path.join(PNG, name), width=Inches(w))
    d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = line(cap, 9, False, 10)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def table(rows, widths):
    t = d.add_table(rows=0, cols=len(rows[0]))
    t.style = "Table Grid"
    for i, row in enumerate(rows):
        cells = t.add_row().cells
        for c, (cell, val) in enumerate(zip(cells, row)):
            cell.width = Inches(widths[c])
            r = cell.paragraphs[0].add_run(str(val))
            r.bold = (i == 0)
            r.font.size = Pt(9)
            r.font.name = "Arial"
            r.font.color.rgb = BLACK
    line("", 8, False, 8)


line("How to read positions: the room has a fixed origin at the corner where the LEFT wall meets "
     "the ENTRY wall (the wall with the door), on the floor. u runs across the room (0 at the left "
     "wall, 4200 at the right). v runs along the room (0 at the door wall, 8000 at the far wall). "
     "Z is height above the floor. So 'u 1400-3700, Z 900' means: 1400 to 3700 mm from the left "
     "wall, 900 mm above the floor. All dimensions in millimetres.", 9, False, 10)

img("Full_3D_ZoneEinRoom.png", "Where it sits: the door end of the room, v 0 to 1900")
img("Expedition_3D_Hero.png", "The bench, seen from the door wall. Work runs right to left")

d.add_page_break()

line("The bench and the five stations", 12, True, 6)
table([
    ("part", "position (u / v / Z)", "what it is"),
    ("Bench", "u 1400-3700, v 0-700, worktop Z 900",
     "2300 x 700 packing bench, standing height. Lower shelf at Z 300."),
    ("1 scan bin", "u 3300-3700",
     "Bin lands here off the trolley. Scanner reads its QR, label printer fires."),
    ("2 mailer", "u 2900-3300",
     "Flat mailer pulled from the slot under the bench, opened, pouches tipped in."),
    ("3 photo", "u 2300-2900",
     "Parcel open on the mat, foot pedal pressed, photo filed against the order."),
    ("4 label + seal", "u 1700-2300",
     "Label peeled off the printer and applied, mailer strip sealed."),
    ("5 done", "u 1400-1700",
     "Parcel tossed into the carrier sack, 852 mm to the left. Empty bin stacked."),
], [1.3, 2.0, 3.5])

line("Equipment on and around the bench", 12, True, 6)
table([
    ("part", "position (u / v / Z)", "what it is"),
    ("Scanner", "u 3510, v 120, head at Z 1150",
     "Presentation scanner on a gooseneck. Hands free, no trigger. USB keyboard wedge."),
    ("Mailer slot", "u 2900-3280, v 100-590, Z 300-400",
     "Stack of flat mailers on the bench lower shelf, lip at the front."),
    ("Photo mat", "u 2320-2880, v 150-500, on the worktop",
     "560 x 350 dark mat with white framing corners."),
    ("Camera boom post", "u 2580-2620, v 50-90, Z 900-1610",
     "40 x 40 post standing on the bench. Nothing drilled into the wall."),
    ("Camera", "u 2600, v 320, lens at Z 1550",
     "1080p webcam pointing straight down. 650 above the worktop."),
    ("LED bar", "u 2320-2880, v 300-360, Z 1490",
     "600 mm bar on the same boom, 5000 K, diffused."),
    ("Label printer", "u 1750-2070, v 60-280, on the worktop",
     "4 x 6 inch thermal label printer, label exits toward the operator."),
    ("Tablet", "u 3060, v 140, screen at Z 1340",
     "Runs the shipping screen. Tilted toward the operator."),
    ("Extras shelf", "u 2900-3700, v 40-340, underside Z 1500",
     "Open bins of leaflets, samples, stickers. On two posts off the bench."),
    ("Foot pedal", "on the floor at u 2600, v 1150",
     "HID keyboard pedal mapped to F13. Takes the photo."),
], [1.5, 2.2, 3.1])

d.add_page_break()

img("Expedition_3D_Photo.png", "The photo station: mat, camera at Z 1550, LED bar on the same boom")

line("Bins in, parcels out", 12, True, 6)
table([
    ("part", "position (u / v / Z)", "what it is"),
    ("Trolley", "u 3100-3700, v 1000-1900, top shelf Z 900",
     "600 x 900, three shelves, castors. 18 bins in, empties out. Top shelf at bench "
     "height so bins slide across and are never lifted."),
    ("Carrier sack", "u 1450-2050, v 900-1500, rim at Z 700",
     "600 x 600 frame on castors. Rolls out the door when full."),
    ("Operator", "stands at u 2430, v 1180",
     "One spot. Trolley at the right elbow, sack at the left."),
    ("Door aisle", "u 300-1300, v 0-1900",
     "1000 mm clear from the door to the line. Nothing of the station enters it."),
    ("Door", "u 300-900 on the entry wall", "600 mm wide. Bench stops 500 clear of it."),
    ("WC notch", "u 3750-4200, v 0-2200", "Out of the room. Trolley clears it by 50 mm."),
], [1.5, 2.2, 3.1])

img("Expedition_3D_Plan.png", "Plan view of the station, to scale", w=4.6)

d.add_page_break()

line("Time per parcel", 12, True, 6)
table([
    ("step", "seconds"),
    ("bin off the trolley onto the scan spot", "3.0"),
    ("present the bin QR, label prints from cache", "1.0"),
    ("pull a flat mailer, pop it open", "4.0"),
    ("tip the pouches into the mailer", "3.0"),
    ("extras: reach the shelf and scan (40 percent of orders)", "2.4"),
    ("pedal, photo taken", "2.0"),
    ("peel the label, apply it", "6.0"),
    ("seal the mailer strip", "4.0"),
    ("toss into the carrier sack", "2.0"),
    ("empty bin onto the stack", "2.0"),
    ("per parcel at the bench", "29.4"),
    ("trolley fetch, 150 s shared over 18 bins", "8.3"),
    ("PER PARCEL, ALL IN", "37.7"),
], [5.4, 1.4])

line("Numbers that follow from that", 12, True, 6)
table([
    ("", ""),
    ("pouches per order", "2.3"),
    ("orders in a 78 bag batch", "34"),
    ("packing time per batch", "21 min"),
    ("batch run time", "30 min"),
    ("orders in a full day", "130"),
    ("packing time per day", "82 min, one person"),
], [3.4, 3.4])

line("What to buy", 12, True, 6)
table([
    ("item", "note"),
    ("Packing bench 2300 x 700, worktop 900", "Any steel workbench. Height matters more than brand."),
    ("Shelf 800 x 300 plus two 40 x 40 posts", "Stands on the bench, not on the wall."),
    ("Presentation 2D scanner, USB keyboard wedge", "Must be keyboard wedge, not serial. Hands free mode."),
    ("4 x 6 inch thermal label printer, native ZPL", "ZPL native so the PC prints raw over TCP, no driver."),
    ("1080p UVC webcam, fixed focus", "Autofocus hunts on a flat mat and costs a second per shot."),
    ("Camera and LED boom arm", "Clamps to the bench back edge, reach to u 2600."),
    ("LED bar 600 mm, 5000 K, diffused", "On the same boom."),
    ("Foot pedal, HID, mapped to F13", "PCsensor type. This is what the code expects."),
    ("Tablet plus arm", "Runs the shipping screen in kiosk mode."),
    ("Trolley 600 x 900, three shelves, castors", "Top shelf set to 900 so bins slide, never lift."),
    ("Carrier sack frame on castors", "So the full sack rolls out instead of being carried."),
    ("Mailer dispenser slot", "A shelf and a lip under the bench. Shop built."),
], [2.7, 4.1])

line("Still to confirm", 12, True, 6)
table([
    ("item", "who"),
    ("Carrier label format, ZPL or PDF", "Lukas"),
    ("Paper delivery note in the parcel, yes or no", "Lukas"),
    ("Where the parcel photos are stored", "Lukas"),
    ("A 600 x 900 trolley clears the 600 mm door and the staircase", "Saad, on site"),
    ("The WC notch is really 450 x 2200", "Saad, on site"),
], [4.8, 2.0])

line("Model: 3d/explainers/expedition_showcase.scad, render commands in its header. "
     "Plan: scripts/expedition_layout.py. Access route to the bins: docs/CBDOO_Access_Fix.docx.",
     8, False, 0)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
d.save(OUT)
print("wrote", os.path.abspath(OUT))
