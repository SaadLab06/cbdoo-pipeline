"""CBDOO Top Room — electrical guide rev1 (cabinet, power, wiring, pins, bring-up).

Writes ../pdf/CBDOO_TopRoom_Electrical_rev1.pdf
Run:  python scripts/toproom_electrical_pdf.py

The schematic is drawn from a small box list and verified by asserts (no box
overlaps, everything inside the page, every wire ends on a box) — the project
rule is "verify by calculation, never by screenshot".
Companion prose: docs/TOPROOM_CONTROL_AND_SOFTWARE.md; buy list: docs/TOPROOM_PRODUCT_LIST.md.
"""
import os
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "pdf", "CBDOO_TopRoom_Electrical_rev1.pdf")

INK, MUTED, LINE, HEAD = (colors.HexColor(c) for c in ("#1f2933", "#616e7c", "#cbd2d9", "#e4e7eb"))
RED, BLUE, GREEN, ORANGE = (colors.HexColor(c) for c in ("#c4262a", "#2b3f9e", "#1e8a57", "#e0790f"))

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=19, leading=23, alignment=TA_LEFT, textColor=INK, spaceAfter=4)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12.5, leading=15, textColor=INK, spaceBefore=9, spaceAfter=3)
P = ParagraphStyle("p", parent=ss["BodyText"], fontSize=9, leading=12.2, textColor=INK)
SM = ParagraphStyle("sm", parent=P, fontSize=7.8, leading=10.2, textColor=MUTED)
CELL = ParagraphStyle("cell", parent=P, fontSize=7.8, leading=9.8)
CELLB = ParagraphStyle("cellb", parent=CELL, fontName="Helvetica-Bold")


def p(t, st=P):
    return Paragraph(t, st)


def table(rows, widths):
    data = [[p(c, CELLB if i == 0 else CELL) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("BACKGROUND", (0, 0), (-1, 0), HEAD),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.5), ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))
    return t


