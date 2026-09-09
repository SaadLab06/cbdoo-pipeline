// ============================================================
// CBDOO — AUTOMATED ORDER LINE : FULL ASSEMBLY   rev. F (v4)
//
// Supersedes cbdoo_full_line_v3.scad, which laid all four blocks out in
// ONE row 14.08 m long and 5.8 m deep. The measured warehouse is
// 10.0 x 3.0 x 3.0 m. v3 did not go in the room by 4.28 m of length and
// 3.0 m of width, and no amount of nudging was going to fix that.
//
// v4 folds the line in half. The 10 m of length is used twice:
//
//     NORTH wall   B1 Labelling ----------> B2 Filling          flow +X
//                  ================ walkway ================
//     SOUTH wall   B4 Sorting+Shipping <--- B3 Check+Seal       flow -X
//
// so the pouch goes out along the north wall, crosses at the east end on
// the cross-transfer conveyor, comes back along the south wall, and the
// finished parcel leaves at the shipping bench in the south-west corner —
// beside the door it came in through. This file pulls the CANONICAL set:
//     B1 block1_labelling_v4            (bench + tray bank IN LINE, 800 deep)
//     B2 block2_filling_v3              (outfeed belt on the end, no pallet)
//     B3 block3_doublecheck_sealing_v4  (one 3000 x 900 band, flow -X)
//     B4 block4_sorting_shipping_v4     (110 front-open bins, 22 x 5 rack)
//
// NO LAYOUT NUMBER IS TYPED IN THIS FILE. Block origins, the room, the
// walkway and every safety zone come from params.scad, which lineparams.py
// derives from params.json and refuses to call buildable if the line does
// not physically go in the building.
//
// Regenerate params.scad:  cd ../engine && python lineparams.py --report
// Units = mm.  F5 preview / F6 render.
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
use <../blocks/block1_labelling_v4.scad>
use <../blocks/block2_filling_v3.scad>
use <../blocks/block3_doublecheck_sealing_v4.scad>
use <../blocks/block4_sorting_shipping_v4.scad>

$fn = 20;

// ============================================================
// THE ROOM — 10 x 3 x 3 m, drawn as knee walls so you can see in
// ============================================================
color([0.87, 0.87, 0.88])
    translate([0, 0, -40]) cube([room_length, room_width, 40]);

color([0.81, 0.82, 0.83]) {
    for (gx = [0 : grid_pitch : room_length])
        translate([gx, 0, 0]) cube([5, room_width, 1]);
    for (gy = [0 : grid_pitch : room_width])
        translate([0, gy, 0]) cube([room_length, 5, 1]);
}

module knee_walls(h = 340, t = 120) color([0.78, 0.76, 0.72]) {
    translate([-t, -t, -40]) cube([room_length + 2 * t, t, h]);
    translate([-t, room_width, -40]) cube([room_length + 2 * t, t, h]);
    translate([-t, 0, -40]) cube([t, room_width, h]);
    translate([room_length, 0, -40]) cube([t, room_width, h]);
}
knee_walls();

// the 100 mm no-build strip against every wall
color([0.90, 0.86, 0.72]) {
    for (yy = [0, room_width - room_wall_clearance])
        translate([0, yy, 0]) cube([room_length, room_wall_clearance, 1]);
    for (xx = [0, room_length - room_wall_clearance])
        translate([xx, 0, 0]) cube([room_wall_clearance, room_width, 1]);
}

// ============================================================
// CENTRAL WALKWAY — the only circulation route in the building
// ============================================================
color([0.62, 0.64, 0.66])
    translate([walkway_x0, walkway_y0, 0]) cube([walkway_x1 - walkway_x0, walkway_w, 2]);
color(C_YEL()) for (yy = [walkway_y0, walkway_y1 - 24])
    translate([walkway_x0, yy, 0]) cube([walkway_x1 - walkway_x0, 24, 3]);
// the east end is a dead pocket: the cross-transfer conveyor crosses there
color([0.86, 0.55, 0.20])
    translate([walkway_clear_x1, walkway_y0, 0])
        cube([walkway_x1 - walkway_clear_x1, walkway_w, 2]);

