// ============================================================
// CBDOO — TOP ROOM, ACCESS REVISION (PROPOSAL, not frozen)
//
// Why this file exists: a flood-fill of the frozen layout (a 550 mm-wide person
// walking from the door) found that the FAR HALF OF THE ROOM CANNOT BE REACHED.
// Walkable floor stops at v 5212 of 8000, and 0 of the 110 cells are pickable.
// Nobody can clear a jam, wipe the balance, or take a single bag off the table.
//
// This is a PROPOSAL. It does not overwrite toproom_showcase.scad (frozen).
// Machines are drawn as plain blocks on purpose — the subject here is FLOOR,
// not mechanism.
//
// Two changes, both verified by the asserts below:
//   1. Both buffer belts move 230 mm toward the LEFT wall. That opens the pinch
//      between belt B and the WC notch from 390 -> 620 mm, which is the single
//      thing sealing off the far half.
//   2. The cell table goes from 22 x 5 (110 cells, 3630 x 1250) to
//      20 x 2 (40 cells, 3300 x 500). That leaves a 715 mm corridor up the
//      right-hand side and a 930 mm access strip BEHIND the table, so every
//      cell is within an 800 mm lean from a place a person can actually stand.
//
// The cliff is sharp: at 21 columns the right corridor drops to 550 mm, the back
// strip becomes unreachable, and pickable cells collapse from 40 to 21. 20 columns
// is the edge, not a preference.
//
// Room frame:  u across (0..4200), v along (0..8000, door at v=0), z up. mm.
//
// Render (from repo root):
//   E:/OpenSCAD/openscad.exe -o png/Access_3D_Overview.png --imgsize=1800,1150 \
//     --colorscheme=Tomorrow --projection=p --camera=2100,4000,300,60,0,20,11500 \
//     3d/explainers/toproom_access_rev.scad
//   ...FarEnd:  --camera=2000,6600,600,64,0,12,5200
//   ...Plan:    --projection=o --camera=2100,4000,0,0,0,0,9200
// ============================================================
use <../engine/cbdoo_lib.scad>
$fn = 24;

ROOM_W = 4200;  ROOM_L = 8000;
NOTCH  = [3750, 0, 4200, 2200];
DOOR   = [300, 900];
BODY   = 550;          // shoulders of a person walking
LEAN   = 800;          // reach from the body centre, leaning over a 500 mm table

// ---- change 1: buffer belts 230 toward the left wall -------------------------
DU     = -230;
BUF_A  = [2130 + DU, 2000, 2730 + DU, 5450];
BUF_B  = [2760 + DU, 2000, 3360 + DU, 5450];
MAIN   = [380, 5500, 3580, 5800];
BELT_TOP = 900;

// ---- the frozen check + seal cluster, as blocks ------------------------------
BAL    = [480, 5840, 730, 6190];
PAN    = [730, 5940, 1060, 6190];
FR900  = [1060, 5915, 1910, 6405];
BKT    = [1760, 5935, 2200, 6195];
P1     = [530, 5040, 680, 5490];
P3     = [30, 5990, 480, 6140];

// ---- change 2: the cell table ------------------------------------------------
COLS = 20;  ROWS = 2;  PU = 165;  PV = 250;
TBL  = [185, 6420, 185 + COLS * PU, 6420 + ROWS * PV];
TBL_TOP = 500;  CELL_H = 60;
RAIL = [85, 7850, 3915, 7930];

// the two places a person can stand and work the table
FRONT_V = TBL[1] - BODY / 2;            // chest against the front edge
BACK_V  = TBL[3] + BODY / 2;            // chest against the back edge
CORRIDOR = ROOM_W - TBL[2];             // right-hand walkway
BACKSTRIP = RAIL[1] - TBL[3];           // access strip behind the table

// ---- the expedition bench, at the door (unchanged) ---------------------------
BENCH = [1400, 40, 3700, 700];  BTOP = 900;

// ---------------- what has to hold, or this proposal is wrong ----------------
module access_checks() {
    assert(3750 - BUF_B[2] >= BODY, "WC pinch still too narrow for a person");
    assert(BUF_A[0] > 430, "belts moved so far left they eat the worker aisle");
    assert(BUF_A[0] >= MAIN[0] && BUF_B[2] <= MAIN[2], "buffer noses no longer land on the main belt");
    assert(CORRIDOR >= 700, "right-hand corridor too narrow to reach the back strip");
    assert(BACKSTRIP >= 600, "no room to stand behind the table");
    // every cell centre must be within one lean of the front OR the back stand line
    for (c = [0 : COLS - 1]) for (r = [0 : ROWS - 1]) {
        cv = TBL[1] + r * PV + PV / 2;
        assert(min(abs(cv - FRONT_V), abs(cv - BACK_V)) <= LEAN,
               "a cell is out of reach from both sides");
    }
    assert(COLS * ROWS >= 34, "fewer cells than orders in a batch");
    assert(TBL[1] >= 6230 && TBL[3] <= 7930, "cell table outside the gantry Y stroke");
    assert(TBL[0] >= RAIL[0] && TBL[2] <= RAIL[2], "cell table wider than the X rail");
    assert(TBL_TOP + CELL_H < 780, "cell walls foul the bucket rim at 780");
}

module bar(x0, y0, z0, x1, y1, z1) translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);
module blk(b, z0, z1, col) color(col) bar(b[0], b[1], z0, b[2], b[3], z1);

