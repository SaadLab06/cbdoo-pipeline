// ============================================================
// CBDOO — BLOCK 4 MACHINE STUDY : HOW A MACHINE SERVES A VERTICAL RACK
//
// This file exists to answer one question with geometry instead of prose:
// "if a gantry or a robot arm puts the pouch in the bin, what does that
//  actually look like, and where does it break?"
//
// It is NOT part of the line assembly. blocks/block4_sorting_shipping_v4.scad
// stays canonical. This is a board of separated panels meant to be rendered
// and looked at, one panel at a time.
//
//   panel = 0   the whole board (default)
//   panel = 1   HOW IT WORKS      — the 5-move cycle, one frame per move
//   panel = 2   THE MACHINE       — every part of the gantry, pulled apart
//   panel = 3   WHY IT BREAKS     — the section through the tip, to scale
//   panel = 4   THREE FIXES       — end effectors that clear the shelf
//   panel = 5   THE ARM OPTION    — a 6-axis arm and why it needs a rail
//
// Every panel sits on its own light plinth and every panel is drawn at the
// REAL heights of the real rack. Nothing here is schematic: if a part looks
// like it fouls something, it fouls it.
//
// Units = mm. Local y 0 is the BIN FRONT FACE (the lip the operator sees).
// +y is toward the walkway, i.e. toward the viewer. The rack runs back to
// y = 200, the gantry rail plane is at y = 520.
//
// Render:
//   openscad -o gantry_explainer.png --imgsize=3200,1800 \
//            --camera=<...> -D panel=0 block4_gantry_explainer.scad
// ============================================================

include <../engine/params.scad>
use <../engine/cbdoo_lib.scad>
$fn = 28;

panel = 0;

// ---------------- geometry, all traced back to params.scad ----------------
PX   = B4_pitch_x;      // 180  column pitch
PZ   = B4_pitch_z;      // 190  tier pitch
BW   = B4_bin_w;        // 150  bin width
BD   = B4_bin_d;        // 200  bin depth
TH   = B4_worktop_h;    // 850  tier-0 shelf
GH   = B4_gantry_h;     // 1950 X rail height

LIP  = 45;              // order_bin front lip, from cbdoo_lib
BH   = 118;             // order_bin body height
SLAB = 6;               // shelf slab thickness
OPEN = PZ - LIP - SLAB; // 139  the front opening a pouch must go through

// the gantry, as drawn in block4_sorting_shipping_v4:
//   rail at y 560 absolute, bins at y 40..240 absolute
//   -> rail sits 320 mm in front of the bin back, 520 in front of the lip
RAIL_Y = 520;
REACH  = 360;           // L-arm, rail plane back to the arm end
BUCK_R0 = 60;           // bucket, truncated cone
BUCK_R1 = 84;
BUCK_H  = 150;
BUCK_BACK = 110;        // bucket axis, behind the arm end
BUCK_DROP = 150;        // bucket base, below the arm end
TIP_DEG = 52;

// the frame everything is measured against: target = tier 2, middle column
TGT_T = 2;
TGT_Z = TH + TGT_T * PZ;                  // 1230  bin floor
SHELF_ABOVE = TGT_Z + PZ - SLAB;          // 1414  underside of the tier-3 slab
PIVOT_Z = TGT_Z + BUCK_DROP;              // 1380  arm end when serving tier 2

// board layout
FRAME_DX = 1500;        // pitch between the 5 motion frames
ROW_Y    = -2600;       // pitch between panels, going away from the viewer

// ============================================================
// SECTION A — shared drawing helpers
// ============================================================

// floor caption, reads from the +y (walkway) side
module cap(txt, size = 90, col = C_DIM(), h = 2)
    color(col) linear_extrude(h) text(txt, size = size);

// panel title
module title(txt, size = 210)
    color(C_BLUE()) linear_extrude(4) text(txt, size = size);

// the light slab each panel stands on, so panels read as separate objects
module plinth(w, d, x0 = -300, y0 = -700)
    color([0.90, 0.91, 0.93]) translate([x0, y0, -16]) cube([w, d, 12]);

// straight leader line between two points, for exploded callouts
module leader(p0, p1, r = 5)
    color(C_DIM()) hull() { translate(p0) sphere(r); translate(p1) sphere(r); }

// numbered disc standing up, facing +y
module callout(n, r = 62) {
    color(C_BLUE()) translate([0, 9, 0]) rotate([90, 0, 0]) cylinder(h = 9, r = r);
    color(C_WHITE()) translate([0, -0.5, 0]) rotate([90, 0, 0]) linear_extrude(1.5)
        text(str(n), size = r * 1.15, halign = "center", valign = "center");
}

