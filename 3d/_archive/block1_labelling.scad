// ============================================================
// CBDOO line — BLOCK 1 : LABELLING  (steps 1-6)
// Reel reception -> back labels (weekly) -> buffer -> Zebra ZD421t
// front label + QR on the fly (PL400e applicator) -> stack cutting
// Bench footprint per spec: 2.4 x 0.8 m. Units = mm.
// F5 to preview standalone; also `use`d by cbdoo_full_line.scad.
// ============================================================

use <cbdoo_lib.scad>
$fn = 24;

module block1() {
    L = 2400; W = 800; H = 850;
    Y0 = 480;                       // bench aligned with block 2's bench

    // safety zone + step badges on the floor
    translate([-250, 180, 0]) floor_zone(2900, 1500);
    for (b = [[250, 2], [1300, 5], [2100, 6]])
        translate([b[0], 260, 0]) step_badge(b[1]);

    translate([0, Y0, 0]) {
        bench(L, W, H);

        // ---- label-reel stand (step 1: reels reception) ----
        translate([120, 220, H]) {
            color(C_STEEL()) for (xx = [0, 300]) translate([xx, 60, 0]) cube([20, 40, 300]);
            color(C_STEEL()) translate([-20, 80, 250]) rotate([0, 90, 0]) cylinder(h = 360, r = 10);
            color(C_WHITE()) translate([40, 80, 250]) rotate([0, 90, 0]) cylinder(h = 80, r = 130);
            color([0.75, 0.78, 0.72]) translate([180, 80, 250]) rotate([0, 90, 0]) cylinder(h = 80, r = 130);
        }

        // ---- Zebra ZD421t printer feeding the applicator ----
        translate([480, 420, H]) zebra_printer(250, 240, 155);
        // label web path: printer -> applicator head
        color(C_WHITE()) translate([610, 300, H + 60]) rotate([0, 0, -35]) cube([340, 24, 3]);
        color(C_WHITE()) translate([880, 110, H + 60]) rotate([0, 8, 0]) cube([420, 24, 3]);

        // ---- pouch deck: feeder magazine -> applicator -> exit ----
        color(C_BELT()) translate([720, 60, H]) cube([1180, 260, 14]);
        // high-stack feeder magazine (friction pull from the bottom)
        translate([740, 70, H + 14]) {
            color(C_ALU_D()) for (yy = [-10, 244]) translate([0, yy, 0]) cube([210, 10, 330]);
            color(C_ALU_D()) translate([0, -10, 300]) cube([16, 264, 60]);
            for (i = [0 : 8]) translate([16, 40, i * 34]) rotate([0, -4, 0]) doypack_flat(160, 170, 30);
            color(C_DARK()) translate([60, -18, -6]) rotate([-90, 0, 0]) cylinder(h = 300, r = 16); // friction roller
        }
        // applicator bridge (PL400e head) over the deck
        translate([1290, 40, H + 14]) {
            color(C_ALU_D()) for (yy = [0, 270]) translate([0, yy, 0]) cube([40, 30, 340]);
            color(C_ALU_D()) translate([0, 0, 340]) cube([40, 300, 30]);
            color(C_DARK()) translate([-30, 70, 210]) cube([100, 160, 130]);
            color(C_RED()) translate([-10, 110, 160]) cube([60, 80, 50]);      // applicator pad
            color(C_GREEN()) translate([54, 90, 300]) cube([12, 10, 12]);      // ready LED
        }
        // labelled pouches leaving the head, QR up
        for (i = [0 : 1])
            translate([1480 + i * 210, 90, H + 14]) doypack_flat(110, 170, 30, [0.20, 0.60, 0.30]);

        // ---- output: stack cutting, one stack per variety (step 6) ----
        varieties = [[0.85, 0.25, 0.25], [0.20, 0.62, 0.32], [0.92, 0.78, 0.15], [0.30, 0.42, 0.85]];
        color(C_STEEL()) translate([1940, 60, H]) cube([420, 640, 12]);
        for (v = [0 : 3]) translate([1980, 90 + v * 155, H + 12]) {
            for (j = [0 : 5]) translate([0, 0, j * 32]) doypack_flat(110, 130, 30, varieties[v]);
            color(varieties[v]) translate([-14, 40, 0]) cube([10, 60, 200]);   // variety tab
        }
    }

    // ---- spec placard behind the bench ----
    translate([650, Y0 + 1150, 0]) placard("BLOCK 1 - LABELLING  (STEPS 1-6)", [
        "Zebra ZD421t 300 dpi + DTM PL400e applicator",
        "Front label + QR applied on the fly (n8n queue)",
        "Formats 85-130 mm - tool-free format change",
        "Back labels: weekly session, off-production",
        "Output: stack cut, one stack per variety"]);
}

block1();
