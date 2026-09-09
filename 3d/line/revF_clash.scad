// ============================================================
// THE PROBLEM, rendered — rev F laid over the toilet it did not know about.
//
// This file exists for one picture: the "before" in the rev G proposal. It
// pulls the FROZEN rev F origins, not the live ones, so regenerating params
// can never quietly make this drawing agree with the fix.
//
// Two things collide, both in red:
//   - B3 Check + Seal, 1900 of its 3000 mm standing inside the toilet
//   - B2's cross-transfer conveyor, running straight through the corner
// ============================================================

include <../engine/params_revF_frozen.scad>
use <../engine/cbdoo_lib.scad>
use <../blocks/block1_labelling_v4.scad>
use <../blocks/block2_filling_v3.scad>
use <../blocks/block3_doublecheck_sealing_v4.scad>
use <../blocks/block4_sorting_shipping_v4.scad>

$fn = 20;

// floor + grid
color([0.87, 0.87, 0.88]) translate([0, 0, -40]) cube([room_length, room_width, 40]);
color([0.81, 0.82, 0.83]) {
    for (gx = [0 : grid_pitch : room_length]) translate([gx, 0, 0]) cube([5, room_width, 1]);
    for (gy = [0 : grid_pitch : room_width]) translate([0, gy, 0]) cube([room_length, 5, 1]);
}
module knee_walls(h = 340, t = 120) color([0.78, 0.76, 0.72]) {
    translate([-t, -t, -40]) cube([room_length + 2 * t, t, h]);
    translate([-t, room_width, -40]) cube([room_length + 2 * t, t, h]);
    translate([-t, 0, -40]) cube([t, room_width, h]);
    translate([room_length, 0, -40]) cube([t, room_width, h]);
}
knee_walls();

// walkway
color([0.62, 0.64, 0.66])
    translate([walkway_x0, walkway_y0, 0]) cube([walkway_x1 - walkway_x0, walkway_w, 2]);

// the four rev F blocks, exactly where rev F put them
translate([B1_x, B1_y, 0]) block1();
translate([B2_x, B2_y, 0]) block2();
translate([B3_x, B3_y, 0]) block3();
translate([B4_x, B4_y, 0]) block4();

// the toilet, drawn transparent so you can see what is inside it
ow = obstacle_x1 - obstacle_x0;
od = obstacle_y1 - obstacle_y0;
color([0.16, 0.16, 0.18, 0.55])
    translate([obstacle_x0, obstacle_y0, 0]) cube([ow, od, 2400]);

// The two clashes, in red. Drawn TALLER than the toilet on purpose: from
// directly above, anything shorter than the 2400 mm block is behind it, and
// the one picture whose whole job is to show the collision would show a
// clean grey box instead.
module clash(x0, x1, y0, y1) {
    color([0.85, 0.10, 0.10, 0.55]) translate([x0, y0, 0]) cube([x1 - x0, y1 - y0, 2600]);
    color([0.85, 0.10, 0.10]) translate([x0, y0, 0]) cube([x1 - x0, y1 - y0, 8]);
}
// B3 equipment inside the toilet footprint
clash(obstacle_x0, B3_x + B3_equip_x1, B3_y, min(B3_y + B3_equip_y1, obstacle_y1));
// B2's cross-transfer conveyor inside it
clash(B2_x + B2_cross_x0, B2_x + B2_cross_x1, obstacle_y0, obstacle_y1);

color([0.72, 0.05, 0.05]) translate([obstacle_x0 - 2600, obstacle_y0 - 900, 0])
    linear_extrude(4) text("REV F DOES NOT FIT", size = 220);
color([0.30, 0.30, 0.32]) translate([obstacle_x0 - 2600, obstacle_y0 - 1180, 0])
    linear_extrude(4) text("1.9 m of CHECK + SEAL and the whole cross-transfer", size = 120);
color([0.30, 0.30, 0.32]) translate([obstacle_x0 - 2600, obstacle_y0 - 1360, 0])
    linear_extrude(4) text("conveyor are standing inside the toilet.", size = 120);

color([0.16, 0.16, 0.18]) translate([obstacle_x0 + 250, obstacle_y0 - 6, 1500])
    rotate([90, 0, 0]) linear_extrude(2) text("TOILET", size = 190);
