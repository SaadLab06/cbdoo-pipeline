"""The camera reads the doypack QRs: every code in one frame, then what they say about an order.

A doypack QR is "<order>-<bag>/<bags in the order>" (zpl.CHAMPS, e.g. "453640-2/3"), so a frame
alone tells whether an order's bags are all there. The laptop page sends raw grey pixels (one
byte each, row by row) instead of a JPEG: no encode in the browser, no decode here, and zxing-cpp
reads a buffer directly.
"""
from __future__ import annotations

import re
import time

CODE = re.compile(r"^([A-Z0-9]+)-(\d+)/(\d+)$")


def lire(gris: bytes, largeur: int, hauteur: int) -> dict:
    """{ms, codes: [{texte, coins: [[x, y] x4]}]} for every QR in the frame."""
    import zxingcpp   # ponytail: imported here so the rest of the station starts without it
    if largeur <= 0 or hauteur <= 0 or len(gris) != largeur * hauteur:
        raise ValueError(f"{len(gris)} octets pour une image {largeur} x {hauteur}")
    t = time.perf_counter()
    lus = zxingcpp.read_barcodes(memoryview(gris).cast("B", (hauteur, largeur)),
                                 formats=zxingcpp.BarcodeFormat.QRCode)
    coins = lambda p: [[c.x, c.y] for c in (p.top_left, p.top_right, p.bottom_right, p.bottom_left)]  # noqa: E731
    return {"ms": round((time.perf_counter() - t) * 1000),
            "codes": [{"texte": b.text, "coins": coins(b.position)} for b in lus]}


def bilan(textes: list[str]) -> dict:
    """What the codes in a frame say, per order: {commandes: {order: {n, vus, manque, complet}},
    etrangers: codes that are not doypack QRs}. The same bag seen twice counts once."""
    commandes, etrangers = {}, []
    for t in textes:
        m = CODE.match(t.strip().upper())
        if not m or not 1 <= int(m[2]) <= int(m[3]):
            etrangers.append(t)
            continue
        c = commandes.setdefault(m[1], {"n": int(m[3]), "vus": set()})
        c["n"] = max(c["n"], int(m[3]))   # two labels disagreeing on the total: the bigger wins
        c["vus"].add(int(m[2]))
    for c in commandes.values():
        c["manque"] = [k for k in range(1, c["n"] + 1) if k not in c["vus"]]
        c["complet"] = not c["manque"]
        c["vus"] = sorted(c["vus"])
    return {"commandes": commandes, "etrangers": etrangers}

