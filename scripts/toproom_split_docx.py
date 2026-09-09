"""Top Room 3D (split process) - the short Word doc, built AROUND the process.

Rev 2026-09-01b: room re-ordered per the 2026-08-29 discussion (Option D):
line toward the door, EXPEDITION TABLE BEHIND THE GANTRY at the far wall.
Doc shape: the process table FIRST, then pictures, then one table per zone.

Writes ../docs/Top Room 3D split.docx
Run:  python scripts/toproom_split_docx.py
"""
import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "Top Room 3D split.docx")
PNG = os.path.join(HERE, "..", "png")

doc = Document()
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(10.5)


def h(text, level=1):
    p = doc.add_heading(text, level=level)
    for r in p.runs:
        r.font.color.rgb = RGBColor(0x1F, 0x29, 0x33)
    return p


def para(text, size=10.5, italic=False, grey=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.italic = italic
    if grey:
        r.font.color.rgb = RGBColor(0x61, 0x6E, 0x7C)
    return p


def picture(name, caption, width=6.4):
    doc.add_picture(os.path.join(PNG, name), width=Inches(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    c = para(caption, size=9, italic=True, grey=True)
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER


def table(headers, rows, widths):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, txt in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        r = cell.paragraphs[0].add_run(txt)
        r.bold = True
        r.font.size = Pt(9.5)
    for row in rows:
        cells = t.add_row().cells
        for i, txt in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(txt)
            r.font.size = Pt(9.5)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return t


# ================================================================
h("Top Room 3D (split process)", 0)

para("How to read positions: the room has a fixed origin at the corner where the LEFT wall meets the "
     "ENTRY wall (the wall with the door), on the floor. u runs across the room (0 at the left wall, 4200 "
     "at the right). v runs along the room (0 at the door wall, 8000 at the far wall). Z is height above "
     "the floor. So 'u 480-730, Z 740-840' means: 480 to 730 mm from the left wall, 740 to 840 mm above "
     "the floor. The line sits toward the DOOR; the EXPEDITION TABLE is BEHIND THE GANTRY at the far "
     "wall, as discussed on 2026-08-29.")

# ---------------------------------------------------------------- THE PROCESS
h("The process, in six steps", 1)
table(["", "who", "what happens"], [
    ["1", "worker",
     "Lays the filled OPEN doypacks flat on the two buffer belts (up to 84) and presses START."],
    ["2", "automatic",
     "The line double-checks each bag on its own: it rides to the QR scanner, is weighed to 0.01 g on the "
     "balance, and slides down a short chute into a fixed shallow TRAY at the sealing spot. Tray full "
     "(10-15 bags) = the line waits, the batch parked on the belts."],
    ["3", "worker",
     "Stands at the sealing spot: the tray of checked bags at his RIGHT hand, the sealer's INFEED "
     "PLATE at his LEFT. He gives the bag a quarter turn as he lays it on the plate, mouth against the "
     "guide; the sealer carries it away from him, seals it, and drops it onto the accumulation belt. He "
     "never moves his feet and never touches a sealed bag."],
    ["4", "automatic",
     "The sealer's own conveyor drops each SEALED bag onto the SIDE of the accumulation belt. A camera above "
     "the belt re-reads the QR there, so it does not matter in which order he sealed them. The bags queue "
     "flat in a line; the belt only steps forward when the gantry bucket is parked and empty, so they can "
     "never pile up."],
    ["5", "automatic",
     "The front bag topples off the belt nose into the bucket (20 mm fall), and the gantry carries it "
     "over the table and tips it into that bag's own cell. A failed bag goes to the reject cell instead."],
    ["6", "worker",
     "At pack-out he ducks under the X rail to the expedition bench behind the gantry, lifts full trays "
     "out of the table, packs and labels the parcels, and rolls the trolley out under the rail and down "
     "the corridor on the right side of the room to the door."],
], [0.3, 0.8, 5.3])

h("The whole room", 1)
picture("TopRoom_Split_FullRoom.png",
        "Door and tote at the bottom, buffer belts, then the check + seal band, the cell table, the "
        "gantry rail, and the expedition bench behind it at the far wall.", 6.1)

h("The floor plan, to scale", 1)
picture("TopRoom_Split_Plan.png",
        "Room 4200 across by 8000 along. The marked corridor on the right of the cell table is the "
        "trolley's way out.", 5.2)

h("The room, band by band along v", 1)
table(["v (along the room)", "what is there"], [
    ["0 - 450", "door strip: the door (u 300-900) and the tote stand"],
    ["450 - 3900", "buffer belts A (u 2000-2600) and B (u 2630-3230); aisle on their left"],
    ["3950 - 4250", "main belt (u 1750-3580)"],
    ["3645 - 4865", "check cluster + tray + the turned FR-900 + accumulation belt"],
    ["4870 - 6190", "cell table, 112 cells (u 85-3585)"],
    ["6300 - 6380", "gantry X rail, underside 1550: people duck, the trolley rolls under"],
    ["6380 - 8000", "EXPEDITION: 900 standing strip, then the bench on the far wall"],
], [1.4, 5.0])

# ---------------------------------------------------------------- belts
h("The three belts (step 1)", 1)
table(["belt", "size / position", "details"], [
    ["Buffer belt A",
     "600 wide x 3450 long, at u 2000-2600, v 450-3900, belt top at 900",
     "Same belt as agreed (PVC, 40 mm rails, 3 lanes of 200), slid 130 toward the left wall so the "
     "corridor past the WC corner stays 520 wide. Holds 39-42 flat open bags."],
    ["Buffer belt B",
     "identical, at u 2630-3230",
     "Same belt. Two belts = 78 to 84 bags, the whole batch. Loaded from the corridor on its right."],
    ["Main belt",
     "300 wide x 1830 long, at u 1750-3580, v 3950-4250, belt top at 900",
     "Shortened from 3200: it only spans the two buffer noses, which frees the left corner for sealing. "
     "No side rails; indexes one bag at a time to the QR stop at u ~1905."],
], [1.1, 1.9, 3.4])

# ---------------------------------------------------------------- check corner
h("The check corner (step 2, all automatic)", 1)
table(["part", "position (u / v / Z)", "what it is and does"], [
    ["QR scanner", "over u 1905, v 4100, head at Z 1150-1250",
     "Reads the stopped bag's QR so the PC knows which bag it is and its target weight."],
    ["P1 pusher", "body u 1830-1980, v 3490-3940, Z 890-940",
     "300 mm rod actuator, pushes the bag over the belt edge down slope 1."],
    ["Slope 1", "u 1780-2030, v 4250-4390, top from 900 down to 840",
     "Printed PETG ramp onto the balance pan."],
    ["Balance", "u 1780-2030, v 4390-4640, pan top at 840",
     "0.01 g balance on its own floor stand, RS232 to the PC. The PC compares the reading with that QR's "
     "target and stores pass or fail. About 5.5 s per bag, fully unattended."],
    ["P3 pusher", "body u 2060-2460, v 4440-4590, Z 845-880",
     "Mirrored: pushes the weighed bag TOWARD the left wall, down the chute. Pass or fail, every bag goes "
     "the same way; the verdict only decides its cell at the very end."],
    ["Chute", "u 1700-1780, v 4390-4640, top from 840 down to 790",
     "Short printed ramp from the pan straight into the tray."],
    ["The tray (the bin)", "fixed on legs at u 1320-1700, v 4320-4635, rim at 780",
     "ONE fixed shallow tray, 380 x 315. Checked open bags land flat and lie loosely shingled, 10-15 at a "
     "time. It sits at the worker's right hand, so there is nothing to fetch, wheel or swap; tray full = "
     "the line pauses itself until he catches up."],
], [1.2, 1.8, 3.4])

# ---------------------------------------------------------------- seal corner
h("The sealing spot (step 3, the only manual step at the line)", 1)
table(["part", "position (u / v / Z)", "what it is and does"], [
    ["The one stance", "the worker stands at about u 1470, v 4020, facing the sealer",
     "Infeed plate ~300 to his left-front, tray of checked bags ~340 to his right. The head sits on the "
     "far side of the band, so nothing stands between him and the plate. Chair optional."],
    ["Infeed plate", "u 940-1200, v 3645-3895, top at 830, flush with the sealer belt",
     "Small PTFE-faced plate with a mouth-guide lip on the slot line. The worker only ever loads this "
     "plate; the machine does the rest."],
    ["FR-900", "conveyor u 950-1130, v 3895-4645, belt top at 830; head u 700-950, v 3945-4645, Z to 1350",
     "The owned band sealer, TURNED 90 DEGREES (Saad, 2026-09-01). It now runs south to north in the "
     "west corner and hands the bag to the SIDE of the accumulation belt instead of butting into its "
     "head. See the next section for what follows from that."],
    ["Tail strip", "u 1130-1170, v 3925-4545, top at 828",
     "Narrow strip carrying the tail of the bag while the mouth is in the bands."],
], [1.2, 1.8, 3.4])

h("What turning the sealer changed", 2)

para("A band sealer grips the bag by its 130 mm mouth edge and drags it along its own axis, so the bag "
     "always leaves the machine with 130 mm along that axis and its 225 mm body across it. Turn the "
     "machine and every bag turns with it, and nothing further down the line turns a bag back. So the "
     "cell grid turned with the sealer. Nothing was bought twice: same trays, same gantry, same belts, "
     "only the map changed.")

table(["", "before", "now"], [
    ["cell pitch", "165 across, 250 deep", "250 across, 165 deep"],
    ["grid", "22 columns x 5 rows = 110", "14 columns x 8 rows = 112 (110 orders, reject, spare)"],
    ["table", "3630 x 1250", "3500 x 1320"],
    ["bucket", "200 x 260", "260 x 200"],
    ["belt queue", "15 sealed bags at 150 pitch", "10 sealed bags at 250 pitch"],
    ["trolley corridor", "485", "615"],
], [1.3, 2.5, 2.6])

para("The 90 degree turn of the bag itself costs nothing: the worker is already picking it out of the "
     "tray, so he lays it on the plate turned.")

picture("TopRoom_Split_SealBay.png",
        "The sealing spot: tray of checked bags at the right hand, FR-900 at the left, its nose dropping "
        "sealed bags onto the accumulation belt. Balance and chute feed the tray from the right.")

# ---------------------------------------------------------------- acc belt
h("The accumulation belt (step 4)", 1)
table(["part", "numbers", "details"], [
    ["Accumulation belt",
     "2700 long x 220 band, at u 860-3560, v 4645-4865, belt top at 800",
     "Runs from under the FR-900 nose to the gantry bucket. Flush flat frame, no side rails. Sealed bags "
     "now ride LONG side forward and queue at 250 mm spacing, about 10 waiting is normal."],
    ["QR camera", "over u 2400, v 4755, on a small mast",
     "Re-reads each sealed bag as it passes: identity is restored after the cart mixed the order. "
     "Unreadable = reject cell."],
    ["Photo-eye", "just before the nose, Z 780-840",
     "The belt steps forward only when the bucket is parked and empty. Bags wait flat in a line; a pile "
     "cannot form anywhere."],
    ["The nose", "last 36 mm is a thin tongue at Z 782-792",
     "Reaches 10 mm OVER the bucket, 2 above its rim, nothing standing under it. The front bag topples "
     "straight in with a 20 mm fall."],
], [1.2, 1.8, 3.4])

picture("TopRoom_Split_Nose.png", "The nose reaching over the bucket, the queue waiting behind the photo-eye.")

# ---------------------------------------------------------------- gantry
h("The gantry and the 110 cells (step 5)", 1)
table(["part", "numbers", "details"], [
    ["X rail", "u 85-3915 along v 6300-6380, underside 1550, top 1630",
     "Belt-driven rail on two 80 x 80 floor legs. It now stands mid-room with the expedition zone behind "
     "it; underside 1550 means a person ducks and the trolley rolls under freely."],
    ["Y arm + yoke", "arm at Z 1450-1510; yoke 700 down, 270 forward",
     "Unchanged cantilever under the rail, park column at u 3680, bucket at the belt nose."],
    ["Bucket", "260 x 200 PP box, floor at 660, rim at 780, parks at u 3550-3810, v 4625-4825",
     "One bag per trip; a servo tips it 110 degrees over the target cell. Movement rule: leave the park "
     "toward the table first, then travel across."],
    ["Cell table", "u 85-3585, v 4870-6190; board top 500, walls to 560",
     "14 x 8 = 112 lift-out trays at 250 x 165 pitch, one flat bag each: 110 orders, one reject cell, one "
     "spare. A 615 corridor runs down its right side, and that corridor is the trolley's way out."],
], [1.2, 1.8, 3.4])

# ---------------------------------------------------------------- expedition
h("The expedition table, behind the gantry (step 6)", 1)
table(["part", "position", "what it is and does"], [
    ["Packing bench", "u 1400-3700 against the far wall, v 7300-7960, worktop at 900",
     "Label printer, photo mat with the camera above it, and the tablet: the agreed zone E bench at the "
     "far wall, which has no WC corner and no door."],
    ["Standing strip", "v 6380-7280, 900 deep, full width",
     "Between the rail and the bench. The packer picks full trays straight out of the table behind him, "
     "turns, and packs. No trolley trips across the room during the day."],
    ["Carrier sack", "u 900-1500, v 6500-7100, rim at 700, on castors",
     "At the packer's left elbow for the postal sack items."],
    ["Trolley", "400 x 800, 3 shelves, parks at u 3760-4160, v 7060-7860",
     "SLIM on purpose (was 600): at day end it rolls under the rail (1550 clears it), down the 615 "
     "corridor right of the cell table, past the belts (520 at the WC corner) and out of the door."],
], [1.2, 1.8, 3.4])

picture("TopRoom_Split_Expedition.png",
        "Behind the gantry: the packer between the rail and the bench, sack at his left, slim trolley "
        "parked in line with its exit corridor.")

# ---------------------------------------------------------------- heights
h("Heights, so a bag always slides downhill", 1)
table(["chain", "the falls"], [
    ["Check (steps 1-2)", "belts 900 -> slope 1 -> balance 840 -> chute -> cart rim 780"],
    ["Seal (steps 3-5)", "FR-900 belt 830 -> accumulation belt 800 -> bucket rim 780"],
], [1.6, 4.8])

# ---------------------------------------------------------------- BUY LIST
doc.add_page_break()
h("What to buy", 1)

para("Prices are the EU and Alibaba checks of 2026-08-17, DAP Germany. Rows marked owned or local need "
     "no order. The expedition rows keep the numbers from the earlier expedition sheet, so an order "
     "already placed against E3 or E9 still matches.")

h("1. The belts", 2)
table(["#", "Item", "What exactly", "Where"], [
    ["1.1", "Buffer belts A and B",
     "2 belts. Food-grade white PVC, alu frame, 600 wide x 3450 long, NEMA23 stepper AND driver "
     "included, legs adjustable to a 900 belt top, 40 mm side rails, discharge pulley 25 to 30 mm. Buy "
     "one, prove the line, then order the second identical from the same seller.",
     "alibaba: Custom Size Food Grade PVC Adjustable conveyor / LANGLE Automated Conveyor non-standard. "
     "450 to 700 each"],
    ["1.2", "Lane dividers",
     "4 lengths of 20x20 profile plus brackets: 2 dividers per belt, 3 lanes of 200.",
     "motedis.com: Aluprofil 20x20 Nut 6. ~90"],
    ["1.3", "Main belt",
     "1 belt. 300 wide x 1830 long, belt top 900, side rails, NEMA23 stepper and driver. Shorter than "
     "the old sheet said (was 3200): it only has to span the two buffer noses now.",
     "same seller, same order as 1.1. 300 to 400"],
    ["1.4", "Accumulation belt (new)",
     "1 belt. 220 band x 2700 long, belt top 800, flat frame, NO side rails, NEMA23 stepper and driver, "
     "indexes one bag at a time. Ask for a knife-edge nose at the discharge end, 36 mm tongue at 782.",
     "same seller, same order as 1.1. 300 to 450"],
], [0.45, 1.05, 3.05, 1.85])

h("2. The check corner", 2)
table(["#", "Item", "What exactly", "Where"], [
    ["2.1", "QR scanner", "The NT-90 already owned, on a 20x20 profile arm, head 150 above the label.",
     "owned. 0"],
    ["2.2", "Pusher P1", "1 unit. 24 V rod actuator, 300 mm stroke, blade 150 x 40 on the bag's bottom "
     "edge. Home on its retracted limit and always drive from home.",
     "alibaba: Industrial 12V 24V High Speed Linear Actuator 300mm. ~40"],
    ["2.3", "Slope 1", "Printed in-house, PLA, PTFE tape on the face, two low side walls. Design it "
     "after the belt arrives: the pulley radius sets the top edge.", "in-house. ~5 filament"],
    ["2.4", "Balance", "1 unit. XINGYUN XY-2C, 0.01 g, 1100 g, pan 130. ORDER IT WITH THE RS232 "
     "INTERFACE, ask for continuous-output mode, the protocol sheet and a DB9 cable.",
     "alibaba, Himmel Changzhou. 70 to 90"],
    ["2.5", "Balance plinth", "40x40 profile frame on its own adjustable feet, never bolted to a belt "
     "frame, on anti-vibration mounts.", "motedis + alibaba: anti vibration rubber mount M8. ~90"],
    ["2.6", "Pusher P3", "1 unit. Same actuator as 2.2, 300 mm, east of the pan, facing the chute.",
     "same order as 2.2. ~40"],
    ["2.7", "Chute", "Printed PETG, pan 840 down to the tray rim 790, PTFE tape face.",
     "in-house. ~5 filament"],
    ["2.8", "The tray", "2 units (one spare). Shallow open tray 380 x 315 x 45, rim at 780, on a "
     "four-leg 40x40 stand. Holds 10 to 15 flat bags loosely shingled.", "local + profile. ~60"],
    ["2.9", "USB to RS232", "Genuine FTDI chip only, DB9. Prolific clones drop bytes.",
     "reichelt.de: DELOCK 67382. ~18"],
], [0.45, 1.05, 3.05, 1.85])

h("3. The sealing spot", 2)
table(["#", "Item", "What exactly", "Where"], [
    ["3.1", "FR-900", "The one already owned. Plain wall plug: no relay, no thermocouple, it regulates "
     "itself and runs all shift.", "owned. 0"],
    ["3.2", "Infeed plate", "1 unit. 250 x 180 x 2 alu plate, top at 830 flush with the sealer belt, "
     "PTFE tape face, a printed mouth-guide lip on the slot line, two 40x40 legs.",
     "local sheet shop + in-house lip. ~35"],
    ["3.3", "Tail strip", "1 unit. 620 x 40 strip at 828 carrying the tail of the bag while the mouth "
     "is in the bands, two legs.", "local sheet shop. ~15"],
    ["3.4", "Filament", "1 kg PETG (chute, plate lip, near the heater) and 1 kg PLA (slope 1). Print "
     "the running faces solid, then PTFE-tape them.", "any EU filament shop. ~40"],
], [0.45, 1.05, 3.05, 1.85])

h("4. The accumulation belt", 2)
table(["#", "Item", "What exactly", "Where"], [
    ["4.1", "QR camera", "1 unit. Fixed-mount USB 2D module on a small mast at 820, reading each sealed "
     "bag as it passes. Not the NT-90, that one is wired to the line at 2.1.",
     "amazon.de: Fixed Mount Barcodescanner USB 2D. 40 to 90"],
    ["4.2", "Photo-eye at the nose", "1 unit, from the batch at 7.11. The belt steps only when the "
     "bucket is parked and empty.", "as 7.11"],
    ["4.3", "Mast", "20x20 profile arm plus brackets for 4.1.", "as 1.2. ~15"],
], [0.45, 1.05, 3.05, 1.85])

h("5. The gantry and the 110 cells", 2)
table(["#", "Item", "What exactly", "Where"], [
    ["5.1", "XY belt gantry", "1 unit. X 3600 / Y 1500, belt drive not ball screw, NEMA23, closed-loop "
     "X, Y cantilevered under the rail. Send the Part A email to all three sellers and take the best "
     "DAP-Germany quote. Longest lead time on the whole sheet, send it first.",
     "alibaba: Jufeng WDT5050A, RYK50M (Jiayi), FUYU XYZ. 1,000 to 1,900"],
    ["5.2", "Motion controller", "MKS DLC32 V2.1, runs FluidNC over WiFi.",
     "aliexpress, seller Makerbase Official Store. 25 to 30"],
    ["5.3", "Drivers X and Y", "DM542 class x2 plus 1 spare. Skip if the gantry seller includes them.",
     "alibaba: Jkongmotor DM542. 5 to 13 each"],
    ["5.4", "Tip servo", "1 unit. RDS3225 metal gear, 25 kg, pick the 180 degree version.",
     "alibaba: DSSERVO RDS3225, Keyongbang. ~8"],
    ["5.5", "Bucket", "1 off-the-shelf Eurobox 300 x 200 x 120 PP, inside about 265 x 165, mounted long "
     "side along the belt. Drill two "
     "pivot holes. The 8 mm alu L-hanger, 270 forward of the carriage, stays DIY.",
     "amazon.de: Eurobox 30x20x12. ~8"],
    ["5.6", "Cell table", "40x80 profile frame 3500 x 1320, board top at 500, 6 adjustable feet.",
     "motedis.com: Aluprofil 40x80 Nut 8, cut to length, plus a local board. 250 to 350"],
    ["5.7", "Cell trays", "112 plus 5 spares. Loose open trays, 3 mm HDF or PP, outer about 245 x 160 x "
     "60, inner 239 x 154 so a 130 x 225 bag lies flat, QR label on the front wall. They sit in a low "
     "glued locating grid of about 20 mm on the board, pitch 250 x 165, and lift straight out for "
     "pack-out. One tray is the reject cell, one is a spare.",
     "local laser or CNC shop, DXF on request. 1.5 to 2.5 each"],
    ["5.8", "Floor legs", "2 lengths of 80x80 profile at 1550 plus brackets and anchors.",
     "motedis.com: Aluprofil 80x80. 60 to 90"],
    ["5.9", "Drag chain and cable", "15x30 chain, 4 m plus end brackets, 4-core shielded motor cable. "
     "Skip the chain if the gantry seller includes one.",
     "alibaba: bridge-type nylon drag chain, Zhongde. ~50"],
], [0.45, 1.05, 3.05, 1.85])

h("6. The expedition table", 2)
table(["#", "Item", "What exactly", "Where"], [
    ["E1", "Packing bench", "Worktop 2300 x 660 at 900 against the far wall, on a 40x40 profile frame.",
     "local + motedis. ~150"],
    ["E2", "Carrier sack", "600 x 600 sack holder on castors, rim at 700, at the packer's left elbow.",
     "local. ~40"],
    ["E3", "QR scanner", "2D scanner, USB, keyboard-wedge, not serial. A fixed-mount module screwed "
     "under the shelf is the tidier of the two: nothing sits on the worktop and you present the tray to "
     "a marked square. A presentation scanner on a stand reads just as well, it is only a lump on the "
     "bench. Not the NT-90, that one is already wired to ESP32-A on UART at the line.",
     "amazon.de: Fixed Mount Barcodescanner USB 2D / 2D Barcodescanner Praesentationsscanner Standfuss USB"],
    ["E4", "Label printer", "Only if there is no spare one already.",
     "amazon.de: Etikettendrucker 4x6 WLAN LAN Versandetiketten"],
    ["E5", "Camera", "1080p USB webcam, UVC, fixed focus. The cheap ones are fixed focus, which is what "
     "you want here. Autofocus hunts on a flat mat.", "amazon.de: USB Webcam 1080p Fixfokus UVC"],
    ["E6/E7", "Camera arm and light", "Gooseneck clamp arm with a 1/4 inch screw, clamped to the back "
     "edge of the bench, plus a clip-on USB LED bar at 5000 K. It holds a 60 g camera 650 mm up.",
     "amazon.de: Schwanenhals Halterung Tischklemme 1/4 Zoll / USB LED Leiste 5000K"],
    ["E8", "Foot pedal", "Single USB foot switch, programmable, PCsensor FS2020 family.",
     "amazon.de: USB Fussschalter programmierbar PCsensor"],
    ["E9", "Bench box and screen", "Pick ONE of the three routes below.", "see the routes"],
    ["E10", "Trolley", "400 x 800, 3 shelves, castors, nothing taller than 1100 so it rolls under the "
     "1550 rail and down the 485 corridor on the right of the cell table.",
     "amazon.de: Servierwagen 3 Etagen schmal. ~80"],
], [0.45, 1.05, 3.05, 1.85])

h("The bench box, three routes: pick one", 3)
table(["route", "what it is", "why"], [
    ["Network printer + tablet",
     "The printer sits on WiFi or a network cable and the line PC prints to it. A 10 inch tablet on a "
     "clamp arm runs the same Fully Kiosk page as the filling station. Android 14 or newer, or the USB "
     "webcam will not show up at all, and a powered USB-C hub with charge passthrough, or it flattens "
     "by lunchtime.",
     "Cleanest and cheapest. The worktop stays empty."],
    ["Network printer + mini PC",
     "19 inch monitor on a VESA clamp arm with a mini PC bolted to its back. Scanner, pedal and camera "
     "plug into the back of the mini PC.",
     "Nothing stands on the worktop either, and no Android caveats. ~300"],
    ["USB printer + laptop",
     "One used business laptop, ThinkPad T480 or EliteBook class, i5, 8 GB, 3 USB-A. The printer plugs "
     "straight into it.",
     "Cheapest if one is lying around, and its battery doubles as a UPS so a power blip does not reboot "
     "the station mid-parcel. The bench is busier. backmarket.de, refurbed.de"],
], [1.3, 3.1, 2.0])

h("7. Cabinet and electrics", 2)
table(["#", "Item", "What exactly", "Where"], [
    ["7.1", "24 V power supplies", "Mean Well LRS-350-24 x2, one for belts and pushers, one for the "
     "gantry. Genuine, bought in the EU: clones are the classic mystery fault.",
     "reichelt.de / meltbro.de. ~46 each"],
    ["7.2", "Cabinet", "800 x 600 x 250 IP54, 2 m DIN rail, about 40 terminals, 3 m of 40x40 duct, "
     "ferrule kit, glands, 2-pole 16 A main switch, C10 and C6 breakers.",
     "reichelt.de: Schaltschrank 800x600x250. 174 plastic / 269 steel"],
    ["7.3", "E-stop", "Mushroom, 22 mm, 2 NC, latching. Breaks driver enable and pusher power in "
     "hardware, not in software.", "reichelt.de: Not-Aus Schalter 22mm 2 Oeffner. ~36"],
    ["7.4", "E-stop relays K2, K3", "30 A module, 24 V coil, x2. The E-stop drops both coils and every "
     "driver loses its 24 V.", "alibaba: Aizesion 30A relay, ordinary version 24V. ~2 each"],
    ["7.5", "ESP32-A", "ESP32 DevKitC WROOM-32, 38 pin, CP2102, x2 (one spare).",
     "alibaba: Shengtaixin ESP32 38P CP2102 TYPE C. ~6"],
    ["7.6", "24 V input boards", "8-channel optocoupler isolation, input 24 V, output 3.3 V, NPN "
     "variant, DIN mount, x2.", "alibaba: Hualian HL-OI-VT-8. ~7 each"],
    ["7.7", "Relay board", "4-channel, 24 V coil, optocoupler input.",
     "alibaba: Southern Electronics relay module 4-way 24V. ~2"],
    ["7.8", "MCP23017", "I2C 16-bit GPIO expander x2. The ESP32's own pins are used up by the STEP, DIR "
     "and ENA lines.", "aliexpress: MCP23017 module I2C 16 bit. ~2"],
    ["7.9", "Bucks", "24 to 5 V 3 A for the ESP32, and 24 to 6 V 5 A for the bucket servo. Never feed "
     "the servo from the DLC32 5 V pin.", "aliexpress: LM2596 24V to 5V, DC-DC 24V to 6V 5A. ~5"],
    ["7.10", "H-bridges", "BTS7960 x3: one per rod actuator plus a spare.",
     "aliexpress: BTS7960 43A H-bridge. ~4 each"],
    ["7.11", "Photo-eyes", "E3F-DS30C4 diffuse M18, NPN NO, 6 to 36 V DC, 30 cm, cable 1 m or more. "
     "NOT the 5 V MCU variant. Order 15: that covers every sensor on the line plus spares.",
     "alibaba: Successpower E3F-DS30C4, Aotoro. ~3.5 each"],
    ["7.12", "Stack light", "3 layer, 24 V, red / amber / green with buzzer, at the stair opening.",
     "conrad.de: Signalsaeule 24V. 20 to 35"],
    ["7.13", "Door switch", "Magnetic reed contact NC on the 60 cm door: door opens, belts and gantry "
     "pause, START resumes.", "reichelt.de: Reedkontakt Magnetkontakt Aufputz. ~5"],
    ["7.14", "START button", "Green, 22 mm, 24 V LED, momentary, 1 NO.",
     "conrad.de: Drucktaster 22mm gruen 24V. 6 to 25"],
    ["7.15", "Network", "8-port gigabit switch and Cat6. The line PC on a fixed IP.",
     "reichelt.de: TP-Link TL-SG108. ~23"],
    ["7.16", "Cabling", "0.75 mm2 24 V wire blue and brown, 25 m 4-core shielded motor cable, 40 m "
     "3-core sensor cable, 12 m of 40x40 duct, labels.", "local electrical wholesaler. ~80"],
    ["7.17", "Line PC and screen", "The PC already owned, plus a 22 inch screen at the door showing the "
     "batch page.", "owned. 0"],
], [0.45, 1.05, 3.05, 1.85])

h("What is NOT on this sheet any more", 2)
para("The split process deleted these. They were on the earlier sheets, so do not re-order them.")
table(["dropped", "why"], [
    ["Pushers P2, P4 and P5", "The worker feeds the sealer by hand at the infeed plate. Only P1 and P3 "
     "are left, both 300 mm."],
    ["Slope 2, sealer pan, printed left and right guides", "All replaced by the one infeed plate."],
    ["Reject tray at the balance", "Every bag is sealed the same way; the gantry drops the failed ones "
     "in the reject cell at the end."],
    ["Photo-eyes PE5, PE5b, PE6", "They went with P4 and P5."],
    ["Sealer thermocouple and relay K1", "The FR-900 regulates itself and runs all shift, so it stays a "
     "plain wall plug."],
    ["Bins LF 221", "191 x 128 inside: a 225 mm bag will not lie flat. 110 loose trays instead."],
    ["Tray carts and the cart swap", "One fixed tray at the sealing spot, nothing to wheel."],
    ["The 22 x 5 cell map", "The sealer was turned 90 degrees, so the grid turned with it: 14 x 8 at "
     "250 x 165 pitch. The trays themselves are unchanged, just laid the other way."],
    ["Calibration weight, spare sealer bands, pneumatics", "Dropped earlier, still dropped."],
], [1.9, 4.5])

h("Rough total", 2)
table(["section", "low", "high"], [
    ["1. Belts, four of them", "1,500", "2,250"],
    ["2. Check corner", "350", "450"],
    ["3. Sealing spot", "100", "150"],
    ["4. Accumulation belt sensors", "55", "105"],
    ["5. Gantry, table and 110 trays", "1,600", "2,750"],
    ["6. Expedition table", "800", "1,100"],
    ["7. Cabinet and electrics", "650", "900"],
    ["Total, new items only", "about 5,000", "about 7,700"],
], [3.4, 1.5, 1.5])

para("Ask every seller outside the EU for DAP Germany in the first message: shipping is the line that "
     "surprises. Order the gantry first, it has the longest lead time.", size=9, italic=True, grey=True)

para("Rev 2026-09-01c. Replaces the 2026-08-31 versions: check first, seal second, expedition behind "
     "the gantry, and the FR-900 turned 90 degrees with the cell grid turned to match.",
     size=9, italic=True, grey=True)

# ---------------------------------------------------------------- write + check
os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)

d = Document(OUT)
text = "\n".join(p.text for p in d.paragraphs)
text += "\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
assert len(d.tables) == 20, len(d.tables)
assert len(d.inline_shapes) == 5, len(d.inline_shapes)
assert "—" not in text, "em dash slipped in"
for must in ("six steps", "TRAY at the sealing spot", "never moves his feet", "INFEED", "TURNED 90 DEGREES", "What turning the sealer changed", "14 x 8", "What to buy", "XY-2C",
             "E3F-DS30C4", "Eurobox", "NOT on this sheet", "DAP Germany", "PCsensor",
             "accumulation belt", "BEHIND THE GANTRY", "ducks under", "615", "u 85-3585", "reject cell"):
    assert must in text, must
words = len(text.split())
assert words < 4500, ("too long, keep it direct", words)
print("wrote %s | %d tables, %d images, %d words"
      % (os.path.abspath(OUT), len(d.tables), len(d.inline_shapes), words))
