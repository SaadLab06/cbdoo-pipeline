"""Scale protocol parsers and the serial bridge.

Five scales on the line: 4 at the filling station (step 10) and 1 at the double check
(step 17). All run in *continuous emission* mode — they stream a reading ~10x/second and
we never poll. The bridge is one thread per COM port; parsing is pure functions so the
protocol work is testable today with recorded strings.

>>> HONEST STATUS OF THE PARSERS <<<
The three vendor formats below are written from the documented protocol families, not
from bytes off a scale on my bench — no unit has been bought yet. Each has a `SAMPLES`
list showing exactly what it expects. Before trusting any of them in production:

    python -m cbdoo.scales capture COM3 --seconds 30 --out kern_raw.txt

then paste ~10 lines into the matching SAMPLES list and run the tests. If the format
differs, fix the regex — that is a 5-minute job and the only part of this file that
depends on which scale gets bought. `parse_generic` already handles most of the
number-plus-unit variants and is the safe default if a vendor surprises us.
"""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from typing import Callable, Iterator

__all__ = ["Reading", "PROTOCOLS", "parse", "ScaleBridge", "FakeScale"]


@dataclass(frozen=True)
class Reading:
    grams: float
    stable: bool
    raw: str


# --------------------------------------------------------------------------------------
# Parsers — one per vendor. Return None for a line that is not a weight (echo, header,
# power-on banner); the bridge ignores those rather than crashing on them.
# --------------------------------------------------------------------------------------

# KERN KCP (Mettler MT-SICS family), e.g. "S S      3.67 g" / "S D      3.67 g"
# field 1 = S (success), field 2 = S stable / D dynamic.
_KERN = re.compile(r"^S\s+(?P<flag>[SD])\s+(?P<val>[-+]?\d+\.?\d*)\s*(?P<unit>g|kg)?", re.I)

# Radwag continuous (CBCP): stability char, mass right-aligned, unit.
# e.g. "  8.228 g" (stable) / "?   8.228 g" (unstable).
_RADWAG = re.compile(r"^(?P<flag>[?\s])\s*(?P<val>[-+]?\d+\.?\d*)\s*(?P<unit>g|kg)?\s*$", re.I)

# G&G / CAS-style CSV, e.g. "ST,GS,+   6.079 g" / "US,NT,+   6.079 g"
_GG = re.compile(
    r"^(?P<flag>ST|US)\s*,\s*(?:GS|NT)\s*,\s*(?P<val>[-+]?\s*\d+\.?\d*)\s*(?P<unit>g|kg)?", re.I
)

# Last resort: any signed decimal, optional unit. Assumed unstable unless a stability
# marker is present, because calling an unstable reading stable is the dangerous error.
_GENERIC = re.compile(r"(?P<val>[-+]?\d+\.\d+|\d+)\s*(?P<unit>g|kg)?", re.I)


def _to_grams(val: str, unit: str | None) -> float:
    g = float(val.replace(" ", ""))
    return g * 1000.0 if unit and unit.lower() == "kg" else g


def parse_kern(line: str) -> Reading | None:
    m = _KERN.match(line.strip())
    if not m:
        return None
    return Reading(_to_grams(m["val"], m["unit"]), m["flag"].upper() == "S", line)


def parse_radwag(line: str) -> Reading | None:
    m = _RADWAG.match(line.rstrip("\r\n"))
    if not m:
        return None
    return Reading(_to_grams(m["val"], m["unit"]), m["flag"] != "?", line)


def parse_gg(line: str) -> Reading | None:
    m = _GG.match(line.strip())
    if not m:
        return None
    return Reading(_to_grams(m["val"], m["unit"]), m["flag"].upper() == "ST", line)


def parse_generic(line: str) -> Reading | None:
    """Last-resort parser for a vendor format we have not characterised.

    Reports `stable=False` unless the line carries an explicit stability marker. The
    previous version defaulted to stable, which is the dangerous direction: it would
    weigh a pouch mid-wobble and pass it. If the real scale turns out to emit no
    stability marker at all, drive it with `StableLatch(require_flag=False)`, which
    settles on the value holding still instead.
    """
    m = _GENERIC.search(line)
    if not m:
        return None
    stable = bool(re.search(r"\b(ST|STABLE)\b", line, re.I)) or bool(_KERN.match(line.strip()))
    return Reading(_to_grams(m["val"], m["unit"]), stable, line)


PROTOCOLS: dict[str, Callable[[str], Reading | None]] = {
    "kern": parse_kern,
    "radwag": parse_radwag,
    "gg": parse_gg,
    "generic": parse_generic,
}

#: Lines these parsers are expected to handle. Replace with real captures per the
#: module docstring before going live.
SAMPLES = {
    "kern": ["S S      3.67 g", "S D      3.71 g", "S S     -0.02 g"],
    "radwag": ["   8.228 g", "?  8.190 g", "  -0.010 g"],
    "gg": ["ST,GS,+   6.079 g", "US,GS,+   6.010 g", "ST,NT,-   0.020 g"],
}


def parse(protocol: str, line: str) -> Reading | None:
    return PROTOCOLS[protocol](line)


# --------------------------------------------------------------------------------------
# Stability gate
# --------------------------------------------------------------------------------------


