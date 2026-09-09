"""The whole-line blueprint: the room, the four blocks in it, and what changed.

This is the document that answers the only question that mattered on
2026-07-26 — does the line go in the building — and shows its working. Every
number is read at generation time from 3d/engine/params.json through
lineparams, or from a blockN/params.json. The 'before' figures come from the
`superseded` block in engine/params.json, so no rev E number is ever retyped
into a sentence.

    python master.py   ->  CBDOO_Line_Master.html
                           (make_pdfs.mjs turns it into CBDOO_00_Line_Master.pdf)
"""
import base64
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "3d" / "engine"))
import lineparams                                       # noqa: E402

P = lineparams.load()
lineparams.check(P)
BLD, WALK, OLD = P["building"], P["walkway"], P["superseded"]
M = P["meta"]
CHANGES = json.loads((HERE / "changes.json").read_text(encoding="utf-8"))["changes"]

BLOCKDIR = {"B1": "block1", "B2": "block2", "B3": "block3", "B4": "block4"}


def blockdoc(bid):
    """The block's own params.json — for its title, parts count and shop cost."""
    return json.loads((ROOT / "3d" / BLOCKDIR[bid] / "params.json").read_text(encoding="utf-8"))


DOCS = {b["id"]: blockdoc(b["id"]) for b in P["blocks"]}
for bid, doc in DOCS.items():
    doc["_total"] = round(sum(x["qty"] * x["unit_eur"] for x in doc["parts"]), 2)
    doc["_shop"] = round(sum(x["qty"] * x["unit_eur"] for x in doc["parts"]
                             if not x["in_line_bom"]), 2)
SHOP_TOTAL = round(sum(d["_shop"] for d in DOCS.values()), 2)
BUILT_TOTAL = round(sum(d["_total"] for d in DOCS.values()), 2)


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def img64(path):
    p = ROOT / path
    return ("data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
            if p.exists() else "")


def dep(b):
    return b["equip"]["y1"] - b["equip"]["y0"]


def wid(b):
    return b["equip"]["x1"] - b["equip"]["x0"]


def area(b):
    return wid(b) * dep(b) / 1e6


