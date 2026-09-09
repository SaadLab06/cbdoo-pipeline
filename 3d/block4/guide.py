"""Self-contained HTML blueprint for one block — the source of its PDF.

Every number, part, price and step comes from params.json through the block's
loader, which has already proved the parts reconcile with the published line
BOM and that the block's envelope matches the space the line reserves for it.
Nothing here is retyped, and nothing here is block-specific: change the import
on the loader line and it builds a different block's blueprint.

Sections, in the order the reader needs them:
    cover -> process schematic -> GA plan -> 3D views -> footprint ->
    BOM -> assembly steps -> operation -> interfaces -> software role

    python guide.py   ->  <assembly>_Blueprint.html
                          (blueprint/make_pdfs.mjs turns it into the PDF)
"""
import base64
from b4params import load, check, HERE

P = load()
check(P)
M, D, BLD = P["meta"], P["dims"], P["_line"]["building"]
LINE = P["_line"]
BY_ID = {x["id"]: x for x in P["parts"]}


def img64(path):
    p = HERE / path
    return ("data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
            if p.exists() else "")


def svg64(path):
    p = HERE / path
    return ("data:image/svg+xml;base64," + base64.b64encode(p.read_bytes()).decode()
            if p.exists() else "")


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ------------------------------------------------------------------ schematic
def schematic():
    """Input -> operations -> output, drawn rather than described.

    Everyone asks the same first question about a station: what goes in, what
    comes out, and what happens between. This answers it before the drawing
    does, and it fits on one page.
    """
    s = P["schematic"]
    rows = max(len(s["ops"]), len(s["in"]), len(s["out"]))
    rh, gap = 74, 16
    h = 70 + rows * (rh + gap)
    o = [f'<svg viewBox="0 0 1180 {h}" xmlns="http://www.w3.org/2000/svg" class="schem">']
    o.append('<defs><marker id="sa" markerWidth="9" markerHeight="9" refX="7" refY="3" '
             'orient="auto"><path d="M0,0 L8,3 L0,6 z" fill="#12873f"/></marker></defs>')
    for x, lab in ((10, "IN"), (400, "OPERATIONS"), (930, "OUT")):
        o.append(f'<text x="{x}" y="20" class="sh">{lab}</text>')

    def box(x, y, w, hh, cls, head, body=""):
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="7" class="{cls}"/>')
        o.append(f'<text x="{x + 14}" y="{y + 26}" class="sb">{esc(head)}</text>')
        for i, ln in enumerate(_wrap(body, 44)):
            o.append(f'<text x="{x + 14}" y="{y + 46 + i * 16}" class="ss">{esc(ln)}</text>')

    for i, t in enumerate(s["in"]):
        box(10, 36 + i * (rh + gap), 320, rh, "sin", "", t)
    for i, (tag, head, body) in enumerate(s["ops"]):
        y = 36 + i * (rh + gap)
        box(400, y, 470, rh, "sop", f"{tag}   {head}", body)
        if i:
            o.append(f'<path d="M635,{y - gap} L635,{y - 3}" class="sarr" '
                     f'marker-end="url(#sa)"/>')
    for i, t in enumerate(s["out"]):
        box(930, 36 + i * (rh + gap), 240, rh, "sout", "", t)
    o.append(f'<path d="M336,{36 + rh / 2} L392,{36 + rh / 2}" class="sarr" '
             f'marker-end="url(#sa)"/>')
    o.append(f'<path d="M876,{36 + rh / 2} L922,{36 + rh / 2}" class="sarr" '
             f'marker-end="url(#sa)"/>')
    o.append("</svg>")
    return "\n".join(o)


def _wrap(body, width):
    words, lines_, cur = str(body).split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines_.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    lines_.append(cur)
    return [x for x in lines_ if x]


# ------------------------------------------------------------------ tables
def kv_rows(pairs):
    return "".join(f"<tr><td class=k>{esc(a)}</td><td>{esc(b)}</td></tr>" for a, b in pairs)


