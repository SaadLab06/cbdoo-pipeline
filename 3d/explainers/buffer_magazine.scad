// buffer_magazine.scad  BM-1: the 3D printed elevator magazine for doypacks
// Explainer model, not a fabrication file.
// One bag per printed shelf. No bag ever carries another bag's weight,
// no pile, no bridging. The "gate" is the rack riding a printer-class
// Z axis: index down one pitch per arriving bag, present any slot to a
// fixed pusher that shoves the bag out to the pan ramp.
//
// show = 1  one printed section, cutaway, one bag seated (default)
// show = 2  whole machine: mast, 3 sections, entry chute, pusher, pan
show = 1;

// ---- bag, 20 g worst case. PLACEHOLDERS, MEASURE WITH CALIPERS ----
bag_w   = 160;    // width
bag_l   = 230;    // mouth to gusset
bump    = 30;     // max thickness at the gusset, filled

// ---- design params ----
wall    = 3;      // print wall
clr     = 7;      // vertical clearance over the bump
funnel  = 12;     // entry chamfer, each side
tilt    = 15;     // shelf tilt, bag seats against the spine by gravity
shelf_d = 100;    // shelf depth, bag nose overhangs the open front
nslots  = 6;      // slots per printed section
pitch   = bump + wall + clr;           // 40
sec_h   = nslots * pitch;              // 240, fits a 250 print bed
sec_w   = bag_w + 2*(wall + funnel);   // 190

module bagwedge() {
  color("#a8241b") hull() {
    translate([10, 8, 0]) cube([bag_w - 20, 40, bump]);       // gusset end
    translate([20, bag_l * 0.60, 0]) cube([bag_w - 40, 6, 8]); // mouth end
  }
}

module shelf() {
  // finger floor with three raised rails, less contact, less static
  color("#d0d0d0") cube([bag_w + 2*3, shelf_d, 2.5]);
  for (fx = [0.12, 0.5, 0.88])
    color("#9a9a9a")
      translate([(bag_w + 6) * fx - 1.5, 0, 2.5]) cube([3, shelf_d, 1.5]);
}

module slotgroup(cut = false, bag_at = -1) {
  drop = shelf_d * sin(tilt);   // how far the spine end sits below the front
  // spine at the back with one push window per slot
  difference() {
    color("#c4c4c4") translate([0, shelf_d, 0]) cube([sec_w, 2*wall, sec_h]);
    for (i = [0:nslots-1])
      translate([sec_w/2 - bag_w*0.2, shelf_d - 1, i*pitch + 6])
        cube([bag_w*0.4, 2*wall + 2, 22]);
  }
  // side walls, near wall omitted in cutaway so the slots read
  color("#c4c4c4") translate([sec_w - wall, 0, 0])
    cube([wall, shelf_d + 2*wall, sec_h]);
  if (!cut)
    color("#c4c4c4") cube([wall, shelf_d + 2*wall, sec_h]);
  // funnel lead-in wedges flaring the open front edge, one per wall
  color("#b0b0b0") linear_extrude(height = sec_h)
    polygon([[wall, -10], [wall, 0], [wall + funnel, 0]]);
  color("#b0b0b0") linear_extrude(height = sec_h)
    polygon([[sec_w - wall, -10], [sec_w - wall, 0], [sec_w - wall - funnel, 0]]);
  // tilted shelves, front edge high, spine edge low
  for (i = [0:nslots-1]) {
    translate([wall + funnel, 0, i*pitch + 3 + drop])
      rotate([-tilt, 0, 0]) shelf();
    if (i == bag_at)
      translate([wall + funnel + 3, 2, i*pitch + 3 + drop + 4])
        rotate([-tilt, 0, 0]) bagwedge();
  }
}

module machine() {
  rackz = 180;                  // rack mid-stroke
  // mast, printer-class 2020 extrusion, and its foot
  color("#6e6e6e") translate([sec_w/2 - 10, shelf_d + 2*wall + 8, 0])
    cube([20, 20, 1050]);
  color("#6e6e6e") translate([sec_w/2 - 90, shelf_d + 2*wall + 4, 0])
    cube([180, 30, 12]);
  // carriage plate
  color("#8a8a8a") translate([sec_w/2 - 45, shelf_d + 2*wall + 2, rackz - 14])
    cube([90, 6, 3 * sec_h + 24]);
  // three stacked sections, one bag riding in the middle section
  translate([0, 0, rackz]) {
    slotgroup(false, -1);
    translate([0, 0, sec_h])     slotgroup(false, 2);
    translate([0, 0, 2 * sec_h]) slotgroup(false, -1);
  }
  // fixed entry chute at the top of the stroke, fed by the worker's belt
  color("#9a9a9a") translate([wall + funnel - 6, -235, 985])
    cube([bag_w + 12, 150, 8]);                    // belt end, iconic
  color("#b0b0b0") translate([wall + funnel - 6, -95, 975])
    rotate([-27, 0, 0]) cube([bag_w + 12, 120, 5]); // slide down into the slot
  color("#a8241b") translate([wall + funnel + 6, -80, 985])
    rotate([-27, 0, 0]) cube([bag_w - 30, 70, 16]); // bag on its way in
  // fixed pusher one pitch below the entry, behind the spine
  color("#6e6e6e") translate([sec_w/2 - 30, shelf_d + 2*wall + 30, 880])
    cube([60, 70, 40]);
  color("#8a8a8a") translate([sec_w/2 - bag_w*0.18, shelf_d + 2*wall + 2, 886])
    cube([bag_w*0.36, 30, 26]);
  // exit ramp from the front face down to the pan
  color("#b0b0b0") translate([wall + funnel - 6, -20, 700])
    rotate([-115, 0, 0]) cube([bag_w + 12, 640, 5]);
  // the pan, unchanged, the arm picks from here
  color("#c8b89a") translate([sec_w/2, -260, 60]) cylinder(h = 16, d = 340);
  color("#a8241b") translate([sec_w/2 - 60, -300, 76]) cube([120, 80, 14]);
}

if (show == 1) slotgroup(true, 2);
else machine();
