"""Zone E - the expedition (shipping) table, in the free strip at the door.

Same frame as scripts/room_4x8_layout.py:  u = across the room (0 left wall .. 4200 right),
v = along the room (0 entry wall .. 8000 far wall).  With the line slid 1900 toward the far
wall (`python scripts/room_4x8_layout.py 1900`) the strip v 0..1900 is free - that is zone E.

One straight bench, work runs RIGHT -> LEFT because the operator pivots off the trolley on
his right.  No second bench: the trolley top shelf IS the bin bench.

Writes ../svg/E_Expedition_Layout.svg and ../png/E_Expedition_Layout.png
Run:  python scripts/expedition_layout.py
"""
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.join(HERE, "..", "svg", "E_Expedition_Layout.svg")
PNG = os.path.join(HERE, "..", "png", "E_Expedition_Layout.png")

# ---------------------------------------------------------------- givens (mm), from room_4x8_layout.py
ROOM_W = 4200
ZONE_V = 1900                          # free strip depth at the door (the 1900 line shift)
NOTCH = (3750, 0, 4200, 2200)          # WC corner - out of the room
DOOR = (300, 900)                      # 60 cm door on the entry wall
TOTE = (1500, 1960, 1800, 2260)        # tote stand at the load spot, just past zone E

# ---------------------------------------------------------------- the station
AISLE = (300, 0, 1300, ZONE_V)         # 1000 clear: door -> rest of the room, trolley passes
BENCH = (1400, 0, 3700, 700)           # 2300 x 700, top at 900 AFL, against the entry wall
SHELF = (2900, 0, 3700, 300)           # wall shelf 300 deep, underside 1500 AFL; stops
                                       # short of the photo zone so the camera boom has clear air
TROLLEY = (3100, 1000, 3700, 1900)     # 600 x 900, 3 shelves, top shelf at 900 = bench height
SACK = (1450, 900, 2050, 1500)         # carrier sack on a castor frame, 600 x 600

# bench stations, right -> left, as (u0, u1, name)
STATIONS = [(3300, 3700, "1 SCAN BIN"), (2900, 3300, "2 MAILER"),
            (2300, 2900, "3 PHOTO"), (1700, 2300, "4 LABEL + SEAL"),
            (1400, 1700, "5 DONE")]
MAT = (2320, 150, 2880, 500)           # photo mat 560 x 350 - matches the camera frame below
SCANNER = (3450, 60, 3570, 180)        # presentation scanner on a gooseneck, back edge
PRINTER = (1750, 30, 2070, 260)        # 4x6 thermal label printer, back edge
TABLET = (2500, 20, 2860, 90)          # tablet on an arm, screen ~1350 AFL

CAM_H = 650                            # lens height above the BENCH TOP = 1550 AFL
CAM_HFOV = 65.0                        # typical 1080p UVC webcam


