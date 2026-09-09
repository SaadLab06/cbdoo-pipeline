"""Top-room layout for the REAL room measured 2026-08-18: ~4.2 x 8.0 m, entry (60 cm door) at the
top-left of the short wall, a ~0.45 x 2.2 m notch (WC corner) at the top-right.

Same frozen flow as the docs (mouth toward the far wall, panel A of Bag_Mouth_Path.png), only:
  - buffer belts stretched 2450 -> 3450 (the room allows it): 3 lanes x 13 rows = 39 / belt, 78 / batch
    (3 lanes DECIDED 2026-08-18: 4 lanes x 150 left 5 mm round a 130 mm bag once 20 mm dividers are in)
  - everything after the belts shifted +1000 in v; ~1.9 m stays free at the far end
  - the width is 4200 not 4000: all u values kept, the extra 200 mm is a strip along the right wall

Writes ../svg/Room_4x8_Layout.svg and ../png/Room_4x8_Layout.png
Run:  python scripts/room_4x8_layout.py
"""
import math
import os
import re
import sys

# optional: slide the whole line toward the far wall to free the door side, e.g.  python scripts/room_4x8_layout.py 1900
SHIFT = int(sys.argv[1]) if len(sys.argv) > 1 else 0
SUF = f"_shift{SHIFT}" if SHIFT else ""
HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.join(HERE, "..", "svg", f"Room_4x8_Layout{SUF}.svg")
PNG = os.path.join(HERE, "..", "png", f"Room_4x8_Layout{SUF}.png")

# ---------------------------------------------------------------- room (mm): u across 0..4200 (left wall 0), v along 0..8000 (entry wall 0)
ROOM_W, ROOM_L = 4200, 8000
NOTCH = (3750, 0, 4200, 2200)          # WC corner, top-right - measured ~45 cm x ~2.2 m, CHECK
DOOR = (300, 900)                      # 60 cm door on the entry wall, left part - CHECK exact place
BAG_W, BAG_L = 130, 225
BELT_LEN = 3450
BELTS = [(2130, 100, 2730, 100 + BELT_LEN), (2760, 100, 3360, 100 + BELT_LEN)]   # 2 buffer belts, 3 lanes each
LANES, PITCH = 3, BAG_L + 20
LANE_W = 600 // LANES                                                             # 200: 130 bag + 70 slack (57 with 20 mm dividers)
ROWS = (BELT_LEN - 240) // PITCH
CROSS = (380, 3600, 3580, 3900)        # main belt 300 x 3200 (was 3600; two belts end at u 3360), runs toward u = 0
P1 = (530, 3140, 680, 3590)            # bar 150 wide over the stopped bag (u 540-670), body ~450 in the aisle
PAN = (480, 4040, 730, 4290)           # +100 vs first draft: P3's ~450 mm body fits between the wall and the pan
PLATE = (780, 4040, 1060, 4290)        # slope 2 (780-860) + sealer pan (860-1060); P4 body on the table side, P5 hangs over the main belt
CONV = (1060, 4075, 1910, 4255)        # FR-900 belt, aisle side
HEAD = (1060, 4255, 1760, 4505)        # FR-900 head + bands, table side; band line = v 4255
SIDE_TABLE = (1060, 4015, 1710, 4075)
NOSE_U = 1910
BUCKET = (1900, 4035, 2100, 4295)
TABLE = (185, 4520, 3815, 5770)        # 22 x 5 cells (60 mm lattice), 165 x 250 pitch, board top 500
XRAIL = (85, 5950, 3915, 6030)         # X rail on floor legs behind the table, underside 1550 (Y 1500 reach fix, 2026-08-18)
FREE = (0, 6100, 4200, 8000)
CABINET = (0, 1800, 120, 2400)
PC = (30, 1150, 430, 1650)
TOTE = (1500, 60, 1800, 360)           # tote stand 1.5, at the load spot
LOAD = (1900, 200)

