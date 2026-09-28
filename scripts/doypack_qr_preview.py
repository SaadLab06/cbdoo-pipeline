"""Preview of the 4 test doypack labels (zpl.TEST_DOYPACKS) on the pre-printed stock, drawn from
the SAME mm tables the Zebra job uses (zpl.PREIMPRIME grey, zpl.CHAMPS black), two per sticker.
Then decodes every QR in the picture with zxing-cpp, once sharp and once shrunk to what a 1080p
camera sees over a 60 cm wide bench (3.2 px/mm), so "does it read" is a number, not a look.

    python scripts/doypack_qr_preview.py      -> png/Doypack_QR_Test_Preview.png
"""
import sys
import time
from pathlib import Path

import segno
import zxingcpp
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "software"))
from cbdoo import zpl  # noqa: E402

PX = 12                                    # px per mm in the preview
W, H = zpl.DOYPACK
DPI = zpl.EQUIPE_STOCK[2]
GAP = 10                                   # mm between the two stickers
GRIS, NOIR = (175, 175, 175), (0, 0, 0)


def police(mm_haut):
    return ImageFont.truetype("arialbd.ttf", max(1, round(mm_haut * PX)))


def boite(dr, r, **kw):
    x, y, w, h = (v * PX for v in r)
    dr.rectangle([x, y, x + w, y + h], **kw)


def texte(dr, ox, oy, nom, v, align, lignes=1):
    x, y, w, h = zpl.CHAMPS[nom]
    f = police(h / lignes * 0.8)
    for i, ligne in enumerate(str(v).split("\n")[:lignes]):
        tw = dr.textlength(ligne, font=f)
        tx = {"L": x * PX, "C": x * PX + (w * PX - tw) / 2, "R": (x + w) * PX - tw}[align]
        dr.text((ox + tx, oy + (y + i * h / lignes) * PX), ligne, fill=NOIR, font=f)


def etiquette(img, dr, ox, oy, e):
    dr.rounded_rectangle([ox, oy, ox + W * PX, oy + H * PX], radius=3 * PX, outline=(120, 120, 120), width=2)
    for nom, r in zpl.PREIMPRIME.items():            # the pre-printed stock, grey
        boite(dr, (r[0] + ox / PX, r[1] + oy / PX, r[2], r[3]), outline=GRIS, width=2)
        dr.text((ox + (r[0] + 1) * PX, oy + (r[1] + 0.5) * PX), nom, fill=GRIS, font=police(2.5))
    texte(dr, ox, oy, "bac", e["bac"], "R")
    texte(dr, ox, oy, "nom", e["nom"], "C", 2)
    texte(dr, ox, oy, "categorie", e["categorie"], "C")
    texte(dr, ox, oy, "batch", e["batch"], "L")
    texte(dr, ox, oy, "poids", e["poids"], "R")
    x, y, w, _ = zpl.CHAMPS["qr"]
    d = DPI / 25.4
    module = int(w / 21 * d) / d                      # the Zebra's square, in mm (same rule as zpl)
    qr = segno.make(e["qr"], error="q", micro=False)
    assert qr.version == 1, qr.version
    cote = 21 * module
    qx, qy = ox + (x + w / 2 - cote / 2) * PX, oy + y * PX
    for r, rang in enumerate(qr.matrix):
        for c, v in enumerate(rang):
            if v:
                dr.rectangle([qx + c * module * PX, qy + r * module * PX,
                              qx + (c + 1) * module * PX - 1, qy + (r + 1) * module * PX - 1], fill=NOIR)
    texte(dr, ox, oy, "qr_texte", e["qr"], "L")
    return module


def decode(img, etiquette_):
    t = time.perf_counter()
    lus = sorted(b.text for b in zxingcpp.read_barcodes(img, formats=zxingcpp.BarcodeFormat.QRCode))
    ms = (time.perf_counter() - t) * 1000
    print(f"  {etiquette_:<34} {img.width}x{img.height}px  {len(lus)} QR in {ms:.0f} ms: {lus}")
    return lus


def main():
    lab = zpl.TEST_DOYPACKS
    img = Image.new("RGB", (round((2 * W + 3 * GAP) * PX), round((2 * H + 2 * GAP) * PX)), "white")
    dr = ImageDraw.Draw(img)
    for i, e in enumerate(lab):
        sticker, moitie = divmod(i, 2)
        ox = round((GAP + sticker * (W + GAP)) * PX)
        oy = round((GAP + moitie * H) * PX)
        module = etiquette(img, dr, ox, oy, e)
    out = ROOT / "png" / "Doypack_QR_Test_Preview.png"
    img.save(out)
    print(f"{out}\nQR: 21 squares of {module:.3f} mm = {21 * module:.1f} mm at {DPI} dpi")

    attendu = sorted(e["qr"] for e in lab)
    gris = img.convert("L")
    ok = decode(gris, "sharp preview") == attendu
    petit = gris.resize((round(gris.width * 3.2 / PX), round(gris.height * 3.2 / PX)), Image.LANCZOS)
    ok &= decode(petit, "as a 1080p camera over 60 cm sees it") == attendu
    print("ALL 4 READ" if ok else "MISSING CODES")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
