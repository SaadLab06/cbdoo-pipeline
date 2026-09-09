// ============================================================
// CBDOO line — BLOCK 1 : LABELLING  (steps 1-6)   —  rev. D (v2)
// Post-call update (Lukas, 2026-07-22):
//   + bag opener (twin suction cups, §4)
//   + piling/sorting table: one pile = one variety x one weight (§2)
//   + vertical magazine channels, gravity self-stack + fill LED (§3)
// Originals in block1_labelling.scad are untouched.
// Units = mm.  F5 standalone; also `use`d by cbdoo_full_line_v2.
// ============================================================

use <cbdoo_lib.scad>
$fn = 24;

// twin suction-cup bag opener on a pivot: front + back cups pull
// the pouch mouth apart just before fill (§4, venturi pneumatics)
module bag_opener() {
    color(C_ALU_D()) translate([0, 0, 0]) cube([40, 40, 240]);        // pivot post
    color(C_ALU_D()) translate([20, 20, 210]) rotate([0, 90, 0]) cylinder(h = 6, r = 22);
    // two arms carrying the cups, angled toward the pouch gap
    for (s = [-1, 1]) translate([20, 20, 210]) rotate([0, 0, s * 22]) {
        color(C_STEEL()) translate([0, -6, -6]) cube([150, 12, 12]);   // arm
        color(C_DARK())  translate([150, -18, -18]) cube([16, 36, 36]);// cup mount
        color([0.55, 0.14, 0.14]) translate([166, 0, 0]) rotate([0, 90, 0]) cylinder(h = 20, r1 = 24, r2 = 18); // suction cup
    }
    // little air line to each cup
    color(C_BLUE()) translate([20, 44, 120]) cube([4, 4, 96]);
}

// vertical magazine channel: 4 guide posts, open top, pouches drop
// in and self-stack under gravity; IR break-beam = "pile full" LED
module pile_magazine(w = 130, d = 150, h = 360, fill = 5, variety = [0.20, 0.60, 0.30], full = false) {
    color(C_ALU_D()) for (xx = [0, w - 12]) for (yy = [0, d - 12])
        translate([xx, yy, 0]) cube([12, 12, h]);                      // 4 guide posts
    color([0.72, 0.74, 0.77, 0.30]) {                                  // faint back+side walls
        translate([0, d - 4, 0]) cube([w, 4, h]);
        translate([0, 0, 0]) cube([4, d, h]);
    }
    // gravity stack of pouches sitting in the channel
    for (j = [0 : fill - 1]) translate([w/2, d/2, 8 + j * 26])
        rotate([0, 0, 90]) doypack_flat(w - 30, d - 24, 24, variety);
    // IR break-beam fill sensor near the top + status LED
    color(C_DARK()) translate([-8, d/2 - 8, h - 40]) cube([8, 16, 16]);
    color(full ? C_AMBER() : C_GREEN()) translate([-10, d/2 - 5, h - 4]) cube([10, 10, 10]);
}

module block1() {
    L = 2400; W = 800; H = 850;
    Y0 = 480;                       // bench aligned with block 2's bench

    // safety zone + step badges on the floor (zone widened for the pile table)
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
        color(C_WHITE()) translate([610, 300, H + 60]) rotate([0, 0, -35]) cube([340, 24, 3]);
        color(C_WHITE()) translate([880, 110, H + 60]) rotate([0, 8, 0]) cube([420, 24, 3]);

