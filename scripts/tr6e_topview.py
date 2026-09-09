"""TR-6E — TOP VIEW of the sealer + X-Y gantry + bin table (far end of the top room).
Same constants as tr6d_gantry_elevation.py / toproom_gantry_explainer.scad.
Writes ../svg|pdf|png/TR-6E_TopView.*   Run: python scripts/tr6e_topview.py
"""
import os
import fitz
from svglib import fonts
from svglib.svglib import svg2rlg
from reportlab.graphics import renderPDF
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = {k: os.path.join(HERE, "..", k) for k in ("svg", "pdf", "png")}

# ---- geometry (mm): X along the far wall (0 = left table edge), Y from the wall toward the room ----
COLS, ROWS, PX, PY = 22, 5, 165, 250
BIN_W, BIN_D = 150, 235
TABLE_W, TABLE_D, TABLE_Y0 = COLS * PX, ROWS * PY, 285          # 3630 × 1250
ROOM_W = 4000; X0 = (ROOM_W - TABLE_W) / 2                        # 185 each side
XRAIL_Y0, XRAIL_SEC = 20, 80
LEG_X = (-100, TABLE_W + 100)
ARM_W, ARM_END = 50, 1455
HANG_DY = 290
BUCKET_W, BUCKET_D = 200, 260
DROP_X, DROP_Y = TABLE_W / 2, TABLE_Y0 + TABLE_D + 110            # 1815, 1645
SEALER_Y0, CONV_W, SEALER_W, SEALER_L = DROP_Y - 90, 180, 430, 850
NOSE_X = DROP_X - 90                                              # belt end
HEAD_END = NOSE_X - 150                                           # sealing head stops 150 before the belt end
XFER_L, VMOUTH_L = 500, 450                                       # transfer belt M4 + V-mouth (TR-6B)
BAL_W = 400                                                       # balance / cross-belt block, indicated only
LEG_Y = (SEALER_Y0 + 260, SEALER_Y0 + SEALER_W - 40)
TIP_COL, TIP_ROW = 15, 3

assert TABLE_W + 2 * 100 <= ROOM_W
assert ARM_END + 100 <= SEALER_Y0
assert abs(SEALER_Y0 + CONV_W / 2 - DROP_Y) <= 10