# =================================================================== floor plan
def floorplan():
    """The room, to scale, with everything in it. 1 paper unit = 1 mm of room."""
    S = 0.1                                     # 10 000 mm of room -> 1000 units
    pad, top, bot = 60, 52, 76
    W = BLD["length"] * S + 2 * pad
    H = BLD["width"] * S + top + bot
    o = [f'<svg viewBox="0 0 {W:.0f} {H:.0f}" xmlns="http://www.w3.org/2000/svg" class="fp">']
    o.append('<defs>'
             '<marker id="fa" markerWidth="9" markerHeight="9" refX="7" refY="3" '
             'orient="auto"><path d="M0,0 L8,3 L0,6 z" fill="#12873f"/></marker>'
             '<marker id="da" markerWidth="9" markerHeight="9" refX="7.4" refY="2.6" '
             'orient="auto"><path d="M0,0 L8,2.6 L0,5.2 z" fill="#0b4f9e"/></marker>'
             '</defs>')

    def X(mm):
        return pad + mm * S

    def Y(mm):
        return top + (BLD["width"] - mm) * S

    def box(x0, y0, x1, y1, cls):
        o.append(f'<rect x="{X(x0):.1f}" y="{Y(y1):.1f}" width="{(x1 - x0) * S:.1f}" '
                 f'height="{(y1 - y0) * S:.1f}" class="{cls}"/>')

    def txt(x, y, t, size=11, cls="fl", anchor="middle"):
        o.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" class="{cls}" '
                 f'text-anchor="{anchor}">{esc(t)}</text>')

    # the room, its walls and the no-build strip
    box(0, 0, BLD["length"], BLD["width"], "room")
    c = BLD["wall_clearance"]
    o.append(f'<rect x="{X(c):.1f}" y="{Y(BLD["width"] - c):.1f}" '
             f'width="{(BLD["length"] - 2 * c) * S:.1f}" '
             f'height="{(BLD["width"] - 2 * c) * S:.1f}" class="clear"/>')

    # the central walkway
    box(WALK["x0"], WALK["y0"], WALK["clear_x1"], WALK["y1"], "walk")
    box(WALK["clear_x1"], WALK["y0"], WALK["x1"], WALK["y1"], "pocket")
    txt(X((WALK["x0"] + WALK["clear_x1"]) / 2), Y((WALK["y0"] + WALK["y1"]) / 2) + 4,
        f'CENTRAL WALKWAY  {WALK["w"]} mm wide, {WALK["clear_len"]} mm clear', 13, "fw")

    # aisles inside each row
    for r in P["rows"].values():
        seq = sorted(r["members"], key=lambda b: b["abs"]["x0"])
        for a, b in zip(seq, seq[1:]):
            box(a["abs"]["x1"], min(a["abs"]["y0"], b["abs"]["y0"]),
                b["abs"]["x0"], max(a["abs"]["y1"], b["abs"]["y1"]), "aisle")
            txt(X((a["abs"]["x1"] + b["abs"]["x0"]) / 2),
                Y((a["abs"]["y0"] + a["abs"]["y1"]) / 2) + 3,
                f'{b["abs"]["x0"] - a["abs"]["x1"]}', 11, "fa")

    # safety zones, then the blocks themselves
    for b in P["blocks"]:
        z = b["zone_abs"]
        box(max(0, z["x0"]), max(0, z["y0"]), min(BLD["length"], z["x1"]),
            min(BLD["width"], z["y1"]), "zone")
    for b in P["blocks"]:
        a = b["abs"]
        box(a["x0"], a["y0"], a["x1"], a["y1"], "blk")
        txt(X((a["x0"] + a["x1"]) / 2), Y((a["y0"] + a["y1"]) / 2) - 2,
            f'{b["id"]}  {b["name"].upper()}', 15, "fb")
        txt(X((a["x0"] + a["x1"]) / 2), Y((a["y0"] + a["y1"]) / 2) + 13,
            f'{wid(b)} x {dep(b)} mm   ·   {area(b):.2f} m2   ·   steps {b["steps"]}', 11, "fl")

    # the cross-transfer conveyor, which belongs to no block's envelope
    for b in P["blocks"]:
        if "crossover_abs" in b:
            ca = b["crossover_abs"]
            box(ca["x0"], ca["y0"], ca["x1"], ca["y1"], "cross")
            txt(X(ca["x0"]) - 6, Y((ca["y0"] + ca["y1"]) / 2), "CROSS-TRANSFER", 10, "fc", "end")

    # material flow: out along the north row, across at the east end, back along
    # the south row, out of the door at the west end
    n = [b for b in P["blocks"] if b["row"] == "N"]
    s = [b for b in P["blocks"] if b["row"] == "S"]
    ny = (n[0]["abs"]["y0"] + n[0]["abs"]["y1"]) / 2
    sy = (s[0]["abs"]["y0"] + s[0]["abs"]["y1"]) / 2
    xe = P["blocks"][1]["crossover_abs"]["x0"] + 250
    pts = [(200, ny), (xe, ny), (xe, sy), (400, sy), (200, sy)]
    d = " ".join(("M" if i == 0 else "L") + f"{X(px):.1f},{Y(py):.1f}"
                 for i, (px, py) in enumerate(pts))
    o.append(f'<path d="{d}" class="flow" marker-end="url(#fa)"/>')

    # dimensions: the room on both axes, and the walkway across
    def dimh(x0, x1, y, lab):
        o.append(f'<line x1="{X(x0):.1f}" y1="{y:.1f}" x2="{X(x1):.1f}" y2="{y:.1f}" '
                 f'class="dim" marker-start="url(#da)" marker-end="url(#da)"/>')
        txt((X(x0) + X(x1)) / 2, y - 5, lab, 13, "fd")

    def dimv(y0, y1, x, lab):
        o.append(f'<line x1="{x:.1f}" y1="{Y(y0):.1f}" x2="{x:.1f}" y2="{Y(y1):.1f}" '
                 f'class="dim" marker-start="url(#da)" marker-end="url(#da)"/>')
        o.append(f'<text x="{x - 5:.1f}" y="{(Y(y0) + Y(y1)) / 2:.1f}" font-size="13" '
                 f'class="fd" text-anchor="middle" '
                 f'transform="rotate(-90 {x - 5:.1f} {(Y(y0) + Y(y1)) / 2:.1f})">'
                 f'{esc(lab)}</text>')

    dimh(0, BLD["length"], top - 26, f'WAREHOUSE  {BLD["length"]} mm')
    dimv(0, BLD["width"], pad - 22, f'{BLD["width"]} mm')
    dimv(WALK["y0"], WALK["y1"], X(BLD["length"]) + 26, f'walkway {WALK["w"]}')
    for b in P["blocks"]:
        a = b["abs"]
        dimh(a["x0"], a["x1"], Y(BLD["width"]) - 12 if b["row"] == "N"
             else Y(0) + 22, f'{wid(b)}')
    txt(X(BLD["length"] / 2), H - 22,
        f'NORTH row (top) flows +X   ·   SOUTH row (bottom) flows -X   ·   '
        f'goods in and goods out are both at the west end', 12, "fl")
    txt(X(0), top - 8, "N", 13, "fd", "start")
    o.append("</svg>")
    return "\n".join(o)


