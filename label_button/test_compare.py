"""The team file vs button file compare, offline.

    python -m pytest label_button -q
"""
from openpyxl import Workbook

import compare

HEADER = ["Emplacement", "Produit report", "Quantité", "Batch", "Catégorie de produit", "VT",
          "Catégorie de produit", "Nom produit", "Poids", "DDM"]
LABELS = [
    ["A11", "SMALL BUD SHIVA HAZE - 20 grammes", 1, 4430, "Fleur", 1, "CBD Small",
     "SMALL BUD SHIVA HAZE", 20, None],
    ["A12🎁", "OLIVETTE AMNESIA - 6 grammes", 1, 2113, "Résine", 1, "CBD", "OLIVETTE AMNESIA", 6, None],
    ["A12", "GRINDER CBDOO 420", 1, None, "#N/A", 2, "#N/A", "GRINDER CBDOO 420", None, None],
]


def xlsx(path, rows, title="EXPORT ETIQUETTE"):
    wb = Workbook()
    ws = wb.active
    ws.title = title
    for r in rows:
        ws.append(r)
    wb.save(path)
    return compare.read_table(path)


def test_same_labels_same_order_then_swapped(tmp_path):
    button = xlsx(tmp_path / "b.xlsx", [HEADER] + LABELS)
    assert compare.compare(button, button)[1]
    swapped = xlsx(tmp_path / "s.xlsx", [HEADER, LABELS[1], LABELS[0], LABELS[2]])
    lines, same = compare.compare(swapped, button)
    assert not same and "Same labels, different order. First at label 1:" in lines


def test_team_layout_and_hand_fixes_are_reported(tmp_path):
    # The team's own file: a title row, other tab name, no VT or DDM, "Produit" for
    # "Produit report", the grinder filled by hand, one label the button does not make.
    keep = [0, 1, 2, 3, 4, 6, 7, 8]
    team = [[r[i] for i in keep] for r in LABELS]
    team[2][3], team[2][7] = "ACC", 50
    team.append(["A11", "BRIQUET", 1, "", "", "", "BRIQUET", ""])
    team_header = [HEADER[i] for i in keep]
    team_header[1] = "Produit"
    lines, same = compare.compare(
        xlsx(tmp_path / "t.xlsx", [["EXPORT ÉTIQUETTE 15/09"], team_header] + team, "Feuil1"),
        xlsx(tmp_path / "b.xlsx", [HEADER] + LABELS))
    text = "\n".join(lines)
    assert not same
    assert "tab « Feuil1 », 4 labels" in text
    assert "B Produit -> Produit report" in text
    assert "F Catégorie de produit -> Catégorie de produit" in text  # the 2nd one, column G
    assert "button columns not in the team file: VT, DDM" in text
    assert 'A12 GRINDER CBDOO 420: Batch button "" team "ACC"; Poids button "" team "50"' in text
    assert "only team:   A11 | BRIQUET" in text
    assert "1 changed, 1 only in team, 0 only in button" in text