# ---- drawing ----
S = 0.245
U0, V0 = -X0 - 60, -80
W_MM, H_MM = ROOM_W + 120 + 900, 2450
SW = int(W_MM * S) + 40; DH = int(H_MM * S)
LEG_H = 178
SH = DH + 100 + LEG_H + 20
INK, LEAD, RED, BLUE, TEAL, AMBER = "#3A3936", "#8A8983", "#993C1D", "#534AB7", "#0F6E56", "#8A6D1B"
o = []
def X(u): return 20 + (u - U0) * S
def Y(v): return 100 + (v - V0) * S
def rect(u0, v0, u1, v1, fill="#EFEDE6", stroke=INK, sw=1.0, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o.append(f'<rect x="{X(u0):.1f}" y="{Y(v0):.1f}" width="{(u1-u0)*S:.1f}" height="{(v1-v0)*S:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')
def line(u0, v0, u1, v1, stroke=INK, sw=1.0, dash=None, arrow=False):
    d = f' stroke-dasharray="{dash}"' if dash else ""; m = ' marker-end="url(#a)"' if arrow else ""
    o.append(f'<line x1="{X(u0):.1f}" y1="{Y(v0):.1f}" x2="{X(u1):.1f}" y2="{Y(v1):.1f}" stroke="{stroke}" stroke-width="{sw}"{d}{m}/>')
def text(u, v, t, size=10, anchor="start", bold=False, fill=INK, rot=0):
    b = ' font-weight="bold"' if bold else ""
    r = f' transform="rotate({rot} {X(u):.1f} {Y(v):.1f})"' if rot else ""
    o.append(f'<text x="{X(u):.1f}" y="{Y(v):.1f}" font-family="Arial" font-size="{size}" text-anchor="{anchor}" fill="{fill}"{b}{r}>{t}</text>')
def badge(u, v, n, col=RED):
    o.append(f'<circle cx="{X(u):.1f}" cy="{Y(v):.1f}" r="10" fill="{col}"/>')
    o.append(f'<text x="{X(u):.1f}" y="{Y(v) + 4:.1f}" font-family="Arial" font-size="12" font-weight="bold" text-anchor="middle" fill="#fff">{n}</text>')
def dim_h(v, u0, u1, label, above=True):
    line(u0, v - 20, u0, v + 20, INK, 0.7); line(u1, v - 20, u1, v + 20, INK, 0.7); line(u0, v, u1, v, INK, 0.7)
    text((u0 + u1) / 2, v - 12 if above else v + 32, label, 9.5, "middle", True)
def dim_v(u, v0, v1, label):
    line(u - 20, v0, u + 20, v0, INK, 0.7); line(u - 20, v1, u + 20, v1, INK, 0.7); line(u, v0, u, v1, INK, 0.7)
    text(u + 14, (v0 + v1) / 2 + 4, label, 9.5, "start", True)

# room: far wall (top) + two side walls
rect(-X0 - 60, -80, TABLE_W + X0 + 60, 0, "#D8D6CF", INK, 1)                    # far wall, 80 thick
rect(-X0 - 60, 0, -X0, 2000, "#D8D6CF", INK, 1); rect(TABLE_W + X0, 0, TABLE_W + X0 + 60, 2000, "#D8D6CF", INK, 1)
text(TABLE_W / 2, -30, "FAR WALL", 10, "middle", True, "#5F5E5A")

# X rail on the wall + 2 legs
for lx in LEG_X: rect(lx - 40, XRAIL_Y0 - 10, lx + 40, XRAIL_Y0 + XRAIL_SEC + 10, "#B8B6AE", INK, 0.8)
rect(LEG_X[0], XRAIL_Y0, LEG_X[1], XRAIL_Y0 + XRAIL_SEC, "#5F5E5A", INK)
rect(LEG_X[1] + 40, XRAIL_Y0 + 10, LEG_X[1] + 130, XRAIL_Y0 + 70, "#3A3936", INK, 0.8)     # X motor

# table + bins
rect(0, TABLE_Y0, TABLE_W, TABLE_Y0 + TABLE_D, "#E7E1D2", INK, 1.2)
for c in range(COLS):
    for r in range(ROWS):
        rect(c * PX + (PX - BIN_W) / 2, TABLE_Y0 + r * PY + (PY - BIN_D) / 2, c * PX + (PX + BIN_W) / 2, TABLE_Y0 + r * PY + (PY + BIN_D) / 2, "#E1F5EE", TEAL, 0.6)

# Y arm at park X, X carriage, bucket at park
rect(DROP_X - 90, XRAIL_Y0 - 15, DROP_X + 90, XRAIL_Y0 + XRAIL_SEC + 15, "#B8B6AE", INK, 0.8)     # X carriage
rect(DROP_X - ARM_W / 2, XRAIL_Y0, DROP_X + ARM_W / 2, ARM_END, "#3A3936", INK)                   # Y arm
rect(DROP_X - 45, DROP_Y - HANG_DY - 60, DROP_X + 45, DROP_Y - HANG_DY + 60, "#B8B6AE", INK, 0.8)  # Y carriage
rect(DROP_X - 25, DROP_Y - HANG_DY, DROP_X + 25, DROP_Y + 20, "#B8B6AE", INK, 0.8)                # L-hanger plate (under the belt)
rect(DROP_X - BUCKET_W / 2, DROP_Y - BUCKET_D / 2, DROP_X + BUCKET_W / 2, DROP_Y + BUCKET_D / 2, "#DEDCD5", INK, 1.6)   # bucket
o.append(f'<circle cx="{X(DROP_X):.1f}" cy="{Y(DROP_Y):.1f}" r="5" fill="{RED}"/>')

# ghost carriage at target bin
tc_x, tr_y = TIP_COL * PX + PX / 2, TABLE_Y0 + TIP_ROW * PY + PY / 2
rect(tc_x - ARM_W / 2, XRAIL_Y0, tc_x + ARM_W / 2, ARM_END, "#EEEDFE", BLUE, 1, "5 4")
rect(tc_x - BUCKET_W / 2, tr_y - BUCKET_D / 2, tc_x + BUCKET_W / 2, tr_y + BUCKET_D / 2, "#EEEDFE", BLUE, 1.4)
line(DROP_X, DROP_Y - BUCKET_D / 2 - 10, DROP_X, tr_y, BLUE, 1.6, "7 5", True); line(DROP_X, tr_y, tc_x - BUCKET_W / 2 - 10, tr_y, BLUE, 1.6, "7 5", True)

# sealer line: (balance) → transfer belt + V-mouth → FR-900 head + belt → belt end over the bucket
xs = NOSE_X - SEALER_L                                                     # sealer body start
rect(xs - XFER_L, SEALER_Y0, xs, SEALER_Y0 + 300, "#EFEDE6", LEAD, 1)                            # transfer belt M4
line(xs - XFER_L + 40, SEALER_Y0 + 20, xs - 60, SEALER_Y0 + 70, LEAD, 0.9); line(xs - XFER_L + 40, SEALER_Y0 + 280, xs - 60, SEALER_Y0 + 230, LEAD, 0.9)   # V-mouth rails
rect(xs - XFER_L - BAL_W - 40, SEALER_Y0, xs - XFER_L - 40, SEALER_Y0 + 400, "#F1EFE8", LEAD, 1, "4 3")   # balance / P2, indicated
rect(xs, SEALER_Y0, NOSE_X, SEALER_Y0 + CONV_W, "#B8B6AE", INK, 1.2)                             # FR-900 belt (green one in the photo)
rect(xs, SEALER_Y0 + CONV_W, HEAD_END, SEALER_Y0 + SEALER_W, "#DEDCD5", INK, 1)                  # sealing head
for lx in (xs, NOSE_X - 260):
    for ly in LEG_Y: rect(lx, ly, lx + 40, ly + 40, "#B8B6AE", LEAD, 0.8)                        # stand legs, none under the belt end
for i in range(3):                                                                              # bags on the belt, running →
    bx = xs + 120 + i * 230
    rect(bx, SEALER_Y0 + 25, bx + 18, SEALER_Y0 + 155, "#F2C94C", AMBER, 0.8)
line(xs - XFER_L - BAL_W + 60, SEALER_Y0 + 90, xs - XFER_L, SEALER_Y0 + 90, RED, 1.6, None, True)
line(xs + 40, SEALER_Y0 + 90, NOSE_X - 30, SEALER_Y0 + 90, RED, 1.6, None, True)

# badges
badge(xs - XFER_L - BAL_W / 2 - 40, SEALER_Y0 + 480, 1); badge(xs - XFER_L / 2, SEALER_Y0 + 380, 2); badge(xs + SEALER_L / 2 - 80, SEALER_Y0 + SEALER_W + 110, 3)
badge(DROP_X + 260, DROP_Y + 60, 4); badge(DROP_X - 200, ARM_END - 500, 5); badge(LEG_X[0] + 300, XRAIL_Y0 + 40, 6)
badge(tc_x + 260, tr_y, 7, BLUE); badge(-X0 + 300, TABLE_Y0 + TABLE_D / 2, 8, TEAL)

# dimensions
M = TABLE_W + X0 + 60                                                    # right margin, outside the side wall
dim_h(TABLE_Y0 - 120, 0, TABLE_W, "")
text(700, TABLE_Y0 - 132, "table 3630 = 22 × 165", 9.5, "middle", True)
dim_h(TABLE_Y0 - 120, LEG_X[0], -40, "")                                     # (rail dim below)
dim_v(M + 120, XRAIL_Y0, ARM_END, "arm reach 1455")
dim_v(M + 380, 0, TABLE_Y0, "285")
dim_v(M + 380, TABLE_Y0, TABLE_Y0 + TABLE_D, "1250 table")
dim_v(M + 380, TABLE_Y0 + TABLE_D, SEALER_Y0 + SEALER_W, "450 sealer")
dim_v(M + 660, 0, SEALER_Y0 + SEALER_W, "1985 wall → sealer")
dim_h(SEALER_Y0 + SEALER_W + 220, xs, NOSE_X, "FR-900 belt 850")
dim_h(2300, -X0, TABLE_W + X0, "room 4000 wide", True)
dim_h(2100, LEG_X[0], LEG_X[1], "X rail 3830 (stroke 3600)", True)
line(LEG_X[0], XRAIL_Y0 + 100, LEG_X[0], 2100, LEAD, 0.5, "3 3"); line(LEG_X[1], XRAIL_Y0 + 100, LEG_X[1], 2100, LEAD, 0.5, "3 3")

# legend
LY = DH + 110
o.append(f'<rect x="20" y="{LY}" width="{SW - 40}" height="{LEG_H}" fill="#FCFCFB" stroke="{LEAD}" stroke-width="0.8" rx="4"/>')
lines = [
    ("1", RED, "Balance + P2 (TR-6B, unchanged) pushes the passed bag onto the transfer belt."),
    ("2", RED, "Transfer belt + V-mouth rails: bag runs → into the FR-900, standing."),
    ("3", RED, "FR-900: sealing head + its own belt (the green belt in the photo). Belt runs → and simply ENDS."),
    ("4", RED, "Belt end sits 10 cm over the parked BUCKET (red dot). Bag runs off the end, drops 8 cm into the bucket."),
    ("5", RED, "Y ARM: hangs from the X carriage, reaches out over the table, stops 100 mm before the sealer belt. Bucket hangs under it."),
    ("6", RED, "X RAIL bolted to the far wall on two legs. The arm rides along it the length of the table."),
    ("7", BLUE, "Path to a bin (dashed): back toward the wall, along the rail, out to the row → dump → back to the red dot."),
    ("8", TEAL, "BIN TABLE 3.63 × 1.25 m at 550 mm: 110 top-open bins, 22 × 5. Bins never move."),
]
for i, (n, col, t) in enumerate(lines):
    yy = LY + 22 + i * 19
    o.append(f'<circle cx="40" cy="{yy - 4}" r="8" fill="{col}"/><text x="40" y="{yy - 1}" font-family="Arial" font-size="10" font-weight="bold" text-anchor="middle" fill="#fff">{n}</text>')
    o.append(f'<text x="56" y="{yy}" font-family="Arial" font-size="10.5" fill="{INK}">{t}</text>')

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{SW}" height="{SH}" viewBox="0 0 {SW} {SH}">'
       f'<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6 z" fill="{RED}"/></marker></defs>'
       f'<rect width="{SW}" height="{SH}" fill="#fff"/>'
       f'<text x="20" y="26" font-family="Arial" font-size="17" font-weight="bold" fill="{INK}">TR-6E — TOP VIEW: sealer + X-Y gantry + bin table, far end of the top room (mm)</text>'
       f'<text x="20" y="44" font-family="Arial" font-size="10.5" fill="#5F5E5A">Looking down. Far wall at the top. Bags travel left → right on the sealer, fall off its belt end into the bucket, the bucket goes to the bin.</text>'
       + "\n".join(o) + '</svg>')

for d in OUT.values(): os.makedirs(d, exist_ok=True)
svg_p = os.path.join(OUT["svg"], "TR-6E_TopView.svg"); open(svg_p, "w", encoding="utf-8").write(svg)
fonts.register_font("Arial", r"C:\Windows\Fonts\arial.ttf")
pdfmetrics.registerFont(TTFont("Arial-Bold", r"C:\Windows\Fonts\arialbd.ttf"))
pdf_p = os.path.join(OUT["pdf"], "TR-6E_TopView.pdf")
c = canvas.Canvas(pdf_p, pagesize=(A4[1], A4[0]))
d = svg2rlg(svg_p); sc = min((A4[1] - 40) / d.width, (A4[0] - 40) / d.height); d.scale(sc, sc)
renderPDF.draw(d, c, 20, A4[0] - 20 - d.height * sc); c.showPage(); c.save()
png_p = os.path.join(OUT["png"], "TR-6E_TopView.png")
fitz.open(pdf_p)[0].get_pixmap(matrix=fitz.Matrix(2.4, 2.4)).save(png_p)
print("wrote", png_p, SW, SH)