# ---------------------------------------------------------------- pass 1: does it fit
def inter(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def inside(a, b):
    return a[0] >= b[0] and a[1] >= b[1] and a[2] <= b[2] and a[3] <= b[3]


ZONE = (0, 0, ROOM_W, ZONE_V)
for n, r in (("bench", BENCH), ("shelf", SHELF), ("trolley", TROLLEY),
             ("sack", SACK), ("aisle", AISLE)):
    assert inside(r, ZONE), (n, "leaves zone E")
    assert not inter(r, NOTCH), (n, "hits the WC notch")
    assert n == "aisle" or r[0] >= DOOR[1] + 400 or r[2] <= DOOR[0] - 100, (n, "in the door swing")
for n, r in (("bench", BENCH), ("trolley", TROLLEY), ("sack", SACK)):
    assert not inter(r, AISLE), (n, "blocks the 1000 mm aisle")
assert not inter(TROLLEY, SACK) and not inter(BENCH, TROLLEY) and not inter(BENCH, SACK)
assert not inter(TROLLEY, TOTE), "trolley fouls the tote stand at the load spot"
assert inside(MAT, BENCH) and inside(SCANNER, BENCH) and inside(PRINTER, BENCH)
for u0, u1, nm in STATIONS:                       # stations tile the bench, no gaps, no overlap
    assert BENCH[0] <= u0 < u1 <= BENCH[2], nm
assert [s[0] for s in STATIONS][:-1] == [s[1] for s in STATIONS][1:], "station gap"
assert STATIONS[0][1] == BENCH[2] and STATIONS[-1][0] == BENCH[0]
assert inside(MAT, (STATIONS[2][0], BENCH[1], STATIONS[2][1], BENCH[3])), "mat outside photo station"

# standing room the operator actually gets, and the toss to the sack
stand_v = TROLLEY[1] - BENCH[3]                   # bench front -> trolley front edge
toss = math.hypot((BENCH[0] + 300) - (SACK[0] + 300), 350 - (SACK[1] + 300))
assert stand_v >= 300, stand_v
assert (SACK[1] - BENCH[3]) >= 150, "no room to stand between bench and sack"
assert toss <= 900, f"sack too far to toss into: {toss:.0f}"

# camera: frame must cover the mat, and still cover it with a 150 mm tall parcel on it
fw = 2 * CAM_H * math.tan(math.radians(CAM_HFOV / 2))
fh = fw * 9 / 16
fw_tall = 2 * (CAM_H - 150) * math.tan(math.radians(CAM_HFOV / 2))
assert fw >= (MAT[2] - MAT[0]) and fh >= (MAT[3] - MAT[1]), (fw, fh)
fh_tall = fw_tall * 9 / 16
assert fw_tall >= (MAT[2] - MAT[0]) and fh_tall >= (MAT[3] - MAT[1]), (fw_tall, fh_tall)

# ---------------------------------------------------------------- cycle time (s), one operator
CYCLE = [("take bin off the trolley, set it on the scan spot", 3.0),
         ("present bin QR (label prints from cache, no wait)", 1.0),
         ("pull a flat mailer, pop it open", 4.0),
         ("tip pouches from the bin into the mailer", 3.0),
         ("extras: reach the shelf + scan (40% of orders x 6 s)", 2.4),
         ("pedal -> photo", 2.0),
         ("peel label, apply", 6.0),
         ("seal the mailer strip", 4.0),
         ("toss into the carrier sack", 2.0),
         ("empty bin onto the stack", 2.0)]
PARCEL = sum(t for _, t in CYCLE)
TROLLEY_N = 18                                    # 2 shelves x 9 bins (165 x 250 bin pitch)
FETCH = 150.0                                     # walk 4.5 m, load 18, walk back, return empties
PER = PARCEL + FETCH / TROLLEY_N
ORDERS, POUCHES, BATCH_BAGS, BINS = 130, 300, 78, 110
per_order = POUCHES / ORDERS
batch_orders = BATCH_BAGS / per_order
assert 25 <= PARCEL <= 35, PARCEL
assert PER * ORDERS / 60 < 120, "a 130-order day must pack inside 2 h"

# ---------------------------------------------------------------- draw
W, H = 1180, 900
LM, TM, S = 70, 150, 0.235              # scale: mm -> px
X = lambda u: LM + u * S                # noqa: E731
Y = lambda v: TM + v * S                # noqa: E731
BLACK, GREY, BLUE, GREEN, RED, AMBER = "#111", "#777", "#1c4fd8", "#0a7a3c", "#c02020", "#b06a00"
o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
     % (W, H, W, H), '<rect width="%d" height="%d" fill="#fff"/>' % (W, H)]


def rect(r, stroke, sw=1.2, fill="none", dash=None):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="%s" '
             'stroke-width="%s"%s/>'
             % (X(r[0]), Y(r[1]), (r[2] - r[0]) * S, (r[3] - r[1]) * S, fill, stroke, sw, d))


def txt(x, y, t, c=BLACK, sz=9, anch="start", bold=False, rot=None):
    r = ' transform="rotate(%s %.1f %.1f)"' % (rot, x, y) if rot else ""
    b = ' font-weight="700"' if bold else ""
    o.append('<text x="%.1f" y="%.1f" font-family="Helvetica,Arial" font-size="%s" fill="%s" '
             'text-anchor="%s"%s%s>%s</text>' % (x, y, sz, c, anch, b, r, t))


def ctr(r, t, c=BLACK, sz=9, dy=0, bold=False):
    txt((X(r[0]) + X(r[2])) / 2, (Y(r[1]) + Y(r[3])) / 2 + dy, t, c, sz, "middle", bold)


def arrow(u0, v0, u1, v1, c, sw=1.6):
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%s" '
             'marker-end="url(#ah)"/>' % (X(u0), Y(v0), X(u1), Y(v1), c, sw))


o.append('<defs><marker id="ah" markerWidth="9" markerHeight="9" refX="8" refY="3" '
         'orient="auto"><path d="M0,0 L9,3 L0,6 z" fill="%s"/></marker></defs>' % GREEN)

