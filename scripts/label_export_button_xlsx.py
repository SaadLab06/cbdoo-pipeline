"""PROCESS CBDOO.docx section 8 (doypack label export) turned into one button: who does what.

Only that section. Tab 1 is the same grid as the expedition workbook: the document's steps
across, who does what down. Tab 2 is what is still missing, tab 3 what the sheet and the
document already give. Every tab name quoted here is copied from
"🛠️ - Préparation Commande - Template - Version OK" (read 2026-09-14).

    python scripts/label_export_button_xlsx.py

Writes ../xlsx/CBDOO_Label_Export_Button.xlsx relative to this file.
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

# ponytail: same look as yesterday's workbook, so borrow its helpers instead of copying them
from expedition_swimlane_xlsx import (HEAD, IDLE, SIDE, row_height, setup_print, styled,
                                      tables_sheet, title)

OUT = Path(__file__).resolve().parent.parent / "xlsx" / "CBDOO_Label_Export_Button.xlsx"
SHEET = "\"🛠️ - Préparation Commande - Template - Version OK\""

STEPS = ["Step 1. Export orders (WordPress)", "Step 2. Copy in Excel", "Step 3. Google Sheet",
         "Step 4. EXPORT ÉTIQUETTE", "Step 4.b Boxes", "Step 4.b Gifts and order notes",
         "Final check", "Step 5. Print (Zebra)", "Step 6. Sort the labels", "Step 7. Bugs",
         "Added: QR code on the bins"]

PROCESS = [
    ("Today", "Done by hand", [
        "On the production PC, open WordPress (password in Annexe 1, it can be slow). "
        "WooCommerce > Commandes. Find the \"En cours\" orders not exported yet (\"État "
        "d'export\" = \"-\"). Actions groupées > Exporter en XLSX > Appliquer. An Excel file "
        "downloads.",
        "Open the downloaded file. Ctrl+A, Ctrl+C.",
        f"Open {SHEET}. Type the first active bin (e.g. A11) in \"Paramètre - 1er bac à "
        "définir\". Paste into \"Commande du jour - export commande\" (Ctrl+Maj+V). Adjust "
        "the active bins in \"Technical - BACS OK\" if needed. Check \"Report - Liste "
        "etiquettes\" has no empty cell (the Apollo 11 case): a missing Batch or type is "
        "fixed in the \"Base de Donnée\". Then Ctrl+A, Ctrl+C.",
        "Open EXPORT ÉTIQUETTE on the production PC desktop. Delete the old list, paste, "
        "delete row 2. Text longer than column G does not print.",
        "Find the box in \"ContenuBox - pour étiquettes\", copy its lines from column B (one "
        "line per variety), paste them into "
        "EXPORT ÉTIQUETTE. Type the number of boxes in column C and the bin with the box "
        "suffix in column A (A38.s, B25.d).",
        "Copy the day's lines from \"Report - Liste etiquettes - KDO notes commande\", check "
        "them against \"Report - Cadeaux & Suivi - ok\", paste them into EXPORT ÉTIQUETTE in "
        "the right place (type 1, then type 2, then batch).",
        "Read every row: no empty cell, weight, variety and bin make sense, text fits in "
        "column G. Delete incomplete or useless rows.",
        "Open the ZDesigner file \"export étiquettes automatique\". Ctrl+P, printer "
        "\"ZDesigner Étiquettes CBDOO\", speed 3 to 6, contrast 30, \"Imprimer toutes les "
        "étiquettes (illimité)\" ticked. Print.",
        "Sort the printed labels by category (flowers, resins, oils...) into the trays on "
        "the right of the production PC.",
        "The section is empty in the document. Lukas: the old export bugs are fixed.",
        "Not in the document. Each bin already has its own QR label (A11, A12...), printed "
        "once. It carries only the bin code, never an order.",
    ]),
    ("With the button", "What happens instead", [
        "Nothing to do. The button asks WooCommerce for the \"En cours\" orders it has not "
        "printed yet.",
        "Gone.",
        "Gone. The button gives bins exactly like the sheet: orders sorted by shipping "
        "method then order number, each new order takes the next ticked bin. It suggests "
        "the first bin: press Enter to accept, or type another.",
        "Gone. Labels go straight to the Zebra: no Excel file, no row 2 to delete. The "
        "column G rule becomes a check: a name too long for the label is shown on screen "
        "before anything prints.",
        "Gone. A box becomes one label per bag inside it, with the box initials after the "
        "bin (A38.s), times the number of boxes.",
        "Gone. Gift lines (🎁) print with the rest, 🎁 on the bin. The gift written in the "
        "order note (\"KDO1: 2g BIG BUDDHA CHEESE\") becomes one more label with its batch "
        "and the order's bin. The check against \"Report - Cadeaux & Suivi - ok\" becomes: "
        "an order note mentioning KDO that the button cannot read stops the print.",
        "Done by the button. If a bag has no batch, no type or no size, a name is too long, "
        "a KDO note cannot be read, or there are more orders than active bins, NOTHING "
        "prints and the screen says exactly what to fix (a missing batch or type is fixed in "
        "the \"Base de Donnée\", as step 3 says). Useless rows, like a box's own title line, "
        "are never produced.",
        "Done by the button. Always to \"ZDesigner Étiquettes CBDOO\", all labels. Speed and "
        "contrast are inside the label, nothing to set.",
        "The pile comes out already sorted by type 1 (flowers, resins, oils...), then type 2, "
        "then batch, like \"Report - Liste etiquettes\". Labels go into the trays as today.",
        "Plain French messages on screen: printer not answering, product missing from "
        "SUIVI STOCK, not enough active bins.",
        "The button gives the packing station the day's list: which order is in which bin. "
        "At the packing bench, scanning the bin's QR opens that order. The doypack label "
        "shows the same bin code, so bag, bin and QR always match.",
    ]),
    ("Operator (production PC)", "Does", [
        "Clicks the button once.",
        "",
        "Presses Enter to accept the first active bin (or types another). Adjusts "
        "\"Technical - BACS OK\" if needed, like today.",
        "", "", "",
        "If the screen refuses: fixes what it names (a batch or type goes in SUIVI STOCK, "
        "which feeds the \"Base de Donnée\"), clicks again.",
        "Nothing. Watches the labels come out.",
        "Puts the labels in the trays.",
        "Reads the message and does what it says.",
        "Nothing new. Later, at the packing bench, the worker scans the bin's QR.",
    ]),
    ("Stock / sheet keeper", "Keeps doing, as today", [
        "", "",
        "",
        "",
        "Keeps \"ContenuBox\" up to date. A new box = one new row, no formula to change.",
        "Keeps \"Paramètrage - Cadeaux\" set: gift type, maximum, tiers.",
        "Keeps batch and type up to date in SUIVI STOCK, like today.",
        "", "", "",
        "Keeps the bin codes in \"Technical - BACS OK\" the same as on the QR labels.",
    ]),
    ("Lukas", "Gives or decides", [
        "Done: \"État d'export\" only changes when labels are printed, nothing else uses it.",
        "",
        "Which Google email should the button use to read the sheet?",
        "From the production PC desktop: EXPORT ÉTIQUETTE.xlsx and the ZDesigner file "
        "\"export étiquettes automatique\".",
        "", "", "",
        "",
        "", "",
        "Done: the QR labels are on the bins.",
    ]),
    ("Saad", "Builds", [
        "The order pull, with the read-only WooCommerce key that already exists.",
        "",
        "The sheet's bin rule. Reading the sheet with the email Lukas gives.",
        "The label layout copied from the ZDesigner file, the longest name that fits (the "
        "column G rule), one test print.",
        "Split the box text (\"2 grammes de SMALL BUD EXTRA\") into bags, batch for each, box "
        "initials after the bin.",
        "Read \"KDO1:\" from the order note, stop on a KDO note it cannot read. Cap 🎁 lines "
        "at \"Quantité offerte maximum\".",
        "The refusal checks and their messages.",
        "Sending to the Zebra from the production PC.",
        "The sort: type 1, type 2, batch, product.",
        "Write section 7: every message and what to do.",
        "Send the button's order > bin list to the packing station, so it uses the same "
        "bins instead of choosing its own.",
    ]),
    ("Button needs", "Data, and where it comes from", [
        "WooCommerce: order number, shipping method, item name, quantity, grammage, order "
        "note, cart total.",
        "",
        "Préparation Commande: \"Technical - BACS OK\" (active bins) and \"Paramètre - 1er "
        "bac à définir\" (first bin).",
        "The layout inside the ZDesigner file.",
        "Préparation Commande: \"ContenuBox\" (box name > what is inside). Box initials: the "
        "rule written in the document.",
        "Préparation Commande: \"Paramètrage - Cadeaux\" (today \"2 grammes achetés = 1 "
        "offert\", maximum 15 g; or tiers by cart total). WooCommerce: 🎁 lines and the "
        "\"KDO1:\" order note.",
        "Préparation Commande: \"Base de donnée produit\" (already pulled from SUIVI STOCK): "
        "name, batch, type 1, type 2.",
        "The printer already installed on the PC, \"ZDesigner Étiquettes CBDOO\" (USB or "
        "network makes no difference).",
        "Type 1 and type 2, from \"Base de donnée produit\".",
        "",
        "Nothing new: the bin codes in \"Technical - BACS OK\" (A01, A11...) are the codes on "
        "the QR labels.",
    ]),
]

NOTES = [
    "Only section 8 of PROCESS CBDOO (label export). Nothing else in the Google Sheet changes.",
    "The Google Sheet and SUIVI STOCK stay. The button only reads them, it never writes.",
    "Before printing for real: one week where the button writes its list to a file, compared "
    "every morning with \"Report - Liste etiquettes\".",
]

MISSING = [
    ("In order",
     ["#", "Who", "What exactly", "Why", "For step", "Status"],
     [
        ["1", "Lukas", "Which Google email should the button use to read the sheet?",
         "The button reads the live sheet every morning. Nothing is changed on the sheet. "
         "SUIVI STOCK needs nothing: batches already come through \"Base de donnée produit\".",
         "3, 4.b, Final check", "Open"],
        ["2", "Saad", "Connect the button to the sheet with that email, read only.",
         "After 1.", "3, 4.b, Final check", "Open"],
        ["3", "Lukas", "From the production PC desktop: EXPORT ÉTIQUETTE.xlsx and the "
         "ZDesigner file \"export étiquettes automatique\".",
         "The label layout and the label size exist only there. Not in any file received.",
         "4, 5", "Open"],
        ["4", "Lukas", "Is the Zebra on USB or on network?",
         "Not needed: the button prints through the printer already installed on the PC "
         "(\"ZDesigner Étiquettes CBDOO\"), whichever cable it uses.", "5", "Not needed"],
        ["5", "Lukas", "Does anyone use the \"État d'export\" column for something else?",
         "Answered: no, it only changes when the labels are printed. The button remembers "
         "what it printed and never writes to the shop.", "1", "Done"],
        ["6", "Lukas", "Are the QR labels already on the bins?",
         "Answered: yes, they are stuck on the bins.", "QR (added)", "Done"],
        ["7", "Saad", "Bin rule, boxes, gifts, refusal checks, sort.",
         "Everything needed is already in the sheet and the document (tab 3).",
         "3, 4.b, Final check, 6", "Open"],
        ["8", "Saad", "Send the button's order > bin list to the packing station.",
         "Today the station picks bins by itself. It must use the same bins as the labels, "
         "or scanning A11 opens the wrong order.", "QR (added)", "Open"],
        ["9", "Saad", "Label layout identical to today, one test print.", "After 3.",
         "4, 5", "Open"],
        ["10", "Saad", "Write section 7: every message on screen and what to do.",
         "The section is empty today.", "7", "Open"],
        ["11", "Saad + operator", "One-week trial: the button writes its list to a file, "
         "compared every morning with \"Report - Liste etiquettes\".",
         "Proves the button gives the same labels, box initials and gift labels included, "
         "before anyone relies on it.", "All", "Open"],
        ["12", "Lukas", "Go or no go for real printing.", "After 11.", "All", "Open"],
     ]),
]

HAVE = [
    ("Nothing to ask for these",
     ["What", "Where it comes from", "For step"],
     [
        ["The sheet", f"{SHEET}, shared with Saad.", "All"],
        ["Access to the shop", "The read-only WooCommerce key, already set up.", "1"],
        ["Which bin each order gets", "\"Sheet75\" column H from row 4 (row 3 is the header "
         "line and still holds an old lookup): INDEX over \"Technical - liste des bacs\" (the "
         "bins ticked in \"Technical - BACS OK\"), starting at the bin in \"Paramètre - 1er bac "
         "à définir\", plus the order's count in column M. Orders come from the hidden "
         "\"Sheet74\", sorted by shipping method then order number. 🎁 added on gift lines.",
         "3"],
        ["Batch, type 1, type 2", "\"Base de donnée produit\", already pulled from SUIVI "
         "STOCK (rows ticked TRUE). No second share needed.", "Final check"],
        ["What is inside each box", "\"ContenuBox\": 21 boxes and packs, one line per bag "
         "(\"2 grammes de SMALL BUD EXTRA\").", "4.b Boxes"],
        ["Box suffix", "The document: the initials of the box (A38.s = Box Signature, "
         "B25.d = Box Découverte). The trial checks it against what the team types today.",
         "4.b Boxes"],
        ["Gift written in the order note", "\"KDO - Note de commande - Work\": the order note "
         "carries \"KDO1: 2g VARIETY\", split into grams and variety, batch looked up, bin of "
         "the order.", "4.b Gifts"],
        ["Gift lines and their maximum", "🎁 item lines from WooCommerce. \"Paramètrage - "
         "Cadeaux\": \"2 grammes achetés = 1 offert\" with \"Quantité offerte maximum\" 15 g, "
         "or tiers by cart total (under 50 € = 2 g, 50 to 99.99 € = 4 g, 100 to 149.99 € = "
         "8 g, 150 € and more = 12 g).", "4.b Gifts"],
        ["Order of the labels", "\"Report - Liste etiquettes\": type 1, type 2, batch, "
         "product.", "6"],
        ["DDM", "Not needed from the sheet: the DDM column in \"Report - Liste etiquettes\" "
         "is empty in every row. EXPORT ÉTIQUETTE (tab 2, item 3) will confirm.",
         "Final check"],
        ["QR code", "On the BIN, not on the doypack: a permanent label with only the bin code "
         "(A11) in big text and as a QR, printed once on the Zebra (pdf/CBDOO_Bin_Labels_A.pdf, "
         "shelf A). The packing station reads the code and opens the order the button put in "
         "that bin. A QR on each doypack sticker is not used: a sticker put on the wrong bag "
         "would open the wrong order. Already stuck on the bins (Lukas).", "QR (added)"],
        ["\"État d'export\" column", "Only changes when the labels are printed, nothing else "
         "uses it (Lukas). The button remembers what it printed, so it never writes to the "
         "shop. After the switch those orders keep showing \"-\": going back to the manual "
         "export once would print them again.", "1"],
        ["Export bugs", "The old bugs of the export are fixed (Lukas). Section 7 only has to "
         "cover the button's own messages.", "7"],
        ["USB or network cable", "Makes no difference. The Zebra is already installed on the "
         "production PC as \"ZDesigner Étiquettes CBDOO\" (document, step 5), and the button "
         "sends the labels to that printer name.", "5"],
        ["Annexe 1 (WordPress password, \"Box Produit\")", "Not needed: the button uses the "
         "WooCommerce key instead of the WordPress login, and box contents come from "
         "\"ContenuBox\".", "1, 4.b Boxes"],
        ["The #REF! in the download", "Only row 2 of \"Sheet75\" and raw order data in "
         "\"Report - Cadeaux & Suivi\" (order number, carrier, cart total), which the button "
         "takes straight from WooCommerce. So no walk-through with Michal is needed.", "3"],
     ]),
]


def process_sheet(wb):
    ws = wb.active
    ws.title = "1. Process"
    title(ws, "CBDOO doypack labels: from the process document to one button")
    widths = [16, 20] + [30] * len(STEPS)
    head = 3
    for c, text in enumerate(["Who", "What", *STEPS], start=1):
        styled(ws.cell(head, c, text), bold=True, fill=HEAD)
    ws.row_dimensions[head].height = 30
    r = head + 1
    for who, what, cells in PROCESS:
        assert len(cells) == len(STEPS), (who, what)
        styled(ws.cell(r, 1, who), bold=True, fill=SIDE)
        styled(ws.cell(r, 2, what), bold=True, fill=SIDE)
        for c, text in enumerate(cells, start=3):
            styled(ws.cell(r, c, text or None), fill=None if text else IDLE)
        ws.row_dimensions[r].height = row_height([who, what, *cells], widths)
        r += 1
    for i, note in enumerate(NOTES):
        ws.cell(r + 1 + i, 1, note).font = Font(color="333333")
    ws.freeze_panes = ws.cell(head + 1, 3)
    setup_print(ws, widths)


def build() -> Path:
    wb = Workbook()
    process_sheet(wb)
    tables_sheet(wb, "2. Still missing", "What we still need, and from who", MISSING,
                 [6, 16, 60, 50, 18, 10])
    tables_sheet(wb, "3. Already have", "What we already have: nothing to ask", HAVE,
                 [28, 90, 16])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
