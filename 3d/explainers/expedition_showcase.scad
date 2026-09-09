// ============================================================
// CBDOO — ZONE E, THE EXPEDITION TABLE (3D showcase)
//
// Every box transcribed from scripts/expedition_layout.py (the 2D plan
// png/E_Expedition_Layout.png). Spec: docs/EXPEDITION_TABLE.md.
// Room frame:  u = across (0..4200)   v = along (0..8000, door at v=0)
//              z = up from the floor. Millimetres.
//
// Zone E is the free strip v 0..1900 at the door, left by sliding the whole
// line 1900 toward the far wall.  Work runs RIGHT -> LEFT: the operator stands
// in one spot with the trolley at his right elbow and the carrier sack at his
// left, and never carries anything twice.
//
// One change vs the 2D plan: the extras shelf and the camera boom stand on
// POSTS OFF THE BENCH, not on wall brackets. Same positions, nothing to drill,
// and the whole station is free-standing furniture that can be shoved aside.
//
// Render (from repo root):
//   E:/OpenSCAD/openscad.exe -o png/Expedition_3D_Hero.png --imgsize=1700,1050 \
//     --colorscheme=Tomorrow --projection=p --camera=2500,820,680,64,0,0,5200 \
//     3d/explainers/expedition_showcase.scad
//   ...Iso:    --camera=2450,850,700,63,0,-32,5800
//   ...Right:  --camera=2750,900,700,64,0,34,5400
//   ...Photo:  --camera=2680,420,1080,70,0,-12,2300
//   ...Plan:   --projection=o --camera=2350,950,0,0,0,0,4900
// ============================================================
use <../engine/cbdoo_lib.scad>
$fn = 28;

SHOW_OPERATOR = true;
SHOW_INFO     = true;

// ---------------- frozen boxes (from scripts/expedition_layout.py) ----------------
ROOM_W = 4200;  ZONE_V = 1900;
NOTCH  = [3750, 0, 4200, 2200];              // WC corner - out of the room
DOOR   = [300, 900];                         // 60 cm door on the entry wall
AISLE  = [300, 0, 1300, 1900];               // 1000 clear, door -> line

BENCH  = [1400, 40, 3700, 700];              // frame; bench() adds a 20 overhang all round
BTOP   = 900;                                // worktop height AFL
SHELF  = [2900, 40, 3700, 340];              // extras shelf, underside 1500 AFL
SHELF_Z = 1500;
TROLLEY = [3100, 1000, 3700, 1900];          // 600 x 900, 3 shelves, top shelf at BTOP
SACK    = [1450, 900, 2050, 1500];           // carrier sack on castors, rim 700
SACK_Z  = 700;

MAT     = [2320, 150, 2880, 500];            // photo mat 560 x 350, on the worktop
PRINTER = [1750, 60, 2070, 280];             // 4x6 thermal label printer
TABLET_U = 3060;  TABLET_V = 140;            // tablet on a stand, screen ~1340 AFL
SCAN_U  = 3510;   SCAN_V = 120;              // presentation scanner on a gooseneck
BOOM_U  = 2580;                              // camera / LED boom post, at the back edge
CAM_H   = 650;                               // lens above the WORKTOP  (= 1550 AFL)
CAM_HFOV = 65;

// bench stations, right -> left
STATIONS = [[3300, 3700], [2900, 3300], [2300, 2900], [1700, 2300], [1400, 1700]];

// ---------------- the chains that must hold (mirrors the python asserts) ----------------
// camera must frame the mat even with a 150 mm tall parcel raising the subject
FW  = 2 * CAM_H * tan(CAM_HFOV / 2);
FWT = 2 * (CAM_H - 150) * tan(CAM_HFOV / 2);

