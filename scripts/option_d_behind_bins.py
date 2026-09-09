"""Option D: shift the line toward the door, put the expedition table behind the bins.

Writes ../svg/Option_D.svg and ../png/Option_D.png
Run:  python scripts/option_d_behind_bins.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.join(HERE, "..", "svg", "Option_D.svg")
PNG = os.path.join(HERE, "..", "png", "Option_D.png")

ROOM_W, ROOM_L = 4200, 8000
DOOR = (300, 900)
NOTCH = (3750, 0, 4200, 2200)

# the chain along v, door at v = 0. Each entry: (name, depth)
CHAIN = [
    ("door strip, load spot", 400),
    ("buffer belts", 3450),
    ("gap", 50),
    ("main belt", 300),
    ("sealer + scale", 605),
    ("BINS  22 x 5 = 110", 1250),
    ("worker stands here", 800),
    ("X rail + gap", 180),
    ("EXPEDITION TABLE", 700),
    ("spare", 0),           # filled below
]
used = sum(d for _, d in CHAIN)
CHAIN[-1] = ("spare", ROOM_L - used)
SPARE = CHAIN[-1][1]

# v ranges
v, RANGE = 0, {}
for name, depth in CHAIN:
    RANGE[name] = (v, v + depth)
    v += depth

BINS = RANGE["BINS  22 x 5 = 110"]
RAIL = RANGE["X rail + gap"]
BENCH = RANGE["EXPEDITION TABLE"]
STAND = RANGE["worker stands here"]
SEAL = RANGE["sealer + scale"]

# gantry arm: from the rail to the bucket parked under the sealer nose
BUCKET_V = SEAL[0] + 100
ARM_SPAN = RAIL[1] - BUCKET_V
ARM_STROKE = ARM_SPAN - 100

# checks
assert SPARE >= 0, "does not fit in an 8 m room"
assert STAND[1] - STAND[0] >= 700, "not enough room to stand"
# how many of the 110 are actually within an 800 lean from the standing strip
stand_c = STAND[0] + 275
REACHED = [r for r in range(5) if abs(BINS[0] + r * 250 + 125 - stand_c) <= 800]
N_REACH = len(REACHED) * 22
assert BINS[1] - BINS[0] == 1250, "bins must stay 22 x 5"

W, H = 900, 1300
LM, TM, S = 250, 90, 0.132
X = lambda u: LM + u * S            # noqa: E731
Y = lambda vv: TM + vv * S          # noqa: E731
o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
     % (W, H, W, H), '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H)]


def box(u0, v0, u1, v1, fill="#ffffff", sw=1.4, dash=None):
    da = ' stroke-dasharray="%s"' % dash if dash else ""
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="#000000" '
             'stroke-width="%s"%s/>' % (X(u0), Y(v0), (u1 - u0) * S, (v1 - v0) * S, fill, sw, da))


def txt(x, y, t, size=12, bold=False, anchor="start"):
    o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="%d" fill="#000000" '
             'text-anchor="%s"%s>%s</text>'
             % (x, y, size, anchor, ' font-weight="700"' if bold else "", t))


box(0, 0, ROOM_W, ROOM_L, "#ffffff", 2.6)
box(*NOTCH, fill="#e6e6e6")
txt(X(3975), Y(1100), "WC", 11, True, "middle")

blocks = [
    ("door strip, load spot", 0, ROOM_W, "#ffffff", 1.0, "4 4"),
    ("buffer belts", 1900, 3130, "#f2f2f2", 1.4, None),
    ("main belt", 380, 3580, "#d9d9d9", 1.4, None),
    ("sealer + scale", 480, 1910, "#d9d9d9", 1.4, None),
    ("BINS  22 x 5 = 110", 185, 3815, "#f2f2f2", 2.0, None),
    ("worker stands here", 0, ROOM_W, "#ffffff", 1.0, "4 4"),
    ("X rail + gap", 85, 3915, "#d9d9d9", 1.6, None),
    ("EXPEDITION TABLE", 950, 3250, "#ffffff", 3.4, None),
]
for name, u0, u1, fill, sw, dash in blocks:
    r = RANGE[name]
    box(u0, r[0], u1, r[1], fill, sw, dash)

# bin grid
b = RANGE["BINS  22 x 5 = 110"]
for r in REACHED:                                    # shade the rows a hand can reach
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#cfcfcf" stroke="none"/>'
             % (X(185), Y(b[0] + r * 250), 3630 * S, 250 * S))
for c in range(1, 22):
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#bbbbbb" stroke-width="0.6"/>'
             % (X(185 + c * 165), Y(b[0]), X(185 + c * 165), Y(b[1])))
for r in range(1, 5):
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#bbbbbb" stroke-width="0.6"/>'
             % (X(185), Y(b[0] + r * 250), X(3815), Y(b[0] + r * 250)))
txt(X(700), Y(b[0] + REACHED[0] * 250 + 160), "shaded = a hand reaches it", 10, True, "middle")

# door
o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#ffffff" stroke-width="6"/>'
         % (X(DOOR[0]), Y(0), X(DOOR[1]), Y(0)))
o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000000" stroke-width="2.4"/>'
         % (X(DOOR[0]), Y(0), X(DOOR[1]), Y(0)))
txt(X(600), Y(0) - 10, "DOOR", 11, True, "middle")

# the dimension chain down the left
o.append('<defs><marker id="t" markerWidth="7" markerHeight="7" refX="3.5" refY="3.5" '
         'orient="auto"><circle cx="3.5" cy="3.5" r="2" fill="#000000"/></marker></defs>')
for name, depth in CHAIN:
    r = RANGE[name]
    if depth < 60:
        continue
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000000" stroke-width="1" '
             'marker-start="url(#t)" marker-end="url(#t)"/>' % (LM - 26, Y(r[0]), LM - 26, Y(r[1])))
    yc = (Y(r[0]) + Y(r[1])) / 2
    txt(LM - 34, yc - 2, "%d" % depth, 10, True, "end")
    txt(LM - 34, yc + 11, name, 9, False, "end")

# labels on the blocks
for name, size in (("BINS  22 x 5 = 110", 15), ("EXPEDITION TABLE", 14), ("X rail + gap", 10),
                   ("buffer belts", 12), ("main belt", 11), ("sealer + scale", 11)):
    r = RANGE[name]
    u = {"BINS  22 x 5 = 110": 2000, "EXPEDITION TABLE": 2100, "X rail + gap": 2000,
         "buffer belts": 2515, "main belt": 1980, "sealer + scale": 1195}[name]
    txt(X(u), (Y(r[0]) + Y(r[1])) / 2 + 5, name, size, True, "middle")
txt(X(2100), (Y(STAND[0]) + Y(STAND[1])) / 2 + 5, "worker stands here, 800", 12, True, "middle")

# the catch
o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000000" stroke-width="2.4"/>'
         % (X(3300), Y(RAIL[0]) - 3, X(4150), Y(RAIL[0]) - 3))
txt(X(4200) + 8, Y(RAIL[0]) + 3, "the rail is in the way", 11, True)
txt(X(4200) + 8, Y(RAIL[0]) + 17, "underside 1550, you duck", 10)
txt(X(4200) + 8, Y(RAIL[0]) + 30, "raise it to 2100 to walk", 10)

txt(X(ROOM_W / 2), Y(ROOM_L) + 32, "4200 wide", 13, True, "middle")
txt(LM, 34, "OPTION D: TABLE BEHIND THE BINS", 17, True)
txt(LM, 54, "whole line pushed to the door. Fits, with %d mm spare at the far wall." % SPARE, 11, True)
txt(LM, H - 58, "ALL 110 BINS KEPT. Y arm gets longer: rail to bucket %d, so stroke about %d not 1500."
    % (ARM_SPAN, ARM_STROKE), 11, True)
txt(LM, H - 42, "OPEN: only %d of the 110 are within arm's reach from the worker strip (rows %s)."
    % (N_REACH, ", ".join(str(r + 1) for r in REACHED)), 11, True)
txt(LM, H - 26, "The other %d can be filled by the gantry but not emptied by hand. Your call, not mine."
    % (110 - N_REACH), 11)

o.append('</svg>')
svg = "\n".join(o)
os.makedirs(os.path.dirname(SVG), exist_ok=True)
open(SVG, "w", encoding="utf-8").write(svg)
print("fits with %d mm spare | arm span %d, stroke ~%d | bins 110, %d hand-reachable "
      "(rows %s) | walk 0 mm"
      % (SPARE, ARM_SPAN, ARM_STROKE, N_REACH, [r + 1 for r in REACHED]))

import fitz  # noqa: E402
doc = fitz.open(SVG)
pix = doc[0].get_pixmap(matrix=fitz.Matrix(2.4, 2.4), alpha=False)
os.makedirs(os.path.dirname(PNG), exist_ok=True)
pix.save(PNG)
doc.close()
print("wrote %s %dx%d" % (os.path.abspath(PNG), pix.width, pix.height))
