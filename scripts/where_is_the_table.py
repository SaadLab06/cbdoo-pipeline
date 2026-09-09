"""One top view: where the expedition table goes. Nothing else.

Writes ../svg/Where_Is_The_Table.svg and ../png/Where_Is_The_Table.png
Run:  python scripts/where_is_the_table.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.join(HERE, "..", "svg", "Where_Is_The_Table.svg")
PNG = os.path.join(HERE, "..", "png", "Where_Is_The_Table.png")

# room frame: u across 0..4200, v along 0..8000 (door wall at v=0)
ROOM_W, ROOM_L = 4200, 8000
DOOR = (300, 900)
NOTCH = (3750, 0, 4200, 2200)
BELT_A = (1900, 2000, 2500, 5450)       # buffer belts
BELT_B = (2530, 2000, 3130, 5450)
MAIN = (380, 5500, 3580, 5800)
SEAL = (480, 5840, 1910, 6405)          # balance + slopes + pan + FR-900, as one block
BINS = (185, 6420, 3815, 7670)          # the 110 cells, 22 x 5
RAIL = (85, 7850, 3915, 7930)
TABLE = (1400, 0, 3700, 700)            # THE EXPEDITION TABLE
SACK = (1450, 900, 2050, 1500)
TROLLEY = (3100, 1000, 3700, 1900)

W, H = 780, 1260
LM, TM, S = 120, 80, 0.132
X = lambda u: LM + u * S            # noqa: E731
Y = lambda v: TM + v * S            # noqa: E731
o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
     % (W, H, W, H), '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H)]


def box(r, fill="#ffffff", stroke="#000000", sw=1.4, dash=None):
    da = ' stroke-dasharray="%s"' % dash if dash else ""
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="%s" '
             'stroke-width="%s"%s/>'
             % (X(r[0]), Y(r[1]), (r[2] - r[0]) * S, (r[3] - r[1]) * S, fill, stroke, sw, da))


def lab(r, t, size=13, bold=True, dy=0, col="#000000"):
    o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="%d" fill="%s" '
             'text-anchor="middle"%s>%s</text>'
             % ((X(r[0]) + X(r[2])) / 2, (Y(r[1]) + Y(r[3])) / 2 + 5 + dy, size, col,
                ' font-weight="700"' if bold else "", t))


def txt(x, y, t, size=12, bold=False, anchor="start", col="#000000"):
    o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="%d" fill="%s" '
             'text-anchor="%s"%s>%s</text>' % (x, y, size, col, anchor,
                                               ' font-weight="700"' if bold else "", t))


# room
box((0, 0, ROOM_W, ROOM_L), "#ffffff", "#000000", 2.6)
box(NOTCH, "#e6e6e6", "#000000", 1.4)
lab(NOTCH, "WC", 11)

# the line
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
lab(BINS, "110 BINS", 17, dy=-8)
lab(BINS, "22 across x 5 deep", 11, bold=False, dy=12)
box(RAIL, "#d9d9d9"); lab(RAIL, "GANTRY RAIL", 10)

# the expedition table
box(TABLE, "#ffffff", "#000000", 3.4)
lab(TABLE, "EXPEDITION", 15, dy=-8)
lab(TABLE, "TABLE", 15, dy=9)
box(SACK, "#ffffff", "#000000", 1.4, "5 3"); lab(SACK, "sack", 10, bold=False)
box(TROLLEY, "#ffffff", "#000000", 1.4, "5 3"); lab(TROLLEY, "trolley", 10, bold=False)

# door
o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#ffffff" stroke-width="6"/>'
         % (X(DOOR[0]), Y(0), X(DOOR[1]), Y(0)))
o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000000" stroke-width="2.4"/>'
         % (X(DOOR[0]), Y(0), X(DOOR[1]), Y(0)))
txt(X(600), Y(0) - 12, "DOOR", 12, True, "middle")

# the walk from the bins to the table
ax0, ay0 = X(3900), Y(7000)
ax1, ay1 = X(3900), Y(1400)
o.append('<defs><marker id="a" markerWidth="10" markerHeight="10" refX="9" refY="3" '
         'orient="auto"><path d="M0,0 L10,3 L0,6 z" fill="#000000"/></marker></defs>')
o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000000" stroke-width="2" '
         'stroke-dasharray="7 5" marker-end="url(#a)"/>' % (ax0, ay0, ax1, ay1))
txt(ax0 + 14, (ay0 + ay1) / 2, "worker carries", 12, True)
txt(ax0 + 14, (ay0 + ay1) / 2 + 16, "the bins, 4.5 m", 12, True)

# dimensions
txt(X(ROOM_W / 2), Y(ROOM_L) + 34, "4200 wide", 13, True, "middle")
o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="13" font-weight="700" '
         'transform="rotate(-90 %.1f %.1f)" text-anchor="middle">8000 long</text>'
         % (LM - 46, Y(ROOM_L / 2), LM - 46, Y(ROOM_L / 2)))
txt(X(TABLE[0]), Y(TABLE[3]) + 22, "2300 x 700, top at 900 high", 11)

txt(LM, 40, "WHERE THE EXPEDITION TABLE GOES", 17, True)
txt(LM, 58, "top view of the room, to scale", 11)

o.append('</svg>')
svg = "\n".join(o)
os.makedirs(os.path.dirname(SVG), exist_ok=True)
open(SVG, "w", encoding="utf-8").write(svg)

# checks: nothing overlaps the table, nothing off canvas
for n, r in (("belts", BELT_A), ("main", MAIN), ("seal", SEAL), ("bins", BINS)):
    assert not (TABLE[0] < r[2] and r[0] < TABLE[2] and TABLE[1] < r[3] and r[1] < TABLE[3]), n
assert TABLE[2] <= NOTCH[0] and TABLE[0] > DOOR[1]
assert X(ROOM_W) < W and Y(ROOM_L) < H
print("table u %d-%d v %d-%d | bins %d cells | gap table->bins %d mm"
      % (TABLE[0], TABLE[2], TABLE[1], TABLE[3], 22 * 5, BINS[1] - TABLE[3]))

import fitz  # noqa: E402
doc = fitz.open(SVG)
pix = doc[0].get_pixmap(matrix=fitz.Matrix(2.4, 2.4), alpha=False)
os.makedirs(os.path.dirname(PNG), exist_ok=True)
pix.save(PNG)
doc.close()
print("wrote %s %dx%d" % (os.path.abspath(PNG), pix.width, pix.height))
