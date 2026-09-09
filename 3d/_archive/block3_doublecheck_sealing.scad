// ============================================================
// CBDOO line — BLOCK 3 : DOUBLE-CHECK + SEALING  (steps 16-19)
// The "train": buffer belt + metering gate -> static weighing
// island (granite decoupling, dead plate, plexi shield, QR read,
// verdict light, 2-axis pusher with silicone lip) -> fast
// rough-top belt -> horizontal band sealer -> drop bucket.
// One straight axis, no axis change. Units = mm.
// ============================================================

use <cbdoo_lib.scad>
$fn = 24;

module block3() {
    HB = 912;                       // belt-1 top height

    // safety zone + badges
    translate([-150, -1050, 0]) floor_zone(3350, 2100);
    for (b = [[700, 16], [1720, 17], [2300, 18], [2870, 19]])
        translate([b[0], -850, 0]) step_badge(b[1]);

    // ---------- 1. buffer belt (VEVOR 1500 x 198) with queued pouches ----------
    conveyor(1500, 198, HB, guides = true);
    for (x = [140, 480, 820, 1120])
        translate([x, 25, HB]) doypack_flat(96, 150, 45, [0.20, 0.60, 0.30]);

    // ---------- metering gate: releases one pouch per cycle ----------
    for (yy = [-90, 250]) translate([1370, yy, 0]) post40(1160);
    translate([1410, -90, 1160]) rotate([0, 0, 90]) extr40(380);
    translate([1390, 100, 1310]) rotate([180, 0, 0]) pneu_cyl(100, 50, 12);
    color(C_DARK()) translate([1374, 0, 930]) cube([12, 198, 80]);           // gate flap
    // photocell watching the gate
    color(C_AMBER()) translate([1330, -70, HB + 30]) rotate([-90, 0, 0]) cylinder(h = 50, r = 9);

    // ---------- 2. static weighing island ----------
    WX = 1560;
    color([0.14, 0.14, 0.16]) translate([WX - 40, -150, 0]) cube([380, 470, 120]);   // granite slab
    translate([WX + 90, 230, 120]) post40(760);                                       // scale column
    color(C_GREY()) translate([WX + 30, 60, 700]) cube([210, 160, 90]);               // Radwag body
    color([0.45, 0.95, 0.45]) translate([WX + 60, 56, 750]) cube([110, 3, 26]);       // green display
    color(C_STEEL()) translate([WX + 110, 90, 840]) cube([70, 70, 70]);               // load cell riser
    color([0.96, 0.96, 0.98]) translate([WX + 20, 25, HB - 2]) cube([250, 150, 4]);   // PEHD dead plate
    translate([WX + 95, 40, HB + 2]) doypack_flat(96, 150, 45, [0.85, 0.25, 0.25]);   // pouch under test
    // plexi wind shield, 3 sides
    color([0.70, 0.85, 0.95, 0.32]) {
        translate([WX + 10, 190, HB]) cube([270, 4, 170]);
        translate([WX + 10, 20, HB]) cube([4, 174, 170]);
        translate([WX + 276, 20, HB]) cube([4, 174, 170]);
    }
    // QR reader on a bracket, ~15 deg off perpendicular (glare)
    color(C_STEEL()) translate([WX + 130, 250, 1050]) cube([20, 90, 20]);
    color([0.10, 0.10, 0.10]) translate([WX + 105, 245, 1010]) rotate([32, 0, 0]) cube([70, 50, 42]);
    // verdict stack light on the column
    translate([WX + 110, 250, 880]) stack_light(2, h = 40);
    // photocell at island entry
    color(C_AMBER()) translate([WX - 10, -60, HB + 30]) rotate([-90, 0, 0]) cylinder(h = 50, r = 9);

    // ---------- 2-axis pusher: Z lowers the lip, X sweeps to belt 2 ----------
    for (xx = [WX - 60, WX + 320]) translate([xx, 330, 0]) post40(1350);
    translate([WX - 60, 330, 1350]) extr40(420);                                      // X rail
    color(C_DARK()) translate([WX + 80, 320, 1260]) cube([90, 60, 90]);               // carriage
    translate([WX + 125, 350, 1260]) rotate([180, 0, 0]) pneu_cyl(130, 60, 11);       // Z cylinder
    color([0.93, 0.45, 0.62]) translate([WX + 112, 30, 1000]) cube([14, 140, 62]);    // silicone lip 140 mm

    // ---------- control cabinet (ESP32: gate + cylinders + LEDs + cells) ----------
    translate([820, -560, 0]) control_cabinet(360, 200, 480, "ESP32 I/O");
    translate([1200, -350, 0]) cable_chain(430);

    // ---------- NOK ejection: chute + reject bin (back to filling) ----------
    color(C_STEEL()) translate([WX + 240, 20, 890]) rotate([0, 0, 180]) rotate([-62, 0, 0]) cube([180, 240, 4]);
    color([0.72, 0.10, 0.10]) translate([WX + 10, -560, 0]) difference() {
        cube([300, 300, 260]);
        translate([14, 14, 14]) cube([272, 272, 260]);
    }
    color(C_WHITE()) translate([WX + 40, -566, 150]) rotate([90, 0, 0]) linear_extrude(2) text("NOK", size = 66);

    // ---------- 3. fast rough-top belt 2 (set 3 mm lower) ----------
    translate([1950, 22, -3]) conveyor(660, 150, HB, rough = true, guides = false);
    translate([2130, 160, HB - 3]) rotate([0, 0, 180]) doypack_flat(96, 150, 45, [0.20, 0.60, 0.30]);

    // ---------- 4. band sealer, horizontal, mouth passes through the slot ----------
    translate([2620, -90, 770]) rotate([0, 0, 180]) band_sealer(560, 260);
    translate([2350, 160, HB - 3]) rotate([0, 0, 180]) doypack_flat(96, 150, 45, [0.92, 0.78, 0.15]);

    // ---------- 5. drop into the gantry bucket ----------
    color(C_STEEL()) translate([2640, 30, 820]) rotate([0, -38, 0]) cube([260, 150, 4]);
    translate([2840, 95, 0]) {
        color(C_ALU_D()) cylinder(h = 380, r = 24);
        color(C_STEEL()) translate([0, 0, 380]) difference() {
            cylinder(h = 170, r1 = 95, r2 = 62);
            translate([0, 0, 10]) cylinder(h = 170, r1 = 82, r2 = 52);
        }
    }

    // ---------- spec placard ----------
    translate([700, 850, 0]) placard("BLOCK 3 - CHECK + SEAL  (STEPS 16-19)", [
        "Static weighing 0.01 g - no dynamic checkweigher",
        "Cycle 3-4 s  =  15-20 pouches / min",
        "QR read -> target weight -> OK / NOK verdict",
        "NOK ejected to reject bin -> back to filling",
        "Pusher: Z + X cylinders, 140 mm silicone lip",
        "Sealed flat in motion - zip already closed"]);
}

block3();
