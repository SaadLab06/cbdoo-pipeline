"""CBDOO Top Room — initial buying guide PDF (general idea + links for Lukas).

Writes ../pdf/CBDOO_TopRoom_Guide_rev1.pdf
Run:  python scripts/toproom_guide_pdf.py
Source of truth stays docs/TOPROOM_PRODUCT_LIST.md — this only renders the
chosen links + the short "why" so Lukas can order from one page.
"""
import os
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
PNG = os.path.join(HERE, "..", "png")
OUT = os.path.join(HERE, "..", "pdf", "CBDOO_TopRoom_Guide_rev1.pdf")

INK = colors.HexColor("#1f2933")
MUTED = colors.HexColor("#616e7c")
LINE = colors.HexColor("#cbd2d9")
HEAD = colors.HexColor("#e4e7eb")
OK = colors.HexColor("#0b6b3a")

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=20, leading=24, alignment=TA_LEFT, textColor=INK, spaceAfter=4)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, leading=16, textColor=INK, spaceBefore=10, spaceAfter=4)
P = ParagraphStyle("p", parent=ss["BodyText"], fontSize=9.2, leading=12.5, textColor=INK)
SM = ParagraphStyle("sm", parent=P, fontSize=8, leading=10.5, textColor=MUTED)
CELL = ParagraphStyle("cell", parent=P, fontSize=8, leading=10.2)
CELLB = ParagraphStyle("cellb", parent=CELL, fontName="Helvetica-Bold")


def p(t, st=P):
    return Paragraph(t, st)


def link(url, label):
    return f'<a href="{url}" color="#0b57d0"><u>{label}</u></a>'


def table(rows, widths, header=True):
    data = [[p(c, CELLB if (header and i == 0) else CELL) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), HEAD))
    t.setStyle(TableStyle(st))
    return t


# ---------------------------------------------------------------- data
A = "https://www.alibaba.com/product-detail/"
BELT_A = A + "Custom-Size-Food-Grade-PVC-Adjustable_1601885523234.html"
BELT_B = A + "LANGLE-Automated-Conveyor-Non-standard-Production_1601060547314.html"
YIDI = A + "YIDI-New-High-Speed-400MM-STM100_1601210932135.html"
MF45 = A + "MF45-Synchronous-Belt-Linear-Module-Silent_1601882986478.html"
ACT = A + "Industrial-12V-24V-High-Linear-Actuator_1600581768239.html"   # CHOSEN 2026-08-18: 24 V rod actuator, 300 mm, all five pushers
XY2C = A + "1100g-0-01g-XY-2C-Precision_1601118363628.html"
FTDI = A + "Mindpure-Industrial-USB-to-RS232-DB9_1600750477698.html"
MAX6675 = A + "OKY3076-MAX6675-Temperature-Measurement-Module-K_1601763674316.html"
RELAY30 = A + "Aizesion-1-Channel-30A-Relay-Module_1601060601098.html"
G_A = A + "JUFENGJK-Xyz-3-Axis-Gantry-Robot_1601639678915.html"
G_B = A + "RYK50M-China-Made-Customized-Length-High_1601695802552.html"
G_C = A + "FUYU-XYZ-Stage-3-Axis-Motorized_1600469175290.html"
DLC32 = A + "Makerbase-MKS-DLC32-V2-1-Laser_1601876310085.html"
SERVO = A + "RDS3225-Robot-specific-Servo-with-180_1600867399238.html"
CHAIN = A + "Bridge-Type-Plastic-Cable-Drag-Chain_1600823319768.html"
DM542 = A + "Wholesale-Price-Original-Microstep-DM860H-DM860_1600281006562.html"
ESP32 = A + "Type-C-Micro-38Pins-ESP32-ESP_1601305074524.html"
PE = A + "Successpower-E3F-DS30C4-Proximity-Switch-Photoelectric_1601772416538.html"
OPTO = A + "1-8V-3-3V-5V-12V_1600463016284.html"
RELAY4 = A + "Factory-wholesale-5V-12V-24V-Relay_1600313532705.html"
TOWER = A + "Warning-Tower-Light-1-2-3_1601112388751.html"

