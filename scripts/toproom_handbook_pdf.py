"""CBDOO Top Room — the handbook for Lukas: idea, room, full buy list with every link,
seller texts, electrical guide, build order, daily running, open items.

Writes ../pdf/CBDOO_TopRoom_Handbook_rev1.pdf
Run:  python scripts/toproom_handbook_pdf.py

Reuses the data of toproom_guide_pdf.py (flow, chosen links, gantry email) and
toproom_electrical_pdf.py (schematic + all electrical tables) so nothing is retyped
twice; adds the complete S1–S8 rows, the EU shop links, the belt enquiry text, the
build order and the batch/day/week routine from docs/TOPROOM_PRODUCT_LIST.md.
"""
import os
import sys
from urllib.parse import quote_plus

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import toproom_electrical_pdf as E          # noqa: E402
import toproom_guide_pdf as G               # noqa: E402
from reportlab.lib import colors            # noqa: E402
from reportlab.lib.pagesizes import A4, landscape  # noqa: E402
from reportlab.lib.units import mm          # noqa: E402
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate,  # noqa: E402
                                Spacer, Table, TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "pdf", "CBDOO_TopRoom_Handbook_rev1.pdf")
PNG = os.path.join(HERE, "..", "png")

p, table, link = E.p, E.table, G.link
H1, H2, P, SM, CELL = E.H1, E.H2, E.P, E.SM, E.CELL
H3 = E.ParagraphStyle("h3", parent=E.H2, fontSize=10.5, leading=13, spaceBefore=6, spaceAfter=2)


def sub(t):
    return p(t, H3)


# ---------------------------------------------------------------- EU / catalogue links
def s_reichelt(q): return "https://www.reichelt.de/index.html?ACTION=446&LA=446&nbc=1&q=" + quote_plus(q)
def s_conrad(q): return "https://www.conrad.de/de/search.html?search=" + quote_plus(q)
def s_amazon(q): return "https://www.amazon.de/s?k=" + quote_plus(q)
def s_motedis(q): return "https://www.motedis.com/en/search?q=" + quote_plus(q)
def s_schaefer(q): return "https://www.schaefer-shop.de/search?q=" + quote_plus(q)
def s_ali(q): return "https://www.aliexpress.com/w/wholesale-" + q.replace(" ", "-") + ".html"


# verified product pages go here (filled from the 2026-08-17 shop research); a search
# link is the fallback when a page could not be verified.
EU = {
    "psu": ("Mean Well LRS-350-24, EUR 45.99 (meltbro.de, verified in stock)", "https://meltbro.de/mean-well-lrs-350-24-netzteil-350w-24v-ultraflach-30mm-zb-ender-3-cr-10.html", "meltbro.de; alt amazon.de B07F45JCQP - reichelt does not stock it"),
    "estop": ("Schneider XB4BS8444 E-stop 22 mm, 2 NC, twist release, EUR 35.80", "https://www.reichelt.de/de/de/shop/produkt/pilzdrucktaster_not-aus_2_effner_fuer_22_mm-221641", "reichelt.de, verified; a generic 'Not-Aus 22mm 2 Oeffner' on conrad.de is ~EUR 10-15 if you want cheaper"),
    "cabinet": ("Rittal AX 800 x 600 x 300 steel, IP66, with plate, EUR 268.80 (preferred: steel = earth + heat)", "https://www.reichelt.de/de/de/shop/produkt/kompakt-schaltschrank_ax_800_x_600_x_300mm-327970", "reichelt.de, verified"),
    "cabinet_alt": ("Fleet Pro 800 x 600 x 260 ABS, IP67, EUR 174 (plastic alternative)", "https://www.reichelt.de/de/de/shop/produkt/schaltschrank_-_fleet_pro_800_x_600_x_260_mm_ip67_grau-439651", "reichelt.de, verified"),
    "prof4080": ("Aluprofil 40x80L I-Typ Nut 8, cut 50-1980 mm", "https://www.motedis.com/de/Aluprofil-40x80L-I-Typ-Nut-8", "motedis.com, verified page (price shown on site)"),
    "prof8080": ("Aluprofil 80x80L I-Typ Nut 8", "https://www.motedis.com/de/Aluprofil-80x80L-I-Typ-Nut-8", "motedis.com, verified page"),
    "prof2020": ("Aluprofil 20x20 B-Typ Nut 6", "https://www.motedis.com/de/Aluprofil-20x20-B-Typ-Nut-6", "motedis.com, verified page"),
    "eurobox": ("Industriebehaelter 300 x 200 x 120 PP, pack of 5 = EUR 54.90 net (kaiserkraft) - or any 'Eurobox 30x20x12' on amazon.de ~EUR 8", "https://www.kaiserkraft.de/behaelter-zum-aufbewahren/stapelkaesten-und-kisten/industriebehaelter/volumen-5-l-lxbxh-300-x-200-x-120-mm-ve-5-stk/p/M1007885/", "kaiserkraft.de, verified; amazon.de search: " + s_amazon("Eurobox 30x20x12")),
    "ftdi": ("DELOCK 67382 USB to RS-232 DB9 socket, FTDI, 1.8 m, EUR 18.22 (also 66461 DB9 plug 0.5 m, EUR 17.20 - check the balance's port gender)", "https://www.reichelt.de/de/de/shop/produkt/usb_konverter_a_zu_rs-232_sub-d_9_buchse_ftdi_1_8_m-420502", "reichelt.de, verified"),
    "start": ("Schneider XB5AW33B5 green LED button 24 V, 1NO+1NC, momentary, EUR 25.22", "https://www.reichelt.de/de/de/shop/produkt/leuchtdrucktaster_harmony_xb5_kunststoff_gruen_22mm_1s_1_-382268", "reichelt.de, verified"),
    "switch": ("TP-Link TL-SG108 8-port gigabit, EUR 22.90", "https://www.reichelt.de/de/de/shop/produkt/switch_8-port_gigabit_ethernet-130389", "reichelt.de, verified"),
    "igus": ("igus DLE-LG-0002 belt gantry (quote / configurator; larger sizes on request)", "https://www.igus.de/product/dle-lg-0002", "igus.de, verified"),
    "dm542t": ("OMC DM542T from the EU warehouse, EUR 46.49 (RatRig, PT) - EU fallback only, CN is 5-13", "https://ratrig.com/stepper-driver-omc-dm542t.html", "ratrig.com, verified"),
    "mcp": ("MCP23017 I2C expander module", s_ali("MCP23017 module I2C 16 bit"), "AliExpress search"),
    "buck5": ("LM2596 buck 24 V to 5 V 3 A", s_ali("LM2596 buck converter 24V to 5V 3A"), "AliExpress search"),
    "buck6": ("Buck 24 V to 6 V 5 A adjustable", s_ali("DC-DC buck converter 24V to 6V 5A adjustable"), "AliExpress search"),
    "dlc32": ("MKS DLC32 V2.1 (Makerbase official)", s_ali("MKS DLC32 V2.1 Makerbase official"), "AliExpress search - pick the seller named Makerbase Official Store"),
    "terminals": ("Phoenix UT 2,5 feed-through terminal, EUR 0.99 each from 50 (+ UT 2,5 PE green/yellow EUR 2.97)", "https://www.reichelt.de/de/de/shop/produkt/universal-terminal_0_14_-_2_5_mm_grau-55942", "reichelt.de, verified"),
    "mainsw": ("2-pole main switch 16 A DIN", s_reichelt("Hauptschalter 2-polig 16A Hutschiene"), "reichelt.de search (not verified)"),
    "mcb": ("Siemens 5SL6110-7 C10 1-pole, EUR 10.90 (+ a C6 from the same range)", "https://www.reichelt.de/de/de/shop/produkt/leitungsschutzschalter_char_c_10_a_1_polig-155579", "reichelt.de, verified; C6: " + s_reichelt("leitungsschutzschalter C6 1-polig")),
    "duct": ("Wiring duct 40x40, 1 m, EUR 3.80 - buy 3", "https://www.reichelt.de/de/de/shop/produkt/verdrahtungskanal_40x40_mm_1000_mm-338227", "reichelt.de, verified"),
    "vibr": ("Anti-vibration rubber mounts M8 30x30", s_ali("anti vibration rubber mount M8 30x30"), "AliExpress search"),
    "ptfe": ("PTFE adhesive tape 50 mm high temp", s_ali("PTFE adhesive tape glass fiber 50mm high temperature"), "AliExpress search"),
    "e3f_eu": ("Omron E3F2 diffuse M18 (EU alternative)", "https://www.automation24.de/", "automation24.de"),
    "cable": ("4-core shielded 0.5 mm2 (LiYCY)", s_ali("4 core shielded cable 0.5mm2"), "AliExpress search / local wholesaler"),
    "reed": ("Magnetic reed door contact, NC, surface mount (any alarm-type MC-38)", s_reichelt("Reedkontakt Magnetkontakt Aufputz"), "reichelt.de search / any electronics shop"),
}


