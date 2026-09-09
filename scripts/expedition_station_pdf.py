"""CBDOO expedition table — the four devices: scanner, camera, foot pedal, label printer.

Buy list + installation guide, two pages. Deliberately NO software section: the code
changes this station still needs are tracked in docs/EXPEDITION_TABLE.md, not in the
sheet the person doing the buying and the wiring reads.

Writes ../pdf/CBDOO_Expedition_Station.pdf
Run:  python scripts/expedition_station_pdf.py

Source of truth for the bench itself is docs/EXPEDITION_TABLE.md (layout, 38 s cycle,
open questions). This file only covers its section 5, at the 2026-08-28 cut-cost
revision: the mini-PC + monitor became one used laptop, and the Zebra became a generic
4x6 driver printer -- the "no driver, raw socket" rule in cbdoo/zpl.py is a rule about
UNATTENDED machines, and this bench has a human standing at it.

Styles are borrowed from toproom_electrical_pdf so the family of PDFs looks like one set.
"""
import os
import sys
from urllib.parse import quote_plus

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import toproom_electrical_pdf as E                                        # noqa: E402
from reportlab.lib.pagesizes import A4                                    # noqa: E402
from reportlab.lib.styles import ParagraphStyle                           # noqa: E402
from reportlab.lib.units import mm                                        # noqa: E402
from reportlab.platypus import (KeepTogether, PageBreak,                  # noqa: E402
                                SimpleDocTemplate, Spacer, XPreformatted)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "pdf", "CBDOO_Expedition_Station.pdf")

p, table = E.p, E.table
H1, H2, P, SM = E.H1, E.H2, E.P, E.SM
CODE = ParagraphStyle("code", parent=E.P, fontName="Courier", fontSize=7.4, leading=9.4,
                      textColor=E.INK, backColor="#f4f6f8", borderPadding=4,
                      spaceBefore=3, spaceAfter=3)


def link(text, url):
    return '<a href="%s" color="#2b3f9e">%s</a>' % (url, text)


def amz(q):
    return link("amazon.de: " + q, "https://www.amazon.de/s?k=" + quote_plus(q))


def code(t):
    return XPreformatted(t, CODE)


# ---------------------------------------------------------------------------- buy list
BUY = [
    ["#", "Item", "What exactly", "Where", "EUR"],
    ["E9", "Bench box + screen",
     "One <b>used business laptop</b> (ThinkPad T480 / EliteBook class, i5, 8 GB, "
     "3x USB-A). Replaces the mini-PC AND the monitor: nobody types at this station, "
     "so a 14 inch screen is plenty.",
     link("backmarket.de", "https://www.backmarket.de/de-de/search?q=thinkpad+t480") +
     " &middot; " + link("refurbed.de", "https://www.refurbed.de/c/laptops/"), "100"],
    ["E4", "Label printer",
     "<b>4x6 in (100 x 150 mm) direct thermal, USB.</b> Munbyn ITPP941 / Phomemo "
     "PM-241 / Rollo class. No ribbon, no ink. A driver and an OS print dialog are "
     "fine here.",
     amz("Etikettendrucker 4x6 Thermo Versandetiketten USB"), "100"],
    ["", "Labels",
     "100 x 150 mm direct thermal, 1 inch core, 1000 per roll. Take two.",
     amz("Thermoetiketten 100x150 Rolle 1000"), "40"],
    ["E3", "QR scanner",
     "<b>2D presentation scanner, USB, auto-sense stand</b> (Netum / Inateck / Tera). "
     "Must be <b>USB keyboard-wedge</b>, not serial. Not the NT-90 -- that one is "
     "wired to ESP32-A on UART at the line.",
     amz("2D Barcodescanner Praesentationsscanner Standfuss USB"), "35"],
    ["E5", "Camera",
     "1080p <b>USB webcam, UVC, fixed focus</b>. The cheap ones are fixed focus, which "
     "is the version you want -- autofocus hunts on a flat mat.",
     amz("USB Webcam 1080p Fixfokus UVC"), "18"],
    ["E8", "Foot pedal",
     "Single <b>USB foot switch, programmable</b> (PCsensor FS2020 family). " +
     link("Manual and config tool", "https://manuals.plus/pcsensor/fs2020u1-usb-foot-"
          "pedal-pc-triple-foot-switch-programmable-computer-shortcut-key-manual") + ".",
     amz("USB Fussschalter programmierbar PCsensor"), "20"],
    ["E6/E7", "Camera arm + light",
     "Gooseneck clamp arm with 1/4 inch screw (clamps the bench back edge) + clip-on "
     "USB LED bar, 5000 K. It holds a 60 g camera 650 mm up -- it is a stick.",
     amz("Schwanenhals Halterung Tischklemme 1/4 Zoll") + " &middot; " +
     amz("USB LED Leiste 5000K"), "25"],
    ["", "USB hub",
     "4-port, only if the laptop has fewer than four USB-A ports.",
     amz("USB Hub 4 Port USB 3.0"), "5"],
    ["", "<b>Total</b>", "", "", "<b>343</b>"],
]

