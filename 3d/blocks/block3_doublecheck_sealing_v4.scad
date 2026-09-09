// ============================================================
// CBDOO line — BLOCK 3 : DOUBLE-CHECK + SEALING  (16-19)  rev.F (v4)
//
// Process unchanged from v3 (Lukas follow-up, 2026-07-22). The sealer is
// the team's own FR-900 continuous band sealer: a CONTINUOUS INLINE
// machine that grips the bag on its own green belt, drags it through the
// heat band -> cooling -> embossing and drops it out sealed. There is
// nothing to automate inside it, only to FEED it — hence the stainless
// guide rail and the per-batch height crank. Block 3 stays a pure
// pass-through with no operator in the loop.
//
// v3 -> v4 is the warehouse fit:
//   * everything repacked into one 3000 x 900 mm band on the south wall.
//     v3's declared envelope was 2950 x 2100 and its real geometry
//     sprawled from y -560 to y 370 with a chute overrunning to x 3425.
//   * flow reversed to -X. B3 is the first block of the RETURN row, so
//     the pouch enters at the east end (from B2's cross-transfer
//     conveyor) and leaves at the west end into B4's gantry bucket.
//   * control cabinet and NOK reject bin moved to the WALKWAY face. In
//     v3 they sat 560 mm behind the line; against a wall that is a bin
//     nobody can empty.
//   * the sealer exit is now a 710 mm gravity slide across the B3/B4
//     aisle, at 909 mm — inside the south band, so the aisle stays
//     walkable at operator height.
//
// Units = mm.  Row S: local y 0 is the BACK (south wall), y 900 the
// FRONT (walkway side). The belt-in height and the safety zone come from
// params.scad (lineparams.py <- params.json). The 912 mm in-feed is the
// same number the layout check uses to prove block 2 hands over without
// a lip.
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
$fn = 24;

// FR-900 continuous band sealer (white head, green belt, brass band,
// control panel + output tray). Belt runs +X; seal strip near the top.
module fr900(L = 780, beltH = 118) {
    color([0.15, 0.55, 0.25]) translate([0, 60, 0]) cube([L, 120, beltH]);
    color([0.11, 0.42, 0.19]) translate([0, 60, beltH]) cube([L, 120, 6]);
    color(C_STEEL()) for (xx = [6, L - 42]) translate([xx, 50, 0]) cube([36, 140, beltH]);
    color(C_WHITE()) translate([L * 0.16, -12, beltH + 44]) cube([L * 0.66, 120, 150]);
    color(C_ALU_D()) translate([L * 0.16, -12, beltH + 40]) cube([L * 0.66, 120, 6]);
    color([0.80, 0.62, 0.20]) translate([L * 0.22, 56, beltH + 22]) cube([L * 0.54, 8, 22]);
    color(C_DARK()) for (xx = [L * 0.30, L * 0.52, L * 0.70])
        translate([xx, 52, beltH + 22]) rotate([-90, 0, 0]) cylinder(h = 6, r = 15);
    color(C_DARK()) translate([L * 0.60, -18, beltH + 122]) cube([L * 0.24, 64, 72]);
    color([0.45, 0.95, 0.45]) translate([L * 0.63, -20, beltH + 168]) cube([44, 3, 16]);
    color(C_GREEN()) translate([L * 0.63, -20, beltH + 140]) cube([12, 3, 12]);
    color(C_RED())   translate([L * 0.68, -20, beltH + 140]) cube([12, 3, 12]);
    color(C_AMBER()) translate([L * 0.73, -20, beltH + 140]) cube([12, 3, 12]);
    color(C_STEEL()) translate([L - 8, 44, beltH - 4]) cube([190, 152, 4]);
    color(C_ALU_D()) for (xx = [L * 0.18, L * 0.80]) translate([xx, 108, -160]) cube([32, 32, 160]);
    color(C_DARK()) translate([L * 0.80 + 16, 90, -70]) rotate([0, 90, 0]) cylinder(h = 60, r = 12);
}

