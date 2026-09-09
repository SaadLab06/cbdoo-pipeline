// ============================================================
// CBDOO — BLOCK 4 OPTION STUDY : MANUAL SORT ("light system")
//
// NOT the canonical block 4. blocks/block4_sorting_shipping_v4.scad
// stays canonical until Saad picks an option. This file exists to be
// looked at and screenshotted while that decision is open.
//
// The idea: delete the gantry. Keep everything else.
//
//   DELETED   X-Z gantry rail (4190 mm), Z column, carriage,
//             tipping bucket + servo, bucket QR module, cable chain,
//             the 520 mm gantry clearance in front of the rack,
//             the tier-0 drawer slides (they only existed to keep the
//             operator OUT of the gantry envelope — no gantry, no need)
//   ADDED     IN station where B3's slide lands, a handheld QR scanner,
//             a wall screen, and a trolley the operator wheels along
//             the rack with a tote of pending pouches
//   PROMOTED  the per-bin LEDs. In v3 they were a nicety. Here they are
//             the whole machine: they are what stops a human hunting
//             through 110 identical boxes.
//
//   saves     EUR 1650 gantry + 90 tipping bucket + 15 bucket QR = 1755
//   costs     ~4 s per pouch of operator time. 300 pouches/day = 20 min.
//             With scan-to-confirm on the bin barcode, ~30 min.
//
// Rack geometry is UNCHANGED from v3 — 22 columns x 5 tiers, tier 0 at
// 850 mm, top bin at 1728 mm. It was already a perfectly good manual
// rack; the gantry was the only thing that made it feel like a machine.
//
// Envelope 6340 x 800 = 5.07 m2, slightly under v3's 5.2 m2, because the
// gantry clearance in front of the rack goes away and the shipping bench
// is now the deepest thing in the block.
//
// Units = mm. Row S: local y 0 is the BACK (south wall), y 800 the FRONT
// (walkway). Flow runs -X: pouches arrive at the IN station in the east,
// the parcel leaves the shipping bench in the west, beside the door.
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
$fn = 24;

// ---------- geometry ----------
COLS = B4_cols;  TIERS = B4_rows;                  // 22 x 5 = 110
PX   = B4_pitch_x; PZ = B4_pitch_z;                // 180 / 190
BW   = B4_bin_w;   BD = B4_bin_d;                  // 150 / 200
TH   = B4_worktop_h;                               // tier 0 shelf = 850

RX0  = 1950;                                       // rack x0
MX   = (COLS - 1) * PX + BW;                       // rack span   = 3930
RX1  = RX0 + MX;                                   // rack x1     = 5880
RY   = 20;                                         // bins y0
RD   = BD + 40;                                    // rack depth  = 240
RACK_TOP = TH + (TIERS - 1) * PZ + 118;            // top of top bin = 1728

SHIP_L = 1500; SHIP_W = 800; SHIP_H = 850;
IN_X0  = 5940; IN_L = 400; IN_W = 600;             // IN station
ENV_X1 = IN_X0 + IN_L;                             // 6340
ENV_Y1 = SHIP_W;                                   // 800

// the bin the operator is serving right now. NOT a multiple of `bay` (4) —
// those columns carry a rack upright and the highlight would sit on a post.
TGT_C = 10; TGT_T = 2;
TGT_X = RX0 + TGT_C * PX;                          // 3390
TGT_Z = TH + TGT_T * PZ;                           // 1230

// ---------- local modules ----------

// order_bin (the FRONT-OPEN louvre pick bin) now lives in cbdoo_lib and is
// shared with blocks/block4_sorting_shipping_v4.scad — the rack is the same
// rack in both options, so the bin is the same bin. This file is where the
// design started; the gantry block adopted it in v4 once the 66 mm top
// clearance was actually measured.

// deterministic board state so the render is reproducible: mostly empty,
// a scatter of part-filled orders, a few ready to ship.
function bin_state(c, t) =
    let (h = (c * 13 + t * 29) % 100)
    h < 58 ? -1 : h < 80 ? 0 : h < 93 ? 1 : 2;

