"""B1-200 — the MECHANICAL DETAIL set for BLOCK 1.

The GA sheet (B1-100) answers "where does it stand in the room". It does not
answer the question Lukas actually asked on the call: *how does one machine
connect to the next, and what moves*. That needs sections, joints, clearances
and a millimetre for every one of them.

This file draws that set. Eight A3 sheets:

    1  PLAN — every station, every X and Y, 1:15
    2  ELEVATION from the walkway — every Z, 1:15
    3  SCHEDULE — the coordinate table, the joint table, and the four
       geometry corrections this detail pass had to make
    4  DETAIL A — the labelling bench train, plan + elevation, 1:8
    5  DETAIL B — the hand-off (bench belt -> transfer plate -> transport
       belt), section 1:2.5, plus the paddle in plan 1:5
    6  DETAIL C — belt / paddle / apron / tray cross-section 1:2.5.
       This is the one that shows a pouch being laid into a tray.
    7  MOTION — the six things that move, and the 2.8 s pouch sequence
    8  CONNECTIONS — power, air, network and signal, one line each

Nothing shared is retyped. bench_h, belt_top, rail_z, the tray pitch and the
envelope come from b1params (which reads ../engine/params.json), and `check()`
below fails if the detail geometry drifts from them. What lives here is only
what a GA sheet has no room for: joints, clearances, strokes and speeds.

    python detail.py    ->  B1-200_Detail.html
"""
from b1params import load, check as line_check, HERE

P = load()
line_check(P)
D, M = P["dims"], P["meta"]

# ===================================================================
#  AS-INSTALLED FRAME
#  x 0 = the WEST face of B1 (the B2 side, where full trays leave)
#  x 5220 = the EAST face.  Flow runs -X: the pouch is born at the east
#  end and walks west.  y 0 = walkway (operator), y 800 = north wall.
#  z 0 = floor.
#  This is the v5 mirror of the frame params.json is authored in, so every
#  x below is (5220 - x_params).  fx() does that conversion and is what
#  keeps the two from drifting.
# ===================================================================
EW = D["env_x1"]                     # 5220 — the mirror pivot
BH = D["bench_h"]                    # 850  — both worktops
BELT_TOP = D["belt_top"]             # 862
RAIL_Z = D["rail_z"]                 # 1190
ENV_H = D["env_h"]                   # 1230
PITCH = D["tray_pitch"]              # 210
NTRAY = D["tray_count"]              # 12


def fx(x_params):
    """params.json x  ->  as-installed x."""
    return EW - x_params


# ---- the geometry this detail pass had to fix to make the block buildable.
# It lives in params.json like everything else, so the GA sheet, the blueprint
# and these drawings cannot end up describing three different machines.
SHELF_H = D["tray_shelf_h"]           # tray shelf, 100 mm below the worktop (C2)
CONV_TOP = D["conv_top"]              # bench conveyor surface = BH + riser + 14
PLATE_HI = D["plate_hi"]              # transfer plate high end, at the conveyor
PLATE_LO = D["plate_lo"]              # ... and low end, 2 mm over the belt
BLADE_ANG = D["blade_angle"]          # deflector blade, degrees off the belt axis
BLADE_DX = D["blade_offset"]          # half the blade's X footprint
BLADE_L = 330                         # 203 mm of belt width / sin 38
APRON_HI_Y, APRON_HI_Z = D["apron_y1"], D["apron_hi_z"]   # picks up at the belt
APRON_LO_Y, APRON_LO_Z = D["apron_y0"], D["apron_lo_z"]   # lets go over the tray
TRAY_FLOOR = D["tray_floor"]
STACK_MAX = D["stack_max"]            # pouches that fit under the apron lip

BELT_X0, BELT_X1 = fx(D["belt_x1"]), fx(D["belt_x0"])          # 80 .. 2680
BANK_X1 = D["bank_l"]                                           # 2720
LBENCH_X0 = fx(D["bench_l"])                                    # 2820
TRAY0_X1 = fx(D["tray_x0"])                                     # 2640
TRAY0_CX = TRAY0_X1 - D["tray_w"] / 2                           # 2565
CAR_X0 = TRAY0_CX - (NTRAY - 1) * PITCH + BLADE_DX              # slot 11
CAR_X1 = TRAY0_CX + BLADE_DX                                    # slot 0
RAIL_X0 = CAR_X0 - 50 - 85                                      # + home stop
RAIL_X1 = RAIL_X0 + D["rail_len"]                               # same 2520 stick


def tray_x(i):
    """x0, x1 of tray slot i.  Slot 0 is the EAST-most, first one filled."""
    x1 = TRAY0_X1 - i * PITCH
    return x1 - D["tray_w"], x1


# ===================================================================
#  STATIONS — the drawing's single source of geometry.
#  plan = [x0, y0, x1, y1], z = [z0, z1], both in the frame above.
# ===================================================================
ST = [
    dict(n=1, name="SORT-CTRL cabinet, ESP32 + FluidNC", cls="bought",
         plan=[0, 340, 200, 700], z=[0, 480],
         note="On its side. 200 mm of depth is what sets the block end, not its 360 mm width."),
    dict(n=2, name="Tray-bank bench — STEPPED top", cls="made",
         plan=[0, 0, BANK_X1, 640], z=[0, BH],
         note=f"Front y 0..340 at {SHELF_H} (trays), rear y 340..640 at {BH} (belt + rail)."),
    dict(n=3, name="12 flat trays @ 210 pitch", cls="made",
         plan=[tray_x(NTRAY - 1)[0], 40, TRAY0_X1, 250], z=[SHELF_H, SHELF_H + 76],
         note="Slot 0 east. Floor 752, backstop 74 high on the operator face, belt side OPEN."),
    dict(n=4, name="Lay-down apron, one fixed plate", cls="made",
         plan=[170, APRON_LO_Y, 2690, APRON_HI_Y], z=[APRON_LO_Z, APRON_HI_Z],
         note="1.5 mm stainless, 20.6 deg. Fixed — the ramp used to ride the carriage."),
    dict(n=5, name="Transport belt 2600 x 200", cls="belt",
         plan=[BELT_X0, 380, BELT_X1, 580], z=[BH, BELT_TOP],
         note="Flat PU on a 3 mm HDPE slider bed. Drums dia 44 at x 80 and 2680. 0.30 m/s, -X."),
    dict(n=6, name="Belt back guide", cls="made",
         plan=[BELT_X0, 580, BELT_X1, 586], z=[BELT_TOP, BELT_TOP + 30],
         note="The pouch runs against this. It is the datum the paddle sweeps away from."),
    dict(n=7, name="Paddle rail, 40x40 V-slot 2520", cls="rail",
         plan=[RAIL_X0, 580, RAIL_X1, 620], z=[RAIL_Z - 20, RAIL_Z + 20],
         note=f"Axis at z {RAIL_Z}. Carriage runs x {CAR_X0:.0f}..{CAR_X1:.0f} — 2310 mm of real travel."),
    dict(n=8, name="NEMA23 + GT2 drive, paddle axis", cls="bought",
         plan=[RAIL_X0 - 112, 580, RAIL_X0, 637], z=[RAIL_Z - 28, RAIL_Z + 29],
         note="West end, 300 mm of cable to SORT-CTRL. 20 T pulley = 40 mm/rev."),
    dict(n=9, name="Carriage + deflector blade", cls="bought",
         plan=[CAR_X1 - 50, 377, CAR_X1 + 50, 620], z=[864, RAIL_Z + 26],
         note="Drawn parked at slot 0. Blade 330 x 90 x 2 at 38 deg, 2 mm off the belt."),
    dict(n=10, name="Discharge transfer plate 260", cls="made",
         plan=[2660, 380, 2920, 580], z=[PLATE_LO, PLATE_HI],
         note="1.5 mm stainless, 4 deg fall, overlaps the belt entry drum by 20 mm."),
    dict(n=11, name="Bench conveyor 1540 x 260", cls="belt",
         plan=[2920, 290, 4460, 550], z=[BH, CONV_TOP],
         note="On 18 mm risers so the transfer plate gets its fall. 0.25 m/s, -X."),
    dict(n=12, name="Twin suction bag opener", cls="made",
         plan=[3430, 350, 3470, 390], z=[CONV_TOP, 1122],
         note="Pivot at z 1092. Arms swing +-22 deg, cups dia 48 at 166 radius. Venturi, 6 bar."),
    dict(n=13, name="DTM PL400e pouch applicator", cls="bought",
         plan=[3800, 280, 3960, 580], z=[CONV_TOP, ENV_H],
         note="Tamp pad 90 x 140, 60 mm stroke, dia 20 cylinder at 4 bar. 1300 labels/h."),
    dict(n=14, name="Pouch photo-eye (applicator trigger)", cls="bought",
         plan=[3995, 285, 4010, 300], z=[CONV_TOP + 30, CONV_TOP + 60],
         note="Retro-reflective across the conveyor. Leading edge starts the tamp cycle."),
    dict(n=15, name="Pouch magazine, ~200 flat empties", cls="made",
         plan=[4210, 300, 4420, 554], z=[CONV_TOP, 1212],
         note="Open top, 3 mm alu. Pouches lie FLAT and are drawn off the BOTTOM."),
    dict(n=16, name="Feed roller dia 32 + 2 mm knife gate", cls="bought",
         plan=[4184, 290, 4216, 590], z=[CONV_TOP - 32, CONV_TOP],
         note="Crown flush with the conveyor. Gate 2.0 mm over the crown = exactly one pouch."),
    dict(n=17, name="Zebra ZD421t 300 dpi", cls="bought",
         plan=[4550, 380, 4800, 620], z=[BH, BH + 155],
         note="Prints and peels only. It never touches a pouch — the applicator does."),
    dict(n=18, name="Label + ribbon spindles", cls="made",
         plan=[4800, 490, 5100, 750], z=[970, ENV_H],
         note=f"Axes at z 1100. Label roll dia 260 tops the block out at {ENV_H}."),
    dict(n=19, name="Labelling bench", cls="made",
         plan=[LBENCH_X0, 0, EW, 800], z=[0, BH],
         note="Flat worktop at 850. Carries 11..18."),
    dict(n=20, name="Belt-entry photo-eye", cls="bought",
         plan=[2595, 380, 2610, 395], z=[BELT_TOP + 20, BELT_TOP + 50],
         note="Tells SORT-CTRL a pouch is on the belt, and starts the travel timer."),
]

