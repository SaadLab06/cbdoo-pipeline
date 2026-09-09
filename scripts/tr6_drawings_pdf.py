"""TR-6 — the three explainer drawings (belts / check station / room plan)
as standalone SVGs + one PDF, same style as the chat widgets.

Writes ../svg/TR-6A_Belts_TopView.svg, TR-6B_Check_Sealer.svg,
TR-6C_Room_Plan.svg and ../pdf/TR-6_Belts_Check_Plan.pdf.
Run:  python scripts/tr6_drawings_pdf.py
"""
import math, os, sys
from svglib import fonts
from svglib.svglib import svg2rlg
from reportlab.graphics import renderPDF
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
SVG_DIR = os.path.join(HERE, "..", "svg")
PDF_DIR = os.path.join(HERE, "..", "pdf")

# light-mode palette: fill 50 / stroke 600 / title 800 / subtitle 600
RAMP = {
    "gray":   ("#F1EFE8", "#5F5E5A", "#444441", "#5F5E5A"),
    "teal":   ("#E1F5EE", "#0F6E56", "#085041", "#0F6E56"),
    "purple": ("#EEEDFE", "#534AB7", "#3C3489", "#534AB7"),
    "coral":  ("#FAECE7", "#993C1D", "#712B13", "#993C1D"),
    "red":    ("#FCEBEB", "#A32D2D", "#791F1F", "#A32D2D"),
}
INK = "#5F5E5A"      # arrows / structural strokes
LEAD = "#888780"     # leaders, dividers, room walls
FONT = "Arial"

# `python tr6_drawings_pdf.py bw` → printer-safe greyscale; roles stay
# distinguishable by fill shade + border weight instead of hue.
BW = len(sys.argv) > 1 and sys.argv[1] == "bw"
if BW:
    RAMP = {
        "gray":   ("#F4F4F4", "#666666", "#111111", "#444444"),   # structural
        "teal":   ("#D9D9D9", "#333333", "#000000", "#333333"),   # bags / bins / chute
        "purple": ("#ECECEC", "#000000", "#000000", "#333333"),   # cross-belt (light, black edge)
        "coral":  ("#FFFFFF", "#000000", "#000000", "#333333"),   # worker / pushers
        "red":    ("#BDBDBD", "#000000", "#000000", "#222222"),   # reject (darkest)
    }
    INK, LEAD = "#222222", "#777777"
SUFFIX = "_BW" if BW else ""

# Door is on the LEFT (top-left corner), so 6B and 6C are drawn mirrored:
# geometry flips about x = W/2, text stays upright (anchor start<->end).
W = 680
_MIRROR = False


def mx(x):
    return W - x if _MIRROR else x


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rect(x, y, w, h, ramp=None, rx=4, dashed=False, stroke=None, sw=0.5):
    fill = RAMP[ramp][0] if ramp else "none"
    st = RAMP[ramp][1] if ramp else (stroke or LEAD)
    dash = ' stroke-dasharray="4 3"' if dashed else ""
    x = mx(x + w) if _MIRROR else x
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="{fill}" stroke="{st}" stroke-width="{sw}"{dash}/>')


def text(x, y, s, ramp="gray", kind="ts", anchor="start"):
    """kind: th = 14 px title, t = 14 px, ts = 12 px subtitle."""
    size = 14 if kind in ("th", "t") else 12
    col = RAMP[ramp][2] if kind == "th" else RAMP[ramp][3]
    if _MIRROR:
        x = mx(x); anchor = {"start": "end", "end": "start"}.get(anchor, anchor)
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" '
            f'fill="{col}" text-anchor="{anchor}">{esc(s)}</text>')


def box(x, y, w, h, ramp, lines, anchor="middle", pad=12):
    """lines = [(y_baseline, string, kind)]; anchor middle centres in box."""
    out = [rect(x, y, w, h, ramp)]
    tx = x + w / 2 if anchor == "middle" else x + pad
    if _MIRROR and anchor == "start":          # keep text left-aligned in the mirrored box
        tx, anchor = x + w - pad, "end"
    for by, s, kind in lines:
        out.append(text(tx, by, s, ramp, kind, anchor))
    return "\n".join(out)


def line(x1, y1, x2, y2, stroke=LEAD, sw=0.5, dashed=False):
    dash = ' stroke-dasharray="4 3"' if dashed else ""
    x1, x2 = mx(x1), mx(x2)
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
            f'stroke-width="{sw}"{dash}/>')


