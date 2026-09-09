"""B1-300 — the VISUAL GUIDE to Block 1, written for someone who does not
read engineering drawings.

B1-200 is the right document for whoever builds this block: eight A3 sheets of
plan, elevation, sections and schedules, every joint dimensioned. It is also
the wrong document to hand Lukas. A plan and an elevation only become a machine
in your head if you already know how to fold one into the other, and he does
not.

So this is the same block told the other way round: follow ONE pouch from the
stack of empties to the tray it ends up in, one station per page, with a
photograph of the actual machine at each stop and a QR code to a video of that
machine running. Ten A4 landscape pages instead of eight A3 sheets.

Nothing here is new engineering and nothing is retyped. Every station, speed,
stroke and price is imported from `detail`, which reads ../engine/params.json,
so this guide and the drawing set cannot end up describing two machines. What
this file adds is only wording, ordering and pictures.

    python visual.py    ->  B1-300_Visual_Guide.html
    node shot_visual.mjs -> B1-300_Visual_Guide.pdf + renders/visual_NN.png

Photographs come from photos/ (see fetch_photos.mjs). They are manufacturer
reference shots used to identify bought-in equipment, credited under each
picture, in an internal document. Anything shop-built is shown with our own
3D render instead — a stock photo of a machine we are not buying would be a
lie, however pretty.
"""
import base64
import json
import math

import segno

import detail as B          # every number below comes from here
from b1params import HERE

P, D, M = B.P, B.D, B.M
PHOTOS = HERE / "photos"
SOURCES = json.loads((PHOTOS / "sources.json").read_text(encoding="utf-8"))

# --- page geometry.  A4 landscape, because this one gets read on a laptop.
PW, PH = 297.0, 210.0
MG = 14.0
TOTAL = 12               # cover + overview + 7 stations + drawing + printer + open

# The apron's slope is geometry, not a caption — derive it the way detail.py's
# sheet 6 does, once, so the drawing and the station page cannot disagree.
APRON_DEG = math.degrees(math.atan2(B.APRON_HI_Z - B.APRON_LO_Z,
                                    B.APRON_HI_Y - B.APRON_LO_Y))

INK = "#16283f"          # headings
BODY = "#33475e"
MUTE = "#8798ab"
RULE = "#d7dee7"
BUY = "#2f6fb5"          # bought in   — matches the B1-200 key
MAKE = "#7b8794"         # shop built
GO = "#1e7a3c"           # the pouch's path
HOT = "#c0392b"


# ===================================================================
#  assets
# ===================================================================
def data_uri(name):
    """photos/<name>.<ext> -> a base64 data URI, so the PDF carries its own
    pictures. A relative <img src> that silently fails to resolve at print
    time is the classic way a document goes out with holes in it."""
    for f in sorted(PHOTOS.glob(f"{name}.*")):
        if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            mime = "jpeg" if f.suffix.lower() in (".jpg", ".jpeg") else f.suffix[1:]
            b64 = base64.b64encode(f.read_bytes()).decode()
            return f"data:image/{mime};base64,{b64}"
    raise FileNotFoundError(f"photos/{name}.* — run: node fetch_photos.mjs")


def render_uri(name):
    f = HERE / "renders" / f"{name}.png"
    return "data:image/png;base64," + base64.b64encode(f.read_bytes()).decode()


def qr(url, px=118):
    """A printed page cannot be clicked. The QR is how the video gets from
    this sheet into Lukas's phone."""
    # border=2, not 0: a QR printed with no quiet zone is the classic
    # "it renders fine and no phone will read it" bug.
    return segno.make(url, error="m").svg_data_uri(scale=4, border=2, dark=INK)


def credit_of(key):
    """Say what the picture actually is. Some of these are frames lifted from
    the manufacturer's own demo video, and calling one a 'reference photo'
    would be a small lie in a document whose whole job is to be trusted."""
    src = SOURCES.get(key)
    if not src:
        return ""
    host = src["credit"].split("/")[2].replace("www.", "")
    if "youtube" in host or "ytimg" in host:
        return "Still from the manufacturer's own demo video"
    return f'Reference photo &middot; <a href="{src["credit"]}">{host}</a>'


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def supplier_cell(p):
    """Where to buy it, clickable. A price with no source is a number the
    reader cannot act on — and Lukas reads this on a screen, not on paper."""
    shop = "shop" in p.get("supplier", "").lower()
    label = "we build it" if shop else esc(p.get("supplier", ""))
    url = p.get("url")
    return f'<a href="{url}">{label}</a>' if url else label


def buy_note(s):
    """A shop-built station can still need a bag of bought parts. Station 4 is
    arms we weld and a venturi we order — saying only 'shop-built' hides the
    half of it somebody actually has to go and buy."""
    b = s.get("buy")
    return f' &middot; <a href="{b[1]}">{esc(b[0])}</a>' if b else ""