# ---- the joints: what actually bolts to what -----------------------
JOINTS = [
    ("J1", "Labelling bench <-> tray-bank bench",
     "100 mm gap at x 2720..2820, tied by 2 x 40x40 cross-braces at z 800",
     "4 x M8 through-bolts", "Both worktops 850 +-1, step <= 1 mm"),
    ("J2", "Bench conveyor <-> labelling worktop",
     "18 mm alu riser bars under the conveyor frame, full length",
     "M5 T-nuts at 300 mm", "Belt surface 882 +-1"),
    ("J3", "Magazine <-> conveyor frame",
     "Two 40x40 posts either side of the belt, magazine hangs between them",
     "4 x M6x20", "Gate 2.0 mm +-0.2 over the roller crown"),
    ("J4", "Zebra <-> worktop", "Sits on its own feet on the worktop",
     "4 x M5x16 into the T-slots", "Peel bar 120 mm from the tamp pad"),
    ("J5", "Zebra peel bar -> PL400e tamp pad",
     "No mechanical joint. The label crosses a 120 mm air gap and is caught by vacuum",
     "None", "Label picked square, +-1 mm"),
    ("J6", "PL400e <-> worktop", "Applicator feet on the supplied pads, straddling the conveyor",
     "6 x M5x16", "Pad centreline over the conveyor centreline +-1"),
    ("J7", "Conveyor discharge -> transfer plate",
     "Plate high end sits ON the conveyor nose roller cover, 40 mm overlap",
     "2 x M5x12 + 1 mm shims", "Step <= 1 mm, no lip"),
    ("J8", "Transfer plate -> transport belt",
     "Plate low end overhangs the belt entry drum by 20 mm",
     "2 x M5x12 into the belt frame", "Step DOWN 2 mm, never up"),
    ("J9", "Belt frame <-> tray-bank worktop (rear step)",
     "Belt frame bolts flat to the 850 worktop",
     "M5 T-nuts at 250 mm", "Belt surface 862 +-1 over the whole 2600"),
    ("J10", "Paddle rail <-> belt frame back plate",
     "Rail bolts to a 6 mm back plate rising off the belt frame",
     "M5 T-nuts at 250 mm", f"Rail axis {RAIL_Z} +-1, parallel to the belt +-0.5"),
    ("J11", "Carriage <-> deflector blade",
     "Blade bolts to the carriage face plate through a folded 2 mm bracket",
     "4 x M4x10", "Blade bottom edge 2 mm +-0.5 over the belt"),
    ("J12", "Apron <-> bench step",
     "Apron's upper flange bolts to the belt frame, lower flange to the 750 shelf edge",
     "M4x10 at 300 mm", "Upper lip 2 mm BELOW the belt surface"),
    ("J13", "Trays <-> 750 shelf",
     "No fasteners. Each tray drops over two 6 mm locating pins so it lifts straight out",
     "2 x dia 6 pins per slot", "Tray back edge 18 mm clear of the apron lip"),
    ("J14", "SORT-CTRL <-> bench end plate",
     "Cabinet on its side, bolted through the bank bench end plate",
     "4 x M6 + M20 glands", "Door swings into the walkway, 300 mm clear"),
]

# ---- the six things that move --------------------------------------
MOTION = [
    ("M1", "Magazine feed roller", "rotary, continuous",
     "dia 32 x 300, 0.25 m/s surface", "24 V geared DC, 25 W",
     "Half a turn per pouch call. Strips the bottom pouch through the 2 mm gate."),
    ("M2", "Bench conveyor", "linear -X", "1540 mm run, 0.25 m/s",
     "24 V geared DC, 40 W", "Runs continuously while the block runs."),
    ("M3", "Applicator tamp pad", "linear Z, down-up",
     "60 mm stroke, 0.4 s cycle", "dia 20 pneumatic cylinder, 4 bar",
     "Fired by the photo-eye at x 4000. Vacuum holds the label, blows it off on contact."),
    ("M4", "Bag-opener arms", "rotary about Y, +-22 deg",
     "166 mm radius, 64 mm of cup travel", "dia 16 cylinder + venturi vacuum, 6 bar",
     "Cups grip both films and part them, then release. The pouch falls flat again."),
    ("M5", "Transport belt", "linear -X", "2600 mm run, 0.30 m/s",
     "24 V geared DC, 60 W, dia 44 drums", "Continuous. 8.7 s end to end at full length."),
    ("M6", "Paddle carriage", "linear X", "2310 mm of travel, 0.4 m/s",
     "NEMA23 + DM542, GT2 belt, 20 T = 40 mm/rev",
     "ONLY moves when n8n reports the run changed variety or weight. 0.5 s per slot step."),
]

# ---- one pouch, 2.8 s ----------------------------------------------
SEQ = [
    ("0.0", "SORT-CTRL calls a pouch", "M1 turns half a revolution",
     "The bottom pouch is stripped out under the 2 mm gate"),
    ("0.3", "Pouch lands on the bench conveyor", "M2 carries it -X at 0.25 m/s",
     "It lies flat and is never gripped"),
    ("1.0", "Photo-eye at x 4000 sees the leading edge", "PL400e is triggered",
     "The Zebra has already printed and peeled this label"),
    ("1.4", "Label applied", "M3 tamps down 60 mm, dwells, lifts",
     "Front label + QR. The pouch is now a database row: PRINTED"),
    ("2.0", "Bag opener", "M4 swings the cups +-22 deg and releases",
     "Breaks the two films apart so B2 can open the pouch later"),
    ("2.5", "Pouch leaves the conveyor at x 2920", "gravity, 260 mm at 4 deg",
     "18 mm of fall across the transfer plate"),
    ("2.7", "Pouch reaches the transport belt at x 2680", "M5 carries it -X at 0.30 m/s",
     "Belt-entry photo-eye starts the travel timer"),
    ("2.8", "Next pouch is called", "the cycle repeats",
     "1300 / hour. Pouches sit 840 mm apart on the belt"),
    ("+", "Pouch meets the parked blade", "no motor moves — the belt does the work",
     "It is swept off the front edge of the belt at 38 deg"),
    ("+", "Pouch slides down the apron", "gravity, 120 mm at 20.6 deg",
     "It drops 66 mm and lands FLAT on the stack: PILED(slot)"),
]

# ---- what the detail pass had to change ----------------------------
CHANGES = [
    ("C1", "Bench conveyor extended to the transfer plate",
     "The model had the conveyor stop at x 3280 and the plate start at x 2920 — "
     "360 mm where a pouch had nothing under it. The conveyor is now one 1540 mm "
     "run from the magazine to the plate."),
    ("C2", f"Tray shelf dropped to {SHELF_H}, {BH - SHELF_H} mm below the worktop",
     f"Trays used to sit ON the worktop, floor at {BH}, under a belt at {BELT_TOP}. "
     "A pouch can only be laid on top of a stack from ABOVE it, so the second pouch "
     f"into a tray would have jammed. The shelf gives {STACK_MAX:.0f} mm of stack "
     "under the apron lip — about 22 pouches."),
    ("C3", "Lay-down ramp taken off the carriage, made one fixed apron",
     "A ramp riding the carriage has to clear twelve tray edges over 2.5 m. A fixed "
     "apron clears nothing because it never moves, and it is one folded plate "
     "instead of a moving assembly. Only the blade moves now."),
    ("C4", "Paddle rail shifted 130 mm east — same 2520 mm stick",
     "The blade discharges at its downstream corner, 130 mm ahead of the carriage "
     "centre. With the old rail position slot 0 landed 130 mm past the tray. The "
     "rail moved, the travel and the part number did not."),
]

# ---- utilities: source -> node -> consumer -------------------------
POWER = [("Zebra ZD421t", "200 W"), ("PL400e applicator", "150 W"),
         ("24 V / 10 A PSU", "240 W"), ("SORT-CTRL", "40 W")]
DC24 = [("M1 feed roller", "25 W"), ("M2 bench conveyor", "40 W"),
        ("M5 transport belt", "60 W"), ("M6 NEMA23 via DM542", "60 W"),
        ("12 x IR fill gate + LED", "9 W"), ("2 x photo-eye", "3 W"),
        ("2 x solenoid valve", "8 W")]
AIR = [("PL400e tamp cylinder", "0.9 l / cycle"),
       ("Bag-opener venturi", "50 l/min free air"),
       ("Bag-opener arm cylinder", "0.3 l / cycle")]
NET = [("Zebra, static IP, TCP 9100", "raw ZPL from n8n — no driver, no PC"),
       ("SORT-CTRL, MQTT", "subscribes to the run's variety + weight"),
       ("Pouch registry", "PRINTED on print, PILED(slot) on index")]
SIG = [("Photo-eye x 4000", "->", "PL400e trigger"),
       ("PL400e label-applied contact", "->", "SORT-CTRL input"),
       ("Photo-eye x 2600", "->", "SORT-CTRL, belt travel timer"),
       ("12 x IR fill gate", "->", "SORT-CTRL inputs"),
       ("SORT-CTRL", "->", "DM542 STEP / DIR / EN"),
       ("SORT-CTRL", "->", "M1, M2, M5 enable + PWM"),
       ("E-stop loop", "->", "cuts 24 V motion only; the printer stays live")]

W, H = 420, 297                      # A3 landscape


