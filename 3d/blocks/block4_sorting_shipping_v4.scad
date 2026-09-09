// ============================================================
// CBDOO line — BLOCK 4 : SORTING + SHIPPING  (21-30)   rev. E (v4)
//
// v3 -> v4 is one change: the 110 order bins are FRONT-OPEN louvre bins
// (cbdoo_lib order_bin), not top-open tubs (storage_bin).
//
// Why: the tier pitch is 190 mm and a storage_bin is 118 mm tall, with a
// 6 mm shelf slab hanging under the next tier. That leaves 66 mm of clear
// air above a bin's rim. A doypack is 170 mm. Nothing — bucket, hand, or
// pouch — goes in from the top. v3 never showed it because the shelf above
// was drawn but never checked against anything.
// order_bin opens at the FRONT instead: 150 x 139 mm, big enough to take a
// pouch at an angle. Same 150 x 200 footprint, same LEDs, and it also has a
// real "off" state (-1), which storage_bin silently rendered as red.
//
// !! STILL OPEN AFTER v4 !! The bin change fixes the HAND. It does not fix
// the BUCKET. See the TIP CLEARANCE block above gantry_head — the tipping
// bucket as drawn still sweeps ~119 mm through the shelf above its target.
// That is a bucket problem, not a bin problem, and it is unresolved while
// the manual (no-gantry) option is still on the table.
//
// Process unchanged from v2 (Lukas call, 2026-07-22): 110 order bins,
// a READY ROW that slides a complete bin forward to the operator, a
// dedicated landing for the oversize 50/100 g bags, and the shipping
// station at the end.
//
// v2 -> v3 is the single biggest change rev F makes. v2 laid the 110
// bins FLAT: 11 x 10 on a 2.28 x 2.0 m bench under an X-Y gantry, with
// the shipping table 2 m further south. Envelope 3600 x 4750 mm = 17.1 m2
// of a 30 m2 room, in a building only 3 m wide. It was never going to go in.
//
// v3 stands the matrix UP:
//     110 bins        11 cols x 10 rows flat  ->  22 cols x 5 tiers on a wall rack
//     gantry          X-Y over a bench        ->  X-Z up a rack face
//     bin placement   bucket lowers into bin  ->  bucket TIPS into the bin
//     envelope        3600 x 4750 mm          ->  6090 x 850 mm
//     floor           17.1 m2                 ->  5.2 m2
//     50/100 g zone   900 x 620 of own floor  ->  shelf UNDER the rack, free
// The rack tops out at 1728 mm, so every bin is still reachable by hand
// without a step. It spends the room's spare headroom, which is the one
// axis with slack: 1 m still clear under the 3000 mm ceiling.
//
// Units = mm.  Row S: local y 0 is the BACK (south wall), y 850 the
// FRONT (walkway side). Flow runs -X: the pouch arrives in the gantry
// bucket at the east end and the parcel leaves the shipping bench at the
// west end, next to the door.
//
// The bin matrix (cols, tiers, pitch, bin size), worktop and gantry
// heights and the safety zone all come from params.scad
// (lineparams.py <- params.json). Change the matrix THERE — the layout
// check refuses a bin count the addendum does not claim.
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
$fn = 20;

// the bin rack: full-length shelves, uprights every `bay` columns.
// One upright per column would be 46 posts of visual noise for no strength.
module bin_rack(span, cols, pitch_x, tiers, pitch_z, z0, depth, bay = 4) {
    color(C_ALU()) for (c = [0 : bay : cols]) for (yy = [0, depth - 40])
        translate([min(c * pitch_x, span - 40), yy, 0]) post40(z0 + (tiers - 1) * pitch_z + 130);
    color(C_GREY()) for (t = [0 : tiers - 1])
        translate([0, 0, z0 + t * pitch_z - 6]) cube([span, depth, 6]);
}

// a tier-0 bin on drawer slides, popped forward by `out` mm (READY ROW, §9)
module slide_bin(led = 2, out = 0) {
    color(C_STEEL()) for (xx = [10, 120]) translate([xx, 0, -14])
        cube([16, 200 + out, 10]);
    translate([150, 200 + out, 0]) rotate([0, 0, 180]) order_bin(led);
}