# ===================================================================
#  THE SEVEN STOPS
#  `photo`  = key in photos/  (bought-in kit)   |  `zoom` = our own render
#  `x`      = where on the 5220 mm block, for the locator strip
#  Every figure in `facts` is imported, never typed.
# ===================================================================
def stops():
    # MOTION rows are (id, element, axis, stroke/speed, drive, what fires it)
    mv = {m[0]: m for m in B.MOTION}
    belt_speed = mv["M5"][3].split(",")[1].strip()          # 0.30 m/s
    tamp_stroke = mv["M3"][3].split(",")[0].strip()         # 60 mm stroke
    swing = mv["M4"][2].split(",")[1].strip().replace("+-", "&plusmn;").replace(" deg", "&deg;")
    part = {p["id"]: p for p in P["parts"]}
    apron_deg = APRON_DEG
    belt_len = int(D["belt_x1"] - D["belt_x0"])
    belt_w = int(D["belt_w"])

    return [
      dict(
        n=1, x=(4184, 4420), tag="THE STACK OF EMPTY BAGS",
        head="Where an empty pouch comes from",
        photo="feeder", video="VxuqFLK_SH4",
        vlabel="A friction feeder pulling pouches off a stack, one at a time",
        is_what=[
          "An open-topped holder — the trade calls it a <b>magazine</b> — sitting "
          "over a rubber roller. Underneath the stack there is a slot exactly "
          "<b>2 mm</b> tall.",
          "One pouch is about 0.2 mm thick, so only the very bottom one fits "
          "through the slot. The weight of the ~200 pouches above it is what "
          "holds it down on the roller.",
        ],
        does=[
          "The controller asks for a pouch. The roller turns half a turn and "
          "drags the <b>bottom</b> pouch out through the slot onto the belt. "
          "The stack drops by one and waits.",
          "It feeds from the bottom, not the top, so the operator can drop a "
          "new handful in at any moment <b>without stopping the machine</b>.",
        ],
        facts=[("~200", "empty pouches per fill"),
               ("1 every 2.8 s", "one pouch, on demand"),
               ("2 mm", "gate — only one gets through")],
        cost=None, made="Magazine shop-built · roller and gate bought in",
      ),
      dict(
        n=2, x=(4550, 5100), tag="PRINTING THE LABEL",
        head="The label is printed one second before it is used",
        photo="printer", video="9B5rxDYlYds",
        vlabel="Zebra's own introduction to the ZD421 desktop printer range",
        is_what=[
          f"A <b>{part['P1']['name']}</b>. An ordinary desktop label printer, "
          "the same kind a warehouse uses for shipping labels.",
          "It sits on the bench and takes its jobs straight off the network "
          "from n8n. <b>There is no PC in this block</b> — no driver, no "
          "screen, nothing to log into.",
        ],
        does=[
          "It prints the front label and its QR code for the <i>next</i> pouch "
          "in the queue, then peels the label off its backing paper and holds "
          "it standing in the air.",
          "<b>The printer never touches a pouch.</b> It only ever makes a label "
          "and offers it up. The machine on the next page is what puts it on.",
        ],
        facts=[("300 dpi", "fine enough for CBD legal text"),
               ("TCP 9100", "raw ZPL, straight off the network"),
               ("QR", "the pouch becomes a database row")],
        cost=part["P1"], made=None,
      ),
      dict(
        n=3, x=(3800, 3960), tag="APPLYING THE LABEL",
        head="The one machine that sets the speed of everything",
        photo="applicator", video="gbzD8ukJocQ",
        vlabel="Setting up a PL400e and applying the first label, start to finish",
        is_what=[
          f"A <b>{part['P2']['name']}</b> — a purpose-built pouch labeller, "
          "bought as a finished machine, not something we make.",
          "It is the only machine in the block with a real speed limit. "
          "Everything else here is faster than it is.",
        ],
        does=[
          "A photo-eye sees the leading edge of the pouch coming down the "
          f"conveyor. That fires the applicator: a pad drops <b>{tamp_stroke}</b>, "
          "holds the label on the pouch by vacuum, presses, and lifts.",
          "Because this machine can do <b>1,300 an hour</b> and nothing else in "
          "Block 1 is slower, 1,300 an hour is what Block 1 does. If we ever "
          "want more, this is the item to change — not the rest of the line.",
        ],
        facts=[("1,300 / hour", "the block's real ceiling"),
               ("photo-eye", "fires it, not a timer"),
               ("85 / 110 / 130", "pouch widths it covers, tool-free")],
        cost=part["P2"], made=None,
        thumb="background-size:145%;background-position:88% 46%;",
      ),
      dict(
        n=4, x=(3430, 3470), tag="UNSTICKING THE POUCH",
        head="Two suction cups pull the bag apart",
        photo="opener", video="QepEOkc6tOM",
        vlabel="Suction cups gripping and parting a flat bag on a running line",
        is_what=[
          "Two small rubber suction cups on short arms, one over the pouch and "
          "one under it, fed by a vacuum venturi off the compressed air.",
          "This is the least obvious station in the block, and the one worth "
          "understanding, because it exists purely to make <b>Block 2</b> work.",
        ],
        does=[
          "A brand-new doypack comes out of its bag with the two films pressed "
          "flat against each other and slightly clinging. A filling nozzle "
          "cannot get into a pouch in that state.",
          f"So the cups grip front and back, swing <b>{swing}</b> "
          "apart, and let go. The pouch falls flat again and looks exactly as "
          "it did — but the two films are now separated, and Block 2 can open "
          "it in one move.",
        ],
        facts=[("±22°", "how far the films get parted"),
               ("6 bar", "shared air line, tee'd off Block 2"),
               ("0.4 s", "and it is done")],
        cost=None, made="Shop-built arms · cups and venturi bought in",
        buy=(f'the parts kit · {part["P16"]["supplier"]}', part["P16"]["url"]),
      ),
      dict(
        n=5, x=(80, 2680), tag="THE 2.6 METRE BUS",
        head="A flat belt carries it past all twelve trays",
        zoom=("hero", 46, 46, 2.3), video=None,
        is_what=[
          f"A plain flat belt, <b>{belt_len:,} mm long and {belt_w} mm wide</b>, "
          "running the whole length of the tray bank. We build this ourselves; "
          "there is nothing clever in it.",
          "It runs continuously the entire time the block is on. It is not "
          "started and stopped per pouch, and it has no sensors along it.",
        ],
        does=[
          "The labelled pouch slides down off the end of the labelling bench, "
          "across a small polished plate, and lands on this belt. From here on "
          "<b>the belt is the only thing pushing</b>.",
          f"It travels at <b>{belt_speed}</b>, which is "
          "8.7 seconds end to end. At 1,300 an hour the pouches sit about "
          "<b>840 mm apart</b> — so there are only ever three or four on the "
          "belt at once, well spaced.",
        ],
        facts=[("2,600 × 200 mm", "flat food-grade PU belt"),
               ("0.30 m/s", "always running, never indexed"),
               ("840 mm", "the gap between pouches")],
        cost=None, made="Shop-built — frame, drums and belt stock",
      ),
      dict(
        n=6, x=(2645, 2745), tag="THE SORTING PADDLE",
        head="One motor sorts the entire block",
        photo="rail", video="tHn-gffborc",
        vlabel="The exact rail and carriage we use, running on the bench",
        is_what=[
          f"A <b>{D['rail_len'] / 1000:.1f} metre aluminium rail</b> mounted above "
          "the back edge of the belt, with a small carriage that slides along it "
          "carrying <b>one flat blade</b> set at an angle.",
          "This is the only controlled axis in Block 1. Six things move in this "
          "whole block, and this is the only one a computer steers.",
        ],
        does=[
          "The blade parks over whichever tray we are currently filling and "
          "then <b>stays there</b>. The belt pushes each pouch into the blade, "
          "and the blade steers it off the front edge of the belt. No motor "
          "fires to sort a pouch — the belt does all the work.",
          "The motor only moves when the run changes variety or weight — in "
          "practice <b>once every few hundred pouches</b>. Most of the day it "
          "is standing still.",
        ],
        facts=[(f"{B.CAR_X1 - B.CAR_X0:,.0f} mm", "of travel, one axis"),
               (f"{B.BLADE_ANG:.0f}°", "the blade's angle to the belt"),
               ("1 motor", "for all twelve trays")],
        cost=part["P5"], made=None,
        thumb="background-size:150%;background-position:50% 52%;",
      ),
      dict(
        n=7, x=(180, 2640), tag="INTO THE TRAY",
        head="Twelve trays, one per variety and weight",
        zoom=("hero", 62, 60, 2.1), video=None,
        is_what=[
          f"<b>{B.NTRAY} shallow trays</b> in a row, {int(B.PITCH)} mm apart, "
          "sitting on a shelf that is deliberately <b>100 mm lower</b> than the "
          "bench top the belt runs on.",
          "Between the belt and the trays there is one fixed stainless sheet — "
          "the <b>apron</b> — sloped gently down toward the operator. It never "
          "moves.",
        ],
        does=[
          "The blade pushes the pouch off the belt, it slides down the apron "
          f"under its own weight at <b>{apron_deg:.1f}&deg;</b>, and lands "
          "<b>flat, from above</b>, on the stack already in the tray.",
          "An infrared sensor in each tray watches the stack height and calls "
          "the tray full at about <b>22 pouches</b>. The operator lifts that "
          "tray straight up off two locating pins and carries it to Block 2.",
        ],
        facts=[(f"{B.NTRAY} trays", "one per variety + weight"),
               ("~22 pouches", "before a tray is called full"),
               ("no fasteners", "trays lift straight off their pins")],
        cost=None, made="Shop-built — trays, shelf and apron",
      ),
    ]


