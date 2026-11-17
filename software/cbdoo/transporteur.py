"""Carrier labels (Export 3): the shop makes them, the station prints them.

The plugin `wordpress/cbdoo-etiquettes-transporteur` runs inside WordPress the very code the
team clicks by hand (Chronopost > Expédition, WooCommerce > Colissimo, GLS Étiquettes), once
per order: asking again for the same order returns the same label, never a second parcel. So
the tracking number, the customer's email and "Terminée" land where they land today, and this
module never talks to a carrier.

What comes back is the carrier's own PDF. It prints the way the team prints it by hand on
"ZDesigner EXPÉDITION" (Lukas, Export 2): 92 % and turned 180°, so the side that falls off the
98 mm roll is the right one. Each knob is in label_button\\config.json, since a real printer
never sits exactly where the drawing says:
    "transporteur_imprimante": "<exact queue name>"   (default: the queue with EXPÉDITION in it)
    "transporteur_imprimante_poste": "<exact queue name>"   (the bench's: bin scan + tablet reprint;
        default: the queue with EXPÉDITION and POSTE in it, else the one above)
    "transporteur_echelle": 0.92, "transporteur_rotation": 180, "transporteur_decalage_mm": [3, 0]
Size and left/right are also set on the "Étiquettes du jour" page; what is set there wins.

    python -m cbdoo.transporteur etat 453640 453641         reads, changes nothing
    python -m cbdoo.transporteur pdf 453640 --save x.pdf    a label already made, never books
    python -m cbdoo.transporteur creer 453640 --save x.pdf  BOOKS a real, paid parcel if none yet
"""
from __future__ import annotations

import http.client
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import zpl

EXPEDITION = "expedition"   # "ZDesigner EXPÉDITION", with or without the accent
POSTE = "poste"             # "ZDesigner EXPÉDITION POSTE": the second Zebra, beside the bench (2026-11-13)
ECHELLE, ROTATION = 0.92, 180
# Across the roll. Tuned on the bench 2026-10-03 with Saad: 92 % and +3 mm (label 7 to 99 mm of
# the driver's 100 mm page) printed the Chronopost label whole. Still changeable on the page.
DECALAGE_MM = 3.0


class EtiquetteRefusee(RuntimeError):
    """The shop answered no for this order. `error` is the plugin's own code ("not_en_cours",
    "busy", "gls"...), None when the answer was not the plugin's (a proxy's 504 page); `code` is
    the HTTP status. None, busy or crash mean PHP may still be booking it."""

    def __init__(self, message: str, code: int = 0, error: str | None = None):
        super().__init__(message)
        self.code, self.error = code, error


class Boutique:
    """The plugin's door: POST admin-post.php, the shared token in a header. An HTTP error is
    the plugin refusing one order (EtiquetteRefusee); a network error (OSError) means the shop
    did not answer at all, and so does an answer cut mid-body or a garbled one (http.client's
    IncompleteRead, BadStatusLine: not OSErrors, they escaped the station's catches as a 500)."""

    def __init__(self, url: str, token: str, timeout: float = 90.0):
        self.url = url.rstrip("/") + "/wp-admin/admin-post.php"
        self.token = token
        self.timeout = timeout   # a booking waits on the carrier's own web service

    def _post(self, do: str, orders) -> tuple[bytes, dict]:
        data = urllib.parse.urlencode({"action": "cbdoo_label", "do": do,
                                       "order": ",".join(str(o) for o in orders)}).encode()
        req = urllib.request.Request(self.url, data=data, headers={"X-Cbdoo-Token": self.token})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return r.read(), {k.lower(): v for k, v in r.headers.items()}
        except urllib.error.HTTPError as e:
            try:
                body = e.read()
            except (OSError, http.client.HTTPException):   # the error page cut too: its status still says no
                body = b""
            try:
                j = json.loads(body)
                why, error = j["message"], j.get("error")
            except (ValueError, KeyError, TypeError):
                why, error = f"HTTP {e.code} {body[:120].decode('utf-8', 'replace')}", None
            raise EtiquetteRefusee(why, e.code, error) from e
        except http.client.HTTPException as e:   # no whole answer: as a timeout, PHP may have booked on
            raise OSError(f"réponse coupée ou illisible : {type(e).__name__}") from e

    def etat(self, orders) -> dict[str, dict]:
        """{order: {carrier, booked, tracking, status, ...}} in one request; books nothing. A 200 that is
        not the plugin's list (a cache's "null", someone else's JSON) is a ValueError, never a guess."""
        body, _ = self._post("status", orders)
        liste = json.loads(body)
        if not isinstance(liste, list) or not all(isinstance(s, dict) for s in liste):
            raise ValueError(f"réponse inattendue de la boutique : {body[:60].decode('utf-8', 'replace')}")
        return {str(s["id"]): s for s in liste if "id" in s}

    def etiquette(self, order, creer: bool = False) -> dict:
        """One order's label. creer=False only reads one already made; creer=True books it
        first if it has none (the plugin checks under a lock: never twice)."""
        body, h = self._post("make" if creer else "pdf", [order])
        if body[:5] != b"%PDF-":
            raise EtiquetteRefusee(f"pas un PDF ({h.get('content-type', '?')})", 200)
        return {"pdf": body, "transporteur": h.get("x-cbdoo-carrier", ""),
                "suivi": h.get("x-cbdoo-tracking", ""), "nouvelle": h.get("x-cbdoo-new") == "1"}


