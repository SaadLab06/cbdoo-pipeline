// ============================================================
// CBDOO — TOP ROOM SHOWCASE (full frozen line, for Michal)
//
// Every box transcribed from scripts/toproom_3d_reference.py
// (design frozen 2026-08-18, line slid 1900 toward the far wall).
// Room frame:  u = across (0..4200)   v = along (0..8000, door at v=0)
//              z = up from the floor. Millimetres.
//
// Render (from repo root):
//   E:/OpenSCAD/openscad.exe -o png/TopRoom_3D_Overview.png  --imgsize=1600,1000 \
//     --colorscheme=Tomorrow --projection=p --camera=2100,4000,300,60,0,20,11500 \
//     3d/explainers/toproom_showcase.scad
//   ...CheckSeal:  --camera=950,5980,550,62,0,18,3800
//   ...Gantry:     --camera=2000,6950,600,60,0,15,5800
//   ...Belts:      --camera=2745,3700,450,62,0,30,6200
//   ...Plan:       --projection=o --camera=2100,4600,0,0,0,0,9200
// ============================================================
use <../engine/cbdoo_lib.scad>
$fn = 24;

// ---------------- frozen boxes (shifted coordinates) ----------------
ROOM_W = 4200;  ROOM_L = 8000;
BUF_A_U0 = 2130;  BUF_B_U0 = 2760;                 // buffer belts, 600 wide each
BUF_V0 = 2000;  BUF_V1 = 5450;                     // noses (discharge) at v 5450
BELT_TOP = 900;                                    // all three belts, top face
MAIN = [380, 5500, 3580, 5800];                    // main belt, NO side rails
SLOPE1 = [480, 5800, 730, 5940];                   // falls 900 -> 840 along +v
BAL  = [480, 5940, 730, 6190];                     // balance, pan top 840
SLOPE2 = [780, 5940, 860, 6190];                   // falls 840 -> 800 along +u
PAN  = [860, 5940, 1060, 6190];                    // sealer pan, top 800
FRC  = [1060, 5975, 1910, 6155];                   // FR-900 conveyor, top 800, nose u 1910
FRH  = [1060, 6155, 1760, 6405];                   // FR-900 head, z 800..1350
STAB = [1060, 5915, 1710, 5975];                   // side table, top 800
BKT  = [1900, 5935, 2100, 6195];                   // bucket, floor 660 / rim 780
TBL  = [185, 6420, 3815, 7670];                    // cell table: board 500, lattice 560
RAIL = [85, 7850, 3915, 7930];                     // X rail, z 1550..1630
YARM_U = 2000;  YARM_V0 = 6230;  YARM_V1 = 7930;   // Y arm z 1450..1510
YARM_Z0 = 1450;  YARM_Z1 = 1510;
SCAN = [605, 5650];                                // NT-90 QR over the stopped bag
NOTCH = [3750, 0, 4200, 2200];                     // WC corner
BAG = [130, 225, 18];                              // 20 g doypack lying flat (drawn 18 thick)

// the two chains that must hold (mirrors the python asserts)

module toproom_checks() {
    assert(900 > 840 && 840 > 800 && 800 >= 800 && 800 > 780, "height chain must fall");
    assert(22 * 165 == TBL[2] - TBL[0] && 5 * 250 == TBL[3] - TBL[1], "110 cells fit the table");
    assert(YARM_Z0 > 1350 + 90 && YARM_Z1 < 1550, "Y arm clears the head, passes under the rail");
    assert(ROOM_L - RAIL[3] == 70, "X rail 70 off the far wall");
}

module bar(x0, y0, z0, x1, y1, z1) translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);

// ================= ROOM =================
module room() {
    color([0.90, 0.90, 0.89]) bar(-80, -500, -60, 4700, 8080, 0);                 // floor slab
    color([0.87, 0.87, 0.86]) bar(-60, 0, 0, 0, 8000, 2200);                       // left wall
    color([0.87, 0.87, 0.86]) bar(-60, 8000, 0, 4280, 8060, 2200);                 // far wall
    color([0.84, 0.84, 0.83]) bar(NOTCH[0], NOTCH[1], 0, NOTCH[2], NOTCH[3], 2200); // WC corner
    color(C_GREEN()) bar(300, 0, 0, 900, 50, 4);                                   // door strip
    color([0.965, 0.97, 0.975]) bar(10, 10, 0, 4190, 1900, 2);                     // free strip
    floor_zone_xy(430, 1900, 2130, 5500);                                          // aisle outline
    translate([0, -260, 0]) dim_x(ROOM_W, "4200");
    translate([4450, 0, 0]) dim_y(ROOM_L, "8000");
}

