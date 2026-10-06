"""Le planning des commandes, printed straight to "Imprimante Logistique" (Lukas, Export 2,
2026-09-30): the picking list per poste (PROCESS CBDOO section 10, étape 1), one click, no
print window, nobody choosing the printer.

/listing still shows it on screen. Printing draws the same table through the printer's own
Windows driver (GDI via pywin32, already in the build for the Zebra): A4 landscape, a new page
per poste, "Export <n> - Poste X" on top, the header row repeated on every page. A cell too
long for its column wraps onto more lines rather than being cut: a picking list with half a
product name is worse than a taller row.

Looks like the team's own print of "Report - Résumé V31" (Saad, 2026-09-30: "big and clear"):
10 pt, grey header, white / light grey band per order, a quantity above 1 white on black, and
the pivot's unnamed column (the "A11-4" line reference) left out as they leave it out.
"""
from __future__ import annotations

from . import zpl

LOGISTIQUE = "logistique"   # the queue "Imprimante Logistique" on the production PC
TAILLE = 10                 # points (11 printed a bit bigger than the team's sheet); long cells wrap
GRIS_ENTETE, GRIS_BANDE, NOIR = 0xC8C8C8, 0xF3F3F3, 0x3C3C3C   # grey = same value in any byte order


def imprimante_logistique(voulue: str = "") -> str | None:
    """The config's printer name, else the Windows queue with "Logistique" in its name."""
    if voulue:
        return voulue
    return next((n for n in zpl.windows_printers() if LOGISTIQUE in zpl._plat(n)), None)


def largeurs_naturelles(header, postes, mesure, pad: int) -> list[int]:
    """Each column's width with no cell wrapped: its widest cell, or its header's longest word
    (headers wrap, "Titre de la méthode de livraison" does on the team's print), plus padding."""
    cellules = [r for rows in postes.values() for r in rows]
    return [max([mesure(m) for m in _txt(header[i]).split()] + [mesure(_txt(r[i])) for r in cellules]
                + [0]) + 2 * pad for i in range(len(header))]


def _txt(c) -> str:
    return "" if c is None else str(c)


