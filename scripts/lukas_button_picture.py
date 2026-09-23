"""Two pictures for Lukas, sent on WhatsApp.

  CBDOO_Labels_1_Your_Steps_Today_vs_Button.png  section 8 of PROCESS CBDOO, today vs
                                                 the button, and a short "how it works"
  CBDOO_Labels_2_Process_Diagram.png             the same process as one diagram, from
                                                 the team's export to the packing bench

The team keeps the WooCommerce export (it ticks "État d'export", which they use to see
what is already exported), and the button starts from that file.

Drawn with Pillow, no browser. Everything is laid out first, then checked twice by
calculation before the files are written (no rendering to look at):
  pass 1  every line inside its box and the picture, fill differs from background,
          no text on text, no arrow or connector over text, no connector through a box
  pass 2  every line re-measured with freshly loaded fonts (ink box, not advance width),
          plus a sweep for em dashes, emoji and the words that must be there

    python scripts/lukas_button_picture.py

Writes both into ../png relative to this file.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ponytail: reuse yesterday's font lookup (Segoe UI, Arial fallback)
from expedition_screens import FONT_DIR, FONT_FILES, font

PNG = Path(__file__).resolve().parent.parent / "png"
OUT = PNG / "CBDOO_Labels_1_Your_Steps_Today_vs_Button.png"
OUT_FLOW = PNG / "CBDOO_Labels_2_Process_Diagram.png"

W, M, PAD = 1080, 48, 16
FG, MUTED, LINE, WHITE = "#1f2328", "#57606a", "#d0d7de", "#ffffff"
GREEN, GREEN_BG, HEAD_BG, DARK = "#1a7f37", "#e9f7ee", "#f3f4f6", "#1f2328"
ORANGE, ORANGE_BG = "#bc4c00", "#fff1e5"
COLS = (290, 330, 364)  # your document / today / with the button, adds up to W - 2*M

# (step, its title in the document, today, with the button; None = the step disappears)
ROWS = [
    ("Étape 1", "Export WordPress", "Filter the orders, export to Excel",
     "Stays, same as today: it marks the orders as exported"),
    ("Étape 2", "Traitement Excel", "Open the file, copy everything", None),
    ("Étape 3", "Google Sheets", "Type the first bin, paste, check the list",
     "Press Enter (the first bin is already filled in)"),
    ("Étape 4", "EXPORT ÉTIQUETTE", "Paste, delete row 2, check column G", None),
    ("Étape 4.b", "Box et Notes", "Copy boxes and gift notes by hand", None),
    ("Vérification finale", "", "Read every row",
     "The button checks everything. If something is missing, nothing prints and it "
     "tells you what to fix"),
    ("Étape 5", "Impression Zebra", "Open ZDesigner, Ctrl+P, settings", None),
    ("Étape 6", "Organisation", "Sort the labels by category",
     "Labels come out already sorted. Put them in the trays"),
    ("Étape 7", "Bugs", "Nothing written yet", "A clear message on the screen"),
]

HOW = [
    "Your guys keep doing the export in WooCommerce, so the \"État d'export\" column works "
    "like today.",
    "Your Google Sheet stays. You keep updating it like today. The button only reads it.",
    "Same bins, same labels, same order as your sheet gives today.",
    "Each bin has its own QR label (A11, A12...). The button tells the packing bench which "
    "order is in which bin: scan the bin, the order appears.",
    "Test week first: each morning we compare the button's list with your sheet. When "
    "they match, we switch.",
]

# (title, subtitle, fill, title colour, subtitle colour, outline)
FLOW = [
    ("Export in WooCommerce", "your guys, like today: it marks the orders as exported",
     HEAD_BG, FG, MUTED, FG),
    ("Click the button", "on the production PC", DARK, WHITE, LINE, None),
    ("1. Open the export", "the file just exported. Orders already printed are skipped",
     WHITE, FG, MUTED, FG),
    ("2. Read your Google Sheet", "active bins, boxes, gifts, batches", WHITE, FG, MUTED, FG),
    ("3. Give each order a bin", "A11, A12... exactly like the sheet does", WHITE, FG, MUTED,
     FG),
    ("4. Make the labels", "1 per bag, boxes split into bags, gifts added", WHITE, FG, MUTED,
     FG),
    ("5. Check everything", "batch, type, size, name length, gift notes, enough bins",
     ORANGE_BG, FG, MUTED, ORANGE),
    ("6. Print on the Zebra", "already sorted: type 1, type 2, batch", WHITE, FG, MUTED, FG),
    ("7. Labels into the trays", "then each bag goes into its order's bin", WHITE, FG, MUTED,
     FG),
    ("8. Packing bench", "scan the bin's QR: the order appears (the button told it which "
     "order is in which bin)", GREEN_BG, FG, MUTED, GREEN),
]
CLICK, CHECK = 1, 6  # the click card, and the card with the "something is missing" branch
SIDE = ("If something is missing", "nothing prints. The screen says what to fix. Fix it in "
        "the sheet, then click again.")


def lh(size: int) -> int:
    return round(size * 1.35)


def overlap(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class Layout:
    def __init__(self):
        self.rects, self.arrows, self.segs, self.texts = [], [], [], []

    def wrap(self, s, size, weight, max_w):
        f, lines, line = font(size, weight), [], ""
        for word in s.split():
            trial = f"{line} {word}".strip()
            if f.getlength(trial) <= max_w:
                line = trial
                continue
            if not line or f.getlength(word) > max_w:
                raise ValueError(f"word wider than {max_w}px: {word!r}")
            lines.append(line)
            line = word
        return lines + ([line] if line else [])

    def text(self, x, y, s, size, weight, fill, max_w):
        """One op per wrapped line. The caller sets each op's box and background."""
        ops = [dict(x=x, y=y + i * lh(size), s=line, size=size, weight=weight, fill=fill)
               for i, line in enumerate(self.wrap(s, size, weight, max_w))]
        self.texts += ops
        return ops

    def label(self, x, y, s, size, fill, max_w, box):
        for o in self.text(x, y, s, size, "bold", fill, max_w):
            o["box"], o["bg"] = box, WHITE

    def card(self, x, y, w, title, sub, fill, tfill, sfill, tsize=30, ssize=24,
             outline=None, min_h=0):
        bp = 20
        h = max(self.card_h(w, title, sub, tsize, ssize), min_h)
        self.rects.append(dict(box=(x, y, x + w, y + h), fill=fill, outline=outline, radius=14))
        a = self.text(x + bp, y + bp, title, tsize, "bold", tfill, w - 2 * bp)
        b = self.text(x + bp, y + bp + len(a) * lh(tsize), sub, ssize, "regular", sfill,
                      w - 2 * bp)
        for o in a + b:
            o["box"], o["bg"] = (x, y, x + w, y + h), fill
        return h

    def card_h(self, w, title, sub, tsize, ssize):
        bp = 20
        return (lh(tsize) * len(self.wrap(title, tsize, "bold", w - 2 * bp))
                + lh(ssize) * len(self.wrap(sub, ssize, "regular", w - 2 * bp)) + 2 * bp)