WIRING = """  scanner  --USB--+
  pedal    --USB--+
  camera   --USB--+-->   bench laptop    --Ethernet-->   line PC
  printer  --USB--+     Chrome kiosk, /ship            FastAPI + SQLite
                         prints silently via
                         --kiosk-printing
"""

# ----------------------------------------------------------------------------- install
STEPS = [
    ["#", "Step", "How"],
    ["1", "Laptop",
     "Windows + Chrome, nothing else. Then <b>disable the built-in webcam</b>: Device "
     "Manager &rarr; Cameras &rarr; right-click the laptop's own camera &rarr; Disable. "
     "Do not skip this. With two cameras in the machine the shipping page grabs the "
     "default one, which is the lid camera pointing at the operator's face; with one, "
     "it can only pick the right one."],
    ["2", "Printer",
     "<b>USB into the bench laptop</b>, not into the line PC -- the printer sits on the "
     "bench at u 1750 and the line PC is 4.5 m away, past what a USB cable does. Install "
     "the maker's driver, set the paper size to <b>100 x 150 mm</b>, make it the "
     "<b>default printer</b>, print the test page. The <font face='Courier'>"
     "--kiosk-printing</font> flag in step 7 then makes Chrome send labels straight to "
     "it with no print dialog. Nothing in the line software talks to this printer."],
    ["3", "Scanner",
     "From its own manual, scan three config barcodes: (a) <b>presentation / auto-sense "
     "mode</b>, (b) <b>suffix = Enter (CR)</b>, (c) <b>keyboard layout = the same as "
     "Windows</b> (US on both is easiest -- a German layout turns Y into Z inside every "
     "QR). Test in Notepad: present a pouch, the code appears and the cursor drops a "
     "line."],
    ["4", "Pedal",
     "PCsensor's Windows tool, one key, set it to <b>F13</b>, Save. F13 exists on no "
     "physical keyboard, which is exactly why nothing can trigger a photo by accident. "
     "Test on any online key tester. If the tool refuses F13, say so -- it is a "
     "one-character change in the page, not a different pedal."],
    ["5", "Camera + light",
     "Clamp the arm to the back edge of the bench at u 2580. <b>Lens 650 mm above the "
     "bench top</b> (= 1550 AFL), pointing straight down at the mat. LED on the same "
     "arm. Set the focus ring once and forget it."],
    ["6", "Service (line PC)",
     "Already installed if the line runs. Otherwise, in <font face='Courier'>software/"
     "</font> -- the two commands below."],
    ["7", "Kiosk shortcut (laptop)",
     "<b>The flag is not optional.</b> Chrome refuses camera access on a plain http:// "
     "address that is not localhost, so without it the camera is simply dead and "
     "everything else still looks fine. Replace the IP with the line PC's."],
    ["8", "Autostart",
     "Drop that shortcut in <font face='Courier'>shell:startup</font>. The station then "
     "needs no login and no clicking -- just the power button."],
]

STEP6 = """pip install -r requirements.txt
uvicorn cbdoo.api:app --host 0.0.0.0 --port 8000"""

STEP7 = r'''"C:\Program Files\Google\Chrome\Application\chrome.exe"
  --kiosk --kiosk-printing --app=http://192.168.1.20:8000/ship
  --unsafely-treat-insecure-origin-as-secure=http://192.168.1.20:8000
  --user-data-dir=C:\cbdoo-kiosk'''

