"""Label generation (raw ZPL) and getting it to a printer.

Raw ZPL rather than a driver, whichever way the bytes travel: the printer is handed the
label as written, with no spooler dialog and nothing to break on a machine nobody is
logged into. A network printer takes a socket on port 9100; a USB one is a Windows queue
written in RAW mode, which bypasses the driver for the same reason. `send_to()` at the
bottom of this file picks between them from one config string.

Preview any label produced here for free at http://labelary.com/viewer.html by pasting
the string, or run `python -m cbdoo.zpl preview`.

>>> WHAT IS NOT FINAL <<<
The layout below is a working placeholder. Final coordinates need three things that do
not exist yet: the exact label stock dimensions, Karol's front-label design, and the CBD
legal text block. Everything is expressed in dots at `DPI` so re-laying it out is
arithmetic, not a rewrite.
"""

from __future__ import annotations

import socket
import sys
from dataclasses import dataclass

from . import qrcam

DPI = 300                     # ZD421t 300 dpi: required if fine legal text goes on the front
MM = DPI / 25.4               # dots per mm


def mm(v: float) -> int:
    return round(v * MM)


@dataclass(frozen=True)
class LabelStock:
    """Physical label geometry. PLACEHOLDER: measure the real roll before production."""

    width_mm: float = 100.0
    height_mm: float = 60.0
    darkness: int = 20        # ^MD, 0-30; thermal transfer on glossy film usually wants more
    speed_ips: int = 4        # ^PR; slower = crisper QR edges, and we are nowhere near
                              # throughput-limited (1300 labels/h vs ~300 pouches/day)


DEFAULT_STOCK = LabelStock()

#: QR error-correction level. Q (25%) rather than the usual M (15%): the documented risk
#: on this line is glare on glossy pouch film, and ECC is the one defence that costs
#: nothing but a couple of millimetres of label.
QR_ECC = "Q"
QR_MAGNIFICATION = 8          # at 300 dpi -> 0.68 mm modules -> ~17 mm symbol for our payload


def build_label(
    qr: str,
    variety: str,
    format_g: int,
    order_no: str,
    location: str = "",
    stock: LabelStock = DEFAULT_STOCK,
) -> str:
    """Render one front label as a ZPL string.

    `location` is the warehouse pick location, printed large because it is what the
    operator's eye lands on. The QR is for machines, the big text is for people.
    """
    w, h = mm(stock.width_mm), mm(stock.height_mm)
    qr_x, qr_y = w - mm(22), mm(4)

    return "\n".join([
        "^XA",
        f"^PW{w}",
        f"^LL{h}",
        "^LH0,0",
        f"^MD{stock.darkness}",
        f"^PR{stock.speed_ips}",
        "^CI28",                                   # UTF-8, so accented variety names print
        # --- human-readable block -------------------------------------------------
        f"^FO{mm(4)},{mm(4)}^A0N,{mm(7)},{mm(7)}^FD{_esc(variety)}^FS",
        f"^FO{mm(4)},{mm(14)}^A0N,{mm(10)},{mm(10)}^FD{format_g} g^FS",
        f"^FO{mm(4)},{mm(28)}^A0N,{mm(5)},{mm(5)}^FD{_esc(location)}^FS",
        f"^FO{mm(4)},{mm(36)}^A0N,{mm(4)},{mm(4)}^FDCmd {_esc(order_no)}^FS",
        # --- machine-readable block -----------------------------------------------
        f"^FO{qr_x},{qr_y}^BQN,2,{QR_MAGNIFICATION}^FD{QR_ECC}A,{qr}^FS",
        f"^FO{qr_x},{qr_y + mm(20)}^A0N,{mm(3)},{mm(3)}^FD{qr}^FS",  # fallback for humans
        "^XZ",
    ])


def _esc(s: str) -> str:
    """ZPL control characters inside field data would end the field early."""
    return s.replace("^", " ").replace("~", " ").replace("\\", " ")


def build_batch(labels: list[str]) -> str:
    return "\n".join(labels)


#: Bin labels are their own stock: the white label already on the bins, measured by
#: CBDOO at 85 x 68 mm (2026-09-13), plus 1 mm on each side (asked 2026-09-15).
#: scripts/bin_labels_pdf.py prints the same size.
BIN_STOCK = LabelStock(width_mm=87.0, height_mm=70.0)

#: The roll on the expedition bench printer, i.e. the carrier label roll, measured by
#: CBDOO at 98 x 150 mm (2026-09-13). Narrower than the usual 100 x 150, and that
#: matters: anything laid out 100 mm wide loses an edge on this roll.
CARRIER_STOCK = LabelStock(width_mm=98.0, height_mm=150.0)