def head(x2, y2, ux, uy, stroke=INK):
    """open chevron arrowhead at (x2,y2), direction (ux,uy)."""
    L, a = 6, math.radians(28)
    x2 = mx(x2); ux = -ux if _MIRROR else ux
    c, s = math.cos(a), math.sin(a)
    p1 = (x2 - L * (ux * c - uy * s), y2 - L * (uy * c + ux * s))
    p2 = (x2 - L * (ux * c + uy * s), y2 - L * (uy * c - ux * s))
    return (f'<polyline points="{p1[0]:.1f},{p1[1]:.1f} {x2},{y2} {p2[0]:.1f},{p2[1]:.1f}" '
            f'fill="none" stroke="{stroke}" stroke-width="1.5" '
            f'stroke-linecap="round" stroke-linejoin="round"/>')


def arrow(x1, y1, x2, y2, stroke=INK):
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy) or 1
    return line(x1, y1, x2, y2, stroke, 1.5) + head(x2, y2, dx / n, dy / n, stroke)


def path_arrow(pts, stroke=INK):
    """polyline through pts with head on the last segment."""
    d = " ".join(f"{mx(x)},{y}" for x, y in pts)
    (xa, ya), (xb, yb) = pts[-2], pts[-1]
    dx, dy = xb - xa, yb - ya
    n = math.hypot(dx, dy) or 1
    return (f'<polyline points="{d}" fill="none" stroke="{stroke}" stroke-width="1.5"/>'
            + head(xb, yb, dx / n, dy / n, stroke))


def leader(x1, y1, x2, y2):
    return line(x1, y1, x2, y2, LEAD, 0.5, dashed=True)


def bag(x, y):
    return rect(x, y, 14, 26, "teal", rx=2)


def svg(w, h, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}">\n<title>{esc(title)}</title>\n'
            f'<rect width="{w}" height="{h}" fill="#ffffff"/>\n{body}\n</svg>\n')


# ---------------------------------------------------------------- 6A belts
def draw_belts():
    o = []
    o.append(box(40, 110, 60, 150, "coral", [(175, "Worker", "th"), (192, "puts 2", "ts"), (207, "bags/row", "ts")]))
    o.append(arrow(100, 125, 108, 125)); o.append(arrow(100, 245, 108, 245))
    o.append(box(110, 80, 360, 90, "gray", [(106, "Belt 1 · lane 1", "th"), (151, "lane 2", "ts")], anchor="start", pad=8))
    o.append(line(110, 125, 470, 125))
    o.append(box(110, 200, 360, 90, "gray", [(226, "Belt 2 · lane 3", "th"), (271, "lane 4", "ts")], anchor="start", pad=8))
    o.append(line(110, 245, 470, 245))
    for i in range(10):                       # belt 1, front slot empty (already crossed)
        o.append(bag(200 + i * 24, 89)); o.append(bag(200 + i * 24, 134))
    for i in range(11):                       # belt 2 full
        o.append(bag(200 + i * 24, 209)); o.append(bag(200 + i * 24, 254))
    o.append(box(380, 46, 66, 28, "gray", [(64, "travel →", "ts")]))
    o.append(arrow(450, 60, 462, 60))
    o.append(rect(490, 84, 50, 216, "purple"))
    o.append(bag(508, 89)); o.append(bag(508, 134))
    o.append(arrow(515, 84, 515, 76))
    o.append(box(455, 40, 120, 30, "gray", [(59, "to QR + balance ↑", "ts")]))
    o.append(box(555, 150, 95, 64, "purple", [(170, "Cross-belt", "th"), (187, "runs up ↑", "ts"), (203, "single file", "ts")]))
    o.append(leader(555, 182, 542, 182))
    o.append(box(40, 320, 190, 95, "gray", [(340, "Each belt steps 90 mm,", "ts"), (355, "then stops. The front row", "ts"), (370, "is 2 bags, one per lane.", "ts"), (385, "Belt 1 empties fully,", "ts"), (400, "then belt 2 starts.", "ts")], anchor="start"))
    o.append(box(245, 320, 190, 95, "purple", [(340, "The front row slides over", "ts"), (355, "a 30 mm gap onto the", "ts"), (370, "cross-belt. It runs at 90°,", "ts"), (385, "so the 2 bags are now one", "ts"), (400, "behind the other.", "ts")], anchor="start"))
    o.append(box(450, 320, 190, 95, "teal", [(340, "Lanes never merge into", "ts"), (355, "each other. Lane 4 does", "ts"), (370, "not go to lane 3. All 4", "ts"), (385, "lanes end at the same", "ts"), (400, "cross-belt.", "ts")], anchor="start"))
    return svg(680, 440, "TR-6A Buffer belts feeding the cross-belt, top view", "\n".join(o))


