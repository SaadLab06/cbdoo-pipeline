// ============================================================
// CBDOO line — BLOCK 2 : FILLING  (steps 7-15)   —  rev. C (v3)
//
// Process unchanged from v2 (Lukas call, 2026-07-22):
//   * print-verification scan at entry: scan QR, tablet checks an open
//     order exists for (variety, weight) else -> misprint (§5)
//   * per-bag taring on the 0.01 g scales (§6): stays at 0.01 g, NOT
//     0.001 g — bag tare varies ~0.3 g, so tare each empty bag.
//
// v2 -> v3 is the warehouse fit. Three changes:
//   1. The placement conveyor moved from the FRONT of the bench to its
//      EAST END. Running it along the front made the block 1980 mm deep
//      for no reason: 800 mm of bench plus 240 mm of belt plus the gap.
//      Depth 1980 -> 800 mm.
//   2. The FIBC pallet of bulk product is GONE from the line. A 700 x 620
//      pallet on the floor of a 3 m wide room is 0.43 m2 that has to come
//      out of the walkway. Bulk is decanted into four 20 L lidded tubs on
//      the bench's lower shelf; the FIBC stays in the stockroom.
//   3. A 1200 mm staging shelf at the west end receives the trays of
//      labelled empties carried down from B1 — v2 had nowhere to put them.
//
// Plus the block now owns the CROSS-TRANSFER conveyor that carries filled
// pouches over the central walkway to B3 on the south wall. It is drawn
// here but sits deliberately outside the block envelope: it is line
// infrastructure crossing a corridor, like a pipe run.
//
// Units = mm.  Row N: local y 0 is the FRONT (operator, walkway side),
// y 800 is the BACK (against the north wall).
// Bench height, belt height and the safety zone come from params.scad
// (lineparams.py <- params.json), not from literals in this file.
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
$fn = 24;

// entry scan post: fixed QR reader over a small stand + verdict LED
// green = order found, red = misprint (pulled to reject tray) (§5)
module verify_scan_post() {
    color(C_ALU_D()) cube([40, 40, 300]);
    color(C_ALU_D()) translate([0, 0, 300]) rotate([0, 90, 0]) cylinder(h = 40, r = 8);
    color([0.10, 0.10, 0.10]) translate([-20, -10, 250]) rotate([28, 0, 0]) cube([80, 56, 44]);
    color(C_GREEN()) translate([50, 8, 250]) cube([12, 12, 12]);
    color(C_RED())   translate([50, 8, 232]) cube([12, 12, 12]);
}

// 20 L lidded decant tub — what replaced the floor pallet
module decant_tub(variety = [0.20, 0.60, 0.30]) {
    color([0.86, 0.87, 0.89]) difference() {
        cube([260, 200, 230]);
        translate([12, 12, 14]) cube([236, 176, 230]);
    }
    color([0.72, 0.73, 0.76]) translate([-6, -6, 230]) cube([272, 212, 14]);
    color(variety) translate([20, -3, 250]) cube([120, 4, 8]);
}

stage = 99;

module block2(stage = 99) {
    SL = 1200; SW = 800;            // staging shelf worktop (trays down from B1)
    FX = 1300; FL = 2000; FW = 800; // fill bench worktop
    H  = B2_bench_h;                // 900 — taller than block 1, operators stand
    SH = B2_in_h;                   // 850 — staging shelf matches B1's worktop
    HB = B2_out_h;                  // 912 belt top handed to block 3, checked to +-15 mm
    CX = 3400;                      // outfeed conveyor x0

    if (stage >= 10) {
        floor_zone_xy(B2_zone_x0, B2_zone_y0, B2_zone_x1, B2_zone_y1);
        for (b = [[500, 7], [1900, 10], [3000, 14]])
            translate([b[0], -140, 0]) step_badge(b[1]);
    }

    // ---- 1. staging shelf: trays of labelled empties arrive from B1 ----
    if (stage >= 1) translate([20, 20, 0]) bench(SL - 40, SW - 40, SH);
    if (stage >= 10) for (i = [0 : 2]) translate([120 + i * 330, 240, SH])
        color(C_ALU()) cube([300, 420, 8 + i * 26]);

