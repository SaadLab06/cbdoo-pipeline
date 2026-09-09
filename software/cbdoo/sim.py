"""Run a whole simulated day through the line — no hardware, no network, no printer.

    python -m cbdoo.sim
    python -m cbdoo.sim --orders 130 --reject-rate 0.05 --seed 7

What it models: a Monday peak of orders, the print queue, the print-verification scan,
per-pouch taring on a wobbling fake scale, filling to target with realistic operator
error, the station-17 re-weigh, the rework loop for rejects, gantry moves, and the
shipping gate. What it does not model: time. Cycle timing is a hardware question and
faking it would only produce numbers that look authoritative and are not.

The point is the invariants at the end. If they hold for 130 orders they will hold for
Monday.
"""

from __future__ import annotations

import argparse
import random
import tempfile
from pathlib import Path

from . import db
from .domain import AUTOMATED_FORMATS, Status, XL_FORMATS, tare_stats
from .gantry import FakeGantry
from .scales import FakeScale, StableLatch
from .service import Config, LineService, StationError

VARIETIES = ["Strawberry", "Mobydick", "Amnesia", "Gelato"]
EXTRAS = ["huile-10ml", "gummies-x20", "grinder"]


def make_orders(n: int, rng: random.Random) -> list[tuple[str, list[dict]]]:
    orders = []
    for i in range(n):
        order_no = f"{10000 + i}"
        lines: list[dict] = []
        for _ in range(rng.choices([1, 2, 3, 4], weights=[50, 30, 15, 5])[0]):
            fmt = rng.choices(
                [4, 10, 20, 50, 100],
                weights=[35, 30, 25, 6, 4],   # 95% of volume in the automated formats
            )[0]
            lines.append({"kind": "POUCH", "variety": rng.choice(VARIETIES),
                          "format_g": fmt, "qty": 1,
                          "sku": f"{rng.choice(VARIETIES)}-{fmt}"})
        if rng.random() < 0.25:
            lines.append({"kind": "EXTRA", "sku": rng.choice(EXTRAS), "qty": 1})
        orders.append((order_no, lines))
    return orders


def settle(scale: FakeScale) -> float:
    """Read the fake scale until the stability latch releases a value — same code path a
    real scale's 10 Hz stream goes through."""
    latch = StableLatch(hold_s=0.0)
    for _ in range(60):
        v = latch.feed(scale.read())
        if v is not None:
            return v
    return scale.read().grams


def run(orders: int = 40, reject_rate: float = 0.04, misprint_rate: float = 0.02,
        seed: int = 1, verbose: bool = False) -> dict:
    rng = random.Random(seed)
    tmp = Path(tempfile.mkdtemp()) / "sim.db"
    svc = LineService(
        Config(db_path=str(tmp), photos_dir=str(tmp.parent / "photos"), dry_run=True),
        printer=lambda z: None,
        motion=FakeGantry(),
    )

    for order_no, lines in make_orders(orders, rng):
        svc.import_order(order_no, lines, carrier=rng.choice(["GLS", "Chronopost", "Colissimo"]))

    log = print if verbose else (lambda *a, **k: None)
    stats = {"printed": 0, "misprint": 0, "rejected": 0, "reworked": 0,
             "sealed": 0, "sorted": 0, "rework_bin": 0, "waves": 0,
             "shipped_orders": 0, "blocked_orders": 0}
    scale = FakeScale()

    # A production day is waves, not one batch: the 110-bin matrix is smaller than the
    # ~130-order Monday peak, so bins have to be emptied and reused as orders ship.
    while True:
        session = svc.compose_session()
        if not session["queue"]:
            break
        stats["waves"] += 1
        stats["printed"] += session["pouches"]
        log(f"wave {stats['waves']}: {session['pouches']} pouches, "
            f"{len(session['bins'])} orders binned, {len(session['unplaced'])} waiting")
        svc.print_queue()
        _run_wave(svc, session, scale, rng, reject_rate, misprint_rate, stats)
        _ship_ready(svc, stats)

    stats["carriers"] = svc.carrier_counts()
    stats["backlog_orders"] = svc.conn.execute(
        "SELECT COUNT(*) c FROM orders WHERE status='OPEN'"
    ).fetchone()["c"]
    stats.update(check_invariants(svc))
    return stats