def eu(key):
    name, url, shop = EU[key]
    return link(url, name) + f" <font color='#616e7c'>({shop})</font>"


# ---------------------------------------------------------------- the complete rows, S1..S8
# (item, qty, spec, where / link / pick, est €)
A = G.A
S = {}
S["S1 — Load spot + buffer belts"] = [
    ("1.1 Buffer belt conveyor", "1 now, 1 more later (never a 3rd)", "food-grade PVC belt, alu frame, 600 x 3450 (room measured 4.2 x 8 m, 2026-08-18), NEMA23 stepper + driver, legs to 900 mm belt top, 40 mm side rails, end pulley 25-30 mm at the discharge end",
     link(G.BELT_A, "Candidate A - Custom Food-Grade PVC conveyor") + "<br/>" + link(G.BELT_B, "Candidate B - LANGLE non-standard") + "<br/>made to order; same order as 2.1; see the belt enquiry text and checklist", "450-700 ea"),
    ("1.2 Lane dividers + side guides", "2 sets", "20x20 profile + angle brackets, 2 dividers per belt = 3 lanes x 200 mm (DECIDED 2026-08-18: 4 lanes left only 5 mm round a 130 mm bag with profile dividers). Cut list: 4 x 3450 mm dividers (2 belts) = 13.8 m + 8 angle brackets; the 2.3 NT-90 arm and 2.5 side guides come from the same profile - order 4 x 3.5 m (dividers, one piece each) + ~8 m in 2 m lengths", eu("prof2020"), "~90"),
    ("1.3 Photo-eyes PE1, PE2", "2 of the 15", "diffuse M18, NPN NO, DC 6-36 V, 30 cm", link(G.PE, "Successpower E3F-DS30C4 (Aotoro) - pick NPN NO, order 15") + "<br/>EU alternative: " + eu("e3f_eu"), "3.5 ea"),
    ("1.4 START button", "1", "green, 22 mm, 24 V LED, momentary, 1 NO", eu("start"), "~25"),
    ("1.5 Tote stand", "1", "small table at 800 mm for the tote of bags", "local / DIY", "~20"),
]
S["S2 — Main belt + QR + P1"] = [
    ("2.1 Main belt conveyor", "1", "300 x 3200 (was 3600: with TWO buffer belts ending at u 3360 the belt only has to reach u ~3580; keep 3600 if it is already quoted, either works), PVC, alu frame, NEMA23 stepper + driver, belt top 900, <b>NO side rails</b> (bags come onto it across the aisle edge from the buffer noses and leave it across the far edge at P1 - seller rails would block both; 2.5 fits our own guides where nothing crosses), indexes one row and stops on PE3", "same seller, same order as 1.1", "380-480"),
    ("2.2 End stop + PE3", "1", "bent 2 mm alu stop face at u 540 (160 mm before the belt end) so the stopped bag sits at u 540-670, centred on the pan and on P1; + photo-eye", "DIY + photo-eye as 1.3", "~15"),
    ("2.3 NT-90 bracket", "1", "20x20 profile arm, scanner ~150 mm above the label", "DIY, profile as 1.2 (NT-90 owned)", "~15"),
    ("2.4 Pusher P1", "1", "over the main-belt end. " + "24 V DC rod-type electric linear actuator, 300 mm stroke, the FASTEST speed option on the listing (>= 100 mm/s wanted; a bag is 30 g, so take the lowest-force / highest-speed variant), built-in end limit switches (2-wire auto-cutoff), rear clevis + front hole. A 150 x 40 x 3 alu bar bolted to the rod end pushes the bag on its bottom edge off the belt end onto slope 1 3-5 mm above the surface. Body in the aisle (v ~3140-3590 at u 530-680), bar rests at the belt's aisle edge. End position = where the body is bolted + stroke: no controller, no encoder, every push is 'off the edge, gravity finishes'.",
     link(G.ACT, "Industrial 12/24 V High Linear Actuator (Alibaba) - pick 24 V, fastest speed; order 6 = 3 x 300 mm (P1, P3, spare) + 3 x 100 mm (P4, P5, spare)"), "40-60"),
    ("2.5 Side guides", "-", "20x20 profile on the main belt, our own: aisle side from the end stop to u 2130 only (open at the buffer noses), far side everywhere except the P1 push-off gap u 480-730", "as 1.2", "~20"),
]
S["S3 — Slope 1 + balance / double check + pusher P3 (P2 + reject tray dropped)"] = [
    ("3.0 Slope 1 (3D printed)", "1", "chute from the main-belt discharge edge down to the balance pan. Saad prints it once the belt is here and the end-pulley diameter is measured - the pulley radius sets the top edge. Fall 20-30 deg, PTFE tape on the running face, 2 low side walls so the bag stays square. PLA is fine here (no heat)",
     "printed in-house - design after the belts arrive", "~5 filament"),
    ("3.1 Precision balance", "1", "0.01 g, 1100 g, RS232, 130 mm pan (XINGYUN XY-2C, Saad's choice, same family as the filling station)",
     link(G.XY2C, "XY-2C 0.01 g (Himmel Changzhou)") + "<br/><b>order WITH the RS232 interface</b>; ask continuous-output mode + protocol sheet + DB9 cable. Fallback: Kern PFB 600-2, kern-sohn.com, ~350", "~70-90"),
    ("3.2 Check object", "-", "any known 100-200 g object for the 10 s morning check (formal F1 weight dropped)", "-", "0"),
    ("3.3 Plinth + anti-vibration pads", "1", "40x40 profile frame on its own feet (never on a belt frame). <b>Pan top is not 900 any more</b> - it sits one slope-fall below the main belt (~840: slope 1 runs 140 mm in v, falls ~60 at ~23 deg). Plate at u 480-730 (100 mm further from the wall than first drawn, so P3's body fits behind it). Height fixed on the built line, legs adjustable",
     eu("vibr") + " + profile as 1.2", "~90"),
    ("3.4 Pan plate + PTFE tape", "1", "250 x 250 x 2 mm alu on the balance, PTFE tape on top, soft stop lip (foam/PTFE) on the FAR edge at the mouth line v 4277 so a bag sliding off slope 1 stops on the pan with its mouth already registered", "DIY + " + eu("ptfe"), "~15"),
    ("3.5 Pusher P2 (reject)", "-", "<b>DROPPED 2026-08-18 (review).</b> There is no place for a third rod body on the pan axis: toward the main belt it would push the open MOUTH and drive the bag back up slope 1; toward the wall or the table its ~450 mm body collides with P3 / P4 / the bin table. "
     "A FAIL bag now goes on like a PASS: sealed, dropped by the gantry into the <b>reject cell</b> of the table (software). Downstairs: cut 10 mm below the seal, refill, run it again (215 mm bag still in the guide's range)", "-", "0"),
    ("3.5b Pusher P3 (pan -> sealer slope)", "1", "24 V rod actuator, 300 mm stroke, same as 2.4, body BEHIND the balance (u 30-480, straight, rod ~5 mm over the pan) with the bar reaching over the pan. <b>Faces slope 2</b>: pushes EVERY weighed bag (pass and fail) off the pan onto the sealer slope, on the bag's side seam",
     "same listing and order as 2.4 - 24 V, 300 mm, fastest speed", "40-60"),
    ("3.6 Reject tray", "-", "<b>DROPPED 2026-08-18</b> with P2 (3.5): rejects are sealed and sorted into the reject cell by the gantry", "-", "0"),
    ("3.7 Photo-eye PE4", "1 of the 15", "bag landed on the pan (arms the weigh)", "as 1.3", "3.5"),
    ("3.8 USB-RS232 adapter", "1", "FTDI FT232 chip (Prolific clones drop bytes), DB9", eu("ftdi") + "<br/>example seen: " + link(G.FTDI, "Mindpure USB-RS232 DB9 (Alibaba)"), "~12"),
]
S["S4 — Slope 2 + sealer pan + printed guides + pushers P4 P5 (no belt)"] = [
    ("4.1 Slope 2 (3D printed)", "1", "chute from the balance pan down to the sealer pan. Same build as 3.0, fall 20-30 deg, PTFE tape face. <b>PETG or ABS, not PLA</b> - it ends next to the FR-900 heater block. Printed once the heights are fixed on the built line",
     "printed in-house", "~8 filament"),
    ("4.2 Sealer pan", "1", "flat 200 x 250 x 2 mm alu/SS tray at the foot of slope 2 (u 860-1060), PTFE tape face, 2 mm lip on the FR-900 edge so the bag stops square at u 925-1055. This is where the bag waits for P5 and P4. Its top sits one slope-fall below the balance pan (~800: slope 2 runs ~80 mm, falls ~40) - the FR-900 belt top comes down to match (~800)",
     "local sheet-metal shop (take the room drawing + one real bag)", "~35"),
    ("4.3 Printed guide, LEFT + RIGHT parts", "2", "two-piece V that sits on the sealer pan: the bag lands between them, they square it and lead its mouth into the band gap so the mouth edge arrives 22 mm over the band line. Slotted mounting so the V opening is tuned on the line for 145 / 185 / 225 mm bags. <b>PETG or ABS</b> (heat)",
     "printed in-house - design after the FR-900 is placed and slope 2 is measured", "~10 filament"),
    ("4.4 Photo-eyes PE5, PE5b, PE6", "3 of the 15", "PE5 bag on the sealer pan, PE5b mouth against the printed guide, PE6 bag entered the bands", "as 1.3", "3.5 ea"),
    ("4.5 Pusher P4 (into the sealer)", "1", "24 V rod actuator, <b>100 mm stroke</b>, same series as 2.4. <b>Faces the ENTRANCE side of the FR-900</b> - the feed stroke: pushes the bag ~100 mm off the sealer pan, between the printed guides, onto the FR-900 belt in one go (once the belt has the base, the bag is gone). Body sits on the TABLE side of the pan (v ~4300-4350, u 665-915, out of every bag path); an L-shaped bar reaches back over the bag's side seam. A 300 body would lie across the balance",
     "same listing and order as 2.4 - 24 V, 100 mm, fastest speed", "35-50"),
    ("4.6 Pusher P5 (front side of the sealer)", "1", "24 V rod actuator, <b>100 mm stroke</b>, same series as 2.4. <b>Faces the FRONT side of the FR-900</b>, across P4's stroke: pushes the bag on its BOTTOM edge toward the bands until PE5b sees the mouth edge on the guide (v 4277), then the H-bridge is switched off - it stops mid-stroke, so one actuator serves 145 / 185 / 225 mm bags (a fixed end position could not). Body hangs ABOVE the main belt (rod at Z ~1000, v 3780-4030, u 925-1055), the bar drops 195 mm to 5 mm over the pan; there is only 140 mm of floor between the main belt and the pan row",
     "same listing and order as 2.4 - 24 V, 100 mm, fastest speed", "35-50"),
    ("4.7 Filament", "-", "1 kg PETG (slope 2 + the printed guides, both near the sealer) + 1 kg PLA (slope 1). Print the running faces solid, then PTFE-tape them", "any EU filament shop", "~40"),
]
S["S5 — Sealer (owned FR-900) — add-ons"] = [
    ("5.1 'Sealer ready' sensor", "-", "<b>DROPPED 2026-08-18.</b> Was a K-type thermocouple + MAX6675 on ESP32-A with an M6 probe screwed into the heater block. "
     "It only existed to tell the PC when the sealer was hot again after 5.2 switched it off - and 5.2 is gone too. "
     "The FR-900 regulates itself and runs all shift; its own 0-300 C display is the 'is it hot' check", "-", "0"),
    ("5.2 Sealer power relay K1", "-", "<b>DROPPED 2026-08-18.</b> Was a 24 V / 30 A relay switching the FR-900 mains. "
     "Switching a 500-700 W band heater off every evening only bought a 5-10 min warm-up and needless thermal cycling of the PTFE bands. "
     "The sealer now stays plugged into the wall and the worker switches it on in the morning. K2 and K3 (8.14) are unaffected - order 2, not 3", "-", "0"),
    ("5.3 Photo-eye PE7", "1 of the 15", "bag exited the nose", "as 1.3", "3.5"),
    ("5.4 FR-900 spares", "-", "not bought up front; when the bands glaze/fray, ask the FR-900 seller", "-", "0"),
    ("5.5 Stand / feet", "-", "FR-900 horizontal, bag flat: belt on the aisle side, head + bands on the table side, <b>belt top ~800</b> (= sealer pan; the nose must stay above the bucket rim ~780), head ending 15 mm before the table front, nose past the parked bucket, no leg under the nose", "-", "~0"),
]
S["S6 — Gantry + bucket + cell table"] = [
    ("6.1 XY belt gantry, assembled", "1", "X 3600 / <b>Y 1500</b> cantilevered (park under the nose to bin row 5 = 1480 mm of bucket travel; 1200 was 280 short), Y body <= 1700, NEMA23, closed-loop X, limit switches, ships assembled",
     link(G.G_A, "A - JUFENGJK WDT5050A (ask first)") + "<br/>" + link(G.G_B, "B - RYK50M (Dongguan Jiayi)") + "<br/>" + link(G.G_C, "C - FUYU (belt, XY only, ONE unit)") + "<br/>send the gantry email to all three; EU alternative: " + eu("igus"), "1,000-1,900"),
    ("6.2 Stepper drivers X, Y", "2 of the 8", "DM542 class (or CL57T + encoder motor for closed-loop X)", "same order as 8.4; skip if the gantry seller includes drivers; EU stock: " + eu("dm542t"), "5-13 ea"),
    ("6.3 Motion controller", "1", "MKS DLC32 V2.1 (ESP32 CNC board, FluidNC, G-code over WiFi), board only", "preferred: " + eu("dlc32") + "<br/>fallback: " + link(G.DLC32, "MKS DLC32 V2.1 (Yiqi, cheap - order 2)"), "9-35"),
    ("6.4 Limit switches", "4", "usually included with the gantry", "ask the gantry seller; else AliExpress 'SS-5GL micro limit switch'", "2-6 ea"),
    ("6.5 Tip servo", "1", ">= 20 kg.cm, metal gear, 180 deg", link(G.SERVO, "DSSERVO RDS3225 - pick 180 deg"), "~8"),
    ("6.6 Bucket + yoke + pivots", "1", "off-the-shelf box 300 x 200 x 120 (inside ~265 x 165 x 115), smooth PP, no lid, 2 pivot holes drilled in the long walls; yoke = 20x40 profile spine + 40x40 vertical ~700 mm down from the Y carriage, bucket centre 270 mm forward of it; bucket floor ~660 / rim ~780 (100 over the cell walls, 20 under the FR-900 belt top); tip servo on the yoke arm (DIY)", eu("eurobox"), "~10-20"),
    ("6.7 Cell table", "1", "40x80 profile frame 3630 x 1250, board top at 500 (was 550: keeps the bucket clear of the cell walls with the lower FR-900), 18 mm board, 6 adjustable feet; a low locating grid (6.8) is glued on top and the 110 trays drop into it", eu("prof4080") + " + local board (Lukas local)", "250-350"),
    ("6.8 Cell trays (replace the 110 bins; NOT a glued lattice - changed 2026-08-28)", "110 (+5)", "loose open trays, 3 mm HDF / PP, outer ~160 x 245 x 60, inner ~154 x 239: a 130 x 225 bag lies flat with room. They sit in a low glued locating grid (~20 mm strips) on the board, 22 x 5, pitch 165 x 250, and lift straight out - the worker carries the whole tray to the packing bench (EXPEDITION_TABLE.md trolley flow), QR label on each tray front, trays return to their same slots. One slot (row 1, under the nose) is the <b>reject cell</b>. Why not bins: every catalogue bin that fits the 165 pitch is too small inside (SSI Schaefer LF 221 = 191 x 128 inside, open grip front) and a bigger bin breaks the pitch, the table and the gantry strokes. Why not the glued lattice: cells could not be lifted out for pack-out (Saad, 2026-08-28)",
     "local laser / CNC cutter (DXF on request), trays glued/folded from the same sheet (Lukas local)", "150-250"),
    ("6.9 X-rail floor legs", "2", "80x80 profile 1550 (X rail underside 1550: the Y arm rides at 1450-1510, 100 mm over the 1350 mm FR-900 head) + floor plates + M10 floor anchors + a 40x80 brace to the table frame. Not wall legs: the X rail stands ~2 m from the far wall in the measured room (skip if you take the seller's floor stand)", eu("prof8080"), "80-120"),
    ("6.10 Photo-eye PE8", "1 of the 15", "bag in bucket", "as 1.3", "3.5"),
    ("6.11 Drag chain + cable", "4 m", "15x30 chain (or 15x20), 4-core shielded motor cable, 6-core signal", link(G.CHAIN, "Zhongde nylon drag chain - 15x30 if offered") + " + " + eu("cable"), "~50"),
]
S["S8 — Control cabinet + electrics + network"] = [
    ("8.1 ESP32-A", "2 (1 + spare)", "ESP32 DevKitC, WROOM-32, 38 pin, CP2102, Type-C", link(G.ESP32, "Shengtaixin ESP32 38-pin - pick 'ESP32 38P CP2102 TYPE C'"), "~3 ea"),
    ("8.2 24 V input boards", "2", "8-channel optocoupler isolation, DIN rail: Input 24V, Output 3.3V, -N (NPN) variant", link(G.OPTO, "Hualian HL-OI-VT-8"), "~7 ea"),
    ("8.3 Relay board", "1", "4-channel, 24 V coil, optocoupler input", link(G.RELAY4, "Southern Electronics - pick 4-way, 24V"), "~2"),
    ("8.4 Stepper drivers", "2 (+1 spare)", "DM542, 4.2 A: gantry X, gantry Y only. The three belts arrive WITH the belt seller's motor + driver (1.1 / 2.1) - we do not buy those; the pushers are 24 V rod actuators (no stepper driver). Skip these too if the gantry seller includes drivers", link(G.DM542, "Jkongmotor - pick the DM542 option"), "5-13 ea"),
    ("8.4b H-bridge modules for the pushers", "4 (+1 spare)", "BTS7960 43 A dual half-bridge module (or IBT-2), 24 V motor side, 3.3 V logic OK; one per pusher (P1 P3 P4 P5), extend / retract from the 2nd MCP23017, no PWM (full speed; the actuator's own end switches stop it - except P5, which the firmware stops on PE5b)", "AliExpress 'BTS7960 43A motor driver module' - any seller", "~4 ea"),
    ("8.5 24 V PSU", "2", "Mean Well LRS-350-24 - genuine, EU", eu("psu"), "~46 ea"),
    ("8.6 E-stop", "1", "mushroom 22 mm, 2 NC, latching - drops K2/K3 = driver power", eu("estop"), "~36 (or ~12 generic)"),
    ("8.7 Stack light", "1", "24 V, green/amber/red + buzzer, above the door on the inside, visible from the corridor when the door opens (the room HAS a 60 cm door - measured 2026-08-18)", link(G.TOWER, "Warning tower light - pick 3 layer, DC 24V, with buzzer"), "20-35"),
    ("8.8 Door switch (optional, recommended)", "1", "magnetic reed contact on the 60 cm door -> spare input (opto board 2 / IN4): door opens = belts + gantry pause, START resumes. Back on the list 2026-08-18 - the room turned out to have a door", eu("reed"), "~5"),
    ("8.9 Cabinet + rail + terminals", "1", "800 x 600 x 250 with plate, IP54+, 2 m DIN rail, ~40 terminals, 3 m 40x40 duct, ferrules, glands, 2-pole main switch 16 A, C10 + C6 breakers",
     eu("cabinet") + "<br/>" + eu("cabinet_alt") + "<br/>" + eu("terminals") + "<br/>" + eu("mainsw") + "<br/>" + eu("mcb") + "<br/>" + eu("duct"), "250-350"),
    ("8.10 Network", "1", "8-port gigabit switch + Cat6; PC on a fixed IP; WiFi AP if the room has no coverage", eu("switch"), "~23"),
    ("8.11 Cabling", "-", "0.75 mm2 24 V wire (blue/brown), 4-core shielded motor cable 25 m, 3-core sensor cable 40 m, 40x40 duct 12 m, labels (room 4.2 x 8 m: cabinet to the X rail is ~3.5 m, belts are 3450)", "local electrical wholesaler", "~80"),
    ("8.12 PC + screen", "owned", "2 USB + Ethernet; 22 in screen by the door showing the batch page", "owned", "0"),
    ("8.13 Spare photo-eyes + fuses", "3 + set", "in the 15 of 1.3; 5 x 20 glass fuses", "as 1.3", "~10"),
    ("8.14 E-stop power relays K2, K3", "2", "Aizesion 30 A module, 24 V coil (order 2 - was 3 before the sealer relay K1 was dropped, see 5.2)", link(G.RELAY30, "Aizesion 30 A relay x2 - 'ordinary version 24V'"), "~2 ea"),
    ("8.15 MCP23017 I2C expander", "2 (+1 spare)", "#1: photo-eyes, START, E-stop monitor in; relay board out. #2: the 8 pusher lines (4 x extend / retract) on GPB0..GPB7", eu("mcp"), "~2 ea"),
    ("8.16 Buck 24 -> 5 V 3 A", "1", "ESP32-A supply", eu("buck5"), "~2"),
    ("8.17 Buck 24 -> 6 V 5 A", "1", "bucket servo supply", eu("buck6"), "~3"),
]