module zone_e_checks() {
    assert(BENCH[0] > AISLE[2], "bench must not eat the 1000 mm aisle");
    assert(TROLLEY[2] <= NOTCH[0], "trolley fouls the WC notch");
    assert(TROLLEY[0] > SACK[2] && SACK[0] > BENCH[0] - 1, "sack and trolley must not swap sides");
    assert(TROLLEY[1] - BENCH[3] >= 300, "no standing depth between bench front and trolley");
    assert(MAT[0] >= STATIONS[2][0] && MAT[2] <= STATIONS[2][1], "photo mat outside its station");
    assert(STATIONS[0][1] == BENCH[2] && STATIONS[4][0] == BENCH[0], "stations must tile the bench");
    assert(FW >= MAT[2] - MAT[0] && FWT >= MAT[2] - MAT[0], "camera crops the mat");
    assert(FWT * 9 / 16 >= MAT[3] - MAT[1], "camera crops the mat vertically");
    assert(SHELF_Z > BTOP + 550, "extras shelf too low to work under");
    assert(SHELF[0] > MAT[2], "shelf overhangs the photo mat and shadows it");
}

module bar(x0, y0, z0, x1, y1, z1) translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);

// ================= ROOM =================
module room() {
    color([0.90, 0.90, 0.89]) bar(-400, -700, -60, 4700, 2600, 0);                    // floor slab
    color([0.87, 0.87, 0.86]) bar(-60, 0, 0, 0, 2400, 2200);                          // left wall
    color([0.84, 0.84, 0.83]) bar(NOTCH[0], NOTCH[1], 0, NOTCH[2], NOTCH[3], 2200);   // WC corner
    color([0.87, 0.87, 0.86]) bar(NOTCH[2], 0, 0, NOTCH[2] + 60, 2400, 2200);         // right wall
    color(C_GREEN()) bar(DOOR[0], -30, 0, DOOR[1], 40, 5);                            // door threshold
    // where the line starts: the two buffer-belt noses, greyed, for context only
    color([0.80, 0.81, 0.82]) for (u0 = [2130, 2760]) bar(u0, ZONE_V + 100, 800, u0 + 600, ZONE_V + 500, 900);
    if (SHOW_INFO) {
        translate([0, -420, 0]) dim_x(ROOM_W, "4200 room width");
        translate([-330, 0, 0]) dim_y(ZONE_V, "1900 zone E");
    }
}

// floor markings only - the full-room model draws its own shell but still wants these
module zone_e_floor() {
    color([0.965, 0.97, 0.975]) bar(10, 10, 0, 4190, ZONE_V, 2);                      // the free strip
    floor_zone_xy(AISLE[0], AISLE[1] + 60, AISLE[2], AISLE[3]);                        // aisle outline
    color(C_DIM()) for (x = [0 : 260 : 4100]) bar(x, ZONE_V - 15, 0, x + 130, ZONE_V + 15, 3);
}

// ================= BENCH + WHAT SITS ON IT =================
module worktop() {
    translate([BENCH[0], BENCH[1], 0]) bench(BENCH[2] - BENCH[0], BENCH[3] - BENCH[1], BTOP);
    // station dividers scored into the worktop, and a badge per station
    for (i = [0 : 4]) {
        u1 = STATIONS[i][1];
        if (u1 < BENCH[2]) color(C_DIM()) bar(u1 - 3, BENCH[1] - 20, BTOP, u1 + 3, BENCH[3] + 20, BTOP + 2);
        if (SHOW_INFO)
            translate([(STATIONS[i][0] + STATIONS[i][1]) / 2, BENCH[3] - 30, BTOP + 1])
                scale(0.52) step_badge(i + 1);
    }
    // flat mailers, stacked in the dispenser slot on the lower shelf
    color([0.80, 0.72, 0.58]) bar(2920, 120, 298, 3260, 590, 372);
    color(C_DIM()) bar(2900, 100, 290, 3280, 116, 400);            // slot lip
}

