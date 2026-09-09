// ============================================================
// CBDOO 3D — shared component library
// Reused by block1..4 and the full-line assembly via `use <>`.
// Units = millimetres. Only modules/functions here (use<> does
// not export variables, so the palette is functions).
// ============================================================

$fn = 24;

// ---------------- palette ----------------
function C_ALU()   = [0.74, 0.76, 0.79];
function C_ALU_D() = [0.55, 0.57, 0.60];
function C_STEEL() = [0.66, 0.68, 0.71];
function C_DARK()  = [0.16, 0.17, 0.19];
function C_BELT()  = [0.10, 0.10, 0.11];
function C_BLUE()  = [0.10, 0.29, 0.52];
function C_YEL()   = [0.96, 0.77, 0.05];
function C_RED()   = [0.78, 0.12, 0.12];
function C_GREEN() = [0.13, 0.65, 0.30];
function C_AMBER() = [0.95, 0.58, 0.08];
function C_KRAFT() = [0.78, 0.63, 0.42];
function C_WHITE() = [0.94, 0.94, 0.95];
function C_GREY()  = [0.82, 0.83, 0.84];
function C_DIM()   = [0.22, 0.22, 0.26];
function C_SKIN()  = [0.85, 0.66, 0.50];

// ---------------- structure ----------------
// 40x40 V-slot extrusion along +X, section y,z in [0,40]
module extr40(len) {
    color(C_ALU()) difference() {
        cube([len, 40, 40]);
        for (zz = [-1, 35]) translate([-1, 17, zz]) cube([len+2, 6, 6]);
        for (yy = [-1, 35]) translate([-1, yy, 17]) cube([len+2, 6, 6]);
    }
}
// vertical post, occupies x,y in [0,40], z in [0,h]
module post40(h) translate([40, 0, 0]) rotate([0, -90, 0]) extr40(h);

// machine leg: post + leveling foot
module leg40(h) {
    translate([0, 0, 16]) post40(h - 16);
    color(C_DARK())  translate([20, 20, 6]) cylinder(h = 10, r = 28);
    color(C_STEEL()) translate([20, 20, 0]) cylinder(h = 6,  r = 38);
}

// ---------------- conveyor ----------------
// belt surface at z = H, belt width W, length L along +X
module conveyor(L, W, H, rough = false, guides = true, motor = true) {
    // side frame rails
    for (yy = [-45, W + 5]) translate([0, yy, H - 58]) extr40(L);
    // legs + cross braces
    for (xx = [60, L - 100]) {
        for (yy = [-45, W + 5]) translate([xx, yy, 0]) leg40(H - 58);
        translate([xx + 40, -45, max(120, H - 420)]) rotate([0, 0, 90]) extr40(W + 90);
    }
    // end rollers
    color(C_STEEL()) for (xx = [30, L - 30])
        translate([xx, -10, H - 30]) rotate([-90, 0, 0]) cylinder(h = W + 20, r = 30);
    // belt: top run + return run
    color(C_BELT()) translate([30, 0, H - 8])  cube([L - 60, W, 8]);
    color(C_BELT()) translate([30, 0, H - 58]) cube([L - 60, W, 6]);
    // rough-top ribs
    if (rough) color([0.20, 0.20, 0.22])
        for (xx = [70 : 80 : L - 110]) translate([xx, 4, H]) cube([34, W - 8, 3]);
    // stainless side guides
    if (guides) color(C_STEEL()) for (yy = [-6, W])
        translate([L * 0.10, yy, H]) cube([L * 0.80, 6, 42]);
    // drive motor + yellow chain guard at output end
    if (motor) {
        color(C_DARK()) translate([L - 250, W + 52, H - 170]) cube([150, 90, 110]);
        color(C_YEL()) translate([L - 30, W + 46, H - 30]) rotate([-90, 0, 0]) cylinder(h = 26, r = 55);
    }
}