FLOW = [
    ["Step", "What happens", "Machine", "Link status"],
    ["1 Load spot", "Worker lays filled, open bags flat on the buffer belt, 3 lanes, mouth toward the far wall", "tote stand (DIY)", "nothing to buy"],
    ["2 Buffer belts", "Belt indexes one row (245 mm) at a time; 1 belt = 39 bags, 2 belts = 78 per batch", "600 x 3450 belt, stepper", "found (A / B)"],
    ["3 Nose transfer", "Small end pulley (25-30 mm) lets a flat bag cross a 25 mm gap onto the main belt", "spec inside the belt order", "in the belt order"],
    ["4 Main belt + QR", "300 x 3200 belt carries one row across the room; NT-90 reads the label; belt stops on PE3", "300 x 3200 belt (same seller), NT-90 owned", "found"],
    ["5 P1 push", "300 mm rod actuator + alu bar pushes the bag off the belt end onto slope 1; it slides down to the balance", "24 V rod actuator 300 mm (Industrial High Linear Actuator)", "chosen"],
    ["6 Auto-check", "Balance reads to 0.01 g over RS232; PC compares with the order", "XY-2C 0.01 g WITH RS232", "found"],
    ["7 P3 P5 P4", "P3 (300) pushes every weighed bag onto slope 2 -> sealer pan; P5 (100) squares the mouth on the guide (stops on PE5b); P4 (100) feeds it onto the FR-900 belt. A FAIL is not separated here - the gantry drops it in the reject cell (P2 dropped 2026-08-18)", "3 more of the same 24 V rod actuator series: 300, 100, 100", "chosen"],
    ["8 Sealer", "FR-900 horizontal, bag flat; stays plugged into the wall and holds its own temperature - nothing to wire into it", "FR-900 owned, nothing to buy", "owned"],
    ["9 Bucket on gantry", "Sealed bag drops off the nose into a small box on the X-Y carriage", "Eurobox 300 x 200 x 120", "to pick"],
    ["10 Gantry", "X 3600 / Y 1500 belt gantry drives to the right cell, servo tips the box", "custom belt gantry + DLC32 + servo", "3 sellers, email ready"],
    ["11 Cells", "110 lift-out trays (60 mm walls, 165 x 250 pitch, in a low locating grid) on a flat 3.6 x 1.25 m table, one per order + 1 reject cell", "HDF/PP trays + alu table", "Lukas local"],
]