// stainless guide rail: two bent strips funneling an upright pouch into
// the belt nip. Feed side only - the FR-900 belt takes over from there.
module feed_guide(nip_w = 96) {
    color(C_STEEL()) for (s = [-1, 1]) translate([0, 100 + s * (nip_w/2 + 40), 0]) {
        rotate([0, 0, s * 26]) cube([150, 6, 120]);
        translate([-3, -s * 40, 0]) cube([120, 6, 120]);
    }
}

// gravity slide bridging the B3/B4 aisle: 909 mm at the sealer exit down
// to the gantry bucket rim. One folded sheet, no motor, no controls.
module exit_slide(span, drop = 60) {
    color(C_STEEL()) hull() {
        translate([0, 0, 0]) cube([4, 220, 3]);
        translate([-span, 0, -drop]) cube([4, 220, 3]);
    }
    color(C_STEEL()) for (s = [0, 214]) hull() {
        translate([0, s, 0]) cube([4, 6, 60]);
        translate([-span, s, -drop]) cube([4, 6, 60]);
    }
    color(C_ALU_D()) translate([-span + 40, 90, -drop - 700]) cube([40, 40, 700]);
}

stage = 99;

module block3(stage = 99) {
    HB = B3_in_h;                   // 912 belt-1 top height, handed over by block 2
    SX = 1080;                      // sealer datum: its INFEED end (flow runs -X)
    WX = 950;                       // weighing island x0

    if (stage >= 10) {
        floor_zone_xy(B3_zone_x0, B3_zone_y0, B3_zone_x1, B3_zone_y1);
        for (b = [[2600, 16], [1150, 17], [600, 18], [120, 19]])
            translate([b[0], 1020, 0]) step_badge(b[1]);
    }

    // ---------- 1. machine stands: the island and the sealer sit on frames ----------
    // v3 drew the granite slab lying on the floor with the scale floating above
    // it. Both stand on levelled frames here, because a 0.01 g scale is only as
    // good as what it is bolted to.
    if (stage >= 1) {
        translate([920, 60, 0]) bench(460, 380, 752);          // weighing island stand
        translate([220, 140, 0]) bench(740, 180, HB - 278);    // FR-900 stand
    }

    // ---------- 2. buffer belt (VEVOR 1500 x 198), flow -X ----------
    if (stage >= 2) {
        translate([1500, 120, 0]) conveyor(1500, 198, HB, guides = true);
        if (stage >= 10) for (x = [1640, 1980, 2320, 2620])
            translate([x, 145, HB]) doypack(96, 168, 46, [0.20, 0.60, 0.30]);
    }

    // ---------- 2. metering gate: releases one pouch per cycle ----------
    if (stage >= 3) {
        for (yy = [30, 370]) translate([1420, yy, 0]) post40(1160);
        translate([1420, 30, 1160]) rotate([0, 0, 90]) extr40(380);
        translate([1440, 220, 1310]) rotate([180, 0, 0]) pneu_cyl(100, 50, 12);
        color(C_DARK()) translate([1428, 120, 930]) cube([12, 198, 80]);
        color(C_AMBER()) translate([1470, 20, HB + 30]) rotate([-90, 0, 0]) cylinder(h = 50, r = 9);
    }

    // ---------- 3. static weighing island: granite slab + Radwag ----------
    if (stage >= 4) {
        color([0.14, 0.14, 0.16]) translate([WX - 20, 80, 752]) cube([440, 340, 100]); // granite
        color(C_GREY()) translate([WX + 30, 120, 852]) cube([210, 160, 56]);           // scale body
        color([0.45, 0.95, 0.45]) translate([WX + 60, 116, 872]) cube([110, 3, 26]);   // display
        color([0.96, 0.96, 0.98]) translate([WX + 20, 85, HB - 2]) cube([250, 150, 4]);
        color([0.70, 0.85, 0.95, 0.32]) {
            translate([WX + 10, 250, HB]) cube([270, 4, 170]);
            translate([WX + 10, 80, HB]) cube([4, 174, 170]);
            translate([WX + 276, 80, HB]) cube([4, 174, 170]);
        }
        if (stage >= 10) translate([WX + 95, 100, HB + 2])
            doypack(96, 168, 46, [0.85, 0.25, 0.25]);
    }