def build_bin_label(bin_id: str, stock: LabelStock = BIN_STOCK) -> str:
    """The permanent label for one bin: its own code, big, and the same code as a QR.

    Printed once per bin and never again, which is the entire point. A bin is a
    physical object that gets reused every day, so the order it holds cannot be
    printed on it. The QR therefore says only "I am A14", and which order is in A14
    today stays in the sheet, where it already lives.

    That is what makes the code trustworthy: a per-day sticker carrying an order
    number is applied by hand a few hundred times a morning and can be put on the
    wrong thing. A label glued to bin A14 saying A14 cannot become wrong.
    """
    w, h = mm(stock.width_mm), mm(stock.height_mm)
    code = _esc(bin_id)
    # QR on the right, human code filling the space left of it.
    qr_side = mm(20)
    qr_x = w - qr_side - mm(2)

    return "\n".join([
        "^XA", f"^PW{w}", f"^LL{h}", "^LH0,0",
        f"^MD{stock.darkness}", f"^PR{stock.speed_ips}", "^CI28",
        # Big enough to read from across the room while carrying a crate.
        f"^FO{mm(3)},{mm(6)}^A0N,{mm(16)},{mm(14)}^FD{code}^FS",
        f"^FO{qr_x},{mm(4)}^BQN,2,{QR_MAGNIFICATION - 2}^FD{QR_ECC}A,{code}^FS",
        "^XZ",
    ])


def build_carrier_placeholder(order_no: str, bin_id: str, carrier: str | None = None,
                              reason: str | None = None,
                              stock: LabelStock = CARRIER_STOCK) -> str:
    """A stand-in for the carrier label, so the bench can be rehearsed without an account.

    >>> THIS IS NOT A SHIPPING LABEL AND MUST NEVER BE TREATED AS ONE. <<<

    The real carrier label is not ours to design. Colissimo, Chronopost and GLS each
    return a finished label from their own API, as ZPL or PDF, carrying their branding,
    their barcode and a tracking number only they can issue. The line's job is to print
    whatever they send back, byte for byte. There is no layout here for us to invent,
    and inventing one would be worse than useless: a label that looks like a carrier's
    but carries a number no carrier issued is a parcel that does not move.

    What this does instead is let the physical cycle be practised today: the label
    prints on the bin scan, somebody peels it, sticks it, seals the parcel. Swap in the
    carrier's bytes when the account exists (`LineService.carrier_label_source`) and
    nothing else about the bench changes.

    It is deliberately ugly and says so in words, so nobody can mistake one for the
    real thing on a busy table.

    `reason` is printed on the paper when there IS a carrier account and the fetch
    still failed. That case is more dangerous than having no account at all: the
    operator is used to real labels coming out, so the one that is not real has to say
    why on the label itself, not only on a screen he is not looking at.
    """
    w, h = mm(stock.width_mm), mm(stock.height_mm)
    why = _esc(" ".join((reason or "Compte transporteur non configure.").split()))[:160]
    return "\n".join([
        "^XA", f"^PW{w}", f"^LL{h}", "^LH0,0",
        f"^MD{stock.darkness}", f"^PR{stock.speed_ips}", "^CI28",
        # A border, so it is obviously a placeholder at arm's length.
        f"^FO{mm(2)},{mm(2)}^GB{w - mm(4)},{h - mm(4)},6^FS",
        f"^FO{mm(6)},{mm(6)}^A0N,{mm(7)},{mm(7)}^FDPAS D'ETIQUETTE^FS",
        f"^FO{mm(6)},{mm(15)}^A0N,{mm(7)},{mm(7)}^FDTRANSPORTEUR^FS",
        f"^FO{mm(6)},{mm(24)}^A0N,{mm(4)},{mm(4)}"
        f"^FB{w - mm(12)},3,0,L,0^FD{why} "
        f"Ce papier ne vaut pas envoi.^FS",
        f"^FO{mm(6)},{mm(40)}^A0N,{mm(6)},{mm(6)}^FDCmd {_esc(order_no)}^FS",
        f"^FO{mm(6)},{mm(49)}^A0N,{mm(5)},{mm(5)}"
        f"^FDBac {_esc(bin_id)}   {_esc(carrier or 'transporteur ?')}^FS",
        "^XZ",
    ])