TOTALS = [
    ["Section", "Low EUR", "High EUR"],
    ["S1 buffer belts (1 now; 2 x 600 x 3450 eventually)", "550 / 1,100", "800 / 1,600"],
    ["S2 main belt + QR + P1", "460", "580"],
    ["S3 slope 1 / balance / pusher P3 (P2 + tray dropped)", "250", "380"],
    ["S4 slope 2 / sealer pan / printed guides / P4 P5", "180", "300"],
    ["S5 sealer (PE7 only; 5.1 + 5.2 dropped)", "4", "10"],
    ["S6 gantry + table + cell trays", "1,600", "2,800"],
    ["S8 cabinet + electrics + network", "650", "850"],
    ["Total, first batch of orders (1 buffer belt)", "~3,700", "~5,600"],
    ["Total with both buffer belts", "~4,300", "~6,500"],
]

LANES = [
    ["Lane", "What comes from it", "Why", "Lead"],
    ["Alibaba (made to order)", "the belts, the XY gantry, the balance", "nobody stocks a 600 x 3450 mm stepper-driven belt; it is built for you", "3-8 weeks"],
    ["Alibaba / AliExpress (catalogue parts)", "linear modules, photo-eyes, drivers, ESP32/DLC32, servo, relays, boards, drag chain, tower light", "same factories, single units", "1-3 weeks"],
    ["EU shops (local, fast, real warranty)", "Mean Well PSU, E-stop, cabinet + rail + terminals, structural profile, cable, switch, START button", "safety parts and anything heavy: shipping and returns from CN cost more than the saving", "2-7 days"],
    ["Local", "sheet-metal parts (S4), table board + cell trays + locating grid, tote stand, wire", "one visit each", "days"],
]