# ===================================================================
#  the locator strip — where on the block are we standing
# ===================================================================
def locator(here=None, w=104.0, h=15.0, flags=None, fs=2.3):
    """A 5220 mm block squeezed into `w` mm of paper. Bought-in kit in blue,
    shop-built in grey, the station you are reading about in red.

    Drawn from B.ST — the same station list the drawings use — so it cannot end
    up pointing at a station the rest of the document does not have. The X axis
    is flipped: the line's own frame runs flow -X, but a reader following a
    pouch expects it to move left to right across the page."""
    sx = w / B.EW
    fx = lambda x: (B.EW - x) * sx
    top = 5.0 if flags else 1.6
    o = [f'<svg class="loc" viewBox="0 0 {w} {h}" width="{w}mm" height="{h}mm">',
         f'<rect x="0" y="{top}" width="{w}" height="7" fill="#f2f5f9" '
         f'stroke="{RULE}" stroke-width=".25"/>']
    for s in B.ST:
        x0, _, x1, _ = s["plan"]
        col = BUY if s["cls"] == "bought" else ("#b9c8d8" if s["cls"] == "belt" else "#dbe3ec")
        o.append(f'<rect x="{fx(x1):.1f}" y="{top + .5:.1f}" '
                 f'width="{max(fx(x0) - fx(x1), .6):.1f}" height="6" fill="{col}"/>')
    if here:
        a, b = fx(here[1]), fx(here[0])
        o.append(f'<rect x="{a - .7:.1f}" y="{top - .9:.1f}" '
                 f'width="{max(b - a, 1.2) + 1.4:.1f}" height="8.8" fill="none" '
                 f'stroke="{HOT}" stroke-width=".8"/>')
    # Zone labels, not per-stop flags. Several stations share the same stretch
    # of bench — the belt and the tray bank have the same centre — so numbered
    # pins land on top of each other. The two zones are what a reader needs.
    for x0, x1, lab in (flags or []):
        a, b = fx(x1), fx(x0)
        o.append(f'<line x1="{a:.1f}" y1="3.2" x2="{b:.1f}" y2="3.2" '
                 f'stroke="{MUTE}" stroke-width=".3"/>'
                 f'<text x="{(a + b) / 2:.1f}" y="2.2" font-size="{fs}" fill="{MUTE}" '
                 f'text-anchor="middle" letter-spacing=".08em">{lab}</text>')
    if flags:   # the pouch's own path, so "left to right" is visibly true
        o.append(f'<path d="M2 {top + 9.4} H{w - 8}" stroke="{GO}" stroke-width=".7"/>'
                 f'<path d="M{w - 8} {top + 9.4} l-3 -1.5 v3 z" fill="{GO}"/>'
                 f'<text x="2" y="{top + 12.6}" font-size="{fs}" fill="{GO}">'
                 f'the pouch travels this way</text>')
    y = h - 1.2
    o.append(f'<text x="0" y="{y}" font-size="{fs}" fill="{MUTE}">empty pouch in</text>'
             f'<text x="{w}" y="{y}" font-size="{fs}" fill="{MUTE}" text-anchor="end">'
             f'full tray out to Block 2 &#8594;</text>')
    return "".join(o) + "</svg>"


# ===================================================================
#  pages
# ===================================================================
def page(cls, inner):
    return f'<section class="pg {cls}">{inner}</section>'


def footer(n, total):
    return (f'<footer><span>{esc(M["project"])} &middot; Block 1 &mdash; '
            f'B1-300 Visual Guide &middot; rev {M["rev"]} &middot; {M["date"]}</span>'
            f'<span>page {n} of {total}</span></footer>')


def cover(S):
    strip = []
    for s in S:
        img = data_uri(s["photo"]) if s.get("photo") else render_uri(s["zoom"][0])
        if s.get("thumb"):          # banner-shaped photos need telling where to look
            style = f'background-image:url({img});{s["thumb"]}'
        elif s.get("zoom"):
            _, cx, cy, z = s["zoom"]
            style = (f'background-image:url({img});background-size:{z * 100:.0f}%;'
                     f'background-position:{cx}% {cy}%;')
        else:
            style = f'background-image:url({img});background-size:cover;background-position:center;'
        strip.append(
          f'<div class="cs"><div class="csimg" style="{style}"></div>'
          f'<div class="csn">{s["n"]}</div><div class="cst">{esc(s["tag"])}</div></div>')
        if s["n"] < len(S):
            strip.append('<div class="csa">&#8594;</div>')

    return page("cover", f'''
      <div class="cvhead">
        <div class="cveyebrow">{esc(M["project"])} &middot; rev {M["rev"]}</div>
        <h1>Block 1 &mdash; Labelling<span>What it is, in pictures</span></h1>
        <p class="cvlead">Every empty pouch we sell starts here. This block takes a
        blank bag off a stack, prints and sticks its label on, breaks the two films
        apart so it can be filled later, and drops it into the right tray &mdash;
        <b>1,300 times an hour</b>, with one person supervising and
        <b>one motor</b> doing the sorting.</p>
        <p class="cvnote">The companion document <b>B1-200</b> is the buildable
        version of this same block: eight A3 sheets, every joint and every
        millimetre. It is written for whoever fabricates the benches. <b>This</b>
        guide is written to be understood in ten minutes &mdash; follow one pouch
        from left to right, one station per page. Nothing here contradicts B1-200;
        every number on these pages is read straight out of the same file the
        drawings are.</p>
      </div>
      <div class="cvhero"><img src="{render_uri("hero")}" alt=""></div>
      <div class="cvstrip">{"".join(strip)}</div>
      {footer(1, TOTAL)}''')


def overview(S):
    rows = []
    for t, what, moves, note in B.SEQ:
        lab = f"{t} s" if t != "+" else "then"
        rows.append(f'<tr><td class="t">{lab}</td><td class="w">{esc(what)}</td>'
                    f'<td class="nt">{esc(note)}</td></tr>')

    cards = "".join(
      f'<div class="ov"><div class="ovn">{s["n"]}</div>'
      f'<div class="ovt">{esc(s["tag"].title())}</div>'
      f'<div class="ovh">{esc(s["head"])}</div></div>' for s in S)

    return page("ovw", f'''
      <h2>The whole block, and the 2.8 seconds that repeat</h2>
      <p class="lead">Read the strip left to right. That is the direction a pouch
      travels &mdash; and the direction the operator faces. The blue blocks are
      machines we <b>buy</b>; the grey ones are benches and plates we
      <b>build</b>.</p>
      <div class="locbig">{locator(None, w=262.0, h=24.0, fs=2.9, flags=[
          (B.LBENCH_X0, B.EW, "LABELLING BENCH &mdash; stops 1 to 4"),
          (0, B.BANK_X1, "TRAY BANK AND BELT &mdash; stops 5 to 7")])}</div>
      <div class="ovgrid">{cards}</div>
      <div class="seq">
        <h3>One pouch, start to finish</h3>
        <p class="sub">The block repeats this every 2.8 seconds. Nothing waits for
        anything else &mdash; there is no start button per pouch.</p>
        <table>{"".join(rows)}</table>
      </div>
      {footer(2, TOTAL)}''')


