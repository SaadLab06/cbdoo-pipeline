"""One clean dimensioned drawing to send to the gantry supplier. English, mm, no context.

Writes ../svg/Gantry_For_Supplier.svg and ../png/Gantry_For_Supplier.png
Run:  python scripts/gantry_supplier_drawing.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.join(HERE, "..", "svg", "Gantry_For_Supplier.svg")
PNG = os.path.join(HERE, "..", "png", "Gantry_For_Supplier.png")

# ------------------------------------------------ the numbers the supplier needs
X_STROKE, Y_STROKE = 3600, 1800
RAIL_U0, RAIL_U1 = 85, 3915
RAIL_Z0, RAIL_Z1 = 1550, 1630
ARM_Z0, ARM_Z1 = 1450, 1510
ARM_LEN = 1835
TOOL_DROP = ARM_Z0 - 780               # carriage underside to bucket rim
TOOL_FWD = 270
TOOL_W, TOOL_D, TOOL_H = 200, 260, 120
TOOL_RIM, TOOL_FLOOR = 780, 660
OBSTACLE_H = 1350
LOAD_KG = 3
assert ARM_Z0 > OBSTACLE_H + 90, "arm must clear the 1350 machine"
assert ARM_Z1 < RAIL_Z0, "arm must pass under the rail"

W, H = 1500, 1000
o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
     % (W, H, W, H), '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H)]


def rect(x, y, w, h, fill="#ffffff", sw=1.6, dash=None):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="#000" '
             'stroke-width="%s"%s/>' % (x, y, w, h, fill, sw, d))


def ln(x1, y1, x2, y2, sw=1.4, dash=None):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000" stroke-width="%s"%s/>'
             % (x1, y1, x2, y2, sw, d))


def tx(x, y, t, s=12, b=False, a="start"):
    o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="%d" fill="#000" '
             'text-anchor="%s"%s>%s</text>' % (x, y, s, a, ' font-weight="700"' if b else "", t))


o.append('<defs><marker id="ar" markerWidth="9" markerHeight="9" refX="8" refY="3" '
         'orient="auto"><path d="M0,0 L9,3 L0,6 z" fill="#000"/></marker>'
         '<marker id="ar2" markerWidth="9" markerHeight="9" refX="1" refY="3" '
         'orient="auto"><path d="M9,0 L0,3 L9,6 z" fill="#000"/></marker></defs>')


def dim_h(x1, x2, y, label, below=False):
    ln(x1, y, x2, y, 1.0)
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000" stroke-width="1" '
             'marker-start="url(#ar2)" marker-end="url(#ar)"/>' % (x1, y, x2, y))
    for x in (x1, x2):
        ln(x, y - 7, x, y + 7, 0.9)
    tx((x1 + x2) / 2, y + (16 if below else -7), label, 12, True, "middle")


def dim_v(y1, y2, x, label, left=False):
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000" stroke-width="1" '
             'marker-start="url(#ar2)" marker-end="url(#ar)"/>' % (x, y1, x, y2))
    for y in (y1, y2):
        ln(x - 7, y, x + 7, y, 0.9)
    o.append('<text x="%.1f" y="%.1f" font-family="Arial" font-size="12" font-weight="700" '
             'fill="#000" text-anchor="middle" transform="rotate(-90 %.1f %.1f)">%s</text>'
             % (x + (-6 if left else 14), (y1 + y2) / 2, x + (-6 if left else 14),
                (y1 + y2) / 2, label))


# ============================== VIEW 1: front elevation ==============================
S1 = 0.105
AX, AY = 120, 470                       # origin: floor, u = 0
U = lambda u: AX + u * S1               # noqa: E731
Z = lambda z: AY - z * S1               # noqa: E731

tx(AX, 40, "VIEW 1  -  FRONT.  X axis, 3600 mm stroke", 15, True)
ln(U(-150), Z(0), U(4350), Z(0), 2.4)                                  # floor
tx(U(4370), Z(0) + 5, "FLOOR", 11, True)
for u in (RAIL_U0, RAIL_U1 - 80):                                       # two floor legs
    rect(U(u), Z(RAIL_Z0), 80 * S1, RAIL_Z0 * S1, "#e6e6e6")
    rect(U(u - 40), Z(20), 160 * S1, 20 * S1, "#cccccc")                # base plate
rect(U(RAIL_U0), Z(RAIL_Z1), (RAIL_U1 - RAIL_U0) * S1, (RAIL_Z1 - RAIL_Z0) * S1, "#d9d9d9", 2.0)
tx(U(2000), Z(RAIL_Z0) - 6, "X rail, belt drive", 12, True, "middle")
rect(U(1850), Z(RAIL_Z1 + 60), 300 * S1, 60 * S1, "#bbbbbb")            # X carriage
tx(U(2000), Z(RAIL_Z1 + 30), "X carriage", 10, True, "middle")
rect(U(1930), Z(ARM_Z1), 140 * S1, (ARM_Z1 - ARM_Z0) * S1, "#999999")   # Y arm, end on
tx(U(2130), Z(ARM_Z0) + 4, "Y arm (end view)", 11)
ln(U(2000), Z(ARM_Z0), U(2000), Z(TOOL_RIM), 2.2)                       # drop
rect(U(2000 - TOOL_W / 2), Z(TOOL_RIM), TOOL_W * S1, (TOOL_RIM - TOOL_FLOOR) * S1, "#ffffff", 2.0)
tx(U(2000 + TOOL_W), Z(TOOL_RIM) + 4, "tool, %d kg" % LOAD_KG, 11, True)

dim_h(U(RAIL_U0), U(RAIL_U1), Z(1900), "X stroke  %d" % X_STROKE)
dim_v(Z(0), Z(RAIL_Z0), U(-90), "rail underside  %d" % RAIL_Z0, left=True)
dim_v(Z(0), Z(TOOL_RIM), U(4180), "tool lowest point  %d" % TOOL_RIM)

# ============================== VIEW 2: side elevation ==============================
S2 = 0.17
BX, BY = 1150, 470                       # origin: floor, v = 0 at the rail
V = lambda v: BX - v * S2               # noqa: E731  (arm reaches to the left)
Z2 = lambda z: BY - z * S2              # noqa: E731

tx(BX - 330, 40, "VIEW 2  -  SIDE.  Y axis, %d mm stroke, CANTILEVERED" % Y_STROKE, 15, True)
ln(V(-200), Z2(0), V(2200), Z2(0), 2.4)
tx(V(2260), Z2(0) + 5, "FLOOR", 11, True, "end")
rect(V(80), Z2(RAIL_Z1), 80 * S2, (RAIL_Z1 - RAIL_Z0) * S2, "#d9d9d9", 2.0)   # rail end on
tx(V(80) + 6, Z2(RAIL_Z1) - 8, "X rail", 11, True)
rect(V(40), Z2(RAIL_Z0), 40 * S2, RAIL_Z0 * S2, "#e6e6e6")                    # leg
rect(V(ARM_LEN), Z2(ARM_Z1), ARM_LEN * S2, (ARM_Z1 - ARM_Z0) * S2, "#999999", 2.2)
tx(V(1000), Z2(ARM_Z1) - 8, "Y arm  -  FREE END, no support here", 12, True, "middle")
ln(V(ARM_LEN), Z2(ARM_Z0), V(ARM_LEN), Z2(ARM_Z1), 2.2)
o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#000" stroke-width="1.2" '
         'marker-end="url(#ar)"/>' % (V(ARM_LEN + 220), Z2(ARM_Z0 + 30), V(ARM_LEN + 30),
                                      Z2(ARM_Z0 + 30)))
tx(V(ARM_LEN + 240), Z2(ARM_Z0 + 30) + 4, "free", 11, True, "end")

CV = 1500                                                                      # carriage position
rect(V(CV + 130), Z2(ARM_Z1 + 55), 260 * S2, 55 * S2, "#bbbbbb")
tx(V(CV), Z2(ARM_Z1 + 20), "Y carriage", 10, True, "middle")
ln(V(CV), Z2(ARM_Z0), V(CV), Z2(TOOL_RIM + 30), 2.2)                           # drop rod
ln(V(CV), Z2(TOOL_RIM + 30), V(CV + TOOL_FWD), Z2(TOOL_RIM + 30), 2.2)         # forward reach
rect(V(CV + TOOL_FWD + TOOL_D / 2), Z2(TOOL_RIM), TOOL_D * S2,
     (TOOL_RIM - TOOL_FLOOR) * S2, "#ffffff", 2.0)
tx(V(CV + TOOL_FWD), Z2(TOOL_FLOOR) + 16, "tool  %d x %d x %d,  %d kg"
   % (TOOL_W, TOOL_D, TOOL_H, LOAD_KG), 11, True, "middle")

rect(V(1200), Z2(OBSTACLE_H), 700 * S2, OBSTACLE_H * S2, "#f0f0f0", 1.2, "5 4")  # machine to clear
tx(V(850), Z2(OBSTACLE_H / 2), "existing machine", 11, True, "middle")
tx(V(850), Z2(OBSTACLE_H / 2) - 14, "%d tall" % OBSTACLE_H, 11, True, "middle")
dim_v(Z2(OBSTACLE_H), Z2(ARM_Z0), V(1330), "clear %d" % (ARM_Z0 - OBSTACLE_H))

dim_h(V(ARM_LEN), V(0), Z2(1900), "Y stroke  %d  (arm body %d)" % (Y_STROKE, ARM_LEN))
dim_v(Z2(TOOL_RIM), Z2(ARM_Z0), V(CV - 320), "drop  %d" % TOOL_DROP, left=True)
dim_h(V(CV), V(CV + TOOL_FWD), Z2(TOOL_RIM - 200), "forward  %d" % TOOL_FWD, below=True)

# ============================== notes ==============================
NX, NY = 120, 640
tx(NX, NY, "WHAT THIS MACHINE HAS TO DO", 14, True)
notes = [
    "X axis 3600 mm stroke, belt drive, horizontal, standing on two floor legs.",
    "Y axis %d mm stroke, belt drive, horizontal, mounted on the X carriage." % Y_STROKE,
    "The Y axis is CANTILEVERED: fixed at the rail end, FREE at the other end.",
    "It must be free, because the tool has to pass over a machine %d mm tall." % OBSTACLE_H,
    "A support leg at the free end is not possible, there is a table underneath.",
    "",
    "Tool: %d kg, hanging %d mm below the Y carriage and %d mm forward."
    % (LOAD_KG, TOOL_DROP, TOOL_FWD),
    "Lowest point of the tool: %d mm above the floor." % TOOL_RIM,
    "Speed: one full X + Y move in about 10 seconds.",
    "Precision: +/- 2 mm is enough. This is not a machining application.",
    "NEMA 23 or NEMA 34 steppers. We use our own controller, no software needed.",
    "",
    "QUESTIONS:",
    "1. Can your Y axis run cantilevered at %d mm stroke, one end only?" % Y_STROKE,
    "2. How much does the free end sag with %d kg at the tip?" % LOAD_KG,
    "3. Rated payload of the Y carriage at %d mm stroke, cantilevered?" % Y_STROKE,
    "4. Do you supply the plate between the Y body and the X carriage?",
    "5. Longest X axis you can ship in one piece?",
    "6. Price DDP France, motors and drivers included, and lead time.",
]
for i, t in enumerate(notes):
    tx(NX, NY + 22 + i * 17, t, 12, t.endswith(":") or t.startswith("The Y axis"))

tx(W - 40, H - 22, "all dimensions in mm", 11, False, "end")
o.append('</svg>')
svg = "\n".join(o)
os.makedirs(os.path.dirname(SVG), exist_ok=True)
open(SVG, "w", encoding="utf-8").write(svg)
assert V(2200) > U(4350) + 40, "the two views overlap"
print("X %d | Y %d | arm body %d | drop %d | forward %d | tool rim %d | clear %d"
      % (X_STROKE, Y_STROKE, ARM_LEN, TOOL_DROP, TOOL_FWD, TOOL_RIM, ARM_Z0 - OBSTACLE_H))

import fitz  # noqa: E402
doc = fitz.open(SVG)
pix = doc[0].get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
os.makedirs(os.path.dirname(PNG), exist_ok=True)
pix.save(PNG)
doc.close()
print("wrote %s %dx%d" % (os.path.abspath(PNG), pix.width, pix.height))
