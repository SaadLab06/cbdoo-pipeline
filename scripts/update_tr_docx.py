"""Bring Saad's three working docx (Downloads/docs/tr1.docx, tr2.docx, TR3.docx) in line with the
2026-08-18 decisions: room measured 4.2 x 8 m, buffer belts 600 x 3450, 3 lanes + 2 dividers,
TWO belts, main belt 3200, sealer thermocouple + relay K1 dropped, TR-2/TR-3 coordinates +1000 in v,
new TR-3 section "what the supplier ships / what we build / how it fits together".

Text is edited IN PLACE (the docx keep their own numbering and wording); the TR-1 and TR-2
"How the parts connect" canvases are replaced by png/TR1_How_It_Connects.png / TR2_How_It_Connects.png.
Backups *_before_room4x8.docx were taken before running.

Run:  python scripts/update_tr_docx.py
"""
import copy
import os
import re
import sys

import docx
from docx.oxml.ns import qn
from docx.shared import Mm
from docx.text.paragraph import Paragraph

HERE = os.path.dirname(os.path.abspath(__file__))
PNG = os.path.join(HERE, "..", "png")
DOCS = r"C:/Users/LENOVO/Downloads/docs"


# ---------------------------------------------------------------- helpers
def ptext(el):
    return "".join(t.text or "" for t in el.iter(qn('w:t')))


def set_text(par, text, bold_lead=None):
    """replace a paragraph's runs by one run (keeps the first run's rPr); optional bold lead-in run"""
    runs = par.findall(qn('w:r'))
    rpr = None
    for r in runs:
        if rpr is None and r.find(qn('w:rPr')) is not None:
            rpr = copy.deepcopy(r.find(qn('w:rPr')))
        par.remove(r)
    for hl in par.findall(qn('w:hyperlink')):
        par.remove(hl)
    def mk(t, bold=False):
        r = docx.oxml.OxmlElement('w:r')
        if rpr is not None:
            rp = copy.deepcopy(rpr)
            if bold:
                b = docx.oxml.OxmlElement('w:b'); rp.insert(0, b)
            r.append(rp)
        elif bold:
            rp = docx.oxml.OxmlElement('w:rPr'); rp.append(docx.oxml.OxmlElement('w:b')); r.append(rp)
        te = docx.oxml.OxmlElement('w:t'); te.set(qn('xml:space'), 'preserve'); te.text = t
        r.append(te); return r
    if bold_lead:
        par.append(mk(bold_lead, True))
    par.append(mk(text))


def replace_in(par, old, new, must=True):
    t = ptext(par)
    if old not in t:
        assert not must, (old, t[:80])
        return False
    set_text(par, t.replace(old, new))
    return True


def find_par(body, contains):
    for el in body.iter(qn('w:p')):
        if contains in ptext(el):
            return el
    raise KeyError(contains)


def clone_after(ref, template, text, bold_lead=None):
    """insert a copy of template paragraph after ref, with new text; returns the new element"""
    new = copy.deepcopy(template)
    for d in new.findall('.//' + qn('w:drawing')):
        d.getparent().remove(d)
    set_text(new, text, bold_lead)
    ref.addnext(new)
    return new


def strip_drawings(par):
    for d in par.findall('.//' + qn('w:drawing')):
        d.getparent().remove(d)
    for pict in par.findall('.//' + qn('w:pict')):
        pict.getparent().remove(pict)


def is_empty(par):
    return not ptext(par).strip() and par.find('.//' + qn('w:drawing')) is None and par.find('.//' + qn('w:sectPr')) is None


def replace_canvas(doc, canvas_par, png, width_mm, stop_par):
    """put an inline picture into canvas_par, drop the anchored canvas and every empty / legend paragraph up to stop_par"""
    strip_drawings(canvas_par)
    for r in canvas_par.findall(qn('w:r')):
        canvas_par.remove(r)
    ppr = canvas_par.find(qn('w:pPr'))
    if ppr is not None:                                   # centre the picture, no odd indents
        for tag in ('w:ind', 'w:spacing'):
            for e in ppr.findall(qn(tag)):
                ppr.remove(e)
    par = Paragraph(canvas_par, doc._body)
    run = par.add_run()
    run.add_picture(os.path.join(PNG, png), width=Mm(width_mm))
    # walk forward to stop_par: remove legend text/drawings and empty paragraphs (keep sectPr carriers)
    el = canvas_par.getnext()
    while el is not None and el is not stop_par:
        nxt = el.getnext()
        if el.tag == qn('w:p'):
            strip_drawings(el)
            t = ptext(el).strip()
            if t in ("power / motor cable", "data (USB, RS232, signal, WiFi)"):
                for r in el.findall(qn('w:r')):
                    el.remove(r)
                t = ""
            if not t and el.find('.//' + qn('w:sectPr')) is None:
                el.getparent().remove(el)
        el = nxt


def clone_row(table, src_idx, at_idx):
    tr = table.rows[src_idx]._tr
    new = copy.deepcopy(tr)
    table.rows[at_idx]._tr.addprevious(new)
    return new


def cell_pars(tc):
    return tc.findall(qn('w:p'))


