"""Sorting gantry — bin coordinates to G-code, and a FluidNC client.

The gantry is an XY plotter that carries a tipping bucket over an 11x10 bin matrix.
FluidNC (ESP32, ~50 EUR) speaks G-code over telnet, so the "motion control software" for
this project is: turn a bin id into two numbers and send three lines of text.

>>> WHAT IS NOT FINAL <<<
- `SAFE_FEED_MM_MIN` and the settle delays are guesses. Tune on the real frame; a 2.3 m
  belt-driven axis will ring after a fast move and the bucket must not tip mid-wobble.
- The dump command depends on how the bucket servo is wired. FluidNC M62/M63 (digital
  out) is assumed; if the servo hangs off its own ESP32 instead, swap `_dump_lines`.
- Machine origin, homing direction and soft limits come from the FluidNC config, which
  cannot be written until the frame is built.
"""

from __future__ import annotations

import socket
from dataclasses import dataclass

from .domain import DEFAULT_MATRIX, MatrixSpec, bin_position

SAFE_FEED_MM_MIN = 6000.0     # 100 mm/s — conservative for a 2.3 m belt axis
SETTLE_S = 0.3                # let the frame stop ringing before tipping the bucket
DUMP_IO = 0                   # FluidNC digital output driving the bucket servo


@dataclass(frozen=True)
class Move:
    bin_id: str
    x_mm: float
    y_mm: float
    gcode: str


def _dump_lines(dwell_s: float = 0.4) -> list[str]:
    return [f"M62 P{DUMP_IO}", f"G4 P{dwell_s}", f"M63 P{DUMP_IO}"]


def move_to_bin(row: int, col: int, bin_id: str,
                m: MatrixSpec = DEFAULT_MATRIX) -> Move:
    """G-code to carry the bucket over a bin, tip it, and release.

    Absolute coordinates every time (G90). Relative moves would accumulate error over a
    day of sorting and the closed-loop driver on the long axis is there precisely because
    one lost step mis-sorts every subsequent order.
    """
    x, y = bin_position(row, col, m)
    lines = [
        "G90",
        f"G1 X{x:.2f} Y{y:.2f} F{SAFE_FEED_MM_MIN:.0f}",
        f"G4 P{SETTLE_S}",
        *_dump_lines(),
    ]
    return Move(bin_id=bin_id, x_mm=x, y_mm=y, gcode="\n".join(lines))


def home() -> str:
    return "$H"


def park(m: MatrixSpec = DEFAULT_MATRIX) -> str:
    """Return under the sealer drop point — the bucket's only loading position."""
    return f"G90\nG1 X{m.origin_x_mm:.2f} Y{m.origin_y_mm:.2f} F{SAFE_FEED_MM_MIN:.0f}"


class FluidNC:
    """Minimal telnet client. Connects per command rather than holding a socket open:
    the gantry moves a few hundred times a day and a dropped WiFi link that reconnects
    silently is worth more than saving a TCP handshake."""

    def __init__(self, host: str, port: int = 23, timeout: float = 10.0):
        self.host, self.port, self.timeout = host, port, timeout

    def send(self, gcode: str) -> str:
        with socket.create_connection((self.host, self.port), timeout=self.timeout) as s:
            s.sendall((gcode.rstrip() + "\n").encode())
            s.settimeout(self.timeout)
            chunks = []
            try:
                while True:
                    b = s.recv(4096)
                    if not b:
                        break
                    chunks.append(b)
                    if b"ok" in b or b"error" in b:
                        break
            except socket.timeout:
                pass
            return b"".join(chunks).decode("ascii", "ignore")


class FakeGantry:
    """Records what would have been sent. The simulator and the tests run against this."""

    def __init__(self):
        self.sent: list[str] = []
        self.position: tuple[float, float] = (0.0, 0.0)

    def send(self, gcode: str) -> str:
        self.sent.append(gcode)
        for line in gcode.splitlines():
            if line.startswith(("G0", "G1")):
                for tok in line.split():
                    if tok.startswith("X"):
                        self.position = (float(tok[1:]), self.position[1])
                    elif tok.startswith("Y"):
                        self.position = (self.position[0], float(tok[1:]))
        return "ok"