// standing text panel facing +y — used for per-frame notes
module note(lines, size = 68, lead = 92, col = C_DIM())
    color(col) for (i = [0 : len(lines) - 1])
        translate([0, 0, -i * lead]) rotate([90, 0, 0]) linear_extrude(2)
            text(lines[i], size = size);

// a red interference marker: this volume is where two solids share space
module clash(w, d, h)
    color([0.85, 0.10, 0.10, 0.55]) cube([w, d, h]);

// vertical dimension line with arrowheads, drawn in the XZ plane facing +y
module dim_z(len, label, size = 70) {
    color(C_DIM()) rotate([90, 0, 0]) {
        translate([-3, 0, 0]) cube([6, len, 2]);
        for (e = [0, len - 4]) translate([-46, e, 0]) cube([92, 4, 2]);
        linear_extrude(2) polygon([[0, 6], [30, 78], [-30, 78]]);
        translate([0, len, 0]) linear_extrude(2) polygon([[0, -6], [30, -78], [-30, -78]]);
        translate([54, len / 2 - size * 0.4, 0]) linear_extrude(2) text(label, size = size);
    }
}

// ============================================================
// SECTION B — the rack, as a 3-column slice
//
// The real rack is 22 columns. Three is enough to show a bin, its
// neighbours and the shelf above it, which is all any of these panels
// is arguing about. Bin front lip at y = 0, back at y = BD.
// ============================================================

module rack_slice(cols = 3, t0 = 1, tn = 3, tgt_c = 1, tgt_t = 2, tgt_state = 1,
                  fill = true) {
    span = (cols - 1) * PX + BW;

    // uprights, front pair and back pair
    color(C_ALU()) for (xx = [-20, span - 20]) for (yy = [-20, BD])
        translate([xx, yy, 0]) post40(TH + (tn + 1) * PZ + 40);

    // shelves: one under each served tier, plus the one ABOVE the top tier,
    // because the shelf above is the part that every failure in this block
    // turns out to be about.
    color(C_GREY()) for (t = [t0 : tn + 1])
        translate([-20, -20, TH + t * PZ - SLAB]) cube([span + 40, BD + 40, SLAB]);

    // bins. Only the target lights; the rest are dark so the eye goes to it.
    for (t = [t0 : tn]) for (c = [0 : cols - 1]) {
        st = (c == tgt_c && t == tgt_t) ? tgt_state : -1;
        translate([c * PX + BW, BD, TH + t * PZ]) rotate([0, 0, 180]) order_bin(st);
    }

    // a couple of pouches already landed, so a bin reads as a bin
    if (fill) for (p = [[0, 1], [2, 3], [0, 3]])
        translate([p[0] * PX + 22, 60, TH + p[1] * PZ + 5])
            rotate([0, 0, 90 + (p[0] * 13) % 12 - 6])
                doypack_flat(96, 168, 40, [0.22, 0.56, 0.28]);
}

// ============================================================
// SECTION C — the gantry, drawn properly
//
// block4_sorting_shipping_v4's gantry_head is a massing block: a slab for
// the column and a cone for the bucket. That was enough to find the clash.
// It is not enough to answer "how does it work", so this is the same
// machine with its actual parts on it.
// ============================================================

// V-slot X rail with its hazard strip and the belt run underneath
module x_rail(len) {
    translate([0, 0, GH]) extr40(len);
    translate([0, 0, GH + 43]) hazard_strip(len);
    color(C_BLUE()) translate([0, -14, GH + 4]) cube([len, 12, 26]);   // belt / rack
    color(C_ALU_D()) for (xx = [0, len - 60])                          // end plates
        translate([xx, -30, GH - 40]) cube([60, 100, 120]);
}

// the X carriage: plate, four V-wheels, closed-loop NEMA23, pinion
module x_carriage() {
    color(C_ALU_D()) translate([-95, -6, GH - 14]) cube([190, 14, 108]);   // plate
    color(C_DARK()) for (xx = [-64, 44]) for (zz = [GH + 4, GH + 66])      // V-wheels
        translate([xx, 6, zz]) rotate([-90, 0, 0]) cylinder(h = 16, r = 14);
    translate([-30, 66, GH - 96]) rotate([0, 0, 0]) nema23();              // X motor
    color(C_STEEL()) translate([0, 52, GH + 10]) rotate([-90, 0, 0]) cylinder(h = 34, r = 19);
    color([0.13, 0.14, 0.16]) translate([-88, 22, GH - 150]) cube([70, 50, 96]); // CL57T driver
}

