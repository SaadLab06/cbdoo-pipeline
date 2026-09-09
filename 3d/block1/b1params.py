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

BLOCK = "B1"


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

    # ---- derived: change tray_count or tray_pitch and everything follows ----
    travel = d["tray_count"] * d["tray_pitch"]
    d["travel"] = travel
    d["rail_len"] = travel
    d["bank_l"] = travel + d["bank_end_margin"]
    d["belt_len"] = travel + 2 * d["belt_overhang"]
    d["belt_x0"] = d["bank_x"] + d["bank_margin"] - d["belt_overhang"]
    d["belt_x1"] = d["belt_x0"] + d["belt_len"]
    d["belt_y1"] = d["belt_y"] + d["belt_w"]
    d["tray_x0"] = d["bank_x"] + d["bank_margin"]
    d["rail_z"] = d["bench_h"] + d["rail_z_over_bench"]
    d["belt_top"] = d["bench_h"] + 12
    # the hand-off heights. conv_top is what gives the transfer plate its fall,
    # and the apron/tray pair is what decides whether a tray can hold more than
    # one pouch — see B1-200 detail C.
    d["conv_top"] = d["bench_h"] + d["conv_riser"] + 14
    d["plate_hi"] = d["conv_top"]
    d["plate_lo"] = d["belt_top"] + 2
    d["apron_hi_z"] = d["belt_top"] - 2
    d["apron_lo_z"] = d["apron_hi_z"] - 42
    d["tray_floor"] = d["tray_shelf_h"] + 2
    d["stack_max"] = d["apron_lo_z"] - d["tray_floor"] - 6
    d["last_slot"] = d["tray_count"] - 1
    d["cabinet_x1"] = d["bank_x"] + travel + d["cabinet_gap"]

    # the envelope B1 actually occupies, measured from its own geometry
    d["env_x0"] = 0
    d["env_x1"] = max(d["bank_x"] + d["bank_l"], d["cabinet_x1"])
    d["env_y0"] = 0
    d["env_y1"] = max(d["bench_w"], d["bank_y"] + d["bank_w"])
    d["env_depth"] = d["env_y1"] - d["env_y0"]
    d["env_h"] = d["rail_z"] + 40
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

    # 3. one tray per variety-weight combination, or a run has nowhere to land
    combos = d["varieties"] * d["weights"]
    if combos != d["tray_count"]:
        problems.append(
            f'{d["varieties"]} varieties x {d["weights"]} weights = {combos} '
            f'combinations but only {d["tray_count"]} trays')

    # 4. nothing may hang out of the block depth. The SORT-CTRL cabinet is the
    #    one thing here that is easy to get wrong, because turning it on its
    #    side is what keeps the envelope honest in both axes at once.
    if d["cabinet_y1"] > d["env_y1"]:
        problems.append(f'SORT-CTRL reaches y {d["cabinet_y1"]}, past the '
                        f'{d["env_y1"]} mm block depth')
    if d["belt_x1"] > d["env_x1"] or d["tray_x0"] + d["travel"] > d["env_x1"]:
        problems.append("the transport belt or the tray line overruns the envelope")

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

    # 8b. the lay-down geometry — the check that would have caught the original
    #     design. A tray whose floor sits level with the belt holds exactly ONE
    #     pouch: the second one arrives at the height of the first and jams
    #     against its edge instead of landing on top of it. Everything here is a
    #     height relationship, so it is cheap to check and impossible to eyeball
    #     on a plan view, which is exactly why it survived four revisions.
    if d["apron_lo_z"] <= d["tray_floor"]:
        problems.append("the apron lets go below the tray floor")
    if d["apron_hi_z"] >= d["belt_top"]:
        problems.append("the apron lip is level with or above the belt — a pouch "
                        "would have to slide UP to leave the belt")
    if d["stack_max"] < 40:
        problems.append(f'only {d["stack_max"]} mm of stack fits under the apron lip; '
                        f'a tray would fill in a handful of pouches')
    step = d["plate_lo"] - d["belt_top"]
    if not 0 < step <= 3:
        problems.append(f'the transfer plate lands {step} mm relative to the belt — '
                        f'it must be a step DOWN of 3 mm or less, never up')
    if d["plate_hi"] != d["conv_top"]:
        problems.append("the transfer plate does not meet the conveyor that feeds it")

    # 8. nothing may reach the sheet still holding a template placeholder
    for s in strings(p["parts"], p["build_steps"], p["sign_off"], p["install"],
                     p["open_items"], p["interfaces"], p["operation"], p["software"]):
        if "{" in s:
            problems.append(f'unresolved placeholder in: "{s[:70]}"')

    if problems:
        raise BlockError("\n  - " + "\n  - ".join(problems))
    return True


_bitten = 0


def _must_fail(label, mutate):
    global _bitten
    p = load()
    mutate(p)
    try:
        check(p)
    except BlockError:
        _bitten += 1
        return
    raise AssertionError(f"check did not catch: {label}")


def selftest():
    _must_fail("envelope disagreeing with the line",
               lambda p: p["_b"]["equip"].__setitem__("x1", 9999))
    _must_fail("a variety/weight combination with no tray",
               lambda p: p["dims"].__setitem__("weights", 4))
    _must_fail("the control cabinet hanging out of the block depth",
               lambda p: p["dims"].__setitem__("cabinet_y1", 5000))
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
    _must_fail("trays level with the belt — one pouch per tray and then a jam",
               lambda p: p["dims"].update(tray_floor=p["dims"]["bench_h"],
                                          stack_max=8))
    _must_fail("an apron that would need the pouch to climb off the belt",
               lambda p: p["dims"].__setitem__("apron_hi_z",
                                               p["dims"]["belt_top"] + 4))
    _must_fail("a transfer plate that steps UP onto the belt",
               lambda p: p["dims"].__setitem__("plate_lo",
                                               p["dims"]["belt_top"] - 2))
    print(f"OK  {_bitten}/{_bitten} block-{BLOCK[1]} checks proven to bite")


def demo():
    selftest()
    p = load()
    check(p)
    d = p["dims"]
    print(f'OK  {BLOCK} envelope {d["env_x1"]} x {d["env_depth"]} x {d["env_h"]} mm '
          f'= {d["area_m2"]} m2  |  row {d["row"]} at x {d["abs_x0"]}..{d["abs_x1"]}, '
          f'y {d["abs_y0"]}..{d["abs_y1"]}')
    print(f'    {d["tray_count"]} trays @ {d["tray_pitch"]} mm  |  paddle travel '
          f'{d["rail_len"]} mm  |  walkway left {d["walkway"]} mm')
    print(f'    BOM EUR {p["total_eur"]:,.2f}  '
          f'(published EUR {p["line_bom_eur"]:,.2f} + shop-built EUR {p["shop_eur"]:,.2f})')
    return p


if __name__ == "__main__":
    demo()
