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
    header, labels, problems = lb.build_labels(REPORT, KDO, lb.parse_boxes(BOXES))
    assert header[:10] == HEADER and problems == []
    assert [(l[0], l[7], l[2], l[3]) for l in labels] == [
        ("A12🎁", "OLIVETTE AMNESIA", "1", "2113"),   # Résines first
        ("A11.nt", "BIG BUDDHA CHEESE", "1", "4401"),  # the gift bag: fleur CBD
        ("A11", "SMALL BUD SHIVA HAZE", "1", "4430"),  # Small bud after CBD
        ("A13.BP", "BOX PARTAGE", "2", ""),            # the box's own label, at the end
        ("A13.BP", "SUPREME 50%", "2", "2125"),        # its bags in ContenuBox order, box quantity
        ("A13.BP", "CHEESY ICEOLATOR", "2", "2124"),
    ]


def test_the_teams_own_export_etiquette_is_rebuilt():
    # Rows copied from the team's EXPORT ÉTIQUETTE of 2026-09-14 (products and bins only): boxes
    # come last in ContenuBox order (not the report's), a box's own label keeps its catalogue
    # row, and "BOX DECOUVERTE WENEED 20G" is the catalogue's column B name for "BOX WENEED 20g".
    # The bags are in Lukas's 2026-09-30 order: the gift (no type 2) takes LIFTER USA's hydro
    # and sorts after its 1 g by grammage; LIFTER before SOLERO by variety.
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
        ["B37", "LIFTER USA - 1 gramme", "1", "4475", "Fleur", "2", "CBD hydro", "LIFTER USA", "1", ""],
        ["A25.nt", "2g Lifter USA", "1", "4475", "Fleur", "", "", "LIFTER USA", "2", ""],
        ["C38", "WeNeed | SOLERO CREAM - 4 grammes", "1", "4473", "Fleur", "2", "CBD hydro",
         "WeNeed | SOLERO CREAM", "4", ""],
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
    _, labels, problems = lb.build_labels(report, [], {})
    assert problems == []
    assert [(l[7], l[8]) for l in labels] == [
        ("HASH 1", "1"), ("HASH 2", "10"), ("FLEUR CBD 1", "1"), ("FLEUR CBD 1", "4"),
        ("FLEUR CBD 1", "10"), ("FLEUR CBD 2", "20")]


def test_a_missing_batch_or_category_blocks_and_names_the_bag():
    report = REPORT[:3] + [["A14", "APOLLO 11 - 3 grammes", "1", "", "#N/A", "", "#N/A", "APOLLO 11", "3"]]
    _, _, problems = lb.build_labels(report, [["#N/A"]], {})
    assert problems == ["A14 « APOLLO 11 - 3 grammes » : batch, catégorie manquant."]


def test_a_box_missing_from_contenubox_blocks():
    report = [HEADER, ["A15", "BOX HIVER", "1", "", "#N/A", "", "", "BOX HIVER", ""]]
    _, labels, problems = lb.build_labels(report, [], lb.parse_boxes(BOXES))
    assert labels == [] and "BOX HIVER" in problems[0]


def test_an_unknown_box_without_the_box_prefix_is_still_blocked():
    # Not in ContenuBox and not named "BOX ..."/"PACK ...": the sheet finds no batch for it
    # in "Base de donnée produit", so the missing-value check stops it instead of printing
    # one label for a whole box.
    report = [HEADER, ["A16", "COFFRET NOEL", "1", "", "#N/A", "", "#N/A", "COFFRET NOEL", ""]]
    _, _, problems = lb.build_labels(report, [], lb.parse_boxes(BOXES))
    assert problems == ["A16 « COFFRET NOEL » : batch, catégorie, poids manquant."]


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
    assert result["problems"] == [] and len(result["labels"]) == 6  # the box's own label too


def test_from_sheet_reads_the_teams_paste_and_never_writes():
    T = lb.TABS
    export = [pad44(["Order Number"])] + [pad44([n]) for n in (453615, 453614, 453613)]
    state = {T["active_bins"]: ACTIVE, T["report"]: REPORT, T["kdo"]: KDO, T["boxes"]: BOXES,
             T["order_bins"]: ORDER_BINS, T["paste"]: export, T["first_bin"]: [["a11"]]}
    sheet = FakeSheet(state, state)
    result = lb.from_sheet(sheet)
    assert sheet.calls == [] and result["problems"] == [] and len(result["labels"]) == 6
    with pytest.raises(lb.LabelError, match="vide"):
        lb.from_sheet(FakeSheet({**state, T["paste"]: []}, {}))


def test_an_order_the_sheet_did_not_bin_blocks():
    T = lb.TABS
    state = {T["active_bins"]: ACTIVE, T["report"]: REPORT, T["kdo"]: KDO, T["boxes"]: BOXES,
             T["order_bins"]: ORDER_BINS[:2]}
    export = [pad44(["Order Number"])] + [pad44([n]) for n in (453615, 453614, 453613)]
    result = lb.run(FakeSheet(state, state), export, "A11", wait=_no_wait(iter(range(100))))
    assert result["problems"] == ["commande(s) sans bac dans la feuille : 453613."]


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
    assert rows[4][:4] == ("A13.BP", "BOX PARTAGE", 2, None)
    assert rows[6][:4] == ("A13.BP", "2 grammes de CHEESY ICEOLATOR", 2, 2124)


