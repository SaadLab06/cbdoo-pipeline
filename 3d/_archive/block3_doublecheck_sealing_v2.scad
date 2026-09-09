// ============================================================
// CBDOO line — BLOCK 3 : DOUBLE-CHECK + SEALING  (16-19)  rev.D (v2)
// Post-call update (Lukas, 2026-07-22):
//   + double-check re-weigh compares gross vs THIS bag's tare,
//     looked up by QR (needs per-bag tare logged at block 2, §6c).
//     Stays 0.01 g static weighing, NOT 0.001 g.
//   ! SEALER = team-supplied, reference pending from Lukas (§7).
//     The unit shown is a PLACEHOLDER (horizontal band sealer) and
//     is flagged TBD; swap once the real reference arrives.
// Units = mm.  Also `use`d by cbdoo_full_line_v2.
// ============================================================

use <cbdoo_lib.scad>
$fn = 24;

module block3() {
    HB = 912;                       // belt-1 top height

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
    color(C_DARK()) translate([1374, 0, 930]) cube([12, 198, 80]);
    color(C_AMBER()) translate([1330, -70, HB + 30]) rotate([-90, 0, 0]) cylinder(h = 50, r = 9);

    // ---------- 2. static weighing island ----------
    WX = 1560;
    color([0.14, 0.14, 0.16]) translate([WX - 40, -150, 0]) cube([380, 470, 120]);
    translate([WX + 90, 230, 120]) post40(760);
    color(C_GREY()) translate([WX + 30, 60, 700]) cube([210, 160, 90]);
    color([0.45, 0.95, 0.45]) translate([WX + 60, 56, 750]) cube([110, 3, 26]);
    color(C_STEEL()) translate([WX + 110, 90, 840]) cube([70, 70, 70]);
    color([0.96, 0.96, 0.98]) translate([WX + 20, 25, HB - 2]) cube([250, 150, 4]);
    translate([WX + 95, 40, HB + 2]) doypack_flat(96, 150, 45, [0.85, 0.25, 0.25]);
    color([0.70, 0.85, 0.95, 0.32]) {
        translate([WX + 10, 190, HB]) cube([270, 4, 170]);
        translate([WX + 10, 20, HB]) cube([4, 174, 170]);
        translate([WX + 276, 20, HB]) cube([4, 174, 170]);
    }
    color(C_STEEL()) translate([WX + 130, 250, 1050]) cube([20, 90, 20]);
    color([0.10, 0.10, 0.10]) translate([WX + 105, 245, 1010]) rotate([32, 0, 0]) cube([70, 50, 42]);
    translate([WX + 110, 250, 880]) stack_light(2, h = 40);
    color(C_AMBER()) translate([WX - 10, -60, HB + 30]) rotate([-90, 0, 0]) cylinder(h = 50, r = 9);

    // ---------- 2-axis pusher ----------
    for (xx = [WX - 60, WX + 320]) translate([xx, 330, 0]) post40(1350);
    translate([WX - 60, 330, 1350]) extr40(420);
    color(C_DARK()) translate([WX + 80, 320, 1260]) cube([90, 60, 90]);
    translate([WX + 125, 350, 1260]) rotate([180, 0, 0]) pneu_cyl(130, 60, 11);
    color([0.93, 0.45, 0.62]) translate([WX + 112, 30, 1000]) cube([14, 140, 62]);

    // ---------- control cabinet ----------
    translate([820, -560, 0]) control_cabinet(360, 200, 480, "ESP32 I/O");
    translate([1200, -350, 0]) cable_chain(430);

    // ---------- NOK ejection ----------
    color(C_STEEL()) translate([WX + 240, 20, 890]) rotate([0, 0, 180]) rotate([-62, 0, 0]) cube([180, 240, 4]);
    color([0.72, 0.10, 0.10]) translate([WX + 10, -560, 0]) difference() {
        cube([300, 300, 260]);
        translate([14, 14, 14]) cube([272, 272, 260]);
    }
    color(C_WHITE()) translate([WX + 40, -566, 150]) rotate([90, 0, 0]) linear_extrude(2) text("NOK", size = 66);

    // ---------- 3. fast rough-top belt 2 ----------
    translate([1950, 22, -3]) conveyor(660, 150, HB, rough = true, guides = false);
    translate([2130, 160, HB - 3]) rotate([0, 0, 180]) doypack_flat(96, 150, 45, [0.20, 0.60, 0.30]);

    // ---------- 4. SEALER (PLACEHOLDER - team unit, ref pending §7) ----------
    translate([2620, -90, 770]) rotate([0, 0, 180]) band_sealer(560, 260);
    translate([2350, 160, HB - 3]) rotate([0, 0, 180]) doypack_flat(96, 150, 45, [0.92, 0.78, 0.15]);
    // TBD flag hovering over the sealer
    color(C_AMBER()) translate([2300, -60, 1180]) cube([360, 8, 90]);
    color(C_DARK()) translate([2320, -66, 1205]) rotate([90, 0, 0]) linear_extrude(2) text("SEALER: TBD", size = 42);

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
    translate([700, 850, 0]) placard("BLOCK 3 - CHECK + SEAL  (STEPS 16-19)  rev.D", [
        "Static weighing 0.01 g - no dynamic checkweigher",
        "Re-weigh vs THIS bag's tare (QR lookup, per-bag)",
        "Cycle 3-4 s  =  15-20 pouches / min",
        "NOK ejected to reject bin -> back to filling",
        "SEALER: team-supplied unit, reference PENDING",
        "Status per pouch: WEIGHED_OK/REJECT -> SEALED"]);
}

block3();