# ------------------------------------------------------------------ schematic
# page-space boxes: name -> (x, y, w, h, fill, lines). Units = points inside a 760x480 drawing.
BOX = {
    "mains": (20, 400, 90, 40, "#fde2e2", ["230 V wall socket", "16 A"]),
    "sw": (135, 400, 90, 40, "#fde2e2", ["main switch 2P", "+ fuses C10 / C6"]),
    "fr900": (250, 400, 130, 40, "#fde2e2", ["FR-900 sealer", "~700 W, owned, always on"]),
    "psu1": (135, 320, 100, 44, "#fff3d6", ["PSU1 LRS-350-24", "belts + pushers + logic"]),
    "psu2": (365, 320, 100, 44, "#fff3d6", ["PSU2 LRS-350-24", "gantry"]),
    "estop": (20, 250, 90, 40, "#fde2e2", ["E-STOP 2 NC", "NC1 -> K2+K3 coils", "NC2 -> input"]),
    "k2": (135, 250, 100, 40, "#fff3d6", ["K2 30 A relay", "24 V to belt drivers + H1 H3-H5"]),
    "k3": (365, 250, 100, 40, "#fff3d6", ["K3 30 A relay", "24 V to D10, D11"]),
    "drv": (135, 160, 220, 60, "#e6efff", ["D1 D2 D4 belt drivers (seller) + H1 H3 H4 H5 BTS7960", "M1 M2 buffer belts (shared STEP/DIR, own ENA), M4 main belt, D3 spare", "P1 P3 P4 P5 24 V rod actuators: extend / retract from MCP #2"]),
    "gdrv": (365, 160, 120, 60, "#e6efff", ["D10, D11  DM542", "gantry X (closed loop)", "gantry Y"]),
    "esp": (20, 60, 110, 70, "#e3f5ea", ["ESP32-A", "2 STEP/DIR buses + ENA", "UART: NT-90", "I2C: MCP23017"]),
    "mcp": (160, 60, 100, 50, "#e3f5ea", ["MCP23017 x2 I2C", "16 IO each", "PE in, relays + pusher out"]),
    "opto": (290, 60, 110, 50, "#e3f5ea", ["2x 8-ch opto boards", "PE1..PE8, PE5b,", "START, E-stop mon."]),
    "rly": (160, 0, 100, 40, "#e3f5ea", ["4-ch relay board", "green / amber / red+buzz"]),
    "tower": (290, 0, 110, 40, "#e3f5ea", ["tower light 24 V", "green amber red buzzer"]),
    "pe": (430, 60, 100, 50, "#e3f5ea", ["9 photo-eyes E3F", "NPN, 24 V", "3 wires each"]),
    "dlc": (520, 250, 120, 40, "#e3f5ea", ["MKS DLC32 (FluidNC)", "12-24 V from PSU2"]),
    "servo": (520, 160, 120, 40, "#e3f5ea", ["bucket servo RDS3225", "6 V from buck, PWM DLC32"]),
    "buck": (520, 320, 120, 44, "#fff3d6", ["bucks 24->5 V (ESP32)", "24->6 V 5 A (servo)"]),
    "pc": (660, 60, 90, 70, "#eeeeee", ["PC (FastAPI)", "USB: balance RS232", "WiFi/LAN: ESP32-A,", "DLC32 telnet"]),
    "bal": (660, 160, 90, 40, "#eeeeee", ["balance XY-2C", "RS232 -> FTDI USB"]),
    "start": (430, 0, 100, 40, "#e3f5ea", ["START button 22 mm", "green LED 24 V"]),
}
# wires: (from, to, colour, label) drawn from box centre-edge to box centre-edge (orthogonal-ish straight lines)
WIRE = [
    ("mains", "sw", RED, "L N PE"), ("sw", "fr900", RED, "230 V"),
    ("sw", "psu1", RED, "230 V"), ("sw", "psu2", RED, "230 V"),
    ("psu1", "k2", ORANGE, "24 V"), ("psu2", "k3", ORANGE, "24 V"),
    ("k2", "drv", ORANGE, "24 V power"), ("k3", "gdrv", ORANGE, "24 V power"),
    ("estop", "k2", RED, "NC1"), ("estop", "k3", RED, "NC1"),
    ("esp", "drv", BLUE, "STEP DIR ENA 3.3 V"), ("esp", "mcp", BLUE, "I2C"), ("mcp", "opto", BLUE, "3.3 V in"),
    ("mcp", "rly", BLUE, "3 out"), ("rly", "tower", ORANGE, "24 V"),
    ("opto", "pe", ORANGE, "24 V NPN"), ("opto", "start", ORANGE, "24 V"),
    ("dlc", "gdrv", BLUE, "STEP DIR"), ("dlc", "servo", BLUE, "PWM"), ("buck", "servo", ORANGE, "6 V"),
    ("psu2", "dlc", ORANGE, "24 V"), ("psu2", "buck", ORANGE, "24 V"),
    ("bal", "pc", MUTED, "USB"), ("pc", "esp", MUTED, "WiFi"), ("pc", "dlc", MUTED, "telnet"),
]


def _edge_point(a, b):
    """point on box a's edge toward box b's centre"""
    ax, ay, aw, ah = a[:4]
    bx, by, bw, bh = b[:4]
    acx, acy = ax + aw / 2, ay + ah / 2
    bcx, bcy = bx + bw / 2, by + bh / 2
    dx, dy = bcx - acx, bcy - acy
    if abs(dx) * ah > abs(dy) * aw:  # leave through left/right edge
        x = ax + aw if dx > 0 else ax
        y = acy + dy * (aw / 2) / abs(dx)
    else:
        y = ay + ah if dy > 0 else ay
        x = acx + dx * (ah / 2) / abs(dy)
    return x, y