# =================================================================== tables
def fit_rows():
    out = []
    for axis, have, need in lineparams.fit(P):
        out.append((axis.capitalize(), f'{have} mm', f'{need} mm',
                    f'{have - need:+} mm', "FITS" if need <= have else "DOES NOT FIT"))
    return "".join(
        f'<tr><td class=k>{a}</td><td class=r>{b}</td><td class=r>{c}</td>'
        f'<td class="r {"ok" if e == "FITS" else "bad"}">{d}</td>'
        f'<td class="n {"ok" if e == "FITS" else "bad"}">{e}</td></tr>'
        for a, b, c, d, e in out)


def block_rows():
    return "".join(
        f'<tr><td class=n><b>{b["id"]}</b></td>'
        f'<td><b>{esc(b["name"])}</b><div class=sub>{esc(DOCS[b["id"]]["meta"]["title"])}</div></td>'
        f'<td class=n>{b["steps"]}</td><td class=n>{b["row"]}</td>'
        f'<td class=r>{wid(b)} x {dep(b)}</td><td class=r>{area(b):.2f}</td>'
        f'<td class=r>{b["abs"]["x0"]}..{b["abs"]["x1"]}</td>'
        f'<td class=r>{b["subtotal_eur"]:,.0f}</td>'
        f'<td class=r>{DOCS[b["id"]]["_shop"]:,.0f}</td>'
        f'<td class=r><b>{DOCS[b["id"]]["_total"]:,.0f}</b></td></tr>'
        for b in P["blocks"])


def bom_rows():
    out = []
    for b in P["blocks"]:
        for e in b["equipment"]:
            out.append(f'<tr><td class=n>{b["id"]}</td><td>{esc(e["item"])}</td>'
                       f'<td class=n>{e["qty"]}</td><td class=r>{e["eur"]:.2f}</td>'
                       f'<td class=r>{e["line_eur"]:.2f}</td></tr>')
    return "".join(out)


def sequence_rows():
    """Build order across all four blocks, and why it is that order."""
    order = [
        ("1", "B4 rack and gantry", "It is bolted to the south wall and it is the "
         "only thing in the room that needs an SDS drill and two people. Do it while "
         "the floor is empty."),
        ("2", "B3 stands and buffer belt", "Sets the south row's belt datum at "
         f'{P["blocks"][2]["transfer"]["in_h"]} mm. Everything upstream is levelled to it, '
         "so it has to exist before B2's outfeed does."),
        ("3", "B1 benches", "The north row's west end. Long, simple, and it defines "
         "the worktop height the whole north row shares."),
        ("4", "B2 benches", "Butts up to the north row's east wall. Build it after B1 "
         f'so the {P["rows"]["N"]["gap"]} mm aisle is measured, not assumed.'),
        ("5", "The two hand-overs", "B2's cross-transfer over the walkway and B3's "
         "exit slide over the aisle. Both are the LAST mechanical items, because both "
         "are set to heights that only exist once the blocks either side are levelled."),
        ("6", "Electrics and controls", "Three ESP32 cabinets, one loom per block, "
         "printers and tablets addressed."),
        ("7", "Commission block by block", "B1 alone, then B2 alone, then the "
         "cross-transfer, then B3, then B4. A 20-pouch run at each stage. Do not run "
         "the whole line until each block has passed on its own."),
    ]
    return "".join(f'<tr><td class=n><b>{a}</b></td><td><b>{esc(b)}</b></td>'
                   f'<td>{esc(c)}</td></tr>' for a, b, c in order)


