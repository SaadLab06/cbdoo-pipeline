"""TR-7 — notebook-style room sketch of the top room (top view + side view), in Saad's
sketch style: grid paper, pen colours, no fills. Room drawn 4.0 x 5.0 m, stair opening top-left, no door.
BAGS LIE FLAT (130 x 225 x 6 mm for the 20 g), MOUTH TOWARD THE FAR WALL everywhere;
the FR-900 head is on the TABLE side so the mouth meets the bands; nothing ever pushes
a bag on its mouth edge. Table + X rail numbers = GANTRY_BUY_AND_SETUP.md; the sealer
line / bucket park moved 230 mm toward the aisle (hanger forward 570 instead of 290).
Writes ../svg|pdf|png/TR-7_Room_Sketch.*   Run: python scripts/tr7_room_sketch.py
Verification is by the asserts below (no screenshots — project rule).
"""
import os, math, random
import fitz
from svglib import fonts
from svglib.svglib import svg2rlg
from reportlab.graphics import renderPDF
from reportlab.pdfgen import canvas

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = {k: os.path.join(HERE, "..", k) for k in ("svg", "pdf", "png")}
FONT = "SegoePrint"

# ------------------------------------------------------------------ geometry (mm)
# room frame: u across the width 0..4000 (left wall = 0), v along the length 0..5000
# (door wall = 0, far wall = 5000). Gantry frame: X = u - 185, Y = 5000 - v.
ROOM_W, ROOM_L = 4000, 5000
X0 = 185
def U(x): return X0 + x
def V(y): return ROOM_L - y

BAG_W, BAG_L, BAG_T = 130, 225, 6                             # 20 g bag lying flat: across / along (mouth) / thick
TABLE = (U(0), V(285 + 1250), U(3630), V(285))                # 185..3815 × 3465..4715, top 550
COLS, ROWS, PX, PY, BIN_W, BIN_D = 22, 5, 165, 250, 150, 235
XRAIL = (U(-100), V(100), U(3730), V(20))                    # 85..3915 × 4900..4980
ARM_END_V = V(1455)                                          # Y arm reaches Y 1455 → v 3545; sweeps every X beyond
CARR_MAX_V = V(1305)                                         # Y carriage max → v 3695
SEALER_CL = 3125                                             # sealer conveyor centre line = bucket park (was 3355)
HANGER_FWD = CARR_MAX_V - SEALER_CL                          # 530 (was 290)
DROP = (U(1815), SEALER_CL)                                  # 2000, 3165
BUCKET = (DROP[0] - 100, DROP[1] - 130, DROP[0] + 100, DROP[1] + 130)
ARM = (DROP[0] - 25, ARM_END_V, DROP[0] + 25, V(20))
NOSE_U = U(1725); SEALER_U0 = NOSE_U - 850                   # 1910, 1060
CONV = (SEALER_U0, SEALER_CL - 90, NOSE_U, SEALER_CL + 90)   # 1060..1910 × 3075..3255, belt top 900, AISLE side
HEAD = (SEALER_U0, SEALER_CL + 90, NOSE_U - 150, SEALER_CL + 340)   # 1060..1760 × 3255..3505, TABLE side (bands)
PAN_C = (505, SEALER_CL)
PAN = (PAN_C[0] - 125, PAN_C[1] - 125, PAN_C[0] + 125, PAN_C[1] + 125)      # 380..630 × 3040..3290
BAL = (330, SEALER_CL - 100, 680, SEALER_CL + 100)          # balance body 350 × 200, under the pan plate
REJECT = (30, PAN[1], 280, PAN[3])
PLATE = (680, PAN[1], SEALER_U0, PAN[3])                     # 680..1060 dead plate to the sealer
SIDE_TABLE = (SEALER_U0, CONV[1] - 60, NOSE_U - 200, CONV[1])           # dead plate under the aisle-side overhang of the bag
CROSS = (380, 2600, 3990, 2900)                              # main belt 300 wide (225 bag across it), runs toward u=0
P1 = (440, 2420, 570, 2590)                                  # pushes +v on the bag's BOTTOM edge, belt → pan
FORK_RAIL = (250, 2915, 1050, 2945)                          # overhead slide (Z ~1050) along u; blades at bag ±u sides
FORK_BLADES = (400, 610)                                     # u of the two blades when centred on the pan
BELT_W, LANES, PITCH = 600, 4, BAG_L + 20
BELTS = [(2130, 100, 2730, 2550), (2760, 100, 3360, 2550), (3390, 100, 3990, 2550)]   # 3 buffer belts, 4 lanes each
DOOR = (150, 950)
LOAD = (1900, 200)
CABINET = (0, 1800, 120, 2400)
PC = (30, 1150, 430, 1650)

