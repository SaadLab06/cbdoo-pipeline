"""Top room access problem + fix. Bullets, black and white, images. Nothing else.

Writes ../docs/CBDOO_Access_Fix.docx
Run:  python scripts/access_fix_doc.py   (render png/Access_3D_*.png first)
"""
import os
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Inches, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
PNG = os.path.join(HERE, "..", "png")
OUT = os.path.join(HERE, "..", "docs", "CBDOO_Access_Fix.docx")

d = Document()
for s in d.sections:
    s.left_margin = s.right_margin = Inches(0.8)
    s.top_margin = s.bottom_margin = Inches(0.7)
n = d.styles["Normal"]
n.font.name = "Arial"
n.font.size = Pt(10.5)
n.font.color.rgb = RGBColor(0, 0, 0)


def H(t, size=15):
    p = d.add_paragraph()
    r = p.add_run(t)
    r.bold = True
    r.font.size = Pt(size)
    r.font.color.rgb = RGBColor(0, 0, 0)
    p.space_before, p.space_after = Pt(12), Pt(4)
    return p


def B(t, bold=False):
    p = d.add_paragraph(style="List Bullet")
    r = p.add_run(t)
    r.bold = bold
    r.font.color.rgb = RGBColor(0, 0, 0)
    p.space_after = Pt(2)
    return p


def IMG(name, cap, w=6.6):
    d.add_picture(os.path.join(PNG, name), width=Inches(w))
    d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = d.add_paragraph()
    r = p.add_run(cap)
    r.font.size = Pt(8.5)
    r.font.color.rgb = RGBColor(0, 0, 0)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.space_after = Pt(10)


def TBL(rows, widths):
    t = d.add_table(rows=0, cols=len(rows[0]))
    t.style = "Table Grid"
    for i, row in enumerate(rows):
        cells = t.add_row().cells
        for c, (cell, val) in enumerate(zip(cells, row)):
            cell.width = Inches(widths[c])
            par = cell.paragraphs[0]
            r = par.add_run(str(val))
            r.bold = (i == 0)
            r.font.size = Pt(9.5)
            r.font.name = "Arial"
            r.font.color.rgb = RGBColor(0, 0, 0)
    d.add_paragraph().space_after = Pt(6)


# ----------------------------------------------------------------- title
p = d.add_paragraph()
r = p.add_run("TOP ROOM — ACCESS PROBLEM AND FIX")
r.bold = True
r.font.size = Pt(19)
r.font.color.rgb = RGBColor(0, 0, 0)
p = d.add_paragraph()
r = p.add_run("2026-08-28. Positions: u = across the room (0 left wall, 4200 right). "
              "v = along the room (0 door wall, 8000 far wall). Z = height. Millimetres.")
r.font.size = Pt(9)
r.font.color.rgb = RGBColor(0, 0, 0)

# ----------------------------------------------------------------- problem
H("1. THE PROBLEM")
B("Tested the frozen layout by walking a 550 mm-wide person in from the door and "
  "flood-filling every floor tile they can stand on.", bold=True)
B("Walkable floor stops at v 5212 of 8000. The far half of the room is sealed off.")
B("0 of the 110 cells can be reached by hand.", bold=True)
B("Not a body-width problem: sidling at 450 mm reaches v 5262. Same result.")
B("Consequences as frozen: no one can clear a jam at the sealer, wipe the balance, "
  "run the weekly check-object test, wipe the photo-eye lenses, or take a single bag "
  "off the cell table.")
B("The daily and weekly maintenance already written into the handbook is physically "
  "impossible to perform.")

H("2. WHAT SEALS IT — TWO PINCH POINTS", 13)
TBL([("where", "gap now", "a person needs", "blocks"),
     ("WC notch vs buffer belt B, v 2000-2200", "390 mm", "550 mm", "the right-hand route"),
     ("Main belt u 380-3580, left side", "400 mm", "550 mm", "the left-hand route"),
     ("Main belt u 380-3580, right side", "620 mm", "550 mm", "passable, but unreachable")],
    [2.6, 1.0, 1.2, 1.8])
B("The right side of the main belt is wide enough. You just cannot get to it, because "
  "the WC pinch stops you 3.5 m earlier.")

d.add_page_break()

# ----------------------------------------------------------------- fix
H("3. THE FIX — TWO CHANGES")
H("Change 1 — both buffer belts move 230 mm toward the left wall", 12)
B("WC pinch goes 390 -> 620 mm. The far half opens.", bold=True)
B("No capacity lost. Still 3 lanes x 13 rows x 2 belts = 78 bags per batch.")
B("Buffer noses still land on the main belt (belts u 1900-3130, main belt u 380-3580).")
B("Worker aisle drops from 1700 to 1470 mm. Still fine.")
B("Belt A new position u 1900-2500. Belt B new position u 2530-3130.")

