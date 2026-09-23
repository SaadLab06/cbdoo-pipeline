"""The line service — the one process that knows what every pouch is doing.

Every station calls into `LineService`. Hardware adapters (printer, gantry, scales) are
constructor arguments, so the whole line runs against fakes in a test and against real
metal in the workshop with no branching in the logic.

ponytail: no MQTT broker. The original stack put Mosquitto between the tablets and the
PC, but at 300 pouches/day with one PC and two tablets, the WebSocket that FastAPI
already gives us carries the same messages with one less daemon to install, monitor and
restart. Add the broker the day a third independent subscriber appears.
"""

from __future__ import annotations

import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import db, gantry, zpl
from .domain import (
    DEFAULT_MATRIX,
    SHELF_LEVELS,
    Allocation,
    MatrixSpec,
    PouchSpec,
    Status,
    Tolerance,
    DEFAULT_TOLERANCE,
    Verdict,
    VERDICT_LED,
    XL_FORMATS,
    allocate_bins,
    bin_state,
    BIN_LED,
    build_print_queue,
    double_check,
    is_automated,
    is_runnable,
    FORMAT_POINTS,
    MissingTareSample,
    parse_qr,
    tare_stats,
    verdict as weight_verdict,
)


@dataclass
class Config:
    #: Where labels go. One string because the right answer differs per machine:
    #: tcp://<ip>:9100 for a network printer, windows:<queue name> for a USB one.
    #: `python -m cbdoo.zpl printers` lists the names.
    printer: str = "tcp://192.168.1.50:9100"
    gantry_host: str = "192.168.1.60"
    matrix: MatrixSpec = field(default_factory=lambda: DEFAULT_MATRIX)
    tolerance: Tolerance = field(default_factory=lambda: DEFAULT_TOLERANCE)
    db_path: str = "cbdoo.db"
    photos_dir: str = "photos"   # parcel photos, one file per order
    dry_run: bool = False        # True = never touch real hardware

    @classmethod
    def from_env(cls) -> "Config":
        """Read deployment settings from the environment.

        ponytail: env vars, not a config file, for everything except the printer.
        CBDOO_DRY_RUN=1 runs the whole service with the printer and gantry stubbed out,
        which is how you demo it or bring a station up before the rest exists.

        The printer is the one setting someone can change from the devices page
        instead of an env var (LineService.set_printer), so it needs to survive a
        restart on its own: CBDOO_PRINTER wins if set, else whatever was last saved
        to printer.txt next to the database, else the hardcoded default.
        """
        import os
        db_path = os.getenv("CBDOO_DB", cls.db_path)
        printer_file = Path(db_path).parent / "printer.txt"
        saved_printer = (printer_file.read_text(encoding="utf-8").strip()
                          if printer_file.exists() else None)
        return cls(
            printer=os.getenv("CBDOO_PRINTER") or saved_printer or cls.printer,
            gantry_host=os.getenv("CBDOO_GANTRY_HOST", cls.gantry_host),
            db_path=db_path,
            photos_dir=os.getenv("CBDOO_PHOTOS", cls.photos_dir),
            dry_run=os.getenv("CBDOO_DRY_RUN", "") not in ("", "0", "false"),
            # How many shelving units (A, B, ...) orders may be put in. 1 = shelf A only,
            # the pilot Lukas asked for; raise it once the next unit has its labels.
            matrix=MatrixSpec(
                rows=SHELF_LEVELS * max(1, int(os.getenv("CBDOO_BIN_UNITS", "1")))),
        )


class StationError(RuntimeError):
    """A station refused an action. The message is written to be readable on a tablet."""