Z = dict(belt=900, cross=900, pan=900, plate=900, conv=900, sealer_top=1350, sealer_base=830,
         bucket_floor=700, bucket_rim=820, table=550, bin_rim=668, xrail=(1000, 1080), arm=(900, 960),
         hanger=826, fork_rail=(1050, 1080))

# ------------------------------------------------------------------ asserts (the verification)
def overlap(a, b): return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])
def inside(a): return 0 <= a[0] < a[2] <= ROOM_W and 0 <= a[1] < a[3] <= ROOM_L
FIXED = dict(table=TABLE, conv=CONV, head=HEAD, plate=PLATE, side=SIDE_TABLE, bal=BAL, reject=REJECT,
             cross=CROSS, p1=P1, belt1=BELTS[0], belt2=BELTS[1], belt3=BELTS[2], cabinet=CABINET, pc=PC, xrail=XRAIL)
for k, b in FIXED.items(): assert inside(b), k
keys = list(FIXED)
for i in range(len(keys)):
    for j in range(i + 1, len(keys)):
        assert not overlap(FIXED[keys[i]], FIXED[keys[j]]), (keys[i], keys[j])
# nothing fixed at belt height inside the arm sweep (v ≥ 3545); head clears it by ≥ 40
for k in ("conv", "head", "plate", "side", "bal", "reject", "cross", "p1", "belt1", "belt2", "belt3"):
    assert FIXED[k][3] <= ARM_END_V - 40, k
assert PAN[3] <= ARM_END_V - 40 and FORK_RAIL[3] < PAN[1]
assert BUCKET[1] < SEALER_CL < BUCKET[3] and BUCKET[1] < CONV[3] and CONV[1] < BUCKET[3]   # nose over the parked bucket
assert HEAD[2] + 140 <= BUCKET[0]                             # bucket park column is clear of the head
assert HEAD[3] <= TABLE[1]                                    # head must not overhang the table (bucket edge passes there)
assert Z["sealer_base"] > Z["bucket_rim"] and Z["sealer_base"] > Z["hanger"]
assert PAN_C[1] == SEALER_CL                                  # bag never moves in v after the pan
assert PAN[0] <= P1[0] and P1[2] <= PAN[2] and P1[3] <= CROSS[1]      # P1 pushes straight across the belt onto the pan
assert FORK_BLADES[0] < P1[0] and P1[2] < FORK_BLADES[1]      # P1's bag passes between the fork blades
P1_PARK, P1_END = CROSS[1] - 20, PAN_C[1] - BAG_L / 2         # blade clear of the belt -> bag bottom edge centred on the pan
P1_STROKE = 500                                               # module bought at 500 (432.5 used); 400 leaves the bag short of the plate
assert P1_END - P1_PARK <= P1_STROKE and P1_END >= PAN[1]     # stroke reaches, and the bag lands ON the plate
assert all(b[3] <= CROSS[1] for b in BELTS)                   # buffer belts discharge onto the main belt
assert CROSS[3] < FORK_RAIL[1] < PAN[1]
assert CROSS[3] - CROSS[1] >= BAG_L + 50                      # main belt wide enough for a bag lying across it
assert all(b[2] - b[0] == BELT_W and BELT_W >= LANES * (BAG_W + 20) for b in BELTS)
mouth_overhang = (PAN_C[1] + BAG_L / 2) - CONV[3]             # mouth edge past the conveyor edge into the bands
assert 10 <= mouth_overhang <= 30, mouth_overhang
aisle_w = BELTS[0][0] - PC[2]; aisle_l = CROSS[1] - 300
assert aisle_w >= 1500 and aisle_l >= 2000, (aisle_w, aisle_l)
rows_per_lane = (BELTS[0][3] - BELTS[0][1] - 240) // PITCH
BAGS = int(rows_per_lane * LANES * len(BELTS))
assert BAGS >= 100, BAGS
door_to_load = math.hypot(LOAD[0] - DOOR[1], LOAD[1])
assert door_to_load < 2000

