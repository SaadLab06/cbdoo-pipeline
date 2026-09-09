// ============================================================
// CBDOO -> TOP ROOM, SEAL-FIRST FLOW (v3, 2026-08-31 evening)
//
// Saad's operating model: the worker starts with the WHOLE batch ready.
// Order of operations is swapped vs the frozen line: he SEALS FIRST.
//
//   ONE worker visit (~12 min): tote -> FR-900 on a castor cart in the
//   aisle -> lay the SEALED bag flat on the buffer belts (84 slots).
//   The belts ARE the 80-bag bank he asked for.
//
//   Then the line runs unattended: buffer belts -> main belt -> QR#1
//   stop -> P1 -> slope 1 -> balance (weight check works the same on a
//   sealed bag) -> P3 -> slope 2 -> ACCUMULATION BELT -> photo-eye nose
//   -> bucket -> gantry -> cells. A bag failing the check goes to the
//   reject cell (rework = cut open, refill, reseal; rare).
//
// vs toproom_split.scad (v2): seal bay, FR-900 fixed station, tray
// carts, west chute and QR#2 are DELETED. Check cluster and main belt
// return to their FROZEN 2026-08-18 positions. The accumulation belt
// replaces the sealer pan + FR-900 conveyor in the SAME band
// (v 5940..6190, u 870..3560, top 800, flush frame): ~17 sealed bags
// queue flat at 150 pitch, and the photo-eye means they can never pile.
// Bucket park at (3680, 6065): frozen v band, east end of the belt.
//
// P4 and P5 stay dead. Open-mouth handling rules are moot: every bag on
// the line is already sealed.
//
// Room frame:  u = across (0..4200)   v = along (0..8000, door at v=0)
//              z = up from the floor. Millimetres.
//
// Render (from repo root):
//   E:/OpenSCAD/openscad.exe -o png/TopRoom_SealFirst_Overview.png --imgsize=1800,1150 \
//     --colorscheme=Tomorrow --projection=p --camera=2100,4000,300,60,0,20,11500 \
//     3d/explainers/toproom_sealfirst.scad
//   ...Plan:     --projection=o --camera=2100,4000,0,0,0,0,9200
//   ...SealCart: --camera=1250,2700,450,62,0,25,4600
//   ...CheckRun: --camera=1900,6000,500,60,0,15,6400
// ============================================================
use <../engine/cbdoo_lib.scad>
use <expedition_showcase.scad>
$fn = 24;

// ---------------- frozen boxes ----------------
ROOM_W = 4200;  ROOM_L = 8000;
BUF_A_U0 = 2130;  BUF_B_U0 = 2760;                 // buffer belts, 600 wide each
BUF_V0 = 2000;  BUF_V1 = 5450;                     // noses (discharge) at v 5450
BELT_TOP = 900;
MAIN = [380, 5500, 3580, 5800];                    // main belt, FULL frozen length, top 900
SCAN1 = [605, 5650];                               // QR#1 over the stopped bag (frozen)
P1B  = [530, 5040, 890, 680, 5490, 940];           // P1 body (frozen)
SLOPE1 = [480, 5800, 730, 5940];                   // falls 900 -> 840 (frozen)
BAL  = [480, 5940, 730, 6190];                     // balance, pan top 840 (frozen)
P3B  = [30, 5990, 845, 480, 6140, 880];            // P3 pushes +u (frozen)
SLOPE2 = [780, 5940, 860, 6190];                   // falls 840 -> 800 (frozen)
TBL  = [185, 6420, 3815, 7670];                    // cell table: board 500, lattice 560
RAIL = [85, 7850, 3915, 7930];                     // X rail, z 1550..1630
NOTCH = [3750, 0, 4200, 2200];                     // WC corner
BAG = [130, 225, 18];                              // 20 g doypack lying flat (drawn 18 thick)