BUY = [
    # (block, item, qty, pick / tell the seller, link html)
    ("1 Belts", "Buffer belt 600 x 3450 + main belt 300 x 3200 (one order, one seller)", "1 + 1 now, 1 more buffer later",
     "made to order. Ask: end pulley 25-30 mm at the discharge end (the one spec that kills the design), NEMA23 stepper + driver included, belt top 900 mm, food-grade white PVC, 230 V, drawing before production, price DAP Germany + crate size + lead time",
     link(BELT_A, "Candidate A - Custom Food-Grade PVC conveyor") + "<br/>" + link(BELT_B, "Candidate B - LANGLE non-standard conveyor")),
    ("2 Pushers", "24 V rod-type linear actuators P1 P3 P4 P5", "6 = 3 x 300 mm + 3 x 100 mm (one spare each)",
     "pick 24 V, the FASTEST speed option, built-in end switches (2-wire); ask retracted / extended length for both strokes; rear clevis + rod-end hole included; DAP Germany",
     link(ACT, "Industrial 12/24 V High Linear Actuator - 24 V, 300 mm, fastest speed (CHOSEN)") + "<br/>" + link(YIDI, "YIDI belt module (old choice, dropped)")),
    ("3 Balance", "XINGYUN XY-2C precision balance 1100 g / 0.01 g", "1",
     "MUST be ordered WITH the RS232 interface (optional on the listing). Ask for continuous-output mode, the protocol / command sheet (baud, frame), and a DB9 cable",
     link(XY2C, "XY-2C 0.01 g (Himmel Changzhou)")),
    ("3 Balance", "USB to RS232 DB9 cable, FTDI chip", "1",
     "buy locally (any electronics shop / amazon.de 'USB RS232 FTDI'); the link is only the example. Not Prolific",
     link(FTDI, "example: Mindpure USB-RS232 DB9")),
    ("8 Electrics", "1-channel 30 A relay module, optocoupler", "2 (was 3)",
     "pick 'ordinary version 24V'. K2 + K3 only, the E-stop power cut. The third one was K1, "
     "the sealer mains relay - dropped 2026-08-18 with the thermocouple: the FR-900 regulates "
     "itself and runs non-stop, so it stays on its own wall socket and nothing wires into it",
     link(RELAY30, "Aizesion 30 A relay x2")),
    ("6 Gantry", "XY belt gantry X 3600 / Y 1500, assembled", "1",
     "send the Part A email (page 5) to all three; take the best DAP-Germany quote. Belt drive, NEMA23, limit switches, ships assembled; ask if the X body comes in one 3.9 m piece or two",
     link(G_A, "A - JUFENGJK WDT5050A (ask first)") + "<br/>" + link(G_B, "B - RYK50M (Dongguan Jiayi)") + "<br/>" + link(G_C, "C - FUYU (say: belt, XY only, ONE unit)")),
    ("6 Gantry", "MKS DLC32 V2.1 motion controller", "1",
     "preferred: AliExpress seller 'Makerbase Official Store' (~25-30 EUR, genuine). The link is the cheap fallback - if used, order 2",
     link(DLC32, "fallback: MKS DLC32 V2.1 (Yiqi)")),
    ("6 Gantry", "RDS3225 digital servo, metal gear", "1", "pick 180 degrees; tips the bucket", link(SERVO, "DSSERVO RDS3225")),
    ("6 Gantry", "Drag chain 15 x 30 (or 15 x 20)", "4 m + end brackets", "skip if the gantry seller includes one", link(CHAIN, "Zhongde nylon drag chain")),
    ("6 Gantry", "Bucket = Eurobox 300 x 200 x 120, PP, no lid", "1", "amazon.de 'Eurobox 30x20x12' or any open box that size; drill 2 pivot holes", "to pick"),
    ("6 Gantry", "Cell trays x 110 in a low locating grid, 22 x 5 (165 x 250 pitch, 60 mm walls, 3 mm HDF/PP, lift-out) + alu 40x80 table 3630 x 1250, top 500", "110 + frame", "Lukas sources locally: laser/CNC shop cuts trays + grid strips (DXF on request), Motedis 'Aluprofil 40x80 Nut 8'. NOT the LF 221 bins - 191 x 128 inside, too small for a 225 mm bag. NOT a glued lattice - trays must lift out (2026-08-28)", "local"),
    ("8 Electrics", "DM542 stepper drivers", "2 (+1 spare)", "pick the DM542 option in the listing (it bundles DM860/DM556 too). Gantry X and Y only - the belts come with the seller's drivers, the pushers need none", link(DM542, "Jkongmotor DM542")),
    ("8 Electrics", "ESP32 WROOM-32 dev board, 38 pin", "2", "pick 'ESP32 38P CP2102 TYPE C'", link(ESP32, "Shengtaixin ESP32 38-pin")),
    ("8 Electrics", "E3F-DS30C4 photo-eyes, M18, 30 cm, DC 6-36 V", "15", "pick NPN NO. NOT the 5 V variant", link(PE, "Successpower E3F-DS30C4 (Aotoro)")),
    ("8 Electrics", "8-channel optocoupler input board, DIN rail", "2", "options: Input 24V, Output 3.3V, the -N (NPN) variant", link(OPTO, "Hualian HL-OI-VT-8")),
    ("8 Electrics", "4-channel relay module, optocoupler", "1", "pick 4-way, 24V", link(RELAY4, "Southern Electronics relay module")),
    ("8 Electrics", "LED tower light + buzzer", "1", "pick 3 layer, DC 24V, with buzzer; mount above the door on the inside, visible from the corridor when it opens", link(TOWER, "Warning tower light 1/2/3 layer")),
    ("8 Electrics", "Mean Well LRS-350-24 PSU", "2", "EU only, genuine (reichelt.de / voelkner.de / amazon.de). Clones = mystery faults", "EU"),
    ("8 Electrics", "E-stop 22 mm, 2 NC, latching", "1", "EU: conrad.de / reichelt.de 'Not-Aus Schalter 22mm 2 Oeffner'", "EU"),
    ("8 Electrics", "Steel cabinet 600 x 400 x 200 + DIN rail + terminals", "1", "EU: reichelt.de / conrad.de 'Schaltschrank 600x400x200'; heavy, do not ship from CN", "EU"),
    ("8 Electrics", "START button 22 mm green, 24 V LED, momentary 1 NO; 8-port switch; 24 V wire, motor + sensor cable", "1 / 1 / rolls", "any EU shop / local electrical wholesaler", "local"),
]

