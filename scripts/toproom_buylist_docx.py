"""Top Room buy list - one picture, then bullets. Nothing else.

Saad, 2026-09-01: "no need for what it does, position or anything, just an image
from the 3d, and a buy list with specification in bullet points, so simple."

Writes ../docs/Top Room buy list.docx
Run:  python scripts/toproom_buylist_docx.py
"""
import os

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "Top Room buy list.docx")
PNG = os.path.join(HERE, "..", "png")

doc = Document()
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(10.5)

BULLETS = 0


def h(text, level=1):
    p = doc.add_heading(text, level=level)
    for r in p.runs:
        r.font.color.rgb = RGBColor(0x1F, 0x29, 0x33)
    return p


def bullet(name, spec, where=""):
    """One line per part: bold name, spec, then where to look in grey."""
    global BULLETS
    p = doc.add_paragraph(style="List Bullet")
    r = p.add_run(name + ": ")
    r.bold = True
    r.font.size = Pt(10)
    r = p.add_run(spec)
    r.font.size = Pt(10)
    if where:
        r = p.add_run("  " + where)
        r.font.size = Pt(9)
        r.italic = True
        r.font.color.rgb = RGBColor(0x61, 0x6E, 0x7C)
    BULLETS += 1
    return p


# ================================================================
h("Top Room, what to buy", 0)

doc.add_picture(os.path.join(PNG, "TopRoom_Split_FullRoom.png"), width=Inches(6.3))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

h("Belts", 1)
bullet("Buffer belt A", "food-grade white PVC, alu frame, 600 wide x 3450 long, NEMA23 stepper and "
       "driver included, legs adjustable to a 900 belt top, 40 mm side rails, discharge pulley 25 to "
       "30 mm", "alibaba: Custom Size Food Grade PVC Adjustable conveyor. 450 to 700")
bullet("Buffer belt B", "identical, ordered from the same seller after the first one runs",
       "same seller. 450 to 700")
bullet("Main belt", "300 wide x 1830 long, PVC, alu frame, NEMA23 stepper and driver, belt top 900, "
       "side rails", "same seller, same order. 300 to 400")
bullet("Accumulation belt", "220 band x 2700 long, belt top 800, flat frame, no side rails, NEMA23 "
       "stepper and driver, knife-edge nose at the discharge end",
       "same seller, same order. 300 to 450")
bullet("Lane dividers", "4 lengths of 20x20 alu profile with corner brackets",
       "motedis.com: Aluprofil 20x20 Nut 6. 90")

h("Check corner", 1)
bullet("Pusher P1", "24 V rod actuator, 300 mm stroke, blade 150 x 40, one limit switch as home",
       "alibaba: Industrial 12V 24V High Speed Linear Actuator 300mm. 40")
bullet("Pusher P3", "same actuator, 300 mm stroke", "same order. 40")
bullet("Balance", "XINGYUN XY-2C, 0.01 g, 1100 g, pan 130. Order it WITH the RS232 interface, ask for "
       "continuous-output mode and the protocol sheet", "alibaba, Himmel Changzhou. 70 to 90")
bullet("Balance plinth", "40x40 profile frame on its own adjustable feet, anti-vibration mounts, never "
       "bolted to a belt frame", "motedis + alibaba: anti vibration rubber mount M8. 90")
bullet("Slope 1 and chute", "printed in-house, PLA and PETG, PTFE tape on the running face, two low "
       "side walls, designed once the belt pulley diameter is known", "in-house. 10 filament")
bullet("Tray", "shallow open tray 380 x 315 x 45, rim at 780, on a four-leg 40x40 stand. Buy 2, one "
       "spare", "local + profile. 60")
bullet("USB to RS232", "genuine FTDI chip only, DB9", "reichelt.de: DELOCK 67382. 18")
bullet("QR scanner", "the NT-90 already owned, on a 20x20 profile arm", "owned. 0")

h("Sealer", 1)
bullet("FR-900", "the one already owned, turned 90 degrees, plain wall plug, no relay and no "
       "thermocouple", "owned. 0")
bullet("Infeed plate", "260 x 250 x 2 alu plate, PTFE tape face, printed mouth-guide lip, two 40x40 "
       "legs", "local sheet shop + in-house lip. 35")