// ================= BELTS =================
// belt running along +v: frame plates on the u sides, rollers at both v ends
module belt_v(u0, u1, v0, v1, rails = true, lanes = true) {
    color(C_ALU_D()) for (uu = [u0, u1 - 20]) bar(uu, v0, 800, uu + 20, v1, 910);      // frame
    color(C_STEEL()) for (vv = [v0 + 25, v1 - 25])                                     // end rollers
        translate([u0 + 15, vv, 860]) rotate([0, 90, 0]) cylinder(h = u1 - u0 - 30, r = 38);
    color(C_BELT()) bar(u0 + 20, v0 + 25, 892, u1 - 20, v1 - 25, 900);                 // top run
    color(C_BELT()) bar(u0 + 20, v0 + 25, 812, u1 - 20, v1 - 25, 820);                 // return run
    for (vv = [v0 + 100, (v0 + v1) / 2, v1 - 150]) for (uu = [u0, u1 - 40])
        translate([uu, vv, 0]) leg40(800);
    if (rails) color(C_STEEL()) for (uu = [u0 + 6, u1 - 14])                           // 40 side rails
        bar(uu, v0 + 30, 902, uu + 8, v1 - 60, 942);
    if (lanes) color(C_STEEL()) for (k = [1, 2])                                       // 3 lanes x 200
        bar(u0 + k * 200 - 2, v0 + 40, 902, u0 + k * 200 + 2, v1 - 60, 962);
    color(C_DARK()) bar(u1 + 4, v1 - 420, 650, u1 + 90, v1 - 280, 770);                // drive motor
    color(C_YEL()) translate([u1 - 6, v1 - 340, 860]) rotate([0, 90, 0]) cylinder(h = 24, r = 52);
}
// belt running along +u (the main belt) — no rails
module belt_u(u0, v0, u1, v1) {
    color(C_ALU_D()) for (vv = [v0, v1 - 20]) bar(u0, vv, 800, u1, vv + 20, 910);
    color(C_STEEL()) for (uu = [u0 + 25, u1 - 25])
        translate([uu, v0 + 15, 860]) rotate([-90, 0, 0]) cylinder(h = v1 - v0 - 30, r = 38);
    color(C_BELT()) bar(u0 + 25, v0 + 20, 892, u1 - 25, v1 - 20, 900);
    color(C_BELT()) bar(u0 + 25, v0 + 20, 812, u1 - 25, v1 - 20, 820);
    for (uu = [u0 + 120, 1600, 2600, u1 - 160]) for (vv = [v0, v1 - 40])
        translate([uu, vv, 0]) leg40(800);
    color(C_DARK()) bar(u1 - 170, v1 + 4, 650, u1 - 30, v1 + 90, 770);        // drive at the far end, clear of slope 1
    color(C_YEL()) translate([u1 - 100, v1 - 6, 860]) rotate([-90, 0, 0]) cylinder(h = 24, r = 52);
}

// ================= PUSHERS (24 V rod actuators) =================
// body box + rod + push bar; dir = [du,dv] unit push direction
module pusher(b, rod_len, bar_w, bar_h, dir, tbd = false) {   // b = [u0,v0,z0,u1,v1,z1]
    c = tbd ? C_AMBER() : [0.30, 0.32, 0.36];
    color(c) bar(b[0], b[1], b[2], b[3], b[4], b[5]);
    zc = (b[2] + b[5]) / 2;
    tip = dir[0] > 0 ? [b[3], (b[1] + b[4]) / 2] : [(b[0] + b[3]) / 2, b[4]];   // +u or +v
    color([0.86, 0.87, 0.89]) translate([tip[0], tip[1], zc])
        rotate(dir[0] > 0 ? [0, 90, 0] : [-90, 0, 0]) cylinder(h = rod_len, r = 7);
    bp = [tip[0] + dir[0] * rod_len, tip[1] + dir[1] * rod_len];
    color(C_STEEL()) if (dir[1] > 0) bar(bp[0] - bar_w/2, bp[1], zc - bar_h/2, bp[0] + bar_w/2, bp[1] + 14, zc + bar_h/2);
                     else            bar(bp[0], bp[1] - bar_w/2, zc - bar_h/2, bp[0] + 14, bp[1] + bar_w/2, zc + bar_h/2);
}