// ---------------- v3 pieces ----------------
ACC  = [870, 5940, 3590, 6190];                    // accumulation belt, top 800, nose at u 3590
ACC_TOP = 800;
NOSE = 36;  NOSE_Z0 = 782;                         // tapered tongue: only 782..792, so it passes OVER the bucket rim
BKT  = [3580, 5935, 3780, 6195];                   // bucket at park, floor 660 / rim 780 (frozen v band)
YARM_U = 3680;  YARM_V0 = 6230;  YARM_V1 = 7930;   // Y arm at the park column
YARM_Z0 = 1450;  YARM_Z1 = 1510;
CART = [500, 2200, 1200, 3200];                    // mobile seal cart, 700 x 1000 top at 750, ON CASTORS:
                                                   // this is its PARK spot, he rolls it along the belts as he fills rows
MACH = [850, 430];                                 // real FR-900 footprint (conveyor 850 long x head+belt ~430 across)

ROWS = 14;  PITCH = 242;                           // 2 x 3 x 14 = 84 sealed bags banked on the belts
ACC_PITCH = 150;                                   // bags ride short-axis-forward on the acc belt

// ---------------- the chains that must hold ----------------
module sealfirst_checks() {
    assert(2 * 3 * ROWS >= 80, "bank on the buffer belts must be >= 80");
    assert((ROWS - 1) * PITCH + BAG[1] <= BUF_V1 - BUF_V0 - 50, "14 rows must fit the 3450 belt");
    assert(900 > 840 && 840 > ACC_TOP && ACC_TOP > 780, "fall chain: belt 900 -> balance 840 -> acc 800 -> rim 780");
    assert(SLOPE2[2] <= ACC[0], "slope 2 must land on the acc belt head");
    assert(floor((ACC[2] - ACC[0]) / ACC_PITCH) >= 15, "acc belt must queue at least 15 sealed bags");
    assert(ACC[3] < TBL[1], "acc belt must stay off the cell table edge");
    assert(MAIN[0] <= BUF_A_U0 && MAIN[2] >= BUF_B_U0 + 600, "main belt must span both buffer noses");
    assert(YARM_U + 80 <= RAIL[2], "park column must stay on the X rail");
    assert(660 > 560, "bucket floor must fly over the cell walls");
    // the frozen FR-900 rule: the nose OVERHANGS the parked bucket, it never stops short of it
    assert(ACC[2] >= BKT[0] + 6 + 4, "acc nose must reach past the bucket inner wall, or the bag flies a gap");
    assert(ACC[2] - BKT[0] <= 20, "acc nose must not reach so far the bag lands on the far bucket wall");
    assert(NOSE_Z0 > 780, "the tongue must pass ABOVE the bucket rim");
    assert(ACC[2] - NOSE >= BKT[0] - 40, "no full-height frame or leg may stand over the bucket");
    assert(CART[2] - CART[0] >= MACH[1] + 100 && CART[3] - CART[1] >= MACH[0] + 100, "cart must actually take the FR-900");
    assert(BUF_A_U0 - CART[2] >= 900, "walkway between the parked cart and belt A");
    assert(CART[0] - 430 >= 60, "cart clear of the PC desk column");
    assert(CART[2] <= 1460, "cart clear of the tote stand");
    assert(22 * 165 == TBL[2] - TBL[0] && 5 * 250 == TBL[3] - TBL[1], "110 cells fit the table");
    assert(YARM_Z1 < 1550, "Y arm passes under the rail");
    assert(ROOM_L - RAIL[3] == 70, "X rail 70 off the far wall");
}

module bar(x0, y0, z0, x1, y1, z1) translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);

// ================= ROOM =================
module room() {
    color([0.90, 0.90, 0.89]) bar(-80, -500, -60, 4700, 8080, 0);
    color([0.87, 0.87, 0.86]) bar(-60, 0, 0, 0, 8000, 2200);
    color([0.87, 0.87, 0.86]) bar(-60, 8000, 0, 4280, 8060, 2200);
    color([0.84, 0.84, 0.83]) bar(NOTCH[0], NOTCH[1], 0, NOTCH[2], NOTCH[3], 2200);
    color(C_GREEN()) bar(300, 0, 0, 900, 50, 4);                                   // door strip
    color([0.965, 0.97, 0.975]) bar(10, 10, 0, 4190, 1900, 2);                     // zone E strip
    floor_zone_xy(430, 1900, 2130, 5500);                                          // aisle outline
    translate([0, -260, 0]) dim_x(ROOM_W, "4200");
    translate([4450, 0, 0]) dim_y(ROOM_L, "8000");
}