        // ---- pouch deck: feeder magazine -> applicator -> exit ----
        color(C_BELT()) translate([720, 60, H]) cube([1180, 260, 14]);
        translate([740, 70, H + 14]) {
            color(C_ALU_D()) for (yy = [-10, 244]) translate([0, yy, 0]) cube([210, 10, 330]);
            color(C_ALU_D()) translate([0, -10, 300]) cube([16, 264, 60]);
            for (i = [0 : 8]) translate([16, 40, i * 34]) rotate([0, -4, 0]) doypack_flat(160, 170, 30);
            color(C_DARK()) translate([60, -18, -6]) rotate([-90, 0, 0]) cylinder(h = 300, r = 16);
        }
        // applicator bridge (PL400e head) over the deck
        translate([1290, 40, H + 14]) {
            color(C_ALU_D()) for (yy = [0, 270]) translate([0, yy, 0]) cube([40, 30, 340]);
            color(C_ALU_D()) translate([0, 0, 340]) cube([40, 300, 30]);
            color(C_DARK()) translate([-30, 70, 210]) cube([100, 160, 130]);
            color(C_RED()) translate([-10, 110, 160]) cube([60, 80, 50]);      // applicator pad
            color(C_GREEN()) translate([54, 90, 300]) cube([12, 10, 12]);      // ready LED
        }

        // ---- NEW §4: bag opener just after the applicator ----
        translate([1660, 150, H + 14]) bag_opener();
        // a pouch shown held open between the cups
        color(C_KRAFT()) translate([1690, 120, H + 150]) rotate([0, 0, 6]) cube([120, 8, 150]);
        color(C_KRAFT()) translate([1690, 150, H + 150]) rotate([0, 0, -6]) cube([120, 8, 150]);

        // labelled + opened pouch leaving the head, QR up
        translate([1490, 90, H + 14]) doypack_flat(110, 170, 30, [0.20, 0.60, 0.30]);
    }

    // ---- NEW §2+§3: piling / sorting table (own bench, north of block 1) ----
    // one pile = one variety AND one weight. n8n print queue arrives
    // pre-grouped, so pouches drop straight into the matching channel.
    translate([300, Y0 + 1000, 0]) {
        bench(1800, 620, H);
        // 4 varieties (cols) x 3 weights (rows) of magazine channels
        varieties = [[0.85, 0.25, 0.25], [0.20, 0.62, 0.32], [0.92, 0.78, 0.15], [0.30, 0.42, 0.85]];
        vlabel = ["STRAWB", "MOBYD", "AMNES", "OGKUSH"];
        wlabel = ["4g", "10g", "20g"];
        for (c = [0 : 3]) for (r = [0 : 2]) {
            fullflag = (c + r) % 4 == 0;
            translate([120 + c * 400, 60 + r * 175, H])
                pile_magazine(130, 150, 300, fill = 3 + ((c * 2 + r) % 5),
                              variety = varieties[c], full = fullflag);
        }
        // column headers (variety) + row headers (weight) as small placards
        for (c = [0 : 3]) color(C_BLUE())
            translate([150 + c * 400, 40, H + 320]) rotate([70, 0, 0]) linear_extrude(2)
                text(vlabel[c], size = 30, halign = "center");
        for (r = [0 : 2]) color(C_DIM())
            translate([70, 120 + r * 175, H]) rotate([90, 0, 0]) linear_extrude(2)
                text(wlabel[r], size = 40, halign = "center");
    }
    // flow arrow: block-1 output -> piling table
    color(C_YEL()) translate([1750, Y0 + 850, 0]) cube([90, 150, 3]);
    color(C_YEL()) translate([1700, Y0 + 990, 0]) linear_extrude(3) polygon([[0,0],[190,0],[95,150]]);

    // operator squaring pouches at the piling table
    translate([2250, Y0 + 1750, 0]) rotate([0, 0, 180]) operator();

    // ---- spec placard behind the bench ----
    translate([650, Y0 + 1150, 0]) placard("BLOCK 1 - LABELLING  (STEPS 1-6)  rev.D", [
        "Zebra ZD421t 300 dpi + DTM PL400e applicator",
        "Front label + QR applied on the fly (n8n queue)",
        "NEW: twin suction-cup bag opener before fill",
        "NEW: pile table - 1 pile = 1 variety x 1 weight",
        "NEW: gravity magazines, IR fill sensor per channel",
        "Status logged per pouch: PRINTED -> PILED"]);
}

block1();