def set_cell(tc, lines):
    """cell paragraphs -> given lines (reuse the first N paragraphs, drop extras, clone the last if more needed)"""
    ps = cell_pars(tc)
    while len(ps) < len(lines):
        ps[-1].addnext(copy.deepcopy(ps[-1])); ps = cell_pars(tc)
    for p_, t in zip(ps, lines):
        set_text(p_, t)
    for p_ in ps[len(lines):]:
        tc.remove(p_)


# ================================================================ TR-1
def tr1():
    f = os.path.join(DOCS, "tr1.docx")
    d = docx.Document(f); body = d.element.body
    P = d.paragraphs
    replace_in(P[2]._p, "4 lanes, bottom edge facing the main belt, mouth toward the close wall.",
               "3 lanes x 200 mm (2 dividers per belt), bottom edge toward you, mouth toward the FAR wall (red edge on the drawings; "
               "it must arrive at the FR-900 with the mouth on the band-line side).")
    replace_in(P[3]._p, "Main belt (300 wide x 3600)", "Main belt (300 wide x 3200; was 3600 - two buffer belts end at u 3360, 3600 is fine if already quoted)")
    # a capacity bullet after P[3]
    b = clone_after(P[3]._p, P[3]._p, "One buffer belt = 3 lanes x 13 rows = 39 bags (600 x 3450, 245 mm index, 240 mm nose zone); two belts = 78 per batch. "
                    "Never a third belt. Room measured 2026-08-18: 4.2 x 8.0 m (drawing png/Room_4x8_Layout.png).")
    # canvas -> PNG
    canvas = P[7]._p
    stop = find_par(body, "Buy list")
    replace_canvas(d, canvas, "TR1_How_It_Connects.png", 170, stop)
    # tables
    T0, T1 = d.tables[0], d.tables[1]
    r11 = T0.rows[1]
    set_cell(r11.cells[1]._tc, ["• food-grade white PVC belt, alu frame",
                                "• 600 x 3450 mm (room measured 4.2 x 8 m on 2026-08-18; was 2450)",
                                "• stepper motor + driver fitted by the seller (not a continuous AC motor)",
                                "• belt top 900 mm, adjustable legs",
                                "• 40 mm side rails + 2 lane dividers (3 lanes x 200 mm)",
                                "• end pulley 25-30 mm at the discharge end"])
    # new row 1.2 lane dividers, cloned from row 1.1
    new = clone_row(T0, 1, 2)
    tcs = new.findall(qn('w:tc'))
    set_cell(tcs[0], ["1.2 Lane dividers", "qty 2 per belt"])
    set_cell(tcs[1], ["• 20x20 alu profile, 3450 mm long, 2 per belt = 3 lanes x 200 mm (4 x 3450 = 13.8 m for two belts)",
                      "• angle brackets, 8",
                      "• 3 lanes leaves 57 mm of slack round the 130 mm bag; 4 lanes would leave 5 mm"])
    set_cell(tcs[2], ["motedis.com 'Aluprofil 20x20 Nut 6' or any EU profile shop, cut to length"])
    # 1.4 START: row of 3
    for p_ in cell_pars(T0.rows[3].cells[1]._tc):
        if "row of 4" in ptext(p_):
            replace_in(p_, "row of 4", "row of 3")
    # 2.1 main belt
    for p_ in cell_pars(T1.rows[1].cells[1]._tc):
        if "300 x 3600" in ptext(p_):
            replace_in(p_, "300 x 3600 mm, PVC, alu frame", "300 x 3200 mm (was 3600), PVC, alu frame")
    # confirm-with-seller: room note
    last = find_par(body, "40 mm side rails optional")
    clone_after(last, last, "Room measured 2026-08-18: 4.2 x 8.0 m -> Belt A 600 x 3450 (order 1 now, 1 more later), Belt B 300 x 3200. "
                "Before paying: does the ~3.9 m crate go up the staircase and through the 60 cm door?")
    d.save(f); print("tr1.docx saved")


# ================================================================ TR-2
def tr2():
    f = os.path.join(DOCS, "tr2.docx")
    d = docx.Document(f); body = d.element.body
    coord = find_par(body, "P1 at u 440-570")
    replace_in(coord, "balance at u 505 / v 3125 (plate 380..630 x 3000..3250)", "balance at u 505 / v 4165 (plate 380..630 x 4040..4290)")
    replace_in(coord, "FR-900 belt u 1060-1910 at v 3075-3255, nose at u 1910.",
               "FR-900 belt u 1060-1910 at v 4075-4255, nose at u 1910 (room 4.2 x 8 m measured 2026-08-18: all v +1000 vs the 4 x 5 plan, see png/Room_4x8_Layout.png).")
    # canvas -> PNG (canvas is the first paragraph carrying a drawing after "How it connects")
    canvas = None
    for el in body.iter(qn('w:p')):
        if el.find('.//' + qn('w:drawing')) is not None:
            canvas = el; break
    replace_canvas(d, canvas, "TR2_How_It_Connects.png", 175, coord)
    # sealer add-ons table: drop 4.1 thermocouple + 4.2 relay, renumber PE7
    T2 = d.tables[2]
    for row in list(T2.rows[1:]):
        c0 = row.cells[0].text
        if c0.startswith("4.1 'Sealer ready'") or c0.startswith("4.2 Sealer power relay"):
            row._tr.getparent().remove(row._tr)
    for p_ in cell_pars(T2.rows[1].cells[0]._tc):
        replace_in(p_, "4.3 Photo-eye PE7", "4.1 Photo-eye PE7", must=False)
    # note after that table
    hd = find_par(body, "Confirm with the actuator seller")
    tmpl = find_par(body, "FIVE of the same actuator")
    hd.addprevious(copy.deepcopy(tmpl))
    note = hd.getprevious()
    set_text(note, "FR-900 sealer: NO thermocouple, NO power relay (both dropped 2026-08-18). It stays on its own wall socket, the worker switches it on in "
             "the morning, it holds its own temperature all shift; its own 0-300 C display is the 'is it hot' check. Nothing to wire into it.")
    d.save(f); print("tr2.docx saved")