def _sh(r):
    return (r[0], r[1] + SHIFT, r[2], r[3] + SHIFT)

if SHIFT:
    BELTS = [_sh(b) for b in BELTS]
    CROSS, P1, PAN, PLATE, CONV, HEAD, SIDE_TABLE, BUCKET, TABLE, XRAIL, CABINET, PC, TOTE = map(
        _sh, (CROSS, P1, PAN, PLATE, CONV, HEAD, SIDE_TABLE, BUCKET, TABLE, XRAIL, CABINET, PC, TOTE))
    LOAD = (LOAD[0], LOAD[1] + SHIFT)
    FREE = (0, 0, ROOM_W, SHIFT)                       # the free strip is now at the door
    TAIL = XRAIL[3]

# ---------------------------------------------------------------- verification pass 1: geometry
def inter(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

def inside(a, b=(0, 0, ROOM_W, ROOM_L)):
    return b[0] <= a[0] and b[1] <= a[1] and a[2] <= b[2] and a[3] <= b[3]

FIXED = dict(belt1=BELTS[0], belt2=BELTS[1], cross=CROSS, p1=P1, pan=PAN, plate=PLATE, conv=CONV, head=HEAD,
             side=SIDE_TABLE, bucket=BUCKET, table=TABLE, xrail=XRAIL, cabinet=CABINET, pc=PC, tote=TOTE)
for n, r in FIXED.items():
    assert inside(r), (n, r)
    assert not inter(r, NOTCH), (n, "hits the notch")
names = list(FIXED)
for i in range(len(names)):
    for j in range(i + 1, len(names)):
        a, b = names[i], names[j]
        if {a, b} == {"conv", "bucket"}:
            continue          # the FR-900 nose overhangs the parked bucket by 10 mm on purpose (no chute)
        assert not inter(FIXED[a], FIXED[b]), (a, b)
aisle_w = BELTS[0][0] - PC[2]                     # 1700
aisle_l = CROSS[1]                                # 3600
assert aisle_w >= 1500 and aisle_l >= 2000, (aisle_w, aisle_l)
door_to_load = math.hypot(LOAD[0] - (DOOR[0] + DOOR[1]) / 2, LOAD[1])
assert door_to_load < (2000 if not SHIFT else 4500), door_to_load
assert 22 * 165 <= TABLE[2] - TABLE[0] and 5 * 250 <= TABLE[3] - TABLE[1]
BAGS_BELT = LANES * ROWS
BATCH = BAGS_BELT * len(BELTS)
assert BATCH <= 110, BATCH
FREE_L = FREE[3] - FREE[1]
if SHIFT:
    assert XRAIL[3] <= ROOM_L - 50, "rail must clear the far wall"
print(f"rows/belt {ROWS}, bags/belt {BAGS_BELT}, batch {BATCH}, aisle {aisle_w}x{aisle_l}, door->load {door_to_load:.0f}, free {FREE_L} mm at the far end")

# ---------------------------------------------------------------- drawing
S = 0.105
LM, TM = 60, 90
PW, PH = int(ROOM_W * S), int(ROOM_L * S)        # 441 x 840
NW = 470                                          # notes column
W = LM + PW + 40 + NW + 30
H = TM + PH + 60
BLACK, GREY, LG, RED, BLUE, GREEN, AMBER = "#1f2833", "#616e7c", "#c9d1d8", "#d0342c", "#1d5fa8", "#1f8a4c", "#c77700"
o = []
bags = []


def esc(t): return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
def X(u): return LM + u * S
def Y(v): return TM + v * S


def rect(r, stroke=BLACK, sw=1.2, fill="none", dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o.append(f'<rect x="{X(r[0]):.1f}" y="{Y(r[1]):.1f}" width="{(r[2]-r[0])*S:.1f}" height="{(r[3]-r[1])*S:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')


def text(u, v, t, col=BLACK, sz=8, anchor="start", bold=False, rot=0):
    w = ' font-weight="bold"' if bold else ""
    r = f' transform="rotate({rot} {X(u):.1f} {Y(v):.1f})"' if rot else ""
    o.append(f'<text x="{X(u):.1f}" y="{Y(v):.1f}" font-size="{sz}" fill="{col}" text-anchor="{anchor}"{w}{r}>{esc(t)}</text>')


def line(u0, v0, u1, v1, col=BLACK, sw=1.0, dash=None, arrow=False):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    m = f' marker-end="url(#ah-{col[1:]})"' if arrow else ""
    o.append(f'<line x1="{X(u0):.1f}" y1="{Y(v0):.1f}" x2="{X(u1):.1f}" y2="{Y(v1):.1f}" stroke="{col}" stroke-width="{sw}"{d}{m}/>')


def dim_h(v, u0, u1, label, off=0):
    line(u0, v, u1, v, GREY, 0.7); line(u0, v - 60, u0, v + 60, GREY, 0.7); line(u1, v - 60, u1, v + 60, GREY, 0.7)
    text((u0 + u1) / 2, v - 40 + off, label, GREY, 7.5, "middle")


def dim_v(u, v0, v1, label):
    line(u, v0, u, v1, GREY, 0.7); line(u - 60, v0, u + 60, v0, GREY, 0.7); line(u - 60, v1, u + 60, v1, GREY, 0.7)
    text(u + 45, (v0 + v1) / 2, label, GREY, 7.5, "middle", rot=90)


def bag(u0, v0, label=""):
    """flat bag, mouth = +v edge (toward the far wall) in red, product dot near the bottom"""
    u1, v1 = u0 + BAG_W, v0 + BAG_L
    bags.append((u0, v0, u1, v1))
    rect((u0, v0, u1, v1), BLACK, 1.0, "#ffffff")
    o.append(f'<line x1="{X(u0):.1f}" y1="{Y(v1):.1f}" x2="{X(u1):.1f}" y2="{Y(v1):.1f}" stroke="{RED}" stroke-width="2.8"/>')
    o.append(f'<circle cx="{X((u0+u1)/2):.1f}" cy="{Y(v0+35):.1f}" r="1.8" fill="{GREY}"/>')
    if label:
        o.append(f'<circle cx="{X(u0-60):.1f}" cy="{Y(v0+BAG_L/2):.1f}" r="7" fill="{BLUE}"/>')
        o.append(f'<text x="{X(u0-60):.1f}" y="{Y(v0+BAG_L/2)+3:.1f}" font-size="8" fill="#fff" text-anchor="middle" font-weight="bold">{label}</text>')


o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif">')
o.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/><defs>')
for c in (BLACK, BLUE, AMBER, GREEN, RED, GREY):
    o.append(f'<marker id="ah-{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>')
o.append('</defs>')
o.append(f'<text x="{LM}" y="28" font-size="15" font-weight="bold" fill="{BLACK}">Top room as measured: ~4.2 x 8.0 m  -  same flow, longer buffer belts  -  top view, entry wall at the top</text>')
o.append(f'<text x="{LM}" y="46" font-size="9.5" fill="{GREY}">1 grid step = 1 m. Bags lie flat, red edge = the open mouth, always toward the far wall. Numbers 1-8 = the same bag on its way. Values are the doc coordinates, shifted +1.0 m after the belts.</text>')
o.append(f'<text x="{LM}" y="61" font-size="9.5" fill="{RED}">CHECK on site: the notch size (~0.45 x 2.2 m), where the 60 cm door really is, and the wall behind the notch (WC).</text>')

# grid, room, notch, door
for k in range(0, ROOM_L + 1, 1000):
    line(0, k, ROOM_W, k, "#eceff2", 0.6)
for k in range(0, ROOM_W + 1, 1000):
    line(k, 0, k, ROOM_L, "#eceff2", 0.6)
rect((0, 0, ROOM_W, ROOM_L), BLACK, 2.0)
rect(NOTCH, BLACK, 2.0, "#e9e9e9")
for k in range(0, 2200, 200):    # hatch
    line(NOTCH[0], k, NOTCH[2], k + 450 if k + 450 <= 2200 else 2200, GREY, 0.5)
text(NOTCH[0] - 30, 1100, "notch ~0.45 x 2.2 m (WC corner) - out of the room", GREY, 7.5, "end", rot=-90)
o.append(f'<line x1="{X(DOOR[0]):.1f}" y1="{Y(0):.1f}" x2="{X(DOOR[1]):.1f}" y2="{Y(0):.1f}" stroke="#ffffff" stroke-width="4"/>')
line(DOOR[0], 0, DOOR[0], -520, GREY, 0.8); text((DOOR[0] + DOOR[1]) / 2, -140, "door 60 cm (entry)", GREY, 8, "middle")
text(ROOM_W / 2, ROOM_L + 200, "FAR WALL", GREY, 8.5, "middle")
text(-140, ROOM_L / 2, "LEFT WALL", GREY, 8.5, "middle", rot=-90)
text(ROOM_W + 140, ROOM_L / 2, "RIGHT WALL", GREY, 8.5, "middle", rot=90)

# cabinet, PC, tote, worker
rect(CABINET, GREY, 0.8, "#eef1f4"); text(CABINET[2] + 60, CABINET[1] + 350, "cabinet", GREY, 7.5)
rect(PC, GREY, 0.8, "#eef1f4"); text(PC[0] + 120, PC[1] + 280, "PC + screen", GREY, 7.5)
rect(TOTE, GREY, 0.8, "#f5f5f5"); text(TOTE[0] - 30, TOTE[1] + 180, "tote stand", GREY, 7, "end")
o.append(f'<circle cx="{X(LOAD[0]):.1f}" cy="{Y(LOAD[1]):.1f}" r="7" fill="none" stroke="{GREEN}" stroke-width="1.6"/>')
o.append(f'<circle cx="{X(LOAD[0]):.1f}" cy="{Y(LOAD[1]):.1f}" r="2.2" fill="{GREEN}"/>')
text(LOAD[0] - 20, LOAD[1] + 380, "WORKER loads here,", GREEN, 8, "end", bold=True)
text(LOAD[0] - 20, LOAD[1] + 500, "faces the far wall, belts on the right", GREEN, 7, "end")
line((DOOR[0] + DOOR[1]) / 2, 120, LOAD[0] - 120, LOAD[1] - 20, GREEN, 0.9, "4 3", True)
text(1000, 320 + SHIFT / 2, f"{door_to_load/1000:.1f} m", GREEN, 7)

# buffer belts
for i, b in enumerate(BELTS):
    rect(b, BLACK, 1.2, "#eef4fb")
    for k in range(1, LANES):
        line(b[0] + k * LANE_W, b[1], b[0] + k * LANE_W, b[3], "#8a949e", 1.1)   # 20x20 profile dividers
    text(b[0] + 300, b[1] + 1400, f"BUFFER BELT {i+1}   600 x {BELT_LEN}", BLACK, 8, "middle", bold=True, rot=-90)
    text(b[0] + 300 + 110, b[1] + 1400, f"{LANES} lanes x {ROWS} rows = {BAGS_BELT} bags", GREY, 7.5, "middle", rot=-90)
    line(b[0] + 300, b[1] + 2300, b[0] + 300, b[1] + 2800, BLUE, 1.2, arrow=True)
    text(b[0] + 300 + 100, b[1] + 2550, "runs", BLUE, 7, "middle", rot=-90)
text(3420, BELTS[0][1] + 1100, "free strip 0.84 m", GREY, 7, rot=-90)
# main belt
rect(CROSS, BLACK, 1.2, "#eef4fb")
text(2000, CROSS[3] - 100, "MAIN BELT 300 x 3200  runs ->  toward u = 0", BLACK, 8, bold=True)
line(2150, CROSS[1] + 150, 1650, CROSS[1] + 150, BLUE, 1.4, arrow=True)
line(CROSS[0], CROSS[1] - 30, CROSS[0], CROSS[3] + 30, BLACK, 3)
text(CROSS[0] - 30, CROSS[1] - 70, "end stop + PE3, NT-90 above", GREY, 7)
# P1, pan, plate, sealer, bucket
rect(P1, AMBER, 1.2, "#fff4e0"); text(P1[0] - 30, P1[1] - 40, "P1", AMBER, 8, bold=True)
rect(PAN, BLACK, 1.1, "#f3f7f3"); text(PAN[0] - 30, PAN[1] + 130, "balance", GREY, 7, "end"); text(PAN[0] - 30, PAN[1] + 230, "(slope 1)", GREY, 7, "end")
rect(PLATE, GREY, 0.9, "#f5f5f5"); text(PLATE[0] + 20, PLATE[1] - 50, "slope 2 / pan   P3 ->  P4 ->", GREY, 7)
rect(SIDE_TABLE, GREY, 0.7, "#f5f5f5")
rect(CONV, BLACK, 1.2, "#eef4fb"); text(CONV[0] + 30, CONV[1] + 120, "FR-900 belt ->", BLACK, 7.5, bold=True)
rect(HEAD, BLACK, 1.2, "#fde9e7"); text(HEAD[0] + 30, HEAD[1] + 150, "FR-900 head + bands", RED, 7.5, bold=True)
line(HEAD[0], HEAD[1], HEAD[2], HEAD[1], RED, 2.2, "6 3"); text(HEAD[2] + 30, HEAD[1] + 30, "band line", RED, 7)
rect(BUCKET, BLACK, 1.0, "#f3f3f3"); text(BUCKET[2] + 40, BUCKET[1] + 150, "nose -> bucket (parked)", GREY, 7)
# table, rail, free zone
rect(TABLE, GREY, 1.0, "#f7f7f7")
for c in range(22):
    for r in range(5):
        u0 = TABLE[0] + 15 + c * 165; v0 = TABLE[1] + 8 + r * 250
        rect((u0, v0, u0 + 150, v0 + 235), LG, 0.4, "#ffffff")
text(TABLE[0] + 1815, TABLE[1] + 660, "CELL TABLE  22 x 5 = 110 cells (60 mm lattice)", BLACK, 9, "middle", bold=True)
rect(XRAIL, BLACK, 1.2, "#e9e9e9"); text(XRAIL[0] + 1900, XRAIL[1] - 60, "X rail 3.6 m on legs, Y arm 1.2 m reaches the bucket", GREY, 7.5, "middle")
line(BUCKET[0] + 100, XRAIL[1], BUCKET[0] + 100, BUCKET[3] + 20, GREY, 0.8, "3 3", True)
rect(FREE, GREEN, 1.0, "#f2faf4", "6 4")
if SHIFT:
    text(2450, FREE[1] + 900, f"FREE AT THE DOOR  ~{FREE_L/1000:.1f} m x 4.2 m", GREEN, 11, "middle", bold=True)
    text(2450, FREE[1] + 1150, "storage / rework table / totes - the whole line slid toward the far wall", GREEN, 7.5, "middle")
else:
    text(ROOM_W / 2, FREE[1] + 900, f"FREE  ~{FREE_L/1000:.1f} m x 4.2 m", GREEN, 11, "middle", bold=True)
    text(ROOM_W / 2, FREE[1] + 1150, "tote staging, room to grow (2nd sealer line, more cells)", GREEN, 7.5, "middle")

# the bag on its way (mouth toward the far wall)
for r in range(2):
    for k in range(LANES):
        bag(BELTS[0][0] + 35 + k * LANE_W, BELTS[0][1] + 50 + r * PITCH, "1" if (r == 0 and k == 0) else "")
bag(BELTS[0][0] + 35, BELTS[0][3] - 225, "2")
line(BELTS[0][0] + 100, BELTS[0][3] + 5, BELTS[0][0] + 100, CROSS[1] + 20, BLUE, 1.0, arrow=True)
bag(1560, CROSS[1] + 37, "3")
bag(540, CROSS[1] + 37, "4")           # stopped against the stop face at u 540
line(605, CROSS[1], 605, PAN[1] - 60, AMBER, 1.5, arrow=True)
bag(540, PAN[1] + 12, "6")
bag(925, PLATE[1] + 12, "7")           # rests against the lip at the FR-900 edge
bag(1400, HEAD[1] - BAG_L, "8")
line(NOSE_U + 5, (CONV[1] + CONV[3]) / 2, BUCKET[0] + 90, (CONV[1] + CONV[3]) / 2, BLUE, 1.0, arrow=True)

# dimensions
dim_h(-350, 0, ROOM_W, "4.2 m")
dim_v(ROOM_W + 330, 0, ROOM_L, "8.0 m")
dim_v(ROOM_W + 190, BELTS[0][1], BELTS[0][3], f"belts {BELT_LEN/1000:.2f} m")
dim_v(ROOM_W + 190, CROSS[1], HEAD[3], "sealer row 0.9 m")
dim_v(ROOM_W + 190, TABLE[1], XRAIL[3], "table + rail 1.5 m")
dim_v(ROOM_W + 190, FREE[1], FREE[3], f"free {FREE_L/1000:.1f} m")
dim_h(-200, 0, BELTS[0][0], "aisle 2.1 m", 0)

# notes column
nx = LM + PW + 40
def note(y, t, col=BLACK, sz=9, bold=False):
    w = ' font-weight="bold"' if bold else ""
    o.append(f'<text x="{nx}" y="{y}" font-size="{sz}" fill="{col}"{w}>{esc(t)}</text>')

y = TM + 4
note(y, "What changed vs the 4 x 5 m plan", BLACK, 11, True); y += 18
for t in ([f"- WHOLE LINE SLID {SHIFT/1000:.1f} m toward the far wall: the free strip is at the door.",
           f"  Door -> load spot {door_to_load/1000:.1f} m (was 1.3). Nothing rotated, nothing re-dimensioned."] if SHIFT else []) + [
    "- Buffer belts 2450 -> 3450 mm (same seller, same order form).",
    "- 3 lanes x 200 mm with 20x20 dividers (4 lanes left 5 mm round the bag).",
    f"  {LANES} lanes x {ROWS} rows = {BAGS_BELT} bags / belt, {BATCH} per batch on 2 belts (110 cells: ok).",
    "- Everything after the belts moves 1.0 m further along the room.",
    "- Room is 4.2 wide, plan was 4.0: all u values kept, 0.84 m strip",
    "  stays free along the right wall (belt 3 would fit there - still no).",
    "- Notch (WC corner) is at the entry-right: nothing of ours is there.",
    "- ~1.9 m x 4.2 m free at the far end.",
]:
    note(y, t, BLACK, 8.5); y += 13
y += 8
note(y, "Batch numbers for this room", BLACK, 11, True); y += 18
rows = [
    ("", "4 lanes (rejected)", "3 lanes (drawn)"),
    ("bags / belt", "52", f"{BAGS_BELT}"),
    ("bags / batch (2 belts)", "104", f"{BATCH}"),
    ("lay the bags (3.5 s each)", "6.1 min", f"{BATCH*3.5/60:.1f} min"),
    ("top room runs it alone (5.5 s/bag)", "9.5 min", f"{BATCH*5.5/60:.1f} min"),
    ("your time upstairs / batch", "~8 min", "~7 min"),
    ("trips for a 300-bag day", "2.9", f"{300/BATCH:.1f}"),
]
for i, (a, b, c) in enumerate(rows):
    bold = i == 0
    o.append(f'<text x="{nx}" y="{y}" font-size="8.5" fill="{BLACK}"{" font-weight=\"bold\"" if bold else ""}>{esc(a)}</text>')
    o.append(f'<text x="{nx+205}" y="{y}" font-size="8.5" fill="{GREY}"{" font-weight=\"bold\"" if bold else ""}>{esc(b)}</text>')
    o.append(f'<text x="{nx+300}" y="{y}" font-size="8.5" fill="{GREEN}"{" font-weight=\"bold\"" if bold else ""}>{esc(c)}</text>')
    y += 13
y += 8
note(y, "Bags per hour, 1 worker (filling downstairs sets it)", BLACK, 11, True); y += 18
for a, b, c in [("fill 10 s/bag", f"{60/((BATCH*10/60)+7)*BATCH:.0f} /h", f"batch cycle {BATCH*10/60+7:.0f} min"),
                ("fill 15 s/bag", f"{60/((BATCH*15/60)+7)*BATCH:.0f} /h", f"batch cycle {BATCH*15/60+7:.0f} min"),
                ("fill 20 s/bag", f"{60/((BATCH*20/60)+7)*BATCH:.0f} /h", f"batch cycle {BATCH*20/60+7:.0f} min")]:
    o.append(f'<text x="{nx}" y="{y}" font-size="8.5" fill="{BLACK}">{esc(a)}</text>')
    o.append(f'<text x="{nx+120}" y="{y}" font-size="8.5" fill="{GREEN}" font-weight="bold">{esc(b)}</text>')
    o.append(f'<text x="{nx+205}" y="{y}" font-size="8.5" fill="{GREY}">{esc(c)}</text>')
    y += 13
note(y + 4, "Top room capacity if fed non-stop: ~650 bags/h. It never is.", GREY, 8); y += 24
note(y, "Belt enquiry: Belt A 3450, 40 mm rails + 2 dividers (3 lanes x 200); Belt B 3200 NO rails.", RED, 9, True); y += 14
note(y, "Crates ~3.7 m (belt) / ~3.9 m (gantry X): check the staircase and the 60 cm door.", RED, 8.5); y += 13
note(y, "Main belt 3200 (was 3600): two belts end at u 3360. Door switch back on the list.", GREY, 8.5)

o.append('</svg>')
svg = "\n".join(o)
os.makedirs(os.path.dirname(SVG), exist_ok=True)
open(SVG, "w", encoding="utf-8").write(svg)

# ---------------------------------------------------------------- verification pass 2: bags + svg
hosts = [BELTS[0]] * (2 * LANES + 1) + [CROSS, CROSS, PAN, PLATE, (SIDE_TABLE[0], SIDE_TABLE[1], CONV[2], HEAD[3])]
# every belt bag sits inside its own 200 mm lane with >= 20 mm to each divider
for bg in bags[:2 * LANES + 1]:
    lane = (bg[0] - BELTS[0][0]) // LANE_W
    l0 = BELTS[0][0] + lane * LANE_W
    assert bg[0] - l0 >= 20 and (l0 + LANE_W) - bg[2] >= 20, (bg, lane)
assert len(bags) == len(hosts)
for bg, h in zip(bags, hosts):
    assert inside(bg, h), (bg, h)
assert bags[-1][3] == HEAD[1], "bag 8 mouth must sit on the band line"
for x, yy, w, h in re.findall(r'<rect x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)"', svg):
    x, yy, w, h = map(float, (x, yy, w, h))
    assert -1 <= x and x + w <= W + 1 and -1 <= yy and yy + h <= H + 1, (x, yy, w, h)
print(f"svg ok {W}x{H}, {len(bags)} bags")

import fitz  # noqa: E402
d = fitz.open(SVG)
pix = d[0].get_pixmap(matrix=fitz.Matrix(2.4, 2.4), alpha=False)
pix.save(PNG); d.close()
print(f"wrote {os.path.abspath(PNG)} {pix.width}x{pix.height}")
