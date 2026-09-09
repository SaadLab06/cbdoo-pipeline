"""Single source of truth loader for the whole CBDOO line.

params.json holds only what a human decides. Block origins, the central walkway,
floor size and every total are DERIVED here so the layout cannot silently
disagree with itself.

    python lineparams.py          # run the checks, write params.scad
    python lineparams.py --report # ...and print the layout + BOM table

REV F — TWO-ROW SERPENTINE. Rev E packed all four blocks left to right in one
row: 14.08 m long and 5.8 m deep, against a room that is 10.0 x 3.0 m. It did
not go in the building and no amount of nudging was going to make it. The line
is now folded in half:

    NORTH wall  ->  B1 Labelling ........ B2 Filling      flows +X
                    ------- central walkway -------       (the only circulation route)
    SOUTH wall  <-  B4 Sorting+Shipping .. B3 Check+Seal   flows -X

so the 10 m of length is used twice and the pouch comes back to the door. Every
block is authored with its own local origin; this file decides only WHERE each
one lands and refuses to emit a layout that does not fit.

Consumed by: params.scad (the OpenSCAD model), the blockN/ blueprint packages,
and blueprint/master.py.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
JSON = HERE / "params.json"

# The serpentine, stated once. A row's blocks are packed from the wall its flow
# STARTS at, so the two rows meet at the end where the cross-transfer conveyor is.
#
# REV G MIRRORS REV F. Rev F turned at the EAST end, which is where the client's
# toilet turns out to be: the cross-transfer conveyor and 1.9 m of B3 were drawn
# standing inside it. The turn now happens at the WEST end — the one end of the
# room with nothing in it — so the north row packs from the east and the south
# row packs from the west.
ROWS = {"N": {"wall": "north", "anchor": "east"},
        "S": {"wall": "south", "anchor": "west"}}


class LayoutError(AssertionError):
    """Raised when the declared layout is not physically buildable."""


def _n(v):
    return int(v) if isinstance(v, float) and v.is_integer() else v


def _len(b):
    return b["equip"]["x1"] - b["equip"]["x0"]


def _depth(b):
    return b["equip"]["y1"] - b["equip"]["y0"]


def _overlaps(a, b):
    """Do two axis-aligned rectangles share area? Touching edges do not count."""
    return (a["x0"] < b["x1"] and b["x0"] < a["x1"]
            and a["y0"] < b["y1"] and b["y0"] < a["y1"])


def obstacles(p):
    """Every immovable thing standing on the floor that is not ours.

    Rev G has exactly one — the toilet — but this returns a list because a room
    gains obstacles (a pillar, a riser, a fire door swing) faster than it loses
    them, and a layout engine that can only model one is a layout engine that
    gets edited under pressure.
    """
    o = p["building"].get("obstacle")
    return [o] if o else []


def _row_band(bld, wc, wall, members):
    """The strip of Y a row occupies — the wall it hangs off, plus its deepest block."""
    d = max(_depth(b) for b in members)
    return (bld["width"] - wc - d, bld["width"] - wc) if wall == "north" else (wc, wc + d)


def _row_span(p, wall, members):
    """The longest unobstructed run of X this row can actually use.

    An obstacle only costs a row length if it stands in that row's own strip of
    the floor: the toilet is 1200 mm deep, so it eats the south row whole and
    does not touch the north row at all. Returning the LARGEST FREE INTERVAL
    rather than subtracting a total is what makes this correct for an obstacle
    in the middle of a wall, not just one in a corner.
    """
    bld, wc = p["building"], p["building"]["wall_clearance"]
    y0, y1 = _row_band(bld, wc, wall, members)
    cuts = [(o["x0"] - wc, o["x1"] + wc) for o in obstacles(p)
            if o["y0"] < y1 and y0 < o["y1"]]
    free, lo = [], wc
    for c0, c1 in sorted(cuts):
        if c0 > lo:
            free.append((lo, min(c0, bld["length"] - wc)))
        lo = max(lo, c1)
    if lo < bld["length"] - wc:
        free.append((lo, bld["length"] - wc))
    return max(free, key=lambda s: s[1] - s[0]) if free else (wc, wc)


def load():
    p = json.loads(JSON.read_text(encoding="utf-8"))
    c, blocks, bld = p["common"], p["blocks"], p["building"]
    wc = bld["wall_clearance"]

    # ---- pack each row, and spread the leftover length into the aisles ----
    # Cramming every block against one wall and leaving a single dead gap at the
    # far end is how you get a 1.5 m hole nobody can use and a 600 mm aisle you
    # have to turn sideways in. The slack goes where the people are instead.
    rows = {}
    for b in blocks:
        rows.setdefault(b["row"], []).append(b)

    for rid, members in rows.items():
        n = len(members)
        x_lo, x_hi = _row_span(p, ROWS[rid]["wall"], members)
        usable = x_hi - x_lo
        packed = sum(_len(b) for b in members) + c["aisle_min"] * (n - 1)
        slack = usable - packed
        gap = c["aisle_min"] + (max(0, slack) / (n - 1) if n > 1 else 0)
        rows[rid] = {"members": members, "gap": _n(gap), "packed": packed,
                     "slack": _n(slack), "usable": _n(usable), "wall": ROWS[rid]["wall"],
                     "x_lo": _n(x_lo), "x_hi": _n(x_hi)}

        if ROWS[rid]["anchor"] == "west":
            cursor = x_lo
            for b in members:
                b["origin_x"] = cursor - b["equip"]["x0"]
                cursor = b["origin_x"] + b["equip"]["x1"] + gap
        else:                                   # anchored east, packs westward
            cursor = x_hi
            for b in members:
                b["origin_x"] = cursor - b["equip"]["x1"]
                cursor = b["origin_x"] + b["equip"]["x0"] - gap

        # the wall the row hangs off decides Y outright — no packing involved
        for b in members:
            b["origin_y"] = (bld["width"] - wc - b["equip"]["y1"]
                             if ROWS[rid]["wall"] == "north"
                             else wc - b["equip"]["y0"])

    for b in blocks:
        for key, src in (("abs", "equip"), ("zone_abs", "zone")):
            b[key] = {k: _n(b[src][k] + (b["origin_x"] if k[0] == "x" else b["origin_y"]))
                      for k in ("x0", "x1", "y0", "y1")}
        b["origin_x"], b["origin_y"] = _n(b["origin_x"]), _n(b["origin_y"])
        if "crossover" in b:
            b["crossover_abs"] = {
                k: _n(b["crossover"][k] + (b["origin_x"] if k[0] == "x" else b["origin_y"]))
                for k in ("x0", "x1", "y0", "y1")}

    # ---- the central walkway: what is left between the two rows ----
    north = [b for b in blocks if b["row"] == "N"]
    south = [b for b in blocks if b["row"] == "S"]
    walk = {"y0": max(b["abs"]["y1"] for b in south),
            "y1": min(b["abs"]["y0"] for b in north)}
    walk["w"] = walk["y1"] - walk["y0"]
    walk["x0"], walk["x1"] = wc, bld["length"] - wc
    # A cross-transfer conveyor crossing the walkway cuts it in two; report the
    # longest piece an operator can actually walk. Rev F could assume the cut was
    # at the far end and measure up to it — rev G turns at the WEST end, so the
    # usable run is on the far side of the cut and "everything up to it" would
    # have reported a 0 mm walkway in a room you can walk down perfectly well.
    cuts = sorted((x["x0"], x["x1"]) for x in
                  (b["crossover_abs"] for b in blocks if "crossover_abs" in b))
    free, lo = [], walk["x0"]
    for c0, c1 in cuts:
        if c0 > lo:
            free.append((lo, c0))
        lo = max(lo, c1)
    if lo < walk["x1"]:
        free.append((lo, walk["x1"]))
    run = max(free, key=lambda s: s[1] - s[0]) if free else (walk["x0"], walk["x0"])
    walk["clear_x0"], walk["clear_x1"] = run
    walk["clear_len"] = run[1] - run[0]

    # ---- line + floor extents. The floor IS the room now: rev E drew an
    #      imaginary shop floor 16.5 x 9.4 m around a line that had no building.
    line = {
        "x0": min(b["zone_abs"]["x0"] for b in blocks),
        "x1": max(b["zone_abs"]["x1"] for b in blocks),
        "y0": min(b["zone_abs"]["y0"] for b in blocks),
        "y1": max(b["zone_abs"]["y1"] for b in blocks),
    }
    line["length"] = line["x1"] - line["x0"]
    line["depth"] = line["y1"] - line["y0"]

    floor = {"x0": 0, "y0": 0, "x1": bld["length"], "y1": bld["width"],
             "w": bld["length"], "d": bld["width"]}

    # ---- costs ----
    for b in blocks:
        for e in b["equipment"]:
            e["line_eur"] = round(e["qty"] * e["eur"], 2)
        b["subtotal_eur"] = round(sum(e["line_eur"] for e in b["equipment"]), 2)

    p["line"], p["floor"], p["walkway"], p["rows"] = line, floor, walk, rows
    p["total_eur"] = round(sum(b["subtotal_eur"] for b in blocks), 2)
    for d in (line, floor, walk, c):
        for k, v in d.items():
            if isinstance(v, (int, float)):
                d[k] = _n(v)
    return p


def write_scad(p, path):
    """Emit params.scad so OpenSCAD reads exactly the numbers Python derived."""
    out = ["// GENERATED by lineparams.py from params.json — DO NOT EDIT", ""]
    for k, v in p["common"].items():
        if not k.startswith("_"):
            out.append(f"{k} = {_n(v)};")
    out.append("")
    for k in ("length", "width", "height", "wall_clearance"):
        out.append(f"room_{k} = {_n(p['building'][k])};")
    out.append("")
    # the obstacle, so the .scad draws the same toilet the checks tested against
    for o in obstacles(p):
        for k in ("x0", "x1", "y0", "y1"):
            out.append(f"obstacle_{k} = {_n(o[k])};")
    h = obstacle_headroom(p)
    if h:
        out.append(f'obstacle_max_len = {_n(h["max_len"])};')
        out.append(f'obstacle_spare = {_n(h["spare"])};')
    out.append("")
    for k, v in p["floor"].items():
        out.append(f"floor_{k} = {_n(v)};")
    out.append("")
    for k, v in p["line"].items():
        out.append(f"line_{k} = {_n(v)};")
    out.append("")
    for k in ("x0", "x1", "y0", "y1", "w", "clear_x0", "clear_x1", "clear_len"):
        out.append(f"walkway_{k} = {_n(p['walkway'][k])};")
    out.append("")
    for b in p["blocks"]:
        i = b["id"]
        out.append(f'// {i} — {b["name"]} (steps {b["steps"]}), {b["rev"]}, row {b["row"]}')
        out.append(f'{i}_x = {_n(b["origin_x"])};')
        out.append(f'{i}_y = {_n(b["origin_y"])};')
        for k in ("x0", "x1", "y0", "y1"):
            out.append(f'{i}_equip_{k} = {_n(b["equip"][k])};')
            out.append(f'{i}_zone_{k} = {_n(b["zone"][k])};')
        if "crossover" in b:
            for k in ("x0", "x1", "y0", "y1", "belt_h"):
                out.append(f'{i}_cross_{k} = {_n(b["crossover"][k])};')
        if "bins" in b:
            for k, v in b["bins"].items():
                if not k.startswith("_"):
                    out.append(f"{i}_{k} = {_n(v)};")
        # heights the blocks build to, so no .scad types 850 / 900 / 912 by hand
        for k in ("bench_h", "in_h", "out_h"):
            if k in b["transfer"]:
                out.append(f'{i}_{k} = {_n(b["transfer"][k])};')
        out.append("")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def fit(p):
    """(axis, space the warehouse has, space the line needs) — mm, clearance included.

    LENGTH is the longest ROW, not the whole line: folding the line in half is
    the entire point of rev F, so measuring end to end would report 18 m of
    equipment in a 10 m room and be useless.

    WIDTH is what the two rows plus the minimum legal walkway demand. The real
    walkway is wider — that surplus is the margin, and fit_report prints it.
    """
    b, c = p["building"], p["common"]
    c2 = 2 * b["wall_clearance"]
    depth_need = (max(_depth(x) for x in p["blocks"] if x["row"] == "N")
                  + max(_depth(x) for x in p["blocks"] if x["row"] == "S")
                  + c["walkway_min"] + c2)
    # LENGTH is judged per ROW against the run that row can actually reach, not
    # against the raw 10 m: the toilet shortens the south row and leaves the
    # north row untouched, so one global number would hide which row is tight.
    axes = [(f'length row {rid}', r["usable"], r["packed"])
            for rid, r in sorted(p["rows"].items())]
    return axes + [("width", b["width"], depth_need),
                   ("height", b["height"], p["checks"]["tallest_equipment_mm"])]


def obstacle_headroom(p):
    """How much bigger the assumed obstacle could get before the layout breaks.

    The toilet was never measured — the client declined to. So the design is only
    honest if it says out loud how wrong the guess is allowed to be.
    """
    o = p["building"].get("obstacle")
    if not o:
        return None
    # Only the rows the obstacle actually stands in. The north row's slack is
    # unrelated to the toilet, and counting it would understate the tolerance.
    wc, bld = p["building"]["wall_clearance"], p["building"]
    hit = []
    for r in p["rows"].values():
        y0, y1 = _row_band(bld, wc, r["wall"], r["members"])
        if o["y0"] < y1 and y0 < o["y1"]:
            hit.append(r["usable"] - r["packed"])
    if not hit:
        return None
    tight = min(hit)
    return {"assumed_len": o["x1"] - o["x0"], "spare": tight,
            "max_len": (o["x1"] - o["x0"]) + tight}


def check(p):
    """Every rule the layout must satisfy to be buildable. Raises on the first failure."""
    blocks, c, bld = p["blocks"], p["common"], p["building"]
    problems = []

    # 1. within a row, no two blocks may sit closer than the aisle minimum
    for rid, r in p["rows"].items():
        seq = sorted(r["members"], key=lambda b: b["abs"]["x0"])
        for a, b in zip(seq, seq[1:]):
            gap = b["abs"]["x0"] - a["abs"]["x1"]
            if gap < c["aisle_min"]:
                problems.append(f'row {rid} {a["id"]}/{b["id"]}: gap {gap} mm '
                                f'< aisle_min {c["aisle_min"]} mm')

    # 2. a block's safety zone must actually contain its own equipment
    for b in blocks:
        e, z = b["equip"], b["zone"]
        if not (z["x0"] <= e["x0"] and e["x1"] <= z["x1"]
                and z["y0"] <= e["y0"] and e["y1"] <= z["y1"]):
            problems.append(f'{b["id"]}: equipment {e} escapes its safety zone {z}')

    # 3. the floor — which is the room — must contain every safety zone
    f = p["floor"]
    for b in blocks:
        z = b["zone_abs"]
        if not (f["x0"] <= z["x0"] and z["x1"] <= f["x1"]
                and f["y0"] <= z["y0"] and z["y1"] <= f["y1"]):
            problems.append(f'{b["id"]}: safety zone {z} falls outside the room')

    # 4. bin matrix must match the declared bin count wherever one is stated
    for b in blocks:
        if "bins" in b:
            n = b["bins"]["cols"] * b["bins"]["rows"]
            if str(n) not in b["note"]:
                problems.append(
                    f'{b["id"]}: matrix is {b["bins"]["cols"]}x{b["bins"]["rows"]}={n} '
                    f'bins but the note does not say {n}')

    # 5. a belt-to-belt handover must line up, or the pouch catches on the lip
    tol = p["checks"]["transfer_tol_mm"]
    for a, b in zip(blocks, blocks[1:]):
        ta, tb = a["transfer"], b["transfer"]
        if ta.get("out_mode") == "belt" and tb.get("in_mode") == "belt":
            step = abs(ta["out_h"] - tb["in_h"])
            if step > tol:
                problems.append(
                    f'{a["id"]}->{b["id"]}: belt handover height step {step} mm '
                    f'> tolerance {tol} mm ({ta["out_h"]} -> {tb["in_h"]})')
        elif ta.get("out_mode") != tb.get("in_mode"):
            problems.append(
                f'{a["id"]}->{b["id"]}: handover mismatch — {a["id"]} outputs '
                f'"{ta.get("out_mode")}" but {b["id"]} expects "{tb.get("in_mode")}"')

    # 6. total cost must stay inside the envelope published in HARDWARE_BOM_EN.md
    lo, hi = p["checks"]["cost_envelope_eur"]
    if not lo <= p["total_eur"] <= hi:
        problems.append(
            f'BOM total EUR {p["total_eur"]} outside published envelope EUR {lo}-{hi}')

    # 7. canonical source files must exist (paths are relative to 3d/, not engine/)
    for bid, fn in p["canonical_sources"].items():
        if not (HERE.parent / fn).exists():
            problems.append(f"{bid}: canonical source {fn} not found")

    # 8. THE BUILDING. Walls do not move; everything above is academic if the
    #    line does not physically go in the room.
    for axis, have, need in fit(p):
        if need > have:
            problems.append(
                f"building {axis}: needs {need} mm, warehouse has {have} mm "
                f"-> OVER BY {need - have} mm")

    # 9. ...and the placed geometry must actually be inside those walls, with
    #    the wall clearance kept clear. Check 8 sizes the line; this one sites it.
    wc = bld["wall_clearance"]
    for b in blocks:
        a = b["abs"]
        if not (wc <= a["x0"] and a["x1"] <= bld["length"] - wc
                and wc <= a["y0"] and a["y1"] <= bld["width"] - wc):
            problems.append(
                f'{b["id"]}: equipment at x {a["x0"]}..{a["x1"]} y {a["y0"]}..{a["y1"]} '
                f'breaks the {wc} mm wall clearance in a {bld["length"]}x{bld["width"]} room')

    # 10. the central walkway is the only way through the room. Lose it and the
    #     layout is a warehouse you cannot walk into.
    w = p["walkway"]
    if w["w"] < c["walkway_min"]:
        problems.append(f'central walkway {w["w"]} mm < walkway_min {c["walkway_min"]} mm')

    # 11. THE OBSTACLE. The room is not an empty box: the client's own drawing
    #     has a toilet standing in one corner, and unlike shelving it does not
    #     move to the upper floor. Rev F failed this check in two places.
    for o in obstacles(p):
        for b in blocks:
            if _overlaps(b["abs"], o):
                problems.append(
                    f'{b["id"]}: equipment at x {b["abs"]["x0"]}..{b["abs"]["x1"]} '
                    f'y {b["abs"]["y0"]}..{b["abs"]["y1"]} stands inside the obstacle '
                    f'x {o["x0"]}..{o["x1"]} y {o["y0"]}..{o["y1"]}')
            elif _overlaps(b["zone_abs"], o):
                problems.append(
                    f'{b["id"]}: safety zone overlaps the obstacle — an operator would be '
                    f'working against it')
            if "crossover_abs" in b and _overlaps(b["crossover_abs"], o):
                problems.append(
                    f'{b["id"]}: cross-transfer conveyor at x {b["crossover_abs"]["x0"]}..'
                    f'{b["crossover_abs"]["x1"]} runs through the obstacle')

    if problems:
        raise LayoutError("\n  - " + "\n  - ".join(problems))
    return True


def fit_report(p):
    b, w = p["building"], p["walkway"]
    print(f'\nWAREHOUSE  {b["length"]} x {b["width"]} x {b["height"]} mm '
          f'({b["length"] * b["width"] / 1e6:.0f} m2 floor)')
    print(f'{"AXIS":<10}{"HAVE":>9}{"NEED":>9}{"MARGIN":>10}')
    print("-" * 38)
    for axis, have, need in fit(p):
        slack = have - need
        print(f'{axis:<10}{have:>9}{need:>9}{slack:>+10}'
              f'{"" if slack >= 0 else "   <-- DOES NOT FIT"}')
    print(f'\nLAYOUT  two-row serpentine')
    for rid, r in sorted(p["rows"].items()):
        ids = " -> ".join(x["id"] for x in r["members"])
        print(f'  row {rid} ({r["wall"]} wall)  {ids:<14} '
              f'packed {r["packed"]} mm, aisle {r["gap"]} mm')
    print(f'  central walkway {w["w"]} mm wide, clear for {w["clear_len"]} mm '
          f'of its {w["x1"] - w["x0"]} mm run')
    h = obstacle_headroom(p)
    if h:
        o = p["building"]["obstacle"]
        print(f'\nOBSTACLE  toilet {o["x1"] - o["x0"]} x {o["y1"] - o["y0"]} mm at '
              f'x {o["x0"]}..{o["x1"]}, y {o["y0"]}..{o["y1"]}  (size ASSUMED, not measured)')
        print(f'  the layout survives a toilet up to {h["max_len"]} mm long '
              f'— {h["spare"]} mm of tolerance on a {h["assumed_len"]} mm guess.')
        print(f'  it absorbs the difference by narrowing the B3/B4 aisle, which stops '
              f'at aisle_min {p["common"]["aisle_min"]} mm.')
    env = sum(_len(x) * _depth(x) for x in p["blocks"]) / 1e6
    room = b["length"] * b["width"] / 1e6
    print(f'  block envelopes {env:.1f} m2 of a {room:.0f} m2 room '
          f'({100 * env / room:.0f}% built on, the rest is walkway and aisle).')


def report(p):
    print(f'\n{p["meta"]["project"]}  rev {p["meta"]["rev"]}  ({p["meta"]["date"]})')
    print(f'Line {p["line"]["length"]} x {p["line"]["depth"]} mm   '
          f'Room {p["floor"]["w"]} x {p["floor"]["d"]} mm\n')
    print(f'{"BLOCK":<22}{"ROW":>4}{"ORIGIN":>14}{"EQUIP X":>16}{"SUBTOTAL":>12}')
    print("-" * 68)
    for b in p["blocks"]:
        print(f'{b["id"] + " " + b["name"]:<22}{b["row"]:>4}'
              f'{str(b["origin_x"]) + "," + str(b["origin_y"]):>14}'
              f'{str(b["abs"]["x0"]) + ".." + str(b["abs"]["x1"]):>16}'
              f'{"EUR " + format(b["subtotal_eur"], ",.0f"):>12}')
    print("-" * 68)
    print(f'{"TOTAL":<56}{"EUR " + format(p["total_eur"], ",.0f"):>12}')
    lo, hi = p["checks"]["cost_envelope_eur"]
    print(f'{"":<56}{"(envelope " + str(lo) + "-" + str(hi) + ")":>12}')

    # Safety zones MAY overlap (a shared aisle is legitimate) — but say so out loud,
    # because an unintended overlap looks identical to a deliberate one on the floor.
    laps = []
    for r in p["rows"].values():
        seq = sorted(r["members"], key=lambda b: b["zone_abs"]["x0"])
        laps += [(a["id"], b["id"], a["zone_abs"]["x1"] - b["zone_abs"]["x0"])
                 for a, b in zip(seq, seq[1:])
                 if a["zone_abs"]["x1"] > b["zone_abs"]["x0"]]
    print("Safety zones sharing floor: "
          + (", ".join(f"{a}/{b} {mm} mm" for a, b, mm in laps) if laps else "none"))

    # Every manual handover is an operator the automation was supposed to free up.
    manual = [(a["id"], b["id"]) for a, b in zip(p["blocks"], p["blocks"][1:])
              if a["transfer"].get("out_mode") == "manual"]
    print("Manual handovers still in the line (each costs an operator): "
          + (", ".join(f"{a}->{b}" for a, b in manual) if manual else "none"))
    print()


def _must_fail(label, mutate):
    """A layout check that cannot fire is not a check. Prove each one bites."""
    p = load()
    mutate(p)
    try:
        check(p)
    except LayoutError:
        return
    raise AssertionError(f"check did not catch: {label}")


def selftest():
    _must_fail("a row packed tighter than the aisle minimum",
               lambda p: p["blocks"][1]["abs"].__setitem__(
                   "x0", p["blocks"][0]["abs"]["x1"] + 10))
    _must_fail("equipment escaping its safety zone",
               lambda p: p["blocks"][0]["zone"].__setitem__("x1", 100))
    _must_fail("safety zone off the room floor",
               lambda p: p["blocks"][0]["zone_abs"].__setitem__("x0", -99999))
    _must_fail("bin count not matching the matrix",
               lambda p: p["blocks"][3]["bins"].__setitem__("cols", 7))
    _must_fail("belt handover heights out of tolerance",
               lambda p: p["blocks"][2]["transfer"].__setitem__("out_h", 700))
    _must_fail("BOM outside the published envelope",
               lambda p: p.__setitem__("total_eur", 25000))
    _must_fail("canonical source file missing",
               lambda p: p["canonical_sources"].__setitem__("B1", "nope.scad"))
    _must_fail("a row longer than the warehouse",
               lambda p: p["building"].__setitem__("length", 4000))
    _must_fail("ceiling lower than the tallest kit",
               lambda p: p["building"].__setitem__("height", 500))
    _must_fail("equipment pushed through a wall",
               lambda p: p["blocks"][0]["abs"].__setitem__("y1", 999999))
    _must_fail("the central walkway squeezed shut",
               lambda p: p["walkway"].__setitem__("w", 120))
    _must_fail("equipment standing inside the toilet",
               lambda p: p["building"]["obstacle"].update({"x0": 0, "x1": 10000,
                                                           "y0": 0, "y1": 3000}))
    print("OK  12/12 layout checks proven to bite")


def demo():
    """Write the model first, THEN judge it.

    A failed check must still leave params.scad regenerated, or the whole 3D
    pipeline goes dark exactly when you need to look at the problem.
    """
    selftest()
    p = load()
    write_scad(p, HERE / "params.scad")
    # the derivation itself must be self-consistent
    for r in p["rows"].values():
        seq = sorted(r["members"], key=lambda b: b["abs"]["x0"])
        for a, b in zip(seq, seq[1:]):
            assert b["abs"]["x0"] > a["abs"]["x1"], "blocks overlap inside a row"
    assert p["floor"]["w"] >= p["line"]["length"], "line wider than the room"
    print(f'OK  {len(p["blocks"])} blocks in {len(p["rows"])} rows  |  '
          f'walkway {p["walkway"]["w"]} mm  |  '
          f'room {p["floor"]["w"]}x{p["floor"]["d"]} mm  |  '
          f'BOM EUR {p["total_eur"]:,.0f}')
    check(p)
    return p


if __name__ == "__main__":
    try:
        p = demo()
    except LayoutError as e:
        p = load()
        print(f"\nLAYOUT NOT BUILDABLE:{e}\n")
        fit_report(p)
        sys.exit(1)
    if "--report" in sys.argv:
        fit_report(p)
        report(p)