def schematic():
    W, H = 760, 450
    d = Drawing(W, H)
    # verify: inside page, no overlaps
    names = list(BOX)
    for n in names:
        x, y, w, h = BOX[n][:4]
        assert 0 <= x and x + w <= W and 0 <= y and y + h <= H, n
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = BOX[names[i]][:4], BOX[names[j]][:4]
            assert (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]), (names[i], names[j])
    for f, t, col, lab in WIRE:
        assert f in BOX and t in BOX, (f, t)
        x1, y1 = _edge_point(BOX[f], BOX[t])
        x2, y2 = _edge_point(BOX[t], BOX[f])
        d.add(Line(x1, y1, x2, y2, strokeColor=col, strokeWidth=1.1))
        d.add(String((x1 + x2) / 2 + 2, (y1 + y2) / 2 + 2, lab, fontSize=5.6, fillColor=col))
    for n, (x, y, w, h, fill, lines) in BOX.items():
        d.add(Rect(x, y, w, h, fillColor=colors.HexColor(fill), strokeColor=INK, strokeWidth=0.8, rx=3, ry=3))
        for k, ln in enumerate(lines):
            d.add(String(x + 4, y + h - 10 - k * 9, ln, fontSize=6.6 if k else 7.2,
                         fontName="Helvetica" if k else "Helvetica-Bold", fillColor=INK))
    d.add(String(4, H - 8, "red = 230 V   orange = 24 V power   blue = 3.3 V signal   grey = data (USB / network)", fontSize=6.5, fillColor=MUTED))
    k = 0.80  # fit under the title on one landscape page
    d.scale(k, k)
    d.width, d.height = W * k, H * k
    return d


# ------------------------------------------------------------------ tables
POWER = [
    ["Rail", "Source", "Feeds", "Protection / size"],
    ["230 V AC", "wall socket 16 A -> 2-pole main switch on the cabinet door", "PSU1 and PSU2. The FR-900 does NOT pass through the cabinet - it stays on its own wall socket", "C10 breaker (or 10 A fuse) for the PSUs; 3 x 1.5 mm2"],
    ["24 V-A (motion, belts side)", "PSU1 LRS-350-24 (14 A)", "K2 -> D1 D2 D4 (the belt seller's drivers, in the cabinet) + H1 H3 H4 H5 (four BTS7960, pushers P1 P3 P4 P5) ; also the logic rail below", "10 A fuse on the driver branch, 1.5 mm2 to the drivers"],
    ["24 V-L (logic)", "PSU1 output, own fuse", "opto boards, 9 photo-eyes (30 mA each), relay boards, tower light, K2/K3 coils, START LED, bucks", "3 A fuse; 0.75 mm2"],
    ["24 V-B (gantry)", "PSU2 LRS-350-24 (14 A)", "K3 -> D7, D8 ; DLC32 12-24 V input ; servo buck", "10 A fuse; 1.5 mm2"],
    ["5 V", "buck 24->5 V 3 A", "ESP32-A (VIN), MCP23017 (or run both from 3.3 V) - keep the PC USB free for flashing", "part of the logic rail"],
    ["6 V", "buck 24->6 V 5 A", "bucket servo RDS3225 only (2-3 A stall) - never from the DLC32 5 V pin", "own wire pair up the drag chain"],
    ["3.3 V", "ESP32 3V3 pin", "opto-board output side (VCC out = 3.3 V), MCP23017", "< 200 mA total"],
    ["PE (earth)", "cabinet stud", "plate, both PSU FG, motor cable shields (cabinet end only), sealer belt frame (the FR-900 earths through its own plug)", "green/yellow 1.5 mm2 star to the stud"],
]