// ---- TIP CLEARANCE, measured off the geometry below --------------------
// Bucket = truncated cone, h 150, r 60 -> 84, hung 110 mm behind the arm
// end and 150 mm below it. Tipping rotates it -52 deg about the arm end.
//
// Sweep, relative to the arm-end pivot (y' = y cos t - z sin t, z' = ...):
//   top rim, far side  (y -194, z 0)   -> at -52 deg:  z' = +153
//   bottom rim, far    (y -170, z -150)-> deepest y' = -227 at -41 deg
// So the bucket rises 153 mm ABOVE its own pivot while still sitting
// 119..227 mm behind it, i.e. inside the rack depth (y 20..260).
//
// Target tier 2: bin base 1230, pivot z_bucket 1380, shelf above underside
// 1230 + 190 - 6 = 1414. Bucket top when tipped = 1380 + 153 = 1533.
//   1533 - 1414 = 119 mm of INTERFERENCE with the tier-3 shelf.
//
// The front-open bin does not save this. The opening is 139 mm tall; the
// bucket is 150 mm tall and 168 mm across its mouth. It cannot tip inside
// the bin and it cannot tip over the top. Clearing it needs a different
// bucket — shallower, front-tipping, staying at y > 260 and chuting the
// pouch through the face — or no gantry at all. Left as drawn on purpose:
// a bucket redesign is wasted work while the manual option is open, and a
// bucket quietly shrunk to fit is how this got missed the first time.
// ------------------------------------------------------------------------
//
// X-Z gantry carriage: vertical column on the X rail, L-arm reaching back
// over the rack face, tipping bucket on the end.
module gantry_head(z_rail, z_bucket, reach, tipped = false) {
    color(C_DARK()) translate([-70, -30, z_bucket - 60]) cube([140, 60, z_rail - z_bucket + 90]);
    color(C_BLUE()) translate([-56, -22, z_bucket + 30]) cube([112, 44, 10]);
    translate([-30, -reach, z_bucket]) rotate([0, 0, 0]) {
        color(C_ALU()) cube([60, reach, 44]);                       // L-arm
        color(C_DARK()) translate([-10, -30, -20]) cube([80, 34, 70]);   // tipper servo
        rotate([tipped ? -52 : 0, 0, 0]) color(C_STEEL())
            translate([-24, -110, -150]) difference() {
                cylinder(h = 150, r1 = 60, r2 = 84);
                translate([0, 0, 8]) cylinder(h = 150, r1 = 50, r2 = 74);
            }
        color([0.10, 0.10, 0.10]) translate([4, -70, -34]) cube([52, 30, 24]);  // GM805-L QR
    }
}

stage = 99;

module block4(stage = 99) {
    COLS = B4_cols; TIERS = B4_rows; PX = B4_pitch_x; PZ = B4_pitch_z;
    BW = B4_bin_w; BD = B4_bin_d;
    TH = B4_worktop_h;                                   // tier 0 shelf height
    GH = B4_gantry_h;                                    // gantry X rail height
    MX = (COLS - 1) * PX + BW;                           // rack span X  = 3930
    GX0 = 1900; GX1 = 6090;                              // gantry frame, x
    OX = GX0 + (GX1 - GX0 - MX) / 2;                     // rack x0, centred = 2030
    RY = 40;                                             // rack bins y0
    GY = 560;                                            // gantry rail y0
    SL = 1500; SW = 800;                                 // shipping bench worktop

    if (stage >= 12) {
        floor_zone_xy(B4_zone_x0, B4_zone_y0, B4_zone_x1, B4_zone_y1);
        for (b = [[5600, 21], [3800, 22], [2200, 23], [1000, 25], [200, 29]])
            translate([b[0], 1000, 0]) step_badge(b[1]);
    }

    // ---------- 1. bin rack: 22 columns x 5 tiers against the south wall ----------
    if (stage >= 1) translate([OX - 20, RY - 20, 0])
        bin_rack(MX + 40, COLS, PX, TIERS, PZ, TH, BD + 40);

    // ---------- 2. gantry posts + X rail ----------
    if (stage >= 2) {
        for (xx = [GX0, GX1 - 40]) translate([xx, GY, 0]) post40(GH);
        translate([GX0, GY, GH]) extr40(GX1 - GX0);
        translate([GX0, GY, GH + 43]) hazard_strip(GX1 - GX0);
    }

    // ---------- 3. X axis drive: closed-loop NEMA23 + cable chain ----------
    if (stage >= 3) {
        translate([GX1 - 110, GY - 70, GH - 40]) nema23();
        translate([GX0 + 10, GY - 70, GH - 40]) nema23();
        color(C_BLUE()) translate([GX0, GY - 14, GH + 4]) cube([GX1 - GX0, 12, 30]);
        translate([GX0 + 200, GY + 44, GH + 40]) cable_chain(GX1 - GX0 - 600);
    }

    // ---------- 4-5. Z column, carriage, tipping bucket + QR module ----------
    if (stage >= 4) translate([OX + 9 * PX + BW/2, GY, 0])
        gantry_head(GH, stage >= 5 ? TH + 2 * PZ + 150 : GH - 220,
                    stage >= 5 ? GY - RY - BD + 40 : 60, tipped = stage >= 12);

    // ---------- 6. load the 110 bins, tiers 1..4 ----------
    if (stage >= 6) for (c = [0 : COLS - 1]) for (t = [1 : TIERS - 1]) {
        v = (c * 7 + t * 13 + c * t) % 11;
        led = v == 0 ? 2 : v < 3 ? 1 : 0;               // few green, some amber, most red
        translate([OX + c * PX + BW, RY + BD, TH + t * PZ])
            rotate([0, 0, 180]) order_bin(stage >= 8 ? led : -1);
    }

