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
PRET_S = 3.0       # a port is said read (port_lu, the device journal) once a byte came or it stayed open this long

_fil: threading.Thread | None = None
# What /version says (Lukas 2026-10-14: "if the app is not on main screen, the scanner does not work"):
# the port read, or why none, so COM mode vs keyboard mode is read in one look, never guessed
etat = "arrêtée (config.json ou exécution hors station)"
# The port being read right now, None when none is (guards, Saad 2026-11-16): the bench's status bar shows
# « Douchette COM4 » or amber « mode clavier » from it, and each change is one line of the device journal
port_lu: str | None = None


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


def lire(ser, scan: Callable[[str], object], arret: threading.Event, pret: Callable[[], object] = lambda: None) -> None:
    """Every code read from an open port goes to `scan`, until the port fails or `arret` is set.
    `ser` needs read(n) returning b"" after its timeout, and in_waiting. `pret` is called once, when the port has
    proved itself: a first byte read, or PRET_S open with no error (review M7, 2026-11-16). A port that opens and
    fails at once (a USB-serial adapter in a bad state) is never said found, so it never fills the device journal
    with a found/lost pair every ATTENTE_S. Called before that first byte's code is scanned: the scan sees port_lu."""
    tampon, t0, prouve = b"", time.monotonic(), False
    while not arret.is_set():
        bloc = ser.read(ser.in_waiting or 1)
        if not prouve and (bloc or time.monotonic() - t0 >= PRET_S):
            prouve = True
            pret()
        if not bloc and tampon:   # quiet with a code pending: a scanner set with no suffix
            bloc, tampon = tampon + b"\r", b""
        codes, tampon = couper(tampon + bloc)
        for code in codes:
            try:
                scan(code)
            except Exception as err:   # noqa: BLE001  a refused scan must not stop the reader
                print(f"[cbdoo] douchette : {code!r} refusé ({type(err).__name__}: {err})")


def _dire(dire, texte: str) -> None:
    """A change of port_lu told to the station (api._douchette_dit: the device journal and both screens).
    Never raises: the reader goes on whatever the journal does."""
    try:
        dire(texte)
    except Exception:   # noqa: BLE001
        pass


def _boucle(reglage, scan, exclus, arret, dire=lambda texte: None) -> None:
    global etat, port_lu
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

                    def trouve(port=port):
                        # said once per change (guards, 2026-11-16): found once the port proved itself (lire),
                        # lost in the finally below, so « l'appli a planté » can be read against when the scanner
                        # really went away
                        global port_lu
                        port_lu = port
                        _dire(dire, f"douchette lue sur {port} (mode USB COM)")
                    lire(ser, scan, arret, trouve)
            except Exception as err:   # noqa: BLE001  unplugged, busy, gone: look again soon
                etat = f"{port} indisponible ({type(err).__name__})" + CLAVIER
                if dit != port:
                    print(f"[cbdoo] douchette : {port} indisponible ({type(err).__name__}: {err})")
                    dit = port
            finally:
                if port_lu is not None:
                    port_lu = None
                    _dire(dire, f"douchette {port} perdue : mode clavier, le poste ne lit les codes que si sa"
                                " fenêtre est devant")
        elif dit != etat:   # said once in station.log, not every 5 s
            print(f"[cbdoo] douchette : {etat}")
            dit = etat
        arret.wait(ATTENTE_S)


def demarrer(reglage, scan: Callable[[str], object], exclus: set[str] = frozenset(),
             dire: Callable[[str], object] = lambda texte: None) -> threading.Thread | None:
    """Once per process (both servers run the start-up): the reader thread, or None when off or
    when pyserial is missing (the keyboard path still works). `dire`: each change of port_lu, in words."""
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
    _fil = threading.Thread(target=_boucle, args=(reglage, scan, set(exclus), threading.Event(), dire),
                            name="cbdoo-douchette", daemon=True)
    _fil.start()
    return _fil