ESTOP = [
    ["What", "How it is wired", "Effect when pressed"],
    ["E-stop mushroom, 22 mm, 2 NC, latching, on the cabinet door (a second one at the load spot later, in series)",
     "NC1: 24 V-L -> E-stop NC1 -> K2 coil AND K3 coil (parallel). NC2: 24 V-L -> E-stop NC2 -> opto board 2, channel 'E-STOP OK'",
     "K2 and K3 drop -> all 8 drivers lose 24 V power at once, motors free, belts coast to a stop within a bag length; ESP32-A sees the input go low and holds the state machine; the PC logs it. Software is not in the safety path."],
    ["Release", "twist the mushroom", "K2/K3 pick up again; ESP32-A stays paused until the operator presses START; drivers re-enable; gantry re-homes ($H) before the next move"],
    ["Sealer", "not wired to the cabinet at all - the FR-900 plugs straight into a wall socket and has its own switch and its own 0-300 C controller", "unaffected by the E-stop, as before (a hot sealer stopping mid-seal is not a hazard). Relay K1 was dropped 2026-08-18: switching a 700 W band heater off nightly only bought a 5-10 min warm-up and thermal cycling of the PTFE bands. The worker switches it on in the morning"],
]

MOTORS = [
    ["Motor", "Where", "Driver", "ESP32-A pins (STEP / DIR / ENA)", "Note"],
    ["M1 buffer belt 1", "S1", "D1", "STEP 26 / DIR 27 (shared bus) / ENA 32", "the two buffer belts index one at a time -> one STEP/DIR pair, own ENA each; a disabled driver = motor free, fine for a horizontal belt at rest"],
    ["M2 buffer belt 2", "S1", "D2", "STEP 26 / DIR 27 / ENA 33", "same bus"],
    ["(M3)", "-", "D3 spare slot", "STEP 26 / DIR 27 / ENA 25 reserved", "belt 3 dropped 2026-08-18 (two belts, 3 lanes, 3450 long, 78 bags per batch); leave the slot free"],
    ["M4 main belt", "S2", "D4", "STEP 14 / DIR 13", "always enabled; stops on PE3"],
    ["M5 pusher P1", "S2", "H1 BTS7960", "MCP #2 GPB0 / GPB1 (extend / retract)", "24 V rod actuator, 300 mm, belt end -> slope 1; no STEP/DIR: one line high = extend at full speed until its own end switch, the other = retract. Software timeout 5 s"],
    ["M6 pusher P2", "-", "-", "-", "DROPPED 2026-08-18 (review): no room for a reject pusher on the pan axis; a FAIL is sealed and the gantry drops it in the reject cell. H2 and its two MCP lines are free"],
    ["M7 pusher P3", "S3", "H3 BTS7960", "MCP #2 GPB2 / GPB3", "pan -> slope 2, 300 mm, behind the balance, faces the sealer slope, pushes every weighed bag on the side seam"],
    ["M8 pusher P4", "S4", "H4 BTS7960", "MCP #2 GPB4 / GPB5", "sealer pan -> FR-900 belt, 100 mm, faces the ENTRANCE side of the FR-900, body on the table side with an L-bar"],
    ["M9 pusher P5", "S4", "H5 BTS7960", "MCP #2 GPB6 / GPB7", "sealer front side, 100 mm, hangs over the main belt; extends until PE5b sees the mouth on the guide, then the firmware drops both lines (stops mid-stroke) - timeout -> retract, retry twice"],
    ["M10 gantry X", "S6", "D10", "from DLC32 X socket (STEP/DIR/EN)", "closed-loop preferred (CL57T + encoder motor) - if so D10 is that driver, same wiring"],
    ["M11 gantry Y", "S6", "D11", "from DLC32 Y socket", "open loop OK"],
    ["bucket servo", "S6", "-", "DLC32 laser-TTL / PWM pin, FluidNC spindle PWM at 50 Hz, M3 Sxxx / M5", "6 V from the buck; 3 wires up the drag chain"],
]