    // ---------- 7. READY ROW: tier 0 on drawer slides ----------
    if (stage >= 7) for (c = [0 : COLS - 1])
        translate([OX + c * PX, RY, TH])
            slide_bin(stage >= 8 ? 2 : -1, out = (c % 7 == 3) ? 200 : 0);
    if (stage >= 12) {
        color(C_GREEN()) translate([OX, RY + BD + 230, 0]) cube([MX, 40, 3]);
        color(C_DARK()) translate([OX + 40, RY + BD + 290, 0]) linear_extrude(2)
            text("READY ROW - tier 0 slides out to the operator", size = 64);
    }

    // ---------- 9. XL landing for 50/100 g bags, UNDER the rack ----------
    // 285 mm bags do not fit a 200 mm bin. This shelf costs no extra floor:
    // it lives in the dead space below tier 0, inside the gantry footprint.
    if (stage >= 9) translate([OX + 120, RY, 0]) {
        color(C_GREY()) for (zz = [280, 560]) translate([0, 0, zz]) cube([1180, BD + 40, 6]);
        for (c = [0, 1]) for (zz = [286, 566]) translate([120 + c * 520, 20, zz])
            color([0.78, 0.80, 0.83]) difference() {
                cube([420, 200, 250]); translate([16, 16, 16]) cube([388, 168, 250]);
            }
        color(C_BLUE()) translate([0, BD + 44, 620]) cube([1180, 6, 90]);
        color(C_WHITE()) translate([30, BD + 40, 646]) rotate([90, 0, 0]) linear_extrude(2)
            text("50 / 100 g ZONE", size = 52);
    }

    // ---------- 10. shipping bench at the west end, beside the door ----------
    if (stage >= 10) translate([20, 20, 0]) bench(SL - 40, SW - 40, 900);
    if (stage >= 11) {
        translate([200, 560, 900]) tablet_kiosk();
        translate([560, 200, 900]) parcel(300, 240, 170);
        translate([470, 60, 900]) {                       // webcam boom arm
            color(C_STEEL()) cube([26, 26, 640]);
            color(C_STEEL()) translate([0, 0, 614]) cube([320, 26, 26]);
            color([0.10, 0.10, 0.10]) translate([270, -12, 560]) cylinder(h = 54, r = 30);
        }
        translate([1020, 480, 900]) zebra_printer(200, 190, 125);
        color(C_WHITE()) translate([1100, 100, 900]) cube([330, 300, 240]);   // Brother A4
        color(C_DARK()) translate([1160, 70, 1140]) cube([210, 40, 16]);
        color([0.10, 0.10, 0.10]) translate([950, 660, 900]) {
            cylinder(h = 90, r = 22); translate([-18, -18, 90]) cube([56, 40, 40]);
        }
        color([0.12, 0.12, 0.13]) translate([620, 820, 0]) rotate([-12, 0, 0]) cube([180, 140, 34]);
        // rework bin, on the walkway face between shipping and the rack
        color([0.72, 0.10, 0.10]) translate([1550, 590, 0]) difference() {
            cube([300, 260, 240]); translate([15, 15, 15]) cube([270, 230, 240]);
        }
        color(C_WHITE()) translate([1590, 856, 100]) rotate([90, 0, 0]) linear_extrude(2)
            text("REWORK", size = 36);
    }

    if (stage >= 12) {
        translate([700, 1700, 0]) rotate([0, 0, 180]) operator();
        translate([2600, -900, 0]) placard("BLOCK 4 - SORTING + SHIPPING  (21-30)  rev.E (v4)", [
            "110 bins stood UP - 22 columns x 5 tiers",
            "v4: FRONT-OPEN louvre bins - 150 x 139 mm opening",
            "  (top-open tubs left only 66 mm under the next shelf)",
            "Gantry is X-Z up the rack face, not X-Y over a bench",
            "OPEN: bucket tip envelope breaks the tier+1 shelf by 119 mm",
            "READY ROW: tier 0 slides forward to the operator",
            "50/100 g bags: shelf UNDER the rack, no extra floor",
            "LED: off=no order  red=missing  orange=waiting  green=ready",
            "Footprint 17.1 m2 -> 5.2 m2, which is why the line fits",
            "Status per pouch: SORTED (bin id) -> SHIPPED"], w = 1300);
        translate([100, 1400, 0]) placard("SHIPPING TABLE  (STEPS 24-30)", [
            "Bin scan -> contents + delivery note printed",
            "Tablet flags missing 50/100 g from the XL shelf",
            "Carrier label only when every item scanned",
            "Boom webcam + foot pedal -> photo -> order no.",
            "Carrier count validated before pickup"], w = 1050);
    }
}

block4(stage);