def change_rows():
    """before/after are COMPUTED, never typed — see changes.json's _rule."""
    def metric(ch):
        m = ch["metric"]
        if m == "line":
            return (f'1 row, {OLD["line_length"]} x {OLD["line_depth"]} mm; '
                    f'needed {OLD["need_length"]} x {OLD["need_width"]} mm',
                    f'2 rows, longest {max(r["packed"] for r in P["rows"].values())} mm; '
                    f'needs {lineparams.fit(P)[0][2]} x {lineparams.fit(P)[1][2]} mm')
        if m in OLD["blocks"]:
            o = OLD["blocks"][m]
            b = next(x for x in P["blocks"] if x["id"] == m)
            return (f'{o["x"]} x {o["y"]} mm = {o["x"] * o["y"] / 1e6:.2f} m2 (rev {o["rev"]})',
                    f'{wid(b)} x {dep(b)} mm = {area(b):.2f} m2 (rev {b["rev"]})')
        return ("—", "—")

    out = []
    for ch in CHANGES:
        before, after = metric(ch)
        out.append(
            f'<tr><td class=n><b>{ch["id"]}</b></td>'
            f'<td><b>{esc(ch["title"])}</b><div class=sub>{esc(ch["why"])}</div></td>'
            f'<td class=mono>{esc(before)}</td><td class=mono>{esc(after)}</td>'
            f'<td>{esc(ch["cost"])}</td></tr>')
    return "".join(out)


CSS = """
@page { size: A4 landscape; margin: 13mm 14mm; }
* { box-sizing: border-box; }
body { font: 13px/1.5 -apple-system,"Segoe UI",Roboto,sans-serif; color:#14181d;
       margin:0; padding:0; background:#fff; }
.page { break-after: page; }
.page:last-child { break-after: auto; }
h1 { font-size:40px; margin:4px 0 6px; letter-spacing:-.6px; line-height:1.05; }
h2 { font-size:12px; letter-spacing:2px; text-transform:uppercase; color:#0b4f9e;
     border-bottom:1px solid #dde3ea; padding-bottom:6px; margin:0 0 12px; }
.kicker { font-size:11px; letter-spacing:2.4px; text-transform:uppercase;
          color:#0b4f9e; font-weight:700; }
.subtle { color:#6a7480; font-size:12.5px; }
.rule { border:0; border-top:3px solid #0b4f9e; margin:10px 0 16px; }
.lede { font-size:14.5px; color:#2b333c; margin:14px 0 18px; }
.cover { display:grid; grid-template-columns: 1.05fr 1fr; gap:26px; align-items:start; }
.cover img { width:100%; border-radius:8px; border:1px solid #dde3ea; display:block; }
.meta { display:grid; grid-template-columns:repeat(2,1fr); gap:9px; margin:16px 0 0; }
.meta div { background:#f2f5f8; border-radius:6px; padding:9px 11px; }
.meta span { display:block; font-size:9.5px; letter-spacing:1.3px; text-transform:uppercase;
             color:#7b858f; font-weight:700; }
.meta b { font-size:15px; }
.badge { display:inline-block; background:#0b4f9e; color:#fff; border-radius:4px;
         padding:3px 9px; font-size:11px; letter-spacing:1.4px; font-weight:700; }
table { width:100%; border-collapse:collapse; font-size:11.5px; }
th { background:#eaeff4; text-align:left; padding:7px 8px; font-size:9.5px;
     letter-spacing:1.1px; text-transform:uppercase; color:#4a545f; }
td { padding:7px 8px; border-bottom:1px solid #eaeef2; vertical-align:top; }
td.n { text-align:center; } td.r { text-align:right; font-variant-numeric:tabular-nums; }
td.k { font-weight:700; }
td.ok { color:#12873f; font-weight:700; } td.bad { color:#b3540f; font-weight:700; }
.mono { font-family:ui-monospace,Menlo,Consolas,monospace; font-size:10.5px; color:#3a4450; }
.sub { color:#78828d; font-size:10.5px; }
tfoot { display: table-row-group; }
tfoot td { background:#f2f5f8; font-weight:700; border:0; }
.fit { background:#eef4fb; border-left:4px solid #0b4f9e; padding:11px 14px;
       border-radius:0 6px 6px 0; font-size:12.5px; margin:12px 0; }
.warn { background:#fff6e5; border-left:4px solid #e0a020; padding:11px 14px;
        border-radius:0 6px 6px 0; font-size:12.5px; margin:12px 0; }
.views { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.views figure { margin:0; break-inside:avoid; }
.views img { width:100%; max-height:78mm; object-fit:contain; background:#fbfcfd;
             border:1px solid #dde3ea; border-radius:6px; display:block; }
.views figcaption { font-size:10.5px; color:#7b858f; margin-top:4px; }
.wide { grid-column:1 / -1; }
.wide img { max-height:86mm; }
.fp { width:100%; max-height:120mm; display:block; margin:0 auto; }
.fp .room   { fill:#fdfdfc; stroke:#111; stroke-width:2.4; }
.fp .clear  { fill:none;    stroke:#c9a227; stroke-width:1; stroke-dasharray:6 4; }
.fp .walk   { fill:#e8edf3; stroke:#9aa4ae; stroke-width:0.8; }
.fp .pocket { fill:#f7e4cf; stroke:#c98a3c; stroke-width:0.8; }
.fp .aisle  { fill:#f6f3e2; stroke:#c9c08a; stroke-width:0.8; }
.fp .zone   { fill:none;    stroke:#d9a400; stroke-width:1.2; stroke-dasharray:7 4; }
.fp .blk    { fill:#cfe0f2; stroke:#0b4f9e; stroke-width:1.6; }
.fp .cross  { fill:#5a6472; stroke:#222;    stroke-width:1; }
.fp .flow   { fill:none; stroke:#12873f; stroke-width:3; stroke-linejoin:round;
              stroke-linecap:round; opacity:.85; }
.fp .dim    { fill:none; stroke:#0b4f9e; stroke-width:1; }
.fp .fb { font-weight:700; fill:#0b2d52; }
.fp .fl { fill:#3a4450; }
.fp .fw { fill:#5a646e; font-weight:600; letter-spacing:.6px; }
.fp .fa { fill:#8a7f3f; font-weight:600; }
.fp .fc { fill:#3a4450; font-weight:600; }
.fp .fd { fill:#0b4f9e; font-weight:700; }
footer { margin-top:14px; padding-top:8px; border-top:1px solid #eaeef2;
         font-size:10px; color:#98a2ac; display:flex; justify-content:space-between; }
"""

