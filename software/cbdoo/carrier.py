"""Fetching the carrier label that WooCommerce has already made.

Read the live shop on 2026-09-11 and the picture changed completely. CBDOO is not
missing a carrier integration: it has three, running in production right now.

    Colissimo    the La Poste "lpc" plugin. Orders carry lpc_outward_parcel_number,
                 e.g. CB585212228FR, and relay-point data for lpc_relay.
    Chronopost   its own plugin, with a REST namespace at /wp-json/chronopost/v1/.
                 Orders carry _shipment_datas[0]._reservation_number.
    GLS          method ids like gls_chezvousplus.

13 of 14 completed orders sampled already had a parcel number issued BY THE CARRIER.
So the label exists, the shipment is registered, and the money is already committed.

That rules out the obvious-looking approach. Calling Colissimo or Chronopost from here
with CBDOO's own credentials would book the parcel a SECOND time: two labels, two
tracking numbers, two shipments billed for one order. The carrier has no idea the first
one came from WordPress. Whatever this module does, it must never create a shipment.

So it only ever READS a label WordPress already holds. The one piece that does not
exist yet is a route to read it from: the plugins keep the label file inside WordPress
and the WooCommerce REST API does not expose it (checked: no label, pdf, zpl or
bordereau key on any order). `wordpress/cbdoo-label-endpoint.php` is the ~40 lines that
closes that gap, written for the Code Snippets plugin CBDOO already has installed.
"""

from __future__ import annotations

import logging
import urllib.parse
import urllib.request

log = logging.getLogger("cbdoo.carrier")

#: What a Zebra can print directly. Colissimo's plugin can be set to emit ZPL, which is
#: worth doing: it prints on the bench printer as-is.
ZPL_MARKERS = (b"^XA", b"~DG", b"^FO")


class LabelUnavailable(RuntimeError):
    """No label came back. Never fatal: the bench prints its placeholder and the
    operator labels by hand, which is what happens today anyway."""


class CarrierLabels:
    """Reads a ready-made label out of WordPress. Never books a shipment.

    `base_url` is the shop; `token` is the shared secret the snippet checks. The
    endpoint is expected to answer with the label bytes and a content type.
    """

    #: Seconds to wait for the shop. Short on purpose: this runs on the bin scan, which
    #: is the front of a 28 s bench cycle. A WordPress that accepts the connection and
    #: then stalls (a busy PHP-FPM pool, a proxy holding it open) is not a hypothetical,
    #: and a 15 s freeze on every scan would cost more than the hand-applied label it is
    #: waiting for. Overridable with CBDOO_LABEL_TIMEOUT.
    DEFAULT_TIMEOUT = 4.0

    def __init__(self, base_url: str, token: str, timeout: float | None = None):
        self.base = base_url.rstrip("/")
        self.token = token
        self.timeout = self.DEFAULT_TIMEOUT if timeout is None else timeout

    def fetch(self, order_no: str) -> tuple[bytes, str]:
        """Return (bytes, content_type) for one order's existing label."""
        q = urllib.parse.urlencode({"order": order_no, "token": self.token})
        url = f"{self.base}/wp-json/cbdoo/v1/label?{q}"
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as r:
                return r.read(), (r.headers.get("Content-Type") or "").lower()
        except Exception as e:                          # noqa: BLE001
            raise LabelUnavailable(f"{type(e).__name__}: {e}") from e

    def zpl_for(self, order_no: str) -> str:
        """The label as ZPL, ready to spool at the bench printer.

        A PDF is refused rather than mangled. Rasterising one here would need a PDF
        engine and would still land a picture of a barcode on a thermal printer, which
        scans badly at the depot and is exactly the sort of thing nobody notices until
        parcels start coming back. The fix is one setting in the Colissimo plugin
        (label format: ZPL), not a converter in this file.
        """
        data, ctype = self.fetch(order_no)
        if not data:
            raise LabelUnavailable(f"empty label for order {order_no}")
        if any(m in data[:400] for m in ZPL_MARKERS):
            return data.decode("utf-8", "replace")
        if "pdf" in ctype or data[:5] == b"%PDF-":
            raise LabelUnavailable(
                f"Order {order_no}: the label came back as PDF. Set the carrier "
                f"plugin's label format to ZPL so it prints on the Zebra directly.")
        raise LabelUnavailable(
            f"Order {order_no}: unrecognised label format ({ctype or 'no type'})")


def from_env() -> CarrierLabels | None:
    """Build from the environment, or None when it is not configured yet.

    None is the normal state today and must stay harmless: the bench prints its
    marked placeholder instead, and nothing about the cycle changes.
    """
    import os
    url = os.getenv("CBDOO_WOO_URL")
    token = os.getenv("CBDOO_LABEL_TOKEN")
    if not (url and token):
        return None
    try:
        timeout = float(os.getenv("CBDOO_LABEL_TIMEOUT", ""))
    except ValueError:
        timeout = None
    return CarrierLabels(url, token, timeout)


def _main(argv: list[str] | None = None) -> int:
    """Bring-up CLI: `python -m cbdoo.carrier check 453451`.

    This exists because the alternative way to find out whether the shop's label really
    arrives is to scan a bin at the bench and look at what falls out of the printer.
    That is a bad place to discover the plugin is still set to PDF.
    """
    import argparse
    import os

    ap = argparse.ArgumentParser(
        prog="python -m cbdoo.carrier",
        description="Read the carrier label WordPress already holds. Never books one.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="fetch one order's label and say what came back")
    c.add_argument("order", help="order number, e.g. 453451")
    c.add_argument("--save", metavar="PATH",
                   help="write the ZPL here, to preview at labelary.com/viewer.html")

    a = ap.parse_args(argv)
    labels = from_env()
    if labels is None:
        print("Not configured. The bench will print its placeholder.\n"
              "  CBDOO_WOO_URL    = " + (os.getenv("CBDOO_WOO_URL") or "(unset)") + "\n"
              "  CBDOO_LABEL_TOKEN= " + ("(set)" if os.getenv("CBDOO_LABEL_TOKEN")
                                         else "(unset)") + "\n"
              "Set both, then run this again. The token must match the one in "
              "wp-config.php.")
        return 1

    print(f"GET {labels.base}/wp-json/cbdoo/v1/label?order={a.order}")
    try:
        z = labels.zpl_for(a.order)
    except LabelUnavailable as e:
        print(f"\nNO LABEL: {e}")
        return 1
    print(f"\nOK: {len(z)} bytes of ZPL for order {a.order}.")
    if a.save:
        import pathlib
        pathlib.Path(a.save).write_text(z, encoding="utf-8")
        print(f"Written to {a.save}. Paste it at labelary.com/viewer.html to see it.")
    return 0


if __name__ == "__main__":                              # pragma: no cover
    raise SystemExit(_main())
