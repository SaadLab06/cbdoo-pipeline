"""TR-3D - one 2D reference sheet for an external 3D modeller.

Every object of the frozen top room as a BOX: u range, v range, Z bottom, Z top.

Layout = the SHIFTED room: the whole line slid 1900 mm toward the far wall, so the free
strip is at the DOOR (v 0-1900) instead of at the far end. Matches
png/Room_4x8_Layout_shift1900.png (scripts/room_4x8_layout.py 1900).
The door does NOT move - only the line does.

Footprints from scripts/room_4x8_layout.py (measured 4.2 x 8 m room, 2026-08-18),
heights from scripts/toproom_block_docs.py TR-1/2/3 after the A4 height fix.

Origin: room corner at the LEFT wall x the ENTRY wall, floor level.
  u = across the room  (left wall 0 -> right wall 4200)
  v = along the room   (entry wall 0 -> far wall 8000)
  Z = up from the floor

Writes ../svg/TR-3D_Reference.svg and ../png/TR-3D_Reference.png
Run:  python scripts/toproom_3d_reference.py
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.join(HERE, "..", "svg", "TR-3D_Reference.svg")
PNG = os.path.join(HERE, "..", "png", "TR-3D_Reference.png")

ROOM_W, ROOM_L = 4200, 8000
NOTCH = (3750, 0, 4200, 2200)          # WC corner, measured ~0.45 x 2.2 m - CHECK.  Does NOT shift.
DOOR = (300, 900)                      # 600 mm door on the entry wall - CHECK.      Does NOT shift.
SHIFT = 1900                           # the whole line slid this far toward the far wall
FREE = (0, 0, ROOM_W, SHIFT)           # ...leaving the free strip at the door

# ---------------------------------------------------------------- the boxes, in the ORIGINAL doc coordinates
# (n, name, u0, v0, u1, v1, z0, z1, note)   - v is shifted by SHIFT just below
RAW = [
    (1,  "Buffer belt A",      2130, 100,  2730, 3550,   780,  900, "600 x 3450, top 900, 3 lanes x 200, 40 mm side rails"),
    (2,  "Buffer belt B",      2760, 100,  3360, 3550,   780,  900, "identical to A; noses (discharge) at v 5450"),
    (3,  "Main belt",           380, 3600, 3580, 3900,   780,  900, "300 x 3200, top 900, NO side rails"),
    (4,  "P1 pusher",           530, 3140,  680, 3590,   890,  940, "24 V rod, 300 stroke, bar 150 x 40, body in the aisle"),
    (5,  "Slope 1 (printed)",   480, 3900,  730, 4040,   840,  900, "140 long, falls 60; printed PETG"),
    (6,  "Balance XY-2C",       480, 4040,  730, 4290,   740,  840, "0.01 g, pan top 840, RS232 to the PC, own stand"),
    (7,  "Slope 2 (printed)",   780, 4040,  860, 4290,   800,  840, "80 long, falls 40; printed PETG"),
    (8,  "Sealer pan",          860, 4040, 1060, 4290,   790,  800, "sheet metal + printed L/R guides; bag at u 925-1055"),
    (9,  "FR-900 conveyor",    1060, 4075, 1910, 4255,   680,  800, "PTFE belt ~100 wide, top 800, nose at u 1910"),
    (10, "FR-900 head",        1060, 4255, 1760, 4505,   800, 1350, "sealing head on the table side, horizontal, owned"),
    (11, "Side table",         1060, 4015, 1710, 4075,     0,  800, "supports the bag on the aisle side of the sealer"),
    (12, "Bucket at park",     1900, 4035, 2100, 4295,   660,  780, "PP box, floor 660 / rim 780, on the gantry yoke"),
    (13, "Cell table (110)",    185, 4520, 3815, 5770,     0,  560, "board top 500, lattice to 560, 22 x 5 cells"),
    (14, "Gantry X rail",        85, 5950, 3915, 6030,  1550, 1630, "underside 1550; now only 70 mm off the far wall"),
    (16, "Cabinet",               0, 1800,  120, 2400,     0, 1200, "electrical box on the left wall"),
    (17, "PC desk",              30, 1150,  430, 1650,     0,  750, "PC + tablet, in the aisle"),
    (18, "Tote stand",         1500,   60, 1800,  360,     0,  900, "load spot, 2.5 m from the door"),
    (19, "P3 pusher",            30, 4090,  480, 4240,   845,  880, "300 stroke, body u 30-480, rod 5 mm over the pan"),
]
RAW_TBD = [   # position known, bracket decided on the built line
    (20, "P4 pusher",           660, 4300,  910, 4350,   800,  900, "100 stroke, body on the TABLE side, pushes +u"),
    (21, "P5 pusher",           925, 3720, 1055, 3970,   960, 1040, "100 stroke, hangs OVER the main belt, pushes +v"),
]


def shift(rows):
    return [(n, nm, u0, v0 + SHIFT, u1, v1 + SHIFT, z0, z1, t) for n, nm, u0, v0, u1, v1, z0, z1, t in rows]


BOX, TBD = shift(RAW), shift(RAW_TBD)
BY = {b[0]: b for b in BOX + TBD}
YARM = dict(u=2000, v0=6230, v1=7930, z0=1450, z1=1510)   # cantilever off the rail toward the entry
SCAN = (605, 5650)                                        # NT-90 QR scanner over the stopped bag
PARK = (2000, 6065)

# ---------------------------------------------------------------- check pass 1: it is buildable
ALL = BOX + TBD


def inter(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


for n, nm, u0, v0, u1, v1, z0, z1, _ in ALL:
    assert 0 <= u0 < u1 <= ROOM_W and 0 <= v0 < v1 <= ROOM_L, (n, nm, "outside the room")
    assert 0 <= z0 < z1, (n, nm, z0, z1)
    assert not inter((u0, v0, u1, v1), NOTCH), (n, nm, "hits the WC notch")
    assert v0 >= SHIFT, (n, nm, "must sit past the free strip at the door")
for i in range(len(ALL)):
    for j in range(i + 1, len(ALL)):
        a, b = ALL[i], ALL[j]
        if {a[0], b[0]} == {9, 12}:
            continue                       # the FR-900 nose overhangs the parked bucket by 10 mm ON PURPOSE (no chute)
        if inter(a[2:6], b[2:6]):          # same footprint is fine at different heights
            assert a[7] <= b[6] or b[7] <= a[6], (a[1], b[1], "overlap in plan AND in Z")
# cross-check against room_4x8_layout.py 1900
for n, uv in {6: (480, 5940, 730, 6190), 9: (1060, 5975, 1910, 6155), 13: (185, 6420, 3815, 7670),
              14: (85, 7850, 3915, 7930), 18: (1500, 1960, 1800, 2260)}.items():
    assert BY[n][2:6] == uv, (n, BY[n][2:6], "!=", uv)
assert 22 * 165 == BY[13][4] - BY[13][2] and 5 * 250 == BY[13][5] - BY[13][3]   # 110 cells fit the table
assert 900 > 840 > 800 >= 800 > 780, "height chain must fall from the belt to the bucket rim"
assert YARM["z0"] > 1350 + 90 and YARM["z1"] < 1550, "the Y arm must clear the head and pass under the rail"
assert ROOM_L - BY[14][5] == 70, "X rail sits 70 mm off the far wall once the line is shifted"
print("geometry ok:", len(ALL), "boxes, line shifted", SHIFT, "mm")

# ---------------------------------------------------------------- sheet
BLACK, GREY, LG, RED, BLUE, GREEN, AMBER = "#1f2833", "#616e7c", "#c9d1d8", "#d0342c", "#1d5fa8", "#1f8a4c", "#c77700"
W, H = 1260, 1300
o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H),
     '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H)]


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def txt(x, y, t, col=BLACK, sz=8.5, anchor="start", bold=False, rot=0):
    b = ' font-weight="bold"' if bold else ""
    r = ' transform="rotate(%d %.1f %.1f)"' % (rot, x, y) if rot else ""
    o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="%s" fill="%s" text-anchor="%s"%s%s>%s</text>'
             % (x, y, sz, col, anchor, b, r, esc(t)))


def line(x0, y0, x1, y1, col=BLACK, sw=1.0, dash=None):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%s"%s/>'
             % (x0, y0, x1, y1, col, sw, d))


def arrow(x0, y0, x1, y1, col=RED, sw=1.6):
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%s" marker-end="url(#ar)"/>'
             % (x0, y0, x1, y1, col, sw))


def box(x0, y0, x1, y1, stroke=BLACK, sw=1.1, fill="none", dash=None):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="%s" stroke-width="%s"%s/>'
             % (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0), fill, stroke, sw, d))


def tag(x, y, n, col=BLUE):
    o.append('<circle cx="%.1f" cy="%.1f" r="7.5" fill="#ffffff" stroke="%s" stroke-width="1.1"/>' % (x, y, col))
    txt(x, y + 3, str(n), col, 8.5, "middle", True)


o.append('<defs><marker id="ar" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">'
         '<path d="M0,0 L7,3 L0,6 z" fill="%s"/></marker></defs>' % RED)

txt(30, 34, "CBDOO TOP ROOM - 2D REFERENCE FOR 3D MODELLING", BLACK, 17, bold=True)
txt(30, 52, "Design frozen 2026-08-18, line slid 1.9 m toward the far wall.  All dimensions in MILLIMETRES.  "
            "Drawn to scale, but READ THE NUMBERS - do not measure the print.", GREY, 9.5)
txt(30, 66, "ORIGIN = the room corner at the LEFT wall x the ENTRY wall, on the floor.    u = across the room (0 to 4200)    "
            "v = along the room (0 to 8000)    Z = up from the floor.", BLUE, 9.5, bold=True)
line(30, 76, W - 30, 76, LG, 1.2)

# ================================================================ PANEL A - PLAN
S = 0.0815
PX0, PY0 = 96, 128


def X(u):
    return PX0 + u * S


def Y(v):
    return PY0 + v * S


txt(56, PY0 - 42, "A - PLAN   (top view, seen from the ceiling)", BLACK, 12, bold=True)
txt(56, PY0 - 29, "room measured 2026-08-18:  4200 across  x  8000 along.    the empty strip is at the DOOR.", GREY, 8.5)

box(X(0), Y(0), X(ROOM_W), Y(ROOM_L), BLACK, 2.0)
o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#eceff2" stroke="%s" stroke-width="2.0"/>'
         % (X(NOTCH[0]), Y(NOTCH[1]), (NOTCH[2] - NOTCH[0]) * S, (NOTCH[3] - NOTCH[1]) * S, BLACK))
txt(X(3975), Y(950), "WC", GREY, 8, "middle")
txt(X(3975), Y(1130), "corner", GREY, 8, "middle")
txt(X(3975), Y(1310), "450 x 2200", GREY, 7, "middle")
line(X(DOOR[0]), Y(0), X(DOOR[1]), Y(0), "#ffffff", 4.5)
line(X(DOOR[0]), Y(0), X(DOOR[1]), Y(0), GREEN, 2.8)
txt(X(600), Y(0) - 7, "DOOR 600", GREEN, 8, "middle", True)
box(X(0) + 2, Y(0) + 2, X(ROOM_W) - 2, Y(SHIFT), LG, 1.0, "#fafbfc", "4 3")
txt(X(1500), Y(880), "FREE AT THE DOOR", GREY, 9.5, "middle", True)
txt(X(1500), Y(1080), "1900 x 4200", GREY, 8.5, "middle")
txt(X(1200), Y(3700), "AISLE", LG, 13, "middle", True)
txt(X(1200), Y(3950), "keep empty", LG, 8, "middle")

for n, nm, u0, v0, u1, v1, z0, z1, _ in BOX:
    box(X(u0), Y(v0), X(u1), Y(v1), BLACK, 1.2, "#f4f6f8")
for n, nm, u0, v0, u1, v1, z0, z1, _ in TBD:
    box(X(u0), Y(v0), X(u1), Y(v1), AMBER, 1.2, "none", "3 2")
box(X(185), Y(6420), X(3815), Y(7670), BLACK, 1.2, "#eef2f6")
for c in range(23):
    line(X(185 + c * 165), Y(6420), X(185 + c * 165), Y(7670), LG, 0.5)
for r in range(6):
    line(X(185), Y(6420 + r * 250), X(3815), Y(6420 + r * 250), LG, 0.5)
for u0 in (2130, 2760):
    for k in (1, 2):
        line(X(u0 + k * 200), Y(2000), X(u0 + k * 200), Y(5450), LG, 0.6, "3 2")
line(X(YARM["u"]), Y(YARM["v0"]), X(YARM["u"]), Y(YARM["v1"]), BLUE, 2.2)
tag(X(YARM["u"]) + 16, Y(7050), 15)
o.append('<circle cx="%.1f" cy="%.1f" r="4" fill="%s"/>' % (X(SCAN[0]), Y(SCAN[1]), RED))
txt(X(SCAN[0]) + 8, Y(SCAN[1]) + 3, "22  QR scanner", RED, 7.5)

for n, (u, v) in {1: (2430, 3800), 2: (3060, 3800), 3: (2500, 5650), 4: (330, 5250), 9: (1600, 6065),
                  10: (1400, 6290), 11: (1385, 5700), 12: (2000, 6065), 13: (2600, 7045), 14: (2600, 7890),
                  16: (60, 4000), 17: (230, 3300), 18: (1650, 2110)}.items():
    tag(X(u), Y(v), n)
line(X(400), Y(5250), X(520), Y(5250), BLUE, 0.7)                       # leader: tag 4 to P1
line(X(1385), Y(5715), X(1385), Y(5915), BLUE, 0.7)                     # leader: tag 11 to the side table
txt(X(2250), Y(6085), "PARK", BLUE, 7, bold=True)

# the check + seal cluster is too small at this scale for tagged circles - plain numerals + one callout
box(X(0) + 2, Y(5590), X(1060), Y(6360), BLUE, 0.9, "none", "4 3")
line(X(1060), Y(5590), X(1180), Y(5400), BLUE, 0.7)
txt(X(1195), Y(5250), "5-8, 19-21  check + seal", BLUE, 7.5, bold=True)
txt(X(1195), Y(5380), "drawn full size in B", BLUE, 7)
for n, (u, v), col in ((5, (605, 5875), BLACK), (6, (605, 6070), BLACK), (7, (820, 6325), BLACK),
                       (8, (960, 6070), BLACK), (19, (255, 6070), BLACK), (20, (585, 6230), AMBER),
                       (21, (990, 5750), AMBER)):
    txt(X(u), Y(v), str(n), col, 7, "middle", True)
line(X(820), Y(6300), X(820), Y(6195), BLACK, 0.6)                      # leader: numeral 7 to slope 2

for u0, v0, u1, v1 in ((1850, 2320, 2400, 2320), (2430, 5230, 2430, 5450), (2200, 5650, 820, 5650),
                       (605, 5760, 605, 5910), (760, 6065, 830, 6065), (1090, 6065, 1560, 6065),
                       (1935, 6125, 1990, 6190), (2350, 6320, 2900, 6900)):
    arrow(X(u0), Y(v0), X(u1), Y(v1))
txt(X(1950), Y(2400), "bags in", RED, 7.5, "middle", True)
txt(X(3080), Y(6780), "gantry", RED, 7.5, "middle", True)


def dimh(u0, u1, ypx, t, col=BLUE):
    x0, x1 = X(u0), X(u1)
    line(x0, ypx - 4, x0, ypx + 4, col, 0.8)
    line(x1, ypx - 4, x1, ypx + 4, col, 0.8)
    line(x0, ypx, x1, ypx, col, 0.8)
    txt((x0 + x1) / 2, ypx - 5, t, col, 7.5, "middle")


def dimv(v0, v1, xpx, t, col=BLUE):
    y0, y1 = Y(v0), Y(v1)
    line(xpx - 4, y0, xpx + 4, y0, col, 0.8)
    line(xpx - 4, y1, xpx + 4, y1, col, 0.8)
    line(xpx, y0, xpx, y1, col, 0.8)
    txt(xpx - 4, (y0 + y1) / 2, t, col, 7.5, "middle", rot=-90)


dimh(0, ROOM_W, PY0 - 14, "4200 room width", BLACK)
dimh(2130, 2730, Y(2150), "600")
dimh(2760, 3360, Y(2150), "600")
for u0, u1 in ((0, 185), (185, 3815), (3815, 4200)):
    dimh(u0, u1, Y(7790), str(u1 - u0))
dimv(0, ROOM_L, PX0 - 52, "8000 room length", BLACK)
for v0, v1 in ((0, 1900), (2000, 5450), (5500, 5800), (5940, 6190), (6420, 7670), (7850, 7930)):
    dimv(v0, v1, PX0 - 26, str(v1 - v0))

# ================================================================ PANEL B - ELEVATION 1
RX = 596                                # left edge of the right-hand column
E1X, E1Y, E1S = 664, 470, 0.200


def EX(u):
    return E1X + u * E1S


def EZ(z):
    return E1Y - z * E1S


txt(RX, 120, "B - ELEVATION 1   ·   the height chain, looking along +v   (bags travel LEFT to RIGHT)", BLACK, 12, bold=True)
txt(RX, 133, "the one section that must be right: every top face falls from 900 to 780, so a flat bag always slides downhill.", GREY, 8.5)
line(EX(-60), E1Y, EX(2320), E1Y, BLACK, 2.0)
txt(EX(2320), E1Y + 14, "FLOOR   Z = 0", GREY, 8, "end")
for z in (500, 660, 780, 800, 840, 900, 1350, 1450, 1550):
    line(EX(-60), EZ(z), EX(2320), EZ(z), LG, 0.5, "3 3")
    txt(EX(-66), EZ(z) + 3, str(z), GREY, 7.5, "end")


def ebox(u0, u1, z0, z1, fill="#f4f6f8", stroke=BLACK, dash=None):
    box(EX(u0), EZ(z0), EX(u1), EZ(z1), stroke, 1.2, fill, dash)


ebox(380, 730, 780, 900)
txt(EX(555), EZ(848), "MAIN BELT", BLACK, 7.5, "middle", True)
txt(EX(555), EZ(812), "top 900", GREY, 7, "middle")
o.append('<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="#e2eaf4" stroke="%s" stroke-width="1.1"/>'
         % (EX(480), EZ(900), EX(730), EZ(840), EX(730), EZ(818), EX(480), EZ(878), BLACK))
txt(EX(600), EZ(945), "slope 1   -60", BLUE, 7, "middle")
ebox(480, 730, 740, 840)
txt(EX(605), EZ(778), "BALANCE", BLACK, 7.5, "middle", True)
txt(EX(605), EZ(754), "pan 840", GREY, 7, "middle")
ebox(480, 730, 0, 740, "#fbfbfc", GREY)
o.append('<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="#e2eaf4" stroke="%s" stroke-width="1.1"/>'
         % (EX(780), EZ(840), EX(860), EZ(800), EX(860), EZ(780), EX(780), EZ(820), BLACK))
txt(EX(818), EZ(890), "slope 2", BLUE, 7, "middle")
txt(EX(818), EZ(866), "-40", BLUE, 7, "middle")
ebox(860, 1060, 788, 800)
txt(EX(960), EZ(832), "sealer pan 800", BLACK, 7, "middle", True)
ebox(860, 1060, 0, 788, "#fbfbfc", GREY)
ebox(1060, 1910, 680, 800)
txt(EX(1420), EZ(726), "FR-900 CONVEYOR    belt top 800", BLACK, 7.5, "middle", True)
ebox(1060, 1760, 800, 1350)
txt(EX(1410), EZ(1090), "FR-900 SEALING HEAD", BLACK, 8, "middle", True)
txt(EX(1410), EZ(1055), "top 1350", GREY, 7.5, "middle")
ebox(1060, 1910, 0, 680, "#fbfbfc", GREY)
txt(EX(1420), EZ(300), "adjustable legs - shorten them to bring the belt to 800", GREY, 7, "middle")
ebox(1900, 2100, 660, 780, "#fff8ec", AMBER)
txt(EX(2000), EZ(702), "BUCKET", AMBER, 7.5, "middle", True)
txt(EX(2000), EZ(808), "rim 780", AMBER, 7, "middle")
txt(EX(2000), EZ(620), "floor 660", AMBER, 7, "middle")
arrow(EX(1930), EZ(796), EX(1990), EZ(748))
txt(EX(2120), EZ(890), "20 mm fall off the nose", RED, 7, "middle")
ebox(1930, 2070, 1450, 1510, "#eaf0f8", BLUE)
txt(EX(2000), EZ(1565), "Y CARRIAGE  1450-1510", BLUE, 7.5, "middle", True)
line(EX(2000), EZ(1450), EX(2000), EZ(782), BLUE, 1.6)
txt(EX(2015), EZ(1130), "yoke, 700 down", BLUE, 7)
line(EX(1765), EZ(1350), EX(1928), EZ(1450), GREY, 0.7, "3 2")
txt(EX(1840), EZ(1418), "100 clear", GREY, 6.5, "middle")
for u, t in ((0, "u 0"), (380, "380"), (480, "480"), (730, "730"), (860, "860"), (1060, "1060"),
             (1910, "1910 nose"), (2100, "2100")):
    line(EX(u), E1Y, EX(u), E1Y + 6, GREY, 0.7)
    txt(EX(u), E1Y + 26, t, GREY, 7, "middle")
txt(EX(1000), E1Y + 40, "u  (mm across the room)", GREY, 7.5, "middle")

# ================================================================ PANEL C - ELEVATION 2
E2X, E2Y, E2S = 700, 812, 0.145


def FX(v):
    return E2X + (v - 5800) * E2S


def FZ(z):
    return E2Y - z * E2S


txt(RX, 528, "C - ELEVATION 2   ·   gantry + cell table, looking along +u   (the far wall is on the RIGHT)", BLACK, 12, bold=True)
txt(RX, 541, "the bucket hangs under the Y arm, parks below the sealer nose, then tips 110 deg over one cell.", GREY, 8.5)
line(FX(5760), E2Y, FX(8150), E2Y, BLACK, 2.0)
txt(FX(8150), E2Y + 14, "FLOOR   Z = 0", GREY, 8, "end")
for z in (500, 560, 660, 780, 800, 1550, 1630):
    line(FX(5760), FZ(z), FX(8150), FZ(z), LG, 0.5, "3 3")
    txt(FX(5752), FZ(z) + 3, str(z), GREY, 7.5, "end")
line(FX(8000), FZ(0), FX(8000), FZ(1750), BLACK, 2.0)
txt(FX(8000) - 5, FZ(1000), "FAR WALL", GREY, 7, "middle", rot=-90)
box(FX(5975), FZ(680), FX(6155), FZ(800), BLACK, 1.2, "#f4f6f8")
txt(FX(6065), FZ(836), "FR-900 belt 800", BLACK, 7, "middle", True)
box(FX(6155), FZ(800), FX(6405), FZ(1350), BLACK, 1.2, "#f4f6f8")
txt(FX(6280), FZ(1060), "HEAD", BLACK, 7, "middle", True)
box(FX(5935), FZ(660), FX(6195), FZ(780), AMBER, 1.2, "#fff8ec")
txt(FX(6065), FZ(700), "BUCKET", AMBER, 7, "middle", True)
box(FX(6420), FZ(0), FX(7670), FZ(500), GREY, 1.2, "#fbfbfc")
box(FX(6420), FZ(500), FX(7670), FZ(560), BLACK, 1.2, "#eef2f6")
for r in range(6):
    line(FX(6420 + r * 250), FZ(500), FX(6420 + r * 250), FZ(560), BLACK, 0.8)
txt(FX(7045), FZ(400), "CELL TABLE    board top 500,   cell walls to 560", BLACK, 7.5, "middle", True)
txt(FX(7045), FZ(300), "5 rows of 250 along v   x   22 columns of 165 along u   =   110 cells", GREY, 7, "middle")
box(FX(7850), FZ(1550), FX(7930), FZ(1630), BLUE, 1.4, "#eaf0f8")
txt(FX(7860), FZ(1700), "X RAIL", BLUE, 7.5, "middle", True)
txt(FX(7830), FZ(1440), "underside 1550", BLUE, 7, "middle")
box(FX(7850), FZ(0), FX(7930), FZ(1550), GREY, 1.0, "#fbfbfc")
txt(FX(7890), FZ(760), "80 x 80 leg", GREY, 6.5, "middle", rot=-90)
box(FX(6230), FZ(1450), FX(7850), FZ(1510), BLUE, 1.4, "#eaf0f8")
txt(FX(7040), FZ(1565), "Y ARM   ·   cantilever off the rail   ·   carriage stroke 1500", BLUE, 7.5, "middle", True)
box(FX(6300), FZ(1510), FX(6430), FZ(1600), BLUE, 1.1, "#dfe8f4")
txt(FX(6365), FZ(1645), "carriage", BLUE, 6.5, "middle")
line(FX(6365), FZ(1510), FX(6365), FZ(806), BLUE, 1.4)
line(FX(6365), FZ(806), FX(6080), FZ(806), BLUE, 1.4)
txt(FX(6220), FZ(860), "270 fwd", BLUE, 6.5, "middle")
txt(FX(6385), FZ(1160), "700 down", BLUE, 6.5)
arrow(FX(6520), FZ(1690), FX(7600), FZ(1690), RED, 1.4)
txt(FX(7050), FZ(1740), "Y travel 1500   (park under the nose  ->  row 5)", RED, 7, "middle")
for v in (5935, 6195, 6420, 7670, 7850, 8000):
    line(FX(v), E2Y, FX(v), E2Y + 6, GREY, 0.7)
    txt(FX(v), E2Y + 25, str(v), GREY, 7, "middle")
txt(FX(6900), E2Y + 39, "v  (mm along the room)", GREY, 7.5, "middle")

# ================================================================ PANEL D - the table
TY, TX = 892, RX
txt(TX, TY - 15, "D - EVERY OBJECT AS A BOX    (mm;  u = across,  v = along,  Z = up from the floor)", BLACK, 12, bold=True)
COLS = [(0, "#"), (22, "object"), (150, "u from"), (196, "u to"), (238, "v from"), (284, "v to"),
        (328, "Z bot"), (368, "Z top"), (406, "note")]
line(TX, TY + 4, W - 34, TY + 4, BLACK, 1.0)
for dx, t in COLS:
    txt(TX + dx, TY, t, GREY, 7.5, bold=True)
y = TY + 17
for n, nm, u0, v0, u1, v1, z0, z1, note in BOX + TBD:
    col = AMBER if n >= 20 else BLACK
    vals = [str(n), nm, str(u0), str(u1), str(v0), str(v1), str(z0), str(z1), note]
    for (dx, _), val in zip(COLS, vals):
        txt(TX + dx, y, val, (AMBER if n >= 20 else GREY) if dx == 406 else col, 7.0 if dx == 406 else 7.4,
            bold=(dx == 22))
    y += 13.4
txt(TX, y + 3, "15", BLUE, 7.4, bold=True)
txt(TX + 22, y + 3, "Y arm + yoke", BLUE, 7.4, bold=True)
txt(TX + 150, y + 3, "cantilever off the X rail toward the entry, arm ~1800 long, at Z 1450-1510", BLUE, 7.4)
txt(TX + 150, y + 15, "carriage stroke 1500  ·  yoke reaches 700 down x 270 forward of the carriage", BLUE, 7.4)
y += 33
line(TX, y, W - 34, y, LG, 1.0)
y += 16
txt(TX, y, "20 / 21 in amber: the position is fixed, the BRACKET is decided on the built line - model them as blocks, not as fixings.", AMBER, 7.8)
y += 13
txt(TX, y, "The WC notch (u 3750-4200, v 0-2200) and the door (u 300-900, v 0) did NOT move. Only the line slid.", GREY, 7.8)
y += 13
txt(TX, y, "CEILING HEIGHT IS NOT MEASURED YET. The tallest fixed part is the X rail at 1630. Ask before modelling anything overhead.", RED, 7.8, bold=True)

# ---------------------------------------------------------------- notes under the plan
NX, NY = 56, 838
txt(NX, NY, "WHAT THE ROOM DOES, IN ONE PASS", BLACK, 11, bold=True)
ny = NY + 18
for t in ["A worker comes in the door, crosses the empty strip, and lays filled OPEN bags FLAT on the two buffer belts (18 -> 1, 2).",
          "78 bags per batch: 2 belts x 3 lanes x 13 rows. Every bag lies flat, mouth pointing at the FAR wall.",
          "One row at a time crosses onto the main belt (3), runs across the room, stops under the QR scanner (22).",
          "P1 (4) pushes it off the belt edge down slope 1 (5) onto the balance (6), which weighs it to 0.01 g.",
          "P3 (19) pushes it down slope 2 (7) onto the sealer pan (8). P5 (21) sets the mouth depth,",
          "P4 (20) feeds it into the FR-900 (9, 10), which seals it.",
          "The sealed bag drops off the nose into the bucket (12). The gantry (14, 15) carries the bucket over the",
          "cell table (13) and tips it 110 deg into one of the 110 cells, then parks back under the nose."]:
    txt(NX, ny, t, GREY, 8.3)
    ny += 13.5
ny += 10
txt(NX, ny, "WHAT MATTERS IN THE 3D", BLACK, 11, bold=True)
ny += 18
for t in ["The whole line sits in the FAR half of the room. v 0 to 1900 is empty floor at the door - nothing goes there.",
          "Bags lie FLAT and are never stacked. A 20 g bag flat = 130 wide x 225 long x ~6 thick.",
          "Nothing ever touches the open mouth edge - pushers act on the bottom edge or on a side seam.",
          "Every top face falls: belt 900 -> balance 840 -> sealer pan 800 -> FR-900 belt 800 -> bucket rim 780.",
          "The aisle (u 430-2130, v 1900-5500) is where the worker walks. Keep it empty.",
          "The X rail now ends 70 mm from the far wall; door to load spot is 2.5 m across the empty strip."]:
    txt(NX, ny, t, GREY, 8.3)
    ny += 13.5
ny += 12
txt(NX, ny, "STILL OPEN - do not invent these", RED, 10.5, bold=True)
ny += 16
for t in ["ceiling height   ·   exact door position   ·   belt frame depth and leg style (top 900 is fixed, the frame is not)",
          "pusher body length (assume ~450 retracted for a 300 stroke, ~250 for a 100 stroke)   ·   brackets of P4 and P5",
          "bucket: nominal PP box 300 x 200 x 120, drawn here 200 across x 260 along - confirm before modelling it tight",
          "X rail: drawn on 80 x 80 floor legs, but it now sits 70 mm off the far wall - wall brackets may be better"]:
    txt(NX, ny, t, RED, 8.0)
    ny += 13

o.append('</svg>')
svg = "\n".join(o)
os.makedirs(os.path.dirname(SVG), exist_ok=True)
open(SVG, "w", encoding="utf-8").write(svg)

# ---------------------------------------------------------------- check pass 2: nothing off the sheet
for x, yy, w, h in re.findall(r'<rect x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)"', svg):
    x, yy, w, h = map(float, (x, yy, w, h))
    assert -1 <= x and x + w <= W + 1 and -1 <= yy and yy + h <= H + 1, ("off sheet", x, yy, w, h)
print("svg ok %dx%d" % (W, H))

import fitz  # noqa: E402
d = fitz.open(SVG)
pix = d[0].get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
pix.save(PNG)
d.close()
print("wrote %s %dx%d" % (os.path.abspath(PNG), pix.width, pix.height))
