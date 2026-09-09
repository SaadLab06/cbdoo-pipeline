"""Self-contained HTML assembly guide for CV-100 (print to PDF as-is).

Step text comes from params.json; step images come from the Blender `steps`
render. Parts named in a step are looked up in the same parts table the
drawing and the model use, so a step can never reference a part that is not
on the BOM.

    python guide.py   ->  CV-100_BuildGuide.html
"""
import base64, pathlib
from cvparams import load, HERE

P = load()
M, D = P["meta"], P["dims"]
BY_ID = {p["id"]: p for p in P["parts"]}


def img64(path):
    p = HERE / path
    return ("data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
            if p.exists() else "")


def step_html(s):
    src = img64(f"renders/step_{s['n']:02d}.png")
    parts = "".join(
        f'<li><b>{BY_ID[i]["item"]}</b> &nbsp;{BY_ID[i]["name"]}'
        f'<span class="q">x{BY_ID[i]["qty"]}</span></li>'
        for i in s["parts"] if i in BY_ID) or '<li class="none">No new parts — adjustment only</li>'
    img = f'<img src="{src}" alt="Step {s["n"]}">' if src else '<div class="noimg">render pending</div>'
    return f"""
    <section class="step">
      <div class="shot">{img}<span class="stamp">{s['n']:02d}</span></div>
      <div class="body">
        <h3>Step {s['n']}</h3>
        <p>{s['text']}</p>
        <ul class="parts">{parts}</ul>
      </div>
    </section>"""


def bom_rows():
    return "".join(
        f"<tr><td class=n>{p['item']}</td><td><b>{p['name']}</b>"
        f"<div class=sub>{p['spec']}</div></td>"
        f"<td class=mono>{p['sku']}</td><td>{p['supplier']}</td>"
        f"<td class=n>{p['qty']}</td><td class=r>{p['line_eur']:.2f}</td></tr>"
        for p in P["parts"])


