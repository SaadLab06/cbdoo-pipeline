// ============================================================
// CBDOO line — BLOCK 4 : SORTING + SHIPPING  (21-30)   rev. D (v2)
// Post-call update (Lukas, 2026-07-22):
//   + bin matrix 40 -> 110 (11 x 10) on a 2.28 x 2.00 m bench (§1,§8)
//   + gantry grown to span the full matrix (~2.5 x 2.2 m)
//   + READY ROW: green bins pop forward on drawer slides to the
//     operator's edge - predictive front-row + queue (§9)
//   + XL zone relabelled dedicated 50/100 g landing (they do NOT
//     fit the small bins - 28.5 cm bag vs 23 cm bin, §10)
// Units = mm.  Also `use`d by cbdoo_full_line_v3.
//
// The bin matrix (cols, rows, pitch, bin size), worktop and gantry
// heights and the safety zone all come from params.scad
// (lineparams.py <- params.json). Change the matrix THERE — the layout
// check refuses a bin count the addendum does not claim.
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
$fn = 20;

// bin bench: worktop at z = H
module bin_table(L, W, H) {
    nx = max(2, round(L / 900));
    for (xx = [0 : nx]) for (yy = [0, W - 40])
        translate([min(xx * (L - 40) / nx, L - 40), yy, 0]) leg40(H - 25);
    color(C_GREY()) translate([-20, -20, H - 25]) cube([L + 40, W + 40, 25]);
    for (yy = [0, W - 40]) translate([0, yy, 150]) extr40(L);
}

// a bin on two drawer slides, popped forward by `out` mm (§9)
module slide_bin(led = 2, out = 140) {
    color(C_STEEL()) for (xx = [10, 120]) translate([xx, -out, -18])
        cube([16, 200 + out, 12]);                       // drawer rails
    translate([0, -out, 0]) storage_bin(led);
}

module block4() {
    COLS = B4_cols; ROWS = B4_rows; PX = B4_pitch_x; PY = B4_pitch_y;
    BW = B4_bin_w; BD = B4_bin_d;                        // storage_bin footprint
    MX = (COLS - 1) * PX + BW;                           // matrix span X  = 2220
    MY = (ROWS - 1) * PY + BD;                           // matrix span Y  = 2000
    GX = MX + 260; GY = MY + 220;                        // gantry envelope
    GH = B4_gantry_h;
    TH = B4_worktop_h;                                   // bin worktop height

    // safety zone around the gantry — was floor_zone(GX+1500, GY+1200), which
    // stopped at x 3220 / y -720 and cut off the XL zone and the shipping bench
    floor_zone_xy(B4_zone_x0, B4_zone_y0, B4_zone_x1, B4_zone_y1);
    for (b = [[-380, GY + 300, 21], [-600, 260, 22], [GX/2, -1500, 24], [GX + 350, -1900, 25], [GX + 900, -1400, 29]])
        translate([b[0], b[1], 0]) step_badge(b[2]);

    // ---------- gantry frame (spans the whole 110-bin matrix) ----------
    for (xx = [0, GX - 80]) for (yy = [0, GY - 40])
        for (dx = [0, 40]) translate([xx + dx, yy, 0]) post40(GH);
    for (yy = [0, GY - 40]) {
        translate([0, yy, GH]) extr40(GX);
        translate([0, yy, GH + 43]) hazard_strip(GX);
    }
    BX = GX / 2 - 40;
    translate([BX + 40, -40, GH + 40]) rotate([0, 0, 90]) extr40(GY + 80);
    color(C_BLUE()) translate([BX - 8, -40, GH + 82]) cube([56, GY + 80, 10]);
    CY = GY / 2;
    color(C_DARK()) translate([BX - 30, CY, GH - 55]) cube([100, 120, 95]);
    color(C_STEEL()) translate([BX + 20, CY + 60, GH - 190]) difference() {
        cylinder(h = 130, r1 = 74, r2 = 44);
        translate([0, 0, 8]) cylinder(h = 130, r1 = 63, r2 = 36);
    }
    color([0.10, 0.10, 0.10]) translate([BX - 25, CY + 30, GH - 120]) cube([36, 30, 26]);
    // motors + closed-loop long axis + cable chain
    translate([GX - 70, -80, GH - 40]) nema23();
    translate([10, -80, GH - 40]) nema23();
    translate([BX - 10, GY + 20, GH + 40]) nema23();
    translate([GX + 30, 150, GH + 40]) rotate([0, 0, 90]) cable_chain(GY - 200);