def footprint_rows():
    room = BLD["length"] * BLD["width"] / 1e6
    return [
        ("Envelope W x D x H", f'{D["env_x1"]} x {D["env_depth"]} x {D["env_h"]} mm'),
        ("Floor area", f'{D["area_m2"]} m2 of the {room:.0f} m2 room '
                       f'({100 * D["area_m2"] / room:.0f}%)'),
        ("Working height", f'{D["bench_h"]} mm worktop'),
        ("Row and wall", f'row {D["row"]}, hard against the {D["wall"]} wall, '
                         f'{BLD["wall_clearance"]} mm wall clearance behind it'),
        ("Origin in the room", f'x {D["origin_x"]} mm, y {D["origin_y"]} mm '
                               f'(room origin is the south-west corner)'),
        ("Occupies", f'x {D["abs_x0"]}..{D["abs_x1"]} mm, '
                     f'y {D["abs_y0"]}..{D["abs_y1"]} mm'),
        ("Operator clearance", f'{D["walkway"]} mm central walkway across the open face'),
        ("Aisle to the next block in the row", f'{D["aisle"]} mm'),
        ("Headroom above the block", f'{BLD["height"] - D["env_h"]} mm clear '
                                     f'under the {BLD["height"]} mm ceiling'),
    ]


def order_rows():
    """What you actually have to buy, separated from what you make."""
    return "".join(
        f"<tr><td><b>{esc(x['name'])}</b><div class=sub>{esc(x['supplier'])}</div></td>"
        f"<td class=mono>{esc(x['sku'])}</td><td class=n>{x['qty']}</td>"
        f"<td class=r>{x['line_eur']:.2f}</td></tr>"
        for x in P["parts"] if x["in_line_bom"] and x["supplier"] not in
        ("Shop-fabricated", "Shop-assembled"))


def bom_rows():
    return "".join(
        f"<tr><td class=n>{x['item']}</td><td><b>{esc(x['name'])}</b>"
        f"<div class=sub>{esc(x['spec'])}</div></td>"
        f"<td class=mono>{esc(x['sku'])}</td><td>{esc(x['supplier'])}</td>"
        f"<td class=n>{x['qty']}</td><td class=r>{x['unit_eur']:.2f}</td>"
        f"<td class=r>{x['line_eur']:.2f}</td>"
        f"<td class=n>{'&#9679;' if x['in_line_bom'] else '&#9675;'}</td></tr>"
        for x in P["parts"])


def signoff_rows():
    return "".join(f"<tr><td>{esc(a)}</td><td class=mono>{esc(b)}</td><td></td><td></td></tr>"
                   for a, b in P["sign_off"])


def failure_rows():
    return "".join(
        f"<tr><td><b>{esc(a)}</b></td><td>{esc(b)}</td><td>{esc(c)}</td></tr>"
        for a, b, c in P["operation"]["failure_modes"])


def software_rows():
    return "".join(
        f"<tr><td><b>{esc(a)}</b></td><td class=mono>{esc(b)}</td>"
        f"<td class=n>{esc(c)}</td><td>{esc(d)}</td></tr>"
        for a, b, c, d in P["software"]["components"])


def step_html(s):
    src = img64(f"renders/step_{s['n']:02d}.png")
    parts = "".join(
        f'<li><b>{BY_ID[i]["item"]}</b>{esc(BY_ID[i]["name"])}'
        f'<span class="q">x{BY_ID[i]["qty"]}</span></li>'
        for i in s["parts"]) or '<li class="none">No new parts — commissioning only</li>'
    img = (f'<img src="{src}" alt="Step {s["n"]}">' if src else
           '<div class="noimg">step render pending</div>')
    return f"""
    <section class="step">
      <div class="shot">{img}<span class="stamp">{s['n']:02d}</span></div>
      <div class="body"><h3>Step {s['n']}</h3><p>{esc(s['text'])}</p>
        <ul class="parts">{parts}</ul>
        <div class="tf"><span><b>Tools</b> {esc(s['tools'])}</span>
             <span><b>Fasteners</b> {esc(s['fasteners'])}</span></div>
      </div>
    </section>"""