def depuis_woo_json(path: Path) -> Boutique | None:
    """label_button/private/woo.json: the shop's url and `etiquettes_token` (make_plugin_zip.py
    writes it). None until both are there: the page then hides the carrier block."""
    try:
        c = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not (c.get("url") and len(c.get("etiquettes_token", "")) >= 20):
        return None
    return Boutique(c["url"], c["etiquettes_token"])


def imprimante_expedition(voulue: str = "") -> str | None:
    """The config's queue name, else the Windows queue with EXPÉDITION in its name, the bench's
    (POSTE) only when it is the only one."""
    if voulue:
        return voulue
    noms = [n for n in zpl.windows_printers() if EXPEDITION in zpl._plat(n)]
    return next((n for n in noms if POSTE not in zpl._plat(n)), noms[0] if noms else None)


def imprimante_poste(voulue: str = "", principale: str = "") -> str | None:
    """The bench's carrier printer (bin scan, tablet reprint): the config's, else the Windows queue
    with EXPÉDITION and POSTE in its name, else the main one, so one Zebra alone still prints all."""
    if voulue:
        return voulue
    return next((n for n in zpl.windows_printers() if EXPEDITION in zpl._plat(n) and POSTE in zpl._plat(n)),
                None) or imprimante_expedition(principale)