    // ---------- 110-bin matrix on its bench, LED states ----------
    ox = (GX - MX) / 2;
    oy = (GY - MY) / 2;
    translate([ox - 25, oy - 10, 0]) bin_table(MX + 50, MY + 20, TH);
    for (c = [0 : COLS - 1]) for (r = [0 : ROWS - 1]) {
        v = (c * 7 + r * 13 + c * r) % 11;
        led = v == 0 ? 2 : v < 3 ? 1 : 0;               // few green, some amber, most red
        translate([ox + c * PX, oy + r * PY, TH]) storage_bin(led);
    }

    // ---------- READY ROW: green bins popped forward to operator (§9) ----------
    // south edge (operator side), on drawer slides, all complete/green
    translate([ox + 40, oy - 260, TH]) bin_table(MX - 40, 220, TH);
    for (i = [0 : 5]) translate([ox + 60 + i * PX * 1.7, oy - 70, TH]) slide_bin(2, out = 180);
    color(C_GREEN()) translate([ox + 40, oy - 470, 0]) cube([MX - 40, 40, 3]);   // "ready" lane marker
    color(C_DARK()) translate([ox + 60, oy - 540, 0]) linear_extrude(2) text("READY ROW - bins slide to operator", size = 64);

    // operator collecting from the ready row (south)
    translate([ox + MX/2, oy - 900, 0]) operator();

    // ---------- XL zone: dedicated 50/100 g landing (§10) ----------
    // 50/100 g bags (28.5 cm) do NOT fit the 23 cm bins -> handled here
    translate([GX + 220, GY - 700, 0]) {
        bin_table(900, 620, TH);
        for (c = [0, 1]) for (r = [0, 1]) translate([60 + c * 420, 40 + r * 300, TH])
            color([0.78, 0.80, 0.83]) difference() {
                cube([380, 280, 240]); translate([16, 16, 16]) cube([348, 248, 240]);
            }
        color(C_BLUE()) translate([40, -80, TH + 260]) cube([820, 40, 4]);
        color(C_WHITE()) translate([70, -86, TH + 300]) rotate([90, 0, 0]) linear_extrude(2) text("50 / 100 g ZONE", size = 58);
        color(C_DIM()) translate([70, -86, TH + 200]) rotate([90, 0, 0]) linear_extrude(2) text("oversize - separate from matrix", size = 34);
    }
    // rework bin nearby
    translate([GX + 220, GY - 60, 0]) {
        color([0.72, 0.10, 0.10]) difference() { cube([300, 260, 220]); translate([15, 15, 15]) cube([270, 230, 220]); }
        color(C_WHITE()) translate([40, -6, 100]) rotate([90, 0, 0]) linear_extrude(2) text("REWORK", size = 36);
    }

    // ---------- shipping table (south of the gantry) ----------
    translate([GX/2 - 750, -2050, 0]) {
        bench(1500, 800, 900);
        translate([180, 560, 900]) tablet_kiosk();
        translate([560, 220, 900]) parcel(300, 240, 170);
        translate([460, 60, 900]) {
            color(C_STEEL()) cube([26, 26, 640]);
            color(C_STEEL()) translate([0, 0, 614]) cube([320, 26, 26]);
            color([0.10, 0.10, 0.10]) translate([270, -12, 560]) cylinder(h = 54, r = 30);
        }
        translate([1020, 480, 900]) zebra_printer(200, 190, 125);
        color(C_WHITE()) translate([1180, 120, 900]) cube([330, 340, 240]);
        color(C_DARK()) translate([1240, 90, 1140]) cube([210, 40, 16]);
        color([0.10, 0.10, 0.10]) translate([950, 640, 900]) { cylinder(h = 90, r = 22); translate([-18, -18, 90]) cube([56, 40, 40]); }
        color([0.12, 0.12, 0.13]) translate([620, -240, 0]) rotate([12, 0, 0]) cube([180, 140, 34]);
    }

    // ---------- spec placards ----------
    translate([300, GY + 350, 0]) placard("BLOCK 4 - SORTING GANTRY  (21-22)  rev.D", [
        "2-axis XY spanning 110 bins (11 x 10) - 2.28 x 2.0 m",
        "Bin matrix on 850 mm bench + READY ROW on slides",
        "Green bin slides forward to operator (queue, §9)",
        "50/100 g bags: dedicated XL zone (do not fit bins)",
        "LED: red=missing  orange=waiting  green=complete",
        "Status per pouch: SORTED (bin id) -> SHIPPED"]);
    translate([GX/2 - 550, -2650, 0]) placard("SHIPPING TABLE  (STEPS 24-30)", [
        "Bin scan -> contents + delivery note printed",
        "Tablet flags missing 50/100 g from XL zone (§11)",
        "Carrier label only when every item scanned",
        "Boom webcam + foot pedal -> photo -> order no.",
        "Carrier count validated before pickup"]);
}

block4();
