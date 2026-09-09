// ============================================================
// CBDOO line — BLOCK 1 : LABELLING  (steps 1-6)   —  rev. G (v6)
//
// v5 -> v6: the B1-200 mechanical detail set (block1/detail.py) took the
// block apart joint by joint and found four things that could not be built
// as drawn. All four are fixed here, and all four are now checked in
// block1/b1params.py so they cannot come back:
//
//   C1  the bench conveyor stopped 360 mm short of the transfer plate, so
//       a pouch had nothing under it between x 1940 and x 2300. It is now
//       one 1540 mm run from the magazine to the plate.
//   C2  the trays sat ON the worktop (floor 850) under a belt at 862. A
//       pouch can only be laid on top of a stack from ABOVE it, so the
//       second pouch into any tray would have jammed against the first.
//       The bank bench top is now STEPPED: front y 0..340 at 750 for the
//       trays, rear y 340..640 at 850 for the belt and rail. Nothing above
//       the worktop moved, so belt_top, rail_z and env_h are unchanged.
//   C3  the lay-down ramp rode the carriage and had to clear twelve tray
//       edges over 2.5 m. It is now ONE fixed apron the length of the bank.
//       The blade is the only thing left moving on this axis.
//   C4  the blade discharges at its downstream corner, 130 mm ahead of the
//       carriage centre, so the rail moved 130 mm (same 2520 mm stick) and
//       slot 0 now lands on the tray instead of 130 mm past it.
//
// v4 -> v5: rev G mirrored the whole serpentine (north row now packs
// from the EAST wall, B1 anchored east of B2) but B1's own internal
// layout was never flipped to match. The result: the tray bank (where
// finished pouches get PILED) sat at the block's own far-east end —
// the point FARTHEST from B2's staging shelf — so every full tray had
// to be carried the length of the labelling bench before it could even
// start the walk to B2. v5 fixes this the simplest way possible: mirror
// the whole block about its own envelope. The printing side (rolls,
// Zebra, PL400e, bag opener) and the tray bank swap ends; nothing about
// either bench's own internal geometry changes, they just trade places.
//
// The step-number floor badges are pulled OUT of the mirror and their
// x positions recomputed by hand (EW - old_x): a mirrored badge would
// print its digit backwards when read from directly above, which is
// exactly the view this diagram is for.
//
// Units = mm.  Row N: local y 0 is the FRONT (operator, walkway side),
// y 800 is the BACK (against the north wall).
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
    color(C_ALU_D()) cube([40, 40, 240]);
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
// v4: the backstop moved to the FRONT (-y) face, because the pouch now
// arrives from +y — the belt is behind the trays, not in front of them.
// v6: the belt-side lip is GONE. The fixed apron overhangs the tray and is
// the lip; a 34 mm lip here would be a wall the pouch has to climb.
module flat_tray(w = 150, d = 210, fill = 6, variety = [0.20, 0.60, 0.30], full = false,
                 sensors = true, stock = true) {
    color(C_ALU()) {
        cube([w, d, 6]);                                 // floor
        cube([w, 8, 74]);                                // backstop, front face
        for (xx = [0, w - 6]) translate([xx, 0, 0]) cube([6, d - 20, 34]);  // side walls
    }
    if (stock) for (j = [0 : fill - 1]) translate([w/2 - 52, 24, 8 + j * 7])
        doypack_flat(104, d - 46, 9, variety);
    if (sensors) {
        color(C_DARK()) translate([-8, d/2 - 8, 8]) cube([8, 16, 14]);  // IR sensor
        color(full ? C_AMBER() : C_GREEN()) translate([-10, d/2 - 5, 24]) cube([10, 10, 10]);
    }
}