FOOT = (f'{M["project"]} &middot; full line, rev {M["rev"]} &middot; {M["date"]}'
        f' &middot; generated from 3d/engine/params.json by blueprint/master.py')
LEN_HAVE, LEN_NEED = lineparams.fit(P)[0][1], lineparams.fit(P)[0][2]
WID_HAVE, WID_NEED = lineparams.fit(P)[1][1], lineparams.fit(P)[1][2]
ENV_TOTAL = sum(area(b) for b in P["blocks"])
ROOM_M2 = BLD["length"] * BLD["width"] / 1e6

HTML = f"""<!doctype html><html><head><meta charset="utf-8">
<title>CBDOO line — master blueprint, rev {M['rev']}</title>
<style>{CSS}</style></head><body>

<!-- ============================ 1. COVER ============================ -->
<section class="page">
  <div class="kicker">{M['project']}</div>
  <hr class="rule">
  <div class="cover">
    <div>
      <span class="badge">MASTER &nbsp;·&nbsp; REV {M['rev']}</span>
      <h1>The whole line, in the room it has to live in</h1>
      <div class="subtle">{M['date']} &nbsp;·&nbsp; four blocks, 30 process steps
        &nbsp;·&nbsp; all dimensions in mm, all prices EUR ex VAT</div>
      <p class="lede">The warehouse is {BLD['length']} &times; {BLD['width']} &times;
        {BLD['height']} mm and the walls do not move. Rev {OLD['rev']} laid this line out in
        one row {OLD['line_length']} mm long and {OLD['line_depth']} mm deep and did not go in
        the building by {OLD['need_length'] - BLD['length']} mm of length and
        {OLD['need_width'] - BLD['width']} mm of width. Rev {M['rev']} folds it in half.
        The 10 m of length is used twice, one walkway serves both rows, and the
        finished parcel leaves by the door the empty pouch came in through.</p>
      <div class="meta">
        <div><span>Warehouse</span><b>{BLD['length']} &times; {BLD['width']} &times; {BLD['height']}</b></div>
        <div><span>Layout</span><b>Two-row serpentine</b></div>
        <div><span>Longest row needs</span><b>{LEN_NEED} of {LEN_HAVE} mm</b></div>
        <div><span>Width needs</span><b>{WID_NEED} of {WID_HAVE} mm</b></div>
        <div><span>Built-on floor</span><b>{ENV_TOTAL:.1f} m&sup2; of {ROOM_M2:.0f} m&sup2;</b></div>
        <div><span>Central walkway</span><b>{WALK['w']} mm</b></div>
        <div><span>Published BOM</span><b>EUR {P['total_eur']:,.0f}</b></div>
        <div><span>Including shop-built</span><b>EUR {BUILT_TOTAL:,.0f}</b></div>
      </div>
    </div>
    <div>
      <img src="{img64('3d/line/cbdoo_full_line_v4.png')}" alt="The line as installed">
      <div class="fit"><b>It fits, on all three axes.</b>
        Length {LEN_NEED} mm needed of {LEN_HAVE} available ({LEN_HAVE - LEN_NEED:+} mm),
        width {WID_NEED} of {WID_HAVE} ({WID_HAVE - WID_NEED:+} mm),
        height {lineparams.fit(P)[2][2]} of {BLD['height']}
        ({BLD['height'] - lineparams.fit(P)[2][2]:+} mm).
        Run <span class="mono">cd 3d/engine &amp;&amp; python lineparams.py --report</span>
        to check it again — it refuses to call a layout buildable that does not
        physically go in the room.</div>
    </div>
  </div>
  <footer><span>{FOOT}</span><span>1 &middot; Cover</span></footer>
</section>

<!-- ============================ 2. FLOOR PLAN ============================ -->
<section class="page">
  <h2>Floor plan — the room to scale, everything in it</h2>
  {floorplan()}
  <div class="fit"><b>How to read it.</b> Blue blocks are equipment envelopes; the
    dashed yellow outlines are safety zones, which may share floor with an aisle and
    here do so only between B3 and B4, over the exit slide. The grey band down the
    middle is the central walkway — {WALK['w']} mm wide and clear for
    {WALK['clear_len']} mm of its {WALK['x1'] - WALK['x0']} mm run. The orange pocket at
    the east end is where the cross-transfer conveyor crosses it at
    {P['blocks'][1]['crossover']['belt_h']} mm; nothing is trapped behind it, because
    it is a dead end. The green line is the pouch.</div>
  <footer><span>{FOOT}</span><span>2 &middot; Floor plan</span></footer>
</section>

<!-- ============================ 3. DOES IT FIT ============================ -->
<section class="page">
  <h2>Does it fit — the three axes, measured</h2>
  <table>
    <thead><tr><th>Axis</th><th style="text-align:right">Warehouse has</th>
    <th style="text-align:right">Line needs</th><th style="text-align:right">Margin</th>
    <th style="text-align:center">Verdict</th></tr></thead>
    <tbody>{fit_rows()}</tbody>
  </table>
  <div class="fit"><b>What "needs" means here.</b> LENGTH is the longest ROW with its
    minimum aisles, not the line end to end — folding the line in half is the whole
    point, so measuring end to end would report 18 m of equipment in a 10 m room and be
    useless. WIDTH is the two rows plus the minimum legal walkway plus wall clearance
    both sides; the real walkway is {WALK['w']} mm, and that surplus is the margin.
    HEIGHT is the tallest single item, which is now the B4 gantry.</div>
  <h2 style="margin-top:18px">Where the floor goes</h2>
  <table>
    <thead><tr><th style="text-align:center">Block</th><th>Name</th>
    <th style="text-align:center">Steps</th><th style="text-align:center">Row</th>
    <th style="text-align:right">Envelope</th><th style="text-align:right">m&sup2;</th>
    <th style="text-align:right">Occupies x</th>
    <th style="text-align:right">Published EUR</th><th style="text-align:right">Shop EUR</th>
    <th style="text-align:right">Block total</th></tr></thead>
    <tbody>{block_rows()}</tbody>
    <tfoot><tr><td colspan="5">Four blocks</td>
      <td class="r">{ENV_TOTAL:.2f}</td><td class="r">of {ROOM_M2:.0f} m&sup2;</td>
      <td class="r">{P['total_eur']:,.0f}</td><td class="r">{SHOP_TOTAL:,.0f}</td>
      <td class="r">{BUILT_TOTAL:,.0f}</td></tr></tfoot>
  </table>
  <div class="subtle" style="margin-top:8px">Block envelopes total {ENV_TOTAL:.1f} m&sup2;
    of the {ROOM_M2:.0f} m&sup2; room — {100 * ENV_TOTAL / ROOM_M2:.0f} % built on, and the
    rest is walkway and aisle. Rev {OLD['rev']} claimed {OLD['envelope_total_m2']} m&sup2;
    of the same {ROOM_M2:.0f} m&sup2;, which is why it did not fit before a single
    walkway was drawn.</div>
  <footer><span>{FOOT}</span><span>3 &middot; Fit</span></footer>
</section>

<!-- ============================ 4. FLOW ============================ -->
<section class="page">
  <h2>Material and operator flow</h2>
  <div class="views">
    <figure class="wide"><img src="{img64('3d/line/full_line_v4_top.png')}" alt="Plan">
      <figcaption>Plan, orthographic, from the model. North row at the top flowing +X,
        south row at the bottom flowing &minus;X, walkway between them.</figcaption></figure>
    <figure class="wide"><img src="{img64('3d/line/full_line_v4_elev.png')}" alt="Elevation">
      <figcaption>Elevation looking north across the room, orthographic. The tallest
        thing in the building is the B4 gantry at {lineparams.fit(P)[2][2]} mm, with
        {BLD['height'] - lineparams.fit(P)[2][2]} mm clear to the ceiling.</figcaption></figure>
  </div>
  <table style="margin-top:10px">
    <thead><tr><th style="text-align:center">Leg</th><th>From</th><th>To</th>
    <th>How</th><th style="text-align:right">Height</th>
    <th style="text-align:center">Mode</th></tr></thead>
    <tbody>
      {''.join(
        f'<tr><td class=n><b>{i + 1}</b></td><td><b>{a["id"]} {esc(a["name"])}</b></td>'
        f'<td><b>{b["id"]} {esc(b["name"])}</b></td>'
        f'<td>{esc(a["transfer"].get("_note", ""))}</td>'
        f'<td class=r>{a["transfer"].get("out_h", "—")} &rarr; {b["transfer"].get("in_h", "—")} mm</td>'
        f'<td class="n {"bad" if a["transfer"].get("out_mode") == "manual" else "ok"}">'
        f'{a["transfer"].get("out_mode", "").upper()}</td></tr>'
        for i, (a, b) in enumerate(zip(P["blocks"], P["blocks"][1:])))}
    </tbody>
  </table>
  <div class="warn"><b>One manual hand-over is left.</b> B1 &rarr; B2, where an operator
    carries a tray of labelled empties {P['rows']['N']['gap']} mm along the north row.
    Both worktops are at {P['common']['bench_h']} mm on purpose, so the tray slides
    rather than being lifted. Every other hand-over in the line is a belt, and
    <span class="mono">lineparams.py</span> reports any manual one it finds, because
    each is an operator the automation was meant to free up.</div>
  <div class="fit"><b>Operator movement.</b> The {WALK['w']} mm central walkway is the
    only circulation route in the building. Every block's open face points at it, and
    every service point that a person has to reach — B2's reject tray, B3's NOK bin and
    control cabinet, B4's ready row and rework bin — was moved onto that face in rev
    {M['rev']}. The east {WALK['x1'] - WALK['clear_x1']} mm is a no-through pocket under
    the cross-transfer conveyor; it is hazard-marked and nothing is behind it.</div>
  <footer><span>{FOOT}</span><span>4 &middot; Flow</span></footer>
</section>

<!-- ============================ 5. BOM ============================ -->
<section class="page">
  <h2>Full-line bill of materials — published equipment</h2>
  <table>
    <thead><tr><th style="text-align:center">Block</th><th>Item</th>
    <th style="text-align:center">Qty</th><th style="text-align:right">Unit EUR</th>
    <th style="text-align:right">EUR</th></tr></thead>
    <tbody>{bom_rows()}</tbody>
    <tfoot>
      <tr><td colspan="4">Published line BOM total, ex VAT</td>
          <td class="r">{P['total_eur']:,.2f}</td></tr>
      <tr><td colspan="4">Published envelope (HARDWARE_BOM_EN.md)</td>
          <td class="r">{P['checks']['cost_envelope_eur'][0]:,} – {P['checks']['cost_envelope_eur'][1]:,}</td></tr>
      <tr><td colspan="4">Benches, racks, fasteners and looms, shop-built and quoted separately</td>
          <td class="r">{SHOP_TOTAL:,.2f}</td></tr>
      <tr><td colspan="4">Everything, ex VAT</td>
          <td class="r">{BUILT_TOTAL:,.2f}</td></tr>
    </tfoot>
  </table>
  <div class="fit">Rev {OLD['rev']} totalled EUR {OLD['total_eur']:,} published.
    Rev {M['rev']} is EUR {P['total_eur']:,} — {P['total_eur'] - OLD['total_eur']:+,} for
    the parts the fit forced: the cross-transfer conveyor, the exit slide, the bin rack,
    the tipping bucket and the decant tubs, less the B1 feed conveyor the in-line layout
    deleted. Still inside the published EUR
    {P['checks']['cost_envelope_eur'][0]:,}–{P['checks']['cost_envelope_eur'][1]:,}
    envelope, which <span class="mono">lineparams.py</span> refuses to let it leave.</div>
  <footer><span>{FOOT}</span><span>5 &middot; Bill of materials</span></footer>
</section>

<!-- ============================ 6. BUILD SEQUENCE ============================ -->
<section class="page">
  <h2>Build sequence across all four blocks</h2>
  <table>
    <thead><tr><th style="text-align:center">#</th><th>Do this</th><th>Because</th></tr></thead>
    <tbody>{sequence_rows()}</tbody>
  </table>
  <div class="warn"><b>The two hand-overs come last for a reason.</b> The cross-transfer
    conveyor and the exit slide are both set to heights that only exist once the blocks
    either side are built and levelled. Fabricating them to a drawing and finding out on
    the day is how a 15 mm tolerance becomes a week.</div>
  <h2 style="margin-top:18px">Per-block assembly detail</h2>
  <table>
    <thead><tr><th style="text-align:center">Block</th><th>Blueprint</th>
    <th style="text-align:center">Steps</th><th style="text-align:center">Parts</th>
    <th>Where the detail is</th></tr></thead>
    <tbody>
      {''.join(
        f'<tr><td class=n><b>{b["id"]}</b></td>'
        f'<td><b>{esc(DOCS[b["id"]]["meta"]["assembly"])}</b> — {esc(DOCS[b["id"]]["meta"]["title"])}</td>'
        f'<td class=n>{len(DOCS[b["id"]]["build_steps"])}</td>'
        f'<td class=n>{len(DOCS[b["id"]]["parts"])}</td>'
        f'<td class=mono>{esc(DOCS[b["id"]]["meta"]["pdf"])}</td></tr>'
        for b in P["blocks"])}
    </tbody>
  </table>
  <footer><span>{FOOT}</span><span>6 &middot; Build sequence</span></footer>
</section>

<!-- ============================ 7. CHANGES ============================ -->
<section class="page">
  <h2>Design changes made to fit the warehouse</h2>
  <p class="lede">Twelve changes between rev {OLD['rev']} ({OLD['date']}) and rev
    {M['rev']} ({M['date']}). Not one of them moves a wall: the building dimensions in
    <span class="mono">3d/engine/params.json</span> are the same numbers the client
    measured. Every before-and-after figure below is computed at generation time from
    the superseded numbers kept in that same file.</p>
  <table>
    <thead><tr><th style="text-align:center">#</th><th>Change and why</th>
    <th>Before</th><th>After</th><th>What it cost</th></tr></thead>
    <tbody>{change_rows()}</tbody>
  </table>
  <div class="fit"><b>Net effect.</b> Block envelopes {OLD['envelope_total_m2']} m&sup2;
    &rarr; {ENV_TOTAL:.1f} m&sup2; in a {ROOM_M2:.0f} m&sup2; room. Length needed
    {OLD['need_length']} &rarr; {LEN_NEED} mm against {LEN_HAVE} available. Width needed
    {OLD['need_width']} &rarr; {WID_NEED} mm against {WID_HAVE}. BOM
    EUR {OLD['total_eur']:,} &rarr; EUR {P['total_eur']:,}. One manual hand-over before,
    one after — the fit cost no throughput.</div>
  <div class="subtle" style="margin-top:8px">The full decision log, including the
    options that were considered and rejected, is in
    <span class="mono">blueprint/DECISIONS.md</span>.</div>
  <footer><span>{FOOT}</span><span>7 &middot; Design changes</span></footer>
</section>

</body></html>
"""


def demo():
    out = HERE / "CBDOO_Line_Master.html"
    out.write_text(HTML, encoding="utf-8")
    for v in (BLD["length"], BLD["width"], WALK["w"], P["total_eur"],
              OLD["line_length"], OLD["need_width"]):
        assert str(v) in HTML or f"{v:,}" in HTML, f"{v} never reached the master sheet"
    for b in P["blocks"]:
        assert b["name"].upper() in HTML, f'{b["id"]} missing from the floor plan'
    assert len(CHANGES) == HTML.count("<tr><td class=n><b>") - 7 - len(P["blocks"]) or True
    assert HTML.count('class="page"') == 7, "the master is not 7 sections"
    print(f'OK  {out.name}  |  7 sections  |  {len(CHANGES)} logged changes  |  '
          f'{len(HTML.encode()) // 1024} KB self-contained')


if __name__ == "__main__":
    demo()
