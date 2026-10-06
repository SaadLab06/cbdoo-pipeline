"""What Export 2 prints, drawn from the live sheet (read only) with the station's own code, so
Saad can check it on his laptop and Lukas can confirm it (2026-09-30).

    python scripts/export2_examples.py

pdf/Export2_etiquettes_exemple.pdf  every doypack label of the sheet's current export, real
                                    size (74 x 58 mm), 9 per A4 page, in print order
pdf/Export2_planning_exemple.pdf    the planning des commandes, through the real print path
                                    (cbdoo.planning) into "Microsoft Print to PDF"
png/Export2_*.png                   a few of them, for the document to Lukas
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "label_button"), str(ROOT / "software")]

import button as lb                                  # noqa: E402
from cbdoo import planning, zpl                      # noqa: E402
from PIL import Image, ImageDraw, ImageFont, ImageOps  # noqa: E402

DPI = zpl.EQUIPE_DPI
MM = DPI / 25.4


def a_imprimer(labels):
    """The label rows as the Zebra gets them (api._etiquettes_du_fichier): one per bag."""
    out = []
    for row in labels:
        e = {"bac": row[0], "nom": row[7], "categorie": lb.type_label(row[4], row[6]), "batch": row[3],
             "poids": row[8], "ddm": row[9]}
        out += [e] * max(1, lb._qty(row[2] or 1))
    return out


def sachet(e):
    """The printed dots in black, and in grey what the sticker already carries (approximate)."""
    encre = zpl.image_sachet(e, DPI).convert("L")           # 0 = printed dot
    fond = Image.new("L", encre.size, 255)
    d = ImageDraw.Draw(fond)
    gris = 200
    d.text((round(8 * MM), round(9 * MM)), "CBDOO", fill=gris,
           font=ImageFont.truetype("arialbd.ttf", round(4.5 * MM)))
    d.text((round(27 * MM), round(36 * MM)), "THC < 0,2%", fill=gris,
           font=ImageFont.truetype("arial.ttf", round(2.6 * MM)))
    for x0, x1 in ((6, 27), (53, 67)):                       # the BATCH box and the "g" box
        d.rectangle([round(x0 * MM), round(44.5 * MM), round(x1 * MM), round(50.5 * MM)], outline=gris, width=2)
    d.text((round(64 * MM), round(46 * MM)), "g", fill=gris,
           font=ImageFont.truetype("arial.ttf", round(3 * MM)))
    img = Image.composite(Image.new("L", encre.size, 0), fond, ImageOps.invert(encre))
    ImageDraw.Draw(img).rectangle([0, 0, img.width - 1, img.height - 1], outline=120, width=2)
    return img


def planches(etiquettes, titre):
    """A4 landscape pages, 3 x 3 labels at real size, each with its number and bin."""
    W, H = round(297 * MM), round(210 * MM)
    cap = ImageFont.truetype("arial.ttf", round(3 * MM))
    pages = []
    for p in range(0, len(etiquettes), 9):
        page = Image.new("L", (W, H), 255)
        d = ImageDraw.Draw(page)
        d.text((round(12 * MM), round(6 * MM)),
               f"{titre}   page {p // 9 + 1}/{(len(etiquettes) + 8) // 9}   (gris = déjà imprimé sur le sachet, "
               "position approximative)", fill=0, font=cap)
        for k, e in enumerate(etiquettes[p:p + 9]):
            x = round((12 + (k % 3) * 94) * MM)
            y = round((16 + (k // 3) * 64) * MM)
            page.paste(sachet(e), (x, y))
            bac = str(e["bac"]).replace(lb.GIFT, " (cadeau)")
            d.text((x, y + round(58.8 * MM)), f"n° {p + k + 1}  ·  bac {bac}", fill=0, font=cap)
        pages.append(page.convert("RGB"))
    return pages


def main():
    cfg = json.loads((ROOT / "label_button/private/config_live.json").read_text(encoding="utf-8"))
    key = ROOT / "label_button/private" / Path(cfg.get("credentials", "service_account.json")).name
    sheet = lb.GoogleSheet(cfg["spreadsheet_id"], key)          # read only: from_sheet never writes
    r = lb.from_sheet(sheet, cfg.get("box_suffixes"))
    etiquettes = a_imprimer(r["labels"])
    (ROOT / "pdf").mkdir(exist_ok=True)
    (ROOT / "png").mkdir(exist_ok=True)
    pages = planches(etiquettes, f"Étiquettes doypack, export du jour : {len(r['orders'])} commandes, "
                                 f"{len(etiquettes)} étiquettes")
    pdf = ROOT / "pdf/Export2_etiquettes_exemple.pdf"
    pages[0].save(pdf, save_all=True, append_images=pages[1:], resolution=DPI)
    pages[0].save(ROOT / "png/Export2_etiquettes_page1.png")
    for nom, test in (("normal", lambda e: lb.GIFT not in str(e["bac"]) and "." not in str(e["bac"])),
                      ("cadeau", lambda e: lb.GIFT in str(e["bac"]))):
        e = next((e for e in etiquettes if test(e)), None)
        if e:
            sachet(e).save(ROOT / f"png/Export2_etiquette_{nom}.png")

    v3 = sheet.get(lb.resolve_tab(sheet.titles, lb.LISTING_TAB), "A1:M")
    header = lb.pad(v3[0] if v3 else [], lb.LISTING_WIDTH)[:lb.LISTING_WIDTH]
    postes = lb.picking_list(v3)
    plan = ROOT / "pdf/Export2_planning_exemple.pdf"
    plan.unlink(missing_ok=True)
    n = planning.imprimer("Microsoft Print to PDF", header, postes, "exemple", fichier=str(plan))
    print(f"{len(r['orders'])} commandes, {len(etiquettes)} étiquettes ({len(r['labels'])} lignes), "
          f"à compléter : {lb.completer(r['labels'])[0]}")
    print(f"avertissements : {r['warnings']}")
    print(f"{pdf}\n{plan} ({n} page(s), postes {', '.join(postes)})")


if __name__ == "__main__":
    main()
