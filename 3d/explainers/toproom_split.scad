// ============================================================
// CBDOO -> TOP ROOM, SPLIT OPERATION (rev 2026-09-01b -- DESIGN OF RECORD)
//
// Order of operations (Saad, 2026-09-01): check first, manual seal in the
// middle, accumulation belt to the gantry.
//
// Room order (this rev, per the 2026-08-29 "Option D" discussion): the LINE
// sits toward the DOOR and the EXPEDITION TABLE is BEHIND THE GANTRY at the
// far wall. People duck under the X rail (underside 1550) to reach it; the
// trolley rolls under it standing up.
//
// The three moves that make Option D actually work:
//   - whole line slid 1550 toward the door (door strip 450 remains);
//   - buffer belts slid 130 west (u 2000/2630): the corridor past the WC
//     notch becomes 520, enough for the 400 trolley and the belt-B
//     loader, while belt A stays 20 clear of P1's body in the aisle and
//     lane A1 lands clear of the QR stop (no interlock needed);
//   - cell table slid 100 west (u 85..3715, carriage still reaches both
//     end columns) and the expedition trolley specced 400 wide, so a
//     485 corridor runs down the EAST side of the table: the packed
//     trolley exits under the rail, along that corridor, to the door.
//
// FR-900 TURNED 90 DEGREES (Saad, 2026-09-01): the machine now runs
// SOUTH -> NORTH in the west corner and drops sealed bags onto the SIDE of
// the accumulation belt instead of butting into its head. Everything that
// follows is the consequence, not a preference:
//   - a band sealer grips the 130 mm mouth edge and drags the bag along its
//     own axis, so a v-running machine hands the bag over 225 mm ALONG the
//     belt, not across it;
//   - so the CELL GRID turns with it: pitch 250 across x 165 deep,
//     14 x 8 = 112 cells (110 used + reject + spare), table 3500 x 1320.
//     Same trays, same gantry, same purchases: only the map changed;
//   - the bucket turns too, 260 x 200, and the belt queues at 250 pitch;
//   - the 90 degree turn of the bag itself is FREE: the worker is already
//     picking it up, so he lays it turned on the infeed plate.
//
// Flow: belts -> main belt -> QR#1 -> balance -> stub chute -> ONE fixed
// TRAY at the worker's right hand -> he turns the bag and lays it on the
// INFEED PLATE at the sealer's south end -> the FR-900 carries it north and
// drops it on the ACCUMULATION BELT -> QR#2 re-reads -> photo-eye indexes
// bag-by-bag -> tongue nose over the BUCKET -> gantry -> the cells ->
// packer at the EXPEDITION BENCH behind the rail. Piling is impossible:
// bags queue flat, the belt steps only when the bucket is ready; tray
// full -> the line pauses.
//
// Room frame:  u = across (0..4200)   v = along (0..8000, door at v=0)
//              z = up from the floor. Millimetres.
//
// Render (from repo root):
//   E:/OpenSCAD/openscad.exe -o png/TopRoom_Split_FullRoom.png --imgsize=1700,1450 \
//     --colorscheme=Tomorrow --projection=p --camera=2150,3690,1000,58,0,20,17500 \
//     --autocenter 3d/explainers/toproom_split.scad
//   ...Plan:       --projection=o --camera=2100,4000,0,0,0,0,9200
//   ...SealBay:    --camera=1000,4400,500,62,0,25,4600
//   ...Nose:       --camera=3420,4750,850,72,0,25,1900
//   ...Expedition: --camera=2500,6900,700,64,0,-20,5200
// ============================================================
use <../engine/cbdoo_lib.scad>
$fn = 24;

// ---------------- room ----------------
ROOM_W = 4200;  ROOM_L = 8000;
NOTCH = [3750, 0, 4200, 2200];                     // WC corner, at the DOOR end
BAG = [130, 225, 18];                              // 20 g doypack lying flat (drawn 18 thick)

