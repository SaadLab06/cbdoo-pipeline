"""WooCommerce order intake, and the short-ship hole it exposed.

Every payload shape in here was copied from a real cbdoo.fr order pulled over the REST
API on 2026-09-11 (40 orders, 130 line items), with customer data stripped. Guessing
this mapping was the blocker the plan flagged as highest-leverage; these are the actual
shapes, not an assumption about them.
"""

import pytest

from cbdoo import db, woo
from cbdoo.domain import Status
from cbdoo.gantry import FakeGantry
from cbdoo.service import Config, LineService


# --------------------------------------------------------------------------------------
# Real line-item shapes, verbatim except for customer fields
# --------------------------------------------------------------------------------------

NORMAL = {
    "name": "MOBYDICK - 20 grammes", "sku": "GF4", "quantity": 1,
    "product_id": 135795, "variation_id": 135800,
    "meta_data": [{"key": "pa_quantite", "value": "20-grammes"},
                  {"key": "_reduced_stock", "value": "1"}],
}

EMOJI_PROMO = {
    "name": "&#x1f381; - BIG BUDDHA CHEESE - 2 grammes", "sku": "QP1-2", "quantity": 1,
    "product_id": 452060, "variation_id": 452067,
    "meta_data": [{"key": "_free_gift", "value": "yes"},
                  {"key": "_offre_name_free_gift", "value": "Cadeau 1"},
                  {"key": "pa_quantite", "value": "2-grammes"}],
}

# The 9-of-130 case: a free gift with no variation chosen, so no pa_quantite at all.
# The only gram figure in the whole item is inside French promo prose.
GIFT_NO_VARIATION = {
    "name": "&#x1f381; - SMALL BUD OG (2 grammes achetés = 1 gramme offert ; 15 g max)",
    "sku": "DW-2", "quantity": 1, "product_id": 445562, "variation_id": 0,
    "meta_data": [{"key": "_free_gift", "value": "yes"},
                  {"key": "_rule_name_free_gift", "value": ""}],
}

XL = {
    "name": "BLUE SHERBET - 100 grammes", "sku": "KP6", "quantity": 1,
    "product_id": 215325, "variation_id": 215339,
    "meta_data": [{"key": "pa_quantite", "value": "100-grammes"}],
}

ONE_GRAM = {
    "name": "PINEAPPLE - 1 gramme", "sku": "DO1", "quantity": 2,
    "product_id": 50632, "variation_id": 50646,
    "meta_data": [{"key": "pa_quantite", "value": "1-gramme"}],
}

ACCESSORY = {   # no pa_quantite, no grammes in the name: an oil/gummy/accessory
    "name": "Huile CBD 10% - 10ml", "sku": "OIL-10", "quantity": 1,
    "product_id": 9001, "variation_id": 0, "meta_data": [],
}


# --------------------------------------------------------------------------------------
# Gram parsing
# --------------------------------------------------------------------------------------

@pytest.mark.parametrize("value,grams", [
    ("1-gramme", 1), ("2-grammes", 2), ("4-grammes", 4), ("8-grammes", 8),
    ("10-grammes", 10), ("20-grammes", 20), ("50-grammes", 50), ("100-grammes", 100),
])
def test_every_pa_quantite_value_seen_in_production_parses(value, grams):
    """These eight are the complete set observed across 130 real line items."""
    item = {"name": "X", "meta_data": [{"key": "pa_quantite", "value": value}]}
    assert woo.parse_grams(item) == grams


def test_grams_fall_back_to_the_name_when_the_meta_is_missing():
    assert woo.parse_grams({"name": "MOBYDICK - 20 grammes", "meta_data": []}) == 20


def test_a_gift_with_no_variation_yields_no_gram_size():
    """Must be None, not a guess. '2 grammes achetés = 1 gramme offert' contains two
    different numbers and neither is reliably the weight of the pouch to fill."""
    assert woo.parse_grams(GIFT_NO_VARIATION) is None


