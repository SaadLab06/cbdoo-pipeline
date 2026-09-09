"""Single source of truth loader for BLOCK 1 — labelling + in-line hand-off.

This file deliberately does NOT own the numbers it shares with the rest of the
line. Bench height, the safety zone, the block envelope and where B1 stands in
the room are read from ../engine/params.json through lineparams, so B1's
blueprint cannot quietly disagree with the line it belongs to. What lives here
is B1's own internal geometry, its parts table and its build sequence.

    python b1params.py    # run the checks
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "engine"))
import lineparams                                      # noqa: E402  (needs the path first)

BLOCK = "B2"


class BlockError(AssertionError):
    """Raised when B1's build detail contradicts the line it sits in."""


def _n(v):
    return int(v) if isinstance(v, float) and v.is_integer() else v


def fmt(obj, d):
    """Resolve {placeholders} against the derived dims, anywhere in the tree.

    Doing it once over the whole document beats remembering to call .format()
    on each new prose field — the check for a leftover '{' then actually means
    something.
    """
    if isinstance(obj, str):
        return obj.format(**d) if "{" in obj else obj
    if isinstance(obj, list):
        return [fmt(x, d) for x in obj]
    if isinstance(obj, dict):
        return {k: (v if k.startswith("_") else fmt(v, d)) for k, v in obj.items()}
    return obj


def strings(*objs):
    """Every string leaf in the tree — what the reader actually ends up seeing."""
    for o in objs:
        if isinstance(o, str):
            yield o
        elif isinstance(o, list):
            yield from strings(*o)
        elif isinstance(o, dict):
            yield from strings(*[v for k, v in o.items() if not k.startswith("_")])


def load():
    p = json.loads((HERE / "params.json").read_text(encoding="utf-8"))
    line = lineparams.load()
    b = next(x for x in line["blocks"] if x["id"] == BLOCK)
    d = p["dims"]

    # ---- inherited, never retyped ----
    bld = line["building"]
    d["bench_h"] = line["common"]["bench_h"]
    d["room_l"], d["room_w"], d["room_h"] = bld["length"], bld["width"], bld["height"]
    d["wall_clearance"] = bld["wall_clearance"]
    d["origin_x"], d["origin_y"] = b["origin_x"], b["origin_y"]
    for k in ("x0", "x1", "y0", "y1"):
        d["abs_" + k] = b["abs"][k]
    d["walkway"] = line["walkway"]["w"]
    d["aisle"] = line["rows"][b["row"]]["gap"]
    d["row"] = b["row"]
    d["wall"] = line["rows"][b["row"]]["wall"]
    other = "S" if b["row"] == "N" else "N"
    d["opp_row"] = other
    d["opp_wall"] = line["rows"][other]["wall"]
    d["opp_ids"] = " + ".join(x["id"] for x in line["blocks"] if x["row"] == other)
    d["opp_depth"] = max(x["equip"]["y1"] - x["equip"]["y0"]
                         for x in line["blocks"] if x["row"] == other)

    # ---- derived ----
    d["bench_h"] = b["transfer"]["bench_h"]              # 900, taller than the shelf
    d["shelf_h"] = line["common"]["bench_h"]             # 850, matches B1 so trays slide
    d["belt_top"] = b["transfer"]["out_h"]
    d["tol"] = line["checks"]["transfer_tol_mm"]
    d["bench_x1"] = d["bench_x"] + d["bench_l"]
    d["conv_x1"] = d["conv_x"] + d["conv_l"]
    d["scale_x0"] = d["bench_x"] + d["scale_offset"]
    d["scale_x1"] = d["scale_x0"] + (d["scale_count"] - 1) * d["scale_pitch"] + d["scale_w"]
    d["tub_x0"] = d["bench_x"] + d["tub_offset"]
    d["tub_x1"] = d["tub_x0"] + (d["tub_count"] - 1) * d["tub_pitch"] + d["tub_w"]
    cross = b["crossover"]
    d["cross_len"] = cross["y1"] - cross["y0"]
    d["cross_w"] = cross["x1"] - cross["x0"]
    d["cross_h"] = cross["belt_h"]

    # the envelope B2 actually occupies, measured from its own geometry.
    # The cross-transfer conveyor is NOT in it — it is line infrastructure
    # crossing the walkway, and pretending otherwise would make the block
    # look 1700 mm deeper than the wall it hangs on.
    d["env_x0"] = 0
    d["env_x1"] = d["conv_x1"]
    d["env_y0"] = 0
    d["env_y1"] = max(d["shelf_w"], d["bench_w"])
    d["env_depth"] = d["env_y1"] - d["env_y0"]
    d["env_h"] = d["bench_h"] + d["tallest_over_bench"]
    d["area_m2"] = round(d["env_x1"] * d["env_depth"] / 1e6, 2)

    for k, v in d.items():
        d[k] = _n(v)

    # ---- resolve {placeholders} everywhere, then price ----
    for key in ("parts", "build_steps", "sign_off", "install", "open_items",
                "plan", "interfaces", "operation", "software", "schematic",
                "heights", "ga_dim_h", "ga_dim_v", "meta"):
        p[key] = fmt(p[key], d)
    for part in p["parts"]:
        part["line_eur"] = round(part["qty"] * part["unit_eur"], 2)

    p["total_eur"] = round(sum(x["line_eur"] for x in p["parts"]), 2)
    p["line_bom_eur"] = round(
        sum(x["line_eur"] for x in p["parts"] if x["in_line_bom"]), 2)
    p["shop_eur"] = round(p["total_eur"] - p["line_bom_eur"], 2)
    p["_line"], p["_b"] = line, b
    return p