ORDER_SEQ = [
    "1. Gantry: send the gantry email (Part 3) to Jufeng, RYK and FUYU today - longest lead time (4-8 weeks). Attach png/Room_4x8_Layout.png (the measured 4.2 x 8 m room).",
    "2. Belts: the belt enquiry text (Part 3) to candidates A and B, one seller, one order: 1 buffer + 1 main now, the 2nd buffer later. 3-5 weeks.",
    "3. Balance XY-2C WITH RS232, pushers (6 x 24 V rod actuators: 3 x 300 + 3 x 100 mm), and one basket with every small part (S5, 6.2-6.5, 6.11, 8.1-8.4, 8.7, 8.14-8.17). 2-3 weeks.",
    "4. EU shops: PSU x2, E-stop, cabinet + rail + terminals + breakers, profile, START button, FTDI cable, switch. Days.",
    "5. Local: sheet-metal visit (S4, take the room drawing and one real bag), table board + cell trays + locating grid (laser/CNC shop), tote stand, wire.",
]

BELT_ENQUIRY = """Hello, I need 2 small PVC belt conveyors, aluminium frame, food grade white belt, for a packaging room in Germany.
Belt A: 600 mm wide x 3450 mm long, with 40 mm side rails. Belt B: 300 mm wide x 3200 mm long, WITHOUT side rails (bags enter and
leave it across the belt edges; we fit our own guides). (If it works I will order 1 more of Belt A later.)
All with: NEMA23 stepper motor + driver (I need to index the belt step by step, not run it continuously), belt surface height 900 mm
on adjustable legs, and a small diameter end pulley (25-30 mm) at the discharge end so a flat bag can transfer
across a 25 mm gap onto the next belt. Please quote both, DAP Germany, and tell me the crate sizes and the lead time.
Please confirm the end pulley diameter and send a drawing."""

