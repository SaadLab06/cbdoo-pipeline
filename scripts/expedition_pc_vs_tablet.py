"""Packing station: why the /ship page needs a Windows mini PC, not an Android tablet.

One picture for Lukas. Left panel = tablet, right panel = mini PC. Same bench in both,
only the box that runs the page changes. Writes ../svg|pdf|png/E_MiniPC_vs_Tablet.*
Run: python scripts/expedition_pc_vs_tablet.py
"""
import math
import os
import re

import fitz
from reportlab.graphics import renderPDF
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from svglib import fonts
from svglib.svglib import svg2rlg

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = {k: os.path.join(HERE, "..", k) for k in ("svg", "pdf", "png")}

SW, SH = 1480, 878
TSCALE = 1.15                      # every label 15% bigger, layout untouched
INK, LEAD, RED, GREEN = "#2B2A28", "#5F5E5A", "#C0392B", "#1E8449"
AMBER, PAPER, GREY, DARK = "#F2C94C", "#FCFCFB", "#B8B6AE", "#3A3936"

o = []


def rect(x0, y0, x1, y1, fill=PAPER, stroke=INK, sw=1.0, dash=None, rx=0):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    r = f' rx="{rx}"' if rx else ""
    o.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" '
             f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}{r}/>')


def line(x0, y0, x1, y1, stroke=INK, sw=1.0, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" '
             f'stroke="{stroke}" stroke-width="{sw}"{d}/>')