# ---------------------------------------------------------- 6B check/sealer
def draw_check():
    global _MIRROR
    _MIRROR = True
    o = []
    o.append(box(155, 60, 140, 60, "red", [(85, "Reject tray", "th"), (103, "fail or no-read", "ts")]))
    o.append(box(155, 200, 140, 70, "gray", [(230, "Check balance", "th"), (248, "0.01 g, ~3 s", "ts")]))
    o.append(box(155, 300, 140, 50, "gray", [(320, "Transfer belt M4", "th"), (338, "V-mouth rails", "ts")]))
    o.append(box(155, 370, 140, 50, "gray", [(390, "FR-900 sealer", "th"), (408, "bands grip the top", "ts")]))
    o.append(box(155, 440, 140, 50, "teal", [(460, "Chute → bucket", "th"), (478, "sealed, can drop", "ts")]))
    o.append(arrow(225, 198, 225, 122)); o.append(arrow(225, 270, 225, 298))
    o.append(arrow(225, 350, 225, 368)); o.append(arrow(225, 420, 225, 438))
    o.append(box(40, 180, 100, 50, "coral", [(200, "P3: FAIL", "th"), (218, "push up", "ts")]))
    o.append(leader(140, 205, 220, 160))
    o.append(box(40, 280, 100, 50, "coral", [(300, "P2: PASS", "th"), (318, "push down", "ts")]))
    o.append(leader(140, 305, 220, 284))
    o.append(rect(315, 170, 50, 280, "purple"))
    o.append(bag(333, 222)); o.append(bag(333, 330)); o.append(bag(333, 400))
    o.append(arrow(313, 235, 297, 235))
    o.append(box(385, 205, 140, 50, "coral", [(225, "P1 pushes right", "th"), (243, "belt → pan", "ts")]))
    o.append(arrow(385, 235, 367, 235))
    o.append(box(385, 270, 255, 105, "gray", [(290, "1. Cross-belt stops, bag beside pan", "ts"), (306, "2. P1 slides it onto the pan", "ts"), (322, "3. Weigh, ~3 s, belt sits still", "ts"), (338, "4. Pass → P2 pushes down to sealer", "ts"), (354, "5. Fail → P3 pushes up to reject tray", "ts")], anchor="start"))
    o.append(box(385, 390, 170, 50, "gray", [(410, "QR scanner", "th"), (428, "reads as belt runs up", "ts")]))
    o.append(leader(385, 413, 367, 413))
    o.append(box(385, 460, 120, 30, "purple", [(479, "Cross-belt, runs up ↑", "ts")]))
    o.append(leader(385, 475, 367, 475))
    o.append(box(40, 515, 600, 50, "gray", [(535, "Everything sits at 900 mm: cross-belt top, balance pan, transfer belt and sealer belt are all flush.", "ts"), (551, "The open bag only slides sideways. The first real drop is after the sealer, when the bag is a sealed pillow.", "ts")], anchor="start", pad=20))
    _MIRROR = False
    return svg(680, 585, "TR-6B Cross-belt to check balance to sealer or reject, top view", "\n".join(o))