// ---------------- the line (slid 1550 toward the door, belts 230 west) ----------------
BUF_A_U0 = 2000;  BUF_B_U0 = 2630;                 // buffer belts, 600 wide each (130 west of frozen)
BUF_V0 = 450;  BUF_V1 = 3900;                      // noses (discharge) at v 3900
BELT_TOP = 900;
MAIN = [1750, 3950, 3580, 4250];                   // main belt, 1830 long, top 900
SCAN1 = [1905, 4100];                              // QR#1 over the stopped bag
P1B  = [1830, 3490, 890, 1980, 3940, 940];         // P1 body (aisle side, pushes +v)
SLOPE1 = [1780, 4250, 2030, 4390];                 // falls 900 -> 840
BAL  = [1780, 4390, 2030, 4640];                   // balance, pan top 840
P3B  = [2060, 4440, 845, 2460, 4590, 880];         // P3 EAST of the balance, pushes -u
CHUTE = [1700, 4390, 1780, 4640];                  // stub chute, falls 840 -> 790
TRAY = [1320, 4320, 1700, 4635];                   // ONE fixed tray on legs, rim 780: the worker's right hand
CART_RIM = 780;                                    // (both tray CARTS deleted 2026-09-01: no swap, no wheels)

// --- the FR-900, TURNED 90 DEGREES: runs SOUTH -> NORTH, discharges to the belt's SIDE
FRH2 = [700, 3945, 950, 4645];                     // head WEST of the conveyor, 250 x 700, z 800..1350
FRC2 = [950, 3895, 1130, 4645];                    // conveyor 180 x 750, top 830, discharge at v 4645
STAB2 = [1130, 3925, 1170, 4545];                  // strip under the bag tail, EAST of the belt, top 828
PLATE = [940, 3645, 1200, 3895];                   // infeed plate at the SOUTH end, top 830, flush with
                                                   // the FR belt; nothing stands between it and the worker
ACC  = [860, 4645, 3560, 4865];                    // accumulation belt, top 800, nose at u 3560
ACC_TOP = 800;
NOSE = 36;  NOSE_Z0 = 782;                         // thin tongue over the bucket rim
SCAN2 = [2400, 4755];                              // QR#2 over the acc belt
BKT  = [3550, 4625, 3810, 4825];                   // bucket TURNED: 260 x 200, floor 660 / rim 780

// --- the cell grid, TURNED with the sealer: 250 across x 165 deep
COLS = 14;  CROWS = 8;  PITCH_U = 250;  PITCH_V = 165;
TBL  = [85, 4870, 3585, 6190];                     // 14 x 250 = 3500 by 8 x 165 = 1320
RAIL = [85, 6300, 3915, 6380];                     // X rail, z 1550..1630 -- 1620 clear behind it
YARM_U = 3680;  YARM_V0 = 4680;  YARM_V1 = 6380;   // Y arm at the park column
YARM_Z0 = 1450;  YARM_Z1 = 1510;

// ---------------- expedition, BEHIND the gantry ----------------
BENCH = [1400, 7300, 3700, 7960];                  // frame; worktop 900, 20 overhang all round
TROLLEY = [3760, 7060, 4160, 7860];                // SLIM 400 x 800, aligned with its exit corridor
SACK = [900, 6500, 1500, 7100];                    // carrier sack on castors, rim 700

ROWS = 14;  PITCH = 242;
ACC_PITCH = 250;                                   // sealed bags now ride 225 LONG, so a wider pitch

