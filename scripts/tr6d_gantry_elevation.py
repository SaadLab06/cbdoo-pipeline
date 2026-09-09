"""TR-6D — top-room bin TABLE + X-Y carriage: three clean panels.
  A  side view, bucket parked under the sealer nose (bag drops in)
  B  side view, carriage over a bin, bucket dumped
  C  plan view, whole far end of the room
HORIZONTAL top-open bins (route 3 of 2026-08-08, restored 2026-08-16).
Same constants as 3d/explainers/toproom_gantry_explainer.scad.
Writes ../svg|pdf|png/TR-6D_Gantry_Elevation.*   Run: python scripts/tr6d_gantry_elevation.py
"""
import math, os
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

# ---------------- geometry (mm) — X along the far wall, Y from the wall toward the room, Z from floor ----------------
COLS, ROWS, PX, PY = 22, 5, 165, 250
BIN_W, BIN_D, BIN_H, BIN_BASE = 150, 235, 110, 8
TABLE_W, TABLE_D = COLS * PX, ROWS * PY              # 3630 × 1250
TABLE_Y0, TABLE_TOP = 285, 550
BIN_RIM = TABLE_TOP + BIN_H + BIN_BASE               # 668
XRAIL_Y0, XRAIL_SEC, XRAIL_Z0 = 20, 80, 1000
YARM_LEN, YARM_H = 1435, 60
YARM_Z0 = XRAIL_Z0 - 40 - YARM_H                     # 900
ARM_END = XRAIL_Y0 + YARM_LEN                        # 1455
HANG_DY = 290
PLATE_Z = (826, 834)
BUCKET_W, BUCKET_D, BUCKET_H, BUCKET_FLOOR = 200, 260, 120, 700
BUCKET_RIM = BUCKET_FLOOR + BUCKET_H                 # 820
DROP_X, DROP_Y = TABLE_W / 2, TABLE_Y0 + TABLE_D + 110  # 1815, 1645
YC_MIN, YC_MAX = 120, DROP_Y - HANG_DY
BELT_TOP = 900
SEALER_Y0, CONV_W, SEALER_W, SEALER_L = DROP_Y - 90, 180, 430, 850   # conveyor 1505..1685
NOSE_X = DROP_X - 90
BAG_Y0 = SEALER_Y0 + 40
LEG_Y = (SEALER_Y0 + 260, SEALER_Y0 + SEALER_W - 40)
TIP_DEG, TIP_ROW, TIP_COL = 110, 3, 15
ROOM_W = 4000

# ---------------- self-check (buildable before drawn) ----------------
assert BUCKET_FLOOR >= BIN_RIM + 30
assert BUCKET_RIM <= BELT_TOP - 30 - 50
assert PLATE_Z[1] <= BELT_TOP - 30 - 30
assert ARM_END + 100 <= SEALER_Y0 and ARM_END + 130 <= BAG_Y0
assert abs((SEALER_Y0 + CONV_W / 2) - DROP_Y) <= 10
assert YC_MIN + HANG_DY <= TABLE_Y0 + PY / 2 and YC_MAX + 60 <= ARM_END - 40
assert LEG_Y[0] >= DROP_Y + BUCKET_D / 2 + 30
th = math.radians(TIP_DEG)
corner_z = BUCKET_RIM + ((-BUCKET_D / 2) * math.sin(th) + (-BUCKET_H) * math.cos(th))
assert corner_z >= BIN_RIM + 50
assert TABLE_W + 2 * 100 <= ROOM_W, "table + rail legs must fit the 4 m room"

# ---------------- svg helpers: every panel has its own origin + scale ----------------
INK, LEAD, RED, BLUE = "#3A3936", "#8A8983", "#993C1D", "#534AB7"
o = []
def notes(x, y, lines, size=10, col=INK):
    for i, t in enumerate(lines):
        b = ' font-weight="bold"' if (t[:1].isdigit()) else ""
        o.append(f'<text x="{x}" y="{y + i * (size + 4)}" font-family="Arial" font-size="{size}" fill="{col}"{b}>{t}</text>')