def test_promo_prose_is_never_mistaken_for_a_size():
    """The failure that matters: reading '2' out of '2 grammes achetés' and filling a
    2 g pouch for what may be a 1 g gift. Refusing is correct; guessing is not."""
    assert woo.parse_grams({"name": "X (2 grammes achetés = 1 gramme offert)",
                            "meta_data": []}) is None


# --------------------------------------------------------------------------------------
# Variety naming
# --------------------------------------------------------------------------------------

def test_variety_strips_the_gift_emoji_entity_and_the_size_suffix():
    assert woo.clean_variety(EMOJI_PROMO["name"]) == "BIG BUDDHA CHEESE"
    assert woo.clean_variety(NORMAL["name"]) == "MOBYDICK"


def test_variety_strips_promo_parentheticals():
    assert woo.clean_variety(GIFT_NO_VARIATION["name"]) == "SMALL BUD OG"


def test_variety_survives_a_name_with_no_decoration():
    assert woo.clean_variety("SEED WEED - 20 grammes") == "SEED WEED"


# --------------------------------------------------------------------------------------
# Whole-order mapping
# --------------------------------------------------------------------------------------

def test_a_normal_order_maps_to_pouch_lines():
    order = {"id": 453461, "number": "453461", "line_items": [NORMAL, ONE_GRAM]}
    lines = woo.order_to_lines(order)
    assert lines[0] == {"kind": "POUCH", "variety": "MOBYDICK", "format_g": 20,
                        "qty": 1, "sku": "GF4"}
    assert lines[1]["qty"] == 2 and lines[1]["format_g"] == 1


def test_an_accessory_becomes_an_extra_not_a_pouch():
    """Oils and gummies are picked off a shelf and scanned; they are never filled."""
    lines = woo.order_to_lines({"id": 1, "number": "1", "line_items": [ACCESSORY]})
    assert lines == [{"kind": "EXTRA", "sku": "OIL-10", "qty": 1,
                      "variety": "Huile CBD 10% - 10ml"}]


def test_an_undeterminable_gift_is_imported_as_a_pouch_with_no_size():
    """It is a real pouch somebody has to fill, so it must not be dropped. Carrying
    format_g=None makes composition hold it and the shipping gate count it, which is
    the fail-closed direction."""
    lines = woo.order_to_lines({"id": 1, "number": "1", "line_items": [GIFT_NO_VARIATION]})
    assert len(lines) == 1
    assert lines[0]["kind"] == "POUCH" and lines[0]["format_g"] is None


def test_xl_formats_are_kept_as_pouch_lines():
    """50/100/200 g are manual top-up, but they still belong to the order and drive
    the bench's XL reminder."""
    lines = woo.order_to_lines({"id": 1, "number": "1", "line_items": [XL]})
    assert lines[0]["format_g"] == 100 and lines[0]["kind"] == "POUCH"


def test_quantity_is_carried_not_expanded():
    lines = woo.order_to_lines({"id": 1, "number": "1", "line_items": [ONE_GRAM]})
    assert lines[0]["qty"] == 2


def test_order_number_prefers_the_human_number_over_the_internal_id():
    order = {"id": 999999, "number": "453461", "line_items": [NORMAL]}
    assert woo.order_number(order) == "453461"


# --------------------------------------------------------------------------------------
# The hole this work exposed: formats nobody configured, shipping short and silent
# --------------------------------------------------------------------------------------

def svc(tmp_path):
    return LineService(Config(db_path=str(tmp_path / "t.db"),
                              photos_dir=str(tmp_path / "photos"), dry_run=True),
                       printer=lambda z: None, motion=FakeGantry())


def test_a_2g_order_is_reported_held_not_silently_dropped(tmp_path):
    """2 g and 8 g are 20 of 130 real line items and are in neither AUTOMATED_FORMATS
    nor XL_FORMATS. Before this, compose_session matched neither branch: no pouch was
    printed AND nothing was reported."""
    s = svc(tmp_path)
    s.import_order("2001", [{"kind": "POUCH", "variety": "SMALL BUD OG",
                             "format_g": 2, "qty": 1}], carrier="GLS")
    session = s.compose_session()
    assert session["held"], "a 2 g line vanished without being reported"
    assert any("2 g" in r for r in session["held"]["2001"])


