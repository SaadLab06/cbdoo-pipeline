"""Offline checks of the label button: no Google, no printer.

    python -m pytest label_button -q
"""
import json
import os
from datetime import datetime

import pytest
from openpyxl import Workbook, load_workbook

import button as lb

HEADER = ["Emplacement", "Produit report", "Quantité", "Batch", "Catégorie de produit", "VT",
          "Catégorie de produit", "Nom produit", "Poids", "DDM"]
# Product rows as they appear in the real sheet (no customer data).
REPORT = [
    HEADER,
    ["", "", "sum", "", "", "", "", "#VALUE!", "#N/A"],
    ["A12🎁", "OLIVETTE AMNESIA - 6 grammes", "1", "2113", "Résine", "1", "CBD", "OLIVETTE AMNESIA", "6"],
    ["A11", "SMALL BUD SHIVA HAZE - 20 grammes", "1", "4430", "Fleur", "1", "CBD Small",
     "SMALL BUD SHIVA HAZE", "20"],
    ["A13", "BOX PARTAGE", "2", "", "#N/A", "", "", "BOX PARTAGE", "10"],
]
BOXES = [
    ["", "Produit report", "Quantité", "Batch", "Catégorie de produit", "Catégorie de produit",
     "Nom produit", "Poids", "Nom variété"],
    ["BOX PARTAGE", "BOX PARTAGE", "", "", "#N/A", "", "BOX PARTAGE", "10"],
    ["", "2 gramme de SUPREME 50%", "", "2125", "Résine", "CBD", "SUPREME 50%", "2", "SUPREME 50%"],
    ["", "2 grammes de CHEESY ICEOLATOR", "", "2124", "Résine", "CBD", "CHEESY ICEOLATOR", "2",
     "CHEESY ICEOLATOR"],
    [],
    ["BOX SIGNATURE DÉCOUVERTE", "BOX SIGNATURE DÉCOUVERTE", "", "", "#N/A", "",
     "BOX SIGNATURE DÉCOUVERTE", "5"],
    ["", "1 gramme de PINEAPPLE", "", "2301", "Fleur", "CBD", "PINEAPPLE", "1", "PINEAPPLE"],
]
KDO = [["A11", "2g BIG BUDDHA CHEESE", "1", "4401", "Fleur", "1", "CBD", "BIG BUDDHA CHEESE", "2"]]
ACTIVE = [["A11"], ["A12"], ["A13"]]
ORDER_BINS = [["453615", "A11"], ["453614", "A12"], ["453613", "A13"]]


def test_boxes_go_last_with_their_bags_and_gifts_are_sorted_with_the_bags():
    header, labels, warnings = lb.build_labels(REPORT, KDO, lb.parse_boxes(BOXES))
    assert header[:10] == HEADER and warnings == []
    assert [(l[0], l[7], l[2], l[3]) for l in labels] == [
        ("A12🎁", "OLIVETTE AMNESIA", "1", "2113"),   # Résines first
        ("A11.nt", "BIG BUDDHA CHEESE", "1", "4401"),  # the gift bag: fleur CBD
        ("A11", "SMALL BUD SHIVA HAZE", "1", "4430"),  # Small bud after CBD
        ("A13.BP", "BOX PARTAGE", "2", ""),            # the box's own label, at the end
        ("A13.BP", "SUPREME 50%", "2", "2125"),        # its bags in ContenuBox order, box quantity
        ("A13.BP", "CHEESY ICEOLATOR", "2", "2124"),
    ]


def test_accessories_get_no_bag_label_but_a_cbd_product_missing_from_the_base_is_asked():
    """2026-10-05, bin B14: rolling papers and a grinder (no batch, category, weight, grammage)
    blocked the whole export. They are not doypacks: no label, a warning, still on the bench."""
    report = REPORT + [
        ["B14", "FEUILLES KING SIZE SLIM CBDOO", "1", "#N/A", "#N/A", "", "", "FEUILLES KING SIZE SLIM CBDOO", "#N/A"],
        ["B14", "GRINDER CBDOO 420", "1", "", "", "", "", "GRINDER CBDOO 420", ""],
    ]
    _, labels, warnings = lb.build_labels(report, KDO, lb.parse_boxes(BOXES))
    assert warnings == [] and sum(lb.accessoire(l) for l in labels) == 2   # kept for the bench's list
    # a CBD product missing from the stock base: its name still says the grams, so the page asks
    # for it, with the name and the grams of "Produit report" already in the boxes
    _, labels, _ = lb.build_labels(REPORT + [["B15", "NOUVELLE FLEUR - 10 grammes", "1", "#N/A", "#N/A",
                                              "", "", "#N/A", "#N/A"]], KDO, lb.parse_boxes(BOXES))
    reste, _ = lb.completer(labels)
    assert [(d["produit"], d["bacs"], d["champs"], d["proposes"]) for d in reste] == [
        ("NOUVELLE FLEUR - 10 grammes", ["B15"], ["batch", "catégorie", "nom produit", "poids"],
         {"batch": "", "catégorie": "", "nom produit": "NOUVELLE FLEUR", "poids": "10"})]
    assert not lb.accessoire(["B16", "2g Lifter USA", "1", "", "", "", "", "LIFTER USA", ""])   # a gift note


def test_bags_come_out_by_batch_from_the_lowest():
    """Lukas, 2026-10-05, on the printed roll: "trier dans l'ordre des batch, from lower to bigger,
    because strains are ranged with batch number". The same roll, re-sorted."""
    roll = [("B38", "SUPER ROYAL HAZE", "4458", "20"), ("B36", "SUPER ROYAL HAZE", "4458", "10"),
            ("B45", "SNOW WHITE", "4487", "20"), ("B47", "PINEAPPLE", "4389", "20"),
            ("B18", "PINEAPPLE", "4389", "4"), ("B45", "PEANUT BUTTER RUNTZ", "4460", "20"),
            ("B31", "MOBYDICK", "4441", "10")]
    report = [HEADER] + [[b, f"{n} - {g} grammes", "1", batch, "Fleur", "1", "CBD", n, g] for b, n, batch, g in roll]
    _, labels, problems = lb.build_labels(report, [], {})
    assert problems == []
    assert [(l[3], l[8]) for l in labels] == [("4389", "4"), ("4389", "20"), ("4441", "10"), ("4458", "10"),
                                             ("4458", "20"), ("4460", "20"), ("4487", "20")]


def test_the_teams_own_export_etiquette_is_rebuilt():
    # Rows copied from the team's EXPORT ÉTIQUETTE of 2026-09-14 (products and bins only): boxes
    # come last in ContenuBox order (not the report's), a box's own label keeps its catalogue
    # row, and "BOX DECOUVERTE WENEED 20G" is the catalogue's column B name for "BOX WENEED 20g".
    # The bags are in Lukas's order: category, then batch from the lowest (2026-10-05: the strains
    # are shelved by batch), then variety, then grams. The gift (no type 2) takes LIFTER USA's
    # hydro and sorts after its 1 g by grammage; SOLERO (4473) before LIFTER (4475) by batch.
    report = [
        HEADER,
        ["C38", "WeNeed | SOLERO CREAM - 4 grammes", "1", "4473", "Fleur", "2", "CBD hydro",
         "WeNeed | SOLERO CREAM", "4"],
        ["B37", "LIFTER USA - 1 gramme", "1", "4475", "Fleur", "2", "CBD hydro", "LIFTER USA", "1"],
        ["B28", "BOX DECOUVERTE WENEED 20G", "1", "", "", "", "", "BOX DECOUVERTE WENEED", "20"],
        ["A17", "BOX WENEED 5G", "1", "", "", "", "", "BOX WENEED", "5"],
    ]
    kdo = [["A25", "2g Lifter USA", "1", "4475", "Fleur", "", "", "LIFTER USA", "2"]]
    catalogue = [
        ["", "Produit report"],
        ["BOX WENEED 5g", "BOX WENEED 5G", "", "", "", "", "BOX WENEED", "5"],
        ["", "1 grammes de WENEED - TOAD VENOM", "", "4470", "WENEED - BANGKOK BLAZE", "AAAA+",
         "WENEED - TOAD VENOM", "1", "WENEED - TOAD VENOM"],
        [],
        ["BOX WENEED 20g", "BOX DECOUVERTE WENEED 20G", "", "", "", "", "BOX DECOUVERTE WENEED", "20"],
        ["", "4 grammes de WENEED - TOAD VENOM", "", "4470", "WENEED - BANGKOK BLAZE", "AAAA+",
         "WENEED - TOAD VENOM", "4", "WENEED - TOAD VENOM"],
    ]
    _, labels, problems = lb.build_labels(report, kdo, lb.parse_boxes(catalogue))
    assert problems == []
    assert labels == [
        ["C38", "WeNeed | SOLERO CREAM - 4 grammes", "1", "4473", "Fleur", "2", "CBD hydro",
         "WeNeed | SOLERO CREAM", "4", ""],
        ["B37", "LIFTER USA - 1 gramme", "1", "4475", "Fleur", "2", "CBD hydro", "LIFTER USA", "1", ""],
        ["A25.nt", "2g Lifter USA", "1", "4475", "Fleur", "", "", "LIFTER USA", "2", ""],
        ["A17.BWN", "BOX WENEED 5G", "1", "", "", "", "", "BOX WENEED", "5", ""],
        ["A17.BWN", "1 grammes de WENEED - TOAD VENOM", "1", "4470", "WENEED - BANGKOK BLAZE", "",
         "AAAA+", "WENEED - TOAD VENOM", "1", ""],
        ["B28.BWN", "BOX DECOUVERTE WENEED 20G", "1", "", "", "", "", "BOX DECOUVERTE WENEED", "20", ""],
        ["B28.BWN", "4 grammes de WENEED - TOAD VENOM", "1", "4470", "WENEED - BANGKOK BLAZE", "",
         "AAAA+", "WENEED - TOAD VENOM", "4", ""],
    ]


# The real report exactly as the sheet ordered it (downloaded 2026-09-14). Google sorts text
# without case, so "CBD Small" comes before "CBD hydro": a plain Python sort gets this wrong.
SHEET_ORDER = [
    HEADER,
    ["", "", "sum", "", "", "", "", "#VALUE!", "#N/A"],
    ["A12🎁", "OLIVETTE AMNESIA - 6 grammes", "1", "2113", "Résine", "1", "CBD", "OLIVETTE AMNESIA", "6"],
    ["A11", "SMALL BUD SHIVA HAZE - 20 grammes", "1", "4430", "Fleur", "1", "CBD Small",
     "SMALL BUD SHIVA HAZE", "20"],
    ["A12", "WeNeed | SOLERO CREAM - 20 grammes", "1", "4473", "Fleur", "2", "CBD hydro",
     "WeNeed | SOLERO CREAM", "20"],
    ["A11🎁", "BIG BUDDHA CHEESE - 2 grammes", "1", "4425", "Fleur", "2", "CBD", "BIG BUDDHA CHEESE", "2"],
    ["A11", "SEED WEED - 10 grammes", "1", "4429", "Fleur", "2", "CBD", "SEED WEED", "10"],
    ["A12", "WeNeed | TOAD VENOM - 10 grammes", "1", "4492", "AAAA+", "2", "CBD",
     "WeNeed | TOAD VENOM", "10"],
]


def test_resines_cbd_hydro_aaaa_small_bud_then_the_rest():
    # Lukas 2026-09-30 ("Export 2"): Résines, CBD, Hydro, Small bud, and "aaaa+ go after hydro".
    # TRIM (not placed by him yet) comes last, in its own block.
    gift = ["A12", "2g LEMON OG", "1", "4450", "Fleur", "1", "CBD hydro", "LEMON OG", "2"]
    trim = ["A13", "TRIM MIX - 10 grammes", "1", "4480", "Fleur", "2", "TRIM", "TRIM MIX", "10"]
    _, labels, problems = lb.build_labels(SHEET_ORDER + [trim], [gift], {})
    assert problems == []
    assert [l[7] for l in labels] == [
        "OLIVETTE AMNESIA", "BIG BUDDHA CHEESE", "SEED WEED", "LEMON OG", "WeNeed | SOLERO CREAM",
        "WeNeed | TOAD VENOM", "SMALL BUD SHIVA HAZE", "TRIM MIX"]


def test_the_label_middle_line_is_lukas_wording():
    # Lukas 2026-09-30, on the two "Catégorie de produit" pairs of the team's real files
    assert {pair: lb.type_label(*pair) for pair in [
        ("AAAA+", "CBD"), ("WENEED - TARMAC", "AAAA+"), ("Fleur", "CBD hydro"), ("Fleur", "CBD"),
        ("Résine", "CBD"), ("Fleur", "CBD Small"), ("Résine Concentrés", "CBD"),
        ("Fleur", "TRIM"), ("Résine", "CBN-CBD"), ("Fleur", None), ("#N/A", "#N/A")]} == {
        ("AAAA+", "CBD"): "AAAA+", ("WENEED - TARMAC", "AAAA+"): "AAAA+",
        ("Fleur", "CBD hydro"): "Hydroponique", ("Fleur", "CBD"): "CBD", ("Résine", "CBD"): "CBD",
        ("Fleur", "CBD Small"): "CBD", ("Résine Concentrés", "CBD"): "CBD",
        ("Fleur", "TRIM"): "TRIM", ("Résine", "CBN-CBD"): "CBN-CBD",   # unlisted: as ZDesigner
        ("Fleur", None): "", ("#N/A", "#N/A"): ""}


