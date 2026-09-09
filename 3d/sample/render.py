"""Headless Blender render stage for the CV-100 sample slice.

  blender --background --python render.py -- --mode assembled
  blender --background --python render.py -- --mode exploded
  blender --background --python render.py -- --mode steps

OpenSCAD owns the geometry; this file owns only light, material and camera.
"""
import bpy, sys, json, math, pathlib
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(flag, default):
    return argv[argv.index(flag) + 1] if flag in argv else default

HERE = pathlib.Path(bpy.path.abspath("//")) if bpy.data.filepath else pathlib.Path(__file__).parent
P = json.loads((HERE / "params.json").read_text(encoding="utf-8"))
MODE = arg("--mode", "assembled")
SAMPLES = int(arg("--samples", 96))
MM = 0.001


# ---------------------------------------------------------------- scene
def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.film_transparent = False
    sc.render.resolution_x, sc.render.resolution_y = 1800, 1150
    sc.render.image_settings.file_format = "PNG"
    # Standard, not AgX: a technical manual wants clean whites, not filmic rolloff
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.exposure = -0.15
    freestyle(sc)
    return sc


def freestyle(sc):
    """Ink contour lines. Without these, light metal on a light sweep loses all edges."""
    sc.render.use_freestyle = True
    sc.render.line_thickness_mode = "ABSOLUTE"
    sc.render.line_thickness = 1.6
    fs = bpy.context.view_layer.freestyle_settings
    ls = fs.linesets[0] if fs.linesets else fs.linesets.new("ink")
    ls.select_silhouette = ls.select_border = ls.select_crease = True
    ls.select_edge_mark = False
    if ls.linestyle is None:                       # empty scene ships no linestyle
        ls.linestyle = bpy.data.linestyles.new("ink")
    ls.linestyle.color = (0.10, 0.11, 0.13)
    ls.linestyle.thickness = 1.6


def mat(name, rgb, metallic, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    return m


def studio():
    """Light technical rig: near-white sweep + soft 3-point, manual-page look."""
    w = bpy.data.worlds.new("W"); w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.93, 0.94, 0.96, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    bpy.context.scene.world = w

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    floor = bpy.context.object; floor.name = "Floor"
    floor.data.materials.append(mat("floor", (0.87, 0.88, 0.90), 0.0, 0.75))

    for name, loc, rot, size, power in [
        ("key",  (2.6, -3.0, 3.4), (math.radians(48), 0, math.radians(41)), 4.0, 120),
        ("fill", (-3.4, -1.6, 1.9), (math.radians(72), 0, math.radians(-62)), 5.0, 35),
        ("rim",  (-1.2, 3.4, 2.6), (math.radians(122), 0, math.radians(196)), 3.5, 55),
    ]:
        bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot)
        L = bpy.context.object
        L.name, L.data.size, L.data.energy = name, size, power


def load_parts():
    """Import one object per part id, scale mm->m, apply its material."""
    mats = {k: mat(k, v["rgb"], v["metallic"], v["rough"])
            for k, v in P["render_materials"].items()}
    out = {}
    for part in P["parts"]:
        f = HERE / "stl" / f"{part['id']}.stl"
        if not f.exists():
            print(f"  ! missing {f.name}"); continue
        before = set(bpy.data.objects)
        bpy.ops.wm.stl_import(filepath=str(f))
        obj = (set(bpy.data.objects) - before).pop()
        obj.name = part["id"]
        obj.scale = (MM, MM, MM)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(scale=True)
        bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
        obj.data.materials.append(mats[part["render_material"]])
        out[part["id"]] = obj
    return out


def frame(objs, azimuth=52, elev=26, pad=1.28):
    """Drop a 50 mm camera onto the bounding sphere of the visible parts."""
    pts = [o.matrix_world @ Vector(c) for o in objs if not o.hide_render
           for c in o.bound_box]
    lo = Vector((min(p[i] for p in pts) for i in range(3)))
    hi = Vector((max(p[i] for p in pts) for i in range(3)))
    ctr, radius = (lo + hi) / 2, (hi - lo).length / 2

    bpy.ops.object.camera_add()
    cam = bpy.context.object
    cam.data.lens = 50
    # cam.data.angle is the FOV across the LONG edge only. On a wide frame the
    # vertical FOV is much tighter, so fit against whichever is smaller.
    sc = bpy.context.scene
    half_h = cam.data.angle / 2
    half_v = math.atan(math.tan(half_h) * sc.render.resolution_y / sc.render.resolution_x)
    dist = pad * radius / math.tan(min(half_h, half_v))
    a, e = math.radians(azimuth), math.radians(elev)
    cam.location = ctr + Vector((math.cos(a) * math.cos(e),
                                 -math.sin(a) * math.cos(e),
                                 math.sin(e))) * dist
    d = (ctr - cam.location).normalized()
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    return cam


def shoot(name):
    out = HERE / "renders" / f"{name}.png"
    out.parent.mkdir(exist_ok=True)
    bpy.context.scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"  -> {out.name}")


# ---------------------------------------------------------------- modes
def do_assembled():
    fresh(); studio(); objs = load_parts()
    frame(list(objs.values()))
    shoot("cv100_assembled")


def do_hero():
    """Wide crop for the drawing sheet's reference panel."""
    sc = fresh(); studio(); objs = load_parts()
    sc.render.resolution_x, sc.render.resolution_y = 1740, 740
    frame(list(objs.values()), azimuth=58, elev=17, pad=1.05)
    shoot("cv100_hero")


def do_exploded():
    fresh(); studio(); objs = load_parts()
    bpy.data.objects.remove(bpy.data.objects["Floor"])   # parts drop below ground level
    for part in P["parts"]:
        if part["id"] in objs:
            objs[part["id"]].location += Vector(part["explode"]) * MM
    bpy.context.view_layer.update()                      # else matrix_world is stale
    frame(list(objs.values()), azimuth=54, elev=14, pad=1.30)
    shoot("cv100_exploded")


def do_steps():
    """One frame per build step: parts added this step in colour, prior in grey."""
    fresh(); studio(); objs = load_parts()
    ghost = mat("ghost", (0.62, 0.63, 0.65), 0.0, 0.75)
    live = {i: list(o.data.materials) for i, o in objs.items()}
    cam_objs = list(objs.values())
    frame(cam_objs, azimuth=48, elev=30, pad=1.30)   # one fixed camera for all steps

    placed = set()
    for step in P["build_steps"]:
        placed |= set(step["parts"])
        # An adjustment-only step adds nothing, so "new parts" would grey out the
        # whole machine. Show those steps fully finished instead.
        highlight = set(step["parts"]) or placed
        for pid, o in objs.items():
            o.hide_render = pid not in placed
            o.data.materials.clear()
            o.data.materials.append(live[pid][0] if pid in highlight else ghost)
        shoot(f"step_{step['n']:02d}")


{"assembled": do_assembled, "exploded": do_exploded,
 "steps": do_steps, "hero": do_hero}[MODE]()