DROPPED = [
    ["Item", "Why not"],
    ["FR-900 spare bands / belt", "sealer is owned; wear item for months from now - ask the FR-900 seller when the bands glaze"],
    ["Kern PFB 600-2 balance", "replaced by the XY-2C 0.01 g (same family as the filling station); Kern stays the fallback if the RS232 version cannot be had"],
    ["200 g F1 calibration weight", "dropped; keep any known 100-200 g object for the 10 s morning check"],
    ["Magnetic door switch", "back on the list 2026-08-18 - the room has a 60 cm door: reed contact on a spare input, door open = line pauses (~5 EUR)"],
    ["Pneumatics (block 7)", "all pushers electric"],
    ["3D-printed bucket", "an off-the-shelf 300 x 200 x 120 box does it"],
]

EMAIL = """Subject: Quote request - 2-axis XY belt gantry, X 3600 / Y 1500 cantilevered<br/><br/>
Hello,<br/><br/>
My name is Saad Labri; I am building an automated packing line for CBDOO in Germany. We need one 2-axis
cartesian XY gantry, belt drive on both axes, for a light pick-and-drop task in a packaging room (indoor,
dry, 20 C, ~10 hours/day).<br/><br/>
- <b>X axis:</b> 3600 mm stroke, 80-series (or larger) aluminium profile, mounted horizontally on two end
brackets that bolt to floor legs we build (80x80 profile, rail underside 1550 mm above the floor). Please also
quote your own floor stand as an option. Tell us whether the X body ships in one piece (3.9 m crate) or in two joined sections - we have to
carry it up a staircase and assemble it in the room.<br/>
- <b>Y axis:</b> 1500 mm stroke, cantilevered from the X carriage (Y body length must not exceed 1700 mm),
motor at the X-carriage end. Nothing may hang below the Y body except our own bracket at the Y carriage.<br/>
- <b>Payload:</b> 3 kg on our own bracket 700 mm below and 270 mm in front of the Y carriage (moment ~8 N.m
static, ~12 N.m at 2 m/s2), plus 1 kg on the carriage. Please confirm the allowable static and dynamic moment
of the Y carriage >= 30 N.m.<br/>
- <b>Speed / accel:</b> X 1000 mm/s, Y 800 mm/s, 2 m/s2. Repeatability +/-0.2 mm is enough.<br/>
- <b>Motors:</b> NEMA23 steppers; closed-loop (encoder) on X, open-loop OK on Y. Please state mm of travel
per motor revolution for each axis, and the belt type.<br/>
- <b>Included:</b> limit switches at both ends of both axes (NPN or mechanical), cable chain for the Y motor
and our 6-wire signal cable, all mounting hardware, delivered assembled and tested.<br/>
- <b>Controller:</b> quote (a) without controller (we run our own step/dir drivers), and (b) with your
2-axis stepper controller/drivers, 24-48 V.<br/>
- <b>Delivery:</b> DAP Germany, please state lead time and warranty. Please send a STEP or DXF of the
assembly with the quote so we can check it against our room drawing.<br/><br/>
Thank you and best regards,<br/>Saad Labri - Automation project engineer, for CBDOO (Germany) - saadlabri123@gmail.com"""