CSS = """
@page { size: A4 landscape; margin: 13mm 14mm; }
* { box-sizing: border-box; }
body { font: 13px/1.5 -apple-system,"Segoe UI",Roboto,sans-serif; color:#14181d;
       margin:0; padding:0; background:#fff; }
.page { break-after: page; padding-bottom: 4px; }
.page:last-child { break-after: auto; }
h1 { font-size:40px; margin:4px 0 6px; letter-spacing:-.6px; line-height:1.05; }
h2 { font-size:12px; letter-spacing:2px; text-transform:uppercase; color:#0b4f9e;
     border-bottom:1px solid #dde3ea; padding-bottom:6px; margin:0 0 12px; }
h3 { margin:2px 0 6px; font-size:16px; }
.kicker { font-size:11px; letter-spacing:2.4px; text-transform:uppercase;
          color:#0b4f9e; font-weight:700; }
.subtle { color:#6a7480; font-size:12.5px; }
.rule { border:0; border-top:3px solid #0b4f9e; margin:10px 0 16px; }
.cover { display:grid; grid-template-columns: 1.05fr 1fr; gap:26px; align-items:start; }
.cover img { width:100%; border-radius:8px; border:1px solid #dde3ea; display:block; }
.lede { font-size:14.5px; color:#2b333c; margin:14px 0 18px; }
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
td.k { font-weight:700; width:230px; }
.mono { font-family:ui-monospace,Menlo,Consolas,monospace; font-size:10.5px; color:#3a4450; }
.sub { color:#78828d; font-size:10.5px; }
tfoot { display: table-row-group; }   /* print once at the end, not on every page fragment */
tfoot td { background:#f2f5f8; font-weight:700; border:0; }
/* The GA sheet is A3 landscape, the same 1.414 aspect as the A4 landscape page
   it prints on — so it must be bounded by HEIGHT or it overflows onto a second
   sheet and leaves a blank one behind. */
.ga { max-height:144mm; max-width:100%; width:auto; border:1px solid #dde3ea;
      border-radius:4px; display:block; margin:0 auto; }
.views { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.views figure { margin:0; break-inside:avoid; }
.views img { width:100%; max-height:74mm; object-fit:contain; background:#fbfcfd;
             border:1px solid #dde3ea; border-radius:6px; display:block; }
.views figcaption { font-size:10.5px; color:#7b858f; margin-top:4px; }
.wide { grid-column: 1 / -1; }
.wide img { max-height:82mm; }
.step { display:grid; grid-template-columns:260px 1fr; gap:20px; align-items:start;
        padding:13px 0; border-bottom:1px solid #eef1f4; break-inside:avoid; }
.shot { position:relative; }
.shot img { width:100%; border-radius:6px; border:1px solid #dde3ea; display:block; }
.noimg { height:150px; background:#f2f5f8; border-radius:6px; display:grid;
         place-items:center; color:#9aa4ae; font-size:11px; }
.stamp { position:absolute; top:-7px; left:-7px; width:34px; height:34px; border-radius:50%;
         background:#0b4f9e; color:#fff; display:grid; place-items:center;
         font-weight:700; font-size:14px; }
.step p { margin:0 0 9px; color:#333c46; font-size:12.5px; }
.parts { list-style:none; margin:0 0 8px; padding:0; font-size:11.5px; }
.parts li { padding:4px 0; border-top:1px dashed #e2e7ec; color:#3a4450; }
.parts li b { display:inline-grid; place-items:center; width:18px; height:18px;
              border-radius:50%; background:#eaeff4; color:#0b4f9e; font-size:10px;
              margin-right:7px; }
.parts .q { float:right; color:#7b858f; font-variant-numeric:tabular-nums; }
.parts .none { color:#8d97a1; font-style:italic; }
.tf { display:grid; grid-template-columns:1fr 1fr; gap:12px; font-size:10.5px;
      color:#5a646e; background:#f7f9fb; border-radius:5px; padding:7px 9px; }
.tf b { color:#0b4f9e; letter-spacing:.6px; text-transform:uppercase; font-size:9.5px;
        display:block; }
.warn { background:#fff6e5; border-left:4px solid #e0a020; padding:11px 14px;
        border-radius:0 6px 6px 0; font-size:12.5px; margin:12px 0; }
.fit { background:#eef4fb; border-left:4px solid #0b4f9e; padding:11px 14px;
       border-radius:0 6px 6px 0; font-size:12.5px; margin:12px 0; }
.legend { font-size:10.5px; color:#7b858f; margin-top:7px; }
.open li { margin:0 0 8px; }
.open b { color:#b3540f; }
.two { display:grid; grid-template-columns:1fr 1fr; gap:26px; align-items:start; }
.two.wideleft { grid-template-columns:1.4fr 1fr; }
ol.proc { margin:0; padding-left:20px; font-size:12.5px; }
ol.proc li { margin:0 0 7px; }
.iface { border:1px solid #dde3ea; border-radius:7px; overflow:hidden; }
.iface header { background:#0b4f9e; color:#fff; padding:7px 12px; font-size:11px;
                letter-spacing:1.4px; text-transform:uppercase; font-weight:700; }
.iface table { font-size:11.5px; }
.schem { width:100%; height:auto; }
.schem .sh { font:700 13px sans-serif; fill:#0b4f9e; letter-spacing:1.6px; }
.schem .sb { font:700 14px sans-serif; fill:#12242f; }
.schem .ss { font:12px sans-serif; fill:#3a4450; }
.schem .sin  { fill:#f2f5f8; stroke:#aab4be; stroke-width:1.2; }
.schem .sop  { fill:#eef4fb; stroke:#0b4f9e; stroke-width:1.4; }
.schem .sout { fill:#eaf5ee; stroke:#12873f; stroke-width:1.4; }
.schem .sarr { fill:none; stroke:#12873f; stroke-width:2.2; }
footer { margin-top:14px; padding-top:8px; border-top:1px solid #eaeef2;
         font-size:10px; color:#98a2ac; display:flex; justify-content:space-between; }
"""