// ---------------- the chains that must hold ----------------
module split_checks() {
    assert(2 * 3 * ROWS >= 80, "batch on the buffer belts must be >= 80");
    assert((ROWS - 1) * PITCH + BAG[1] <= BUF_V1 - BUF_V0 - 50, "14 rows must fit the 3450 belt");
    assert(900 > 840 && 840 > 790 && 790 >= CART_RIM, "half-1 chain must fall: belt->balance->chute->cart");
    assert(830 > ACC_TOP && ACC_TOP > 780, "half-2 chain must fall: FR-900 830 -> acc belt 800 -> bucket rim 780");
    assert(FRC2[3] == ACC[1], "the turned sealer must discharge onto the belt's SOUTH edge");
    assert(ACC[0] <= FRC2[0] && ACC[2] >= STAB2[2], "the belt must run under the whole sealer nose");
    assert(ACC[3] - ACC[1] >= BAG[0] + 60, "a bag lands 130 across the band now, with room to spare");
    assert(FRH2[2] <= TRAY[0] && PLATE[2] + 120 <= TRAY[0], "the turned sealer must clear the tray");
    assert(PLATE[2] + 100 <= MAIN[0], "and clear the main belt");
    assert(ACC[3] < TBL[1] && STAB2[3] < TBL[1], "seal band must stay off the cell table edge");
    assert(MAIN[0] <= BUF_A_U0 && MAIN[2] >= BUF_B_U0 + 600, "main belt must span both buffer noses");
    assert(TRAY[2] - TRAY[0] >= BAG[0] + 80, "tray must catch a bag sliding off the chute");
    // the feed geometry: the head sits WEST of the band and the plate at the SOUTH end, so the
    // worker stands EAST of the machine with nothing between him and the plate
    assert(FRH2[1] >= PLATE[3] + 40, "open feed corridor south of the head");
    assert(PLATE[3] == FRC2[1], "plate flush in line with the FR belt, at its infeed end");
    assert(PLATE[2] - PLATE[0] >= BAG[1] + 20, "plate takes the bag TURNED, 225 across");
    assert(PLATE[3] - PLATE[1] >= BAG[0] + 100, "and long enough to stage it");
    assert(pow(TRAY[0] - PLATE[2], 2) + pow(TRAY[1] - PLATE[3], 2) <= pow(900, 2),
           "plate and tray both within a lean from one stance");
    assert(YARM_U + 160 <= RAIL[2], "park column must stay on the X rail");
    assert(660 > 560, "bucket floor must fly over the cell walls");
    assert(floor((ACC[2] - ACC[0]) / ACC_PITCH) >= 8, "acc belt must queue at least 8 sealed bags");
    assert(ACC[2] - BKT[0] == 10, "nose overhangs the bucket by 10, like the frozen FR-900");
    assert(ACC[2] - (BKT[0] + 6) == 4, "nose 4 past the bucket inner wall");
    assert(NOSE_Z0 > 780, "the tongue must pass above the bucket rim");
    assert(ACC[2] - NOSE < BKT[0], "no full-height frame or leg over the bucket");
    assert(COLS * PITCH_U == TBL[2] - TBL[0] && CROWS * PITCH_V == TBL[3] - TBL[1], "grid fits the table");
    assert(COLS * CROWS >= 110 + 1, "the turned grid must still hold 110 orders plus the reject cell");
    assert(PITCH_U - 11 >= BAG[1] && PITCH_V - 11 >= BAG[0], "a TURNED bag must lie flat in a cell");
    assert(BKT[2] - BKT[0] - 12 >= BAG[1] && BKT[3] - BKT[1] - 12 >= BAG[0], "and in the turned bucket");
    assert(TBL[3] + 80 <= RAIL[1], "the deeper table must still stop short of the rail");
    assert(TBL[0] + PITCH_U / 2 >= RAIL[0] + 80, "carriage must reach column 0");
    assert(TBL[0] + (COLS - 1) * PITCH_U + PITCH_U / 2 <= RAIL[2] - 80, "carriage must reach the last column");
    assert(YARM_Z0 > 1350 + 90 && YARM_Z1 < 1550, "Y arm clears the head, passes under the rail");
    // Option D: expedition behind the gantry, and the packed trolley can LEAVE
    assert(ROOM_L - RAIL[3] >= 1500, "expedition zone behind the rail");
    assert(BENCH[1] - RAIL[3] >= 800, "packer's standing strip between rail and bench");
    assert(ROOM_W - TBL[2] >= (TROLLEY[2] - TROLLEY[0]) + 80, "trolley exit corridor east of the table");
    assert(TROLLEY[0] >= TBL[2] + 40, "trolley parks aligned with its exit corridor");
    assert(1550 >= 1100, "trolley rolls under the rail standing up; people duck");
    assert(NOTCH[0] - (BUF_B_U0 + 600) >= (TROLLEY[2] - TROLLEY[0]) + 80,
           "corridor past the WC notch takes the trolley AND the belt-B loader");
    assert(BUF_A_U0 >= P1B[3] + 20, "belt A clear of P1's body in the aisle");
    assert(BUF_A_U0 + 35 > SCAN1[0] + 65, "lane A1's landing west edge clears the stopped bag's east edge");
    assert(BUF_V0 >= 420, "door strip stays at the door");
}

module bar(x0, y0, z0, x1, y1, z1) translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);