// the Z column hanging off the carriage, with its own motor and screw
module z_column(top, bot) {
    h = top - bot;
    color(C_ALU()) translate([-40, 0, bot]) rotate([0, -90, 0]) rotate([0, 0, 0])
        translate([0, 0, -40]) cube([h, 40, 40]);                          // 40x40 upright
    color(C_ALU()) translate([-40, 44, bot]) cube([80, 40, h]);            // second upright
    translate([-30, 92, top - 80]) nema23();                               // Z motor on top
    color(C_STEEL()) translate([0, 62, bot]) cylinder(h = h - 40, r = 8);  // lead screw
    color(C_DARK()) translate([-56, -4, bot - 40]) cube([112, 96, 46]);    // Z carriage block
}

// the L-arm, the tipper servo, the bucket and the QR head.
// tip = 0 carried, 1 fully tipped. Everything is hung off the arm END, at
// (0, RAIL_Y - REACH, z), because that is the pivot the sweep is about.
module tipper(z, tip = 0, ghost = false) {
    end_y = RAIL_Y - REACH;
    translate([0, end_y, z]) {
        // the arm itself, reaching back over the rack face
        if (!ghost) {
            color(C_ALU()) translate([-30, 0, 0]) cube([60, REACH, 44]);
            color(C_DARK()) translate([-44, -6, -26]) cube([88, 44, 76]);        // RDS3225 servo
            color([0.10, 0.10, 0.10]) translate([-26, -46, -34]) cube([52, 30, 24]); // GM805-L QR
            color(C_RED()) translate([-6, -48, -30]) cube([12, 3, 16]);          // QR aimer
        }
        // the bucket, rotated about the arm end
        rotate([-tip * TIP_DEG, 0, 0])
            color(ghost ? [0.85, 0.10, 0.10, 0.22] : C_STEEL())
                translate([0, -BUCK_BACK, -BUCK_DROP]) difference() {
                    cylinder(h = BUCK_H, r1 = BUCK_R0, r2 = BUCK_R1);
                    translate([0, 0, 8]) cylinder(h = BUCK_H, r1 = BUCK_R0 - 10, r2 = BUCK_R1 - 10);
                }
    }
}

// the whole head at one instant. z_arm is the arm-end height.
module gantry_at(z_arm, tip = 0) {
    translate([0, RAIL_Y, 0]) {
        x_carriage();
        z_column(GH - 20, z_arm - 60);
    }
    tipper(z_arm, tip);
}

// the two posts and the rail, cut to one frame's width
module gantry_frame(len) {
    for (xx = [-140, len - 40]) translate([xx, RAIL_Y - 20, 0]) post40(GH);
    translate([-140, RAIL_Y - 20, 0]) x_rail(len + 100);
    translate([-60, RAIL_Y + 44, GH + 40]) cable_chain(len - 40);
}

// ============================================================
// PANEL 1 — HOW IT WORKS
//
// Five frames, left to right, one per move of the cycle. Each frame is a
// complete little scene: the same three columns of rack, the same machine,
// one instant apart. Read it like a comic strip.
// ============================================================

MOVES = [
    ["1  CATCH",  ["B3's slide drops the sealed", "pouch into the bucket.", "The GM805-L reads its QR", "on the way down."]],
    ["2  ASK",    ["The ESP32 sends the QR to", "the registry over MQTT.", "It answers with a column", "and a tier. Nothing more."]],
    ["3  TRAVEL", ["X runs to the column.", "4190 mm of rail, closed-loop", "because a skipped belt on a", "4 m axis is silent otherwise."]],
    ["4  CLIMB",  ["Z lifts the arm to the tier.", "Arm end stops 150 mm above", "the bin floor, 360 mm back", "from the rail plane."]],
    ["5  TIP",    ["The servo rotates the bucket", "52 deg and the pouch slides", "out. THIS IS THE MOVE THAT", "DOES NOT FIT — see panel 3."]],
];

module panel1() {
    span = 2 * PX + BW;
    plinth(FRAME_DX * 5 + 500, 2000, -320, -900);
    translate([-260, -820, 0]) title("PANEL 1 — HOW THE GANTRY WORKS, MOVE BY MOVE");
    translate([-260, -1080, 0]) cap("three columns of the real 22-column rack, at real height. one frame per move.", 76);

