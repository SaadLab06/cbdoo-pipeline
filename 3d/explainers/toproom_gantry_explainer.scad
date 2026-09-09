// ============================================================
// CBDOO — TOP ROOM BIN TABLE + X-Y CARRIAGE EXPLAINER
// (route 3 "moving bag" of 2026-08-08, corrected back to HORIZONTAL 2026-08-16
//  after the 08-14/08-15 sheets wrongly stood the bins up)
//
// Answers with geometry: where the flat bin table stands, how the X-Y
// carriage rides over it, where the sealed doypack falls, how the bucket
// takes it and dumps it into a top-open bin. Standalone: every number is a
// named constant below (mirrored in scripts/tr6d_gantry_elevation.py and
// docs/GANTRY_BUY_AND_SETUP.md).
//
// Frame:  X along the far wall (0 = left table edge), Y from the WALL toward
//         the room (0 = wall), Z up from the floor.
//
//   pose = 0   bucket parked under the sealer nose (drop point), bag dropping
//   pose = 1   bucket over bin (col 15, row 3), dumped
//
// Render (from repo root):
//   E:/OpenSCAD/openscad.exe -o png/TR-6D_iso_load.png --imgsize=1400,900 \
//     --autocenter --viewall --camera=0,0,0,58,0,150,0 --colorscheme=Tomorrow \
//     -D pose=0 3d/explainers/toproom_gantry_explainer.scad
// ============================================================
$fn = 24;
pose = 0;

// ---------------- table + bins (route 3 numbers) ----------------
COLS = 22;  ROWS = 5;  PX = 165;  PY = 250;         // 110 bins (PY 250 so a 225 mm bag lies flat)
BIN = [150, 235, 110];                               // top-open, flat bottom
TABLE_W = COLS * PX;                                 // 3630
TABLE_D = ROWS * PY;                                 // 1250
TABLE_TOP = 550;        // low on purpose: bucket must clear the bins AND sit under the 900 nose
BIN_RIM = TABLE_TOP + BIN[2] + 8;                    // 668 (8 mm bin base plate)
TABLE_Y0 = 285;         // table back edge: row-0 centre (410) = nearest the Y carriage can put the bucket

// ---------------- carriage ----------------
XRAIL_Y0 = 20;  XRAIL_SEC = 80;                      // FBL80-class X rail on the wall side
XRAIL_Z0 = 1000;                                     // underside; rail 1000..1080
LEG_X = [-100, TABLE_W + 100];                       // two wall brackets/legs
YARM_LEN = 1435;        // Y module BODY (stroke ~1185 + ends); arm end at Y 1405 must stay ≥100 clear of the sealer conveyor
HANG_DY = 290;          // bucket centre sits 290 past the Y carriage on a low L-hanger that ducks under the conveyor
YARM_SEC = [50, 60];                                 // FPB50-class, hangs under the X carriage
YARM_Z0 = XRAIL_Z0 - 40 - YARM_SEC[1];               // 900..960 (40 mm carriage plate)
BUCKET = [200, 260, 120];                            // X, Y, height, floor 20 incl.
BUCKET_FLOOR = 700;  BUCKET_RIM = BUCKET_FLOOR + BUCKET[2];   // 700 / 820
BUCKET_CLR = BUCKET_FLOOR - BIN_RIM;                 // 32 mm over the bins when travelling
DROP_X = TABLE_W / 2;                                // park / drop point: X centre of the table
DROP_Y = TABLE_Y0 + TABLE_D + 110;                    // bucket centre 60 past the front edge
TIP_DEG = 110;                                       // dump: pivot at RIM height, bucket Y-centre → low corner stays 70 mm above the bin rim

// ---------------- sealer ----------------
BELT_TOP = 900;         // whole check line is flush at 900 (TR-4B)
SEALER_W = 430;  SEALER_L = 850;
SEALER_Y0 = DROP_Y - 90;                             // conveyor (180 wide) centred over the parked bucket: 1505..1685
NOSE_X = DROP_X - 90;                                // bag topples +X ~200 → lands centred
SWEEP_Y1 = XRAIL_Y0 + YARM_LEN;                      // the ARM sweeps every X out to here (1405); bucket goes further only at park