class StableLatch:
    """Turns a 10 Hz stream into one settled reading per pouch.

    A scale's own stability flag fires the instant it stops moving, which on a shop floor
    is also the instant someone leans on the bench. So we require the flag AND the value
    to hold inside `window_g` for `hold_s`. ponytail: two numbers, no filter library.
    """

    def __init__(self, window_g: float = 0.02, hold_s: float = 0.4,
                 require_flag: bool = True):
        self.window_g = window_g
        self.hold_s = hold_s
        #: False for scales that emit no stability marker: settle on the value holding
        #: still alone. Strictly weaker, so only use it when the protocol forces it.
        self.require_flag = require_flag
        self._since: float | None = None
        self._value: float | None = None

    def feed(self, r: Reading, now: float | None = None) -> float | None:
        """Returns the settled weight the first time it settles, else None."""
        now = time.monotonic() if now is None else now
        if self.require_flag and not r.stable:
            self._since = self._value = None
            return None
        if self._value is None or abs(r.grams - self._value) > self.window_g:
            self._value, self._since = r.grams, now
            return None
        if now - self._since >= self.hold_s:
            settled, self._value, self._since = r.grams, None, None
            return settled
        return None

    def reset(self) -> None:
        self._since = self._value = None


# --------------------------------------------------------------------------------------
# Serial bridge
# --------------------------------------------------------------------------------------


class ScaleBridge(threading.Thread):
    """One thread per scale: read lines, parse, hand each Reading to a callback.

    Reconnects on its own. A scale that gets unplugged mid-shift must not take the line
    service down with it — the tablet shows that scale as offline and the other three
    keep working.
    """

    def __init__(self, name: str, port: str, protocol: str = "generic",
                 baudrate: int = 9600, on_reading: Callable[[str, Reading], None] | None = None):
        super().__init__(name=f"scale-{name}", daemon=True)
        self.scale_name = name
        self.port = port
        self.protocol = protocol
        self.baudrate = baudrate
        self.on_reading = on_reading or (lambda n, r: None)
        self.last: Reading | None = None
        self.connected = False
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        import serial  # imported lazily: the whole decision layer tests without pyserial

        while not self._stop.is_set():
            try:
                with serial.Serial(self.port, self.baudrate, timeout=1) as ser:
                    self.connected = True
                    while not self._stop.is_set():
                        line = ser.readline().decode("ascii", "ignore")
                        if not line:
                            continue
                        r = parse(self.protocol, line)
                        if r:
                            self.last = r
                            self.on_reading(self.scale_name, r)
            except Exception:
                self.connected = False
                time.sleep(2)  # port gone; retry until it comes back


class FakeScale:
    """A scale that exists only in software, for the simulator and the tests.

    Models the two behaviours that actually matter: readings wobble before they settle,
    and tare is a state the scale holds, not a number we subtract afterwards.
    """

    def __init__(self, noise_g: float = 0.004, settle_reads: int = 6):
        self.gross = 0.0
        self.tare = 0.0
        self.noise_g = noise_g
        self.settle_reads = settle_reads
        self._n = 0
        self._seed = 1

    def place(self, grams: float) -> None:
        self.gross = grams
        self._n = 0

    def add(self, grams: float) -> None:
        self.gross += grams
        self._n = 0

    def do_tare(self) -> float:
        self.tare = self.gross
        return self.tare

    def clear(self) -> None:
        self.gross = 0.0
        self.tare = 0.0
        self._n = 0

    def _wobble(self) -> float:
        self._seed = (self._seed * 1103515245 + 12345) % 2147483648  # deterministic tests
        return (self._seed / 2147483648 - 0.5) * 2 * self.noise_g

    def read(self) -> Reading:
        self._n += 1
        stable = self._n > self.settle_reads
        val = self.gross - self.tare + (0.0 if stable else self._wobble() * 8) + self._wobble()
        return Reading(round(val, 2), stable, f"FAKE {val:.2f} g")

    def stream(self, n: int = 20) -> Iterator[Reading]:
        for _ in range(n):
            yield self.read()


# --------------------------------------------------------------------------------------
# CLI: capture raw bytes from a real scale so the parsers can be verified
# --------------------------------------------------------------------------------------

def _capture(port: str, seconds: int, out: str, baudrate: int) -> None:
    import serial

    end = time.time() + seconds
    with serial.Serial(port, baudrate, timeout=1) as ser, open(out, "w") as fh:
        print(f"capturing {port} @ {baudrate} for {seconds}s -> {out}")
        while time.time() < end:
            line = ser.readline().decode("ascii", "ignore")
            if line:
                fh.write(line if line.endswith("\n") else line + "\n")
                print(repr(line))
    print("done. Paste ~10 of these lines into SAMPLES and run the tests.")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="CBDOO scale tools")
    sub = ap.add_subparsers(dest="cmd", required=True)
    cap = sub.add_parser("capture", help="dump raw lines from a scale")
    cap.add_argument("port")
    cap.add_argument("--seconds", type=int, default=30)
    cap.add_argument("--baudrate", type=int, default=9600)
    cap.add_argument("--out", default="scale_raw.txt")
    a = ap.parse_args()
    if a.cmd == "capture":
        _capture(a.port, a.seconds, a.out, a.baudrate)
