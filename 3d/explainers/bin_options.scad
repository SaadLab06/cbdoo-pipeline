// CBDOO - SEALING -> FINAL BIN, the two DIY options
// cbdoo-pipeline, 2026-08-08.  mm.  Flow +X.
//
//   openscad -D opt=1 ...   MOVING ROW  - 24 bins on one rail, 1 axis, needs wave picking
//   openscad -D opt=2 ...   MOVING BAG  - 110 static top-open bins, a 2-axis carriage
//
// Both are driven by the same idea: the QR is read upstream, so the machine
// knows the destination ~8-20 s before the bag lands and pre-positions.

opt = 1;
$fn = 24;

/* ---- bin, canonical from 3d/engine/params.json ---- */
BIN_W = 150; BIN_D = 200; BIN_H = 118; WALL = 4;

/* ---- shared heights ---- */
TOP      = 700;    // top of the bin support surface
BELT_TOP = 950;
BELT_W   = 140;

/* ---- option 1: moving row ---- */
O1_N     = 24;
O1_PX    = 175;
O1_DROPS = 6;
O1_ROW   = 12 + (O1_N - 1) * O1_PX + BIN_W;   // 4187
O1_SP    = O1_ROW / O1_DROPS;                 // 698
O1_SHIFT = O1_SP / 2;                         // 349 worst case
O1_RAIL  = O1_ROW + 2 * O1_SHIFT;             // 4885
O1_BINY  = 100;                               // bin row front edge
O1_BELTY = 250;                               // belt overhangs the row by 50
O1_LANEY = -250;                              // gravity lane, front side
O1_NOW   = 150;                               // row drawn shifted, to show it moves

/* ---- option 2: moving bag ---- */
O2_COLS = 22; O2_ROWS = 5;
O2_PX   = 165; O2_PY = 215;
O2_X0   = 12;  O2_Y0 = 10;
O2_L    = O2_X0 + (O2_COLS - 1) * O2_PX + BIN_W;   // 3627
O2_D    = O2_Y0 + (O2_ROWS - 1) * O2_PY + BIN_D;   // 1070
O2_BELTY = O2_D + 20;
O2_BEAMZ = 1300;
O2_CARX  = 1500;   // carriage drawn mid-travel
O2_CARY  = 440;    // over row 3

/* ---- sealer, verified FR-900V envelope ---- */
SEAL_L = 810; SEAL_D = 370; SEAL_H = 680; STAND = 430;

/* ---- colours: greys + one accent ---- */
C_STEEL = [0.74,0.74,0.76];
C_DECK  = [0.30,0.31,0.33];
C_BIN   = [0.86,0.86,0.87];
C_DONE  = [0.46,0.47,0.49];
C_HOT   = [0.66,0.14,0.11];

module bin(col = C_BIN) {
    color(col) difference() {
        cube([BIN_W, BIN_D, BIN_H]);
        translate([WALL, WALL, WALL]) cube([BIN_W-2*WALL, BIN_D-2*WALL, BIN_H]);
    }
}

module belt(x0, x1, y0, top) {
    color(C_STEEL) translate([x0, y0, top-60]) cube([x1-x0, BELT_W, 60]);
    color(C_STEEL) translate([x0, y0+BELT_W-6, top]) cube([x1-x0, 6, 55]);
}

module sealer(y) {
    color(C_STEEL) translate([-1560, y, 0])          cube([SEAL_L, SEAL_D, STAND]);
    color(C_DECK)  translate([-1560, y, STAND])      cube([SEAL_L, SEAL_D, SEAL_H-260]);
    color(C_HOT)   translate([-1380, y-10, STAND+SEAL_H-260]) cube([420, SEAL_D+20, 90]);
}

module paddle(x, y) {                       // sweeps the bag off the belt
    color(C_HOT) translate([x-55, y+BELT_W-30, BELT_TOP]) cube([110, 24, 60]);
    color(C_HOT) translate([x-4,  y+BELT_W+6,  BELT_TOP+10]) cube([8, 90, 30]);
}