# ------------------------------------------------------------------ drawing helpers (pen on grid paper)
S = 0.16                                                      # px per mm → 1 grid square (16 px) = 100 mm
GRID = 16
PAPER, GRIDC = "#F5F2EA", "#C5CDD8"
BLUE, GREEN, BLACK, RED, ORANGE = "#2B3F9E", "#1E8A57", "#2A2A2A", "#C4262A", "#E0790F"
rng = random.Random(7)
o = []
def J(a=1.1): return rng.uniform(-a, a)
def pen_line(x1, y1, x2, y2, col=BLACK, w=1.6, dash=None):
    mx, my = (x1 + x2) / 2 + J(), (y1 + y2) / 2 + J()
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o.append(f'<path d="M{x1 + J():.1f},{y1 + J():.1f} Q{mx:.1f},{my:.1f} {x2 + J():.1f},{y2 + J():.1f}" '
             f'fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round"{d}/>')
def pen_rect(x1, y1, x2, y2, col=BLACK, w=1.6, dash=None):
    ov = 2.0
    pen_line(x1 - ov, y1, x2 + ov, y1, col, w, dash); pen_line(x2, y1 - ov, x2, y2 + ov, col, w, dash)
    pen_line(x2 + ov, y2, x1 - ov, y2, col, w, dash); pen_line(x1, y2 + ov, x1, y1 - ov, col, w, dash)
def arrow(x1, y1, x2, y2, col=RED, w=1.6):
    pen_line(x1, y1, x2, y2, col, w)
    a = math.atan2(y2 - y1, x2 - x1); L = 7
    for s in (+0.5, -0.5): pen_line(x2, y2, x2 - L * math.cos(a + s), y2 - L * math.sin(a + s), col, w)
def text(x, y, t, col=BLACK, size=11, anchor="start", rot=0):
    r = f' transform="rotate({rot} {x:.1f} {y:.1f})"' if rot else ""
    o.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" fill="{col}" text-anchor="{anchor}"{r}>{t}</text>')
def hatch(x1, y1, x2, y2, col=BLUE, step=6):
    n = int((x2 - x1 + y2 - y1) / step)
    for i in range(1, n):
        d = i * step
        ax, ay = (x1 + d, y1) if d <= x2 - x1 else (x2, y1 + d - (x2 - x1))
        bx, by = (x1, y1 + d) if d <= y2 - y1 else (x1 + d - (y2 - y1), y2)
        pen_line(ax, ay, bx, by, col, 0.8)

# ------------------------------------------------------------------ TOP VIEW
TX, TY = 60, 70
def tx(u): return TX + u * S
def ty(v): return TY + v * S
def R(b, col=BLACK, w=1.6, dash=None): pen_rect(tx(b[0]), ty(b[1]), tx(b[2]), ty(b[3]), col, w, dash)
def bag_flat(u0, v0, col=GREEN, w=1.1):
    """a flat bag 130 (u) × 225 (v), mouth = the +v end (toward the far wall) drawn as a double line"""
    pen_rect(tx(u0), ty(v0), tx(u0 + BAG_W), ty(v0 + BAG_L), col, w)
    pen_line(tx(u0 + 8), ty(v0 + BAG_L - 14), tx(u0 + BAG_W - 8), ty(v0 + BAG_L - 14), col, 0.8)

W_PX = int(TX * 2 + ROOM_W * S + 100)
TOP_H = int(TY + ROOM_L * S + 60)
SIDE_TY = TOP_H + 40
SIDE_H = 300
H_PX = SIDE_TY + SIDE_H + 30

o.append(f'<rect x="0" y="0" width="{W_PX}" height="{H_PX}" fill="{PAPER}"/>')
for gx in range(0, W_PX + 1, GRID): o.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{H_PX}" stroke="{GRIDC}" stroke-width="0.5"/>')
for gy in range(0, H_PX + 1, GRID): o.append(f'<line x1="0" y1="{gy}" x2="{W_PX}" y2="{gy}" stroke="{GRIDC}" stroke-width="0.5"/>')