bullet("Tail strip", "620 x 40 strip with two legs", "local sheet shop. 15")
bullet("Filament", "1 kg PETG and 1 kg PLA", "any EU filament shop. 40")

h("Accumulation belt", 1)
bullet("QR camera", "fixed-mount USB 2D module on a small mast",
       "amazon.de: Fixed Mount Barcodescanner USB 2D. 40 to 90")
bullet("Mast", "20x20 profile arm with brackets", "as the lane dividers. 15")

h("Gantry and cells", 1)
bullet("XY belt gantry", "X 3600, Y 1500, belt drive not ball screw, NEMA23, closed-loop X, Y "
       "cantilevered. Longest lead time on the sheet, order it first",
       "alibaba: Jufeng WDT5050A, RYK50M, FUYU. 1,000 to 1,900")
bullet("Motion controller", "MKS DLC32 V2.1",
       "aliexpress, seller Makerbase Official Store. 25 to 30")
bullet("Drivers X and Y", "DM542 class, 2 plus 1 spare, skip if the gantry seller includes them",
       "alibaba: Jkongmotor DM542. 5 to 13 each")
bullet("Tip servo", "RDS3225 metal gear, 25 kg, 180 degree version",
       "alibaba: DSSERVO RDS3225. 8")
bullet("Bucket", "Eurobox 300 x 200 x 120 PP, drill two pivot holes, 8 mm alu L-hanger is DIY",
       "amazon.de: Eurobox 30x20x12. 8")
bullet("Cell table", "40x80 profile frame 3500 x 1320, board top at 500, 6 adjustable feet",
       "motedis.com: Aluprofil 40x80 Nut 8, cut to length. 250 to 350")
bullet("Cell trays", "112 plus 5 spares. Loose open trays, 3 mm HDF or PP, outer 245 x 160 x 60, "
       "inner 239 x 154, QR label on the front wall, sitting in a low 20 mm locating grid at 250 x 165 "
       "pitch", "local laser or CNC shop, DXF on request. 1.5 to 2.5 each")
bullet("Floor legs", "2 lengths of 80x80 profile at 1550, brackets and anchors",
       "motedis.com: Aluprofil 80x80. 60 to 90")
bullet("Drag chain", "15x30, 4 m with end brackets, plus 4-core shielded motor cable",
       "alibaba: bridge-type nylon drag chain, Zhongde. 50")

h("Expedition table", 1)
bullet("Packing bench", "worktop 2300 x 660 at 900 on a 40x40 profile frame", "local. 150")
bullet("Carrier sack", "600 x 600 sack holder on castors, rim at 700", "local. 40")
bullet("QR scanner", "2D, USB, keyboard-wedge not serial, fixed-mount module under the shelf. Not the "
       "NT-90, that one is wired to the line", "amazon.de: Fixed Mount Barcodescanner USB 2D. 40")
bullet("Label printer", "4 x 6, network or WiFi. Only if there is no spare one already",
       "amazon.de: Etikettendrucker 4x6 WLAN LAN Versandetiketten. 150 to 250")
bullet("Camera", "1080p USB webcam, UVC, fixed focus. Autofocus hunts on a flat mat",
       "amazon.de: USB Webcam 1080p Fixfokus UVC. 25")
bullet("Camera arm and light", "gooseneck clamp arm with a 1/4 inch screw, plus a clip-on USB LED bar "
       "at 5000 K", "amazon.de: Schwanenhals Halterung Tischklemme 1/4 Zoll + USB LED Leiste 5000K. 40")
bullet("Foot pedal", "single USB foot switch, programmable, PCsensor FS2020 family",
       "amazon.de: USB Fussschalter programmierbar PCsensor. 25")
bullet("Bench box", "10 inch tablet on a clamp arm, Android 14 or newer, with a powered USB-C hub with "
       "charge passthrough. Or a mini PC on a VESA arm, or a used ThinkPad T480 class",
       "amazon.de / backmarket.de. 200 to 300")
bullet("Trolley", "400 x 800, 3 shelves, castors, nothing over 1100 tall",
       "amazon.de: Servierwagen 3 Etagen schmal. 80")

