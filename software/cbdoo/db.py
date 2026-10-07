"""SQLite persistence for the line.

ponytail: SQLite, not Postgres. One workshop mini-PC, one writer process, ~300 pouches
and ~130 orders a day. WAL mode handles the tablet reads. Move to Postgres the day a
second machine needs to write, not before.

Every state change also lands in `events`, append-only. That table is the traceability
record (schema Station B "every weighing logged") and the thing you read when a customer
disputes a weight three weeks later.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Iterable

from .domain import Status, XL_FORMATS, check_transition

SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS orders (
    order_no    TEXT PRIMARY KEY,
    source_id   TEXT,                       -- WooCommerce order id
    carrier     TEXT,
    status      TEXT NOT NULL DEFAULT 'OPEN',  -- OPEN | PACKED | SHIPPED | CANCELLED
    created_at  REAL NOT NULL,
    shipped_at  REAL
);

CREATE TABLE IF NOT EXISTS order_lines (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    order_no    TEXT NOT NULL REFERENCES orders(order_no),
    kind        TEXT NOT NULL,              -- POUCH | EXTRA (oils, gummies, accessories)
    sku         TEXT,
    variety     TEXT,
    format_g    INTEGER,
    qty         INTEGER NOT NULL DEFAULT 1,
    picked      INTEGER NOT NULL DEFAULT 0  -- EXTRA lines: scanned at the shipping table
);

CREATE TABLE IF NOT EXISTS pouches (
    qr          TEXT PRIMARY KEY,
    order_no    TEXT NOT NULL REFERENCES orders(order_no),
    seq         INTEGER NOT NULL,
    variety     TEXT NOT NULL,
    format_g    INTEGER NOT NULL,
    status      TEXT NOT NULL,
    tare_g      REAL,                       -- measured on THIS pouch at filling
    net_g       REAL,
    gross_g     REAL,
    bin_id      TEXT,
    reject_reason TEXT,
    printed_at  REAL, filled_at REAL, weighed_at REAL, sealed_at REAL,
    sorted_at   REAL, shipped_at REAL
);

CREATE TABLE IF NOT EXISTS bins (
    bin_id      TEXT PRIMARY KEY,
    row         INTEGER NOT NULL,
    col         INTEGER NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'MATRIX',  -- MATRIX | XL | REWORK
    order_no    TEXT,
    state       TEXT NOT NULL DEFAULT 'EMPTY'
);

CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          REAL NOT NULL,
    station     TEXT NOT NULL,
    qr          TEXT,
    order_no    TEXT,
    event       TEXT NOT NULL,
    payload     TEXT
);

-- Catherine's remote check: one verdict per finished parcel. A table of its own, not a
-- column on orders, so an existing cbdoo.db picks it up through IF NOT EXISTS with no
-- migration step.
CREATE TABLE IF NOT EXISTS checks (
    order_no    TEXT PRIMARY KEY REFERENCES orders(order_no),
    verdict     TEXT NOT NULL,              -- OK | ERROR
    ts          REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_pouches_order  ON pouches(order_no);
CREATE INDEX IF NOT EXISTS ix_pouches_status ON pouches(status);
CREATE INDEX IF NOT EXISTS ix_events_qr      ON events(qr);
CREATE INDEX IF NOT EXISTS ix_events_ts      ON events(ts);
"""


def connect(path: str | Path = "cbdoo.db") -> sqlite3.Connection:
    # Make the folder rather than trusting the launcher to have made it. Without this,
    # a CBDOO_DB pointing at a directory that does not exist turns EVERY endpoint into
    # a 500 with a raw traceback and no readable cause. save_photo() already does the
    # same for the photo folder.
    parent = Path(path).parent
    if str(parent) not in ("", "."):
        parent.mkdir(parents=True, exist_ok=True)
    # A writer waits 5 s at most for another one (2026-10-07; the default, said here on purpose).
    # The bench writes under Poste.lock and the journal under its own lock, which etat() also
    # takes, so every second spent waiting here is a second both screens stand frozen: 30 s, as
    # the slowdown report first suggested, would freeze them 30 s. Since every write now commits
    # or rolls back on its own (no file I/O inside a transaction), a writer holds the database
    # for milliseconds, and 5 s only runs out when something is really wrong: the write then
    # fails, rolls back, and the next press or the journal's next pass works.
    conn = sqlite3.connect(str(path), timeout=5.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


# --------------------------------------------------------------------------------------
# Writes
# --------------------------------------------------------------------------------------


def log_event(
    conn: sqlite3.Connection,
    station: str,
    event: str,
    qr: str | None = None,
    order_no: str | None = None,
    **payload: Any,
) -> None:
    conn.execute(
        "INSERT INTO events (ts, station, qr, order_no, event, payload) VALUES (?,?,?,?,?,?)",
        (time.time(), station, qr, order_no, event, json.dumps(payload) if payload else None),
    )
    conn.commit()


def add_order(
    conn: sqlite3.Connection,
    order_no: str,
    lines: Iterable[dict],
    source_id: str | None = None,
    carrier: str | None = None,
) -> None:
    """Insert an order and its lines. Idempotent on order_no: the WooCommerce webhook
    fires more than once for the same order and must not duplicate pouches."""
    if conn.execute("SELECT 1 FROM orders WHERE order_no=?", (order_no,)).fetchone():
        return
    conn.execute(
        "INSERT INTO orders (order_no, source_id, carrier, created_at) VALUES (?,?,?,?)",
        (order_no, source_id, carrier, time.time()),
    )
    for ln in lines:
        conn.execute(
            "INSERT INTO order_lines (order_no, kind, sku, variety, format_g, qty)"
            " VALUES (?,?,?,?,?,?)",
            (order_no, ln.get("kind", "POUCH"), ln.get("sku"), ln.get("variety"),
             ln.get("format_g"), ln.get("qty", 1)),
        )
    conn.commit()
    log_event(conn, "n8n", "ORDER_IMPORTED", order_no=order_no)


def create_pouch(conn: sqlite3.Connection, qr: str, order_no: str, seq: int,
                 variety: str, format_g: int) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO pouches (qr, order_no, seq, variety, format_g, status, printed_at)"
        " VALUES (?,?,?,?,?,?,?)",
        (qr, order_no, seq, variety, format_g, Status.PRINTED.value, time.time()),
    )
    conn.commit()
    log_event(conn, "labeller", "PRINTED", qr=qr, order_no=order_no,
              variety=variety, format_g=format_g)