// ---------------- product ----------------
module qr_code(s = 42) {
    n = 9; c = s / n;
    color([0.97, 0.97, 0.97]) translate([-2, -2, -0.4]) cube([s + 4, s + 4, 0.5]);
    color([0.06, 0.06, 0.06]) {
        for (i = [0 : n-1], j = [0 : n-1])
            if (((i * 3 + j * 7 + i * j) % 4) < 2)
                translate([i * c, j * c, 0]) cube([c * 0.88, c * 0.88, 0.8]);
        for (p = [[0, 0], [0, (n-3) * c], [(n-3) * c, 0]])
            translate(p) cube([3 * c * 0.95, 3 * c * 0.95, 0.9]);
    }
}

// stand-up doypack, front face toward -y, label + QR on front
module doypack(w = 110, h = 170, g = 32, variety = [0.20, 0.60, 0.30]) {
    kr = C_KRAFT();
    color(kr) hull() {
        translate([3, -g/2, 0]) cube([w - 6, g, 5]);
        translate([w * 0.07, -3.5, h - 7]) cube([w * 0.86, 7, 7]);
    }
    color(kr * 0.78) translate([w * 0.08, -g/2 + 1.5, h - 26]) rotate([4.6, 0, 0]) cube([w * 0.84, 3, 8]);
    translate([w * 0.15, -g/2 - 0.8, 14]) rotate([4.6, 0, 0]) {
        color([0.97, 0.97, 0.96]) cube([w * 0.70, 2, h * 0.52]);
        color(variety) translate([0, -0.6, h * 0.52 - 13]) cube([w * 0.70, 1.2, 13]);
        color([0.15, 0.15, 0.15]) for (k = [0 : 2])
            translate([5, -0.6, h * 0.52 - 30 - k * 11]) cube([w * 0.70 - 26 - k * 9, 1.2, 5]);
        translate([w * 0.70 - 38, -1.0, 5]) rotate([90, 0, 0]) qr_code(min(34, h * 0.20));
    }
}
// same pouch lying flat on its back, QR facing up, top toward +y
module doypack_flat(w = 110, h = 170, g = 32, variety = [0.20, 0.60, 0.30])
    translate([0, 0, g/2]) rotate([-90, 0, 0]) doypack(w, h, g, variety);

// ---------------- devices ----------------
// 0.01 g bench scale with LCD
module precision_scale() {
    color(C_GREY()) cube([170, 230, 52]);
    color(C_GREY() * 0.92) translate([0, 0, 52]) hull() {
        cube([170, 230, 2]);
        translate([8, 30, 16]) cube([154, 200, 2]);
    }
    // display + keys on the front slope
    color([0.10, 0.14, 0.10]) translate([28, 8, 56]) rotate([28, 0, 0]) cube([114, 40, 4]);
    color([0.45, 0.95, 0.45]) translate([40, 16, 74]) rotate([28, 0, 0]) cube([70, 16, 1.4]);
    color(C_DARK()) for (i = [0 : 3]) translate([34 + i * 30, 4, 52]) rotate([28, 0, 0]) cylinder(h = 5, r = 8);
    // stainless pan on riser
    color(C_STEEL()) translate([85, 145, 68]) cylinder(h = 14, r = 16);
    color([0.88, 0.89, 0.91]) translate([20, 82, 82]) cube([130, 130, 5]);
}

// industrial stack light; lit: 0=red 1=amber 2=green, -1 none
module stack_light(lit = 2, h = 150) {
    color(C_DARK()) cylinder(h = 8, r = 24);
    color(C_DARK()) cylinder(h = h, r = 9);
    cols = [C_RED(), C_AMBER(), C_GREEN()];
    for (i = [0 : 2])
        color(lit == i ? cols[i] : cols[i] * 0.30 + [0.13, 0.13, 0.13])
            translate([0, 0, h + (2 - i) * 46]) cylinder(h = 44, r = 25);
    color(C_DARK()) translate([0, 0, h + 138]) cylinder(h = 10, r = 26);
}

// tablet on a desk stand, screen showing a simple UI
module tablet_kiosk(h = 60) {
    color(C_DARK()) cylinder(h = h, r = 15);
    color(C_DARK()) cylinder(h = 6, r = 65);
    translate([-150, -6, h]) rotate([64, 0, 0]) {
        color([0.06, 0.06, 0.07]) cube([300, 205, 12]);
        translate([10, 10, 12]) {
            color([0.93, 0.95, 0.98]) cube([280, 185, 1]);
            color(C_BLUE())  translate([0, 155, 1]) cube([280, 30, 1]);
            color(C_GREEN()) translate([12, 18, 1]) cube([122, 118, 1]);
            color([0.85, 0.87, 0.90]) translate([148, 18, 1]) cube([120, 118, 1]);
        }
    }
}