// ================= CHECK + SEAL CLUSTER =================
module slope1() color(C_WHITE()) {                            // printed PETG, falls -60 along +v
    translate([SLOPE1[0], SLOPE1[1], 0]) rotate([0, 0, 0])
    for (side = [0, 1]) bar(side * (SLOPE1[2] - SLOPE1[0] - 12), 0, 838, side * (SLOPE1[2] - SLOPE1[0] - 12) + 12, 140, 918);
    translate([SLOPE1[0], SLOPE1[1], 0]) rotate([90, 0, 90]) linear_extrude(SLOPE1[2] - SLOPE1[0])
        polygon([[0, 900], [140, 840], [140, 825], [0, 885]]);
}
module slope2() color(C_WHITE()) {                            // falls -40 along +u
    for (side = [0, 1]) bar(SLOPE2[0], SLOPE2[1] + side * (SLOPE2[3] - SLOPE2[1] - 12), 798,
                            SLOPE2[2], SLOPE2[1] + side * (SLOPE2[3] - SLOPE2[1] - 12) + 12, 878);
    translate([SLOPE2[0], SLOPE2[1], 0]) rotate([90, 0, 0]) translate([0, 0, -(SLOPE2[3] - SLOPE2[1])])
        linear_extrude(SLOPE2[3] - SLOPE2[1]) polygon([[0, 840], [80, 800], [80, 785], [0, 825]]);
}
module balance() {                                            // XY-2C 0.01 g, pan top 840
    color([0.62, 0.64, 0.67]) bar(520, 5980, 0, 690, 6150, 753);       // own stand, no belt contact
    translate([520, 5960, 753]) precision_scale();                      // pan lands at 840
}
module sealer_pan() {
    color(C_STEEL()) bar(PAN[0], PAN[1], 790, PAN[2], PAN[3], 800);
    color(C_WHITE()) for (vv = [PAN[1] + 4, PAN[3] - 16])               // printed L/R guides
        bar(PAN[0] + 10, vv, 800, PAN[2], vv + 12, 850);
    color([0.62, 0.64, 0.67]) for (uu = [PAN[0] + 10, PAN[2] - 50])     // pan legs
        bar(uu, PAN[1] + 60, 0, uu + 40, PAN[1] + 100, 790);
}
module fr900() {
    // conveyor: legs under the body only — the nose overhangs the parked bucket
    for (uu = [1100, 1650]) for (vv = [FRC[1], FRC[3] - 40]) translate([uu, vv, 0]) leg40(680);
    color(C_ALU_D()) bar(FRC[0], FRC[1], 680, FRC[2] - 30, FRC[3], 792);
    color(C_ALU_D()) bar(FRC[2] - 30, FRC[1], 782, FRC[2], FRC[3], 792);            // tapered nose, clears the bucket rim
    color([0.93, 0.93, 0.90]) bar(FRC[0] + 5, 5995, 792, FRC[2], 6095, 800);        // PTFE belt ~100
    color(C_STEEL()) translate([FRC[2] - 8, FRC[1] + 5, 792]) rotate([-90, 0, 0]) cylinder(h = FRC[3] - FRC[1] - 10, r = 8);  // nose roller
    // sealing head (owned FR-900), horizontal, on the table side
    color([0.72, 0.10, 0.10]) bar(FRH[0], FRH[1], 800, FRH[2], FRH[3], 1350);
    color([0.20, 0.20, 0.22]) bar(FRH[0] + 10, FRH[1] - 4, 805, FRH[2] - 10, FRH[1] + 4, 840);   // band slot
    color(C_DARK()) bar(FRH[2], 6200, 950, FRH[2] + 14, 6360, 1150);                 // control panel
    color(C_WHITE()) for (i = [0 : 1]) translate([FRH[2] + 16, 6240 + i * 70, 1100]) rotate([0, 90, 0]) cylinder(h = 6, r = 16);
    color(C_RED()) translate([FRH[2] + 16, 6310, 1000]) rotate([0, 90, 0]) cylinder(h = 10, r = 13);   // e-stop
    color(C_WHITE()) translate([FRH[0] + 120, FRH[1] - 1, 1200]) rotate([90, 0, 0]) linear_extrude(2) text("FR-900", size = 70);
    // side table supporting the bag body on the aisle side
    color(C_GREY()) bar(STAB[0], STAB[1], 770, STAB[2], STAB[3], 800);
    color(C_ALU_D()) for (uu = [STAB[0] + 20, STAB[2] - 60]) bar(uu, STAB[1] + 10, 0, uu + 40, STAB[1] + 50, 770);
}
module qr_scanner() {                                          // NT-90 over the stop point
    color(C_ALU_D()) bar(820, 5860, 0, 860, 5900, 1300);                             // mast (free floor)
    color(C_ALU_D()) hull() { bar(825, 5865, 1240, 855, 5895, 1290); bar(SCAN[0] - 20, SCAN[1] - 20, 1240, SCAN[0] + 20, SCAN[1] + 20, 1290); }
    color(C_DARK()) bar(SCAN[0] - 40, SCAN[1] - 40, 1150, SCAN[0] + 40, SCAN[1] + 40, 1250);
    color([0.30, 0.60, 0.95]) translate([SCAN[0], SCAN[1], 1140]) cylinder(h = 12, r = 18);
    color([1, 0.25, 0.25, 0.30]) translate([SCAN[0], SCAN[1], 920]) cylinder(h = 222, r1 = 46, r2 = 9);   // read beam
}