def build_doypack_label(order_no: str, product: str, grams: int | None,
                        location: str, batch: str = "", ddm: str = "",
                        stock: LabelStock = DEFAULT_STOCK) -> str:
    """The sticker CBDOO prints today, plus a QR.

    This is not the automated line's label. It matches the existing manual process in
    `PROCESS CBDOO.docx`: an order export feeds a Google Sheet, the sheet assigns each
    order a bin (A11, A12...), and one sticker is printed per doypack carrying the bin,
    the product, the weight and the batch.

    The QR added here is the ORDER NUMBER, and every doypack of one order carries the
    same one. That is deliberate and is the whole point: the sticker says which order
    this bag belongs to, so the expedition bench can scan any bag in a bin and pull up
    the parcel. Per-pouch identity only becomes useful with the top-room automation,
    which is not being built yet.
    """
    w, h = mm(stock.width_mm), mm(stock.height_mm)
    qr_x, qr_y = w - mm(22), mm(4)
    size = f"{grams} g" if grams else ""
    # Everything human stops here, so nothing can print over the QR.
    text_w = qr_x - mm(4) - mm(3)

    return "\n".join([
        "^XA", f"^PW{w}", f"^LL{h}", "^LH0,0",
        f"^MD{stock.darkness}", f"^PR{stock.speed_ips}", "^CI28",
        # Bin first and biggest: it is what the picker's eye lands on.
        f"^FO{mm(4)},{mm(4)}^A0N,{mm(11)},{mm(11)}^FD{_esc(location)}^FS",
        # ^FB lets the PRINTER wrap the name inside `text_w`, over at most two lines.
        # A character count cannot do this job: in this proportional font a "W" is more
        # than twice the width of an "I", so twenty wide letters overrun a limit that
        # thirty narrow ones respect. Wrapping is measured by the thing doing the
        # drawing, which is the only way it is actually guaranteed.
        f"^FO{mm(4)},{mm(19)}^A0N,{mm(6)},{mm(6)}"
        f"^FB{text_w},2,0,L,0^FD{_esc(product)}^FS",
        f"^FO{mm(4)},{mm(33)}^A0N,{mm(9)},{mm(9)}^FD{_esc(size)}^FS",
        f"^FO{mm(4)},{mm(44)}^A0N,{mm(4)},{mm(4)}"
        f"^FB{text_w},1,0,L,0^FDLot {_esc(batch)}  {_esc(ddm)}^FS",
        f"^FO{mm(4)},{mm(51)}^A0N,{mm(4)},{mm(4)}^FDCmd {_esc(order_no)}^FS",
        # Same order number as a QR, for the expedition bench.
        f"^FO{qr_x},{qr_y}^BQN,2,{QR_MAGNIFICATION}^FD{QR_ECC}A,{_esc(order_no)}^FS",
        "^XZ",
    ])


def send(zpl: str, host: str, port: int = 9100, timeout: float = 5.0) -> None:
    """Push ZPL straight at the printer.

    Deliberately fire-and-forget: the printer does not acknowledge a successful print,
    so the real confirmation is the print-verification scan at Block 2 (call log §5).
    Trusting a TCP write to mean "a label exists on a pouch" would be a lie.
    """
    with socket.create_connection((host, port), timeout=timeout) as s:
        s.sendall(zpl.encode("utf-8"))


def preview_url(zpl: str, stock: LabelStock = DEFAULT_STOCK) -> str:
    """Labelary render URL. POST the ZPL here to see the label without a printer."""
    return (f"http://api.labelary.com/v1/printers/{DPI // 25}dpmm/labels/"
            f"{stock.width_mm / 25.4:.2f}x{stock.height_mm / 25.4:.2f}/0/")


# --------------------------------------------------------------------------------------
# Where the bytes go
# --------------------------------------------------------------------------------------
#
# One config string names the printer, because the answer is not the same on every
# machine and we do not get to pick. A network Zebra takes TCP 9100; a USB printer only
# exists as a Windows queue. Guessing wrong is a station that silently prints nothing.
#
#   tcp://192.168.1.50:9100     network printer, port optional (defaults to 9100)
#   windows:ZDesigner ZD421     any printer installed on this PC, USB included
#   file:labels.zpl             append to a file: bring-up, and paste into Labelary
#
# `windows:` sends RAW, which means the driver is bypassed entirely and the printer is
# handed the ZPL as written. That is the point: a Windows label driver will happily
# rasterise your ZPL into a picture of the text "^XA^FO50,50...".


def send_to(target: str, zpl: str, timeout: float = 5.0) -> None:
    """Push ZPL at whatever `target` names."""
    scheme, _, rest = target.partition(":")
    if scheme == "tcp":
        host, _, port = rest.lstrip("/").partition(":")
        return send(zpl, host, int(port) if port else 9100, timeout)
    if scheme == "windows":
        return _send_windows(rest, zpl)
    if scheme == "file":
        with open(rest, "a", encoding="utf-8") as fh:
            fh.write(zpl + "\n")
        return None
    raise ValueError(
        f"Unknown printer target {target!r}. "
        "Use tcp://host[:port], windows:<printer name>, or file:<path>.")