ROOM = f'{BLD["length"]} x {BLD["width"]} x {BLD["height"]} mm'
FOOT = (f'{M["project"]} &middot; {M["assembly"]} rev {M["rev"]} &middot; {M["date"]}'
        f' &middot; generated from 3d/engine/params.json + 3d/{M["block"].lower()}/params.json')

HTML = f"""<!doctype html><html><head><meta charset="utf-8">
<title>{M['assembly']} — {M['title']}</title>
<style>{CSS}</style></head><body>

<!-- ============================ 1. COVER ============================ -->
<section class="page">
  <div class="kicker">{M['project']}</div>
  <hr class="rule">
  <div class="cover">
    <div>
      <span class="badge">{M['block']} &nbsp;·&nbsp; REV {M['rev']}</span>
      <h1>{M['title']}</h1>
      <div class="subtle">{M['steps']} &nbsp;·&nbsp; {M['date']} &nbsp;·&nbsp;
           all dimensions in mm, all prices EUR ex VAT</div>
      <p class="lede">{esc(M['summary'])}</p>
      <div class="meta">
        <div><span>Envelope</span><b>{D['env_x1']} &times; {D['env_depth']} &times; {D['env_h']}</b></div>
        <div><span>Floor area</span><b>{D['area_m2']} m&sup2;</b></div>
        <div><span>Position in the room</span><b>x {D['abs_x0']}..{D['abs_x1']}, y {D['abs_y0']}..{D['abs_y1']}</b></div>
        <div><span>Working height</span><b>{D['bench_h']} mm</b></div>
        <div><span>Parts on this sheet</span><b>{len(P['parts'])}</b></div>
        <div><span>Block cost</span><b>EUR {P['total_eur']:,.2f}</b></div>
      </div>
    </div>
    <div>
      <img src="{img64('renders/hero.png')}" alt="{M['block']} assembled">
      <div class="fit"><b>Fits the warehouse.</b> {M['block']} occupies
        {D['env_x1']} &times; {D['env_depth']} mm on the {D['wall']} wall of the
        {ROOM} room, leaving the {D['walkway']} mm central walkway clear and
        {D['aisle']} mm of aisle to the next block in row {D['row']}.
        The <i>whole line</i> fits too — see CBDOO_00_Line_Master.pdf.</div>
      <div class="subtle">Model: <span class="mono">3d/{M['model']}</span> &middot;
        layout derived by <span class="mono">3d/engine/lineparams.py</span></div>
    </div>
  </div>
  <footer><span>{FOOT}</span><span>1 &middot; Cover</span></footer>
</section>

<!-- ============================ 2. SCHEMATIC ============================ -->
<section class="page">
  <h2>Process schematic — what goes in, what happens, what comes out</h2>
  {schematic()}
  <footer><span>{FOOT}</span><span>2 &middot; Schematic</span></footer>
</section>

<!-- ============================ 3. GA DRAWING ============================ -->
<section class="page">
  <h2>General arrangement — dimensioned plan, {M['scale']} on A3</h2>
  <img class="ga" src="{svg64(M['assembly'] + '_GA.svg')}" alt="GA sheet">
  <footer><span>{FOOT}</span><span>3 &middot; General arrangement</span></footer>
</section>

<!-- ============================ 4. VIEWS ============================ -->
<section class="page">
  <h2>Views from the model</h2>
  <div class="views">
    <figure class="wide"><img src="{img64('renders/plan.png')}" alt="Plan view">
      <figcaption>Plan, orthographic — the same geometry the GA sheet is drawn from.</figcaption></figure>
    <figure><img src="{img64('renders/elev.png')}" alt="Elevation">
      <figcaption>Elevation from the walkway, orthographic. Tallest point
        {D['env_h']} mm; {BLD['height'] - D['env_h']} mm clear to the ceiling.</figcaption></figure>
    <figure><img src="{img64('renders/hero.png')}" alt="Isometric">
      <figcaption>Isometric, as installed.</figcaption></figure>
  </div>
  <footer><span>{FOOT}</span><span>4 &middot; Views</span></footer>
</section>

<!-- ============================ 5. FOOTPRINT ============================ -->
<section class="page">
  <div class="two wideleft">
    <div>
      <h2>Footprint and position</h2>
      <table><tbody>{kv_rows(footprint_rows())}</tbody></table>
      <h2 style="margin-top:22px">What the building has to provide</h2>
      <table><tbody>{kv_rows(P['install'])}</tbody></table>
    </div>
    <div>
      <h2>Decide these first</h2>
      <ol class="open">
      {''.join(f'<li><b>{esc(a)}.</b> {esc(b)}</li>' for a, b in P['open_items'])}
      </ol>
      <h2 style="margin-top:22px">Heights</h2>
      <table><tbody>{kv_rows([(a, b + ' mm') for a, b in P['heights']])}</tbody></table>
    </div>
  </div>
  <footer><span>{FOOT}</span><span>5 &middot; Footprint</span></footer>
</section>

<!-- ============================ 6. BOM ============================ -->
<section class="page">
  <h2>What to order</h2>
  <table>
    <thead><tr><th>Item</th><th>Part no.</th><th style="text-align:center">Qty</th>
    <th style="text-align:right">EUR</th></tr></thead>
    <tbody>{order_rows()}</tbody>
  </table>
  <h2 style="margin-top:20px">Full bill of materials</h2>
  <table>
    <thead><tr><th>#</th><th>Description</th><th>Part no.</th><th>Supplier</th>
    <th style="text-align:center">Qty</th><th style="text-align:right">Unit</th>
    <th style="text-align:right">EUR</th><th style="text-align:center">BOM</th></tr></thead>
    <tbody>{bom_rows()}</tbody>
    <tfoot>
      <tr><td colspan="6">In the published line BOM &#9679;</td>
          <td class="r">{P['line_bom_eur']:,.2f}</td><td></td></tr>
      <tr><td colspan="6">Shop-fabricated, not in the published line BOM &#9675;</td>
          <td class="r">{P['shop_eur']:,.2f}</td><td></td></tr>
      <tr><td colspan="6">{M['block']} total, ex VAT</td>
          <td class="r">{P['total_eur']:,.2f}</td><td></td></tr>
    </tfoot>
  </table>
  <div class="legend">&#9679; counted in the EUR {P['_b']['subtotal_eur']:,.0f} that
    HARDWARE_BOM_EN.md publishes for {M['block']} &nbsp;&middot;&nbsp; &#9675; benches,
    fasteners and loom, quoted separately because the published figure never
    included them. Line total across all four blocks: EUR {LINE['total_eur']:,.0f}
    against a published envelope of EUR {LINE['checks']['cost_envelope_eur'][0]:,}–{LINE['checks']['cost_envelope_eur'][1]:,}.</div>
  <footer><span>{FOOT}</span><span>6 &middot; Bill of materials</span></footer>
</section>

<!-- ============================ 7. BUILD ============================ -->
<section class="page">
  <h2>Assembly sequence — {len(P['build_steps'])} steps</h2>
  <div class="warn"><b>Before you start.</b> {esc(P['tools'])} Isolate all power before
    wiring a motor or a cabinet. Extrusion cut ends are sharp — deburr before handling.
    The pouches are food-contact: every belt and tray must carry an EU 1935/2004
    certificate, filed before commissioning.</div>
  {''.join(step_html(s) for s in P['build_steps'])}
  <h2 style="margin-top:22px">Sign-off</h2>
  <table>
    <thead><tr><th>Check</th><th>Target</th><th>Measured</th><th>By</th></tr></thead>
    <tbody>{signoff_rows()}</tbody>
  </table>
  <footer><span>{FOOT}</span><span>7 &middot; Assembly</span></footer>
</section>

<!-- ============================ 8. OPERATION ============================ -->
<section class="page">
  <h2>Operation — how an operator runs {M['block']}</h2>
  <div class="two">
    <div>
      <div class="meta" style="grid-template-columns:1fr">
        <div><span>Cycle</span><b style="font-size:13px;font-weight:600">{esc(P['operation']['cycle'])}</b></div>
        <div><span>Staffing</span><b style="font-size:13px;font-weight:600">{esc(P['operation']['staffing'])}</b></div>
      </div>
      <h2 style="margin-top:18px">Running procedure</h2>
      <ol class="proc">
      {''.join(f'<li>{esc(x)}</li>' for x in P['operation']['procedure'])}
      </ol>
    </div>
    <div>
      <h2>Failure modes</h2>
      <table>
        <thead><tr><th>What goes wrong</th><th>Why</th><th>How you know</th></tr></thead>
        <tbody>{failure_rows()}</tbody>
      </table>
    </div>
  </div>
  <footer><span>{FOOT}</span><span>8 &middot; Operation</span></footer>
</section>

<!-- ============================ 9. INTERFACES ============================ -->
<section class="page">
  <h2>Interfaces — what arrives and what leaves</h2>
  <div class="two">
    <div class="iface"><header>Arrives at {M['block']}</header>
      <table><tbody>{kv_rows([(k.capitalize(), v) for k, v in P['interfaces']['in'].items()])}</tbody></table>
    </div>
    <div class="iface"><header>Leaves {M['block']}</header>
      <table><tbody>{kv_rows([(k.capitalize(), v) for k, v in P['interfaces']['out'].items()])}</tbody></table>
    </div>
  </div>
  <div class="fit"><b>Why the heights matter.</b> Where two blocks hand over on a belt,
    <span class="mono">lineparams.py</span> refuses a height step of more than
    {LINE['checks']['transfer_tol_mm']} mm — a lip anywhere along the line tips a
    pouch over. Where the hand-over is manual it reports it instead, because every
    manual hand-over is an operator the automation was meant to free up.</div>
  <footer><span>{FOOT}</span><span>9 &middot; Interfaces</span></footer>
</section>

<!-- ============================ 10. SOFTWARE ============================ -->
<section class="page">
  <h2>Software role — what the line software does for {M['block']}</h2>
  <p class="lede">{esc(P['software']['role'])}</p>
  <table>
    <thead><tr><th>Component</th><th>Runs on</th><th style="text-align:center">Status</th>
    <th>What it does for this block</th></tr></thead>
    <tbody>{software_rows()}</tbody>
  </table>
  <div class="warn">{esc(P['software']['notes'])}</div>
  <div class="legend">This section is descriptive. The software itself is specified in
    <span class="mono">software/SOFTWARE_PLAN.md</span>; no code is defined here.</div>
  <footer><span>{FOOT}</span><span>10 &middot; Software role</span></footer>
</section>

</body></html>
"""


def demo():
    out = HERE / f'{M["assembly"]}_Blueprint.html'
    out.write_text(HTML, encoding="utf-8")
    # the blueprint must actually carry the numbers it claims to be generated from
    for v in (D["bench_h"], D["env_x1"], D["env_depth"], D["abs_x0"], D["walkway"]):
        assert str(v) in HTML, f"derived value {v} never reached the blueprint"
    assert f"{P['total_eur']:,.2f}" in HTML
    for s in P["build_steps"]:
        assert f"Step {s['n']}<" in HTML, f"step {s['n']} missing"
        img = HERE / f"renders/step_{s['n']:02d}.png"
        assert img.exists(), f"step {s['n']} has no render at {img}"
    for r in ("hero.png", "plan.png", "elev.png"):
        assert (HERE / "renders" / r).exists(), f"missing render {r}"
    assert HTML.count('class="page"') == 10, "the blueprint is not 10 sections"
    kb = len(HTML.encode()) // 1024
    print(f'OK  {out.name}  |  10 sections  |  {len(P["build_steps"])} steps  |  '
          f'{len(BY_ID)} parts  |  {kb} KB self-contained')


if __name__ == "__main__":
    demo()