def build_layout():
    L, page, y = Layout(), [], M
    for s, size, weight, fill in (("Doypack labels", 56, "bold", FG),
                                  ("From 6 steps to: export, then 1 click", 40, "bold", GREEN),
                                  ("Section 8 of your process document, step by step", 28,
                                   "regular", MUTED)):
        ops = L.text(M, y, s, size, weight, fill, W - 2 * M)
        page += ops
        y += len(ops) * lh(size)
    y += 28

    xs = (M, M + COLS[0], M + COLS[0] + COLS[1], W - M)
    head_h = lh(26) + 2 * PAD
    L.rects.append(dict(box=(M, y, W - M, y + head_h), fill=HEAD_BG))
    for i, label in enumerate(("Your document", "Today", "With the button")):
        for o in L.text(xs[i] + PAD, y + PAD, label, 26, "bold", FG, COLS[i] - 2 * PAD):
            o["box"], o["bg"] = (xs[i], y, xs[i + 1], y + head_h), HEAD_BG
    y += head_h

    for step, title, today, button in ROWS:
        a = L.text(xs[0] + PAD, y + PAD, step, 28, "bold", FG, COLS[0] - 2 * PAD)
        b = (L.text(xs[0] + PAD, y + PAD + len(a) * lh(28), title, 24, "regular", MUTED,
                    COLS[0] - 2 * PAD) if title else [])
        c = L.text(xs[1] + PAD, y + PAD, today, 28, "regular", FG, COLS[1] - 2 * PAD)
        gone = button is None
        d = L.text(xs[2] + PAD, y + PAD, "Gone" if gone else button, 28,
                   "bold" if gone else "regular", GREEN if gone else FG, COLS[2] - 2 * PAD)
        h = max(len(a) * lh(28) + len(b) * lh(24), len(c) * lh(28), len(d) * lh(28)) + 2 * PAD
        L.rects.append(dict(box=(xs[2], y, W - M, y + h), fill=GREEN_BG))
        L.rects.append(dict(box=(M, y + h - 2, W - M, y + h), fill=LINE))
        for ops, i, bg in ((a + b, 0, WHITE), (c, 1, WHITE), (d, 2, GREEN_BG)):
            for o in ops:
                o["box"], o["bg"] = (xs[i], y, xs[i + 1], y + h - 2), bg
        y += h

    y += 44
    ops = L.text(M, y, "How it works", 40, "bold", FG, W - 2 * M)
    page += ops
    y += len(ops) * lh(40) + 16

    gap = 32
    bw = (W - 2 * M - gap) // 2
    inputs = [("Your export", "the file from WooCommerce, like today"),
              ("Your Google Sheet", "bins, boxes, gifts, batches")]
    bh = max(L.card_h(bw, t, s, 30, 24) for t, s in inputs)
    for k, (t, s) in enumerate(inputs):
        bx = M + k * (bw + gap)
        L.card(bx, y, bw, t, s, WHITE, FG, MUTED, outline=FG, min_h=bh)
        L.arrows.append((bx + bw // 2, y + bh, y + bh + 56))
    y += bh + 56

    h = L.card(M, y, W - 2 * M, "The button", "on the production PC: 1 click", DARK, WHITE,
               LINE, tsize=34, ssize=26)
    L.arrows.append((W // 2, y + h, y + h + 56))
    y += h + 56
    h = L.card(M, y, W - 2 * M, "Zebra printer", "labels come out sorted, ready for the trays",
               WHITE, FG, MUTED, outline=FG)
    y += h + 32

    for s in HOW:
        dot = L.text(M, y, "•", 28, "bold", GREEN, 24)
        ops = L.text(M + 32, y, s, 28, "regular", FG, W - 2 * M - 32)
        page += dot + ops
        y += len(ops) * lh(28) + 14

    H = y + M
    for o in page:
        o["box"], o["bg"] = (M, M, W - M, H - M), WHITE
    return L, H


def build_flow():
    L, page, y = Layout(), [], M
    for s, size, weight, fill in (("How the button works", 56, "bold", FG),
                                  ("From the export to the packing bench", 30, "regular", MUTED)):
        ops = L.text(M, y, s, size, weight, fill, W - 2 * M)
        page += ops
        y += len(ops) * lh(size)
    y += 32

    main_w, gap_x, gap_y = 600, 96, 64
    main_r = M + main_w
    side_x = main_r + gap_x
    side_w = W - M - side_x
    mid_x = M + main_w // 2
    click_mid = None
    for i, (title, sub, fill, tfill, sfill, outline) in enumerate(FLOW):
        h = L.card(M, y, main_w, title, sub, fill, tfill, sfill, tsize=32, ssize=24,
                   outline=outline)
        if i == CLICK:
            click_mid = y + h // 2
        if i == CHECK:
            cy = y + h // 2
            sh = L.card_h(side_w, *SIDE, 26, 22)
            sy = cy - sh // 2
            L.card(side_x, sy, side_w, *SIDE, ORANGE_BG, ORANGE, FG, tsize=26, ssize=22,
                   outline=ORANGE)
            L.segs.append(((main_r, cy), (side_x, cy), "right", ORANGE))
            L.label(main_r + 8, cy - lh(20) - 16, "missing", 20, ORANGE, gap_x - 16,
                    (main_r, cy - lh(20) - 18, side_x, cy - 14))
            # back up the empty right-hand column to the click, never across a card
            loop_x = side_x + side_w // 2
            L.segs.append(((loop_x, sy), (loop_x, click_mid), None, ORANGE))
            L.segs.append(((loop_x, click_mid), (main_r, click_mid), "left", ORANGE))
            L.label(main_r + 28, click_mid - lh(22) - 16, "click again", 22, ORANGE,
                    loop_x - main_r - 40, (main_r, click_mid - lh(22) - 18, loop_x,
                                           click_mid - 14))
        if i == len(FLOW) - 1:
            y += h
            break
        L.arrows.append((mid_x, y + h, y + h + gap_y))
        if i == CHECK:
            L.label(mid_x + 20, y + h + 14, "all OK", 24, GREEN, main_w // 2 - 30,
                    (mid_x + 10, y + h, main_r, y + h + gap_y))
        y += h + gap_y

    H = y + M
    for o in page:
        o["box"], o["bg"] = (M, M, W - M, H - M), WHITE
    return L, H


def check_layout(L, H):
    """Pass 1: advance widths and line heights from the same font cache the layout used."""
    boxes = []
    for o in L.texts:
        w = font(o["size"], o["weight"]).getlength(o["s"])
        x0, y0, x1, y1 = o["box"]
        assert x0 <= o["x"] and o["x"] + w <= x1 and y0 <= o["y"] and o["y"] + lh(o["size"]) <= y1, o
        assert 0 <= x0 and x1 <= W and 0 <= y0 and y1 <= H, o
        assert o["fill"] != o["bg"], ("text invisible on its background", o["s"])
        boxes.append((o["x"], o["y"], o["x"] + w, o["y"] + lh(o["size"])))
    for r in L.rects:
        x0, y0, x1, y1 = r["box"]
        assert 0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H, r
    for i, a in enumerate(boxes):
        for j in range(i + 1, len(boxes)):
            assert not overlap(a, boxes[j]), ("text on text", L.texts[i]["s"], L.texts[j]["s"])
    for x, a, b in L.arrows:
        assert 0 < a < b <= H
        for (x0, y0, x1, y1), o in zip(boxes, L.texts):
            assert not (x0 <= x <= x1 and y0 < b and a < y1), ("arrow over text", o["s"])
    for (x0, y0), (x1, y1), _, _ in L.segs:
        assert x0 == x1 or y0 == y1, "connectors are straight lines"
        # the line plus its arrowhead, widened across the line, never along it
        r = ((x0 - 13, min(y0, y1), x0 + 13, max(y0, y1)) if x0 == x1
             else (min(x0, x1), y0 - 13, max(x0, x1), y0 + 13))
        assert 0 <= r[0] and r[2] <= W and 0 <= r[1] and r[3] <= H, r
        for b, o in zip(boxes, L.texts):
            assert not overlap(r, b), ("connector over text", o["s"])
        for c in L.rects:
            assert not overlap(r, c["box"]), ("connector through a box", c["box"])


def verify_again(L, H, must):
    """Pass 2: fonts loaded fresh from disk, real ink boxes, then a text sweep."""
    fresh = {}
    for o in L.texts:
        key = (o["size"], o["weight"])
        if key not in fresh:
            path = next(FONT_DIR / n for n in FONT_FILES[o["weight"]] if (FONT_DIR / n).exists())
            fresh[key] = ImageFont.truetype(str(path), o["size"])
        l, t, r, b = fresh[key].getbbox(o["s"])
        x0, y0, x1, y1 = o["box"]
        ink = (o["x"] + l, o["y"] + t, o["x"] + r, o["y"] + b)
        assert x0 <= ink[0] and ink[2] <= x1 and y0 <= ink[1] and ink[3] <= y1, ("ink out", o["s"], ink, o["box"])
        assert 0 <= ink[0] and ink[2] <= W and 0 <= ink[1] and ink[3] <= H
    joined = " ".join(o["s"] for o in L.texts)
    assert "—" not in joined, "em dash"
    assert not [ch for ch in joined if ord(ch) >= 0x1F000 or 0x2600 <= ord(ch) <= 0x27BF], "emoji"
    for word in must:
        assert word in joined, word


def draw(L, H):
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    for r in L.rects:  # every fill first, so no text can be covered by a later fill
        if r.get("radius"):
            d.rounded_rectangle(r["box"], radius=r["radius"], fill=r["fill"],
                                outline=r.get("outline"), width=3 if r.get("outline") else 0)
        else:
            d.rectangle(r["box"], fill=r["fill"])
    for x, a, b in L.arrows:
        d.line([(x, a + 6), (x, b - 16)], fill=MUTED, width=5)
        d.polygon([(x - 13, b - 18), (x + 13, b - 18), (x, b - 2)], fill=MUTED)
    for (x0, y0), (x1, y1), head, colour in L.segs:
        step = {"right": -16, "left": 16}.get(head, 0)
        d.line([(x0, y0), (x1 + step, y1)], fill=colour, width=5)
        if head:
            tip, base = x1 - (2 if head == "right" else -2), x1 - (18 if head == "right" else -18)
            d.polygon([(base, y1 - 13), (base, y1 + 13), (tip, y1)], fill=colour)
        else:
            d.ellipse((x1 - 2, y1 - 2, x1 + 2, y1 + 2), fill=colour)  # square off the corner
    for o in L.texts:
        d.text((o["x"], o["y"]), o["s"], font=font(o["size"], o["weight"]), fill=o["fill"])
    return img


if __name__ == "__main__":
    PNG.mkdir(parents=True, exist_ok=True)
    jobs = [
        (build_layout, OUT, ("Étape 1", "Étape 2", "Étape 3", "Étape 4", "Étape 4.b",
                             "Vérification", "Étape 5", "Étape 6", "Étape 7", "How it works",
                             "Test week", "QR label", "Stays", "Your export")),
        (build_flow, OUT_FLOW, ("How the button works", "Export in WooCommerce",
                                "Click the button", "Check everything",
                                "If something is missing", "click again", "all OK",
                                "Packing bench", "QR")),
    ]
    for build, out, must in jobs:
        layout, height = build()
        check_layout(layout, height)
        image = draw(layout, height)
        verify_again(layout, height, must)
        if out == OUT:
            gone = sum(o["s"] == "Gone" for o in layout.texts)
            assert gone == sum(r[3] is None for r in ROWS) == 4, gone
        image.save(out)
        print(out.name, f"{W}x{height}", len(layout.texts), "text lines, both passes OK")