def test_inside_a_category_variety_then_grammage_as_numbers():
    # Lukas's own example: Hash 1 : 1g x4, Hash 2 : 10g x2, Fleur CBD 1 : 1g x1, 4g x10,
    # Fleur CBD 2 : 20g x1. As text "10" would sort before "4": grammage is a number.
    row = lambda b, name, grams, t1, t2: [b, f"{name} - {grams} g", "1", "4400", t1, "1", t2, name, grams]
    report = [HEADER,
              row("A11", "FLEUR CBD 2", "20", "Fleur", "CBD"),
              row("A12", "HASH 2", "10", "Résine", "CBD"),
              row("A13", "FLEUR CBD 1", "4", "Fleur", "CBD"),
              row("A14", "HASH 1", "1", "Résine", "CBD"),
              row("A15", "FLEUR CBD 1", "10", "Fleur", "CBD"),
              row("A16", "FLEUR CBD 1", "1", "Fleur", "CBD")]
    _, labels, warnings = lb.build_labels(report, [], {})
    assert warnings == []
    assert [(l[7], l[8]) for l in labels] == [
        ("HASH 1", "1"), ("HASH 2", "10"), ("FLEUR CBD 1", "1"), ("FLEUR CBD 1", "4"),
        ("FLEUR CBD 1", "10"), ("FLEUR CBD 2", "20")]


def test_snow_white_cbn_sorts_with_the_cbd_flowers():
    # Lukas, 2026-10-06: "Both Snow White must be with cbd flowers product (and not small buds)"
    cbn = ["B22", "SNOW WHITE CBN - 1 gramme", "1", "4488", "Fleur", "2", "CBN-CBD", "SNOW WHITE CBN", "1"]
    assert lb._category(cbn) == lb._category(["", "", "", "", "Fleur", "", "CBD"]) == (1, "")
    assert lb._category(cbn[:6] + ["TRIM"] + cbn[7:])[0] == lb.UNPLACED   # TRIM keeps its block (30/09)


def test_a_missing_batch_or_category_is_asked_then_printed_as_typed():
    """2026-10-06: a hole in the sheet no longer stops the export. The page asks, the same click
    comes back with the answer, the label prints it in Lukas's words and sorts with its family."""
    report = REPORT[:4] + [["A14", "APOLLO 11 - 3 grammes", "1", "", "#N/A", "", "#N/A", "APOLLO 11", "3"]]
    _, labels, warnings = lb.build_labels(report, [["#N/A"]], {})
    reste, dits = lb.completer(labels)
    assert warnings == [] and dits == [] and reste == [
        {"cle": "APOLLO 11 - 3 GRAMMES", "produit": "APOLLO 11 - 3 grammes", "bacs": ["A14"],
         "champs": ["batch", "catégorie"], "proposes": {"batch": "", "catégorie": ""}}]
    assert [l[7] for l in labels] == ["OLIVETTE AMNESIA", "SMALL BUD SHIVA HAZE", "APOLLO 11"]   # unplaced: last
    # typed as the page sends it: any spelling of the product, a stray newline
    reste, dits = lb.completer(labels, {"apollo 11 - 3 grammes": {"batch": " 4512\n", "catégorie": "résine"}})
    assert reste == [] and dits == [
        "« APOLLO 11 - 3 grammes » complété ici, pas dans la feuille : batch « 4512 », catégorie « résine »."]
    assert [l[7] for l in labels] == ["OLIVETTE AMNESIA", "APOLLO 11", "SMALL BUD SHIVA HAZE"]   # a résine now
    apollo = labels[1]
    assert (apollo[3], apollo[4], apollo[6], lb.type_label(apollo[4], apollo[6])) == ("4512", "Résine", "CBD", "CBD")
    # left blank on purpose: prints blank, never "#N/A"; a word outside the list prints as typed
    _, labels, _ = lb.build_labels(report, [], {})
    reste, dits = lb.completer(labels, {"APOLLO 11 - 3 GRAMMES": {"batch": "", "catégorie": "TRIM"}})
    apollo = next(l for l in labels if l[7] == "APOLLO 11")
    assert reste == [] and (apollo[3], lb.type_label(apollo[4], apollo[6])) == ("", "TRIM")
    assert dits == ["« APOLLO 11 - 3 grammes » complété ici, pas dans la feuille : batch laissé vide, catégorie « TRIM »."]
    # longer than the label's box: cut, never printed over the artwork
    _, labels, _ = lb.build_labels(report, [], {})
    lb.completer(labels, {"APOLLO 11 - 3 GRAMMES": {"batch": "1234567890", "catégorie": ""}})
    assert next(l for l in labels if l[7] == "APOLLO 11")[3] == "123456"


WENEED_20 = [["", "Produit report"],
             ["BOX WENEED - 20 grammes", "BOX DECOUVERTE WENEED 20G", "", "", "", "", "BOX DECOUVERTE WENEED", "20"]] + [
    ["", f"4 grammes de WENEED - {v}", "", b, "Fleur", "AAAA+", f"WENEED | {v}", "4"]
    for v, b in [("TOAD VENOM", "4470"), ("TARMAC", "4472"), ("MILKA POP", "4473"),
                 ("GOD FATHER OG", "4471"), ("DRIZZLE IN DAM", "4486")]]


def _a35(qty="1", fois=1):
    """Bin A35 on 2026-10-06 as the live report gave it: the box already opened, one row per doypack."""
    return [["A35", "BOX WENEED - 20 grammes", qty, r[3], "AAAA+", "1", "AAAA+", r[6], "4"]
            for r in WENEED_20[2:]] * fois


def test_a_box_the_sheet_already_opened_is_opened_once_per_bin():
    """2026-10-06, A35: the report listed the box's 5 doypacks, each named after the box, and each
    row was opened again: 5 box labels and 25 doypacks for ONE box (30 labels instead of 6)."""
    boxes = lb.parse_boxes(WENEED_20)
    _, labels, warnings = lb.build_labels([HEADER] + _a35(), [], boxes)
    assert warnings == [] and [(l[0], l[3], l[2]) for l in labels] == [
        ("A35.BW", "", "1"), ("A35.BW", "4470", "1"), ("A35.BW", "4472", "1"), ("A35.BW", "4473", "1"),
        ("A35.BW", "4471", "1"), ("A35.BW", "4486", "1")]
    # two boxes, however the sheet says it: quantity 2 on each doypack, or each doypack twice
    for report in (_a35(qty="2"), _a35(fois=2)):
        _, labels, _ = lb.build_labels([HEADER] + report, [], boxes)
        assert len(labels) == 6 and {l[2] for l in labels} == {"2"}
    # the same box in two orders: once in each bin
    autre = [r[:1] + r[1:] for r in _a35()]
    for r in autre:
        r[0] = "A36"
    _, labels, _ = lb.build_labels([HEADER] + _a35() + autre, [], boxes)
    assert [lb._bac(l) for l in labels].count("A35") == 6 and [lb._bac(l) for l in labels].count("A36") == 6
    # the team's own report of 14/09, one row per box: unchanged
    _, labels, _ = lb.build_labels([HEADER, ["B28", "BOX DECOUVERTE WENEED 20G", "1", "", "", "", "",
                                             "BOX DECOUVERTE WENEED", "20"]], [], boxes)
    assert len(labels) == 6


def test_an_opened_box_is_opened_once_whatever_its_rows_say():
    """Last review, 2026-10-06: a doypack row missing from the product base (no batch, a name the
    catalogue does not know) must not open the box again; a refunded box (0) prints nothing; an
    unknown box is one warning and one line for the bench, however many rows it has."""
    boxes = lb.parse_boxes(WENEED_20)
    trou = _a35()
    trou[1] = ["A35", "BOX WENEED - 20 grammes", "1", "#N/A", "#N/A", "", "#N/A", "#N/A", "#N/A"]
    _, labels, warnings = lb.build_labels([HEADER] + trou, [], boxes)
    assert len(labels) == 6 and sum(isinstance(l, lb.BoxTitle) for l in labels) == 1
    assert warnings == ["A35 « BOX WENEED - 20 grammes » : une ligne de la box ne correspond à aucun sachet de "
                        "« ContenuBox » : vérifiez cette box."]
    _, labels, _ = lb.build_labels([HEADER] + _a35(qty="0"), [], boxes)
    assert {l[2] for l in labels} == {"0"}                               # run() drops them as refunded
    inconnue = [r[:1] + ["BOX HIVER"] + r[2:] for r in _a35()]
    _, labels, warnings = lb.build_labels([HEADER] + inconnue, [], boxes)
    assert len(warnings) == 1 and [(l[7], l[2]) for l in labels] == [("BOX HIVER", "1")]
    # a box's own label with no weight in the catalogue is a box, never an accessory
    sans_poids = [WENEED_20[0], WENEED_20[1][:7] + [""]] + WENEED_20[2:]
    _, labels, _ = lb.build_labels([HEADER] + _a35(), [], lb.parse_boxes(sans_poids))
    assert not any(lb.accessoire(l) for l in labels)
    # a gift that is a box is never opened: said, kept for the bench
    _, labels, warnings = lb.build_labels([HEADER], [["B26", "BOX HIVER", "1", "", "", "", "", "BOX HIVER", ""]], {})
    assert "box en cadeau" in warnings[0] and lb._box_inconnue(labels[0])


def test_a_box_missing_from_contenubox_is_said_and_the_rest_goes_on():
    report = [HEADER, ["A15", "BOX HIVER", "1", "", "#N/A", "", "", "BOX HIVER", ""]]
    _, labels, warnings = lb.build_labels(report, [], lb.parse_boxes(BOXES))
    assert "BOX HIVER" in warnings[0] and "à la main" in warnings[0]
    assert [lb._box_inconnue(l) for l in labels] == [True]   # kept for the bench, never a label (run)


def test_a_box_bag_without_batch_is_asked_but_never_the_boxs_own_label():
    catalogue = BOXES[:2] + [["", "2 gramme de SUPREME 50%", "", "#N/A", "Résine", "CBD", "SUPREME 50%", "2", ""]]
    report = [HEADER, ["A13", "BOX PARTAGE", "1", "", "#N/A", "", "", "BOX PARTAGE", "10"]]
    _, labels, _ = lb.build_labels(report, [], lb.parse_boxes(catalogue))
    assert isinstance(labels[0], lb.BoxTitle) and labels[0][3] == ""
    assert [(d["produit"], d["champs"]) for d in lb.completer(labels)[0]] == [("2 gramme de SUPREME 50%", ["batch"])]


def test_what_the_page_proposes_is_read_off_every_way_a_product_is_written():
    vide = lambda produit: [produit] + ["#N/A"] * 9   # noqa: E731  only "Produit report" is known
    for produit, nom, poids in [("NOUVELLE FLEUR - 10 grammes", "NOUVELLE FLEUR", "10"),
                                ("3X FILTRÉ CBN - 4 grammes", "3X FILTRÉ CBN", "4"),        # a name starting with a digit
                                ("4 grammes de WENEED - TOAD VENOM", "WENEED - TOAD VENOM", "4"),   # a box's bag
                                ("2g BIG BUDDHA CHEESE", "BIG BUDDHA CHEESE", "2"),          # a gift note
                                ("SMALL BUD OG - 30 grammes grammes", "SMALL BUD OG", "30"),  # the variable gift's
                                ("GRINDER CBDOO 420", "", "")]:                               # nothing to read: nothing guessed
        lab = ["A11"] + vide(produit)[:9]
        assert (lb._propose(lab, "nom produit"), lb._propose(lab, "poids")) == (nom, poids), produit


def test_two_boxes_or_two_unknown_bags_never_share_one_answer():
    # column B "BOX SIGNATURE" is the 5 g and the 20 g box: each is asked by its own catalogue title
    catalogue = [["", "Produit report"],
                 ["BOX SIGNATURE 5g", "BOX SIGNATURE", "", "", "", "", "#N/A", "5"], [],
                 ["BOX SIGNATURE 20g", "BOX SIGNATURE", "", "", "", "", "#N/A", "20"]]
    report = [HEADER, ["A11", "BOX SIGNATURE 5g", "1", "", "", "", "", "", ""],
              ["A12", "BOX SIGNATURE 20g", "1", "", "", "", "", "", ""],
              ["A13", "#N/A", "1", "4400", "#N/A", "", "", "#N/A", "10"],
              ["A13", "#N/A", "1", "4500", "#N/A", "", "", "#N/A", "4"]]
    _, labels, _ = lb.build_labels(report, [], lb.parse_boxes(catalogue))
    assert [d["produit"] for d in lb.completer(labels)[0]] == [
        "BOX SIGNATURE 20g", "BOX SIGNATURE 5g",
        "produit inconnu, bac A13, batch 4400, poids 10", "produit inconnu, bac A13, batch 4500, poids 4"]


def test_a_product_without_weight_gets_no_label_and_a_named_box_is_said():
    # Saad, 2026-10-05: products without weight get no bag label (they used to stop the print).
    # A "BOX ..."/"PACK ..." missing from ContenuBox: said, its bags done by hand (2026-10-06).
    report = [HEADER, ["A16", "COFFRET NOEL", "1", "", "#N/A", "", "#N/A", "COFFRET NOEL", ""],
              ["A17", "BOX NOEL", "1", "", "#N/A", "", "#N/A", "BOX NOEL", ""]]
    _, labels, warnings = lb.build_labels(report, [], lb.parse_boxes(BOXES))
    assert warnings == ["A17 « BOX NOEL » : box absente de « ContenuBox », pas d'étiquettes pour elle : "
                        "à faire à la main."]
    assert sorted((lb.accessoire(l), lb._box_inconnue(l)) for l in labels) == [(True, False), (True, True)]


@pytest.mark.parametrize("title, expected", [
    ("BOX SMALL BUD DÉCOUVERTE", "BSD"),  # the team's codes (their file of 2026-09-14)
    ("BOX WENEED 5g", "BWN"),
    ("BOX WENEED 20g", "BWN"),
    ("BOX PARTAGE", "BP"),                # the others: initials
    ("BOX SIGNATURE 10g", "BS"),
    ("BOX SIGNATURE DU CHEF (plus utilisé)", "BSDC"),
    ("Pack Exclusivité - 8 Variétés pour 1€", "PE"),
])
def test_box_suffix_is_the_teams_code_or_the_initials(title, expected):
    assert lb.box_suffix(title) == expected


def test_box_suffix_override_wins():
    assert lb.box_suffix("BOX SMALL BUD DECOUVERTE", {"BOX SMALL BUD DÉCOUVERTE": "sb"}) == "sb"


