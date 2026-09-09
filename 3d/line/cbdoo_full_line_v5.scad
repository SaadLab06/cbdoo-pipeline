// ============================================================
// CBDOO — AUTOMATED ORDER LINE : FULL ASSEMBLY   rev. G (v5)
//
// Supersedes cbdoo_full_line_v4.scad. v4 folded the line into a two-row
// serpentine to fit a 10.0 x 3.0 x 3.0 m room, and it did — in an EMPTY room.
//
// On 2026-07-27 the client sent the room's real shape: a toilet block stands
// in one corner. It is the one thing in that building that does not move —
// they are clearing everything else to the upper floor, but plumbing does not
// go upstairs. v4 put TWO things inside it: 1.9 m of B3 Check+Seal, and the
// whole cross-transfer conveyor.
//
// v5 changes three things and nothing else:
//
//   1. THE TURN MOVES TO THE FREE END. v4 ran the north row west->east and
//      turned at the EAST end, which is the toilet corner. v5 mirrors the
//      serpentine: the north row runs east->west, the cross-transfer drops at
//      the WEST end, and the south row runs back west->east.
//
//   2. THE BIN RACK STANDS UP FURTHER. 22 columns x 5 tiers -> 13 x 9.
//      Same wall, 1620 mm shorter, 117 bins instead of 110. See v5 of B4.
//
//   3. THE PACKING BENCH LEAVES THE ROOM. It is the only station with no
//      machine on it. Drawn here in dashed outline, outside the east wall.
//
// The result has 1230 mm of SPARE length in the south row, which is the point:
// the toilet was never measured. lineparams.py turns that spare into a stated
// tolerance — this layout survives a toilet up to 3230 mm long, against the
// 2000 mm assumed here. If it comes back bigger than that, the B3/B4 aisle is
// what gives, down to aisle_min.
//
// NO LAYOUT NUMBER IS TYPED IN THIS FILE. Block origins, the room, the toilet,
// the walkway and every safety zone come from params.scad, which lineparams.py
// derives from params.json and refuses to call buildable if the line does not
// physically go in the building.
//
// Regenerate params.scad:  cd ../engine && python lineparams.py --report
// Units = mm.  F5 preview / F6 render.
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
use <../blocks/block1_labelling_v6.scad>
use <../blocks/block2_filling_v4.scad>
use <../blocks/block3_doublecheck_sealing_v4.scad>
use <../blocks/block4_sorting_shipping_v5.scad>

$fn = 20;

// toggles, so the same file makes every picture in the proposal
show_toilet   = true;
show_outside  = true;
show_labels   = true;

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
// THE TOILET — the obstacle the whole revision is about.
// Full height on purpose: this is a built room, not a floor marking.
// ============================================================
if (show_toilet) {
    ow = obstacle_x1 - obstacle_x0;
    od = obstacle_y1 - obstacle_y0;
    color([0.16, 0.16, 0.18])
        translate([obstacle_x0, obstacle_y0, 0]) cube([ow, od, 2400]);
    // hazard banding at floor level so it reads in a top view too
    color(C_YEL()) translate([obstacle_x0, obstacle_y0, 0]) {
        cube([ow, 40, 4]);
        translate([0, 0, 0]) cube([40, od, 4]);
    }
    if (show_labels) {
        color(C_WHITE()) translate([obstacle_x0 + 180, obstacle_y0 - 6, 1500])
            rotate([90, 0, 0]) linear_extrude(2) text("TOILET", size = 190);
        color([0.72, 0.73, 0.76]) translate([obstacle_x0 + 180, obstacle_y0 - 6, 1300])
            rotate([90, 0, 0]) linear_extrude(2) text("CANNOT BE USED", size = 96);
        color([0.72, 0.73, 0.76]) translate([obstacle_x0 + 180, obstacle_y0 - 6, 1160])
            rotate([90, 0, 0]) linear_extrude(2)
            text(str(ow, " x ", od, " mm  (ASSUMED)"), size = 80);
    }
}

// ============================================================
// CENTRAL WALKWAY — the only circulation route in the building
// ============================================================
color([0.62, 0.64, 0.66])
    translate([walkway_x0, walkway_y0, 0]) cube([walkway_x1 - walkway_x0, walkway_w, 2]);
color(C_YEL()) for (yy = [walkway_y0, walkway_y1 - 24])
    translate([walkway_x0, yy, 0]) cube([walkway_x1 - walkway_x0, 24, 3]);
// the cross-transfer crosses at the WEST end now; that stub is the dead pocket
color([0.86, 0.55, 0.20])
    translate([walkway_x0, walkway_y0, 0])
        cube([walkway_clear_x0 - walkway_x0, walkway_w, 2]);

// ============================================================
// THE FOUR BLOCKS — placed at derived origins, two rows
// ============================================================
translate([B1_x, B1_y, 0]) block1();
translate([B2_x, B2_y, 0]) block2();
translate([B3_x, B3_y, 0]) block3();
translate([B4_x, B4_y, 0]) block4();