def test_an_order_whose_pouch_never_printed_cannot_ship(tmp_path):
    """The short-ship hole. The gate counted rows in `pouches`, so a line that never
    produced a pouch row was invisible to it: the parcel passed the gate missing an
    item nobody was told about."""
    s = svc(tmp_path)
    s.import_order("2002", [{"kind": "POUCH", "variety": "SMALL BUD OG",
                             "format_g": 2, "qty": 1}], carrier="GLS")
    s.compose_session()
    s.save_photo("2002", bytes((0xFF, 0xD8, 0xFF)))
    ok, missing = s.can_ship("2002")
    assert not ok, "gate passed an order whose 2 g pouch was never printed"
    assert any("pouch" in m for m in missing)


def test_a_gift_with_no_size_also_blocks_the_gate(tmp_path):
    s = svc(tmp_path)
    s.import_order("2003", [{"kind": "POUCH", "variety": "SMALL BUD OG",
                             "format_g": None, "qty": 1}], carrier="GLS")
    s.compose_session()
    s.save_photo("2003", bytes((0xFF, 0xD8, 0xFF)))
    ok, missing = s.can_ship("2003")
    assert not ok


def test_an_xl_only_order_still_ships(tmp_path):
    """The guard must not overreach: 50/100 g are never printed by design, and an
    order of nothing but XL has to remain shippable once photographed."""
    s = svc(tmp_path)
    s.import_order("2004", [{"kind": "POUCH", "variety": "BLUE SHERBET",
                             "format_g": 100, "qty": 1}], carrier="GLS")
    s.compose_session()
    s.save_photo("2004", bytes((0xFF, 0xD8, 0xFF)))
    ok, missing = s.can_ship("2004")
    assert ok, f"XL-only order wrongly blocked: {missing}"


def test_a_normal_order_still_ships_when_everything_is_done(tmp_path):
    """Regression guard on the fix itself: the expected-count must not block a
    perfectly good parcel."""
    s = svc(tmp_path)
    s.import_order("2005", [{"kind": "POUCH", "variety": "MOBYDICK",
                             "format_g": 10, "qty": 1}], carrier="GLS")
    sess = s.compose_session()
    qr = sess["queue"][0]["qr"]
    s.verify_print(qr)
    s.record_tare(qr, 6.08)
    s.confirm_fill(qr, 10.0)
    s.double_check(qr, 16.08)
    s.seal(qr)
    s.sort(qr)
    s.save_photo("2005", bytes((0xFF, 0xD8, 0xFF)))
    ok, missing = s.can_ship("2005")
    assert ok, f"complete order wrongly blocked: {missing}"


# --------------------------------------------------------------------------------------
# Sizes the shop sells that the line was never designed around
# --------------------------------------------------------------------------------------
#
# Reading the store's own `pa_quantite` attribute terms on 2026-09-11 returned far more
# sizes than the line knows: 2 g (206 products), 12 g (57), 3 g (45), 8 g (38), 200 g
# (23), 5 g (21), 6 g (20), and a "0,5 gramme" whose slug is "05-gramme".


@pytest.mark.parametrize("slug", ["05-gramme", "05-grammes"])
def test_a_half_gram_slug_is_never_read_as_five_grams(slug):
    """WooCommerce slugifies "0,5 gramme" to "05-gramme". Read naively that is 5: a
    half-gram pouch filled ten times over, and every weight check downstream would
    agree, because they all trust this number."""
    item = {"name": "X", "meta_data": [{"key": "pa_quantite", "value": slug}]}
    assert woo.parse_grams(item) != 5
    assert woo.parse_grams(item) is None


@pytest.mark.parametrize("name", ["SMALL BUD - 0,5 gramme", "SMALL BUD - 2.5 grammes"])
def test_a_decimal_size_in_a_name_is_refused_not_rounded(name):
    assert woo.parse_grams({"name": name, "meta_data": []}) is None