    // ---------- 4. overhead QR reader + stack light ----------
    if (stage >= 5) {
        translate([WX + 90, 290, 120]) post40(760);
        color(C_STEEL()) translate([WX + 130, 310, 1050]) cube([20, 90, 20]);
        color([0.10, 0.10, 0.10]) translate([WX + 105, 305, 1010]) rotate([32, 0, 0]) cube([70, 50, 42]);
        translate([WX + 110, 310, 880]) stack_light(2, h = 40);
    }

    // ---------- 5. 2-axis pusher over the island ----------
    if (stage >= 6) {
        for (xx = [WX - 60, WX + 320]) translate([xx, 390, 0]) post40(1350);
        translate([WX - 60, 390, 1350]) extr40(420);
        color(C_DARK()) translate([WX + 80, 380, 1260]) cube([90, 60, 90]);
        translate([WX + 125, 410, 1260]) rotate([180, 0, 0]) pneu_cyl(130, 60, 11);
        color([0.93, 0.45, 0.62]) translate([WX + 112, 90, 1000]) cube([14, 140, 62]);
    }

    // ---------- 6. NOK ejection ramp + reject bin, on the WALKWAY face ----------
    if (stage >= 7) {
        color(C_STEEL()) translate([WX + 40, 440, 890]) rotate([58, 0, 0]) cube([220, 240, 4]);
        color([0.72, 0.10, 0.10]) translate([WX + 30, 600, 0]) difference() {
            cube([300, 260, 260]);
            translate([14, 14, 14]) cube([272, 232, 260]);
        }
        color(C_WHITE()) translate([WX + 60, 866, 150]) rotate([90, 0, 0]) linear_extrude(2)
            text("NOK", size = 66);
    }

    // ---------- 7. FR-900 sealer, inline, flow -X ----------
    if (stage >= 8) {
        translate([SX, 320, HB - 118]) rotate([0, 0, 180]) fr900(780, 118);
        color(C_GREEN()) translate([200, 620, HB + 360]) cube([560, 8, 84]);
        color(C_WHITE()) translate([220, 614, HB + 384]) rotate([90, 0, 0]) linear_extrude(2)
            text("FR-900  (inline, self-feeding)", size = 40);
        if (stage >= 10) {
            translate([1000, 160, HB]) doypack(96, 168, 46, [0.20, 0.60, 0.30]);
            translate([620, 160, HB]) doypack(96, 168, 46, [0.92, 0.78, 0.15]);
            translate([240, 175, HB]) rotate([0, 0, 8]) doypack(96, 168, 46, [0.85, 0.25, 0.25]);
        }
    }

    // ---------- 8. stainless feed guide rail into the sealer nip ----------
    if (stage >= 9) translate([1230, 120, HB]) rotate([0, 0, 180]) feed_guide(96);

    // ---------- 9. exit gravity slide across the aisle into B4's bucket ----------
    // Reaches to local x -710: that is the derived B3/B4 aisle, and it is why
    // the B3 safety zone is drawn out to x -760.
    if (stage >= 10) translate([120, 110, HB - 3]) exit_slide(710, 60);

    // ---------- 10. control cabinet + wiring, on the walkway face ----------
    if (stage >= 10) {
        translate([1700, 650, 0]) rotate([0, 0, 180]) control_cabinet(360, 200, 480, "ESP32 I/O");
        translate([1750, 560, 0]) cable_chain(430);
        translate([2100, 1500, 0]) rotate([0, 0, 180]) operator();
        translate([1500, -560, 0])
        placard("BLOCK 3 - CHECK + SEAL  (STEPS 16-19)  rev.F", [
            "Static weighing 0.01 g - no dynamic checkweigher",
            "Re-weigh vs THIS bag's tare (QR lookup, per-bag)",
            "Cycle 3-4 s  =  15-20 pouches / min",
            "NOK ejected to reject bin -> back to filling",
            "SEALER: FR-900 band sealer - inline, self-feeding",
            "v4: one 3000 x 900 band, flow runs east -> west",
            "Exit is a gravity slide into the B4 gantry bucket",
            "Status per pouch: WEIGHED_OK/REJECT -> SEALED"], w = 1200);
    }
}

block3(stage);