INPUTS = [
    ["Signal", "Device", "Opto board / channel", "MCP23017 pin", "Meaning"],
    ["PE1", "E3F photo-eye, load spot lane A", "board 1 / IN1", "GPA0", "row full (buffer belt 1)"],
    ["PE2", "E3F, load spot lane D", "board 1 / IN2", "GPA1", "row full"],
    ["PE3", "E3F at the main-belt end stop", "board 1 / IN3", "GPA2", "bag at scan position -> stop M4"],
    ["PE4", "E3F over the balance pan", "board 1 / IN4", "GPA3", "bag on pan -> start settle timer"],
    ["PE5", "E3F over the sealer pan", "board 1 / IN5", "GPA4", "bag landed on the sealer pan"],
    ["PE5b", "E3F at the printed guide", "board 1 / IN6", "GPA5", "mouth edge against the printed guide"],
    ["PE6", "E3F at the FR-900 infeed", "board 1 / IN7", "GPA6", "sealer infeed clear"],
    ["PE7", "E3F at the FR-900 nose", "board 1 / IN8", "GPA7", "bag exited the sealer"],
    ["PE8", "E3F looking into the bucket", "board 2 / IN1", "GPB0", "bag in bucket -> POST /station/seal"],
    ["START", "22 mm green button, dry contact to 0 V", "board 2 / IN2", "GPB1", "operator start / resume"],
    ["E-STOP OK", "E-stop NC2", "board 2 / IN3", "GPB2", "high = safe, low = pressed or wire cut"],
    ["DOOR (optional)", "reed contact on the 60 cm door, NC", "board 2 / IN4", "GPB3", "low = door open -> belts + gantry pause, START resumes (added 2026-08-18, the room has a door)"],
    ["P1..P5 ends", "none needed", "-", "-", "the rod actuators stop on their own built-in end switches (2-wire type); the PE eyes confirm the bag moved, a 5 s software timeout catches a stuck rod"],
    ["(2nd MCP)", "4 pushers x 2 (extend / retract) out", "-", "MCP #2 GPB0..GPB7", "the eight pusher lines live on the second MCP23017 (8.15 orders 2 + spare; on/off only, I2C is fine). An MCP23017 has GPA0-7 and GPB0-7 - 'GPB8..15' never existed. Never drive both lines of one H-bridge high - the firmware interlocks them"],
    ["QR", "NT-90 scanner", "direct UART", "ESP32 RX 16 / TX 17 (Serial2, 9600 8N1)", "or NT-90 on PC USB - either; pick one before flashing"],
]

OUTPUTS = [
    ["Output", "Driven by", "Load", "Note"],
    ["tower green", "relay board ch 1", "tower light green wire", "running"],
    ["tower amber", "relay board ch 2", "tower light amber", "needs a person (reject full, bin full, PE8 miss)"],
    ["tower red + buzzer", "relay board ch 3", "red + buzzer wires bridged", "fault / E-stop"],
    ["(ch 4)", "-", "spare", "was K1, the sealer mains relay - dropped 2026-08-18, the sealer is a wall plug"],
    ["START LED", "24 V-L via the START button's own LED terminals", "22 mm LED", "lit = may press"],
]

CABINET = [
    ["Row (top -> bottom)", "What is on it", "Width used", "Height"],
    ["A - 230 V", "main switch, C10 breaker, X1 terminals (L N PE in, PSU feeds) - no sealer branch, no K1", "~180 mm of rail", "60 mm"],
    ["duct 30 x 40", "", "", "30 mm"],
    ["B - power", "PSU1 and PSU2 side by side (215 x 115 each, flat), K2, K3, both bucks", "430 + 100 mm", "115 mm"],
    ["duct", "", "", "30 mm"],
    ["C - drivers 1", "D1 D2 D3 D4 (76 mm each) + ESP32-A on a DIN adapter + MCP23017", "304 + 120 mm", "118 mm"],
    ["duct", "", "", "30 mm"],
    ["D - drivers 2", "H1..H5 BTS7960 (pushers) + 4-ch relay board", "5 x 50 + 80 mm", "118 mm"],
    ["duct", "", "", "30 mm"],
    ["E - I/O", "opto board 1, opto board 2 (140 mm each), DLC32 (90 mm)", "370 mm", "100 mm"],
    ["duct", "", "", "30 mm"],
    ["F - field terminals", "X2 24 V distribution (20), X3 sensors (9 x 2 + commons), X4 spare; glands along the bottom", "~360 mm of rail", "60 mm"],
    ["total", "fits an 800 x 600 x 250 cabinet (plate ~760 x 560); a 600 x 400 does NOT take 8 drivers + 2 PSUs", "", "721 mm"],
]

