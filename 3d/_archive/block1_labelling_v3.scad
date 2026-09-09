// ============================================================
// CBDOO line — BLOCK 1 : LABELLING  (steps 1-6)   —  rev. E (v3)
// Post-call follow-up (Lukas, 2026-07-22): AUTO handoff, LAZY sort.
//   v2 = passive baseline (operator drops into gravity magazines).
//   v3 = automatic, but NOT a per-pouch gantry sorter. Because n8n
//   prints the queue already grouped variety->weight (§2), pouches
//   arrive in runs. And empty doypacks are THIN + floppy, so they are
//   never gripped or dropped down a channel - they lie FLAT in trays. So:
//     + transport belt: applicator exit -> tray bank (auto)
//     + ONE-AXIS lay-down paddle: a single motor slides a deflector
//       along the belt; at the active slot it diverts the sliding
//       pouch down a short ramp to lie FLAT in that variety/weight tray.
//       Steps to the next slot only when n8n says the run changed.
//   No XY gantry, no QR camera, no vision, no pick-and-place - the
//   queue order does the sorting, the belt does the moving, gravity
//   lays the pouch flat. (If reprints ever break queue order, THAT is
//   when you add a QR diverter.) The one place a single pouch is lifted
//   is at the FILL station: vacuum suction on the flat face (reusing
//   the bag-opener venturi) pulls one pouch off the flat stack.
//   v1 + v2 files are untouched.
// Units = mm.  F5 standalone.
//
// Bench height, block origin and the safety zone are NOT typed here —
// they come from params.scad (lineparams.py <- params.json), so this
// block and the full-line assembly cannot disagree about where it sits.
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
$fn = 24;

// twin suction-cup bag opener on a pivot (unchanged from v2, §4)
module bag_opener() {
    color(C_ALU_D()) translate([0, 0, 0]) cube([40, 40, 240]);
    color(C_ALU_D()) translate([20, 20, 210]) rotate([0, 90, 0]) cylinder(h = 6, r = 22);
    for (s = [-1, 1]) translate([20, 20, 210]) rotate([0, 0, s * 22]) {
        color(C_STEEL()) translate([0, -6, -6]) cube([150, 12, 12]);
        color(C_DARK())  translate([150, -18, -18]) cube([16, 36, 36]);
        color([0.55, 0.14, 0.14]) translate([166, 0, 0]) rotate([0, 90, 0]) cylinder(h = 20, r1 = 24, r2 = 18);
    }
    color(C_BLUE()) translate([20, 44, 120]) cube([4, 4, 96]);
}

// FLAT sorting tray: empty doypacks are thin + floppy, so they are NOT
// dropped into a vertical channel - they LIE FLAT in a shallow tray and
// stack on top of each other against a backstop. IR fill LED on the side.
module flat_tray(w = 150, d = 210, fill = 6, variety = [0.20, 0.60, 0.30], full = false,
                 sensors = true, stock = true) {
    color(C_ALU()) {
        cube([w, d, 6]);                                 // floor
        cube([w, 6, 34]);                                // low front lip
        translate([0, d - 8, 0]) cube([w, 8, 74]);       // taller backstop
        for (xx = [0, w - 6]) translate([xx, 0, 0]) cube([6, d, 34]);   // side walls
    }
    // stack of thin empty pouches lying flat (g small = thin, empty)
    if (stock) for (j = [0 : fill - 1]) translate([w/2 - 52, 22, 8 + j * 7])
        doypack_flat(104, d - 46, 9, variety);
    if (sensors) {
        color(C_DARK()) translate([-8, d/2 - 8, 8]) cube([8, 16, 14]);  // IR sensor
        color(full ? C_AMBER() : C_GREEN()) translate([-10, d/2 - 5, 24]) cube([10, 10, 10]);
    }
}

// ONE-AXIS lay-down deflector: a single rail along +X carries a paddle
// that slides to the active tray. The belt runs the full length in FRONT
// of the tray line; at the active slot the angled paddle deflects the
// sliding pouch off the belt edge, and it slides down a short ramp to lie
// FLAT in the tray. Belt = motion, paddle = divert, gravity = lay-down.
// One motor; n8n commands "go to slot i" when the run's variety/weight flips.
module lay_chute(rail_len, rail_z, slot_x, variety = [0.20, 0.62, 0.32], stage = 99) {
    if (stage >= 7) {
        translate([0, 0, rail_z]) extr40(rail_len);                      // single rail
        color(C_DARK()) translate([-70, -6, rail_z - 40]) nema23();      // one motor, one end
        translate([40, 44, rail_z + 6]) cable_chain(max(70, slot_x - 40));
        translate([slot_x, 0, rail_z])
            color(C_DARK()) translate([-50, -30, -6]) cube([100, 40, 46]);   // carriage
    }
    if (stage >= 8) translate([slot_x, 0, rail_z]) {
        // angled deflector paddle standing in the belt path
        color(C_ALU_D()) translate([0, -30, -110]) rotate([0, 0, 38]) cube([6, 130, 110]);
        // short ramp carrying the deflected pouch back to the tray
        color(C_ALU_D()) translate([-60, 30, -150]) rotate([-32, 0, 0]) cube([120, 150, 3]);
    }
    // a pouch sliding down the ramp, laying flat into the tray
    if (stage >= 12) translate([slot_x, 0, rail_z])
        color(variety) translate([-52, 40, -96]) rotate([-32, 0, 0])
            doypack_flat(100, 140, 9, variety);
}