text(TX, 34, "Top view - top room 4.0 x 5.0 m - bags lie FLAT, mouth toward the far wall", BLUE, 15)
text(TX, 54, "1 square = 10 cm    stair opening top-left (no door)    far wall at the bottom    double line on a bag = its mouth", BLACK, 10)

# walls + door
R((0, 0, ROOM_W, ROOM_L), BLACK, 2.2)
pen_rect(tx(0) - 5, ty(0) - 5, tx(ROOM_W) + 5, ty(ROOM_L) + 5, BLACK, 1.0)
# no door in this room (2026-08-17): the entry is an open gap at the top of the stairs
o.append(f'<rect x="{tx(DOOR[0]):.1f}" y="{ty(0) - 7}" width="{(DOOR[1] - DOOR[0]) * S:.1f}" height="14" fill="{PAPER}"/>')
text(tx(DOOR[0] + 20), ty(-14), "stair opening (no door)", BLUE, 11)

# S1 buffer belts: 3 × 600, 4 lanes, bags flat 130 across / 225 along, mouth +v
for i, b in enumerate(BELTS):
    R(b, BLUE, 1.8)
    for ln in range(1, LANES): pen_line(tx(b[0] + ln * BELT_W / LANES), ty(b[1] + 40), tx(b[0] + ln * BELT_W / LANES), ty(b[3] - 40), BLUE, 0.8, "3 3")
    for r in range(3):
        for ln in range(LANES):
            bag_flat(b[0] + ln * BELT_W / LANES + 10, b[1] + 60 + r * PITCH)
    arrow(tx(b[0] + BELT_W / 2), ty(b[1] + 900), tx(b[0] + BELT_W / 2), ty(b[3] - 250), BLUE, 1.2)
text(tx(BELTS[0][0] - 10), ty(500), "buffer belts x3, 60 cm wide, 4 lanes", BLUE, 11, "end", -90)
text(tx(BELTS[0][0] - 10), ty(1750), f"{BAGS} bags flat per batch", BLUE, 11, "end", -90)
text(tx(BELTS[0][0] + 20), ty(BELTS[0][3] + 45), "9 rows x 4 x 3 = 108   -   worker: bottom toward you", BLUE, 9)
o.append(f'<circle cx="{tx(LOAD[0]):.1f}" cy="{ty(LOAD[1]):.1f}" r="9" fill="none" stroke="{RED}" stroke-width="1.6"/>')
o.append(f'<circle cx="{tx(LOAD[0]):.1f}" cy="{ty(LOAD[1]):.1f}" r="2.5" fill="{RED}"/>')
text(tx(LOAD[0]) - 14, ty(LOAD[1]) + 26, "worker loads here", RED, 10, "end")
text(tx(LOAD[0]) - 14, ty(LOAD[1]) + 40, "+ START button", RED, 10, "end")
arrow(tx(DOOR[1] + 40), ty(120), tx(LOAD[0]) - 60, ty(LOAD[1]) - 20, RED, 1.0)
text(tx(1250), ty(95), "3 steps", RED, 10)

# S2 main belt (300 wide, bag lies across it) + QR + PE + P1
R(CROSS, BLUE, 1.8)
arrow(tx(3300), ty(CROSS[1] + 60), tx(1400), ty(CROSS[1] + 60), BLUE, 1.2)
text(tx(2350), ty(CROSS[1] - 18), "main belt 30 cm - indexes, runs to the left", BLUE, 10, "middle")
for k, uu in enumerate((1500, 1750, 2000, 2250)): bag_flat(uu, CROSS[1] + 37)
bag_flat(440, CROSS[1] + 37)                                                                  # the one stopped at the end
pen_rect(tx(650), ty(2500), tx(760), ty(2580), BLACK, 1.4); text(tx(770), ty(2545), "QR scanner (reads it stopped)", BLACK, 9)
o.append(f'<circle cx="{tx(400):.1f}" cy="{ty(2800):.1f}" r="4" fill="none" stroke="{BLACK}" stroke-width="1.4"/>')
text(tx(120), ty(2545), "PE + end stop", BLACK, 9); pen_line(tx(250), ty(2560), tx(395), ty(2795), BLACK, 0.8)
R(P1, GREEN, 1.6); text(tx(P1[2] + 20), ty(P1[1] + 90), "P1 pushes the BOTTOM edge", GREEN, 9)
arrow(tx(505), ty(P1[3] + 10), tx(505), ty(PAN[1] - 10), GREEN, 1.4)