def test_tabs_are_found_by_exact_live_or_downloaded_name():
    # the live copy's tabs (2026-09-15): the paste tab ends with " -"; the one without is a
    # hidden QUERY tab, which the old prefix match would have cleared
    live = ["Commande du jour - export commande -", "Copy of Commande du jour - export commande -",
            "Commande du jour - export commande", "Report - Liste etiquettes",
            "Report - Liste etiquettes - KDO notes commande", "DB - Order / emplacement"]
    assert lb.resolve_tab(live, lb.TABS["paste"]) == "Commande du jour - export commande -"
    assert lb.resolve_tab(live, lb.TABS["report"]) == "Report - Liste etiquettes"
    assert lb.resolve_tab(live, lb.TABS["kdo"]) == "Report - Liste etiquettes - KDO notes commande"
    assert lb.resolve_tab(live, lb.TABS["order_bins"]) == "DB - Order / emplacement"
    downloaded = ["Commande du jour - export comma", "Report - Liste etiquettes - KDO",
                  "DB - Order  emplacement"]
    assert [lb.resolve_tab(downloaded, lb.TABS[k]) for k in ("paste", "kdo", "order_bins")] == downloaded
    with pytest.raises(lb.LabelError, match="renommé"):
        lb.resolve_tab(["Commande du jour - export commande"], lb.TABS["paste"])


def test_first_bin_must_be_active_and_leave_room():
    lb.check_first_bin(ACTIVE, "A12", 2)
    with pytest.raises(lb.LabelError, match="pas coché"):
        lb.check_first_bin(ACTIVE, "A99", 1)
    with pytest.raises(lb.LabelError, match="bacs actifs"):
        lb.check_first_bin(ACTIVE, "A12", 3)


def _xlsx(path, rows):
    wb = Workbook()
    for row in rows:
        wb.active.append(row)
    wb.save(path)
    return path


def test_the_newest_real_export_is_picked_and_read_like_a_paste(tmp_path):
    old = _xlsx(tmp_path / "old.xlsx", [["Order Number", "Order Status", "Order Date"],
                                        [1, "En cours", datetime(2026, 9, 14, 13, 46)]])
    new = _xlsx(tmp_path / "new.xlsx", [["Order Number", "Order Status", "Order Date", "Customer Note", "Phone"],
                                        [453615, "En cours", datetime(2026, 9, 15, 9, 5), "", "+32468455054"],
                                        [453615, "En cours", datetime(2026, 9, 15, 9, 5)]])
    wb = load_workbook(new)
    note = wb.active["D2"]
    note.value, note.data_type = '=IMAGE("http://x")', "s"  # stored as text, as in a real export
    wb.save(new)
    other = _xlsx(tmp_path / "budget.xlsx", [["Month", "Total"]])
    copy = _xlsx(tmp_path / "sheet copy.xlsx", [["Order Number"]])
    wb = load_workbook(copy)
    wb.create_sheet("Report - Liste etiquettes")
    wb.save(copy)
    os.utime(old, (1, 1))
    os.utime(new, (3, 3))
    os.utime(copy, (4, 4))   # a downloaded copy of the whole sheet: "Order Number" too, many tabs
    os.utime(other, (5, 5))  # newest file, but not an export
    assert lb.find_export(tmp_path) == new
    rows = lb.read_export(new)
    assert len(rows) == 3 and len(rows[0]) == lb.EXPORT_WIDTH
    assert rows[1][:3] == [453615, "En cours", "2026-09-15 09:05:00"]
    assert rows[1][3:5] == ['\'=IMAGE("http://x")', "'+32468455054"]  # pasted as text, never run
    assert lb.orders_in(rows) == {"453615"}
    # a note starting with "-" was #ERROR! in the sheet and its KDO gift was lost; "-5,00" stays a number
    assert [lb._export_value(v) for v in ("- KDO1: 2g Lifter USA", "-5,00", "-")] == [
        "'- KDO1: 2g Lifter USA", "-5,00", "-"]


class _Named:
    writable = True

    def __init__(self, title):
        self.title = title


def test_the_button_writes_only_to_a_copy_unless_allowed():
    live = "🛠️ - Préparation Commande - Template - Version OK"
    lb.guard_copy(_Named("Copy of " + live), False)
    lb.guard_copy(_Named("Copie de " + live), False)
    with pytest.raises(lb.LabelError, match="pas une copie"):
        lb.guard_copy(_Named(live), False)
    lb.guard_copy(_Named(live), True)


class FakeSheet:
    """Answers with yesterday's result until the export is pasted, then with today's."""

    writable, title, titles = True, "Copy of prep", list(lb.TABS.values())

    def __init__(self, before, after):
        self.before, self.after, self.calls, self.pasted = before, after, [], False

    def get_many(self, ranges):
        state = self.after if self.pasted else self.before
        return [state.get(tab, []) for tab, _ in ranges]

    def get(self, tab, cells):
        return self.get_many([(tab, cells)])[0]

    def clear(self, tab, cells):
        self.calls.append(("clear", tab, cells))

    def write(self, tab, cells, rows):
        self.calls.append(("write", tab, cells, rows))
        self.pasted = self.pasted or tab == lb.TABS["paste"]

    def write_many(self, writes):
        self.calls.append(("write_many", writes))
        self.pasted = self.pasted or any(t == lb.TABS["paste"] for t, _, _ in writes)


def _no_wait(ticks):
    return lambda s, t, o, f: lb.wait_for_sheet(s, t, o, f, sleep=lambda _: None,
                                                now=lambda: next(ticks))


def test_run_pastes_like_the_team_then_reads_the_fresh_result():
    T = lb.TABS
    before = {T["active_bins"]: ACTIVE, T["order_bins"]: [["400001", "A11"]], T["report"]: [HEADER]}
    after = {T["active_bins"]: ACTIVE, T["report"]: REPORT, T["kdo"]: KDO, T["boxes"]: BOXES,
             T["order_bins"]: ORDER_BINS}
    before[T["paste"]] = [["Order Number"]] + [["400001"]] * 5   # yesterday: a longer paste
    sheet = FakeSheet(before, after)
    export = [pad44(["Order Number"])] + [pad44([n]) for n in (453615, 453614, 453613)]
    result = lb.run(sheet, export, "A11", wait=_no_wait(iter(range(100))))
    # one write, first bin and paste together; blank rows wipe yesterday's last 2 rows
    assert sheet.calls == [("write_many", [(T["first_bin"], "B3", [["A11"]]),
                                           (T["paste"], "A1", export + [[""] * 44] * 2)])]
    assert result["warnings"] == [] and len(result["labels"]) == 6  # the box's own label too


def test_from_sheet_reads_the_teams_paste_and_never_writes():
    T = lb.TABS
    export = [pad44(["Order Number"])] + [pad44([n]) for n in (453615, 453614, 453613)]
    state = {T["active_bins"]: ACTIVE, T["report"]: REPORT, T["kdo"]: KDO, T["boxes"]: BOXES,
             T["order_bins"]: ORDER_BINS, T["paste"]: export, T["first_bin"]: [["a11"]]}
    sheet = FakeSheet(state, state)
    result = lb.from_sheet(sheet)
    assert sheet.calls == [] and result["warnings"] == [] and len(result["labels"]) == 6
    with pytest.raises(lb.LabelError, match="vide"):
        lb.from_sheet(FakeSheet({**state, T["paste"]: []}, {}))


def test_an_order_the_sheet_did_not_bin_is_said_and_the_others_go_on():
    T = lb.TABS
    state = {T["active_bins"]: ACTIVE, T["report"]: REPORT, T["kdo"]: KDO, T["boxes"]: BOXES,
             T["order_bins"]: ORDER_BINS[:2]}
    export = [pad44(["Order Number"])] + [pad44([n]) for n in (453615, 453614, 453613)]
    result = lb.run(FakeSheet(state, state), export, "A11", wait=_no_wait(iter(range(100))))
    assert result["warnings"] == ["commande 453613 : la feuille ne lui a pas donné de bac : à préparer "
                                  "à la main (le poste d'emballage ne la verra pas)."]
    assert {lb._bac(l) for l in result["labels"]} == {"A11", "A12", "A13"}
    # a "#N/A" bin: never printed (the bench would not know it), said instead
    state[T["report"]] = REPORT + [["#N/A", "AMNESIA - 4 grammes", "1", "4400", "Fleur", "1", "CBD", "AMNESIA", "4"]]
    result = lb.run(FakeSheet(state, state), export, "A11", wait=_no_wait(iter(range(100))))
    assert "AMNESIA" not in {l[7] for l in result["labels"]}
    assert result["warnings"][-1] == ("« AMNESIA - 4 grammes » : pas de bac dans la feuille (commande(s) sans bac : "
                                      "453613), étiquette pas faite : à faire à la main.")


def test_a_gift_the_report_already_lists_gets_one_label_and_a_refunded_bag_none():
    # 05/10: "B26🎁 10g California Dream" in the report AND in the KDO tab printed two labels
    gift = ["B26🎁", "10g California Dream", "1", "4485", "Fleur", "398.83", "O", "CALIFORNIA DREAM", "10"]
    bought = ["B26", "CALIFORNIA DREAM - 10 grammes", "1", "4485", "Fleur", "1", "CBD", "CALIFORNIA DREAM", "10"]
    _, labels, _ = lb.build_labels([HEADER, gift, bought], [gift], {})
    assert sorted(l[0] for l in labels) == ["B26", "B26🎁"]          # the bought bag stays, the gift once
    _, labels, _ = lb.build_labels([HEADER, bought], [gift], {})
    assert sorted(l[0] for l in labels) == ["B26", "B26.nt"]         # the report without it: the KDO tab's
    deux = gift[:2] + ["2"] + gift[3:]                                # the report adds two identical notes up
    _, labels, _ = lb.build_labels([HEADER, deux], [gift, gift], {})
    assert [(l[0], l[2]) for l in labels] == [("B26🎁", "2")]
    # a line refunded in full ("Quantity (- Refund)" 0): no label, said
    T = lb.TABS
    state = {T["active_bins"]: ACTIVE, T["kdo"]: [], T["boxes"]: BOXES, T["order_bins"]: ORDER_BINS[:1],
             T["report"]: [HEADER, ["A11", "SEED WEED - 10 grammes", "0", "4400", "Fleur", "1", "CBD", "SEED WEED", "10"],
                           ["A11", "LIFTER USA - 4 grammes", "1", "4475", "Fleur", "2", "CBD hydro", "LIFTER USA", "4"]]}
    export = [pad44(["Order Number"]), pad44([453615])]
    result = lb.run(FakeSheet(state, state), export, "A11", wait=_no_wait(iter(range(100))))
    assert [l[7] for l in result["labels"]] == ["LIFTER USA"]
    assert result["warnings"] == ["A11 « SEED WEED - 10 grammes » : remboursé (quantité 0), pas d'étiquette."]


def test_a_na_bin_is_no_bin_and_a_missing_quantity_is_said():
    T = lb.TABS
    state = {T["active_bins"]: ACTIVE, T["kdo"]: KDO, T["boxes"]: BOXES,
             T["order_bins"]: ORDER_BINS[:2] + [["453613", "#N/A"]],
             T["report"]: REPORT[:3] + [["A11", "SMALL BUD SHIVA HAZE - 20 grammes", "#N/A", "4430", "Fleur", "1",
                                          "CBD Small", "SMALL BUD SHIVA HAZE", "20"],
                                         ["#N/A", "BOX PARTAGE", "2", "", "#N/A", "", "", "BOX PARTAGE", "10"]]}
    export = [pad44(["Order Number"])] + [pad44([n]) for n in (453615, 453614, 453613)]
    result = lb.run(FakeSheet(state, state), export, "A11", wait=_no_wait(iter(range(100))))
    assert "453613" not in result["bins"] and "#N/A" not in {lb._bac(l) for l in result["labels"]}
    dit = "\n".join(result["warnings"])
    assert "commande 453613 : la feuille ne lui a pas donné de bac" in dit
    assert "(commande(s) sans bac : 453613)" in dit
    assert "A11 « SMALL BUD SHIVA HAZE - 20 grammes » : quantité absente dans la feuille, 1 seule étiquette" in dit


def test_waiting_holds_while_a_pasted_order_has_no_bin_yet():
    """2026-10-06: an unbinned order is a warning now, no longer a stop, so the wait must not take
    the sheet's half-done result for its last word: it holds ~30 s for the missing bin."""
    class Lente:   # the sheet bins 453614 only on its 4th read
        def __init__(self, n=0):
            self.n = n

        def get_many(self, ranges):
            self.n += 1
            bins = [["453615", "A11"]] + ([["453614", "A12"]] if self.n >= 4 else [])
            return [bins if tab == lb.TABS["order_bins"] else [] for tab, _ in ranges]

    attendre = lambda s: lb.wait_for_sheet(s, lb.TABS, {"453615", "453614"}, "A11",   # noqa: E731
                                           sleep=lambda _: None, now=iter(range(1000)).__next__)
    s = Lente()
    assert len(attendre(s)["order_bins"]) == 2 and s.n == 5      # binned on the 4th read, confirmed on the 5th
    s = Lente(-100)                                               # never binned: believed after the hold
    assert len(attendre(s)["order_bins"]) == 1 and s.n == -100 + lb.STABLE_SANS_BAC + 1

    class Bouge(Lente):   # binned, but the report never settles: never a half-calculated read
        def get_many(self, ranges):
            self.n += 1
            return [[["453615", "A11"]] if tab == lb.TABS["order_bins"] else [[str(self.n)]] for tab, _ in ranges]

    with pytest.raises(lb.LabelError, match="pas fini de calculer"):
        lb.wait_for_sheet(Bouge(), lb.TABS, {"453615", "453614"}, "A11", timeout=60,
                          sleep=lambda _: None, now=iter(range(0, 1000, 10)).__next__)