def placement(page_px, dpi, label_pt, echelle=ECHELLE, rotation=ROTATION, decalage_mm=(0, 0)):
    """(clockwise degrees, (x, y, w, h) in device pixels) for one label on the printer's page.
    `echelle` is a share of the largest size that fits the driver's page (1.0 fills it, 0.92 leaves
    4 % each side), so every change shows: as "92 % of real size" a carrier PDF bigger than the
    page was shrunk to fill it anyway, and on the bench (2026-10-03) no size change did anything.
    A quarter turn more when the label lies the other way from the page. decalage_mm = (across
    the roll, along the roll): across is the page's SHORT side, since the EXPÉDITION driver hands
    over a landscape 150 x 100 mm page that it turns itself, and "right" moved the label lengthwise."""
    pw, ph = page_px
    dx, dy = dpi
    w, h = label_pt[0] / 72 * dx, label_pt[1] / 72 * dy
    quarts = round(rotation / 90) % 4
    if (w > h) != (pw > ph):
        w, h = h * dx / dy, w * dy / dx
        quarts += 1
    k = min(pw / w, ph / h) * echelle
    w, h = round(w * k), round(h * k)
    travers, long = decalage_mm
    ox, oy = (travers, long) if pw <= ph else (long, travers)
    return quarts % 4 * 90, ((pw - w) // 2 + round(ox / 25.4 * dx), (ph - h) // 2 + round(oy / 25.4 * dy), w, h)


def rendre(pdf: bytes, page_px, dpi, echelle=ECHELLE, rotation=ROTATION, decalage_mm=(0, 0)):
    """Every page of a carrier PDF as (1-bit image, (x, y, w, h)), drawn at the printer's own
    resolution. Black or white, no grey: a thermal head halftones grey, and a halftoned bar
    edge is what a depot scanner misreads."""
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(pdf)
    try:
        out = []
        for page in doc:
            deg, (x, y, w, h) = placement(page_px, dpi, page.get_size(), echelle, rotation, decalage_mm)
            droit = deg in (90, 270)
            scale = (h if droit else w) / page.get_width()
            img = page.render(scale=scale, rotation=deg, grayscale=True).to_pil().convert("L")
            out.append((img.point(lambda v: 255 if v >= 128 else 0, mode="1"), (x, y, w, h)))
        return out
    finally:
        doc.close()


_UN_JOB = threading.Lock()   # pdfium is not thread-safe, and a bin scan can print beside a run of the page
ATTENTE_JOB = 60.0           # a driver that hangs must not leave every later scan waiting without a word
ETIQUETTE_MAX_MM = (110, 160)   # a 10 x 15 label (Chronopost's 4 x 6 in too), with some slack


def hors_format(pdf: bytes) -> str | None:
    """None when every page of a carrier PDF fits a 10 x 15 label, else which page does not and its size.
    The shop's plugin always gives 10 x 15; a PDF Jay saved from a carrier's site may be A4, which the
    print would shrink onto the label until the barcode no longer scans at the depot (review 2026-11-17)."""
    import pypdfium2 as pdfium

    if not _UN_JOB.acquire(timeout=ATTENTE_JOB):
        raise RuntimeError("imprimante occupée depuis une minute")
    try:
        doc = pdfium.PdfDocument(pdf)
        try:
            for i, page in enumerate(doc, 1):
                court, long = sorted(v / 72 * 25.4 for v in page.get_size())
                if court > ETIQUETTE_MAX_MM[0] or long > ETIQUETTE_MAX_MM[1]:
                    return f"page {i} de {court:.0f} × {long:.0f} mm"
            return None
        finally:
            doc.close()
    finally:
        _UN_JOB.release()


def imprimer(*args, **kwargs) -> tuple[int, str]:
    if not _UN_JOB.acquire(timeout=ATTENTE_JOB):
        raise RuntimeError("imprimante occupée depuis une minute")
    try:
        return _imprimer(*args, **kwargs)
    finally:
        _UN_JOB.release()


def _imprimer(nom: str, pdfs, echelle=ECHELLE, rotation=ROTATION, decalage_mm=(0, 0),
              fichier: str | None = None) -> tuple[int, str]:  # pragma: no cover  needs a Windows printer
    """One print job, one page per label, in the order given. Returns the label count and what
    the driver gave and where the first label went, in mm: the only way to tell from the bench
    whether a size change was eaten by a driver page smaller than the label.
    fichier: where a file printer ("Microsoft Print to PDF") writes, instead of asking."""
    import win32con
    import win32ui
    from PIL import ImageWin

    dc = win32ui.CreateDC()
    dc.CreatePrinterDC(nom)
    try:
        page = (dc.GetDeviceCaps(win32con.HORZRES), dc.GetDeviceCaps(win32con.VERTRES))
        dpi = (dc.GetDeviceCaps(win32con.LOGPIXELSX), dc.GetDeviceCaps(win32con.LOGPIXELSY))
        etiquettes = [e for pdf in pdfs for e in rendre(pdf, page, dpi, echelle, rotation, decalage_mm)]
        dc.StartDoc("Étiquettes transporteur", fichier) if fichier else dc.StartDoc("Étiquettes transporteur")
        try:
            for img, (x, y, w, h) in etiquettes:
                dc.StartPage()
                ImageWin.Dib(img).draw(dc.GetHandleOutput(), (x, y, x + w, y + h))
                dc.EndPage()
        except Exception:
            dc.AbortDoc()
            raise
        dc.EndDoc()
        mm = lambda px, d: round(px / d * 25.4, 1)  # noqa: E731
        rapport = f"page du pilote {mm(page[0], dpi[0])} × {mm(page[1], dpi[1])} mm, {dpi[0]} dpi"
        if etiquettes:
            x, y, w, h = etiquettes[0][1]
            a, l, d = (x, w, dpi[0]) if page[0] <= page[1] else (y, h, dpi[1])   # across the roll
            rapport += (f" · en travers du rouleau : étiquette de {mm(a, d)} à {mm(a + l, d)} mm "
                        f"sur {mm(min(page), d)} mm")
        return len(etiquettes), rapport
    finally:
        dc.DeleteDC()


def _main(argv: list[str] | None = None) -> int:  # pragma: no cover  talks to the live shop
    """Bring-up before the team's first click: read a few orders, then book ONE real order."""
    import argparse

    ap = argparse.ArgumentParser(prog="python -m cbdoo.transporteur", description=__doc__.split("\n")[0])
    ap.add_argument("quoi", choices=["etat", "pdf", "creer"])
    ap.add_argument("commandes", nargs="+")
    ap.add_argument("--save", metavar="PATH", help="write the PDF here (pdf, creer)")
    ap.add_argument("--woo", type=Path,
                    default=Path(__file__).resolve().parents[2] / "label_button" / "private" / "woo.json")
    a = ap.parse_args(argv)
    shop = depuis_woo_json(a.woo)
    if shop is None:
        print(f"{a.woo}: needs url + etiquettes_token (python software/make_plugin_zip.py)")
        return 1
    try:
        if a.quoi == "etat":
            for o, s in shop.etat(a.commandes).items():
                print(o, s)
            return 0
        e = shop.etiquette(a.commandes[0], creer=a.quoi == "creer")
    except (EtiquetteRefusee, OSError) as err:
        print(f"NO LABEL: {err}")
        return 1
    print(f"OK {e['transporteur']} {e['suivi']} new={e['nouvelle']} {len(e['pdf'])} bytes")
    if a.save:
        Path(a.save).write_bytes(e["pdf"])
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_main())
