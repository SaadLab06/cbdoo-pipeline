"""Bin labels for the Zebra: two 87 x 70 mm bin labels on each 98 x 150 mm label of the
roll already in the printer. The code big, the same code as a QR, nothing else.

Stuck once on each bin and never reprinted. Nothing that could be wrong by the next
morning goes on here: no order number, no product, no date. Which order is in A01 today
lives in the software, not on the plastic.

The codes are the ones already written on the shelves (photos, 2026-09-13): one shelving
unit per letter, 5 levels numbered 0 (top) to 4, 8 bins per level, so A01..A08 on the
top level down to A41..A48. Same formula as `cbdoo.domain.bin_id`. The QR payload is the
bare code ("A01"), which is what `LineService.resolve_bin()` expects.

Why two per page: the Zebra holds the 98 x 150 mm shipping-label roll, and a bin label is
87 x 70 mm, so two stacked take 87 x 140 mm and share one cut line. Printed through the
Zebra's Windows driver (label size 9.8 x 15 cm, "actual size"), the way CBDOO already
prints its labels. A PDF rather than raw ZPL because the Zebra's resolution (203 or 300
dpi) is not known yet, and a PDF page comes out the same physical size on both.

    python scripts/bin_labels_pdf.py            # shelf A: A01..A48, 40 labels, 20 pages
    python scripts/bin_labels_pdf.py A B C D    # several units, one PDF
    python scripts/bin_labels_pdf.py --check

Writes ../pdf/CBDOO_Bin_Labels_<units>.pdf relative to this file.
"""
import sys
from pathlib import Path

import segno
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

PDF_DIR = Path(__file__).resolve().parent.parent / "pdf"

LEVELS, PER_LEVEL = 5, 8                 # per shelving unit, as built
PAGE_W, PAGE_H = 98 * mm, 150 * mm       # the roll in the Zebra, measured by CBDOO
# The label on the bins, measured by CBDOO at 85 x 68 mm, plus 1 mm on each side after
# the first test print on a bin (asked 2026-09-15).
LABEL_W, LABEL_H = 87 * mm, 70 * mm
PER_PAGE = 2
# Flush with the left and top edges of the roll label, so the roll's own edges are two
# sides of the bin label and the only cuts are down the right, between the two labels and
# under the second one. Centred, Lukas had to cut both sides (2026-09-13). The code and
# QR still sit ~10 mm in from the left, which survives this Zebra's habit of printing a
# few millimetres too far left.
X0 = 0
Y0 = PAGE_H - PER_PAGE * LABEL_H

# Vertical budget of one bin label, top to bottom: 6 + text 26 + 6 + QR 26 + 6 = 70 mm.
# The 6 mm around the QR is its quiet zone (4 modules at 1.24 mm).
CAP_H, QR_SIDE, PAD_TOP, GAP = 26 * mm, 26 * mm, 6 * mm, 6 * mm
FONT = "Helvetica-Bold"
CAP_RATIO = 0.718                        # Helvetica cap height per point of size


def codes_for(units: list[str]) -> list[str]:
    return [f"{u}{level}{pos}" for u in units
            for level in range(LEVELS) for pos in range(1, PER_LEVEL + 1)]


def make_qr(code: str) -> segno.QRCode:
    # micro=False matters: left to itself segno encodes a 3-character code as a Micro QR,
    # which most handheld and presentation scanners do not read at all.
    # error="Q": glare and scuffing on a crate handled all day.
    return segno.make(code, error="q", micro=False, boost_error=False)


def draw_qr(c: canvas.Canvas, x: float, y: float, side: float, code: str) -> None:
    """Vector modules, not a bitmap: sharp edges at any printer resolution. Dark modules
    in a row are merged into one rectangle so no hairline gaps appear between them."""
    matrix = [list(row) for row in make_qr(code).matrix_iter(border=0)]
    mod = side / len(matrix)
    c.setFillGray(0)
    for r, row in enumerate(matrix):
        top = y + side - (r + 1) * mod
        col = 0
        while col < len(row):
            if not row[col]:
                col += 1
                continue
            start = col
            while col < len(row) and row[col]:
                col += 1
            c.rect(x + start * mod, top - 0.02 * mm, (col - start) * mod,
                   mod + 0.04 * mm, stroke=0, fill=1)