// ================= BELTS =================
module belt_v(u0, u1, v0, v1) {
    color(C_ALU_D()) for (uu = [u0, u1 - 20]) bar(uu, v0, 800, uu + 20, v1, 910);
    color(C_STEEL()) for (vv = [v0 + 25, v1 - 25])
        translate([u0 + 15, vv, 860]) rotate([0, 90, 0]) cylinder(h = u1 - u0 - 30, r = 38);
    color(C_BELT()) bar(u0 + 20, v0 + 25, 892, u1 - 20, v1 - 25, 900);
    color(C_BELT()) bar(u0 + 20, v0 + 25, 812, u1 - 20, v1 - 25, 820);
    for (vv = [v0 + 100, (v0 + v1) / 2, v1 - 150]) for (uu = [u0, u1 - 40])
        translate([uu, vv, 0]) leg40(800);
    color(C_STEEL()) for (uu = [u0 + 6, u1 - 14]) bar(uu, v0 + 30, 902, uu + 8, v1 - 60, 942);
    color(C_STEEL()) for (k = [1, 2]) bar(u0 + k * 200 - 2, v0 + 40, 902, u0 + k * 200 + 2, v1 - 60, 962);
    color(C_DARK()) bar(u1 + 4, v1 - 420, 650, u1 + 90, v1 - 280, 770);
    color(C_YEL()) translate([u1 - 6, v1 - 340, 860]) rotate([0, 90, 0]) cylinder(h = 24, r = 52);
}
module belt_u(u0, v0, u1, v1) {                                // the main belt, top 900, no rails
    color(C_ALU_D()) for (vv = [v0, v1 - 20]) bar(u0, vv, 800, u1, vv + 20, 910);
    color(C_STEEL()) for (uu = [u0 + 25, u1 - 25])
        translate([uu, v0 + 15, 860]) rotate([-90, 0, 0]) cylinder(h = v1 - v0 - 30, r = 38);
    color(C_BELT()) bar(u0 + 25, v0 + 20, 892, u1 - 25, v1 - 20, 900);
    color(C_BELT()) bar(u0 + 25, v0 + 20, 812, u1 - 25, v1 - 20, 820);
    for (uu = [u0 + 120, (u0 + u1) / 2, u1 - 160]) for (vv = [v0, v1 - 40])
        translate([uu, vv, 0]) leg40(800);
    color(C_DARK()) bar(u1 - 170, v1 + 4, 650, u1 - 30, v1 + 90, 770);
    color(C_YEL()) translate([u1 - 100, v1 - 6, 860]) rotate([-90, 0, 0]) cylinder(h = 24, r = 52);
}
// accumulation belt: top 800, FLUSH frame (225 bags overhang the 250 band
// edges slightly), drive on the NORTH side (the south strip holds the eye),
// photo-eye at the nose: the belt only steps when the bucket is ready.
module acc_belt() {
    fu = ACC[2] - NOSE;                                                              // full-height frame stops here
    color(C_ALU_D()) for (vv = [ACC[1], ACC[3] - 20]) {
        bar(ACC[0], vv, 700, fu, vv + 20, 792);                                      // frame
        bar(fu, vv, NOSE_Z0, ACC[2], vv + 20, 792);                                  // tongue, only 10 thick
    }
    color(C_STEEL()) translate([ACC[0] + 25, ACC[1] + 15, 770])                      // tail roller
        rotate([-90, 0, 0]) cylinder(h = ACC[3] - ACC[1] - 30, r = 28);
    color(C_STEEL()) translate([ACC[2] - 8, ACC[1] + 15, 789])                       // small nose roller in the tongue
        rotate([-90, 0, 0]) cylinder(h = ACC[3] - ACC[1] - 30, r = 6);
    color(C_BELT()) bar(ACC[0] + 25, ACC[1] + 20, 792, ACC[2] - 8, ACC[3] - 20, ACC_TOP);
    color(C_BELT()) bar(ACC[0] + 25, ACC[1] + 20, 712, fu, ACC[3] - 20, 720);
    for (uu = [ACC[0] + 120, (ACC[0] + fu) / 2, fu - 200]) for (vv = [ACC[1], ACC[3] - 40])
        translate([uu, vv, 0]) leg40(700);                                           // NOTHING under the tongue
    color(C_DARK()) bar(fu - 190, ACC[3] + 4, 550, fu - 50, ACC[3] + 90, 670);       // drive, north side
    color(C_YEL()) translate([fu - 120, ACC[3] + 6, 770]) rotate([-90, 0, 0]) cylinder(h = 24, r = 52);
    color(C_DARK()) bar(fu - 60, ACC[1] - 34, 780, fu - 20, ACC[1], 840);            // photo-eye before the nose
    color([1, 0.25, 0.25, 0.35]) translate([fu - 40, ACC[1], 810])
        rotate([-90, 0, 0]) cylinder(h = ACC[3] - ACC[1], r = 5);
}

