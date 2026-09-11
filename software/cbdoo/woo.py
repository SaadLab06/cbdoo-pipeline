"""WooCommerce order intake: the store's language translated into the line's.

This is component #1 of SOFTWARE_PLAN.md, held back since July because the mapping was
unknowable from here. It was settled on 2026-09-11 by reading 40 real orders and 130
line items off cbdoo.fr over the REST API, so everything below is written against
observed payloads rather than an assumption about them. What the data said:

  gram size   `meta_data` key `pa_quantite`, values "1-gramme" .. "100-grammes".
              Present on 121 of 130 lines. The product's own `weight` field is blank
              and the SKU does not carry the number (GF4 is the 4th variation, and
              that variation is 20 g), so this meta is the only reliable source.

  variety     the line item `name`, which arrives decorated: a "&#x1f381;" gift emoji
              entity, a " - 20 grammes" size suffix, and sometimes a French promo
              parenthetical.

  the other 9 a free-gift line with `variation_id: 0` and no `pa_quantite` at all. The
              only numbers are inside prose like "2 grammes achetés = 1 gramme offert",
              which names a purchase threshold AND a gift size. Nothing here picks
              between them safely, so this returns None and lets the line be held.

ponytail: no n8n, and no webhook. The architecture sketch had WooCommerce push through
n8n, but the line PC lives on a warehouse LAN with no inbound route from the internet,
so a push needs a tunnel or a port forward to reach it. Pulling needs neither: the PC
asks the store for orders it has not seen. One poll loop in this file replaces a public
endpoint, a second daemon and a firewall hole. Latency does not matter because labels
are printed in composed waves, not one at a time.
"""

from __future__ import annotations

import html
import logging
import re
import threading
import time
import urllib.parse
import urllib.request
import json
from typing import Any, Callable, Iterable

log = logging.getLogger("cbdoo.woo")

#: Size lives here. "20-grammes" -> 20, "1-gramme" -> 1.
#:
#: The leading-zero guard is not pedantry. WooCommerce slugifies the shop's "0,5 gramme"
#: term to "05-gramme", which a plain \d+ reads as 5: a half-gram pouch filled to five
#: grams, ten times over, and every downstream weight check would agree with it because
#: they all trust this number. Anything that slugified away a decimal separator is
#: refused here and held as unsized instead.
QUANTITE_META = "pa_quantite"
_SIZE_META = re.compile(r"^(0|[1-9]\d*)\s*-\s*grammes?$", re.I)

#: Same figure as it appears on the end of a line item name: "MOBYDICK - 20 grammes".
#: Anchored to the end so it cannot match a number inside promotional prose. A decimal
#: ("0,5 gramme", "2.5 grammes") is matched only to be rejected: see _decimal_size.
_SIZE_SUFFIX = re.compile(r"\s*[-–]\s*(\d+(?:[.,]\d+)?)\s*grammes?\s*$", re.I)

#: Leading gift/decoration entity, e.g. "&#x1f381; - BIG BUDDHA CHEESE - 2 grammes".
_LEADING_DECORATION = re.compile(r"^\s*(?:&#x[0-9a-f]+;|[\U0001F000-\U0001FAFF])\s*[-–]?\s*",
                                 re.I)

#: A trailing promo clause: "(2 grammes achetés = 1 gramme offert ; 15 g max)".
_PARENTHETICAL = re.compile(r"\s*\([^)]*\)\s*$")


def parse_grams(line_item: dict) -> int | None:
    """Gram size of one line item, or None when it genuinely cannot be known.

    None is a real answer here, not a failure. The alternative is reading "2" out of
    "2 grammes achetés = 1 gramme offert" and filling a 2 g pouch for a 1 g gift, which
    is the silent kind of wrong this line exists to prevent. A None travels downstream
    as a pouch with no size, which composition holds and the shipping gate counts.
    """
    for meta in line_item.get("meta_data") or ():
        if meta.get("key") == QUANTITE_META:
            m = _SIZE_META.match(str(meta.get("value", "")).strip())
            if m:
                return int(m.group(1))

    # No meta: fall back to the size suffix on the name, which is anchored to the end
    # and so cannot pick a number out of a promo sentence.
    m = _SIZE_SUFFIX.search(html.unescape(line_item.get("name", "")))
    if not m:
        return None
    text = m.group(1).replace(",", ".")
    if "." in text:
        # A real sub-gram or half-gram size. `format_g` is an integer the whole way
        # down, so rounding here would quietly change what the customer bought.
        return None
    return int(text)


def clean_variety(name: str) -> str:
    """The strain name a human would read off the label, with the store's decoration
    stripped: gift emoji, size suffix, promo parenthetical."""
    s = html.unescape(name or "")
    s = _SIZE_SUFFIX.sub("", s)
    s = _PARENTHETICAL.sub("", s)
    s = _LEADING_DECORATION.sub("", s)
    return s.strip(" -–\t")


def is_pouch(line_item: dict) -> bool:
    """Flower to be filled, as opposed to an oil, gummy or accessory picked off a shelf.

    The discriminator is a size: every flower line carries one, in the meta or on the
    name. An accessory carries neither. The free-gift line with no size is the one
    exception and is caught by the gift marker.
    """
    if parse_grams(line_item) is not None:
        return True
    if any((m.get("key") == "_free_gift") for m in line_item.get("meta_data") or ()):
        # A gift of flower with no variation chosen. Still a pouch somebody fills.
        return "gramme" in html.unescape(line_item.get("name", "")).lower()
    return False