# ------------------------------------------------------------- 6C room plan
def draw_plan():
    global _MIRROR
    _MIRROR = True
    o = []
    o.append(rect(40, 60, 600, 480, None, rx=2, stroke=LEAD, sw=1))
    o.append(box(540, 48, 90, 22, "gray", [(63, "Door", "ts")]))
    o.append(leader(585, 70, 585, 294))
    o.append(box(40, 156, 84, 288, "teal", [(290, "Bin rack", "th"), (306, "117 bins", "ts"), (322, "1.9 m tall", "ts")]))
    o.append(rect(124, 156, 36, 288, None, rx=2, dashed=True, stroke=LEAD, sw=0.7))
    circ = INK if BW else "#1D9E75"
    o.append(f'<circle cx="{mx(142)}" cy="300" r="8" fill="none" stroke="{circ}" stroke-width="1" stroke-dasharray="3 2"/>')
    o.append(path_arrow([(202, 306), (202, 318), (142, 318), (142, 310)]))
    o.append(box(175, 66, 54, 24, "red", [(82, "Reject", "ts")]))
    o.append(box(175, 96, 54, 48, "gray", [(116, "Check", "ts"), (132, "0.01 g", "ts")]))
    o.append(box(175, 150, 54, 156, "gray", [(172, "V-mouth", "ts"), (187, "rails", "ts"), (242, "FR-900", "ts"), (257, "sealer", "ts"), (272, "runs ↓", "ts")]))
    o.append(line(184, 196, 196, 226, LEAD, 0.7)); o.append(line(220, 196, 208, 226, LEAD, 0.7))
    o.append(rect(236, 108, 30, 426, "purple"))
    o.append(arrow(251, 520, 251, 300))
    o.append(box(270, 108, 90, 36, "coral", [(130, "P1 pusher", "ts")]))
    o.append(arrow(270, 122, 231, 122))
    o.append(box(270, 172, 90, 34, "gray", [(193, "QR scanner", "ts")]))
    o.append(box(300, 250, 100, 44, "purple", [(270, "Cross-belt", "th"), (286, "runs up ↑", "ts")]))
    o.append(leader(300, 272, 268, 272))
    o.append(rect(268, 360, 360, 54, None, dashed=True, stroke=LEAD, sw=0.7))
    o.append(text(448, 391, "3rd belt only if the room is 4.0 m long", "gray", "ts", "middle"))
    o.append(box(268, 420, 360, 54, "gray", [(440, "Buffer belt 1 · 2 lanes · travel →", "ts")], anchor="start"))
    o.append(line(268, 447, 628, 447)); o.append(arrow(600, 462, 290, 462))
    o.append(box(268, 480, 360, 54, "gray", [(500, "Buffer belt 2 · 2 lanes · travel →", "ts")], anchor="start"))
    o.append(line(268, 507, 628, 507)); o.append(arrow(600, 522, 290, 522))
    o.append(box(545, 296, 92, 54, "coral", [(316, "Load spot", "th"), (334, "worker here", "ts")]))
    o.append(arrow(591, 350, 591, 358))
    o.append(box(40, 560, 190, 64, "gray", [(580, "Dashed strip by the rack", "ts"), (595, "= X-Z gantry travel.", "ts"), (610, "Dashed circle = drop point.", "ts")], anchor="start"))
    o.append(box(245, 560, 190, 64, "gray", [(580, "Room drawn 4.0 × 5.0 m:", "ts"), (595, "belts 3.0 m, 2 belts, 120", "ts"), (610, "bags. 4 to 6 m all fit.", "ts")], anchor="start"))
    o.append(box(450, 560, 190, 64, "coral", [(580, "Worker: door → load spot,", "ts"), (595, "3 steps. Loads, presses", "ts"), (610, "START, leaves. Aisle empty.", "ts")], anchor="start"))
    _MIRROR = False
    return svg(680, 644, "TR-6C Top room plan, 4.0 x 5.0 m, door top-left, positions of every element", "\n".join(o))


PAGES = [
    ("TR-6A_Belts_TopView.svg", draw_belts, "1 · The buffer belts and the cross-belt",
     "Top view. Worker loads 2 bags per row; belts step 90 mm; front row slides onto the cross-belt, which runs at 90°."),
    ("TR-6B_Check_Sealer.svg", draw_check, "2 · Check balance, then sealer or reject",
     "Top view, door side on the left. P1 slides the bag onto the pan; pass → P2 → transfer belt → V-mouth → FR-900 → chute; fail → P3 → reject tray."),
    ("TR-6C_Room_Plan.svg", draw_plan, "3 · Where everything sits in the top room",
     "Plan, room 4.0 m wide × 5.0 m long as drawn, door top-LEFT. Rack + gantry on the far (right) wall, belts along the long wall, aisle empty."),
]


def main():
    os.makedirs(SVG_DIR, exist_ok=True); os.makedirs(PDF_DIR, exist_ok=True)
    fonts.register_font(FONT, r"C:\Windows\Fonts\arial.ttf")
    pdfmetrics.registerFont(TTFont("Arial-Bold", r"C:\Windows\Fonts\arialbd.ttf"))
    out_pdf = os.path.join(PDF_DIR, f"TR-6_Belts_Check_Plan{SUFFIX}.pdf")
    c = canvas.Canvas(out_pdf, pagesize=A4)
    W, H = A4
    for name, fn, title, sub in PAGES:
        name = name.replace(".svg", f"{SUFFIX}.svg")
        p = os.path.join(SVG_DIR, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(fn())
        d = svg2rlg(p)
        s = (W - 80) / d.width                     # 680 → page width minus margins
        d.scale(s, s)
        dh = d.height * s
        c.setFont("Arial-Bold", 15); c.setFillColor("#111111" if BW else "#2C2C2A")
        c.drawString(40, H - 50, title)
        c.setFont(FONT, 9.5); c.setFillColor("#444444" if BW else "#5F5E5A")
        c.drawString(40, H - 66, sub)
        renderPDF.draw(d, c, 40, H - 90 - dh)
        c.setFont(FONT, 8); c.setFillColor("#777777" if BW else "#888780")
        c.drawString(40, 30, "CBDOO top room · TR-6 · 2026-08-15 · " + name.replace(".svg", ""))
        c.showPage()
    c.save()
    print("wrote", out_pdf)


if __name__ == "__main__":
    main()
