// CBDOO - SEALING -> FINAL BIN, omnidirectional matrix table concept
// cbdoo-pipeline, 2026-08-08.  All units mm.  Flow runs +X.
//
// Per Saad's sketch: the belt runs ALONG the back edge of the bin table,
// and there are SEVERAL drop points on it, not one.  A paddle at each drop
// point pushes the bag off the belt into whatever bin is parked below it.
// So the bin only ever drives to its NEAREST drop point, never the whole
// length of the table.
//
// Bin numbers are canonical, from 3d/engine/params.json (B4 rev G).
// Cell size is ASSUMED - no omni-table vendor publishes it.

$fn = 24;

/* ---------------- bin (canonical) ---------------- */
BIN_W = 150;      // across the flow
BIN_D = 200;      // into the table
BIN_H = 118;
WALL  = 4;

/* ---------------- table ---------------- */
TBL_L   = 4200;   // 4900 free in the south row after B3, 700 held back
                  // margin held back for an unknown vendor cell size
TBL_D   = 1100;   // 100 wall + 800 north row + 900 walkway + 1100 = 3000
TBL_TOP = 700;    // top of the wheels
DECK    = 400;    // cellumation FAQ: 300 for cells + ~100 for cabling
CELL    = 130;    // hex across flats - ASSUMED, ask the vendor

PX   = 175;       // 150 bin + 25 clear
PY   = 222;       // 200 bin + 22 clear (bins pass THROUGH empty slots,
                  // never between two parked neighbours)
COLS = 24;
ROWS = 5;
X0   = 12;
Y0   = 10;

/* ---------------- belt along the back edge ---------------- */
BELT_TOP = 950;
BELT_W   = 140;
BELT_Y0  = 1050;   // sits on the table's back rail and OVERHANGS the back bin
                  // row by 50 mm, so a pushed bag falls inside the bin
BELT_X0  = -690;
BELT_X1  = TBL_L;

DROPS   = 6;                       // drop points spread along the belt
DROP_SP = TBL_L / DROPS;           // 560 mm apart
DROP_X0 = DROP_SP / 2;             // first at 280

SEAL_L = 810; SEAL_D = 370; SEAL_H = 680;   // verified FR-900V envelope
SEAL_X = -1560;
STAND  = 430;

/* ---------------- colours (few, per the drawing rules) ---------------- */
C_STEEL = [0.74, 0.74, 0.76];
C_DECK  = [0.30, 0.31, 0.33];
C_CELL  = [0.58, 0.59, 0.61];
C_BIN   = [0.86, 0.86, 0.87];
C_DONE  = [0.46, 0.47, 0.49];
C_HOT   = [0.66, 0.14, 0.11];   // the one accent


module bin(col = C_BIN) {
    color(col) difference() {
        cube([BIN_W, BIN_D, BIN_H]);
        translate([WALL, WALL, WALL])
            cube([BIN_W - 2*WALL, BIN_D - 2*WALL, BIN_H]);
    }
}

// the wheel matrix, drawn as the hex cell pattern it actually is
module hexdeck() {
    R  = CELL / sqrt(3);
    py = 1.5 * R;
    nx = floor(TBL_L / CELL);
    ny = floor(TBL_D / py);
    for (j = [0 : ny - 1])
        for (i = [0 : nx - 1])
            translate([CELL/2 + i*CELL + (j % 2) * CELL/2, R + j*py, 0])
                cylinder(r = R - 3, h = 9, $fn = 6);
}

module table() {
    color(C_DECK)
        translate([0, 0, TBL_TOP - DECK]) cube([TBL_L, TBL_D, DECK - 9]);
    color(C_CELL)
        translate([0, 0, TBL_TOP - 9]) hexdeck();
    for (x = [60, TBL_L - 120])
        for (y = [60, TBL_D - 120])
            color(C_STEEL) translate([x, y, 0])
                cube([60, 60, TBL_TOP - DECK]);
}

module belt() {
    color(C_STEEL)
        translate([BELT_X0, BELT_Y0, BELT_TOP - 60])
            cube([BELT_X1 - BELT_X0, BELT_W, 60]);
    // legs only where the belt is off the table
    for (x = [BELT_X0 + 60, -180])
        color(C_STEEL) translate([x, BELT_Y0 + 50, 0])
            cube([40, 40, BELT_TOP - 60]);
    // back guide - the bag is limp, it needs a wall to push against
    color(C_STEEL) translate([BELT_X0, BELT_Y0 + BELT_W - 6, BELT_TOP])
        cube([BELT_X1 - BELT_X0, 6, 55]);
}

// one paddle per drop point: pushes the bag off the front of the belt
module paddles() {
    for (i = [0 : DROPS - 1]) {
        x = DROP_X0 + i * DROP_SP;
        color(C_HOT) translate([x - 55, BELT_Y0 + BELT_W - 30, BELT_TOP])
            cube([110, 24, 60]);
        color(C_HOT) translate([x - 4, BELT_Y0 + BELT_W + 6, BELT_TOP + 10])
            cube([8, 90, 30]);
    }
}

module sealer() {
    color(C_STEEL)
        translate([SEAL_X, BELT_Y0 - 90, 0])
            cube([SEAL_L, SEAL_D, STAND]);
    color(C_DECK)
        translate([SEAL_X, BELT_Y0 - 90, STAND])
            cube([SEAL_L, SEAL_D, SEAL_H - 260]);
    color(C_HOT)   // the sealing band arch
        translate([SEAL_X + 180, BELT_Y0 - 100, STAND + SEAL_H - 260])
            cube([420, SEAL_D + 20, 90]);
}

/* ---------------- the scene ---------------- */

table();
belt();
paddles();
sealer();

// the parked matrix, with two slots left empty so bins can shuffle
for (c = [0 : COLS - 1])
    for (r = [0 : ROWS - 1])
        if (((c*1 + r*1) % 4) != 0)             // 90 bins, 30 slots left empty
            translate([X0 + c*PX, Y0 + r*PY, TBL_TOP]) bin();

// the bin that has driven up under drop point 2, waiting for its bag
translate([X0 + 8*PX, Y0 + (ROWS-1)*PY, TBL_TOP]) bin(C_HOT);

// a completed bin, driven to the front edge for the operator to lift off
translate([TBL_L - 620, -250, TBL_TOP]) bin(C_DONE);