    for (i = [0 : 4]) translate([i * FRAME_DX, 0, 0]) {
        // the rack slice. It goes amber on frames 1-4 (order waiting) and
        // green on frame 5, because that is the only thing the operator sees.
        rack_slice(3, 1, 3, 1, TGT_T, i == 4 ? 2 : 1);
        gantry_frame(span);

        // where the head is at this instant.
        //   frames 1-2: parked east, bucket high, loading
        //   frame 3   : mid-travel, drawn part-way across the slice
        //   frame 4   : on the column, arm at tier height
        //   frame 5   : same place, tipped
        xh = i <= 1 ? span + 210 : i == 2 ? span * 0.62 : PX + BW / 2;
        zh = i <= 2 ? GH - 300 : PIVOT_Z;
        translate([xh, 0, 0]) gantry_at(zh, i == 4 ? 1 : 0);

        // the pouch: in the air on 1, in the bucket on 2-4, in the bin on 5
        if (i == 0) translate([span + 210, RAIL_Y - REACH - 110, GH - 120])
            rotate([64, 0, 0]) doypack(96, 168, 40, [0.85, 0.25, 0.25]);
        if (i >= 1 && i <= 3) translate([xh, RAIL_Y - REACH - 110, zh - 100])
            rotate([16, 0, 0]) doypack(96, 168, 40, [0.85, 0.25, 0.25]);
        if (i == 4) translate([PX + 24, 62, TGT_Z + 5]) rotate([0, 0, 96])
            doypack_flat(96, 168, 40, [0.85, 0.25, 0.25]);

        // the incoming slide, only on frame 1
        if (i == 0) color(C_STEEL()) translate([span + 300, RAIL_Y - 300, GH + 30])
            rotate([0, -26, 0]) cube([420, 300, 10]);

        // frame label + note, standing at the front of the plinth
        translate([0, -260, 660]) {
            color(C_BLUE()) rotate([90, 0, 0]) linear_extrude(3) text(MOVES[i][0], size = 118);
            translate([0, 0, -170]) note(MOVES[i][1], 62, 84,
                i == 4 ? [0.78, 0.12, 0.12] : C_DIM());
        }
        translate([span / 2, -560, 0]) callout(i + 1);
    }
}

// ============================================================
// PANEL 2 — THE MACHINE, PULLED APART
//
// Same head as panel 1, exploded along +y (toward the viewer) so nothing
// hides behind anything. Numbered, with the price where there is one.
// ============================================================

PARTS = [
    [1,  "X rail — V-slot 40x40, 4190 mm",              "part of the EUR 1650 gantry"],
    [2,  "X carriage — 4 V-wheels on a 190 mm plate",   ""],
    [3,  "X motor — NEMA23 CLOSED LOOP + CL57T",        "closed loop only on X: it is the 4 m axis"],
    [4,  "Z column — 2 x 40x40, 1100 mm of travel",     ""],
    [5,  "Z motor — NEMA23 open loop + lead screw",     "Z is short and gravity-loaded, open loop is fine"],
    [6,  "L-arm — 360 mm, reaches over the rack face",  "this is the Y axis the X-Z gantry does not have"],
    [7,  "Tipper servo — RDS3225, 25 kg-cm",            "EUR 90 with the bucket"],
    [8,  "Bucket — 150 tall, 120 -> 168 mm mouth",      "THE PART THAT DOES NOT FIT"],
    [9,  "QR head — GROW GM805-L, TTL UART",            "EUR 15, reads the pouch mid-flight"],
    [10, "Cable chain — igus e-chain, 4 m",             ""],
    [11, "Controller — ESP32 + FluidNC + 48 V PSU",     "same firmware family as B1's SORT-CTRL"],
];

module panel2() {
    plinth(6200, 3000, -400, -1500);
    translate([-340, -1420, 0]) title("PANEL 2 — EVERY PART OF THE GANTRY, PULLED APART");
    translate([-340, -1680, 0]) cap("exploded toward the viewer. nothing is hidden behind anything.", 76);

    // ---- the assembled machine on the left, for reference ----
    translate([0, 0, 0]) {
        rack_slice(3, 1, 3, 1, TGT_T, 1);
        gantry_frame(2 * PX + BW);
        translate([PX + BW / 2, 0, 0]) gantry_at(PIVOT_Z, 0);
        translate([0, -900, 0]) cap("ASSEMBLED", 130, C_BLUE());
    }