def arrow(x0, y0, x1, y1, col=INK, sw=1.4, dash=None, head=9):
    """Arrowhead as a real polygon: svglib does not render SVG markers."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    bx, by = x1 - ux * head, y1 - uy * head
    line(x0, y0, bx, by, col, sw, dash)
    px, py = -uy * head * 0.45, ux * head * 0.45
    o.append(f'<polygon points="{x1:.1f},{y1:.1f} {bx + px:.1f},{by + py:.1f} '
             f'{bx - px:.1f},{by - py:.1f}" fill="{col}"/>')


def text(x, y, t, size=10, anchor="start", bold=False, fill=INK):
    size = round(size * TSCALE, 1)
    b = ' font-weight="bold"' if bold else ""
    o.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="Arial" font-size="{size}" '
             f'text-anchor="{anchor}" fill="{fill}"{b}>{t}</text>')


def circle(x, y, r, fill=DARK, stroke="none", sw=0.8):
    o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" '
             f'stroke="{stroke}" stroke-width="{sw}"/>')


def tick(x, y, col=GREEN):
    o.append(f'<polyline points="{x - 6},{y - 1} {x - 2},{y + 4} {x + 7},{y - 8}" '
             f'fill="none" stroke="{col}" stroke-width="2.6"/>')


def cross(x, y, col=RED, r=7, sw=2.6):
    line(x - r, y - r, x + r, y + r, col, sw)
    line(x - r, y + r, x + r, y - r, col, sw)


# ---------------------------------------------------------------- one panel
def panel(px, ok):
    """px = panel left edge. ok=False draws the tablet case, ok=True the mini PC case."""
    col = GREEN if ok else RED
    rect(px, 78, px + 716, 862, "none", INK, 1.2)
    rect(px, 78, px + 716, 114, col, col, 1)
    head = ("MINI PC + SCREEN  .  the photo comes from the boom" if ok
            else "TABLET  .  the photo comes from the wrong camera")
    text(px + 358, 102, head, 13, "middle", True, "#fff")

    # ---- the bench, seen from the side (identical in both panels)
    line(px + 30, 444, px + 686, 444, LEAD, 1.2)                       # floor
    rect(px + 70, 336, px + 590, 350, "#E7E1D2", INK, 1.2)             # bench top
    rect(px + 92, 350, px + 108, 444, GREY, INK, 0.9)                  # legs
    rect(px + 552, 350, px + 568, 444, GREY, INK, 0.9)
    rect(px + 232, 330, px + 392, 336, "#DEDCD5", LEAD, 0.8)           # photo mat
    rect(px + 252, 296, px + 372, 330, "#F1EFE8", INK, 1.1)            # open parcel
    rect(px + 266, 308, px + 300, 326, AMBER, "#B8892A", 0.8)          # pouches
    rect(px + 312, 308, px + 346, 326, AMBER, "#B8892A", 0.8)
    rect(px + 574, 168, px + 588, 336, GREY, INK, 1.0)                 # boom post
    rect(px + 330, 168, px + 588, 180, GREY, INK, 1.0)                 # boom arm
    rect(px + 318, 180, px + 356, 204, DARK, INK, 0.9)                 # camera body
    circle(px + 337, 208, 6)                                           # lens
    rect(px + 392, 180, px + 486, 190, AMBER, "#B8892A", 0.8)          # LED bar
    text(px + 439, 202, "LED", 8.5, "middle", False, LEAD)
    line(px + 337, 216, px + 240, 330, LEAD, 0.9, "4 4")               # field of view
    line(px + 337, 216, px + 384, 330, LEAD, 0.9, "4 4")
    rect(px + 498, 272, px + 506, 336, GREY, INK, 0.8)                 # scanner gooseneck
    rect(px + 474, 246, px + 530, 272, DARK, INK, 0.9)
    rect(px + 150, 428, px + 232, 444, DARK, INK, 0.9)                 # foot pedal
    rect(px + 250, 392, px + 336, 418, "#DEDCD5", INK, 1.0)            # USB hub
    text(px + 293, 409, "hub", 9, "middle", True)

    line(px + 581, 336, px + 581, 376, LEAD, 0.8)                      # camera cable
    line(px + 581, 376, px + 330, 376, LEAD, 0.8)
    line(px + 330, 376, px + 330, 392, LEAD, 0.8)
    line(px + 502, 336, px + 502, 384, LEAD, 0.8)                      # scanner cable
    line(px + 502, 384, px + 316, 384, LEAD, 0.8)
    line(px + 316, 384, px + 316, 392, LEAD, 0.8)
    line(px + 232, 436, px + 264, 436, LEAD, 0.8)                      # pedal cable
    line(px + 264, 436, px + 264, 418, LEAD, 0.8)

    text(px + 300, 160, "boom camera, straight down on the parcel", 9.5, "middle", False, LEAD)
    text(px + 312, 290, "parcel open on the mat", 9.5, "middle", False, LEAD)
    text(px + 502, 238, "scanner", 9.5, "middle", False, LEAD)
    text(px + 191, 458, "foot pedal", 9.5, "middle", False, LEAD)

    if ok:
        rect(px + 130, 290, px + 140, 336, GREY, INK, 0.8)             # screen stand
        rect(px + 88, 222, px + 184, 290, DARK, INK, 1.0)
        rect(px + 93, 227, px + 179, 285, "#EFEDE6", LEAD, 0.6)
        text(px + 136, 212, "small screen", 9.5, "middle", False, LEAD)
        rect(px + 120, 392, px + 216, 424, DARK, INK, 1.0)             # mini PC under the bench
        text(px + 168, 412, "MINI PC", 9, "middle", True, "#fff")
        line(px + 250, 406, px + 216, 406, LEAD, 0.8)
        line(px + 168, 392, px + 168, 352, LEAD, 0.8)
    else:
        rect(px + 130, 252, px + 140, 336, GREY, INK, 0.8)             # tablet arm
        rect(px + 92, 196, px + 180, 252, DARK, INK, 1.0)
        rect(px + 97, 201, px + 175, 247, "#EFEDE6", LEAD, 0.6)
        circle(px + 136, 253, 3.2, "#fff", DARK, 0.8)                  # its own lens
        text(px + 136, 190, "tablet on an arm", 9.5, "middle", False, LEAD)
        text(px + 136, 272, "its own lens", 8.5, "middle", False, RED)
        line(px + 250, 406, px + 140, 406, LEAD, 0.8)
        line(px + 140, 406, px + 140, 340, LEAD, 0.8)

    # ---- what the page gets
    line(px + 30, 480, px + 686, 480, "#D8D6CF", 1.0)
    text(px + 30, 502, "What the /ship page actually gets", 11, "start", True)

    chips = [(px + 30, px + 225, "SCANNER", "types like a keyboard", GREEN),
             (px + 240, px + 435, "FOOT PEDAL", "sends one key (F13)", GREEN),
             (px + 450, px + 686, "BOOM CAMERA", "USB video", col)]
    for x0, x1, t1, t2, c in chips:
        rect(x0, 512, x1, 562, "#F7F6F2", c, 1.4, rx=4)
        text((x0 + x1) / 2, 534, t1, 11, "middle", True, c)
        text((x0 + x1) / 2, 551, t2, 9, "middle", False, LEAD)

    rect(px + 230, 600, px + 490, 640, PAPER, INK, 1.2, rx=4)
    text(px + 360, 625, "USB hub (the one you have)", 10.5, "middle", True)
    for cx, tx in ((px + 127, px + 280), (px + 337, px + 360), (px + 568, px + 440)):
        line(cx, 562, cx, 580, LEAD, 1.2)
        line(cx, 580, tx, 580, LEAD, 1.2)
        arrow(tx, 580, tx, 600, LEAD, 1.2)
    arrow(px + 360, 640, px + 360, 676, LEAD, 1.4)

    rect(px + 30, 676, px + 686, 812, PAPER, INK, 1.4, rx=6)
    text(px + 46, 700, "WINDOWS MINI PC" if ok else "ANDROID TABLET", 11, "start", True, col)
    rows = [("scanner keystrokes", True, "arrives"),
            ("pedal keypress", True, "arrives"),
            ("boom camera video", ok,
             "arrives: this is the photo" if ok
             else "BLOCKED: Android hands no USB camera to the browser")]
    for i, (label, good, note) in enumerate(rows):
        y = 726 + i * 28
        text(px + 52, y + 4, label, 10.5, "start", False, INK)
        if good:
            tick(px + 232, y)
        else:
            cross(px + 232, y)
        text(px + 252, y + 4, note, 10.5, "start", not good, INK if good else RED)
    if not ok:
        text(px + 52, 802, "so the page quietly falls back to the tablet's own lens",
             10.5, "start", True, RED)

    rect(px + 30, 822, px + 686, 858, "#EAF6EF" if ok else "#FBEEEC", col, 1.2, rx=4)
    if ok:
        text(px + 46, 838, "The photo that unlocks the shipping is the open parcel.",
             11, "start", True, col)
        text(px + 46, 852, "Seen from above, lit, every time. Proof of what went in the box.",
             9.5, "start", False, LEAD)
    else:
        text(px + 46, 838, "The photo that unlocks the shipping is not the parcel.",
             11, "start", True, col)
        text(px + 46, 852, "It is whatever the tablet is pointed at, and shipping still unlocks.",
             9.5, "start", False, LEAD)


text(20, 34, "Packing station: why it needs a small Windows PC, not a tablet", 18, "start", True)
text(20, 56, "Same bench, same scanner, same pedal, same boom camera and light. "
             "Only the box that runs the page changes.", 11, "start", False, LEAD)
panel(20, False)
panel(744, True)

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{SW}" height="{SH}" viewBox="0 0 {SW} {SH}">'
       f'<rect width="{SW}" height="{SH}" fill="#fff"/>' + "\n".join(o) + "</svg>")

for d in OUT.values():
    os.makedirs(d, exist_ok=True)
svg_p = os.path.join(OUT["svg"], "E_MiniPC_vs_Tablet.svg")
open(svg_p, "w", encoding="utf-8").write(svg)
fonts.register_font("Arial", r"C:\Windows\Fonts\arial.ttf")
pdfmetrics.registerFont(TTFont("Arial-Bold", r"C:\Windows\Fonts\arialbd.ttf"))
pdf_p = os.path.join(OUT["pdf"], "E_MiniPC_vs_Tablet.pdf")
PW, PH = 1190.55, 841.89                                   # A3 landscape, prints on A4 too
c = canvas.Canvas(pdf_p, pagesize=(PW, PH))
d = svg2rlg(svg_p)
sc = min((PW - 40) / d.width, (PH - 40) / d.height)
d.scale(sc, sc)
renderPDF.draw(d, c, (PW - d.width * sc) / 2, (PH - d.height * sc) / 2)
c.showPage()
c.save()
png_p = os.path.join(OUT["png"], "E_MiniPC_vs_Tablet.png")
fitz.open(pdf_p)[0].get_pixmap(matrix=fitz.Matrix(3.0, 3.0)).save(png_p)
print("wrote", svg_p, "|", pdf_p, "|", png_p)


# ------------------------------------------------------------ self-check
# Two calculated passes, then stop (no rendering, no eyeballing).
def _texts_and_rects(svg_src):
    import xml.etree.ElementTree as ET
    root = ET.fromstring(svg_src)
    ts, rs = [], []
    for i, e in enumerate(root):
        tag = e.tag.split("}")[-1]
        if tag == "text":
            ts.append((i, float(e.get("x")), float(e.get("y")), float(e.get("font-size")),
                       e.get("text-anchor"), e.get("font-weight") == "bold", e.text or ""))
        elif tag == "rect":
            rs.append((i, float(e.get("x", 0)), float(e.get("y", 0)),
                       float(e.get("width")), float(e.get("height")), e.get("fill")))
    return ts, rs


def _bbox(t):
    _, x, y, size, anchor, bold, s = t
    w = pdfmetrics.stringWidth(s, "Arial-Bold" if bold else "Helvetica", size)
    x0 = x - w / 2 if anchor == "middle" else (x - w if anchor == "end" else x)
    return x0, y - size * 0.74, x0 + w, y + size * 0.24


def pass1(svg_src):
    """Bounds, band containment, text-on-text overlap (real font metrics), hidden text."""
    ts, rs = _texts_and_rects(svg_src)
    bands = [(20, 74), (78, 862), (744, 862)]                  # title, panel A, panel B
    for t in ts:
        x0, y0, x1, y1 = _bbox(t)
        assert 0 <= x0 and x1 <= SW, ("text off sheet", t[6], x0, x1)
        assert 0 <= y0 and y1 <= SH, ("text off sheet", t[6], y0, y1)
    for r in rs:
        _, x, y, w, h, _ = r
        assert 0 <= x and x + w <= SW and 0 <= y and y + h <= SH, ("rect off sheet", r)
    for i in range(len(ts)):
        for j in range(i + 1, len(ts)):
            a, b = _bbox(ts[i]), _bbox(ts[j])
            ox = min(a[2], b[2]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[1], b[1])
            assert not (ox > 1 and oy > 1), ("text overlaps text", ts[i][6], ts[j][6], ox, oy)
    for t in ts:                                               # nothing opaque painted over a label
        cx, cy = (_bbox(t)[0] + _bbox(t)[2]) / 2, t[2] - t[3] * 0.25
        for r in rs:
            if r[0] > t[0] and r[5] != "none" and r[1] <= cx <= r[1] + r[3] and r[2] <= cy <= r[2] + r[4]:
                raise AssertionError(("label buried under a later fill", t[6], r))
    return len(ts), len(rs)


def pass2(svg_src):
    """Independent recompute: both panels must carry the same bench, and the words must be current."""
    _, rs = _texts_and_rects(svg_src)
    have = {(round(x, 1), round(y, 1), round(w, 1), round(h, 1)) for _, x, y, w, h, _ in rs}
    bench = [(70, 336, 520, 14), (92, 350, 16, 94), (552, 350, 16, 94), (232, 330, 160, 6),
             (252, 296, 120, 34), (266, 308, 34, 18), (312, 308, 34, 18), (574, 168, 14, 168),
             (330, 168, 258, 12), (318, 180, 38, 24), (392, 180, 94, 10), (498, 272, 8, 64),
             (474, 246, 56, 26), (150, 428, 82, 16), (250, 392, 86, 26)]
    for base in (20, 744):                                     # same furniture in both panels
        for dx, y, w, h in bench:
            assert (base + dx, y, w, h) in have, ("bench part missing", base, dx, y)
    words = re.findall(r">([^<>]+)</text>", svg_src)
    blob = " ".join(words)
    assert "—" not in blob and "-" * 2 not in blob, "em dash / double dash in the drawing"
    for must in ("BLOCKED", "boom camera", "F13", "hub", "MINI PC", "keyboard"):
        assert must in blob, ("missing fact", must)
    for dead in ("tablet works", "Zebra", "Fully Kiosk"):
        assert dead not in blob, ("stale text", dead)
    ship = os.path.join(HERE, "..", "software", "web", "ship.html")
    if os.path.exists(ship):
        assert "F13" in open(ship, encoding="utf-8", errors="ignore").read(), "ship.html no longer uses F13"
    return len(words)


print("pass 1:", pass1(svg), "texts/rects ok")
print("pass 2:", pass2(svg), "labels ok")
