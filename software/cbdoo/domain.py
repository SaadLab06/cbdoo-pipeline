"""Pure line logic — formats, tare, weight verdicts, pouch state machine, bin allocation.

Nothing in this module does I/O. Every function is a function of its arguments, so the
entire decision layer of the line can be tested before a single euro of hardware is on
the bench. Hardware adapters live in scales.py / zpl.py / gantry.py.

Sources: English/PIPELINE_SCHEMA_EN.md, English/CALL_LOG_2026-07-22_LUKAS_EN.md,
English/ADDENDUM_2026-07-22_FOLLOWUP_LUKAS_EN.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

# --------------------------------------------------------------------------------------
# Formats
# --------------------------------------------------------------------------------------

#: Every size the shop actually sells. 2 g and 8 g were added on 2026-09-11 after
#: reading 130 real cbdoo.fr line items: they are 20 of them, about 15% of volume, and
#: were in none of these tuples. A size missing from here is not a harmless gap, it
#: falls through `compose_session` without being printed or reported.
ALL_FORMATS = (1, 2, 4, 8, 10, 20, 50, 100, 200)

#: Formats that run through the automated line (95% of volume).
#:
#: 2 g and 8 g are deliberately NOT here yet. They are small enough to belong on the
#: line, but `TARE_STATS` has no 30-bag sample for either, and inventing one would put
#: a made-up number in the path that decides whether a customer is shorted. They are
#: held and reported until someone weighs 30 empty bags of each, the same 20-minute job
#: already noted for the 1 g format.
AUTOMATED_FORMATS = (1, 4, 10, 20)

#: Formats handled off the bin matrix (call log §10 — 50/100 g are 26-28.5 cm long
#: against a 23 cm bin, they physically do not fit).
XL_FORMATS = (50, 100, 200)


def is_automated(format_g: int) -> bool:
    return format_g in AUTOMATED_FORMATS


def is_runnable(format_g: int) -> bool:
    """Automated AND we know its tare distribution.

    Separate from `is_automated` because the 1 g format is designed to run on the line
    but has no 30-bag tare sample yet. Without this check a 1 g pouch gets a bin, gets
    printed, and only fails at the tare step: a wasted label and a stalled order.
    """
    return format_g in AUTOMATED_FORMATS and format_g in TARE_STATS


# --------------------------------------------------------------------------------------
# Tare
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class TareStats:
    """Measured empty-pouch weight for one format. n=30, sampled 21 Jul 2026."""

    mean_g: float
    std_g: float
    range_g: float

    def plausible(self, tare_g: float, k: float = 6.0) -> bool:
        """Is a freshly measured tare consistent with this format?

        Guards against the operator putting the wrong pouch on the scale, or against a
        scale that has drifted off zero. k=6 sigma is deliberately loose: we want to
        catch "that's a 20 g pouch on the 4 g scale", not to police manufacturing spread.
        """
        return abs(tare_g - self.mean_g) <= max(k * self.std_g, self.range_g)


#: Measured tare per format. The 1 g format has NOT been sampled yet (call log open
#: item #4) — deliberately absent so that asking for it raises instead of silently
#: guessing a constant that would go straight into a customer's net weight.
TARE_STATS: dict[int, TareStats] = {
    4: TareStats(mean_g=3.667, std_g=0.021, range_g=0.084),
    10: TareStats(mean_g=6.079, std_g=0.014, range_g=0.059),
    20: TareStats(mean_g=8.228, std_g=0.033, range_g=0.123),
    50: TareStats(mean_g=13.610, std_g=0.069, range_g=0.310),
    100: TareStats(mean_g=16.855, std_g=0.072, range_g=0.268),
}


class MissingTareSample(LookupError):
    """Raised for a format whose 30-bag tare test has not been run yet."""


def tare_stats(format_g: int) -> TareStats:
    try:
        return TARE_STATS[format_g]
    except KeyError as exc:
        raise MissingTareSample(
            f"No 30-bag tare sample for the {format_g} g format. "
            f"Run the tare test before this format goes on the line."
        ) from exc


# --------------------------------------------------------------------------------------
# Weight verdict
# --------------------------------------------------------------------------------------


class Verdict(str, Enum):
    OK = "OK"          # green  — correct weight
    TOPUP = "TOPUP"    # orange — slightly short, top up with small buds
    UNDER = "UNDER"    # red    — short, refill properly
    OVER = "OVER"      # yellow — overfilled, remove product


#: LED colour per verdict (PIPELINE_SCHEMA_EN.md, Station B "Indicators").
VERDICT_LED = {
    Verdict.OK: "green",
    Verdict.TOPUP: "orange",
    Verdict.UNDER: "red",
    Verdict.OVER: "yellow",
}


@dataclass(frozen=True)
class Tolerance:
    """Acceptance band around the net target, in grams.

    ponytail: these are the calibration knobs. The defaults come from the Radwag WTC 600
    spec (linearity +/-0.02 g, realistic field +/-0.03-0.05 g) plus the business rule
    "never short the customer". Expect to tune `under_noise_g` upward once the real
    bench vibration is known — do NOT tune it by editing verdict logic.
    """

    under_noise_g: float = 0.03   # below target but inside measurement noise -> still OK
    topup_window_g: float = 0.50  # short by less than this -> operator tops up
    over_g: float = 0.10          # allowed overfill before it reads as waste
    over_pct: float = 0.02        # ...or this fraction of target, whichever is larger

    def over_limit(self, target_g: float) -> float:
        return max(self.over_g, target_g * self.over_pct)


DEFAULT_TOLERANCE = Tolerance()


def net_weight(gross_g: float, tare_g: float) -> float:
    return round(gross_g - tare_g, 3)


def verdict(
    net_g: float,
    target_g: float,
    tol: Tolerance = DEFAULT_TOLERANCE,
) -> Verdict:
    """Classify a net weight against its target.

    The customer must never receive less than the ordered net weight, so the band is
    deliberately asymmetric: only measurement noise is forgiven below target.
    """
    delta = net_g - target_g
    if delta > tol.over_limit(target_g):
        return Verdict.OVER
    if delta >= -tol.under_noise_g:
        return Verdict.OK
    if delta >= -tol.topup_window_g:
        return Verdict.TOPUP
    return Verdict.UNDER


def double_check(
    gross_g: float,
    pouch_tare_g: float,
    target_g: float,
    tol: Tolerance = DEFAULT_TOLERANCE,
) -> tuple[Verdict, float]:
    """Station 17 verdict — gross against THIS pouch's own tare (call log 6c).

    Using the pouch's individually measured tare rather than a per-format constant is
    the whole reason 0.01 g scales are enough: bag-to-bag manufacturing spread reaches
    0.31 g on the 50 g format, which is 31x the scale step and 310x a 1 mg step.
    """
    net = net_weight(gross_g, pouch_tare_g)
    return verdict(net, target_g, tol), net


# --------------------------------------------------------------------------------------
# Pouch state machine
# --------------------------------------------------------------------------------------


class Status(str, Enum):
    PRINTED = "PRINTED"
    PILED = "PILED"
    PRINT_VERIFIED = "PRINT_VERIFIED"
    FILLED = "FILLED"
    WEIGHED_OK = "WEIGHED_OK"
    WEIGHED_REJECT = "WEIGHED_REJECT"
    SEALED = "SEALED"
    SORTED = "SORTED"
    SHIPPED = "SHIPPED"
    MISPRINT = "MISPRINT"   # terminal — no open order matched the printed QR
    REJECTED = "REJECTED"   # terminal — scrapped rather than reworked


#: Allowed transitions (call log §12). A pouch that fails the double check goes back to
#: filling, so WEIGHED_REJECT -> FILLED is a legal loop, not an error.
TRANSITIONS: dict[Status, tuple[Status, ...]] = {
    Status.PRINTED: (Status.PILED, Status.MISPRINT),
    Status.PILED: (Status.PRINT_VERIFIED, Status.MISPRINT),
    Status.PRINT_VERIFIED: (Status.FILLED, Status.MISPRINT),
    Status.FILLED: (Status.WEIGHED_OK, Status.WEIGHED_REJECT),
    Status.WEIGHED_OK: (Status.SEALED,),
    Status.WEIGHED_REJECT: (Status.FILLED, Status.REJECTED),
    Status.SEALED: (Status.SORTED,),
    Status.SORTED: (Status.SHIPPED,),
    Status.SHIPPED: (),
    Status.MISPRINT: (),
    Status.REJECTED: (),
}


class IllegalTransition(ValueError):
    pass


def check_transition(current: Status, nxt: Status) -> None:
    if nxt not in TRANSITIONS[current]:
        raise IllegalTransition(f"{current.value} -> {nxt.value} is not allowed")


# --------------------------------------------------------------------------------------
# QR identity
# --------------------------------------------------------------------------------------

QR_PREFIX = "CB"


def make_qr(order_no: str, seq: int) -> str:
    """Build the pouch QR payload.

    Deliberately short: order number + sequence, nothing else. Variety, weight and
    target are all looked up from the database by this key. A short payload means fewer
    QR modules, which means a bigger module size at the same label area, which is the
    single cheapest defence against the real risk here — glare on glossy pouch film.
    """
    return f"{QR_PREFIX}-{order_no}-{seq}"


def parse_qr(payload: str) -> tuple[str, int]:
    parts = payload.strip().split("-")
    if len(parts) != 3 or parts[0] != QR_PREFIX:
        raise ValueError(f"not a CBDOO pouch QR: {payload!r}")
    return parts[1], int(parts[2])


# --------------------------------------------------------------------------------------
# Print queue
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PouchSpec:
    """One pouch to print, before it exists physically."""

    order_no: str
    seq: int
    variety: str
    format_g: int

    @property
    def qr(self) -> str:
        return make_qr(self.order_no, self.seq)


def build_print_queue(pouches: list[PouchSpec]) -> list[PouchSpec]:
    """Sort the day's pouches variety -> gram size.

    This ordering is load-bearing far beyond the printer: because the queue comes out
    grouped, Block 1 needs only a single-axis paddle that moves when the run changes
    (addendum §B), and the FR-900 sealer height crank is set once per batch instead of
    per bag (addendum §A). Break this ordering and both of those get more expensive.
    """
    return sorted(pouches, key=lambda p: (p.variety, p.format_g, p.order_no, p.seq))


def run_boundaries(queue: list[PouchSpec]) -> list[int]:
    """Indices where the (variety, format) run changes — i.e. where Block 1's paddle
    must step to a new tray and the sealer crank may need a new height."""
    out = []
    for i in range(1, len(queue)):
        prev, cur = queue[i - 1], queue[i]
        if (prev.variety, prev.format_g) != (cur.variety, cur.format_g):
            out.append(i)
    return out


# --------------------------------------------------------------------------------------
# Bin matrix
# --------------------------------------------------------------------------------------

#: Volume cost of one pouch in a bin, in arbitrary "points" (schema Station E:
#: "allocation in points by format"). Calibrate against a real bin once one is on site.
FORMAT_POINTS = {1: 1, 4: 1, 10: 2, 20: 3}


#: The picking shelves as built (photos 2026-09-13): one shelving unit per letter, 5 levels
#: numbered 0 (top) to 4, 8 bins per level. Unit A is A01..A08 on top down to A41..A48.
SHELF_LEVELS = 5
SHELF_BINS_PER_LEVEL = 8


@dataclass(frozen=True)
class MatrixSpec:
    # Shelf A only by default: CBDOO labels one unit at a time, and an order put in a bin
    # with no QR label yet could not be scanned at the bench. CBDOO_BIN_UNITS adds units.
    # (The top-room design's 11 x 10 table, call log section 8, is not built.)
    rows: int = SHELF_LEVELS
    cols: int = SHELF_BINS_PER_LEVEL
    pitch_x_mm: float = 207.0
    pitch_y_mm: float = 200.0
    origin_x_mm: float = 0.0
    origin_y_mm: float = 0.0
    bin_capacity_points: int = 12

    @property
    def count(self) -> int:
        return self.rows * self.cols


DEFAULT_MATRIX = MatrixSpec()


def bin_id(row: int, col: int) -> str:
    """The code written on the bin: unit letter, level, position, e.g. A01, A48, B13.

    `row` counts levels across units in order (row 5 is B's top level), so a matrix of
    SHELF_LEVELS x units rows walks the shelves A, B, C... without a lookup table.
    """
    return f"{chr(ord('A') + row // SHELF_LEVELS)}{row % SHELF_LEVELS}{col + 1}"


def bin_position(row: int, col: int, m: MatrixSpec = DEFAULT_MATRIX) -> tuple[float, float]:
    """Bin centre in gantry machine coordinates (mm)."""
    return (m.origin_x_mm + col * m.pitch_x_mm, m.origin_y_mm + row * m.pitch_y_mm)


def order_points(formats: list[int]) -> int:
    return sum(FORMAT_POINTS.get(f, 3) for f in formats if is_automated(f))


@dataclass
class Allocation:
    """Which bins an order owns. Multi-bin orders get neighbouring bins on the same row
    so the operator picks up one contiguous group (schema Station E)."""

    order_no: str
    bins: list[tuple[int, int]] = field(default_factory=list)
    xl_items: int = 0  # 50/100/200 g lines, handled off the matrix

    @property
    def bin_ids(self) -> list[str]:
        return [bin_id(r, c) for r, c in self.bins]


def allocate_bins(
    orders: list[tuple[str, list[int]]],
    m: MatrixSpec = DEFAULT_MATRIX,
    occupied: frozenset[tuple[int, int]] = frozenset(),
) -> tuple[list[Allocation], list[str]]:
    """Assign bins to a session's orders. Returns (allocations, unplaced order numbers).

    `orders` is [(order_no, [format_g per automated pouch]), ...].
    `occupied` are slots already holding a live order, skipped rather than overwritten.

    Small orders go to the front rows. This is the buildable reading of call log §9
    "predictive front-row assignment": a one-pouch order completes almost immediately,
    so putting it near the operator is where the walking is actually saved. The literal
    text ("assign that pouch's drop to a reserved front-row bin") would split a live
    order across two bins mid-flight, which breaks the one-bin-one-order pickup the
    shipping table depends on. Flagged for Lukas rather than silently implemented.

    `unplaced` is not an error. The Monday peak is ~130 orders against 110 bins, so the
    matrix physically cannot hold a whole peak day at once — it holds the orders in
    flight. Unplaced orders wait for the next wave; call this again when bins free up.
    """
    slots = [(r, c) for r in range(m.rows) for c in range(m.cols)  # row 0 = front
             if (r, c) not in occupied]
    cursor = 0
    allocations: list[Allocation] = []
    unplaced: list[str] = []

    ranked = sorted(orders, key=lambda o: (order_points(o[1]), o[0]))

    for order_no, formats in ranked:
        alloc = Allocation(order_no=order_no)
        alloc.xl_items = sum(1 for f in formats if f in XL_FORMATS)
        pts = order_points(formats)
        needed = max(1, -(-pts // m.bin_capacity_points)) if pts else (0 if alloc.xl_items else 1)

        if needed == 0:                     # XL-only order: no matrix bin at all
            allocations.append(alloc)
            continue
        if cursor + needed > len(slots):
            unplaced.append(order_no)
            continue

        # Keep a multi-bin order inside one row so the bins are physically adjacent.
        while (needed > 1 and cursor + needed <= len(slots)
               and slots[cursor][0] != slots[cursor + needed - 1][0]):
            cursor += 1
        if cursor + needed > len(slots):
            unplaced.append(order_no)
            continue

        alloc.bins = slots[cursor:cursor + needed]
        cursor += needed
        allocations.append(alloc)

    return allocations, unplaced


class BinState(str, Enum):
    EMPTY = "EMPTY"
    FILLING = "FILLING"    # red    — pouches still missing
    AWAITING_XL = "AWAITING_XL"  # orange — needs a manual 50/100 g top-up
    COMPLETE = "COMPLETE"  # green  — ready to collect


BIN_LED = {
    BinState.EMPTY: "off",
    BinState.FILLING: "red",
    BinState.AWAITING_XL: "orange",
    BinState.COMPLETE: "green",
}


def bin_state(dropped: int, expected: int, xl_pending: int) -> BinState:
    if expected == 0 and xl_pending == 0:
        return BinState.EMPTY
    if dropped < expected:
        return BinState.FILLING
    if xl_pending > 0:
        return BinState.AWAITING_XL
    return BinState.COMPLETE