# S3 balance + pan (bag flat, mouth +v) + reject + fork
R(BAL, BLACK, 1.6); R(PAN, GREEN, 1.6); bag_flat(PAN_C[0] - BAG_W / 2, PAN_C[1] - BAG_L / 2, GREEN, 1.4)
text(tx(BAL[0]), ty(BAL[3] + 40), "balance 0.01 g", BLACK, 10)
R(REJECT, RED, 1.6); text(tx(REJECT[0] + 20), ty(REJECT[1] + 60), "reject", RED, 10, "start", 90)
R(FORK_RAIL, GREEN, 1.4)
for bu in FORK_BLADES: pen_line(tx(bu), ty(PAN[1] + 20), tx(bu), ty(PAN[3] - 20), GREEN, 2.4)
arrow(tx(FORK_BLADES[1]), ty(PAN_C[1] - 60), tx(300), ty(PAN_C[1] - 60), RED, 1.2)
arrow(tx(FORK_BLADES[0]), ty(PAN_C[1] + 60), tx(1000), ty(PAN_C[1] + 60), GREEN, 1.2)
text(tx(FORK_RAIL[0]), ty(FORK_RAIL[1] - 12), "fork on an overhead slide - pushes the SIDE seams: left = reject, right = sealer", GREEN, 9)

# S4 plate + mouth guide rail (registers the mouth edge on the sealer line) + V-mouth
R(PLATE, BLACK, 1.4)
pen_line(tx(700), ty(PAN_C[1] + BAG_L / 2 + 40), tx(1050), ty(PAN_C[1] + BAG_L / 2 + 8), GREEN, 1.8)         # mouth guide, converging
pen_line(tx(1050), ty(PAN_C[1] + BAG_L / 2 + 8), tx(SEALER_U0 + 200), ty(CONV[3] + 20), GREEN, 1.8)         # V-mouth into the bands
o.append(f'<circle cx="{tx(1000):.1f}" cy="{ty(PAN[3] + 60):.1f}" r="4" fill="none" stroke="{BLACK}" stroke-width="1.4"/>')
text(tx(700), ty(PAN[1] - 8), "plate  ->  mouth edge slides on the guide rail  ->  bands", BLACK, 9)
text(tx(1010), ty(PAN[3] + 90), "PE: mouth at rail", BLACK, 8)

# S5 sealer: conveyor on the AISLE side, head (bands) on the TABLE side, bags flat mouth into the bands
R(CONV, BLUE, 1.8); R(HEAD, BLUE, 1.8); R(SIDE_TABLE, BLACK, 0.9, "3 3")
for uu in (1180, 1420, 1660): bag_flat(uu, SEALER_CL - BAG_L / 2, GREEN, 1.1)
text(tx(1080), ty(HEAD[3] - 90), "FR-900 head + bands (table side)", BLUE, 10)
text(tx(1080), ty(CONV[1] - 70), "FR-900 belt (aisle side)  ->", BLUE, 10)
arrow(tx(1200), ty(SEALER_CL - 60), tx(1850), ty(SEALER_CL - 60), BLUE, 1.2)
pen_line(tx(NOSE_U), ty(CONV[1] - 30), tx(NOSE_U), ty(CONV[3] + 30), BLACK, 0.8, "2 2"); text(tx(NOSE_U + 15), ty(CONV[1] - 5), "nose", BLACK, 9)