    // ---- the same machine, apart, on the right ----
    EX = 2600;                        // explode origin, x
    translate([EX, 0, 0]) {
        // 1 rail
        translate([0, 1500, 0]) x_rail(900);
        leader([420, 1500, GH], [420, 1500, GH + 420]);
        translate([420, 1500, GH + 480]) callout(1);

        // 2+3 carriage and its motor, dropped forward and down
        translate([300, 1050, -430]) { x_carriage(); }
        leader([300, 1050, GH - 430], [300, 1050, GH + 200]);
        translate([300, 1050, GH + 260]) callout(2);
        translate([300, 900, GH - 620]) callout(3);

        // 4+5 Z column
        translate([700, 620, -300]) z_column(GH - 20, PIVOT_Z - 60);
        translate([700, 620, GH - 200]) callout(4);
        translate([840, 500, GH - 380]) callout(5);

        // 6+7+8+9 the arm assembly, spread out below
        translate([1180, 300, PIVOT_Z - 260]) {
            color(C_ALU()) translate([-30, 0, 0]) cube([60, REACH, 44]);       // 6 arm
            translate([-160, 60, 0]) callout(6);
        }
        translate([1180, 60, PIVOT_Z - 560]) {
            color(C_DARK()) cube([88, 44, 76]);                                 // 7 servo
            translate([-140, 20, 30]) callout(7);
        }
        translate([1580, 120, PIVOT_Z - 900]) {
            color(C_STEEL()) difference() {                                     // 8 bucket
                cylinder(h = BUCK_H, r1 = BUCK_R0, r2 = BUCK_R1);
                translate([0, 0, 8]) cylinder(h = BUCK_H, r1 = BUCK_R0 - 10, r2 = BUCK_R1 - 10);
            }
            translate([-190, 0, 70]) callout(8);
        }
        translate([1900, 60, PIVOT_Z - 480]) {
            color([0.10, 0.10, 0.10]) cube([52, 30, 24]);                       // 9 QR
            color(C_RED()) translate([18, -4, 4]) cube([12, 3, 16]);
            translate([-130, 15, 12]) callout(9, 48);
        }

        // 10 cable chain
        translate([300, 1500, 300]) cable_chain(760);
        translate([180, 1500, 320]) callout(10, 52);

        // 11 controller box
        translate([2150, 900, 0]) control_cabinet(380, 210, 520, "FluidNC");
        translate([2100, 900, 640]) callout(11);
    }

    // ---- the parts list, standing at the front ----
    translate([-340, -300, 1560])
        note([for (p = PARTS) str(p[0], "   ", p[1], p[2] == "" ? "" : str("   —  ", p[2]))],
             62, 96);
}

// ============================================================
// PANEL 3 — WHY IT BREAKS
//
// The section that killed the design, drawn to scale instead of described.
// Looking along -X: rack on the left going back, bucket sweeping up.
// Ghost buckets at 0, 20, 35 and 52 degrees show the swept envelope.
// ============================================================

module panel3() {
    plinth(4200, 3000, -700, -1500);
    translate([-640, -1420, 0]) title("PANEL 3 — WHY THE BUCKET DOES NOT FIT");
    translate([-640, -1680, 0]) cap("section through the target bin. every ghost is the same bucket, one tip angle apart.", 76);

    // one column of rack, tiers 1..3, drawn thin so the section reads
    color(C_GREY()) for (t = [1 : 4])
        translate([-20, -20, TH + t * PZ - SLAB]) cube([BW + 40, BD + 40, SLAB]);
    color(C_ALU()) for (yy = [-20, BD]) translate([-20, yy, 0]) post40(TH + 4 * PZ);
    translate([BW, BD, TGT_Z]) rotate([0, 0, 180]) order_bin(1);

    // the arm at its serving height, with the bucket carried level
    translate([BW / 2, 0, 0]) {
        tipper(PIVOT_Z, 0);

        // the sweep: ghosts every 13 degrees up to the full 52
        for (f = [0.25, 0.5, 0.75, 1.0]) tipper(PIVOT_Z, f, ghost = true);

        // where the fully-tipped bucket's far rim ends up:
        //   rim starts at (y -194, z 0) relative to the arm end
        //   at -52 deg  ->  z' = -(-194)*sin52 = +153
        // so the top of the bucket is 153 mm ABOVE the pivot, at 1533,
        // while the shelf above the bin starts at 1414. 119 mm of solid.
        translate([-BW / 2 - 20, -20, SHELF_ABOVE])
            clash(BW + 40, BD + 40, PIVOT_Z + 153 - SHELF_ABOVE);
    }

    // dimensions that make the argument
    translate([BW + 320, -20, SHELF_ABOVE]) dim_z(119, "119 mm INTO THE SHELF", 76);
    translate([BW + 620, -20, TGT_Z + LIP]) dim_z(OPEN, str(OPEN, " mm opening"), 70);
    translate([BW + 900, -20, TGT_Z]) dim_z(PZ, str(PZ, " mm tier pitch"), 70);

    // the pouch, for scale — it is taller than the hole it must go through
    translate([BW + 1300, 40, TGT_Z]) doypack(96, 168, 40, [0.85, 0.25, 0.25]);
    translate([BW + 1240, 40, TGT_Z - 130]) rotate([90, 0, 0]) linear_extrude(2)
        text("pouch 168 mm", size = 62);