// thermal label printer (Zebra-style)
module zebra_printer(w = 250, d = 240, h = 155) {
    color([0.28, 0.29, 0.31]) hull() { cube([w, d, 10]); translate([12, 12, 0]) cube([w - 24, d - 24, h]); }
    color([0.19, 0.20, 0.21]) translate([18, 18, h]) cube([w - 36, d - 36, 26]);
    color(C_WHITE()) translate([w * 0.22, -14, 44]) cube([w * 0.56, 16, 4]);   // label exit
    color(C_GREEN()) translate([26, 2, h - 24]) cube([12, 3, 12]);              // status LED
}

// horizontal band sealer (existing VEVOR), seal slot toward -y
module band_sealer(L = 560, H = 260) {
    color([0.72, 0.10, 0.10]) cube([L, 300, H]);
    color([0.55, 0.07, 0.07]) translate([0, -4, H * 0.42]) cube([L, 6, 34]);      // seal slot band
    color(C_DARK()) translate([L - 150, -6, 40]) cube([120, 8, 120]);             // control panel
    color(C_WHITE()) for (i = [0 : 1]) translate([L - 120 + i * 60, -10, 120]) rotate([90, 0, 0]) cylinder(h = 6, r = 16);
    color(C_YEL()) translate([L - 90, -8, H - 40]) rotate([90, 0, 0]) cylinder(h = 6, r = 22);
    color(C_RED()) translate([L - 90, -14, H - 40]) rotate([90, 0, 0]) cylinder(h = 8, r = 13);  // e-stop
}

module nema23() {
    color([0.12, 0.12, 0.13]) cube([60, 60, 80]);
    color(C_STEEL()) translate([30, 30, 80]) cylinder(h = 20, r = 5);
    color(C_ALU_D()) translate([30, 30, 76]) cylinder(h = 4, r = 20);
}

// pneumatic cylinder pointing +z, rod extended
module pneu_cyl(body = 90, rod = 45, r = 11) {
    color(C_STEEL()) cylinder(h = body, r = r);
    color(C_DARK()) for (zz = [0, body - 10]) translate([0, 0, zz]) cylinder(h = 10, r = r + 3);
    color([0.86, 0.87, 0.89]) translate([0, 0, body]) cylinder(h = rod, r = 4);
}

// electrical cabinet with status LEDs and a label, door toward -y
module control_cabinet(w = 380, d = 210, h = 520, label = "CONTROL") {
    color([0.80, 0.81, 0.82]) cube([w, d, h]);
    color([0.73, 0.74, 0.76]) translate([10, -5, 10]) cube([w - 20, 6, h - 20]);
    color(C_DARK()) translate([w - 44, -9, h * 0.45]) cube([12, 6, 64]);
    leds = [C_GREEN(), C_AMBER(), C_RED()];
    for (i = [0 : 2]) color(leds[i]) translate([34 + i * 42, -7, h - 46]) rotate([90, 0, 0]) cylinder(h = 5, r = 10);
    color(C_DARK()) translate([18, -7, h - 116]) rotate([90, 0, 0]) linear_extrude(2) text(label, size = 28);
    color([0.62, 0.63, 0.65]) for (k = [0 : 4]) translate([w * 0.2, -6, 60 + k * 22]) cube([w * 0.6, 2, 8]);
}

// tapered stacking bin with front LED bar; led: 0 red 1 amber 2 green
module storage_bin(led = 0) {
    c = led == 2 ? C_GREEN() : led == 1 ? C_AMBER() : C_RED();
    color([0.88, 0.89, 0.90]) difference() {
        hull() { translate([10, 10, 0]) cube([130, 180, 2]); cube([150, 200, 118]); }
        hull() { translate([18, 18, 10]) cube([114, 164, 2]); translate([7, 7, 118]) cube([136, 186, 2]); }
        translate([44, -6, 76]) cube([62, 24, 50]);   // front spout
    }
    color(c) translate([12, -1, 98]) cube([126, 4, 12]);
}

