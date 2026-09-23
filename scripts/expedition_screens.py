"""Pictures of the three expedition screens, step by step, as one HTML file.

Drawn with Pillow from the pages' own CSS and text (software/web/view.html, ship.html,
check.html): same colours, same sizes in px, same French strings, and the same rules for
which banner shows when (tablet_banner / laptop_banner / missing below mirror the pages'
JS and service.can_ship). No browser and no screenshot. The one thing that cannot be
reproduced is a real camera image, so the parcel photo is a drawn stand-in.

Text that would not fit its box raises instead of being silently cut, which is the check
that the pictures are laid out right without anyone having to look at them.

    python scripts/expedition_screens.py    # ../html/CBDOO_Expedition_Screens.html
                                            # (pictures also in ../png/expedition_screens/)
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path(__file__).resolve().parent.parent / "png" / "expedition_screens"

BG, FG, DIM, CARD, LINE = "#f7f8fa", "#1a1d29", "#6b7280", "#ffffff", "#e5e7eb"
GO, GO_BG = "#15803d", "#dcfce7"
WAIT, WAIT_BG = "#b45309", "#fef3c7"
BAD, BAD_BG = "#b91c1c", "#fee2e2"
ACCENT = "#3b6df0"
TONE = {"": (CARD, FG), "wait": (WAIT_BG, WAIT), "go": (GO_BG, GO), "bad": (BAD_BG, BAD)}

FONT_DIR = Path(r"C:\Windows\Fonts")
FONT_FILES = {  # Segoe UI is what the pages' system-ui font is on the Windows laptop
    "regular": ["segoeui.ttf", "arial.ttf"],
    "semibold": ["seguisb.ttf", "segoeuib.ttf", "arialbd.ttf"],
    "bold": ["segoeuib.ttf", "arialbd.ttf"],
    "black": ["seguibl.ttf", "segoeuib.ttf", "arialbd.ttf"],
}
_fonts: dict = {}


def font(size: float, weight: str = "regular") -> ImageFont.FreeTypeFont:
    key = (round(size), weight)
    if key not in _fonts:
        path = next((FONT_DIR / n for n in FONT_FILES[weight] if (FONT_DIR / n).exists()), None)
        if path is None:
            raise FileNotFoundError(f"no {weight} font in {FONT_DIR}")
        _fonts[key] = ImageFont.truetype(str(path), round(size))
    return _fonts[key]


def mix(fg: str, bg: str, alpha: float) -> tuple:
    """CSS opacity over a flat background."""
    f = [int(fg[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(bg[i:i + 2], 16) for i in (1, 3, 5)]
    return tuple(round(b[i] + (f[i] - b[i]) * alpha) for i in range(3))


class Pad:
    def __init__(self, w: int, h: int):
        self.img = Image.new("RGB", (w, h), BG)
        self.d = ImageDraw.Draw(self.img)
        self.w, self.h = w, h
        self.rings: list = []

    def rect(self, box, fill=None, outline=None, r=0, width=1):
        self.d.rounded_rectangle(box, radius=round(r), fill=fill, outline=outline, width=width)

    def width(self, s, size, weight="regular", spacing=0.0):
        return self.d.textlength(s, font=font(size, weight)) + spacing * max(0, len(s) - 1)

    def wrap(self, s, size, weight, max_w):
        lines, cur = [], ""
        for word in s.split(" "):
            test = f"{cur} {word}".strip()
            if cur and self.width(test, size, weight) > max_w:
                lines.append(cur)
                cur = word
            else:
                cur = test
        lines.append(cur)
        for line in lines:
            if self.width(line, size, weight) > max_w + 0.5:
                raise ValueError(f"word wider than {max_w:.0f}px: {line!r}")
        return lines

    def text(self, x, mid, s, size, weight="regular", fill=FG, spacing=0.0, anchor="l",
             max_w=None):
        """One line, vertically centred on `mid`. Refuses to overflow `max_w`."""
        w = self.width(s, size, weight, spacing)
        if max_w is not None and w > max_w + 0.5:
            raise ValueError(f"{s!r} is {w:.0f}px wide, room for {max_w:.0f}px")
        x = x - w if anchor == "r" else x - w / 2 if anchor == "m" else x
        f = font(size, weight)
        if spacing:
            for ch in s:
                self.d.text((x, mid), ch, font=f, fill=fill, anchor="lm")
                x += self.d.textlength(ch, font=f) + spacing
        else:
            self.d.text((x, mid), s, font=f, fill=fill, anchor="lm")
        return w

    def strike(self, x, mid, w, fill):
        self.rect((x, mid + 1, x + w, mid + 3), fill=fill)

    def tick(self, x, mid, s, done):
        top = mid - s / 2
        if done:
            self.rect((x, top, x + s, top + s), fill=GO, r=s * 0.22)
            self.d.line([(x + s * .26, top + s * .52), (x + s * .44, top + s * .70),
                         (x + s * .76, top + s * .32)], fill="#ffffff",
                        width=max(2, round(s * .11)), joint="curve")
        else:
            self.rect((x, top, x + s, top + s), fill=BG, outline=LINE, r=s * 0.22)

    def paste(self, im, x, y, r=10):
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.size[0] - 1, im.size[1] - 1),
                                               radius=r, fill=255)
        self.img.paste(im, (round(x), round(y)), mask)

    def ring(self, box):
        """Explainer mark, not part of the page: where the worker touches."""
        self.rings.append(box)

    def done(self) -> Image.Image:
        for x0, y0, x1, y1 in self.rings:
            self.rect((x0 - 6, y0 - 6, x1 + 6, y1 + 6), outline=ACCENT, r=12, width=5)
            tw = self.width("TOUCH HERE", 15, "bold")
            self.rect((x1 - tw - 22, y0 - 20, x1 + 6, y0 + 10), fill=ACCENT, r=15)
            self.text(x1 - tw - 8, y0 - 5, "TOUCH HERE", 15, "bold", fill="#ffffff")
        return self.img


# --------------------------------------------------------------------------------------
# What is on the bench at a given moment, and the pages' rules for showing it
# --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Parcel:
    bin_id: str
    order: str
    carrier: str
    pouches: tuple          # ((text, ticked), ...)
    extras: tuple
    photo: bool = False

    @property
    def bags_left(self):
        return sum(1 for _, ok in self.pouches if not ok)

    @property
    def extras_left(self):
        return sum(1 for _, ok in self.extras if not ok)


@dataclass(frozen=True)
class Day:
    carriers: tuple         # ((name, finished today, exported for today), ...)

    @property
    def done(self):
        return sum(c[1] for c in self.carriers)

    @property
    def total(self):
        return sum(c[2] for c in self.carriers)


def tablet_banner(p):       # view.html render()
    if p is None:
        return "", "Scannez un bac", "Posez le bac sur l'établi, présentez son QR"
    if p.bags_left:
        return ("wait", f"{p.bags_left} sachet(s) à mettre",
                "Mettez-les dans le colis, puis touchez chaque sachet sur l'écran du portable")
    if p.extras_left:
        return ("wait", "Scannez les produits annexes",
                f"{p.extras_left} article(s) sur l'étagère à scanner")
    if not p.photo:
        return "wait", "PÉDALE", "Colis ouvert sur le tapis, appuyez sur la pédale"
    return "go", "Étiquette + sac", "Collez, fermez, jetez dans le sac transporteur"


def laptop_banner(p):       # ship.html step()
    if p is None:
        return "", "Scannez un bac"
    if p.bags_left:
        return ("wait", f"{p.bags_left} sachet(s) à mettre : "
                        "touchez-les dans la liste une fois dans le colis")
    if p.extras_left:
        return "wait", f"Scannez {p.extras_left} produit(s) annexe(s)"
    if not p.photo:
        return "wait", "Colis ouvert sur le tapis → PÉDALE"
    return "go", "Étiquette, fermez, dans le sac"


def missing(p):             # service.can_ship(), joined the way ship.html shows it
    out = []
    if p.bags_left:
        out.append(f"{p.bags_left} sachet(s) non coché(s)")
    if p.extras_left:
        out.append(f"{p.extras_left} produit(s) annexe(s) non scanné(s)")
    if not p.photo:
        out.append("pas de photo du colis")
    return " · ".join(out)


def parcel_photo(w, h, bags=0, bottle=False, box=True) -> Image.Image:
    """Drawn stand-in for the camera: the mat from above, the open box, what is in it."""
    w, h = round(w), round(h)
    img = Image.new("RGB", (w, h), "#23272b")
    d = ImageDraw.Draw(img)
    d.rectangle((w * .05, h * .07, w * .95, h * .93), fill="#46524a")
    if not box:
        return img
    bx0, by0, bx1, by1 = w * .28, h * .15, w * .72, h * .85
    d.rectangle((bx0 - w * .07, by0 + h * .03, bx0, by1 - h * .03), fill="#dcbc95")
    d.rectangle((bx1, by0 + h * .03, bx1 + w * .07, by1 - h * .03), fill="#dcbc95")
    d.rectangle((bx0, by0, bx1, by1), fill="#c49a6c")
    ix0, iy0, ix1, iy1 = bx0 + w * .02, by0 + h * .045, bx1 - w * .02, by1 - h * .045
    d.rectangle((ix0, iy0, ix1, iy1), fill="#9c774f")
    slot = (ix1 - ix0) / 4
    for i in range(bags):
        x = ix0 + slot * i + slot * .12
        d.rounded_rectangle((x, iy0 + h * .05, x + slot * .76, iy1 - h * .09), radius=6,
                            fill="#2f5d3a")
        d.rectangle((x + slot * .12, iy0 + h * .17, x + slot * .64, iy0 + h * .31),
                    fill="#f1f1f1")
    if bottle:
        x = ix0 + slot * 3.3
        d.rounded_rectangle((x, iy0 + h * .2, x + slot * .42, iy1 - h * .12), radius=8,
                            fill="#d9962b")
        d.rectangle((x + slot * .12, iy0 + h * .12, x + slot * .3, iy0 + h * .2),
                    fill="#222222")
    return img


def _photo_of(p):
    return dict(bags=len(p.pouches) - p.bags_left, bottle=bool(p.extras) and not p.extras_left)


# --------------------------------------------------------------------------------------
# The tablet: view.html at 1024 x 768, 18 px base
# --------------------------------------------------------------------------------------

def tablet(p: Parcel | None, day: Day, alert: str | None = None, W=1024, H=768):
    B = 18
    pad = Pad(W, H)
    x0, xr = 1.4 * B, W - 1.4 * B
    y = 0

    if alert:                                           # .alert, above the banner
        lines = pad.wrap(alert, 1.9 * B, "black", xr - x0)
        lh = 1.9 * B * 1.4
        h = len(lines) * lh + 1.6 * B
        pad.rect((0, 0, W, h), fill=BAD)
        for i, line in enumerate(lines):
            pad.text(x0, .8 * B + lh * (i + .5), line, 1.9 * B, "black", fill="#ffffff")
        pad.rect((0, h, W, h + 2), fill="#ffffff")
        y = h + 2

    tone, big, sub = tablet_banner(p)                   # #step and #sub
    bg, fg = TONE[tone]
    big_lines = pad.wrap(big, 2.7 * B, "black", xr - x0)
    sub_lines = pad.wrap(sub, 1.4 * B, "regular", xr - x0)
    blh, slh = 2.7 * B * 1.1, 1.4 * B * 1.4
    h = 2.6 * B + len(big_lines) * blh + .35 * B + len(sub_lines) * slh
    pad.rect((0, y, W, y + h), fill=bg)
    if not tone:
        pad.rect((0, y + h - 1, W, y + h), fill=LINE)
    ty = y + 1.3 * B
    for line in big_lines:
        pad.text(x0, ty + blh / 2, line, 2.7 * B, "black", fill=fg)
        ty += blh
    ty += .35 * B
    for line in sub_lines:
        pad.text(x0, ty + slh / 2, line, 1.4 * B, fill=mix(fg if fg.startswith("#") else FG, bg, .75))
        ty += slh
    y += h + B

    # .head: bin box, order, carrier
    size = 2.6 * B
    box_h = size * 1.4 + .4 * B
    box_w = (pad.width(p.bin_id, size, "black") if p else 1.2 * B) + 2 * B
    pad.rect((x0, y, x0 + box_w, y + box_h), fill=CARD, outline=LINE, r=14)
    mid = y + box_h / 2
    if p:
        pad.text(x0 + B, mid, p.bin_id, size, "black")
    else:                                               # the dash between parcels
        pad.rect((x0 + B, mid - 2, x0 + 2.2 * B, mid + 2), fill=FG)
    pad.text(x0 + box_w + B, mid, f"Commande {p.order}" if p else "...", 2.1 * B, "bold")
    if p:
        cw = pad.width(p.carrier, 1.3 * B)
        ch = 1.3 * B * 1.4 + .4 * B
        pad.rect((xr - cw - 1.8 * B, mid - ch / 2, xr, mid + ch / 2), fill=CARD, outline=LINE,
                 r=ch / 2)
        pad.text(xr - .9 * B, mid, p.carrier, 1.3 * B, fill=DIM, anchor="r")
    y += box_h + .9 * B

    if p:                                               # .tally
        pills = [(f"{len(p.pouches) - p.bags_left}/{len(p.pouches)}", "sachets",
                  not p.bags_left)]
        if p.extras:
            pills.append((f"{len(p.extras) - p.extras_left}/{len(p.extras)}", "annexes",
                          not p.extras_left))
        pills.append(("oui" if p.photo else "non", "photo", p.photo))
        px, ph = x0, 1.5 * B * 1.4 + B
        for value, label, ok in pills:
            pbg, pfg = (GO_BG, GO) if ok else (BAD_BG, BAD)
            vw = pad.width(value, 1.5 * B, "bold")
            lw = pad.width(" " + label, 1.2 * B)
            pad.rect((px, y, px + vw + lw + 1.8 * B, y + ph), fill=pbg, r=12)
            pad.text(px + .9 * B, y + ph / 2, value, 1.5 * B, "bold", fill=pfg)
            pad.text(px + .9 * B + vw, y + ph / 2 + 2, " " + label, 1.2 * B, fill=pfg)
            px += vw + lw + 2.4 * B
        y += ph
    y += B

    # .card with both lists
    h2_h = .7 * B + .95 * B * 1.4 + .3 * B
    row_h = max(1.6 * B * 1.4, 2.1 * B) + 1.2 * B
    empty_h = 1.15 * B * 1.4 + 1.2 * B
    sections = [("SACHETS", p.pouches if p else ()), ("PRODUITS ANNEXES", p.extras if p else ())]
    inner = sum(h2_h + (len(it) * row_h if it else empty_h) for _, it in sections)
    bottom = y + .4 * B + inner + .6 * B
    pad.rect((x0, y, xr, bottom), fill=CARD, outline=LINE, r=14)
    cx, cxr = x0 + B, xr - B
    yy = y + .4 * B
    for title, items in sections:
        pad.text(cx, yy + .7 * B + .95 * B * .7, title, .95 * B, "bold", fill=DIM,
                 spacing=.08 * .95 * B)
        yy += h2_h
        if not items:
            pad.text(cx, yy + empty_h / 2, "aucun", 1.15 * B, fill=DIM)
            yy += empty_h
            continue
        for i, (text, ok) in enumerate(items):
            m = yy + row_h / 2
            pad.tick(cx, m, 2.1 * B, ok)
            tx = cx + 3.1 * B
            w = pad.text(tx, m, text, 1.6 * B, fill=DIM if ok else FG, max_w=cxr - tx)
            if ok:
                pad.strike(tx, m, w, DIM)
            if i < len(items) - 1:
                pad.rect((cx, yy + row_h - 1, cxr, yy + row_h), fill=LINE)
            yy += row_h

    if p and p.photo:                                   # #photobox, below the fold here
        yy = bottom + .9 * B
        pad.text(x0, yy + .7 * B + 12, "PHOTO ENREGISTRÉE", .95 * B, "bold", fill=DIM,
                 spacing=.08 * .95 * B)
        pad.paste(parcel_photo(380, 214, **_photo_of(p)), x0, yy + h2_h, r=12)

    fh = 1.05 * B * 1.4 + 1.4 * B                       # footer
    fy = H - fh
    pad.rect((0, fy, W, H), fill=CARD)
    pad.rect((0, fy, W, fy + 1), fill=LINE)
    fs, m, x = 1.05 * B, fy + fh / 2, x0
    x += pad.text(x, m, "Aujourd'hui : ", fs, fill=DIM)
    x += pad.text(x, m, f"{day.done} / {day.total}", fs, "bold", fill=FG)
    x += pad.text(x, m, " colis", fs, fill=DIM) + 1.2 * B
    pad.text(x, m, " · ".join(f"{n} {d}/{t}" for n, d, t in day.carriers), fs, fill=DIM)
    pad.text(xr, m, "en ligne", fs, fill=DIM, anchor="r")
    return pad.done()


# --------------------------------------------------------------------------------------
# The laptop: ship.html at 1280 x 860, 16 px base (narrow enough to read when shown)
# --------------------------------------------------------------------------------------

def _button(pad, x0, y, x1, label, primary, enabled):
    h = 16.8 * 1.45 + 28.8 + 2
    bg, fg, ol = (ACCENT, "#ffffff", ACCENT) if primary else (CARD, FG, LINE)
    if enabled:
        pad.rect((x0, y, x1, y + h), fill=bg, outline=ol, r=10)
        pad.text((x0 + x1) / 2, y + h / 2, label, 16.8, fill=fg, anchor="m")
    else:                                               # opacity .4 over the white card
        pad.rect((x0, y, x1, y + h), fill=mix(bg, CARD, .4), outline=mix(ol, CARD, .4), r=10)
        pad.text((x0 + x1) / 2, y + h / 2, label, 16.8, fill=mix(fg, CARD, .4), anchor="m")
    return (x0, y, x1, y + h)


def laptop(p: Parcel | None, day: Day, touch=None, W=1280, H=860):
    B = 16
    pad = Pad(W, H)
    hh = B * 1.45 + 1.5 * B                             # header
    pad.rect((0, 0, W, hh), fill=CARD)
    pad.rect((0, hh - 1, W, hh), fill=LINE)
    pad.text(B, hh / 2, "Poste d'expédition", B, "bold")
    pad.text(W - B, hh / 2, "en ligne", .85 * B, fill=DIM, anchor="r")
    y = hh + B

    tone, text = laptop_banner(p)                       # #step
    bg, fg = TONE[tone]
    sh = 1.35 * B * 1.45 + 1.8 * B
    pad.rect((B, y, W - B, y + sh), fill=bg, outline=None if tone else LINE, r=14)
    pad.text(2.1 * B, y + sh / 2, text, 1.35 * B, "bold", fill=fg, max_w=W - 4.2 * B)
    y += sh + B

    right_w = 340
    lx0, lx1 = B, W - 2 * B - right_w
    rx0, rx1 = W - B - right_w, W - B
    h2_first = 3.2 + 23.2 + 12.8
    h2_next = 19.2 + 23.2 + 12.8
    done_h, todo_h = 26.7 + 19.2, 26.7 + 27.2

    rows = [(t, ok) for t, ok in (p.pouches if p else ())]
    extras = list(p.extras if p else ())
    left_h = (2 * B + h2_first + 46.4 + (23.2 if p else 0) + h2_next
              + sum(done_h if ok else todo_h for _, ok in rows) + h2_next + len(extras) * done_h)
    miss = missing(p) if p else ""
    miss_lines = pad.wrap(miss, 15.2, "regular", right_w - 2 * B) if miss else []
    counts = [("Total", day.done, day.total), *day.carriers]
    video_h = (right_w - 2 * B) * 9 / 16
    btn_h = 16.8 * 1.45 + 28.8 + 2
    right_h = (2 * B + h2_first + video_h + 2 * (9.6 + btn_h) + 9.6 + 22 * len(miss_lines)
               + 22.4 + 23.2 + 12.8 + len(counts) * done_h)
    card_h = max(left_h, right_h)
    if y + card_h > H:
        raise ValueError(f"laptop cards overflow the screen by {y + card_h - H:.0f}px")
    for x_a, x_b in ((lx0, lx1), (rx0, rx1)):
        pad.rect((x_a, y, x_b, y + card_h), fill=CARD, outline=LINE, r=14)

    def h2(x, yy, title, first):
        top = yy + (3.2 if first else 19.2)
        pad.text(x, top + 11.6, title, B, "bold", fill=DIM, spacing=.06 * B)
        return yy + (h2_first if first else h2_next)

    # left card: Bac, Sachets, Produits annexes
    cx, cxr = lx0 + B, lx1 - B
    yy = h2(cx, y + B, "BAC", True)
    pad.text(cx, yy + 23.2, f"Commande {p.order}" if p else "Scannez un bac", 2 * B, "bold")
    yy += 46.4
    if p:
        pad.text(cx, yy + 11.6, p.carrier, B, fill=DIM)
        yy += 23.2
    yy = h2(cx, yy, "SACHETS", False)
    for i, (t, ok) in enumerate(rows):
        rh = done_h if ok else todo_h
        m = yy + rh / 2
        if touch == ("pouch", i):
            pad.rect((cx - 8, yy + 2, cxr + 8, yy + rh - 2), fill=WAIT_BG, r=8)
            pad.ring((cx - 8, yy + 2, cxr + 8, yy + rh - 2))
        pad.tick(cx, m, 25.6, ok)
        tx = cx + 37.6
        w = pad.text(tx, m, t, 18.4, fill=DIM if ok else FG, max_w=cxr - tx)
        if ok:
            pad.strike(tx, m, w, DIM)
        if i < len(rows) - 1:
            pad.rect((cx, yy + rh - 1, cxr, yy + rh), fill=LINE)
        yy += rh
    yy = h2(cx, yy, "PRODUITS ANNEXES", False)
    for i, (t, ok) in enumerate(extras):
        m = yy + done_h / 2
        pad.tick(cx, m, 25.6, ok)
        w = pad.text(cx + 37.6, m, t, 18.4, fill=DIM if ok else FG)
        if ok:
            pad.strike(cx + 37.6, m, w, DIM)
        yy += done_h

    # right card: photo, buttons, what is missing, carrier count
    cx, cxr = rx0 + B, rx1 - B
    yy = h2(cx, y + B, "PHOTO COLIS", True)
    cam = parcel_photo(cxr - cx, video_h, **(_photo_of(p) if p else dict(box=False)))
    pad.paste(cam, cx, yy)
    yy += video_h + 9.6
    _button(pad, cx, yy, cxr, "PHOTO (pédale)", False, True)
    yy += btn_h + 9.6
    finish = _button(pad, cx, yy, cxr, "COLIS TERMINÉ", True, bool(p) and not miss)
    if touch == ("finish",):
        pad.ring(finish)
    yy += btn_h + 9.6
    for line in miss_lines:
        pad.text(cx, yy + 11, line, 15.2, fill=BAD)
        yy += 22
    yy = h2(cx, yy + 3.2, "COMPTAGE TRANSPORTEURS", False) - 3.2
    for i, (name, d, t) in enumerate(counts):
        m = yy + done_h / 2
        pad.text(cx, m, name, 18.4)
        pad.text(cxr, m, f"{d} / {t}", 18.4, fill=DIM, anchor="r")
        if i < len(counts) - 1:
            pad.rect((cx, yy + done_h - 1, cxr, yy + done_h), fill=LINE)
        yy += done_h
    return pad.done()


# --------------------------------------------------------------------------------------
# Catherine: check.html at 1280 x 860, 16 px base
# --------------------------------------------------------------------------------------

def catherine(p: Parcel | None, left=0, errors=(), W=1280, H=860):
    B = 16
    pad = Pad(W, H)
    hh = B * 1.45 + 1.5 * B
    pad.rect((0, 0, W, hh), fill=CARD)
    pad.rect((0, hh - 1, W, hh), fill=LINE)
    x = B + pad.text(B, hh / 2, "Contrôle des colis", B, "bold") + B
    if left:
        pad.text(x, hh / 2, f"reste {left} à contrôler", B, "semibold")
    pad.text(W - B, hh / 2, "en ligne", .85 * B, fill=DIM, anchor="r")

    main_w = min(W, 1300)
    mx0 = (W - main_w) / 2 + B
    mw = main_w - 2 * B
    y = hh + B
    if p is None:
        pad.text(W / 2, y + 4 * B + 22.4 * .725, "Rien à contrôler pour le moment.", 22.4,
                 fill=DIM, anchor="m")
        return pad.done()

    lw = (mw - B) * 1.6 / 2.6
    rx0 = mx0 + lw + B
    ph = (lw - 2 * B) * 9 / 16
    pad.rect((mx0, y, mx0 + lw, y + ph + 2 * B), fill=CARD, outline=LINE, r=14)
    photo = parcel_photo(lw - 2 * B, ph, **_photo_of(p))
    pad.paste(photo, mx0 + B, y + B)

    h2_h = 16 + 14.4 * 1.45 + 4.8
    li_h = 17.6 + 18.4 * 1.45
    btn_h = 19.2 * 1.45 + 32
    rh = (2 * B + 41.8 + 23.2 + 2 * h2_h + (len(p.pouches) + max(1, len(p.extras))) * li_h
          + 19.2 + btn_h)
    pad.rect((rx0, y, mx0 + mw, y + rh), fill=CARD, outline=LINE, r=14)
    cx, cxr = rx0 + B, mx0 + mw - B
    yy = y + B
    pad.text(cx, yy + 20.9, f"Commande {p.order}", 28.8, "bold")
    yy += 41.8
    pad.text(cx, yy + 11.6, p.carrier, B, fill=DIM)
    yy += 23.2
    for title, items in (("SACHETS", [t for t, _ in p.pouches]),
                         ("PRODUITS ANNEXES", [t for t, _ in p.extras] or ["aucun"])):
        pad.text(cx, yy + 16 + 10.4, title, 14.4, "bold", fill=DIM, spacing=.06 * 14.4)
        yy += h2_h
        for i, t in enumerate(items):
            pad.text(cx, yy + li_h / 2, t, 18.4 if t != "aucun" else B,
                     fill=DIM if t == "aucun" else FG, max_w=cxr - cx)
            if i < len(items) - 1:
                pad.rect((cx, yy + li_h - 1, cxr, yy + li_h), fill=LINE)
            yy += li_h
    yy += 19.2
    half = (cxr - cx - 9.6) / 2
    for i, (label, colour) in enumerate((("OK", GO), ("Erreur", BAD))):
        bx = cx + i * (half + 9.6)
        pad.rect((bx, yy, bx + half, yy + btn_h), fill=colour, r=10)
        pad.text(bx + half / 2, yy + btn_h / 2, label, 19.2, "bold", fill="#ffffff", anchor="m")

    if errors:
        ey = y + max(ph + 2 * B, rh) + 24
        row_h = 17.6 + 40.8
        eh = 2 * B + h2_h + len(errors) * row_h
        pad.rect((mx0, ey, mx0 + mw, ey + eh), fill=CARD, outline=LINE, r=14)
        pad.text(mx0 + B, ey + B + 16 + 10.4, "EN ERREUR : COLIS À RESSORTIR DU SAC", 14.4,
                 "bold", fill=DIM, spacing=.06 * 14.4)
        yy = ey + B + h2_h
        for order, carrier in errors:
            m = yy + row_h / 2
            pad.text(mx0 + B, m, f"Commande {order}, sac {carrier}", 18.4, "semibold", fill=BAD)
            bw = pad.width("Corrigé", B) + 32
            bx1 = mx0 + mw - B
            pad.rect((bx1 - bw, m - 20.4, bx1, m + 20.4), fill=FG, r=10)
            pad.text(bx1 - bw / 2, m, "Corrigé", B, fill="#ffffff", anchor="m")
            yy += row_h
        if ey + eh > H:
            raise ValueError("Catherine's error list overflows the screen")
    return pad.done()


# --------------------------------------------------------------------------------------
# The sample day the workbook walks through
# --------------------------------------------------------------------------------------

P1 = Parcel("A23", "48213", "Colissimo",
            pouches=(("Gelato, 5 g", False), ("Amnesia Haze, 10 g", False),
                     ("Lemon Haze, 2 g", False)),
            extras=(("HUILE-10ML ×1", False),))
P2 = replace(P1, pouches=tuple((t, i < 2) for i, (t, _) in enumerate(P1.pouches)))
P3 = replace(P1, pouches=tuple((t, True) for t, _ in P1.pouches))
P4 = replace(P3, extras=(("HUILE-10ML ×1", True),))
P5 = replace(P4, photo=True)
NEXT = Parcel("A24", "48220", "GLS", pouches=(("Gelato, 10 g", False), ("Critical, 5 g", False)),
              extras=())

DAY0 = Day((("Colissimo", 0, 25), ("Chronopost", 0, 10), ("GLS", 0, 5)))
DAY14 = Day((("Colissimo", 9, 25), ("Chronopost", 3, 10), ("GLS", 2, 5)))
DAY15 = Day((("Colissimo", 10, 25), ("Chronopost", 3, 10), ("GLS", 2, 5)))
DAYEND = Day((("Colissimo", 25, 25), ("Chronopost", 10, 10), ("GLS", 5, 5)))
ALERT = "ERREUR commande 48213 : sortez-le du sac Colissimo"

PICTURES = {
    "tablet_before": lambda: tablet(None, DAY0),
    "tablet_1": lambda: tablet(P1, DAY14),
    "tablet_2": lambda: tablet(P2, DAY14),
    "tablet_3": lambda: tablet(P3, DAY14),
    "tablet_4": lambda: tablet(P4, DAY14),
    "tablet_5": lambda: tablet(P5, DAY14),
    "tablet_6": lambda: tablet(None, DAY15),
    "tablet_7": lambda: tablet(NEXT, DAY15, alert=ALERT),
    "tablet_end": lambda: tablet(None, DAYEND),
    "laptop_before": lambda: laptop(None, DAY0),
    "laptop_1": lambda: laptop(P1, DAY14),
    "laptop_2": lambda: laptop(P2, DAY14, touch=("pouch", 2)),
    "laptop_3": lambda: laptop(P3, DAY14),
    "laptop_4": lambda: laptop(P4, DAY14),
    "laptop_5": lambda: laptop(P5, DAY14, touch=("finish",)),
    "laptop_6": lambda: laptop(None, DAY15),
    "laptop_end": lambda: laptop(None, DAYEND),
    "catherine_7": lambda: catherine(P5, left=6, errors=(("48190", "GLS"),)),
}


def render_all(out_dir: Path = OUT_DIR) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, draw in PICTURES.items():
        path = out_dir / f"{name}.png"
        draw().save(path, optimize=True)
        paths[name] = path
    return paths


HTML_OUT = Path(__file__).resolve().parent.parent / "html" / "CBDOO_Expedition_Screens.html"

TABLET = "Tablet: at eye level, nobody touches it"
LAPTOP = "Laptop: the worker touches here"
CATH = "Catherine's page: on her own computer"

#: (anchor, title, what the pictures show, [(label, picture), ...]) in the order of one parcel
WALKTHROUGH = [
    ("before", "Before the first parcel",
     "Tablet: waiting for a bin. Laptop: the station is open, nothing to tick yet. "
     "Counter 0 / 40.",
     [(TABLET, "tablet_before"), (LAPTOP, "laptop_before")]),
    ("step1", "1. Scan the bin",
     "The order in bin A23 appears on both screens. Everything is red: nothing is done yet. "
     "On the laptop, under COLIS TERMINÉ, in red: what is still missing.",
     [(TABLET, "tablet_1"), (LAPTOP, "laptop_1")]),
    ("step2", "2. Bags in the box",
     "2 bags are in the box and were touched on the laptop: they are green and crossed out. "
     "Next: Lemon Haze. The blue ring shows where to touch.",
     [(TABLET, "tablet_2"), (LAPTOP, "laptop_2")]),
    ("step3", "3. Other products",
     "All bags done. The oil still has to be taken from the shelf and scanned.",
     [(TABLET, "tablet_3"), (LAPTOP, "laptop_3")]),
    ("step4", "4. Photo",
     "Everything is in the box. The tablet says PÉDALE: press the foot pedal with the box "
     "open on the mat.",
     [(TABLET, "tablet_4"), (LAPTOP, "laptop_4")]),
    ("step5", "5. Label, close, sack",
     "Everything is green. Label on by hand, close the box, into the Colissimo sack, then "
     "touch COLIS TERMINÉ (blue ring).",
     [(TABLET, "tablet_5"), (LAPTOP, "laptop_5")]),
    ("step6", "6. COLIS TERMINÉ",
     "Back to the start for the next bin. The counter went from 14 to 15 / 40.",
     [(TABLET, "tablet_6"), (LAPTOP, "laptop_6")]),
    ("step7", "7. Double check",
     "Catherine compares the photo with the list and clicks OK or Erreur. Order 48190 is "
     "waiting in \"En erreur\" for Corrigé. Below: on the tablet after an Erreur, the red "
     "strip, while the worker is already on the next bin.",
     [(CATH, "catherine_7"), (TABLET, "tablet_7")]),
    ("end", "End of the day",
     "Every carrier is full (Colissimo 25/25, Chronopost 10/10, GLS 5/5): the sacks can go.",
     [(TABLET, "tablet_end"), (LAPTOP, "laptop_end")]),
]

PAGE = """<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CBDOO expedition table: the screens</title>
<style>
  body { margin:0; font:16px/1.5 system-ui,sans-serif; background:#eceef2; color:#1a1d29; }
  .page { max-width:1320px; margin:0 auto; padding:24px 16px 60px; }
  h1 { font-size:28px; line-height:1.2; margin:0 0 6px; }
  .lead { color:#374151; margin:0 0 16px; max-width:75ch; }
  nav { display:flex; flex-wrap:wrap; gap:8px; margin:0 0 28px; }
  nav a { background:#fff; border:1px solid #d1d5db; border-radius:999px; padding:4px 12px;
          color:#1a1d29; text-decoration:none; font-size:14px; }
  section { background:#fff; border:1px solid #e5e7eb; border-radius:16px; padding:20px;
            margin:0 0 28px; }
  h2 { margin:0 0 6px; font-size:22px; }
  .cap { color:#374151; margin:0 0 18px; max-width:80ch; }
  figure { margin:0 0 22px; }
  figcaption { font-weight:700; font-size:13px; text-transform:uppercase; letter-spacing:.05em;
               color:#6b7280; margin:0 0 6px; }
  section img { display:block; width:100%; height:auto; border:1px solid #d1d5db;
                border-radius:10px; cursor:zoom-in; }
  #big { position:fixed; inset:0; background:rgba(0,0,0,.85); overflow:auto; cursor:zoom-out; }
  #big[hidden] { display:none; }
  #big img { display:block; margin:24px auto; }
</style>
<div class="page">
  <h1>CBDOO expedition table: the screens, step by step</h1>
  <p class="lead">What the tablet, the laptop and Catherine's page show at every step of one
    parcel. The blue "TOUCH HERE" rings are only in these pictures, to show where the worker
    touches. Click a picture to see it full size.</p>
  <nav>@@NAV@@</nav>
  @@SECTIONS@@
</div>
<div id="big" hidden><img alt=""></div>
<script>
  const big = document.getElementById("big"), bigImg = big.querySelector("img");
  document.querySelectorAll("section img").forEach(i => i.addEventListener("click", () => {
    bigImg.src = i.src; big.hidden = false; }));
  big.addEventListener("click", () => { big.hidden = true; });
</script>
"""


def build_html(paths: dict[str, Path], out: Path = HTML_OUT) -> Path:
    """One self-contained file: the pictures are inlined, so it can be sent as it is."""
    import base64
    from html import escape

    def img(name):
        data = base64.b64encode(paths[name].read_bytes()).decode()
        width = Image.open(paths[name]).width      # never stretched past its real size
        return (f'<img src="data:image/png;base64,{data}" style="max-width:{width}px" '
                f'alt="{escape(name)}">')

    nav = "".join(f'<a href="#{k}">{escape(t)}</a>' for k, t, _, _ in WALKTHROUGH)
    sections = "\n".join(
        f'<section id="{k}"><h2>{escape(t)}</h2><p class="cap">{escape(c)}</p>'
        + "".join(f"<figure><figcaption>{escape(label)}</figcaption>{img(n)}</figure>"
                  for label, n in pics)
        + "</section>"
        for k, t, c, pics in WALKTHROUGH)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.replace("@@NAV@@", nav).replace("@@SECTIONS@@", sections),
                   encoding="utf-8")
    return out


if __name__ == "__main__":
    print(build_html(render_all()))
