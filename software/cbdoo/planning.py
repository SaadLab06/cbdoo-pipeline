"""Le planning des commandes, printed straight to "Imprimante Logistique" (Lukas, Export 2,
2026-09-30): the picking list per poste (PROCESS CBDOO section 10, étape 1), one click, no
print window, nobody choosing the printer.

/listing still shows it on screen. Printing draws the same table through the printer's own
Windows driver (GDI via pywin32, already in the build for the Zebra): A4 landscape, a new page
per poste, "Export <n> - Poste X" on top, the header row repeated on every page. A cell too
long for its column wraps onto more lines rather than being cut: a picking list with half a
product name is worse than a taller row.
"""
from __future__ import annotations

from . import zpl

LOGISTIQUE = "logistique"   # the queue "Imprimante Logistique" on the production PC
TAILLES = (9, 8, 7, 6)      # points, largest first: the first whose columns fit without wrapping


def imprimante_logistique(voulue: str = "") -> str | None:
    """The config's printer name, else the Windows queue with "Logistique" in its name."""
    if voulue:
        return voulue
    return next((n for n in zpl.windows_printers() if LOGISTIQUE in zpl._plat(n)), None)


def largeurs_naturelles(header, postes, mesure, pad: int) -> list[int]:
    """Each column's width with nothing wrapped: its widest header or cell, plus padding."""
    cellules = [header] + [r for rows in postes.values() for r in rows]
    return [max(mesure(_txt(r[i])) for r in cellules) + 2 * pad for i in range(len(header))]


def _txt(c) -> str:
    return "" if c is None else str(c)


def _colonnes(naturelles: list[int], largeur: int) -> list[int]:
    """Fill the page width. When the table is too wide, the columns that fit their share keep
    their width and the wide ones split what is left, in proportion: "Qté" stays readable."""
    total = sum(naturelles) or 1
    if total <= largeur:
        return [n * largeur // total for n in naturelles]
    part = largeur // len(naturelles)
    etroites = sum(n for n in naturelles if n <= part)
    larges = sum(n for n in naturelles if n > part) or 1
    reste = largeur - etroites
    return [n if n <= part else n * reste // larges for n in naturelles]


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


def mise_en_page(header, postes, export: str, mesure, largeur: int, hauteur: int,
                 ligne: int) -> list[list[tuple]]:
    """Pages of drawing orders, in device units from the top-left of the printable box:
    ("titre", x, y, text), ("texte", x, y, text), ("trait", x1, y1, x2, y2).
    mesure(text) is the text's width in the chosen font; ligne is one text line's height."""
    pad = max(1, ligne // 5)
    cols = _colonnes(largeurs_naturelles(header, postes, mesure, pad), largeur)
    xs = [sum(cols[:i]) for i in range(len(cols) + 1)]

    def rangee(cells, y, ops):
        wrapped = [_lignes(_txt(c), w - 2 * pad, mesure) for c, w in zip(cells, cols)]
        h = max(len(w) for w in wrapped) * ligne
        for x, lines in zip(xs, wrapped):
            ops += [("texte", x + pad, y + k * ligne, s) for k, s in enumerate(lines) if s]
        return h

    pages = []
    for poste, rows in postes.items():
        commandes = len({r[5] for r in rows})
        titre = f"Export {export} - Poste {poste}      {commandes} commande(s)"
        i = 0
        while True:   # each page takes at least one row, so this ends
            ops = [("titre", 0, 0, titre)]
            haut = y = 2 * ligne
            bords = [y]
            y += rangee(header, y, ops)
            bords.append(y)
            premiere = i
            while i < len(rows):
                essai = []
                h = rangee(rows[i], y, essai)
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
    return pages or [[("titre", 0, 0, "Aucune commande dans le listing.")]]


def imprimer(nom: str, header, postes, export: str, fichier: str | None = None) -> int:  # pragma: no cover
    """One print job on the named Windows printer, A4 landscape. Returns the page count.
    fichier: where a file printer ("Microsoft Print to PDF") writes, instead of asking."""
    import win32con
    import win32gui
    import win32print
    import win32ui

    h = win32print.OpenPrinter(nom)
    try:
        dm = win32print.GetPrinter(h, 2)["pDevMode"]
    finally:
        win32print.ClosePrinter(h)
    dm.Orientation = win32con.DMORIENT_LANDSCAPE
    dm.PaperSize = win32con.DMPAPER_A4
    dm.Fields |= win32con.DM_ORIENTATION | win32con.DM_PAPERSIZE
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

        for pt in TAILLES:
            texte = police(pt)
            dc.SelectObject(texte)
            ligne = round(pt * dpi / 72 * 1.4)
            if sum(largeurs_naturelles(header, postes, mesure, max(1, ligne // 5))) <= largeur:
                break
        titre = police(pt + 4, gras=True)
        pages = mise_en_page(header, postes, export, mesure, largeur, hauteur, ligne)
        dc.SelectObject(win32ui.CreatePen(win32con.PS_SOLID, max(1, dpi // 150), 0))

        titre_doc = f"Planning des commandes - export {export}"
        dc.StartDoc(titre_doc, fichier) if fichier else dc.StartDoc(titre_doc)
        try:
            for ops in pages:
                dc.StartPage()
                for op in ops:
                    if op[0] == "trait":
                        dc.MoveTo((marge + op[1], marge + op[2]))
                        dc.LineTo((marge + op[3], marge + op[4]))
                    else:
                        dc.SelectObject(titre if op[0] == "titre" else texte)
                        dc.TextOut(marge + op[1], marge + op[2], op[3])
                dc.EndPage()
        except Exception:
            dc.AbortDoc()
            raise
        dc.EndDoc()
        return len(pages)
    finally:
        dc.DeleteDC()
