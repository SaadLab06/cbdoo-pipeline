"""The doypack QR: what it says, and the camera reading every code in one frame.

A doypack QR is "C<order>X<bag>X<bags in the order><product>", e.g. "C453640X2X3K7Q". Every digit
touches a letter, so a phone's camera shows plain text and never offers to call "453640-2/3" (Lukas,
2026-11-14); same length as the old "453640-2/3-K7Q", which the bench still reads. The product is
three characters standing for the name AND the weight, because the whole code has to stay a version
1 QR (21 x 21) for its 10 mm on the pre-printed stock to stay readable from the bench camera. The
bench reads it against the order's own lines, which name the product in full. The laptop page sends
raw grey pixels (one byte each, row by row) instead of a JPEG: no encode in the browser, no decode
here, and zxing-cpp reads a buffer directly.
"""
from __future__ import annotations

import base64
import hashlib
import html
import re
import time
import unicodedata
from collections import Counter

CODE = re.compile(r"^C([A-Z]*\d+)X(\d+)X(\d+)([A-Z2-7]{3})$")   # the product is always the last three
ANCIEN = re.compile(r"^([A-Z0-9]+)-(\d+)/(\d+)-([A-Z2-7]{3})$")   # stickers printed before 2026-11-14
POIDS = re.compile(r"(\d+(?:[.,]\d+)?)(?:\s*G)?", re.IGNORECASE)


def code_produit(nom, poids) -> str | None:
    """Three characters for a product at a weight, the same from a label ("WeNeed | TARMAC", 10.0) and
    from a bench line ("WENEED - TARMAC", "10 g"). None without a name or a weight: not a doypack (a
    grinder, a box's own label), so no QR and nothing for the camera to look for.
    ponytail: 1 chance in 32768 that two products share a code; it only matters inside one order."""
    m = POIDS.fullmatch(str(poids if poids is not None else "").strip())
    cle = re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFKD", html.unescape(str(nom or ""))).upper())
    if not m or not cle:
        return None
    g = f"{float(m[1].replace(',', '.')):g}"
    return base64.b32encode(hashlib.sha1(f"{cle}|{g}".encode()).digest())[:3].decode()


def _titres_de_box(etiquettes: list[dict]) -> set[int]:
    """The places of the boxes' own labels: the "A13.BSD" labels with no batch (a box has none by design,
    its bags do, and the file sorts them anywhere). A box the catalogue gives no bags has only that
    label, and it stays a line of the order like any other, so it is no heading."""
    blocs: dict[str, list[int]] = {}
    for i, e in enumerate(etiquettes):
        bac, _, suffixe = str(e.get("bac") or "").partition(".")
        if suffixe and suffixe.lower() not in ("nt", "rv"):   # a note's bag, a renvoi's: no box
            blocs.setdefault(f"{bac}.{suffixe}", []).append(i)
    titres: set[int] = set()
    for places in blocs.values():
        sans = [i for i in places if not str(etiquettes[i].get("batch") or "").strip()]
        if len(sans) < len(places):
            titres.update(sans)
    return titres


def poser_qr(etiquettes: list[dict], commande_de) -> list[dict]:
    """Each doypack label of a file with its QR; `commande_de(bin)` is its order, or None (no QR: the
    packer ticks that bag by hand, as before). Numbered over the WHOLE file, in file order, so a label
    printed again alone carries the same code as the first time. A box's own label gets none: only the
    bags inside are doypacks, and the bench lists it as their heading."""
    titres = _titres_de_box(etiquettes)
    codes = [(None if i in titres else commande_de(e.get("bac")), code_produit(e.get("nom"), e.get("poids")))
             for i, e in enumerate(etiquettes)]
    totaux, rang, sortie = Counter(o for o, c in codes if o and c), Counter(), []
    for e, (o, c) in zip(etiquettes, codes):
        if o and c:
            rang[o] += 1
            e = {**e, "qr": f"C{o}X{rang[o]}X{totaux[o]}{c}"}
        sortie.append(e)
    return sortie


def lire(gris: bytes, largeur: int, hauteur: int) -> dict:
    """{ms, codes: [{texte, coins: [[x, y] x4]}]} for every code in the frame: the Micro QR or the rectangular
    rMQR the stickers print since 2026-11-17 (zpl.QR_FORMES, a switch) and the plain QR of the stickers printed
    before, all still in the bags."""
    import zxingcpp   # ponytail: imported here so the rest of the station starts without it
    if largeur <= 0 or hauteur <= 0 or len(gris) != largeur * hauteur:
        raise ValueError(f"{len(gris)} octets pour une image {largeur} x {hauteur}")
    t = time.perf_counter()
    lus = zxingcpp.read_barcodes(memoryview(gris).cast("B", (hauteur, largeur)),
                                 formats=(zxingcpp.BarcodeFormat.QRCode, zxingcpp.BarcodeFormat.MicroQRCode,
                                          zxingcpp.BarcodeFormat.RMQRCode))
    coins = lambda p: [[c.x, c.y] for c in (p.top_left, p.top_right, p.bottom_right, p.bottom_left)]  # noqa: E731
    return {"ms": round((time.perf_counter() - t) * 1000),
            "codes": [{"texte": b.text, "coins": coins(b.position)} for b in lus]}


def bilan(textes: list[str]) -> dict:
    """What the codes in a frame say, per order: {commandes: {order: {n, codes: {bag: product}, doublons,
    vus, manque, complet}}, etrangers: codes that are not doypack QRs}. The same bag read twice in one
    frame counts once and is a doublon: two stickers with one code, a label printed again (458757)."""
    commandes, etrangers = {}, []
    for t in textes:
        m = CODE.match(t.strip().upper()) or ANCIEN.match(t.strip().upper())
        if not m or not 1 <= int(m[2]) <= int(m[3]):
            etrangers.append(t)
            continue
        c = commandes.setdefault(m[1], {"n": int(m[3]), "codes": {}, "doublons": []})
        c["n"] = max(c["n"], int(m[3]))   # two labels disagreeing on the total: the bigger wins
        if int(m[2]) in c["codes"] and int(m[2]) not in c["doublons"]:
            c["doublons"].append(int(m[2]))
        c["codes"][int(m[2])] = m[4]
    for c in commandes.values():
        c["vus"] = sorted(c["codes"])
        c["manque"] = [k for k in range(1, c["n"] + 1) if k not in c["codes"]]
        c["complet"] = not c["manque"]
    return {"commandes": commandes, "etrangers": etrangers}