def check(p):
    d, b, problems = p["dims"], p["_b"], []

    # 1. the envelope derived from B1's own geometry must be the envelope the
    #    LINE reserves for it. This is the check that catches layout drift.
    for k, got in (("x0", d["env_x0"]), ("x1", d["env_x1"]),
                   ("y0", d["env_y0"]), ("y1", d["env_y1"])):
        if b["equip"][k] != got:
            problems.append(
                f'envelope {k}: {BLOCK} geometry gives {got}, ../engine/params.json '
                f'reserves {b["equip"][k]} for it')

    # 2. the block must fit the warehouse on its own, whatever happens to the others
    bld = p["_line"]["building"]
    c2 = 2 * bld["wall_clearance"]
    for axis, have, need in (("length", bld["length"], d["env_x1"] - d["env_x0"] + c2),
                             ("width", bld["width"], d["env_depth"] + c2),
                             ("height", bld["height"], d["env_h"])):
        if need > have:
            problems.append(f"building {axis}: {BLOCK} needs {need} mm, room has {have} mm")

    # 3. one decant tub per variety, or somebody scoops the wrong product
    if d["tub_count"] != d["varieties"]:
        problems.append(f'{d["varieties"]} varieties but {d["tub_count"]} decant tubs')

    # 4. the bench-top furniture must stay on the bench
    if d["scale_x1"] > d["bench_x1"] or d["tub_x1"] > d["bench_x1"]:
        problems.append(f'scales reach x {d["scale_x1"]} and tubs x {d["tub_x1"]}, '
                        f'past the {d["bench_x1"]} mm bench end')

    # 4b. THE CROSS-TRANSFER. It is the only thing in the line that leaves its
    #     own block, so it is the only thing no other check can see. It must
    #     actually land on the next block, at the next block's belt height.
    nxt = p["_line"]["blocks"][p["_line"]["blocks"].index(b) + 1]
    ca = b["crossover_abs"]
    if not (nxt["abs"]["y0"] <= ca["y0"] <= nxt["abs"]["y1"]):
        problems.append(f'cross-transfer ends at y {ca["y0"]}, which is not inside '
                        f'{nxt["id"]} (y {nxt["abs"]["y0"]}..{nxt["abs"]["y1"]})')
    if ca["x1"] <= nxt["abs"]["x0"] or ca["x0"] >= nxt["abs"]["x1"]:
        problems.append(f'cross-transfer at x {ca["x0"]}..{ca["x1"]} never overlaps '
                        f'{nxt["id"]} (x {nxt["abs"]["x0"]}..{nxt["abs"]["x1"]})')
    if abs(d["cross_h"] - nxt["transfer"]["in_h"]) > d["tol"]:
        problems.append(f'cross-transfer belt at {d["cross_h"]} mm vs {nxt["id"]} '
                        f'infeed at {nxt["transfer"]["in_h"]} mm, over the '
                        f'{d["tol"]} mm tolerance')

    # 5. the parts flagged as published must reconcile with the line BOM
    if p["line_bom_eur"] != b["subtotal_eur"]:
        problems.append(
            f'BOM mismatch: parts marked in_line_bom total EUR {p["line_bom_eur"]}, '
            f'../engine/params.json publishes EUR {b["subtotal_eur"]} for {BLOCK}')

    # 6. a step may not cite a part that is not on the BOM, and no part may go
    #    uninstalled — either way someone is holding a part with no home
    by_id = {x["id"]: x for x in p["parts"]}
    used = set()
    for s in p["build_steps"]:
        for pid in s["parts"]:
            if pid not in by_id:
                problems.append(f'step {s["n"]} cites unknown part {pid}')
            used.add(pid)
    for pid in sorted(set(by_id) - used):
        problems.append(f'part {pid} ({by_id[pid]["name"]}) is never installed by any step')

    # 7. every rectangle on the GA plan must be inside the block's SAFETY ZONE,
    #    or the sheet is a picture of a different machine. The zone rather than
    #    the envelope, because a hand-over that crosses an aisle is real
    #    geometry and has to be drawn — the zone is what claims that floor.
    z = b["zone"]
    for r in p["plan"]:
        x0, y0, x1, y1 = r["r"]
        x1 += (r.get("n", 1) - 1) * r.get("dx", 0)
        if not (z["x0"] <= x0 < x1 <= z["x1"] and z["y0"] <= y0 < y1 <= z["y1"]):
            problems.append(f'plan rectangle {r["r"]} ({r.get("label")}) falls outside '
                            f'the safety zone x {z["x0"]}..{z["x1"]} y {z["y0"]}..{z["y1"]}')

    # 7b. the block's own tallest point must agree with what the line publishes
    #     as the tallest thing in the room, or the height check is a guess
    tall = p["_line"]["checks"]["tallest_equipment_mm"]
    if d["env_h"] > tall:
        problems.append(f'{BLOCK} tops out at {d["env_h"]} mm but the line publishes '
                        f'{tall} mm as its tallest equipment')

    # 8. nothing may reach the sheet still holding a template placeholder
    for s in strings(p["parts"], p["build_steps"], p["sign_off"], p["install"],
                     p["open_items"], p["interfaces"], p["operation"], p["software"]):
        if "{" in s:
            problems.append(f'unresolved placeholder in: "{s[:70]}"')

    if problems:
        raise BlockError("\n  - " + "\n  - ".join(problems))
    return True