def _send_windows(printer_name: str, zpl: str) -> None:
    try:
        import win32print                                   # from pywin32
    except ImportError as e:                                # pragma: no cover
        raise RuntimeError(
            "A windows: printer target needs pywin32 (pip install pywin32). "
            "If the printer is on the network, use tcp://<ip>:9100 instead and "
            "no extra package is required.") from e
    h = win32print.OpenPrinter(printer_name)
    try:
        # ("job name", output file = spool normally, "RAW" = do not let the driver
        # touch these bytes)
        win32print.StartDocPrinter(h, 1, ("CBDOO label", None, "RAW"))
        try:
            win32print.StartPagePrinter(h)
            win32print.WritePrinter(h, zpl.encode("utf-8"))
            win32print.EndPagePrinter(h)
        finally:
            win32print.EndDocPrinter(h)
    finally:
        win32print.ClosePrinter(h)


def windows_printers() -> list[str]:
    """Every printer queue on this PC. Printed by the CLI so nobody has to guess at
    the exact spelling of a driver name."""
    try:
        import win32print
    except ImportError:                                     # pragma: no cover
        return []
    return [p[2] for p in win32print.EnumPrinters(
        win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)]


# --------------------------------------------------------------------------------------
# The team's doypack label, printed from "Étiquettes du jour" (Saad, 2026-09-26)
# --------------------------------------------------------------------------------------
#
# Replaces the ZDesigner step. The layout is the team's own file, EXPORT ETIQUETTE AUTOMATIQUE,
# read field by field in ZebraDesigner's properties on the production laptop (2026-09-28): a
# 74 x 58 mm label, one per sticker, no margins. The Zebra overprints the PRE-PRINTED doypack
# (CBDOO logo, "THC < 0,2%", a BATCH box and a "g" box), so only these fields are printed.
# ZebraDesigner draws Windows fonts (MV Boli, Arial, Bahnschrift) as a picture; so does this:
# the label is drawn with the same font files and sent as one ^GF graphic.