@pytest.mark.parametrize("grams", [2, 3, 5, 6, 7, 8, 11, 12, 14, 15, 16, 40, 80])
def test_unconfigured_sizes_import_and_are_held_rather_than_dropped(grams, tmp_path):
    """None of these run on the line today. Every one of them still has to reach the
    database and be named in `held`, because the alternative is what used to happen:
    the pouch was never printed, never mentioned, and the parcel shipped short."""
    s = svc(tmp_path)
    s.import_order(f"3{grams:03d}", [{"kind": "POUCH", "variety": "X",
                                      "format_g": grams, "qty": 1}], carrier="GLS")
    session = s.compose_session()
    assert any(f"{grams} g" in r for r in session["held"][f"3{grams:03d}"])


def test_the_sizes_that_do_run_are_unaffected(tmp_path):
    s = svc(tmp_path)
    s.import_order("3999", [{"kind": "POUCH", "variety": "X", "format_g": 10, "qty": 1}],
                   carrier="GLS")
    session = s.compose_session()
    assert session["pouches"] == 1 and not session["held"]


# --------------------------------------------------------------------------------------
# What the tablet must show the worker
# --------------------------------------------------------------------------------------


def test_every_bag_the_order_calls_for_is_on_the_checklist(tmp_path):
    """The dangerous parcel is the one that LOOKS complete.

    A 2 g line never becomes a pouch row, because no part of the automated line is
    built. The checklist is therefore the ORDER, not the line's output: both bags are
    listed, both have to be ticked, and the gate refuses until they are.
    """
    s = svc(tmp_path)
    s.import_order("4001", [
        {"kind": "POUCH", "variety": "MOBYDICK", "format_g": 10, "qty": 1},
        {"kind": "POUCH", "variety": "SMALL BUD OG", "format_g": 2, "qty": 1},
    ], carrier="GLS")
    sess = s.compose_session()
    qr = sess["queue"][0]["qr"]
    s.verify_print(qr); s.record_tare(qr, 6.08)
    s.confirm_fill(qr, 10.0); s.double_check(qr, 16.08); s.seal(qr)
    bin_id = s.sort(qr)["bin_id"]

    p = s.parcel(bin_id)
    listed = {(x["variety"], x["format_g"]): x for x in p["pouches"]}
    assert ("SMALL BUD OG", 2) in listed, "the 2 g bag is not on the checklist"
    assert listed[("MOBYDICK", 10)]["picked"] is True, "the gantry drop ticks its line"
    assert listed[("SMALL BUD OG", 2)]["picked"] is False
    assert p["can_ship"] is False
    assert "1 pouch(es) not in the bin" in p["missing"]

    # The worker puts the 2 g bag in by hand and ticks it off.
    s.pick_line(listed[("SMALL BUD OG", 2)]["line_id"])
    assert s.parcel(bin_id)["counts"] == {
        "pouches_done": 2, "pouches_expected": 2, "extras_done": 0, "extras_total": 0}


def test_a_bag_whose_size_could_not_be_read_is_flagged(tmp_path):
    """Every bag is hand-prepared, so "the line cannot run this size" is not a warning.
    Not knowing how many grams to put in one still is."""
    s = svc(tmp_path)
    s.import_order("4003", [
        {"kind": "POUCH", "variety": "CADEAU", "format_g": None, "qty": 1},
    ], carrier="GLS")
    s.compose_session()
    bin_id = s.conn.execute(
        "SELECT bin_id FROM bins WHERE order_no='4003'").fetchone()["bin_id"]
    held = s.parcel(bin_id)["held"]
    assert held and held[0]["variety"] == "CADEAU"
    assert "inconnue" in held[0]["why"]