// ================= GANTRY + CELLS =================
module gantry() {
    // X rail on 80x80 floor legs, 70 mm off the far wall
    color(C_ALU()) for (uu = [RAIL[0], RAIL[2] - 80]) { bar(uu, RAIL[1], 0, uu + 80, RAIL[3], 1550);
        color(C_STEEL()) bar(uu - 30, RAIL[1] - 30, 0, uu + 110, RAIL[3] + 30, 14); }
    color(C_DARK()) bar(RAIL[0], RAIL[1], 1550, RAIL[2], RAIL[3], 1630);
    color(C_DARK()) translate([RAIL[2], (RAIL[1] + RAIL[3]) / 2, 1590]) rotate([0, 90, 0]) cylinder(h = 90, r = 30);  // X motor
    // X carriage at the park column
    color(C_ALU()) bar(YARM_U - 80, RAIL[1] - 10, 1640, YARM_U + 80, RAIL[3] + 10, 1662);
    color(C_ALU()) for (vv = [RAIL[1] - 24, RAIL[3]]) bar(YARM_U - 80, vv, 1540, YARM_U + 80, vv + 24, 1662);
    color(C_ALU()) bar(YARM_U - 35, RAIL[1] - 24, 1500, YARM_U + 35, RAIL[1], 1662); // drop bracket, entry side
    color(C_ALU()) bar(YARM_U - 35, RAIL[1] - 24, YARM_Z1, YARM_U + 35, RAIL[3], YARM_Z1 + 38);  // plate on the arm, ducks under the rail
    // Y arm, cantilever toward the entry, passes 40 under the rail
    color(C_DARK()) bar(YARM_U - 25, YARM_V0, YARM_Z0, YARM_U + 25, YARM_V1, YARM_Z1);
    color(C_DARK()) translate([YARM_U, YARM_V0, (YARM_Z0 + YARM_Z1) / 2]) rotate([90, 0, 0]) cylinder(h = 40, r = 26);  // Y motor
    // Y carriage at park (bucket under the nose), yoke 700 down x 270 forward
    color(C_ALU()) bar(YARM_U - 50, 6300, YARM_Z1, YARM_U + 50, 6430, YARM_Z1 + 50);
    color(C_ALU()) for (uu = [YARM_U - 45, YARM_U + 25]) bar(uu, 6300, YARM_Z0 - 8, uu + 20, 6430, YARM_Z1);
    color(C_ALU()) bar(YARM_U - 15, 6350, 790, YARM_U + 15, 6380, YARM_Z0);          // drop rod
    color(C_ALU()) bar(YARM_U - 15, 6210, 790, YARM_U + 15, 6380, 820);              // reach forward
    color(C_ALU()) bar(BKT[0] - 20, 6195, 790, BKT[2] + 20, 6215, 820);              // cross bar behind the bucket
    color(C_ALU()) bar(BKT[2], 6045, 740, BKT[2] + 20, 6215, 800);                   // hanger on the free side only (nose owns the other)
    color(C_ALU()) bar(YARM_U - 20, 6195, 740, YARM_U + 20, 6215, 800);              // back stub onto the wall
    color(C_STEEL()) translate([BKT[2], 6065, 780]) rotate([0, 90, 0]) cylinder(h = 24, r = 9);  // pivot pin
    color([0.2, 0.2, 0.2]) translate([BKT[2] + 20, 6065, 780]) rotate([0, 90, 0]) cylinder(h = 34, r = 15);   // tip servo
    // bucket: PP box, floor 660 / rim 780
    color([0.55, 0.63, 0.74]) difference() {
        bar(BKT[0], BKT[1], 660, BKT[2], BKT[3], 780);
        bar(BKT[0] + 6, BKT[1] + 6, 678, BKT[2] - 6, BKT[3] - 6, 790);
    }
    translate([BKT[0] + 35, BKT[1] + 20, 678]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.45, 0.30, 0.60]);
}
module cell_table() {
    for (uu = [TBL[0], (TBL[0] + TBL[2]) / 2 - 20, TBL[2] - 40]) for (vv = [TBL[1], TBL[3] - 40])
        translate([uu, vv, 0]) leg40(470);
    color([0.90, 0.88, 0.82]) bar(TBL[0], TBL[1], 470, TBL[2], TBL[3], 500);          // board top 500
    color([0.86, 0.93, 0.90]) {                                                        // 60 mm cell lattice
        for (c = [0 : 22]) bar(TBL[0] + c * 165 - 2, TBL[1], 500, TBL[0] + c * 165 + 2, TBL[3], 560);
        for (r = [0 : 5])  bar(TBL[0], TBL[1] + r * 250 - 2, 500, TBL[2], TBL[1] + r * 250 + 2, 560);
    }
    for (fc = [[0,0],[1,0],[2,0],[3,0],[4,0],[0,1],[1,1],[2,1],[0,2]])                 // first sealed bags placed
        translate([TBL[0] + fc[0] * 165 + 18, TBL[1] + fc[1] * 250 + 13, 500])
            doypack_flat(BAG[0], BAG[1], BAG[2], fc[0] % 2 == 0 ? [0.20, 0.60, 0.30] : [0.45, 0.30, 0.60]);
}