def draw_label(c: canvas.Canvas, x: float, y: float, code: str, size: float) -> None:
    # Cut guides, thin and grey, only where scissors go: the right side and under the
    # label. Left and top are the roll label's own edges, so no line is drawn there.
    c.setStrokeGray(0.6)
    c.setLineWidth(0.4)
    c.line(x + LABEL_W, y, x + LABEL_W, y + LABEL_H)
    c.line(x, y, x + LABEL_W, y)

    c.setFillGray(0)
    c.setFont(FONT, size)
    baseline = y + LABEL_H - PAD_TOP - CAP_H
    c.drawCentredString(x + LABEL_W / 2, baseline, code)
    draw_qr(c, x + (LABEL_W - QR_SIDE) / 2, baseline - GAP - QR_SIDE, QR_SIDE, code)


def font_size(c: canvas.Canvas, codes: list[str]) -> float:
    """One size for every label: cap height fixed at CAP_H, shrunk only if the widest
    code would not fit across the label."""
    size = CAP_H / CAP_RATIO
    widest = max(codes, key=lambda s: c.stringWidth(s, FONT, size))
    room = LABEL_W - 8 * mm
    return min(size, size * room / c.stringWidth(widest, FONT, size))


def main(units: list[str]) -> Path:
    codes = codes_for(units)
    out = PDF_DIR / f"CBDOO_Bin_Labels_{''.join(units)}.pdf"
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(out), pagesize=(PAGE_W, PAGE_H))
    c.setTitle(f"CBDOO bin labels {' '.join(units)} (2 x 87 x 70 mm per Zebra label)")
    size = font_size(c, codes)
    for i, code in enumerate(codes):
        slot = i % PER_PAGE
        if i and slot == 0:
            c.showPage()
        # slot 0 on top, slot 1 underneath: A01 above A02, reading order on the page
        draw_label(c, X0, Y0 + (PER_PAGE - 1 - slot) * LABEL_H, code, size)
    c.save()
    pages = -(-len(codes) // PER_PAGE)
    print(f"{out}  {len(codes)} labels on {pages} Zebra labels of 98 x 150 mm, "
          f"{codes[0]}..{codes[-1]}, font {size:.1f} pt")
    return out


def demo() -> None:
    """One runnable check: the codes are the shelf codes, every QR is a real QR, and two
    labels fit the roll with room to spare."""
    a = codes_for(["A"])
    assert len(a) == 40 and a[:3] == ["A01", "A02", "A03"]
    assert a[8] == "A11" and a[-1] == "A48", "level 1 starts at A11, bottom ends at A48"
    for code in a:
        q = make_qr(code)
        assert not q.is_micro and q.version == 1, (code, q.designator)
    assert abs(PAD_TOP + CAP_H + GAP + QR_SIDE + 6 * mm - LABEL_H) < 0.01, "label budget"
    from reportlab.pdfbase.pdfmetrics import stringWidth
    assert X0 == 0 and Y0 + PER_PAGE * LABEL_H == PAGE_H, "flush left and top"
    size = CAP_H / CAP_RATIO
    text_margin = (LABEL_W - max(stringWidth(x, FONT, size) for x in a)) / 2
    qr_margin = (LABEL_W - QR_SIDE) / 2
    assert text_margin >= 8 * mm and qr_margin >= 8 * mm, "content must survive a left offset"
    print(f"bin codes ok, 40 standard QR codes, 2 labels flush top-left on each roll "
          f"label, code starts {text_margin / mm:.1f} mm from the edge")


if __name__ == "__main__":
    if "--check" in sys.argv:
        demo()
    else:
        main([u.upper() for u in sys.argv[1:]] or ["A"])