// ONE-AXIS lay-down deflector. The rail runs +X along the BACK edge of the
// transport belt; the carriage carries a single blade that stands in the belt
// path at 38 deg. Belt = motion, blade = direction, gravity = lay-down.
// One motor; n8n commands "go to slot i" when the run's variety/weight flips.
//
// v6: the ramp is no longer here — it became the fixed apron below, so this
// whole assembly is one blade on one carriage. The blade discharges at its
// DOWNSTREAM corner, +130 mm in X from the carriage centre, which is why the
// caller offsets the rail by the same 130 mm.
module lay_chute(rail_len, rail_z, slot_x, stage = 99) {
    if (stage >= 7) {
        translate([0, 0, rail_z]) extr40(rail_len);                      // single rail
        color(C_DARK()) translate([-70, -6, rail_z - 40]) nema23();      // one motor, west end
        translate([40, 44, rail_z + 6]) cable_chain(max(70, slot_x - 40));
        translate([slot_x, 0, rail_z])
            color(C_DARK()) translate([-50, -10, -6]) cube([100, 44, 46]);   // carriage
    }
    // blade: 330 x 90 x 6 at 38 deg, bottom edge 2 mm over the belt surface.
    // Local y 0 is the belt's BACK edge, so it sweeps to y -197, just short of
    // the front edge at -200 — the apron takes the pouch from there.
    if (stage >= 8) translate([slot_x, 0, rail_z])
        color(C_ALU_D()) translate([-130, 6, -326]) rotate([0, 0, -38])
            cube([330, 6, 90]);
}

// FIXED lay-down apron (v6). One 1.5 mm stainless plate down the whole bank,
// picking the pouch up 2 mm below the belt surface and letting it go 18 mm
// short of the tray, 66 mm above the tray floor — above any stack the tray
// can hold. It does not move, so it has nothing to clear.
module lay_apron(len, y_hi, z_hi, y_lo, z_lo) color(C_STEEL()) hull() {
    translate([0, y_hi - 4, z_hi - 2]) cube([len, 4, 2]);
    translate([0, y_lo, z_lo]) cube([len, 4, 2]);
}

// `stage` gates the build so the assembly guide can render one image per step.
// 99 = everything, which is what the full-line assembly and the hero renders use.
// Render a step with:  openscad -D stage=5 -o step_05.png block1_labelling_v6.scad
stage = 99;

module block1(stage = 99) {
    L  = 2400;  W = 800;            // labelling bench worktop
    H  = B1_bench_h;
    BX = 2500;                      // tray bank bench worktop x0
    BL = 2720; BW = 640;            // tray bank worktop
    PX = 210;  MX0 = 80;            // tray pitch, first tray offset in the bank
    TRAY_Y = 40;                    // trays at the FRONT, where the operator is
    BELT_Y = 380;                   // belt behind them, against the wall side
    FLOW_Y = 320;                   // the y band the pouch travels in on the bench
    // v6 — these five come from block1/params.json and are checked there.
    SHELF  = 750;                   // stepped bank bench: front top, for the trays
    STEP_Y = 340;                   // ... and where it steps up to H for the belt
    CONV   = H + 32;                // bench conveyor surface: H + 18 riser + 14 belt
    AP_HI  = H + 10;                // apron picks up 2 mm below the belt (H+12)
    AP_LO  = AP_HI - 42;            // ... and lets go over the tray
    CAB_X1 = BX + 12 * PX + 200;    // SORT-CTRL far edge = the block envelope
    EW = 5220;                      // block envelope length — the mirror pivot

    if (stage >= 12) floor_zone_xy(B1_zone_x0, B1_zone_y0, B1_zone_x1, B1_zone_y1);

    // step badges: kept OUT of the mirror below and hand-flipped (EW - x) so
    // the digits still read correctly from directly above.
    if (stage >= 12)
        for (b = [[EW - 300, -140, 2], [EW - 1500, -140, 5], [EW - 3600, -140, 6]])
            translate([b[0], b[1], 0]) step_badge(b[2]);

