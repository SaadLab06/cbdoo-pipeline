// ============================================================
// CV-100 Transport Conveyor Module  —  SAMPLE SLICE
// All dimensions come from params.scad (generated from params.json).
// Render one part:  openscad -o rail.stl -D 'PART="rail"' conveyor.scad
// Render assembly:  openscad -o cv100.png conveyor.scad
// ============================================================
include <params.scad>

PART = "ALL";     // overridden on the CLI for per-part STL export
$fn = 48;

// ---------------- 40x40 V-slot profile ----------------
module vslot_profile(w = 40) {
    difference() {
        offset(r = 2) offset(r = -2) square([w, w], center = true);
        for (a = [0, 90, 180, 270]) rotate(a) {
            translate([0, w / 2 - 3]) square([8.2, 6.4], center = true);   // slot mouth
            translate([0, w / 2 - 8]) square([12.5, 6.2], center = true);  // slot cavity
        }
        circle(d = 4.2);                                                    // centre bore
    }
}
module extrusion(len) linear_extrude(len) vslot_profile(extrusion);

// ---------------- individual parts, each at origin ----------------
module p_rail()        extrusion(length);
module p_crossmember() extrusion(cross_len);
module p_leg()         extrusion(leg_len);

module p_roller() {
    rotate([0, 90, 0]) {
        translate([0, 0, -roller_face / 2]) cylinder(h = roller_face, r = roller_r);
        for (s = [-1, 1])
            translate([0, 0, s * (roller_face / 2 + 12) - (s < 0 ? 12 : 0)])
                cylinder(h = 12, d = 9.2, $fn = 6);        // 8 mm hex spring shaft
    }
}

module p_belt() {
    span = roller_x[1] - roller_x[0];
    rotate([90, 0, 0]) linear_extrude(belt_width, center = true)
        difference() {
            hull() for (x = [0, span]) translate([x, 0]) circle(r = roller_r + belt_thk);
            hull() for (x = [0, span]) translate([x, 0]) circle(r = roller_r);
        }
}

module p_sideguide() {
    linear_extrude(length) polygon([
        [0, 0], [3, 0], [3, guide_height - 3],
        [10, guide_height], [10, guide_height + 2], [0, guide_height + 2]]);
}

module p_motorplate() {
    difference() {
        translate([-6, -70, -70]) cube([6, 140, 140]);
        rotate([0, 90, 0]) translate([0, 0, -8]) {
            cylinder(h = 12, d = 40);                                   // pilot bore
            for (x = [-1, 1], y = [-1, 1])                              // NEMA23 bolt circle
                translate([x * 23.5, y * 23.5]) cylinder(h = 12, d = 5.5);
        }
        for (z = [-1, 1])                                               // tensioning slots
            translate([-8, -55, z * 45 - 4]) cube([10, 14, 8]);
    }
}

module p_motor() {
    rotate([0, 90, 0]) {
        translate([0, 0, -76]) difference() {                            // NEMA23 body
            linear_extrude(76) offset(r = 5) offset(r = -5)
                square([motor_frame, motor_frame], center = true);
            for (i = [0 : 11]) translate([0, 0, 8 + i * 5])
                linear_extrude(2.5) difference() {
                    square([motor_frame + 1, motor_frame + 1], center = true);
                    square([motor_frame - 5, motor_frame - 5], center = true);
                }
        }
        cylinder(h = 52, d = 60);                                        // planetary gearbox
        translate([0, 0, 52]) cylinder(h = 28, d = 14);                  // output shaft
    }
}

module p_bracket() {
    difference() {
        union() {
            cube([38, 38, 6]);
            cube([6, 38, 38]);
            translate([0, 8, 0]) rotate([0, -45, 0]) cube([6, 22, 30]);  // gusset
        }
        for (y = [11, 27]) {
            translate([y, 0, -1]) rotate([-90, 0, 0]) translate([0, 0, 0])
                translate([0, 20, 0]) cylinder(h = 8, d = 5.4);
        }
        translate([19, 11, -1])  cylinder(h = 8, d = 5.4);
        translate([19, 27, -1])  cylinder(h = 8, d = 5.4);
        rotate([0, 90, 0]) translate([-19, 11, -1]) cylinder(h = 8, d = 5.4);
        rotate([0, 90, 0]) translate([-19, 27, -1]) cylinder(h = 8, d = 5.4);
    }
}

module p_foot() {
    cylinder(h = 10, d1 = 60, d2 = 54);                                  // nylon base
    translate([0, 0, 10]) cylinder(h = 5, d = 22, $fn = 6);              // spanner flat
    translate([0, 0, 15]) cylinder(h = foot_h + 25, d = foot_thread);    // stud
}

// ---------------- placement: every instance in final position ----------------
module placed(id) {
    if (id == "rail")
        for (s = [-1, 1]) translate([0, s * rail_y, rail_bot_z + extrusion / 2])
            rotate([0, 90, 0]) extrusion(length);

    else if (id == "crossmember")
        for (x = [leg_inset, length - leg_inset])
            translate([x, -cross_len / 2, rail_bot_z + extrusion / 2])
                rotate([-90, 0, 0]) extrusion(cross_len);

    else if (id == "leg")
        for (x = [leg_inset, length - leg_inset], s = [-1, 1])
            translate([x, s * rail_y, foot_h]) p_leg();

    else if (id == "roller")
        for (x = roller_x) translate([x, 0, roller_axis_z]) p_roller();

    else if (id == "belt")
        translate([roller_x[0], 0, roller_axis_z]) p_belt();

    else if (id == "sideguide")
        for (s = [-1, 1]) translate([0, s * guide_y, top_of_belt - 2])
            mirror([0, s < 0 ? 1 : 0, 0])
                rotate([0, 90, 0]) rotate([0, 0, 90]) p_sideguide();

    else if (id == "motorplate")
        translate([-4, rail_y + 20, roller_axis_z]) p_motorplate();

    else if (id == "motor")
        translate([-10, rail_y + 20, roller_axis_z]) rotate([0, 180, 0]) p_motor();

    else if (id == "bracket")
        for (x = [leg_inset, length - leg_inset], s = [-1, 1], k = [-1, 1])
            translate([x + k * (extrusion / 2), s * rail_y - 19, rail_bot_z - 6])
                mirror([k < 0 ? 1 : 0, 0, 0]) p_bracket();

    else if (id == "foot")
        for (x = [leg_inset, length - leg_inset], s = [-1, 1])
            translate([x, s * rail_y, 0]) p_foot();
}

// ---------------- output ----------------
COLOURS = [["rail", [0.74,0.76,0.79]], ["crossmember", [0.74,0.76,0.79]],
           ["leg", [0.74,0.76,0.79]],  ["roller", [0.80,0.81,0.83]],
           ["belt", [0.10,0.24,0.42]], ["sideguide", [0.80,0.81,0.83]],
           ["motorplate", [0.68,0.70,0.73]], ["motor", [0.14,0.15,0.17]],
           ["bracket", [0.09,0.09,0.10]], ["foot", [0.09,0.09,0.10]]];

if (PART == "ALL")
    for (c = COLOURS) color(c[1]) placed(c[0]);
else
    placed(PART);