// ---------------- colours ----------------
C_AL = [0.80, 0.80, 0.82]; C_DK = [0.30, 0.30, 0.32]; C_BIN = [0.86, 0.93, 0.90];
C_BAG = [0.95, 0.80, 0.30]; C_SEA = [0.75, 0.78, 0.85]; C_TAB = [0.90, 0.88, 0.82];

module bar(x0, y0, z0, x1, y1, z1) translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);

// ============ TABLE + BINS ============
module table_and_bins() {
    color(C_TAB) {
        bar(0, TABLE_Y0, TABLE_TOP - 30, TABLE_W, TABLE_Y0 + TABLE_D, TABLE_TOP);           // top
        for (x = [0, TABLE_W - 40]) for (y = [TABLE_Y0, TABLE_Y0 + TABLE_D - 40]) bar(x, y, 0, x + 40, y + 40, TABLE_TOP - 30);
        for (x = [TABLE_W / 3, 2 * TABLE_W / 3]) for (y = [TABLE_Y0, TABLE_Y0 + TABLE_D - 40]) bar(x, y, 0, x + 40, y + 40, TABLE_TOP - 30);
    }
    color(C_BIN) for (c = [0 : COLS - 1]) for (r = [0 : ROWS - 1]) {
        x0 = c * PX + (PX - BIN[0]) / 2;  y0 = TABLE_Y0 + r * PY + (PY - BIN[1]) / 2;  z0 = TABLE_TOP;
        difference() {
            translate([x0, y0, z0]) cube([BIN[0], BIN[1], BIN[2] + 8]);
            translate([x0 + 3, y0 + 3, z0 + 8]) cube([BIN[0] - 6, BIN[1] - 6, BIN[2] + 8]);
        }
    }
}

// ============ CARRIAGE ============
module x_rail() {
    color(C_AL) for (lx = LEG_X) bar(lx - 40, XRAIL_Y0, 0, lx + 40, XRAIL_Y0 + XRAIL_SEC, XRAIL_Z0 + XRAIL_SEC + 20);   // wall legs
    color(C_DK) bar(LEG_X[0], XRAIL_Y0, XRAIL_Z0, LEG_X[1], XRAIL_Y0 + XRAIL_SEC, XRAIL_Z0 + XRAIL_SEC);              // X rail
    color(C_DK) translate([LEG_X[1] + 40, XRAIL_Y0 + 40, XRAIL_Z0 + 40]) rotate([0, 90, 0]) cylinder(r = 30, h = 90);   // X motor
}

module bucket() {           // origin: bucket centre X, centre Y, floor Z
    difference() {
        translate([-BUCKET[0]/2, -BUCKET[1]/2, 0]) cube(BUCKET);
        translate([-BUCKET[0]/2 + 3, -BUCKET[1]/2 + 3, 20]) cube([BUCKET[0] - 6, BUCKET[1] - 6, BUCKET[2]]);
    }
}
module doypack_flat() color(C_BAG) translate([-65, -100, 22]) cube([130, 200, 18]);