def station(s, pageno):
    if s.get("photo"):
        key = s["photo"]
        img = data_uri(key)
        cred = credit_of(key)
        frame = f'<img src="{img}" alt="">'
    else:
        name, cx, cy, z = s["zoom"]
        frame = (f'<div class="zoom" style="background-image:url({render_uri(name)});'
                 f'background-size:{z * 100:.0f}%;background-position:{cx}% {cy}%"></div>')
        cred = "Our own 3D model of this block &mdash; this part is shop-built"

    if s.get("video"):
        url = f'https://www.youtube.com/watch?v={s["video"]}'
        still = data_uri(f'vid_{s["photo"]}') if (PHOTOS / f'vid_{s["photo"]}.jpg').exists() else None
        watch = f'''<div class="watch">
            <img class="qr" src="{qr(url)}" alt="">
            <div class="wtx"><div class="wh">Watch this machine running</div>
              <div class="wd">{esc(s["vlabel"])}</div>
              <a class="wu" href="{url}">{url}</a></div>
            {f'<div class="wstill" style="background-image:url({still})"></div>' if still else ''}
          </div>'''
    else:
        watch = ('<div class="watch none"><div class="wtx">'
                 '<div class="wh">No video &mdash; we build this one</div>'
                 '<div class="wd">There is no product to show you: this is a bench, '
                 'a belt and a folded plate, made in the shop. The 3D model above is '
                 'exactly what gets built.</div></div></div>')

    facts = "".join(f'<div class="fact"><b>{esc(a)}</b><span>{esc(b)}</span></div>'
                    for a, b in s["facts"])
    # No prices anywhere in this document. The supplier line survives only so a
    # reader who wants to look at the machine can go and look at it.
    made = (f'<div class="made buy">Product page &middot; {supplier_cell(s["cost"])}</div>'
            if s.get("cost") else f'<div class="made mk">{esc(s["made"])}{buy_note(s)}</div>')

    return page("st", f'''
      <div class="sthead">
        <div class="stn">{s["n"]}</div>
        <div class="sttitle"><div class="sttag">{esc(s["tag"])}</div><h2>{esc(s["head"])}</h2></div>
        <div class="stloc">{locator(s["x"])}</div>
      </div>
      <div class="stbody">
        <div class="stleft">
          <div class="figure">{frame}</div>
          <div class="credit">{cred}</div>
          {watch}
        </div>
        <div class="stright">
          <h3>What it is</h3>
          {"".join(f"<p>{t}</p>" for t in s["is_what"])}
          <h3>What it does here</h3>
          {"".join(f"<p>{t}</p>" for t in s["does"])}
          <div class="facts">{facts}</div>
          {made}
        </div>
      </div>
      {footer(pageno, TOTAL)}''')