EQUIPE_IMPRIMANTE = ("etiquette", "cbdoo")   # "ZDesigner ETIQUETTE CBDOO", with or without É/s
DOYPACK = (74.0, 58.0)                       # ZebraDesigner > Propriétés de l'étiquette
# (right, down) mm: the bench Zebra printed everything ~3 mm left of the pre-printed design, name
# and "Hydroponique" left of the stock's centred "THC < 0,2%", the batch over the H of "BATCH"
# (Saad's photo, 2026-10-04). The étiquettes page can change it (/etiquettes/reglages).
DECALAGE_SACHETS_MM = (3.0, 0.0)
EQUIPE_DPI = 203
# Each field as ZebraDesigner has it: font file (C:\Windows\Fonts), variation, size in pt,
# "Gras", "Adaptation de la police" (width), anchor point, X and Y in mm of that anchor.
# MV Boli has no bold face: Windows thickens it, drawn here as a 1-dot outline.
# batch and poids are moved from ZebraDesigner's 16.55 / 62.63, 47.80 so the digits sit centred
# in the pre-printed boxes, same gap above and below (Lukas, 2026-09-28). Y is the middle of two
# print tests: batch too high at 47.20, on the bottom line at 48.18; grams high at 47.80, a hair
# low at 48.08 (flat photo, box edges vs digit ink). The boxes leave ~0.5 mm each side.
CHAMPS = {
    "bac":       dict(police="bahnschrift.ttf", variation="Bold SemiCondensed", pt=10,
                      largeur=1.38, ancre="droite", x=69.62, y=5.01),
    # ZebraDesigner says 18 pt at 74 %, but its box for "DRY SIFT" (24.90 x 8.51 mm) is plain
    # MV Boli shrunk evenly to 0.83 in width AND height: 14.8 pt matches both (25.02 x 8.51).
    "nom":       dict(police="mvboli.ttf", pt=14.8, gras=True, largeur=1.0, ancre="centre",
                      x=36.01, y=25.93),
    "categorie": dict(police="arial.ttf", pt=10, largeur=1.0, ancre="centre", x=36.06, y=32.18),
    # Regular Arial, not ZebraDesigner's bold: the batch read too heavy on the doypack (2026-09-29).
    # x 16.0: at 15.35 the "4" sat on the colon of "BATCH:" (Saad's photo, 2026-09-29).
    "batch":     dict(police="arial.ttf", pt=12.7, largeur=1.0, ancre="centre", x=16.0, y=47.45),
    "poids":     dict(police="arialbd.ttf", pt=12.7, largeur=1.0, ancre="centre", x=61.53, y=47.95),
    "ddm":       dict(police="arial.ttf", pt=10, largeur=1.0, ancre="centre", x=36.73, y=55.99),
    # the order on a sticker printed again or on demand (Lukas, 2026-10-08: "it should show which
    # order it is, not me to write it"): the DDM's line, which no label fills today
    "commande":  dict(police="arial.ttf", pt=10, largeur=1.0, ancre="centre", x=36.73, y=55.99),
}
# QR payload (cbdoo/qrcam.py): "C<order>X<bag>X<bags in the order><product>", "C453640X2X3K7Q".
# Uppercase and digits are all QR alphanumerics, so up to 16 characters stay a version 1
# code (21 x 21) at error level Q; an order of 100 bags and more takes a version 2 (29 characters),
# and a code longer than that prints no QR at all: the sticker matters more than the camera.
# CALIBRATE: it goes in the free middle between the BATCH and "g" boxes, not measured on the real
# stock yet. "etiquettes_qr_centre_mm": [x, y] in label_button\config.json moves it.
# 18 mm at the very bottom, not 10 mm mid-way (Saad, 2026-11-13): at 650 mm the bench's 4K camera read
# 4 of 7 real 10 mm codes on the foil. Bottom edge 1 mm above the sticker's (58 mm); the DDM line it
# covers is empty on the day's stickers, and a reprint's order line moves above it (COMMANDE_AU_DESSUS).
QR_MAX, QR_MAX_V2 = 16, 29
QR_MM = 16.0   # 2026-11-14 (Saad): 18 mm too big on the bag; 16 gives 6 dots a module, 15.75 mm at 203 dpi
# A Micro QR instead (Saad, 2026-11-17: "a bit smaller"): every code fits an M4 (17 x 17 modules, up to 18
# characters at level M) and keeps the plain QR's 6 dots a module, so 12.75 mm and the camera sees the same
# module size. It has one finder square instead of three: in a blurred, tilted frame it is lost a little
# sooner. "etiquettes_qr_micro": false in label_button\config.json goes back to the plain QR, no Setup.
QR_MICRO, QR_MICRO_MM = True, 12.75
# Or a rectangular rMQR (Saad, 2026-11-17: phones do not read it): R7 x 59 (R7 x 77 for a longer code), 7 modules
# high, so it fits the strip under the BATCH and "g" boxes. zxing-cpp finds it far less well when the bag lies
# tilted (simulation: 4 to 7 angles of 10, the Micro QR 8 to 10), hence a switch on « Vérifier les appareils »
# (api._options "qr_rmqr"), not a choice made here. Both keep the Micro QR's module (QR_MICRO_MM / 17 = 0.75 mm).
QR_FORMES = ("micro", "rmqr", "qr")
QR_FORME = "micro"
QR_CENTRE = (37.0, 58.0 - 1.0 - QR_MM / 2)   # the plain QR's
# where each code sits by default (x, y of its centre, mm): the rMQR in the strip under the boxes (they end about
# 49.7 mm), its quiet zone reaching the sticker's edge. The Micro QR at the very bottom (Saad and Lukas, 2026-11-17,
# "there is still space below it", the small one kept over the rMQR): the code itself ends on the format's 58 mm,
# its quiet zone below. The photos show about 2.5 mm more sticker under that line than the 74 x 58 drawing says;
# "etiquettes_qr_centre_mm" moves it if the real stock disagrees.
# x 35.25 (2026-11-17, "in the middle"): at the drawing's 37 the code sat right of the gap between the BATCH and g
# boxes (Saad's photo: 12 mm of gap on its left, 5 on its right), at 33.5 left of it (Lukas): halfway. The sticker
# prints shifted to meet the pre-printed stock; « QR » on step 3's settings moves the code alone (api._qr_droite)
QR_CENTRES = {"qr": QR_CENTRE, "micro": (35.25, DOYPACK[1] - QR_MICRO_MM / 2), "rmqr": (37.0, 53.8)}
COMMANDE_AU_DESSUS = 36.2   # y of the order line when a QR takes the bottom: under the category, over the code
# that line sat on the pre-printed « THC < 0,2% » (Saad's photo, 2026-11-17): with the smaller codes it goes
# between that text and the code
COMMANDE_Y = {"qr": COMMANDE_AU_DESSUS, "micro": 40.3, "rmqr": 40.3}