// ================= FURNITURE =================
module cabinet() {                                             // electrical box on the left wall
    color([0.80, 0.81, 0.82]) bar(0, 3700, 0, 120, 4300, 1200);
    color([0.73, 0.74, 0.76]) bar(120, 3710, 10, 126, 4290, 1190);
    leds = [C_GREEN(), C_AMBER(), C_RED()];
    for (i = [0 : 2]) color(leds[i]) translate([127, 3760 + i * 80, 1100]) rotate([0, 90, 0]) cylinder(h = 5, r = 12);
}
module pc_desk() {
    for (uu = [30, 390]) for (vv = [3050, 3510]) translate([uu, vv, 0]) leg40(725);
    color(C_GREY()) bar(30, 3050, 725, 430, 3550, 750);
    translate([230, 3300, 750]) rotate([0, 0, 90]) tablet_kiosk();
    color(C_DARK()) bar(60, 3090, 0, 200, 3450, 380);          // PC tower under the desk
}
module tote_stand() {
    color(C_ALU_D()) for (uu = [1500, 1760]) for (vv = [1960, 2220]) bar(uu, vv, 0, uu + 40, vv + 40, 880);
    color(C_GREY()) bar(1500, 1960, 880, 1800, 2260, 900);
    color([0.30, 0.45, 0.65]) difference() {                    // tote of filled open bags
        bar(1460, 1945, 900, 1840, 2275, 1120);
        bar(1475, 1960, 915, 1825, 2260, 1130);
    }
    translate([1520, 1990, 915]) doypack_flat(BAG[0], BAG[1], 40, [0.20, 0.60, 0.30]);
    translate([1665, 2010, 915]) doypack_flat(BAG[0], BAG[1], 40, [0.45, 0.30, 0.60]);
}