    // v5: the whole block mirrors about its own envelope so the tray bank
    // (piles) lands next to B2 and the printing bench lands at the far end.
    translate([EW, 0, 0]) mirror([1, 0, 0]) {

    // ---- labelling bench (steps 1-6), running +X, discharging at x 2400 ----
    // v3 had to MIRROR this bench so it discharged at its west end, because the
    // tray bank sat behind it and was fed from the west. In line, the bank is
    // simply downstream, so the bench runs the natural way again.
    if (stage >= 1) translate([20, 20, 0]) bench(L - 40, W - 40, H);

    // ribbon + label spindles behind the printer
    if (stage >= 2) translate([120, FLOW_Y + 220, H]) {
        color(C_STEEL()) for (xx = [0, 300]) translate([xx, 60, 0]) cube([20, 40, 300]);
        color(C_STEEL()) translate([-20, 80, 250]) rotate([0, 90, 0]) cylinder(h = 360, r = 10);
        color(C_WHITE()) translate([40, 80, 250]) rotate([0, 90, 0]) cylinder(h = 80, r = 130);
        color([0.75, 0.78, 0.72]) translate([180, 80, 250]) rotate([0, 90, 0]) cylinder(h = 80, r = 130);
    }
    if (stage >= 2) {
        translate([420, FLOW_Y + 60, H]) zebra_printer(250, 240, 155);
        color(C_WHITE()) translate([560, FLOW_Y + 20, H + 60]) rotate([0, 0, 22]) cube([300, 22, 3]);
    }

    // pouch magazine + PL400e applicator over the bench belt.
    // v6: the belt now runs the FULL way to the transfer plate at x 2300 —
    // it used to stop at 1940 and leave the pouch 360 mm of nothing. It sits
    // on 18 mm risers so the plate downstream gets its 4 deg of fall.
    if (stage >= 3) {
        color(C_ALU_D()) translate([760, FLOW_Y - 30, H]) cube([1540, 260, 18]);
        color(C_BELT()) translate([760, FLOW_Y - 30, H + 18]) cube([1540, 260, 14]);
        translate([800, FLOW_Y - 20, CONV]) {
            color(C_ALU_D()) for (yy = [-10, 244]) translate([0, yy, 0]) cube([210, 10, 330]);
            color(C_ALU_D()) translate([0, -10, 300]) cube([16, 264, 60]);
            for (i = [0 : 8]) translate([16, 40, i * 34]) rotate([0, -4, 0])
                doypack_flat(160, 170, 30);
            color(C_DARK()) translate([60, -18, -6]) rotate([-90, 0, 0]) cylinder(h = 300, r = 16);
        }
        translate([1320, FLOW_Y - 40, CONV]) {
            color(C_ALU_D()) for (yy = [0, 270]) translate([0, yy, 0]) cube([40, 30, 340]);
            color(C_ALU_D()) translate([0, 0, 340]) cube([40, 300, 30]);
            color(C_DARK()) translate([-30, 70, 210]) cube([100, 160, 130]);
            color(C_RED()) translate([-10, 110, 160]) cube([60, 80, 50]);
            color(C_GREEN()) translate([54, 90, 300]) cube([12, 10, 12]);
        }
    }

    if (stage >= 4) {
        translate([1720, FLOW_Y + 40, CONV]) bag_opener();
        color(C_KRAFT()) translate([1750, FLOW_Y + 10, H + 150]) rotate([0, 0, 6]) cube([120, 8, 150]);
        color(C_KRAFT()) translate([1750, FLOW_Y + 40, H + 150]) rotate([0, 0, -6]) cube([120, 8, 150]);
    }
    if (stage >= 12) translate([2020, FLOW_Y + 10, CONV])
        doypack_flat(110, 170, 30, [0.20, 0.60, 0.30]);

    // ---- discharge transfer plate: bench conveyor -> transport belt ----
    // v4's whole point, given its real heights in v6: the conveyor discharges
    // at CONV (882) and the belt runs at H+12 (862), so a 260 mm plate falls
    // 18 mm — 4 deg — and lands 2 mm ABOVE the belt. The step is always DOWN.
    // v3 needed a driven 640 mm conveyor and a 90-degree turn here.
    if (stage >= 6) color(C_STEEL()) translate([2300, BELT_Y, CONV])
        rotate([0, 4, 0]) translate([0, 0, -3]) cube([261, 200, 3]);

    // ======================================================
    //  Tray bank — in line with the bench, one wall, one depth
    // ======================================================
    varieties = [[0.85, 0.25, 0.25], [0.20, 0.62, 0.32], [0.92, 0.78, 0.15], [0.30, 0.42, 0.85]];
    vlabel = ["STRAWB", "MOBYD", "AMNES", "OGKUSH"];
    wlabel = ["4", "10", "20"];
    active = 4;                              // paddle currently over slot 4

    translate([BX, 0, 0]) {
        // v6: STEPPED top. Front half at SHELF carries the trays, rear half at
        // H carries the belt and the rail. Two frames butted, one bench.
        if (stage >= 1) {
            translate([20, 20, 0]) bench(BL - 40, STEP_Y - 40, SHELF, shelf = false);
            translate([20, STEP_Y + 20, 0]) bench(BL - 40, BW - STEP_Y - 40, H,
                                                  shelf = false);
        }

        // benchtop transport belt running +X BEHIND the tray line
        if (stage >= 5) {
            color(C_BELT()) translate([MX0 - 40, BELT_Y, H]) cube([12 * PX + 80, 200, 12]);
            color(C_STEEL()) for (xx = [MX0 - 40, MX0 + 12 * PX + 20])
                translate([xx, BELT_Y - 10, H - 4]) rotate([-90, 0, 0]) cylinder(h = 220, r = 22);
            color(C_STEEL()) translate([MX0 - 40, BELT_Y + 200, H + 12]) cube([12 * PX + 80, 6, 30]);
        }
        if (stage >= 12) for (xx = [MX0 + 40, MX0 + 320])
            translate([xx, BELT_Y + 45, H + 12]) doypack_flat(104, 150, 9, [0.20, 0.60, 0.30]);

        // the fixed lay-down apron, spanning the whole tray line (v6, C3)
        if (stage >= 8)
            translate([MX0 - 50, 0, 0]) lay_apron(12 * PX, BELT_Y, AP_HI, 268, AP_LO);

        // 12 flat trays in FRONT of the belt, on the LOW shelf (v6, C2),
        // + per-slot variety/weight placards
        if (stage >= 9) for (i = [0 : 11]) {
            c = floor(i / 3); r = i % 3;
            fullflag = i % 5 == 0;
            translate([MX0 + i * PX, TRAY_Y, SHELF])
                flat_tray(150, 210, fill = 3 + (i % 5), variety = varieties[c],
                          full = fullflag, sensors = stage >= 10, stock = stage >= 12);
            color(C_BLUE()) translate([MX0 + 40 + i * PX, TRAY_Y - 6, SHELF + 40])
                rotate([76, 0, 0]) linear_extrude(2)
                text(str(vlabel[c], " ", wlabel[r]), size = 20, halign = "center");
        }
        // single rail + blade, parked at the active slot. The rail sits along
        // the BACK edge of the belt, so the blade sweeps the pouch forward off
        // the belt and the fixed apron carries it into the tray.
        // v6 (C4): the rail starts 130 mm before the first tray, not level with
        // it, because the blade discharges 130 mm downstream of the carriage.
        translate([MX0 - 130, BELT_Y + 200, 0])
            lay_chute(12 * PX, H + 340, active * PX + 75, stage = stage);
    }

    // small control box driving the one motor (FluidNC, reused from block 4).
    // Turned on its side so its 200 mm depth, not its 360 mm width, is what
    // eats into the block length — cabinet_x1 is what sets B1's envelope.
    if (stage >= 11) translate([CAB_X1 - 200, 700, 0]) rotate([0, 0, -90])
        control_cabinet(360, 200, 480, "SORT-CTRL");

    if (stage >= 12) {
        // flow arrow along the bench -> bank hand-off
        color(C_YEL()) translate([2080, BELT_Y + 80, 0]) cube([330, 90, 3]);
        color(C_YEL()) translate([2410, BELT_Y + 20, 0]) linear_extrude(3)
            polygon([[0, 0], [0, 210], [150, 105]]);
        // operator now only monitors (auto handoff = no manual squaring)
        translate([3600, -900, 0]) operator();
        translate([600, 900, 0])
        placard("BLOCK 1 - LABELLING  (STEPS 1-6)  rev.G", [
            "Zebra ZD421t 300 dpi + DTM PL400e applicator",
            "Front label + QR applied on the fly (n8n queue)",
            "v5: tray bank moved next to B2 - shortest carry",
            "v6: tray shelf 100 mm BELOW the worktop, so a pouch is",
            "     laid on TOP of the stack, not into the side of it",
            "v6: one fixed lay-down apron; only the blade moves",
            "Applicator discharges straight onto the belt",
            "Empty pouches are thin - they LIE FLAT, never gripped",
            "ONE motor slides a deflector blade to the active tray",
            "Steps to next slot when n8n's run changes variety/weight",
            "IR fill sensor per tray; suction feeds 1 pouch at fill",
            "Status per pouch: PRINTED -> PILED(slot)"], w = 1250);
    }
    } // end mirror
}

block1(stage);