CHECK_BELTS = [
    "End pulley diameter at the discharge end in mm - must be 25-30. If the seller only builds 50 mm+ pulleys, ask for a knife-edge / nose-bar transfer instead. This one spec decides whether a flat bag crosses the 25 mm gap.",
    "NEMA23 stepper motor + driver included - not an AC gear motor, not a speed controller. The belt must move a fixed 245 mm step and stop, ~100 times per batch.",
    "Belt top 900 mm on adjustable legs, 230 V 50 Hz, food-grade white PVC. 40 mm side rails on Belt A only - Belt B (main) must come with NONE (bags cross both its edges).",
    "Price DAP Germany (delivered, duty paid) + crate dimensions + lead time.",
    "A drawing before production, and the price for 1 more 600 x 3450 belt later.",
]
CHECK_PUSHERS = [
    "SIX actuators of the same series in one order: 3 x 300 mm stroke (P1, P3 + spare) and 3 x 100 mm stroke (P4, P5 + spare), all 24 V. (P2 was dropped 2026-08-18.)",
    "Speed: pick the FASTEST option on the listing (>= 100 mm/s wanted). Force is irrelevant - a bag is 30 g - so take the lowest-force / highest-speed variant. If the fastest is 40 mm/s, ask for the high-speed version.",
    "End switches: built in at both ends, 2-wire type (reverse polarity = reverse direction, it stops itself at the ends). If they only have the 4-wire type, say so - we would need the switch wires back to the MCP.",
    "Duty cycle >= 30 % (~100 pushes per batch, ~3 s each), IP54 or better is enough (dry room).",
    "Rear clevis / mounting bracket and the front rod-end hole INCLUDED (the alu bar bolts to that hole).",
    "Stroke = rod travel; retracted length and extended length in mm for BOTH strokes (we place each body from them; we assumed ~stroke + 150 mm retracted). Can the 100 mm unit be stopped mid-stroke by cutting power (P5 is stopped on a photo-eye, not at its end switch)?",
    "Price DAP Germany, lead time; ask for air if sea is 40+ days.",
]
CHECK_BALANCE = [
    "Ordered WITH the RS232 interface (it is optional on the XY-2C listing). Without it the PC cannot read the weight and there is no auto-check.",
    "Continuous output mode available; ask for the protocol / command sheet (baud rate, frame format) and a DB9 cable.",
    "230 V adapter, 0.01 g, external calibration, 130 mm pan.",
]
CHECK_GANTRY = [
    "Belt drive both axes, X 3600 / Y 1500 cantilevered (Y body <= 1700), NEMA23, closed-loop X preferred, limit switches both ends, ships assembled and tested.",
    "Does the X body ship in one 3.9 m piece or two joined sections? (staircase)",
    "Drivers / controller included or bare? Quote both. mm of travel per motor revolution for each axis (FluidNC needs it).",
    "Allowable moment at the Y carriage >= 30 N.m (3 kg on a yoke 700 mm below and 270 mm in front of the carriage: ~8 N.m static, ~12 N.m at 2 m/s2 - 30 is our margin). STEP or DXF with the quote.",
    "Price DAP Germany, lead time, warranty. FUYU: say 'belt drive, XY only, ONE unit' (their listing shows MOQ 2 and ball screw options).",
]