def _plat(s: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def imprimante_equipe(voulue: str = "") -> str | None:
    """The team's label printer as a send_to target: the config's, else the Windows queue whose
    name has both words, which is how the team named it on every PC so far."""
    if voulue:
        return voulue if ":" in voulue else f"windows:{voulue}"
    for n in windows_printers():
        if all(m in _plat(n) for m in EQUIPE_IMPRIMANTE):
            return f"windows:{n}"
    return None


def dpi_du_pilote(cible: str | None) -> int:
    """The printer's resolution from its Windows driver. Only that: the driver's paper size is
    not the label (it said 104 x 76.2 on the laptop, ZebraDesigner sets 74 x 58 itself)."""
    if cible and cible.startswith("windows:"):
        try:
            import win32print
            h = win32print.OpenPrinter(cible[8:])
            try:
                dm = win32print.GetPrinter(h, 2)["pDevMode"]
            finally:
                win32print.ClosePrinter(h)
            if dm and dm.YResolution in (152, 203, 300, 600):
                return dm.YResolution
        except Exception:  # noqa: BLE001  no pywin32, no queue, a driver without a resolution
            pass
    return EQUIPE_DPI


def _texte(s) -> str:
    """Printable text only: emoji and the like are dropped ("A13🎁" is "A13")."""
    return "".join(c for c in str(s if s is not None else "") if ord(c) < 0x2000).strip()


CADEAU = "🎁"   # the 🎁 the sheet puts on a gift bag's bin, "B11🎁"
NOTE = ".nt"    # the sheet's suffix on a bag the order's note added, "B12.nt"
RENVOI = ".rv"  # a renvoi's bag (renvois.preparer), "A01.rv": still bin A01 to every lookup


def _champ(nom: str, valeur) -> str:
    """A field's printed text. A gift bag's 🎁 was only a speck next to the bin (Saad's photo,
    2026-09-30: "CADEAU must be written somewhere"): it prints as the word, left of the bin,
    so the bin itself stays where the packer looks for it. A note's bag, "B12.nt", prints
    « NT B12 » the same way (Lukas, 2026-10-20: "It was always nt"). A renvoi's, "A01.rv",
    prints « A01R » (Lukas through Michal, 2026-11-17)."""
    txt = _texte(valeur)
    if nom == "ddm" and txt and not txt.upper().startswith("DDM"):
        return f"DDM : {txt}"
    if nom == "bac" and txt.lower().endswith(NOTE):
        txt = f"NT {txt[:-len(NOTE)]}"
    elif nom == "bac" and txt.lower().endswith(RENVOI):
        txt = f"{txt[:-len(RENVOI)]}R"
    elif nom == "bac" and "." in txt:   # "A11.BRD" prints A11: the box's initials were noise (Saad, 2026-11-13)
        txt = txt.split(".", 1)[0]
    if nom == "bac" and txt and CADEAU in str(valeur):
        return f"CADEAU {txt}"
    if nom == "commande" and txt:
        return f"Commande {txt}"
    return txt


def _police(nom: str, pt: float, dpi: int, variation: str | None = None):
    import os
    from pathlib import Path
    from PIL import ImageFont
    chemin = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / nom
    if not chemin.exists():
        raise ValueError(f"police {nom} absente de ce PC ({chemin})")
    f = ImageFont.truetype(str(chemin), round(pt * dpi / 72))   # pt = em height, as in Windows
    if variation:
        f.set_variation_by_name(variation)
    return f


MARGE_MM = 1.0   # no ink closer than this to the label's edge


def image_sachet(e: dict, dpi: int = EQUIPE_DPI, decalage_mm: tuple[float, float] = (0.0, 0.0),
                 commande_y: float = COMMANDE_AU_DESSUS):
    """One doypack label as a 1-bit PIL image, black = printed. Each field is drawn on its own
    line box (ascent + descent, which is ZebraDesigner's box height), squeezed to its width,
    then placed by its anchor. A field wider than the label is narrowed to fit, never cut:
    "fit" is what lands ON the label once the job shifts the image by decalage_mm, so the bench's
    3 mm to the right no longer pushes a long name's end off it (2026-10-06, "DRIZZLE IN DAI")."""
    from PIL import Image, ImageDraw
    d = dpi / 25.4
    W, H = round(DOYPACK[0] * d), round(DOYPACK[1] * d)
    dx = decalage_mm[0] * d
    gauche, droite = round(max(0, -dx) + MARGE_MM * d), round(min(W, W - dx) - MARGE_MM * d)
    img = Image.new("L", (W, H), 0)                        # 0 = blank, 255 = ink
    for nom, c in CHAMPS.items():
        txt = _champ(nom, e.get(nom))
        if not txt or (nom == "commande" and _texte(e.get("ddm"))):   # one line: a DDM keeps it
            continue
        if nom == "commande" and e.get("qr"):   # the QR sits on its line at the bottom
            c = {**c, "y": commande_y}
        f = _police(c["police"], c["pt"], dpi, c.get("variation"))
        epais = 1 if c.get("gras") else 0   # 2 dots printed too bold (Saad, 2026-09-28)
        haut, bas = f.getmetrics()
        champ = Image.new("L", (round(f.getlength(txt)) + 2 * epais + 1, haut + bas + 2 * epais), 0)
        ImageDraw.Draw(champ).text((epais, epais), txt, font=f, fill=255,
                                   stroke_width=epais, stroke_fill=255)
        large = min(max(1, round(champ.width * c["largeur"])), droite - gauche)
        champ = champ.resize((large, champ.height))
        x = c["x"] * d - (large if c["ancre"] == "droite" else large / 2)
        x = min(max(gauche, round(x)), droite - large)
        encre = champ.point(lambda v: 255 if v >= 128 else 0)
        img.paste(255, (x, round(c["y"] * d - champ.height / 2)), encre)
    return img.point(lambda v: 0 if v else 255).convert("1")


def _graphique(img, x: int = 0, y: int = 0) -> str:
    """^GFA of a 1-bit image at (x, y) dots: black pixels are printed dots."""
    from PIL import ImageOps
    octets = ImageOps.invert(img.convert("L")).convert("1").tobytes()
    ligne = (img.width + 7) // 8
    return f"^FO{x},{y}^GFA,{len(octets)},{len(octets)},{ligne},{octets.hex().upper()}^FS"


def micro_qr(texte: str, mag: int):
    """A Micro QR as a 1-bit image, `mag` dots a module, its 2-module quiet zone included (black = printed).
    Drawn here, not by the printer: ZPL has no Micro QR. None when the text does not fit an M4."""
    import segno
    from PIL import Image
    try:
        q = segno.make_micro(texte, error="m")
    except (segno.DataOverflowError, ValueError):
        return None
    lignes = list(q.matrix_iter(scale=mag, border=2))
    img = Image.new("L", (len(lignes[0]), len(lignes)), 255)
    img.putdata([0 if v else 255 for ligne in lignes for v in ligne])
    return img


def rmqr(texte: str, mag: int):
    """A rectangular rMQR as a 1-bit image, 7 modules high (R7 x 59, else R7 x 77), `mag` dots a module, its
    2-module quiet zone included (black = printed). zxing-cpp draws it (ZPL has none); no numpy, which the exe
    leaves out. None when the text fits neither."""
    import zxingcpp
    from PIL import Image
    for version in (2, 3):   # R7x59, R7x77
        try:
            b = zxingcpp.create_barcode(texte, zxingcpp.BarcodeFormat.RMQRCode, version=version, ec_level="M")
        except ValueError:   # too long for this width
            continue
        mv = memoryview(zxingcpp.write_barcode_to_image(b, scale=1, add_quiet_zones=False))
        h, w = mv.shape
        sym = Image.frombytes("L", (w, h), mv.tobytes()).resize((w * mag, h * mag), Image.NEAREST)
        img = Image.new("L", (sym.width + 4 * mag, sym.height + 4 * mag), 255)
        img.paste(sym, (2 * mag, 2 * mag))
        return img
    return None


def build_etiquettes_sachets(etiquettes: list[dict], dpi: int = EQUIPE_DPI,
                             vitesse: int = 3, contraste: int = 30,
                             decalage_mm: tuple[float, float] = (0.0, 0.0),
                             qr_centre_mm: tuple[float, float] | None = None, qr_mm: float | None = None,
                             forme: str = QR_FORME, qr_droite_mm: float = 0.0) -> str:
    """One ^XA per label (one label per sticker). Each label is a dict: bac, nom, categorie,
    batch, poids, ddm, and optionally qr. Speed 3 and contrast 30 are the team's ZDesigner
    settings; decalage_mm (right, down) is the calibration knob if the stock sits off.
    forme: "micro" (Micro QR), "rmqr" (rectangular) or "qr" (the plain one the printer draws); a code too
    long for its form falls to the next (rmqr, micro, qr). qr_mm / qr_centre_mm None = that form's defaults
    (QR_MICRO_MM for the two drawn codes' module, QR_MM for the plain QR; QR_CENTRES)."""
    d = dpi / 25.4
    forme = forme if forme in QR_FORMES else QR_FORME
    job = [f"~SD{max(0, min(30, contraste))}"]
    for e in etiquettes:
        qr = str(e.get("qr") or "").upper()
        if len(qr) > QR_MAX_V2:
            qr = ""
        job += ["^XA", f"^PW{round(DOYPACK[0] * d)}", f"^LL{round(DOYPACK[1] * d)}",
                f"^LS{-round(decalage_mm[0] * d)}", f"^LT{round(decalage_mm[1] * d)}",
                f"^PR{vitesse}", _graphique(image_sachet(e, dpi, decalage_mm, COMMANDE_Y[forme]))]
        mag = max(1, round((qr_mm or QR_MICRO_MM) * d / 17))   # the drawn codes' module: 6 dots, 0.75 mm
        code, ou = None, "qr"
        if qr and forme == "rmqr":
            code, ou = rmqr(_texte(qr), mag), "rmqr"
        if qr and forme != "qr" and code is None:
            code, ou = micro_qr(_texte(qr), mag), "micro"
        if code is not None:   # centred on its form's place (plus « QR »'s own shift), its quiet zone around it
            cx, cy = qr_centre_mm or QR_CENTRES[ou]
            x, y = (round(v * d - c / 2) for v, c in zip((cx + qr_droite_mm, cy), code.size))
            job += [_graphique(code, x, y), "^XZ"]
            continue
        if qr:
            modules = 21 if len(qr) <= QR_MAX else 25
            mag = max(1, round((qr_mm or QR_MM) * d / modules))   # a qr_mm code, whatever the version
            cx, cy = qr_centre_mm or QR_CENTRE
            x, y = (round(v * d - modules * mag / 2) for v in (cx + qr_droite_mm, cy))
            # "M,A" = alphanumeric by hand: left to itself the printer may pick a bulkier mode and a bigger code
            job.append(f"^FO{x},{y}^BQN,2,{mag}^FDQM,A{_texte(qr)}^FS")
        job.append("^XZ")
    return "\n".join(job)


# Four labels, three orders, one of them with two bags: the camera test before any live order.
TEST_DOYPACKS = qrcam.poser_qr([
    {"bac": "A11", "nom": "WHITE WIDOW", "categorie": "CBD", "batch": "4399", "poids": "4"},
    {"bac": "A11", "nom": "AMNESIA HAZE", "categorie": "CBD", "batch": "4402", "poids": "10"},
    {"bac": "A12", "nom": "ICEROCK CBN", "categorie": "CBN-CBD", "batch": "4453", "poids": "4"},
    {"bac": "A13", "nom": "BELDIA CBN 0% THC", "categorie": "CBN-CBD", "batch": "4489", "poids": "10"},
], {"A11": "T00001", "A12": "T00002", "A13": "T00003"}.get)


# Printed from the devices page, so on the bench roll, not the pouch stock.
TEST_LABEL = build_label("CB-TEST-1", "TEST", 10, "0000", location="A-1",
                         stock=CARRIER_STOCK)


def _main(argv: list[str] | None = None) -> int:
    """Bring-up CLI. `python -m cbdoo.zpl --help`"""
    import argparse
    ap = argparse.ArgumentParser(prog="python -m cbdoo.zpl",
                                 description="Find the label printer and print to it.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("printers", help="list the printers installed on this PC")
    t = sub.add_parser("test", help="print one test label")
    t.add_argument("--to", required=True, metavar="TARGET",
                   help="tcp://host[:port] | windows:<name> | file:<path>")
    sub.add_parser("preview", help="dump the test label's ZPL for labelary.com")
    b = sub.add_parser("bins", help="ZPL for every bin label, printed once and kept")
    b.add_argument("bins", nargs="*", metavar="BIN",
                   help="bin ids, e.g. A11 A12. Omit to read them from stdin, one "
                        "per line, which is what pasting the sheet's bin column does.")
    b.add_argument("--to", metavar="TARGET",
                   help="print them now instead of writing the ZPL to stdout")

    q = sub.add_parser("qrtest", help="print the 4 test doypack labels with QR")
    q.add_argument("--to", metavar="TARGET",
                   help="default: the team's Zebra (ETIQUETTE + CBDOO); file:<path> to only save the ZPL")

    a = ap.parse_args(argv)
    if a.cmd == "qrtest":
        cible = a.to or imprimante_equipe()
        if not cible:
            print("No printer named with ETIQUETTE and CBDOO found. Pass --to windows:<name>.")
            return 1
        dpi = dpi_du_pilote(cible)
        try:
            send_to(cible, build_etiquettes_sachets(TEST_DOYPACKS, dpi))
        except (ValueError, RuntimeError, OSError) as e:
            print(f"Could not print: {e}")
            return 1
        print(f"Sent {len(TEST_DOYPACKS)} test doypack labels to {cible} "
              f"({DOYPACK[0]:g} x {DOYPACK[1]:g} mm, {dpi} dpi).")
        return 0
    if a.cmd == "printers":
        names = windows_printers()
        if not names:
            print("No Windows printers found (or pywin32 is not installed).")
            print("A network printer does not appear here: use tcp://<ip>:9100.")
            return 1
        for n in names:
            print(f'  windows:{n}')
        return 0
    if a.cmd == "preview":
        print(TEST_LABEL)
        print(f"\nPaste that at {preview_url(TEST_LABEL)} or labelary.com/viewer.html")
        return 0
    if a.cmd == "bins":
        ids = a.bins or [ln.strip() for ln in sys.stdin if ln.strip()]
        if not ids:
            print("No bin ids given. Pass them as arguments or pipe the sheet's bin "
                  "column in, one per line.")
            return 1
        batch = build_batch([build_bin_label(b) for b in ids])
        if not a.to:
            print(batch)
            return 0
        try:
            send_to(a.to, batch)
        except (ValueError, RuntimeError, OSError) as e:
            print(f"Could not print: {e}")
            return 1
        print(f"Sent {len(ids)} bin labels to {a.to}. Stick each one on its bin; they "
              "are never reprinted.")
        return 0
    # A stack trace is the wrong answer for someone standing at a printer with a
    # typo in a queue name.
    try:
        send_to(a.to, TEST_LABEL)
    except (ValueError, RuntimeError, OSError) as e:
        print(f"Could not print: {e}")
        return 1
    print(f"Sent a test label to {a.to}. Nothing is acknowledged, so go look at the "
          "printer: the confirmation is a label in your hand.")
    return 0


if __name__ == "__main__":                                  # pragma: no cover
    raise SystemExit(_main())
