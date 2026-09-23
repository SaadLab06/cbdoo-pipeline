"""The client-facing setup guide for the expedition station.

Same promise as the first version: double-click and click in the browser, nothing to
type, no terminal. Everything that needs a terminal is either removed or marked as
something I do, not something they do.

Writes ../docs/CBDOO_Expedition_Setup_Guide.docx
Run:  python scripts/expedition_setup_docx.py
"""
import os

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "CBDOO_Expedition_Setup_Guide.docx")

BLACK = RGBColor(0, 0, 0)
GREY = RGBColor(0x55, 0x55, 0x55)

d = Document()
for s in d.sections:
    s.left_margin = s.right_margin = Pt(54)


def line(t="", size=10.5, bold=False, after=6, colour=BLACK, italic=False):
    p = d.add_paragraph()
    r = p.add_run(t)
    r.bold = bold
    r.italic = italic
    r.font.size = Pt(size)
    r.font.name = "Calibri"
    r.font.color.rgb = colour
    p.space_after = Pt(after)
    return p


def head(t, size=14):
    p = line(t, size, True, 8)
    p.space_before = Pt(14)
    return p


def bullet(t, size=10.5):
    p = d.add_paragraph(style="List Bullet")
    r = p.add_run(t)
    r.font.size = Pt(size)
    r.font.name = "Calibri"
    r.font.color.rgb = BLACK
    p.space_after = Pt(3)
    return p


title = line("CBDOO Expedition Station", 22, True, 2)
title.alignment = WD_ALIGN_PARAGRAPH.LEFT
line("Setup and testing guide", 13, False, 14, GREY)
line("Everything below is double-click and click-in-the-browser. There is nothing to "
     "type, nothing to install, and no terminal.", 10.5, False, 10)

head("1. Before the laptop: the bin labels")
line("Print the bin label PDF I sent (CBDOO_Bin_Labels_A.pdf) on the Zebra, on its "
     "usual 9.8 x 15 cm labels. Each one holds two bin labels: cut along the thin grey "
     "lines and you get two labels of 8.5 x 6.8 cm, the same size as the ones already "
     "on the bins. 20 pages, 40 labels.")
line("In the print window pick the Zebra, keep the label size at 9.8 x 15 cm, and print "
     "at \"actual size\" (\"taille réelle\"), never \"fit to page\": that would shrink "
     "the labels and the QR codes with them. Print one page first and hold it against "
     "a bin before printing the rest.")
line("Stick each one over the matching code already on the bin: label A01 on the bin "
     "marked A01, and so on. The code stays the same as what's already on your "
     "shelves, the station just uses it too from now on.")
line("We start with shelf A only: 40 bins, A01 to A48. The other shelves come later.")
line("These are printed once and never reprinted. There is no order number and no "
     "product on them on purpose: those change every morning, the bin does not. "
     "Which order is in A01 today lives in the system, not on the plastic.",
     10.5, False, 6, GREY)

head("2. What you're opening")
line("The one zip file I sent is the only thing you need. Unzip it anywhere on the "
     "laptop. Inside you will find a folder called desktop and a file called "
     "cbdoo-station.exe. That's everything.")
line("The first time you double-click anything in this folder, Windows may show a blue "
     "screen: \"Windows protected your PC\". That's normal for a small in-house tool "
     "like this one, it isn't a sign anything is wrong. Click \"More info\", then "
     "\"Run anyway\". You will likely only see it once.")

head("3. Start it")
line("Open the desktop folder and double-click start-expedition.bat.")
line("A small black window flashes up first. Leave it, that's normal, don't close it. "
     "A few seconds later a browser window opens on its own with the station already "
     "loaded. That window is the whole app: no address bar, no tabs, nothing else to "
     "click into.")

head("4. The tablet")
line("The tablet is a screen only. It has no buttons and no devices: it shows the "
     "worker what to do next and what is still missing, so they never have to look "
     "away from the parcel in their hands.")
line("Double-click check-devices.bat in the desktop folder. Near the top it prints the "
     "exact address to open on the tablet, something like http://192.168.1.42:8000/view. "
     "Type that once in the tablet's browser and add it to the home screen.")