def test_waiting_ignores_yesterdays_result_and_gives_up_loudly():
    sheet = FakeSheet({lb.TABS["order_bins"]: [["400001", "A11"]]}, {})
    with pytest.raises(lb.LabelError, match="pas fini de calculer"):
        lb.wait_for_sheet(sheet, lb.TABS, {"453615"}, "A11", timeout=60, sleep=lambda _: None,
                          now=iter(range(0, 1000, 10)).__next__)


def test_waiting_ignores_the_same_orders_with_the_old_first_bin():
    # met on the copy 2026-09-15: same export clicked again with A13 instead of A11; until
    # the sheet recalculates it shows the same two orders on A11/A12, which must not print
    sheet = FakeSheet({lb.TABS["order_bins"]: [["453615", "A11"], ["453614", "A12"]]}, {})
    with pytest.raises(lb.LabelError, match="pas fini de calculer"):
        lb.wait_for_sheet(sheet, lb.TABS, {"453615", "453614"}, "A13", timeout=60,
                          sleep=lambda _: None, now=iter(range(0, 1000, 10)).__next__)


def pad44(row):
    return lb.pad(row, lb.EXPORT_WIDTH)


def test_a_google_refusal_names_the_address_to_share_with():
    import httplib2
    from googleapiclient.errors import HttpError

    class Refused:
        def execute(self):
            raise HttpError(httplib2.Response({"status": 403}),
                            b'{"error": {"message": "The caller does not have permission"}}')

    with pytest.raises(lb.LabelError, match="label-button@proj.iam.gserviceaccount.com"):
        lb.google_call(Refused(), "label-button@proj.iam.gserviceaccount.com")


def test_a_refused_key_points_at_the_pc_clock():
    from google.auth.exceptions import RefreshError

    class BadClock:
        def execute(self):
            raise RefreshError("invalid_grant: Invalid JWT: Token must be a short-lived token")

    with pytest.raises(lb.LabelError, match="horloge du PC"):
        lb.google_call(BadClock(), "label-button@proj.iam.gserviceaccount.com")


def _coupure():
    """What every Google call raised on 2026-10-12 from 07:41 to 09:31 (station.log 306676-306741):
    socket.gaierror, then httplib2's ServerNotFoundError, then google.auth's TransportError."""
    import socket

    import httplib2
    from google.auth.exceptions import TransportError

    gai = socket.gaierror(11001, "getaddrinfo failed")
    introuvable = httplib2.ServerNotFoundError("Unable to find the server at oauth2.googleapis.com")
    introuvable.__context__ = gai
    err = TransportError("Unable to find the server at oauth2.googleapis.com")
    err.__cause__ = introuvable
    return err


@pytest.mark.parametrize("cas", ["TransportError", "ServerNotFoundError", "gaierror", "ConnectionError",
                                 "refused", "OSError"])
def test_no_network_is_sans_internet_and_never_a_label_error(cas):
    """The laptop without DNS: each call was a bare 500 for two hours. Now one plain French message,
    and NOT a LabelError: apply_sav and read_listing carry on past those."""
    import socket

    import httplib2

    err = {"TransportError": _coupure(),
           "ServerNotFoundError": httplib2.ServerNotFoundError("Unable to find the server at sheets.googleapis.com"),
           "gaierror": socket.gaierror(11001, "getaddrinfo failed"),
           "ConnectionError": ConnectionResetError(10054, "connexion fermée par l'hôte distant"),
           "refused": ConnectionRefusedError(10061, "connexion refusée"),
           "OSError": OSError(10065, "hôte inaccessible")}[cas]

    class Coupe:
        def execute(self):
            raise err

    with pytest.raises(lb.SansInternet) as e:
        lb.google_call(Coupe(), "label-button@proj.iam.gserviceaccount.com")
    assert type(e.value) is lb.SansInternet and not isinstance(e.value, lb.LabelError)
    assert e.value.titre == "Le PC n'a pas internet" and e.value.__cause__ is err
    dit = str(e.value)
    assert "Wi-Fi" in dit and "Livebox" in dit and "Rien n'est perdu" in dit
    assert "« Chercher l'export à nouveau »" in dit and "ne collez rien à la main" in dit


@pytest.mark.parametrize("status", [429, 500, 503])
def test_google_too_busy_or_down_is_said_apart_from_the_wifi(status):
    import httplib2
    from googleapiclient.errors import HttpError

    class Occupe:
        def execute(self):
            raise HttpError(httplib2.Response({"status": status}), b'{"error": {"message": "Quota exceeded"}}')

    with pytest.raises(lb.GoogleNeRepondPas, match=f"erreur {status}") as e:
        lb.google_call(Occupe(), "label-button@proj.iam.gserviceaccount.com")
    assert isinstance(e.value, lb.SansInternet) and not isinstance(e.value, lb.LabelError)
    assert e.value.titre == "Google ne répond pas" and "Wi-Fi" not in str(e.value)
    assert "Rien n'est perdu" in str(e.value)


@pytest.mark.parametrize("status", [400, 401, 409])
def test_a_request_google_refuses_for_another_reason_is_said_with_its_status(status):
    """network#1: any other 4xx was re-raised, a bare 500 on every label, carrier and planning endpoint.
    A LabelError naming the status and Google's own reason instead."""
    import httplib2
    from googleapiclient.errors import HttpError

    class Mauvaise:
        def execute(self):
            raise HttpError(httplib2.Response({"status": status}), b'{"error": {"message": "Unable to parse range"}}')

    with pytest.raises(lb.LabelError) as e:
        lb.google_call(Mauvaise(), "label-button@proj.iam.gserviceaccount.com")
    assert f"(erreur {status} : Unable to parse range)" in str(e.value) and "Rien n'est produit" in str(e.value)
    assert isinstance(e.value.__cause__, HttpError)


def test_google_too_slow_is_never_said_as_no_internet():
    """network#6: a read timeout (Google's name found, its answer late) said « Le PC n'a pas internet :
    vérifiez son Wi-Fi ou la Livebox » while the health line said « internet ok ». A 408 is the same."""
    import socket

    import httplib2
    from google.auth.exceptions import TransportError
    from googleapiclient.errors import HttpError

    enveloppe = TransportError("timed out")   # google.auth fetching the token, a timeout under it
    enveloppe.__cause__ = socket.timeout("timed out")
    for err in (TimeoutError("timed out"), socket.timeout("The read operation timed out"), enveloppe,
                HttpError(httplib2.Response({"status": 408}), b'{"error": {"message": "Request timeout"}}')):
        class Lent:
            def execute(self, err=err):
                raise err

        with pytest.raises(lb.GoogleNeRepondPas) as e:
            lb.google_call(Lent(), "label-button@proj.iam.gserviceaccount.com")
        assert e.value.titre == "Google ne répond pas" and not isinstance(e.value, lb.LabelError)
        assert "pas internet" not in str(e.value) and "Rien n'est perdu" in str(e.value)
        assert e.value.__cause__ is err


def test_a_cut_or_unreadable_answer_is_google_not_answering():
    """network#1: a cut answer (IncompleteRead, met over real TLS), a broken status line, a body that is no
    JSON (googleapiclient hands back the text of a proxy's page) were bare 500s. Now the same « try again »
    as a 5xx, the planning and the labels never read as empty."""
    import http.client

    from google.auth.exceptions import TransportError

    enveloppe = TransportError("token cut")
    enveloppe.__cause__ = http.client.IncompleteRead(b"x" * 40, 5013)
    for err in (http.client.IncompleteRead(b"x" * 40, 5013), http.client.BadStatusLine("NOT HTTP AT ALL"),
                ValueError("Expecting value: line 1 column 1"), UnicodeDecodeError("utf-8", b"\xff", 0, 1, "x"),
                enveloppe):
        class Coupee:
            def execute(self, err=err):
                raise err

        with pytest.raises(lb.GoogleNeRepondPas) as e:
            lb.google_call(Coupee(), "label-button@proj.iam.gserviceaccount.com")
        assert e.value.titre == "Google ne répond pas" and "Rien n'est perdu" in str(e.value)
        assert "coupée ou illisible" in str(e.value) and "Wi-Fi" not in str(e.value)

    class Portail:
        def execute(self):
            return "<html>proxy</html>"

    with pytest.raises(lb.GoogleNeRepondPas, match="coupée ou illisible"):
        lb.google_call(Portail(), "label-button@proj.iam.gserviceaccount.com")


def test_a_sheets_answer_without_its_ranges_is_never_read_as_empty_tabs(tmp_path, monkeypatch):
    """A 200 that is JSON but not the answer asked (no « valueRanges », or one range short) gave a
    KeyError, a bare 500; read as empty it would have been a sheet with no order."""
    key = tmp_path / "key.json"
    key.write_text(json.dumps({"client_email": "label-button@proj.iam.gserviceaccount.com"}), encoding="utf-8")
    reponses = []

    class Requete:
        def __init__(self, res):
            self.res = res

        def execute(self):
            return self.res

    class Api:
        def get(self, **k):
            return Requete(reponses.pop(0))

        def values(self):
            return self

        def batchGet(self, **k):
            return Requete(reponses.pop(0))

    monkeypatch.setattr(lb, "sheets_api", lambda credentials: Api())
    reponses.append({"properties": {"title": "copie"}, "sheets": [{"properties": {"title": "Feuil1"}}]})
    sheet = lb.GoogleSheet("1AbC", key)
    for mauvaise in ({}, {"valueRanges": [{"values": [["x"]]}]}, {"valueRanges": None}):
        reponses.append(mauvaise)
        with pytest.raises(lb.GoogleNeRepondPas):
            sheet.get_many([("Feuil1", "A1:B"), ("Feuil1", "C1:D")])
    reponses.append({"valueRanges": [{"values": [["x"]]}, {}]})   # an empty range has no "values": empty
    assert sheet.get_many([("Feuil1", "A1:B"), ("Feuil1", "C1:D")]) == [[["x"]], []]
    reponses.append({"spreadsheetId": "1AbC"})   # the tab titles missing: never a bare 500 either
    with pytest.raises(lb.GoogleNeRepondPas):
        lb.GoogleSheet("1AbC", key)


@pytest.fixture
def faux_google():
    """A Sheets server on 127.0.0.1 behind the REAL httplib2, so the exceptions are the ones the station meets
    (verify2/network/r3_google_matrix.py). googleapiclient's execute() is copied in short: importing it costs
    ~15 s here (google.api_core checks every installed package), and it passes httplib2's errors on as they are,
    raises HttpError from 300 up and hands back the text of a body that is no JSON. `mode` picks the answer."""
    import socket
    import threading
    import time
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    import httplib2
    from googleapiclient.errors import HttpError

    etat = {"mode": "ok"}
    normal = json.dumps({"valueRanges": [{"range": "A1", "values": [["x"]]}]}).encode()

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _envoyer(self, code, body, coupe=False):
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=UTF-8")
            self.send_header("Content-Length", str(len(body) + (5000 if coupe else 0)))
            self.end_headers()
            self.wfile.write(body[:40] if coupe else body)

        def do_GET(self):
            mode, _, arg = etat["mode"].partition(":")
            if mode == "garbage":
                self.wfile.write(b"NOT HTTP AT ALL\r\n\r\n")
            elif mode == "hang":
                time.sleep(float(arg))
            elif mode == "truncated":
                self._envoyer(200, normal, coupe=True)
                self.wfile.flush()
                self.connection.shutdown(socket.SHUT_WR)
            elif mode == "http":
                self._envoyer(int(arg), json.dumps({"error": {"code": int(arg), "message": f"fake {arg}"}}).encode())
            elif mode == "html":
                self._envoyer(200, b"<html>proxy</html>")
            else:
                return self._envoyer(200, normal)
            self.close_connection = True

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    http = httplib2.Http(timeout=0.5)
    url = f"http://127.0.0.1:{srv.server_port}/v4/spreadsheets/x/values:batchGet"

    class Requete:   # googleapiclient.http.HttpRequest.execute, num_retries 0, JsonModel
        def execute(self):
            resp, content = http.request(url, "GET")
            if resp.status >= 300:
                raise HttpError(resp, content, uri=url)
            texte = content.decode("utf-8")
            try:
                return json.loads(texte)
            except json.JSONDecodeError:
                return texte

    def appel(mode):
        etat["mode"] = mode
        return lb.google_call(Requete(), "robot@x")

    yield appel
    srv.shutdown()
    srv.server_close()


@pytest.mark.parametrize("mode,attendu", [("truncated", lb.GoogleNeRepondPas), ("garbage", lb.GoogleNeRepondPas),
                                          ("html", lb.GoogleNeRepondPas), ("hang:2", lb.GoogleNeRepondPas),
                                          ("http:400", lb.LabelError), ("http:401", lb.LabelError),
                                          ("http:503", lb.GoogleNeRepondPas)])
def test_every_way_the_real_client_fails_is_said_never_raised_bare(faux_google, mode, attendu):
    assert faux_google("ok") == {"valueRanges": [{"range": "A1", "values": [["x"]]}]}
    with pytest.raises(attendu) as e:
        faux_google(mode)
    assert "Le PC n'a pas internet" != getattr(e.value, "titre", "")   # Google's side, never the Wi-Fi


def test_a_blip_never_silently_drops_jays_bags_or_the_box_catalogue():
    """Why SansInternet is not a LabelError (report 2026-10-12, bug 4): a LabelError while the product
    base or the box catalogue is read only warns, so a blip there would print the labels without the
    bag Jay added, and the planning without its boxes. The whole read stops instead: nothing is written,
    and the next read heals."""
    T = lb.TABS
    export = [pad44(["Order Number", "", "", "Customer Note"]),
              pad44(["453615", "", "", "Ajouter 10 g WHITE WIDOW V3."]), pad44(["453614"]), pad44(["453613"])]
    state = {T["active_bins"]: ACTIVE, T["report"]: REPORT, T["kdo"]: KDO, T["boxes"]: BOXES,
             T["order_bins"]: ORDER_BINS}

    class Coupe:
        def execute(self):
            raise _coupure()

    class SansReseau(FakeSheet):
        """The tabs answer, then the network drops on one of them, through the real google_call."""
        titles = list(lb.TABS.values()) + [lb.PRODUCT_DB_TAB, lb.LISTING_TAB]

        def __init__(self, coupe):
            super().__init__(state, state)
            self.coupe = coupe

        def get_many(self, ranges):
            if any(t == self.coupe for t, _ in ranges):
                return lb.google_call(Coupe(), "label-button@proj.iam.gserviceaccount.com")
            return super().get_many(ranges)

    with pytest.raises(lb.SansInternet):   # Jay's « Ajouter » needs the base: the labels stop, nothing written
        lb.run(SansReseau(lb.PRODUCT_DB_TAB), export, "A11", wait=_no_wait(iter(range(100))))
    with pytest.raises(lb.SansInternet):   # the planning never loses its boxes to a blip
        lb.read_listing(SansReseau(T["boxes"]))