module legs(x0, x1, y0, y1, h) {
    for (x = [x0+40, x1-100]) for (y = [y0+40, y1-100])
        color(C_STEEL) translate([x, y, 0]) cube([60, 60, h]);
}

/* =================== OPTION 1 =================== */
module option1() {
    // static frame + the linear rail the row slides on
    color(C_DECK)  translate([0, O1_BINY-40, TOP-120]) cube([O1_RAIL, BIN_D+80, 80]);
    color(C_STEEL) translate([0, O1_BINY-40, TOP-40])  cube([O1_RAIL, BIN_D+80, 40]);
    legs(0, O1_RAIL, O1_BINY-40, O1_BINY+BIN_D+40, TOP-120);

    // the moving row: every bin travels together, max 349 mm
    for (i = [0 : O1_N-1])
        translate([12 + i*O1_PX + O1_NOW, O1_BINY, TOP])
            bin(i == 9 ? C_HOT : C_BIN);

    belt(-690, O1_RAIL, O1_BELTY, BELT_TOP);
    for (i = [0 : O1_DROPS-1]) paddle(O1_SHIFT + i*O1_SP, O1_BELTY);
    sealer(O1_BELTY - 90);

    // gravity lane for completed bins, no motor, tilted 3 deg
    color(C_STEEL) translate([600, O1_LANEY, TOP-60]) rotate([0,-1.5,0])
        cube([O1_RAIL-600, BIN_D, 30]);
    for (i = [0 : 14])
        color(C_DONE) translate([700 + i*260, O1_LANEY+10, TOP-25])
            rotate([90,0,0]) cylinder(r=14, h=BIN_D-20, center=false, $fn=12);
    legs(600, O1_RAIL, O1_LANEY, O1_LANEY+BIN_D, TOP-60);
    translate([1400, O1_LANEY, TOP-20]) bin(C_DONE);

    // the one pusher: shoves a finished bin off the row onto the lane
    color(C_HOT) translate([2100, O1_BINY+BIN_D+10, TOP+10]) cube([BIN_W, 40, 70]);
}

/* =================== OPTION 2 =================== */
module option2() {
    color(C_DECK)  translate([0, 0, TOP-100]) cube([O2_L, O2_D, 90]);
    color(C_STEEL) translate([0, 0, TOP-10])  cube([O2_L, O2_D, 10]);
    legs(0, O2_L, 0, O2_D, TOP-100);

    // 110 bins, static, top-open. No shuffle slots, so the pitch is tight.
    for (c = [0 : O2_COLS-1]) for (r = [0 : O2_ROWS-1])
        translate([O2_X0 + c*O2_PX, O2_Y0 + r*O2_PY, TOP])
            bin((c == 8 && r == 2) ? C_HOT : C_BIN);

    belt(-690, O2_L, O2_BELTY, BELT_TOP);
    sealer(O2_BELTY - 90);

    // X beam along the back + its posts
    for (x = [-40, O2_L-40])
        color(C_STEEL) translate([x, O2_BELTY+BELT_W+30, 0]) cube([80, 80, O2_BEAMZ]);
    color(C_STEEL) translate([-40, O2_BELTY+BELT_W+30, O2_BEAMZ]) cube([O2_L+80, 80, 60]);

    // X carriage, and the Y beam it cantilevers forward over the bins
    color(C_HOT) translate([O2_CARX-70, O2_BELTY+BELT_W+10, O2_BEAMZ-20])
        cube([140, 120, 100]);
    color(C_STEEL) translate([O2_CARX-30, 60, O2_BEAMZ+10]) cube([60, O2_BELTY+BELT_W-30, 50]);

    // chute carriage riding the Y beam, catching from the belt and dropping in
    color(C_HOT) translate([O2_CARX-55, O2_CARY-55, O2_BEAMZ-70]) cube([110, 110, 80]);
    color(C_HOT) hull() {
        translate([O2_CARX-70, O2_CARY-70, O2_BEAMZ-80]) cube([140, 140, 5]);
        translate([O2_CARX-45, O2_CARY-45, 880])         cube([90, 90, 5]);
    }
}

if (opt == 1) option1(); else option2();
