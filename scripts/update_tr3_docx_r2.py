"""TR3.docx round 2 (2026-08-18 evening): buy-list rows explained/corrected after Saad's review,
and the gantry email textbox replaced by a bullet checklist. Saad's own link edits are untouched
(only the spec cells and named paragraphs are rewritten).

Run:  python scripts/update_tr3_docx_r2.py
"""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docx  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from update_tr_docx import DOCS, cell_pars, clone_after, find_par, ptext, set_cell, set_text  # noqa: E402

f = os.path.join(DOCS, "TR3.docx")
d = docx.Document(f)
body = d.element.body
T = d.tables[0]


def row(prefix):
    for r in T.rows[1:]:
        if r.cells[0].text.startswith(prefix):
            return r
    raise KeyError(prefix)


# ---------------------------------------------------------------- buy-list rows (spec cell only; link cells are Saad's)
r = row("6.1"); ps = cell_pars(r.cells[1]._tc)
set_cell(r.cells[1]._tc, [ptext(p) for p in ps] + ["• ONE purchase, four sellers: A Jufeng, B RYK, C FUYU (Alibaba) + D igus (EU) - same email to all, best DAP-Germany quote wins"])

r = row("6.2")
set_cell(r.cells[1]._tc, ["• DM542 class (or CL57T + encoder motor for closed-loop X)",
                          "• NOT a separate buy: same DM542 as the belts, already in the electrical order (8.4, 5 + 1 spare)",
                          "• ask the gantry seller first - many include drivers; then order one fewer DM542"])

r = row("6.3")
set_cell(r.cells[1]._tc, ["• MKS DLC32 V2.1, board only (pick the 'MKS DLC32 V2.1' option, not the 'Armor' cover)",
                          "• FluidNC, one G-code line per bag over WiFi; homing, soft limits, smooth moves for free",
                          "• the EUR 3-11 listing is a clone (genuine Makerbase ~EUR 25-30): it works, ORDER 2"])

r = row("6.4")
set_cell(r.cells[1]._tc, ["• 4, usually included with the gantry - ask", "• else SS-5GL micro switch"])

r = row("6.6")
set_cell(r.cells[0]._tc, ["6.6 Bucket + hanger + pivots", "qty 1"])
set_cell(r.cells[1]._tc, ["• PP Euro box 300 x 200 x 120, no lid - kaiserkraft Industriebehaelter, 5-pack (4 spares)",
                          "• hanger = sheet C: 20x40 profile frame round the box (~1.2 m) + one 40x40 profile straight down from the Y carriage plate (~0.5 m) + 6 angle brackets - same motedis order as the table",
                          "• 2 pivot bolts M8 through the frame into the box; one side is the servo horn",
                          "• bucket sits 8 cm under the sealer nose, 3 cm above the bin rims"])

r = row("6.7")
set_cell(r.cells[1]._tc, ["• 40x80 alu profile frame 3630 x 1250, profile standing 80 mm tall (motedis 'Aluprofil 40x80L I-Typ Nut 8', Zuschnitt)",
                          "• cut list: 2 x 3630 long rails, 3 x 1170 cross members, 6 x 452 legs = ~13.5 m (~EUR 390 ex VAT) + ~24 angle brackets + 6 adjustable feet",
                          "• 18 mm board on top with a printed 22 x 5 grid, top at 550 mm",
                          "• 3.63 m pieces: ask motedis how they ship (Sperrgut); it is bolted together in the room",
                          "• honest alternative: two sturdy workbenches at 550 + the board with the grid do the same job for ~EUR 200"])

r = row("6.11")
set_cell(r.cells[0]._tc, ["6.11 Drag chain + cable", "qty 4 m - ASK FIRST"])
set_cell(r.cells[1]._tc, ["• what it is: a plastic articulated channel lying along the X rail, one end fixed at the rail end, the other on the X carriage; it carries the cables that must move: Y motor, Y limits, our servo lead and 6-core signal",
                          "• usually INCLUDED with the gantry - ask 'cable chain on X included, room for 2 extra cables?'; if yes DELETE this row",
                          "• only if not included: 15x30 chain (or 15x20), 4 m",
                          "• the cable itself (4-core shielded motor 0.5 mm2, 6-core signal) is in the electrical order 8.11"])

# ---------------------------------------------------------------- gantry email -> checklist
intro = find_par(body, "Gantry email, send as written")
set_text(intro, "Gantry email - checklist of what to write (one message to Jufeng, RYK and FUYU; attach png/Room_4x8_Layout.png)")
box = None
for el in body.iter(qn('w:p')):
    if el.find('.//' + qn('w:drawing')) is not None and ptext(el).startswith("Subject"):
        box = el
        break
assert box is not None, "email textbox not found"
bul = find_par(body, "Belt drive both axes, X 3600 / Y 1200")   # List Paragraph template
ref = box
for t in [
    "Subject: Quote request - 2-axis XY belt gantry, X 3600 / Y 1200 cantilevered  (Y becomes 1500 if the reach fix is accepted - settle before sending)",
    "Who / what: Saad Labri, automated packing line for CBDOO (Germany). One 2-axis cartesian XY gantry, belt drive on both axes, light pick-and-drop, indoor, dry, 20 C, ~10 h/day.",
    "X axis: 3600 mm stroke, 80-series (or larger) aluminium profile, horizontal on two end brackets that bolt to wall legs we build (80x80). Quote your own floor stand as an option. Does the X body ship in one 3.9 m piece or two joined sections? (staircase + 60 cm door)",
    "Y axis: 1200 mm stroke, cantilevered from the X carriage, Y body length <= 1400 mm, motor at the X-carriage end. Nothing hangs below the Y body except our bracket at the Y carriage.",
    "Payload: 3 kg hanging 570 mm in front of the Y carriage (~17 N.m) + 1 kg on the carriage. Confirm allowable static AND dynamic moment at the Y carriage >= 30 N.m.",
    "Speed / accel: X 1000 mm/s, Y 800 mm/s, 2 m/s2. Repeatability +/-0.2 mm is enough.",
    "Motors: NEMA23 steppers; closed-loop (encoder) on X, open-loop OK on Y. State mm of travel per motor revolution for each axis, and the belt type.",
    "Included? limit switches both ends of both axes (NPN or mechanical), cable chain for the Y motor with room for our servo lead + 6-wire signal cable, all mounting hardware, delivered assembled and tested.",
    "Controller: quote (a) WITHOUT controller (we run our own step/dir drivers) and (b) WITH your 2-axis stepper controller/drivers, 24-48 V. Say whether drivers are included in (a).",
    "Delivery: DAP Germany, lead time, warranty. STEP or DXF of the assembly with the quote so we can check it against the room drawing.",
    "FUYU only: say 'belt drive, XY only, ONE unit' (their listing shows MOQ 2 and ball-screw options).",
    "Sign-off: Saad Labri - Automation project engineer, for CBDOO (Germany) - saadlabri123@gmail.com",
]:
    ref = clone_after(ref, bul, t)
box.getparent().remove(box)

d.save(f)
print("TR3.docx round 2 saved")
