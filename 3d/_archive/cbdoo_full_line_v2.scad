// ============================================================
// CBDOO — AUTOMATED ORDER LINE : FULL ASSEMBLY   rev. D (v2)
// Post-call update (Lukas, 2026-07-22). Blocks pulled from the
// _v2 files (originals untouched):
//   B1 + bag opener, piling table, gravity magazines
//   B2 + print-verification scan, per-bag tare
//   B3   per-bag re-weigh, SEALER = TBD (team unit)
//   B4   110 bins (11x10), ready-row slides, 50/100 g XL zone
// Units = mm. F5 preview / F6 render.
// ============================================================

use <cbdoo_lib.scad>
use <block1_labelling_v2.scad>
use <block2_filling_v2.scad>
use <block3_doublecheck_sealing_v2.scad>
use <block4_sorting_shipping_v2.scad>

$fn = 20;

// ---- line layout along the flow ----
X1 = 0;      // Block 1 : Labelling
X2 = 2900;   // Block 2 : Filling
X3 = 5300;   // Block 3 : Check + Seal
X4 = 8900;   // Block 4 : Sorting+Shipping (bigger now: 110 bins)

module flow_arrow(len) color(C_YEL()) {
    translate([0, -38, 0]) cube([len - 150, 76, 3]);
    translate([len - 160, -105, 0]) linear_extrude(3) polygon([[0, 0], [0, 210], [160, 105]]);
}

// ============================================================
// FACTORY FLOOR (framed to the line footprint)
// ============================================================
FLW = 16800; FLD = 7200;                                  // floor width / depth
color([0.87, 0.87, 0.88]) translate([-3600, -3450, -40]) cube([FLW, FLD, 40]);
color([0.81, 0.82, 0.83]) for (gx = [-3000 : 1000 : FLW - 3600]) translate([gx, -3450, 0]) cube([5, FLD, 1]);
color([0.81, 0.82, 0.83]) for (gy = [-3000 : 1000 : FLD - 3450]) translate([-3600, gy, 0]) cube([FLW, 5, 1]);
// pedestrian walkway along the front
color([0.62, 0.64, 0.66]) translate([-3600, -3200, 0]) cube([FLW, 460, 2]);
color(C_YEL()) for (yy = [-3210, -2740]) translate([-3600, yy, 0]) cube([FLW, 24, 3]);

// ============================================================
// THE FOUR BLOCKS
// ============================================================
translate([X1, 0, 0]) block1();
translate([X2, 0, 0]) block2();
translate([X3, 0, 0]) block3();
translate([X4, 0, 0]) block4();

// flow arrows between blocks
translate([X1 + 2450, 880, 0]) flow_arrow(420);
translate([X2 + 2030, 120, 0]) flow_arrow(X3 - X2 - 2060);
translate([X3 + 2950, 120, 0]) flow_arrow(X4 - X3 - 2980);

// ============================================================
// DIMENSIONS
// ============================================================
translate([X1, -2850, 0]) dim_x(X4 + 3600, str("TOTAL  ~ ", round((X4 + 3600) / 100) / 10, " m"));
translate([X4, 2650, 0]) dim_x(2480, "GANTRY 2 480 (110 bins)");

// ============================================================
// TITLE BLOCK + LEGEND + SCALE BAR
// ============================================================
module title_block() {
    for (xx = [120, 2960]) translate([xx, 0, 0]) post40(2050);
    translate([0, -22, 700]) {
        color([0.97, 0.97, 0.97]) cube([3120, 22, 1350]);
        color(C_BLUE()) translate([0, -4, 1150]) cube([3120, 5, 200]);
        color(C_WHITE()) translate([60, -7, 1210]) rotate([90, 0, 0]) linear_extrude(2)
            text("CBDOO  -  AUTOMATED ORDER LINE", size = 132);
        lines = ["300+ pouches / day   -   110 order bins   -   QR per pouch",
                 "3 -> 2 operators   -   per-bag tare, status tracked end to end",
                 "LABEL+PILE  >  VERIFY+FILL  >  CHECK+SEAL  >  SORT(110)+SHIP",
                 "Scale 1:1 (mm)  -  rev. D  -  post-call 22 Jul 2026"];
        color([0.22, 0.22, 0.25]) for (i = [0 : 3])
            translate([60, -4, 990 - i * 105]) rotate([90, 0, 0]) linear_extrude(2) text(lines[i], size = 60);
        color(C_YEL()) translate([0, -4, 0]) cube([3120, 5, 26]);
    }
}
translate([-3350, -2400, 0]) title_block();

module led_legend() {
    translate([720, 0, 0]) post40(1500);
    translate([0, -20, 760]) {
        color([0.97, 0.97, 0.97]) cube([1480, 20, 640]);
        color(C_BLUE()) translate([0, -3, 540]) cube([1480, 4, 100]);
        color(C_WHITE()) translate([40, -5, 566]) rotate([90, 0, 0]) linear_extrude(2) text("LED STATUS", size = 56);
        chips = [[C_GREEN(), "complete -> slides to ready row"],
                 [C_AMBER(), "awaiting 50-100 g / top-up"],
                 [C_RED(),   "pouches missing / short"]];
        for (i = [0 : 2]) {
            color(chips[i][0]) translate([46, -4, 400 - i * 130]) cube([80, 5, 80]);
            color([0.22, 0.22, 0.25]) translate([170, -4, 420 - i * 130]) rotate([90, 0, 0]) linear_extrude(2)
                text(chips[i][1], size = 44);
        }
    }
}
translate([200, -2650, 0]) led_legend();

// 1 m scale bar on the floor
translate([2200, -3150, 0]) {
    for (i = [0 : 3]) color(i % 2 == 0 ? [0.08, 0.08, 0.08] : [0.97, 0.97, 0.97])
        translate([i * 250, 0, 0]) cube([250, 90, 3]);
    color([0.08, 0.08, 0.08]) translate([1080, 0, 0]) linear_extrude(3) text("1 m", size = 110);
}