// FRONT-OPEN louvre pick bin — the B4 order bin. Use this, not storage_bin,
// anywhere the bin sits on a shelf with another shelf above it.
//
// storage_bin is open at the TOP. On B4's 190 mm tier pitch a 118 mm bin
// leaves 190 - 118 - 6 (shelf slab) = 66 mm of clear air above the rim, so
// nothing — hand or machine — can drop a 170 mm doypack in from above.
// This bin is open at the FRONT instead: back wall full height, sides raked
// down to a 45 mm front lip. The opening is w x (pitch - lip - slab) =
// 150 x 139 mm on a 190 mm pitch, which a 110 x 170 pouch enters at a slight
// angle without touching the shelf above.
//
//   state: -1 off (no order)  0 red (lines missing)  1 amber (waiting)  2 green (ready)
module order_bin(state = -1, w = 150, d = 200) {
    lip = 45; hb = 118; t = 4;
    c = state == 2 ? C_GREEN() : state == 1 ? C_AMBER() : state == 0 ? C_RED() : C_DIM();
    color([0.88, 0.89, 0.90]) {
        cube([w, d, 3]);                                        // floor
        translate([0, d - t, 0]) cube([w, t, hb]);              // back wall
        for (xx = [0, w - t]) translate([xx, 0, 0])             // raked sides
            rotate([90, 0, 90]) linear_extrude(t)
                polygon([[0, 0], [d, 0], [d, hb], [0, lip]]);
        cube([w, t, lip]);                                      // front lip
    }
    color(c) translate([10, -1.5, lip - 20]) cube([w - 20, 2.5, 14]);      // LED strip
    color(C_WHITE()) translate([28, -2.5, 8]) cube([w - 56, 1.5, 20]);     // bin-number card
}

module pour_cup() {
    color([0.93, 0.55, 0.15]) {
        difference() {
            cylinder(h = 62, r1 = 40, r2 = 30);
            translate([0, 0, 6]) cylinder(h = 62, r1 = 34, r2 = 26);
        }
        translate([30, 0, 30]) rotate([0, 62, 0]) cylinder(h = 44, r1 = 15, r2 = 7);
        translate([-88, -7, 28]) cube([54, 14, 12]);
    }
}

// stylised operator with hi-vis vest, facing -y, feet at z=0
module operator(rot = 0) rotate([0, 0, rot]) {
    color([0.15, 0.17, 0.22]) for (xx = [-62, 22]) translate([xx, -20, 0]) cube([40, 40, 760]);
    color(C_BLUE()) hull() {
        translate([-95, -45, 760]) cube([190, 90, 8]);
        translate([-78, -38, 1310]) cube([156, 76, 8]);
    }
    color(C_YEL()) for (zz = [950, 1120]) translate([-92, -47, zz]) cube([184, 94, 26]);
    color(C_BLUE()) for (s = [-1, 1]) translate([s * 112 - 16, -16, 740]) cube([32, 32, 540]);
    color(C_SKIN()) for (s = [-1, 1]) translate([s * 112, 0, 726]) sphere(r = 26);
    color(C_SKIN()) translate([-24, -24, 1318]) cube([48, 48, 60]);
    color(C_SKIN()) translate([0, 0, 1448]) sphere(r = 82);
    color(C_WHITE()) translate([0, 0, 1478]) sphere(r = 84);   // bump cap
    color(C_SKIN()) translate([-60, -62, 1394]) cube([120, 64, 76]);
}

module pallet(w = 800, d = 600) color([0.72, 0.58, 0.38]) {
    for (yy = [0, d/2 - 45, d - 90]) translate([0, yy, 0]) cube([w, 90, 80]);
    for (xx = [0 : w / 5 : w - w/5 + 1]) translate([xx, 0, 80]) cube([w/5 - 14, d, 20]);
}

module parcel(w = 300, d = 240, h = 170) {
    color([0.72, 0.56, 0.38]) cube([w, d, h]);
    color([0.82, 0.79, 0.72]) translate([w/2 - 26, -1, h - 1]) cube([52, d + 2, 3]);
    color([0.82, 0.79, 0.72]) for (yy = [-1, d - 1]) translate([w/2 - 26, yy, h * 0.4]) cube([52, 2, h * 0.6 + 2]);
}