CABLES = [
    ["Run", "Cable", "Length", "Terminates"],
    ["230 V in", "3 x 1.5 mm2 H05VV-F with a Schuko plug", "3 m", "X1"],
    ["Motor cables M1..M4", "4 x 0.75 mm2 shielded (LiYCY), one per belt motor", "4 x 4-6 m", "straight into the driver terminals A+ A- B+ B- (no field terminals), shield to PE at the cabinet"],
    ["Pusher cables P1..P5", "2 x 0.75 mm2, one per actuator", "5 x 3-5 m", "to the H-bridge M+ / M- terminals; polarity = direction, no shield needed"],
    ["Motor cables M7, M8", "4 x 0.75 mm2 shielded", "8 + 8 m", "D7, D8; Y motor cable runs in the drag chain"],
    ["Photo-eyes x 9", "3 x 0.5 mm2 (sensor's own 1-2 m lead + extension)", "9 x 3-6 m", "X3: brown +24, blue 0 V, black -> opto IN"],
    ["Servo", "3 x 0.5 mm2", "6 m in the drag chain", "6 V, 0 V, PWM from the DLC32"],
    ["Limit switches gantry", "seller's cables", "-", "DLC32 X/Y endstop headers"],
    ["Balance", "FTDI USB-RS232 DB9", "2 m", "PC USB"],
    ["Network", "Cat6", "as needed", "PC <-> switch; ESP32-A and DLC32 on WiFi (or DLC32 wired if it has a port)"],
    ["Ducting", "40 x 40 slotted duct along the belts and the table edge", "~12 m", "keeps 24 V I/O and motor cables 100 mm apart from the 230 V run"],
]

DIP = [
    ["Setting", "Value", "Why"],
    ["DM542 peak current", "the motor's nameplate current (typ. 2.8 A for a 57 mm NEMA23) - use the table printed on the driver lid", "too low = lost steps under load, too high = hot motor"],
    ["SW4 idle current", "ON = half current at standstill", "belts sit still most of the time; halves motor heat"],
    ["Microsteps", "1600 pulses/rev for the belts; 800 for the gantry", "belts at 40-80 mm/s = a few hundred Hz - trivial for the ESP32; the gantry at 1000 mm/s stays under ~30 kHz for FluidNC"],
    ["Signal wiring", "PUL+ DIR+ ENA+ to 3.3 V, PUL- DIR- ENA- to the ESP32 pins (sink)", "works on DM542T-class drivers; if one ignores pulses, add a 3.3 -> 5 V level shifter (1 EUR)"],
    ["FluidNC", "start from the stock MKS_DLC32 config; set steps/mm from the seller's mm-per-rev, homing X- Y- at the wall corner, soft limits, park position", "half a day on the built frame"],
]