def test_the_command_line_says_no_internet_instead_of_a_traceback(tmp_path, monkeypatch, capsys):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"spreadsheet_id": "x", "credentials": str(tmp_path / "key.json")}), encoding="utf-8")

    def coupe(*a):
        raise lb.SansInternet("Le PC n'arrive pas à joindre Google.")
    monkeypatch.setattr(lb, "GoogleSheet", coupe)
    assert lb.main(["--listing", "--config", str(config)]) == 1
    assert "RIEN N'EST PRODUIT : Le PC n'arrive pas à joindre Google." in capsys.readouterr().out


def test_who_prints_the_buttons_own_google_address(tmp_path, capsys):
    key = tmp_path / "key.json"
    key.write_text(json.dumps({"client_email": "label-button@proj.iam.gserviceaccount.com"}),
                   encoding="utf-8")
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"credentials": str(key)}), encoding="utf-8")
    assert lb.main(["--who", "--config", str(config)]) == 0
    assert "label-button@proj.iam.gserviceaccount.com" in capsys.readouterr().out


def test_offline_replay_of_a_downloaded_sheet_writes_the_label_file(tmp_path):
    T = lb.TABS
    wb = Workbook()
    wb.remove(wb.active)
    tabs = {
        T["paste"]: [["Order Number", "Order Status"], [453615, "En cours"], [453614, "En cours"],
                     [453613, "En cours"]],
        T["first_bin"]: [[None], [None], [" ici >", "A11"]],
        T["active_bins"]: ACTIVE,
        T["report"]: REPORT,
        T["kdo"]: [HEADER[:9], [], [], [], [], KDO[0]],  # the KDO QUERY starts at row 6
        T["boxes"]: BOXES,
        T["order_bins"]: [["order id", "Emplacement"]] + ORDER_BINS,
    }
    for name, rows in tabs.items():
        ws = wb.create_sheet(lb.xlsx_name(name))  # the names a real download has
        for r, row in enumerate(rows, start=1):
            for c, value in enumerate(row, start=1):
                ws.cell(r, c, value or None)
    path = tmp_path / "sheet.xlsx"
    wb.save(path)
    export = _xlsx(tmp_path / "export.xlsx", [["Order Number"], [1]])
    os.utime(path, (1, 1))
    os.utime(export, (2, 2))  # newer, but a plain export is not a copy of the sheet
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"downloads": str(tmp_path)}), encoding="utf-8")

    # "--offline" without a path: the newest downloaded copy of the sheet, nothing to type
    code = lb.main(["--offline", "--first-bin", "a11", "--config", str(config),
                    "--out", str(tmp_path / "out")])
    assert code == 0
    (made,) = (tmp_path / "out").glob("*.xlsx")
    assert made.name == "EXPORT ETIQUETTE.xlsx"  # the team's file name and tab: ZDesigner reads them
    rows = list(load_workbook(made)["Feuil1"].iter_rows(values_only=True))
    assert rows[0][:10] == tuple(HEADER) and len(rows) == 7
    # Lukas, 2026-10-06: the box's résines print with the résines (by batch), its own label last
    assert [r[0] for r in rows[1:]] == ["A12🎁", "A13.BP", "A13.BP", "A11.nt", "A11", "A13.BP"]
    assert rows[2][:4] == ("A13.BP", "2 grammes de CHEESY ICEOLATOR", 2, 2124)
    assert rows[6][:4] == ("A13.BP", "BOX PARTAGE", 2, None)


def test_version_a_never_makes_an_order_twice(tmp_path):
    memo = tmp_path / "etiquettes_imprimees.json"
    assert lb.load_printed(memo) == {"commandes": {}, "dernier_bac": "", "ecartees": {}}
    export = [pad44(["Order Number"])] + [pad44([n, x]) for n, x in
                                          ((453615, "a"), (453615, "b"), (453614, "c"))]
    lb.mark_printed(memo, {"453615"}, "A12", "2026-09-25 09:14")
    left = lb.drop_printed(export, lb.load_printed(memo)["commandes"])
    assert left[0][0] == "Order Number" and [r[1] for r in left[1:]] == ["c"]
    assert lb.load_printed(memo)["dernier_bac"] == "A12"
    # an order left out (« Continuer sans ») is remembered for THAT export file only, never as done
    lb.mark_printed(memo, set(), "A12", "2026-09-25 09:30", ecartees={"x.xlsx|1": ["453614"]})
    lb.mark_printed(memo, set(), "A12", "2026-09-25 09:31", ecartees={"x.xlsx|1": ["453613"]})
    assert lb.load_printed(memo)["ecartees"] == {"x.xlsx|1": ["453613", "453614"]}
    lb.mark_printed(memo, set(), "A12", "2026-09-25 10:02", ecartees={"y.xlsx|2": ["453600"]})
    assert lb.load_printed(memo)["ecartees"] == {"y.xlsx|2": ["453600"]}   # only the newest file matters
    assert "453614" not in lb.load_printed(memo)["commandes"]
    memo.write_text("{broken", encoding="utf-8")   # never read a broken memo as "nothing printed"
    with pytest.raises(lb.LabelError, match="illisible"):
        lb.load_printed(memo)


def test_the_memo_is_never_lost_to_a_page_reading_it(tmp_path):
    """files-concurrency#2: on Windows os.replace fails (WinError 5) while another handle has the memo open,
    and an open fails during the replace. A second window's GET /etiquettes/export reading it during
    « Préparer » ended the click in « NE PAS recliquer », its orders unmarked (1 to 2 clicks in 40). Every
    read and write of the memo now takes one lock, in both directions."""
    import threading

    memo = tmp_path / "etiquettes_imprimees.json"
    lb.mark_printed(memo, ["1"], "A01", "2026-10-13 07:00")
    stop, erreurs = threading.Event(), []

    def autre_fenetre():
        while not stop.is_set():
            try:
                lb.load_printed(memo)
            except OSError as err:
                erreurs.append(err)

    t = threading.Thread(target=autre_fenetre)
    t.start()
    try:
        for i in range(300):
            lb.mark_printed(memo, [str(1000 + i)], "A02", "2026-10-13 07:01")
    finally:
        stop.set()
        t.join()
    assert erreurs == [] and len(lb.load_printed(memo)["commandes"]) == 301


def test_a_memo_held_open_a_moment_outside_the_station_is_waited_for(tmp_path, monkeypatch):
    """No lock of ours reaches an antivirus or the indexer: the replace and the read are tried again for
    about half a second. Busy for longer: the error is raised, and the page says « NE PAS recliquer »."""
    import threading

    memo = tmp_path / "etiquettes_imprimees.json"
    lb.mark_printed(memo, ["1"], "A01", "2026-10-13 07:00")
    lecteur = open(memo, encoding="utf-8")   # another process reading it (WinError 5 on a replace)
    fermer = threading.Timer(0.1, lecteur.close)
    fermer.start()
    lb.mark_printed(memo, ["2"], "A02", "2026-10-13 07:01")
    fermer.join()
    assert set(lb.load_printed(memo)["commandes"]) == {"1", "2"}

    vrai_replace, vrai_read = lb.Path.replace, lb.Path.read_text
    essais = {"replace": 0, "read": 0}

    def replace_occupe(self, cible):
        essais["replace"] += 1
        if essais["replace"] <= 2:
            raise PermissionError(13, "Accès refusé")
        return vrai_replace(self, cible)

    def read_occupe(self, *a, **k):
        essais["read"] += 1
        if essais["read"] == 1:
            raise PermissionError(13, "Accès refusé")
        return vrai_read(self, *a, **k)

    monkeypatch.setattr(lb.time, "sleep", lambda s: None)
    monkeypatch.setattr(lb.Path, "replace", replace_occupe)
    monkeypatch.setattr(lb.Path, "read_text", read_occupe)
    lb.mark_printed(memo, ["3"], "A03", "2026-10-13 07:02")
    assert essais == {"replace": 3, "read": 2}
    assert set(lb.load_printed(memo)["commandes"]) == {"1", "2", "3"}
    monkeypatch.setattr(lb.Path, "replace", lambda self, cible: (_ for _ in ()).throw(PermissionError(13, "occupé")))
    with pytest.raises(PermissionError):   # still busy: never silent, api.py says it and marks the round
        lb.mark_printed(memo, ["4"], "A04", "2026-10-13 07:03")
    assert "4" not in lb.load_printed(memo)["commandes"]


def test_first_bin_proposed_after_the_last_one_used():
    active = lb.active_bins([["A11"], ["A12"], [""], ["A13"]])
    assert active == ["A11", "A12", "A13"]
    assert lb.last_bin(active, ["A12", "A11🎁", "Z9"]) == "A12"
    assert lb.next_bin(active, "A12") == "A13"
    assert lb.next_bin(active, "A13") == "A11"   # end of the list: back to the first bin
    assert lb.next_bin(active, "") == "A11" and lb.next_bin([], "A11") == ""
    assert lb.next_bin(active, "A11", 2) == "A12"
    assert lb.next_bin(active, "A11", 3) == "A11"   # 3 orders do not fit from A12: start over


def test_the_export_is_checked_against_the_website():
    def line(order, sku, qty, name="X"):
        row = pad44([order])
        row[lb.SKU], row[lb.ITEM], row[lb.QTY] = sku, name, qty
        return row

    export = [pad44(["Order Number"]), line("1", "EP5", 1), line("1", "", 1, "&#x1f381; - GIFT"),
              line("2", "WZ3", 2), line("3", "AB1", 1)]
    site = [{"number": "1", "status": "processing", "line_items": [
                {"sku": "EP5", "name": "a", "quantity": 1}, {"sku": "", "name": "🎁 - GIFT", "quantity": 1}]},
            {"number": "2", "status": "processing", "line_items": [{"sku": "WZ3", "name": "b", "quantity": 1}]},
            {"number": "3", "status": "cancelled", "line_items": []}]
    problems, warnings, flagged = lb.check_website(export, site, [{"number": "4"}, {"number": "1"}], done={"5"})
    assert problems == ["commande 2 : le site dit 1 x WZ3, l'export dit 2 x WZ3.",
                        "commande 3 est « annulée » sur le site."]
    assert flagged == ["2", "3"]   # the page offers to go on without them
    assert warnings == ["1 commande(s) « En cours » sur le site ne sont pas dans cet export : 4."]
    site[1]["refunds"] = [{"id": 9}]   # a partial refund only warns
    problems, warnings, flagged = lb.check_website(export[:4], site[:2])
    assert problems == flagged == [] and "commande 2" in warnings[0]


def test_picking_list_splits_postes_and_drops_bad_carriers():
    rows = [["Titre", "N°", "", "Q", "Emplacement", "N° order", "Nom"],
            ["Total", "", "", "", "", "", "", "", "", "", "", "", "0"],
            ["Chronopost", "1", "A11-1", "1", "A11", "1", "X"],
            ["GLS", "2", "B03-2", "1", "B03", "2", "Y"],
            ["#REF!", "3", "", "1", "A12", "3", "Z"],
            ["Shipping Method Title", "", "", "", "A13", "", ""],
            ["Colissimo", "4", "", "1", "", "4", "no bin"]]
    # Lukas, 2026-10-06: a box on the planning, one line per doypack with the box in front. The sheet
    # crams them in one cell (B21, 458390); the content is the labels' catalogue when it has the box
    box = ["GLS", "", "B21-30", "1", "B21", "458390",   # as the live cell has it, the name after the last bag
           "2 grammes de SUPREME 50%\n2 grammes de CHEESY ICEOLATOR\n1 gramme de LA CRÈME.    BOX PARTAGE", "", "1", "O"]
    ouverte = lb.picking_list([rows[0], box])["B"]
    assert [(r[1], r[6], r[7], r[8]) for r in ouverte] == [
        ("", "BOX PARTAGE · SUPREME 50%", "2 grammes", "1"), ("", "BOX PARTAGE · CHEESY ICEOLATOR", "2 grammes", "1"),
        ("", "BOX PARTAGE · LA CRÈME", "1 gramme", "1")]
    ouverte = lb.picking_list([rows[0], ["GLS", "458390"] + box[2:]], lb.parse_boxes(BOXES))["B"]
    assert [(r[1], r[6], r[7]) for r in ouverte] == [   # the catalogue wins: what the labels print
        ("458390", "BOX PARTAGE · SUPREME 50%", "2 grammes"), ("", "BOX PARTAGE · CHEESY ICEOLATOR", "2 grammes")]
    cadeau = box[:6] + ["/!\\CADEAUX ; - BOX PARTAGE", "", "1", "O"]
    assert lb.picking_list([rows[0], cadeau], lb.parse_boxes(BOXES))["B"][0][6] == "/!\\CADEAUX ; - BOX PARTAGE"
    assert lb.picking_list([rows[0], box[:6] + ["GORILLA GLUE"] + box[7:]])["B"][0][6] == "GORILLA GLUE"
    postes = lb.picking_list(rows)
    assert list(postes) == ["A", "B"]
    assert [r[1] for r in postes["A"]] == ["1"] and len(postes["A"][0]) == 13
    page = lb.listing_html(rows[0], postes, "12<")
    assert page.count("<section>") == 2 and "Poste B" in page and "12&lt;" in page


# -- Jay's SAV notes (CRM "Modifier" since 2026-09-27: the note only, never the order's lines) --

