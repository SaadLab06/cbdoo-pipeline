"""The expedition table process as a workbook for someone who has never seen the station.

Tab 1 is the grid Lukas asked for: steps across, who does what down. The other tabs
describe every screen top to bottom, with the exact French text it shows and what it
means, then the problems and the vocabulary. The pictures live in their own file,
html/CBDOO_Expedition_Screens.html (scripts/expedition_screens.py): shrunk into Excel
cells they could not be read.

Every quoted on-screen string here is copied from software/web/{view,ship,check}.html.
Same 7 steps as the pictures. Prints landscape.

    python scripts/expedition_swimlane_xlsx.py

Writes ../xlsx/CBDOO_Expedition_Process.xlsx relative to this file.
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

OUT = Path(__file__).resolve().parent.parent / "xlsx" / "CBDOO_Expedition_Process.xlsx"
PICTURES_FILE = "CBDOO_Expedition_Screens.html"

THIN = Side(style="thin", color="999999")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
HEAD = PatternFill("solid", fgColor="D9D9D9")
SIDE = PatternFill("solid", fgColor="EFEFEF")
IDLE = PatternFill("solid", fgColor="F7F7F7")


# --------------------------------------------------------------------------------------
# Tab 1: the process
# --------------------------------------------------------------------------------------

STEPS = ["Before the first parcel", "1. Scan the bin", "2. Bags in the box",
         "3. Other products", "4. Photo", "5. Label, close, sack", "6. COLIS TERMINÉ",
         "7. Double check", "End of the day"]

PROCESS = [
    ("The step", "What happens", [
        "The bench is ready and the screens are switched on.",
        "The worker tells the station which bin they are packing. One bin = one order.",
        "The flower bags go into the box, and each one is ticked off.",
        "The other products of the order go into the box, and each one is ticked off.",
        "A photo of the open box is taken: the proof of what went in.",
        "The box gets its carrier label, is closed and goes into the right carrier sack.",
        "The worker tells the station the parcel is finished.",
        "Catherine checks the photo against the order, from her own desk.",
        "Before the carriers pick up, check every parcel is in its sack.",
    ]),
    ("The step", "Done with", [
        "Laptop, tablet, scanner, foot pedal, camera",
        "Scanner",
        "Hands + laptop screen",
        "Scanner",
        "Foot pedal (or the PHOTO button on the laptop)",
        "Hands",
        "Laptop screen",
        "Catherine's computer",
        "The counter at the bottom of the tablet",
    ]),
    ("The step", "Finished when", [
        "The tablet shows \"Scannez un bac\" and \"en ligne\".",
        "The order is on the tablet.",
        "The counter \"sachets\" is green, for example \"3/3 sachets\".",
        "The counter \"annexes\" is green, or the order has no other products.",
        "The counter \"photo\" says \"oui\" in green.",
        "The box is closed and in its sack.",
        "The tablet is back to \"Scannez un bac\".",
        "Catherine clicked OK (or Corrigé after an Erreur).",
        "Every carrier is full (for example GLS 5/5) and there is no red strip.",
    ]),
    ("Worker", "Does, exactly", [
        "Brings the trolley of filled bins to the bench. Checks there are empty boxes "
        "under the bench, other products on the shelf, and one sack per carrier "
        "(Colissimo, Chronopost, GLS). Nothing to type.",
        "Takes ONE bin from the trolley. Holds the bin's QR label (the label with A01, "
        "A02...) under the scanner until it beeps. Nothing else: the order appears by "
        "itself on the laptop and on the tablet.",
        "Opens a box. Takes ONE bag out of the bin, puts it in the box, then touches that "
        "bag's line on the laptop screen. Same again for "
        "every bag. A line starting with \"2x\" means 2 bags of that kind: put both in, "
        "then touch the line once.",
        "Only if the list \"Produits annexes\" is not empty (otherwise skip this step). "
        "Takes each product from the shelf, holds its barcode under the scanner until it "
        "beeps, puts it in the box.",
        "Leaves the box open on the mat under the camera, bags and products visible, and "
        "presses the foot pedal once.",
        "Sticks the carrier label on by hand, like today. Closes the box. Drops it in the "
        "sack of the carrier shown on the screen (Colissimo, Chronopost or GLS). Then "
        "touches COLIS TERMINÉ.",
        "Puts the empty bin aside, takes the next bin and starts again at step 1.",
        "Nothing, unless a red strip appears at the top of the tablet. Then: takes that "
        "parcel back out of the sack named on the strip, opens it, fixes it, closes it "
        "and tells Catherine.",
        "Looks at the counter at the bottom of the tablet. Each carrier must be full, "
        "for example \"GLS 5/5\", before that carrier takes its sack.",
    ]),
    ("Laptop screen", "Shows", [
        "After a double-click on start-expedition.bat: a small black window (leave it "
        "open, never close it), then the station window \"Poste d'expédition\" with "
        "\"en ligne\" at the top right.",
        "The order appears on the left: \"Commande 48213\", the carrier, the list "
        "\"SACHETS\" (one line per bag, each with an empty square) and the list "
        "\"PRODUITS ANNEXES\". On the right: the camera picture, the button \"PHOTO "
        "(pédale)\" and the button \"COLIS TERMINÉ\" (pale, cannot be touched yet). Under "
        "it in red: what is still missing.",
        "Each touched line goes grey, crossed out, with a green ✓ in its square. The "
        "orange banner at the top counts down: \"1 sachet(s) à mettre : touchez-les "
        "dans la liste une fois dans le colis\".",
        "The scanned product's line goes grey, crossed out, green ✓. Orange banner: "
        "\"Scannez 1 produit(s) annexe(s)\".",
        "Orange banner \"Colis ouvert sur le tapis → PÉDALE\". After the pedal the camera "
        "picture is replaced by the photo just taken.",
        "Green banner \"Étiquette, fermez, dans le sac\". COLIS TERMINÉ turns blue: it "
        "can now be touched.",
        "Everything empties and goes back to \"Scannez un bac\". The list "
        "\"COMPTAGE TRANSPORTEURS\" at the bottom right goes up by 1.",
        "Nothing changes on the laptop.",
        "\"COMPTAGE TRANSPORTEURS\": Total and each carrier, finished / expected, for "
        "example \"Colissimo 25 / 25\".",
    ]),
    ("Tablet", "Big banner at the top (exact text)", [
        "White: \"Scannez un bac\" (Scan a bin). Smaller line: \"Posez le bac sur "
        "l'établi, présentez son QR\" (Put the bin on the bench, show its QR).",
        "Orange: \"3 sachet(s) à mettre\" (3 bags to put in). Smaller line: \"Mettez-les "
        "dans le colis, puis touchez chaque sachet sur l'écran du portable\" (Put them in "
        "the box, then touch each bag on the laptop screen).",
        "Same orange banner, the number goes down at each bag: \"2 sachet(s) à mettre\", "
        "then \"1 sachet(s) à mettre\".",
        "Orange: \"Scannez les produits annexes\" (Scan the other products). Smaller "
        "line: \"1 article(s) sur l'étagère à scanner\" (1 item on the shelf to scan).",
        "Orange: \"PÉDALE\" (PEDAL). Smaller line: \"Colis ouvert sur le tapis, appuyez "
        "sur la pédale\" (Parcel open on the mat, press the pedal).",
        "Green: \"Étiquette + sac\" (Label + sack). Smaller line: \"Collez, fermez, "
        "jetez dans le sac transporteur\" (Stick, close, drop in the carrier sack).",
        "Back to white: \"Scannez un bac\".",
        "Only if Catherine clicked Erreur: a RED STRIP above the banner, white text: "
        "\"ERREUR commande 48213 : sortez-le du sac Colissimo\" (ERROR order 48213: take "
        "it out of the Colissimo sack). It stays until Catherine clicks Corrigé.",
        "White \"Scannez un bac\" and no red strip.",
    ]),
    ("Tablet", "Rest of the screen", [
        "Empty lists (\"aucun\" = none). Footer at the very bottom: \"Aujourd'hui : 0 / 40 "
        "colis\", the carriers, and \"en ligne\" (online). \"hors ligne\" in red = the "
        "laptop is off or not on the same Wi-Fi.",
        "Under the banner, left to right: the bin code in a big box (\"A23\"), "
        "\"Commande 48213\", the carrier in a rounded tag (\"Colissimo\"). Under that, "
        "three counters: \"0/3 sachets\" (red), \"0/1 annexes\" (red, only if the order "
        "has other products), \"non photo\" (red). Then a white card with the lists "
        "\"SACHETS\" and \"PRODUITS ANNEXES\", each line with an empty square.",
        "Each touched bag gets a green ✓, goes grey and is crossed out. The counter "
        "reads \"2/3 sachets\" (red) and turns green at \"3/3 sachets\".",
        "The scanned product gets a green ✓. \"1/1 annexes\" turns green.",
        "Same, still waiting for the photo: \"non photo\" in red.",
        "All counters green (\"oui photo\"), all lines crossed out. The saved photo is "
        "shown under the lists (scroll down to see it).",
        "Everything empties. The footer goes up by 1: \"15 / 40 colis\" and "
        "\"Colissimo 10/25\".",
        "The red strip stays at the very top, whatever parcel is open underneath.",
        "Footer with every carrier full: \"Colissimo 25/25 · Chronopost 10/10 · GLS 5/5\".",
    ]),
    ("Catherine", "Sees and does", [
        "Opens the saved address ending in /check on her own computer. If nothing is "
        "finished yet: \"Rien à contrôler pour le moment.\" (Nothing to check for now.)",
        "", "", "", "", "",
        "Nothing to do: the finished parcel appears on her page by itself, no refresh.",
        "Page \"Contrôle des colis\", \"reste N à contrôler\" (N left to check). Left: the "
        "photo, click it to see it full size. Right: \"Commande 48213\", the carrier, "
        "\"SACHETS\" and \"PRODUITS ANNEXES\". Compares the photo with the lists. Clicks "
        "the green OK (next parcel) or the red Erreur. The buttons stay grey until the "
        "photo is on screen. After an Erreur, once the parcel is fixed, clicks "
        "\"Corrigé\" next to that order at the bottom of her page.",
        "Nothing left to check, and the list \"En erreur\" at the bottom is empty.",
    ]),
    ("Station (automatic)", "Does by itself", [
        "Knows which order is in which bin.",
        "Finds the order in that bin. If the bin has no order, shows a red message "
        "instead.",
        "Saves each tick at once. If the laptop restarts, scan the bin again: the ticks "
        "are still there.",
        "Ticks a product only if it belongs to THIS order. Any other code: red message.",
        "Saves the photo on the laptop, named with the order number. Nothing is sent to "
        "the internet.",
        "Nothing. No label is printed in this version (the shipping label comes in v2).",
        "Checks: every bag touched, every other product scanned, photo taken. If "
        "something is missing it refuses and says what. If complete: parcel finished, "
        "bin freed for another order, counter +1, parcel sent to Catherine's page.",
        "Keeps Catherine's OK or Erreur for each parcel. A parcel waits up to 7 days "
        "for her check.",
        "Nothing.",
    ]),
    ("If something goes wrong", "What you see, what to do", [
        "Tablet says \"hors ligne\": wake the laptop, check it is on the same Wi-Fi. "
        "Laptop says \"Caméra indisponible\": close the station window and start again "
        "with start-expedition.bat.",
        "Nothing happens after the scan: click once in the station window and scan "
        "again. A red box appears: that bin has no order in the station, check the label.",
        "Red banner \"Taille inconnue\" on the tablet: the shop did not give the size of "
        "a bag, check the order before packing it.",
        "The scan does not tick anything and a red box appears: that product is not in "
        "this order. Check it is the right product.",
        "Nothing happens with the pedal: use the \"PHOTO (pédale)\" button on the laptop "
        "and tell me. Red box \"Scannez un bac d'abord\": no bin is open, scan the bin "
        "first.",
        "COLIS TERMINÉ stays pale: something is missing. The red text under the button "
        "says what, for example \"pas de photo du colis\" (no photo of the parcel).",
        "",
        "Catherine sees \"Photo introuvable sur le portable\": the photo is missing, she "
        "clicks Erreur so the parcel is checked by hand.",
        "A carrier is not full, for example \"GLS 4/5\": one GLS order is not finished, "
        "its bin is still waiting.",
    ]),
]


# --------------------------------------------------------------------------------------
# Tabs 2-6
# --------------------------------------------------------------------------------------

TABLET = [
    ("The tablet screen, from top to bottom",
     ["Position", "What it is", "What it looks like", "Example on screen", "What it means"],
     [
        ["1 (only sometimes)", "Red strip", "Full-width red bar, white bold text, above "
         "everything", "ERREUR commande 48213 : sortez-le du sac Colissimo",
         "Catherine found a problem with a parcel that is already in a sack. One strip "
         "per order."],
        ["2", "Banner", "The biggest text on the screen, full width. White, orange or "
         "green background, with a smaller line under it",
         "3 sachet(s) à mettre\nMettez-les dans le colis, puis touchez chaque sachet sur l'écran du portable",
         "What to do now. It changes by itself at every step (next table)."],
        ["3", "Bin, order, carrier", "One line: the bin code in a big box on the left, "
         "the order number next to it, the carrier in a rounded tag on the right",
         "A23   Commande 48213   Colissimo",
         "Which bin is open, which order it is, which sack it goes in."],
        ["4", "Counters", "Small boxes: red while not done, green when done",
         "0/3 sachets   0/1 annexes   non photo",
         "Bags ticked / bags in the order. Other products scanned / total (only if the "
         "order has some). Photo taken: oui (yes) or non (no)."],
        ["5 (only sometimes)", "Red box", "Red box, bold text",
         "À PRÉPARER À LA MAIN : 1x Gelato, taille inconnue",
         "The shop did not give the size of this bag. Check the order before packing."],
        ["6 (only sometimes)", "Orange box", "Orange box",
         "+ 1x 100 g Gelato from the XL zone",
         "A big bag (50, 100 or 200 g). It is not in the list below but goes in the "
         "parcel too."],
        ["7", "The lists", "White card with two lists. Each line has a square: empty = "
         "to do; green ✓ with the text crossed out = done",
         "SACHETS\nGelato, 5 g\n2x Amnesia Haze, 10 g\nPRODUITS ANNEXES\nHUILE-10ML ×1",
         "Everything the ORDER contains. \"2x\" = two bags of that kind on one line. "
         "\"aucun\" = none."],
        ["8 (after the pedal)", "Photo", "Title \"Photo enregistrée\" and the photo, "
         "under the lists (scroll down)", "Photo enregistrée",
         "The photo the pedal just took, so the worker sees it came out right."],
        ["9", "Footer", "Thin bar at the very bottom",
         "Aujourd'hui : 14 / 40 colis   Colissimo 9/25 · Chronopost 3/10 · GLS 2/5   "
         "en ligne",
         "Parcels finished today / orders exported for today, then the same per "
         "carrier. \"en ligne\" = connected to the laptop."],
     ]),
    ("Every banner the tablet can show",
     ["When", "Banner (big text, colour)", "Smaller line under it", "In English",
      "What the worker does"],
     [
        ["Between two parcels", "Scannez un bac (white)",
         "Posez le bac sur l'établi, présentez son QR",
         "Scan a bin. Put the bin on the bench, show its QR.",
         "Takes the next bin and scans its label."],
        ["A bin is open, bags still to go in",
         "3 sachet(s) à mettre (orange). The number goes down at each bag.",
         "Mettez-les dans le colis, puis touchez chaque sachet sur l'écran du portable",
         "3 bags to put in. Put them in the box, then touch each bag on the laptop screen.",
         "Puts a bag in the box, touches its line on the laptop, until none are left."],
        ["All bags in, other products not scanned", "Scannez les produits annexes "
         "(orange)", "1 article(s) sur l'étagère à scanner",
         "Scan the other products. 1 item on the shelf to scan.",
         "Takes the product from the shelf, scans it, puts it in the box."],
        ["Everything in, no photo yet", "PÉDALE (orange)",
         "Colis ouvert sur le tapis, appuyez sur la pédale",
         "PEDAL. Parcel open on the mat, press the pedal.",
         "Leaves the box open on the mat, presses the pedal once."],
        ["Everything done", "Étiquette + sac (green)",
         "Collez, fermez, jetez dans le sac transporteur",
         "Label + sack. Stick, close, drop in the carrier sack.",
         "Label on by hand, closes, drops in the sack, then touches COLIS TERMINÉ on "
         "the laptop."],
        ["A bag in the order has no size", "Taille inconnue (red)",
         "1 sachet(s) sans poids lisible: vérifiez la commande",
         "Unknown size. 1 bag with no readable weight: check the order.",
         "Checks the order before packing that bag."],
        ["Just switched on", "Connexion… (white)", "",
         "Connecting.", "Waits a few seconds. If it stays, checks the laptop is on."],
     ]),
    ("Other things that can appear on the tablet",
     ["What", "What it looks like", "Example on screen", "What it means", "What to do"],
     [
        ["Red strip at the very top", "Red bar, white text",
         "ERREUR commande 48213 : sortez-le du sac Colissimo",
         "Catherine clicked Erreur on this order.",
         "Take that parcel out of the Colissimo sack, fix it, tell Catherine. The strip "
         "goes away when she clicks Corrigé."],
        ["Offline", "\"hors ligne\" in red, bottom right", "hors ligne",
         "The tablet cannot reach the laptop.",
         "Check the laptop is on, awake and on the same Wi-Fi. The tablet reconnects "
         "by itself."],
        ["The tablet went to sleep", "Black screen", "",
         "Normal: it is only a screen.",
         "Touch it to wake it. It updates by itself straight away."],
     ]),
]

LAPTOP = [
    ("The laptop screen, from top to bottom",
     ["Position", "What it is", "What it looks like", "Example on screen", "What it is for"],
     [
        ["1", "Top bar", "Thin white bar", "Poste d'expédition   ...   en ligne",
         "Name of the station, and whether it is connected (\"hors ligne, "
         "reconnexion…\" if not)."],
        ["2 (only sometimes)", "Red box", "Red box across the top",
         "Scannez un bac d'abord",
         "An action was refused. The text says why."],
        ["3", "Banner", "One coloured line across the page (white, orange or green)",
         "2 sachet(s) à mettre : touchez-les dans la liste une fois dans le colis",
         "The next step, same as the tablet in shorter words."],
        ["4", "Card \"BAC\" (left)", "Big order number, carrier under it",
         "Commande 48213\nColissimo", "Which order is open."],
        ["5 (only sometimes)", "Orange box", "Orange box inside the left card",
         "+ 1x 100 g Gelato from the XL zone",
         "A big bag to add, not in the list."],
        ["6", "List \"SACHETS\"", "One line per bag with a square. A touched line "
         "flashes orange, then is crossed out with a green ✓",
         "Gelato, 5 g", "THE place to touch: touch a line once that bag is in the box."],
        ["7", "List \"PRODUITS ANNEXES\"", "Same look, but the lines tick themselves "
         "when the product is scanned", "HUILE-10ML ×1", "Nothing to touch: scan."],
        ["8", "Card \"PHOTO COLIS\" (right)", "Live camera picture",
         "(the mat, seen from above)",
         "What the camera sees. After the pedal it shows the photo taken."],
        ["9", "Button \"PHOTO (pédale)\"", "White button", "PHOTO (pédale)",
         "Same as pressing the foot pedal."],
        ["10", "Button \"COLIS TERMINÉ\"", "Blue button, pale until everything is done",
         "COLIS TERMINÉ", "Touch it once the parcel is closed and in its sack."],
        ["11", "Red text under the button", "Small red text",
         "1 sachet(s) non coché(s) · pas de photo du colis",
         "What is still missing: a bag not touched, a product not scanned, or no photo."],
        ["12", "List \"COMPTAGE TRANSPORTEURS\"", "List at the bottom right",
         "Total 14 / 40\nColissimo 9 / 25\nGLS 2 / 5",
         "Parcels finished today / expected today, in total and per carrier."],
     ]),
    ("Every action at the laptop",
     ["Action", "How", "On the laptop", "On the tablet", "Good to know"],
     [
        ["Scan a bin label", "Hold the bin's QR label under the scanner",
         "The order appears", "The order appears, orange banner",
         "Scanning another bin while a parcel is open switches to that bin. The ticks "
         "already done are kept."],
        ["Touch a bag", "One tap on the line in \"SACHETS\"",
         "Line crossed out, green ✓", "Same line ticked, counter goes up",
         "Touch only once the bag is IN the box. \"2x\" line: both bags in, then one "
         "touch."],
        ["Scan another product", "Hold its barcode under the scanner",
         "Line crossed out, green ✓", "Ticked, \"annexes\" counter goes up",
         "Only the products of this order tick."],
        ["Take the photo", "Press the pedal once (or the PHOTO (pédale) button), box "
         "open on the mat", "The photo replaces the live picture",
         "\"oui photo\" in green, photo shown",
         "Pressing again takes a new photo and replaces the old one."],
        ["Finish the parcel", "One tap on COLIS TERMINÉ",
         "Screen empties, counter +1", "Back to \"Scannez un bac\", counter +1",
         "Cannot be touched while something is missing."],
     ]),
]

CATHERINE = [
    ("Catherine's page, from top to bottom",
     ["Position", "What it is", "What it looks like", "Example on screen", "What it means"],
     [
        ["1", "Top bar", "Thin white bar",
         "Contrôle des colis   reste 6 à contrôler   en ligne",
         "Page name, how many finished parcels are left to check, connected or not."],
        ["2 (only sometimes)", "Red box", "Red box", "",
         "Something could not be saved. The text says why."],
        ["3", "Photo (left, big)", "The photo taken at step 4. Click it to open it "
         "full size", "Chargement de la photo…  /  Photo introuvable sur le portable",
         "While it loads: \"Chargement de la photo…\". If the photo is missing: "
         "\"Photo introuvable sur le portable\"."],
        ["4", "The order (right)", "Big order number, carrier, two lists",
         "Commande 48213\nColissimo\nSACHETS: Gelato, 5 g\nPRODUITS ANNEXES: HUILE-10ML ×1",
         "What should be in the photo."],
        ["5", "Buttons", "Green \"OK\", red \"Erreur\"", "OK   Erreur",
         "Grey (cannot be clicked) until the photo is on screen, so no parcel can be "
         "passed without being seen."],
        ["6 (only sometimes)", "List \"En erreur\"", "Card at the bottom, one line per "
         "order with a \"Corrigé\" button",
         "En erreur : colis à ressortir du sac\nCommande 48190, sac GLS   Corrigé",
         "Orders she marked Erreur that are not fixed yet."],
        ["When everything is checked", "Empty page", "Grey text in the middle",
         "Rien à contrôler pour le moment.", "Nothing to check for now."],
     ]),
    ("Every action on Catherine's page",
     ["Action", "How", "On her page", "On the bench tablet", "Good to know"],
     [
        ["Photo matches the order", "Click OK", "The next parcel appears", "Nothing",
         "The oldest finished parcel always comes first."],
        ["Photo does NOT match", "Click Erreur",
         "The order moves to \"En erreur\" at the bottom, the next parcel appears",
         "Red strip: \"ERREUR commande 48213 : sortez-le du sac Colissimo\"",
         "Tell the worker what is wrong, if it is not obvious."],
        ["The parcel has been fixed", "Click \"Corrigé\" next to it in \"En erreur\"",
         "The order leaves the list", "The red strip disappears", ""],
        ["See the photo bigger", "Click the photo", "Opens full size in a new tab",
         "Nothing", ""],
        ["A new parcel is finished at the bench", "Nothing to do",
         "It appears by itself, \"reste N\" goes up", "", "No need to refresh the page."],
     ]),
]

PROBLEMS = [
    ("If something goes wrong",
     ["Problem", "What you see", "Why", "What to do"],
     [
        ["Scanning does nothing", "Nothing changes on the laptop",
         "The scanner did not read, or another window is in front of the station",
         "Click once in the station window, then scan again."],
        ["Red box after scanning a bin", "Red message at the top of the laptop",
         "That bin has no order in the station",
         "Check it is the right bin and its label is the right one."],
        ["Red box after scanning a product", "Red message, nothing ticked",
         "That product is not in this order", "Check it is the right product."],
        ["COLIS TERMINÉ stays pale", "Red text under the button, e.g. \"pas de photo du "
         "colis\"", "A bag not touched, a product not scanned, or no photo",
         "Do what the red text says, then touch COLIS TERMINÉ."],
        ["The pedal does nothing", "No photo appears",
         "The pedal is not sending its signal",
         "Use the \"PHOTO (pédale)\" button on the laptop, and tell me."],
        ["No camera picture", "\"Caméra indisponible\" in the photo card",
         "The station was opened the wrong way, or another program uses the camera",
         "Close the station window, start again with start-expedition.bat."],
        ["The tablet is offline", "\"hors ligne\" in red, bottom right",
         "Laptop off, asleep, or not on the same Wi-Fi",
         "Wake the laptop and check the Wi-Fi. The tablet reconnects by itself."],
        ["Red strip on the tablet", "\"ERREUR commande 48213 : sortez-le du sac "
         "Colissimo\"", "Catherine found a problem with that parcel",
         "Take it out of the sack, fix it, tell Catherine. She clicks Corrigé."],
        ["Red banner \"Taille inconnue\"", "On the tablet",
         "The shop did not give the size of a bag", "Check the order before packing."],
        ["Catherine has no photo", "\"Photo introuvable sur le portable\"",
         "The photo file is missing on the laptop",
         "She clicks Erreur so the parcel is checked by hand."],
        ["Catherine's page does not open", "Browser error page",
         "Wrong address, or the laptop is off",
         "Use the address shown on the check-devices page (it ends in /check)."],
        ["A carrier is not full at pickup", "Footer shows e.g. \"GLS 4/5\"",
         "One order for that carrier is not finished", "Find its bin: it is still waiting."],
     ]),
]

WORDS = [
    ("The French words on the screens",
     ["On screen", "In English", "Where you see it"],
     [
        ["Bac", "Bin", "Tablet, laptop"],
        ["Sachet(s)", "Bag(s) of flower", "Tablet, laptop, Catherine"],
        ["Produits annexes", "Other products (oil, gummies...): everything that is not "
         "a bag of flower", "Tablet, laptop, Catherine"],
        ["Commande", "Order", "Everywhere"],
        ["Colis", "Parcel", "Everywhere"],
        ["Transporteur / sac transporteur", "Carrier / carrier sack", "Tablet, laptop"],
        ["Établi", "Bench", "Tablet"],
        ["Tapis", "Mat (under the camera)", "Tablet, laptop"],
        ["Pédale", "Foot pedal", "Tablet, laptop"],
        ["Étiquette", "Label", "Tablet, laptop"],
        ["COLIS TERMINÉ", "Parcel done (the blue button)", "Laptop"],
        ["non coché(s) / non scanné(s)", "not ticked / not scanned", "Laptop, under COLIS TERMINÉ"],
        ["Comptage transporteurs", "Count per carrier", "Laptop"],
        ["Aujourd'hui", "Today", "Tablet footer"],
        ["Photo enregistrée", "Photo saved", "Tablet"],
        ["Taille inconnue", "Unknown size", "Tablet"],
        ["À préparer à la main", "To prepare by hand", "Tablet"],
        ["aucun", "none", "Empty lists"],
        ["oui / non", "yes / no", "Photo counter"],
        ["en ligne / hors ligne", "online / offline", "Tablet, laptop, Catherine"],
        ["Contrôle des colis", "Parcel check", "Catherine"],
        ["reste N à contrôler", "N left to check", "Catherine"],
        ["Erreur", "Error: the photo does not match the order", "Catherine, tablet"],
        ["Corrigé", "Fixed", "Catherine"],
        ["Rien à contrôler pour le moment", "Nothing to check for now", "Catherine"],
     ]),
]


# --------------------------------------------------------------------------------------
# Writing
# --------------------------------------------------------------------------------------

def row_height(values, widths) -> float:
    """openpyxl cannot autosize, so estimate wrapped lines from text length."""
    lines = 1
    for v, w in zip(values, widths):
        if not isinstance(v, str) or not v:
            continue
        per = max(1, int(w * 1.1))
        lines = max(lines, sum(max(1, -(-len(part) // per)) for part in v.split("\n")))
    return 15 * lines + 6


def styled(cell, *, bold=False, fill=None):
    cell.border, cell.alignment = BOX, WRAP
    if bold:
        cell.font = Font(bold=True)
    if fill:
        cell.fill = fill


def title(ws, text):
    ws["A1"] = text
    ws["A1"].font = Font(bold=True, size=14)


def setup_print(ws, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


#: Columns Lukas asked to drop from every tab (2026-09-13): the pictures file shows it.
DROPPED = {"What it looks like"}


def tables_sheet(wb, name, heading, tables, widths):
    ws = wb.create_sheet(name)
    title(ws, heading)
    r = 3
    for caption, headers, rows in tables:
        assert all(len(x) == len(headers) for x in rows), caption
        keep = [i for i, h in enumerate(headers) if h not in DROPPED]
        headers = [headers[i] for i in keep]
        rows = [[row[i] for i in keep] for row in rows]
        ws.cell(r, 1, caption).font = Font(bold=True, size=12)
        r += 1
        for c, h in enumerate(headers, start=1):
            styled(ws.cell(r, c, h), bold=True, fill=HEAD)
        r += 1
        for values in rows:
            for c, v in enumerate(values, start=1):
                styled(ws.cell(r, c, v or None), bold=(c == 1),
                       fill=SIDE if c == 1 else (None if v else IDLE))
            ws.row_dimensions[r].height = row_height(values, widths)
            r += 1
        r += 1
    setup_print(ws, widths)


def process_sheet(wb):
    ws = wb.active
    ws.title = "1. Process"
    title(ws, "CBDOO expedition table: one parcel, step by step")
    widths = [16, 20] + [30] * len(STEPS)
    head = 3
    styled(ws.cell(head, 1, "Who"), bold=True, fill=HEAD)
    styled(ws.cell(head, 2, "What"), bold=True, fill=HEAD)
    for c, step in enumerate(STEPS, start=3):
        styled(ws.cell(head, c, step), bold=True, fill=HEAD)
    ws.row_dimensions[head].height = 22

    r = head + 1
    groups: dict[str, list[int]] = {}
    for who, what, cells in PROCESS:
        assert len(cells) == len(STEPS), (who, what)
        styled(ws.cell(r, 1, who), bold=True, fill=SIDE)
        styled(ws.cell(r, 2, what), bold=True, fill=SIDE)
        for c, text in enumerate(cells, start=3):
            styled(ws.cell(r, c, text or None), fill=None if text else IDLE)
        ws.row_dimensions[r].height = row_height([who, what, *cells], widths)
        groups.setdefault(who, []).append(r)
        r += 1
    for group in groups.values():           # one "Who" cell per lane, like a swimlane
        if len(group) > 1:
            ws.merge_cells(start_row=group[0], start_column=1, end_row=group[-1], end_column=1)

    notes = [
        "Counter \"15 / 40 colis\": 15 parcels finished today out of 40 orders exported "
        "for today. Same per carrier: Colissimo, Chronopost, GLS.",
        "Other products = anything in the order that is not a bag of flower (oil, "
        "gummies...). They are on the shelf, not in the bin.",
        f"Pictures of the tablet, the laptop and Catherine's page at every step: {PICTURES_FILE}.",
        "Not in this version: the station printing the shipping label. It comes in v2.",
    ]
    for i, note in enumerate(notes):
        ws.cell(r + 1 + i, 1, note).font = Font(color="333333")
    ws.freeze_panes = ws.cell(head + 1, 3)
    setup_print(ws, widths)


def build() -> Path:
    wb = Workbook()
    process_sheet(wb)
    w = [22, 30, 40, 44, 44]
    tables_sheet(wb, "2. Tablet", "The tablet (screen only, nobody touches it)", TABLET, w)
    tables_sheet(wb, "3. Laptop", "The laptop (where the worker touches)", LAPTOP, w)
    tables_sheet(wb, "4. Catherine", "Catherine's page (her own computer, same Wi-Fi)",
                 CATHERINE, w)
    tables_sheet(wb, "5. Problems", "If something goes wrong", PROBLEMS, [26, 34, 40, 50])
    tables_sheet(wb, "6. Words", "The French words on the screens", WORDS, [30, 50, 30])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