BUILD = [
    ["#", "Step", "Check"],
    ["1", "Table: cut and bolt the 3630 x 1250 x 470 frame at u 185-3815 / v 4520-5770, 18 mm board top at 500, glue the low 22 x 5 locating grid on it and drop in the 110 trays (tray walls 60, pitch 165 x 250; row 1 nearest the sealer). Level.", "every tray inner >= 150 x 235; a flat 20 g bag lies in any tray without touching a wall; any tray lifts straight out by hand"],
    ["2", "Floor legs + X rail: 80x80 legs at u = 85 and 3915, v 5950-6030, floor plates + anchors + a brace to the table frame; X rail underside at 1550, parallel to the table front +/-2 mm end to end.", "string line along the rail; the Y arm's underside is 100 mm over the FR-900 head"],
    ["3", "Y arm on the X carriage: level, sag at the tip.", "< 2 mm sag at 1500 out"],
    ["4", "Yoke + bucket: 700 down, bucket centre 270 forward, bucket floor ~660 / rim ~780, servo on the yoke arm. Push the carriage by hand from Y 120 to 1605 and out to park (u 2000 / v 4165).", "bucket clears every cell wall by ~100 and sits under the FR-900 nose"],
    ["5", "FR-900: horizontal, belt on the aisle side, head on the table side, head ending 15 mm before the table front (v 4505), nose at u 1910, nothing under the nose. Belt top comes DOWN to the sealer-pan level (~800, not 900) - adjustable legs; the nose must stay 20 mm above the bucket rim.", "a flat bag fed by hand exits the nose over the parked bucket"],
    ["6", "Belts: 2 buffer belts along the right wall (u 2130-3360, 3450 long), noses at v 3550; main belt v 3600-3900 across the room, end stop face at u 540 (png/Room_4x8_Layout.png). Belt tops 900 +/-2. Nose gap 25-30 mm onto the main belt. Our own 20x20 guides on the main belt: none where bags cross (buffer noses, P1 gap).", "3 flat bags cross the nose onto the stopped main belt"],
    ["7", "Check station, top to bottom: main belt 900 -> slope 1 -> balance pan (~840, u 480-730) -> slope 2 -> sealer pan (~800, u 860-1060) -> FR-900 belt (~800). Set the three heights first with a spirit level and one real bag, THEN print slope 1, slope 2 and the left/right guides to the gaps you measured. Balance plinth on its own feet. Four pushers: P1 in the aisle over the main belt (300), P3 behind the balance facing slope 2 (300), P4 on the table side of the sealer pan facing the sealer entrance (100, L-bar), P5 hanging over the main belt facing the sealer front (100, stops on PE5b). No reject tray: fails are sealed and go to the reject cell.", "P1 lands a bag on the pan; P3 lands it on the sealer pan; P5 registers the mouth; P4 feeds it"],
    ["8", "Cabinet: PSUs, drivers, ESP32-A, MCP23017, input/relay boards, DLC32 on DIN rail; E-stop wired to K2/K3; stack light above the door; motor cables through chains; label every wire. (Part 4)", "bring-up steps 1-5 of Part 4"],
    ["9", "Network: switch, PC on a fixed IP, DLC32 on WiFi or wired; ping everything.", "all three answer"],
    ["10", "FluidNC: steps/mm from the seller's mm/rev, homing X- / Y- at the rail end, soft limits, park position; jog to 4 corner cells, the reject cell and park; set the servo dump angle.", "park under the nose +/-1 mm, repeatably"],
    ["11", "ESP32-A firmware: station17-derived; with pushers DISCONNECTED calibrate belt index (245 mm), main-belt stop vs PE3, settle time vs the real balance, then each pusher P1 P3 P4 (end to end) and P5 (extend until PE5b, timeout). Every timing is a CALIBRATE constant.", "10 indexes = 2450 +/-5 mm"],
    ["12", "Balance capture (python -m cbdoo.scales capture COM3 --seconds 30), paste 10 lines, tests green. QR read test on a real label at 150 mm.", "10 clean lines; QR reads first time"],
    ["13", "Bench tests with real bags: 3 flat bags over the nose onto the stopped main belt; P1 push onto the pan; P3 push onto slope 2; P5 registers the mouth (145 / 185 / 225 bag); P4 feeds; mouth edge on the band line (adjust the guides once); sealed bag off the nose into the bucket; dump into a cell (row 1, row 5, reject cell).", "each passes 10 of 10"],
    ["14", "Dry run with 20 bags, then a full 78-bag batch with the worker doing the batch routine and a stopwatch on each step. Fix, then hand over.", "every bag SORTED in the right cell"],
]

BATCH = [
    "1. Downstairs: print, label, fill the batch (~100 bags). Put them flat in a tote, label up.",
    "2. Carry the tote up, set it on the stand at the load spot (a few steps inside the door).",
    "3. Look at the stack light: green = sealer hot, gantry homed, ready. Amber = warming up, wait; red = fault, read the screen.",
    "4. Load the belts: 3 flat bags per row, label up, bottom toward you (mouth toward the far wall). When the row photo-eyes see 3 bags the belt steps back one row by itself. Fill belt 1, then 2 (26 rows total). Any bag that will not lie flat stays in the tote and goes back downstairs.",
    "5. Press START and leave. (The stack light above the door tells whoever comes in whether the line is running; if the door switch is fitted, opening the door pauses the line - press START again.)",
    "6. Come back ~30 min later. Green steady = batch done. Amber = paused, screen shows why (bag outside the bucket, PC unreachable) - clear it and press START again.",
    "7. Take the bags from the reject cell (weight fails and QR no-reads - sealed) back down: cut 10 mm below the seal, top up, they go through the top room again with the next batch.",
    "8. Pull completed orders: the screen lists which cells are complete -> lift the bags out, carry to shipping. Cells behind the sealer (row 1, u 1060-1760) are allocated last, reach over the sealer body.",
    "9. Next batch.",
]
DAILY = [
    "Morning: switch the FR-900 on at its own switch and give it 5-10 min to reach the set temperature on its own display - it then stays on all day. Press the E-stop once and release it: the drivers must drop and come back.",
    "Evening: switch the sealer off at its own switch, empty the reject cell, wipe the balance pan, both slopes, the sealer pan and the printed guides with a dry cloth (PTFE surfaces), glance at the fault log on the screen. Main switch off.",
]
WEEKLY = [
    "Balance: put the known check object on the pan plate, run the check on the screen; the PC logs it and refuses START if it drifts > 0.03 g. Wipe the pan.",
    "Bands: check the two PTFE sealing bands and the FR-900 conveyor belt; when they glaze or fray, order spares from the FR-900 seller. Wipe the heater blocks cold.",
    "Photo-eyes: wipe all lenses. Printed guides: run one bag by hand down slope 2 and into the V, the mouth edge must land on the band line (the slotted holes are for this, then leave them). A slope that has started snagging bags gets fresh PTFE tape.",
    "Bucket: a sealed bag slides out when tipped 110 deg. Belts: tension by hand (a 600 mm PVC belt deflects ~10 mm under a thumb).",
]
FAULTS = [
    ["Message on the screen", "What you do"],
    ["Bag outside bucket", "pick it up, drop it in the bucket by hand, START"],
    ["Seals weak or open", "check the FR-900 is switched on and its own display is at the set temperature; if the bands are glazed or frayed, replace them (5.4)"],
    ["PC unreachable", "line rejects everything by design; check the switch/WiFi, START again"],
    ["Gantry lost home", "press HOME on the screen (it re-homes on every batch anyway)"],
    ["Balance drift", "run the check-object test; if it fails twice, external calibration or call the seller"],
    ["E-stop pressed", "clear the reason, twist the mushroom, START; the gantry re-homes"],
]

