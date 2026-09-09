// FROZEN COPY of the rev F params.scad, kept ONLY so the proposal can render
// the layout that failed. Do not include this from anything that gets built.
// Regenerating params.scad will not touch this file — that is the point.

extrusion = 40;
bench_h = 850;
bench_top_thk = 25;
conveyor_tob = 912;
foot_h = 25;
leg_foot_r = 38;
aisle_min = 600;
walkway_min = 900;
grid_pitch = 1000;

room_length = 10000;
room_width = 3000;
room_height = 3000;
room_wall_clearance = 100;

obstacle_x0 = 8000;
obstacle_x1 = 10000;
obstacle_y0 = 0;
obstacle_y1 = 1200;

floor_x0 = 0;
floor_y0 = 0;
floor_x1 = 10000;
floor_y1 = 3000;
floor_w = 10000;
floor_d = 3000;

line_x0 = 0;
line_x1 = 10000;
line_y0 = 0;
line_y1 = 2900;
line_length = 10000;
line_depth = 2900;

walkway_x0 = 100;
walkway_x1 = 9900;
walkway_y0 = 1000;
walkway_y1 = 2100;
walkway_w = 1100;
walkway_clear_x0 = 100;
walkway_clear_x1 = 9400;
walkway_clear_len = 9300;

// B1 — Labelling (steps 1-6), F (v4), row N
B1_x = 100;
B1_y = 2100;
B1_equip_x0 = 0;
B1_zone_x0 = -100;
B1_equip_x1 = 5220;
B1_zone_x1 = 5320;
B1_equip_y0 = 0;
B1_zone_y0 = -250;
B1_equip_y1 = 800;
B1_zone_y1 = 800;
B1_bench_h = 850;
B1_out_h = 850;

// B2 — Filling (steps 7-15), C (v3), row N
B2_x = 6000;
B2_y = 2100;
B2_equip_x0 = 0;
B2_zone_x0 = -150;
B2_equip_x1 = 3900;
B2_zone_x1 = 4000;
B2_equip_y0 = 0;
B2_zone_y0 = -250;
B2_equip_y1 = 800;
B2_zone_y1 = 800;
B2_cross_x0 = 3400;
B2_cross_x1 = 3900;
B2_cross_y0 = -1700;
B2_cross_y1 = 0;
B2_cross_belt_h = 912;
B2_bench_h = 900;
B2_in_h = 850;
B2_out_h = 912;

// B3 — Check + Seal (steps 16-19), F (v4), row S
B3_x = 6900;
B3_y = 100;
B3_equip_x0 = 0;
B3_zone_x0 = -760;
B3_equip_x1 = 3000;
B3_zone_x1 = 3100;
B3_equip_y0 = 0;
B3_zone_y0 = -100;
B3_equip_y1 = 900;
B3_zone_y1 = 1150;
B3_bench_h = 912;
B3_in_h = 912;
B3_out_h = 909;

// B4 — Sorting + Shipping (steps 21-30), E (v3), row S
B4_x = 100;
B4_y = 100;
B4_equip_x0 = 0;
B4_zone_x0 = -100;
B4_equip_x1 = 6090;
B4_zone_x1 = 6240;
B4_equip_y0 = 0;
B4_zone_y0 = -100;
B4_equip_y1 = 850;
B4_zone_y1 = 1100;
B4_cols = 22;
B4_rows = 5;
B4_pitch_x = 180;
B4_pitch_z = 190;
B4_bin_w = 150;
B4_bin_d = 200;
B4_worktop_h = 850;
B4_gantry_h = 1950;
B4_bench_h = 850;
B4_in_h = 909;
