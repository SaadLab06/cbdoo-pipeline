// ============================================================
// CBDOO — BLOCK 1 PICK & PLACE EXPLAINER
// Answers "what machine picks the pouch and puts it?" There is NO
// robot arm - empty doypacks are thin + floppy, so we never grip
// them in Block 1. Three named machines do the job:
//   (A) PRINT-AND-APPLY LABELER  Zebra ZD421t + DTM PL400e
//   (B) DEFLECTOR PADDLE  1x NEMA23 on a rail - PLACES pouch in tray
//   (C) VACUUM SUCTION PICKUP  bellows cup + CV-10HS venturi - the
//       only lift, at the fill station, grabs one flat pouch.
// Units = mm.  F5 standalone.
// ============================================================

use <../engine/cbdoo_lib.scad>
$fn = 24;

H = 850;                    // belt/deck height

// vacuum suction pickup head: arm + venturi block + bellows cup down
module suction_pickup(drop = 120) {
    color(C_ALU_D()) translate([0, 0, 0]) cube([40, 40, 320]);        // post
    color(C_ALU_D()) translate([0, 18, 300]) rotate([0, 90, 0]) cylinder(h = 220, r = 8); // arm
    translate([200, 22, 300]) {
        color(C_DARK()) translate([-14, -18, -8]) cube([28, 36, 24]); // venturi block
        color([0.2,0.5,0.9]) translate([-2, 20, 2]) cube([4, 40, 4]); // air line
        // suction cup reaching down toward the pouch
        color(C_STEEL()) translate([0, 0, -drop]) cylinder(h = drop, r = 4);
        color([0.15,0.15,0.15]) translate([0, 0, -drop]) cylinder(h = 14, r1 = 6, r2 = 20); // bellows
    }
}

// simple flat sorting tray with a short stack of thin empty pouches
module tray(fill = 4, variety = [0.20, 0.60, 0.30]) {
    color(C_ALU()) { cube([150, 210, 6]); cube([150, 6, 30]);
        translate([0, 202, 0]) cube([150, 8, 70]);
        for (xx = [0, 144]) translate([xx, 0, 0]) cube([6, 210, 30]); }
    for (j = [0 : fill - 1]) translate([23, 24, 8 + j * 7])
        doypack_flat(104, 168, 9, variety);
}

// callout: colored bar + white line facing -Y (camera), 2nd small line
module tag(l1, l2, w, col) {
    color(col) cube([w, 8, 58]);
    color(C_WHITE()) translate([16, -5, 22]) rotate([90, 0, 0]) linear_extrude(2) text(l1, size = 32);
    if (l2 != "") color(C_DIM()) translate([16, -5, -34]) rotate([90, 0, 0]) linear_extrude(2) text(l2, size = 22);
}

module scene() {
    translate([-450, -900, 0]) floor_zone(3300, 1700);

    // ===== main belt running +X (printed pouches ride it). Trays in FRONT (-Y). =====
    conveyor(1900, 200, H, rough = true, guides = false, motor = true);
    for (x = [230, 470]) translate([x, 24, H + 6]) doypack_flat(104, 168, 12, [0.85,0.25,0.25]);

    // ===== (A) PRINT-AND-APPLY LABELER over the belt entry =====
    translate([120, 240, H]) zebra_printer(250, 240, 155);
    color(C_WHITE()) translate([250, 40, H + 70]) rotate([0,6,0]) cube([210, 22, 3]);   // label web onto pouch
    translate([-40, -120, H + 640]) tag("A  PRINT-AND-APPLY LABELER",
        "Zebra ZD421t 300dpi + DTM PL400e  -  prints label + QR, applies on the fly", 1550, C_BLUE());

    // ===== (B) DEFLECTOR PADDLE = the PLACING machine. Diverts toward -Y =====
    DX = 760;
    translate([DX - 240, 260, H + 300]) extr40(560);                                     // single rail
    color(C_DARK()) translate([DX - 280, 250, H + 262]) nema23();                         // one motor
    color(C_DARK()) translate([DX - 20, 250, H + 294]) cube([90, 40, 40]);                // carriage
    color(C_ALU_D()) translate([DX + 30, 40, H + 6]) rotate([0,0,-40]) cube([6, 150, 150]); // angled paddle
    color(C_ALU_D()) translate([DX - 40, -260, H - 40]) rotate([30,0,0]) cube([150, 210, 3]); // ramp toward -Y
    translate([DX - 55, -430, H]) tray(4, [0.20,0.62,0.32]);                              // tray in front
    color([0.92,0.78,0.15]) translate([DX - 30, -170, H + 40]) rotate([30,0,0]) doypack_flat(104, 150, 10, [0.92,0.78,0.15]);
    translate([DX - 300, -640, H + 470]) tag("B  DEFLECTOR PADDLE  (PLACES it)",
        "1x NEMA23 slides a paddle  -  belt moves, paddle diverts, gravity lays it flat", 1650, C_GREEN());

    // ===== (C) VACUUM SUCTION PICKUP = the only LIFT, at fill =====
    PX = 1450;
    translate([PX, -430, H]) tray(6, [0.30,0.45,0.85]);                                   // full tray, front
    translate([PX + 40, -560, H]) suction_pickup(drop = 150);                             // head above tray
    color([0.30,0.45,0.85]) translate([PX + 40, -330, H + 150]) doypack_flat(104, 150, 10, [0.30,0.45,0.85]);
    translate([PX - 260, -640, H + 640]) tag("C  VACUUM SUCTION PICKUP  (the only LIFT)",
        "bellows cup + CV-10HS venturi  -  grabs ONE flat pouch, only at the fill station", 1750, C_RED());

    // flow arrows on the floor along the belt
    color(C_DIM()) for (x = [40, 660, 1280]) translate([x, 130, 3]) linear_extrude(2) polygon([[0,-70],[150,0],[0,70]]);
}

scene();