// ================= PUSHERS =================
module pusher(b, rod_len, bar_w, bar_h, dir) {                 // dir = [du,dv], +u or +v
    color([0.30, 0.32, 0.36]) bar(b[0], b[1], b[2], b[3], b[4], b[5]);
    zc = (b[2] + b[5]) / 2;
    tip = dir[0] > 0 ? [b[3], (b[1] + b[4]) / 2] : [(b[0] + b[3]) / 2, b[4]];
    color([0.86, 0.87, 0.89]) translate([tip[0], tip[1], zc])
        rotate(dir[0] > 0 ? [0, 90, 0] : [-90, 0, 0]) cylinder(h = rod_len, r = 7);
    bp = [tip[0] + dir[0] * rod_len, tip[1] + dir[1] * rod_len];
    color(C_STEEL()) if (dir[1] > 0) bar(bp[0] - bar_w/2, bp[1], zc - bar_h/2, bp[0] + bar_w/2, bp[1] + 14, zc + bar_h/2);
                     else            bar(bp[0], bp[1] - bar_w/2, zc - bar_h/2, bp[0] + 14, bp[1] + bar_w/2, zc + bar_h/2);
}

// ================= CHECK CLUSTER (all frozen positions) =================
module slope1() color(C_WHITE()) {
    for (side = [0, 1]) bar(SLOPE1[0] + side * (SLOPE1[2] - SLOPE1[0] - 12), SLOPE1[1], 838,
                            SLOPE1[0] + side * (SLOPE1[2] - SLOPE1[0] - 12) + 12, SLOPE1[1] + 140, 918);
    translate([SLOPE1[0], SLOPE1[1], 0]) rotate([90, 0, 90]) linear_extrude(SLOPE1[2] - SLOPE1[0])
        polygon([[0, 900], [140, 840], [140, 825], [0, 885]]);
}
module slope2() color(C_WHITE()) {                             // falls 840 -> 800 onto the acc belt head
    for (side = [0, 1]) bar(SLOPE2[0], SLOPE2[1] + side * (SLOPE2[3] - SLOPE2[1] - 12), 798,
                            SLOPE2[2], SLOPE2[1] + side * (SLOPE2[3] - SLOPE2[1] - 12) + 12, 878);
    translate([SLOPE2[0], SLOPE2[1], 0]) rotate([90, 0, 0]) translate([0, 0, -(SLOPE2[3] - SLOPE2[1])])
        linear_extrude(SLOPE2[3] - SLOPE2[1]) polygon([[0, 840], [80, 800], [80, 785], [0, 825]]);
}
module balance() {
    color([0.62, 0.64, 0.67]) bar(520, 5980, 0, 690, 6150, 753);
    translate([520, 5960, 753]) precision_scale();                                 // pan lands at 840
}
module qr_unit(mu, mv, cu, cv, bag_z) {
    color(C_ALU_D()) bar(mu, mv, 0, mu + 40, mv + 40, 1300);
    color(C_ALU_D()) hull() { bar(mu + 5, mv + 5, 1240, mu + 35, mv + 35, 1290);
                              bar(cu - 20, cv - 20, 1240, cu + 20, cv + 20, 1290); }
    color(C_DARK()) bar(cu - 40, cv - 40, 1150, cu + 40, cv + 40, 1250);
    color([0.30, 0.60, 0.95]) translate([cu, cv, 1140]) cylinder(h = 12, r = 18);
    color([1, 0.25, 0.25, 0.30]) translate([cu, cv, bag_z + 20]) cylinder(h = 1120 - bag_z, r1 = 46, r2 = 9);
}