def test_jays_note_is_read_in_the_crms_own_grammar():
    # the CRM's own checks (crm-cbdoo outils/verifier-composition.mjs, 29/09)
    assert [l[:4] for l in lb.sav_lines(
        "Ajouter 10 g WHITE WIDOW V3 ; échantillon 2 × 1 g GORILLA GLUE ; retirer 20 g AMNESIA HAZE.")] == [
        ("ajouter", 1, 10, "WHITE WIDOW V3"), ("ajouter", 2, 1, "GORILLA GLUE"),
        ("retirer", 1, 20, "AMNESIA HAZE")]
    assert [l[:4] for l in lb.sav_lines("Échange 4 g LIFTER USA.")] == [("ajouter", 1, 4, "LIFTER USA")]
    assert [l[:4] for l in lb.sav_lines("Retirer Grinder.")] == [("retirer", 1, None, "Grinder")]
    # appended after the customer's own words, with Jay's comment after the dash
    assert [l[:4] for l in lb.sav_lines("Merci ! Ajouter 10 g WHITE WIDOW V3 \u2014 pour l anniversaire.")] == [
        ("ajouter", 1, 10, "WHITE WIDOW V3")]
    # a WeNeed name keeps its "|" (2026-10-08, 458620: cut to "WeNeed", its gift got no sticker);
    # a "|" before a verb still starts a new line
    assert [l[:4] for l in lb.sav_lines("Ajouter 1 g WeNeed | LEGENDARY SKUNK")] == [
        ("ajouter", 1, 1, "WeNeed | LEGENDARY SKUNK")]
    assert [l[:4] for l in lb.sav_lines("Ajouter 1 g WeNeed | LEGENDARY SKUNK | Retirer 4 g LIFTER USA")] == [
        ("ajouter", 1, 1, "WeNeed | LEGENDARY SKUNK"), ("retirer", 1, 4, "LIFTER USA")]
    assert lb.product_key(lb.sav_lines("Ajouter 1 g WeNeed | LEGENDARY SKUNK")[0][3]) == lb.product_key("WENEED - LEGENDARY SKUNK")
    assert lb.sav_lines("Ajouter KDO1: 2g Lifter USA;") == []            # the team's gifts: the sheet's
    assert lb.sav_lines("pouvez-vous ajouter un petit mot svp") == []    # mid-sentence: the customer
    assert lb.sav_lines(None) == [] and lb.sav_lines("") == []
    assert lb.product_key("WeNeed | TARMAC") == lb.product_key("WENEED - TARMAC") == lb.product_key("weneed – Tarmac")


def test_jays_comment_ends_his_line_and_a_crlf_note_reads_clean():
    # after the CRM's dash, the rest of THAT line is Jay's words, never an order; the next line is read
    note = ("Ajouter 4 g WHITE WIDOW V3 \u2014 merci. Retirer le grinder si possible\n"
            "Ajouter 1 g GELATO.\r\nRetirer 2 g LIFTER USA.")
    assert [l[:4] for l in lb.sav_lines(note)] == [
        ("ajouter", 1, 4, "WHITE WIDOW V3"), ("ajouter", 1, 1, "GELATO"), ("retirer", 1, 2, "LIFTER USA")]
    assert lb.sav_lines(note)[2][4] == "Retirer 2 g LIFTER USA"   # no "\r\n" left in the band's text
    assert [l[:4] for l in lb.sav_lines("Ajouter 4 g GELATO -- ajouter 2 g quand payee")] == [
        ("ajouter", 1, 4, "GELATO")]


def test_a_brand_left_out_finds_the_product_only_when_one_matches():
    noms = {lb.product_key(n): n for n in ["WeNeed | DRIZZLE IN DAM", "LIFTER USA", "WeNeed | GELATO", "Fleur - GELATO"]}
    assert lb.same_product("Drizzle In Dam", noms) == lb.product_key("WeNeed | DRIZZLE IN DAM")   # 458488
    assert lb.same_product("WENEED - LIFTER USA", noms) == lb.product_key("LIFTER USA")
    assert lb.same_product("GELATO", noms) is None   # two products: never guessed
    assert lb.same_product("KUSH", noms) is None


def _bag(bin_, name, grams, qty="1", batch="4400", t1="Fleur", t2="CBD"):
    return [bin_, f"{name} - {grams} grammes", qty, batch, t1, "1", t2, name, grams, ""]


BASE = {lb.product_key("WHITE WIDOW V3"): ["4471", "2", "Fleur", "CBD", "WHITE WIDOW V3", "DDM: 03/2028"]}


def test_a_note_before_the_export_adds_and_removes_bags_on_its_order_bin():
    labels = [_bag("A11", "AMNESIA HAZE", "20"), _bag("A11", "SEED WEED", "10", qty="2"),
              _bag("A12", "AMNESIA HAZE", "20"),
              ["A13.BP", "BOX PARTAGE", "1", "", "#N/A", "", "", "BOX PARTAGE", "10", ""],
              ["A13.BP", "SUPREME 50%", "1", "2125", "Résine", "", "CBD", "SUPREME 50%", "2", ""]]
    notes = {"453615": "Ajouter 10 g WHITE WIDOW V3 ; retirer 20 g AMNESIA HAZE ; retirer 10 g SEED WEED.",
             "453613": "Retirer BOX PARTAGE."}
    bins = {"453615": "A11", "453614": "A12", "453613": "A13🎁"}
    out, warnings = lb.apply_sav(labels, notes, bins, lambda: BASE)
    assert warnings == []
    # sorted like every label (category, variety, grams); the box of A13 is gone whole
    assert [(l[0], l[7], l[2], l[3], l[8]) for l in out] == [
        ("A12", "AMNESIA HAZE", "1", "4400", "20"),     # another order's bag: untouched
        ("A11", "SEED WEED", "1", "4400", "10"),        # 2, then one removed
        ("A11.nt", "WHITE WIDOW V3", "1", "4471", "10")]   # added, from the product base: « NT A11 »
    added = out[2]
    assert added[1] == "WHITE WIDOW V3 - 10 grammes" and added[4:7] == ["Fleur", "2", "CBD"] and added[9] == ""


def test_what_the_note_cannot_do_is_said_and_prints_nothing_extra():
    labels = [_bag("A11", "SEED WEED", "10")]
    calls = []

    def base():
        calls.append(1)
        return BASE

    notes = {"1": "Retirer 20 g AMNESIA HAZE.", "2": "Retirer Grinder.", "3": "Echantillon resine weneed."}
    out, warnings = lb.apply_sav(labels, notes, {"1": "A11", "2": "A11", "3": "A11"}, base)
    assert out == labels and calls == []   # nothing added: the base is not read
    assert warnings == ["commande 1 : la note dit « Retirer 20 g AMNESIA HAZE », mais ce sachet "
                        "n'est pas dans la commande.",
                        # a hand-written note seen on the shop (457770): said, never guessed
                        "commande 3 : la note dit « Echantillon resine weneed », sans grammage : "
                        "pas d'étiquette, à faire à la main."]
    out, warnings = lb.apply_sav(labels, {"1": "Ajouter 4 g INCONNUE KUSH."}, {"1": "A11"}, base)
    assert out == labels and "absent de la base produit" in warnings[0] and calls == [1]
    # a product in the base without its batch: asked on the page, like any label with a hole in it
    trou = {lb.product_key("WHITE WIDOW V3"): ["", "2", "Fleur", "CBD", "WHITE WIDOW V3", ""]}
    out, _ = lb.apply_sav(labels, {"1": "Ajouter 10 g WHITE WIDOW V3."}, {"1": "A11"}, lambda: trou)
    assert [(d["produit"], d["champs"]) for d in lb.completer(out)[0]] == [("WHITE WIDOW V3 - 10 grammes", ["batch"])]
    # an order with no bin (not in this paste) is left alone
    assert lb.apply_sav(labels, {"9": "Ajouter 10 g WHITE WIDOW V3."}, {}, base)[0] == labels
    out, warnings = lb.apply_sav(labels, {"1": "Ajouter 10 g WHITE WIDOW V3."}, {"1": "A11"},
                                 lambda: (_ for _ in ()).throw(lb.LabelError("onglet absent")))
    assert out == labels and warnings == ["commande 1 : la note dit « Ajouter 10 g WHITE WIDOW V3 », mais la base "
                                          "produit est illisible (onglet absent) : pas d'étiquette, à faire à la main."]


def test_the_notes_come_from_the_exports_customer_note_column():
    export = [["Order Number", "Order Status", "Order Date", "Customer Note"],
              ["453615", "processing", "", "Ajouter 10 g WHITE WIDOW V3."],
              ["453615", "processing", "", ""], ["453614", "processing", "", ""]]
    assert lb.order_notes(export) == {"453615": "Ajouter 10 g WHITE WIDOW V3."}


def test_a_removal_in_total_grams_takes_out_the_bags_that_make_it():
    # since 2026-10-07 the CRM writes "Retirer 20 g X" for 2 × 10 g
    assert lb.bags_to_remove(1, 20, {10.0: 2}) == (2, 10.0)
    assert lb.bags_to_remove(1, 20, {10.0: 2, 20.0: 1}) == (1, 20)   # one bag of the total first
    assert lb.bags_to_remove(2, 10, {10.0: 2, 20.0: 1}) == (2, 10)   # the old "2 × 10 g": as written
    assert lb.bags_to_remove(1, 30, {10.0: 2}) is None and lb.bags_to_remove(1, 20, {}) is None
    labels = [_bag("A11", "SEED WEED", "10", qty="2"), _bag("A11", "AMNESIA HAZE", "4"),
              _bag("A11", "AMNESIA HAZE", "4"), _bag("A12", "SEED WEED", "10")]
    out, warnings = lb.apply_sav(labels, {"1": "Retirer 20 g SEED WEED ; retirer 8 g AMNESIA HAZE ; "
                                                "retirer 30 g SEED WEED."}, {"1": "A11"}, lambda: BASE)
    assert [(l[0], l[7]) for l in out] == [("A12", "SEED WEED")]   # another order's bag: untouched
    assert warnings == ["commande 1 : la note dit « retirer 30 g SEED WEED », mais ce sachet n'est pas dans la commande."]


def test_a_note_added_with_the_brand_left_out_still_gets_its_label():
    base = {lb.product_key("WeNeed | DRIZZLE IN DAM"): ["4500", "1", "Fleur", "CBD", "WeNeed | DRIZZLE IN DAM", ""]}
    out, warnings = lb.apply_sav([], {"1": "Ajouter 4g Drizzle In Dam"}, {"1": "A11"}, lambda: base)   # 458488
    assert warnings == [] and [(l[0], l[1], l[3]) for l in out] == [("A11.nt", "WeNeed | DRIZZLE IN DAM - 4 grammes", "4500")]


def test_the_shops_note_goes_on_every_row_of_its_order():
    export = [["Order Number", "Order Status", "Order Date", "Customer Note"],
              ["458625", "processing", "", ""], ["458625", "processing", "", ""],
              ["458620", "processing", "", "Merci &amp; bonne journée"], ["458611", "processing", "", "Sonner"],
              ["458600", "processing"]]
    live = {"458625": "Ajouter 4 g White Widow V3.", "458620": "Merci & bonne\r\njournée",
            "458600": "- KDO1: 2g Lifter USA;"}
    rows, autres = lb.with_live_notes(export, live)
    assert [r[3] for r in rows[1:]] == ["Ajouter 4 g White Widow V3."] * 2 + [
        "Merci & bonne\r\njournée",   # same words, other spacing: pasted as the shop has it, not a change
        "Sonner",                     # not read on the shop: the export's note stays
        "'- KDO1: 2g Lifter USA;"]    # through the formula guard, or the sheet loses the gift
    assert autres == ["458600", "458625"] and export[1][3] == "" and len(export[5]) == 2
    assert lb.order_notes(rows)["458625"] == "Ajouter 4 g White Widow V3."
    assert lb.with_live_notes(export, {"458611": ""})[0][4][3] == ""   # Jay emptied it: emptied here too


# -- The sheet's echo of Jay's lines (feedback 2026-10-09 to 12, bug 2): since 9 Oct the team's sheet
# also turns "Ajouter N g X" into a row, with the order's gift batch and name. The rows below are the
# sheet's, rebuilt from the laptop's historique files; the old code printed those files exactly. --

def _base(*rows):
    return {lb.product_key(r[4]): list(r) for r in rows}


def _clic(bac, commande, report, kdo, note, cadeaux, base):
    """run() on the sheet as it was at the click, the export's note and gift lines included."""
    T = lb.TABS
    state = {T["active_bins"]: [[bac]], T["report"]: [HEADER] + report, T["kdo"]: kdo, T["boxes"]: [],
             T["order_bins"]: [[commande, bac]], lb.PRODUCT_DB_TAB: base}
    sheet = FakeSheet(state, state)
    sheet.titles = list(lb.TABS.values()) + [lb.PRODUCT_DB_TAB]
    export = [pad44(["Order Number", "Order Status", "Order Date", "Customer Note"]),
              pad44([commande, "processing", "", note])]
    for nom in cadeaux:   # the order's gift lines, as the shop exports them
        ligne = pad44([commande, "processing", "", note])
        ligne[lb.ITEM], ligne[lb.QTY] = nom, "1"
        export.append(ligne)
    return lb.run(sheet, export, bac, paste=False)