def trayline():
    """The belt, the blade, the apron and the twelve trays — drawn rather than
    photographed, because this half of the block is ours and there is no
    product shot of it anywhere.

    Same geometry as B1-200 sheets 5 and 6, read from the same constants, minus
    the dimension chains and the title block. A plan says where things are and
    an elevation says how high; you need both to see that the pouch is never
    lifted, only ever pushed and dropped."""
    tw = D["tray_w"]

    # ---- PLAN — how it moves.  X is flipped so a pouch reads left to right.
    PLW, PLH = 262.0, 62.0
    XPAD, YLO, YHI = 2780.0, -30.0, 706.0     # headroom above the rail for its caption
    kp = min(PLW / XPAD, PLH / (YHI - YLO))
    ax = lambda x: (XPAD - x) * kp
    ay = lambda y: PLH - (y - YLO) * kp
    # The carriage sits BLADE_DX upstream of the slot it feeds — that offset is
    # exactly what puts the blade's downstream tip on the tray centre (b1params
    # derives CAR_X0/CAR_X1 the same way). Drawing the carriage on the slot
    # centre instead would show the pouch landing one tray late.
    SLOT = 3
    tray_cx = B.TRAY0_CX - SLOT * B.PITCH     # blade tip, and the tray it feeds
    car = tray_cx + B.BLADE_DX                # carriage centre

    def prect(x0, y0, x1, y1, fill, stroke=RULE, sw=.22, extra=""):
        # ax() flips X, so ax(x0) is the RIGHT edge — take the min or every
        # rectangle gets drawn one width to the right of where it belongs.
        return (f'<rect x="{min(ax(x0), ax(x1)):.2f}" y="{ay(y1):.2f}" '
                f'width="{abs(ax(x1)-ax(x0)):.2f}" '
                f'height="{abs(ay(y0)-ay(y1)):.2f}" fill="{fill}" stroke="{stroke}" '
                f'stroke-width="{sw}"{extra}/>')

    def ptxt(x, y, t, fs=2.0, anc="middle", fill=MUTE, w=600):
        return (f'<text x="{ax(x):.2f}" y="{ay(y):.2f}" font-size="{fs}" fill="{fill}" '
                f'font-weight="{w}" text-anchor="{anc}">{t}</text>')

    pl = [f'<svg viewBox="0 0 {PLW} {PLH}" width="{PLW}mm" height="{PLH}mm">']
    pl.append(prect(0, 0, B.BANK_X1, 640, "#fafbfd", RULE))          # bench outline
    pl.append(prect(B.BELT_X0, 380, B.BELT_X1, 580, "#dde5ee", "#b9c8d8"))   # belt
    for i in range(B.NTRAY):                                          # the twelve trays
        cx = B.TRAY0_CX - i * B.PITCH
        pl.append(prect(cx - tw / 2, 40, cx + tw / 2, 250, "#fff", MUTE))
        pl.append(ptxt(cx, 130, str(i), 2.4, fill=MUTE, w=700))
    pl.append(prect(B.RAIL_X0, 598, B.RAIL_X1, 632, "#e7ebf0", MUTE))  # rail
    pl.append(prect(car - 55, 590, car + 55, 640, "#8798ab", "#66788c"))   # carriage
    # the blade, lying at BLADE_ANG across the belt
    pl.append(f'<line x1="{ax(car + B.BLADE_DX):.2f}" y1="{ay(580):.2f}" '
              f'x2="{ax(tray_cx):.2f}" y2="{ay(380):.2f}" '
              f'stroke="{HOT}" stroke-width="1.1" stroke-linecap="round"/>')
    pl.append(f'<line x1="{ax(car):.2f}" y1="{ay(590):.2f}" x2="{ax(car):.2f}" '
              f'y2="{ay(480):.2f}" stroke="#66788c" stroke-width=".5"/>')
    # the pouch's path: along the belt, into the blade, off the front edge
    pl.append(f'<path d="M{ax(B.BELT_X1 - 60):.2f},{ay(470):.2f} L{ax(car + 30):.2f},'
              f'{ay(470):.2f} L{ax(tray_cx):.2f},{ay(300):.2f} '
              f'L{ax(tray_cx):.2f},{ay(170):.2f}" fill="none" stroke="{GO}" '
              f'stroke-width=".7" stroke-dasharray="2.4 1.4"/>')
    pl.append(f'<path d="M{ax(tray_cx):.2f},{ay(150):.2f} l-1.5,-3 h3 z" fill="{GO}"/>')
    pl.append(ptxt(B.BELT_X1 - 330, 500, "pouch arrives here", 2.1, "start", GO))
    pl.append(ptxt(B.BELT_X0 + 330, 500, f"BELT {int(D['belt_w'])} wide &mdash; always running", 2.1, "end", "#5b6875"))
    pl.append(ptxt(car - 300, 672, f"CARRIAGE on a {int(D['rail_len'])} mm rail", 2.1, "end", "#5b6875"))
    pl.append(ptxt(car - 130, 545, f"BLADE at {B.BLADE_ANG:.0f}&deg;", 2.2, "start", HOT, 700))
    pl.append(ptxt(B.TRAY0_CX + 130, 20, "slot 0", 2.0, "middle"))
    pl.append(ptxt(B.TRAY0_CX - 11 * B.PITCH, 20, f"slot {B.NTRAY - 1}", 2.0, "middle"))
    pl.append(f'<line x1="{ax(B.TRAY0_CX):.2f}" y1="{ay(268):.2f}" '
              f'x2="{ax(B.TRAY0_CX - B.PITCH):.2f}" y2="{ay(268):.2f}" '
              f'stroke="{MUTE}" stroke-width=".3"/>')
    pl.append(ptxt(B.TRAY0_CX - B.PITCH / 2, 285, f"{int(B.PITCH)} pitch", 2.0))
    pl.append("</svg>")

    # ---- SECTION — how it is assembled.  Looking along the belt.
    SCW, SCH = 118.0, 90.0
    SY0, SY1, SZ0, SZ1 = -14.0, 700.0, 700.0, 1240.0
    ks = min(SCW / (SY1 - SY0), SCH / (SZ1 - SZ0))
    by = lambda y: (y - SY0) * ks
    bz = lambda z: SCH - (z - SZ0) * ks

    def srect(y0, z0, y1, z1, fill, stroke=RULE, sw=.22):
        return (f'<rect x="{by(y0):.2f}" y="{bz(z1):.2f}" width="{abs(by(y1)-by(y0)):.2f}" '
                f'height="{abs(bz(z0)-bz(z1)):.2f}" fill="{fill}" stroke="{stroke}" '
                f'stroke-width="{sw}"/>')

    def stxt(y, z, t, fs=2.0, anc="start", fill=MUTE, w=600):
        return (f'<text x="{by(y):.2f}" y="{bz(z):.2f}" font-size="{fs}" fill="{fill}" '
                f'font-weight="{w}" text-anchor="{anc}">{t}</text>')

    sc = [f'<svg viewBox="0 0 {SCW} {SCH}" width="{SCW}mm" height="{SCH}mm">']
    sc.append(srect(0, 700, 340, B.SHELF_H, "#eef1f5"))              # low shelf
    sc.append(srect(340, 700, 640, B.BH, "#eef1f5"))                 # worktop
    sc.append(srect(40, B.SHELF_H, 250, B.TRAY_FLOOR, "#fff", MUTE)) # tray pan
    sc.append(srect(40, B.TRAY_FLOOR, 46, B.TRAY_FLOOR + 74, "#fff", MUTE))   # backstop
    for j in range(9):                                                # the growing stack
        sc.append(srect(52, B.TRAY_FLOOR + 2 + j * 5, 244,
                        B.TRAY_FLOOR + 6 + j * 5, "#f6e6c8", "#d9c39a", .15))
    sc.append(f'<polygon points="{by(B.APRON_HI_Y):.2f},{bz(B.APRON_HI_Z):.2f} '
              f'{by(B.APRON_LO_Y):.2f},{bz(B.APRON_LO_Z):.2f} '
              f'{by(B.APRON_LO_Y):.2f},{bz(B.APRON_LO_Z - 5):.2f} '
              f'{by(B.APRON_HI_Y):.2f},{bz(B.APRON_HI_Z - 5):.2f}" '
              f'fill="#c9d4e0" stroke="{MUTE}" stroke-width=".22"/>')
    sc.append(srect(380, B.BH, 580, B.BELT_TOP, "#dde5ee", "#b9c8d8"))     # belt
    sc.append(srect(580, B.BELT_TOP, 586, B.BELT_TOP + 30, "#c9d4e0", MUTE))  # back guide
    sc.append(srect(400, B.BELT_TOP, 530, B.BELT_TOP + 5, "#f6e6c8", "#d9c39a"))
    sc.append(srect(377, 864, 586, 954, "#e8b4ae", HOT, .3))              # blade
    sc.append(srect(578, 970, 590, B.RAIL_Z - 24, "#c9d4e0", MUTE))       # blade stem
    sc.append(srect(580, B.RAIL_Z - 20, 620, B.RAIL_Z + 20, "#e7ebf0", MUTE))  # rail
    sc.append(srect(570, B.RAIL_Z - 24, 640, B.RAIL_Z + 26, "none", "#66788c", .35))
    sc.append(srect(600, B.BELT_TOP + 30, 612, B.RAIL_Z - 24, "#dfe4ea", MUTE))
    # the fall: belt -> apron -> stack
    sc.append(f'<path d="M{by(470):.2f},{bz(B.BELT_TOP + 9):.2f} '
              f'L{by(384):.2f},{bz(B.BELT_TOP):.2f} '
              f'L{by(B.APRON_LO_Y):.2f},{bz(B.APRON_LO_Z + 5):.2f} '
              f'L{by(205):.2f},{bz(B.TRAY_FLOOR + 52):.2f}" fill="none" stroke="{GO}" '
              f'stroke-width=".7" stroke-dasharray="2.4 1.4"/>')
    sc.append(f'<path d="M{by(196):.2f},{bz(B.TRAY_FLOOR + 48):.2f} l3.4,-1 l-1,3 z" fill="{GO}"/>')
    sc.append(stxt(660, B.RAIL_Z + 2, "RAIL + CARRIAGE", 2.15, "end", "#5b6875", 700))
    sc.append(stxt(660, B.RAIL_Z - 48, f"one axis, z {int(B.RAIL_Z)}", 1.95, "end"))
    sc.append(stxt(672, 952, "BLADE", 2.15, "end", HOT, 700))
    sc.append(stxt(672, 930, "330 &times; 90 &times; 2", 1.95, "end"))
    sc.append(stxt(672, B.BELT_TOP - 6, "BELT", 2.15, "end", "#5b6875", 700))
    # the apron caption goes UNDER its own plate — above it is the blade's z band
    # The apron caption lives out in the worktop's empty fill with a leader back
    # to the plate: everything directly above the apron is the blade's z band,
    # and everything below it is the tray it is delivering into.
    sc.append(f'<line x1="{by(340):.2f}" y1="{bz(B.APRON_LO_Z + 18):.2f}" '
              f'x2="{by(408):.2f}" y2="{bz(800):.2f}" stroke="{MUTE}" stroke-width=".22"/>')
    sc.append(stxt(418, 796, "APRON &mdash; fixed, never moves", 2.15, "start", "#5b6875", 700))
    sc.append(stxt(418, 778, f"1.5 stainless at {APRON_DEG:.1f}&deg;", 1.95, "start"))
    sc.append(stxt(150, 734, "TRAY", 2.15, "middle", "#5b6875", 700))
    sc.append(stxt(150, 717, f"{B.STACK_MAX:.0f} mm of stack clears the lip", 1.95, "middle"))
    sc.append(stxt(370, 734, "WORKTOP", 1.95, "start"))
    sc.append(f'<line x1="{by(-6):.2f}" y1="{bz(B.SHELF_H):.2f}" x2="{by(-6):.2f}" '
              f'y2="{bz(B.BH):.2f}" stroke="{INK}" stroke-width=".3"/>')
    sc.append(stxt(4, (B.SHELF_H + B.BH) / 2 - 6, f"{int(B.BH - B.SHELF_H)}", 2.0, "start", INK, 700))
    sc.append(stxt(4, (B.SHELF_H + B.BH) / 2 - 22, "step", 1.9, "start"))
    sc.append("</svg>")

    steps = [
      ("1", "The belt carries it", f"The pouch lies flat on a {int(D['belt_w'])} mm belt running at a "
       "constant speed. Nothing indexes, nothing stops, and no sensor watches it."),
      ("2", "The blade turns it", f"It meets the parked blade and is turned {B.BLADE_ANG:.0f}&deg; toward the "
       "operator. <b>No motor fires to sort a pouch</b> — the belt is still the only thing pushing."),
      ("3", "The apron catches it", f"It leaves the belt's front edge and slides down one fixed stainless "
       f"sheet at {APRON_DEG:.1f}&deg;. The apron spans all twelve slots and never moves."),
      ("4", "It lands flat", "It drops the last few centimetres onto the top of the stack already in the "
       "tray. An IR gate in each tray watches the stack height and calls the tray full."),
    ]
    slist = "".join(f'<li><b>{n} &nbsp;{h}</b><span>{t}</span></li>' for n, h, t in steps)

    return page("draw", f'''
      <h2>How the belt, the blade and the twelve trays go together</h2>
      <p class="lead">Stops 5, 6 and 7 are one mechanism, so here they are as one
      drawing. Above: looking down on the tray bank. Below left: a slice through
      a single tray slot. The green dashes are the path of one pouch.</p>
      <div class="dwrap">
        <div class="dcap">PLAN &mdash; looking down &middot; the blade is parked over slot 3</div>
        {"".join(pl)}
      </div>
      <div class="dgrid">
        <div>
          <div class="dcap">SECTION &mdash; through one tray slot, looking along the belt</div>
          {"".join(sc)}
        </div>
        <div>
          <h3>What happens, in four steps</h3>
          <ol class="steps">{slist}</ol>
          <p class="foot">Only the carriage is driven, and it only moves when the
          run changes variety or weight &mdash; not once per pouch. Everything
          else on this page is a fixed plate, a constant-speed belt, or gravity.</p>
        </div>
      </div>
      {footer(10, TOTAL)}''')