// ============================================================
// THE RESERVE — the spare length that absorbs a bigger toilet.
//
// It is NOT a strip of floor next to the toilet: the row packs westward, so
// B4 sits hard against the toilet and the slack lands in the B3 -> B4 aisle
// instead. That aisle IS the tolerance. If the toilet measures longer than
// the 2000 mm assumed, the aisle is what gives, down to aisle_min.
//
// Drawn, because a margin nobody can see is a margin nobody believes.
// ============================================================
reserve_x0 = B3_x + B3_equip_x1;
reserve_x1 = B4_x + B4_equip_x0;
reserve_w  = reserve_x1 - reserve_x0;
if (reserve_w > 100) {
    color([0.20, 0.62, 0.36, 0.40])
        translate([reserve_x0, room_wall_clearance, 0])
            cube([reserve_w, B4_equip_y1 - B4_equip_y0, 3]);
    if (show_labels) {
        color([0.10, 0.42, 0.24]) translate([reserve_x0 + 60, 620, 0]) linear_extrude(4)
            text(str("RESERVE ", reserve_w, " mm"), size = 118);
        color([0.10, 0.42, 0.24]) translate([reserve_x0 + 60, 450, 0]) linear_extrude(4)
            text(str("toilet may grow to ", obstacle_max_len, " mm"), size = 86);
        color([0.10, 0.42, 0.24]) translate([reserve_x0 + 60, 300, 0]) linear_extrude(4)
            text(str("this aisle absorbs it, down to ", aisle_min, " mm"), size = 86);
    }
}

// ============================================================
// PACKING BENCH — outside the room, dashed. Steps 27-30.
// ============================================================
if (show_outside) {
    px = room_length + 700;
    translate([px, room_wall_clearance, 0]) {
        bench(1800, 800, 900);
        translate([300, 300, 900]) tablet_kiosk();
        translate([760, 240, 900]) parcel(300, 240, 170);
        translate([1300, 420, 900]) zebra_printer(200, 190, 125);
        color(C_WHITE()) translate([1420, 120, 900]) cube([330, 300, 240]);
        translate([620, 60, 900]) {                        // webcam boom arm
            color(C_STEEL()) cube([26, 26, 640]);
            color(C_STEEL()) translate([0, 0, 614]) cube([320, 26, 26]);
            color([0.10, 0.10, 0.10]) translate([270, -12, 560]) cylinder(h = 54, r = 30);
        }
    }
    // dashed outline = not in this room
    color([0.20, 0.62, 0.36]) for (i = [0 : 13])
        translate([px - 120 + i * 160, room_wall_clearance - 120, 0]) cube([90, 24, 3]);
    color([0.20, 0.62, 0.36]) for (i = [0 : 13])
        translate([px - 120 + i * 160, room_wall_clearance + 1000, 0]) cube([90, 24, 3]);
    if (show_labels) {
        color([0.10, 0.42, 0.24]) translate([px - 100, room_wall_clearance - 400, 0])
            linear_extrude(3) text("PACK + PARCELS OUT  -  OUTSIDE THE ROOM", size = 120);
        color([0.10, 0.42, 0.24]) translate([px - 100, room_wall_clearance - 580, 0])
            linear_extrude(3) text("1800 x 800 mm  -  no machine, a person and tape", size = 88);
    }
}

// ============================================================
// AISLES — the clearance the layout check guarantees, per row
// ============================================================
module aisle(x0, x1, y0, y1) {
    color([0.93, 0.93, 0.78]) translate([x0, y0, 0]) cube([x1 - x0, y1 - y0, 1]);
    color(C_YEL()) for (xx = [x0, x1 - 12]) translate([xx, y0, 0]) cube([12, y1 - y0, 3]);
}
aisle(B2_x + B2_equip_x1, B1_x + B1_equip_x0, B1_y, B1_y + B1_equip_y1);
aisle(B3_x + B3_equip_x1, B4_x + B4_equip_x0, B3_y, B3_y + B3_equip_y1);

// flow arrows: -X along the north row, +X along the south row
module flow_arrow(len) color(C_YEL()) {
    translate([0, -38, 0]) cube([max(len - 150, 10), 76, 3]);
    translate([max(len - 160, 0), -105, 0])
        linear_extrude(3) polygon([[0, 0], [0, 210], [160, 105]]);
}
translate([B1_x + B1_equip_x0 - 60, B1_y + 400, 0]) rotate([0, 0, 180]) flow_arrow(560);
translate([B3_x + B3_equip_x1 + 60, B3_y + 620, 0]) flow_arrow(560);

// ============================================================
// DIMENSIONS — read off the derived layout
// ============================================================
if (show_labels) {
    translate([0, room_width + 500, 0])
        dim_x(room_length, str("WAREHOUSE  ", round(room_length / 100) / 10, " m"));
    translate([-500, 0, 0])
        dim_y(room_width, str("WIDTH  ", round(room_width / 100) / 10, " m"));
    translate([walkway_clear_x0, walkway_y0 + walkway_w / 2, 0])
        dim_x(walkway_clear_len, str("WALKWAY  ", walkway_w, " mm CLEAR"));
}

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
                 "LABEL+PILE > VERIFY+FILL > CHECK+SEAL > SORT > PACK",
                 "rev. G  -  toilet-adapted  -  layout derived, not drawn"];
        color([0.22, 0.22, 0.25]) for (i = [0 : 3])
            translate([60, -4, 990 - i * 105]) rotate([90, 0, 0]) linear_extrude(2)
                text(lines[i], size = 60);
        color(C_YEL()) translate([0, -4, 0]) cube([3120, 5, 26]);
    }
}
if (show_labels) translate([400, -1400, 0]) title_block();

// 1 m scale bar
if (show_labels) translate([4600, -900, 0]) {
    for (i = [0 : 3]) color(i % 2 == 0 ? [0.08, 0.08, 0.08] : [0.97, 0.97, 0.97])
        translate([i * 250, 0, 0]) cube([250, 90, 3]);
    color([0.08, 0.08, 0.08]) translate([1080, 0, 0]) linear_extrude(3) text("1 m", size = 110);
}