# S6 gantry
R(XRAIL, BLACK, 2.2); hatch(tx(XRAIL[0]), ty(XRAIL[1]), tx(XRAIL[2]), ty(XRAIL[3]), BLUE, 7)
for lx in (XRAIL[0], XRAIL[2] - 80): pen_rect(tx(lx), ty(XRAIL[1] - 60), tx(lx + 80), ty(XRAIL[3] + 20), BLACK, 1.4)
text(tx(ROOM_W / 2), ty(XRAIL[3] + 55), "X rail on the far wall - 3.6 m stroke", BLACK, 10, "middle")
R(ARM, BLACK, 2.0); hatch(tx(ARM[0]), ty(ARM[1]), tx(ARM[2]), ty(ARM[3]), BLUE, 6)
text(tx(ARM[2] + 20), ty(4200), "Y arm", BLACK, 10)
pen_line(tx(DROP[0]), ty(ARM_END_V), tx(DROP[0]), ty(BUCKET[3]), BLACK, 1.6)                                # hanger reach 530
text(tx(DROP[0] + 15), ty(ARM_END_V - 40), "hanger 57", BLACK, 8)
R(BUCKET, ORANGE, 2.0); o.append(f'<circle cx="{tx(DROP[0]):.1f}" cy="{ty(DROP[1]):.1f}" r="3" fill="{RED}"/>')
text(tx(BUCKET[2] + 20), ty(BUCKET[1] + 60), "bucket parked", ORANGE, 10); text(tx(BUCKET[2] + 20), ty(BUCKET[1] + 130), "past the nose", ORANGE, 10)
R(TABLE, GREEN, 1.8)
for c in range(COLS):
    for r in range(ROWS):
        u0 = TABLE[0] + c * PX + (PX - BIN_W) / 2; v0 = TABLE[1] + r * PY + (PY - BIN_D) / 2
        pen_rect(tx(u0), ty(v0), tx(u0 + BIN_W), ty(v0 + BIN_D), GREEN, 0.9)
gc, gr = 15, 3
gu, gv = TABLE[0] + gc * PX + PX / 2, TABLE[1] + gr * PY + PY / 2
pen_rect(tx(gu - 100), ty(gv - 130), tx(gu + 100), ty(gv + 130), RED, 1.6)
pen_line(tx(DROP[0]), ty(DROP[1]), tx(gu), ty(gv), RED, 1.0, "5 4")
text(tx(TABLE[0] + 40), ty(TABLE[1] - 15), "110 bins - flat table - top 55 cm - a bag lies flat in a bin", GREEN, 10)
pen_line(tx(0), ty(ARM_END_V), tx(ROOM_W), ty(ARM_END_V), RED, 0.7, "6 4"); text(tx(2350), ty(ARM_END_V - 6), "arm sweep line - nothing fixed below this at 90 cm", RED, 8)

# left wall: cabinet + PC
R(CABINET, BLACK, 1.4); text(tx(CABINET[2] + 15), ty(CABINET[1] + 250), "cabinet: ESP32 x2, drivers, PSU", BLACK, 9)
R(PC, BLACK, 1.4); text(tx(PC[0] + 40), ty(PC[1] + 280), "PC + screen", BLACK, 10)

# dimensions
def dim_h(v, u0, u1, label, dy=-6):
    pen_line(tx(u0), ty(v) - 6, tx(u0), ty(v) + 6, BLACK, 0.9); pen_line(tx(u1), ty(v) - 6, tx(u1), ty(v) + 6, BLACK, 0.9)
    pen_line(tx(u0), ty(v), tx(u1), ty(v), BLACK, 0.9); text(tx((u0 + u1) / 2), ty(v) + dy, label, BLACK, 9, "middle")
def dim_v(u, v0, v1, label):
    pen_line(tx(u) - 6, ty(v0), tx(u) + 6, ty(v0), BLACK, 0.9); pen_line(tx(u) - 6, ty(v1), tx(u) + 6, ty(v1), BLACK, 0.9)
    pen_line(tx(u), ty(v0), tx(u), ty(v1), BLACK, 0.9); text(tx(u) + 8, ty((v0 + v1) / 2) + 4, label, BLACK, 9)
dim_h(1400, PC[2], BELTS[0][0], f"aisle {aisle_w/1000:.1f} m", -6)
dim_v(1200, 300, CROSS[1], f"{aisle_l/1000:.1f} m")
dim_v(ROOM_W + 130, 0, CROSS[1], "2.6 m belts zone")
dim_v(ROOM_W + 130, CROSS[1], CROSS[3], "0.3")
dim_v(ROOM_W + 130, CROSS[3], ROOM_L, "2.1 m far zone")
dim_h(ROOM_L + 130, 0, ROOM_W, "4.0 m", 14)
for b in BELTS: dim_h(2400, b[0], b[2], "60", -5)
dim_v(TABLE[2] + 40, TABLE[1], TABLE[3], "1.25")