def img(name, width_mm, max_h_mm=150):
    path = os.path.join(PNG, name)
    im = Image(path)
    ratio = im.imageHeight / float(im.imageWidth)
    w = width_mm * mm
    h = w * ratio
    if h > max_h_mm * mm:  # tall sketch: fit to height instead
        h = max_h_mm * mm
        w = h / ratio
    im.drawWidth, im.drawHeight = w, h
    im.hAlign = "CENTER"
    return im


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(15 * mm, 10 * mm, "CBDOO Top Room - buying guide rev1 - 2026-08-17 - source: docs/TOPROOM_PRODUCT_LIST.md")
    canvas.drawRightString(195 * mm, 10 * mm, f"page {doc.page}")
    canvas.restoreState()


def main():
    doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=14 * mm, bottomMargin=16 * mm,
                            title="CBDOO Top Room - buying guide rev1", author="Saad Labri")
    W = 180 * mm
    s = []

    # --- page 1: idea
    s += [p("CBDOO Top Room - buying guide (initial)", H1),
          p("rev1 - 2026-08-17 - for Lukas. What the line does, what to buy, which link, what to tell the seller.", SM),
          Spacer(1, 6),
          p("The idea in one paragraph", H2),
          p("A worker lays filled, open bags <b>flat</b> on a buffer belt at the load spot. The belts index the bags one row at a "
            "time across the room. A QR scanner reads each label, a pusher slides the bag onto a 0.01 g balance, the PC checks "
            "the weight against the order, and a second pusher sends the bag down a printed slope to "
            "the FR-900 sealer. The sealed bag falls into a small bucket riding on an X-Y gantry that drives to the right one of "
            "110 cells (a failed weight goes to the reject cell) and tips. One person loads; the room sorts. Bags lie flat everywhere, mouth toward the far wall."),
          Spacer(1, 4),
          p("Who does what: Saad found and vetted the links below - <b>Lukas contacts the sellers and orders.</b> A link is a "
            "candidate seller, not a shopping cart: the 'tell the seller' column is what to check in the chat before paying, "
            "because those points are in no listing and getting one wrong is what breaks the build. Only two things are "
            "custom-built (belts, gantry) - send those enquiries first, they have the lead time. Everything else is an "
            "afternoon of catalogue clicks. Prices ex VAT, ex shipping.", P),
          Spacer(1, 6),
          p("The room (bags flat, mouth toward the far wall)", H2),
          img("Room_4x8_Layout.png", 180, 200),
          PageBreak()]

    # --- page 2: flow
    s += [p("How a bag travels - load spot to bin", H2),
          table(FLOW, [24 * mm, 78 * mm, 46 * mm, 32 * mm]),
          Spacer(1, 6),
          p("Pushers: four 24 V rod actuators, one job each. <b>P1</b> (300) at the end of the main belt pushes the bag onto slope 1 -> balance. "
            "<b>P3</b> (300) behind the balance pushes every weighed bag onto slope 2 -> sealer pan. <b>P5</b> (100) squares the mouth on the printed guide, "
            "<b>P4</b> (100) feeds the bag onto the FR-900 belt. No reject pusher: a FAIL is sealed and the gantry drops it in the reject cell.", P),
          PageBreak()]

    # --- pages 3-5: buy list
    s += [p("Buy list - chosen links, what to pick, what to tell the seller", H2),
          p("Blocks 4 (sheet metal) and the cell table are local. Block 7 (pneumatics) is deleted. Owned already: FR-900 sealer, "
            "NT-90 scanner, PC, tablets.", SM), Spacer(1, 4)]
    rows = [["Block", "Item", "Qty", "Pick / tell the seller", "Link"]]
    for b, item, qty, tell, lk in BUY:
        rows.append([b, item, qty, tell, lk])
    s += [table(rows, [17 * mm, 40 * mm, 18 * mm, 62 * mm, 43 * mm]), PageBreak()]

    # --- confirm lists
    s += [p("Before paying - the seller conversations", H2),
          p("<b>Belts (one seller, both belts):</b> 1) end pulley diameter at the discharge end in mm, must be 25-30 (else ask for "
            "a knife-edge / nose-bar transfer); 2) NEMA23 stepper + driver included, not an AC gear motor; 3) belt top 900 mm on "
            "adjustable legs, 230 V 50 Hz, food-grade white PVC, 40 mm side rails on Belt A only - Belt B (main) with NONE; 4) price DAP Germany + crate dimensions + lead "
            "time; 5) a drawing before production, and the price for 1 more 600 x 3450 belt later.", P), Spacer(1, 4),
          p("<b>Pushers (24 V rod actuators):</b> 1) six in one order, 3 x 300 mm + 3 x 100 mm stroke; 2) the FASTEST speed option, "
            "force is irrelevant (a bag is 30 g); 3) built-in end switches, 2-wire; 4) retracted and extended length for both strokes; "
            "5) rear clevis and rod-end hole included; 6) price DAP Germany, lead time (ask for air if sea is 40+ days).", P), Spacer(1, 4),
          p("<b>Balance:</b> ordered WITH RS232; continuous output mode; protocol sheet (baud rate, frame format); DB9 cable. "
            "Without RS232 the PC cannot read the weight and there is no auto-check.", P), Spacer(1, 4),
          p("<b>Gantry:</b> the email below, to all three sellers. Compare: DAP price, X body in one or two pieces, drivers "
            "included or not, mm per motor revolution, lead time.", P),
          Spacer(1, 8),
          p("Gantry supplier email (Part A) - send as written, attach png/Room_4x8_Layout.png (Y 1500, reach fix applied 2026-08-18)", H2),
          Table([[p(EMAIL, CELL)]], colWidths=[W], style=TableStyle([
              ("BOX", (0, 0), (-1, -1), 0.5, LINE), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f5f7fa")),
              ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
              ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)])),
          PageBreak()]

    # --- dropped + open
    s += [p("Not buying (decided 2026-08-17)", H2), table(DROPPED, [50 * mm, 130 * mm]), Spacer(1, 8),
          p("Still open", H2),
          p("- Bucket box (Eurobox 300 x 200 x 120) - one link or a local buy.<br/>"
            "- Cabinet trio in the EU: Mean Well LRS-350-24 x2, E-stop 22 mm 2NC, steel cabinet 600 x 400 x 200.<br/>"
            "- Optional: MKS DLC32 V2.1 from the AliExpress 'Makerbase Official Store' instead of the fallback link.<br/>"
            "- Cell trays + table: Lukas local. Sheet-metal parts (sealer pan): local shop; the two slopes and the left/right sealer guides are printed in-house. Take the room "
            "sketch and one real bag.<br/>"
            "- Room measured 2026-08-18: 4.2 x 8 m -> 3450 belts. Still to measure: the staircase + 60 cm door for the ~3.7 m belt and ~3.9 m gantry crates, real batch size downstairs, one "
            "afternoon with the FR-900: find the slope angle a flat bag actually slides at, then a flat bag into the printed guide.", P),
          Spacer(1, 8),
          p("Rough money: gantry 1,000-1,900 - belts 830-1,180 (2 now) - pushers 160-350 - balance ~90 - all electrics and small "
            "parts ~250-400 - cell trays + table + profile ~450-600. Details and every spec: docs/TOPROOM_PRODUCT_LIST.md; wiring and "
            "software: docs/TOPROOM_CONTROL_AND_SOFTWARE.md.", SM)]

    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    print("wrote", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
