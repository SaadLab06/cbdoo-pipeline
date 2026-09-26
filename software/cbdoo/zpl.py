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

DPI = 300                     # ZD421t 300 dpi — required if fine legal text goes on the front
MM = DPI / 25.4               # dots per mm


def mm(v: float) -> int:
    return round(v * MM)


@dataclass(frozen=True)
class LabelStock:
    """Physical label geometry. PLACEHOLDER — measure the real roll before production."""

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
    operator's eye lands on — the QR is for machines, the big text is for people.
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
# Replaces the ZDesigner step: the team opened EXPORT ETIQUETTE AUTOMATIQUE, set speed and
# contrast, then printed. Same fields in the same places (their preview, 2026-09-26): the bin
# top right, the name big in the middle, "CBD" under it, the batch bottom left, the weight
# bottom right. Their name font is a script face we do not have (the .nlbl is encrypted), so
# the name prints in the printer's own bold font.

EQUIPE_IMPRIMANTE = ("etiquette", "cbdoo")   # "ZDesigner ETIQUETTE CBDOO", with or without É/s
EQUIPE_STOCK = (57.0, 44.0, 203)            # ponytail: a guess from their preview's shape; the
                                            # driver's own size wins, see stock_du_pilote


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


def stock_du_pilote(cible: str | None) -> tuple[float, float, int, str]:
    """(width mm, height mm, dpi, where it came from). The Windows driver knows the roll ZDesigner
    prints on: its paper size is the label, its resolution the printer's. Read, never set."""
    if cible and cible.startswith("windows:"):
        try:
            import win32print
            h = win32print.OpenPrinter(cible[8:])
            try:
                dm = win32print.GetPrinter(h, 2)["pDevMode"]
            finally:
                win32print.ClosePrinter(h)
            if dm and dm.PaperWidth > 0 and dm.PaperLength > 0:
                dpi = dm.YResolution if dm.YResolution in (152, 203, 300, 600) else EQUIPE_STOCK[2]
                return dm.PaperWidth / 10, dm.PaperLength / 10, dpi, "pilote"
        except Exception:  # noqa: BLE001  no pywin32, no queue, a driver without a paper size
            pass
    return (*EQUIPE_STOCK, "par défaut")


def _imprimable(s) -> str:
    """What the printer can draw: "A13🎁" prints "A13", as it does in ZDesigner today."""
    return _esc("".join(c for c in str(s if s is not None else "") if ord(c) < 0x2000)).strip()


def build_etiquette_sachet(bac, nom, categorie, batch, poids, largeur_mm: float = EQUIPE_STOCK[0],
                           hauteur_mm: float = EQUIPE_STOCK[1], dpi: int = EQUIPE_STOCK[2],
                           vitesse: int = 3, contraste: int = 30) -> str:
    """One doypack label. Speed 3 and contrast 30 are the team's ZDesigner settings."""
    d = dpi / 25.4
    w, h, m = round(largeur_mm * d), round(hauteur_mm * d), round(2.5 * d)
    t = lambda frac: round(hauteur_mm * frac * d)   # noqa: E731  text heights follow the label
    cadre = w - 2 * m
    return "\n".join([
        f"~SD{max(0, min(30, contraste))}",
        "^XA", f"^PW{w}", f"^LL{h}", "^LH0,0", f"^PR{vitesse}", "^CI28",
        f"^FO{m},{m}^A0N,{t(.17)},{t(.17)}^FB{cadre},1,0,R,0^FD{_imprimable(bac)}^FS",
        # ^FB: the printer wraps and centres the name itself, measured in its own font
        f"^FO{m},{t(.30)}^A0N,{t(.16)},{t(.15)}^FB{cadre},2,0,C,0^FD{_imprimable(nom)}^FS",
        f"^FO{m},{t(.66)}^A0N,{t(.10)},{t(.10)}^FB{cadre},1,0,C,0^FD{_imprimable(categorie)}^FS",
        f"^FO{m},{h - m - t(.16)}^A0N,{t(.16)},{t(.16)}^FB{cadre},1,0,L,0^FD{_imprimable(batch)}^FS",
        f"^FO{m},{h - m - t(.16)}^A0N,{t(.16)},{t(.16)}^FB{cadre},1,0,R,0^FD{_imprimable(poids)}^FS",
        "^XZ",
    ])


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

    a = ap.parse_args(argv)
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