# ------------------------------------------------------------------ SIDE VIEW (from the right wall; v left→right, z up)
SX, SZ0 = 60, SIDE_TY + 250
SS = 0.15
def sx(v): return SX + v * SS
def sz(z): return SZ0 - z * SS
text(SX, SIDE_TY - 8, "Side view - same 5 m, heights in cm - bags are 6 mm thick, drawn as thin lines", BLUE, 14)
pen_line(sx(0), sz(0), sx(ROOM_L), sz(0), BLACK, 2.2)
pen_line(sx(ROOM_L), sz(0), sx(ROOM_L), sz(1500), BLACK, 2.2); text(sx(ROOM_L) + 6, sz(1200), "far wall", BLACK, 9, "start", 90)
pen_line(sx(0), sz(0), sx(0), sz(1500), BLACK, 1.2, "4 3"); text(sx(0) - 4, sz(1300), "entry wall", BLACK, 9, "end", 90)
def sbox(v0, z0, v1, z1, col, w=1.6, dash=None): pen_rect(sx(v0), sz(z1), sx(v1), sz(z0), col, w, dash)
def sbag(v0, z0, col=GREEN):                                  # flat bag seen from the side: 225 long, 6 thick (drawn 12)
    pen_rect(sx(v0), sz(z0 + 12), sx(v0 + BAG_L), sz(z0), col, 1.1)