# ================================================================ TR-3
def tr3():
    f = os.path.join(DOCS, "TR3.docx")
    d = docx.Document(f); body = d.element.body
    P = d.paragraphs
    replace_in(P[5]._p, "along the far wall.", "behind the sealer row - in the measured 4.2 x 8 m room the table front is ~4.5 m from the door and ~1.9 m stays free behind the rail "
               "(or slide the whole line to the far wall: png/Room_4x8_Layout_shift1900.png).")
    replace_in(P[6]._p, "beyond v 3545", "beyond v 4545 (4.2 x 8 layout, +1000 vs the old sketch)")
    replace_in(P[7]._p, "do not go up the stairs in one piece", "do not go up the stairs and through the 60 cm door in one piece")
    p21 = find_par(body, "Table u 185-3815")
    set_text(p21, "Table u 185-3815, v 4520-5770, top 550. X rail v 5950-6030, underside 1000. Bucket park under the nose at u 2000 / v 4165. "
             "(Room 4.2 x 8 m measured 2026-08-18: all v +1000 vs the 4 x 5 sketch; ~1.9 m free beyond the rail. Y stroke: 1200 here, the reach fix "
             "proposes 1500 with a 1.75 m arm - settle it before the email goes out.)")
    p31 = find_par(body, "attach TR-7_Room_Sketch.png")
    replace_in(p31, "attach TR-7_Room_Sketch.png", "attach png/Room_4x8_Layout.png (the measured 4.2 x 8 m room)")
    # ---- new section after the last "How it connects" bullet (P[9]) and before "How the parts connect"
    h2 = P[1]._p          # Heading 2 template
    bul = P[2]._p         # List Paragraph template
    ref = P[9]._p
    ref = clone_after(ref, h2, "What the supplier ships (one crate, assembled and tested)")
    for t in [
        "The X rail: a 3.9 m aluminium beam with a belt inside, a motor at one end, and a carriage that slides along it.",
        "The Y arm: a ~1.75 m beam already bolted to that X carriage, sticking out over the table, with its own motor and a small carriage plate that slides along it. That plate is where our stuff hangs.",
        "Limit switches at both ends of both axes, the cable chain, the mounting brackets for the ends of the X rail. If we ask, also their controller (we said quote both).",
        "We never touch belts, rails, carriages or motors. If it arrives in two X pieces because of the staircase, they tell us how to join it.",
    ]:
        ref = clone_after(ref, bul, t)
    ref = clone_after(ref, h2, "What we build (4 things)")
    for lead, t in [
        ("Bin table - ", "a 3.63 x 1.25 m frame from 40x80 aluminium profile, six legs, an 18 mm board on top with a printed grid, 110 bins dropped in. Table top at 550 mm. This is sheet A: a normal workbench, nothing more."),
        ("Two wall legs - ", "two 80x80 profile posts against the far wall, anchored to the floor and tied to the wall. The supplier's X rail bolts on top of them. Sheet B: the two posts, the rail across them, and the arm hanging out over the table."),
        ("Bucket + hanger - ", "a plastic Euro box (300 x 200 x 120) held in a small square frame of 20x40 profile, hung from the arm's carriage plate by one 40x40 profile going straight down. The box swings on two bolts (one is the servo), so it can tip and drop the bag. Sheet C: top view of the frame around the box, and the box upright vs tipped."),
        ("Wiring - ", "motor cables through the chain to the cabinet, servo, limits, E-stop. Already in the electrical PDF, no change."),
    ]:
        ref = clone_after(ref, bul, t, bold_lead=lead)
    ref = clone_after(ref, h2, "How it fits together, top to bottom")
    ref = clone_after(ref, bul, "wall legs -> X rail on top of them -> X carriage carries the Y arm -> Y carriage plate carries our vertical profile -> "
                      "the frame with the bucket at the bottom -> bucket sits 8 cm under the sealer nose to catch the bag, and 3 cm above the bin rims when it drives over the table.")
    d.save(f); print("TR3.docx saved")


if __name__ == "__main__":
    tr1(); tr2(); tr3()
