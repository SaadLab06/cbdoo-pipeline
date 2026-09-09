"""Dimensioned A3 general-arrangement drawing for CV-100, generated from params.json.

Every dimension printed on this sheet is read from the same file the 3D model
reads. The sheet cannot disagree with the model.

    python drawing.py   ->  CV-100_GA.svg
"""
import base64, pathlib, textwrap
from cvparams import load, HERE

S = 0.1                      # scale 1:10  (model mm -> paper mm)
W, H = 420, 297              # A3 landscape
P = load()
D, M = P["dims"], P["meta"]
out = []


# ------------------------------------------------------------------ helpers
def add(s): out.append(s)


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rect(x, y, w, h, cls="solid", extra=""):
    add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" class="{cls}" {extra}/>')


def line(x1, y1, x2, y2, cls="solid"):
    add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" class="{cls}"/>')


def circ(cx, cy, r, cls="solid"):
    add(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" class="{cls}"/>')


def text(x, y, t, size=2.6, cls="txt", anchor="start", extra=""):
    add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" class="{cls}" '
        f'text-anchor="{anchor}" {extra}>{esc(t)}</text>')


# ---- projections: model space -> paper space, one per view -----------------
class View:
    def __init__(self, ox, oy, ax, ay, flip_a=False, flip_b=False, span_a=0, span_b=0):
        self.ox, self.oy, self.ax, self.ay = ox, oy, ax, ay
        self.fa, self.fb, self.sa, self.sb = flip_a, flip_b, span_a, span_b

    def __call__(self, a, b):
        pa = (self.sa - a) if self.fa else a
        pb = (self.sb - b) if self.fb else b
        return self.ox + pa * S, self.oy + pb * S

    def box(self, a0, b0, a1, b1, cls="solid"):
        x0, y0 = self(a0, b0); x1, y1 = self(a1, b1)
        rect(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0), cls)


L, TOB, EX = D["length"], D["top_of_belt"], D["extrusion"]
PLAN  = View(40, 40, "x", "y", flip_b=True, span_b=D["rail_y"])        # (x, y)
FRONT = View(40, 102, "x", "z", flip_b=True, span_b=TOB)               # (x, z)
END   = View(178, 102, "y", "z", flip_a=True, flip_b=True,
             span_a=D["rail_y"], span_b=TOB)                           # (y, z)