# =================================================================== svg
def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def wrap(body, width):
    words, lines_, cur = str(body).split(), [], ""
    for wd in words:
        if len(cur) + len(wd) + 1 > width:
            lines_.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    lines_.append(cur)
    return lines_


class V:
    """model -> paper.  (a0,b0) lands on (ox,oy); +b draws UP."""

    def __init__(self, ox, oy, s, a0=0, b0=0):
        self.ox, self.oy, self.s, self.a0, self.b0 = ox, oy, s, a0, b0

    def __call__(self, a, b):
        return self.ox + (a - self.a0) * self.s, self.oy - (b - self.b0) * self.s


def place(a_left, b_top, s, px, py):
    """Put the view's TOP-LEFT model corner on paper at (px, py).

    Every layout bug on the first pass was an origin computed in my head.
    Say where the corner goes and let this work out the rest.
    """
    return V(px, py + b_top * s, s, a_left, 0)


def spread(items, minsep=7.4, lo=16, hi=W - 16):
    """Slide a row of balloons apart so none of them overprint."""
    items = sorted(items, key=lambda t: t[0])
    out, cur = [], lo
    for px, *rest in items:
        x = max(px, cur)
        out.append((x, *rest))
        cur = x + minsep
    if out and out[-1][0] > hi:
        d = out[-1][0] - hi
        out = [(max(lo, x - d), *r) for x, *r in out]
    return out


