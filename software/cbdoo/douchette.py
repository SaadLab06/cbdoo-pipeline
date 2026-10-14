"""The expedition scanner in USB COM mode (Lukas, 2026-10-08).

As a keyboard, the scanner types into whatever window is in front: with WordPress in front, a bin
code landed beside an order number in WordPress and the bench saw nothing. Switched to its USB COM
(virtual serial) mode by one setup barcode from its manual, it is a serial port instead, and the
station reads it itself, whichever window is in front. The keyboard path in poste.html stays: a
scanner still in keyboard mode, or a code typed by hand, works as before.

config.json "douchette_port": "COM5" names the port; missing or "auto" = the PC's only USB serial
port, looked for again every few seconds (a scanner plugged in or switched later is found without a
restart); "" or false = off.
"""

from __future__ import annotations

import re
import threading
import time
from typing import Callable

ATTENTE_S = 5.0    # between two looks for the port, and after the port went away
SILENCE_S = 0.2    # a code with no Enter/CR suffix ends when the scanner goes quiet this long

_fil: threading.Thread | None = None
# What /version says (Lukas 2026-10-14: "if the app is not on main screen, the scanner does not work"):
# the port read, or why none, so COM mode vs keyboard mode is read in one look, never guessed
etat = "arrêtée (config.json ou exécution hors station)"


def couper(tampon: bytes) -> tuple[list[str], bytes]:
    """(the complete codes, what is left): a code ends at CR or LF, whichever suffix the scanner
    sends (CR, LF or CRLF), and an empty piece between CR and LF is no code."""
    *morceaux, reste = re.split(rb"[\r\n]", tampon)
    codes = [m.decode("ascii", "ignore").strip() for m in morceaux]
    return [c for c in codes if c], reste


CLAVIER = " : mode clavier, le poste ne lit les codes que si sa fenêtre est devant"


def port_auto(exclus: set[str] = frozenset()) -> str | None:
    """The one USB serial port of this PC, when there is exactly one: the scanner's. A Bluetooth
    serial port has no USB vendor id; a scale's port (CBDOO_SCALES) is left to the scale. None
    sets `etat` to why: no scanner in COM mode, or several ports to choose from."""
    global etat
    from serial.tools import list_ports
    usb = [p.device for p in list_ports.comports() if p.vid is not None and p.device not in exclus]
    if len(usb) != 1:
        etat = ((f"plusieurs ports USB série ({', '.join(usb)}), réglez \"douchette_port\" dans config.json"
                 if usb else "aucune douchette en mode USB COM") + CLAVIER)
    return usb[0] if len(usb) == 1 else None


def lire(ser, scan: Callable[[str], object], arret: threading.Event) -> None:
    """Every code read from an open port goes to `scan`, until the port fails or `arret` is set.
    `ser` needs read(n) returning b"" after its timeout, and in_waiting."""
    tampon = b""
    while not arret.is_set():
        bloc = ser.read(ser.in_waiting or 1)
        if not bloc and tampon:   # quiet with a code pending: a scanner set with no suffix
            bloc, tampon = tampon + b"\r", b""
        codes, tampon = couper(tampon + bloc)
        for code in codes:
            try:
                scan(code)
            except Exception as err:   # noqa: BLE001  a refused scan must not stop the reader
                print(f"[cbdoo] douchette : {code!r} refusé ({type(err).__name__}: {err})")


def _boucle(reglage, scan, exclus, arret) -> None:
    global etat
    import serial
    dit = None
    while not arret.is_set():
        port = reglage if reglage not in (None, "auto") else port_auto(exclus)
        if port:
            try:
                with serial.Serial(port, 9600, timeout=SILENCE_S) as ser:
                    print(f"[cbdoo] douchette lue sur {port} (mode COM)")
                    etat = f"lue sur {port} (mode USB COM) : marche même fenêtre du poste derrière"
                    dit = None
                    lire(ser, scan, arret)
            except Exception as err:   # noqa: BLE001  unplugged, busy, gone: look again soon
                etat = f"{port} indisponible ({type(err).__name__})" + CLAVIER
                if dit != port:
                    print(f"[cbdoo] douchette : {port} indisponible ({type(err).__name__}: {err})")
                    dit = port
        elif dit != etat:   # said once in station.log, not every 5 s
            print(f"[cbdoo] douchette : {etat}")
            dit = etat
        arret.wait(ATTENTE_S)


def demarrer(reglage, scan: Callable[[str], object], exclus: set[str] = frozenset()) -> threading.Thread | None:
    """Once per process (both servers run the start-up): the reader thread, or None when off or
    when pyserial is missing (the keyboard path still works)."""
    global _fil
    if _fil is not None:
        return _fil
    if reglage in ("", False):   # switched off in config.json
        return None
    try:
        import serial  # noqa: F401
    except ImportError:
        print("[cbdoo] douchette : pyserial absent, seul le mode clavier marche")
        return None
    _fil = threading.Thread(target=_boucle, args=(reglage, scan, set(exclus), threading.Event()),
                            name="cbdoo-douchette", daemon=True)
    _fil.start()
    return _fil