line("It has to be the address that page gives you, not localhost. The tablet is a "
     "different machine, so it needs the laptop's address on the network.",
     10.5, False, 6, GREY)
line("If the laptop's address keeps changing, ask whoever manages the router for a "
     "fixed address (a DHCP reservation) for that laptop. Then it never moves again.")

head("5. Test every device once")
line("Still on the check-devices page. It tells you what it actually detected for each "
     "device, which is more useful than what should be plugged in.")
bullet("Scanner: scan any barcode. Text should appear on the page. If nothing appears, "
       "the scanner is not sending an Enter at the end: rescan the suffix barcode from "
       "its manual.")
bullet("Pedal: press it once. It should show F13. If it shows a different key, see "
       "section 8.")
bullet("Camera: the live picture should show in a box on the page, not black. If it is "
       "black, the page was opened at the wrong address: close it and start again from "
       "section 3.")
bullet("Printer: only needed for v2 (the shipping label), so skip it for now if you "
       "like. If you want to set it up anyway, see section 6 below.")
line("Once everything looks right, close this page and go back to the station window "
     "from section 3.")

head("6. Set up the printer")
line("You do not need to do this yet. It is only needed for the shipping label in v2, "
     "once that is switched on, so skip this section for now.", 10.5, False, 8, GREY)
line("The label roll is 98 mm wide by 150 mm tall, not the more common 100 x 150. Order "
     "that exact size when the roll runs low.")
line("Scroll to section 6, \"Imprimante\", on the check-devices page. No command to "
     "type anywhere, just this page:")
bullet("Printer plugged in by USB cable: click its name in the list shown on the page, "
       "then click Enregistrer (Save).")
bullet("Printer on the network or Wi-Fi, with its own IP address and no cable to the "
       "laptop: type it in the box like tcp://192.168.1.50:9100, using your printer's "
       "real IP, then click Enregistrer.")
line("Then click \"Imprimer une etiquette de test\" (Print a test label).")
line("A label should come out within a few seconds. The page has no way to ask the "
     "printer \"did that work?\", so it cannot tell you either way. A label in your "
     "hand is the only proof.")
line("Look at what came out. It should be a label with readable text and a sharp "
     "square QR code. If instead you get a page of computer code printed as text, the "
     "printer is going through a Windows driver that is rewriting it. Pick the printer "
     "from the list on the page rather than any other entry, and print the test again.",
     10.5, False, 6)
line("Nothing printed at all? The only two things that can be wrong here are the "
     "printer name (USB) or the IP address (network). Recheck those and save again.")

head("7. The shipping label, right now")
line("Scanning a bin does not print anything. The worker sticks the carrier label on "
     "the parcel by hand, exactly as today.")
line("The real Colissimo, Chronopost or GLS label can already be read straight out of "
     "WordPress: your shop books every parcel at checkout and the carrier issues the "
     "tracking number there. That reading is built, but it stays switched off for now. "
     "Turning it on is a small change on the website side that I will do with Karol, "
     "once the bench itself has been running for a while. Until then the worker keeps "
     "applying the carrier label by hand.")
line("The station will never book a parcel with the carrier itself. Booking it twice "
     "would mean two tracking numbers and two shipments charged for one order.",
     10.5, False, 6, GREY)

head("8. Only if the pedal isn't showing F13")
line("Download the pedal's own configuration tool: https://pcsensor.com/download/")
line("Double-click it, no install needed. With the pedal plugged in, set it to send "
     "F13 and save. Go back to check-devices.bat and press the pedal again to confirm.")

head("9. How the worker uses it")
line("There is a separate one-page sheet in French to print and pin above the bench. "
     "The short version, so you know what you are looking at:")
bullet("Scan the bin's QR. The order appears on the tablet.")
bullet("Put the bags in the parcel one at a time, tapping each line on the laptop "
       "screen as it goes in.")
bullet("Scan any extra products off the shelf.")
bullet("Press the pedal with the parcel open on the mat. That takes the photo.")
bullet("Stick the carrier label on the parcel by hand.")
bullet("COLIS TERMINE only becomes clickable once every bag is ticked, every extra is "
       "scanned and the photo is taken. The server refuses otherwise, so it cannot be "
       "clicked past.")