def _must_fail(label, mutate):
    p = load()
    mutate(p)
    try:
        check(p)
    except BlockError:
        return
    raise AssertionError(f"check did not catch: {label}")


def selftest():
    _must_fail("envelope disagreeing with the line",
               lambda p: p["_b"]["equip"].__setitem__("x1", 9999))
    _must_fail("a variety with no decant tub",
               lambda p: p["dims"].__setitem__("tub_count", 3))
    _must_fail("scales running off the end of the bench",
               lambda p: p["dims"].__setitem__("scale_x1", 99999))
    _must_fail("the cross-transfer conveyor landing on nothing",
               lambda p: p["_b"]["crossover_abs"].__setitem__("y0", -5000))
    _must_fail("the cross-transfer arriving at the wrong belt height",
               lambda p: p["dims"].__setitem__("cross_h", 400))
    _must_fail("published BOM not reconciling",
               lambda p: p.__setitem__("line_bom_eur", 1.0))
    _must_fail("a step citing a part that is not on the BOM",
               lambda p: p["build_steps"][0]["parts"].append("NOPE"))
    _must_fail("a part nothing ever installs",
               lambda p: p["parts"].append(
                   {"id": "ZZ", "item": 99, "name": "orphan", "spec": "", "sku": "",
                    "material": "", "supplier": "", "qty": 1, "unit_eur": 0,
                    "line_eur": 0, "in_line_bom": False}))
    _must_fail("a plan rectangle drawn outside the block",
               lambda p: p["plan"].append({"r": [0, 0, 99999, 10], "cls": "made",
                                           "label": "ghost"}))
    print(f"OK  9/9 block-{BLOCK[1]} checks proven to bite")


def demo():
    selftest()
    p = load()
    check(p)
    d = p["dims"]
    print(f'OK  {BLOCK} envelope {d["env_x1"]} x {d["env_depth"]} x {d["env_h"]} mm '
          f'= {d["area_m2"]} m2  |  row {d["row"]} at x {d["abs_x0"]}..{d["abs_x1"]}, '
          f'y {d["abs_y0"]}..{d["abs_y1"]}')
    print(f'    {d["scale_count"]} scales @ {d["scale_pitch"]} mm  |  cross-transfer '
          f'{d["cross_len"]} mm at {d["cross_h"]}  |  walkway left {d["walkway"]} mm')
    print(f'    BOM EUR {p["total_eur"]:,.2f}  '
          f'(published EUR {p["line_bom_eur"]:,.2f} + shop-built EUR {p["shop_eur"]:,.2f})')
    return p


if __name__ == "__main__":
    demo()
