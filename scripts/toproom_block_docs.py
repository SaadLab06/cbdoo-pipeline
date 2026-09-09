"""CBDOO Top Room - three short block documents for Lukas, from the handbook data:

  TR-1  Belts            buffer belts + main belt + load spot + QR + PE3 + pusher P1   (S1, S2)
  TR-2  Check + sealing  pushers P3..P5, slope 1, balance, slope 2, sealer pan, printed L/R guides, FR-900 add-ons  (2.4, S3, S4, S5)
  TR-3  Gantry           gantry, controller, servo, bucket, cell table, legs, chain  (S6)

Each one: how the parts connect (bullets), the room drawing, the buy list as bullets
(item / spec / what it is for / link), what to confirm with the seller, the seller text.
No header, no footer, no page numbers (Saad, 2026-08-17).

Writes ../pdf/CBDOO_TR_1_Belts_rev1.pdf, CBDOO_TR_2_Check_Sealing_rev1.pdf, CBDOO_TR_3_Gantry_rev1.pdf
Run:  python scripts/toproom_block_docs.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import toproom_electrical_pdf as E   # noqa: E402
import toproom_guide_pdf as G        # noqa: E402
import toproom_handbook_pdf as HB    # noqa: E402
from reportlab.lib import colors     # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm   # noqa: E402
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle  # noqa: E402
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String  # noqa: E402
import math  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(HERE, "..", "pdf")
img = HB.img

H1 = ParagraphStyle("t", parent=E.H1, fontSize=15, leading=18, spaceAfter=4)
H2 = ParagraphStyle("h", parent=E.H2, fontSize=11, leading=13, spaceBefore=8, spaceAfter=3)
B = ParagraphStyle("b", parent=E.P, fontSize=8.8, leading=11.6, leftIndent=9, bulletIndent=0, spaceAfter=1.5)
BI = ParagraphStyle("bi", parent=B, leftIndent=9, spaceAfter=4)   # buy items: a little air between them
BOX = ParagraphStyle("box", parent=E.CELL, fontSize=8, leading=10.5)


def p(t, st=B):
    return Paragraph(t, st)


def bul(items, st=B):
    return [Paragraph(f"<bullet>&bull;</bullet>{t}", st) for t in items]


def boxed(text):
    return Table([[Paragraph(text, BOX)]], colWidths=[180 * mm], style=TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, E.LINE), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f5f7fa")),
        ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))


def buy_table(section, keep=None, drop=()):
    """3 columns: name | conditions + spec | link (or 'no link, local')"""
    rows = [["Part", "Conditions and specification", "Link"]]
    for item, qty, spec, where, eur in HB.S[section]:
        num = item.split()[0]
        if keep is not None and num not in keep:
            continue
        if num in drop:
            continue
        if "<a " not in where and any(k in where.lower() for k in ("diy", "local", "shop")):
            where = "no link, get locally: " + where
        rows.append([f"<b>{item}</b><br/>qty {qty}", spec, where])
    return E.table(rows, [38 * mm, 88 * mm, 54 * mm])


# ---------------------------------------------------------------- connection diagrams
# Wiring-style block diagram (like the block-2 sheet): white boxes, black title + grey subtitle,
# orthogonal lines. Solid = power / motor cable, dashed = data (USB, RS232, WiFi, signal).
# BOX: name -> (x, y, w, h, title, subtitle)
# ARR: (from, from_side, from_offset, to, to_side, to_offset, style, label, mid)
#   side = "l" "r" "t" "b"; offset 0..1 along that side; style "p" power / "d" data;
#   mid = the elbow coordinate (x for l/r->l/r routes, y for t/b->t/b routes), None = halfway.
# Verified by asserts: boxes inside the page, no box overlap, text fits, no line through a
# foreign box, no two lines crossing (collinear bus overlap is allowed).
GREY = colors.HexColor("#555555")


def _pt(b, side, off):
    x, y, w, h = b[:4]
    return {"l": (x, y + h * off), "r": (x + w, y + h * off),
            "t": (x + w * off, y + h), "b": (x + w * off, y)}[side]


def _route(p1, s1, p2, s2, mid):
    (x1, y1), (x2, y2) = p1, p2
    if s1 in "lr" and s2 in "lr":
        mx = (x1 + x2) / 2 if mid is None else mid
        return [(x1, y1), (mx, y1), (mx, y2), (x2, y2)]
    if s1 in "tb" and s2 in "tb":
        my = (y1 + y2) / 2 if mid is None else mid
        return [(x1, y1), (x1, my), (x2, my), (x2, y2)]
    if s1 in "lr":                      # leave horizontally, arrive vertically
        return [(x1, y1), (x2, y1), (x2, y2)]
    return [(x1, y1), (x1, y2), (x2, y2)]   # leave vertically, arrive horizontally


def _segs(pts):
    return [(pts[i], pts[i + 1]) for i in range(len(pts) - 1) if pts[i] != pts[i + 1]]


def _seg_hits_box(seg, b, tol=0.5):
    (x1, y1), (x2, y2) = seg
    bx, by, bw, bh = b[:4]
    lo_x, hi_x = min(x1, x2), max(x1, x2)
    lo_y, hi_y = min(y1, y2), max(y1, y2)
    return lo_x < bx + bw - tol and hi_x > bx + tol and lo_y < by + bh - tol and hi_y > by + tol


def _cross(a, b):
    """two axis-aligned segments crossing in their interiors (touching ends allowed)"""
    (ax1, ay1), (ax2, ay2) = a
    (bx1, by1), (bx2, by2) = b
    ah, bh = ay1 == ay2, by1 == by2
    if ah == bh:
        return False
    if not ah:
        a, b = b, a
        (ax1, ay1), (ax2, ay2) = a
        (bx1, by1), (bx2, by2) = b
    y, x = ay1, bx1
    return min(ax1, ax2) < x < max(ax1, ax2) and min(by1, by2) < y < max(by1, by2)


def diagram(boxes, arrows, W, H, labels=()):
    d = Drawing(W, H)
    names = list(boxes)
    for n in names:
        x, y, w, h, title, subt = boxes[n]
        assert 0 <= x and x + w <= W and 0 <= y and y + h <= H, n
        assert len(title) * 3.9 <= w - 8, (n, title)
        assert len(subt) * 3.2 <= w - 8, (n, subt)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = boxes[names[i]][:4], boxes[names[j]][:4]
            assert (a[0] + a[2] <= b[0] + 0.01 or b[0] + b[2] <= a[0] + 0.01 or a[1] + a[3] <= b[1] + 0.01 or b[1] + b[3] <= a[1] + 0.01), (names[i], names[j])
    all_segs = []
    for k, (f, fs, fo, t, ts, to, style, label, mid) in enumerate(arrows):
        assert f in boxes and t in boxes, (f, t)
        pts = _route(_pt(boxes[f], fs, fo), fs, _pt(boxes[t], ts, to), ts, mid)
        segs = _segs(pts)
        for seg in segs:
            for n in names:
                if n not in (f, t):
                    assert not _seg_hits_box(seg, boxes[n]), ("line through box", f, t, n, seg)
            for k2, seg2 in all_segs:
                assert not _cross(seg, seg2), ("lines cross", f, t, seg, arrows[k2][0], arrows[k2][3], seg2)
        all_segs += [(k, sg) for sg in segs]
        col = E.INK
        dash = None if style == "p" else [3, 2]
        for (xa, ya), (xb, yb) in segs:
            d.add(Line(xa, ya, xb, yb, strokeColor=col, strokeWidth=1.0, strokeDashArray=dash))
        (xa, ya), (xb, yb) = segs[-1]
        ang = math.atan2(yb - ya, xb - xa)
        L, Wd = 5.5, 2.6
        bx, by = xb - L * math.cos(ang), yb - L * math.sin(ang)
        d.add(Polygon([xb, yb, bx + Wd * math.sin(ang), by - Wd * math.cos(ang), bx - Wd * math.sin(ang), by + Wd * math.cos(ang)],
                      fillColor=col, strokeColor=col))
        if label:
            # label sits next to the longest segment
            (xa, ya), (xb, yb) = max(segs, key=lambda sg: abs(sg[1][0] - sg[0][0]) + abs(sg[1][1] - sg[0][1]))
            if ya == yb:
                d.add(String((xa + xb) / 2, ya + 2.5, label, fontSize=5.6, fillColor=GREY, textAnchor="middle"))
            else:
                d.add(String(xa + 3, (ya + yb) / 2 - 2, label, fontSize=5.6, fillColor=GREY))
    for n, (x, y, w, h, title, subt) in boxes.items():
        d.add(Rect(x, y, w, h, fillColor=colors.white, strokeColor=E.INK, strokeWidth=0.9))
        d.add(String(x + 5, y + h - 11, title, fontSize=7, fontName="Helvetica-Bold", fillColor=E.INK))
        if subt:
            d.add(String(x + 5, y + h - 20, subt, fontSize=6, fillColor=GREY))
    for (x, y, text) in labels:
        d.add(String(x, y, text, fontSize=8, fontName="Helvetica-Bold", fillColor=E.INK))
    d.add(Line(W - 90, 8, W - 70, 8, strokeColor=E.INK, strokeWidth=1))
    d.add(String(W - 66, 6, "power / motor cable", fontSize=5.8, fillColor=GREY))
    d.add(Line(W - 90, 0, W - 70, 0, strokeColor=E.INK, strokeWidth=1, strokeDashArray=[3, 2]))
    d.add(String(W - 66, -2, "data (USB, RS232, signal, WiFi)", fontSize=5.8, fillColor=GREY))
    return d


# ---- TR-1: belts. Cabinet drivers feed the 4 belt motors; photo-eyes + START + NT-90 into the ESP32-A.
TR1_BOX = {
    "mains": (10, 255, 80, 32, "230 V MAINS", "wall socket"),
    "psu1": (115, 255, 90, 32, "PSU1 24 V", "Mean Well LRS-350"),
    "k2": (220, 255, 90, 32, "K2 RELAY", "E-stop cuts it"),
    "drv": (325, 255, 175, 32, "BELT DRIVERS x3 + H1", "seller-shipped, in cabinet; P1"),
    "b1": (10, 175, 120, 38, "BUFFER BELT 1", "1.1  motor M1, 3 lanes"),
    "b2": (145, 175, 120, 38, "BUFFER BELT 2", "1.1  motor M2, later"),
    "mb": (295, 175, 85, 38, "MAIN BELT", "2.1  motor M4"),
    "p1": (390, 175, 50, 38, "P1 2.4", "24 V rod"),
    "esp": (450, 175, 50, 38, "ESP32-A", "cabinet"),
    "pe": (10, 80, 130, 38, "PE1 PE2 PE3 + START", "1.3 / 2.2 / 1.4, 24 V NPN"),
    "opto": (160, 80, 120, 38, "OPTO BOARD + MCP23017", "24 V in -> 3.3 V, cabinet"),
    "nt90": (300, 80, 90, 38, "NT-90 QR SCANNER", "owned, bracket 2.3"),
    "pc": (400, 80, 100, 38, "PC", "runs the software"),
}
TR1_ARR = [
    ("mains", "r", .5, "psu1", "l", .5, "p", "", None),
    ("psu1", "r", .5, "k2", "l", .5, "p", "", None),
    ("k2", "r", .5, "drv", "l", .5, "p", "24 V", None),
    ("drv", "b", .12, "b1", "t", .5, "p", "", 232),
    ("drv", "b", .30, "b2", "t", .5, "p", "", 232),
    ("drv", "b", .55, "mb", "t", .5, "p", "3 motor cables + P1 2-wire", 232),
    ("drv", "b", .70, "p1", "t", .5, "p", "", 232),
    ("esp", "t", .5, "drv", "b", .86, "d", "STEP DIR", None),
    ("opto", "t", .5, "esp", "b", .3, "d", "I2C", 150),
    ("pe", "r", .5, "opto", "l", .5, "d", "", None),
    ("nt90", "t", .5, "esp", "b", .7, "d", "UART", 130),
    ("pc", "t", .9, "esp", "b", .9, "d", "WiFi", None),
]
TR1_LAB = [(10, 292, "POWER + MOTORS"), (10, 125, "DATA / SENSORS")]

# ---- TR-2: check + sealing. D5..D9 drive the five pushers; balance -> RS232 -> USB -> PC.
# The FR-900 is a bare wall plug: it holds its own temperature and runs all shift, so there is
# no relay to switch it and no thermocouple to watch it (dropped 2026-08-18).
TR2_BOX = {
    "mains": (10, 355, 80, 32, "230 V MAINS", "wall socket"),
    "fr900": (120, 355, 100, 32, "FR-900 SEALER", "owned, always on"),
    "psu1": (10, 285, 100, 32, "PSU1 24 V + K2", "cabinet"),
    "drv": (150, 285, 140, 32, "BTS7960  H1 H3 H4 H5", "one per pusher, cabinet"),
    "p1": (10, 220, 92, 30, "P1 2.4  M5", "belt -> slope 1, 300 mm"),
    "p3": (112, 220, 92, 30, "P3 3.5b  M7", "pan -> slope 2, 300 mm"),
    "p4": (214, 220, 92, 30, "P4 4.5  M8", "sealer entrance, 100"),
    "p5": (316, 220, 92, 30, "P5 4.6  M9", "sealer front, 100"),
    "bal": (10, 130, 110, 38, "BALANCE 3.1 XY-2C", "own 230 V adapter"),
    "ftdi": (150, 130, 100, 38, "RS232 -> USB 3.8", "FTDI cable"),
    "pc": (285, 130, 90, 38, "PC", "runs the software"),
    "esp": (410, 130, 100, 38, "ESP32-A", "cabinet"),
    "pe": (10, 45, 160, 38, "PE4 PE5 PE5b PE6 PE7", "3.7 / 4.4 / 5.3, 24 V NPN"),
    "opto": (210, 45, 165, 38, "OPTO x2 + MCP23017 x2", "PE in, pusher ext/ret out"),
}
TR2_ARR = [
    ("mains", "r", .5, "fr900", "l", .5, "p", "230 V", None),
    ("mains", "b", .5, "psu1", "t", .5, "p", "", None),
    ("psu1", "r", .5, "drv", "l", .5, "p", "24 V", None),
    ("drv", "b", .10, "p1", "t", .5, "p", "", 268),
    ("drv", "b", .35, "p3", "t", .5, "p", "4 x 2-wire 24 V", 268),
    ("drv", "b", .60, "p4", "t", .5, "p", "", 268),
    ("drv", "b", .85, "p5", "t", .5, "p", "", 268),
    ("bal", "r", .5, "ftdi", "l", .5, "d", "RS232", None),
    ("ftdi", "r", .5, "pc", "l", .5, "d", "USB", None),
    ("pc", "r", .5, "esp", "l", .5, "d", "WiFi", None),
    ("esp", "t", .01, "drv", "b", .97, "d", "ext / ret via MCP #2", 268),
    ("pe", "r", .5, "opto", "l", .5, "d", "", None),
    ("opto", "r", .5, "esp", "b", .5, "d", "I2C", None),
]
TR2_LAB = [(10, 392, "POWER + MOTORS"), (10, 178, "DATA / SENSORS")]

# ---- TR-3: gantry. PSU2 -> K3 -> D7 D8 -> gantry motors; DLC32 runs it; servo on the 6 V buck.
TR3_BOX = {
    "in": (10, 190, 115, 42, "FROM TR-2", "bag off the FR-900 nose"),
    "bucket": (155, 190, 145, 42, "BUCKET 6.6", "servo 6.5 tips it, PE8 6.10"),
    "bins": (330, 190, 170, 42, "TRAYS 6.8 x 110", "lift-out, on the table 6.7"),
    "ycar": (155, 120, 145, 42, "Y ARM 1500", "part of the gantry 6.1"),
    "xrail": (330, 120, 170, 42, "X RAIL 3600", "legs 6.9, limits 6.4, chain 6.11"),
    "pc": (10, 40, 115, 42, "PC", "one G-code line per bag"),
    "cab": (155, 40, 145, 42, "CABINET", "DLC32 6.3 + drivers 6.2"),
}
TR3_ARR = [
    ("in", "r", .5, "bucket", "l", .5, "p", "bag drops in", None),
    ("bucket", "r", .5, "bins", "l", .5, "p", "servo tips 110 deg", None),
    ("ycar", "t", .5, "bucket", "b", .5, "p", "yoke 700 down, 270 fwd", None),
    ("xrail", "l", .5, "ycar", "r", .5, "p", "Y rides on X", None),
    ("pc", "r", .5, "cab", "l", .5, "d", "WiFi", None),
    ("cab", "r", .5, "xrail", "b", .3, "d", "STEP DIR, servo PWM, limits back", None),
]
TR3_LAB = [(10, 244, "HOW A SEALED BAG GETS TO ITS BIN")]


def build(fname, story):
    out = os.path.join(PDF, fname)
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm, author="Saad Labri")
    doc.build(story)
    print("wrote", os.path.abspath(out))


ELEC = "Cabinet, PSUs, ESP32, drivers, E-stop: CBDOO_TopRoom_Electrical_rev1.pdf. This block uses "


# ================================================================== TR-1 Belts
def tr1():
    s = [p("TR-1 Belts", H1),
         p("How it connects", H2)]
    s += bul([
        "Worker lays the open bags flat on the buffer belt, 3 lanes, bottom edge toward them, mouth toward the far wall.",
        "PE1 + PE2 see a full row, the belt indexes 245 mm. 1 belt = 3 lanes x 13 rows = 39 bags, 2 belts = 78 per batch (DECIDED 2026-08-18: 3 lanes, 3450 belts, TWO belts).",
        "At the discharge end a 25-30 mm pulley lets each flat bag cross a 25 mm gap onto the main belt.",
        "Main belt (300 wide x 3200; was 3600 - two buffer belts end at u 3360, 3600 is fine if already quoted) carries one row across the room to the end stop. PE3 stops it under the NT-90 scanner.",
        "At the end of the main belt: the NT-90 scanner (owned) reads the QR, PE3 is the stop sensor, and pusher P1 (2.4, a 24 V rod actuator, 300 mm stroke, alu bar on the rod) pushes the bag off the belt end onto slope 1 (TR-2). One scanner, one sensor, one pusher.",
        "All belt tops at 900 mm. Buy 1 buffer belt + the main belt now, the 2nd buffer belt later, one seller. Never a 3rd.",
        "The stepper motor + driver come fitted by the belt seller (an option on the order form; the default is an AC motor that only runs non-stop). We buy no belt motors and no belt drivers ourselves; we only wire STEP/DIR from the cabinet to the driver they ship (it mounts in the cabinet).",
        "Belt B (main) is ordered WITHOUT side rails: bags come onto it across the aisle edge (buffer noses, u 2130-3360) and leave it across the far edge (P1, u 480-730). Belt A keeps its 40 mm rails. Our own 20x20 guides go on the main belt only where nothing crosses.",
        ELEC + "M1 M2 M4 belts on the seller's drivers (cabinet slots D1 D2 D4; D3 spare; no DM542 for belts) + pusher P1 on H-bridge H1, PE1-PE3, the START button."])
    s += [p("How the parts connect", H2), diagram(TR1_BOX, TR1_ARR, 510, 302, TR1_LAB),
          p("The belt seller ships each belt with its motor and driver; the driver sits in the cabinet, one motor cable per belt.", E.SM),
          p("Room measured 2026-08-18: 4.2 x 8.0 m. Two buffer belts along the right wall (u 2130-3360, 3450 long, noses at v 3550); main belt across the room (v 3600-3900, belt end at u 380, stop face at u 540 so the bag sits at u 540-670 centred on the pan and on P1). See png/Room_4x8_Layout.png.", E.SM),
          PageBreak(),
          p("Buy list", H2)]
    s += [buy_table("S1 — Load spot + buffer belts"), Spacer(1, 4), buy_table("S2 — Main belt + QR + P1")]
    s += [p("Confirm with the belt seller before paying", H2)]
    s += bul(HB.CHECK_BELTS)
    s += [p("Pusher P1 is one of the four 24 V rod actuators - order all six together (3 x 300 mm: P1, P3, spare; 3 x 100 mm: P4, P5, spare; see TR-2 for the checklist).", E.SM)]
    s += [p("Belt enquiry, send to candidates A and B", H2), boxed(HB.BELT_ENQUIRY.replace("\n", "<br/>")),
          Spacer(1, 4),
          p("Belt length is settled: the room is 4.2 x 8 m (measured 2026-08-18) -> Belt A 3450 mm. Still to check before ordering: the ~3.7 m belt crate on the staircase and through the 60 cm door.", E.SM)]
    build("CBDOO_TR_1_Belts_rev1.pdf", s)


# ================================================================== TR-2 Check + sealing
def tr2():
    s = [p("TR-2 Check + sealing", H1),
         p("How it connects", H2)]
    s += bul([
        "Four pushers on the line, one job each, all the same series of 24 V rod-type electric linear actuator (alu bar 150 x 40 on the rod end): "
        "P1 300 lives in TR-1 (end of the main belt); P3 300, P4 100 and P5 100 are here. P1, P3, P4 push end to end (the bag goes off an edge - onto a slope, onto the FR-900 belt - so no controller, no encoder, the actuator stops on its own end switches); "
        "P5 is stopped by the firmware on PE5b. A bag is pushed on its bottom edge (P1, P5) or its side seam (P3, P4), never on the mouth. "
        "P2 (reject pusher) was DROPPED 2026-08-18: on the pan axis a third rod body has no place (toward the main belt it pushes the open mouth back up slope 1; toward the wall or the table its body collides with P3 / P4 / the cell table). A FAIL bag is sealed like the others and the gantry drops it into the reject cell.",
        "P1 2.4 (300 mm, at the main-belt end, body in the aisle) pushes the stopped bag (u 540-670) off the belt edge onto SLOPE 1 (3.0, 3D printed by Saad once the belt "
        "pulley diameter is known). The bag slides down onto the balance pan (u 480-730) and stops against the soft lip at the mouth line (v 4277); the pan sits BELOW the main belt (~840 vs 900).",
        "XY-2C balance reads 0.01 g over RS232 to the PC. PC compares with the order and stores PASS / FAIL against the QR - the FAIL bag is not separated here, the gantry sorts it into the reject cell later.",
        "P3 3.5b (300 mm) is mounted behind the balance (u 30-480, straight, rod 5 mm over the pan) FACING SLOPE 2 and pushes every weighed bag off the pan onto SLOPE 2 (4.1, printed, PETG), on its side seam.",
        "The bag slides down slope 2 onto the SEALER PAN (4.2, sheet metal, right before the FR-900), landing between the two printed "
        "guide parts LEFT + RIGHT (4.3) that square it and point its mouth at the band gap.",
        "P5 4.6 (100 mm) FACES THE FRONT SIDE of the FR-900: it hangs over the main belt and pushes the bag on its bottom edge toward the bands until PE5b sees the mouth edge on the guide (22 mm over the band line), then it is switched off - so one stroke fits 145 / 185 / 225 mm bags. "
        "P4 4.5 (100 mm) FACES THE ENTRANCE SIDE of the FR-900, body on the table side of the pan with an L-bar over the bag's side seam, and pushes the registered bag off the pan, between the guides, onto the FR-900 belt.",
        "Heights: main belt 900 -> slope 1 (falls ~60 over 140 mm) -> pan ~840 -> slope 2 (falls ~40) -> sealer pan ~800 -> FR-900 belt top ~800 (adjustable legs) -> bucket rim ~780 (TR-3). "
        "The 900 / 830 / 760 chain first written could not work: the FR-900 nose would have been 60 mm BELOW the bucket rim. "
        "Slope angle 20-30 deg, exact figure from the bench test (does a flat bag slide on PTFE tape at 20 / 25 / 30 deg?). "
        "The two slopes and the L/R guides are printed AFTER belts + FR-900 are placed and the gaps are measured.",
        "FR-900 (owned, horizontal, head on the table side) seals. PE7 sees the bag drop off the nose into the bucket (TR-3).",
        "The sealer is a plain wall plug: the worker switches it on in the morning and it holds its own temperature all shift. "
        "Nothing to wire into it - no relay, no thermocouple.",
        ELEC + "pushers P3 P4 P5 on H-bridges H3 H4 H5 (P1/H1 is in TR-1; H2 is gone with P2; two on/off lines each - extend / retract - from the 2nd MCP23017, no stepper driver) "
        "and PE4-PE7. The balance goes to the PC over USB, not to the ESP32."])
    s += [p("How the parts connect", H2), diagram(TR2_BOX, TR2_ARR, 530, 402, TR2_LAB),
          p("P1 bar at u 530-680, body in the aisle; balance at u 605 / v 4165 (plate 480..730 x 4040..4290); P3 body u 30-480; slope 2 u 780-860; sealer pan u 860-1060, bag rests at 925-1055; "
            "P4 body v 4300-4350 (table side), P5 body over the main belt at Z ~1000; FR-900 belt u 1060-1910 at v 4075-4255, nose at u 1910 (room 4.2 x 8 m measured 2026-08-18: all v +1000 vs the 4 x 5 plan). "
            "Bodies assume ~450 mm retracted for a 300 stroke, ~250 for a 100 stroke - confirm with the seller and draw them on the layout before drilling. "
            "<b>Still to fix on the built line:</b> the three heights (they set the two slope lengths) and the exact brackets of P4 and P5.", E.SM),
          PageBreak(),
          p("Buy list", H2)]
    s += [buy_table("S3 — Slope 1 + balance / double check + pusher P3 (P2 + reject tray dropped)"), Spacer(1, 4),
          buy_table("S4 — Slope 2 + sealer pan + printed guides + pushers P4 P5 (no belt)"), Spacer(1, 4),
          buy_table("S5 — Sealer (owned FR-900) — add-ons")]
    s += [p("Confirm with the actuator seller (six actuators in one order: 3 x 300 incl. P1 from TR-1, 3 x 100, one spare of each)", H2)]
    s += bul(HB.CHECK_PUSHERS)
    s += [p("Confirm with the balance seller", H2)]
    s += bul(HB.CHECK_BALANCE)
    s += [p("FR-900 facts the parts above depend on", H2)]
    s += bul([
        "Its belt is ~100 mm PTFE, runs 6-12 m/min without stopping. Once the bag's base touches it the bag is gone, so P4 pushes it on in one stroke - 100 mm at full speed does that (the bag rests 5-30 mm from the belt edge).",
        "Seal line 145-290 mm above its belt, adjustable. Set once so the seal runs ~22 mm below the mouth edge (the guide + P5 put the mouth 22 mm over the band line; a wider setting wastes bag height on the 145 mm bag).",
        "No I/O on its temperature controller - and none needed: it regulates itself and runs non-stop, "
        "so the sealer stays plugged into the wall (thermocouple + relay K1 dropped 2026-08-18). "
        "Its own 0-300 C display is the 'is it hot' check, and an unsealed bag is visible at the nose.",
        "Its belt top must come DOWN to the sealer-pan level (~800): shorten / adjust its legs - check the range before the heights are frozen. It must NOT go lower than the bucket rim (~780) + 20.",
        "Bag heights differ (145 / 185 / 225 mm), so the MOUTH edge is registered by the printed guide + P5, not the bottom. "
        "PE5b confirms; if the mouth is not against the guide P5 backs off and pushes again, twice, then the bag is fed anyway and the PC marks it for the reject cell (there is no reject tray)."])
    build("CBDOO_TR_2_Check_Sealing_rev1.pdf", s)


# ================================================================== TR-3 Gantry
def tr3():
    s = [p("TR-3 Gantry", H1),
         p("How it connects", H2)]
    s += bul([
        "Sealed bag drops off the FR-900 nose (belt top ~800) into a 300 x 200 x 120 PP box (the bucket, rim ~780 / floor ~660) on a yoke ~700 mm below and 270 mm in front of the Y carriage.",
        "PC already knows the cell (QR read ~25 s earlier) - and whether the bag PASSED; a FAIL goes to the reject cell. It sends one G-code line over WiFi to the MKS DLC32.",
        "Gantry drives X (3600 along the room) and Y (1500 across the table: park under the nose to row 5 is 1480 mm of bucket travel - 1200 was 280 short). Servo tips the bucket 110 deg. Bag lands flat in its cell. Gantry parks back under the nose.",
        "110 lift-out trays in a low locating grid (22 x 5, pitch 165 x 250, walls 60, inner ~154 x 239) on a flat 3.63 x 1.25 m table, board top 500, at v 4520-5770 - not against the far wall (the room is 8 m; ~1.9 m stays free behind the X rail). X rail on two 80x80 FLOOR legs 180 mm behind the table's back edge.",
        "The Y arm rides at Z 1450-1510, 100 mm above the FR-900 head (1350 tall), so it can carry the bucket over the sealer to the park under the nose. Nothing else on the line stands above 1450 between v 4165 and the rail.",
        "Table and X rail do not go up the stairs in one piece: profile is cut and bolted in the room. Ask the seller how the X body ships.",
        "Gantry is made to order. Send the email below to the three sellers, take the best DAP Germany quote.",
        ELEC + "M10 X, M11 Y (closed-loop X preferred), the DLC32 on PSU2 via K3, servo on the 6 V buck, PE8, limit switches."])
    s += [p("How the parts connect", H2), diagram(TR3_BOX, TR3_ARR, 510, 262, TR3_LAB),
          p("Bins and table have no cable. The cabinet box holds everything electrical for this block - PSU2, K3, the DLC32, the two drivers and the 6 V buck for the servo are all in CBDOO_TopRoom_Electrical_rev1.pdf.", E.SM),
          p("Table u 185-3815, v 4520-5770, board top 500, cell walls to 560. X rail u 85-3915, v 5950-6030, underside 1550 (legs 1550). Bucket park under the nose at u 2000 / v 4165, floor ~660, rim ~780; carriage travel Y 120-1605 puts the bucket over row 5 (v 5645) and at park.", E.SM),
          PageBreak(),
          p("Buy list", H2)]
    s += [buy_table("S6 — Gantry + bucket + cell table")]
    s += [p("Compare the three gantry quotes on", H2)]
    s += bul(HB.CHECK_GANTRY)
    s += [p("Gantry email, send as written to Jufeng, RYK and FUYU, attach png/Room_4x8_Layout.png (Y 1500 - reach fix applied 2026-08-18)", H2), boxed(G.EMAIL)]
    build("CBDOO_TR_3_Gantry_rev1.pdf", s)


if __name__ == "__main__":
    tr1()
    tr2()
    tr3()