txt(LM, 34, "ZONE E - EXPEDITION TABLE", BLACK, 19, bold=True)
txt(LM, 54, "the free strip at the door, v 0-1900 (the line is slid 1900 toward the far wall). "
            "Plan view, same u/v frame as Room_4x8_Layout.", GREY, 9.5)
txt(LM, 72, "Work runs RIGHT -&gt; LEFT. The operator stands once and pivots: trolley on his "
            "right, sack on his left. Nothing is carried twice.", BLUE, 9.5, bold=True)
txt(LM, 90, "CHECK ON SITE: where the stair opening really is, the WC notch size, and that a "
            "600 x 900 trolley clears the 60 cm door.", RED, 9)

# room + zone
rect((0, 0, ROOM_W, ZONE_V), BLACK, 2.2)
rect((NOTCH[0], NOTCH[1], NOTCH[2], ZONE_V), BLACK, 1.6, "#eaeaea")
txt(X(3975), Y(950), "WC notch - out of the room", GREY, 7.5, "middle", rot=-90)
o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#fff" stroke-width="5"/>'
         % (X(DOOR[0]), Y(0), X(DOOR[1]), Y(0)))
txt(X((DOOR[0] + DOOR[1]) / 2), Y(0) - 8, "door 60 cm / stairs", GREY, 8.5, "middle")
o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.4" '
         'stroke-dasharray="6 4"/>' % (X(0), Y(ZONE_V), X(ROOM_W), Y(ZONE_V), GREY))
txt(X(ROOM_W) + 6, Y(ZONE_V) + 4, "v 1900 - the line starts here", GREY, 8)
rect(TOTE, GREY, 1.0, "none", "4 3")
ctr(TOTE, "tote", GREY, 7.5)

rect(AISLE, GREEN, 1.2, "#f2fbf5", "7 5")
ctr(AISLE, "AISLE", GREEN, 11, -22, True)
ctr(AISLE, "1000 clear", GREEN, 8.5, -8)
ctr(AISLE, "door -&gt; line,", GREEN, 8, 14)
ctr(AISLE, "trolley passes", GREEN, 8, 26)

# bench + stations
rect(BENCH, BLACK, 2.0, "#fdf8ec")
for u0, u1, nm in STATIONS:
    rect((u0, BENCH[1], u1, BENCH[3]), GREY, 0.9)
    ctr((u0, BENCH[1], u1, BENCH[1] + 120), nm, BLACK, 8.5, 0, True)
rect(SHELF, AMBER, 1.2, "none", "5 3")
txt(X(3300), Y(150) + 3, "shelf (extras) 1500 AFL", AMBER, 7.5, "middle")
rect(MAT, BLUE, 1.4, "#eef3ff")
ctr(MAT, "photo mat 560 x 350", BLUE, 8, 4)
rect(SCANNER, RED, 1.2, "#fdecec")
txt(X(3510), Y(215), "scanner", RED, 7.5, "middle")
rect(PRINTER, RED, 1.2, "#fdecec")
ctr(PRINTER, "label", RED, 7.5, -3)
ctr(PRINTER, "printer", RED, 7.5, 7)
rect(TABLET, BLUE, 1.2, "#eef3ff")
txt(X(2680), Y(120), "tablet", BLUE, 7.5, "middle")
txt(X(BENCH[0]) + 4, Y(BENCH[3]) - 8, "bench 2300 x 700, top 900 AFL", GREY, 8)

rect(TROLLEY, BLACK, 1.6, "#eef6ff")
ctr(TROLLEY, "TROLLEY", BLACK, 10, -22, True)
ctr(TROLLEY, "600 x 900, 3 shelves", GREY, 8, -8)
ctr(TROLLEY, "%d bins in," % TROLLEY_N, BLUE, 8.5, 12)
ctr(TROLLEY, "empties out", BLUE, 8.5, 24)
rect(SACK, BLACK, 1.6, "#f6f0ff")
ctr(SACK, "CARRIER SACK", BLACK, 9.5, -14, True)
ctr(SACK, "on castors -", GREY, 8, 2)
ctr(SACK, "roll it out the door", GREY, 8, 14)