def get_pouch(conn: sqlite3.Connection, qr: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM pouches WHERE qr=?", (qr,)).fetchone()


_TIMESTAMP_COLUMN = {
    Status.FILLED: "filled_at",
    Status.WEIGHED_OK: "weighed_at",
    Status.WEIGHED_REJECT: "weighed_at",
    Status.SEALED: "sealed_at",
    Status.SORTED: "sorted_at",
    Status.SHIPPED: "shipped_at",
}


def advance(conn: sqlite3.Connection, qr: str, nxt: Status, station: str,
            **fields: Any) -> sqlite3.Row:
    """Move a pouch to its next status, refusing illegal jumps.

    Refusing is the point: it means a pouch cannot be sealed without having been weighed,
    or shipped without having been sorted, no matter what order the stations fire in.
    """
    row = get_pouch(conn, qr)
    if row is None:
        raise KeyError(f"unknown pouch {qr!r}")
    check_transition(Status(row["status"]), nxt)

    sets, vals = ["status=?"], [nxt.value]
    col = _TIMESTAMP_COLUMN.get(nxt)
    if col:
        sets.append(f"{col}=?")
        vals.append(time.time())
    for k, v in fields.items():
        sets.append(f"{k}=?")
        vals.append(v)
    vals.append(qr)
    conn.execute(f"UPDATE pouches SET {', '.join(sets)} WHERE qr=?", vals)
    conn.commit()
    log_event(conn, station, nxt.value, qr=qr, order_no=row["order_no"], **fields)
    return get_pouch(conn, qr)


def occupied_slots(conn: sqlite3.Connection) -> frozenset[tuple[int, int]]:
    """Bins currently holding a live order. Never reassign these under an operator."""
    return frozenset(
        (r["row"], r["col"])
        for r in conn.execute("SELECT row, col FROM bins WHERE order_no IS NOT NULL")
    )


def set_bins(conn: sqlite3.Connection, allocations, clear_first: bool = False) -> None:
    """Write a bin allocation.

    `clear_first` is False by default: composing a new wave must not steal the bin an
    operator is halfway through filling. Only a deliberate end-of-day reset clears.
    """
    if clear_first:
        conn.execute("UPDATE bins SET order_no=NULL, state='EMPTY'")
    for alloc in allocations:
        for (r, c), bid in zip(alloc.bins, alloc.bin_ids):
            conn.execute(
                "INSERT INTO bins (bin_id, row, col, kind, order_no, state)"
                " VALUES (?,?,?,'MATRIX',?,'FILLING')"
                " ON CONFLICT(bin_id) DO UPDATE SET order_no=excluded.order_no,"
                " state=excluded.state, row=excluded.row, col=excluded.col",
                (bid, r, c, alloc.order_no),
            )
    conn.commit()


def bin_for_order(conn: sqlite3.Connection, order_no: str) -> sqlite3.Row | None:
    """First (lowest) bin of an order: where the gantry drops the next pouch.

    Multi-bin orders fill their first bin before spilling into the neighbour; `capacity`
    logic lives in api.py where the drop count is known.
    """
    return conn.execute(
        "SELECT * FROM bins WHERE order_no=? ORDER BY row, col LIMIT 1", (order_no,)
    ).fetchone()


def order_progress(conn: sqlite3.Connection, order_no: str) -> dict:
    """How complete is this order, counted against what the ORDER calls for.

    Counted on `order_lines`, not on the `pouches` table, and that is the whole point.
    A pouch row only exists once the automated line has printed and run it, and **none
    of that line is built**: today humans fill the bins by hand from the Google Sheet.
    Counting SORTED pouches therefore counted zero forever, so the shipping gate refused
    every single parcel and the bench could not ship at all.

    `order_lines.picked` is the one signal, whoever set it: the worker ticking the bag
    off at the bench, or `sort()` when the gantry eventually drops one. One rule, both
    worlds, and nothing to rewrite when the automation arrives.

    XL is excluded because 50/100/200 g never reach the bin matrix by design; they have
    their own reminder on the tablet.
    """
    placeholders = ",".join("?" * len(XL_FORMATS))
    lines = conn.execute(
        f"SELECT qty, picked FROM order_lines"
        f" WHERE order_no=? AND kind='POUCH'"
        f" AND (format_g IS NULL OR format_g NOT IN ({placeholders}))",
        (order_no, *XL_FORMATS),
    ).fetchall()
    expected = sum(r["qty"] for r in lines)
    done = sum(r["qty"] for r in lines if r["picked"])

    extras = conn.execute(
        "SELECT COUNT(*) c FROM order_lines WHERE order_no=? AND kind='EXTRA' AND picked=0",
        (order_no,),
    ).fetchone()["c"]

    # `total` is the same number as `expected`: both mean "bags this order calls for".
    # It is kept because bin_state() and the LED read it.
    return {"total": expected, "sorted": done, "extras_pending": extras,
            "expected": expected}