BRINGUP = [
    ["#", "Step", "Pass when"],
    ["1", "Cabinet dead: mount everything, wire 230 V side, PE, both PSUs. Nothing else connected. Power on.", "24.0 +/- 0.2 V on both PSUs; no smell"],
    ["2", "Wire the E-stop chain and K2 / K3. Press the mushroom.", "K2 and K3 click off, driver 24 V rails read 0 V; release -> back to 24 V"],
    ["3", "Logic rail, bucks, ESP32-A, MCP23017, opto boards, relay board. Flash the ESP32 with the station17-derived firmware, join WiFi.", "ping from the PC; the /status page answers"],
    ["4", "Photo-eyes on X3, one by one. Wave a bag in front of each.", "the right bit toggles on the /status page for each PE1..PE8, PE5b, START, E-STOP OK"],
    ["5", "Relay board: click each channel from the PC.", "tower green / amber / red+buzzer light (ch 4 is spare)"],
    ["6", "Drivers: set DIP switches, connect belt motor cables. Pushers: bar OFF the rod, one extend / retract each from the screen.", "belt direction right (else swap one motor coil pair), no stall; each rod runs to its end and stops by itself"],
    ["7", "Belts: calibrate the index distance to 245 mm (CALIBRATE constant), main-belt stop position vs PE3.", "10 indexes = 2450 +/- 5 mm"],
    ["8", "Pushers: fit the four bars, calibrate P1 (belt -> slope 1), P3 (pan -> slope 2), P5 (mouth to the guide, PE5b stop), P4 (onto the FR-900 belt).", "a real flat bag lands on the pan, on the sealer pan, mouth on the band line, on the sealer belt"],
    ["9", "DLC32: FluidNC config, $H homing, jog to the 4 corner cells, the reject cell and park; servo dump angle; limit switches stop the axes.", "gantry parks under the nose within +/-1 mm, repeatably"],
    ["10", "Balance capture (python -m cbdoo.scales capture COM3 --seconds 30). Switch the FR-900 on at its own switch and let it reach the set temperature on its own display.", "10 clean weight lines; the sealer seals a scrap bag closed"],
    ["11", "Dry run 20 bags end to end, then a full 78-bag batch with a stopwatch.", "every bag SORTED in the right cell, the reject cell only holds the intended ones"],
]

RULES = [
    "230 V and 24 V never share a duct or a terminal block. 230 V stays in row A and one duct to the sealer socket.",
    "One 0 V for the whole cabinet (PSU1 -V, PSU2 -V, ESP32 GND, DLC32 GND bonded together at X2) or nothing talks to anything.",
    "Motor cable shields to PE at the cabinet end only. Sensor cables 100 mm away from motor cables; cross at 90 degrees if you must.",
    "Ferrule every stranded wire. Label both ends: M4-A+, PE3-BLK, K2-COIL. The label is what makes a 3-minute fault a 3-minute fault.",
    "Every ESP32 output to a driver is a signal, not power: PUL+ to 3.3 V, PUL- to the pin. Never 24 V on an ESP32 pin.",
    "The E-stop, K2, K3 and the fuses are the only safety. Test the mushroom every morning (it is in the daily list).",
]

NEW_PARTS = [
    ["Part", "Qty", "Why it appeared", "Where"],
    ["1-ch 30 A relay module (Aizesion, the 5.2 link)", "2 total (was 3)", "K2 (belt/pusher driver power) + K3 (gantry driver power) for the hardware E-stop. K1, the sealer mains relay, was dropped 2026-08-18 - the FR-900 stays on its own wall socket", "same listing, qty 2, 'ordinary version 24V'"],
    ["MCP23017 I2C GPIO expander module", "1 (+1 spare)", "the ESP32 has ~19 usable pins; 6 STEP/DIR + 3 ENA + UART + I2C already fills them - PEs, relays and the ten pusher lines go on the expanders", "AliExpress 'MCP23017 module I2C 16 bit'"],
    ["DC-DC buck 24 V -> 5 V 3 A", "1", "ESP32-A supply from the 24 V rail (keep USB free)", "AliExpress 'LM2596 buck 24V to 5V 3A' or a DIN 24/5 converter"],
    ["DC-DC buck 24 V -> 6 V 5 A", "1", "the RDS3225 servo needs 4.8-8.4 V at up to 3 A stall - the DLC32 5 V pin cannot", "AliExpress 'DC-DC buck converter 24V to 6V 5A adjustable'"],
    ["Cabinet 800 x 600 x 250 (instead of 600 x 400 x 200)", "1", "8 drivers + 2 PSUs + I/O boards need ~720 mm of plate height", "EU: 'Schaltschrank 800x600x250'"],
    ["Breakers C10 + C6 (or fuse holders), 2-pole main switch 16 A, ~40 DIN terminals, 2 m DIN rail, 3 m 40x40 duct, ferrule kit", "1 set", "row A and row F", "reichelt.de / local electrical wholesaler"],
]