    translate([-640, -300, 1500]) note([
        "THE ARITHMETIC, from block4_sorting_shipping_v4:",
        "",
        "  bucket is 150 tall, mouth 168 across, hung 110 mm",
        "  BEHIND the arm end and 150 mm BELOW it.",
        "",
        "  tipping rotates it -52 deg about the arm end.",
        "  far rim starts at y -194 -> lifts to z +153.",
        "",
        "  arm end serving tier 2 sits at 1380.",
        "  bucket top when tipped   = 1380 + 153 = 1533",
        "  underside of tier-3 slab = 1230 + 190 - 6 = 1414",
        "  INTERFERENCE            = 119 mm of solid shelf",
        "",
        "  and it cannot go through the face instead:",
        "  the opening is 139 mm, the bucket is 150 deep",
        "  and 168 across its mouth. Neither route exists.",
    ], 62, 88, [0.60, 0.10, 0.10]);
}

// ============================================================
// PANEL 4 — THREE END EFFECTORS THAT ACTUALLY CLEAR THE SHELF
//
// The bucket fails because it rotates a tall object inside a 190 mm slot.
// Every fix below removes the rotation. All three keep the same X-Z gantry,
// the same rail, the same rack — only the last 200 mm of the machine changes.
// ============================================================

// FIX A — powered belt. The pouch lies FLAT on a short belt at bin-mouth
// height. The belt runs, the pouch shoots through the front opening. No
// rotation at all, so nothing ever rises above the arm.
module fix_belt(run = 0) {
    color(C_ALU()) translate([-90, 0, -18]) cube([180, 300, 12]);          // deck
    color(C_STEEL()) for (yy = [16, 284]) translate([0, yy, 0])
        rotate([0, 90, 0]) translate([0, 0, -80]) cylinder(h = 160, r = 16);
    color(C_BELT()) translate([-80, 16, 14]) cube([160, 268, 4]);          // top run
    color(C_BELT()) translate([-80, 16, -20]) cube([160, 268, 4]);         // return
    color(C_DARK()) translate([84, 240, -40]) cube([56, 56, 70]);          // drum motor
    color([0.10, 0.10, 0.10]) translate([-26, 300, -6]) cube([52, 30, 24]); // QR, reads on load
    if (run == 0) translate([-48, 60, 22]) rotate([0, 0, 0])
        doypack_flat(96, 168, 40, [0.85, 0.25, 0.25]);
}

// FIX B — telescoping pusher, which is what a real miniload does. The pouch
// rides on a fixed tray; a paddle on a small belt-driven slide pushes it off
// the front of the tray and into the bin. Stroke 220 mm.
module fix_push(stroke = 0) {
    color(C_ALU()) translate([-95, 0, -14]) cube([190, 320, 10]);          // tray
    color(C_ALU_D()) translate([-110, 40, -60]) cube([26, 260, 46]);       // slide rail
    color(C_ALU_D()) translate([84, 40, -60]) cube([26, 260, 46]);
    translate([0, 300 - stroke, 0]) {
        color(C_BLUE()) translate([-86, 0, -6]) cube([172, 14, 96]);       // paddle
        color(C_DARK()) translate([-104, -6, -46]) cube([208, 26, 40]);    // carrier
    }
    color(C_DARK()) translate([-40, 316, -56]) cube([80, 44, 52]);         // slide motor
    if (stroke < 120) translate([-48, 90, -4]) doypack_flat(96, 168, 40, [0.85, 0.25, 0.25]);
}

// FIX C — vacuum head. Holds the pouch FACE-ON, flat against a plate, and
// carries it in like a card into a slot. Needs a vacuum source; see the
// air question. Four bellows cups because a filled pouch is not flat.
module fix_vac(held = true) {
    color(C_ALU_D()) translate([-80, -10, -70]) cube([160, 16, 150]);      // backing plate
    for (p = [[-46, 44], [46, 44], [-46, -22], [46, -22]])
        color([0.16, 0.16, 0.18]) translate([p[0], 6, p[1]]) rotate([-90, 0, 0]) {
            cylinder(h = 22, r = 8);
            translate([0, 0, 22]) cylinder(h = 14, r1 = 20, r2 = 26);      // bellows cup
            translate([0, 0, 30]) cylinder(h = 10, r1 = 24, r2 = 30);
        }
    color(C_GREY()) translate([-56, -74, 60]) cube([112, 64, 56]);         // electric pump
    color(C_GREEN()) translate([-20, -78, 76]) cube([40, 6, 14]);          // 24 V, no air
    if (held) translate([-48, 44, -66]) rotate([-90, 0, 0])
        doypack(96, 168, 40, [0.85, 0.25, 0.25]);
}

