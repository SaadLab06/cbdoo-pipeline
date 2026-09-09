// ============================================================
// CBDOO line — BLOCK 2 : FILLING  (steps 7-15)
// Tablet guidance -> 4 connected 0.01 g scales + LED indicators
// -> pouring cups -> zip closed -> laid flat on placement belt
// (QR up, mouth toward sealer, one pouch per 40 cm marker).
// Bench 2.0 x 0.8 m + placement conveyor. Units = mm.
// ============================================================

use <cbdoo_lib.scad>
$fn = 24;

module block2() {
    L = 2000; W = 800; H = 900;
    Y0 = 480;                       // bench sits behind the placement belt

    // safety zone + badges
    translate([-300, -700, 0]) floor_zone(3300, 3000);
    for (b = [[300, 7], [900, 10], [1500, 14]])
        translate([b[0], -480, 0]) step_badge(b[1]);

    // ---- placement conveyor toward block 3 (belt top z = 912) ----
    conveyor(2000, 240, 912, guides = true);
    // 40 cm pitch markers on the front guide
    color(C_YEL()) for (i = [0 : 4]) translate([160 + i * 400, -10, 954]) cube([14, 12, 10]);
    // pouches laid flat, QR up, mouth (top) toward the sealer side
    for (i = [0 : 3])
        translate([200 + i * 400, 200, 912]) rotate([0, 0, 180]) doypack_flat(96, 150, 40, [0.20, 0.60, 0.30]);

    // ---- filling bench ----
    translate([0, Y0, 0]) {
        bench(L, W, H);

        // tablet with the 4-screen guidance app (step 7)
        translate([260, 620, H]) tablet_kiosk();

        // 4 scales + stack lights (green / amber / red / green states)
        states = [2, 1, 0, 2];
        for (i = [0 : 3]) translate([390 + i * 400, 60, H]) {
            precision_scale();
            translate([85, 320, 0]) stack_light(states[i], h = 90);
        }
        // pouring cups between the scales (2 sizes)
        for (i = [0 : 2]) translate([680 + i * 400, 160, H]) pour_cup();
        // pouch being filled on scale 1's pan
        translate([420, 150, H + 87]) doypack(96, 150, 40, [0.20, 0.60, 0.30]);
        // mini-pouch of small buds for topping up (sewn to the bulk bag)
        translate([1780, 560, H]) doypack(80, 110, 26, [0.95, 0.58, 0.08]);
    }

    // ---- bulk product: FIBC bag on a pallet beside the bench ----
    translate([2250, Y0 + 100, 0]) {
        pallet(700, 620);
        color([0.82, 0.78, 0.66]) hull() {
            translate([60, 60, 100]) cube([580, 500, 4]);
            translate([100, 100, 700]) cube([500, 420, 4]);
        }
        color(C_DARK()) translate([120, 120, 700]) cube([460, 380, 8]);
    }

    // ---- operator at the bench ----
    translate([1000, Y0 + 1250, 0]) operator();

    // ---- spec placard ----
    translate([450, Y0 + 1600, 0]) placard("BLOCK 2 - FILLING  (STEPS 7-15)", [
        "4x 0.01 g scales - continuous serial stream",
        "LED per scale: green=OK  orange=top-up  red=short",
        "Pouring cup 2 sizes - wrong set auto-detected",
        "Pouch validated when scale returns to zero",
        "Placed flat, QR up, one pouch per 40 cm mark"]);
}

block2();
