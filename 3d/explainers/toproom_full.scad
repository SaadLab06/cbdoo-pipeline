// ============================================================
// CBDOO — THE WHOLE TOP ROOM IN 3D (line + zone E expedition table)
//
// This file composes, it does not model. Everything comes from:
//   3d/explainers/toproom_showcase.scad     -> module toproom_line()   (the frozen line)
//   3d/explainers/expedition_showcase.scad  -> module zone_e()         (the shipping table)
// Edit those. Each exposes its geometry checks as toproom_checks() / zone_e_checks(),
// called from inside its own scene module — so a broken change stops this render too.
//
// Room frame:  u = across (0..4200)   v = along (0..8000, door at v=0)
//              z = up from the floor. Millimetres.
//
// The two figures are the SAME worker at two different moments — the line
// runs unattended while he packs.
//
// Render (from repo root):
//   E:/OpenSCAD/openscad.exe -o png/Full_3D_Overview.png --imgsize=1800,1150 \
//     --colorscheme=Tomorrow --projection=p --camera=2100,4000,300,60,0,20,11500 \
//     3d/explainers/toproom_full.scad
//   ...FromDoor:   --camera=2100,3400,700,72,0,0,9600
//   ...ZoneEinRoom:--camera=2300,2000,700,66,0,-22,6600
//   ...Belts:      --camera=2745,3700,450,62,0,30,6200
//   ...CheckSeal:  --camera=950,5980,550,62,0,18,3800
//   ...Gantry:     --camera=2000,6950,600,60,0,15,5800
//   ...Plan:       --projection=o --camera=2100,4000,0,0,0,0,9200
// ============================================================
use <toproom_showcase.scad>
use <expedition_showcase.scad>

toproom_line(with_shell = true);      // draws the room shell for the full 8000 length
zone_e(with_shell = false, info = false);