FIXES = [
    ["A   BELT SHOOTER", [
        "The pouch lies FLAT and is fired in",
        "by a 160 mm drum-motor belt.",
        "",
        "Rotation: none. Nothing ever rises",
        "above the arm, so the shelf above",
        "is never touched.",
        "",
        "Insertion height: 45 mm above the",
        "bin floor. Clearance to the shelf",
        "above: 139 - 46 = 93 mm.",
        "",
        "Cost: ~EUR 60 drum motor + frame.",
        "Risk: a light pouch can bounce out",
        "of a 200 mm deep bin. Needs a back",
        "stop, which the bin already has."]],
    ["B   PUSHER  (what a miniload does)", [
        "The pouch rides on a fixed tray. A",
        "paddle on a 220 mm slide pushes it",
        "off the front, into the bin.",
        "",
        "This is a load handling device, the",
        "same idea as a telescopic fork on a",
        "real AS/RS mast — just single-sided",
        "and 1/50th the cost.",
        "",
        "Rotation: none. Stroke is horizontal",
        "and stays inside the tier slot.",
        "",
        "Cost: ~EUR 80 slide + stepper.",
        "Risk: slowest of the three. Adds",
        "about 1.2 s per pouch."]],
    ["C   VACUUM HEAD", [
        "Holds the pouch FACE-ON against a",
        "plate, carries it in like a card,",
        "releases. 4 BELLOWS cups — flat cups",
        "fail on a filled pouch's wrinkles.",
        "",
        "Rotation: none, but the whole head",
        "must enter the 139 mm opening, so",
        "the plate has to be under 130 mm.",
        "",
        "Cost: EUR 150-400 for an electric",
        "vacuum generator (NO compressor),",
        "EUR 40 for a venturi (needs air).",
        "",
        "Risk: highest. Vacuum on wrinkled",
        "film is the classic failure mode."]],
];

module panel4() {
    plinth(5400, 3200, -400, -1700);
    translate([-340, -1620, 0]) title("PANEL 4 — THREE END EFFECTORS THAT CLEAR THE SHELF");
    translate([-340, -1880, 0]) cap("same gantry, same rack. only the last 200 mm of the machine changes. none of the three rotates.", 76);

    for (i = [0 : 2]) translate([i * 1700, 0, 0]) {
        // one column of rack per fix, so each is shown doing the real job
        color(C_GREY()) for (t = [1 : 3])
            translate([-20, -20, TH + t * PZ - SLAB]) cube([BW + 40, BD + 40, SLAB]);
        color(C_ALU()) for (yy = [-20, BD]) translate([-20, yy, 0]) post40(TH + 3 * PZ);
        translate([BW, BD, TGT_Z]) rotate([0, 0, 180]) order_bin(1);

        // the arm stub carrying the effector, at the bin mouth
        color(C_ALU()) translate([BW / 2 - 30, BD + 40, TGT_Z + LIP + 30]) cube([60, 300, 40]);

        translate([BW / 2, BD - 40, TGT_Z + LIP + 26]) {
            if (i == 0) fix_belt();
            if (i == 1) fix_push(60);
            if (i == 2) fix_vac();
        }

        // the pouch after it has been placed, in the bin below
        translate([16, 60, TGT_Z + 5]) rotate([0, 0, 92])
            doypack_flat(96, 168, 40, [0.22, 0.56, 0.28]);

        translate([-40, -300, 900]) {
            color(C_BLUE()) rotate([90, 0, 0]) linear_extrude(3) text(FIXES[i][0], size = 96);
            translate([0, 0, -160]) note(FIXES[i][1], 58, 78);
        }
        translate([BW / 2, -620, 0]) callout(i + 1);
    }
}

// ============================================================
// PANEL 5 — THE ROBOT ARM OPTION
//
// An arm does not have the bucket problem: it can present a pouch
// face-on and insert it straight. It has a different problem, and the
// panel exists to show it at scale rather than assert it.
//
// The rack face is 3930 mm wide. A cheap 6-axis arm reaches 500-850 mm.
// So a static arm serves ONE cluster of columns and nothing else.
// ============================================================

// a plain 6-axis arm, roughly UR-proportioned, posed reaching at the rack.
// a = [shoulder lift, elbow, wrist] in degrees.
module arm6(a = [-38, 74, -36], reach_col = 0) {
    color(C_DARK()) cylinder(h = 60, r = 90);                       // base
    translate([0, 0, 60]) {
        color(C_WHITE()) cylinder(h = 130, r = 74);                  // J1 turret
        translate([0, 0, 130]) rotate([a[0], 0, 0]) {
            color([0.20, 0.22, 0.26]) translate([-52, -52, 0]) cube([104, 104, 40]);
            color(C_WHITE()) translate([0, 0, 40]) cylinder(h = 420, r = 52);   // upper arm
            translate([0, 0, 460]) rotate([a[1], 0, 0]) {
                color([0.20, 0.22, 0.26]) translate([-46, -46, -30]) cube([92, 92, 60]);
                color(C_WHITE()) cylinder(h = 360, r = 44);                     // forearm
                translate([0, 0, 360]) rotate([a[2], 0, 0]) {
                    color([0.20, 0.22, 0.26]) cylinder(h = 90, r = 40);         // wrist
                    translate([0, 0, 90]) fix_vac(true);                        // tool
                }
            }
        }
    }
}