class LineService:
    def __init__(self, cfg: Config | None = None, conn: sqlite3.Connection | None = None,
                 printer: Callable[[str], None] | None = None,
                 motion: Any | None = None, connect_lazily: bool = False):
        self.cfg = cfg or Config()
        self._conn = conn if conn is not None else (None if connect_lazily
                                                    else db.connect(self.cfg.db_path))
        self.printer = printer or (lambda z: zpl.send_to(self.cfg.printer, z))
        self.motion = motion or gantry.FluidNC(self.cfg.gantry_host)
        self.subscribers: list[Callable[[dict], None]] = []
        self.scales: dict[str, Any] = {}          # name -> ScaleBridge
        self._settled: dict[str, float] = {}      # name -> last settled grams
        self._open_bin: str | None = None         # bin the shipping bench is working on
        self._label: dict | None = None           # what the last bin scan actually printed

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = db.connect(self.cfg.db_path)
        return self._conn

    # -- scales -------------------------------------------------------------------

    def attach_scales(self, ports: dict[str, tuple[str, str]]) -> None:
        """Start a bridge thread per scale. `ports` is {name: (com_port, protocol)}.

        Called at startup with the real COM ports; the simulator and the tests skip it
        entirely and push weights in through the station endpoints instead.
        """
        from .scales import ScaleBridge, StableLatch

        latches = {name: StableLatch() for name in ports}

        def on_reading(name, r):
            self.publish("scale.reading", scale=name, grams=r.grams, stable=r.stable)
            settled = latches[name].feed(r)
            if settled is not None:
                self._settled[name] = settled
                self.publish("scale.settled", scale=name, grams=settled)

        for name, (port, proto) in ports.items():
            b = ScaleBridge(name, port, proto, on_reading=on_reading)
            b.start()
            self.scales[name] = b

    def settled_weight(self, name: str) -> float | None:
        """Last settled reading. The station-17 ESP32 polls this rather than parsing
        scale protocol itself — one place in the system knows what a KERN byte means."""
        return self._settled.get(name)

    # -- fan-out to tablets -------------------------------------------------------

    def publish(self, topic: str, **data: Any) -> None:
        msg = {"topic": topic, "ts": time.time(), **data}
        for fn in list(self.subscribers):
            try:
                fn(msg)
            except Exception:
                pass  # a dead tablet socket must never stall a station

    # -- order intake -------------------------------------------------------------

    def import_order(self, order_no: str, lines: list[dict], **meta) -> dict:
        """Called by n8n when the store reports a paid order."""
        db.add_order(self.conn, order_no, lines, **meta)
        self.publish("order.imported", order_no=order_no)
        return {"order_no": order_no, "lines": len(lines)}

    # -- session composition ------------------------------------------------------

    def compose_session(self) -> dict:
        """Turn open orders into a print queue and a bin allocation — one wave at a time.

        This is the "press go". It is one function on purpose: the print order and the
        bin layout have to be decided from the same snapshot, or the gantry will look
        for a bin that was never assigned.

        Only orders that fit the currently free bins are pulled into the wave. The
        Monday peak (~130 orders) is larger than the matrix (110 bins), so the matrix
        holds work in flight, not the whole day. Call this again as bins free up; the
        `unplaced` list is the backlog, not a failure.
        """
        orders = self.conn.execute(
            "SELECT o.order_no FROM orders o"
            " LEFT JOIN bins b ON b.order_no = o.order_no"
            " WHERE o.status='OPEN' AND b.bin_id IS NULL"
            " GROUP BY o.order_no ORDER BY MIN(o.created_at)"
        ).fetchall()

        specs: list[PouchSpec] = []
        per_order: list[tuple[str, list[int]]] = []
        blocked: dict[str, list[str]] = {}

        for o in orders:
            order_no = o["order_no"]
            formats: list[int] = []
            seq = 1
            for ln in self.conn.execute(
                "SELECT * FROM order_lines WHERE order_no=? AND kind='POUCH' ORDER BY id",
                (order_no,),
            ):
                for _ in range(ln["qty"]):
                    fmt = ln["format_g"]
                    formats.append(fmt)
                    if is_runnable(fmt):
                        specs.append(PouchSpec(order_no, seq, ln["variety"], fmt))
                        seq += 1
                    elif fmt in XL_FORMATS:
                        # Manual top-up by design: never printed, surfaced to the bench
                        # as an XL reminder instead. Not a problem, so not reported.
                        pass
                    elif is_automated(fmt):
                        # Meant for the line but missing its tare sample (the 1 g today).
                        # Held back here rather than printed and stalled at the scale.
                        blocked.setdefault(order_no, []).append(f"{fmt} g: no tare sample")
                    else:
                        # Anything else: a size the line has never been configured for
                        # (2 g and 8 g are sold today), or a line whose size could not be
                        # read at all. This branch used to not exist, so such a pouch was
                        # neither printed nor mentioned, and the order shipped short in
                        # silence. Report it by name.
                        label = f"{fmt} g" if fmt else "unknown size"
                        blocked.setdefault(order_no, []).append(
                            f"{label}: not configured for the line")
            per_order.append((order_no, formats))

        for order_no, reasons in blocked.items():
            db.log_event(self.conn, "session", "ORDER_HELD", order_no=order_no,
                         reasons=reasons)

        allocations, unplaced = allocate_bins(
            per_order, self.cfg.matrix, occupied=db.occupied_slots(self.conn)
        )
        db.set_bins(self.conn, allocations)

        # Only print pouches whose order has a bin waiting. Printing a label for an
        # order the gantry cannot deliver just produces a pouch bound for the rework bin.
        placed = {a.order_no for a in allocations if a.bins or a.xl_items}
        queue = build_print_queue([s for s in specs if s.order_no in placed])

        for spec in queue:
            db.create_pouch(self.conn, spec.qr, spec.order_no, spec.seq,
                            spec.variety, spec.format_g)

        self.publish("session.composed", pouches=len(queue), orders=len(orders),
                     unplaced=unplaced)
        return {
            "pouches": len(queue),
            "orders": len(orders),
            "queue": [{"qr": s.qr, "variety": s.variety, "format_g": s.format_g,
                       "order_no": s.order_no} for s in queue],
            "bins": {a.order_no: a.bin_ids for a in allocations},
            "unplaced": unplaced,
            "held": blocked,
        }

    # -- station A: labeller ------------------------------------------------------

    def print_queue(self, limit: int | None = None, location_of=None) -> dict:
        """Render and send the labels for everything still in PRINTED-pending state."""
        rows = self.conn.execute(
            "SELECT * FROM pouches WHERE status=? ORDER BY variety, format_g, order_no, seq",
            (Status.PRINTED.value,),
        ).fetchall()
        if limit:
            rows = rows[:limit]

        labels = [
            zpl.build_label(
                qr=r["qr"], variety=r["variety"], format_g=r["format_g"],
                order_no=r["order_no"],
                location=(location_of(r["variety"]) if location_of else ""),
            )
            for r in rows
        ]
        if labels and not self.cfg.dry_run:
            # Same failure mode as the gantry: a network device that may simply not
            # answer. Without this the raw socket timeout escaped as an HTTP 500, the
            # page's `await r.json()` then choked on an HTML error body, and the
            # operator got a JSON parse error instead of "check the printer".
            # Nothing advanced a status above, so a refusal here wastes nothing.
            try:
                self.printer(zpl.build_batch(labels))
            except Exception as exc:
                db.log_event(self.conn, "printer", "PRINT_FAILED", error=str(exc))
                raise StationError(
                    f"Printer did not respond ({exc}). Nothing was printed. Check the "
                    f"printer address on the devices page, then print the queue again."
                ) from exc
        self.publish("print.sent", count=len(labels))
        return {"printed": len(labels), "zpl_bytes": sum(len(l) for l in labels)}

    # -- station B1: print verification (call log 5) ------------------------------

    def verify_print(self, qr: str) -> dict:
        """Scan straight off the printer. Catches a misprint before product is wasted."""
        row = db.get_pouch(self.conn, qr)
        if row is None:
            db.log_event(self.conn, "verify", "MISPRINT_UNKNOWN_QR", qr=qr)
            raise StationError(f"Unknown QR {qr}, reject tray")
        st = Status(row["status"])
        if st in (Status.SHIPPED, Status.MISPRINT, Status.REJECTED):
            db.log_event(self.conn, "verify", "MISPRINT_CLOSED", qr=qr, was=st.value)
            raise StationError(f"Order already {st.value.lower()} — reject tray")
        if st == Status.PRINTED:
            db.advance(self.conn, qr, Status.PILED, "verify")
            row = db.get_pouch(self.conn, qr)
        if Status(row["status"]) == Status.PILED:
            db.advance(self.conn, qr, Status.PRINT_VERIFIED, "verify")

        self.publish("pouch.verified", qr=qr, variety=row["variety"],
                     format_g=row["format_g"])
        return {"qr": qr, "variety": row["variety"], "format_g": row["format_g"],
                "target_g": row["format_g"], "order_no": row["order_no"]}

    def mark_misprint(self, qr: str, reason: str = "operator") -> dict:
        row = db.get_pouch(self.conn, qr)
        if row is None:
            raise StationError(f"Unknown QR {qr}")
        db.advance(self.conn, qr, Status.MISPRINT, "verify", reject_reason=reason)
        return {"qr": qr, "status": Status.MISPRINT.value}

    # -- station B2: filling ------------------------------------------------------

    def record_tare(self, qr: str, tare_g: float) -> dict:
        """Store the tare measured on THIS pouch. The whole 0.01 g argument rests here.

        A tare wildly off the format's measured distribution means the wrong pouch is on
        the scale — cheaper to catch now than at the double check.
        """
        row = db.get_pouch(self.conn, qr)
        if row is None:
            raise StationError(f"Unknown QR {qr}")
        try:
            stats = tare_stats(row["format_g"])
        except MissingTareSample as exc:
            # Reachable only for a pouch printed before this format was held back.
            # Surface it as a refusal the operator can read, not a 500.
            raise StationError(str(exc)) from exc
        if not stats.plausible(tare_g):
            raise StationError(
                f"Tare {tare_g:.2f} g does not match a {row['format_g']} g pouch "
                f"(expected ~{stats.mean_g:.2f} g) — wrong pouch on the scale?"
            )
        self.conn.execute("UPDATE pouches SET tare_g=? WHERE qr=?", (tare_g, qr))
        self.conn.commit()
        db.log_event(self.conn, "fill", "TARE", qr=qr, tare_g=tare_g)
        return {"qr": qr, "tare_g": tare_g, "target_g": row["format_g"]}

    def fill_verdict(self, qr: str, net_g: float) -> dict:
        """Live verdict while filling — this is what drives the LED beside each scale."""
        row = db.get_pouch(self.conn, qr)
        if row is None:
            raise StationError(f"Unknown QR {qr}")
        v = weight_verdict(net_g, float(row["format_g"]), self.cfg.tolerance)
        self.publish("fill.verdict", qr=qr, net_g=net_g, verdict=v.value,
                     led=VERDICT_LED[v])
        return {"qr": qr, "net_g": net_g, "verdict": v.value, "led": VERDICT_LED[v],
                "target_g": row["format_g"]}

    def confirm_fill(self, qr: str, net_g: float) -> dict:
        """Operator validated the pouch (green, then scale back to zero)."""
        row = db.get_pouch(self.conn, qr)
        if row is None:
            raise StationError(f"Unknown QR {qr}")
        if row["tare_g"] is None:
            raise StationError("No tare recorded for this pouch — tare before filling")
        v = weight_verdict(net_g, float(row["format_g"]), self.cfg.tolerance)
        if v is not Verdict.OK:
            raise StationError(f"Cannot validate a {v.value} pouch ({net_g:.2f} g)")
        # WEIGHED_REJECT -> FILLED is a legal transition, so the rework loop needs no
        # special case here; the state machine already allows it.
        db.advance(self.conn, qr, Status.FILLED, "fill", net_g=net_g,
                   gross_g=round(net_g + row["tare_g"], 3))
        self.publish("pouch.filled", qr=qr, net_g=net_g)
        return {"qr": qr, "net_g": net_g, "status": Status.FILLED.value}

    # -- station C: double check (step 17) ---------------------------------------

    def double_check(self, qr: str, gross_g: float) -> dict:
        """Independent re-weigh of the closed pouch against its own recorded tare."""
        row = db.get_pouch(self.conn, qr)
        if row is None:
            db.log_event(self.conn, "check17", "UNKNOWN_QR", qr=qr, gross_g=gross_g)
            raise StationError(f"Unknown QR {qr}, eject to reject bin")
        if row["tare_g"] is None:
            raise StationError(f"{qr} has no recorded tare — eject to reject bin")

        v, net = double_check(gross_g, row["tare_g"], float(row["format_g"]),
                              self.cfg.tolerance)
        ok = v is Verdict.OK
        db.advance(self.conn, qr,
                   Status.WEIGHED_OK if ok else Status.WEIGHED_REJECT, "check17",
                   gross_g=gross_g, net_g=net,
                   reject_reason=None if ok else v.value)
        self.publish("check.verdict", qr=qr, verdict=v.value, net_g=net,
                     led=VERDICT_LED[v])
        return {"qr": qr, "verdict": v.value, "net_g": net, "gross_g": gross_g,
                "led": VERDICT_LED[v], "pass": ok,
                "action": "SEAL" if ok else "EJECT"}

    # -- station D: sealer --------------------------------------------------------

    def seal(self, qr: str) -> dict:
        """The FR-900 is a continuous band sealer — it feeds itself, so this is a log
        entry, not a machine command. Recorded anyway so the status chain has no gap."""
        db.advance(self.conn, qr, Status.SEALED, "sealer")
        return {"qr": qr, "status": Status.SEALED.value}

    # -- station E: gantry sorting ------------------------------------------------

    def sort(self, qr: str) -> dict:
        """QR read in the bucket -> bin coordinates -> move -> tip."""
        row = db.get_pouch(self.conn, qr)
        if row is None:
            return {"qr": qr, "bin_id": "REWORK", "gcode": None,
                    "note": "unreadable/unknown QR — rework bin, line keeps running"}

        bins = self.conn.execute(
            "SELECT * FROM bins WHERE order_no=? ORDER BY row, col", (row["order_no"],)
        ).fetchall()
        if not bins:
            return {"qr": qr, "bin_id": "REWORK", "gcode": None,
                    "note": "no bin allocated for this order — rework bin"}

        # Fill bins in order; spill to the neighbour once the first is at capacity.
        # Measured in the same points allocate_bins() sized the order with — the old
        # version divided by a fixed 3 points/pouch, so an order of 1 g pouches spilled
        # after 4 instead of 12 and could run off the end of its own allocation.
        already = self.conn.execute(
            "SELECT format_g FROM pouches WHERE order_no=? AND status IN (?,?)",
            (row["order_no"], Status.SORTED.value, Status.SHIPPED.value),
        ).fetchall()
        dropped_points = sum(FORMAT_POINTS.get(r["format_g"], 3) for r in already)
        idx = min(dropped_points // self.cfg.matrix.bin_capacity_points, len(bins) - 1)
        b = bins[idx]

        move = gantry.move_to_bin(b["row"], b["col"], b["bin_id"], self.cfg.matrix)
        if not self.cfg.dry_run:
            try:
                self.motion.send(move.gcode)
            except Exception as exc:
                # The gantry is unreachable or timed out. The pouch is sitting in the
                # bucket, so the operator needs an instruction, not a stack trace. Do
                # NOT mark it sorted: it never reached a bin, and a false SORTED would
                # let the shipping gate pass an incomplete parcel.
                db.log_event(self.conn, "gantry", "MOTION_FAILED", qr=qr,
                             order_no=row["order_no"], bin_id=b["bin_id"], error=str(exc))
                raise StationError(
                    f"Gantry did not respond ({exc}). Put {qr} in the rework bin and "
                    f"re-inject it once the gantry is back."
                ) from exc
        db.advance(self.conn, qr, Status.SORTED, "gantry", bin_id=b["bin_id"])
        self._tick_pouch_line(row["order_no"], row["variety"], row["format_g"])

        state = self._refresh_bin(row["order_no"])
        self.publish("pouch.sorted", qr=qr, bin_id=b["bin_id"], led=BIN_LED[state])
        return {"qr": qr, "bin_id": b["bin_id"], "x_mm": move.x_mm, "y_mm": move.y_mm,
                "gcode": move.gcode, "bin_state": state.value, "led": BIN_LED[state]}

    def _tick_pouch_line(self, order_no: str, variety: str, format_g: int) -> None:
        """A dropped pouch ticks its own order line off.

        The gate counts `order_lines.picked` so that a hand-filled bin and a
        gantry-filled one are the same thing to it (db.order_progress). That only holds
        if the gantry ticks the line too, which is what this does: once as many pouches
        of this variety and size are in the bin as the line asked for.
        """
        line = self.conn.execute(
            "SELECT id, qty FROM order_lines WHERE order_no=? AND kind='POUCH'"
            " AND variety=? AND format_g=? AND picked=0",
            (order_no, variety, format_g)).fetchone()
        if line is None:
            return
        dropped = self.conn.execute(
            "SELECT COUNT(*) c FROM pouches WHERE order_no=? AND variety=? AND format_g=?"
            " AND status IN (?,?)",
            (order_no, variety, format_g, Status.SORTED.value, Status.SHIPPED.value),
        ).fetchone()["c"]
        if dropped >= line["qty"]:
            self.conn.execute("UPDATE order_lines SET picked=1 WHERE id=?", (line["id"],))
            self.conn.commit()

    def _refresh_bin(self, order_no: str):
        prog = db.order_progress(self.conn, order_no)
        xl = self.conn.execute(
            "SELECT COUNT(*) c FROM order_lines WHERE order_no=? AND kind='POUCH'"
            " AND format_g IN (%s)" % ",".join("?" * len(XL_FORMATS)),
            (order_no, *XL_FORMATS),
        ).fetchone()["c"]
        state = bin_state(prog["sorted"], prog["total"], xl)
        self.conn.execute("UPDATE bins SET state=? WHERE order_no=?", (state.value, order_no))
        self.conn.commit()
        return state

    # -- station F: shipping table ------------------------------------------------

    def resolve_bin(self, code: str) -> str:
        """Turn whatever was scanned into a bin id.

        The bench is given two different codes in practice and must not care which:

          A11        the bin's own label, as the Google Sheet has named bins for years
          453451     an order number, which is what the doypack sticker QR carries

        The doypack QR is per ORDER, not per pouch: every doypack of order 453451 has
        the same code on it, because the sticker's job is to say which order this bag
        belongs to. So scanning any bag in the bin opens that bin, and scanning the bin
        label does the same thing.
        """
        code = code.strip()
        b = self.conn.execute("SELECT bin_id FROM bins WHERE bin_id=?", (code,)).fetchone()
        if b is not None:
            return b["bin_id"]

        row = self.conn.execute(
            "SELECT bin_id FROM bins WHERE order_no=? ORDER BY bin_id LIMIT 1",
            (code,)).fetchone()
        if row is not None:
            return row["bin_id"]

        if self.conn.execute("SELECT 1 FROM orders WHERE order_no=?",
                             (code,)).fetchone():
            raise StationError(
                f"Order {code} has no bin yet. It has not been through composition.")
        raise StationError(f"Unknown code {code}: neither a bin nor an order")

    def open_bin(self, code: str) -> dict:
        """Scan the bin label or any doypack in it: returns everything the operator
        needs (schema Station F, which removed the old prepare-in-advance step 20)."""
        bin_id = self.resolve_bin(code)
        b = self.conn.execute("SELECT * FROM bins WHERE bin_id=?", (bin_id,)).fetchone()
        if b is None or not b["order_no"]:
            raise StationError(f"Bin {bin_id} is not assigned to an order")

        db.log_event(self.conn, "shipping", "BIN_OPENED",
                     order_no=b["order_no"], bin_id=bin_id)
        self._open_bin = bin_id
        self._label = None
        carrier = self.conn.execute(
            "SELECT carrier FROM orders WHERE order_no=?",
            (b["order_no"],)).fetchone()["carrier"]
        # v1 prints nothing here: the worker labels the parcel by hand, as today, and the
        # carrier label is v2 (agreed with Lukas 2026-09-13). A placeholder on every scan
        # was paper nobody needed. Once a source is configured, print first, then build
        # the payload: parcel() can only report a label that already printed.
        if self.carrier_label_source is not None:
            self._print_carrier_label(b["order_no"], bin_id, carrier)
        parcel = self.parcel(bin_id)
        self.publish("ship.opened", **parcel)
        return parcel

    #: Where the carrier label comes from. Set this to a callable taking the order
    #: number and returning ZPL (api.py does, from carrier.from_env()). While it is None
    #: the bench prints nothing at all, which is v1. When it is set but a fetch fails,
    #: a clearly-marked placeholder prints instead, never a forged tracking number.
    carrier_label_source: Callable[[str], str] | None = None

    def _print_carrier_label(self, order_no: str, bin_id: str,
                             carrier: str | None) -> dict:
        """Print on the bin scan, per EXPEDITION_TABLE.md: the label is a piece of paper
        that commits nothing, so it does not wait for the gate.

        Never raises. A dead printer must not stop the operator from packing a parcel
        he can label by hand; the shipping gate is what protects correctness, not this.

        Returns what came out, because the operator cannot tell a real carrier label
        from a placeholder at a glance once he is moving: `kind` is "carrier" only when
        the shop's own label was fetched and spooled. Anything else has to reach the
        tablet, or a parcel goes out with no scannable barcode on it.

        A failed fetch still prints the placeholder. Printing nothing would leave the
        operator with a parcel, no paper and no explanation, which is how a parcel ends
        up in the sack unlabelled.
        """
        if self.cfg.dry_run:
            return self._set_label("skipped", "mode essai (CBDOO_DRY_RUN)")

        kind, reason = "carrier", None
        try:
            z = self.carrier_label_source(order_no)     # only called once one is set
        except Exception as exc:                        # noqa: BLE001
            kind, reason = "placeholder", f"{type(exc).__name__}: {exc}"
            db.log_event(self.conn, "shipping", "CARRIER_LABEL_UNAVAILABLE",
                         order_no=order_no, bin_id=bin_id, error=reason)
        if kind == "placeholder":
            z = zpl.build_carrier_placeholder(order_no, bin_id, carrier, reason)

        try:
            self.printer(z)
        except Exception as exc:                        # noqa: BLE001
            db.log_event(self.conn, "shipping", "CARRIER_LABEL_FAILED",
                         order_no=order_no, bin_id=bin_id, error=str(exc))
            self.publish("ship.label_failed", order_no=order_no, error=str(exc))
            return self._set_label("none", f"imprimante: {exc}")

        db.log_event(self.conn, "shipping", "CARRIER_LABEL", order_no=order_no,
                     bin_id=bin_id, kind=kind)
        return self._set_label(kind, reason)

    def _set_label(self, kind: str, reason: str | None) -> dict:
        """ponytail: one bench, one open bin, so one variable — same as `_open_bin`."""
        self._label = {"kind": kind, "reason": reason}
        return self._label

    def parcel(self, bin_id: str) -> dict:
        """The full picture of one bin. Read-only, so both the bench and the tablet
        call it. The tablet mirror is the same payload, not a second query path that
        can drift out of step with the bench."""
        b = self.conn.execute("SELECT * FROM bins WHERE bin_id=?", (bin_id,)).fetchone()
        if b is None or not b["order_no"]:
            raise StationError(f"Bin {bin_id} is not assigned to an order")
        order_no = b["order_no"]

        # The checklist is the ORDER, not the line's output. `pouches` rows only exist
        # once the automated line has run one, and none of that line is built: today a
        # human fills the bin from the Google Sheet. Listing pouch rows showed the
        # worker an empty list and nothing to tick, so the parcel could never close.
        placeholders = ",".join("?" * len(XL_FORMATS))
        pouch_lines = self.conn.execute(
            f"SELECT id, variety, format_g, qty, picked FROM order_lines"
            f" WHERE order_no=? AND kind='POUCH'"
            f" AND (format_g IS NULL OR format_g NOT IN ({placeholders}))"
            f" ORDER BY id",
            (order_no, *XL_FORMATS),
        ).fetchall()
        # Weights, when a pouch actually went through the line. Display only.
        weighed = {(r["variety"], r["format_g"]): r["net_g"] for r in self.conn.execute(
            "SELECT variety, format_g, net_g FROM pouches WHERE order_no=?", (order_no,)
        ).fetchall()}
        pouches = [
            {"line_id": r["id"], "variety": r["variety"], "format_g": r["format_g"],
             "qty": r["qty"], "picked": bool(r["picked"]),
             "net_g": weighed.get((r["variety"], r["format_g"]))}
            for r in pouch_lines
        ]
        extras = self.conn.execute(
            "SELECT id, sku, qty, picked FROM order_lines WHERE order_no=? AND kind='EXTRA'",
            (order_no,),
        ).fetchall()
        xl = self.conn.execute(
            "SELECT variety, format_g, qty FROM order_lines WHERE order_no=?"
            " AND kind='POUCH' AND format_g IN (%s)" % ",".join("?" * len(XL_FORMATS)),
            (order_no, *XL_FORMATS),
        ).fetchall()
        ok, missing = self.can_ship(order_no)
        prog = db.order_progress(self.conn, order_no)

        # Lines whose SIZE could not be read off the shop (a free gift with no
        # `pa_quantite`). Every bag is hand-prepared today, so "the line cannot run this
        # size" is not a warning any more; not knowing how many grams to put in one
        # still is, and the worker has to see it.
        held = [
            {"variety": r["variety"], "format_g": None, "qty": r["qty"],
             "why": "taille inconnue: vérifier la commande"}
            for r in pouch_lines if r["format_g"] is None
        ]

        return {
            "bin_id": bin_id,
            "order_no": order_no,
            "carrier": self.conn.execute(
                "SELECT carrier FROM orders WHERE order_no=?", (order_no,)).fetchone()["carrier"],
            "pouches": [dict(p) for p in pouches],
            "extras": [dict(e) for e in extras],
            # Call log §11: 50/100 g never reach the matrix, so the tablet has to say so
            "xl_reminders": [f"+ {r['qty']}x {r['format_g']} g {r['variety']} from the XL zone"
                             for r in xl],
            "held": held,
            "counts": {
                "pouches_done": prog["sorted"],
                "pouches_expected": prog["expected"],
                "extras_done": sum(1 for e in extras if e["picked"]),
                "extras_total": len(extras),
            },
            "photo": self.photo_url(order_no),
            # Only meaningful for the bin actually on the bench: it describes the paper
            # that came out of the printer on THIS scan, not a property of the order.
            "label": self._label if bin_id == self._open_bin else None,
            "can_ship": ok,
            "missing": missing,
        }

    def current_parcel(self) -> dict | None:
        """What the bench is holding right now, or None between parcels.

        ponytail: one bench, so one variable. This is what a tablet asks for when it
        joins late or wakes from sleep, instead of replaying the WebSocket.
        """
        if self._open_bin is None:
            return None
        try:
            return self.parcel(self._open_bin)
        except StationError:
            self._open_bin = None
            return None

    def pick_line(self, line_id: int) -> dict:
        """Tick one line off at the bench: an extra off the shelf, or a bag the worker
        has just put in the parcel. Same action either way, because to the gate they are
        the same thing: a line of the order somebody has accounted for."""
        row = self.conn.execute(
            "SELECT order_no, sku, kind, variety, format_g FROM order_lines WHERE id=?",
            (line_id,)).fetchone()
        if row is None:
            raise StationError(f"Unknown order line {line_id}")
        self.conn.execute("UPDATE order_lines SET picked=1 WHERE id=?", (line_id,))
        self.conn.commit()
        label = row["sku"] or f"{row['variety']} {row['format_g']} g"
        db.log_event(self.conn, "shipping", "LINE_PICKED", order_no=row["order_no"],
                     kind=row["kind"], item=label)
        self.publish("ship.extra", order_no=row["order_no"], sku=label,
                     line_id=line_id)
        return {"line_id": line_id, "picked": True}

    # -- the parcel photo ---------------------------------------------------------
    #
    # One file per order, named after the order, so "has this parcel been
    # photographed?" is a stat() and not a column, a cache or a table to migrate.
    # It also survives a service restart mid-batch, which an in-memory flag would not.

    _SAFE = re.compile(r"[^A-Za-z0-9_-]")
    MAX_PHOTO_BYTES = 8 * 1024 * 1024

    # -- printer setup, from the browser instead of a batch file --------------------
    #
    # The install check page (devices.html) needs to let someone who has never opened
    # a terminal point the line at their printer. `self.cfg.printer` is read fresh by
    # the print lambda on every call (see __init__), so changing it here takes effect
    # immediately, no restart. `printer.txt` next to the database is what makes that
    # survive one - Config.from_env() reads it back on the next launch.

    _PRINTER_SCHEMES = ("tcp", "windows", "file")

    def _printer_file(self) -> Path:
        return Path(self.cfg.db_path).parent / "printer.txt"

    def printer_status(self) -> dict:
        return {"target": self.cfg.printer, "usb_printers": zpl.windows_printers()}

    def set_printer(self, target: str) -> dict:
        scheme = target.partition(":")[0]
        if scheme not in self._PRINTER_SCHEMES:
            raise StationError(
                f"Adresse imprimante non reconnue : {target!r}. "
                "Doit commencer par tcp:// (réseau), windows: (USB) ou file: (test).")
        self.cfg.printer = target
        f = self._printer_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(target, encoding="utf-8")
        return {"target": target}

    def test_printer(self) -> dict:
        try:
            self.printer(zpl.TEST_LABEL)
        except Exception as e:
            raise StationError(f"Échec de l'impression ({self.cfg.printer}) : {e}")
        return {"ok": True, "target": self.cfg.printer}

    def photo_path(self, order_no: str) -> Path:
        """Order numbers come from WooCommerce, so they are outside data: sanitise
        before they become a filename."""
        safe = self._SAFE.sub("_", order_no)[:64]
        if not safe:
            raise StationError(f"Unusable order number {order_no!r}")
        return Path(self.cfg.photos_dir) / f"{safe}.jpg"

    def photo_url(self, order_no: str) -> str | None:
        path = self.photo_path(order_no)
        return f"/photos/{path.name}" if path.exists() else None

    def save_photo(self, order_no: str, jpeg: bytes) -> dict:
        """Store the proof-of-contents shot. Overwrites: one parcel, one photo."""
        if not self.conn.execute(
                "SELECT 1 FROM orders WHERE order_no=?", (order_no,)).fetchone():
            raise StationError(f"Unknown order {order_no}")
        if jpeg[:3] != bytes((0xFF, 0xD8, 0xFF)):
            raise StationError("That is not a JPEG. Is the camera actually running?")
        if len(jpeg) > self.MAX_PHOTO_BYTES:
            raise StationError("Photo too large")
        path = self.photo_path(order_no)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(jpeg)
        db.log_event(self.conn, "shipping", "PHOTO", order_no=order_no,
                     path=str(path), bytes=len(jpeg))
        self.publish("ship.photo", order_no=order_no, photo=self.photo_url(order_no))
        return {"order_no": order_no, "photo": self.photo_url(order_no)}

    def can_ship(self, order_no: str) -> tuple[bool, list[str]]:
        """The gate. Every pouch in the bin, every extra scanned, and a photo on disk.

        The photo is the last condition on purpose (EXPEDITION_TABLE.md §2): the
        carrier label is a piece of paper that commits nothing and can print early,
        but nothing becomes SHIPPED without a picture of what went in the box.
        """
        missing: list[str] = []
        prog = db.order_progress(self.conn, order_no)
        # `expected`, not `total`: a pouch the line never printed (a size it is not
        # configured for) has no row in `pouches`, and counting only that table let such
        # a parcel pass the gate with the item simply absent.
        if prog["sorted"] < prog["expected"]:
            missing.append(f"{prog['expected'] - prog['sorted']} sachet(s) non coché(s)")
        if prog["extras_pending"]:
            missing.append(f"{prog['extras_pending']} produit(s) annexe(s) non scanné(s)")
        if not self.photo_path(order_no).exists():
            missing.append("pas de photo du colis")
        return (not missing, missing)

    def complete_order(self, order_no: str, photo_path: str | None = None) -> dict:
        ok, missing = self.can_ship(order_no)
        if not ok:
            raise StationError("Colis incomplet : " + " · ".join(missing))
        photo_path = photo_path or str(self.photo_path(order_no))
        for p in self.conn.execute(
            "SELECT qr FROM pouches WHERE order_no=? AND status=?",
            (order_no, Status.SORTED.value),
        ).fetchall():
            db.advance(self.conn, p["qr"], Status.SHIPPED, "shipping")
        self.conn.execute(
            "UPDATE orders SET status='SHIPPED', shipped_at=? WHERE order_no=?",
            (time.time(), order_no),
        )
        self.conn.execute("UPDATE bins SET order_no=NULL, state='EMPTY' WHERE order_no=?",
                          (order_no,))
        self.conn.commit()
        db.log_event(self.conn, "shipping", "SHIPPED", order_no=order_no, photo=photo_path)
        if self._open_bin is not None:
            self._open_bin = None
            self._label = None
        self.publish("order.shipped", order_no=order_no,
                     counts=self.day_counts())
        return {"order_no": order_no, "status": "SHIPPED", "photo": photo_path}

    def day_counts(self) -> dict:
        """The counter under the tablet: parcels finished today out of the orders exported
        for today, overall and per carrier (the blocking count before pickup, step 29).

        "Today" starts at local midnight. It was a rolling 24 h, which at 9 am still
        counted yesterday afternoon. `total` is finished today plus every order still
        waiting in a bin, which is what Lukas means by the orders exported.
        """
        midnight = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
        per: dict[str, dict[str, int]] = {}

        def add(carrier: str | None, n: int, done: bool) -> None:
            c = per.setdefault(carrier or "UNKNOWN", {"done": 0, "total": 0})
            c["total"] += n
            if done:
                c["done"] += n

        for r in self.conn.execute(
                "SELECT carrier, COUNT(*) c FROM orders WHERE status='SHIPPED'"
                " AND shipped_at >= ? GROUP BY carrier", (midnight,)):
            add(r["carrier"], r["c"], done=True)
        # DISTINCT: a big order can spill into a second bin and is still one parcel.
        for r in self.conn.execute(
                "SELECT o.carrier, COUNT(DISTINCT o.order_no) c FROM orders o"
                " JOIN bins b ON b.order_no = o.order_no"
                " WHERE o.status NOT IN ('SHIPPED', 'CANCELLED') GROUP BY o.carrier"):
            add(r["carrier"], r["c"], done=False)
        return {"done": sum(c["done"] for c in per.values()),
                "total": sum(c["total"] for c in per.values()),
                "carriers": per}

    # -- Catherine's remote check ---------------------------------------------------
    #
    # Every finished parcel waits for one look from her desk: the photo next to what the
    # order calls for. Same building, same Wi-Fi, so her page reads the photo straight
    # off this laptop and nothing is uploaded anywhere. A parcel waits up to a week,
    # so Friday afternoon's batch is still there on Monday.

    #: Older than this, a parcel has left with the carrier and a verdict could change
    #: nothing. It also keeps rehearsal parcels in an old database out of her queue.
    CHECK_WINDOW_S = 7 * 24 * 3600

    def check_queue(self) -> dict:
        """The oldest finished parcel not checked yet, how many are left, and the orders
        currently marked wrong."""
        rows = self.conn.execute(
            "SELECT o.order_no, o.carrier FROM orders o"
            " LEFT JOIN checks c ON c.order_no = o.order_no"
            " WHERE o.status='SHIPPED' AND c.order_no IS NULL AND o.shipped_at >= ?"
            " ORDER BY o.shipped_at, o.rowid",
            (time.time() - self.CHECK_WINDOW_S,)).fetchall()
        nxt = None
        if rows:
            order_no = rows[0]["order_no"]
            nxt = {
                "order_no": order_no,
                "carrier": rows[0]["carrier"],
                "photo": self.photo_url(order_no),
                # Every line, XL included: she checks the parcel, not what the bin held.
                "lines": [dict(r) for r in self.conn.execute(
                    "SELECT kind, sku, variety, format_g, qty FROM order_lines"
                    " WHERE order_no=? ORDER BY kind DESC, id", (order_no,))],
            }
        return {"next": nxt, "remaining": len(rows), "errors": self.check_errors()}

    def check_errors(self) -> list[dict]:
        """Orders Catherine marked Erreur and has not marked Corrigé. The tablet shows
        each one as a red strip until she does."""
        return [dict(r) for r in self.conn.execute(
            "SELECT o.order_no, o.carrier FROM checks c"
            " JOIN orders o ON o.order_no = c.order_no"
            " WHERE c.verdict='ERROR' ORDER BY c.ts")]

    def record_check(self, order_no: str, verdict: str) -> dict:
        """OK, Erreur, or Corrigé (which is OK again). One row per order, overwritten, so
        a fixed parcel stops being an error; the history stays in `events`."""
        if verdict not in ("OK", "ERROR"):
            raise StationError(f"Verdict inconnu : {verdict!r} (OK ou ERROR)")
        row = self.conn.execute(
            "SELECT status FROM orders WHERE order_no=?", (order_no,)).fetchone()
        if row is None:
            raise StationError(f"Commande inconnue : {order_no}")
        if row["status"] != "SHIPPED":
            raise StationError(
                f"Commande {order_no} pas encore terminée (COLIS TERMINÉ non appuyé)")
        self.conn.execute(
            "INSERT INTO checks (order_no, verdict, ts) VALUES (?,?,?)"
            " ON CONFLICT(order_no) DO UPDATE SET verdict=excluded.verdict, ts=excluded.ts",
            (order_no, verdict, time.time()))
        self.conn.commit()
        db.log_event(self.conn, "check", f"CHECK_{verdict}", order_no=order_no)
        self.publish("check.done", order_no=order_no, verdict=verdict)
        return {"order_no": order_no, "verdict": verdict}