# flow arrows
arrow(3400, 780, 3100, 780, GREEN)
arrow(3100, 830, 2600, 830, GREEN)
arrow(2600, 880, 2000, 880, GREEN)
arrow(1900, 930, SACK[0] + 300, SACK[1] - 40, GREEN)
txt(X(2500), Y(950), "the parcel never goes back to the right", GREEN, 8.5, "middle")
txt(X(2450), Y(1250), "OPERATOR STANDS HERE - one spot, pivots left/right", BLACK, 10, "middle", True)
txt(X(2450), Y(1400), "standing depth %d mm  -  toss to sack %.0f mm" % (stand_v, toss),
    GREY, 8.5, "middle")

# numbers block
ty = Y(ZONE_V) + 58
txt(LM, ty, "CYCLE, one operator", BLACK, 12, bold=True)
ty += 18
for nm, t in CYCLE:
    txt(LM + 8, ty, nm, BLACK, 8.6)
    txt(LM + 470, ty, "%.1f s" % t, GREY, 8.6, "end")
    ty += 13
txt(LM + 8, ty + 4, "per parcel at the bench", BLACK, 9.5, bold=True)
txt(LM + 470, ty + 4, "%.1f s" % PARCEL, BLACK, 9.5, "end", bold=True)
ty += 20
txt(LM + 8, ty, "+ trolley fetch, %.0f s shared over %d bins" % (FETCH, TROLLEY_N), GREY, 8.6)
txt(LM + 470, ty, "%.1f s" % (FETCH / TROLLEY_N), GREY, 8.6, "end")
ty += 16
txt(LM + 8, ty, "PER PARCEL, ALL IN", GREEN, 11, bold=True)
txt(LM + 470, ty, "%.0f s" % PER, GREEN, 11, "end", bold=True)

tx, ty2 = LM + 560, Y(ZONE_V) + 58
txt(tx, ty2, "WHAT THAT BUYS", BLACK, 12, bold=True)
ty2 += 18
for line, col in [
        ("%d orders / %d pouches = %.1f pouches per order." % (ORDERS, POUCHES, per_order), BLACK),
        ("A %d-bag batch is about %.0f orders -&gt; %.0f min of packing."
         % (BATCH_BAGS, batch_orders, batch_orders * PER / 60), BLACK),
        ("The batch itself runs ~30 min. Packing fits inside it.", GREEN),
        ("A full %d-order day: %.0f min = %.1f h of one person."
         % (ORDERS, PER * ORDERS / 60, PER * ORDERS / 3600), BLACK),
        ("", BLACK),
        ("BUT DO NOT INTERLEAVE IT.", RED),
        ("%d bins / %.0f orders per batch = 3 batches before the" % (BINS, batch_orders), BLACK),
        ("bins run out. So pack in TWO BLOCKS a day, not per batch:", BLACK),
        ("one flush after batch 3, one at the end. The worker stops", BLACK),
        ("ping-ponging and the 30 s cycle stops being a deadline.", BLACK),
        ("", BLACK),
        ("The waits are gone because the slow parts moved off the", GREY),
        ("critical path: the carrier label is fetched and cached the", GREY),
        ("moment the bin goes complete, so the scan just prints.", GREY)]:
    txt(tx, ty2, line, col, 9, bold=(col == RED))
    ty2 += 14

txt(LM, H - 22, "camera: lens %d mm above the bench, %.0f deg HFOV -&gt; frame %.0f x %.0f mm; "
                "still %.0f x %.0f mm over a 150 mm tall parcel. LED bar on the same boom, 5000 K, diffused."
    % (CAM_H, CAM_HFOV, fw, fh, fw_tall, fh_tall), GREY, 8.5)
o.append('</svg>')
svg = "\n".join(o)

# ---------------------------------------------------------------- pass 2: nothing off-canvas
os.makedirs(os.path.dirname(SVG), exist_ok=True)
open(SVG, "w", encoding="utf-8").write(svg)
for x, y, w, h in re.findall(r'<rect x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)"',
                             svg):
    x, y, w, h = map(float, (x, y, w, h))
    assert -1 <= x and x + w <= W + 1 and -1 <= y and y + h <= H + 1, (x, y, w, h)
print("svg ok %dx%d  parcel %.1f s  all-in %.1f s  %.0f orders/batch = %.0f min  day %.0f min  "
      "cam frame %.0fx%.0f"
      % (W, H, PARCEL, PER, batch_orders, batch_orders * PER / 60, PER * ORDERS / 60, fw, fh))

import fitz  # noqa: E402

d = fitz.open(SVG)
pix = d[0].get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
os.makedirs(os.path.dirname(PNG), exist_ok=True)
pix.save(PNG)
d.close()
print("wrote %s %dx%d" % (os.path.abspath(PNG), pix.width, pix.height))