def test_version_a_never_makes_an_order_twice(tmp_path):
    memo = tmp_path / "etiquettes_imprimees.json"
    assert lb.load_printed(memo) == {"commandes": {}, "dernier_bac": ""}
    export = [pad44(["Order Number"])] + [pad44([n, x]) for n, x in
                                          ((453615, "a"), (453615, "b"), (453614, "c"))]
    lb.mark_printed(memo, {"453615"}, "A12", "2026-09-25 09:14")
    left = lb.drop_printed(export, lb.load_printed(memo)["commandes"])
    assert left[0][0] == "Order Number" and [r[1] for r in left[1:]] == ["c"]
    assert lb.load_printed(memo)["dernier_bac"] == "A12"
    memo.write_text("{broken", encoding="utf-8")   # never read a broken memo as "nothing printed"
    with pytest.raises(lb.LabelError, match="illisible"):
        lb.load_printed(memo)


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
    problems, warnings = lb.check_website(export, site, [{"number": "4"}, {"number": "1"}], done={"5"})
    assert problems == ["commande 2 : le site dit 1 x WZ3, l'export dit 2 x WZ3.",
                        "commande 3 est « annulée » sur le site : la retirer de l'export, puis refaire l'export."]
    assert warnings == ["1 commande(s) « En cours » sur le site ne sont pas dans cet export : 4."]
    site[1]["refunds"] = [{"id": 9}]   # a partial refund only warns
    problems, warnings = lb.check_website(export[:4], site[:2])
    assert problems == [] and "commande 2" in warnings[0]


def test_picking_list_splits_postes_and_drops_bad_carriers():
    rows = [["Titre", "N°", "", "Q", "Emplacement", "N° order", "Nom"],
            ["Total", "", "", "", "", "", "", "", "", "", "", "", "0"],
            ["Chronopost", "1", "A11-1", "1", "A11", "1", "X"],
            ["GLS", "2", "B03-2", "1", "B03", "2", "Y"],
            ["#REF!", "3", "", "1", "A12", "3", "Z"],
            ["Shipping Method Title", "", "", "", "A13", "", ""],
            ["Colissimo", "4", "", "1", "", "4", "no bin"]]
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
    assert lb.sav_lines("Ajouter KDO1: 2g Lifter USA;") == []            # the team's gifts: the sheet's
    assert lb.sav_lines("pouvez-vous ajouter un petit mot svp") == []    # mid-sentence: the customer
    assert lb.sav_lines(None) == [] and lb.sav_lines("") == []
    assert lb.product_key("WeNeed | TARMAC") == lb.product_key("WENEED - TARMAC") == lb.product_key("weneed – Tarmac")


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
    out, problems, warnings = lb.apply_sav(labels, notes, bins, lambda: BASE)
    assert problems == [] and warnings == []
    # sorted like every label (category, variety, grams); the box of A13 is gone whole
    assert [(l[0], l[7], l[2], l[3], l[8]) for l in out] == [
        ("A12", "AMNESIA HAZE", "1", "4400", "20"),     # another order's bag: untouched
        ("A11", "SEED WEED", "1", "4400", "10"),        # 2, then one removed
        ("A11", "WHITE WIDOW V3", "1", "4471", "10")]   # added, from the product base
    added = out[2]
    assert added[1] == "WHITE WIDOW V3 - 10 grammes" and added[4:7] == ["Fleur", "2", "CBD"] and added[9] == ""


def test_what_the_note_cannot_do_is_said_and_prints_nothing_extra():
    labels = [_bag("A11", "SEED WEED", "10")]
    calls = []

    def base():
        calls.append(1)
        return BASE

    notes = {"1": "Retirer 20 g AMNESIA HAZE.", "2": "Retirer Grinder.", "3": "Echantillon resine weneed."}
    out, problems, warnings = lb.apply_sav(labels, notes, {"1": "A11", "2": "A11", "3": "A11"}, base)
    assert out == labels and problems == [] and calls == []   # nothing added: the base is not read
    assert warnings == ["commande 1 : la note dit « Retirer 20 g AMNESIA HAZE », mais ce sachet "
                        "n'est pas dans la commande.",
                        # a hand-written note seen on the shop (457770): said, never guessed
                        "commande 3 : la note dit « Echantillon resine weneed », sans grammage : "
                        "pas d'étiquette, à faire à la main."]
    out, problems, warnings = lb.apply_sav(labels, {"1": "Ajouter 4 g INCONNUE KUSH."}, {"1": "A11"}, base)
    assert out == labels and "absent de la base produit" in warnings[0] and calls == [1]
    # a product in the base without its batch: blocks, like any label with a hole in it
    trou = {lb.product_key("WHITE WIDOW V3"): ["", "2", "Fleur", "CBD", "WHITE WIDOW V3", ""]}
    _, problems, _ = lb.apply_sav(labels, {"1": "Ajouter 10 g WHITE WIDOW V3."}, {"1": "A11"}, lambda: trou)
    assert problems and "batch" in problems[0]
    # an order with no bin (not in this paste) is left alone
    assert lb.apply_sav(labels, {"9": "Ajouter 10 g WHITE WIDOW V3."}, {}, base)[0] == labels
    _, problems, _ = lb.apply_sav(labels, {"1": "Ajouter 10 g WHITE WIDOW V3."}, {"1": "A11"},
                                  lambda: (_ for _ in ()).throw(lb.LabelError("onglet absent")))
    assert "base produit est illisible" in problems[0]


def test_the_notes_come_from_the_exports_customer_note_column():
    export = [["Order Number", "Order Status", "Order Date", "Customer Note"],
              ["453615", "processing", "", "Ajouter 10 g WHITE WIDOW V3."],
              ["453615", "processing", "", ""], ["453614", "processing", "", ""]]
    assert lb.order_notes(export) == {"453615": "Ajouter 10 g WHITE WIDOW V3."}