# The connection failures, in the order they will actually hurt. Everything here is a
# setting or a EUR 10 cable -- none of it is a different purchase.
HARDEN = [
    ["What breaks", "Why", "Fix"],
    ["<b>A WiFi blip mid-parcel</b>",
     "On socket close the page reloads itself after 3 s (ship.html:236). A two-second "
     "blip <b>wipes the open order</b>: scanned bin, ticked extras, unsaved photo. The "
     "operator starts that parcel again.",
     "<b>Run Ethernet to the bench.</b> 4.5 m of cable, EUR 10. It removes this whole "
     "class of failure -- do not put this station on WiFi."],
    ["Line PC restarts",
     "Same reload: it retries every 3 s against a dead server, lands on Chrome's error "
     "page, and that page has no script left to retry with. It then <b>never comes "
     "back on its own</b>.",
     "The cable makes it rare. A proper reconnect is a small change to ship.html -- "
     "ask for it before go-live."],
    ["<b>The line PC's IP changes</b>",
     "The insecure-origin flag matches a literal address. New IP from DHCP and the flag "
     "silently stops applying: <b>camera dead, everything else normal.</b> This is the "
     "hardest fault on the list to diagnose.",
     "<b>Static IP on the line PC.</b> Not optional."],
    ["Scanner types the wrong characters",
     "A keyboard-layout mismatch does not fail loudly -- it swaps letters inside the "
     "QR. The bin is 'not found' and everyone blames the scanner.",
     "US layout on the scanner and in Windows. Verified in Notepad against a real "
     "pouch, before it is ever plugged into the station."],
    ["Barcodes land in the wrong window",
     "The page holds focus with a hidden input refreshed once a second. A Windows "
     "notification steals focus and up to a second of keystrokes goes with it.",
     "Kiosk mode, Focus Assist on, and no automatic restart for updates."],
    ["Pedal misses the first press",
     "Windows USB selective suspend powers down a port that has been idle.",
     "Turn off USB selective suspend in the power plan."],
    ["Labels print across the gap",
     "Cheap thermal printers drift out of gap calibration.",
     "Hold the feed button to recalibrate. Show the operator once; it is a 5-second "
     "fix he should not need to call anyone about."],
]

TEST = [
    ["Check", "How", "Passes when"],
    ["Scanner", "Notepad, present a pouch QR",
     "the code appears and the cursor drops one line"],
    ["Pedal", "any online key tester, stamp it", "it reports <b>F13</b>"],
    ["Camera", "Chrome, any webcam test page",
     "you see the <b>mat</b>, not your face (built-in disabled, step 1)"],
    ["Printer", "the driver's own test page at 100 x 150",
     "it comes out square on the stock, not scaled or clipped"],
]