// full-length shelves on uprights every `bay` columns (same frame as v3 —
// one post per column would be 46 posts of noise for no strength)
module bin_rack(span, cols, pitch_x, tiers, pitch_z, z0, depth, bay = 4) {
    color(C_ALU()) for (c = [0 : bay : cols]) for (yy = [0, depth - 40])
        translate([min(c * pitch_x, span - 40), yy, 0]) post40(z0 + (tiers - 1) * pitch_z + 130);
    color(C_GREY()) for (t = [0 : tiers - 1])
        translate([0, 0, z0 + t * pitch_z - 6]) cube([span, depth, 6]);
}

// pistol-grip 2D barcode scanner, muzzle pointing +y
module handheld_scanner() {
    color([0.13, 0.14, 0.16]) {
        translate([-26, -30, 0]) cube([52, 118, 44]);        // body
        translate([-22, -34, -86]) rotate([16, 0, 0]) cube([44, 40, 96]);   // grip
    }
    color(C_RED()) translate([-9, 86, 12]) cube([18, 4, 18]);              // aimer window
    color(C_BLUE()) translate([-14, -26, 44]) cube([28, 40, 3]);           // trigger LED
}

// wall screen above the rack — the operator's "where does this go" display
module wall_screen(w = 620, h = 380, bin_label = "BIN 34") {
    color(C_DARK()) { translate([-14, 0, -14]) cube([w + 28, 46, h + 28]); }
    translate([0, -1, 0]) {
        color([0.05, 0.07, 0.10]) cube([w, 2, h]);
        color(C_BLUE())  translate([0, -2, h - 62]) cube([w, 2, 62]);
        color(C_WHITE()) translate([26, -4, h - 50]) rotate([90, 0, 0])
            linear_extrude(2) text("SORT", size = 40);
        color(C_AMBER()) translate([w / 2, -4, h * 0.34]) rotate([90, 0, 0])
            linear_extrude(2) text(bin_label, size = 118, halign = "center");
        color(C_GREY()) translate([w / 2, -4, h * 0.14]) rotate([90, 0, 0])
            linear_extrude(2) text("line 2 of 3", size = 34, halign = "center");
    }
}

// tote of pouches waiting to be sorted
module tote(n = 6) {
    color([0.20, 0.32, 0.46]) difference() {
        cube([400, 300, 150]);
        translate([14, 14, 12]) cube([372, 272, 150]);
    }
    for (i = [0 : n - 1])
        translate([46 + (i % 3) * 116, 60 + floor(i / 3) * 120, 14])
            rotate([0, 0, (i * 37) % 20 - 10])
                doypack_flat(variety = [0.20 + (i % 3) * 0.12, 0.55, 0.28]);
}

// the trolley the operator wheels along the rack face
module trolley() {
    color(C_ALU()) {
        for (xx = [0, 460]) for (yy = [0, 300]) translate([xx, yy, 60]) post40(760);
        translate([0, 0, 820]) cube([500, 340, 20]);
        translate([0, 0, 400]) cube([500, 340, 16]);
    }
    color(C_DARK()) for (xx = [40, 460]) for (yy = [40, 300])
        translate([xx, yy, 58]) rotate([90, 0, 0]) cylinder(h = 26, r = 58, center = true);
    translate([50, 20, 840]) tote(6);
}

// oversize 50/100 g bags — 285 mm, they never fitted a 200 mm bin.
// Under the rack, free floor. In the manual option this stops being an
// awkward exception: a human can put a big bag anywhere.
module xl_bag() {
    color([0.24, 0.52, 0.32]) hull() {
        translate([16, 20, 0]) cube([188, 60, 4]);
        translate([0, 0, 40]) cube([220, 100, 245]);
    }
    color(C_WHITE()) translate([28, -2, 96]) cube([164, 3, 96]);
}

