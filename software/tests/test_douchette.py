"""The scanner in USB COM mode (2026-10-08): codes read from the serial port reach the bench's scan,
whatever suffix the scanner sends, and one refused scan never stops the reader."""

import threading
import time

import pytest

from cbdoo import douchette

serial = pytest.importorskip("serial")


def test_codes_end_at_cr_lf_or_crlf():
    assert douchette.couper(b"A03\rB12\r\nC07\nD0") == (["A03", "B12", "C07"], b"D0")
    assert douchette.couper(b"\r\n\r\n") == ([], b"")


def test_a_real_port_feeds_the_scan_and_survives_a_refusal():
    ser = serial.serial_for_url("loop://", timeout=douchette.SILENCE_S)
    lus, arret = [], threading.Event()

    def scan(code):
        lus.append(code)
        if code == "ZZZ":
            raise RuntimeError("refusé")

    fil = threading.Thread(target=douchette.lire, args=(ser, scan, arret), daemon=True)
    fil.start()
    for octets in (b"A03\r", b"ZZZ\r\n", b"B1", b"2\n", b"C07"):   # C07: a scanner set with no suffix
        ser.write(octets)
        time.sleep(0.05)
    fin = time.time() + 3
    while len(lus) < 4 and time.time() < fin:
        time.sleep(0.05)
    arret.set()
    fil.join(2)
    assert lus == ["A03", "ZZZ", "B12", "C07"]


def test_switched_off_starts_nothing(monkeypatch):
    monkeypatch.setattr(douchette, "_fil", None)
    assert douchette.demarrer("", lambda c: None) is None
    assert douchette.demarrer(False, lambda c: None) is None