def main():
    doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=13 * mm, bottomMargin=13 * mm,
                            title="CBDOO - Expedition station", author="Saad Labri")
    W = doc.width
    s = []

    # ------------------------------------------------------------------------ page 1
    s.append(p("Expedition table &mdash; scanner, camera, pedal, printer", H1))
    s.append(p("Zone E, the shipping bench. Four devices, EUR 343, one afternoon to set "
               "up. The bench itself (2300 x 700 at 900 mm, five stations, 38 s per "
               "parcel) is specified in <font face='Courier'>docs/EXPEDITION_TABLE.md"
               "</font> &mdash; this sheet is only its section 5.", P))

    s.append(p("How they connect", H2))
    s.append(p("The thing to unlearn: <b>the scanner is not connected to the printer.</b> "
               "Nothing plugs into the printer. Scanner, pedal and camera are three USB "
               "devices on one laptop; the laptop shows a web page served by the line "
               "PC; the label is printed by whichever machine holds the carrier file.",
               P))
    s.append(code(WIRING))
    s.append(p("To the laptop the scanner is not a scanner at all &mdash; it is a "
               "keyboard that types the barcode and presses Enter. The pedal is a "
               "keyboard whose only key is F13. That is why nothing on this bench needs "
               "a driver or a special cable: buy the right kind of device and the "
               "software already understands it.", SM))

    s.append(p("What to buy &mdash; EUR 343", H2))
    s.append(table(BUY, [11 * mm, 26 * mm, W - 102 * mm, 52 * mm, 13 * mm]))
    s.append(Spacer(1, 3 * mm))
    s.append(p("Prices ex VAT, estimates, August 2026. Marketplace listings change every "
               "week, so the links are fixed searches carrying the exact wording that "
               "returns the right thing. <b>Why that wording:</b> "
               "&quot;Praesentationsscanner&quot; is the trade term for hands-free-in-a-"
               "stand &mdash; searching &quot;QR Scanner&quot; returns trigger guns you "
               "would have to pick up for every parcel. &quot;Fixfokus&quot; kills the "
               "autofocus hunt that costs a second per photo. &quot;4x6 Thermo&quot; "
               "filters out the office label printers that cannot take 100 x 150 stock.",
               SM))
    s.append(Spacer(1, 2 * mm))
    s.append(p("<b>The one question that changes this list.</b> Ask Lukas whether the "
               "carrier returns the shipping label as a <b>PDF</b> or as <b>ZPL</b>. "
               "PDF, or ZPL you can save to a file: buy E4 above. ZPL that must go "
               "straight to the printer over the network: buy a " +
               link("Zebra ZD230d, USB + Ethernet",
                    "https://www.zebra.com/gb/en/products/printers/desktop/zd200-series/"
                    "zd230.html") + " instead (~EUR 280, total becomes EUR 523). "
               "Nothing else in the list moves.", SM))
    s.append(Spacer(1, 2 * mm))
    s.append(p("<b>What was cut from the first version, and when to add it back.</b> "
               "Mini-PC + 24 inch monitor (EUR 265) &rarr; one laptop: add back only if "
               "the box must run headless, which it need not. Zebra (EUR 280) &rarr; "
               "EUR 100 thermal, per the question above. Manual-focus camera module and "
               "a Zebra DS9308 scanner &rarr; generic: the pouch QR is already 17 mm at "
               "25% error correction, which any imager reads.", SM))

    s.append(PageBreak())

    # ------------------------------------------------------------------------ page 2
    s.append(p("Install", H1))
    s.append(table(STEPS, [9 * mm, 34 * mm, W - 43 * mm]))
    s.append(p("Step 6 &mdash; start the service on the line PC", H2))
    s.append(code(STEP6))
    s.append(p("Step 7 &mdash; the kiosk shortcut on the bench laptop", H2))
    s.append(code(STEP7))
    s.append(p("If the laptop <i>is</i> the server, point it at "
               "<font face='Courier'>http://localhost:8000/ship</font> and drop the "
               "insecure-origin flag &mdash; localhost is already a trusted origin. "
               "<font face='Courier'>--user-data-dir</font> is required for the flag to "
               "stick.", SM))

    s.append(p("Connections &mdash; what will actually break", H2))
    s.append(p("None of this is a different purchase. It is one EUR 10 cable and a "
               "handful of Windows settings, and it is the difference between a station "
               "that runs for a year and one somebody has to nurse.", P))
    s.append(table(HARDEN, [32 * mm, W - 32 * mm - 62 * mm, 62 * mm]))
    s.append(Spacer(1, 2 * mm))
    s.append(p("<b>A tablet instead of the laptop?</b> The scanner, the pedal and the "
               "screen are all fine on Android &mdash; the blocker is the <b>printer</b>: "
               "a USB thermal printer needs a vendor print service that the EUR 100 "
               "machines do not ship, so Chrome on Android has nothing to print to. A "
               "tablet works only if you buy a <b>network</b> label printer instead "
               "(WiFi/LAN, ~EUR 150) and let the line PC print it. Second condition: USB "
               "webcam support arrived in <b>Android 14</b> &mdash; on anything older the "
               "camera will not appear. Add a powered USB-C hub with PD passthrough and "
               "RJ45 (~EUR 30), or the tablet flattens and you are back on WiFi.", SM))
    s.append(Spacer(1, 2 * mm))
    s.append(p("<b>And the laptop's battery is a feature</b>, not a liability: it is a "
               "built-in UPS, so a power blip does not reboot the station in the middle "
               "of a parcel.", SM))

    s.append(KeepTogether([
        p("Prove it before you build the bench", H2),
        p("Fifteen minutes on any desk, before a single bolt is turned. All four checks "
          "are done against Windows itself, so they pass or fail before the line "
          "software is anywhere near the picture.", P),
        table(TEST, [24 * mm, 62 * mm, W - 86 * mm])]))

    doc.build(s)
    print("wrote", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
