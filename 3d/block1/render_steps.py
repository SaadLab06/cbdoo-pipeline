"""Render one image per build step, each framed on the part being fitted.

The stage gate lives in the block's .scad (`-D stage=N`), so these images can
never show a part the written step does not install — both come from the same
params.json. The hero, plan and elevation views are the ones the GA sheet and
the blueprint embed.

Nothing here is block-specific either: the model path and the cameras come out
of params.json. Change the import on the loader line to point this at another
block.

    python render_steps.py            # every step + hero + plan + elevation
    python render_steps.py 4 8        # just those steps, while tuning a camera
"""
import subprocess
import sys
from b1params import load, HERE

OPENSCAD = r"E:/OpenSCAD/openscad.exe"
OUT = HERE / "renders"
ROT = "54,0,24"                       # one viewing angle for every step
STEP_SIZE = "1200,780"


def shot(model, name, cam, size, stage=None, ortho=False):
    OUT.mkdir(exist_ok=True)
    cmd = [OPENSCAD, "-o", str(OUT / name), f"--imgsize={size}",
           f"--camera={cam}", "--colorscheme=Tomorrow"]
    if ortho:
        cmd.append("--projection=ortho")
    if stage is not None:
        cmd += ["-D", f"stage={stage}"]
    cmd.append(str(model))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{name}: {r.stderr.strip()[:300]}")
    return (OUT / name).stat().st_size


def main():
    p = load()
    d = p["dims"]
    model = HERE.parent / p["meta"]["model"]
    wanted = {int(a) for a in sys.argv[1:]} or None
    sizes = {}
    for s in p["build_steps"]:
        if wanted and s["n"] not in wanted:
            continue
        tx, ty, tz, dist = s["cam"]
        sizes[s["n"]] = shot(model, f"step_{s['n']:02d}.png",
                             f"{tx},{ty},{tz},{ROT},{dist}", STEP_SIZE, stage=s["n"])
    if not wanted:
        cx, cy = d["env_x1"] / 2, d["env_depth"] / 2
        far = max(d["env_x1"], 2400) * 1.45
        shot(model, "hero.png", f"{cx},{cy},{d['env_h'] / 3},56,0,26,{far}", "2000,940")
        shot(model, "plan.png", f"{cx},{cy},0,0,0,0,{max(d['env_x1'], 2400) * 1.15}",
             "2000,900", ortho=True)
        shot(model, "elev.png",
             f"{cx},{cy},{d['env_h'] / 2},90,0,0,{max(d['env_x1'], 2400) * 1.15}",
             "2000,700", ortho=True)
        # a step that renders byte-identical to the one before it taught nobody
        # anything — almost always a stage gate that never fired
        dupes = [n for n, sz in sizes.items() if sizes.get(n - 1) == sz]
        if dupes:
            raise AssertionError(f"steps identical to their predecessor: {dupes}")
    print(f"OK  {len(sizes)} step images"
          + ("" if wanted else " + hero + plan + elevation") + f"  ->  {OUT}")


if __name__ == "__main__":
    main()
