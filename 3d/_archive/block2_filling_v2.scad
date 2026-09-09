// ============================================================
// CBDOO line — BLOCK 2 : FILLING  (steps 7-15)   —  rev. B (v2)
// Post-call update (Lukas, 2026-07-22):
//   + print-verification scan at entry: scan QR, tablet checks an
//     open order exists for (variety, weight) else -> misprint (§5)
//   + per-bag taring workflow on the 0.01 g scales (§6): stays at
//     0.01 g, NOT 0.001 g - bag tare varies ~0.3 g, so tare each
//     empty bag individually rather than a fixed offset.
// Units = mm.  Also `use`d by cbdoo_full_line_v3.
//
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
    color([0.10, 0.10, 0.10]) translate([-20, -10, 250]) rotate([28, 0, 0]) cube([80, 56, 44]); // reader head
    color(C_GREEN()) translate([50, 8, 250]) cube([12, 12, 12]);
    color(C_RED())   translate([50, 8, 232]) cube([12, 12, 12]);
}

module block2() {
    L = 2000; W = 800;
    H = B2_bench_h;                 // 900 — taller than block 1, operators stand
    HB = B2_out_h;                  // belt top handed to block 3, checked to +-15 mm
    Y0 = 480;                       // bench sits behind the placement belt

    // safety zone + badges
    floor_zone_xy(B2_zone_x0, B2_zone_y0, B2_zone_x1, B2_zone_y1);
    for (b = [[300, 7], [900, 10], [1500, 14]])
        translate([b[0], -480, 0]) step_badge(b[1]);

    // ---- placement conveyor toward block 3 ----
    conveyor(L, 240, HB, guides = true);
    color(C_YEL()) for (i = [0 : 4]) translate([160 + i * 400, -10, HB + 42]) cube([14, 12, 10]);
    for (i = [0 : 3])
        translate([200 + i * 400, 200, HB]) rotate([0, 0, 180]) doypack_flat(96, 150, 40, [0.20, 0.60, 0.30]);

    // ---- NEW §5: print-verification scan at the belt entry ----
    translate([40, -70, 0]) verify_scan_post();
    // small reject tray for misprints beside the scan
    color(C_RED() * 0.9) translate([-140, -120, 700]) difference() {
        cube([170, 200, 120]); translate([12, 12, 12]) cube([146, 176, 120]);
    }
    color(C_WHITE()) translate([-128, -126, 40]) rotate([90, 0, 0]) linear_extrude(2) text("MISPRINT", size = 26);

    // ---- filling bench ----
    translate([0, Y0, 0]) {
        bench(L, W, H);

        // tablet with the guidance + verify app (step 7)
        translate([260, 620, H]) tablet_kiosk();

        // 4 scales + stack lights (green / amber / red / green states)
        states = [2, 1, 0, 2];
        for (i = [0 : 3]) translate([390 + i * 400, 60, H]) {
            precision_scale();
            translate([85, 320, 0]) stack_light(states[i], h = 90);
        }
        for (i = [0 : 2]) translate([680 + i * 400, 160, H]) pour_cup();
        translate([420, 150, H + 87]) doypack(96, 150, 40, [0.20, 0.60, 0.30]);
        translate([1780, 560, H]) doypack(80, 110, 26, [0.95, 0.58, 0.08]);
    }

    // ---- bulk product: FIBC bag on a pallet beside the bench ----
    translate([2250, Y0 + 100, 0]) {
        pallet(700, 620);
        color([0.82, 0.78, 0.66]) hull() {
            translate([60, 60, 100]) cube([580, 500, 4]);
            translate([100, 100, 700]) cube([500, 420, 4]);
        }
        color(C_DARK()) translate([120, 120, 700]) cube([460, 380, 8]);
    }

    translate([1000, Y0 + 1250, 0]) operator();

    // ---- spec placard ----
    translate([450, Y0 + 1600, 0]) placard("BLOCK 2 - FILLING  (STEPS 7-15)  rev.B", [
        "NEW: entry QR scan - order exists? else MISPRINT",
        "4x 0.01 g scales - continuous serial stream",
        "PER-BAG TARE: tare each empty bag (not a fixed",
        "offset) - bag varies ~0.3 g, beats a 0.001 g scale",
        "LED per scale: green=OK  orange=top-up  red=short",
        "Status per pouch: PILED -> PRINT_VERIFIED -> FILLED"]);
}

block2();