// ================= ROOM =================
module room() {
    color([0.90, 0.90, 0.89]) bar(-80, -500, -60, 4700, 8080, 0);
    color([0.87, 0.87, 0.86]) bar(-60, 0, 0, 0, 8000, 2200);
    color([0.87, 0.87, 0.86]) bar(-60, 8000, 0, 4280, 8060, 2200);
    color([0.84, 0.84, 0.83]) bar(NOTCH[0], NOTCH[1], 0, NOTCH[2], NOTCH[3], 2200);
    color(C_GREEN()) bar(300, 0, 0, 900, 50, 4);                                   // door strip
    floor_zone_xy(430, BUF_V0, BUF_A_U0, MAIN[1]);                                 // aisle outline
    floor_zone_xy(TBL[2] + 40, TBL[1], ROOM_W - 20, RAIL[1]);                      // trolley exit corridor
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
module belt_u(u0, v0, u1, v1) {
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
module acc_belt() {
    fu = ACC[2] - NOSE;
    color(C_ALU_D()) for (vv = [ACC[1], ACC[3] - 20]) {
        bar(ACC[0], vv, 700, fu, vv + 20, 792);
        bar(fu, vv, NOSE_Z0, ACC[2], vv + 20, 792);                                // tongue, only 10 thick
    }
    color(C_STEEL()) translate([ACC[0] + 25, ACC[1] + 15, 770])
        rotate([-90, 0, 0]) cylinder(h = ACC[3] - ACC[1] - 30, r = 28);
    color(C_STEEL()) translate([ACC[2] - 8, ACC[1] + 15, 789])
        rotate([-90, 0, 0]) cylinder(h = ACC[3] - ACC[1] - 30, r = 6);
    color(C_BELT()) bar(ACC[0] + 25, ACC[1] + 20, 792, ACC[2] - 8, ACC[3] - 20, ACC_TOP);
    color(C_BELT()) bar(ACC[0] + 25, ACC[1] + 20, 712, fu, ACC[3] - 20, 720);
    for (uu = [ACC[0] + 120, (ACC[0] + fu) / 2, fu - 200]) for (vv = [ACC[1], ACC[3] - 40])
        translate([uu, vv, 0]) leg40(700);                                         // NOTHING under the tongue
    color(C_DARK()) bar(fu - 190, ACC[1] - 90, 550, fu - 50, ACC[1] - 4, 670);     // drive, SOUTH side
    color(C_YEL()) translate([fu - 120, ACC[1] - 6, 770]) rotate([90, 0, 0]) cylinder(h = 24, r = 52);
    color(C_DARK()) bar(fu - 60, ACC[1] - 34, 780, fu - 20, ACC[1], 840);          // photo-eye before the nose
    color([1, 0.25, 0.25, 0.35]) translate([fu - 40, ACC[1], 810])
        rotate([-90, 0, 0]) cylinder(h = ACC[3] - ACC[1], r = 5);
}

// ================= PUSHERS =================
module pusher(b, rod_len, bar_w, bar_h, dir) {                 // dir = [du,dv], +u, -u or +v
    color([0.30, 0.32, 0.36]) bar(b[0], b[1], b[2], b[3], b[4], b[5]);
    zc = (b[2] + b[5]) / 2;
    tip = dir[0] > 0 ? [b[3], (b[1] + b[4]) / 2] :
          dir[0] < 0 ? [b[0], (b[1] + b[4]) / 2] : [(b[0] + b[3]) / 2, b[4]];
    color([0.86, 0.87, 0.89]) translate([tip[0], tip[1], zc])
        rotate(dir[0] > 0 ? [0, 90, 0] : dir[0] < 0 ? [0, -90, 0] : [-90, 0, 0]) cylinder(h = rod_len, r = 7);
    bp = [tip[0] + dir[0] * rod_len, tip[1] + dir[1] * rod_len];
    color(C_STEEL()) if (dir[1] != 0) bar(bp[0] - bar_w/2, bp[1], zc - bar_h/2, bp[0] + bar_w/2, bp[1] + 14, zc + bar_h/2);
                     else bar(bp[0] - (dir[0] < 0 ? 14 : 0), bp[1] - bar_w/2, zc - bar_h/2,
                              bp[0] + (dir[0] > 0 ? 14 : 0), bp[1] + bar_w/2, zc + bar_h/2);
}

// ================= CHECK CLUSTER =================
module slope1() color(C_WHITE()) {
    for (side = [0, 1]) bar(SLOPE1[0] + side * (SLOPE1[2] - SLOPE1[0] - 12), SLOPE1[1], 838,
                            SLOPE1[0] + side * (SLOPE1[2] - SLOPE1[0] - 12) + 12, SLOPE1[1] + 140, 918);
    translate([SLOPE1[0], SLOPE1[1], 0]) rotate([90, 0, 90]) linear_extrude(SLOPE1[2] - SLOPE1[0])
        polygon([[0, 900], [140, 840], [140, 825], [0, 885]]);
}
module west_chute() color(C_WHITE()) {
    for (side = [0, 1]) bar(CHUTE[0], CHUTE[1] + side * (CHUTE[3] - CHUTE[1] - 12), 788,
                            CHUTE[2], CHUTE[1] + side * (CHUTE[3] - CHUTE[1] - 12) + 12, 868);
    translate([CHUTE[2], CHUTE[1], 0]) rotate([90, 0, 180]) translate([0, 0, -(CHUTE[3] - CHUTE[1])])
        linear_extrude(CHUTE[3] - CHUTE[1]) polygon([[0, 840], [80, 790], [80, 775], [0, 825]]);
}
module balance() {
    color([0.62, 0.64, 0.67]) bar(1820, 4430, 0, 1990, 4600, 753);
    translate([1820, 4410, 753]) precision_scale();                                // pan lands at 840
}
module qr_unit(mu, mv, cu, cv, bag_z) {
    color(C_ALU_D()) bar(mu, mv, 0, mu + 40, mv + 40, 1300);
    color(C_ALU_D()) hull() { bar(mu + 5, mv + 5, 1240, mu + 35, mv + 35, 1290);
                              bar(cu - 20, cv - 20, 1240, cu + 20, cv + 20, 1290); }
    color(C_DARK()) bar(cu - 40, cv - 40, 1150, cu + 40, cv + 40, 1250);
    color([0.30, 0.60, 0.95]) translate([cu, cv, 1140]) cylinder(h = 12, r = 18);
    color([1, 0.25, 0.25, 0.30]) translate([cu, cv, bag_z + 20]) cylinder(h = 1120 - bag_z, r1 = 46, r2 = 9);
}
module tray_stand(u0, v0, nbags = 0) {                         // ONE fixed shallow tray on legs
    u1 = u0 + 380;  v1 = v0 + 315;
    color(C_ALU_D()) for (uu = [u0 + 10, u1 - 50]) for (vv = [v0 + 10, v1 - 50])
        bar(uu, vv, 0, uu + 40, vv + 40, 720);
    color(C_GREY()) bar(u0, v0, 720, u1, v1, 735);
    color([0.30, 0.45, 0.65]) difference() {
        bar(u0 - 10, v0 - 10, 735, u1 + 10, v1 + 10, CART_RIM);
        bar(u0 + 5, v0 + 5, 730, u1 - 5, v1 - 5, 790);
    }
    cols = [[0.20, 0.60, 0.30], [0.45, 0.30, 0.60], [0.85, 0.55, 0.15]];
    for (i = [0 : nbags - 1])
        translate([u0 + 30 + (i % 2) * 55, v0 + 40 + (i % 3) * 12, 736 + i * 9])
            doypack_flat(BAG[0], BAG[1], BAG[2], cols[i % 3]);
}

// a bag lying TURNED: 225 across u, 130 along v, corner at (u, v)
module bag_turned(u, v, z, col) translate([u + BAG[1], v, z]) rotate([0, 0, 90])
    doypack_flat(BAG[0], BAG[1], BAG[2], col);

// ================= SEALER (manual, TURNED 90 deg, west corner) =================
module fr900_manual() {
    // conveyor runs SOUTH -> NORTH; discharge end (v max) tapers so it clears the queue on the belt
    for (vv = [FRC2[1] + 40, FRC2[3] - 200]) for (uu = [FRC2[0], FRC2[2] - 40])
        translate([uu, vv, 0]) leg40(710);
    color(C_ALU_D()) bar(FRC2[0], FRC2[1], 710, FRC2[2], FRC2[3] - 60, 822);
    color(C_ALU_D()) bar(FRC2[0], FRC2[3] - 60, 806, FRC2[2], FRC2[3], 822);       // taper over the belt edge
    color([0.93, 0.93, 0.90]) bar(FRC2[0], FRC2[1] + 20, 822, FRC2[0] + 100, FRC2[3], 830);
    color(C_STEEL()) translate([FRC2[0] + 5, FRC2[3] - 8, 822]) rotate([0, 90, 0])
        cylinder(h = FRC2[2] - FRC2[0] - 10, r = 8);                               // discharge roller
    // head WEST of the band, band slot on its EAST face along the direction of travel
    color([0.72, 0.10, 0.10]) bar(FRH2[0], FRH2[1], 800, FRH2[2], FRH2[3], 1350);
    color([0.20, 0.20, 0.22]) bar(FRH2[2] - 4, FRH2[1] + 10, 835, FRH2[2] + 4, FRH2[3] - 10, 870);
    color(C_DARK()) bar(FRH2[0] + 45, FRH2[1] - 14, 950, FRH2[0] + 205, FRH2[1], 1150);
    color(C_RED()) translate([FRH2[0] + 125, FRH2[1] - 16, 1000]) rotate([-90, 0, 0]) cylinder(h = 10, r = 13);
    color(C_WHITE()) translate([FRH2[0] + 25, FRH2[1] - 1, 1180]) rotate([90, 0, 0])
        linear_extrude(2) text("FR-900", size = 42);
    color(C_GREY()) bar(STAB2[0], STAB2[1], 820, STAB2[2], STAB2[3], 828);
    color(C_ALU_D()) for (vv = [STAB2[1] + 20, STAB2[3] - 60]) bar(STAB2[0] + 4, vv, 0, STAB2[0] + 36, vv + 40, 820);
    // infeed plate at the SOUTH end: PTFE face flush with the FR belt, mouth-guide lip on the slot line
    color([0.93, 0.93, 0.90]) bar(PLATE[0], PLATE[1], 822, PLATE[2], PLATE[3], 830);
    color(C_WHITE()) bar(PLATE[0] + 5, PLATE[1] + 6, 830, PLATE[0] + 15, PLATE[3], 852);
    color(C_ALU_D()) for (vv = [PLATE[1] + 15, PLATE[3] - 55]) bar(PLATE[0] + 150, vv, 0, PLATE[0] + 190, vv + 40, 822);
    bag_turned(PLATE[0] + 15, PLATE[1] + 45, 830, [0.85, 0.55, 0.15]);             // he lays it TURNED
    bag_turned(FRC2[0] + 5, FRC2[1] + 330, 830, [0.45, 0.30, 0.60]);               // one in the bands
}

// ================= GANTRY + CELLS =================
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
    // Y carriage + yoke at park (bucket beside the acc-belt nose)
    color(C_ALU()) bar(YARM_U - 50, 4990, YARM_Z1, YARM_U + 50, 5120, YARM_Z1 + 50);
    color(C_ALU()) for (uu = [YARM_U - 45, YARM_U + 25]) bar(uu, 4990, YARM_Z0 - 8, uu + 20, 5120, YARM_Z1);
    color(C_ALU()) bar(YARM_U - 15, 5040, 790, YARM_U + 15, 5070, YARM_Z0);        // drop rod
    color(C_ALU()) bar(YARM_U - 15, BKT[3] + 20, 790, YARM_U + 15, 5070, 820);     // reach forward
    color(C_ALU()) bar(BKT[0] - 20, BKT[3] + 20, 790, BKT[2] + 20, BKT[3] + 40, 820);
    color(C_ALU()) bar(BKT[2], BKT[1] + 110, 740, BKT[2] + 20, BKT[3] + 40, 800);  // hanger, free side only
    color(C_ALU()) bar(YARM_U - 20, BKT[3] + 20, 740, YARM_U + 20, BKT[3] + 40, 800);
    color(C_STEEL()) translate([BKT[2], BKT[1] + 130, 780]) rotate([0, 90, 0]) cylinder(h = 24, r = 9);
    color([0.2, 0.2, 0.2]) translate([BKT[2] + 20, BKT[1] + 130, 780]) rotate([0, 90, 0]) cylinder(h = 34, r = 15);
    color([0.55, 0.63, 0.74]) difference() {
        bar(BKT[0], BKT[1], 660, BKT[2], BKT[3], 780);
        bar(BKT[0] + 6, BKT[1] + 6, 678, BKT[2] - 6, BKT[3] - 6, 790);
    }
    bag_turned(BKT[0] + 17, BKT[1] + 29, 678, [0.45, 0.30, 0.60]);
}
module cell_table() {
    for (uu = [TBL[0], (TBL[0] + TBL[2]) / 2 - 20, TBL[2] - 40]) for (vv = [TBL[1], TBL[3] - 40])
        translate([uu, vv, 0]) leg40(470);
    color([0.90, 0.88, 0.82]) bar(TBL[0], TBL[1], 470, TBL[2], TBL[3], 500);
    color([0.86, 0.93, 0.90]) {
        for (c = [0 : COLS]) bar(TBL[0] + c * PITCH_U - 2, TBL[1], 500, TBL[0] + c * PITCH_U + 2, TBL[3], 560);
        for (r = [0 : CROWS]) bar(TBL[0], TBL[1] + r * PITCH_V - 2, 500, TBL[2], TBL[1] + r * PITCH_V + 2, 560);
    }
    for (fc = [[0,0],[1,0],[2,0],[3,0],[4,0],[0,1],[1,1],[2,1],[0,2]])
        bag_turned(TBL[0] + fc[0] * PITCH_U + 13, TBL[1] + fc[1] * PITCH_V + 18, 500,
                   fc[0] % 2 == 0 ? [0.20, 0.60, 0.30] : [0.45, 0.30, 0.60]);
}

// ================= EXPEDITION (behind the gantry, Option D) =================
module expedition() {
    // bench against the far wall, worktop 900
    color(C_ALU_D()) for (uu = [BENCH[0] + 15, (BENCH[0] + BENCH[2]) / 2, BENCH[2] - 55])
        for (vv = [BENCH[1] + 15, BENCH[3] - 55]) bar(uu, vv, 0, uu + 40, vv + 40, 880);
    color(C_GREY()) bar(BENCH[0] - 20, BENCH[1] - 20, 880, BENCH[2] + 20, BENCH[3] + 20, 900);
    color(C_DARK()) bar(1750, 7340, 900, 2070, 7560, 1120);                        // label printer
    color([0.93, 0.94, 0.90]) bar(2320, 7400, 900, 2880, 7750, 906);               // photo mat
    translate([3060, 7400, 900]) tablet_kiosk();
    color(C_ALU_D()) bar(2580, 7920, 900, 2620, 7960, 1550);                       // camera boom post
    color(C_DARK()) bar(2540, 7830, 1490, 2660, 7960, 1550);                       // camera over the mat
    // slim trolley 400 x 800, parked beside the bench, aligned with its exit corridor
    color(C_ALU_D()) for (uu = [TROLLEY[0] + 10, TROLLEY[2] - 50]) for (vv = [TROLLEY[1] + 10, TROLLEY[3] - 50])
        { bar(uu, vv, 90, uu + 40, vv + 40, 980); translate([uu + 20, vv + 20, 45]) sphere(r = 42); }
    color(C_GREY()) for (zz = [300, 620, 940]) bar(TROLLEY[0], TROLLEY[1], zz, TROLLEY[2], TROLLEY[3], zz + 20);
    color([0.80, 0.72, 0.55]) bar(TROLLEY[0] + 30, TROLLEY[1] + 60, 960, TROLLEY[2] - 30, TROLLEY[1] + 360, 1080);  // parcel
    // carrier sack on castors at the packer's other elbow
    color(C_ALU_D()) for (uu = [SACK[0] + 10, SACK[2] - 50]) for (vv = [SACK[1] + 10, SACK[3] - 50])
        { bar(uu, vv, 60, uu + 30, vv + 30, 120); translate([uu + 15, vv + 15, 35]) sphere(r = 34); }
    color([0.85, 0.85, 0.80]) difference() {
        bar(SACK[0], SACK[1], 120, SACK[2], SACK[3], 700);
        bar(SACK[0] + 20, SACK[1] + 20, 140, SACK[2] - 20, SACK[3] - 20, 710);
    }
    translate([2500, 7040, 0]) operator(0);                                        // the packer, facing the bench
}

// ================= FURNITURE =================
module cabinet() {
    color([0.80, 0.81, 0.82]) bar(0, 2150, 0, 120, 2750, 1200);
    color([0.73, 0.74, 0.76]) bar(120, 2160, 10, 126, 2740, 1190);
    leds = [C_GREEN(), C_AMBER(), C_RED()];
    for (i = [0 : 2]) color(leds[i]) translate([127, 2210 + i * 80, 1100]) rotate([0, 90, 0]) cylinder(h = 5, r = 12);
}
module pc_desk() {
    for (uu = [30, 390]) for (vv = [1500, 1960]) translate([uu, vv, 0]) leg40(725);
    color(C_GREY()) bar(30, 1500, 725, 430, 2000, 750);
    translate([230, 1750, 750]) rotate([0, 0, 90]) tablet_kiosk();
    color(C_DARK()) bar(60, 1540, 0, 200, 1900, 380);
}
module tote_stand() {
    color(C_ALU_D()) for (uu = [1500, 1760]) for (vv = [80, 340]) bar(uu, vv, 0, uu + 40, vv + 40, 880);
    color(C_GREY()) bar(1500, 80, 880, 1800, 380, 900);
    color([0.30, 0.45, 0.65]) difference() {
        bar(1460, 65, 900, 1840, 395, 1120);
        bar(1475, 80, 915, 1825, 380, 1130);
    }
    translate([1520, 110, 915]) doypack_flat(BAG[0], BAG[1], 40, [0.20, 0.60, 0.30]);
    translate([1665, 130, 915]) doypack_flat(BAG[0], BAG[1], 40, [0.45, 0.30, 0.60]);
}

// ================= BAGS IN FLIGHT =================
module belt_load(u0, lanes, rows = ROWS) {
    lane_x = [u0 + 35, u0 + 235, u0 + 435];
    cols = [[0.20, 0.60, 0.30], [0.45, 0.30, 0.60], [0.85, 0.55, 0.15]];
    for (ln = [0 : lanes - 1]) for (i = [0 : rows - 1])
        translate([lane_x[ln], 480 + i * PITCH, BELT_TOP]) doypack_flat(BAG[0], BAG[1], BAG[2], cols[ln]);
}
module acc_queue(n = 8) {
    for (i = [0 : n - 1])
        bag_turned(ACC[2] - 76 - BAG[1] - i * ACC_PITCH, ACC[1] + 45, ACC_TOP,
                   i % 2 == 0 ? [0.20, 0.60, 0.30] : [0.45, 0.30, 0.60]);
}

// ================= SCENE =================
module toproom_split(with_shell = true) {
    split_checks();
    if (with_shell) room();
    belt_v(BUF_A_U0, BUF_A_U0 + 600, BUF_V0, BUF_V1);
    belt_v(BUF_B_U0, BUF_B_U0 + 600, BUF_V0, BUF_V1);
    belt_u(MAIN[0], MAIN[1], MAIN[2], MAIN[3]);
    belt_load(BUF_A_U0, 3);
    belt_load(BUF_B_U0, 3);
    for (uc = [SCAN1[0], 2600, 3200])
        translate([uc - 65, MAIN[1] + 52, BELT_TOP]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.20, 0.60, 0.30]);

