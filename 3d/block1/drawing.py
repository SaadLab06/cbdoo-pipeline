"""A3 general-arrangement sheet — built to be READ, not decoded.

Design rules, after the first version came back as unreadable:
  * every item is labelled in words on the drawing. No balloon-number puzzles.
  * bought kit is filled blue, shop-built grey, so you can see at a glance what
    you order and what you make.
  * the pouch's path is drawn as a bold green line, because "how does it get
    from A to B" is the first question anyone asks.
  * line weights 0.35-0.7 and text 2.8-4.2 mm, so it survives a screen and a
    black-and-white print.
  * the parts list lives in the blueprint, not on the drawing. A drawing
    crammed with a BOM is why nobody reads the drawing.

Nothing about this file is block-specific: the geometry, the labels and the
dimensions all come out of params.json through the block's own loader. Change
the import on the next line and it draws a different block.

    python drawing.py   ->  <assembly>_GA.svg
"""
import base64
from b1params import load, check, HERE

W, H = 420, 297               # A3 landscape
P = load()
check(P)
D, M, B = P["dims"], P["meta"], P["_b"]
BLD = P["_line"]["building"]
out = []

LX0, LX1 = 22, 268            # left column (drawing)
RX0, RX1 = 276, 409           # right column (narrative)

ZX0, ZX1 = B["zone"]["x0"], B["zone"]["x1"]
ZY0, ZY1 = B["zone"]["y0"], B["zone"]["y1"]
S = (LX1 - LX0) / (ZX1 - ZX0)          # as big as the left column allows


def add(s):
    out.append(s)


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rect(x, y, w, h, cls="solid", extra=""):
    add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
        f'class="{cls}" {extra}/>')


def line(x1, y1, x2, y2, cls="solid"):
    add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" class="{cls}"/>')


def circ(cx, cy, r, cls="solid"):
    add(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" class="{cls}"/>')


def text(x, y, t, size=2.9, cls="txt", anchor="start", extra=""):
    add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" class="{cls}" '
        f'text-anchor="{anchor}" {extra}>{esc(t)}</text>')


def wrap(body, width):
    words, lines_, cur = body.split(), [], ""
    for wd in words:
        if len(cur) + len(wd) + 1 > width:
            lines_.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    lines_.append(cur)
    return lines_


class View:
    """Model space -> paper space. oy is the TOP of the view; +y model is UP."""

    def __init__(self, ox, oy, span_b, s):
        self.ox, self.oy, self.sb, self.s = ox, oy, span_b, s

    def __call__(self, a, b):
        return self.ox + a * self.s, self.oy + (self.sb - b) * self.s


PLAN_TOP = 48
PLAN = View(LX0 - ZX0 * S, PLAN_TOP, ZY1, S)
PLAN_BOT = PLAN_TOP + (ZY1 - ZY0) * S


