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

    def __init__(self, base_url: str, token: str, timeout: float = 15.0):
        self.base = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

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
    return CarrierLabels(url, token)