// ============================================================
// THE FOUR BLOCKS — placed at derived origins, two rows
// ============================================================
translate([B1_x, B1_y, 0]) block1();
translate([B2_x, B2_y, 0]) block2();
translate([B3_x, B3_y, 0]) block3();
translate([B4_x, B4_y, 0]) block4();

// ============================================================
// AISLES — the clearance the layout check guarantees, per row
// ============================================================
module aisle(x0, x1, y0, y1) {
    color([0.93, 0.93, 0.78]) translate([x0, y0, 0]) cube([x1 - x0, y1 - y0, 1]);
    color(C_YEL()) for (xx = [x0, x1 - 12]) translate([xx, y0, 0]) cube([12, y1 - y0, 3]);
}
aisle(B1_x + B1_equip_x1, B2_x + B2_equip_x0, B1_y, B1_y + B1_equip_y1);
aisle(B4_x + B4_equip_x1, B3_x + B3_equip_x0, B3_y, B3_y + B3_equip_y1);

// flow arrows: +X along the north row, -X along the south row
module flow_arrow(len) color(C_YEL()) {
    translate([0, -38, 0]) cube([max(len - 150, 10), 76, 3]);
    translate([max(len - 160, 0), -105, 0])
        linear_extrude(3) polygon([[0, 0], [0, 210], [160, 105]]);
}
translate([B1_x + B1_equip_x1 + 60, B1_y + 400, 0]) flow_arrow(560);
translate([B3_x + B3_equip_x0 - 60, B3_y + 620, 0]) rotate([0, 0, 180]) flow_arrow(560);

// ============================================================
// DIMENSIONS — read off the derived layout
// ============================================================
translate([0, room_width + 500, 0])
    dim_x(room_length, str("WAREHOUSE  ", round(room_length / 100) / 10, " m"));
translate([room_length + 500, 0, 0])
    dim_y(room_width, str("WIDTH  ", round(room_width / 100) / 10, " m"));
translate([walkway_x0, walkway_y0 + walkway_w / 2, 0])
    dim_x(walkway_clear_len, str("WALKWAY  ", walkway_w, " mm CLEAR"));

// ============================================================
// TITLE BLOCK — stood off the west wall, outside the room
// ============================================================
module title_block() {
    for (xx = [120, 2960]) translate([xx, 0, 0]) post40(2050);
    translate([0, -22, 700]) {
        color([0.97, 0.97, 0.97]) cube([3120, 22, 1350]);
        color(C_BLUE()) translate([0, -4, 1150]) cube([3120, 5, 200]);
        color(C_WHITE()) translate([60, -7, 1210]) rotate([90, 0, 0]) linear_extrude(2)
            text("CBDOO  -  AUTOMATED ORDER LINE", size = 132);
        lines = [str("Warehouse ", room_length, " x ", room_width, " x ", room_height,
                     " mm   -   walkway ", walkway_w, " mm"),
                 str("300+ pouches / day   -   ", B4_cols * B4_rows,
                     " order bins on a ", B4_cols, " x ", B4_rows, " rack"),
                 "LABEL+PILE > VERIFY+FILL > CHECK+SEAL > SORT+SHIP",
                 "rev. F  -  two-row serpentine  -  layout derived, not drawn"];
        color([0.22, 0.22, 0.25]) for (i = [0 : 3])
            translate([60, -4, 990 - i * 105]) rotate([90, 0, 0]) linear_extrude(2)
                text(lines[i], size = 60);
        color(C_YEL()) translate([0, -4, 0]) cube([3120, 5, 26]);
    }
}
translate([400, -1400, 0]) title_block();

// 1 m scale bar
translate([4600, -900, 0]) {
    for (i = [0 : 3]) color(i % 2 == 0 ? [0.08, 0.08, 0.08] : [0.97, 0.97, 0.97])
        translate([i * 250, 0, 0]) cube([250, 90, 3]);
    color([0.08, 0.08, 0.08]) translate([1080, 0, 0]) linear_extrude(3) text("1 m", size = 110);
}
