// Just the gantry + the table under it, pulled out of the frozen model, for the supplier.
// Nothing new is modelled here. Edit 3d/explainers/toproom_showcase.scad.
//
// Render (from repo root):
//   E:/OpenSCAD/openscad.exe -o png/Gantry_3D_Iso.png --imgsize=1600,1100 \
//     --colorscheme=Tomorrow --projection=p --camera=2000,6900,700,62,0,-28,5100 \
//     3d/explainers/gantry_only.scad
//   ...Side:  --camera=2000,6900,780,78,0,-88,4100
//   ...Front: --camera=2000,6900,820,80,0,0,4700
//   ...Close: --camera=2050,6300,900,70,0,-35,2600
use <toproom_showcase.scad>
gantry();
cell_table();