// `stage` gates the build so the assembly guide can render one image per step.
// 99 = everything, which is what the full-line assembly and the hero renders use.
// Render a step with:  openscad -D stage=5 -o step_05.png block1_labelling_v3.scad
stage = 99;

module block1(stage = 99) {
    L = 2400; W = 800;
    H = B1_bench_h;
    Y0 = B1_equip_y0;

    // safety zone + step badges: floor markings, not build steps — they would
    // only clutter the per-step images, so they arrive with the finished cell
    if (stage >= 12) {
        floor_zone_xy(B1_zone_x0, B1_zone_y0, B1_zone_x1, B1_zone_y1);
        for (b = [[250, 2], [1300, 5], [2100, 6]])
            translate([b[0], 260, 0]) step_badge(b[1]);
    }

    // ---- labelling bench (steps 1-6) ----
    // FLOW FIX 2026-07-26: the stations used to run +X and discharge at x~1900,
    // but the feed conveyor into the tray bank is at x 185-435 — a 1.5 m gap the
    // pouch had no way to cross. The bank MUST be fed at its slot-0 end or the
    // paddle can never reach trays 0-7, so the bench is the thing that turns
    // round: mirrored about its own centre, it now runs -X and discharges at
    // x~500, straight into the feed conveyor.
    translate([0, Y0, 0]) {
        if (stage >= 1) bench(L, W, H);

        if (stage >= 2) translate([L, 0, 0]) mirror([1, 0, 0])
        translate([120, 220, H]) {
            color(C_STEEL()) for (xx = [0, 300]) translate([xx, 60, 0]) cube([20, 40, 300]);
            color(C_STEEL()) translate([-20, 80, 250]) rotate([0, 90, 0]) cylinder(h = 360, r = 10);
            color(C_WHITE()) translate([40, 80, 250]) rotate([0, 90, 0]) cylinder(h = 80, r = 130);
            color([0.75, 0.78, 0.72]) translate([180, 80, 250]) rotate([0, 90, 0]) cylinder(h = 80, r = 130);
        }

        if (stage >= 2) translate([L, 0, 0]) mirror([1, 0, 0]) {
            translate([480, 420, H]) zebra_printer(250, 240, 155);
            color(C_WHITE()) translate([610, 300, H + 60]) rotate([0, 0, -35]) cube([340, 24, 3]);
            color(C_WHITE()) translate([880, 110, H + 60]) rotate([0, 8, 0]) cube([420, 24, 3]);
        }

        if (stage >= 3) translate([L, 0, 0]) mirror([1, 0, 0]) {
            color(C_BELT()) translate([720, 60, H]) cube([1180, 260, 14]);
            translate([740, 70, H + 14]) {
                color(C_ALU_D()) for (yy = [-10, 244]) translate([0, yy, 0]) cube([210, 10, 330]);
                color(C_ALU_D()) translate([0, -10, 300]) cube([16, 264, 60]);
                for (i = [0 : 8]) translate([16, 40, i * 34]) rotate([0, -4, 0])
                    doypack_flat(160, 170, 30);
                color(C_DARK()) translate([60, -18, -6]) rotate([-90, 0, 0]) cylinder(h = 300, r = 16);
            }
            translate([1290, 40, H + 14]) {
                color(C_ALU_D()) for (yy = [0, 270]) translate([0, yy, 0]) cube([40, 30, 340]);
                color(C_ALU_D()) translate([0, 0, 340]) cube([40, 300, 30]);
                color(C_DARK()) translate([-30, 70, 210]) cube([100, 160, 130]);
                color(C_RED()) translate([-10, 110, 160]) cube([60, 80, 50]);
                color(C_GREEN()) translate([54, 90, 300]) cube([12, 10, 12]);
            }
        }

        if (stage >= 4) translate([L, 0, 0]) mirror([1, 0, 0]) {
            translate([1660, 150, H + 14]) bag_opener();
            color(C_KRAFT()) translate([1690, 120, H + 150]) rotate([0, 0, 6]) cube([120, 8, 150]);
            color(C_KRAFT()) translate([1690, 150, H + 150]) rotate([0, 0, -6]) cube([120, 8, 150]);
        }
        if (stage >= 12) translate([L, 0, 0]) mirror([1, 0, 0])
            translate([1490, 90, H + 14]) doypack_flat(110, 170, 30, [0.20, 0.60, 0.30]);

        // discharge transfer plate: bridges the mirrored bench outfeed (x ~500)
        // across to the feed conveyor mouth. Without it the pouch has a 90 mm
        // step and a corner to negotiate on its own.
        if (stage >= 6) color(C_STEEL())
            translate([300, 60, H - 6]) rotate([0, -4, 0]) cube([260, 200, 3]);
    }