// carriage at X = cx, bucket centre at Y = by, tipped by 'tip' about an X-axis at the bucket's front-bottom edge
module carriage(cx, by, tip = 0, bag = true) {
    color(C_AL) bar(cx - 80, XRAIL_Y0 - 5, XRAIL_Z0 - 40, cx + 80, XRAIL_Y0 + XRAIL_SEC + 5, XRAIL_Z0 + XRAIL_SEC + 5);   // X carriage
    color(C_DK) bar(cx - YARM_SEC[0]/2, XRAIL_Y0, YARM_Z0, cx + YARM_SEC[0]/2, XRAIL_Y0 + YARM_LEN, YARM_Z0 + YARM_SEC[1]); // Y arm (cantilever)
    color(C_DK) translate([cx, XRAIL_Y0 + 30, YARM_Z0 + YARM_SEC[1]/2]) rotate([-90, 0, 0]) cylinder(r = 26, h = 40);      // Y motor
    // Y carriage sits HANG_DY behind the bucket; an L-hanger (plate at 826..834) ducks under the sealer conveyor (870)
    yc = by - HANG_DY;
    color(C_AL) bar(cx - 40, yc - 60, YARM_Z0 - 15, cx + 40, yc + 60, YARM_Z0);                        // Y carriage
    color(C_AL) bar(cx - 30, yc - 60, 834, cx + 30, yc, YARM_Z0 - 15);                                  // drop leg
    color(C_AL) bar(cx - BUCKET[0]/2 - 14, yc - 60, 826, cx + BUCKET[0]/2 + 14, by + 20, 834);           // low plate to the pivots
    for (sx = [-1, 1]) color(C_AL) bar(cx + sx * (BUCKET[0]/2 + 8) - 6, by - 10, BUCKET_RIM, cx + sx * (BUCKET[0]/2 + 8) + 6, by + 10, 826);
    translate([cx, by, BUCKET_RIM]) rotate([tip, 0, 0]) translate([0, 0, -BUCKET[2]]) {
        color(C_AL) bucket();
        if (bag) doypack_flat();
    }
    color([0.2, 0.2, 0.2]) translate([cx + BUCKET[0]/2 + 14, by, BUCKET_RIM]) rotate([0, 90, 0]) cylinder(r = 15, h = 30); // tip servo on the pivot
}

// ============ SEALER (runs along X, in front of the table) ============
module sealer() {
    color(C_SEA) {
        for (lx = [NOSE_X - SEALER_L, NOSE_X - 200]) for (ly = [SEALER_Y0 + 260, SEALER_Y0 + SEALER_W - 40])
            bar(lx, ly, 0, lx + 40, ly + 40, BELT_TOP - 30);                                             // stand legs under the housing only — nothing under the overhanging conveyor
        bar(NOSE_X - SEALER_L, SEALER_Y0, BELT_TOP - 30, NOSE_X, SEALER_Y0 + 180, BELT_TOP);              // PTFE conveyor, table side, nose overhangs
        bar(NOSE_X - SEALER_L, SEALER_Y0 + 180, BELT_TOP - 30, NOSE_X - 150, SEALER_Y0 + SEALER_W, BELT_TOP + 450); // band housing, ends 150 before the nose
        bar(NOSE_X - SEALER_L, SEALER_Y0 + 60, BELT_TOP + 100, NOSE_X - 150, SEALER_Y0 + 180, BELT_TOP + 260);  // heated bands
    }
    color(C_AL) bar(NOSE_X - SEALER_L - 500, SEALER_Y0, BELT_TOP - 30, NOSE_X - SEALER_L, SEALER_Y0 + 300, BELT_TOP); // transfer belt M4 + V-mouth upstream
    color(C_BAG) translate([NOSE_X - 60, SEALER_Y0 + 40, BELT_TOP]) cube([18, 130, 225]);                  // sealed bag leaving the nose
}

// ============ SCENE ============
color([0.93, 0.93, 0.92]) bar(-400, -50, -20, TABLE_W + 400, 2200, 0);                    // floor
color([0.85, 0.85, 0.85]) bar(-400, -50, 0, TABLE_W + 400, 0, 1400);                       // the far wall (low, so we can see over it)
color([1.0, 0.55, 0.55]) bar(-100, 0, 0, TABLE_W + 100, SWEEP_Y1, 2);                     // arm sweep painted on the floor (Y ≤ 1405)
table_and_bins();
x_rail();
sealer();
if (pose == 0) carriage(DROP_X, DROP_Y, 0, true);
else { tc = 15; tr = 3; carriage(tc * PX + PX/2, TABLE_Y0 + tr * PY + PY/2, TIP_DEG, true); }