    pusher(P1B, 45, 150, 40, [0, 1]);
    color([0.62, 0.64, 0.67]) bar(1860, 3510, 0, 1950, 3600, 890);
    slope1(); balance();
    pusher(P3B, 40, 150, 35, [-1, 0]);
    color([0.62, 0.64, 0.67]) for (uu = [2090, 2380]) bar(uu, 4480, 0, uu + 60, 4560, 845);
    west_chute();
    qr_unit(1720, 4310, SCAN1[0], SCAN1[1], 900);
    translate([1840, 4400, 840]) doypack_flat(BAG[0], BAG[1], BAG[2], [0.85, 0.55, 0.15]);
    tray_stand(TRAY[0], TRAY[1], 6);                            // the one fixed tray, at his right hand

    fr900_manual();
    acc_belt();
    acc_queue(8);
    qr_unit(2380, 4550, SCAN2[0], SCAN2[1], 820);
    gantry(); cell_table(); expedition(); cabinet(); pc_desk(); tote_stand();
    translate([1470, 4020, 0]) operator(0);                     // ONE stance: plate at his left, tray at his right

    for (b = [[1, 1650, 620], [2, 2515, 2050], [3, 1600, 3700], [4, 1560, 4130],
              [5, 480, 4200], [6, 2800, 4530], [7, 3300, 5600], [8, 2100, 6700]])
        translate([b[1], b[2], 2]) step_badge(b[0]);
}

toproom_split();