OPEN = [
    "Room measured 2026-08-18: 4.2 x 8.0 m -> 3450 mm belts. Still to check: the staircase and the 60 cm door for the crates (~3.7 m belt A, ~3.9 m gantry X body).",
    "Pusher bodies (2026-08-18 review): the four positions in S2-S4 assume ~450 mm retracted for a 300 stroke and ~250 for a 100 stroke - confirm with the seller's lengths, then draw them on png/Room_4x8_Layout.png before drilling.",
    "Downstairs fill rate - the batch size you will actually run.",
    "One afternoon with the FR-900 and a real flat 20 g bag: does a bag slide on its own down a PTFE-taped board at 20 / 25 / 30 deg (this sets the slope angle, and so all three heights)? side-seam push into the bands; 3 flat bags over a 25 mm nose onto a stopped belt.",
    "EU prices verified 2026-08-17 came in above the early guesses (PSU 46 not 30, Schneider E-stop 36 not 10, steel cabinet 269 / plastic 174 not 100-150, FTDI 18 not 12): S8 is ~650-850 instead of ~500. Two rows still carry a search link (2-pole main switch, C6 breaker) - any brand at reichelt/conrad works.",
    "n8n -> WooCommerce product mapping is still the blocker for automatic batch composition (software side, not hardware).",
]


# ---------------------------------------------------------------- build
def img(name, width_mm, max_h_mm):
    path = os.path.join(PNG, name)
    im = Image(path)
    r = im.imageHeight / float(im.imageWidth)
    w = width_mm * mm
    h = w * r
    if h > max_h_mm * mm:
        h = max_h_mm * mm
        w = h / r
    im.drawWidth, im.drawHeight = w, h
    im.hAlign = "CENTER"
    return im


def bullets(items):
    return p("<br/>".join(items), P)


def section_rows(title, rows):
    out = [sub(title)]
    data = [["Item", "Qty", "Spec", "Where / link / what to pick", "Est. EUR"]]
    for it, q, spec, where, est in rows:
        data.append([it, q, spec, where, est])
    out.append(table(data, [42 * mm, 22 * mm, 78 * mm, 105 * mm, 20 * mm]))
    out.append(Spacer(1, 4))
    return out


def footer(c, doc):
    c.saveState()
    c.setFont("Helvetica", 7.5)
    c.setFillColor(E.MUTED)
    c.drawString(15 * mm, 9 * mm, "CBDOO Top Room - handbook rev1 - 2026-08-17 - Saad Labri for Lukas - sources: TOPROOM_PRODUCT_LIST.md, TOPROOM_CONTROL_AND_SOFTWARE.md")
    c.drawRightString(doc.pagesize[0] - 15 * mm, 9 * mm, f"page {doc.page}")
    c.restoreState()