// ================= MOBILE SEAL CART (new) =================
module seal_cart() {
    color(C_ALU_D()) for (uu = [CART[0] + 15, CART[2] - 55]) for (vv = [CART[1] + 15, CART[3] - 55])
        { bar(uu, vv, 90, uu + 40, vv + 40, 730); translate([uu + 20, vv + 20, 45]) sphere(r = 42); }
    color(C_GREY()) bar(CART[0], CART[1], 730, CART[2], CART[3], 750);             // worktop 750
    color(C_GREY()) bar(CART[0] + 10, CART[1] + 10, 280, CART[2] - 10, CART[3] - 10, 300);   // lower shelf
    color([0.30, 0.45, 0.65]) difference() {                                       // tote of open bags below
        bar(CART[0] + 60, CART[1] + 120, 300, CART[2] - 60, CART[3] - 120, 520);
        bar(CART[0] + 75, CART[1] + 135, 315, CART[2] - 75, CART[3] - 135, 530);
    }
    color([0.72, 0.10, 0.10]) bar(CART[0] + 90, CART[1] + 150, 750, CART[0] + 340, CART[1] + 850, 1300);  // FR-900 head, 250 x 700
    color([0.20, 0.20, 0.22]) bar(CART[0] + 336, CART[1] + 160, 785, CART[0] + 344, CART[1] + 840, 820);  // band slot
    color(C_WHITE()) translate([CART[0] + 344, CART[1] + 230, 1150]) rotate([90, 0, 90]) linear_extrude(2) text("FR-900", size = 60);
    color([0.93, 0.93, 0.90]) bar(CART[0] + 344, CART[1] + 170, 776, CART[2] - 40, CART[1] + 830, 784);   // exit belt strip
    color(C_RED()) translate([CART[0] + 220, CART[1] + 146, 1200]) rotate([90, 0, 0]) cylinder(h = 10, r = 13);
    translate([CART[0] + 400, CART[1] + 480, 784]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.20, 0.60, 0.30]);   // just sealed
}

