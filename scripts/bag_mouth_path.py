"""Bag-mouth orientation check, top view of the top room, bag drawn at every stage.

Two panels, same room, same parts (geometry from tr7_room_sketch.py):
  LEFT  = as the docs are today: bag mouth toward the FAR wall (+v)
  RIGHT = as Saad described 2026-08-18: mouth toward the wall BEHIND the worker (-v)
The mouth is the thick red edge of every bag. Answers: where does the mouth end up
at the FR-900, and what does P1 push on.

Writes ../svg/Bag_Mouth_Path.svg and ../png/Bag_Mouth_Path.png
Run:  python scripts/bag_mouth_path.py
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.join(HERE, "..", "svg", "Bag_Mouth_Path.svg")
PNG = os.path.join(HERE, "..", "png", "Bag_Mouth_Path.png")

# ---------------------------------------------------------------- room geometry (mm), from tr7_room_sketch.py
ROOM_W, ROOM_L = 4000, 5000            # u across (left wall 0), v along (entry wall 0, far wall 5000)
BAG_W, BAG_L = 130, 225                # 20 g bag flat: across / along (bottom -> mouth)
BELTS = [(2130, 100, 2730, 2550), (2760, 100, 3360, 2550)]      # TWO buffer belts (2026-08-18), 4 lanes each
BELT3 = (3390, 100, 3990, 2550)                                   # dropped, drawn dashed
CROSS = (380, 2600, 3990, 2900)        # main belt, runs toward u = 0, end stop at u 380
P1 = (440, 2420, 570, 2590)            # pushes +v, belt end -> slope 1 -> pan
PAN = (380, 3040, 630, 3290)           # balance plate
PLATE = (680, 3040, 1060, 3290)        # slope 2 / sealer pan, P3 pushes +u along it
CONV = (1060, 3075, 1910, 3255)        # FR-900 belt, AISLE side, bag travels +u
HEAD = (1060, 3255, 1760, 3505)        # FR-900 head + bands, TABLE side  -> band line = v 3255
SIDE_TABLE = (1060, 3015, 1710, 3075)  # dead plate under the aisle-side overhang
NOSE_U = 1910
BUCKET = (1900, 3035, 2100, 3295)
TABLE = (185, 3465, 3815, 4715)
DOOR = (150, 950)                      # stair opening on the entry wall
LOAD = (1900, 200)                     # worker
CABINET = (0, 1800, 120, 2400)
PC = (30, 1150, 430, 1650)

# ---------------------------------------------------------------- drawing frame
S = 0.155                              # px per mm
PW, PH = int(ROOM_W * S), int(ROOM_L * S)   # panel size 620 x 775
GAP, LM, TM = 70, 30, 96
W = LM * 2 + PW * 2 + GAP
H = TM + PH + 190

BLACK, GREY, LG, RED, BLUE, GREEN, AMBER = "#1f2833", "#616e7c", "#c9d1d8", "#d0342c", "#1d5fa8", "#1f8a4c", "#c77700"
o = []


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Panel:
    def __init__(self, ox, mouth_dir, title, subtitle):
        self.ox, self.md = ox, mouth_dir      # md = +1 (far wall) or -1 (entry wall)
        self.title, self.sub = title, subtitle
        self.bags = []

    def x(self, u): return self.ox + u * S
    def y(self, v): return TM + v * S       # v = 0 at the top: entry wall at the top of the image

    def rect(self, r, stroke=BLACK, sw=1.2, fill="none", dash=None, rx=0):
        u0, v0, u1, v1 = r
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o.append(f'<rect x="{self.x(u0):.1f}" y="{self.y(v0):.1f}" width="{(u1-u0)*S:.1f}" height="{(v1-v0)*S:.1f}" '
                 f'rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def text(self, u, v, t, col=BLACK, sz=9, anchor="start", bold=False, rot=0):
        w = ' font-weight="bold"' if bold else ""
        r = f' transform="rotate({rot} {self.x(u):.1f} {self.y(v):.1f})"' if rot else ""
        o.append(f'<text x="{self.x(u):.1f}" y="{self.y(v):.1f}" font-size="{sz}" fill="{col}" text-anchor="{anchor}"{w}{r}>{esc(t)}</text>')

    def arrow(self, u0, v0, u1, v1, col=BLACK, sw=1.4, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o.append(f'<line x1="{self.x(u0):.1f}" y1="{self.y(v0):.1f}" x2="{self.x(u1):.1f}" y2="{self.y(v1):.1f}" '
                 f'stroke="{col}" stroke-width="{sw}"{d} marker-end="url(#ah-{col[1:]})"/>')

    def bag(self, u0, v0, label="", note="", note_col=GREY, warn=False):
        """flat bag 130 x 225 with the lower-left corner at (u0, v0); mouth = the +v edge (md=+1) or the -v edge (md=-1)"""
        u1, v1 = u0 + BAG_W, v0 + BAG_L
        self.bags.append((u0, v0, u1, v1))
        self.rect((u0, v0, u1, v1), BLACK, 1.1, "#ffffff")
        vm = v1 if self.md > 0 else v0
        o.append(f'<line x1="{self.x(u0):.1f}" y1="{self.y(vm):.1f}" x2="{self.x(u1):.1f}" y2="{self.y(vm):.1f}" '
                 f'stroke="{RED}" stroke-width="3.2"/>')
        # a small dot near the bottom = the product sits at the bottom
        vb = v0 if self.md > 0 else v1
        vd = vb + 35 * self.md
        o.append(f'<circle cx="{self.x((u0+u1)/2):.1f}" cy="{self.y(vd):.1f}" r="2.2" fill="{GREY}"/>')
        if label:
            o.append(f'<circle cx="{self.x(u0-45):.1f}" cy="{self.y(v0+BAG_L/2):.1f}" r="7.5" fill="{BLUE}"/>')
            o.append(f'<text x="{self.x(u0-45):.1f}" y="{self.y(v0+BAG_L/2)+3.2:.1f}" font-size="8.5" fill="#fff" '
                     f'text-anchor="middle" font-weight="bold">{label}</text>')
        if note:
            self.text(u1 + 40, v0 + BAG_L / 2 + 15, note, note_col, 8, bold=warn)

    def draw(self):
        p = self
        # title
        o.append(f'<text x="{p.x(0):.1f}" y="{TM-40}" font-size="13" font-weight="bold" fill="{BLACK}">{esc(p.title)}</text>')
        o.append(f'<text x="{p.x(0):.1f}" y="{TM-24}" font-size="9.5" fill="{GREY}">{esc(p.sub)}</text>')
        # room + walls
        p.rect((0, 0, ROOM_W, ROOM_L), BLACK, 2.0, "#fbfbfc")
        p.text(ROOM_W / 2, -8, "ENTRY WALL  (the wall behind the worker, stair opening top-left)", GREY, 8.5, "middle")
        p.text(ROOM_W / 2, ROOM_L + 12, "FAR WALL", GREY, 8.5, "middle")
        p.text(-8, ROOM_L / 2, "LEFT WALL", GREY, 8.5, "middle", rot=-90)
        p.text(ROOM_W + 10, ROOM_L / 2, "RIGHT WALL", GREY, 8.5, "middle", rot=90)
        # stair opening
        o.append(f'<line x1="{p.x(DOOR[0]):.1f}" y1="{p.y(0):.1f}" x2="{p.x(DOOR[1]):.1f}" y2="{p.y(0):.1f}" stroke="#fbfbfc" stroke-width="3"/>')
        p.text((DOOR[0]+DOOR[1])/2, 70, "stairs", GREY, 7.5, "middle")
        # cabinet, PC
        p.rect(CABINET, GREY, 0.8, "#eef1f4"); p.text(CABINET[2] + 15, CABINET[1] + 300, "cabinet", GREY, 7.5)
        p.rect(PC, GREY, 0.8, "#eef1f4"); p.text(PC[0] + 60, PC[1] + 250, "PC", GREY, 7.5)
        # buffer belts
        for i, b in enumerate(BELTS):
            p.rect(b, BLACK, 1.2, "#eef4fb")
            for k in range(1, 4):   # lane dividers
                u = b[0] + k * 150
                o.append(f'<line x1="{p.x(u):.1f}" y1="{p.y(b[1]):.1f}" x2="{p.x(u):.1f}" y2="{p.y(b[3]):.1f}" stroke="{LG}" stroke-width="0.7"/>')
            p.text(b[0] + 300, b[1] + 1500, f"BUFFER BELT {i+1}", BLACK, 8, "middle", bold=True, rot=-90)
            p.arrow(b[0] + 300, b[1] + 1650, b[0] + 300, b[1] + 2050, BLUE, 1.2)
            p.text(b[0] + 300 + 60, b[1] + 1900, "belt runs", BLUE, 7, rot=-90)
        p.rect(BELT3, GREY, 0.8, "none", dash="4 3")
        p.text(BELT3[0] + 300, BELT3[1] + 1400, "belt 3 - dropped 08-18", GREY, 7.5, "middle", rot=-90)
        # main belt
        p.rect(CROSS, BLACK, 1.2, "#eef4fb")
        p.text(2300, CROSS[3] - 100, "MAIN BELT  runs this way ->  (toward u = 0)", BLACK, 8, bold=True)
        p.arrow(2250, CROSS[1] + 150, 1750, CROSS[1] + 150, BLUE, 1.4)
        o.append(f'<line x1="{p.x(CROSS[0]):.1f}" y1="{p.y(CROSS[1]-30):.1f}" x2="{p.x(CROSS[0]):.1f}" y2="{p.y(CROSS[3]+30):.1f}" stroke="{BLACK}" stroke-width="3"/>')
        p.text(CROSS[0] - 30, CROSS[1] - 60, "end stop + PE3", GREY, 7)
        p.text(CROSS[0] + 300, CROSS[1] - 60, "NT-90 above", GREY, 7)
        # P1
        p.rect(P1, AMBER, 1.2, "#fff4e0"); p.text(P1[0] - 30, P1[1] - 40, "P1", AMBER, 8, bold=True)
        # pan, plate, sealer, bucket, table
        p.rect(PAN, BLACK, 1.1, "#f3f7f3"); p.text(PAN[0], PAN[3] + 110, "balance / slope 1 lands here", GREY, 7)
        p.rect(PLATE, GREY, 0.9, "#f5f5f5"); p.text(PLATE[0] + 40, PLATE[1] - 45, "slope 2 / sealer pan  (P3 pushes ->)", GREY, 7)
        p.rect(SIDE_TABLE, GREY, 0.7, "#f5f5f5")
        p.rect(CONV, BLACK, 1.2, "#eef4fb"); p.text(CONV[0] + 40, CONV[1] + 60, "FR-900 belt  ->  (bag travels this way)", BLACK, 7.5, bold=True)
        p.rect(HEAD, BLACK, 1.2, "#fde9e7"); p.text(HEAD[0] + 40, HEAD[1] + 160, "FR-900 HEAD + BANDS  (mouth must ride HERE)", RED, 7.5, bold=True)
        o.append(f'<line x1="{p.x(HEAD[0]):.1f}" y1="{p.y(HEAD[1]):.1f}" x2="{p.x(HEAD[2]):.1f}" y2="{p.y(HEAD[1]):.1f}" stroke="{RED}" stroke-width="2.4" stroke-dasharray="6 3"/>')
        p.text(HEAD[2] + 20, HEAD[1] + 30, "band line", RED, 7)
        p.text(CONV[0] - 10, CONV[1] - 100, "sealer 'entrance': bag comes in SIDEWAYS", GREY, 7, "end")
        p.text(CONV[0] - 10, CONV[1] - 20, "side seam first, mouth edge along the bands", GREY, 7, "end")
        p.rect(BUCKET, BLACK, 1.0, "#f3f3f3"); p.text(BUCKET[0] - 10, BUCKET[3] + 90, "nose -> bucket", GREY, 7)
        p.rect(TABLE, GREY, 0.9, "#f7f7f7", dash="5 3"); p.text(TABLE[0] + 200, TABLE[1] + 700, "bin table (gantry)", GREY, 8)
        # worker
        o.append(f'<circle cx="{p.x(LOAD[0]):.1f}" cy="{p.y(LOAD[1]):.1f}" r="8" fill="none" stroke="{GREEN}" stroke-width="1.6"/>')
        o.append(f'<circle cx="{p.x(LOAD[0]):.1f}" cy="{p.y(LOAD[1]):.1f}" r="2.5" fill="{GREEN}"/>')
        p.text(LOAD[0] - 60, LOAD[1] + 30, "WORKER", GREEN, 8, "end", bold=True)
        p.text(LOAD[0] - 60, LOAD[1] + 130, "faces the far wall,", GREEN, 7, "end")
        p.text(LOAD[0] - 60, LOAD[1] + 220, "belt on the right", GREEN, 7, "end")
        p.arrow(LOAD[0], LOAD[1] + 60, LOAD[0], LOAD[1] + 400, GREEN, 1.0)

        # ---- the bag at every stage
        md = p.md
        # 1: two rows on belt 1 near the worker (row pitch 245, lanes 150)
        for r in range(2):
            for k in range(4):
                p.bag(BELTS[0][0] + 10 + k * 150, 150 + r * 245, "1" if (r == 0 and k == 0) else "")
        p.text(BELTS[0][2] + 30, 300, "laid flat, 4 lanes", GREY, 7)
        # 2: last row at the belt nose
        p.bag(BELTS[0][0] + 10, 2325, "2")
        p.arrow(BELTS[0][0] + 75, 2555, BELTS[0][0] + 75, 2620, BLUE, 1.2)
        p.text(BELTS[0][0] + 175, 2470, "crosses the 25 mm gap " + ("BOTTOM first (stiff end)" if md < 0 else "MOUTH first"), GREY, 7)
        # 3: on the main belt, travelling -u
        p.bag(1560, 2637, "3", "rides sideways to the end stop", GREY)
        # 4: at the end stop under the scanner
        p.bag(385, 2637, "4")
        # 5: P1 push
        p.arrow(505, 2600, 505, 2960, AMBER, 1.6)
        if md > 0:
            p.text(620, 2985, "P1 pushes the BOTTOM edge  ok", GREEN, 7.5, bold=True)
        else:
            p.text(620, 2985, "P1 pushes the OPEN MOUTH edge  !!", RED, 7.5, bold=True)
        # 6: on the pan
        p.bag(440, 3052, "6")
        # 7: on slope 2 / plate
        p.arrow(660, 3165, 760, 3165, AMBER, 1.4); p.text(680, 3145, "P3", AMBER, 7.5, bold=True)
        p.bag(800, 3052, "7")
        p.arrow(950, 3165, 1030, 3165, AMBER, 1.4); p.text(960, 3145, "P4", AMBER, 7.5, bold=True)
        # 8: in the sealer: mouth edge on the band line if md > 0, else mouth on the aisle side
        if md > 0:
            p.bag(1400, HEAD[1] - BAG_L, "8")   # 3030..3255, mouth at 3255 = band line
            p.text(1400, 2960, "mouth ON the band line  ok", GREEN, 7.5, bold=True)
        else:
            p.bag(1400, CONV[1], "8")            # 3075..3300, mouth at 3075 = aisle side
            p.text(1400, 2960, "mouth on the AISLE side, bands are on the TABLE side  !!", RED, 7.5, bold=True)
        # 9: nose -> bucket
        p.arrow(NOSE_U + 5, 3165, BUCKET[0] + 90, 3165, BLUE, 1.2)


left = Panel(LM, +1, "A - as the docs are today: mouth toward the FAR wall",
             "worker lays the bag BOTTOM edge toward themselves, mouth away; red edge = the open mouth, grey dot = where the product sits")
right = Panel(LM + PW + GAP, -1, "B - as you described: mouth toward the wall BEHIND the worker",
              "worker lays the bag MOUTH toward themselves, bottom edge away; same room, same parts, nothing else moved")

o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif">')
o.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>')
o.append('<defs>')
for c in (BLACK, BLUE, AMBER, GREEN, RED):
    o.append(f'<marker id="ah-{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
             f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>')
o.append('</defs>')
o.append(f'<text x="{LM}" y="26" font-size="16" font-weight="bold" fill="{BLACK}">Where is the bag mouth at every stage?  top view, top room 4.0 x 5.0 m, entry wall at the top</text>')
o.append(f'<text x="{LM}" y="44" font-size="10" fill="{GREY}">Numbers 1-8 = the same bag on its way: buffer belt, belt nose, main belt, end stop, (P1), balance, slope 2, FR-900. Geometry from TR-7 / TR-2. Not to be scaled off, positions are the doc values.</text>')
left.draw()
right.draw()

# verdict box
vy = TM + PH + 34
o.append(f'<rect x="{LM}" y="{vy}" width="{W - 2*LM}" height="140" rx="4" fill="#fff8f0" stroke="{AMBER}" stroke-width="1.2"/>')
lines = [
    ("Does the mouth land facing the sealer 'entrance'?  NO, not in B.", RED, True),
    ("The FR-900 is a band sealer: the bag never goes mouth-first into anything. It slides SIDEWAYS along the bands with its open top edge riding in the band gap; the head sits on the table side (+v).", BLACK, False),
    ("A (docs today): mouth toward the far wall -> P1 pushes the stiff bottom edge, the mouth slides first onto the balance, and at the FR-900 the mouth is exactly on the band line. Nothing to change.", GREEN, False),
    ("B (mouth toward the wall behind you): P1 has to push on the open mouth (film flaps, no product behind it), and the mouth reaches the FR-900 on the AISLE side while the bands are on the TABLE side.", RED, False),
    ("To make B work you would turn the FR-900 around (head to the aisle, ~10 cm further from the main belt) AND accept P1 pushing the mouth. That is more, not less. Recommendation: keep A - lay the bag bottom-edge toward you.", BLACK, True),
]
for i, (t, c, b) in enumerate(lines):
    w = ' font-weight="bold"' if b else ""
    o.append(f'<text x="{LM + 12}" y="{vy + 22 + i * 24}" font-size="10" fill="{c}"{w}>{esc(t)}</text>')
o.append('</svg>')

svg = "\n".join(o)
os.makedirs(os.path.dirname(SVG), exist_ok=True)
with open(SVG, "w", encoding="utf-8") as f:
    f.write(svg)

# ---------------------------------------------------------------- verification pass 1: geometry (mm)
def inside(a, b):
    return b[0] <= a[0] and a[1] >= b[1] and a[2] <= b[2] and a[3] <= b[3]

for pnl in (left, right):
    for bg in pnl.bags:
        assert inside(bg, (0, 0, ROOM_W, ROOM_L)), bg
    # bags 1..2 on belt 1, 3..4 on the main belt, 6 on the pan, 7 on the plate, 8 on the sealer belt (+ side table / head edge)
    hosts = [BELTS[0]] * 9 + [CROSS, CROSS, PAN, PLATE, (SIDE_TABLE[0], SIDE_TABLE[1], CONV[2], HEAD[3])]
    assert len(pnl.bags) == len(hosts), (len(pnl.bags), len(hosts))
    for bg, hst in zip(pnl.bags, hosts):
        assert inside(bg, hst), (pnl.title[:1], bg, hst)
    # the mouth edge of bag 8 vs the band line
    b8 = pnl.bags[-1]
    mouth_v = b8[3] if pnl.md > 0 else b8[1]
    if pnl.md > 0:
        assert mouth_v == HEAD[1], (mouth_v, HEAD[1])          # A: mouth exactly on the band line
    else:
        assert mouth_v < CONV[1] + 1 and HEAD[1] - mouth_v >= 150, (mouth_v,)   # B: mouth on the aisle side, > 150 mm from the bands
    # P1 sits on the -v side of the main belt and pushes +v: what edge does it meet?
    assert P1[3] <= CROSS[1], "P1 must be on the -v side of the main belt"
    b4 = pnl.bags[10]
    edge_hit = "bottom" if pnl.md > 0 else "mouth"      # -v edge of the bag: bottom when mouth=+v, mouth when mouth=-v
    print(f"{pnl.title[:1]}: P1 meets the bag's {edge_hit} edge; bag 8 mouth at v {mouth_v}, band line at v {HEAD[1]}")

# ---------------------------------------------------------------- verification pass 2: re-parse the SVG
rects = re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg)
for x, y, w, h in rects:
    x, y, w, h = map(float, (x, y, w, h))
    assert 0 <= x and x + w <= W + 0.5 and 0 <= y and y + h <= H + 0.5, (x, y, w, h)
mouths = svg.count(f'stroke="{RED}" stroke-width="3.2"')
assert mouths == 2 * 14, mouths          # 14 bags per panel (8 on the belt + 1 nose + 3/4/6/7/8)
print(f"svg ok: {len(rects)} rects, {mouths} mouth marks, {W}x{H}px")

# ---------------------------------------------------------------- rasterise
import fitz  # noqa: E402
doc = fitz.open(SVG)
pix = doc[0].get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
pix.save(PNG)
doc.close()
print(f"wrote {os.path.abspath(PNG)}  {pix.width}x{pix.height}")