h("Cabinet and electrics", 1)
bullet("24 V power supply", "Mean Well LRS-350-24, 2 pieces, genuine and bought in the EU",
       "reichelt.de / meltbro.de. 46 each")
bullet("Cabinet", "800 x 600 x 250 IP54, 2 m DIN rail, 40 terminals, 3 m of 40x40 duct, ferrule kit, "
       "glands, 2-pole 16 A main switch, C10 and C6 breakers",
       "reichelt.de: Schaltschrank 800x600x250. 174 to 269")
bullet("E-stop", "22 mm mushroom, 2 NC, latching",
       "reichelt.de: Not-Aus Schalter 22mm 2 Oeffner. 36")
bullet("E-stop relays", "30 A module, 24 V coil, 2 pieces", "alibaba: Aizesion 30A relay 24V. 2 each")
bullet("ESP32", "DevKitC WROOM-32, 38 pin, CP2102, 2 pieces",
       "alibaba: Shengtaixin ESP32 38P CP2102 TYPE C. 6")
bullet("Input boards", "8-channel optocoupler isolation, 24 V in, 3.3 V out, NPN, DIN mount, 2 pieces",
       "alibaba: Hualian HL-OI-VT-8. 7 each")
bullet("Relay board", "4-channel, 24 V coil, optocoupler input",
       "alibaba: relay module 4-way 24V. 2")
bullet("MCP23017", "I2C 16-bit GPIO expander, 2 pieces", "aliexpress: MCP23017 module I2C 16 bit. 2")
bullet("Bucks", "24 to 5 V 3 A for the ESP32, and 24 to 6 V 5 A for the bucket servo",
       "aliexpress: LM2596 24V to 5V, DC-DC 24V to 6V 5A. 5")
bullet("H-bridges", "BTS7960, 3 pieces, one per rod actuator plus a spare",
       "aliexpress: BTS7960 43A H-bridge. 4 each")
bullet("Photo-eyes", "E3F-DS30C4 diffuse M18, NPN NO, 6 to 36 V DC, 30 cm, cable 1 m or more. Not the "
       "5 V MCU variant. Order 15", "alibaba: Successpower E3F-DS30C4. 3.5 each")
bullet("Stack light", "3 layer, 24 V, red amber green, with buzzer", "conrad.de: Signalsaeule 24V. 20 to 35")
bullet("Door switch", "magnetic reed contact, NC", "reichelt.de: Reedkontakt Aufputz. 5")
bullet("START button", "green, 22 mm, 24 V LED, momentary, 1 NO",
       "conrad.de: Drucktaster 22mm gruen 24V. 6 to 25")
bullet("Network", "8-port gigabit switch and Cat6", "reichelt.de: TP-Link TL-SG108. 23")
bullet("Cabling", "0.75 mm2 24 V wire, 25 m 4-core shielded motor cable, 40 m 3-core sensor cable, "
       "12 m of 40x40 duct, labels", "local electrical wholesaler. 80")
bullet("Line PC and screen", "the PC already owned, plus a 22 inch screen at the door", "owned. 0")

h("Total", 1)
p = doc.add_paragraph()
r = p.add_run("About 5,000 to 7,700 euro for the new items. Ask every seller outside the EU for DAP "
              "Germany in the first message. Order the gantry first.")
r.bold = True
r.font.size = Pt(10.5)

# ---------------------------------------------------------------- write + check
os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)

d = Document(OUT)
text = "\n".join(p.text for p in d.paragraphs)
assert len(d.inline_shapes) == 1, len(d.inline_shapes)
assert len(d.tables) == 0, "bullets only, no tables"
assert "—" not in text, "em dash slipped in"
n = sum(1 for p in d.paragraphs if p.style.name == "List Bullet")
assert n == BULLETS == 54, (n, BULLETS)
for must in ("XY-2C", "E3F-DS30C4", "Eurobox", "PCsensor", "DAP", "112 plus 5", "250 x 165"):
    assert must in text, must
print("wrote %s | %d bullets, %d image, %d words"
      % (os.path.abspath(OUT), n, len(d.inline_shapes), len(text.split())))