// photo mat + the boom that carries the camera and the light
module photo_cell() {
    color([0.13, 0.13, 0.15]) bar(MAT[0], MAT[1], BTOP, MAT[2], MAT[3], BTOP + 3);
    color(C_WHITE()) for (c = [[MAT[0], MAT[1]], [MAT[2] - 60, MAT[1]],
                              [MAT[0], MAT[3] - 6], [MAT[2] - 60, MAT[3] - 6]])
        bar(c[0], c[1], BTOP + 3, c[0] + 60, c[1] + 6, BTOP + 4);   // framing corners
    color(C_ALU_D()) {
        bar(BOOM_U, BENCH[1] + 10, BTOP, BOOM_U + 40, BENCH[1] + 50, BTOP + CAM_H + 60);   // post
        bar(BOOM_U, BENCH[1] + 10, BTOP + CAM_H + 20, BOOM_U + 40, MAT[1] + 190, BTOP + CAM_H + 60);  // arm
    }
    translate([BOOM_U + 20, MAT[1] + 170, BTOP + CAM_H]) {                                 // camera, looking down
        color(C_DARK()) translate([-32, -32, 0]) cube([64, 64, 50]);
        color([0.06, 0.06, 0.07]) cylinder(h = 14, r = 20);
        color([0.35, 0.55, 0.80]) translate([0, 0, -1]) cylinder(h = 3, r = 13);
    }
    // LED bar hanging off the same arm, 50 mm under the camera plane
    color(C_WHITE()) bar(MAT[0], MAT[1] + 150, BTOP + CAM_H - 60, MAT[2], MAT[1] + 210, BTOP + CAM_H - 30);
    color(C_ALU_D()) bar(MAT[0], MAT[1] + 150, BTOP + CAM_H - 30, MAT[2], MAT[1] + 210, BTOP + CAM_H - 12);
}

// presentation scanner on a gooseneck: hands-free, you just present the bin
module scanner_post() {
    color(C_DARK()) translate([SCAN_U, SCAN_V, BTOP]) cylinder(h = 12, r = 78);
    color(C_DARK()) translate([SCAN_U, SCAN_V, BTOP]) cylinder(h = 230, r = 13);
    translate([SCAN_U, SCAN_V, BTOP + 230]) rotate([-28, 0, 0]) {
        color(C_DARK()) translate([-52, -18, 0]) cube([104, 36, 118]);
        color([0.55, 0.10, 0.10]) translate([-42, -22, 24]) cube([84, 6, 58]);   // window
    }
}

// extras shelf on two posts off the bench — nothing drilled into the wall
module extras_shelf() {
    color(C_ALU_D()) for (u = [SHELF[0] + 20, SHELF[2] - 60])
        bar(u, SHELF[1] + 10, BTOP, u + 40, SHELF[1] + 50, SHELF_Z);
    color(C_GREY()) bar(SHELF[0], SHELF[1], SHELF_Z, SHELF[2], SHELF[3], SHELF_Z + 18);
    color(C_ALU_D()) bar(SHELF[0], SHELF[3] - 14, SHELF_Z + 18, SHELF[2], SHELF[3], SHELF_Z + 52);
    for (i = [0 : 3])                                                            // extras in open bins
        translate([SHELF[0] + 30 + i * 190, SHELF[1] + 30, SHELF_Z + 18]) {
            color([0.86, 0.87, 0.89]) difference() {
                cube([160, 250, 96]);
                translate([8, 8, 8]) cube([144, 250, 96]);
            }
            color([i % 2 ? 0.35 : 0.80, 0.55, i % 2 ? 0.80 : 0.35])
                translate([16, 20, 8]) cube([128, 180, 54]);
        }
}

// ================= TROLLEY, SACK, PARCELS =================
module trolley() {
    w = TROLLEY[2] - TROLLEY[0];  d = TROLLEY[3] - TROLLEY[1];
    translate([TROLLEY[0], TROLLEY[1], 0]) {
        color(C_DARK()) for (x = [90, w - 90]) for (y = [90, d - 90])
            translate([x, y, 55]) rotate([90, 0, 0]) cylinder(h = 30, r = 55, center = true);
        color(C_ALU_D()) for (x = [0, w - 40]) for (y = [0, d - 40])
            translate([x, y, 110]) cube([40, 40, BTOP - 110]);
        color(C_GREY()) for (z = [300, 610, BTOP - 18]) translate([10, 10, z]) cube([w - 20, d - 20, 18]);
        color(C_ALU_D()) translate([0, d - 40, BTOP]) cube([w, 40, 220]);        // push handle
    }
    // full bins: 9 on the middle shelf, 6 left on the top (three already worked)
    for (r = [0 : 2]) for (c = [0 : 2])
        translate([TROLLEY[0] + 55 + c * 165, TROLLEY[1] + 60 + r * 250, 628]) order_bin(2);
    for (r = [0 : 1]) for (c = [0 : 2])
        translate([TROLLEY[0] + 55 + c * 165, TROLLEY[1] + 60 + r * 250, BTOP]) order_bin(2);
    // empties coming back, stacked on the bottom shelf
    for (k = [0 : 3]) translate([TROLLEY[0] + 60, TROLLEY[1] + 90 + k * 8, 318 + k * 26]) order_bin(-1);
}

