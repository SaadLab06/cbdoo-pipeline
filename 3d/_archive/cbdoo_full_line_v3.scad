// ============================================================
// CBDOO — AUTOMATED ORDER LINE : FULL ASSEMBLY   rev. E (v3)
//
// Supersedes cbdoo_full_line_v2.scad, which still included the v2
// files for blocks 1 and 3. The 2026-07-22 addendum makes v3 final
// for both, so this file pulls the CANONICAL set:
//     B1 block1_labelling_v3          (belt + 1-axis paddle, 12 flat trays)
//     B2 block2_filling_v2
//     B3 block3_doublecheck_sealing_v3 (FR-900 confirmed, guide rail)
//     B4 block4_sorting_shipping_v2    (110 bins, 11 x 10)
//
// NO LAYOUT NUMBER IS TYPED IN THIS FILE. Block origins, floor size
// and safety zones all come from params.scad, which lineparams.py
// derives from params.json and refuses to emit if the layout is not
// buildable (overlapping equipment, zone smaller than its own kit,
// zone off the floor, BOM outside the published envelope).
//
// Regenerate params.scad:  python lineparams.py --report
// Units = mm.  F5 preview / F6 render.
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
use <../blocks/block1_labelling_v3.scad>
use <../blocks/block2_filling_v2.scad>
use <../blocks/block3_doublecheck_sealing_v3.scad>
use <../blocks/block4_sorting_shipping_v2.scad>

$fn = 20;

// ============================================================
// FACTORY FLOOR — sized by lineparams, not by eye
// ============================================================
color([0.87, 0.87, 0.88])
    translate([floor_x0, floor_y0, -40]) cube([floor_w, floor_d, 40]);

color([0.81, 0.82, 0.83]) {
    for (gx = [floor_x0 : grid_pitch : floor_x1])
        translate([gx, floor_y0, 0]) cube([5, floor_d, 1]);
    for (gy = [floor_y0 : grid_pitch : floor_y1])
        translate([floor_x0, gy, 0]) cube([floor_w, 5, 1]);
}

// pedestrian walkway across the front, inside the front margin
WALK_Y = line_y0 - walkway_w - 400;
color([0.62, 0.64, 0.66]) translate([floor_x0, WALK_Y, 0]) cube([floor_w, walkway_w, 2]);
color(C_YEL()) for (yy = [WALK_Y - 24, WALK_Y + walkway_w])
    translate([floor_x0, yy, 0]) cube([floor_w, 24, 3]);

// ============================================================
// THE FOUR BLOCKS — placed at derived origins
// ============================================================
translate([B1_x, 0, 0]) block1();
translate([B2_x, 0, 0]) block2();
translate([B3_x, 0, 0]) block3();
translate([B4_x, 0, 0]) block4();

// ============================================================
// AISLES — the clearance the layout check guarantees
// ============================================================
module aisle(x, y0, y1) {
    color([0.93, 0.93, 0.78]) translate([x, y0, 0]) cube([aisle_min, y1 - y0, 1]);
    color(C_YEL()) for (xx = [x, x + aisle_min - 12])
        translate([xx, y0, 0]) cube([12, y1 - y0, 3]);
}
AISLES = [[B1_x + B1_equip_x1, B2_x + B2_equip_x0],
          [B2_x + B2_equip_x1, B3_x + B3_equip_x0],
          [B3_x + B3_equip_x1, B4_x + B4_equip_x0]];
for (a = AISLES) aisle(a[0], line_y0, line_y0 + 1400);

// flow arrows down the middle of each aisle
module flow_arrow(len) color(C_YEL()) {
    translate([0, -38, 0]) cube([max(len - 150, 10), 76, 3]);
    translate([max(len - 160, 0), -105, 0])
        linear_extrude(3) polygon([[0, 0], [0, 210], [160, 105]]);
}
for (a = AISLES) translate([a[0], line_y0 + 700, 0]) flow_arrow(a[1] - a[0]);

// ============================================================
// DIMENSIONS — read off the derived layout
// ============================================================
translate([line_x0, floor_y0 + 700, 0])
    dim_x(line_length, str("TOTAL LINE  ", round(line_length / 100) / 10, " m"));
translate([B4_x, line_y1 + 300, 0])
    dim_x(B4_gantry_span(), str("GANTRY  (", B4_cols * B4_rows, " bins)"));

function B4_gantry_span() = (B4_cols - 1) * B4_pitch_x + B4_bin_w + 260;

// ============================================================
// TITLE BLOCK
// ============================================================
module title_block() {
    for (xx = [120, 2960]) translate([xx, 0, 0]) post40(2050);
    translate([0, -22, 700]) {
        color([0.97, 0.97, 0.97]) cube([3120, 22, 1350]);
        color(C_BLUE()) translate([0, -4, 1150]) cube([3120, 5, 200]);
        color(C_WHITE()) translate([60, -7, 1210]) rotate([90, 0, 0]) linear_extrude(2)
            text("CBDOO  -  AUTOMATED ORDER LINE", size = 132);
        lines = [str("Line ", line_length, " x ", line_depth,
                     " mm   -   floor ", floor_w, " x ", floor_d, " mm"),
                 str("300+ pouches / day   -   ", B4_cols * B4_rows,
                     " order bins   -   QR per pouch"),
                 "LABEL+PILE > VERIFY+FILL > CHECK+SEAL > SORT+SHIP",
                 "rev. E  -  canonical v3 blocks  -  layout derived, not drawn"];
        color([0.22, 0.22, 0.25]) for (i = [0 : 3])
            translate([60, -4, 990 - i * 105]) rotate([90, 0, 0]) linear_extrude(2)
                text(lines[i], size = 60);
        color(C_YEL()) translate([0, -4, 0]) cube([3120, 5, 26]);
    }
}
translate([floor_x0 + 400, floor_y0 + 1100, 0]) title_block();

// 1 m scale bar
translate([floor_x0 + 4400, floor_y0 + 400, 0]) {
    for (i = [0 : 3]) color(i % 2 == 0 ? [0.08, 0.08, 0.08] : [0.97, 0.97, 0.97])
        translate([i * 250, 0, 0]) cube([250, 90, 3]);
    color([0.08, 0.08, 0.08]) translate([1080, 0, 0]) linear_extrude(3) text("1 m", size = 110);
}