def footer(c, doc):
    c.saveState()
    c.setFont("Helvetica", 7.5)
    c.setFillColor(MUTED)
    w = doc.pagesize[0]
    c.drawString(15 * mm, 9 * mm, "CBDOO Top Room - electrical guide rev1 - 2026-08-17 - companion to TOPROOM_CONTROL_AND_SOFTWARE.md and TOPROOM_PRODUCT_LIST.md")
    c.drawRightString(w - 15 * mm, 9 * mm, f"page {doc.page}")
    c.restoreState()


def main():
    doc = SimpleDocTemplate(OUT, pagesize=landscape(A4), leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=12 * mm, bottomMargin=14 * mm,
                            author="Saad Labri")
    W = 267 * mm
    s = [p("Electrical", H1),
         schematic(),
         p("- Everything talks to the PC, nothing talks to each other.<br/>"
           "- ESP32-A: photo-eye -> stop belt -> scan -> ask PC -> push. PC judges weight and picks the bin. DLC32 only runs G-code.<br/>"
           "- E-stop is copper: drops K2 and K3, all eight drivers lose power.", P),
         PageBreak(),
         p("1. Power tree", H2), table(POWER, [40 * mm, 62 * mm, 95 * mm, 70 * mm]),
         p("2. E-stop, and why the sealer is not wired", H2), table(ESTOP, [70 * mm, 95 * mm, 102 * mm]),
         PageBreak(),
         p("3. Motors -> drivers -> pins", H2), table(MOTORS, [30 * mm, 14 * mm, 16 * mm, 72 * mm, 135 * mm]),
         p("Only 7 ESP32 GPIOs are motion (26 27 32 33 25 / 14 13), all output-safe at boot. The five pushers are 24 V rod actuators on BTS7960 H-bridges, driven extend / retract from the second MCP23017 - no STEP/DIR at all. GPIO 12 and 0 are left unused on purpose (strapping pins).", SM),
         p("4. Inputs -> opto boards -> MCP23017", H2), table(INPUTS, [22 * mm, 60 * mm, 40 * mm, 60 * mm, 85 * mm]),
         PageBreak(),
         p("5. Outputs", H2), table(OUTPUTS, [40 * mm, 70 * mm, 60 * mm, 97 * mm]),
         p("6. Cabinet plate, top to bottom", H2), table(CABINET, [40 * mm, 140 * mm, 45 * mm, 42 * mm]),
         PageBreak(),
         p("7. Cables", H2), table(CABLES, [40 * mm, 75 * mm, 30 * mm, 122 * mm]),
         p("8. Driver DIP switches and FluidNC", H2), table(DIP, [40 * mm, 117 * mm, 110 * mm]),
         PageBreak(),
         p("9. Wiring rules", H2),
         p("<br/>".join(f"{i + 1}. {r}" for i, r in enumerate(RULES)), P),
         p("10. Bring-up order, the five pushers disconnected until step 8", H2), table(BRINGUP, [10 * mm, 157 * mm, 100 * mm]),
         PageBreak(),
         p("11. Parts added to the buy list by this guide", H2),
         table(NEW_PARTS, [70 * mm, 22 * mm, 105 * mm, 70 * mm]),
         Spacer(1, 6),
         p("Firmware pin map = sections 3 and 4. FluidNC yaml is written on the built gantry (steps/mm from the seller).", SM)]
    doc.build(s)
    print("wrote", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