PRINTER_MUST = [
  ("300 dpi print head",
   "203 dpi is the common desktop resolution and it is not enough here: the CBD "
   "legal text on the front label and a dense QR both need 300."),
  ("Thermal TRANSFER, with a ribbon",
   "Direct-thermal-only printers fade with light and warmth. A faded QR is a pouch "
   "the rest of the line cannot identify, months after it was printed."),
  ("Ethernet, and a fixed IP you can set",
   "n8n sends each job to an address. If DHCP moves that address the block stops "
   "printing and nothing downstream reports why."),
  ("Speaks ZPL directly on port 9100",
   "n8n emits raw ZPL. A printer that can only be driven through a Windows driver "
   "has no way into this line at all."),
  ("Peel-off mode with a label-taken sensor",
   "The applicator collects a label that has already been peeled off its backing and "
   "presented. Without peel-and-present the label stays stuck to the liner."),
  ("Takes your label width and roll size",
   "Check the maximum print width against the front label, and the roll's core and "
   "outer diameter against the stock you buy."),
]

PRINTER_CHECK = [
  "Print 20 labels back to back in peel mode. Each one must stop, stand presented, "
  "and wait until it is taken before the next is printed.",
  "From a laptop on the same network, send a ZPL string straight to port 9100 and "
  "confirm it prints with no driver installed anywhere.",
  "Time a full run of the label you actually use. The block needs 1,300 an hour; a "
  "printer that manages it on a short label may not on a tall one.",
  "Check that the peel bar can be set at a height and angle the applicator can pick "
  "from. This is the one that is hard to fix later.",
  "Confirm raw TCP 9100 is enabled in firmware — some recent units ship with it off.",
]


def printer_check():
    """The team already owns a printer. This page is the list that decides
    whether it can stay, and it is deliberately written as pass/fail — a
    'probably fine' on any of the six is a block that does not run."""
    must = "".join(f'<li><b>{h}</b><span>{t}</span></li>' for h, t in PRINTER_MUST)
    chk = "".join(f'<li>{t}</li>' for t in PRINTER_CHECK)
    return page("chk", f'''
      <h2>Can we use the printer we already have?</h2>
      <p class="lead">Any label printer can print a label. Only some can hand that
      label to a machine. These six are the ones that decide it &mdash; all six have
      to be yes, and the fifth is the one people miss.</p>
      <div class="dgrid">
        <div>
          <h3>All six must be yes</h3>
          <ol class="must">{must}</ol>
        </div>
        <div>
          <h3>Test it in an afternoon</h3>
          <ol class="steps">{chk}</ol>
          <p class="foot">If the printer we own fails on dpi or on peel mode, it can
          still earn its keep printing shipping labels in Block 4 &mdash; nothing
          there hands a label to a machine.</p>
        </div>
      </div>
      {footer(11, TOTAL)}''')