module panel5() {
    span = 6 * PX + BW;                       // 7 columns of rack, ~1230 mm
    plinth(6400, 3400, -500, -1800);
    translate([-440, -1720, 0]) title("PANEL 5 — THE ROBOT ARM, AND WHY IT NEEDS A RAIL");
    translate([-440, -1980, 0]) cap("the arm solves the tipping problem and inherits a reach problem. drawn at scale.", 76);

    // seven columns of the real rack
    color(C_ALU()) for (xx = [-20, span - 20]) for (yy = [-20, BD])
        translate([xx, yy, 0]) post40(TH + 4 * PZ + 40);
    color(C_GREY()) for (t = [1 : 4])
        translate([-20, -20, TH + t * PZ - SLAB]) cube([span + 40, BD + 40, SLAB]);
    for (t = [1 : 3]) for (c = [0 : 6])
        translate([c * PX + BW, BD, TH + t * PZ]) rotate([0, 0, 180])
            order_bin(c == 3 && t == TGT_T ? 1 : -1);

    // the arm, on a pedestal in front of the rack
    AX = 3 * PX + BW / 2;
    translate([AX, RAIL_Y + 320, 0]) {
        color(C_ALU_D()) translate([-160, -160, 0]) cube([320, 320, 620]);      // pedestal
        translate([0, 0, 620]) rotate([0, 0, 180]) arm6();
    }

    // the reach limit, drawn on the floor as a ring. 850 mm is a UR5e.
    // Everything outside this ring is a bin the arm cannot touch.
    color([0.78, 0.12, 0.12]) translate([AX, RAIL_Y + 320, 0])
        difference() { cylinder(h = 4, r = 850); cylinder(h = 9, r = 820); }
    color([0.95, 0.58, 0.08]) translate([AX, RAIL_Y + 320, 0])
        difference() { cylinder(h = 4, r = 1300); cylinder(h = 9, r = 1274); }

    // the 7th axis that fixes it: a linear rail along the whole rack face
    translate([-300, RAIL_Y + 620, 0]) {
        color(C_ALU_D()) cube([span + 700, 300, 180]);
        color(C_DARK()) for (xx = [40, span + 480]) translate([xx, 40, 180]) cube([180, 220, 40]);
        color(C_STEEL()) for (yy = [60, 220]) translate([0, yy, 180]) cube([span + 700, 30, 24]);
        color(C_YEL()) translate([0, -30, 0]) cube([span + 700, 30, 180]);
    }
    translate([-300, RAIL_Y + 980, 240]) rotate([90, 0, 0]) linear_extrude(3)
        color(C_DIM()) text("7th axis — a 4 m linear rail. This is the expensive part, not the arm.", size = 74);

    translate([-440, -400, 1700]) note([
        "WHAT THE ARM FIXES",
        "  It presents the pouch FACE-ON and inserts it straight.",
        "  No rotation inside the 190 mm tier slot, so no shelf clash.",
        "  It can also pick from a tote, which the bucket cannot.",
        "",
        "WHAT THE ARM DOES NOT FIX",
        "  Rack face is 3930 mm wide. A cheap 6-axis arm reaches 500-850 mm.",
        "  RED ring  = 850 mm reach (UR5e class). Covers about 9 columns.",
        "  AMBER ring = 1300 mm reach (UR10e class). Covers about 14.",
        "  Neither covers 22. A static arm serves part of the rack and",
        "  the other part needs a second arm or a human.",
        "",
        "  Fixing it means a 7th axis: a 4 m linear rail carrying the arm.",
        "  At that point you have rebuilt the gantry, plus an arm, plus a",
        "  rail that costs more than the arm did.",
        "",
        "THE GEOMETRY NOBODY MENTIONS",
        "  The rack is 240 mm deep and the bin opening is 150 x 139 mm.",
        "  The arm must enter that hole horizontally with its wrist, while",
        "  its elbow stays clear of the shelf above and of the walkway.",
        "  At the top tier (1728 mm) the elbow has to go OVER the rack.",
        "  A 6-axis arm can hold that pose. A 4-axis SCARA cannot.",
    ], 62, 88);
}

// ============================================================
// board
// ============================================================

if (panel == 0 || panel == 1) translate([0, 0, 0])          panel1();
if (panel == 0 || panel == 2) translate([0, ROW_Y, 0])      panel2();
if (panel == 0 || panel == 3) translate([0, ROW_Y * 2, 0])  panel3();
if (panel == 0 || panel == 4) translate([0, ROW_Y * 3, 0])  panel4();
if (panel == 0 || panel == 5) translate([0, ROW_Y * 4, 0])  panel5();