sbox(BELTS[0][1], Z["belt"] - 60, BELTS[0][3], Z["belt"], BLUE)
for lv in (BELTS[0][1] + 100, BELTS[0][3] - 100): pen_line(sx(lv), sz(Z["belt"] - 60), sx(lv), sz(0), BLUE, 1.2)
for r in range(9): sbag(BELTS[0][1] + 60 + r * PITCH, Z["belt"])
text(sx(900), sz(Z["belt"] + 120), "buffer belt, top 90, bags flat at 24.5 cm pitch, mouth toward the far wall", BLUE, 9)
sbox(CROSS[1], Z["cross"] - 60, CROSS[3], Z["cross"], BLUE); sbag(CROSS[1] + 37, Z["cross"]); text(sx(CROSS[1] - 20), sz(Z["cross"] + 60), "main", BLUE, 9, "end")
sbox(BAL[1], Z["pan"] - 90, BAL[3], Z["pan"] - 10, BLACK); pen_line(sx(PAN[1]), sz(Z["pan"]), sx(PAN[3]), sz(Z["pan"]), GREEN, 2.0)
pen_line(sx(BAL[1] + 40), sz(Z["pan"] - 90), sx(BAL[1] + 40), sz(0), BLACK, 1.2); pen_line(sx(BAL[3] - 40), sz(Z["pan"] - 90), sx(BAL[3] - 40), sz(0), BLACK, 1.2)
text(sx(BAL[1] - 10), sz(Z["pan"] - 300), "balance on", BLACK, 9, "end"); text(sx(BAL[1] - 10), sz(Z["pan"] - 420), "its own plinth", BLACK, 9, "end")
sbag(PAN_C[1] - BAG_L / 2, Z["pan"])
sbox(FORK_RAIL[1], Z["fork_rail"][0], FORK_RAIL[3], Z["fork_rail"][1], GREEN); text(sx(FORK_RAIL[1]), sz(Z["fork_rail"][1] + 30), "fork slide 105", GREEN, 8, "middle")
sbox(CONV[1], Z["sealer_base"], HEAD[3], Z["sealer_top"], BLUE, 1.6, "4 3"); text(sx(CONV[1] - 30), sz(Z["sealer_top"] + 40), "FR-900 (end-on): belt on the aisle side, head on the table side", BLUE, 9, "end")
pen_line(sx(CONV[1]), sz(Z["conv"]), sx(CONV[3]), sz(Z["conv"]), BLUE, 2.4); text(sx(CONV[1] + 10), sz(Z["conv"] - 40), "belt 90", BLUE, 8)
sbox(BUCKET[1], Z["bucket_floor"], BUCKET[3], Z["bucket_rim"], ORANGE, 2.0); text(sx(BUCKET[1] - 8), sz(Z["bucket_floor"] - 5), "bucket floor 70 / rim 82", ORANGE, 9, "end")
sbox(TABLE[1], Z["table"] - 30, TABLE[3], Z["table"], GREEN, 1.8)
for lv in (TABLE[1] + 60, TABLE[3] - 60): pen_line(sx(lv), sz(Z["table"] - 30), sx(lv), sz(0), GREEN, 1.2)
for r in range(ROWS): pen_rect(sx(TABLE[1] + r * PY + 8), sz(Z["bin_rim"]), sx(TABLE[1] + r * PY + PY - 8), sz(Z["table"]), GREEN, 1.0)
text(sx(TABLE[1] + 200), sz(Z["table"] - 200), "bin table top 55, bin rim 67", GREEN, 10)
sbox(XRAIL[1], Z["xrail"][0], XRAIL[3], Z["xrail"][1], BLACK, 2.2); text(sx(XRAIL[1] - 6), sz(Z["xrail"][1] + 40), "X rail 100-108", BLACK, 9, "end")
sbox(ARM[1], Z["arm"][0], ARM[3], Z["arm"][1], BLACK, 1.6); hatch(sx(ARM[1]), sz(Z["arm"][1]), sx(ARM[3]), sz(Z["arm"][0]), BLUE, 6)
pen_line(sx(CARR_MAX_V), sz(Z["arm"][0]), sx(CARR_MAX_V), sz(Z["hanger"]), BLACK, 1.6)
pen_line(sx(CARR_MAX_V), sz(Z["hanger"]), sx(SEALER_CL), sz(Z["hanger"]), BLACK, 1.6)                       # L-hanger, 530 forward
text(sx(SEALER_CL + 40), sz(Z["hanger"] - 60), "L-hanger 57 forward, ducks under the belt", BLACK, 8)
text(sx(4300), sz(Z["arm"][1] + 40), "Y arm 90-96 sweeps over the bins", BLACK, 9, "middle")
o.append(f'<circle cx="{sx(300):.1f}" cy="{sz(1700):.1f}" r="8" fill="none" stroke="{RED}" stroke-width="1.4"/>')
pen_line(sx(300), sz(1600), sx(300), sz(1000), RED, 1.4); pen_line(sx(300), sz(1000), sx(220), sz(0), RED, 1.4); pen_line(sx(300), sz(1000), sx(380), sz(0), RED, 1.4)
pen_line(sx(300), sz(1450), sx(120), sz(1200), RED, 1.4); pen_line(sx(300), sz(1450), sx(480), sz(1200), RED, 1.4)
text(sx(500), sz(1500), "worker 1.7 m", RED, 9)

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W_PX}" height="{H_PX}" viewBox="0 0 {W_PX} {H_PX}">' + "\n".join(o) + "</svg>")

for d in OUT.values(): os.makedirs(d, exist_ok=True)
fonts.register_font(FONT, r"C:\Windows\Fonts\segoepr.ttf")
p_svg = os.path.join(OUT["svg"], "TR-7_Room_Sketch.svg")
with open(p_svg, "w", encoding="utf-8") as f: f.write(svg)
drawing = svg2rlg(p_svg)
p_pdf = os.path.join(OUT["pdf"], "TR-7_Room_Sketch.pdf")
c = canvas.Canvas(p_pdf, pagesize=(W_PX, H_PX)); renderPDF.draw(drawing, c, 0, 0); c.showPage(); c.save()
doc = fitz.open(p_pdf); pix = doc[0].get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
p_png = os.path.join(OUT["png"], "TR-7_Room_Sketch.png"); pix.save(p_png)
print(f"ok {W_PX}x{H_PX}  bags={BAGS} ({rows_per_lane} rows x {LANES} lanes x {len(BELTS)} belts)  aisle {aisle_w}x{aisle_l}  "
      f"mouth overhang {mouth_overhang:.0f} mm  hanger fwd {HANGER_FWD}  head->sweep {ARM_END_V - HEAD[3]} mm  door->load {door_to_load:.0f}")