def test_the_tablet_gets_a_tally_it_can_show_before_reading_any_list(tmp_path):
    s = svc(tmp_path)
    s.import_order("4002", [
        {"kind": "POUCH", "variety": "MOBYDICK", "format_g": 10, "qty": 2},
        {"kind": "EXTRA", "sku": "sticker"},
    ], carrier="GLS")
    sess = s.compose_session()
    for q in [x["qr"] for x in sess["queue"]]:
        s.verify_print(q); s.record_tare(q, 6.08)
        s.confirm_fill(q, 10.0); s.double_check(q, 16.08); s.seal(q)
        bin_id = s.sort(q)["bin_id"]
    c = s.parcel(bin_id)["counts"]
    assert c["pouches_done"] == 2 and c["pouches_expected"] == 2
    assert c["extras_done"] == 0 and c["extras_total"] == 1


def test_a_clean_parcel_shows_nothing_held(tmp_path):
    s = svc(tmp_path)
    s.import_order("4003", [{"kind": "POUCH", "variety": "MOBYDICK",
                             "format_g": 10, "qty": 1}], carrier="GLS")
    sess = s.compose_session()
    qr = sess["queue"][0]["qr"]
    s.verify_print(qr); s.record_tare(qr, 6.08)
    s.confirm_fill(qr, 10.0); s.double_check(qr, 16.08); s.seal(qr)
    bin_id = s.sort(qr)["bin_id"]
    assert s.parcel(bin_id)["held"] == []


# --------------------------------------------------------------------------------------
# Carrier labels: read the one WordPress already has, never book a second parcel
# --------------------------------------------------------------------------------------


def test_a_zpl_label_comes_back_ready_to_spool(monkeypatch):
    from cbdoo import carrier
    c = carrier.CarrierLabels("https://shop.test", "tok")
    monkeypatch.setattr(c, "fetch", lambda o: (b"^XA^FDCOLISSIMO^FS^XZ", "text/plain"))
    assert "COLISSIMO" in c.zpl_for("453451")


def test_a_pdf_label_is_refused_with_the_fix_named(monkeypatch):
    """Rasterising it would put a picture of a barcode on a thermal printer, which
    scans badly at the depot. The fix is a plugin setting, not a converter."""
    from cbdoo import carrier
    c = carrier.CarrierLabels("https://shop.test", "tok")
    monkeypatch.setattr(c, "fetch", lambda o: (b"%PDF-1.4 ...", "application/pdf"))
    with pytest.raises(carrier.LabelUnavailable, match="ZPL"):
        c.zpl_for("453451")


def test_an_empty_or_unknown_response_is_refused(monkeypatch):
    from cbdoo import carrier
    c = carrier.CarrierLabels("https://shop.test", "tok")
    monkeypatch.setattr(c, "fetch", lambda o: (b"", "text/plain"))
    with pytest.raises(carrier.LabelUnavailable):
        c.zpl_for("1")
    monkeypatch.setattr(c, "fetch", lambda o: (b"<html>nope</html>", "text/html"))
    with pytest.raises(carrier.LabelUnavailable, match="unrecognised"):
        c.zpl_for("1")


def test_a_shop_that_cannot_be_reached_is_a_label_problem_not_a_crash(monkeypatch):
    """The bench must keep working: the operator labels by hand, as today."""
    from cbdoo import carrier
    c = carrier.CarrierLabels("http://127.0.0.1:1", "tok", timeout=0.2)
    with pytest.raises(carrier.LabelUnavailable):
        c.zpl_for("453451")


def test_not_configured_is_a_normal_state(monkeypatch):
    from cbdoo import carrier
    monkeypatch.delenv("CBDOO_LABEL_TOKEN", raising=False)
    monkeypatch.delenv("CBDOO_WOO_URL", raising=False)
    assert carrier.from_env() is None


def test_the_endpoint_url_only_ever_reads(monkeypatch):
    """A guard on intent: this client must not grow a booking call. Two labels for one
    order means two shipments billed."""
    import inspect
    from cbdoo import carrier
    src = inspect.getsource(carrier)
    for forbidden in ("method=\"POST\"", "method='POST'", "data=", "urlopen(req"):
        assert forbidden not in src, f"carrier.py must not write to the shop: {forbidden}"
