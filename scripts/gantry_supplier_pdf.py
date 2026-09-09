"""One PDF to send the gantry supplier: 5 views from the model + the numbers. No prose.

Writes ../pdf/CBDOO_Gantry_For_Supplier.pdf
Run:  python scripts/gantry_supplier_pdf.py   (render png/Gantry_3D_*.png first)
"""
import os
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

HERE = os.path.dirname(os.path.abspath(__file__))
PNG = os.path.join(HERE, "..", "png")
OUT = os.path.join(HERE, "..", "pdf", "CBDOO_Gantry_For_Supplier.pdf")

PW, PH = landscape(A4)
M = 14 * mm

SPEC = [
    ("X axis", "3600 mm stroke, belt drive, horizontal"),
    ("X rail", "on two floor legs, underside 1550 mm, top 1630 mm"),
    ("Y axis", "1800 mm stroke, belt drive, horizontal, on the X carriage"),
    ("Y axis", "CANTILEVERED. Fixed at the rail end only. Far end FREE."),
    ("Y beam height", "1450 to 1510 mm above the floor"),
    ("Tool", "3 kg, hangs 670 mm below the beam and 270 mm forward"),
    ("Tool lowest point", "780 mm above the floor"),
    ("Must clear", "an existing machine 1350 mm tall, along the whole travel"),
    ("Speed", "one full X + Y move in about 10 seconds"),
    ("Precision", "+/- 2 mm. This is not a machining application."),
    ("Motors", "NEMA 23 or 34. We use our own controller, no software needed."),
]
QUESTIONS = [
    "Can your Y axis run cantilevered at 1800 mm stroke, supported at one end only?",
    "How much does the free end sag with 3 kg at the tip?",
    "Rated payload of the Y carriage at 1800 mm stroke, cantilevered?",
    "Do you supply the mounting plate between the Y body and the X carriage?",
    "What is the longest X axis you can ship in one piece?",
    "Price DDP France, motors and drivers included, and lead time.",
]
VIEWS = [
    ("Gantry_3D_Side.png", "SIDE VIEW - the important one",
     "The beam is fixed to the rail carriage at the left and FREE at the right. "
     "Nothing holds the far end."),
    ("Gantry_3D_Iso.png", "ISOMETRIC", "The whole machine. Table underneath is ours, not yours."),
    ("Gantry_3D_Front.png", "FRONT VIEW", "X rail 3600 stroke on its two legs. Y beam seen end on."),
    ("Gantry_3D_Top.png", "TOP VIEW", "Y beam reaching forward from the rail across the table."),
    ("Gantry_3D_Close.png", "CLOSE UP", "The 3 kg tool on its bracket: 670 mm down, 270 mm forward."),
]

c = canvas.Canvas(OUT, pagesize=(PW, PH))


def head(t):
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(M, PH - M - 4, t)


def foot(n):
    c.setFont("Helvetica", 8)
    c.setFillColorRGB(0.35, 0.35, 0.35)
    c.drawString(M, 8 * mm, "CBDOO - XY belt gantry - all dimensions in mm")
    c.drawRightString(PW - M, 8 * mm, "page %d" % n)
    c.setFillColorRGB(0, 0, 0)


# ---------------------------------------------------------------- page 1: the numbers
head("XY BELT GANTRY - WHAT WE NEED")
y = PH - M - 26
c.setFont("Helvetica-Bold", 10.5)
c.drawString(M, y, "SPECIFICATION")
y -= 15
for k, v in SPEC:
    c.setFont("Helvetica-Bold", 10)
    c.drawString(M + 4, y, k)
    c.setFont("Helvetica", 10)
    c.drawString(M + 90, y, v)
    y -= 14
y -= 8
c.setFont("Helvetica-Bold", 10.5)
c.drawString(M, y, "QUESTIONS")
y -= 15
for i, q in enumerate(QUESTIONS, 1):
    c.setFont("Helvetica", 10)
    c.drawString(M + 4, y, "%d.  %s" % (i, q))
    y -= 14
foot(1)
c.showPage()

# ---------------------------------------------------------------- one page per view
for i, (fn, title, cap) in enumerate(VIEWS, 2):
    p = os.path.join(PNG, fn)
    assert os.path.exists(p), p
    head(title)
    c.setFont("Helvetica", 10)
    c.drawString(M, PH - M - 20, cap)
    iw, ih = 1600, 1100
    aw, ah = PW - 2 * M, PH - 2 * M - 40
    s = min(aw / iw, ah / ih)
    c.drawImage(p, (PW - iw * s) / 2, M + 8 * mm, iw * s, ih * s)
    foot(i)
    c.showPage()

c.save()
print("wrote %s, %d pages" % (os.path.abspath(OUT), 1 + len(VIEWS)))
