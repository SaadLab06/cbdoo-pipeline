"""The 4 test doypack labels (zpl.TEST_DOYPACKS) as a PDF for the Zebra: one 98 x 150 mm page
per roll sticker, two 98 x 75 labels on it (top half, bottom half). Only what the Zebra adds is
drawn (bin, name, category, batch, weight, QR): the logo, "THC < 0,2%" and the two boxes are
already printed on the stock. Positions come from zpl.CHAMPS, the same mm table as the raw ZPL.

Print through the Zebra's Windows driver, label size 9.8 x 15 cm, "actual size" (not fit),
like the bin labels. A PDF comes out the same physical size at 203 or 300 dpi.

    python scripts/doypack_labels_pdf.py      -> pdf/CBDOO_Doypack_QR_Test.pdf
"""
import sys
from pathlib import Path

from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "software"))
sys.path.insert(0, str(ROOT / "scripts"))
from bin_labels_pdf import draw_qr, make_qr  # noqa: E402
from cbdoo import zpl  # noqa: E402

PAGE_W, PAGE_H = zpl.EQUIPE_STOCK[0] * mm, zpl.EQUIPE_STOCK[1] * mm
LAB_H = zpl.DOYPACK[1] * mm
FONT, CAP_RATIO = "Helvetica-Bold", 0.718     # Helvetica cap height per point of size


def texte(c, top, nom, v, align, lignes=1):
    """Text in its CHAMPS box: caps as tall as the box line allows, shrunk to fit its width."""
    x, y, w, h = (v_ * mm for v_ in zpl.CHAMPS[nom])
    v = str(v or "")
    ligne_h = h / lignes
    size = ligne_h * 0.8 / CAP_RATIO
    while True:
        parts = simpleSplit(v, FONT, size, w)
        if len(parts) <= lignes and all(c.stringWidth(p, FONT, size) <= w for p in parts):
            break
        size *= 0.95
    c.setFont(FONT, size)
    for i, p in enumerate(parts):
        base = top - y - i * ligne_h - ligne_h * 0.9
        {"L": lambda: c.drawString(x, base, p),
         "C": lambda: c.drawCentredString(x + w / 2, base, p),
         "R": lambda: c.drawRightString(x + w, base, p)}[align]()


def etiquette(c, top, e):
    texte(c, top, "bac", e["bac"], "R")
    texte(c, top, "nom", e["nom"], "C", 2)
    texte(c, top, "categorie", e["categorie"], "C")
    texte(c, top, "batch", e["batch"], "L")
    texte(c, top, "poids", e["poids"], "R")
    x, y, w, h = (v * mm for v in zpl.CHAMPS["qr"])
    assert make_qr(e["qr"]).version == 1
    draw_qr(c, x, top - y - h, w, e["qr"])
    texte(c, top, "qr_texte", e["qr"], "L")


def main() -> Path:
    out = ROOT / "pdf" / "CBDOO_Doypack_QR_Test.pdf"
    c = canvas.Canvas(str(out), pagesize=(PAGE_W, PAGE_H))
    c.setTitle("CBDOO doypack QR test labels")
    lab = zpl.TEST_DOYPACKS
    for i in range(0, len(lab), 2):
        for j, e in enumerate(lab[i:i + 2]):
            etiquette(c, PAGE_H - j * LAB_H, e)
        c.showPage()
    c.save()
    print(f"{out}  ({len(lab)} labels, {(len(lab) + 1) // 2} pages of 98 x 150 mm, "
          f"QR {zpl.CHAMPS['qr'][2]:g} mm)")
    return out


if __name__ == "__main__":
    main()