def dim_h(v, a0, a1, b, label, off=0):
    x0, y0 = v(a0, b)
    x1, _ = v(a1, b)
    y = y0 + off
    line(x0, y0, x0, y, "thin")
    line(x1, y0, x1, y, "thin")
    add(f'<line x1="{x0:.2f}" y1="{y:.2f}" x2="{x1:.2f}" y2="{y:.2f}" '
        f'class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    text((x0 + x1) / 2, y - 1.4, label, 3.0, "dimtxt", "middle")


def dim_v(v, b0, b1, a, label, off=0):
    x0, y0 = v(a, b0)
    _, y1 = v(a, b1)
    x = x0 + off
    line(x0, y0, x, y0, "thin")
    line(x0, y1, x, y1, "thin")
    add(f'<line x1="{x:.2f}" y1="{y0:.2f}" x2="{x:.2f}" y2="{y1:.2f}" '
        f'class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    text(x + 1.6, (y0 + y1) / 2 + 1.0, label, 3.0, "dimtxt", "start")


CHW = 1.66          # mm per character at 3.0 mm type, measured on the rendered sheet


def label_band(items, y0, row_dy, up):
    """Lay a set of leader labels out in rows, nearest their own part.

    Hand-placed callouts were fine for one block; four blocks with a dozen
    parts each is how you get 'TRANSPORT BELT' printed on top of 'PADDLE RAIL'.
    Each label starts under its part and slides right only as far as the label
    before it forces it. When a row fills, a new row opens.
    """
    rows, used = [], []
    for cx, cy, lab in sorted(items, key=lambda t: t[0]):
        w = len(lab) * CHW
        r = 0
        while True:
            if r == len(rows):
                rows.append(LX0)
            x = min(max(cx - w / 2, rows[r], LX0), LX1 - w)
            if x >= rows[r]:
                break
            r += 1
        rows[r] = x + w + 4
        ty = y0 + r * row_dy
        text(x, ty, lab, 3.0, "calltxt", "start")
        line(cx, cy, x + w / 2, ty + (1.0 if up else -2.4), "leader")
        circ(cx, cy, 0.7, "leaderdot")
        used.append(ty)
    return (min(used) if up else max(used)) if used else y0


# ================================================================== plan
def plan():
    text(LX0, 22, f'PLAN — {M["block"]} AS INSTALLED', 4.2, "vtitle")
    text(LX1, 22, f'scale 1:{round(1 / S)}   ·   mm', 2.9, "note", "end")

    x0, y0 = PLAN(ZX0, ZY0)
    x1, y1 = PLAN(ZX1, ZY1)
    rect(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0), "zone")

    labels = []
    for r in P["plan"]:
        a0, b0, a1, b1 = r["r"]
        for i in range(r.get("n", 1)):
            sx = i * r.get("dx", 0)
            px0, py0 = PLAN(a0 + sx, b0)
            px1, py1 = PLAN(a1 + sx, b1)
            rect(min(px0, px1), min(py0, py1), abs(px1 - px0), abs(py1 - py0), r["cls"])
        if r.get("label"):
            span = (r.get("n", 1) - 1) * r.get("dx", 0)
            labels.append(PLAN((a0 + a1 + span) / 2, (b0 + b1) / 2) + (r["label"],))

    d = " ".join(("M" if i == 0 else "L") + f"{PLAN(*p)[0]:.2f},{PLAN(*p)[1]:.2f}"
                 for i, p in enumerate(P["flow"]))
    add(f'<path d="{d}" class="flow" marker-end="url(#f)"/>')

    for i, (a0, a1, lab) in enumerate(P["ga_dim_h"]):
        dim_h(PLAN, a0, a1, ZY0, lab, off=8 + i * 8)
    for b0, b1, lab in P["ga_dim_v"]:
        dim_v(PLAN, b0, b1, ZX1, lab, off=6)

    # split the callouts above and below the plan, alternating along X so the
    # two bands stay roughly the same length
    top = sorted(labels, key=lambda t: t[0])[0::2]
    bot = sorted(labels, key=lambda t: t[0])[1::2]
    label_band(top, PLAN_TOP - 5, -4.4, up=True)
    y = PLAN_BOT + 8 + len(P["ga_dim_h"]) * 8
    return label_band(bot, y, 4.4, up=False) + 6


# ================================================================== heights
def heights(y):
    """The Z heights that decide whether an operator can work here."""
    x, w = LX0, 176
    text(x, y, "HEIGHTS — SECTION THROUGH THE BLOCK", 4.2, "vtitle")
    sc = 52 / BLD["height"]                       # 52 mm of paper = 3000 mm of room
    top = y + 5
    base = top + 52
    rect(x, top, w, 52, "room")
    text(x + 2, top + 4.0, f'CEILING {BLD["height"]}', 2.8, "th")
    text(x + 2, base - 1.6, "FLOOR", 2.8, "th")
    seen = []
    for lab, val in P["heights"]:
        z = int(val)
        yy = base - z * sc
        # two heights 12 mm apart cannot be told apart at this scale — stack the
        # labels instead of overprinting them
        while any(abs(yy - s) < 3.4 for s in seen):
            yy -= 3.4
        seen.append(yy)
        line(x, base - z * sc, x + w - 58, base - z * sc, "hline")
        line(x + w - 58, base - z * sc, x + w - 55, yy, "thin")
        text(x + w - 53, yy + 1.1, f'{lab}  {val}', 2.8, "note")
    return base + 6


# ================================================================== tables
def kv_table(x, y, w, title, rows, kw=52):
    text(x, y, title, 4.2, "vtitle")
    yy = y + 5
    for i, (k, v) in enumerate(rows):
        if i % 2 == 0:
            rect(x, yy - 3.4, w, 5.0, "band")
        text(x + 1.5, yy, k, 2.8, "th")
        text(x + kw, yy, v, 2.8, "td")
        yy += 5.0
    return yy + 3


def footprint_rows():
    d = D
    return [
        ("Envelope W x D x H", f'{d["env_x1"]} x {d["env_depth"]} x {d["env_h"]} mm'),
        ("Floor area", f'{d["area_m2"]} m2 of the {BLD["length"] * BLD["width"] / 1e6:.0f} m2 room'),
        ("Working height", f'{d["bench_h"]} mm worktop'),
        ("Row / wall", f'row {d["row"]}, hard against the {d["wall"]} wall'),
        ("Origin in the room", f'x {d["origin_x"]}, y {d["origin_y"]} mm'),
        ("Occupies", f'x {d["abs_x0"]}..{d["abs_x1"]}, y {d["abs_y0"]}..{d["abs_y1"]} mm'),
        ("Operator clearance", f'{d["walkway"]} mm central walkway on the open face'),
        ("Aisle to the next block", f'{d["aisle"]} mm in row {d["row"]}'),
    ]


# ================================================================== right column
def legend(y):
    text(RX0, y, "KEY", 3.6, "vtitle")
    items = [("bought", "Bought in — order it"), ("made", "Shop-built — make it"),
             ("belt", "Belt / conveyor"), ("rail", "Linear axis"),
             ("zone", "Safety zone marking")]
    for i, (cls, lab) in enumerate(items):
        yy = y + 4 + (i % 3) * 6.0
        xx = RX0 + (i // 3) * 68
        rect(xx, yy, 8, 4.2, cls)
        text(xx + 11, yy + 3.5, lab, 2.8, "td")
    x2 = RX0 + 68
    add(f'<path d="M{x2:.2f},{y + 18.4:.2f} L{x2 + 14:.2f},{y + 18.4:.2f}" '
        f'class="flow" marker-end="url(#f)"/>')
    text(x2 + 19, y + 19.5, "The pouch's path", 2.8, "td")
    return y + 26


def narrative(y):
    text(RX0, y, f'HOW A POUCH TRAVELS THROUGH {M["block"]}', 3.6, "vtitle")
    yy = y + 6
    for tag, head, body in P["schematic"]["ops"]:
        text(RX0, yy + 1.6, tag, 2.9, "flowtag")
        text(RX0 + 13, yy + 1.6, head, 2.9, "th")
        for k, ln in enumerate(wrap(body, 48)):
            text(RX0 + 13, yy + 5.2 + k * 3.4, ln, 2.8, "note")
        yy += 5.2 + len(wrap(body, 48)) * 3.4 + 1.4
    return yy


def fit_panel(y):
    depth, opp = D["env_depth"], D["opp_depth"]
    cl = BLD["wall_clearance"]
    walk = BLD["width"] - depth - opp - 2 * cl
    text(RX0, y, f'DOES IT FIT? — ACROSS THE {BLD["width"]} mm WIDTH', 3.6, "vtitle")
    w = RX1 - RX0
    sc = w / BLD["width"]
    yy = y + 5
    rect(RX0, yy, w, 17, "room")
    segs = [(cl, "walk", ""), (depth, "bought", f'{M["block"]}  {depth}'),
            (walk, "walkm", f'WALKWAY  {walk}'),
            (opp, "made", f'{D["opp_ids"]}  {opp}'), (cl, "walk", "")]
    cur = RX0
    for val, cls, lab in segs:
        rect(cur, yy, val * sc, 17, cls)
        if lab:
            text(cur + val * sc / 2, yy + 10.0, lab, 2.8, "th", "middle")
        cur += val * sc
    add(f'<line x1="{RX0:.2f}" y1="{yy + 25:.2f}" x2="{RX1:.2f}" y2="{yy + 25:.2f}" '
        f'class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    text((RX0 + RX1) / 2, yy + 23.6, f'{BLD["width"]} — measured warehouse',
         2.9, "dimtxt", "middle")
    for k, ln in enumerate(wrap(
            f'Yes. {M["block"]} takes {D["env_x1"]} mm of the {BLD["length"]} mm length '
            f'on the {D["wall"]} wall and {depth} mm of the width. The {D["opp_ids"]} row '
            f'faces it across the {walk} mm walkway.', 52)):
        text(RX0, yy + 31 + k * 3.4, ln, 2.8, "note")
    return yy + 31 + 3 * 3.4


def hero(y, h):
    img = HERE / "renders" / "hero.png"
    if not img.exists() or h < 12:
        return
    b64 = base64.b64encode(img.read_bytes()).decode()
    add(f'<image x="{RX0}" y="{y:.2f}" width="{RX1 - RX0}" height="{h:.2f}" '
        f'preserveAspectRatio="xMidYMid slice" '
        f'xlink:href="data:image/png;base64,{b64}"/>')
    rect(RX0, y, RX1 - RX0, h, "solid")


def title_block():
    x, y, w, h = RX0, 249, RX1 - RX0, 37
    rect(x, y, w, h, "tbl")
    line(x, y + 10, x + w, y + 10)
    line(x, y + 22, x + w, y + 22)
    line(x + 88, y + 10, x + 88, y + 22)
    line(x + 45, y + 22, x + 45, y + h)
    line(x + 90, y + 22, x + 90, y + h)
    text(x + 2.5, y + 6.8, M["project"], 3.1, "th")
    text(x + w - 2.5, y + 6.8, "GENERAL ARRANGEMENT", 2.7, "th", "end")
    text(x + 2.5, y + 18.5, f'{M["assembly"]} — {M["title"]}', 3.1, "tbig")
    text(x + 91, y + 15, "REV", 2.2, "tlab")
    text(x + 91, y + 20, M["rev"], 3.2, "tval")
    for i, (lab, val) in enumerate([("DRAWN", M["drawn_by"]), ("DATE", M["date"]),
                                    ("STATUS", "FOR BUILD")]):
        cx = x + 2.5 + i * 45
        text(cx, y + 28, lab, 2.2, "tlab")
        text(cx, y + 33.5, val, 2.8, "tval")


CSS = """
text { font-family:'Helvetica Neue',Arial,sans-serif; fill:#111; }
.solid  { fill:none; stroke:#111; stroke-width:0.6; }
.thin   { fill:none; stroke:#555; stroke-width:0.22; }
.bought { fill:#cfe0f2; stroke:#0b4f9e; stroke-width:0.45; }
.made   { fill:#eceff2; stroke:#333;    stroke-width:0.45; }
.belt   { fill:#5a6472; stroke:#222;    stroke-width:0.4; }
.rail   { fill:#f2c9c3; stroke:#c0392b; stroke-width:0.45; }
.under  { fill:none;    stroke:#12873f; stroke-width:0.6; stroke-dasharray:3.4 2; }
.zone   { fill:none;    stroke:#d9a400; stroke-width:0.7; stroke-dasharray:5 2.6; }
.room   { fill:#fafbfc; stroke:#111;    stroke-width:0.6; }
.walk   { fill:#e6e2d2; stroke:#111;    stroke-width:0.3; }
.walkm  { fill:#eaf1fa; stroke:#111;    stroke-width:0.3; }
.band   { fill:#f3f6f9; stroke:none; }
.hline  { fill:none; stroke:#0b4f9e; stroke-width:0.4; stroke-dasharray:3 1.6; }
.flow   { fill:none; stroke:#12873f; stroke-width:1.4; stroke-linejoin:round;
          stroke-linecap:round; opacity:0.9; }
.dim    { fill:none; stroke:#0b4f9e; stroke-width:0.3; }
.leader { fill:none; stroke:#0b4f9e; stroke-width:0.3; }
.leaderdot { fill:#0b4f9e; stroke:none; }
.dimtxt { fill:#0b4f9e; font-weight:600; }
.calltxt{ fill:#0b2d52; font-weight:700; }
.flowtag{ fill:#12873f; font-weight:700; }
.vtitle { fill:#111; font-weight:700; letter-spacing:0.7px; }
.note   { fill:#444; }
.warn   { fill:#b3540f; font-weight:600; }
.tbl    { fill:none; stroke:#111; stroke-width:0.6; }
.th     { font-weight:700; }
.td     { fill:#111; }
.tlab   { fill:#777; letter-spacing:0.5px; }
.tval   { fill:#111; font-weight:600; }
.tbig   { font-weight:700; }
line    { stroke:#111; stroke-width:0.4; }
"""


def build():
    add(f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">')
    add(f'<defs><style>{CSS}</style>'
        f'<marker id="a" markerWidth="8" markerHeight="8" refX="6.4" refY="2.2" '
        f'orient="auto"><path d="M0,0 L7,2.2 L0,4.4 z" fill="#0b4f9e"/></marker>'
        f'<marker id="f" markerWidth="6" markerHeight="6" refX="3.4" refY="2.4" '
        f'orient="auto"><path d="M0,0 L5.4,2.4 L0,4.8 z" fill="#12873f"/></marker>'
        f'</defs>')
    rect(0, 0, W, H, "", 'fill="#fff"')
    rect(8, 8, W - 16, H - 16, "solid")

    y = heights(max(plan(), 128))
    kv_table(LX0, y + 6, LX1 - LX0, "FOOTPRINT AND POSITION", footprint_rows(), kw=56)

    ry = legend(34)
    ry = narrative(ry + 4)
    ry = fit_panel(ry + 4)
    hero(ry + 4, 243 - ry - 4)
    title_block()
    add("</svg>")

    path = HERE / f'{M["assembly"]}_GA.svg'
    path.write_text("\n".join(out), encoding="utf-8")
    return path


def demo():
    p = build()
    svg = p.read_text(encoding="utf-8")
    for v in (D["env_x1"], D["env_depth"], D["bench_h"], D["abs_x0"], D["abs_x1"],
              D["walkway"], BLD["width"]):
        assert str(int(v)) in svg, f"dimension {v} never reached the sheet"
    labels = sum(1 for r in P["plan"] if r.get("label"))
    assert svg.count('class="calltxt"') >= labels, "labels missing from the plan"
    assert 'class="flow"' in svg, "the pouch path is not drawn"
    print(f'OK  {p.name}  |  {labels} labelled items  |  scale 1:{round(1 / S)}  |  '
          f'{len(svg.encode()) // 1024} KB')


if __name__ == "__main__":
    demo()
