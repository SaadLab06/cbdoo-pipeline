"""Lukas's guide to the label button in the station ("Étiquettes du jour"), 2026-09-25.

Follows his own doc (html/table-export-etiquettes-lumecav-v1.html): export by hand, the
button does the rest. Screen texts are quoted in French, as the team sees them.

Writes ../docs/CBDOO_Label_Button_Guide.docx
Run:  python scripts/label_button_guide_docx.py
"""
import os

from docx import Document
from docx.shared import Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "CBDOO_Label_Button_Guide.docx")

BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x55, 0x55, 0x55)

d = Document()
for s in d.sections:
    s.left_margin = s.right_margin = Pt(54)


def line(t="", size=10.5, bold=False, after=6, colour=BLACK):
    p = d.add_paragraph()
    r = p.add_run(t)
    r.bold, r.font.size, r.font.name, r.font.color.rgb = bold, Pt(size), "Calibri", colour
    p.paragraph_format.space_after = Pt(after)
    return p


def head(t):
    line(t, 14, True, 8).paragraph_format.space_before = Pt(14)


def step(t, style="List Number"):
    p = d.add_paragraph(style=style)
    r = p.add_run(t)
    r.font.size, r.font.name = Pt(10.5), "Calibri"
    p.paragraph_format.space_after = Pt(3)


def table(rows, widths):
    t = d.add_table(rows=0, cols=len(rows[0]))
    t.style = "Table Grid"
    for i, row in enumerate(rows):
        cells = t.add_row().cells
        for c, text in enumerate(row):
            cells[c].width = Pt(widths[c])
            r = cells[c].paragraphs[0].add_run(text)
            r.font.size, r.font.name, r.bold = Pt(9.5), "Calibri", i == 0
    line("", after=4)


line("Étiquettes du jour", 22, True, 2)
line("The label button: what changed and how to use it", 13, False, 14, GREY)
line("This version follows your doc (Export et étiquettes CBDOO, 15/09): the team still "
     "exports from WooCommerce by hand, and one click does everything after that.")

head("1. What changes for the team")
table([
    ["Step", "Before", "Now"],
    ["Export from WooCommerce (XLSX)", "By hand", "By hand, same as today"],
    ["Paste the export into the sheet (Ctrl+Shift+V)", "By hand", "The button"],
    ["First bin in « Paramètre - 1er bac à définir »", "Typed by hand", "Proposed, Entrée to accept"],
    ["EXPORT ETIQUETTE: sort, boxes, gift notes, remove incomplete lines", "By hand", "The button"],
    ["Print with ZDesigner", "By hand", "By hand, same file as today"],
    ["Bins on the expedition table", "Read from the sheet", "Same, within 30 seconds"],
], [190, 110, 150])

head("2. Install")
step("On the bench laptop, run CBDOO-Station-Setup.exe. It installs over the old version: "
     "no uninstall, nothing is lost. Click Yes if Windows asks.")
step("The desktop icon « Étiquettes du jour » stays where it is.")

head("3. Every morning")
step("On the laptop: WooCommerce > Commandes > tick the « En cours » orders whose "
     "« État d'export » is « - » > Actions groupées > Exporter en XLSX > Appliquer. "
     "The file lands in Téléchargements. Leave it there, the name does not matter.")
step("Double-click « Étiquettes du jour » on the desktop.")
step("The window shows « Dernier export trouvé : 25/09 09:12, 40 commandes » and the "
     "first bin, already filled in (the bin after the last one the button used). "
     "Right bin: press Entrée. Wrong bin: type the right one, then Entrée. If the number "
     "of active bins changes, fix « Technical - BACS OK » first, like today.")
step("Wait: « Envoi dans la feuille, puis calcul… » (usually 15 seconds, up to 2 "
     "minutes). The sheet calculates the bins, batches and gifts exactly as today.")
step("Green: « 127 étiquettes pour 34 commandes. » The folder « Étiquettes du jour » "
     "opens on the desktop with EXPORT ETIQUETTE.xlsx. Print it with ZDesigner like "
     "your own file: same name, same tab, same columns.")

head("4. When it says no")
line("One problem and nothing is produced: no half list, nothing marked as done. Fix what "
     "the red message names, then click again with the same export. No new export needed.")
table([
    ["Message", "What to do"],
    ["« Commande … : batch, catégorie, poids manquant »",
     "Add the missing batch or weight in SUIVI STOCK (it feeds « Base de donnée produit »), "
     "then click again."],
    ["« le bac … n'est pas coché dans Technical - BACS OK »",
     "Pick an active bin, or tick that one in the sheet."],
    ["« 40 commandes mais seulement 20 bacs actifs à partir de … »",
     "Not enough bins after that one: start from an earlier bin."],
    ["« Les … commandes de … ont déjà leurs étiquettes »",
     "That export was already done. Make a new export in WooCommerce first."],
    ["« Aucun export trouvé »",
     "No export in this laptop's Téléchargements. Export first (step 1), then reopen the window."],
    ["« … est ouvert (Excel ou ZDesigner) »",
     "Close EXPORT ETIQUETTE.xlsx, then click again."],
    ["« Google refuse l'accès »",
     "The button cannot write in the sheet yet. Tell Saad."],
], [200, 250])

head("5. Good to know")
step("The button writes in two places only: the tab « Commande du jour - export commande - » "
     "and cell B3 of « Paramètre - 1er bac à définir ». It never touches a formula. The "
     "sheet stays the brain.", "List Bullet")
step("After the first week (section 6), no more pasting by hand: the button does it.",
     "List Bullet")
step("To reprint an earlier batch: every run is also kept in « Étiquettes du jour\\historique » "
     "with its date and time. Open that file in ZDesigner.", "List Bullet")
step("The button reads the Téléchargements folder of the laptop. If the export is made on "
     "another PC, copy the file into the laptop's Téléchargements first.", "List Bullet")

head("6. First week: check before we trust it")
line("As your doc says: for one week the team keeps printing its own EXPORT ETIQUETTE made "
     "by hand. After printing, click the button with the same first bin, and send Saad both "
     "files. Saad compares them every day. When they match all week, the button's file "
     "replaces the hand-made one.")

head("7. Next step: the export")
line("The WooCommerce export stays by hand for now. Making it automatic needs a small snippet "
     "added to WordPress, so the button can tick « État d'export » itself (the team relies "
     "on that column). We add it once this version has run cleanly, one change at a time.")

d.save(OUT)
print(os.path.abspath(OUT))