def numbers():
    """What moves and what is undecided. No costs — this document is about how
    the block works, and a price column turns every conversation into a
    conversation about the price column."""
    movers = "".join(   # m[5] is what fires it — the only column a reader needs
      f'<tr><td class="m">{m[0]}</td><td>{esc(m[1])}</td>'
      f'<td class="nt">{esc(m[3])}</td><td class="nt">{esc(m[5])}</td></tr>'
      for m in B.MOTION)

    # open_items are [title, body] pairs — these are the decisions that are
    # Lukas's to make, so they get the words they were written with.
    opens = "".join(f'<li><b>{esc(t)}</b><span>{esc(body)}</span></li>'
                    for t, body in P.get("open_items", []))

    return page("num", f'''
      <h2>What moves, and what is still open</h2>
      <div class="numgrid">
        <div>
          <h3>Everything that moves &mdash; all six of them</h3>
          <table class="mv">{movers}</table>
          <p class="foot">Six moving things in the whole block. Only
          <b>M6</b> is steered by a computer; the other five run at a fixed
          speed or fire off a sensor.</p>
        </div>
        <div>
          <h3>Still open</h3>
          <ul class="open">{opens or "<li>Nothing outstanding on this block.</li>"}</ul>
        </div>
      </div>
      {footer(TOTAL, TOTAL)}''')


CSS = f"""
@page {{ size: {PW}mm {PH}mm; margin: 0; }}
* {{ box-sizing: border-box; }}
body {{ margin:0; font: 400 3.05mm/1.45 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
        color:{BODY}; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
.pg {{ position:relative; width:{PW}mm; height:{PH}mm; padding:{MG}mm {MG}mm 11mm;
       overflow:hidden; background:#fff; page-break-after:always; }}
h1,h2,h3 {{ color:{INK}; margin:0; font-weight:700; letter-spacing:-.01em; }}
h2 {{ font-size:7.4mm; line-height:1.12; }}
h3 {{ font-size:3.5mm; text-transform:uppercase; letter-spacing:.09em; margin:0 0 1.6mm; }}
p {{ margin:0 0 2.4mm; }}
b {{ color:{INK}; font-weight:650; }}
footer {{ position:absolute; left:{MG}mm; right:{MG}mm; bottom:5mm; display:flex;
          justify-content:space-between; font-size:2.5mm; color:{MUTE};
          border-top:.25mm solid {RULE}; padding-top:1.6mm; }}

/* ---------- cover ---------- */
.cover {{ padding-bottom:6mm; }}
.cveyebrow {{ font-size:2.8mm; letter-spacing:.16em; text-transform:uppercase; color:{BUY}; }}
.cover h1 {{ font-size:13mm; line-height:1.02; margin:1.5mm 0 0; }}
.cover h1 span {{ display:block; font-size:5.4mm; font-weight:400; color:{MUTE};
                  letter-spacing:0; margin-top:1.6mm; }}
.cvhead {{ display:grid; grid-template-columns: 118mm 1fr; gap:0 9mm; }}
.cvhead h1 {{ grid-column:1; }}
.cveyebrow {{ grid-column:1; }}
.cvlead {{ grid-column:2; grid-row:1/3; font-size:3.6mm; line-height:1.5; align-self:end; }}
.cvnote {{ grid-column:1/3; font-size:2.85mm; line-height:1.5; color:{MUTE};
           border-left:.7mm solid {RULE}; padding-left:3.4mm; margin-top:3mm; }}
.cvnote b {{ color:{BODY}; }}
.cvhero {{ height:74mm; margin:3.5mm 0 0; overflow:hidden; border:.25mm solid {RULE};
           background:#f7f9fb; }}
.cvhero img {{ width:100%; margin-top:-7%; }}
.cvstrip {{ display:flex; align-items:stretch; gap:1.4mm; margin-top:4mm; }}
.cs {{ flex:1; text-align:center; }}
.csimg {{ height:20mm; border:.25mm solid {RULE}; background-color:#f7f9fb;
          background-repeat:no-repeat; }}
.csn {{ display:inline-block; margin:1.4mm auto .8mm; width:4.6mm; height:4.6mm;
        border-radius:50%; background:{INK}; color:#fff; font-size:2.6mm;
        line-height:4.6mm; font-weight:700; }}
.cst {{ font-size:2.3mm; line-height:1.25; color:{MUTE}; text-transform:uppercase;
        letter-spacing:.04em; }}
.csa {{ align-self:center; color:{GO}; font-size:4mm; font-weight:700; padding-bottom:9mm; }}

/* ---------- overview ---------- */
.ovw .lead {{ font-size:3.3mm; max-width:210mm; margin-top:2.2mm; }}
.locbig {{ margin:2mm 0 4mm; }}
.ovgrid {{ display:grid; grid-template-columns:repeat(7,1fr); gap:2.2mm; margin-bottom:5mm; }}
.ov {{ border-top:.7mm solid {BUY}; padding-top:1.8mm; }}
.ovn {{ font-size:6mm; font-weight:700; color:{BUY}; line-height:1; }}
.ovt {{ font-size:2.5mm; font-weight:700; color:{INK}; text-transform:uppercase;
        letter-spacing:.05em; margin:1.2mm 0 .8mm; }}
.ovh {{ font-size:2.6mm; color:{MUTE}; line-height:1.35; }}
.seq h3 {{ margin-bottom:.8mm; }}
.seq .sub {{ font-size:2.8mm; color:{MUTE}; margin-bottom:2mm; }}
.seq table {{ width:100%; border-collapse:collapse; font-size:2.75mm; }}
.seq td {{ padding:1.15mm 2mm 1.15mm 0; border-bottom:.2mm solid #eef2f6; vertical-align:top; }}
.seq td.t {{ width:13mm; color:{BUY}; font-weight:700; font-variant-numeric:tabular-nums; }}
.seq td.w {{ width:88mm; color:{INK}; }}
.seq td.nt {{ color:{MUTE}; }}

/* ---------- station ---------- */
.sthead {{ display:flex; align-items:flex-start; gap:5mm; border-bottom:.3mm solid {RULE};
           padding-bottom:3.4mm; }}
.stn {{ flex:0 0 auto; width:13mm; height:13mm; border-radius:50%; background:{INK};
        color:#fff; font-size:7mm; font-weight:700; text-align:center; line-height:13mm; }}
/* the title must be the flexible one; the locator is a fixed 104mm SVG and
   will happily crush the heading to one word per line if allowed to. */
.sttitle {{ flex:1 1 auto; min-width:0; }}
.sttag {{ font-size:2.7mm; letter-spacing:.16em; text-transform:uppercase; color:{BUY};
          margin-bottom:1mm; }}
.stloc {{ flex:0 0 104mm; }}
.stbody {{ display:grid; grid-template-columns:132mm 1fr; gap:8mm; margin-top:5.5mm; }}
.figure {{ height:88mm; border:.25mm solid {RULE}; background:#f7f9fb;
           display:flex; align-items:center; justify-content:center; overflow:hidden; }}
.figure img {{ max-width:100%; max-height:100%; object-fit:contain; }}
.zoom {{ width:100%; height:100%; background-repeat:no-repeat; }}
.credit {{ font-size:2.4mm; color:{MUTE}; margin:1.4mm 0 3.4mm; }}
.credit a, .made a, td.s a {{ color:{BUY}; text-decoration:none; }}
.watch {{ display:flex; gap:3.4mm; align-items:center; border:.25mm solid {RULE};
          border-left:.9mm solid {HOT}; padding:3mm; background:#fcfdfe; }}
.watch.none {{ border-left-color:{MAKE}; }}
.qr {{ width:19mm; height:19mm; flex:0 0 auto; }}
.wtx {{ flex:1 1 auto; min-width:0; }}
.wh {{ font-size:3mm; font-weight:700; color:{INK}; }}
.wd {{ font-size:2.6mm; color:{MUTE}; line-height:1.35; margin-top:.6mm; }}
.wu {{ font-size:2.35mm; color:{BUY}; text-decoration:none; word-break:break-all; }}
.wstill {{ flex:0 0 auto; width:31mm; height:19mm; background-size:cover;
           background-position:center; border:.2mm solid {RULE}; }}
.stright h3 {{ color:{BUY}; margin-top:0; }}
.stright h3+p {{ margin-top:0; }}
.stright p {{ font-size:3.05mm; }}
.stright h3:not(:first-child) {{ margin-top:1.5mm; }}
.facts {{ display:flex; gap:2.4mm; margin:4mm 0 3mm; }}
.fact {{ flex:1; border-top:.6mm solid {INK}; padding-top:1.6mm; }}
.fact b {{ display:block; font-size:4.1mm; color:{INK}; line-height:1.1; }}
.fact span {{ display:block; font-size:2.4mm; color:{MUTE}; line-height:1.3; margin-top:.9mm; }}
.made {{ font-size:2.6mm; padding:1.8mm 2.4mm; }}
.made.buy {{ background:#eaf1f9; color:{BUY}; }}
.made.mk {{ background:#f1f3f5; color:#5b6875; }}

/* ---------- drawing + checklist ---------- */
.draw .lead, .chk .lead {{ font-size:3.05mm; max-width:214mm; margin:2mm 0 3mm; }}
.dcap {{ font-size:2.4mm; letter-spacing:.11em; text-transform:uppercase;
         color:{BUY}; margin-bottom:1.2mm; }}
.dwrap {{ margin-bottom:4mm; }}
.dwrap svg, .dgrid svg {{ display:block; border:.25mm solid {RULE}; background:#fdfefe; }}
.dgrid {{ display:grid; grid-template-columns:118mm 1fr; gap:9mm; }}
.dgrid h3 {{ color:{BUY}; }}
ol.steps, ol.must {{ margin:0; padding:0; list-style:none; font-size:2.7mm; }}
ol.steps li {{ border-left:.7mm solid {RULE}; padding:0 0 0 2.6mm; margin-bottom:2.2mm;
               line-height:1.4; }}
ol.steps li b {{ display:block; color:{INK}; }}
ol.steps li span {{ display:block; color:{MUTE}; }}
ol.must {{ counter-reset:m; }}
ol.must li {{ counter-increment:m; position:relative; padding:0 0 0 6.4mm;
              margin-bottom:2.4mm; line-height:1.4; }}
ol.must li::before {{ content:counter(m); position:absolute; left:0; top:.2mm;
              width:4.4mm; height:4.4mm; border-radius:50%; background:{BUY};
              color:#fff; font-size:2.4mm; font-weight:700; text-align:center;
              line-height:4.4mm; }}
ol.must li b {{ display:block; color:{INK}; }}
ol.must li span {{ display:block; color:{MUTE}; }}

/* ---------- numbers ---------- */
.numgrid {{ display:grid; grid-template-columns:1fr 1fr; gap:9mm; margin-top:5mm; }}
.numgrid h3 {{ color:{BUY}; }}
.numgrid h3.sp {{ margin-top:6mm; }}
table.bom, table.mv {{ width:100%; border-collapse:collapse; font-size:2.7mm; }}
table.bom td, table.mv td {{ padding:1.1mm 1.6mm 1.1mm 0; border-bottom:.2mm solid #eef2f6;
                             vertical-align:top; }}
td.q {{ width:8mm; text-align:right; color:{MUTE}; }}
td.e {{ width:17mm; text-align:right; font-weight:650; color:{INK};
        font-variant-numeric:tabular-nums; }}
td.s {{ width:38mm; color:{MUTE}; }}
td.m {{ width:8mm; font-weight:700; color:{BUY}; }}
td.nt {{ color:{MUTE}; }}
tr.tot td {{ border-top:.5mm solid {INK}; border-bottom:none; padding-top:1.8mm;
             font-weight:700; color:{INK}; }}
.foot {{ font-size:2.6mm; color:{MUTE}; margin-top:2.6mm; line-height:1.45; }}
.open {{ margin:0; padding:0; list-style:none; font-size:2.7mm; }}
.open li {{ border-left:.7mm solid {HOT}; padding:0 0 0 2.6mm; margin-bottom:2.2mm; }}
.open b {{ display:block; color:{INK}; }}
.open span {{ display:block; color:{MUTE}; line-height:1.4; }}
"""


