// ============================================================
// CBDOO line — BLOCK 3 : DOUBLE-CHECK + SEALING  (16-19)  rev.E (v3)
// Post-call follow-up (Lukas, 2026-07-22): SEALER CONFIRMED.
//   The team's unit is an FR-900 continuous band sealer (the VEVOR-
//   style machine in Lukas's photo). This CLEARS the §7 "TBD" flag:
//     * FR-900 is a CONTINUOUS INLINE sealer - it has its own green
//       conveyor belt that grips the bag, drags it through the heat
//       band -> cooling -> embossing, and drops it out sealed. It
//       automates itself; you don't cycle it per bag.
//     * So there is nothing to "automate" inside it - only to FEED it.
//       Added: inline placement + a stainless GUIDE RAIL that funnels
//       the upright pouch into the belt nip. Height set once per batch
//       (all bags in a run share a weight/size), so a manual crank is
//       enough - motorise only if batches flip constantly (they don't).
//   Block 3 therefore stays a pure pass-through, no operator-in-loop.
//   v1 + v2 files are untouched.
// Units = mm.  F5 standalone; canonical B3 in cbdoo_full_line_v3.
//
// The belt-in height and the safety zone come from params.scad
// (lineparams.py <- params.json). The 912 mm in-feed is the same number
// the layout check uses to prove block 2 hands over without a lip.
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
$fn = 24;

// FR-900 continuous band sealer (white head, green belt, brass band,
// control panel + output tray). Belt runs +X; seal strip near the top.
module fr900(L = 780, beltH = 118) {
    // green conveyor belt bed (the signature FR-900 belt)
    color([0.15, 0.55, 0.25]) translate([0, 60, 0]) cube([L, 120, beltH]);
    color([0.11, 0.42, 0.19]) translate([0, 60, beltH]) cube([L, 120, 6]);
    color(C_STEEL()) for (xx = [6, L - 42]) translate([xx, 50, 0]) cube([36, 140, beltH]);
    // white sealer head body above the belt
    color(C_WHITE()) translate([L * 0.16, -12, beltH + 44]) cube([L * 0.66, 120, 150]);
    color(C_ALU_D()) translate([L * 0.16, -12, beltH + 40]) cube([L * 0.66, 120, 6]);
    // brass sealing band along the top run + pinch/emboss wheels
    color([0.80, 0.62, 0.20]) translate([L * 0.22, 56, beltH + 22]) cube([L * 0.54, 8, 22]);
    color(C_DARK()) for (xx = [L * 0.30, L * 0.52, L * 0.70])
        translate([xx, 52, beltH + 22]) rotate([-90, 0, 0]) cylinder(h = 6, r = 15);
    // control panel on the right top with 3 buttons + temp readout
    color(C_DARK()) translate([L * 0.60, -18, beltH + 122]) cube([L * 0.24, 64, 72]);
    color([0.45, 0.95, 0.45]) translate([L * 0.63, -20, beltH + 168]) cube([44, 3, 16]);
    color(C_GREEN()) translate([L * 0.63, -20, beltH + 140]) cube([12, 3, 12]);
    color(C_RED())   translate([L * 0.68, -20, beltH + 140]) cube([12, 3, 12]);
    color(C_AMBER()) translate([L * 0.73, -20, beltH + 140]) cube([12, 3, 12]);
    // silver output tray at the exit end
    color(C_STEEL()) translate([L - 8, 44, beltH - 4]) cube([190, 152, 4]);
    // adjustable stand legs (height crank set per batch)
    color(C_ALU_D()) for (xx = [L * 0.18, L * 0.80]) translate([xx, 108, -160]) cube([32, 32, 160]);
    color(C_DARK()) translate([L * 0.80 + 16, 90, -70]) rotate([0, 90, 0]) cylinder(h = 60, r = 12); // crank
}

// stainless guide rail: two bent strips funneling an upright pouch into
// the belt nip. Feed side only - the FR-900 belt takes over from there.
module feed_guide(nip_w = 96) {
    color(C_STEEL()) for (s = [-1, 1]) translate([0, 100 + s * (nip_w/2 + 40), 0]) {
        rotate([0, 0, -s * 26]) translate([0, 0, 0]) cube([150, 6, 120]);   // funnel-in strip
        translate([150 - 3, -s * 40, 0]) cube([120, 6, 120]);               // straight into nip
    }
}

module block3() {
    HB = B3_in_h;                   // belt-1 top height, handed over by block 2

    floor_zone_xy(B3_zone_x0, B3_zone_y0, B3_zone_x1, B3_zone_y1);
    for (b = [[700, 16], [1720, 17], [2300, 18], [2900, 19]])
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

    // ---------- 3. fast rough-top belt 2 -> hands off to the sealer ----------
    translate([1950, 22, -3]) conveyor(660, 150, HB, rough = true, guides = false);

    // ---------- 4. SEALER = FR-900 continuous band sealer (CONFIRMED, inline) ----------
    // inline right after belt 2; the pouch enters UPRIGHT, guide rail
    // funnels it into the green belt nip, machine seals the top on the fly
    SX = 2150;
    translate([SX, 20, HB - 118]) fr900(780, 118);
    // guide rail funneling the upright pouch into the belt nip
    translate([SX - 150, 0, HB]) feed_guide(96);
    // upright pouches: one entering the feed, one mid-seal, one sealed at exit
    translate([SX - 60, 100, HB]) doypack(96, 168, 46, [0.20, 0.60, 0.30]);
    translate([SX + 300, 100, HB]) doypack(96, 168, 46, [0.92, 0.78, 0.15]);
    translate([SX + 820, 120, HB]) rotate([0, 0, 8]) doypack(96, 168, 46, [0.85, 0.25, 0.25]);
    // confirmed label (replaces the old amber TBD flag)
    color(C_GREEN()) translate([SX + 60, -70, HB + 360]) cube([560, 8, 84]);
    color(C_WHITE()) translate([SX + 80, -76, HB + 384]) rotate([90, 0, 0]) linear_extrude(2)
        text("FR-900  (inline, self-feeding)", size = 40);

    // ---------- 5. drop into the gantry bucket ----------
    color(C_STEEL()) translate([SX + 980, 30, HB - 90]) rotate([0, -38, 0]) cube([260, 150, 4]);
    translate([SX + 1180, 95, 0]) {
        color(C_ALU_D()) cylinder(h = 380, r = 24);
        color(C_STEEL()) translate([0, 0, 380]) difference() {
            cylinder(h = 170, r1 = 95, r2 = 62);
            translate([0, 0, 10]) cylinder(h = 170, r1 = 82, r2 = 52);
        }
    }

    // ---------- spec placard ----------
    translate([700, 850, 0]) placard("BLOCK 3 - CHECK + SEAL  (STEPS 16-19)  rev.E", [
        "Static weighing 0.01 g - no dynamic checkweigher",
        "Re-weigh vs THIS bag's tare (QR lookup, per-bag)",
        "Cycle 3-4 s  =  15-20 pouches / min",
        "NOK ejected to reject bin -> back to filling",
        "SEALER: FR-900 band sealer - CONFIRMED, inline",
        "Feeds itself; guide rail + per-batch height crank only",
        "Status per pouch: WEIGHED_OK/REJECT -> SEALED"], w = 1200);
}

block3();