def main():
    doc = SimpleDocTemplate(OUT, pagesize=landscape(A4), leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=12 * mm, bottomMargin=14 * mm,
                            title="CBDOO Top Room - handbook rev1", author="Saad Labri")
    s = []
    # cover
    s += [p("CBDOO Top Room - the handbook", H1),
          p("rev1 - 2026-08-17 - everything Lukas needs to order, wire, build and run the top room. One document.", SM),
          Spacer(1, 8),
          table([["Part", "What is in it", "Use it for"],
                 ["1 The idea", "what the room does, the sketch, how a bag travels, the rules", "understanding, and the belt / gantry sellers' drawings"],
                 ["2 Buy list", "every item S1-S8: qty, spec, link, what to pick, price", "ordering - Alibaba links vetted by Saad, EU shop links, local items"],
                 ["3 Seller texts", "belt enquiry, gantry email, the checklists before paying", "copy-paste to sellers"],
                 ["4 Electrical", "schematic, power tree, E-stop, pins, cabinet plate, cables, bring-up", "wiring the cabinet"],
                 ["5 Build order", "14 steps, table -> gantry -> sealer -> belts -> check station -> cabinet -> software", "commissioning, ~3 days, 2 people"],
                 ["6 Running it", "every batch, every day, every week, the faults", "the worker and Lukas"],
                 ["7 Open items", "measurements, dropped items, money", "what is still yours to decide"]],
                [30 * mm, 130 * mm, 107 * mm]),
          Spacer(1, 8),
          p("Who does what: Saad found and vetted the links - <b>Lukas contacts the sellers and orders.</b> A link is a candidate seller, not a shopping cart; the "
            "'what to pick / tell the seller' column is what to check in the chat before paying. Only two things are custom-built (belts, gantry) - send those enquiries first. "
            "Prices ex VAT, ex shipping. Marketplace listings change weekly; if a link dies, the exact model + seller name in the row finds it again.", P),
          PageBreak()]

    # Part 1
    s += [p("Part 1 - The idea", H1),
          p("A worker lays filled, open bags <b>flat</b> on a buffer belt at the load spot. The belts index the bags one row at a time across the room. A QR scanner reads "
            "each label, a pusher slides the bag onto a 0.01 g balance, the PC checks the weight against the order, and a second pusher sends every bag "
            "down a second slope to the FR-900 sealer. The sealed bag falls into a small bucket riding on an X-Y gantry that drives to the right one of 110 cells "
            "(a failed weight goes to the reject cell) and tips. One person loads; the room sorts. Bags lie flat everywhere, mouth toward the far wall.", P),
          Spacer(1, 4),
          p("<b>Three rules that shape every part:</b> (1) bags lie flat, mouth toward the far wall, from the load spot to the bin; (2) a bag is pushed on its bottom edge or its "
            "side seams, never on the mouth; (3) the PC is the brain, the boards are reflexes, and the E-stop is copper.", P),
          Spacer(1, 4),
          p("<b>Numbers:</b> 78 bags per batch (2 belts x 13 rows x 3 lanes; 1 belt = 39); balance settle ~5.5 s per bag sets the pace (~7-8 min per 78-bag batch after loading); "
            "gantry needs ~4 s mean / 7 s worst per cell round trip and is always parked when the bag drops (the QR is read ~25 s before). Owned already: FR-900 sealer, NT-90 QR "
            "scanner, PC + FastAPI software, tablets.", P),
          Spacer(1, 4),
          img("Room_4x8_Layout.png", 260, 150),
          p("Room as measured 2026-08-18: 4.2 x 8.0 m, 60 cm door top-left, WC notch top-right, far wall at the bottom. Two 3450 buffer belts on the right wall, main belt across, check station and sealer on the left, "
            "gantry + cell table behind them, ~1.9 m free at the far end (or at the door if the line is slid - scripts/room_4x8_layout.py 1900). Replaces the old TR-7 sketch (4 x 5 m).", SM),
          PageBreak(),
          p("How a bag travels - load spot to bin", H2),
          table(G.FLOW, [26 * mm, 108 * mm, 76 * mm, 57 * mm]),
          Spacer(1, 4),
          p("Pushers: four 24 V rod actuators of one series (alu bar on the rod end), one job each. <b>P1</b> (300) at the end of the main belt pushes the bag onto slope 1, down to the balance. <b>P3</b> (300) sends every weighed bag onto slope 2 to the sealer pan, <b>P5</b> (100) squares its mouth on the printed guide (stops on PE5b), <b>P4</b> (100) feeds it onto the FR-900 belt. "
            "P2 (reject) was dropped 2026-08-18 - no room for a third body on the pan axis; a FAIL is sealed and the gantry drops it in the reject cell. A bag is pushed on its bottom edge (P1, P5) or its side seam (P3, P4), never on the mouth. Order 6 = 3 x 300 + 3 x 100.", P),
          PageBreak()]

    # Part 2
    s += [p("Part 2 - Buy list, S1 to S8", H1),
          p("Where things come from", H2), table(LANES, [45 * mm, 95 * mm, 90 * mm, 37 * mm]),
          p("Order sequence", H2), bullets(ORDER_SEQ), PageBreak()]
    for title, rows in S.items():
        s += section_rows(title, rows)
    s += [p("S7 - Pneumatics: deleted, all pushers electric. Sheet-metal (sealer pan): one local shop visit with the room drawing and a real bag. Slope 1, slope 2 and the left/right sealer guides are printed in-house AFTER the belts and the FR-900 are in place and the heights are measured.", SM),
          Spacer(1, 6), p("Money", H2), table(TOTALS, [120 * mm, 40 * mm, 40 * mm]),
          p("Ask every CN seller for DAP Germany in the first message - shipping is the line that surprises. Gantry and belts are the two money items; everything else is 5-30 EUR parts.", SM),
          PageBreak()]

    # Part 3
    s += [p("Part 3 - Seller texts and the checks before paying", H1),
          p("Belt enquiry (candidates A and B, one seller in the end)", H2),
          Table([[p(BELT_ENQUIRY.replace("\n", "<br/>"), CELL)]], colWidths=[267 * mm], style=TableStyle([
              ("BOX", (0, 0), (-1, -1), 0.5, E.LINE), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f5f7fa")),
              ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)])),
          sub("Belts - confirm in the chat"), bullets([f"{i + 1}. {x}" for i, x in enumerate(CHECK_BELTS)]),
          sub("Pushers (linear modules) - confirm"), bullets([f"{i + 1}. {x}" for i, x in enumerate(CHECK_PUSHERS)]),
          sub("Balance - confirm"), bullets([f"{i + 1}. {x}" for i, x in enumerate(CHECK_BALANCE)]),
          sub("Gantry - compare the three quotes on"), bullets([f"{i + 1}. {x}" for i, x in enumerate(CHECK_GANTRY)]),
          PageBreak(),
          p("Gantry supplier email - send as written to Jufeng, RYK and FUYU; attach png/Room_4x8_Layout.png (Y 1500, rail 1550 / arm 1450 - reach fix applied 2026-08-18)", H2),
          Table([[p(G.EMAIL, CELL)]], colWidths=[267 * mm], style=TableStyle([
              ("BOX", (0, 0), (-1, -1), 0.5, E.LINE), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f5f7fa")),
              ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)])),
          PageBreak()]

    # Part 4 — electrical (reuse)
    s += [p("Part 4 - Electrical guide", H1),
          p("One cabinet, two 24 V supplies, one ESP32 for belts/pushers/sensors, one CNC board for the gantry, a hardware E-stop that cuts driver power. "
            "red = 230 V, orange = 24 V power, blue = 3.3 V signal, grey = data.", SM),
          E.schematic(),
          p("Star topology: everything talks to the PC, nothing talks to each other. ESP32-A does the reflexes; the PC judges weight and picks the bin; the DLC32 only executes G-code. "
            "The E-stop drops K2 and K3 and all eight drivers lose power.", P),
          PageBreak(),
          p("4.1 Power tree", H2), table(E.POWER, [40 * mm, 62 * mm, 95 * mm, 70 * mm]),
          p("4.2 E-stop and the sealer relay", H2), table(E.ESTOP, [70 * mm, 95 * mm, 102 * mm]),
          PageBreak(),
          p("4.3 Motors -> drivers -> pins", H2), table(E.MOTORS, [30 * mm, 14 * mm, 16 * mm, 72 * mm, 135 * mm]),
          p("Only 12 ESP32 GPIOs are motion (26 27 32 33 25 / 14 13 / 15 2 / 4 23), all output-safe at boot. GPIO 12 and 0 are left unused on purpose (strapping pins).", SM),
          p("4.4 Inputs -> opto boards -> MCP23017", H2), table(E.INPUTS, [22 * mm, 60 * mm, 40 * mm, 60 * mm, 85 * mm]),
          PageBreak(),
          p("4.5 Outputs", H2), table(E.OUTPUTS, [40 * mm, 70 * mm, 60 * mm, 97 * mm]),
          p("4.6 Cabinet plate, top to bottom (800 x 600 x 250)", H2), table(E.CABINET, [40 * mm, 140 * mm, 45 * mm, 42 * mm]),
          PageBreak(),
          p("4.7 Cables", H2), table(E.CABLES, [40 * mm, 75 * mm, 30 * mm, 122 * mm]),
          p("4.8 Driver DIP switches and FluidNC", H2), table(E.DIP, [40 * mm, 117 * mm, 110 * mm]),
          PageBreak(),
          p("4.9 Wiring rules", H2), bullets([f"{i + 1}. {r}" for i, r in enumerate(E.RULES)]),
          p("4.10 Bring-up order - pushers disconnected until step 8", H2), table(E.BRINGUP, [10 * mm, 157 * mm, 100 * mm]),
          PageBreak()]

    # Part 5
    s += [p("Part 5 - Build order (commissioning, ~3 working days, 2 people)", H1),
          table(BUILD, [8 * mm, 190 * mm, 69 * mm]),
          p("The 3.63 m table and the 3.6 m X rail do not fit up the staircase and through the 60 cm door in one piece: profile is cut to length and bolted in the room; ask the gantry seller whether the X body ships in one piece or two.", SM),
          PageBreak()]

    # Part 6
    s += [p("Part 6 - Running it", H1),
          p("Every batch - the worker (~8 min hands-on upstairs)", H2), bullets(BATCH),
          p("Every day (5 min)", H2), bullets([f"- {x}" for x in DAILY]),
          p("Every week (15 min)", H2), bullets([f"- {x}" for x in WEEKLY]),
          p("When something is wrong (the screen says which)", H2), table(FAULTS, [60 * mm, 207 * mm]),
          PageBreak()]

    # Part 7
    s += [p("Part 7 - Open items, dropped items, money", H1),
          p("Still open", H2), bullets([f"- {x}" for x in OPEN]),
          p("Not buying (decided 2026-08-17)", H2), table(G.DROPPED, [70 * mm, 197 * mm]),
          p("Money", H2), table(TOTALS, [120 * mm, 40 * mm, 40 * mm]),
          PageBreak()]

    # Appendix — link index
    urls = [("Belt candidate A", G.BELT_A), ("Belt candidate B", G.BELT_B), ("Pushers - 24 V rod actuator (chosen)", G.ACT), ("Pushers YIDI (dropped)", G.YIDI),
            ("Balance XY-2C", G.XY2C), ("FTDI example", G.FTDI), ("30 A relay (x2)", G.RELAY30),
            ("Gantry A Jufeng", G.G_A), ("Gantry B RYK", G.G_B), ("Gantry C FUYU", G.G_C), ("DLC32 fallback", G.DLC32),
            ("Servo RDS3225", G.SERVO), ("Drag chain", G.CHAIN), ("DM542 x8", G.DM542), ("ESP32 x2", G.ESP32), ("Photo-eyes x15", G.PE),
            ("Opto boards x2", G.OPTO), ("4-ch relay board", G.RELAY4), ("Tower light", G.TOWER)]
    urls += [(v[0], v[1]) for v in EU.values()]
    s += [p("Appendix - every link in one place (copy-paste if your PDF viewer does not click)", H1),
          table([["Item", "URL"]] + [[n, link(u, u)] for n, u in urls], [60 * mm, 207 * mm])]

    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    print("wrote", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
