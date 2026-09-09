"""Same top view as Where_Is_The_Table, but showing the only alternative spot.

Writes ../svg/Table_Position_Options.svg and ../png/Table_Position_Options.png
Run:  python scripts/table_position_options.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.join(HERE, "..", "svg", "Table_Position_Options.svg")
PNG = os.path.join(HERE, "..", "png", "Table_Position_Options.png")

ROOM_W, ROOM_L = 4200, 8000
DOOR = (300, 900)
NOTCH = (3750, 0, 4200, 2200)
BELT_A = (2130, 2000, 2730, 5450)
BELT_B = (2760, 2000, 3360, 5450)
MAIN = (380, 5500, 3580, 5800)
SEAL = (480, 5840, 1910, 6405)
BINS = (185, 6420, 3815, 7670)
RAIL = (85, 7850, 3915, 7930)

NOW = (1400, 0, 3700, 700)          # where it is
ALT = (900, 1200, 3200, 1900)       # best position that keeps the whole 1700 aisle
LEFT = (0, 2700, 700, 5000)         # left wall, facing the belts. 2300 x 700
PCDESK = (30, 3050, 430, 3550)      # has to move
CABINET = (0, 3700, 120, 4300)      # has to move

W, H = 800, 1290
LM, TM, S = 130, 92, 0.132
X = lambda u: LM + u * S            # noqa: E731
Y = lambda v: TM + v * S            # noqa: E731
o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
     % (W, H, W, H), '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H)]


def box(r, fill="#ffffff", sw=1.4, dash=None):
    da = ' stroke-dasharray="%s"' % dash if dash else ""
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="#000000" '
             'stroke-width="%s"%s/>'
             % (X(r[0]), Y(r[1]), (r[2] - r[0]) * S, (r[3] - r[1]) * S, fill, sw, da))


def lab(r, t, size=13, bold=True, dy=0):
    o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="%d" fill="#000000" '
             'text-anchor="middle"%s>%s</text>'
             % ((X(r[0]) + X(r[2])) / 2, (Y(r[1]) + Y(r[3])) / 2 + 5 + dy, size,
                ' font-weight="700"' if bold else "", t))


def txt(x, y, t, size=12, bold=False, anchor="start"):
    o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="%d" fill="#000000" '
             'text-anchor="%s"%s>%s</text>'
             % (x, y, size, anchor, ' font-weight="700"' if bold else "", t))


box((0, 0, ROOM_W, ROOM_L), "#ffffff", 2.6)
box(NOTCH, "#e6e6e6"); lab(NOTCH, "WC", 11)
box(BELT_A, "#f2f2f2"); box(BELT_B, "#f2f2f2")
lab((BELT_A[0], 3400, BELT_B[2], 3700), "BELTS", 14)
box(MAIN, "#d9d9d9"); lab(MAIN, "MAIN BELT", 12)
box(SEAL, "#d9d9d9"); lab(SEAL, "SEALER + SCALE", 12)
box(BINS, "#f2f2f2")
for c in range(1, 22):
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#bbbbbb" stroke-width="0.6"/>'
             % (X(185 + c * 165), Y(BINS[1]), X(185 + c * 165), Y(BINS[3])))
for r in range(1, 5):
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#bbbbbb" stroke-width="0.6"/>'
             % (X(BINS[0]), Y(6420 + r * 250), X(BINS[2]), Y(6420 + r * 250)))
lab(BINS, "110 BINS", 17, dy=-6)
box(RAIL, "#d9d9d9"); lab(RAIL, "GANTRY RAIL", 10)

# things that have to move to free the left wall
box(PCDESK, "#ffffff", 1.0, "3 3"); box(CABINET, "#ffffff", 1.0, "3 3")
txt(X(PCDESK[2]) + 6, Y(3300), "PC desk + cabinet", 9)
txt(X(PCDESK[2]) + 6, Y(3300) + 12, "must move", 9, True)

box(ALT, "#ffffff", 1.4, "4 4")
lab(ALT, "option B  4520", 10, bold=False)

box(NOW, "#ffffff", 1.6, "4 4")
lab(NOW, "option A, now", 11, dy=-7)
lab(NOW, "5720 to the bins", 10, bold=False, dy=8)

box(LEFT, "#ffffff", 3.6)
o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="15" font-weight="700" '
         'fill="#000000" text-anchor="middle" transform="rotate(-90 %.1f %.1f)">OPTION C</text>'
         % (X(350) - 4, Y(3850), X(350) - 4, Y(3850)))
o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="11" '
         'fill="#000000" text-anchor="middle" transform="rotate(-90 %.1f %.1f)">1420 to the bins</text>'
         % (X(350) + 12, Y(3850), X(350) + 12, Y(3850)))

o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#ffffff" stroke-width="6"/>'
         % (X(DOOR[0]), Y(0), X(DOOR[1]), Y(0)))
o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000000" stroke-width="2.4"/>'
         % (X(DOOR[0]), Y(0), X(DOOR[1]), Y(0)))
txt(X(600), Y(0) - 12, "DOOR", 12, True, "middle")

o.append('<defs><marker id="a" markerWidth="10" markerHeight="10" refX="9" refY="3" '
         'orient="auto"><path d="M0,0 L10,3 L0,6 z" fill="#000000"/></marker></defs>')
for u, v0, v1, t in ((3960, 6300, 800, "A  5720"), (3830, 6300, 2000, "B  4520"),
                     (860, 6300, 5100, "C  1420")):
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000000" stroke-width="1.8" '
             'stroke-dasharray="6 4" marker-end="url(#a)"/>' % (X(u), Y(v0), X(u), Y(v1)))
    txt(X(u) + 8, Y((v0 + v1) / 2), t, 11, True)

txt(X(ROOM_W / 2), Y(ROOM_L) + 34, "4200 wide", 13, True, "middle")
o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="13" font-weight="700" '
         'transform="rotate(-90 %.1f %.1f)" text-anchor="middle">8000 long</text>'
         % (LM - 48, Y(ROOM_L / 2), LM - 48, Y(ROOM_L / 2)))

txt(LM, 34, "WHERE THE EXPEDITION TABLE SHOULD GO", 17, True)
txt(LM, 54, "C is the left wall, facing the belts. 1420 mm from the bins instead of 5720.", 11, True)
txt(LM, H - 62, "C gains: the bins walk drops from 5.7 m to 1.4 m. That is the trip you make", 11)
txt(LM, H - 46, "twice a batch with a trolley.  C costs: the PC desk and the control cabinet", 11)
txt(LM, H - 30, "move, and the full carrier sack rolls 3.5 m to the door once a batch.", 11)

o.append('</svg>')
svg = "\n".join(o)
os.makedirs(os.path.dirname(SVG), exist_ok=True)
open(SVG, "w", encoding="utf-8").write(svg)

for n, r in (("belts A", BELT_A), ("belts B", BELT_B), ("main", MAIN), ("seal", SEAL),
             ("bins", BINS), ("wc", NOTCH)):
    for m, t in (("A", NOW), ("B", ALT), ("C", LEFT)):
        assert not (t[0] < r[2] and r[0] < t[2] and t[1] < r[3] and r[1] < t[3]), (m, n)
assert BELT_A[0] - LEFT[2] >= 900, "option C leaves too little aisle"
assert BINS[1] - NOW[3] == 5720 and BINS[1] - ALT[3] == 4520 and BINS[1] - LEFT[3] == 1420
print("A %d | B %d | C %d mm to the bins.  C aisle left %d mm"
      % (BINS[1] - NOW[3], BINS[1] - ALT[3], BINS[1] - LEFT[3], BELT_A[0] - LEFT[2]))

import fitz  # noqa: E402
doc = fitz.open(SVG)
pix = doc[0].get_pixmap(matrix=fitz.Matrix(2.4, 2.4), alpha=False)
os.makedirs(os.path.dirname(PNG), exist_ok=True)
pix.save(PNG)
doc.close()
print("wrote %s %dx%d" % (os.path.abspath(PNG), pix.width, pix.height))