    // ======================================================
    //  NEW v3 — AUTO handoff + one-axis lay-down sort into FLAT trays
    // ======================================================
    ST_X = 300; ST_Y = Y0 + 1000;
    PX = 210; MX0 = 120;                     // one straight line of flat trays
    // 12 trays = 4 varieties x 3 weights, in queue order so the paddle
    // only steps forward as n8n advances through the run.
    varieties = [[0.85, 0.25, 0.25], [0.20, 0.62, 0.32], [0.92, 0.78, 0.15], [0.30, 0.42, 0.85]];
    vlabel = ["STRAWB", "MOBYD", "AMNES", "OGKUSH"];
    wlabel = ["4", "10", "20"];
    active = 4;                              // paddle currently over slot 4
    BELT_Y = 150;                            // belt runs in front of the trays
    TRAY_Y = 360;                            // trays sit behind the belt

    // feed belt: +Y from labelling deck output to the start (slot-0 end)
    if (stage >= 6) translate([ST_X + MX0 - 30, Y0 + 360, 0]) rotate([0, 0, 90])
        conveyor(640, 200, H, rough = true, guides = true, motor = true);

    translate([ST_X, ST_Y, 0]) {
        if (stage >= 1) bench(12 * PX + 240, 640, H);

        // benchtop transport belt running +X in FRONT of the tray line
        if (stage >= 5) {
            color(C_BELT()) translate([MX0 - 40, BELT_Y, H]) cube([12 * PX + 80, 200, 12]);
            color(C_STEEL()) for (xx = [MX0 - 40, MX0 + 12 * PX + 20])
                translate([xx, BELT_Y - 10, H - 4]) rotate([-90, 0, 0]) cylinder(h = 220, r = 22);
            color(C_STEEL()) translate([MX0 - 40, BELT_Y - 6, H + 12]) cube([12 * PX + 80, 6, 30]);
        }
        // a couple of flat pouches riding the belt toward the active tray
        if (stage >= 12) for (xx = [MX0 + 40, MX0 + 320])
            translate([xx, BELT_Y + 45, H + 12]) doypack_flat(104, 150, 9, [0.20, 0.60, 0.30]);

        // 12 flat trays behind the belt + per-slot variety/weight placards
        if (stage >= 9) for (i = [0 : 11]) {
            c = floor(i / 3); r = i % 3;
            fullflag = i % 5 == 0;
            translate([MX0 + i * PX, TRAY_Y, H])
                flat_tray(150, 210, fill = 3 + (i % 5), variety = varieties[c],
                          full = fullflag, sensors = stage >= 10, stock = stage >= 12);
            color(C_BLUE()) translate([MX0 + 40 + i * PX, TRAY_Y + 214, H + 40])
                rotate([76, 0, 0]) linear_extrude(2)
                text(str(vlabel[c], " ", wlabel[r]), size = 20, halign = "center");
        }
        // single rail + lay-down paddle, parked at the active slot
        lay_chute(12 * PX, H + 340, MX0 + active * PX + 75,
                  variety = varieties[floor(active / 3)], stage = stage);
    }

    // flow arrow: feed belt -> tray bank
    if (stage >= 12) {
        color(C_YEL()) translate([ST_X + MX0 - 110, Y0 + 840, 0]) cube([90, 150, 3]);
        color(C_YEL()) translate([ST_X + MX0 - 160, Y0 + 980, 0]) linear_extrude(3)
            polygon([[0, 0], [190, 0], [95, 150]]);
        // operator now only monitors (auto handoff = no manual squaring)
        translate([ST_X + 2600, ST_Y + 1650, 0]) rotate([0, 0, 180]) operator();
    }

    // small control box driving the one motor (FluidNC, reused from block 4)
    if (stage >= 11) translate([ST_X + 12 * PX + 260, ST_Y + 120, 0]) rotate([0, 0, 90])
        control_cabinet(360, 200, 480, "SORT-CTRL");

    // ---- spec placard ----
    if (stage >= 12) translate([650, Y0 + 1250, 0])
    placard("BLOCK 1 - LABELLING  (STEPS 1-6)  rev.E", [
        "Zebra ZD421t 300 dpi + DTM PL400e applicator",
        "Front label + QR applied on the fly (n8n queue)",
        "Transport belt: applicator exit -> tray bank (auto)",
        "Empty pouches are thin - they LIE FLAT, never gripped",
        "ONE motor slides a deflector paddle to the active tray",
        "Belt moves, paddle diverts, pouch slides flat into tray",
        "Steps to next slot when n8n's run changes variety/weight",
        "IR fill sensor per tray; suction feeds 1 pouch at fill",
        "Status per pouch: PRINTED -> PILED(slot)"], w = 1250);
}

block1(stage);