class Sheet:
    def __init__(self, no, title, sub):
        self.o, self.no, self.title, self.sub = [], no, title, sub
        self.rect(0, 0, W, H, "", 'fill="#fff"')
        self.rect(8, 8, W - 16, H - 16, "solid")
        self.text(16, 20, f"B1-200 / {no}   {title}", 5.0, "vtitle")
        self.text(W - 16, 20, sub, 3.0, "note", "end")
        self.line(16, 24, W - 16, 24, "hair")

    # ---- primitives
    def add(self, s):
        self.o.append(s)

    def rect(self, x, y, w, h, cls="solid", extra=""):
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{abs(w):.2f}" '
                 f'height="{abs(h):.2f}" class="{cls}" {extra}/>')

    def mrect(self, v, a0, b0, a1, b1, cls="solid", extra=""):
        x0, y0 = v(a0, b0)
        x1, y1 = v(a1, b1)
        self.rect(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0), cls, extra)

    def line(self, x1, y1, x2, y2, cls="solid"):
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                 f'class="{cls}"/>')

    def mline(self, v, a1, b1, a2, b2, cls="solid"):
        self.line(*v(a1, b1), *v(a2, b2), cls)

    def poly(self, v, pts, cls="solid"):
        d = " ".join(f"{v(*p)[0]:.2f},{v(*p)[1]:.2f}" for p in pts)
        self.add(f'<polygon points="{d}" class="{cls}"/>')

    def circ(self, cx, cy, r, cls="solid"):
        self.add(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" class="{cls}"/>')

    def text(self, x, y, t, size=2.8, cls="td", anchor="start", extra=""):
        self.add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" class="{cls}" '
                 f'text-anchor="{anchor}" {extra}>{esc(t)}</text>')

    # ---- dimensions
    def dim_h(self, v, a0, a1, b, label, off=0, tick=True):
        x0, y0 = v(a0, b)
        x1, _ = v(a1, b)
        y = y0 + off
        if tick:
            self.line(x0, y0, x0, y, "hair")
            self.line(x1, y0, x1, y, "hair")
        self.add(f'<line x1="{x0:.2f}" y1="{y:.2f}" x2="{x1:.2f}" y2="{y:.2f}" '
                 f'class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
        self.text((x0 + x1) / 2, y - 1.3, label, 2.7, "dimtxt", "middle")

    def dim_v(self, v, b0, b1, a, label, off=0, anchor="start"):
        x0, y0 = v(a, b0)
        _, y1 = v(a, b1)
        x = x0 + off
        self.line(x0, y0, x, y0, "hair")
        self.line(x0, y1, x, y1, "hair")
        self.add(f'<line x1="{x:.2f}" y1="{y0:.2f}" x2="{x:.2f}" y2="{y1:.2f}" '
                 f'class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
        dx = 1.4 if anchor == "start" else -1.4
        self.text(x + dx, (y0 + y1) / 2 + 1.0, label, 2.7, "dimtxt", anchor)

    def balloon(self, x, y, n, tx, ty, r=3.1):
        self.line(tx, ty, x, y, "leader")
        self.circ(tx, ty, 0.7, "leaderdot")
        self.circ(x, y, r, "bal")
        self.text(x, y + 1.15, str(n), 3.1, "baltxt", "middle")

    def note(self, x, y, body, width=70, size=2.6, cls="note", dy=3.2):
        for i, ln in enumerate(wrap(body, width)):
            self.text(x, y + i * dy, ln, size, cls)
        return y + len(wrap(body, width)) * dy

    # ---- tables
    def table(self, x, y, cols, rows, head=True, rh=4.6, size=2.55):
        """cols = [(width_mm, heading, key_or_index), ...]"""
        tw = sum(c[0] for c in cols)
        if head:
            self.rect(x, y - 3.4, tw, rh, "head")
            cx = x
            for w_, h_, _ in cols:
                self.text(cx + 1.2, y, h_, 2.5, "th")
                cx += w_
            y += rh
        for r, row in enumerate(rows):
            hgt = rh
            cells = []
            cx = x
            for w_, _, k in cols:
                val = row[k] if isinstance(k, int) else row.get(k, "")
                lines_ = wrap(val, max(6, int((w_ - 2.4) / (size * 0.52))))
                cells.append((cx, lines_))
                hgt = max(hgt, len(lines_) * 3.1 + 1.5)
                cx += w_
            if r % 2 == 0:
                self.rect(x, y - 3.3, tw, hgt, "band")
            for cx, lines_ in cells:
                for i, ln in enumerate(lines_):
                    self.text(cx + 1.2, y + i * 3.1, ln, size, "td")
            y += hgt
        self.line(x, y - 3.3, x + tw, y - 3.3, "hair")
        return y

    def title_block(self):
        x, y, w, h = W - 16 - 150, H - 8 - 30, 150, 22
        self.rect(x, y, w, h, "tbl")
        self.line(x, y + 8, x + w, y + 8)
        self.line(x + 100, y, x + 100, y + h)
        self.text(x + 2, y + 5.6, M["project"], 2.7, "th")
        self.text(x + 102, y + 5.6, f'REV {M["rev"]}  ·  {M["date"]}', 2.7, "td")
        self.text(x + 2, y + 15, f'B1-200  MECHANICAL DETAIL  ·  sheet {self.no} of 8',
                  3.2, "tbig")
        self.text(x + 102, y + 15, "FOR REVIEW", 3.0, "tval")
        self.text(16, H - 12, "All dimensions in mm. Frame: x 0 = west face of B1 "
                  "(B2 side), y 0 = walkway, z 0 = floor. Flow runs -X.", 2.5, "note")

    def svg(self):
        self.title_block()
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" '
                f'height="{H}mm" viewBox="0 0 {W} {H}" class="sheet">'
                + DEFS + "\n".join(self.o) + "</svg>")


DEFS = """<defs>
<marker id="a" markerWidth="8" markerHeight="8" refX="6.4" refY="2.2" orient="auto">
<path d="M0,0 L7,2.2 L0,4.4 z" fill="#0b4f9e"/></marker>
<marker id="f" markerWidth="7" markerHeight="7" refX="4.2" refY="2.6" orient="auto">
<path d="M0,0 L6,2.6 L0,5.2 z" fill="#12873f"/></marker>
<marker id="m" markerWidth="7" markerHeight="7" refX="4.2" refY="2.6" orient="auto">
<path d="M0,0 L6,2.6 L0,5.2 z" fill="#b3540f"/></marker>
<pattern id="hatch" width="2.2" height="2.2" patternTransform="rotate(45)"
 patternUnits="userSpaceOnUse">
<line x1="0" y1="0" x2="0" y2="2.2" stroke="#7c8794" stroke-width="0.55"/></pattern>
</defs>"""

CSS = """
@page { size: A3 landscape; margin: 0; }
html,body { margin:0; padding:0; background:#5a6472; }
.sheet { display:block; margin:0 auto 8mm; background:#fff;
         box-shadow:0 2px 14px rgba(0,0,0,0.35); }
@media print { html,body{background:#fff;} .sheet{box-shadow:none;margin:0;
         page-break-after:always;} }
text { font-family:'Helvetica Neue',Arial,sans-serif; fill:#111; }
.solid  { fill:none; stroke:#111; stroke-width:0.6; }
.hair   { fill:none; stroke:#666; stroke-width:0.2; }
.thin   { fill:none; stroke:#333; stroke-width:0.35; }
.hid    { fill:none; stroke:#777; stroke-width:0.3; stroke-dasharray:2.6 1.6; }
.ctr    { fill:none; stroke:#b3540f; stroke-width:0.28; stroke-dasharray:6 1.6 1.2 1.6; }
.bought { fill:#cfe0f2; stroke:#0b4f9e; stroke-width:0.45; }
.made   { fill:#eceff2; stroke:#333;    stroke-width:0.45; }
.belt   { fill:#5a6472; stroke:#222;    stroke-width:0.4; }
.rail   { fill:#f2c9c3; stroke:#c0392b; stroke-width:0.45; }
.pouch  { fill:#cfe8d6; stroke:#12873f; stroke-width:0.4; }
.steel  { fill:#dfe4ea; stroke:#333;    stroke-width:0.45; }
.dark   { fill:#3b424c; stroke:#111;    stroke-width:0.4; }
.cut    { fill:url(#hatch); stroke:#111; stroke-width:0.55; }
.air    { fill:none; stroke:#0b7ba8; stroke-width:0.7; }
.pwr    { fill:none; stroke:#c0392b; stroke-width:0.7; }
.net    { fill:none; stroke:#12873f; stroke-width:0.7; }
.sig    { fill:none; stroke:#b3540f; stroke-width:0.55; stroke-dasharray:3 1.4; }
.flow   { fill:none; stroke:#12873f; stroke-width:1.5; stroke-linejoin:round;
          stroke-linecap:round; opacity:0.9; }
.mot    { fill:none; stroke:#b3540f; stroke-width:1.1; }
.dim    { fill:none; stroke:#0b4f9e; stroke-width:0.3; }
.leader { fill:none; stroke:#0b4f9e; stroke-width:0.3; }
.leaderdot { fill:#0b4f9e; stroke:none; }
.bal    { fill:#fff; stroke:#0b4f9e; stroke-width:0.5; }
.baltxt { fill:#0b2d52; font-weight:700; }
.dimtxt { fill:#0b4f9e; font-weight:600; }
.vtitle { fill:#111; font-weight:700; letter-spacing:0.6px; }
.stitle { fill:#0b2d52; font-weight:700; letter-spacing:0.4px; }
.note   { fill:#555; }
.warn   { fill:#b3540f; font-weight:600; }
.band   { fill:#f4f6f8; stroke:none; }
.head   { fill:#e3e9f0; stroke:none; }
.box    { fill:#fff; stroke:#111; stroke-width:0.5; }
.tbl    { fill:none; stroke:#111; stroke-width:0.6; }
.th     { font-weight:700; }
.td     { fill:#111; }
.tval   { fill:#c0392b; font-weight:700; }
.tbig   { font-weight:700; }
line    { stroke:#111; stroke-width:0.4; }
"""


# =================================================================== 1 PLAN
def sheet_plan():
    s = Sheet(1, "PLAN — EVERY STATION, EVERY X AND Y", "scale 1:15 · mm")
    S = 1 / 15
    v = place(0, 800, S, 34, 44)           # wall edge at paper 44, front at 97.3
    FRONT = v(0, 0)[1]

    # envelope + benches
    s.mrect(v, 0, 0, EW, 800, "hid")
    for st in ST:
        if st["n"] in (2, 19):
            s.mrect(v, *st["plan"], st["cls"])
    # stepped top on the bank bench
    s.mline(v, 0, 340, BANK_X1, 340, "hid")

    for st in ST:
        if st["n"] in (2, 19, 3):
            continue
        s.mrect(v, *st["plan"], st["cls"])
    for i in range(NTRAY):
        x0, x1 = tray_x(i)
        s.mrect(v, x0, 40, x1, 250, "made")
        s.text(*v((x0 + x1) / 2, 145), str(i), 2.6, "td", "middle")

    # the blade, drawn at slot 0
    bx, by = CAR_X1, 580
    s.poly(v, [(bx + BLADE_DX, by + 6), (bx - BLADE_DX, by - 203),
               (bx - BLADE_DX + 4, by - 203), (bx + BLADE_DX + 4, by + 6)], "rail")

    # the pouch's path
    pth = [(4315, 420), (4200, 420), (3880, 430), (3480, 430), (2920, 470),
           (2680, 480), (CAR_X1 + 40, 480), (TRAY0_CX, 300), (TRAY0_CX, 160)]
    d = " ".join(("M" if i == 0 else "L") + f"{v(*p)[0]:.2f},{v(*p)[1]:.2f}"
                 for i, p in enumerate(pth))
    s.add(f'<path d="{d}" class="flow" marker-end="url(#f)"/>')
    s.text(*v(3300, 640), "FLOW  -X", 3.0, "stitle")
    s.add(f'<path d="M{v(3600, 620)[0]:.2f},{v(3600, 620)[1]:.2f} '
          f'L{v(3200, 620)[0]:.2f},{v(3200, 620)[1]:.2f}" class="flow" '
          f'marker-end="url(#f)"/>')

    # balloons — wall-side items above the view, walkway-side items below
    for up in (True, False):
        row = [v((st["plan"][0] + st["plan"][2]) / 2,
                 (st["plan"][1] + st["plan"][3]) / 2) + (st["n"],)
               for st in ST
               if ((st["plan"][1] + st["plan"][3]) / 2 >= 400) == up]
        for bx, px, py, n in spread([(p[0], p[0], p[1], p[2]) for p in row]):
            s.balloon(bx, 34 if up else 106, n, px, py)

    # X dimension chains
    s.dim_h(v, 0, EW, 0, f"{EW}  BLOCK ENVELOPE", off=54)
    for a0, a1 in ((0, BANK_X1), (BANK_X1, LBENCH_X0), (LBENCH_X0, EW)):
        s.dim_h(v, a0, a1, 0, f"{a1 - a0:.0f}", off=46)
    for a0, a1 in ((0, 200), (BELT_X0, BELT_X1), (2660, 2920), (2920, 4460),
                   (4210, 4420), (4550, 4800), (4800, 5100)):
        s.dim_h(v, a0, a1, 0, f"{a1 - a0:.0f}", off=38)
    s.dim_h(v, RAIL_X0, RAIL_X1, 0, f'{D["rail_len"]}  RAIL', off=30)
    x0, x1 = tray_x(0)
    s.dim_h(v, x1 - PITCH, x1, 0, f"{PITCH}", off=22)
    s.dim_h(v, CAR_X0, CAR_X1, 0, f"{CAR_X1 - CAR_X0:.0f}  CARRIAGE TRAVEL", off=22)

    # Y dimensions
    for b0, b1 in ((0, 40), (40, 250), (250, 380), (380, 580), (580, 620),
                   (620, 800)):
        s.dim_v(v, b0, b1, EW, f"{b1 - b0:.0f}", off=6)
    s.dim_v(v, 0, 800, EW, "800  DEPTH", off=18)

    s.text(34, 156, f"12 tray slots at {PITCH} pitch · slot 0 east (filled first), "
           f"slot 11 west · tray 0 centreline x {TRAY0_CX:.0f} · the carriage centre "
           f"for slot i sits at x {CAR_X1:.0f} - {PITCH} i", 2.7, "note")
    s.text(34, 161, f"The tray-bank bench top is STEPPED (dashed line at y 340): front "
           f"y 0..340 at z {SHELF_H} carries the trays, rear y 340..640 at z {BH} "
           f"carries the belt and the rail. Sheet 6 shows why.", 2.7, "note")

    # legend
    lx, ly = 34, 166
    s.text(lx, ly, "KEY", 3.4, "stitle")
    for i, (cls, lab) in enumerate([("bought", "Bought in"), ("made", "Shop-built"),
                                    ("belt", "Belt"), ("rail", "Moving axis"),
                                    ("hid", "Hidden / behind")]):
        s.rect(lx + i * 46, ly + 2, 7, 3.8, cls)
        s.text(lx + i * 46 + 9, ly + 5.2, lab, 2.6, "td")
    s.add(f'<path d="M{lx + 232},{ly + 4} L{lx + 246},{ly + 4}" class="flow" '
          f'marker-end="url(#f)"/>')
    s.text(lx + 250, ly + 5.2, "The pouch's path", 2.6, "td")

    # station schedule, short form
    rows = [[str(st["n"]), st["name"],
             f'{st["plan"][0]:.0f} .. {st["plan"][2]:.0f}',
             f'{st["plan"][1]:.0f} .. {st["plan"][3]:.0f}',
             f'{st["z"][0]:.0f} .. {st["z"][1]:.0f}'] for st in ST]
    s.text(34, 182, "STATION COORDINATES  —  as-installed frame", 3.4, "stitle")
    half = 10
    cols = [(7, "", 0), (74, "ITEM", 1), (26, "X", 2), (22, "Y", 3), (22, "Z", 4)]
    s.table(34, 188, cols, rows[:half])
    s.table(34 + 158, 188, cols, rows[half:])
    return s


# =============================================================== 2 ELEVATION
def sheet_elev():
    s = Sheet(2, "ELEVATION FROM THE WALKWAY — EVERY Z", "scale 1:15 · looking north · mm")
    S = 1 / 15
    v = place(0, ENV_H, S, 44, 46)         # top of the block at paper 46
    s.line(*v(-100, 0), *v(EW + 100, 0), "solid")
    for x in range(0, EW + 1, 200):
        s.line(*v(x, 0), *v(x - 30, -45), "hair")

    def box(a0, z0, a1, z1, cls="made"):
        s.mrect(v, a0, z0, a1, z1, cls)

    # benches
    box(0, 40, BANK_X1, SHELF_H)                    # bank bench, front step
    box(0, 40, BANK_X1, BH, "hid")                  # rear top, behind
    box(LBENCH_X0, 40, EW, BH)
    for x in (60, BANK_X1 - 60, LBENCH_X0 + 60, EW - 60):
        s.mrect(v, x - 20, 0, x + 20, 40, "dark")   # levelling feet
    s.text(*v(EW - 900, 90), "8 levelling feet, +-15 mm", 2.4, "note", "end")

    # tray shelf + trays
    for i in range(NTRAY):
        x0, x1 = tray_x(i)
        s.mrect(v, x0, SHELF_H, x1, SHELF_H + 76, "made")
        s.mrect(v, x0 + 8, TRAY_FLOOR, x1 - 8, TRAY_FLOOR + 46, "pouch")
    # belt, guide, rail behind
    s.mrect(v, BELT_X0, BH, BELT_X1, BELT_TOP, "belt")
    s.mrect(v, BELT_X0, BELT_TOP, BELT_X1, BELT_TOP + 30, "hid")
    for x in (BELT_X0, BELT_X1):
        s.circ(*v(x, BELT_TOP - 22), 22 * S, "steel")
    s.mrect(v, RAIL_X0, RAIL_Z - 20, RAIL_X1, RAIL_Z + 20, "rail")
    s.mrect(v, RAIL_X0 - 112, RAIL_Z - 28, RAIL_X0, RAIL_Z + 29, "bought")
    s.mrect(v, CAR_X1 - 50, RAIL_Z - 24, CAR_X1 + 50, RAIL_Z + 26, "dark")
    s.mrect(v, CAR_X1 - BLADE_DX, 864, CAR_X1 + BLADE_DX, 954, "rail")
    s.mrect(v, 0, 0, 200, 480, "bought")            # SORT-CTRL

    # labelling bench kit
    s.mrect(v, 2660, PLATE_LO, 2920, PLATE_HI, "steel")
    s.mrect(v, 2920, BH, 4460, CONV_TOP, "belt")
    s.mrect(v, 3430, CONV_TOP, 3470, 1122, "made")
    s.circ(*v(3450, 1092), 3, "steel")
    for a in (1, -1):
        s.mline(v, 3450, 1092, 3450 + a * 40, 1092 + 154, "thin")
    s.mrect(v, 3800, CONV_TOP, 3960, ENV_H, "bought")
    s.mrect(v, 3840, 1010, 3920, 1090, "dark")      # tamp head
    s.mrect(v, 4210, CONV_TOP, 4420, 1212, "made")
    for j in range(7):
        s.mrect(v, 4222, CONV_TOP + 10 + j * 14, 4408, CONV_TOP + 20 + j * 14, "pouch")
    s.mrect(v, 4184, CONV_TOP - 32, 4216, CONV_TOP, "steel")
    s.mrect(v, 4550, BH, 4800, BH + 155, "bought")
    for cx, r in ((4880, 130), (5030, 130)):
        s.circ(*v(cx, 1100), r * S, "steel")
    s.mrect(v, 4830, 1090, 5090, 1110, "hid")

    # height chain. Two heights 12 mm apart are 0.8 mm of paper at 1:15, so the
    # LINES stay true and only the labels get stacked apart.
    seen = []
    for z, lab in ((0, "0  FLOOR"), (SHELF_H, f"{SHELF_H}  TRAY SHELF"),
                   (BH, f"{BH}  WORKTOP"), (BELT_TOP, f"{BELT_TOP}  BELT"),
                   (CONV_TOP, f"{CONV_TOP}  CONVEYOR"),
                   (RAIL_Z, f"{RAIL_Z}  RAIL AXIS"),
                   (ENV_H, f"{ENV_H}  TALLEST")):
        zy = v(0, z)[1]
        ty = zy
        while any(abs(ty - u) < 3.4 for u in seen):
            ty -= 3.4
        seen.append(ty)
        s.line(*v(-30, z), *v(EW + 40, z), "ctr")
        s.line(v(-30, z)[0], zy, v(-30, z)[0] - 3, ty, "hair")
        s.text(v(-30, z)[0] - 4.5, ty + 1.0, lab, 2.6, "dimtxt", "end")
    for z0, z1 in ((0, SHELF_H), (SHELF_H, BH), (BH, CONV_TOP),
                   (CONV_TOP, RAIL_Z), (RAIL_Z, ENV_H)):
        s.dim_v(v, z0, z1, EW + 40, f"{z1 - z0}", off=6)
    s.dim_v(v, 0, ENV_H, EW + 40, f"{ENV_H}", off=16)

    # the one that matters
    s.text(16, 140, "WHY THE TRAY SHELF IS 100 mm LOWER THAN THE WORKTOP", 3.4, "stitle")
    s.note(16, 146, "A pouch can only be laid on top of a stack from ABOVE it. The apron "
           f"lets go at z {APRON_LO_Z}; the tray floor is at {TRAY_FLOOR}. That is "
           f"{STACK_MAX:.0f} mm of stack — about 22 pouches — before the IR gate calls "
           "the tray full. With the trays sitting on the worktop the belt surface was "
           "only 10 mm above the tray floor, so the second pouch into any tray would "
           "have jammed against the first. Dropping the front half of the bench is the "
           "cheapest fix: nothing above the worktop moves, and the block keeps the "
           f"{BELT_TOP} / {RAIL_Z} / {ENV_H} heights the rest of the line was checked "
           "against.", width=118, dy=3.4)

    s.text(16, 176, "WHAT IS AT EACH HEIGHT", 3.4, "stitle")
    rows = [
        ["0", "Floor", "8 levelling feet take out up to 15 mm of fall"],
        [str(SHELF_H), "Tray shelf", "front section of the bank bench, y 0..340"],
        [f"{TRAY_FLOOR}", "Tray floor", "1.5 mm alu, drops over two dia 6 locating pins"],
        [str(BH), "Both worktops", "the datum for everything else; step <= 1 mm at J1"],
        [f"{APRON_LO_Z}", "Apron lip", "where the pouch lets go, 18 mm short of the tray"],
        [f"{APRON_HI_Z}", "Apron pick-up", "2 mm BELOW the belt so a pouch slides off, not up"],
        [str(BELT_TOP), "Transport belt", "12 mm of frame + belt on the worktop"],
        ["864", "Blade bottom edge", "2 mm +-0.5 over the belt — the sign-off number"],
        [str(PLATE_LO), "Plate low end", "2 mm above the belt, so the step is always DOWN"],
        [str(CONV_TOP), "Bench conveyor / plate high end", "BH + 18 riser + 14 belt"],
        [str(BELT_TOP + 30), "Belt back guide top", "the pouch runs against this face"],
        [str(RAIL_Z), "Paddle rail axis", "340 over the worktop, clears the tallest pouch"],
        [str(ENV_H), "Tallest point", "applicator frame and the label roll, both"],
    ]
    s.table(16, 182, [(16, "z", 0), (58, "WHAT", 1), (186, "WHY IT IS THERE", 2)], rows,
            rh=4.1)
    return s


# ================================================================ 3 SCHEDULE
def sheet_schedule():
    s = Sheet(3, "SCHEDULE — COORDINATES, JOINTS, AND WHAT CHANGED",
              "every item, every fixing · mm")
    s.text(16, 34, "THE FOUR CORRECTIONS THIS DETAIL PASS HAD TO MAKE", 3.6, "stitle")
    y = 40
    for tag, head, body in CHANGES:
        s.text(16, y, tag, 3.0, "warn")
        s.text(25, y, head, 3.0, "th")
        y = s.note(25, y + 4.2, body, width=118) + 2.4
    s.line(16, y, W - 16, y, "hair")

    y += 8
    s.text(16, y, "JOINTS — WHAT BOLTS TO WHAT", 3.6, "stitle")
    rows = [[j[0], j[1], j[2], j[3], j[4]] for j in JOINTS]
    s.table(16, y + 6, [(10, "", 0), (72, "INTERFACE", 1), (108, "HOW IT IS MADE", 2),
                        (72, "FASTENERS", 3), (126, "SET TO", 4)], rows, rh=4.2)
    return s


# ================================================================ 4 DETAIL A
def sheet_detail_a():
    s = Sheet(4, "DETAIL A — THE LABELLING BENCH TRAIN", "scale 1:8 · plan and elevation · mm")
    S = 1 / 8
    A0, A1 = 2620, 5260
    vp = place(A0, 800, S, 26, 48)          # plan:      paper y 48 .. 148
    ve = place(A0, 1250, S, 26, 188)        # elevation: paper y 188 .. 256 (z 700)

    s.text(26, 44, "PLAN", 3.4, "stitle")
    s.mrect(vp, LBENCH_X0, 0, EW, 800, "made")
    for st in ST:
        if st["n"] in (10, 11, 12, 13, 14, 15, 16, 17, 18):
            s.mrect(vp, *st["plan"], st["cls"])
    s.mrect(vp, A0, 380, BELT_X1, 580, "belt")     # belt, clipped to the view
    s.text(*vp(A0 + 20, 480), "to the transport belt", 2.4, "note")
    # conveyor side guides
    for yy in (300, 540):
        s.mline(vp, 2920, yy, 4460, yy, "thin")
    s.text(*vp(3700, 268), "side guides set to the format: 85 / 110 / 130",
           2.4, "note", "middle")

    pth = [(4315, 420), (4200, 420), (3880, 425), (3480, 425), (2920, 470), (2600, 480)]
    d = " ".join(("M" if i == 0 else "L") + f"{vp(*p)[0]:.2f},{vp(*p)[1]:.2f}"
                 for i, p in enumerate(pth))
    s.add(f'<path d="{d}" class="flow" marker-end="url(#f)"/>')

    row = [vp((st["plan"][0] + st["plan"][2]) / 2,
              (st["plan"][1] + st["plan"][3]) / 2) + (st["n"],)
           for st in ST if st["n"] in (10, 11, 12, 13, 14, 15, 16, 17, 18)]
    for bx, px, py, n in spread([(p[0], p[0], p[1], p[2]) for p in row], 8.0):
        s.balloon(bx, 38, n, px, py)

    for a0, a1 in ((2660, 2920), (2920, 4460), (4184, 4216), (4210, 4420),
                   (4550, 4800), (4800, 5100)):
        s.dim_h(vp, a0, a1, 0, f"{a1 - a0:.0f}", off=12)
    for a0, a1 in ((LBENCH_X0, 3450), (3450, 3880), (3880, 4000), (4000, 4200),
                   (4200, 4675)):
        s.dim_h(vp, a0, a1, 0, f"{a1 - a0:.0f}", off=20)
    s.text(26, 174, "The second chain is centre to centre of the working points: "
           "opener pivot x 3450 · tamp x 3880 · photo-eye x 4000 · feed roller x 4200. "
           "Everything on this bench is set out from those four, not from the bench end.",
           2.6, "note")
    for b0, b1 in ((0, 290), (290, 550), (550, 800)):
        s.dim_v(vp, b0, b1, A1 - 10, f"{b1 - b0}", off=6)

    s.text(26, 184, "ELEVATION", 3.4, "stitle")
    s.mline(ve, A0, BH, A1, BH, "solid")
    s.mrect(ve, LBENCH_X0, 700, EW, BH, "made")
    s.mrect(ve, 2660, PLATE_LO, 2920, PLATE_HI, "steel")
    s.mrect(ve, 2920, BH, 4460, CONV_TOP, "belt")
    s.mrect(ve, 2920, BH - 18, 4460, BH, "hid")
    s.text(*ve(3050, BH - 46), "18 mm riser bars", 2.4, "note")
    s.mrect(ve, 3430, CONV_TOP, 3470, 1122, "made")
    s.circ(*ve(3450, 1092), 2.4, "steel")
    for a in (1, -1):
        s.mline(ve, 3450, 1092, 3450 + a * 62, 1092 + 154, "thin")
        s.circ(*ve(3450 + a * 62, 1092 + 154), 3.0, "dark")
    s.mrect(ve, 3800, CONV_TOP, 3820, ENV_H, "bought")
    s.mrect(ve, 3940, CONV_TOP, 3960, ENV_H, "bought")
    s.mrect(ve, 3800, ENV_H - 26, 3960, ENV_H, "bought")
    s.mrect(ve, 3838, 1006, 3922, 1090, "dark")
    s.mrect(ve, 3846, 986, 3914, 1006, "steel")
    s.add(f'<path d="M{ve(3880, 986)[0]:.2f},{ve(3880, 986)[1]:.2f} '
          f'L{ve(3880, 926)[0]:.2f},{ve(3880, 926)[1]:.2f}" class="mot" '
          f'marker-end="url(#m)"/>')
    s.text(*ve(3900, 946), "M3  60 mm stroke", 2.5, "warn")
    s.mrect(ve, 4210, CONV_TOP, 4420, 1212, "made")
    for j in range(9):
        s.mrect(ve, 4218, CONV_TOP + 8 + j * 16, 4412, CONV_TOP + 18 + j * 16, "pouch")
    s.circ(*ve(4200, CONV_TOP - 16), 16 * S, "steel")
    s.mrect(ve, 4160, CONV_TOP + 2, 4192, CONV_TOP + 8, "dark")
    s.mrect(ve, 4550, BH, 4800, BH + 155, "bought")
    for cx in (4880, 5030):
        s.circ(*ve(cx, 1100), 130 * S, "steel")
        s.circ(*ve(cx, 1100), 38 * S, "hid")

    for z0, z1 in ((700, BH), (BH, CONV_TOP), (CONV_TOP, 1092), (1092, 1212),
                   (1212, ENV_H)):
        s.dim_v(ve, z0, z1, A1 - 20, f"{z1 - z0}", off=8)
    for z in (BH, CONV_TOP, ENV_H):
        s.line(*ve(A0 - 10, z), *ve(A1 - 20, z), "ctr")
        s.text(*ve(A0 - 14, z), str(z), 2.6, "dimtxt", "end")

    s.text(16, 264, "THE TWO THINGS PEOPLE GET WRONG HERE", 3.4, "stitle")
    s.note(16, 269, "The Zebra never touches a pouch. It prints, peels the label off its "
           "liner at the peel bar and holds it standing in air; the PL400e's tamp pad "
           "crosses a 120 mm gap, picks it with vacuum, and only then comes down 60 mm "
           "onto the pouch. That is the whole print-and-apply hand-off — the one joint in "
           "this block with no fasteners in it (J5).", width=62, dy=3.1)
    s.note(116, 269, "And the magazine feeds off the BOTTOM of the stack, not the top. "
           "The stack's own weight holds the bottom pouch down on the feed roller and the "
           "2.0 mm knife gate lets exactly one through — so refilling the magazine never "
           "stops the machine.", width=62, dy=3.1)
    return s


# ================================================================ 5 DETAIL B
def sheet_detail_b():
    s = Sheet(5, "DETAIL B — THE HAND-OFF, AND THE PADDLE IN PLAN",
              "sections 1:2.5 and 1:5 · mm")
    S = 1 / 2.5
    s.text(24, 36, "DETAIL B — BENCH CONVEYOR -> TRANSFER PLATE -> TRANSPORT BELT",
           3.4, "stitle")
    s.text(24, 41, "section on the flow centreline, looking north · 1:2.5", 2.6, "note")

    v = place(2600, 980, S, 30, 48)         # z 980 at paper 48, z 812 at 115.2
    # worktops
    s.mrect(v, 2600, 812, 2720, BH, "cut")
    s.mrect(v, 2820, 812, 3000, BH, "cut")
    s.text(*v(2650, 830), "BANK BENCH", 2.4, "note")
    s.text(*v(2860, 830), "LABELLING BENCH", 2.4, "note")
    s.dim_h(v, 2720, 2820, 812, "100  gap, cross-braced (J1)", off=16)

    # transport belt entry
    s.circ(*v(2680, BELT_TOP - 22), 22 * S, "steel")
    s.mrect(v, 2600, BH, 2702, BELT_TOP, "belt")
    s.text(*v(2600, BELT_TOP + 26), "TRANSPORT BELT  0.30 m/s  -X", 2.5, "th")
    # conveyor nose
    s.mrect(v, 2920, BH, 3000, CONV_TOP, "belt")
    s.mrect(v, 2920, BH - 18, 3000, BH, "made")
    s.circ(*v(2932, CONV_TOP - 12), 12 * S, "steel")
    s.text(*v(2930, CONV_TOP + 22), "BENCH CONVEYOR  0.25 m/s", 2.5, "th")
    # the plate
    s.poly(v, [(2660, PLATE_LO), (2920, PLATE_HI), (2920, PLATE_HI - 4),
               (2660, PLATE_LO - 4)], "steel")
    s.text(*v(2760, 900), "TRANSFER PLATE  260 x 200 x 1.5 stainless", 2.6, "th")
    s.text(*v(2760, 893), "polished, no lip at either end", 2.4, "note")

    # the numbers that matter
    s.dim_v(v, PLATE_LO, PLATE_HI, 2645, "18  fall", off=-12, anchor="end")
    s.dim_h(v, 2660, 2920, 850, "260", off=-30)
    s.text(*v(2790, 872), "4.0 deg", 2.8, "dimtxt", "middle")
    s.dim_v(v, BELT_TOP, PLATE_LO, 2712, "2  STEP DOWN", off=14)
    s.dim_h(v, 2660, 2680, 940, "20  overlap", off=0)
    s.text(*v(2600, 960), "The plate overhangs the entry drum by 20 mm so there is no gap "
           "for a pouch nose to drop into.", 2.5, "note")
    s.text(*v(2600, 800), "Sign-off: <= 3 mm at any joint along here. A 3 mm lip tips a "
           "floppy empty over before the paddle ever sees it — this is the single most "
           "common way this block fails.", 2.5, "warn")

    # a pouch on the plate
    s.poly(v, [(2700, 866), (2810, 874), (2810, 878), (2700, 870)], "pouch")

    # ---------------- paddle plan ----------------
    s.text(24, 150, "DETAIL D — THE DEFLECTOR BLADE IN PLAN", 3.4, "stitle")
    s.text(24, 155, "1:5 · drawn parked at slot 0 · mm", 2.6, "note")
    S2 = 1 / 5
    v2 = place(CAR_X1 - 300, 640, S2, 30, 158)      # y 640 at paper 158, y 40 at 278

    s.mrect(v2, CAR_X1 - 300, 380, CAR_X1 + 200, 580, "belt")
    s.mrect(v2, CAR_X1 - 300, 580, CAR_X1 + 200, 586, "made")
    s.mrect(v2, CAR_X1 - 300, APRON_LO_Y, CAR_X1 + 200, 380, "made")
    x0, x1 = tray_x(0)
    s.mrect(v2, x0, 40, x1, 250, "made")
    s.text(*v2((x0 + x1) / 2, 145), "TRAY  SLOT 0", 2.6, "th", "middle")
    s.mrect(v2, CAR_X1 - 50, 580, CAR_X1 + 50, 620, "dark")
    s.poly(v2, [(CAR_X1 + BLADE_DX, 586), (CAR_X1 - BLADE_DX, 383),
                (CAR_X1 - BLADE_DX + 6, 383), (CAR_X1 + BLADE_DX + 6, 586)], "rail")
    s.text(*v2(CAR_X1 + 20, 500), "38 deg", 2.8, "dimtxt")
    s.dim_h(v2, CAR_X1 - BLADE_DX, CAR_X1 + BLADE_DX, APRON_LO_Y,
            f"{2 * BLADE_DX}  blade X footprint", off=14)
    s.dim_h(v2, CAR_X1 - BLADE_DX, CAR_X1, APRON_LO_Y, f"{BLADE_DX}  offset", off=22)
    s.mline(v2, CAR_X1, 640, CAR_X1, APRON_LO_Y, "ctr")
    s.mline(v2, (x0 + x1) / 2, 300, (x0 + x1) / 2, 20, "ctr")
    s.dim_v(v2, 380, 580, CAR_X1 + 190, "200  belt width", off=8)

    d = f"M{v2(CAR_X1 + 190, 480)[0]:.2f},{v2(CAR_X1 + 190, 480)[1]:.2f} " \
        f"L{v2(CAR_X1 + 60, 480)[0]:.2f},{v2(CAR_X1 + 60, 480)[1]:.2f} " \
        f"L{v2(CAR_X1 - 110, 300)[0]:.2f},{v2(CAR_X1 - 110, 300)[1]:.2f} " \
        f"L{v2((x0 + x1) / 2, 160)[0]:.2f},{v2((x0 + x1) / 2, 160)[1]:.2f}"
    s.add(f'<path d="{d}" class="flow" marker-end="url(#f)"/>')

    s.text(160, 158, "WHY THE RAIL IS NOT OVER THE TRAYS", 3.4, "stitle")
    s.note(160, 165, "The blade discharges at its DOWNSTREAM corner, 130 mm ahead of the "
           "carriage centre. That is why the rail sits 130 mm further east than the tray "
           f"line: the carriage centre for slot i is at x {CAR_X1:.0f} - 210 i, and the "
           "corner it discharges over lands on the tray centreline. Get this offset "
           "wrong and every pouch lands one slot early. The rail is still the same "
           f'{D["rail_len"]} mm stick — only where it is bolted changed.', width=62)

    s.text(160, 200, "ONE MOTOR, AND IT IS USUALLY IDLE", 3.4, "stitle")
    s.note(160, 207, "Nothing else on this axis moves. The belt supplies the motion, the "
           "blade supplies the direction, gravity supplies the lay-down. The motor only "
           "runs when the queue changes variety or weight — which is why pre-sorting the "
           "queue is a mechanical decision, not a software one: it is what makes ONE "
           "axis enough.", width=62)

    s.text(160, 238, "COMMISSIONING", 3.4, "stitle")
    s.note(160, 245, "A pouch must not drift more than 20 mm across the belt over the "
           "full 2600 mm. The transfer plate's side guides set it against the back "
           "guide; nothing holds it there afterwards.", width=62)
    return s


# ================================================================ 6 DETAIL C
def sheet_detail_c():
    s = Sheet(6, "DETAIL C — HOW A POUCH GETS FROM THE BELT INTO THE TRAY",
              "cross-section through a tray slot · 1:2.5 · looking west · mm")
    S = 1 / 3
    v = place(-30, 1250, S, 100, 44)         # y -30 at paper 100, z 700 at 227.7

    # bench
    s.mrect(v, 0, 700, 340, SHELF_H, "cut")
    s.mrect(v, 340, 700, 640, BH, "cut")
    s.text(*v(60, 726), "SHELF", 2.5, "note")
    s.text(*v(430, 726), "WORKTOP", 2.5, "note")

    # tray
    s.mrect(v, 40, SHELF_H, 250, TRAY_FLOOR, "steel")
    s.mrect(v, 40, TRAY_FLOOR, 46, TRAY_FLOOR + 74, "steel")     # backstop
    for j in range(11):
        s.mrect(v, 52, TRAY_FLOOR + 2 + j * 5, 244, TRAY_FLOOR + 6 + j * 5, "pouch")
    s.text(*v(145, TRAY_FLOOR + 66), "up to 22 pouches", 2.5, "note", "middle")
    s.text(*v(145, TRAY_FLOOR + 84), "backstop 74 high, operator side", 2.4, "note",
           "middle")
    s.circ(*v(70, SHELF_H), 1.4, "dark")
    s.circ(*v(220, SHELF_H), 1.4, "dark")

    # apron
    s.poly(v, [(APRON_HI_Y, APRON_HI_Z), (APRON_LO_Y, APRON_LO_Z),
               (APRON_LO_Y, APRON_LO_Z - 4), (APRON_HI_Y, APRON_HI_Z - 4)], "steel")
    s.text(*v(330, 890), "LAY-DOWN APRON", 2.8, "th", "middle")
    s.text(*v(330, 883), "1.5 stainless, 2520 long, fixed", 2.4, "note", "middle")

    # belt + guide
    s.mrect(v, 380, BH, 580, BELT_TOP, "belt")
    s.mrect(v, 580, BELT_TOP, 586, BELT_TOP + 30, "steel")
    s.text(*v(700, BELT_TOP + 16), "BACK GUIDE", 2.5, "th")
    s.mrect(v, 400, BELT_TOP, 530, BELT_TOP + 5, "pouch")
    s.text(*v(465, BELT_TOP + 16), "pouch on the belt", 2.4, "note", "middle")

    # blade in section
    s.mrect(v, 377, 864, 586, 954, "rail")
    s.text(*v(700, 930), "DEFLECTOR BLADE  330 x 90 x 2", 2.8, "th")
    s.text(*v(700, 922), "section — in plan it lies at 38 deg", 2.4, "note")
    s.dim_v(v, BELT_TOP, 864, 620, "2  clearance", off=26)

    # rail + carriage
    s.mrect(v, 580, RAIL_Z - 20, 620, RAIL_Z + 20, "rail")
    s.mrect(v, 570, RAIL_Z - 24, 640, RAIL_Z + 26, "dark")
    s.mrect(v, 578, 970, 590, RAIL_Z - 24, "steel")
    s.text(*v(700, RAIL_Z + 4), "V-SLOT 40x40 + CARRIAGE", 2.8, "th")
    s.text(*v(700, RAIL_Z - 6), f"axis z {RAIL_Z}, travel 2310 in X", 2.4, "note")
    s.mrect(v, 600, BELT_TOP + 30, 612, RAIL_Z - 24, "made")
    s.text(*v(700, 1050), "6 mm back plate off the belt frame (J10)", 2.4, "note")

    # the pouch's fall
    d = (f"M{v(470, BELT_TOP + 8)[0]:.2f},{v(470, BELT_TOP + 8)[1]:.2f} "
         f"L{v(380, 862)[0]:.2f},{v(380, 862)[1]:.2f} "
         f"L{v(APRON_LO_Y, APRON_LO_Z + 4)[0]:.2f},{v(APRON_LO_Y, APRON_LO_Z + 4)[1]:.2f} "
         f"L{v(200, TRAY_FLOOR + 60)[0]:.2f},{v(200, TRAY_FLOOR + 60)[1]:.2f}")
    s.add(f'<path d="{d}" class="flow" marker-end="url(#f)"/>')

    # dimensions — each on its own paper column so none of them overprint
    s.dim_v(v, SHELF_H, BH, -20, f"{BH - SHELF_H}  bench step", off=-22, anchor="end")
    s.dim_v(v, TRAY_FLOOR, APRON_LO_Z, 30, f"{STACK_MAX:.0f}  stack room", off=-11,
            anchor="end")
    s.dim_v(v, APRON_LO_Z, APRON_HI_Z, 258, "42", off=8)
    s.dim_h(v, APRON_LO_Y, APRON_HI_Y, 1010, "112", off=-14)
    s.text(*v(324, 1030), "20.6 deg", 2.8, "dimtxt", "middle")
    s.dim_h(v, 250, APRON_LO_Y, 790, "18  clear", off=18)
    s.dim_h(v, 40, 250, 700, "210  TRAY", off=14)
    s.dim_h(v, 380, 580, 700, "200  BELT", off=14)
    s.dim_h(v, 0, 640, 700, "640  BENCH DEPTH", off=24)
    s.dim_v(v, BELT_TOP, 864, 620, "2  clearance", off=26)

    s.text(16, 40, "THE FOUR-STEP LAY-DOWN", 3.4, "stitle")
    for i, (h, b) in enumerate([
            ("1  BELT", "The pouch arrives at 0.30 m/s lying flat, its back edge running "
             "on the back guide."),
            ("2  BLADE", "It meets the parked blade and is turned 38 deg toward the "
             "operator. No motor fires — the belt is still the only thing pushing."),
            ("3  APRON", "It leaves the belt's front edge 2 mm above the apron lip, slides "
             "112 mm at 20.6 deg and is let go 18 mm short of the tray."),
            ("4  TRAY", "It falls the last 66 mm onto the top of the stack, flat. The IR "
             "gate reads the stack height and calls the tray full at 55 mm.")]):
        s.text(16, 48 + i * 22, h, 3.0, "th")
        s.note(16, 53 + i * 22, b, width=34)

    s.text(16, 148, "WHY IT CANNOT BE THE OTHER WAY UP", 3.4, "stitle")
    s.note(16, 155, "An empty doypack is film. It has no beam strength: pushed against "
           "anything above its own thickness it folds instead of sliding. So the pouch is "
           "never pushed UP over a lip, never gripped, and never dropped down a channel "
           "where it can flutter. Everything it does here is downhill and flat.", width=34)
    s.note(16, 196, "That is also why the tray's belt side has no lip at all: the apron "
           "IS the lip. And why the backstop is on the operator's side, where the pouch "
           "ends up, not where it arrives.", width=34)
    s.note(16, 232, "IR fill gate sits on the side wall at 55 mm. Green = space, amber = "
           "break the run out. The operator lifts the tray straight up off its pins and "
           "carries it to B2's staging shelf.", width=34)
    return s


# ================================================================ 7 MOTION
def sheet_motion():
    s = Sheet(7, "MOTION — THE SIX THINGS THAT MOVE", "strokes, speeds and what fires them")
    s.text(16, 34, "MOVING ELEMENTS", 3.6, "stitle")
    rows = [[m[0], m[1], m[2], m[3], m[4], m[5]] for m in MOTION]
    y = s.table(16, 40, [(10, "", 0), (52, "ELEMENT", 1), (34, "AXIS", 2),
                         (48, "STROKE / SPEED", 3), (62, "DRIVE", 4),
                         (182, "WHAT FIRES IT", 5)], rows, rh=4.4)

    y += 6
    s.text(16, y, "AND WHAT DOES NOT MOVE", 3.6, "stitle")
    s.note(16, y + 6, "The printer (it only moves media inside itself), the transfer plate, "
           "the lay-down apron, the belt back guide, all twelve trays, the SORT-CTRL "
           "cabinet, and the pouch magazine. Six movers in the whole block, and only one "
           "of them — the paddle — is on a controlled axis. That is the number to quote "
           "when someone asks how much there is to go wrong.", width=150)

    y += 22
    s.text(16, y, "ONE POUCH, 2.8 SECONDS", 3.6, "stitle")
    rows = [[q[0], q[1], q[2], q[3]] for q in SEQ]
    y = s.table(16, y + 6, [(14, "t / s", 0), (94, "WHAT HAPPENS", 1),
                            (86, "WHAT MOVES", 2), (194, "NOTE", 3)], rows, rh=4.4)

    # timing bar
    y += 8
    s.text(16, y, "THE SAME THING AS A BAR — 1300 POUCHES / HOUR", 3.6, "stitle")
    x0, wpx = 16, 250
    sc = wpx / 3.0
    y += 8
    bars = [("M1 feed", 0.0, 0.3), ("M2 conveyor", 0.3, 2.5), ("M3 tamp", 1.0, 1.8),
            ("M4 opener", 1.9, 2.3), ("plate", 2.5, 2.7), ("M5 belt", 2.7, 3.0)]
    for i, (lab, t0, t1) in enumerate(bars):
        yy = y + i * 6
        s.text(x0, yy + 3, lab, 2.6, "td")
        s.rect(x0 + 34, yy, wpx, 4.4, "band")
        s.rect(x0 + 34 + t0 * sc, yy, (t1 - t0) * sc, 4.4, "bought")
    for t in range(4):
        s.line(x0 + 34 + t * sc, y - 2, x0 + 34 + t * sc, y + len(bars) * 6, "hair")
        s.text(x0 + 34 + t * sc, y - 3.4, f"{t}.0 s", 2.4, "note", "middle")
    s.note(x0 + 300, y, "M5 and M6 are off this chart on purpose. The belt runs "
           "continuously, and the paddle only indexes on a run change — typically once "
           "every few hundred pouches. Neither is on the critical path, which is why "
           "1300/h is set by the applicator alone.", width=48)
    return s


# ============================================================ 8 CONNECTIONS
def sheet_conn():
    s = Sheet(8, "CONNECTIONS — POWER, AIR, NETWORK, SIGNAL",
              "one line per service · not to scale")

    def node(x, y, w, h, title, sub=""):
        s.rect(x, y, w, h, "box")
        if sub and h >= 12:
            s.text(x + w / 2, y + 5.2, title, 2.9, "th", "middle")
            s.text(x + w / 2, y + 9.4, sub, 2.4, "note", "middle")
        else:
            s.text(x + 2.5, y + h / 2 + 1.1, title, 2.7, "th")
            if sub:
                s.text(x + w - 2.5, y + h / 2 + 1.1, sub, 2.5, "note", "end")
        return x, y + h / 2, x + w

    def fan(src, targets, cls, bus_x, label=""):
        """One source, a vertical bus, then a spur into each consumer's left face.

        Drawn as a bus rather than N independent elbows: independent elbows are
        what put a power line straight through the middle of a box on the first
        pass of this sheet.
        """
        sx, sy, sr = src
        ys = [t[1] for t in targets]
        s.add(f'<path d="M{sr:.1f},{sy:.1f} L{bus_x:.1f},{sy:.1f}" class="{cls}"/>')
        s.add(f'<path d="M{bus_x:.1f},{min(min(ys), sy):.1f} '
              f'L{bus_x:.1f},{max(max(ys), sy):.1f}" class="{cls}"/>')
        for tx, ty, _ in targets:
            s.add(f'<path d="M{bus_x:.1f},{ty:.1f} L{tx:.1f},{ty:.1f}" class="{cls}"/>')
            if label:
                s.text(bus_x - 1.6, ty - 1.2, label, 2.3, "note", "end")

    # ---- 230 V, left column
    s.text(16, 34, "230 V — ONE 16 A CIRCUIT, FOUR OUTLETS", 3.4, "stitle")
    src = node(16, 38, 46, 13, "230 V / 16 A", "one circuit")
    mid = node(70, 38, 46, 13, "4-way IP44", "under the top, x 4900")
    s.add(f'<path d="M{src[2]:.1f},{src[1]:.1f} L{mid[0]:.1f},{mid[1]:.1f}" class="pwr"/>')
    tg = [node(130, 30 + i * 13, 70, 11, n, w_) for i, (n, w_) in enumerate(POWER)]
    fan(mid, tg, "pwr", 123)
    s.text(16, 90, "570 W peak across the whole block", 2.6, "warn")

    # ---- 24 V, left column
    s.text(16, 102, "24 V DC — EVERYTHING THAT MOVES OR SENSES", 3.4, "stitle")
    src = node(16, 106, 46, 13, "24 V / 10 A PSU", "240 W")
    tg = [node(90, 106 + i * 10, 110, 8.4, n, w_) for i, (n, w_) in enumerate(DC24)]
    fan(src, tg, "pwr", 78)

    # ---- network, left column
    s.text(16, 190, "NETWORK", 3.4, "stitle")
    src = node(16, 194, 46, 13, "Switch / n8n", "wired + WiFi")
    tg = [node(90, 190 + i * 13, 110, 11, n, w_) for i, (n, w_) in enumerate(NET)]
    fan(src, tg, "net", 78)

    # ---- air, right column
    s.text(216, 34, "COMPRESSED AIR — 6 BAR", 3.4, "stitle")
    src = node(216, 38, 50, 13, "6 bar, 8 mm main", "tee'd off B2's line")
    mid = node(274, 38, 46, 13, "FRL unit", "x 4500")
    s.add(f'<path d="M{src[2]:.1f},{src[1]:.1f} L{mid[0]:.1f},{mid[1]:.1f}" class="air"/>')
    tg = [node(334, 30 + i * 13, 70, 11, n, w_) for i, (n, w_) in enumerate(AIR)]
    fan(mid, tg, "air", 327, "6 mm")

    # ---- signal, right column
    s.text(216, 96, "SIGNAL — 24 V I/O INTO SORT-CTRL", 3.4, "stitle")
    y = 104
    for a, arrow, b in SIG:
        s.text(216, y, a, 2.6, "td")
        s.add(f'<path d="M{294:.1f},{y - 1:.1f} L{308:.1f},{y - 1:.1f}" class="sig" '
              f'marker-end="url(#m)"/>')
        s.text(312, y, b, 2.6, "td")
        y += 6.6
    s.text(216, 150, "The E-stop loop is the only one with a safety role: it drops 24 V "
           "motion and leaves the printer alive, so a stop never costs a half-printed "
           "label.", 2.5, "note")

    s.text(216, 168, "WHAT EACH SERVICE IS FOR", 3.4, "stitle")
    s.note(216, 175, "Power moves things. Air only ever does two jobs in this block: "
           "press the label on, and part the two films of the pouch. Network carries "
           "identity and nothing else — the QR printed here is what makes a pouch a "
           "database row, and every block downstream only ever reads it back. Signal is "
           "what ties the six movers to the two photo-eyes and the twelve fill gates; "
           "there is no PLC anywhere in it.", width=62)
    return s


# =================================================================== build
def check():
    """The detail geometry must still be the geometry the line published."""
    bad = []
    if fx(D["bench_l"]) != LBENCH_X0 or D["bank_l"] != BANK_X1:
        bad.append("bench positions disagree with params.json")
    if BELT_X1 - BELT_X0 != D["belt_len"]:
        bad.append(f"belt length {BELT_X1 - BELT_X0} != published {D['belt_len']}")
    if RAIL_X1 - RAIL_X0 != D["rail_len"]:
        bad.append(f"rail length != published {D['rail_len']}")
    if round(CAR_X1 - CAR_X0) != (NTRAY - 1) * PITCH:
        bad.append("carriage travel is not 11 tray pitches")
    if not (RAIL_X0 <= CAR_X0 - 50 and CAR_X1 + 50 <= RAIL_X1):
        bad.append("the carriage runs off the end of the rail")
    for st in ST:
        x0, y0, x1, y1 = st["plan"]
        if not (-120 <= x0 < x1 <= EW + 10 and 0 <= y0 < y1 <= 800):
            bad.append(f'station {st["n"]} ({st["name"]}) is outside the envelope')
        if st["z"][1] > ENV_H:
            bad.append(f'station {st["n"]} is taller than the published {ENV_H}')
    if APRON_LO_Z <= TRAY_FLOOR:
        bad.append("the apron lets go below the tray floor")
    if STACK_MAX < 40:
        bad.append(f"only {STACK_MAX} mm of stack room — the tray fills in a handful")
    if PLATE_LO <= BELT_TOP:
        bad.append("the transfer plate steps UP onto the belt")
    if PLATE_LO - BELT_TOP > 3:
        bad.append(f"plate-to-belt step is {PLATE_LO - BELT_TOP} mm, over the 3 mm limit")
    if PLATE_HI != CONV_TOP:
        bad.append("the plate does not meet the conveyor it is fed by")
    if bad:
        raise AssertionError("B1-200 detail:\n  - " + "\n  - ".join(bad))


def build():
    check()
    sheets = [sheet_plan(), sheet_elev(), sheet_schedule(), sheet_detail_a(),
              sheet_detail_b(), sheet_detail_c(), sheet_motion(), sheet_conn()]
    body = "\n".join(x.svg() for x in sheets)
    html = (f'<!doctype html><meta charset="utf-8">'
            f'<title>{M["assembly"]} — B1-200 Mechanical Detail</title>'
            f"<style>{CSS}</style>{body}")
    path = HERE / "B1-200_Detail.html"
    path.write_text(html, encoding="utf-8")
    return path, len(sheets)


def demo():
    path, n = build()
    html = path.read_text(encoding="utf-8")
    for val in (EW, BH, BELT_TOP, RAIL_Z, ENV_H, SHELF_H, CONV_TOP, PITCH):
        assert str(int(val)) in html, f"{val} never reached the sheets"
    assert html.count("<svg") == n, "a sheet went missing"
    assert "38 deg" in html and "20.6 deg" in html, "the two angles must be on the sheets"
    print(f"OK  {path.name}  |  {n} A3 sheets  |  {len(ST)} stations, "
          f"{len(JOINTS)} joints, {len(MOTION)} movers  |  "
          f"{len(html.encode()) // 1024} KB")
    print(f"    tray shelf {SHELF_H}  ·  stack room {STACK_MAX:.0f} mm  ·  "
          f"carriage {CAR_X0:.0f}..{CAR_X1:.0f} on a rail {RAIL_X0:.0f}..{RAIL_X1:.0f}")


if __name__ == "__main__":
    demo()
