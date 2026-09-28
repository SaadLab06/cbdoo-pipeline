"""The camera's QR reading: what a frame says about an order, and a real decode of real codes."""

import segno

from cbdoo import qrcam


def test_a_frame_says_which_bags_of_which_order_are_there():
    b = qrcam.bilan(["T00001-1/2", "t00001-2/2", "T00001-2/2", "T00002-1/3", "A11", "X-3/2"])
    assert b["commandes"]["T00001"] == {"n": 2, "vus": [1, 2], "manque": [], "complet": True}
    assert b["commandes"]["T00002"] == {"n": 3, "vus": [1], "manque": [2, 3], "complet": False}
    assert b["etrangers"] == ["A11", "X-3/2"]          # a bin label, a bag number over the total


def _gris(textes, module=4, marge=16):
    """The codes side by side as raw grey pixels, the way the laptop page sends a frame."""
    mats = [[list(r) for r in segno.make(t, error="q", micro=False).matrix_iter(border=4)] for t in textes]
    cote = len(mats[0]) * module
    w, h = len(mats) * (cote + marge), cote
    px = bytearray([255]) * (w * h)
    for i, m in enumerate(mats):
        for r, rang in enumerate(m):
            for c, v in enumerate(rang):
                if v:
                    for dy in range(module):
                        a = (r * module + dy) * w + i * (cote + marge) + c * module
                        px[a:a + module] = bytes(module)
    return bytes(px), w, h


def test_every_code_in_one_frame_is_read():
    gris, w, h = _gris(["T00001-1/2", "T00001-2/2", "T00002-1/1"])
    lu = qrcam.lire(gris, w, h)
    assert sorted(c["texte"] for c in lu["codes"]) == ["T00001-1/2", "T00001-2/2", "T00002-1/1"]
    assert all(len(c["coins"]) == 4 for c in lu["codes"])