    // ---- 2. fill bench ----
    if (stage >= 1) translate([FX + 20, 20, 0]) bench(FL - 40, FW - 40, H);

    // print-verification scan at the bench entry (§5)
    if (stage >= 2) translate([FX + 40, 120, H]) verify_scan_post();

    // misprint reject tray beside the scan
    if (stage >= 3) {
        color(C_RED() * 0.9) translate([FX + 130, 60, H]) difference() {
            cube([170, 200, 120]); translate([12, 12, 12]) cube([146, 176, 120]);
        }
        color(C_WHITE()) translate([FX + 142, 54, H + 40]) rotate([90, 0, 0])
            linear_extrude(2) text("MISPRINT", size = 26);
    }

    // 4 x 0.01 g scales, continuous serial stream
    if (stage >= 4) for (i = [0 : 3]) translate([FX + 420 + i * 400, 420, H]) precision_scale();

    // per-scale stack light: green = OK, orange = top-up, red = short
    if (stage >= 5) {
        states = [2, 1, 0, 2];
        for (i = [0 : 3]) translate([FX + 500 + i * 400, 700, H]) stack_light(states[i], h = 90);
    }

    // guidance + verify tablet (step 7)
    if (stage >= 6) translate([FX + 300, 620, H]) tablet_kiosk();

    // pour cups + the four decant tubs on the lower shelf (bulk product)
    if (stage >= 7) {
        for (i = [0 : 2]) translate([FX + 640 + i * 400, 180, H]) pour_cup();
        varieties = [[0.85, 0.25, 0.25], [0.20, 0.62, 0.32], [0.92, 0.78, 0.15], [0.30, 0.42, 0.85]];
        for (i = [0 : 3]) translate([FX + 120 + i * 440, 100, 298])
            decant_tub(varieties[i]);
    }

    // ---- 3. outfeed placement conveyor at the EAST end, 912 mm ----
    if (stage >= 8) {
        translate([CX, 250, 0]) conveyor(500, 240, HB, guides = true);
        color(C_YEL()) for (i = [0 : 2]) translate([CX + 80 + i * 160, 240, HB + 42]) cube([14, 12, 10]);
    }

    // ---- 4. cross-transfer conveyor: over the walkway, down to B3 ----
    // Outside the block envelope by design — see params.json crossover._why.
    if (stage >= 9) {
        translate([B2_cross_x0, B2_cross_y1, 0]) rotate([0, 0, -90])
            conveyor(B2_cross_y1 - B2_cross_y0, 200, B2_cross_belt_h, guides = true);
        color(C_YEL()) translate([B2_cross_x0 - 60, B2_cross_y0, 0])
            hazard_strip(B2_cross_y1 - B2_cross_y0, 60);
    }

    if (stage >= 10) {
        for (i = [0 : 3]) translate([FX + 460 + i * 400, 470, H + 87])
            doypack(96, 150, 40, [0.20, 0.60, 0.30]);
        for (i = [0 : 2]) translate([CX + 90 + i * 150, 320, HB])
            doypack(96, 168, 46, [0.20, 0.60, 0.30]);
        translate([FX + 900, -900, 0]) operator();
        translate([300, 1100, 0])
        placard("BLOCK 2 - FILLING  (STEPS 7-15)  rev.C", [
            "Entry QR scan - order exists? else MISPRINT",
            "4x 0.01 g scales - continuous serial stream",
            "PER-BAG TARE: tare each empty bag (not a fixed",
            "offset) - bag varies ~0.3 g, beats a 0.001 g scale",
            "v3: 800 mm deep, outfeed belt on the east end",
            "Bulk decanted into 4 tubs - no pallet on this floor",
            "LED per scale: green=OK  orange=top-up  red=short",
            "Status per pouch: PILED -> PRINT_VERIFIED -> FILLED"], w = 1250);
    }
}

block2(stage);