// ================= GANTRY + CELLS (frozen, park column at the acc nose) =================
module gantry() {
    color(C_ALU()) for (uu = [RAIL[0], RAIL[2] - 80]) { bar(uu, RAIL[1], 0, uu + 80, RAIL[3], 1550);
        color(C_STEEL()) bar(uu - 30, RAIL[1] - 30, 0, uu + 110, RAIL[3] + 30, 14); }
    color(C_DARK()) bar(RAIL[0], RAIL[1], 1550, RAIL[2], RAIL[3], 1630);
    color(C_DARK()) translate([RAIL[2], (RAIL[1] + RAIL[3]) / 2, 1590]) rotate([0, 90, 0]) cylinder(h = 90, r = 30);
    color(C_ALU()) bar(YARM_U - 80, RAIL[1] - 10, 1640, YARM_U + 80, RAIL[3] + 10, 1662);
    color(C_ALU()) for (vv = [RAIL[1] - 24, RAIL[3]]) bar(YARM_U - 80, vv, 1540, YARM_U + 80, vv + 24, 1662);
    color(C_ALU()) bar(YARM_U - 35, RAIL[1] - 24, 1500, YARM_U + 35, RAIL[1], 1662);
    color(C_ALU()) bar(YARM_U - 35, RAIL[1] - 24, YARM_Z1, YARM_U + 35, RAIL[3], YARM_Z1 + 38);
    color(C_DARK()) bar(YARM_U - 25, YARM_V0, YARM_Z0, YARM_U + 25, YARM_V1, YARM_Z1);
    color(C_DARK()) translate([YARM_U, YARM_V0, (YARM_Z0 + YARM_Z1) / 2]) rotate([90, 0, 0]) cylinder(h = 40, r = 26);
    // Y carriage + yoke at park: frozen v geometry, at the new column
    color(C_ALU()) bar(YARM_U - 50, 6300, YARM_Z1, YARM_U + 50, 6430, YARM_Z1 + 50);
    color(C_ALU()) for (uu = [YARM_U - 45, YARM_U + 25]) bar(uu, 6300, YARM_Z0 - 8, uu + 20, 6430, YARM_Z1);
    color(C_ALU()) bar(YARM_U - 15, 6350, 790, YARM_U + 15, 6380, YARM_Z0);        // drop rod
    color(C_ALU()) bar(YARM_U - 15, 6210, 790, YARM_U + 15, 6380, 820);            // reach forward
    color(C_ALU()) bar(BKT[0] - 20, 6195, 790, BKT[2] + 20, 6215, 820);            // cross bar behind the bucket
    color(C_ALU()) bar(BKT[2], 6045, 740, BKT[2] + 20, 6215, 800);                 // hanger, free side only
    color(C_ALU()) bar(YARM_U - 20, 6195, 740, YARM_U + 20, 6215, 800);
    color(C_STEEL()) translate([BKT[2], 6065, 780]) rotate([0, 90, 0]) cylinder(h = 24, r = 9);
    color([0.2, 0.2, 0.2]) translate([BKT[2] + 20, 6065, 780]) rotate([0, 90, 0]) cylinder(h = 34, r = 15);
    color([0.55, 0.63, 0.74]) difference() {                                        // bucket, floor 660 / rim 780
        bar(BKT[0], BKT[1], 660, BKT[2], BKT[3], 780);
        bar(BKT[0] + 6, BKT[1] + 6, 678, BKT[2] - 6, BKT[3] - 6, 790);
    }
    translate([BKT[0] + 35, BKT[1] + 20, 678]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.45, 0.30, 0.60]);
}
module cell_table() {
    for (uu = [TBL[0], (TBL[0] + TBL[2]) / 2 - 20, TBL[2] - 40]) for (vv = [TBL[1], TBL[3] - 40])
        translate([uu, vv, 0]) leg40(470);
    color([0.90, 0.88, 0.82]) bar(TBL[0], TBL[1], 470, TBL[2], TBL[3], 500);
    color([0.86, 0.93, 0.90]) {
        for (c = [0 : 22]) bar(TBL[0] + c * 165 - 2, TBL[1], 500, TBL[0] + c * 165 + 2, TBL[3], 560);
        for (r = [0 : 5])  bar(TBL[0], TBL[1] + r * 250 - 2, 500, TBL[2], TBL[1] + r * 250 + 2, 560);
    }
    for (fc = [[0,0],[1,0],[2,0],[3,0],[4,0],[0,1],[1,1],[2,1],[0,2]])
        translate([TBL[0] + fc[0] * 165 + 18, TBL[1] + fc[1] * 250 + 13, 500])
            doypack_flat(BAG[0], BAG[1], BAG[2], fc[0] % 2 == 0 ? [0.20, 0.60, 0.30] : [0.45, 0.30, 0.60]);
}