# ---- dimension line with ISO arrows ---------------------------------------
def dim_h(v, a0, a1, b, label, off=0, above=True):
    x0, y0 = v(a0, b); x1, _ = v(a1, b)
    y = y0 + off
    line(x0, y0, x0, y, "thin"); line(x1, y0, x1, y, "thin")
    add(f'<line x1="{x0:.2f}" y1="{y:.2f}" x2="{x1:.2f}" y2="{y:.2f}" '
        f'class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    text((x0 + x1) / 2, y - 1.2 if above else y + 3.0, label, 2.7, "dimtxt", "middle")


def dim_v(v, b0, b1, a, label, off=0, left=True):
    x0, y0 = v(a, b0); _, y1 = v(a, b1)
    x = x0 + off
    line(x0, y0, x, y0, "thin"); line(x0, y1, x, y1, "thin")
    add(f'<line x1="{x:.2f}" y1="{y0:.2f}" x2="{x:.2f}" y2="{y1:.2f}" '
        f'class="dim" marker-start="url(#a)" marker-end="url(#a)"/>')
    text(x - 1.4 if left else x + 1.4, (y0 + y1) / 2 + 0.9, label, 2.7, "dimtxt",
         "end" if left else "start")


def balloon(x, y, n, tx, ty):
    line(tx, ty, x, y, "leader")
    circ(x, y, 3.1, "balloon")
    text(x, y + 1.0, n, 2.7, "balloontxt", "middle")


# ================================================================== views
def front_elevation():
    text(FRONT.ox, FRONT.oy - 6, "FRONT ELEVATION", 3.4, "vtitle")
    rz0, rz1 = D["rail_bot_z"], D["rail_top_z"]
    FRONT.box(0, rz0, L, rz1)                                   # side rail
    for x in (D["leg_inset"], L - D["leg_inset"]):              # legs + feet
        FRONT.box(x - EX / 2, D["foot_h"], x + EX / 2, rz0)
        FRONT.box(x - 30, 0, x + 30, 10)
        FRONT.box(x - 4, 10, x + 4, D["foot_h"])
    for x in D["roller_x"]:                                     # rollers
        cx, cy = FRONT(x, D["roller_axis_z"])
        circ(cx, cy, D["roller_r"] * S)
        line(cx - 3, cy, cx + 3, cy, "centre"); line(cx, cy - 3, cx, cy + 3, "centre")
    x0, _ = FRONT(D["roller_x"][0], 0); x1, _ = FRONT(D["roller_x"][1], 0)
    _, yt = FRONT(0, TOB); _, yb = FRONT(0, D["roller_axis_z"] - D["roller_r"] - D["belt_thk"])
    line(x0, yt, x1, yt); line(x0, yb, x1, yb)                  # belt runs
    FRONT.box(0, TOB - 2, L, TOB + D["guide_height"])           # side guide
    FRONT.box(-10, D["roller_axis_z"] - 70, -4, D["roller_axis_z"] + 70)   # motor plate
    FRONT.box(-88, D["roller_axis_z"] - 28, -10, D["roller_axis_z"] + 28)  # motor

    dim_h(FRONT, 0, L, 0, f'{L}', off=14)
    dim_h(FRONT, 0, D["leg_inset"], 0, f'{D["leg_inset"]}', off=7)
    dim_h(FRONT, D["roller_x"][0], D["roller_x"][1],
          D["roller_axis_z"], f'{D["roller_x"][1] - D["roller_x"][0]}', off=-16)
    dim_v(FRONT, 0, TOB, L, f'{TOB}', off=13, left=False)
    dim_v(FRONT, D["rail_bot_z"], D["rail_top_z"], 0, f'{EX}', off=-7)

    balloon(*(v + d for v, d in zip(FRONT(300, D["rail_bot_z"]), (24, 17))), 1,
            *FRONT(300, D["rail_bot_z"]))
    balloon(*(v + d for v, d in zip(FRONT(D["leg_inset"], 420), (-13, 0))), 3,
            *FRONT(D["leg_inset"] - EX / 2, 420))
    balloon(*(v + d for v, d in zip(FRONT(D["roller_x"][1], D["roller_axis_z"]), (11, -9))), 4,
            *FRONT(D["roller_x"][1], D["roller_axis_z"]))
    balloon(*(v + d for v, d in zip(FRONT(700, TOB), (0, -15))), 6, *FRONT(700, TOB + 15))
    balloon(*(v + d for v, d in zip(FRONT(-50, D["roller_axis_z"]), (-6, -14))), 8,
            *FRONT(-50, D["roller_axis_z"]))
    balloon(*(v + d for v, d in zip(FRONT(D["leg_inset"], 0), (-14, 2))), 10,
            *FRONT(D["leg_inset"] - 20, 5))


def end_elevation():
    text(END.ox - 8, END.oy - 6, "END ELEVATION", 3.4, "vtitle")
    ry, rz0, rz1 = D["rail_y"], D["rail_bot_z"], D["rail_top_z"]
    for s in (-1, 1):
        END.box(s * ry - EX / 2, rz0, s * ry + EX / 2, rz1)          # rails
        END.box(s * ry - EX / 2, D["foot_h"], s * ry + EX / 2, rz0)  # legs
        END.box(s * ry - 30, 0, s * ry + 30, 10)                     # feet
        END.box(s * D["guide_y"] - 5, TOB - 2, s * D["guide_y"] + 5, TOB + D["guide_height"])
    END.box(-D["cross_len"] / 2, rz0, D["cross_len"] / 2, rz1, "hidden")   # cross member
    cx, cy = END(0, D["roller_axis_z"])
    rect(cx - D["roller_face"] / 2 * S, cy - D["roller_r"] * S,
         D["roller_face"] * S, D["roller_dia"] * S)                        # roller
    END.box(-D["belt_width"] / 2, TOB - D["belt_thk"], D["belt_width"] / 2, TOB)
    line(cx, cy - 9, cx, cy + 9, "centre")

    dim_h(END, -ry, ry, 0, f'{D["side_rail_gap"]}', off=14)
    dim_h(END, -D["belt_width"] / 2, D["belt_width"] / 2, TOB,
          f'{D["belt_width"]}', off=-15)
    dim_h(END, -D["guide_y"], D["guide_y"], TOB + D["guide_height"],
          f'{D["roller_face"]}', off=-8)
    dim_v(END, 0, TOB, ry + EX / 2, f'{TOB}', off=12, left=False)


def plan():
    text(PLAN.ox, PLAN.oy - 6, "PLAN", 3.4, "vtitle")
    ry = D["rail_y"]
    for s in (-1, 1):
        PLAN.box(0, s * ry - EX / 2, L, s * ry + EX / 2)                    # rails
        PLAN.box(0, s * D["guide_y"] - 5, L, s * D["guide_y"] + 5)          # guides
    for x in (D["leg_inset"], L - D["leg_inset"]):
        PLAN.box(x - EX / 2, -D["cross_len"] / 2, x + EX / 2,
                 D["cross_len"] / 2, "hidden")                              # cross members
        for s in (-1, 1):
            PLAN.box(x - EX / 2, s * ry - EX / 2, x + EX / 2, s * ry + EX / 2, "hidden")
    PLAN.box(D["roller_x"][0], -D["belt_width"] / 2,
             D["roller_x"][1], D["belt_width"] / 2)                         # belt
    for x in D["roller_x"]:
        PLAN.box(x - D["roller_r"], -D["roller_face"] / 2,
                 x + D["roller_r"], D["roller_face"] / 2)
    x0, y0 = PLAN(0, 0); x1, _ = PLAN(L, 0)
    line(x0 - 5, y0, x1 + 5, y0, "centre")

    dim_h(PLAN, 0, L, -ry, f'{L}', off=13)
    dim_v(PLAN, -ry, ry, L, f'{D["side_rail_gap"]}', off=10, left=False)
    dim_v(PLAN, -D["belt_width"] / 2, D["belt_width"] / 2, 0,
          f'{D["belt_width"]}', off=-9)
    balloon(*(v + d for v, d in zip(PLAN(500, ry), (0, -11))), 2, *PLAN(500, 0))
    balloon(*(v + d for v, d in zip(PLAN(D["roller_x"][0], 0), (-13, 0))), 5,
            *PLAN(D["roller_x"][0] + 90, 0))


# ================================================================== sheet
def bom():
    x, y, w = 236, 34, 174
    cols = [0, 11, 88, 121, 143, 158, 174]
    text(x, y - 2.5, "PARTS LIST", 3.4, "vtitle")
    rect(x, y, w, 7.5, "tblhead")
    for i, (h, a) in enumerate([("ITEM", "start"), ("DESCRIPTION", "start"),
                                ("SPEC / MATERIAL", "start"), ("SUPPLIER", "start"),
                                ("QTY", "middle"), ("EUR", "end")]):
        cx = x + cols[i] + (1.5 if a == "start" else (cols[i + 1] - cols[i]) / 2
                            if a == "middle" else cols[i + 1] - cols[i] - 1.5)
        text(cx, y + 5.2, h, 2.5, "th", a)
    ry = y + 7.5
    for p in P["parts"]:
        rect(x, ry, w, 9.4, "tblrow")
        text(x + cols[0] + 5.5, ry + 4.0, p["item"], 2.6, "td", "middle")
        text(x + cols[1] + 1.5, ry + 3.7, p["name"][:46], 2.6, "td")
        text(x + cols[1] + 1.5, ry + 7.3, p["sku"] + "  —  " + p["material"][:34],
             2.15, "tdsub")
        wrapped = textwrap.wrap(p["spec"], 27)[:2]
        for k, ln in enumerate(wrapped):
            text(x + cols[2] + 1.5, ry + 3.7 + k * 3.6, ln, 2.2, "tdsub")
        text(x + cols[3] + 1.5, ry + 5.4, p["supplier"], 2.4, "td")
        text(x + cols[4] + 7.5, ry + 5.4, p["qty"], 2.7, "td", "middle")
        text(x + cols[6] - 1.5, ry + 5.4, f'{p["line_eur"]:.2f}', 2.6, "td", "end")
        ry += 9.4
    rect(x, ry, w, 8, "tblhead")
    text(x + cols[3] + 1.5, ry + 5.4, "MODULE TOTAL, EX VAT", 2.6, "th")
    text(x + cols[6] - 1.5, ry + 5.4, f'EUR {P["total_eur"]:.2f}', 3.0, "th", "end")
    for c in cols[1:-1]:
        line(x + c, y, x + c, ry + 8, "thin")
    return ry + 8


def title_block():
    x, y, w, h = 236, 236, 174, 51
    rect(x, y, w, h, "tbl")
    line(x, y + 13, x + w, y + 13); line(x, y + 27, x + w, y + 27)
    line(x, y + 39, x + w, y + 39)
    line(x + 112, y + 13, x + 112, y + 39); line(x + 143, y + 13, x + 143, y + 39)
    line(x + 58, y + 39, x + 58, y + h); line(x + 116, y + 39, x + 116, y + h)

    text(x + 3, y + 6.2, M["project"], 3.3, "th")
    text(x + w - 3, y + 6.2, "GENERAL ARRANGEMENT", 2.7, "th", "end")
    text(x + 3, y + 20, f'{M["assembly"]}  —  {M["title"]}', 4.0, "tbig")
    text(x + 115, y + 18, "SCALE", 2.1, "tlab"); text(x + 115, y + 24, M["scale"], 3.0, "tval")
    text(x + 146, y + 18, "REV", 2.1, "tlab"); text(x + 146, y + 24, M["rev"], 3.0, "tval")
    text(x + 3, y + 32.5, "Projection: first angle   ·   Units: mm   ·   "
                          "General tol. ISO 2768-mK   ·   Extrusion cuts ±0.5",
         2.3, "note")
    text(x + 118, y + 32.5, f'SHEET {M["sheet"]}', 2.6, "th", "start")
    for i, (lab, val) in enumerate([("DRAWN", M["drawn_by"]), ("DATE", M["date"]),
                                    ("STATUS", "FOR REVIEW")]):
        cx = x + 3 + i * 58
        text(cx, y + 44, lab, 2.1, "tlab"); text(cx, y + 49, val, 2.7, "tval")


NOTES = [
    f'Top of belt {TOB} ± 1 mm, set with the levelling feet (item 10).',
    "All M5 fasteners torqued to 5 Nm. Frame to be squared before final torque.",
    "Belt tracking within 2 mm over 3 continuous revolutions.",
    "Deburr all extrusion cut ends. No sharp edges in the product zone.",
    "Belt and rollers are food-contact: EU 1935/2004 certificates to be filed.",
]


def notes():
    x, y = 15, 214
    text(x, y, "NOTES", 3.0, "vtitle")
    for i, n in enumerate(NOTES):
        text(x, y + 6 + i * 4.4, f"{i + 1}.", 2.4, "note")
        text(x + 5, y + 6 + i * 4.4, n, 2.4, "note")


def hero():
    """Embed the Blender render so the sheet and the visual never drift apart."""
    img = HERE / "renders" / "cv100_hero.png"
    if not img.exists():
        img = HERE / "renders" / "cv100_assembled.png"
    if not img.exists():
        return
    b64 = base64.b64encode(img.read_bytes()).decode()
    add(f'<image x="236" y="150" width="174" height="74" preserveAspectRatio="xMidYMid slice" '
        f'xlink:href="data:image/png;base64,{b64}"/>')
    rect(236, 150, 174, 74, "solid")
    text(238.5, 156.5, "REFERENCE VIEW — NOT TO SCALE", 2.3, "note",
         extra='fill="#e8ecf1"')


CSS = """
text { font-family: 'Helvetica Neue', Arial, sans-serif; fill:#111; }
.solid  { fill:none; stroke:#111; stroke-width:0.35; }
.thin   { fill:none; stroke:#111; stroke-width:0.13; }
.hidden { fill:none; stroke:#111; stroke-width:0.2; stroke-dasharray:1.6 1.1; }
.centre { fill:none; stroke:#c0392b; stroke-width:0.16; stroke-dasharray:4 1.2 0.9 1.2; }
.dim    { fill:none; stroke:#0b4f9e; stroke-width:0.18; }
.leader { fill:none; stroke:#0b4f9e; stroke-width:0.18; }
.balloon{ fill:#fff; stroke:#0b4f9e; stroke-width:0.32; }
.balloontxt { fill:#0b4f9e; font-weight:700; }
.dimtxt { fill:#0b4f9e; }
.vtitle { fill:#111; font-weight:700; letter-spacing:0.6px; }
.note   { fill:#555; }
.tbl    { fill:none; stroke:#111; stroke-width:0.35; }
.tblhead{ fill:#e8ecf1; stroke:#111; stroke-width:0.28; }
.tblrow { fill:#fff; stroke:#111; stroke-width:0.13; }
.th     { font-weight:700; }
.td     { fill:#111; }
.tdsub  { fill:#5a5f66; }
.tlab   { fill:#777; letter-spacing:0.5px; }
.tval   { fill:#111; font-weight:600; }
.tbig   { font-weight:700; }
line    { stroke:#111; stroke-width:0.28; }
"""


def build():
    add(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">')
    add(f'<defs><style>{CSS}</style>'
        f'<marker id="a" markerWidth="7" markerHeight="7" refX="6.2" refY="2" orient="auto">'
        f'<path d="M0,0 L6.6,2 L0,4 z" fill="#0b4f9e"/></marker></defs>')
    rect(0, 0, W, H, "", 'fill="#fff"')
    rect(8, 8, W - 16, H - 16, "solid")
    rect(11, 11, W - 22, H - 22, "thin")

    front_elevation(); end_elevation(); plan()
    bom(); notes(); title_block(); hero()
    add("</svg>")

    p = HERE / "CV-100_GA.svg"
    p.write_text("\n".join(out), encoding="utf-8")
    return p


def demo():
    """Sheet must print the same numbers the model was built from."""
    svg = build().read_text(encoding="utf-8")
    for v in (D["length"], D["top_of_belt"], D["side_rail_gap"], D["belt_width"]):
        assert f'>{int(v)}<' in svg, f"dimension {v} missing from sheet"
    assert f'EUR {P["total_eur"]:.2f}' in svg
    assert str(D["leg_len"]) in svg, "derived leg length never reached the parts list"
    print(f"OK  CV-100_GA.svg  |  {len(P['parts'])} BOM lines  |  EUR {P['total_eur']:.2f}")


if __name__ == "__main__":
    demo()