def order_number(order: dict) -> str:
    """WooCommerce has two: `id` (internal) and `number` (what the customer and the
    invoice see). The label and every screen show the customer-facing one."""
    return str(order.get("number") or order.get("id"))


def order_to_lines(order: dict) -> list[dict]:
    """One WooCommerce order to the `lines` payload `POST /orders` expects."""
    lines: list[dict] = []
    for item in order.get("line_items") or ():
        qty = int(item.get("quantity") or 1)
        if is_pouch(item):
            lines.append({
                "kind": "POUCH",
                "variety": clean_variety(item.get("name", "")),
                "format_g": parse_grams(item),
                "qty": qty,
                "sku": item.get("sku") or None,
            })
        else:
            lines.append({
                "kind": "EXTRA",
                "sku": item.get("sku") or clean_variety(item.get("name", "")),
                "qty": qty,
                "variety": html.unescape(item.get("name", "")),
            })
    return lines


def carrier_of(order: dict) -> str | None:
    """Best available carrier hint. Woo stores the chosen method as a free-text title
    on the shipping line, which differs per store, so this is deliberately loose: the
    bench counts by whatever string arrives and nothing branches on it."""
    for ship in order.get("shipping_lines") or ():
        title = (ship.get("method_title") or "").strip()
        if title:
            return title
    return None


# --------------------------------------------------------------------------------------
# Talking to the store
# --------------------------------------------------------------------------------------


class WooClient:
    """Read-only REST client. Only ever GETs orders: nothing in this system writes back
    to the shop, so a read-scoped key is all it should ever be given."""

    def __init__(self, base_url: str, key: str, secret: str, timeout: float = 20.0):
        self.base = base_url.rstrip("/")
        self.key, self.secret, self.timeout = key, secret, timeout

    def _get(self, path: str, **params: Any) -> Any:
        params.update(consumer_key=self.key, consumer_secret=self.secret)
        url = f"{self.base}/wp-json/wc/v3/{path}?{urllib.parse.urlencode(params)}"
        with urllib.request.urlopen(url, timeout=self.timeout) as r:
            return json.loads(r.read())

    def orders(self, after: str | None = None, status: str = "processing",
               per_page: int = 50) -> list[dict]:
        """Paid orders awaiting preparation, oldest first so the queue keeps FIFO."""
        params: dict[str, Any] = {"status": status, "per_page": per_page,
                                  "order": "asc", "orderby": "date"}
        if after:
            params["after"] = after
        return self._get("orders", **params)


# --------------------------------------------------------------------------------------
# The poller
# --------------------------------------------------------------------------------------


class OrderPoller:
    """Asks the store for new paid orders and imports them.

    Deliberately dumb about state: it remembers the newest order timestamp it has
    imported and asks for anything after it. Re-importing is harmless anyway because
    `import_order` is keyed on the order number, so a restart or a clock skew costs a
    duplicate INSERT that the database rejects, not a duplicate pouch.
    """

    def __init__(self, client: WooClient, import_order: Callable[..., Any],
                 already_known: Callable[[str], bool] | None = None,
                 interval: float = 60.0):
        self.client = client
        self.import_order = import_order
        self.already_known = already_known or (lambda _: False)
        self.interval = interval
        self.last_seen: str | None = None
        self._stop = threading.Event()
        self.imported = 0
        self.last_error: str | None = None

    def poll_once(self) -> list[str]:
        """One pass. Returns the order numbers imported, for the log and the tests."""
        got: list[str] = []
        orders = self.client.orders(after=self.last_seen)
        for o in orders:
            no = order_number(o)
            created = o.get("date_created_gmt") or o.get("date_created")
            if created and (self.last_seen is None or created > self.last_seen):
                self.last_seen = created
            if self.already_known(no):
                continue
            lines = order_to_lines(o)
            if not lines:
                log.warning("order %s has no importable lines, skipped", no)
                continue
            self.import_order(no, lines, source_id=str(o.get("id")),
                              carrier=carrier_of(o))
            self.imported += 1
            got.append(no)
        return got

    def run_forever(self) -> None:
        while not self._stop.is_set():
            try:
                found = self.poll_once()
                self.last_error = None
                if found:
                    log.info("imported %d order(s): %s", len(found), ", ".join(found))
            except Exception as e:                      # noqa: BLE001
                # A shop that is down, a rotated key, a DNS blip. None of these should
                # stop the line: the stations keep working on what is already imported.
                self.last_error = f"{type(e).__name__}: {e}"
                log.warning("order poll failed: %s", self.last_error)
            self._stop.wait(self.interval)

    def start(self) -> threading.Thread:
        t = threading.Thread(target=self.run_forever, name="woo-poller", daemon=True)
        t.start()
        return t

    def stop(self) -> None:
        self._stop.set()


def from_env(import_order: Callable[..., Any],
             already_known: Callable[[str], bool] | None = None) -> OrderPoller | None:
    """Build a poller from the environment, or None when the shop is not configured.

    Returning None rather than raising is deliberate: the expedition bench and the
    filling station are useful on their own, and a station being commissioned before
    anyone has issued an API key must still start.
    """
    import os
    url, key, secret = (os.getenv("CBDOO_WOO_URL"), os.getenv("CBDOO_WOO_KEY"),
                        os.getenv("CBDOO_WOO_SECRET"))
    if not (url and key and secret):
        return None
    interval = float(os.getenv("CBDOO_WOO_POLL_SECONDS", "60"))
    return OrderPoller(WooClient(url, key, secret), import_order,
                       already_known=already_known, interval=interval)