// ================= FURNITURE (frozen) =================
module cabinet() {
    color([0.80, 0.81, 0.82]) bar(0, 3700, 0, 120, 4300, 1200);
    color([0.73, 0.74, 0.76]) bar(120, 3710, 10, 126, 4290, 1190);
    leds = [C_GREEN(), C_AMBER(), C_RED()];
    for (i = [0 : 2]) color(leds[i]) translate([127, 3760 + i * 80, 1100]) rotate([0, 90, 0]) cylinder(h = 5, r = 12);
}
module pc_desk() {
    for (uu = [30, 390]) for (vv = [3050, 3510]) translate([uu, vv, 0]) leg40(725);
    color(C_GREY()) bar(30, 3050, 725, 430, 3550, 750);
    translate([230, 3300, 750]) rotate([0, 0, 90]) tablet_kiosk();
    color(C_DARK()) bar(60, 3090, 0, 200, 3450, 380);
}
module tote_stand() {
    color(C_ALU_D()) for (uu = [1500, 1760]) for (vv = [1960, 2220]) bar(uu, vv, 0, uu + 40, vv + 40, 880);
    color(C_GREY()) bar(1500, 1960, 880, 1800, 2260, 900);
    color([0.30, 0.45, 0.65]) difference() {
        bar(1460, 1945, 900, 1840, 2275, 1120);
        bar(1475, 1960, 915, 1825, 2260, 1130);
    }
    translate([1520, 1990, 915]) doypack_flat(BAG[0], BAG[1], 40, [0.20, 0.60, 0.30]);
    translate([1665, 2010, 915]) doypack_flat(BAG[0], BAG[1], 40, [0.45, 0.30, 0.60]);
}

// ================= BAGS IN FLIGHT =================
module belt_load(u0, lanes, rows = ROWS) {                     // SEALED bags banked flat
    lane_x = [u0 + 35, u0 + 235, u0 + 435];
    cols = [[0.20, 0.60, 0.30], [0.45, 0.30, 0.60], [0.85, 0.55, 0.15]];
    for (ln = [0 : lanes - 1]) for (i = [0 : rows - 1])
        translate([lane_x[ln], 2030 + i * PITCH, BELT_TOP]) doypack_flat(BAG[0], BAG[1], BAG[2], cols[ln]);
}
module acc_queue(n = 10) {                                     // sealed bags queued at the nose, 150 pitch
    for (i = [0 : n - 1])
        translate([3410 - i * ACC_PITCH, 5948, ACC_TOP])
            doypack_flat(BAG[0], BAG[1], BAG[2], i % 2 == 0 ? [0.20, 0.60, 0.30] : [0.45, 0.30, 0.60]);
}

// ================= SCENE =================
module toproom_sealfirst(with_shell = true) {
    sealfirst_checks();
    if (with_shell) room();
    belt_v(BUF_A_U0, BUF_A_U0 + 600, BUF_V0, BUF_V1);
    belt_v(BUF_B_U0, BUF_B_U0 + 600, BUF_V0, BUF_V1);
    belt_u(MAIN[0], MAIN[1], MAIN[2], MAIN[3]);
    belt_load(BUF_A_U0, 3);                                     // 42 sealed banked
    belt_load(BUF_B_U0, 2);                                     // 26 more: worker still sealing
    for (uc = [SCAN1[0], 1500, 2430, 3060])
        translate([uc - 65, 5552, BELT_TOP]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.20, 0.60, 0.30]);

    pusher(P1B, 45, 150, 40, [0, 1]);                           // P1 (frozen)
    color([0.62, 0.64, 0.67]) bar(560, 5060, 0, 650, 5150, 890);
    slope1(); balance();
    pusher(P3B, 40, 150, 35, [1, 0]);                           // P3 (frozen)
    color([0.62, 0.64, 0.67]) for (uu = [60, 380]) bar(uu, 6030, 0, uu + 60, 6110, 845);
    slope2();
    qr_unit(820, 5860, SCAN1[0], SCAN1[1], 900);                // QR#1 (frozen)
    translate([540, 5950, 840]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.85, 0.55, 0.15]);   // on the balance
    acc_belt();
    translate([1400, 5948, ACC_TOP]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.45, 0.30, 0.60]);   // travelling
    acc_queue(10);
    gantry(); cell_table(); cabinet(); pc_desk(); tote_stand();
    seal_cart();
    translate([1400, 2700, 0]) operator(90);                    // the worker, sealing at the cart

    for (b = [[1, 1650, 1650], [2, 850, 2100], [3, 2745, 3600], [4, 500, 5250],
              [5, 2200, 6300], [6, 3300, 7050]])
        translate([b[1], b[2], 2]) step_badge(b[0]);
}

toproom_sealfirst();
zone_e(with_shell = false, info = false);