class Panel:
    def __init__(s, ox, oy, scale, w_mm, h_mm, title, down=False, u0=0, v0=0):
        s.ox, s.oy, s.s, s.w, s.h, s.down, s.u0, s.v0 = ox, oy, scale, w_mm * scale + 24, h_mm * scale + 28, down, u0, v0
        o.append(f'<text x="{ox}" y="{oy - 6}" font-family="Arial" font-size="13" font-weight="bold" fill="{INK}">{title}</text>')
        o.append(f'<rect x="{ox}" y="{oy}" width="{s.w:.0f}" height="{s.h:.0f}" fill="#FCFCFB" stroke="{LEAD}" stroke-width="0.8" rx="4"/>')
    def X(s, u): return s.ox + 12 + (u - s.u0) * s.s
    def Y(s, v): return (s.oy + 14 + (v - s.v0) * s.s) if s.down else (s.oy + s.h - 14 - (v - s.v0) * s.s)
    def rect(s, u0, v0, u1, v1, fill="#EFEDE6", stroke=INK, sw=1.0):
        o.append(f'<rect x="{s.X(u0):.1f}" y="{min(s.Y(v0), s.Y(v1)):.1f}" width="{(u1-u0)*s.s:.1f}" height="{(v1-v0)*s.s:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
    def line(s, u0, v0, u1, v1, stroke=INK, sw=1.0, dash=None, arrow=False):
        d = f' stroke-dasharray="{dash}"' if dash else ""; m = ' marker-end="url(#a)"' if arrow else ""
        o.append(f'<line x1="{s.X(u0):.1f}" y1="{s.Y(v0):.1f}" x2="{s.X(u1):.1f}" y2="{s.Y(v1):.1f}" stroke="{stroke}" stroke-width="{sw}"{d}{m}/>')
    def poly(s, pts, fill, stroke=INK, sw=1.0):
        o.append('<polygon points="' + " ".join(f"{s.X(u):.1f},{s.Y(v):.1f}" for u, v in pts) + f'" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
    def circle(s, u, v, r, fill=INK):
        o.append(f'<circle cx="{s.X(u):.1f}" cy="{s.Y(v):.1f}" r="{r}" fill="{fill}"/>')
    def text(s, u, v, t, size=10, anchor="start", bold=False, fill=INK):
        b = ' font-weight="bold"' if bold else ""
        o.append(f'<text x="{s.X(u):.1f}" y="{s.Y(v):.1f}" font-family="Arial" font-size="{size}" text-anchor="{anchor}" fill="{fill}"{b}>{t}</text>')
    def badge(s, u, v, n, col=RED):
        o.append(f'<circle cx="{s.X(u):.1f}" cy="{s.Y(v):.1f}" r="9" fill="{col}"/>')
        o.append(f'<text x="{s.X(u):.1f}" y="{s.Y(v) + 4:.1f}" font-family="Arial" font-size="11" font-weight="bold" text-anchor="middle" fill="#fff">{n}</text>')
    def note(s, u, v, lines, col=INK, size=10):
        for i, t in enumerate(lines):
            b = ' font-weight="bold"' if i == 0 else ""
            o.append(f'<text x="{s.X(u):.1f}" y="{s.Y(v) + i * (size + 3):.1f}" font-family="Arial" font-size="{size}" fill="{col}"{b}>{t}</text>')
    def level(s, v, label, u0, u1):
        s.line(u0, v, u1, v, LEAD, 0.6, "4 3"); s.text(u1 + 15, v - 4, label, 9, "start", False, "#5F5E5A")

# ============ side view (shared by A and B) ============
def side_scene(p, carriage_y, tip, sealer=True):
    p.line(-60, 0, 2650, 0, INK, 2)                                              # floor
    p.rect(-60, 0, 0, 1400, "#E1DFD8", LEAD, 0.8)                                 # wall
    # table + bins (side)
    p.rect(TABLE_Y0, TABLE_TOP - 30, TABLE_Y0 + TABLE_D, TABLE_TOP, "#E7E1D2")
    for ly in (TABLE_Y0, TABLE_Y0 + TABLE_D / 2 - 20, TABLE_Y0 + TABLE_D - 40): p.rect(ly, 0, ly + 40, TABLE_TOP - 30, "#DEDCD5", LEAD, 0.8)
    for r in range(ROWS):
        y0 = TABLE_Y0 + r * PY + (PY - BIN_D) / 2
        p.poly([(y0, TABLE_TOP), (y0 + BIN_D, TABLE_TOP), (y0 + BIN_D, BIN_RIM), (y0 + BIN_D - 4, BIN_RIM), (y0 + BIN_D - 4, TABLE_TOP + BIN_BASE),
                (y0 + 4, TABLE_TOP + BIN_BASE), (y0 + 4, BIN_RIM), (y0, BIN_RIM)], "#0F6E56", "#0F6E56", 0.5)
    # X rail on wall leg, Y arm
    p.rect(XRAIL_Y0, 0, XRAIL_Y0 + XRAIL_SEC, XRAIL_Z0 + XRAIL_SEC + 20, "#DEDCD5", LEAD, 0.8)
    p.rect(XRAIL_Y0, XRAIL_Z0, XRAIL_Y0 + XRAIL_SEC, XRAIL_Z0 + XRAIL_SEC, "#5F5E5A", INK)
    p.rect(XRAIL_Y0, YARM_Z0, ARM_END, YARM_Z0 + YARM_H, "#5F5E5A", INK)
    # carriage, L-hanger, bucket
    yc = carriage_y; by = yc + HANG_DY
    p.rect(yc - 60, YARM_Z0 - 15, yc + 60, YARM_Z0, "#B8B6AE", INK, 0.8)
    p.rect(yc - 60, PLATE_Z[1], yc, YARM_Z0 - 15, "#B8B6AE", INK, 0.8)
    p.rect(yc - 60, PLATE_Z[0], by + 20, PLATE_Z[1], "#B8B6AE", INK, 0.8)
    p.rect(by - 10, BUCKET_RIM, by + 10, PLATE_Z[0], "#B8B6AE", INK, 0.8)
    def rot(u, v):
        du, dv = u - by, v - BUCKET_RIM
        return (by + du * math.cos(th * (tip / TIP_DEG)) - dv * math.sin(th * (tip / TIP_DEG)),
                BUCKET_RIM + du * math.sin(th * (tip / TIP_DEG)) + dv * math.cos(th * (tip / TIP_DEG)))
    cs = [(by - BUCKET_D / 2, BUCKET_FLOOR), (by + BUCKET_D / 2, BUCKET_FLOOR), (by + BUCKET_D / 2, BUCKET_RIM), (by - BUCKET_D / 2, BUCKET_RIM)]
    p.poly([rot(*c) for c in cs], "#DEDCD5", INK, 1.3)
    if tip == 0:
        p.rect(by - 100, BUCKET_FLOOR + 22, by + 100, BUCKET_FLOOR + 40, "#F2C94C", "#8A6D1B", 0.8)   # bag lying in it
    p.circle(by, BUCKET_RIM, 3.5)
    if sealer:
        for ly in LEG_Y: p.rect(ly, 0, ly + 40, BELT_TOP - 30, "#DEDCD5", LEAD, 0.8)
        p.rect(SEALER_Y0, BELT_TOP - 30, SEALER_Y0 + CONV_W, BELT_TOP, "#B8B6AE", INK)
        p.rect(SEALER_Y0 + CONV_W, BELT_TOP - 30, SEALER_Y0 + SEALER_W, BELT_TOP + 450, "#DEDCD5", LEAD)
        p.rect(SEALER_Y0 + 60, BELT_TOP + 100, SEALER_Y0 + CONV_W, BELT_TOP + 260, "#8A6D1B", INK, 0.6)
        p.rect(BAG_Y0, BELT_TOP, BAG_Y0 + 130, BELT_TOP + 225, "#F2C94C", "#8A6D1B", 0.8)
    return by

# ---------------- sheet layout: two big side views, legend under each ----------------
SW = 1180
sA = 0.30
PW = int(2600 * sA) + 24          # panel width px
def legend(y, lines):
    h = 22 + 19 * len(lines)
    o.append(f'<rect x="24" y="{y}" width="{SW - 48}" height="{h}" fill="#FCFCFB" stroke="{LEAD}" stroke-width="0.8" rx="4"/>')
    for i, (n, col, t) in enumerate(lines):
        yy = y + 20 + i * 19
        o.append(f'<circle cx="44" cy="{yy - 4}" r="8" fill="{col}"/><text x="44" y="{yy - 1}" font-family="Arial" font-size="10" font-weight="bold" text-anchor="middle" fill="#fff">{n}</text>')
        o.append(f'<text x="60" y="{yy}" font-family="Arial" font-size="10.5" fill="{INK}">{t}</text>')
    return y + h

o.append(f'<text x="24" y="30" font-family="Arial" font-size="17" font-weight="bold" fill="{INK}">TR-6D — SIDE VIEWS: bag drops into the bucket · bucket dumps into its bin (mm)</text>')
o.append(f'<text x="24" y="47" font-family="Arial" font-size="10.5" fill="#5F5E5A">Standing at the side wall, looking along the far wall. Wall on the left, room to the right. Same numbers as TR-6E (top view) and the 3D model. Which COLUMN a bag goes to is a move along the rail (into the page) — see TR-6E; these views show the row and the heights.</text>')

# ===== Panel A =====
A = Panel(24, 84, sA, 2600, 1560, "A · Bucket parked under the sealer belt end — the sealed bag runs off the belt and drops in", u0=-80, v0=-140)
by = side_scene(A, YC_MAX, 0)
A.badge(BAG_Y0 + 65, BELT_TOP + 330, 1); A.line(BAG_Y0 + 65, BELT_TOP + 312, BAG_Y0 + 65, BELT_TOP + 232, RED, 1.2, None, True)
A.line(BAG_Y0 + 65, BELT_TOP - 32, by + 40, BUCKET_RIM + 12, RED, 1.6, None, True)
A.badge(700, YARM_Z0 + YARM_H + 150, 2); A.line(700, YARM_Z0 + YARM_H + 132, 700, YARM_Z0 + YARM_H + 20, RED, 1.2, None, True)
A.badge(XRAIL_Y0 + XRAIL_SEC + 160, XRAIL_Z0 + 40, 3); A.line(XRAIL_Y0 + XRAIL_SEC + 140, XRAIL_Z0 + 40, XRAIL_Y0 + XRAIL_SEC + 10, XRAIL_Z0 + 40, RED, 1.2, None, True)
A.badge(TABLE_Y0 + 300, 330, 4); A.line(TABLE_Y0 + 300, 350, TABLE_Y0 + 300, TABLE_TOP - 40, RED, 1.2, None, True)
A.badge(by, BUCKET_FLOOR - 170, 5); A.line(by, BUCKET_FLOOR - 150, by, BUCKET_FLOOR - 15, RED, 1.2, None, True)
A.badge(SEALER_Y0 + SEALER_W + 120, BELT_TOP + 350, 6); A.line(SEALER_Y0 + SEALER_W + 100, BELT_TOP + 350, SEALER_Y0 + SEALER_W + 10, BELT_TOP + 350, RED, 1.2, None, True)
for z, lab in [(TABLE_TOP, "550 table top"), (BIN_RIM, "668 bin rim"), (BUCKET_FLOOR, "700 bucket floor"), (BUCKET_RIM, "820 bucket rim"), (BELT_TOP, "900 belt — unchanged"), (XRAIL_Z0, "1000 X rail")]:
    A.level(z, lab, 2100, 2180)
A.line(0, -70, TABLE_Y0, -70, INK, 0.7); A.text(TABLE_Y0 / 2, -110, "285", 9.5, "middle", True)
A.line(TABLE_Y0, -70, TABLE_Y0 + TABLE_D, -70, INK, 0.7); A.text(TABLE_Y0 + TABLE_D / 2, -110, "1250 table = 5 rows x 250", 9.5, "middle", True)
A.line(TABLE_Y0 + TABLE_D, -70, SEALER_Y0 + SEALER_W, -70, INK, 0.7); A.text(TABLE_Y0 + TABLE_D + 225, -110, "450 sealer", 9.5, "middle", True)
for u in (0, TABLE_Y0, TABLE_Y0 + TABLE_D, SEALER_Y0 + SEALER_W): A.line(u, -85, u, -55, INK, 0.7)
yA = legend(84 + A.h + 10, [
    ("1", RED, "The sealed bag stands on the FR-900 belt, which runs INTO the page. The belt ends 100 mm past the head; the bag runs off and topples down."),
    ("2", RED, "The Y ARM: a belt module hanging from the X carriage, reaching out over the table. It ends 100 mm before the sealer belt - never touches it."),
    ("3", RED, "The X RAIL bolted to the far wall on two legs, underside 1000. The whole arm rides along it (into the page) to reach any column."),
    ("4", RED, "BIN TABLE at 550: 110 top-open bins, 5 rows deep. Rim 668. The bucket floor at 700 passes 32 mm over the bins."),
    ("5", RED, "BUCKET 200 x 260 x 120, PTFE inside, on an L-bracket whose plate ducks 36 mm under the belt. Bag falls 80 mm into it. Servo on the pivot dot."),
    ("6", RED, "FR-900 sealing head, unchanged, on a stand whose legs sit under the head only - nothing under the belt end."),
])

# ===== Panel B =====
byT = 40
B = Panel(24, yA + 34, sA, 2600, 1560, "B · Same carriage over row 3: bucket dumps 110°, bag falls into ITS bin (row from Y, column from the rail position)", u0=-80, v0=-140)
byB = side_scene(B, TABLE_Y0 + TIP_ROW * PY + PY / 2 - HANG_DY, TIP_DEG)
r3 = TABLE_Y0 + TIP_ROW * PY + PY / 2
B.rect(r3 - 60, TABLE_TOP + 20, r3 + 60, TABLE_TOP + 38, "#F2C94C", "#8A6D1B", 0.8)
B.line(byB + 90, BUCKET_RIM - 20, r3 + 20, TABLE_TOP + 60, RED, 1.6, "5 3", True)
B.badge(byB - 420, BUCKET_RIM + 60, 7); B.line(byB - 400, BUCKET_RIM + 60, byB - 150, BUCKET_RIM + 5, RED, 1.2, None, True)
B.badge(by, 330, 8); B.line(by, 350, by, BUCKET_FLOOR - 15, RED, 1.2, None, True)
B.badge(r3 + 260, TABLE_TOP + 250, 9); B.line(r3 + 240, TABLE_TOP + 240, r3 + 80, TABLE_TOP + 90, RED, 1.2, None, True)
B.text(SEALER_Y0 + SEALER_W / 2, BELT_TOP + 480, "FR-900", 10, "middle", True)
for z, lab in [(BIN_RIM, "668 bin rim"), (int(corner_z), f"{corner_z:.0f} lowest point of the tipped bucket")]:
    B.level(z, lab, 2100, 2180)
legend(yA + 34 + B.h + 10, [
    ("7", RED, "DUMP: the servo turns the bucket 110° about a pivot at rim height, mid-bucket. Its lowest corner stays at %d, %d mm ABOVE the bin rim - it never enters the bin." % (corner_z, corner_z - BIN_RIM)),
    ("8", RED, "The park spot is empty while the carriage is away; P2 only pushes the next bag to the sealer once the bucket is back and idle here."),
    ("9", RED, "The bag lands in the bin. Order of moves, always: leave park toward the wall, along the rail to the column, out to the row, dump, back the same way. ~4-7 s."),
])
SH = yA + 34 + B.h + 10 + 22 + 19 * 3 + 20
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{SW}" height="{SH}" viewBox="0 0 {SW} {SH}">'
       '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6 z" fill="context-stroke"/></marker></defs>'
       + "\n".join(o) + '</svg>')
# svglib has no context-stroke: give arrows the red they mostly carry
svg = svg.replace('fill="context-stroke"', f'fill="{RED}"')

for d in OUT.values(): os.makedirs(d, exist_ok=True)
svg_p = os.path.join(OUT["svg"], "TR-6D_Gantry_Elevation.svg"); open(svg_p, "w", encoding="utf-8").write(svg)
fonts.register_font("Arial", r"C:\Windows\Fonts\arial.ttf")
pdfmetrics.registerFont(TTFont("Arial-Bold", r"C:\Windows\Fonts\arialbd.ttf"))
pdf_p = os.path.join(OUT["pdf"], "TR-6D_Gantry_Elevation.pdf")
PW_, PH_ = A4[1], A4[1] * SH / SW
c = canvas.Canvas(pdf_p, pagesize=(PW_, PH_))
d = svg2rlg(svg_p); sc = (PW_ - 40) / d.width; d.scale(sc, sc)
renderPDF.draw(d, c, 20, PH_ - 20 - d.height * sc); c.showPage(); c.save()
png_p = os.path.join(OUT["png"], "TR-6D_Gantry_Elevation.png")
fitz.open(pdf_p)[0].get_pixmap(matrix=fitz.Matrix(2.4, 2.4)).save(png_p)
print("wrote", png_p, f"dump corner {corner_z:.0f}")