ECHOS = [
    # 2026-10-09 0816, A13 / 458679: two ".nt" rows printed AMNESIA HAZE, the removal still takes the gift
    ("A13", "458679",
     [["A13", "BLUE SHERBET - 10 grammes", "1", "4390", "Fleur", "1", "CBD", "BLUE SHERBET", "10"],
      ["A13🎁", "AMNESIA HAZE - 4 grammes", "1", "4392", "Fleur", "2", "CBD", "AMNESIA HAZE", "4"],
      ["A13", "LIFTER USA - 10 grammes", "1", "4475", "Fleur", "2", "CBD hydro", "LIFTER USA", "10"]],
     [["A13", "QUEEN CALI HAZE - 2 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "2"],
      ["A13", "WHITE WIDOW V3 - 4 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "4"]],
     "Ajouter 4 g WHITE WIDOW V3 ; ajouter 2 g QUEEN CALI HAZE ; retirer 4 g AMNESIA HAZE \u2014 remplacement "
     "de cadeau + geste co.",
     ["&#x1f381; - AMNESIA HAZE - 4 grammes"],
     [["4399", "1", "Fleur", "CBD", "WHITE WIDOW V3", ""], ["4388", "1", "Fleur", "CBD hydro", "QUEEN CALI HAZE", ""]],
     [("A13", "BLUE SHERBET", "10", "4390"), ("A13.nt", "WHITE WIDOW V3", "4", "4399"),
      ("A13.nt", "QUEEN CALI HAZE", "2", "4388"), ("A13", "LIFTER USA", "10", "4475")],
     ["A13.nt WHITE WIDOW V3 - 4 grammes", "A13.nt QUEEN CALI HAZE - 2 grammes"]),
    # 2026-10-09 1135, B23 / 458741: the ".nt" row had the right name, still two stickers for one bag
    ("B23", "458741",
     [["B23", "SNOW WHITE CBN - 4 grammes", "1", "4488", "Fleur", "2", "CBN-CBD", "SNOW WHITE CBN", "4"],
      ["B23", "LIFTER USA - 10 grammes", "1", "4475", "Fleur", "2", "CBD hydro", "LIFTER USA", "10"],
      ["B23", "ZUSHI - 10 grammes", "1", "4476", "Fleur", "1", "CBD hydro", "ZUSHI", "10"],
      ["B23🎁", "SMALL BUD OG - 22 grammes", "1", "4450", "Fleur", "2", "CBD Small", "SMALL BUD OG", "22"],
      ["B23", "TRIM - 20 grammes", "1", "4075", "Fleur", "1", "TRIM", "TRIM", "20"]],
     [["B23", "SMALL BUD OG - 50 grammes", "1", "4450", "Fleur", "1", "CBD Small", "SMALL BUD OG", "50"]],
     "Ajouter 50 g SMALL BUD OG.",
     ["&#x1f381; - SMALL BUD OG (2 grammes achetés = 1 gramme offert ; 30 g max)"],
     [["4450", "1", "Fleur", "CBD Small", "SMALL BUD OG", ""]],
     [("B23", "SNOW WHITE CBN", "4", "4488"), ("B23", "LIFTER USA", "10", "4475"), ("B23", "ZUSHI", "10", "4476"),
      ("B23🎁", "SMALL BUD OG", "22", "4450"), ("B23.nt", "SMALL BUD OG", "50", "4450"), ("B23", "TRIM", "20", "4075")],
     ["B23.nt SMALL BUD OG - 50 grammes"]),
    # 2026-10-09 1334, B24 / 458736: one GOD FATHER OG 14 g, never COOKIE KUSH FROZEN 14 g (Michal's photo)
    ("B24", "458736",
     [["B24🎁", "COOKIE KUSH FROZEN - 4 grammes", "1", "4495", "Fleur", "1", "CBD hydro", "COOKIE KUSH FROZEN", "4"],
      ["B24", "WeNeed | GOATZILLA - 10 grammes", "4", "4493", "AAAA+", "2", "CBD", "WeNeed | GOATZILLA", "10"],
      ["B24", "WeNeed | LEGENDARY SKUNK - 50 grammes", "1", "4494", "AAAA+", "2", "CBD", "WeNeed | LEGENDARY SKUNK", "50"]],
     [["B24", "WENEED | GOD FATHER OG - 14 grammes", "1", "4495", "Fleur", "1", "CBD hydro", "COOKIE KUSH FROZEN", "14"]],
     "Échantillon 2 g BUBBA KUSH ; échantillon 2 g CALIFORNIA DREAM ; échantillon 2 g ZUSHI.\n"
     "Échantillon 2 g LIFTER USA.\nAjouter 14 g WeNeed | GOD FATHER OG.",
     ["&#x1f381; - COOKIE KUSH FROZEN (hydroponique) - 4 grammes"],
     [["4475", "", "Fleur", "CBD hydro", "LIFTER USA", ""], ["4476", "1", "Fleur", "CBD hydro", "ZUSHI", ""],
      ["4484", "", "Fleur", "CBD hydro", "BUBBA KUSH", ""], ["4485", "", "Fleur", "CBD hydro", "CALIFORNIA DREAM", ""],
      ["4471", "", "AAAA+", "CBD hydro", "WENEED | GOD FATHER OG", ""]],
     [("B24.nt", "LIFTER USA", "2", "4475"), ("B24.nt", "ZUSHI", "2", "4476"), ("B24.nt", "BUBBA KUSH", "2", "4484"),
      ("B24.nt", "CALIFORNIA DREAM", "2", "4485"), ("B24🎁", "COOKIE KUSH FROZEN", "4", "4495"),
      ("B24.nt", "WENEED | GOD FATHER OG", "14", "4471"), ("B24", "WeNeed | GOATZILLA", "10", "4493"),
      ("B24", "WeNeed | LEGENDARY SKUNK", "50", "4494")],
     ["B24.nt WENEED | GOD FATHER OG - 14 grammes"]),
    # 2026-10-12 0736, A06 / 458779: the echo came as a 🎁 row before the real gift, printed CADEAU
    # AMNESIA HAZE 2 g, and Catherine's « AMNESIA HAZE 2 g : not included in the order »
    ("A06", "458779",
     [["A06🎁", "GREEN BOMB - 2 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "2"],
      ["A06🎁", "AMNESIA HAZE - 4 grammes", "1", "4392", "Fleur", "2", "CBD", "AMNESIA HAZE", "4"],
      ["A06", "WHITE WIDOW V3 - 1 gramme", "1", "4399", "Fleur", "1", "CBD", "WHITE WIDOW V3", "1"],
      ["A06", "CALI SUNSET - 4 grammes", "1", "4377", "Fleur", "1", "CBD hydro", "CALI SUNSET", "4"],
      ["A06", "BIG DADDY - 4 grammes", "1", "4451", "Fleur", "1", "CBD hydro", "BIG DADDY", "4"],
      ["A06", "LIFTER USA - 1 gramme", "1", "4475", "Fleur", "2", "CBD hydro", "LIFTER USA", "1"],
      ["A06", "ZUSHI - 4 grammes", "1", "4476", "Fleur", "1", "CBD hydro", "ZUSHI", "4"],
      ["A06", "CALIFORNIA DREAM - 4 grammes", "1", "4485", "Fleur", "2", "CBD hydro", "CALIFORNIA DREAM", "4"],
      ["A06", "WeNeed | TARMAC - 1 gramme", "1", "4472", "AAAA+", "2", "CBD hydro", "WeNeed | TARMAC", "1"],
      ["A06", "SMALL BUD OG - 1 gramme", "1", "4450", "Fleur", "1", "CBD Small", "SMALL BUD OG", "1"]],
     [], "Ajouter 2 g GREEN BOMB.", ["&#x1f381; - AMNESIA HAZE - 4 grammes"],
     [["4478", "1", "Fleur", "CBD", "GREEN BOMB", ""]],
     [("A06🎁", "AMNESIA HAZE", "4", "4392"), ("A06", "WHITE WIDOW V3", "1", "4399"), ("A06.nt", "GREEN BOMB", "2", "4478"),
      ("A06", "CALI SUNSET", "4", "4377"), ("A06", "BIG DADDY", "4", "4451"), ("A06", "LIFTER USA", "1", "4475"),
      ("A06", "ZUSHI", "4", "4476"), ("A06", "CALIFORNIA DREAM", "4", "4485"), ("A06", "WeNeed | TARMAC", "1", "4472"),
      ("A06", "SMALL BUD OG", "1", "4450")],
     ["A06🎁 GREEN BOMB - 2 grammes"]),
]


@pytest.mark.parametrize("bac,commande,report,kdo,note,cadeaux,base,attendu,retires", ECHOS, ids=[e[0] for e in ECHOS])
def test_the_sheets_echo_of_jays_line_is_one_sticker_the_stations(bac, commande, report, kdo, note, cadeaux, base,
                                                                  attendu, retires):
    r = _clic(bac, commande, report, kdo, note, cadeaux, base)
    assert [(l[0], l[7], l[8], l[3]) for l in r["labels"]] == attendu
    # nothing to do for the team: kept for the order's journal line only, never on the page (Michal 2026-10-15)
    dits = r["par_commande"].get(commande, [])
    assert r["warnings"] == [] and len(dits) == len(retires)
    for dit in dits:
        assert dit.startswith(f"commande {commande} ({bac}), note SAV « ") and dit.endswith("Rien à faire."), dit


def test_the_dropped_echo_is_said_in_full():
    bac, commande, report, kdo, note, cadeaux, base, _, _ = ECHOS[3]
    assert _clic(bac, commande, report, kdo, note, cadeaux, base)["par_commande"][commande] == [
        "commande 458779 (A06), note SAV « Ajouter 2 g GREEN BOMB » : 1 seule étiquette imprimée. La feuille en "
        "ajoutait une 2e pour ce sachet, au nom de « AMNESIA HAZE » (erreur de la feuille) : retirée. Rien à faire."]


def test_a_removal_never_uses_up_the_sheets_echo():
    """The echo is dropped BEFORE the note is applied: listed before or after the real gift, the gift is
    what « retirer » takes (12/10 A06 had the echo first)."""
    paye = _bag("A13", "BLUE SHERBET", "10")
    echo = ["A13🎁", "WHITE WIDOW V3 - 4 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "4", ""]
    cadeau = ["A13🎁", "AMNESIA HAZE - 4 grammes", "1", "4392", "Fleur", "2", "CBD", "AMNESIA HAZE", "4", ""]
    note = {"1": "Ajouter 4 g WHITE WIDOW V3 ; retirer 4 g AMNESIA HAZE"}
    for labels in ([paye, echo, cadeau], [paye, cadeau, echo]):
        for cadeaux in ({"1": [("AMNESIA HAZE", 1)]}, None):
            journal = {}
            out, warnings = lb.apply_sav(labels, note, {"1": "A13"}, lambda: BASE, cadeaux, journal)
            assert [(l[0], l[7], l[3]) for l in out] == [("A13", "BLUE SHERBET", "4400"), ("A13.nt", "WHITE WIDOW V3", "4471")]
            assert warnings == [] and len(journal["1"]) == 1 and "au nom de « AMNESIA HAZE »" in journal["1"][0]


def test_a_gift_of_the_same_product_as_jays_line_stays_a_bag():
    """458552 (8 Oct, B21): the gift SMALL BUD OG 30 g plus "Ajouter 30 g SMALL BUD OG" is two bags,
    the bench validated both. A lone gift row printing its own name is never dropped; an echo beside
    it (".nt", or a second 🎁 row) is."""
    base = lambda: _base(["4450", "1", "Fleur", "CBD Small", "SMALL BUD OG", ""])   # noqa: E731
    cadeau = ["B21🎁", "SMALL BUD OG - 30 grammes grammes", "1", "4450", "Fleur", "2", "CBD Small", "SMALL BUD OG", "30", ""]
    echo_nt = ["B21.nt", "SMALL BUD OG - 30 grammes", "1", "4450", "Fleur", "1", "CBD Small", "SMALL BUD OG", "30", ""]
    echo_kdo = ["B21🎁", "SMALL BUD OG - 30 grammes", "1", "4450", "Fleur", "1", "CBD Small", "SMALL BUD OG", "30", ""]
    paye = _bag("B21", "WHITE RHINO", "50", batch="4436")
    variable = {"458552": [("SMALL BUD OG", 1)]}   # "🎁 - SMALL BUD OG (2 grammes achetés = ...)": no grams
    note, bins = {"458552": "Ajouter 30 g SMALL BUD OG."}, {"458552": "B21"}
    for labels, retires in (([paye, cadeau], 0), ([paye, cadeau, echo_nt], 1), ([paye, echo_kdo, cadeau], 1)):
        for cadeaux in (variable, None):
            journal = {}
            out, warnings = lb.apply_sav(labels, note, bins, base, cadeaux, journal)
            assert [(l[0], l[7], l[8]) for l in out] == [
                ("B21", "WHITE RHINO", "50"), ("B21🎁", "SMALL BUD OG", "30"), ("B21.nt", "SMALL BUD OG", "30")]
            assert warnings == [] and len(journal.get("458552", [])) == retires   # a drop: journal only
    # 458741 as the 12/10 sheet would give it: the echo is a 🎁 row with the gift's own name, other grams
    cadeau22 = ["B23🎁", "SMALL BUD OG - 22 grammes", "1", "4450", "Fleur", "2", "CBD Small", "SMALL BUD OG", "22", ""]
    echo50 = ["B23🎁", "SMALL BUD OG - 50 grammes", "1", "4450", "Fleur", "1", "CBD Small", "SMALL BUD OG", "50", ""]
    journal = {}
    out, warnings = lb.apply_sav([cadeau22, echo50], {"458741": "Ajouter 50 g SMALL BUD OG."}, {"458741": "B23"},
                                 base, {"458741": [("SMALL BUD OG", 1)]}, journal)
    assert [(l[0], l[8]) for l in out] == [("B23🎁", "22"), ("B23.nt", "50")] and warnings == []
    assert len(journal["458741"]) == 1
    # two gift lines of the product in the export: two real gift rows, both stay
    cadeau4 = ["B21🎁", "SMALL BUD OG - 4 grammes", "1", "4450", "Fleur", "2", "CBD Small", "SMALL BUD OG", "4", ""]
    out, warnings = lb.apply_sav([cadeau, cadeau4], {"458552": "Ajouter 4 g SMALL BUD OG."}, bins, base,
                                 {"458552": [("SMALL BUD OG", 1), ("SMALL BUD OG", 1)]})
    assert sorted((l[0], l[8]) for l in out) == [("B21.nt", "4"), ("B21🎁", "30"), ("B21🎁", "4")] and warnings == []
    # the team's own "KDO1:" gift ("2g X") is the sheet's, never taken for an echo
    kdo1 = ["B21.nt", "30g Small Bud OG", "1", "4450", "Fleur", "", "", "SMALL BUD OG", "30", ""]
    out, warnings = lb.apply_sav([kdo1], note, bins, base, variable)
    assert [(l[0], l[8]) for l in out] == [("B21.nt", "30"), ("B21.nt", "30")] and warnings == []


def test_a_team_kdo_gift_listed_with_a_gift_mark_never_counts_against_the_real_gift():
    """labels-diff#0: the report may list the team's own « KDO1: 4g X » gift with 🎁 (« B26🎁 10g California
    Dream », 05/10). Counted with the order's real gift of X, it made the real gift look like the echo of Jay's
    « Ajouter 4 g X »: its sticker was dropped, 3 bags and 2 stickers. Only rows spelt "X - N grammes" count."""
    base = [["4427", "1", "Fleur", "CBD", "GORILLA GLUE", ""], ["4478", "1", "Fleur", "CBD", "GREEN BOMB", ""]]
    paye = ["A11", "GREEN BOMB - 10 grammes", "1", "4478", "Fleur", "1", "CBD", "GREEN BOMB", "10"]
    cadeau = ["A11🎁", "GORILLA GLUE - 4 grammes", "1", "4427", "Fleur", "2", "CBD", "GORILLA GLUE", "4"]
    kdo1 = ["A11🎁", "4g Gorilla Glue", "1", "4427", "Fleur", "1", "CBD", "GORILLA GLUE", "4"]
    note, gift = "Ajouter KDO1: 4g Gorilla Glue; Ajouter 4 g GORILLA GLUE.", ["&#x1f381; - GORILLA GLUE - 4 grammes"]
    r = _clic("A11", "2001", [paye, cadeau, kdo1], [["A11"] + kdo1[1:]], note, gift, base)   # + its KDO-tab copy
    trois = [("A11.nt", "GORILLA GLUE - 4 grammes"), ("A11🎁", "4g Gorilla Glue"), ("A11🎁", "GORILLA GLUE - 4 grammes")]
    assert sorted((l[0], l[1]) for l in r["labels"] if l[7] == "GORILLA GLUE") == trois
    assert r["warnings"] == [] and r["par_commande"] == {}
    # the sheet's echo of Jay's line beside them still goes: one sticker per bag, three
    echo = ["A11🎁", "GORILLA GLUE - 4 grammes", "1", "4427", "Fleur", "1", "CBD", "GORILLA GLUE", "4"]
    r = _clic("A11", "2001", [paye, cadeau, kdo1, echo], [], note, gift, base)
    assert sorted((l[0], l[1]) for l in r["labels"] if l[7] == "GORILLA GLUE") == trois
    assert r["warnings"] == [] and "Rien à faire" in r["par_commande"]["2001"][0]


def test_the_sheets_row_for_a_line_the_station_cannot_print_stays():
    """labels-diff#1: the guard dropped the sheet's row for Jay's line before knowing the station could print
    it. The base unreadable (tab renamed) or not knowing Jay's spelling, the bag had no sticker at all and left
    the bench's list, while the page said « les lignes de Jay s'impriment depuis la base produit »."""
    cadeau = ["B23🎁", "SMALL BUD OG - 22 grammes", "1", "4450", "Fleur", "2", "CBD Small", "SMALL BUD OG", "22", ""]
    echo = ["B23.nt", "SMALL BUD OG - 50 grammes", "1", "4450", "Fleur", "1", "CBD Small", "SMALL BUD OG", "50", ""]
    note, bins, gifts = {"458741": "Ajouter 50 g SMALL BUD OG."}, {"458741": "B23"}, {"458741": [("SMALL BUD OG", 1)]}
    illisible = lambda: (_ for _ in ()).throw(lb.LabelError("onglet absent"))   # noqa: E731
    autre = lambda: _base(["4478", "1", "Fleur", "CBD", "GREEN BOMB", ""])         # noqa: E731
    for base, pourquoi in ((illisible, "mais la base produit est illisible (onglet absent)"),
                           (autre, "produit absent de la base produit")):
        journal = {}
        out, warnings = lb.apply_sav([cadeau, echo], note, bins, base, gifts, journal)
        assert [(l[0], l[8]) for l in out] == [("B23🎁", "22"), ("B23.nt", "50")]
        assert warnings == [f"commande 458741 : la note dit « Ajouter 50 g SMALL BUD OG », {pourquoi} : l'étiquette "
                            "que la feuille en donne (« B23.nt SMALL BUD OG - 50 grammes ») est gardée, vérifiez ce sachet."]
        assert journal == {"458741": warnings}
    # the base reads and knows it: the station prints it, the sheet's row goes as before
    journal = {}
    out, warnings = lb.apply_sav([cadeau, echo], note, bins, lambda: _base(["4450", "1", "Fleur", "CBD Small",
                                                                            "SMALL BUD OG", ""]), gifts, journal)
    assert [(l[0], l[8]) for l in out] == [("B23🎁", "22"), ("B23.nt", "50")]
    assert warnings == [] and "Rien à faire" in journal["458741"][0]
    # nothing in the sheet for it: still done by hand, the real gift untouched
    out, warnings = lb.apply_sav([cadeau], note, bins, illisible, gifts)
    assert [(l[0], l[8]) for l in out] == [("B23🎁", "22")] and warnings[0].endswith("pas d'étiquette, à faire à la main.")
    # a kept row printing another product still never prints silently: the title's name, the rest asked
    faux = ["A13.nt", "QUEEN CALI HAZE - 2 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "2", ""]
    out, warnings = lb.apply_sav([faux], {"458679": "ajouter 2 g QUEEN CALI HAZE"}, {"458679": "A13"}, illisible)
    assert [(l[0], l[3], l[7], l[8]) for l in out] == [("A13.nt", "", "QUEEN CALI HAZE", "2")]
    assert len(warnings) == 2 and "est gardée" in warnings[0] and "batch et catégorie à compléter" in warnings[1]


def test_a_box_bag_naming_two_products_prints_as_the_planning_says():
    """labels-diff#2: the 15/09 catalogue's « BOX HYDROPONIQUE 80g » lists « 20 gramme de CALI FROZEN »
    printed « CALI KUSH ». The name check rewrote the sticker to CALI FROZEN while the planning, opened from
    the same row, said CALI KUSH. A box's bags come from the catalogue, never from a note: said, as it is."""
    boxes = [BOXES[0], ["BOX HYDROPONIQUE 80g", "BOX HYDROPONIQUE 80g", "", "", "#N/A", "", "BOX HYDROPONIQUE 80g", "80"],
             ["", "20 gramme de CALI FROZEN", "", "4440", "Fleur", "CBD hydro", "CALI KUSH", "20", "CALI KUSH"]]
    report = [HEADER, ["A11", "BOX HYDROPONIQUE 80g", "1", "", "", "", "", "", "", ""]]
    _, labels, _ = lb.build_labels(report, [], lb.parse_boxes(boxes))
    lus, journal = [], {}
    out, warnings = lb.apply_sav(labels, {}, {"458000": "A11"}, lambda: lus.append(1) or _base(
        ["4441", "1", "Fleur", "CBD hydro", "CALI FROZEN", ""]), par_commande=journal)
    sachet = next(l for l in out if l[1] == "20 gramme de CALI FROZEN")
    assert (sachet[3], sachet[7]) == ("4440", "CALI KUSH") and lus == []   # never rewritten, the base never read
    assert warnings == [f"{sachet[0]} « 20 gramme de CALI FROZEN » imprime « CALI KUSH » : cette ligne de « ContenuBox » "
                        "nomme deux produits, étiquette faite telle quelle (le planning dit pareil) : vérifiez ce "
                        "sachet et le catalogue."]
    assert journal == {"458000": warnings}
    listing = [["Transporteur", "N°", "", "", "Emplacement", "Commande", "Produit", "Quantité"],
               ["Colissimo", "458000", "", "", "A11", "458000", "BOX HYDROPONIQUE 80g", "1"]]
    planning = [r[6] for rows in lb.picking_list(listing, lb.parse_boxes(boxes)).values() for r in rows]
    assert any("CALI KUSH" in p for p in planning) and not any("CALI FROZEN" in p for p in planning)


def test_the_exports_gift_lines_name_their_product():
    export = [pad44(["Order Number"])]
    for o, nom, q in [("1", "&#x1f381; - SMALL BUD OG (2 grammes achetés = 1 gramme offert ; 30 g max)", "1"),
                      ("1", "🎁 - COOKIE KUSH FROZEN (hydroponique) - 1 gramme", "1"),
                      ("1", "LE ROYAL - 2 grammes", "3"),                      # a paid line: no gift
                      ("2", "&#x1f381; - GORILLA GLUE - 4 grammes", "0"),     # refunded: no gift sent
                      ("3", "WeNeed | TARMAC - 1 gramme", "1")]:
        r = pad44([o])
        r[lb.ITEM], r[lb.QTY] = nom, q
        export.append(r)
    assert lb.gift_lines(export) == {"1": [("SMALL BUD OG", 1), ("COOKIE KUSH FROZEN", 1)],
                                     "2": [("GORILLA GLUE", 0)], "3": []}


def test_a_row_printing_another_product_than_its_title_never_prints_silently():
    """The 4 rows of 1,999 (25/09 to 12/10) whose printed name was not their own title were all the
    sheet's echo. One left over (no note explains it) prints as its title says, from the base; a
    product the base does not know keeps the title's name and its batch and category are asked."""
    qch = ["4388", "1", "Fleur", "CBD hydro", "QUEEN CALI HAZE", ""]
    faux = ["A13.nt", "QUEEN CALI HAZE - 2 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "2", ""]
    journal = {}
    out, warnings = lb.apply_sav([faux], {}, {"458679": "A13"}, lambda: _base(qch), par_commande=journal)
    assert [(l[0], l[3], l[4], l[6], l[7], l[8]) for l in out] == [
        ("A13.nt", "4388", "Fleur", "CBD hydro", "QUEEN CALI HAZE", "2")]
    assert warnings == ["A13.nt « QUEEN CALI HAZE - 2 grammes » imprimait « AMNESIA HAZE » : étiquette faite au nom "
                        "de « QUEEN CALI HAZE » (batch 4388) depuis la base produit, vérifiez ce sachet."]
    assert journal == {"458679": warnings}
    # not in the base: the title's name; the batch and the category asked on the page
    out, warnings = lb.apply_sav([faux], {}, {"458679": "A13"}, lambda: {})
    assert (out[0][3], out[0][7]) == ("", "QUEEN CALI HAZE") and "produit absent de la base produit" in warnings[0]
    assert [(d["produit"], d["champs"]) for d in lb.completer(out)[0]] == [
        ("QUEEN CALI HAZE - 2 grammes", ["batch", "catégorie"])]
    out, warnings = lb.apply_sav([faux], {}, {}, lambda: (_ for _ in ()).throw(lb.LabelError("onglet absent")))
    assert out[0][7] == "QUEEN CALI HAZE" and "base produit illisible (onglet absent)" in warnings[0]
    # the same bag already added from a note in that bin: an echo after all, never a second bag
    ajout = ["A13.nt", "QUEEN CALI HAZE - 2 grammes", "1", "4388", "Fleur", "1", "CBD hydro", "QUEEN CALI HAZE", "2", ""]
    out, dits = lb._noms_sains([faux], lambda: ({}, ""), [ajout])
    assert out == [] and "pas d'étiquette en double" in dits[0][1]
    # through apply_sav that drop changes nothing for the team: journal only, never the page (Michal 2026-10-15)
    journal = {}
    out, warnings = lb.apply_sav([["A13"] + faux[1:]], {"458679": "Ajouter 2 g QUEEN CALI HAZE."}, {"458679": "A13"},
                                 lambda: _base(qch), par_commande=journal)
    assert [(l[0], l[3], l[7]) for l in out] == [("A13.nt", "4388", "QUEEN CALI HAZE")] and warnings == []
    assert journal["458679"][0].endswith("déjà fait d'après la note de la commande, pas d'étiquette en double.")
    # every other way a row names its bag, and a name the base left out: untouched, the base never read
    lus = []
    sains = [["A11.nt", "2g White Widow V3", "1", "4399", "Fleur", "", "", "WHITE WIDOW V3", "2", ""],
             ["A11.nt", "2g Gorilla", "1", "4400", "Fleur", "", "", "GORILLA GLUE", "2", ""],   # the team's short name
             ["A12.BW", "4 grammes de WENEED - TOAD VENOM", "1", "4470", "Fleur", "", "AAAA+", "WENEED | TOAD VENOM", "4", ""],
             ["A12.BP", "2 gramme de SUPREME 50%", "1", "2125", "Résine", "", "CBD", "SUPREME 50%", "2", ""],
             ["B21🎁", "SMALL BUD OG - 30 grammes grammes", "1", "4450", "Fleur", "2", "CBD Small", "SMALL BUD OG", "30", ""],
             ["A13", "WeNeed | TARMAC - 1 gramme", "1", "4472", "AAAA+", "2", "CBD hydro", "WENEED - TARMAC", "1", ""],
             ["A14", "NOUVELLE FLEUR - 10 grammes", "1", "#N/A", "#N/A", "", "", "#N/A", "#N/A", ""],
             ["A15", "GRINDER CBDOO 420", "1", "", "", "", "", "GRINDER CBDOO 420", "", ""]]
    out, warnings = lb.apply_sav(sains, {}, {}, lambda: lus.append(1) or {})
    assert warnings == [] and lus == [] and sorted(map(tuple, out)) == sorted(map(tuple, sains))


def test_the_journal_says_what_was_dropped_on_its_orders_line_only():
    rows = lb.journal_rows("2026-10-09 08:16", "orders.xlsx", {"458679", "458680"}, {"458679": "A13", "458680": "A14"},
                           [], "OK", "fichier écrit", {"458679": ["commande 458679 (A13) : doublon retiré"]})
    assert [r[6] for r in rows] == ["fichier écrit | commande 458679 (A13) : doublon retiré", "fichier écrit"]