// ---------- assembly ----------
module block4_manual() {

    // ---- 1. the 110-bin rack, 22 columns x 5 tiers ----
    translate([RX0 - 20, 0, 0]) bin_rack(MX + 40, COLS, PX, TIERS, PZ, TH, RD);

    for (t = [0 : TIERS - 1]) for (c = [0 : COLS - 1]) {
        st = (c == TGT_C && t == TGT_T) ? 1 : bin_state(c, t);
        translate([RX0 + c * PX + BW, RY + BD, TH + t * PZ]) rotate([0, 0, 180]) order_bin(st);
    }

    // the served bin gets an amber frame on its FRONT face (y = RY + BD),
    // plus a drop arrow. This is the whole user interface of the manual
    // option: the operator looks for the glow, not for a number.
    HF_Y = RY + BD;
    color(C_AMBER()) {
        for (zz = [TGT_Z - 16, TGT_Z + 120]) translate([TGT_X - 16, HF_Y, zz]) cube([BW + 32, 14, 16]);
        for (xx = [TGT_X - 16, TGT_X + BW]) translate([xx, HF_Y, TGT_Z - 16]) cube([16, 14, 152]);
        // column pointer, clear of the rack so it never buries itself in a bin
        translate([TGT_X + BW / 2, HF_Y + 14, RACK_TOP + 50]) rotate([90, 0, 0]) linear_extrude(14)
            polygon([[0, 0], [-58, 86], [-22, 86], [-22, 186], [22, 186], [22, 86], [58, 86]]);
    }

    // pouches already landed in the bins that are part-filled or ready —
    // an empty rack reads as a shelf, a loaded one reads as work in progress
    for (t = [0 : TIERS - 1]) for (c = [0 : COLS - 1]) {
        st = bin_state(c, t);
        if (st >= 1) translate([RX0 + c * PX + 20, RY + 46, TH + t * PZ + 4])
            rotate([0, 0, 90 + (c * 11) % 14 - 7]) doypack_flat(variety = [0.22, 0.52 + (c % 3) * 0.06, 0.28]);
    }

    // ---- 2. wall screen, over the bin being served. Rotated 180 about z so
    // it faces the WALKWAY: the module is authored facing -y like the library
    // placard, and a z-rotation flips the face without mirroring the text. ----
    translate([TGT_X + 940, 56, 2070]) rotate([0, 0, 180]) wall_screen();

    // ---- 3. XL shelf UNDER the rack: 285 mm bags, hand-filled ----
    translate([2100, 0, 0]) {
        color(C_ALU()) for (xx = [0, 1140]) for (yy = [0, 240]) translate([xx, yy, 0]) post40(800);
        color(C_GREY()) for (zz = [220, 510]) translate([0, 0, zz]) cube([1180, 280, 14]);
        for (zz = [234, 524]) for (i = [0 : 3])
            translate([60 + i * 270, 20, zz]) xl_bag();
    }

    // ---- 4. the sorter: scanner in the right hand, pouch in the left.
    // Library operator's arms are fixed at their sides, so the props go at
    // the hands (x +/-112, z 726 from the figure's origin) rather than
    // pretending to a reach pose the model cannot hold.
    // They stand BESIDE the lit bin, not in front of it — that is how you
    // actually work a pick face, and it keeps the glow visible.
    OPX = TGT_X - 430; OPY = 700;
    translate([OPX, OPY, 0]) operator(0);
    translate([OPX + 118, OPY - 44, 766]) rotate([-24, 0, 0]) rotate([0, 0, 180]) handheld_scanner();
    translate([OPX - 250, OPY - 50, 780]) rotate([74, 0, 14]) doypack();

    // ---- 5. trolley of pending pouches, parked at the operator's elbow ----
    translate([TGT_X + 900, 420, 0]) trolley();

