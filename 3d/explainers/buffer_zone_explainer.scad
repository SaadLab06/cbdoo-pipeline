// ============================================================
// CBDOO — BUFFER ZONE EXPLAINER  (the "speed problem" answer)
// Standalone teaching render. NOT a block file - it isolates the
// step-16 buffer belt + metering gate so the decoupling idea is
// obvious at a glance. One worker only.
//
// THE PROBLEM: the worker (filling) is fast + bursty; the static
// weigher is fixed at 15-20/min. Mismatch -> pouches clutter.
// THE ANSWER: a stretch of belt (BUFFER) where flat pouches queue
// nose-to-tail, and a GATE that lets exactly ONE through when the
// weigher is free. Worker never waits, weigher never floods.
// Units = mm. F5 standalone.
// ============================================================

use <../engine/cbdoo_lib.scad>
$fn = 24;

HB = 912;                 // belt top height
BUF_L = 2000;             // buffer belt = ~2 m (holds ~10 flat pouches)
GATE_X = BUF_L - 40;      // metering gate near buffer exit
WX = BUF_L + 260;         // weigher island

// a bright floating callout: number disc + one-line text on a post
module callout(n, txt, w = 900) {
    color(C_BLUE())  cylinder(h = 6, r = 78);
    color(C_WHITE()) translate([0, -30, 6]) linear_extrude(2) text(str(n), size = 84, halign = "center");
}

module buffer_zone() {
    // floor + safety outline
    translate([-700, -900, 0]) floor_zone(BUF_L + 1900, 1900);

    // ---- big numbered floor badges under each stage ----
    translate([-250, -650, 0]) step_badge(1);   // worker fills
    translate([BUF_L * 0.5, -650, 0]) step_badge(2);   // buffer queues
    translate([GATE_X, -650, 0]) step_badge(3);   // gate meters
    translate([WX + 120, -650, 0]) step_badge(4);   // weigher sets pace

    // ============================================================
    // 1) THE WORKER  (bursty, variable speed) - only ONE operator
    // ============================================================
    translate([-260, -360, 0]) operator(180);
    // a couple of just-placed pouches, still spread out near the worker
    translate([-40, 20, HB]) doypack_flat(96, 150, 45, [0.20, 0.60, 0.30]);
    translate([180, 20, HB]) doypack_flat(96, 150, 45, [0.85, 0.55, 0.20]);
    // small "fills in bursts of 4-5" tag over the worker
    color(C_AMBER()) translate([-360, -360, 1650]) cube([520, 8, 70]);
    color(C_DARK())  translate([-345, -366, 1668]) rotate([90, 0, 0]) linear_extrude(2)
        text("FAST + BURSTY (4-5 at a time)", size = 34);

    // ============================================================
    // 2) THE BUFFER BELT  = just a ~2 m stretch of slip-top belt.
    //    Pouches queue nose-to-tail. Belt slips underneath when the
    //    gate is shut, so nothing is crushed and nothing tips (flat!).
    // ============================================================
    conveyor(BUF_L, 198, HB, guides = true);

    // queue: spaced near the worker, then PACKED tight against the gate
    cols = [[0.20,0.60,0.30], [0.85,0.25,0.25], [0.92,0.78,0.15],
            [0.30,0.45,0.85], [0.55,0.30,0.70], [0.20,0.60,0.30],
            [0.85,0.25,0.25], [0.92,0.78,0.15], [0.30,0.45,0.85]];
    // packed block right behind the gate (this IS the accumulation)
    for (i = [0 : 8])
        translate([GATE_X - 120 - i * 110, 24, HB])
            doypack_flat(96, 150, 45, cols[i]);

    // buffer label bar
    color(C_GREEN()) translate([320, 250, HB + 470]) cube([1200, 8, 78]);
    color(C_WHITE()) translate([345, 244, HB + 496]) rotate([90, 0, 0]) linear_extrude(2)
        text("BUFFER  ~2 m  -  pouches queue here", size = 40);
    color([0.20,0.20,0.23]) translate([345, 244, HB + 430]) rotate([90, 0, 0]) linear_extrude(2)
        text("belt slips under them - no crush, flat = no tip", size = 30);
    // dwell-time callout over the packed queue
    color(C_AMBER()) translate([GATE_X - 1000, 250, HB + 300]) cube([900, 8, 66]);
    color(C_DARK()) translate([GATE_X - 980, 244, HB + 322]) rotate([90, 0, 0]) linear_extrude(2)
        text("pouch waits: ~3-4 s typical,  <=35 s worst", size = 32);

