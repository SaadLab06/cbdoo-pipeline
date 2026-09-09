"""Render a TR-n "how it connects" block diagram on its own, as a PNG.

Usage: python scripts/render_tr2_diagram.py [1|2|3]   (default 2)

Same data as the TR-2 PDF (toproom_block_docs.TR2_BOX / TR2_ARR), so the PNG can never
drift from the document - it is the identical Drawing, just on a page of its own.

Writes ../png/TR2_How_It_Connects.png
Run:  python scripts/render_tr2_diagram.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import toproom_block_docs as T          # noqa: E402
from reportlab.graphics import renderPDF  # noqa: E402
from reportlab.pdfgen.canvas import Canvas  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
N = sys.argv[1] if len(sys.argv) > 1 else "2"
OUT = os.path.join(HERE, "..", "png", f"TR{N}_How_It_Connects.png")
DPI = 300
PAD = 12          # points of white margin around the drawing

# canvas sizes as passed to diagram() in toproom_block_docs.py
SIZES = {"1": (510, 302), "2": (530, 402), "3": (510, 262)}
W, H = SIZES[N]
BOX, ARR, LAB = (getattr(T, f"TR{N}_BOX"), getattr(T, f"TR{N}_ARR"), getattr(T, f"TR{N}_LAB"))


def main():
    d = T.diagram(BOX, ARR, W, H, LAB)

    tmp = os.path.join(HERE, "..", "png", f"_tr{N}_diagram_tmp.pdf")
    c = Canvas(tmp, pagesize=(W + 2 * PAD, H + 2 * PAD))
    renderPDF.draw(d, c, PAD, PAD)
    c.showPage()
    c.save()

    import fitz
    doc = fitz.open(tmp)
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(DPI / 72, DPI / 72), alpha=False)
    pix.save(OUT)
    doc.close()
    os.remove(tmp)
    print(f"wrote {os.path.abspath(OUT)}  {pix.width} x {pix.height} px @ {DPI} dpi")


if __name__ == "__main__":
    main()