def _colonnes(naturelles: list[int], largeur: int) -> list[int]:
    """Fill the page width. When the table is too wide, narrowest first, each column takes its
    width or an even share of what is left, whichever is smaller: "Qté" and "4 grammes" keep
    their width and only the long ones (product, note) wrap."""
    total = sum(naturelles) or 1
    if total <= largeur:
        return [n * largeur // total for n in naturelles]
    cols, reste = [0] * len(naturelles), largeur
    for k, i in enumerate(sorted(range(len(naturelles)), key=naturelles.__getitem__)):
        cols[i] = min(naturelles[i], reste // (len(naturelles) - k))
        reste -= cols[i]
    return cols


def _lignes(texte: str, largeur: int, mesure) -> list[str]:
    """The text wrapped to the column: by words, and a word wider than the column by letters."""
    if mesure(texte) <= largeur:
        return [texte]
    lignes, cour = [], ""
    for mot in texte.split():
        essai = f"{cour} {mot}".strip()
        if mesure(essai) <= largeur:
            cour = essai
            continue
        if cour:
            lignes.append(cour)
        cour = ""
        for c in mot:
            if cour and mesure(cour + c) > largeur:
                lignes.append(cour)
                cour = ""
            cour += c
    return lignes + [cour] if cour else lignes or [""]


def _plus_de_un(v) -> bool:
    try:
        return float(_txt(v).replace(",", ".")) > 1
    except ValueError:
        return False


def rang_du_jour(n: int) -> str:
    """« 1er export du jour », « 2e export du jour » (Lukas, 2026-10-04); "" when unknown."""
    return "" if n < 1 else ("1er" if n == 1 else f"{n}e") + " export du jour"


def mise_en_page(header, postes, export: str, mesure, largeur: int, hauteur: int,
                 ligne: int, rang: int = 0) -> list[list[tuple]]:
    """Pages of drawing orders, in device units from the top-left of the printable box:
    ("titre", x, y, text), ("texte", x, y, text, style), ("fond", x1, y1, x2, y2, colour),
    ("trait", x1, y1, x2, y2); style "" or "blanc" (white bold, on a black quantity cell).
    mesure(text) is the text's width in the chosen font; ligne is one text line's height."""
    vis = [i for i, h in enumerate(header) if _txt(h).strip()]
    qte = {j for j, i in enumerate(vis) if zpl._plat(_txt(header[i])).startswith("quantit")}
    entete = [header[i] for i in vis]
    bandes = {}   # (poste, row index) -> grey or not: the colour flips when the order changes
    for poste, rows in postes.items():
        gris, avant = False, None   # the first order grey, as on the team's print
        for n, r in enumerate(rows):
            gris = gris if r[5] == avant else not gris
            avant, bandes[poste, n] = r[5], gris
    postes_vis = {p: [[r[i] if i < len(r) else "" for i in vis] for r in rows] for p, rows in postes.items()}
    pad, padv = max(1, ligne // 5), ligne // 6
    cols = _colonnes(largeurs_naturelles(entete, postes_vis, mesure, pad), largeur)
    xs = [sum(cols[:i]) for i in range(len(cols) + 1)]

    def rangee(cells, y, ops, fond=None):
        wrapped = [_lignes(_txt(c), w - 2 * pad, mesure) for c, w in zip(cells, cols)]
        h = max(len(w) for w in wrapped) * ligne + 2 * padv
        if fond is not None:
            ops.append(("fond", 0, y, xs[-1], y + h, fond))
        for j, (x, lines) in enumerate(zip(xs, wrapped)):
            style = ""
            if fond is not None and j in qte and _plus_de_un(cells[j]):
                ops.append(("fond", x, y, xs[j + 1], y + h, NOIR))
                style = "blanc"
            ops += [("texte", x + pad, y + padv + k * ligne, s, style) for k, s in enumerate(lines) if s]
        return h

    pages = []
    for poste, rows in postes_vis.items():
        commandes = len({r[5] for r in postes[poste]})
        quel = f" - {rang_du_jour(rang)}" if rang else ""
        titre = f"Export {export}{quel} - Poste {poste}      {commandes} commande(s)"
        debut = len(pages)
        i = 0
        while True:   # each page takes at least one row, so this ends
            ops = [("titre", 0, 0, titre)]
            haut = y = 2 * ligne
            bords = [y]
            y += rangee(entete, y, ops, GRIS_ENTETE)
            bords.append(y)
            premiere = i
            while i < len(rows):
                essai = []
                h = rangee(rows[i], y, essai, GRIS_BANDE if bandes[poste, i] else 0xFFFFFF)
                if y + h > hauteur and i > premiere:   # a row alone on a page is printed anyway
                    break
                ops += essai
                y += h
                bords.append(y)
                i += 1
            ops += [("trait", 0, b, xs[-1], b) for b in bords]
            ops += [("trait", x, haut, x, y) for x in xs]
            pages.append(ops)
            if i >= len(rows):
                break
        # each poste's pages numbered on their own: its stack goes to its own station (Lukas, 2026-10-04)
        n = len(pages) - debut
        for k, ops in enumerate(pages[debut:], 1):
            ops[0] = ("titre", 0, 0, f"{titre}      Page {k}/{n}")
    return pages or [[("titre", 0, 0, "Aucune commande dans le listing.")]]


def imprimer(nom: str, header, postes, export: str, fichier: str | None = None,
             rang: int = 0) -> int:  # pragma: no cover
    """One print job on the named Windows printer, A4 landscape. Returns the page count.
    fichier: where a file printer ("Microsoft Print to PDF") writes, instead of asking."""
    import win32con
    import win32gui
    import win32print
    import win32ui

    h = win32print.OpenPrinter(nom)
    try:
        dm = win32print.GetPrinter(h, 2)["pDevMode"]
        dm.Orientation = win32con.DMORIENT_LANDSCAPE
        dm.PaperSize = win32con.DMPAPER_A4
        # one side only, whatever the printer's default (Lukas, 2026-10-05: recto verso is a mess to follow)
        dm.Duplex = win32con.DMDUP_SIMPLEX
        dm.Fields |= win32con.DM_ORIENTATION | win32con.DM_PAPERSIZE | win32con.DM_DUPLEX
        try:   # the driver keeps its own copy of these settings: merge ours into it
            win32print.DocumentProperties(0, h, nom, dm, dm, win32con.DM_IN_BUFFER | win32con.DM_OUT_BUFFER)
        except Exception:  # noqa: BLE001  a driver that refuses keeps the fields above, never a lost print
            pass
    finally:
        win32print.ClosePrinter(h)
    dc = win32ui.CreateDCFromHandle(win32gui.CreateDC("WINSPOOL", nom, dm))
    try:
        dpi = dc.GetDeviceCaps(win32con.LOGPIXELSY)
        marge = round(8 / 25.4 * dpi)
        largeur = dc.GetDeviceCaps(win32con.HORZRES) - 2 * marge
        hauteur = dc.GetDeviceCaps(win32con.VERTRES) - 2 * marge

        def police(pt, gras=False):
            return win32ui.CreateFont({"name": "Arial", "height": -round(pt * dpi / 72),
                                       "weight": 700 if gras else 400})

        def mesure(s):
            return dc.GetTextExtent(s)[0]

        texte, gras, titre = police(TAILLE), police(TAILLE, gras=True), police(TAILLE + 5, gras=True)
        dc.SelectObject(texte)
        ligne = round(TAILLE * dpi / 72 * 1.35)
        pages = mise_en_page(header, postes, export, mesure, largeur, hauteur, ligne, rang)
        dc.SelectObject(win32ui.CreatePen(win32con.PS_SOLID, max(1, dpi // 150), 0))
        dc.SetBkMode(win32con.TRANSPARENT)   # text over a grey band keeps the grey

        titre_doc = f"Planning des commandes - export {export}"
        dc.StartDoc(titre_doc, fichier) if fichier else dc.StartDoc(titre_doc)
        try:
            for ops in pages:
                dc.StartPage()
                for op in sorted(ops, key=lambda o: o[0] != "fond"):   # fills under text and lines
                    if op[0] == "fond":
                        dc.FillSolidRect((marge + op[1], marge + op[2], marge + op[3], marge + op[4]), op[5])
                    elif op[0] == "trait":
                        dc.MoveTo((marge + op[1], marge + op[2]))
                        dc.LineTo((marge + op[3], marge + op[4]))
                    else:
                        blanc = op[0] == "texte" and op[4] == "blanc"
                        dc.SelectObject(titre if op[0] == "titre" else gras if blanc else texte)
                        dc.SetTextColor(0xFFFFFF if blanc else 0)
                        dc.TextOut(marge + op[1], marge + op[2], op[3])
                dc.EndPage()
        except Exception:
            dc.AbortDoc()
            raise
        dc.EndDoc()
        return len(pages)
    finally:
        dc.DeleteDC()
