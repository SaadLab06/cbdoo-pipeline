"""The Export 2 process as understood from the team's video of 2026-09-30, for Lukas to confirm.

    python scripts/export2_examples.py      (the pictures, from the live sheet)
    python scripts/export2_process_doc.py   -> docs/Export2_process_a_confirmer.docx

French, short, tables and pictures (client doc format).
"""
from pathlib import Path

import fitz   # PyMuPDF: page 1 of the planning PDF becomes the doc's picture
from docx import Document
from docx.shared import Mm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
BLACK, GREY = RGBColor(0x1A, 0x1D, 0x29), RGBColor(0x6B, 0x72, 0x80)

d = Document()
s = d.sections[0]
s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Mm(16)


def line(t="", size=10.5, bold=False, after=6, colour=BLACK):
    p = d.add_paragraph()
    r = p.add_run(t)
    r.bold, r.font.size, r.font.name, r.font.color.rgb = bold, Pt(size), "Calibri", colour
    p.paragraph_format.space_after = Pt(after)
    return p


def head(t):
    line(t, 14, True, 6).paragraph_format.space_before = Pt(12)


def puce(t):
    p = d.add_paragraph(style="List Bullet")
    r = p.add_run(t)
    r.font.size, r.font.name = Pt(10.5), "Calibri"
    p.paragraph_format.space_after = Pt(2)


def table(rows, widths):
    t = d.add_table(rows=0, cols=len(rows[0]))
    t.style = "Table Grid"
    for i, row in enumerate(rows):
        cells = t.add_row().cells
        for c, txt in enumerate(row):
            cells[c].width = Mm(widths[c])
            r = cells[c].paragraphs[0].add_run(txt)
            r.font.size, r.font.name, r.bold = Pt(9.5), "Calibri", i == 0
    d.add_paragraph().paragraph_format.space_after = Pt(2)


def image(path, width_mm, legende):
    if (ROOT / path).exists():
        d.add_picture(str(ROOT / path), width=Mm(width_mm))
        line(legende, 9, colour=GREY, after=8)


line("Export 2 : le process tel que je l'ai compris", 18, True, 2)
line("D'après la vidéo du 30/09 et le bouton « Étiquettes du jour ». Si quelque chose est faux, "
     "dites-le moi.", 10, colour=GREY, after=10)

head("1. Aujourd'hui, à la main (la vidéo)")
table([["#", "Étape", "Outil"],
       ["1", "Cocher les commandes « En cours », exporter en XLSX", "WooCommerce"],
       ["2", "Coller l'export dans le sheet, mettre le 1er bac : le sheet donne un bac à chaque "
             "commande et calcule la liste des sachets", "Sheet « Préparation Commande »"],
       ["3", "Lire les messages de Jay (SAV) et corriger à la main", "Signal"],
       ["4", "Recopier la liste dans EXPORT ETIQUETTE.xlsx, ajouter box et cadeaux", "Excel"],
       ["5", "Imprimer les étiquettes doypack", "ZDesigner, Zebra"],
       ["6", "Imprimer le listing : une feuille A4 par poste (A, B, C…)",
        "Onglet « Report - Résumé V3 », Ctrl+P, Imprimante Logistique"],
       ["7", "Étiquettes transporteur : Chronopost, puis Colissimo, puis GLS",
        "WordPress, ZDesigner EXPÉDITION"]], [8, 110, 60])

head("2. Avec Export 2")
table([["#", "Étape", "Qui"],
       ["1", "Export WooCommerce", "À la main, comme aujourd'hui"],
       ["2", "Coller l'export et le 1er bac", "Le bouton « Étiquettes du jour »"],
       ["3", "Notes de Jay", "Le bouton lit la note client de chaque commande : note écrite avant "
             "l'export = étiquettes corrigées (sachet ajouté ou retiré) ; note écrite après l'export "
             "= bandeau rouge sur la tablette au scan du bac"],
       ["4", "EXPORT ETIQUETTE.xlsx (box, cadeaux, notes de Jay, tri)", "Le bouton"],
       ["5", "Étiquettes doypack", "Bouton « Imprimer » : direct sur la Zebra, sans ZDesigner"],
       ["6", "Listing A4 par poste", "Bouton « Planning des commandes » : direct sur l'Imprimante "
             "Logistique, une page par poste"],
       ["7", "Étiquettes transporteur", "À la main pour l'instant : Export 3"]], [8, 70, 100])

head("3. Ce que le bouton touche dans le sheet")
puce("Il écrit seulement deux choses : l'export dans « Commande du jour - export commande - » et le "
     "1er bac dans « Paramètre - 1er bac à définir » (B3).")
puce("Le sheet calcule tout le reste lui-même, avec ses formules, exactement comme quand vous collez à "
     "la main : bacs, liste des sachets, cadeaux KDO, résumé V3.")
puce("Il relit ensuite, sans rien écrire : Report - Liste etiquettes, KDO, ContenuBox, DB - Order / "
     "emplacement, liste des bacs, et la base produit quand Jay ajoute un sachet.")
puce("Il écrit EXPORT ETIQUETTE.xlsx dans « Étiquettes du jour » sur le bureau (une copie datée dans "
     "historique) et une ligne dans journal.csv.")

head("4. Les étiquettes doypack qui sortent")
puce("Ordre : Résines, CBD, Hydro, AAAA+, Small bud (TRIM, CBN, CBG ensuite), puis par variété, "
     "puis par grammage (1g, 4g, 10g).")
puce("Ligne du milieu : « AAAA+ », « Hydroponique » pour l'hydro, « CBD » pour fleur, résine et "
     "small bud ; TRIM, CBN-CBD et CBG comme avant.")
puce("Sachet cadeau : « CADEAU A24 » à gauche du bac.")
puce("Quantité 2 sur une ligne = 2 étiquettes.")
puce("Une ligne sans batch ou sans catégorie bloque tout : rien ne part à moitié.")
image("png/Export2_etiquettes_page1.png", 178,
      "Exemple réel : les 9 premières étiquettes de l'export présent dans le sheet aujourd'hui (taille "
      "réelle 74 x 58 mm ; en gris ce qui est déjà imprimé sur le sachet).")

head("5. Le planning des commandes (listing par poste)")
plan = ROOT / "pdf/Export2_planning_exemple.pdf"
if plan.exists():   # 110 dpi: the size the page was laid out with on 2026-09-30
    fitz.open(plan)[0].get_pixmap(dpi=110).save(ROOT / "png/Export2_planning_page1.png")
image("png/Export2_planning_page1.png", 178,
      "Exemple réel : la première page, telle qu'elle sort sur l'Imprimante Logistique (A4 paysage).")

head("6. Deux choses à faire de votre côté")
table([["#", "À faire", "Pourquoi"],
       ["1", "Imprimer les doypacks avec le bouton « Imprimer » de la page, plus avec ZDesigner",
        "L'ordre, le mot CADEAU et 2 étiquettes pour une quantité 2 ne viennent que du bouton"],
       ["2", "Corriger la note de la commande du bac A18 : un « ; » après « 2g Gorilla Glue », "
             "« cadeau manuel » après",
        "Aujourd'hui le sheet lit « Gorilla Glue cadeau manuel » comme produit, ne trouve pas "
        "le batch, et le bouton bloque l'impression"]], [8, 90, 80])

out = ROOT / "docs/Export2_process_a_confirmer.docx"
d.save(out)
print(out)