// ================= BAGS IN FLIGHT =================
module belt_load(u0, lanes, rows = 13) {                        // flat bags, mouth toward +v
    lane_x = [u0 + 35, u0 + 235, u0 + 435];
    cols = [[0.20, 0.60, 0.30], [0.45, 0.30, 0.60], [0.85, 0.55, 0.15]];
    for (ln = [0 : lanes - 1]) for (i = [0 : rows - 1])
        translate([lane_x[ln], 2060 + i * 258, BELT_TOP]) doypack_flat(BAG[0], BAG[1], BAG[2], cols[ln]);
}

// ================= SCENE =================
// wrapped in a module so 3d/explainers/toproom_full.scad can compose it with zone E.
module toproom_line(with_shell = true) {
toproom_checks();
if (with_shell) room();
belt_v(BUF_A_U0, BUF_A_U0 + 600, BUF_V0, BUF_V1);               // buffer belt A
belt_v(BUF_B_U0, BUF_B_U0 + 600, BUF_V0, BUF_V1);               // buffer belt B
belt_u(MAIN[0], MAIN[1], MAIN[2], MAIN[3]);                      // main belt
belt_load(BUF_A_U0, 3);                                          // A fully loaded: 39
belt_load(BUF_B_U0, 2);                                          // B mid-load: 26
for (uc = [SCAN[0], 1500, 2430, 3060])                           // bags crossing the main belt
    translate([uc - 65, 5552, BELT_TOP]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.20, 0.60, 0.30]);
slope1(); slope2(); balance(); sealer_pan(); fr900(); qr_scanner();
translate([540, 5950, 840]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.85, 0.55, 0.15]);   // on the balance
translate([925, 5945, 800]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.45, 0.30, 0.60]);   // on the pan
translate([1290, 5945, 800]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.20, 0.60, 0.30]);  // in the sealer

// pushers: P1 +v off the main belt, P3 +u off the balance, P4 +u feed, P5 +v mouth depth
pusher([530, 5040, 890, 680, 5490, 940], 45, 150, 40, [0, 1]);                  // P1
color([0.62, 0.64, 0.67]) bar(560, 5060, 0, 650, 5150, 890);                    // P1 stand (in the aisle, as frozen)
pusher([30, 5990, 845, 480, 6140, 880], 40, 150, 35, [1, 0]);                   // P3
color([0.62, 0.64, 0.67]) for (uu = [60, 380]) bar(uu, 6030, 0, uu + 60, 6110, 845);
pusher([660, 6200, 800, 910, 6250, 900], 8, 40, 90, [1, 0], tbd = true);        // P4 (bracket TBD)
color(C_AMBER()) bar(740, 6205, 0, 830, 6245, 800);
pusher([925, 5620, 960, 1055, 5870, 1040], 12, 120, 70, [0, 1], tbd = true);    // P5 hangs over the main belt
color(C_STEEL()) bar(975, 5882, 830, 1005, 5896, 970);                          // P5 finger down to the bag mouth
color(C_AMBER()) { bar(1060, 5840, 0, 1100, 5880, 1080); bar(1000, 5840, 1040, 1100, 5880, 1080); }   // TBD side bracket

gantry(); cell_table(); cabinet(); pc_desk(); tote_stand();
translate([1650, 1700, 0]) operator(180);                        // worker loading at the tote

for (b = [[1, 600, 1000], [2, 1250, 1650], [3, 1750, 3600], [4, 240, 5330], [5, 300, 6270], [6, 2600, 6290]])
    translate([b[1], b[2], 2]) step_badge(b[0]);
}

toproom_line();
