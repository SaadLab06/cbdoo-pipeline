"""The doypack label exactly as the Zebra gets it (zpl.image_sachet, the same picture the ^GF
carries), for ZebraDesigner's own sample and the 4 camera test labels, side by side at 203 dpi.

    python scripts/doypack_qr_preview.py      -> png/Doypack_Label_Preview.png
"""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "software"))
from cbdoo import zpl  # noqa: E402

SAMPLE = {"bac": "F68", "nom": "DRY SIFT", "categorie": "10-OH-HHC + Muscimol",
          "batch": "4121", "poids": "2", "ddm": "12/26"}   # ZebraDesigner's placeholder values

images = [zpl.image_sachet(e) for e in [SAMPLE, *zpl.TEST_DOYPACKS]]
w, h = images[0].size
sheet = Image.new("L", (len(images) * (w + 20), h + 20), 160)
for i, im in enumerate(images):
    sheet.paste(im.convert("L"), (10 + i * (w + 20), 10))
out = ROOT / "png" / "Doypack_Label_Preview.png"
sheet.save(out)
print(out)
