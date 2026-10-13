"""The pedal, whichever window is in front (Lukas, 2026-10-13: « so I can work on the computer, and
we are not stuck when someone is taking pictures »).

The PCsensor pedal is a keyboard that types F13. As a key it only reached the bench window while that
window was in front, so nobody could use the laptop during packing. Registered here as a Windows hot
key, F13 comes to the station from any window (and never reaches the window in front: no program uses
F13); the station tells the bench window over its WebSocket, which takes the photo as if the key had
reached it. F13 already taken by another program: said in the log, and the key path in poste.html
works as before (bench window in front).

config.json "pedale_globale": false turns it off; on by default in the station exe only (a test or a
run from source must not take F13 from the developer's PC).
"""

from __future__ import annotations

import contextlib
import sys
import threading
import time
from typing import Callable

VK_F13 = 0x7C
MOD_NOREPEAT = 0x4000   # a held pedal is one press, never a burst
# a hot key matches its modifiers exactly: someone typing on the laptop with Shift, Ctrl or Alt down
# at the press would send Shift+F13 to the window in front. Those count as the pedal too
AUSSI = (0x0004, 0x0002, 0x0001, 0x0006, 0x0005, 0x0003, 0x0007)   # Shift, Ctrl, Alt and their mixes
WM_HOTKEY = 0x0312
ATTENTE_S = 5.0         # F13 held by another program, or by the station being replaced: asked again

_fil: threading.Thread | None = None


def ecouter(appui: Callable[[], object], user32=None, attente: float | None = ATTENTE_S) -> bool:
    """Registers F13 for this thread and calls `appui` at each press, until the thread's queue
    ends. F13 taken: asked again every `attente` s (the station restarted while the old process still
    held it), or False at once with attente=None. `user32` is injectable for the test."""
    import ctypes
    from ctypes import wintypes
    if user32 is None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
    # hWnd NULL: WM_HOTKEY goes to this thread's own queue, read below
    dit = False
    while not user32.RegisterHotKey(None, 1, MOD_NOREPEAT, VK_F13):
        if not dit:
            print(f"[cbdoo] pedale : F13 deja prise par un autre programme (erreur {ctypes.get_last_error()}), "
                  "la fenetre du poste doit etre devant en attendant", flush=True)
            dit = True
        if attente is None:
            return False
        time.sleep(attente)
    for i, mods in enumerate(AUSSI, 2):   # best effort: plain F13 is the pedal
        user32.RegisterHotKey(None, i, MOD_NOREPEAT | mods, VK_F13)
    print("[cbdoo] pedale lue par le poste (F13), quelle que soit la fenetre devant", flush=True)
    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == WM_HOTKEY:
            try:
                appui()
            except Exception as err:   # noqa: BLE001  one failed press must not stop the pedal
                with contextlib.suppress(Exception):   # nor a log that cannot be written
                    print(f"[cbdoo] pedale : appui perdu ({type(err).__name__}: {err})", flush=True)
    return True


def demarrer(actif, appui: Callable[[], object]) -> threading.Thread | None:
    """Once per process: the hot key thread, or None when off or not on Windows."""
    global _fil
    if _fil is not None or not actif or sys.platform != "win32":
        return _fil
    _fil = threading.Thread(target=ecouter, args=(appui,), name="cbdoo-pedale", daemon=True)
    _fil.start()
    return _fil


if __name__ == "__main__":   # the one check: a fake user32 hands two hot keys and a stray message
    class Faux:
        def __init__(self):
            self.file = [WM_HOTKEY, 0x0012 + 1, WM_HOTKEY]   # two presses around another message

        def RegisterHotKey(self, hwnd, ident, mods, vk):
            assert (hwnd, vk) == (None, VK_F13) and mods & MOD_NOREPEAT and mods & ~MOD_NOREPEAT in (0, *AUSSI)
            return 1

        def GetMessageW(self, ref, *_):
            if not self.file:
                return 0
            ref._obj.message = self.file.pop(0)   # byref()'s MSG
            return 1

    appuis = []
    assert ecouter(lambda: appuis.append(1), Faux()) is True
    assert appuis == [1, 1], appuis

    class Prise(Faux):
        def RegisterHotKey(self, *_):
            return 0

    assert ecouter(lambda: appuis.append(1), Prise(), attente=None) is False and appuis == [1, 1]

    class Liberee(Faux):   # taken twice, then free: the station got it back
        refus = 2

        def RegisterHotKey(self, *_):
            self.refus -= 1
            return self.refus < 0

    assert ecouter(lambda: appuis.append(1), Liberee(), attente=0) is True and appuis == [1, 1, 1, 1]
    print("pedale_globale OK")