module carrier_sack() {
    w = SACK[2] - SACK[0];  d = SACK[3] - SACK[1];
    translate([SACK[0], SACK[1], 0]) {
        color(C_DARK()) for (x = [80, w - 80]) for (y = [80, d - 80])
            translate([x, y, 50]) rotate([90, 0, 0]) cylinder(h = 26, r = 50, center = true);
        color(C_ALU_D()) {
            for (x = [0, w - 40]) for (y = [0, d - 40]) translate([x, y, 100]) cube([40, 40, SACK_Z - 100]);
            for (x = [0, w - 40]) translate([x, 0, SACK_Z - 40]) cube([40, d, 40]);
            for (y = [0, d - 40]) translate([0, y, SACK_Z - 40]) cube([w, 40, 40]);
        }
        color([0.32, 0.36, 0.52]) difference() {                                  // the sack itself
            translate([30, 30, 150]) cube([w - 60, d - 60, SACK_Z - 190]);
            translate([44, 44, 230]) cube([w - 88, d - 88, SACK_Z]);
        }
    }
    // parcels already in it
    translate([SACK[0] + 70, SACK[1] + 70, 230]) parcel(300, 230, 90);
    translate([SACK[0] + 90, SACK[1] + 110, 322]) rotate([0, 0, 8]) parcel(280, 210, 80);
}

// an open mailer on the mat, two pouches in it, mid-photo
module open_mailer() {
    translate([MAT[0] + 105, MAT[1] + 55, BTOP + 3]) {
        color([0.78, 0.63, 0.42]) cube([350, 250, 6]);
        color([0.72, 0.58, 0.38]) translate([0, 250, 6]) rotate([-58, 0, 0]) cube([350, 130, 5]);
        translate([28, 40, 9]) doypack_flat(110, 170, 26, [0.22, 0.58, 0.30]);
        translate([180, 40, 9]) doypack_flat(110, 170, 26, [0.62, 0.36, 0.62]);
    }
}

// ================= ASSEMBLY =================
// wrapped in a module so 3d/explainers/toproom_full.scad can compose it with the line.
module zone_e(with_shell = true, info = true) {
zone_e_checks();
if (with_shell) room();
zone_e_floor();
worktop();
photo_cell();
scanner_post();
extras_shelf();
trolley();
carrier_sack();
open_mailer();

// station 1: the bin being scanned, still holding its pouches
translate([3400, 240, BTOP]) {
    order_bin(2);
    translate([20, 30, 6]) doypack_flat(110, 170, 26, [0.86, 0.62, 0.20]);
}
// station 4: the printer, a label peeling out of it
translate([PRINTER[0], PRINTER[1], BTOP]) zebra_printer(PRINTER[2] - PRINTER[0], PRINTER[3] - PRINTER[1], 150);
color(C_WHITE()) bar(PRINTER[0] + 70, PRINTER[1] - 118, BTOP + 44, PRINTER[0] + 250, PRINTER[1] - 4, BTOP + 46);
// station 5: one sealed, labelled, about to be tossed left into the sack
translate([1420, 300, BTOP]) {
    parcel(280, 220, 85);
    color(C_WHITE()) translate([40, 30, 85]) cube([190, 130, 1.5]);
    translate([175, 50, 87]) qr_code(48);
}
translate([TABLET_U, TABLET_V, BTOP]) tablet_kiosk(240);

if (SHOW_OPERATOR) translate([2430, 1180, 0]) operator(0);

if (SHOW_INFO && info) {
    translate([120, 2180, 0]) placard("ZONE E — EXPEDITION",
        ["1 scan bin   2 mailer + extras   3 photo (pedal)",
         "4 label + seal   5 toss into the sack",
         "29 s per parcel at the bench, 38 s all in",
         "34 orders per batch = 21 min of packing",
         "label is cached at bin-complete, so the scan",
         "just prints — no carrier API in the cycle"], 1900);
    translate([BENCH[0], -180, 0]) dim_x(BENCH[2] - BENCH[0], "2300 bench");
}
}

zone_e();
