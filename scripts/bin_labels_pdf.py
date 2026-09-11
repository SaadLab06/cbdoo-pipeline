"""Printable bin labels: the code big, the same code as a QR, nothing else.

Stuck once on each bin and never reprinted. Nothing that could be wrong by the next
morning goes on here: no order number, no product, no date. Which order is in A1 today
lives in the sheet and in the software, not on the plastic.

The QR payload is the bare bin code ("A1"), which is what `LineService.resolve_bin()`
expects and what `cbdoo.zpl.build_bin_label()` encodes. Same labels, two ways to make
them: this PDF for a normal printer, `python -m cbdoo.zpl bins A1 A2 ...` for the Zebra.

    python scripts/bin_labels_pdf.py            # 40 bins, A1..D10
    python scripts/bin_labels_pdf.py 110        # the full matrix

Writes ../pdf/CBDOO_Bin_Labels.pdf relative to this file.
"""
import sys
from pathlib import Path

import segno
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent.parent / "pdf" / "CBDOO_Bin_Labels.pdf"

LABEL_W, LABEL_H = 90 * mm, 50 * mm      # big enough to read across the room
COLS, ROWS = 2, 5                        # 10 per A4 page
MARGIN_X = (A4[0] - COLS * LABEL_W) / 2
MARGIN_Y = (A4[1] - ROWS * LABEL_H) / 2


def bin_id(row: int, col: int) -> str:
    """Same naming as cbdoo.domain.bin_id: A1..K10, row letter then column number."""
    return f"{chr(ord('A') + row)}{col + 1}"


def bin_codes(n: int) -> list[str]:
    return [bin_id(r, c) for r in range(11) for c in range(10)][:n]


def fit_size(c: canvas.Canvas, codes: list[str], width: float) -> int:
    """One font size for the whole sheet, sized to the longest code.

    Per-label sizing would print A1 huge and A10 small on the same page, which looks
    like a mistake even though both are legible.
    """
    longest = max(codes, key=len)
    size = 90
    while c.stringWidth(longest, "Helvetica-Bold", size) > width and size > 10:
        size -= 2
    return size


def draw_label(c: canvas.Canvas, x: float, y: float, code: str, size: int) -> None:
    # Cut guide, thin and grey: it has to be visible to scissors and invisible on the bin.
    c.setStrokeGray(0.75)
    c.setLineWidth(0.4)
    c.rect(x, y, LABEL_W, LABEL_H)

    qr_side = 34 * mm
    qr_x = x + LABEL_W - qr_side - 6 * mm
    qr_y = y + (LABEL_H - qr_side) / 2

    # error="Q" for the same reason the ZPL uses it: glare and scuffing on a crate that
    # gets handled 130 times a day, and the extra modules cost a few millimetres.
    qr = segno.make(code, error="Q")
    png = OUT.parent / f".qr_{code}.png"
    qr.save(png, scale=10, border=0)
    c.drawImage(str(png), qr_x, qr_y, qr_side, qr_side)
    png.unlink()

    # The code. This is what the eye lands on from across the room.
    c.setFillGray(0)
    c.setFont("Helvetica-Bold", size)
    c.drawString(x + 6 * mm, y + (LABEL_H - size * 0.72) / 2, code)


def main(n: int = 40) -> None:
    codes = bin_codes(n)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUT), pagesize=A4)
    size = fit_size(c, codes, LABEL_W - 34 * mm - 12 * mm)
    for i, code in enumerate(codes):
        slot = i % (COLS * ROWS)
        if i and slot == 0:
            c.showPage()
        col, row = slot % COLS, slot // COLS
        draw_label(c,
                   MARGIN_X + col * LABEL_W,
                   A4[1] - MARGIN_Y - (row + 1) * LABEL_H,
                   code, size)
    c.save()
    pages = -(-len(codes) // (COLS * ROWS))
    print(f"{OUT}  {len(codes)} labels, {pages} pages, {codes[0]}..{codes[-1]}")


def demo() -> None:
    """One runnable check: the codes are the ones the software will ask for."""
    assert bin_codes(40)[:3] == ["A1", "A2", "A3"]
    assert bin_codes(40)[-1] == "D10"
    assert len(bin_codes(110)) == 110 and bin_codes(110)[-1] == "K10"
    print("bin codes ok")


if __name__ == "__main__":
    if "--check" in sys.argv:
        demo()
    else:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 40)