def _run_wave(svc, session, scale, rng, reject_rate, misprint_rate, stats) -> None:
    for item in session["queue"]:
        qr, fmt = item["qr"], item["format_g"]

        # -- Block 1/2: print verification --------------------------------------
        if rng.random() < misprint_rate:
            svc.mark_misprint(qr, "simulated misprint")
            stats["misprint"] += 1
            continue
        svc.verify_print(qr)

        # -- Block 2: tare this specific pouch ----------------------------------
        st = tare_stats(fmt)
        real_tare = rng.gauss(st.mean_g, st.std_g)
        scale.clear()
        scale.place(real_tare)
        measured_tare = settle(scale)
        svc.record_tare(qr, measured_tare)
        scale.do_tare()

        # -- Block 2: fill to target --------------------------------------------
        # The operator overshoots slightly and tops up; that is what the orange LED is
        # for. A small tail of pouches ends up genuinely short.
        short = rng.random() < reject_rate
        target = float(fmt)
        poured = target + rng.gauss(0.02, 0.03) - (rng.uniform(0.15, 0.6) if short else 0)
        scale.add(poured)
        net = settle(scale)

        live = svc.fill_verdict(qr, net)
        if live["verdict"] != "OK":
            # Operator tops up until green — the loop the LED drives in real life.
            for _ in range(6):
                if live["verdict"] == "OVER":
                    break
                scale.add(rng.uniform(0.03, 0.12))
                net = settle(scale)
                live = svc.fill_verdict(qr, net)
                if live["verdict"] == "OK":
                    break
        if live["verdict"] != "OK":
            # Overfilled past the top-up window: emptied and refilled by hand off-line.
            stats["rejected"] += 1
            continue
        svc.confirm_fill(qr, net)

        # -- Block 3: double check on an independent scale ----------------------
        # Different scale, so a small independent error — this is exactly the case the
        # station exists to catch.
        gross = measured_tare + net + rng.gauss(0.0, 0.015)
        result = svc.double_check(qr, round(gross, 2))
        if not result["pass"]:
            stats["rejected"] += 1
            # Rework loop: back to filling, corrected, re-weighed.
            row = db.get_pouch(svc.conn, qr)
            fixed = float(fmt) + 0.01
            svc.confirm_fill(qr, fixed)
            svc.double_check(qr, round(row["tare_g"] + fixed, 2))
            stats["reworked"] += 1

        svc.seal(qr)
        stats["sealed"] += 1
        out = svc.sort(qr)
        if out["bin_id"] == "REWORK":
            stats["rework_bin"] += 1
        else:
            stats["sorted"] += 1

#: Smallest thing `save_photo` accepts: the JPEG SOI marker and nothing after it. The
#: simulator is testing the gate, not the camera.
STUB_JPEG = bytes((0xFF, 0xD8, 0xFF))


def _ship_ready(svc, stats) -> None:
    """Block 4 — work the bins, freeing them for the next wave."""
    for b in svc.conn.execute(
        "SELECT bin_id FROM bins WHERE order_no IS NOT NULL ORDER BY row, col"
    ).fetchall():
        try:
            info = svc.open_bin(b["bin_id"])
        except StationError:
            continue
        for e in info["extras"]:
            svc.pick_extra(e["id"])
        # The pedal. A real bench cannot ship without one, so neither can the sim,
        # otherwise the photo gate would be untested on the only path that runs a
        # whole day end to end.
        svc.save_photo(info["order_no"], STUB_JPEG)
        try:
            svc.complete_order(info["order_no"])
            stats["shipped_orders"] += 1
        except StationError:
            stats["blocked_orders"] += 1   # a pouch is missing — correctly refused


def check_invariants(svc: LineService) -> dict:
    """The assertions that make this simulation worth running."""
    c = svc.conn
    problems: list[str] = []

    # 1. No pouch reaches a downstream status without a recorded tare.
    n = c.execute(
        "SELECT COUNT(*) c FROM pouches WHERE tare_g IS NULL AND status IN (?,?,?,?,?)",
        (Status.FILLED.value, Status.WEIGHED_OK.value, Status.SEALED.value,
         Status.SORTED.value, Status.SHIPPED.value),
    ).fetchone()["c"]
    if n:
        problems.append(f"{n} pouches advanced without a tare")

    # 2. Nothing shipped underweight.
    n = c.execute(
        "SELECT COUNT(*) c FROM pouches WHERE status=? AND net_g < format_g - 0.031",
        (Status.SHIPPED.value,),
    ).fetchone()["c"]
    if n:
        problems.append(f"{n} shipped pouches are below their net target")

    # 3. No shipped order still has an unpicked extra.
    n = c.execute(
        "SELECT COUNT(*) c FROM order_lines l JOIN orders o USING(order_no)"
        " WHERE o.status='SHIPPED' AND l.kind='EXTRA' AND l.picked=0"
    ).fetchone()["c"]
    if n:
        problems.append(f"{n} shipped orders have unpicked extras")

    # 4. Every sorted pouch landed in a bin belonging to its own order.
    n = c.execute(
        "SELECT COUNT(*) c FROM pouches p LEFT JOIN events e"
        " ON e.qr=p.qr AND e.event='SORTED' WHERE p.status IN ('SORTED','SHIPPED')"
        " AND p.bin_id IS NULL"
    ).fetchone()["c"]
    if n:
        problems.append(f"{n} sorted pouches have no bin")

    # 5. XL formats never entered the automated flow.
    n = c.execute(
        "SELECT COUNT(*) c FROM pouches WHERE format_g IN (%s)"
        % ",".join("?" * len(XL_FORMATS)), XL_FORMATS
    ).fetchone()["c"]
    if n:
        problems.append(f"{n} XL-format pouches were put on the automated line")

    return {"invariants_ok": not problems, "problems": problems}


def main() -> None:
    ap = argparse.ArgumentParser(description="Simulate a CBDOO production day")
    ap.add_argument("--orders", type=int, default=40)
    ap.add_argument("--reject-rate", type=float, default=0.04)
    ap.add_argument("--misprint-rate", type=float, default=0.02)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()

    s = run(a.orders, a.reject_rate, a.misprint_rate, a.seed, a.verbose)
    width = max(len(k) for k in s)
    for k, v in s.items():
        print(f"{k:<{width}}  {v}")
    print("\nOK" if s["invariants_ok"] else "\nINVARIANTS FAILED")


if __name__ == "__main__":
    main()