line("Bags are tapped rather than scanned because every bag of one order carries the "
     "same QR code: it says which order the bag belongs to, not which bag it is. A "
     "scanner cannot tell a 2 g bag from a 10 g one in the same parcel. A finger can.",
     10.5, False, 6, GREY)
line("The number at the bottom of the tablet reads like 14 / 40 colis: 14 parcels "
     "finished today out of 40 orders waiting or done, with the same count broken down "
     "per carrier next to it, so you can tell at a glance whether a carrier's sack is "
     "complete before they come to collect it.", 10.5, False, 6, GREY)

head("10. The last check, together")
line("One test is worth doing before a real order goes through: a complete dummy "
     "parcel, start to finish, including watching it refuse to close when a bag is "
     "left out. That needs an order in the system, and there are none until the shop "
     "is connected.")
line("While we're at it, we run that same dummy parcel through Catherine's page too: "
     "one pass where she clicks Erreur and we watch the red strip appear on the "
     "tablet, then one pass where she clicks Corrige and watch it disappear.")
line("So leave that one to me. Send me a message when sections 1 to 8 are done and we "
     "do it together on a call. Five minutes.")

head("11. Where the parcel photo goes")
line("Onto the laptop and nowhere else. The pedal snaps the photo and the station "
     "saves it straight to a folder on that same machine, named after the order "
     "number. It is not uploaded to any server, cloud, or outside address.")
line("Catherine checks each parcel from her own computer, on the same Wi-Fi as the "
     "laptop. Her page reads the photo straight off the laptop over the network: it "
     "never leaves the building and is never uploaded anywhere else. The next section "
     "explains what she sees and does.")
line("Back up that one folder and you have backed up the station. If those photos need "
     "to end up somewhere else later, a shared drive or a backup, that is a small "
     "change to make when you know where. Not a rebuild.")

head("12. Catherine's remote double check")
line("On her own computer, on the same Wi-Fi as the laptop, Catherine opens an address "
     "like http://192.168.1.42:8000/check in her browser and adds it to her favourites. "
     "The exact address is printed on the check-devices page, right after the tablet's "
     "one: same start, ending in /check instead of /view.")
line("Her page shows finished parcels one at a time, oldest first: the photo (click it "
     "to see it full size), the order number, the carrier, and what the order should "
     "contain: the bags with their size, and any other products. A count at the top "
     "says how many are left to check.")
bullet("OK moves on to the next parcel.")
bullet("Erreur puts that order on an \"En erreur\" list on her page, and a red strip "
       "appears at the top of the worker's tablet, naming the order and which "
       "carrier's sack to pull it back out of.")
bullet("Once it is fixed, Catherine clicks Corrigé next to that order on her list. The "
       "red strip disappears from the tablet.")
line("No password, same as the tablet: it only works from a computer on the same "
     "network. Parcels wait up to a week for her check, so nothing "
     "is skipped over a weekend.", 10.5, False, 6, GREY)

head("13. One thing that changed")
line("No paper delivery note goes in the parcel any more.")
line("The invoice already goes out by email and the legal text is on the pouch label, "
     "so a printed note was a second copy of the same information. Nothing to set up "
     "here, it is just removed.")

head("14. If something still won't work")
bullet("Check section 5 first. It names exactly which device is the problem.")
bullet("A blue \"Windows protected your PC\" screen: see section 2, it's expected.")
bullet("Catherine's page does not load: same cause as the tablet. Use the address the "
       "check-devices page gives you, not localhost, and make sure the laptop is awake "
       "and on the same network.")
bullet("A label prints with its left or right edge cut off: in Windows, open the "
       "printer's Printing Preferences and set the label size to 9.8 x 15 cm, not "
       "10 x 15. Push the roll guides in until they touch the roll, then run the "
       "printer's calibration. When printing a PDF label, choose Fit to page.")
bullet("The black window from section 3 closes right away and no browser opens: take a "
       "photo of what is written in that black window and send it to me.")
bullet("The tablet says hors ligne: the laptop is off, asleep, or on a different "
       "network. Check the laptop first.")
bullet("Anything else: send me the exact wording of the error. A photo of it is fine.")

d.save(OUT)
print(os.path.abspath(OUT))