HTML = f"""<!doctype html><meta charset="utf-8">
<title>{M['assembly']} Build Guide</title>
<style>
  @page {{ size: A4; margin: 14mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font: 14px/1.55 -apple-system, "Segoe UI", Roboto, sans-serif;
         color:#14181d; margin:0; padding:26px; background:#fff; max-width:960px; }}
  header {{ border-bottom:3px solid #0b4f9e; padding-bottom:16px; margin-bottom:22px; }}
  .kicker {{ font-size:11px; letter-spacing:2.4px; text-transform:uppercase; color:#0b4f9e;
            font-weight:700; }}
  h1 {{ font-size:30px; margin:6px 0 4px; letter-spacing:-.4px; }}
  .sub {{ color:#6a7480; font-size:13px; }}
  .hero {{ width:100%; border-radius:8px; margin:18px 0 26px; border:1px solid #dde3ea; }}
  .meta {{ display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin:18px 0 26px; }}
  .meta div {{ background:#f2f5f8; border-radius:6px; padding:10px 12px; }}
  .meta span {{ display:block; font-size:10px; letter-spacing:1.3px; text-transform:uppercase;
               color:#7b858f; font-weight:700; }}
  .meta b {{ font-size:16px; }}
  h2 {{ font-size:13px; letter-spacing:2px; text-transform:uppercase; color:#0b4f9e;
       border-bottom:1px solid #dde3ea; padding-bottom:7px; margin:34px 0 14px; }}
  table {{ width:100%; border-collapse:collapse; font-size:12.5px; }}
  th {{ background:#eaeff4; text-align:left; padding:8px 9px; font-size:10px;
       letter-spacing:1.1px; text-transform:uppercase; color:#4a545f; }}
  td {{ padding:8px 9px; border-bottom:1px solid #eaeef2; vertical-align:top; }}
  td.n {{ text-align:center; }} td.r {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .mono {{ font-family:ui-monospace,Menlo,Consolas,monospace; font-size:11.5px; color:#3a4450; }}
  .sub {{ color:#78828d; font-size:11px; }}
  tfoot td {{ background:#f2f5f8; font-weight:700; border:0; }}
  .step {{ display:grid; grid-template-columns:300px 1fr; gap:22px; align-items:start;
          padding:18px 0; border-bottom:1px solid #eef1f4; break-inside:avoid; }}
  .shot {{ position:relative; }}
  .shot img {{ width:100%; border-radius:7px; border:1px solid #dde3ea; display:block; }}
  .noimg {{ height:190px; background:#f2f5f8; border-radius:7px; display:grid;
           place-items:center; color:#9aa4ae; font-size:12px; }}
  .stamp {{ position:absolute; top:-8px; left:-8px; width:38px; height:38px; border-radius:50%;
           background:#0b4f9e; color:#fff; display:grid; place-items:center;
           font-weight:700; font-size:15px; box-shadow:0 2px 7px rgba(11,79,158,.4); }}
  .step h3 {{ margin:2px 0 7px; font-size:17px; }}
  .step p {{ margin:0 0 11px; color:#333c46; }}
  .parts {{ list-style:none; margin:0; padding:0; font-size:12.5px; }}
  .parts li {{ padding:5px 0; border-top:1px dashed #e2e7ec; color:#3a4450; }}
  .parts li b {{ display:inline-grid; place-items:center; width:19px; height:19px;
                border-radius:50%; background:#eaeff4; color:#0b4f9e; font-size:11px;
                margin-right:8px; }}
  .parts .q {{ float:right; color:#7b858f; font-variant-numeric:tabular-nums; }}
  .parts .none {{ color:#8d97a1; font-style:italic; }}
  .warn {{ background:#fff6e5; border-left:4px solid #e0a020; padding:12px 15px;
          border-radius:0 6px 6px 0; font-size:13px; margin:14px 0; }}
</style>
<header>
  <div class="kicker">{M['project']}</div>
  <h1>{M['assembly']} &nbsp;·&nbsp; {M['title']}</h1>
  <div class="sub">Assembly &amp; commissioning guide &nbsp;·&nbsp; Rev {M['rev']}
      &nbsp;·&nbsp; {M['date']} &nbsp;·&nbsp; all dimensions in mm</div>
</header>

<img class="hero" src="{img64('renders/cv100_exploded.png')}" alt="Exploded view">

<div class="meta">
  <div><span>Top of belt</span><b>{D['top_of_belt']} mm</b></div>
  <div><span>Belt width</span><b>{D['belt_width']} mm</b></div>
  <div><span>Module length</span><b>{D['length']} mm</b></div>
  <div><span>Parts cost</span><b>EUR {P['total_eur']:.2f}</b></div>
</div>

<div class="warn"><b>Before you start.</b> Tools: 3&nbsp;mm and 4&nbsp;mm hex keys,
13&nbsp;mm spanner, torque driver set to 5&nbsp;Nm, engineer's square, 1&nbsp;m
spirit level. Isolate all power before fitting the motor. Extrusion cut ends are
sharp — deburr before handling.</div>

<h2>Parts list</h2>
<table>
  <thead><tr><th>Item</th><th>Description</th><th>Part no.</th><th>Supplier</th>
  <th style="text-align:center">Qty</th><th style="text-align:right">EUR</th></tr></thead>
  <tbody>{bom_rows()}</tbody>
  <tfoot><tr><td colspan="5">Module total, ex VAT</td>
  <td class="r">{P['total_eur']:.2f}</td></tr></tfoot>
</table>

<h2>Assembly sequence — {len(P['build_steps'])} steps</h2>
{''.join(step_html(s) for s in P['build_steps'])}

<h2>Sign-off</h2>
<table>
  <thead><tr><th>Check</th><th>Target</th><th>Measured</th><th>By</th></tr></thead>
  <tbody>
    <tr><td>Top of belt, both ends</td><td class="mono">{D['top_of_belt']} &plusmn; 1 mm</td><td></td><td></td></tr>
    <tr><td>Frame level across length</td><td class="mono">&le; 1 mm</td><td></td><td></td></tr>
    <tr><td>Belt tracking, 3 revolutions</td><td class="mono">&le; 2 mm drift</td><td></td><td></td></tr>
    <tr><td>All M5 torqued</td><td class="mono">5 Nm</td><td></td><td></td></tr>
  </tbody>
</table>
"""


def demo():
    out = HERE / "CV-100_BuildGuide.html"
    out.write_text(HTML, encoding="utf-8")
    # a step may never cite a part that is not on the BOM
    for s in P["build_steps"]:
        for pid in s["parts"]:
            assert pid in BY_ID, f"step {s['n']} references unknown part '{pid}'"
    # every part must be placed by some step
    used = {i for s in P["build_steps"] for i in s["parts"]}
    missing = set(BY_ID) - used
    assert not missing, f"parts never installed by any step: {sorted(missing)}"
    print(f"OK  CV-100_BuildGuide.html  |  {len(P['build_steps'])} steps  |  "
          f"{len(BY_ID)} parts all accounted for")


if __name__ == "__main__":
    demo()