// ---------------- information layer ----------------
// standing spec placard, panel facing -y; lines = array of strings
module placard(title, lines, w = 1050) {
    ph = 160 + len(lines) * 60;
    color(C_ALU_D()) translate([w/2 - 20, 0, 0]) cube([40, 40, 1800]);
    color(C_ALU_D()) translate([w/2 - 90, 20, 0]) cylinder(h = 8, r = 120);
    translate([0, -16, 1800 - ph]) {
        color([0.96, 0.96, 0.97]) cube([w, 16, ph]);
        color(C_BLUE()) translate([0, -3, ph - 96]) cube([w, 4, 96]);
        color(C_WHITE()) translate([26, -5, ph - 68]) rotate([90, 0, 0]) linear_extrude(2) text(title, size = 46);
        color([0.20, 0.20, 0.23]) for (i = [0 : len(lines) - 1])
            translate([26, -4, ph - 168 - i * 60]) rotate([90, 0, 0]) linear_extrude(2) text(lines[i], size = 31);
        color(C_YEL()) translate([0, -3, 0]) cube([w, 4, 14]);
    }
}

// process step number badge, lies on the floor
module step_badge(n) {
    color(C_BLUE()) cylinder(h = 4, r = 88);
    color(C_WHITE()) translate([0, 0, 4]) cylinder(h = 1, r = 74);
    color(C_BLUE()) translate([0, -34, 5]) linear_extrude(2) text(str(n), size = 92, halign = "center");
}

// dimension line along +X, flat on floor, with arrowheads + label
module dim_x(len, label) {
    color(C_DIM()) {
        translate([0, -5, 0]) cube([len, 10, 2]);
        for (e = [0, len - 5]) translate([e, -70, 0]) cube([5, 140, 2]);
        linear_extrude(2) polygon([[8, 0], [120, 46], [120, -46]]);
        translate([len, 0, 0]) mirror([1, 0, 0]) linear_extrude(2) polygon([[8, 0], [120, 46], [120, -46]]);
        translate([len/2, 42, 0]) linear_extrude(2) text(label, size = 120, halign = "center");
    }
}
module dim_y(len, label) rotate([0, 0, 90]) dim_x(len, label);

// alternating yellow/black hazard strip along +X
module hazard_strip(len, w = 40) {
    for (x = [0 : 90 : len - 1])
        color(floor(x / 90) % 2 == 0 ? C_YEL() : [0.08, 0.08, 0.08])
            translate([x, 0, 0]) cube([min(90, len - x), w, 3]);
}

// yellow safety-zone outline on the floor
module floor_zone(w, d, t = 50) color(C_YEL()) {
    for (yy = [0, d - t]) translate([0, yy, 0]) cube([w, t, 2]);
    for (xx = [0, w - t]) translate([xx, 0, 0]) cube([t, d, 2]);
}
// same zone from absolute corners — params.scad states corners, not w/d, so the
// blocks never subtract them by hand (that is how the old zones drifted stale).
module floor_zone_xy(x0, y0, x1, y1, t = 50)
    translate([x0, y0, 0]) floor_zone(x1 - x0, y1 - y0, t);

// segmented cable chain along +X
module cable_chain(len) color([0.15, 0.15, 0.16])
    for (x = [0 : 70 : len - 70]) translate([x, 0, (floor(x / 70) % 2) * 3]) cube([64, 32, 26]);

// workbench: extrusion legs, worktop at z=H, lower shelf
module bench(L, W, H, shelf = true) {
    for (xx = [0, L - 40]) for (yy = [0, W - 40]) translate([xx, yy, 0]) leg40(H - 25);
    color(C_GREY()) translate([-20, -20, H - 25]) cube([L + 40, W + 40, 25]);
    if (shelf) color(C_GREY() * 0.92) translate([20, 20, 280]) cube([L - 40, W - 40, 18]);
    // long braces
    for (yy = [0, W - 40]) translate([0, yy, 120]) extr40(L);
}
