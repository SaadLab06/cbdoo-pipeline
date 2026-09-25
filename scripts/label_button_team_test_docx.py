"""The team's one-page sheet for the label button test week (2026-09-25), in French.

The team works as today, the button redoes the same export right after with the same first
bin, and both files go to Saad. Screen texts are quoted exactly as the window shows them.

Writes ../docs/CBDOO_Etiquettes_Test_Equipe.docx
Run:  python scripts/label_button_team_test_docx.py
"""
import os

from docx import Document
from docx.shared import Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "CBDOO_Etiquettes_Test_Equipe.docx")

BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x55, 0x55, 0x55)
RED = RGBColor(0xB9, 0x1C, 0x1C)

d = Document()
for s in d.sections:
    s.left_margin = s.right_margin = Pt(48)
    s.top_margin = s.bottom_margin = Pt(40)


def line(t="", size=11.5, bold=False, after=5, colour=BLACK):
    p = d.add_paragraph()
    r = p.add_run(t)
    r.bold, r.font.size, r.font.name, r.font.color.rgb = bold, Pt(size), "Calibri", colour
    p.paragraph_format.space_after = Pt(after)
    return p


def head(t):
    line(t, 14, True, 5).paragraph_format.space_before = Pt(10)


def step(n, t, warn=False):
    p = d.add_paragraph()
    r = p.add_run(f"{n}.  ")
    r.bold, r.font.size, r.font.name = True, Pt(12.5), "Calibri"
    r = p.add_run(t)
    r.font.size, r.font.name, r.bold = Pt(12), "Calibri", warn
    if warn:
        r.font.color.rgb = RED
    p.paragraph_format.space_after = Pt(5)


def bullet(t):
    p = d.add_paragraph(style="List Bullet")
    r = p.add_run(t)
    r.font.size, r.font.name = Pt(11.5), "Calibri"
    p.paragraph_format.space_after = Pt(2)


line("Étiquettes du jour : la semaine de test", 20, True, 2)
line("À garder à côté du portable. Une page.", 11, False, 8, GREY)
line("Cette semaine, vous travaillez comme d'habitude et vous imprimez vos étiquettes comme "
     "d'habitude. Juste après, le bouton refait le même travail, et Saad compare les deux "
     "fichiers. Rien ne change pour les colis.", 11.5, False, 6)

head("Chaque matin")
step(1, "Sur le portable : WooCommerce > Commandes > cocher les « En cours » dont « État "
        "d'export » est « - » > Actions groupées > Exporter en XLSX > Appliquer. Le fichier "
        "arrive dans Téléchargements : le laisser là.")
line("      Export fait sur un autre PC ? Copier le fichier dans Téléchargements du portable.",
     10.5, False, 5, GREY)
step(2, "Votre routine habituelle : coller l'export dans la feuille, mettre le premier bac, "
        "faire votre EXPORT ÉTIQUETTE, imprimer.")
step(3, "Noter le premier bac utilisé :  ____________")
step(4, "Double-cliquer sur l'icône « Étiquettes du jour » du bureau.")
step(5, "Vérifier la ligne « Dernier export trouvé » : l'heure et le nombre de commandes "
        "doivent être ceux de votre export.")
step(6, "Dans « Premier bac » : effacer, taper LE MÊME bac qu'à l'étape 3, puis Entrée. "
        "Ne pas garder le bac proposé.", warn=True)
step(7, "Attendre environ 15 secondes. Ne pas recliquer.")
step(8, "Vert : un dossier s'ouvre avec EXPORT ETIQUETTE.xlsx. Ne pas l'imprimer. Envoyer à "
        "Saad votre fichier et ce fichier.")
step(9, "Rouge : faire une capture d'écran et l'envoyer à Saad. Ne rien changer dans la feuille.")

head("Si le message rouge dit…")
rows = [
    ("Message", "Que faire"),
    ("« Aucun export trouvé »", "L'export n'est pas dans Téléchargements du portable : refaire "
                                "l'étape 1 sur le portable, puis rouvrir la fenêtre."),
    ("« Google refuse l'accès »", "Le bouton n'a pas encore l'accès : prévenir Saad."),
    ("« le bac … n'est pas coché »", "Faute de frappe : retaper le bac."),
    ("« … est ouvert (Excel ou ZDesigner) »", "Fermer ce fichier, puis recliquer."),
    ("« … n'a pas fini de calculer »", "Google est lent : recliquer."),
    ("« … ont déjà leurs étiquettes »", "Cet export est déjà fait : rien à faire."),
    ("« Le poste ne répond pas »", "Ouvrir « Poste d'expédition », puis réessayer."),
    ("Autre chose", "Capture d'écran à Saad."),
]
t = d.add_table(rows=0, cols=2)
t.style = "Table Grid"
for i, (a, b) in enumerate(rows):
    cells = t.add_row().cells
    for c, (text, w) in enumerate(((a, 190), (b, 310))):
        cells[c].width = Pt(w)
        r = cells[c].paragraphs[0].add_run(text)
        r.font.size, r.font.name, r.bold = Pt(10.5), "Calibri", i == 0

head("À ne pas faire cette semaine")
bullet("Ne pas garder le bac proposé : toujours taper le vôtre (étape 6).")
bullet("Ne pas imprimer le fichier du bouton : vos étiquettes restent les vôtres.")
bullet("Ne pas cliquer pendant que quelqu'un colle l'export dans la feuille.")
line("")
line("Sur la tablette, rien ne doit bouger : mêmes commandes, mêmes bacs. Si un bac change, "
     "ou si vous avez tapé un mauvais bac : prévenir Saad tout de suite, avant d'emballer.",
     11.5, True, 4, RED)

d.save(OUT)
print(os.path.abspath(OUT))