    // ============================================================
    // 3) THE METERING GATE  = one stop finger on a small cylinder.
    //    Drops to release exactly ONE pouch when the weigher signals
    //    "ready" (photocell -> ESP32). That's the whole mechanism.
    // ============================================================
    for (yy = [-90, 250]) translate([GATE_X, yy, 0]) post40(1180);
    translate([GATE_X + 40, -90, 1180]) rotate([0, 0, 90]) extr40(380);
    translate([GATE_X + 20, 100, 1330]) rotate([180, 0, 0]) pneu_cyl(110, 55, 12);
    // the stop finger itself (down = blocking the queue)
    color(C_RED()) translate([GATE_X + 4, 0, 930]) cube([12, 198, 90]);
    // photocell eye just past the gate
    color(C_DARK())  translate([GATE_X + 70, -70, HB + 40]) rotate([-90,0,0]) cylinder(h = 50, r = 10);
    color([1,0.2,0.2,0.5]) translate([GATE_X + 78, -20, HB + 55]) cube([2, 240, 3]);
    // gate label (kept low so it clears the weigher label)
    color(C_RED()) translate([GATE_X - 260, -560, HB + 300]) cube([620, 8, 70]);
    color(C_WHITE()) translate([GATE_X - 240, -566, HB + 324]) rotate([90, 0, 0]) linear_extrude(2)
        text("GATE: releases 1 per cycle", size = 34);

    // ============================================================
    // 4) THE WEIGHER  = the one static scale. Sets the true pace:
    //    3-4 s each = 15-20/min. Everything upstream bows to this.
    // ============================================================
    color([0.14,0.14,0.16]) translate([WX - 40, -150, 0]) cube([380, 470, 120]);
    color([0.96,0.96,0.98]) translate([WX + 20, 25, HB - 2]) cube([250, 150, 4]);   // dead plate
    translate([WX + 95, 40, HB + 2]) doypack_flat(96, 150, 45, [0.85, 0.25, 0.25]); // pouch being weighed
    // plexi wind shield
    color([0.70,0.85,0.95,0.32]) {
        translate([WX + 10, 190, HB]) cube([270, 4, 170]);
        translate([WX + 10, 20, HB]) cube([4, 174, 170]);
        translate([WX + 276, 20, HB]) cube([4, 174, 170]);
    }
    translate([WX + 110, 250, 880]) stack_light(2, h = 40);
    // weigher label (raised + shifted right, clears the gate label)
    color(C_DARK()) translate([WX - 40, -560, HB + 640]) cube([760, 8, 74]);
    color(C_WHITE()) translate([WX - 20, -566, HB + 666]) rotate([90, 0, 0]) linear_extrude(2)
        text("WEIGHER: 15-20 / min  (the pace-setter)", size = 34);

    // flow arrows on the floor along the belt
    color(C_DIM()) for (x = [40, 640, 1240, 1840])
        translate([x, 120, 3]) linear_extrude(2) polygon([[0,-70],[150,0],[0,70]]);

    // ---- the takeaway placard ----
    translate([120, 780, 0]) placard("WHY THIS FIXES THE SPEED PROBLEM", [
        "Worker fills as fast as they want - buffer swallows the burst",
        "Gate feeds the weigher 1-at-a-time on ITS 3-4 s clock",
        "Your volume ~0.6/min vs 20/min capacity = 3% loaded",
        "So the buffer only ever holds a short burst - 2 m is plenty",
        "Flat pouches cannot tip + pack nose-to-tail = no clutter",
        "Photocell 'buffer full' lamp = graceful cap (never hit here)",
        "ONE worker, ONE weigher - no second line needed"], w = 1500);
}

buffer_zone();