H("Change 2 — cell table goes from 22 x 5 to 20 x 2", 12)
B("110 cells becomes 40. Table 3630 x 1250 becomes 3300 x 500.", bold=True)
B("New table position: u 185-3485, v 6420-6920. Column pitch 165 and row pitch 250 "
  "unchanged, so the gantry cell map is a subset of the current one.")
B("Buys a 715 mm corridor up the right-hand side of the table.")
B("Buys a 930 mm access strip behind the table, between it and the X rail.")
B("Table is worked from BOTH sides. Worst cell is a 400 mm lean — half the 800 mm budget.")
B("All 40 cells pickable by hand.", bold=True)

H("4. WHY 20 COLUMNS AND NOT 21", 13)
TBL([("table", "cells", "right corridor", "cells pickable by hand"),
     ("22 x 5  (frozen)", "110", "385 mm", "23"),
     ("22 x 3", "66", "385 mm", "23"),
     ("21 x 2", "42", "550 mm", "21"),
     ("20 x 2   RECOMMENDED", "40", "715 mm", "40 — all of them"),
     ("20 x 3", "60", "715 mm", "50")],
    [2.0, 0.9, 1.4, 2.3])
B("At 21 columns the corridor drops to 550 mm, the back strip becomes unreachable, "
  "and pickable cells collapse from 40 to 21.")
B("20 columns is the edge of what works, not a preference.", bold=True)
B("Even with the room opened, the frozen 22 x 5 table gives only 23 pickable cells of "
  "110. The deep rows cannot be reached whatever is built on them.")

d.add_page_break()

# ----------------------------------------------------------------- pictures
H("5. THE ROOM AFTER THE FIX")
IMG("Access_3D_Overview.png",
    "Green floor = where a person can actually walk. Yellow = the two pinch points. "
    "Three figures: picking from the front of the table, picking from the back, packing at the door bench.")
IMG("Access_3D_FarEnd.png",
    "The far end. Cell table 20 x 2, the 715 mm corridor up its right side, the 930 mm "
    "strip behind it, and the X rail on the far wall.")

d.add_page_break()
IMG("Access_3D_Plan.png",
    "Plan view. Door wall at the bottom. The green route runs from the door bench, "
    "through the WC pinch, up the right of the buffer belts, past the main belt, "
    "and round the cell table.", w=3.9)

# ----------------------------------------------------------------- cost
H("6. WHAT 40 CELLS COSTS")
B("34 orders per 78-bag batch (78 bags / 2.3 pouches per order).")
B("40 cells means flush every batch instead of every third batch.")
B("Packing a batch is 21 min against a 30 min batch run. It fits.")
B("Software constraint: all pouches of one order must be composed into the SAME batch, "
  "or an order straddles a flush.", bold=True)
B("Alternative: 20 x 3 = 60 cells, 50 pickable. The 10 unreachable ones are front-row "
  "cells behind the FR-900 — usable by the gantry, never by hand. More capacity, but "
  "10 traps in the table.")

H("7. THE EXPEDITION TABLE", 13)
B("Stays at the door. It is still the only floor big enough (3750 x 1900).")
B("Bench 2300 x 700, worktop 900. Five stations right to left: scan, mailer, photo, "
  "label + seal, done.")
B("Trolley of bins at the right elbow, carrier sack on castors at the left.")
B("29.4 s per parcel at the bench, 37.7 s all in. 34 orders = 21 min.")
B("It could never be moved next to the bins: from v 5500 to the far wall the widest "
  "clear floor is 620 mm. There is no room for a bench up there.")
B("The change above does not move the bench. It makes the walk to it exist at all.", bold=True)

H("8. DECISIONS NEEDED", 13)
B("Lukas: accept the cell table dropping from 110 to 40 cells (or 60 with 10 unreachable)?")
B("Lukas: accept the buffer belts moving 230 mm left?")
B("Lukas: carrier label format, ZPL or PDF?")
B("Lukas: paper delivery note in the parcel, yes or no?")
B("Saad on site: confirm the WC notch is really ~450 x 2200. Every number above depends on it.")
B("Saad on site: confirm the door is at u 300-900, and measure the staircase.")

p = d.add_paragraph()
r = p.add_run("Model: 3d/explainers/toproom_access_rev.scad (asserts every gap above; "
              "it will not render if a number stops being true) -> png/Access_3D_*.png. "
              "Frozen layout untouched in toproom_showcase.scad.")
r.font.size = Pt(8)
r.font.color.rgb = RGBColor(0, 0, 0)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
d.save(OUT)
print("wrote", os.path.abspath(OUT))