// ================= SCENE =================
module access_rev() {
access_checks();

// -------- room --------
color([0.90, 0.90, 0.89]) bar(-80, -500, -60, 4700, 8080, 0);
color([0.87, 0.87, 0.86]) bar(-60, 0, 0, 0, 8000, 2200);
color([0.87, 0.87, 0.86]) bar(-60, 8000, 0, 4280, 8060, 2200);
color([0.84, 0.84, 0.83]) bar(NOTCH[0], NOTCH[1], 0, NOTCH[2], NOTCH[3], 2200);
color(C_GREEN()) bar(DOOR[0], -20, 0, DOOR[1], 40, 5);
translate([0, -280, 0]) dim_x(ROOM_W, "4200");
translate([4460, 0, 0]) dim_y(ROOM_L, "8000");

// -------- THE WALK: the route that did not exist before, in green --------
color([0.83, 0.94, 0.86]) {
    bar(1400, 0, 0, 3750, 1900, 3);                       // zone E, at the door
    bar(BUF_B[2], 1900, 0, 3750, 2200, 3);                // through the WC pinch (620)
    bar(BUF_B[2], 2200, 0, 4200, 5450, 3);                // up the right of the belts
    bar(MAIN[2], 5450, 0, 4200, 5800, 3);                 // past the main belt (620)
    bar(2200, 5800, 0, 4200, 6420, 3);                    // the front stand strip
    bar(TBL[2], 6420, 0, 4200, 7850, 3);                  // up the right corridor (715)
    bar(0, TBL[3], 0, 4200, 7850, 3);                     // the back access strip (930)
}
color(C_YEL()) {                                          // the two pinch points, called out
    bar(BUF_B[2], 1950, 3, 3750, 1990, 6);
    bar(TBL[2], 6420, 3, TBL[2] + 40, 7850, 6);
}

// -------- the line, as blocks (detail lives in toproom_showcase.scad) --------
blk(BUF_A, 800, BELT_TOP, C_ALU_D());  blk(BUF_B, 800, BELT_TOP, C_ALU_D());
blk(MAIN,  800, BELT_TOP, C_BELT());
blk(P1, 890, 940, C_STEEL());   blk(P3, 845, 880, C_STEEL());
blk(BAL, 0, 840, C_GREY());     blk(PAN, 700, 800, C_WHITE());
blk(FR900, 0, 1350, [0.72, 0.10, 0.10]);
blk(BKT, 660, 780, [0.30, 0.34, 0.40]);
blk(RAIL, 1550, 1630, C_ALU_D());
color(C_ALU_D()) bar(2000, 6230, 1450, 2050, 7930, 1510);   // Y arm

// -------- the cell table, 20 x 2 --------
color([0.80, 0.72, 0.58]) bar(TBL[0], TBL[1], TBL_TOP - 40, TBL[2], TBL[3], TBL_TOP);
color(C_ALU_D()) for (u = [TBL[0], TBL[2] - 60]) for (v = [TBL[1], TBL[3] - 60])
    bar(u, v, 0, u + 60, v + 60, TBL_TOP - 40);
color(C_WHITE()) {
    for (c = [0 : COLS]) bar(TBL[0] + c * PU - 2, TBL[1], TBL_TOP, TBL[0] + c * PU + 2, TBL[3], TBL_TOP + CELL_H);
    for (r = [0 : ROWS]) bar(TBL[0], TBL[1] + r * PV - 2, TBL_TOP, TBL[2], TBL[1] + r * PV + 2, TBL_TOP + CELL_H);
}
for (c = [0 : COLS - 1]) for (r = [0 : ROWS - 1])           // a sealed bag in every cell
    translate([TBL[0] + c * PU + 18, TBL[1] + r * PV + 12, TBL_TOP + 2])
        doypack_flat(130, 225, 16, c % 3 == 0 ? [0.20, 0.60, 0.30]
                                  : c % 3 == 1 ? [0.45, 0.30, 0.60] : [0.85, 0.55, 0.15]);

// -------- the expedition bench, still at the door --------
translate([BENCH[0], BENCH[1], 0]) bench(BENCH[2] - BENCH[0], BENCH[3] - BENCH[1], BTOP);
color([0.32, 0.36, 0.52]) bar(1450, 900, 150, 2050, 1500, 700);

// -------- the people this whole exercise is about --------
translate([2900, FRONT_V, 0]) operator(180);                // picking from the front
translate([1500, BACK_V + 120, 0]) operator(0);             // picking from the back
translate([2500, 1250, 0]) operator(0);                     // packing at the bench

// -------- labels --------
translate([120, 3100, 0]) placard("ACCESS REVISION — PROPOSAL",
    ["FROZEN LAYOUT: walkable floor stops at v 5212 of 8000.",
     "0 of 110 cells can be reached by a 550 mm person.",
     "",
     "1  buffer belts 230 left  -> WC pinch 390 becomes 620",
     "2  cell table 22x5 -> 20x2, 110 cells becomes 40",
     "",
     "corridor 715 . back strip 930 . all 40 cells pickable"], 2050);
translate([TBL[2] + 340, 7000, 2]) rotate([0, 0, 90]) dim_x(CORRIDOR - 100, str(CORRIDOR));
translate([600, TBL[3] + 80, 2]) dim_x(1200, str(BACKSTRIP));
}

access_rev();