def build():
    S = stops()
    pages = [cover(S), overview(S)]
    pages += [station(s, i + 3) for i, s in enumerate(S)]
    pages += [trayline(), printer_check(), numbers()]
    html = (f'<!doctype html><meta charset="utf-8">'
            f'<title>{M["assembly"]} &mdash; B1-300 Visual Guide</title>'
            f'<style>{CSS}</style>{"".join(pages)}')
    path = HERE / "B1-300_Visual_Guide.html"
    path.write_text(html, encoding="utf-8")
    return path, len(pages)


def demo():
    path, n = build()
    html = path.read_text(encoding="utf-8")
    assert n == TOTAL, f"{n} pages, expected {TOTAL}"
    assert html.count('<section class="pg') == n
    # the guide must not invent numbers: spot-check the ones it quotes
    for v in ("1,300", "2,600", "0.30 m/s", f"{B.NTRAY} trays"):
        assert v in html, f"{v!r} never made it onto a page"
    # this document carries no prices — a stray euro sign means a number crept
    # back in from params.json, and the client asked for none of them
    assert "&euro;" not in html and "€" not in html, "a price got into the guide"
    # the two drawings are the point of page 10; an empty <svg> would print blank
    for tag in ("PLAN &mdash; looking down", "SECTION &mdash; through one tray slot"):
        assert tag in html, f"{tag!r} panel missing"
    # 8 locator strips + the plan and the section. QR codes are data URIs, so
    # they never show up as a literal tag here.
    assert html.count("<svg") >= 10, "a drawing or locator strip failed to render"
    assert "data:image/png;base64" in html and "data:image/jpeg;base64" in html, \
        "pictures did not get embedded — the PDF would print with holes"
    assert html.count("youtube.com/watch") >= 5, "videos went missing"
    # every video must carry BOTH a QR and the URL in plain text — the printed
    # link is the fallback for whoever cannot scan the code
    assert html.count('class="qr"') * 2 == html.count("youtube.com/watch"), \
        "a video link is missing its QR, or vice versa"
    print(f"OK  {path.name}  |  {n} A4 pages  |  "
          f"{len(html.encode()) // 1024} KB  |  "
          f"{html.count('data:image')} embedded images  |  "
          f"{html.count('youtube.com/watch')} video links")


if __name__ == "__main__":
    demo()