    // ---- 6. IN station: where B3's gravity slide lands the pouches ----
    translate([IN_X0, 0, 0]) {
        bench(IN_L, IN_W, SHIP_H);
        color(C_STEEL()) translate([-40, 120, 880]) rotate([0, -22, 0]) cube([340, 360, 12]);  // slide
        translate([0, 140, 850]) tote(5);
        color(C_DARK()) translate([300, 60, 850]) cube([70, 120, 30]);        // scanner cradle
        translate([335, 120, 880]) rotate([0, 0, 180]) handheld_scanner();
    }
    translate([IN_X0 + 200, 300, 1900]) step_badge(21);

    // ---- 7. rework bin, on the walkway face ----
    translate([1550, 560, 0]) {
        color(C_ALU()) for (xx = [0, 260]) for (yy = [0, 220]) translate([xx, yy, 0]) post40(560);
        translate([150, 260, 580]) rotate([0, 0, 180]) order_bin(0);
        color(C_RED()) translate([290, 226, 1140]) rotate([0, 0, 180]) rotate([90, 0, 0])
            linear_extrude(2) text("REWORK", size = 44);
    }

    // ---- 8. shipping bench: scan, print, photograph, pack ----
    bench(SHIP_L, SHIP_W, SHIP_H);
    translate([1180, 400, SHIP_H]) rotate([0, 0, 150]) tablet_kiosk();
    translate([840, 120, SHIP_H]) zebra_printer();
    color([0.90, 0.91, 0.93]) translate([420, 90, SHIP_H]) cube([330, 300, 190]);   // A4 note printer
    color(C_DARK()) translate([300, 300, SHIP_H]) {                                 // webcam boom
        cylinder(h = 900, r = 22);
        translate([0, 0, 880]) rotate([0, 0, -34]) { cube([420, 34, 26]); translate([400, -14, -46]) cube([56, 62, 50]); }
    }
    translate([60, 430, SHIP_H]) parcel(300, 240, 170);
    translate([80, 120, SHIP_H]) rotate([0, 0, -8]) parcel(280, 220, 150);
    translate([-560, 300, 0]) rotate([0, 0, 90]) pallet();
    translate([-560, 300, 130]) parcel(320, 260, 190);

    // green bin landed on the bench — this is what "ready" looks like
    translate([1240, 700, SHIP_H]) rotate([0, 0, 186]) order_bin(2);

    // the packer. Two people in the block is the point: one sorts, one ships,
    // and neither is waiting on a machine.
    translate([620, 1010, 0]) operator(0);

    // ---- 9. floor zone + walkway hazard edge ----
    floor_zone_xy(-100, -100, ENV_X1 + 100, 1000);

    // ---- 10. annotation ----
    // placard rotated to face the walkway, same trick as the wall screen
    translate([-140, 1680, 0]) rotate([0, 0, 180]) placard("B4 OPTION — MANUAL SORT (no gantry)", [
        "110 bins, 22 cols x 5 tiers — SAME rack as v3",
        "Scan pouch -> screen + bin LED -> operator drops it",
        "Scan the BIN barcode to confirm before the drop",
        "Green LED = order complete -> carry bin to the bench",
        "300 pouches/day = ~20 min of sorting (30 with confirm)",
        "Saves EUR 1755 and the hardest build in the line",
        "No moving machine = no fence, no light curtain",
        "Envelope 6340 x 800 = 5.07 m2"], w = 1500);

    translate([RX0 + 400, 1080, 0]) step_badge(22);
    translate([RX0 + 2600, 1080, 0]) step_badge(23);
    translate([700, 1080, 0]) step_badge(27);

    // ---- 11. dimensions. Spun 180 about z so the floor text reads from the
    // walkway side (+y), which is where every render of this block is shot ----
    translate([ENV_X1, -320, 0]) rotate([0, 0, 180]) dim_x(ENV_X1, str(ENV_X1, " mm — whole block"));
    translate([RX1, -640, 0]) rotate([0, 0, 180]) dim_x(MX, str(MX, " mm rack, ", COLS, " columns"));
}

block4_manual();
