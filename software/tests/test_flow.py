"""End-to-end station flow against fake hardware — the tests that matter most.

These encode the safety rules the line exists to enforce. If any of them start passing
by accident (e.g. someone loosens a tolerance), a customer gets shorted or a parcel
ships incomplete.
"""

import pytest

from cbdoo import db
from cbdoo.domain import Status
from cbdoo.gantry import FakeGantry
from cbdoo.service import Config, LineService, StationError


#: JPEG SOI and nothing else. `save_photo` checks the magic bytes, not the pixels.
STUB_JPEG = bytes((0xFF, 0xD8, 0xFF))


@pytest.fixture
def svc(tmp_path):
    return LineService(
        Config(db_path=str(tmp_path / "t.db"),
               photos_dir=str(tmp_path / "photos"), dry_run=True),
        printer=lambda z: None,
        motion=FakeGantry(),
    )


def photographed(svc, order_no="10001"):
    """The pedal press. Every parcel needs one before it can ship."""
    svc.save_photo(order_no, STUB_JPEG)


def one_order(svc, order_no="10001", variety="Mobydick", fmt=10, qty=1, extras=0):
    lines = [{"kind": "POUCH", "variety": variety, "format_g": fmt, "qty": qty}]
    lines += [{"kind": "EXTRA", "sku": f"extra-{i}"} for i in range(extras)]
    svc.import_order(order_no, lines, carrier="GLS")
    return svc.compose_session()


def happy_path(svc, qr, fmt=10, tare=6.08):
    svc.verify_print(qr)
    svc.record_tare(qr, tare)
    svc.confirm_fill(qr, float(fmt))
    svc.double_check(qr, round(tare + fmt, 2))
    svc.seal(qr)
    return svc.sort(qr)


# -- the happy path --------------------------------------------------------------------

def test_full_pouch_lifecycle(svc):
    s = one_order(svc)
    qr = s["queue"][0]["qr"]
    out = happy_path(svc, qr)
    assert out["bin_id"] == "A1"
    assert db.get_pouch(svc.conn, qr)["status"] == Status.SORTED.value

    info = svc.open_bin("A1")
    photographed(svc, info["order_no"])
    svc.complete_order(info["order_no"])
    assert db.get_pouch(svc.conn, qr)["status"] == Status.SHIPPED.value


def test_every_step_is_in_the_event_log(svc):
    s = one_order(svc)
    qr = s["queue"][0]["qr"]
    happy_path(svc, qr)
    events = [r["event"] for r in svc.conn.execute(
        "SELECT event FROM events WHERE qr=? ORDER BY id", (qr,))]
    for expected in ("PRINTED", "TARE", "FILLED", "WEIGHED_OK", "SEALED", "SORTED"):
        assert expected in events, f"{expected} missing from traceability log"


# -- the refusals ----------------------------------------------------------------------

def test_unknown_qr_at_the_double_check_is_ejected_not_crashed(svc):
    one_order(svc)
    with pytest.raises(StationError, match="reject bin"):
        svc.double_check("CB-99999-1", 16.08)


def test_pouch_without_a_tare_cannot_be_double_checked(svc):
    s = one_order(svc)
    qr = s["queue"][0]["qr"]
    svc.verify_print(qr)
    svc.conn.execute("UPDATE pouches SET status=? WHERE qr=?", (Status.FILLED.value, qr))
    svc.conn.commit()
    with pytest.raises(StationError, match="no recorded tare"):
        svc.double_check(qr, 16.08)


def test_wrong_pouch_on_the_scale_is_caught_at_taring(svc):
    s = one_order(svc, fmt=10)
    qr = s["queue"][0]["qr"]
    svc.verify_print(qr)
    with pytest.raises(StationError, match="wrong pouch"):
        svc.record_tare(qr, 8.23)     # that is a 20 g pouch


def test_1g_format_is_held_at_composition_not_after_printing(svc):
    """No 30-bag tare sample exists for 1 g, so it must never reach a label.

    Earlier this format was queued, printed, and only failed at the tare step: a wasted
    label plus an order stalled with no recovery path.
    """
    s = one_order(svc, fmt=1)
    assert s["queue"] == []
    assert "10001" in s["held"]
    assert "no tare sample" in s["held"]["10001"][0]


def test_a_1g_pouch_printed_before_the_hold_refuses_readably(svc):
    """Defence in depth: if one slipped through, the operator gets a message, not a 500."""
    svc.import_order("10009", [{"kind": "POUCH", "variety": "M", "format_g": 4, "qty": 1}])
    svc.compose_session()
    qr = svc.conn.execute("SELECT qr FROM pouches").fetchone()["qr"]
    svc.conn.execute("UPDATE pouches SET format_g=1 WHERE qr=?", (qr,))
    svc.conn.commit()
    svc.verify_print(qr)
    with pytest.raises(StationError, match="tare sample"):
        svc.record_tare(qr, 2.5)


def test_underweight_pouch_cannot_be_validated_at_filling(svc):
    s = one_order(svc)
    qr = s["queue"][0]["qr"]
    svc.verify_print(qr)
    svc.record_tare(qr, 6.08)
    with pytest.raises(StationError, match="TOPUP|UNDER"):
        svc.confirm_fill(qr, 9.5)


def test_underweight_pouch_is_ejected_at_the_double_check(svc):
    """The station's whole reason to exist: catching a fill error the operator missed."""
    s = one_order(svc)
    qr = s["queue"][0]["qr"]
    svc.verify_print(qr)
    svc.record_tare(qr, 6.08)
    svc.confirm_fill(qr, 10.0)
    out = svc.double_check(qr, 15.50)      # 0.58 g short of 6.08 + 10.00
    assert out["pass"] is False
    assert out["action"] == "EJECT"
    assert db.get_pouch(svc.conn, qr)["status"] == Status.WEIGHED_REJECT.value


def test_rejected_pouch_can_be_reworked_and_pass(svc):
    s = one_order(svc)
    qr = s["queue"][0]["qr"]
    svc.verify_print(qr)
    svc.record_tare(qr, 6.08)
    svc.confirm_fill(qr, 10.0)
    svc.double_check(qr, 15.50)
    svc.confirm_fill(qr, 10.0)             # topped up and re-validated
    assert svc.double_check(qr, 16.08)["pass"] is True


def test_reprint_of_a_shipped_order_is_a_misprint(svc):
    s = one_order(svc)
    qr = s["queue"][0]["qr"]
    happy_path(svc, qr)
    photographed(svc)
    svc.complete_order("10001")
    with pytest.raises(StationError, match="already"):
        svc.verify_print(qr)


def test_gantry_timeout_does_not_falsely_mark_a_pouch_sorted(tmp_path):
    """Found by running the service with no gantry on the network.

    A motion failure must leave the pouch SEALED, not SORTED. A false SORTED would let
    the shipping gate pass a parcel whose pouch is still in the bucket.
    """
    class DeadGantry:
        def send(self, gcode):
            raise TimeoutError("timed out")

    svc = LineService(Config(db_path=str(tmp_path / "g.db"),
                             photos_dir=str(tmp_path / "photos"), dry_run=False),
                      printer=lambda z: None, motion=DeadGantry())
    one_order(svc)
    qr = svc.conn.execute("SELECT qr FROM pouches").fetchone()["qr"]
    svc.verify_print(qr)
    svc.record_tare(qr, 6.08)
    svc.confirm_fill(qr, 10.0)
    svc.double_check(qr, 16.08)
    svc.seal(qr)

    with pytest.raises(StationError, match="rework bin"):
        svc.sort(qr)
    assert db.get_pouch(svc.conn, qr)["status"] == Status.SEALED.value
    assert not svc.can_ship("10001")[0]
    assert "MOTION_FAILED" in {r["event"] for r in
                               svc.conn.execute("SELECT event FROM events WHERE qr=?", (qr,))}


# -- the shipping gate -----------------------------------------------------------------

def test_parcel_with_a_missing_pouch_cannot_ship(svc):
    one_order(svc, qty=2)
    qrs = [r["qr"] for r in svc.conn.execute("SELECT qr FROM pouches")]
    happy_path(svc, qrs[0])
    ok, missing = svc.can_ship("10001")
    assert not ok and "pouch" in missing[0]
    with pytest.raises(StationError, match="Incomplete"):
        svc.complete_order("10001")


def test_parcel_with_an_unscanned_extra_cannot_ship(svc):
    one_order(svc, extras=1)
    qr = svc.conn.execute("SELECT qr FROM pouches").fetchone()["qr"]
    happy_path(svc, qr)
    photographed(svc)
    with pytest.raises(StationError, match="extra"):
        svc.complete_order("10001")

    info = svc.open_bin("A1")
    svc.pick_line(info["extras"][0]["id"])
    assert svc.complete_order("10001")["status"] == "SHIPPED"


def test_shipping_table_reminds_the_operator_about_xl_formats(svc):
    svc.import_order("10002", [
        {"kind": "POUCH", "variety": "Gelato", "format_g": 10, "qty": 1},
        {"kind": "POUCH", "variety": "Gelato", "format_g": 100, "qty": 1},
    ], carrier="GLS")
    svc.compose_session()
    qr = svc.conn.execute("SELECT qr FROM pouches").fetchone()["qr"]
    happy_path(svc, qr)
    info = svc.open_bin(svc.conn.execute(
        "SELECT bin_id FROM bins WHERE order_no='10002'").fetchone()["bin_id"])
    assert any("100 g" in r and "XL" in r for r in info["xl_reminders"])


def test_xl_pouches_never_enter_the_automated_queue(svc):
    svc.import_order("10003", [
        {"kind": "POUCH", "variety": "Gelato", "format_g": 100, "qty": 2}], carrier="GLS")
    s = svc.compose_session()
    assert s["queue"] == []


# -- session composition ---------------------------------------------------------------

def test_bins_are_not_stolen_from_a_wave_in_progress(svc):
    one_order(svc, "A")
    first = svc.conn.execute("SELECT bin_id FROM bins WHERE order_no='A'").fetchone()["bin_id"]
    svc.import_order("B", [{"kind": "POUCH", "variety": "X", "format_g": 4, "qty": 1}])
    svc.compose_session()
    assert svc.conn.execute(
        "SELECT order_no FROM bins WHERE bin_id=?", (first,)).fetchone()["order_no"] == "A"


def test_only_orders_with_a_bin_get_printed(svc):
    """Printing a label the gantry cannot deliver just manufactures rework."""
    for i in range(120):
        svc.import_order(str(i), [{"kind": "POUCH", "variety": "X", "format_g": 4, "qty": 1}])
    s = svc.compose_session()
    assert len(s["queue"]) == 110          # the matrix, not the order book
    assert len(s["unplaced"]) == 10


def test_duplicate_webhook_does_not_duplicate_pouches(svc):
    lines = [{"kind": "POUCH", "variety": "X", "format_g": 4, "qty": 1}]
    svc.import_order("D1", lines)
    svc.import_order("D1", lines)          # WooCommerce fires order.updated repeatedly
    svc.compose_session()
    assert svc.conn.execute("SELECT COUNT(*) c FROM pouches").fetchone()["c"] == 1


# -- the doypack QR is the ORDER, not the pouch ------------------------------------
#
# Corrected 2026-09-11 from how CBDOO actually works. The existing Google Sheet
# process prints a sticker per doypack from an order export, and every doypack of one
# order carries the same code, because the sticker's job is to say which order the bag
# belongs to. The bench therefore has to open a parcel from either the bin's own label
# or any bag sitting in it.


def test_bench_opens_a_parcel_from_the_bin_label_or_the_order_number(svc):
    session = one_order(svc, "7300", qty=1)       # one_order composes already
    qr = session["queue"][0]["qr"]
    svc.verify_print(qr); svc.record_tare(qr, 6.08)
    svc.confirm_fill(qr, 10.0); svc.double_check(qr, 16.08)
    svc.seal(qr)
    bin_id = svc.sort(qr)["bin_id"]

    by_bin = svc.open_bin(bin_id)
    by_order = svc.open_bin("7300")          # what the doypack sticker carries
    assert by_bin["order_no"] == by_order["order_no"] == "7300"
    assert by_bin["bin_id"] == by_order["bin_id"] == bin_id


def test_an_unknown_scan_says_which_kind_of_code_it_wanted(svc):
    with pytest.raises(StationError, match="neither a bin nor an order"):
        svc.open_bin("NOPE-123")


def test_an_order_with_no_bin_yet_is_refused_readably(svc):
    """Scanning a sticker for an order that was never composed must explain itself,
    not look like a broken scanner."""
    # imported but deliberately NOT composed, so it has no bin
    svc.import_order("7301", [{"kind": "POUCH", "variety": "Mobydick",
                               "format_g": 10, "qty": 1}], carrier="GLS")
    with pytest.raises(StationError, match="no bin yet"):
        svc.open_bin("7301")


# -- the carrier label ---------------------------------------------------------------
#
# It prints on the bin scan, not at the gate: it is a piece of paper that commits
# nothing (EXPEDITION_TABLE.md). Until a carrier account exists a marked placeholder
# prints, so the physical cycle can be practised without inventing a tracking number.


def _ready_bin(svc, order_no):
    session = one_order(svc, order_no, qty=1)
    qr = session["queue"][0]["qr"]
    svc.verify_print(qr); svc.record_tare(qr, 6.08)
    svc.confirm_fill(qr, 10.0); svc.double_check(qr, 16.08); svc.seal(qr)
    return svc.sort(qr)["bin_id"]


def test_the_placeholder_says_in_words_that_it_is_not_a_shipping_label():
    """It will sit on a busy table next to real ones. Nobody may mistake it."""
    from cbdoo import zpl
    z = zpl.build_carrier_placeholder("453451", "A14", "Colissimo")
    assert "PAS D'ETIQUETTE" in z and "TRANSPORTEUR" in z
    assert "ne vaut pas envoi" in z
    assert "453451" in z and "A14" in z


def test_the_placeholder_invents_no_tracking_number():
    """A label carrying a number no carrier issued is a parcel that does not move."""
    from cbdoo import zpl
    z = zpl.build_carrier_placeholder("453451", "A14", "Colissimo")
    assert "^BC" not in z and "^B3" not in z, "no shipping barcode may be forged"


def test_the_label_prints_when_the_bin_is_scanned(tmp_path):
    printed = []
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=lambda z: printed.append(z), motion=FakeGantry())
    bin_id = _ready_bin(s, "7400")
    printed.clear()
    s.open_bin(bin_id)
    assert printed and "PAS D'ETIQUETTE" in printed[0]


def test_a_real_carrier_source_replaces_the_placeholder(tmp_path):
    """What the account being live looks like: hand it the carrier's own bytes."""
    printed = []
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=lambda z: printed.append(z), motion=FakeGantry())
    bin_id = _ready_bin(s, "7401")
    s.carrier_label_source = lambda order_no: f"^XA^FDCOLISSIMO {order_no}^FS^XZ"
    printed.clear()
    s.open_bin(bin_id)
    assert "COLISSIMO 7401" in printed[0]
    assert "PAS D'ETIQUETTE" not in printed[0]


def test_a_dead_printer_does_not_stop_the_operator_packing(tmp_path):
    """The gate protects correctness, not this. A parcel can be labelled by hand."""
    def dead(_z):
        raise OSError("printer unreachable")
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=dead, motion=FakeGantry())
    bin_id = _ready_bin(s, "7402")
    parcel = s.open_bin(bin_id)          # must not raise
    assert parcel["order_no"] == "7402"


# --- what kind of paper came out --------------------------------------------------
# Added after asking "is the shipping label the real one". The bench cannot answer that
# by looking: a placeholder and a Colissimo label are both white rectangles at arm's
# length. So the answer has to travel with the parcel payload.

def test_the_tablet_is_told_when_the_label_is_real(tmp_path):
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=lambda z: None, motion=FakeGantry())
    bin_id = _ready_bin(s, "7410")
    s.carrier_label_source = lambda order_no: f"^XA^FDCOLISSIMO {order_no}^FS^XZ"
    assert s.open_bin(bin_id)["label"] == {"kind": "carrier", "reason": None}


def test_the_tablet_is_told_when_it_is_only_a_placeholder(tmp_path):
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=lambda z: None, motion=FakeGantry())
    parcel = s.open_bin(_ready_bin(s, "7411"))
    assert parcel["label"]["kind"] == "placeholder"


def test_a_failed_fetch_still_prints_paper_and_says_why(tmp_path):
    """The dangerous case: the account IS live, so the operator expects a real label.
    Printing nothing leaves him with a parcel, no paper and no explanation."""
    from cbdoo.carrier import LabelUnavailable
    printed = []
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=lambda z: printed.append(z), motion=FakeGantry())
    bin_id = _ready_bin(s, "7412")

    def boom(_order):
        raise LabelUnavailable("came back as PDF. Set the plugin's format to ZPL.")

    s.carrier_label_source = boom
    printed.clear()
    parcel = s.open_bin(bin_id)                       # must not raise
    assert printed, "a failed fetch must still put paper in the operator's hand"
    assert "PAS D'ETIQUETTE" in printed[0]
    assert "ZPL" in printed[0], "the reason belongs on the paper, not only in a log"
    assert parcel["label"]["kind"] == "placeholder"
    assert "PDF" in parcel["label"]["reason"]


def test_a_dead_printer_is_reported_as_no_label(tmp_path):
    def dead(_z):
        raise OSError("printer unreachable")
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=dead, motion=FakeGantry())
    parcel = s.open_bin(_ready_bin(s, "7413"))
    assert parcel["label"]["kind"] == "none"


def test_the_label_state_does_not_leak_from_the_previous_bin(tmp_path):
    """parcel() used to be built before the label printed, so the payload carried the
    PREVIOUS scan's state: a real label on bin one made bin two look fine too."""
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=lambda z: None, motion=FakeGantry())
    first = _ready_bin(s, "7414")
    second = _ready_bin(s, "7415")
    s.carrier_label_source = lambda order_no: "^XA^FDREAL^FS^XZ"
    assert s.open_bin(first)["label"]["kind"] == "carrier"
    s.carrier_label_source = None
    assert s.open_bin(second)["label"]["kind"] == "placeholder"


def test_a_reason_cannot_break_the_zpl_it_is_printed_on():
    from cbdoo import zpl
    z = zpl.build_carrier_placeholder("453451", "A14", "Colissimo",
                                      reason="bad ^FS ~DG " + chr(92) + " token" + chr(10) + "second line")
    assert "^FS ~DG" not in z, "control characters would end the field early"
    assert z.count("^XA") == 1 and z.count("^XZ") == 1


# --- the world that actually exists: no automation, humans fill the bins ----------
# Stated 2026-09-11: no part of the automated line is built, work starts at the
# expedition table, and the bins are not filled by the gantry. Before this the gate
# counted SORTED pouches, which only the gantry can produce, so it refused every parcel
# and the bench could not ship at all.

def test_a_hand_filled_bin_can_ship_with_no_automation_at_all(tmp_path):
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=lambda z: None, motion=FakeGantry())
    s.import_order("8001", [
        {"kind": "POUCH", "variety": "Mobydick", "format_g": 2, "qty": 1},
        {"kind": "POUCH", "variety": "Gorilla", "format_g": 10, "qty": 2},
        {"kind": "EXTRA", "sku": "huile-10"},
    ], carrier="Colissimo")
    s.compose_session()                       # assigns the bin; nothing else runs
    bin_id = s.conn.execute(
        "SELECT bin_id FROM bins WHERE order_no='8001'").fetchone()["bin_id"]

    parcel = s.open_bin(bin_id)
    assert parcel["counts"]["pouches_expected"] == 3, "qty must count, not line count"
    assert parcel["can_ship"] is False

    for line in parcel["pouches"]:
        s.pick_line(line["line_id"])
    for extra in parcel["extras"]:
        s.pick_line(extra["id"])
    s.photo_path("8001").parent.mkdir(parents=True, exist_ok=True)
    s.photo_path("8001").write_bytes(bytes((0xFF, 0xD8, 0xFF)) + b"jpeg")

    assert s.complete_order("8001")["status"] == "SHIPPED"


def test_the_gate_still_refuses_a_bag_nobody_ticked(tmp_path):
    """The station's whole reason to exist. Ticking stays per line, so one bag left
    unaccounted for has to block the parcel."""
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=lambda z: None, motion=FakeGantry())
    s.import_order("8002", [
        {"kind": "POUCH", "variety": "Mobydick", "format_g": 2, "qty": 1},
        {"kind": "POUCH", "variety": "Gorilla", "format_g": 10, "qty": 1},
    ], carrier="Colissimo")
    s.compose_session()
    bin_id = s.conn.execute(
        "SELECT bin_id FROM bins WHERE order_no='8002'").fetchone()["bin_id"]
    parcel = s.open_bin(bin_id)
    s.pick_line(parcel["pouches"][0]["line_id"])          # only one of the two
    s.photo_path("8002").parent.mkdir(parents=True, exist_ok=True)
    s.photo_path("8002").write_bytes(bytes((0xFF, 0xD8, 0xFF)) + b"jpeg")

    ok, missing = s.can_ship("8002")
    assert ok is False
    assert "1 pouch(es) not in the bin" in missing
    with pytest.raises(StationError):
        s.complete_order("8002")


def test_an_xl_bag_is_not_counted_by_the_gate(tmp_path):
    """50/100/200 g never reach the bin matrix. They get their own reminder, and the
    gate must not wait for a tick that has nowhere to come from."""
    s = LineService(Config(db_path=str(tmp_path / "t.db"),
                           photos_dir=str(tmp_path / "p"), dry_run=False),
                    printer=lambda z: None, motion=FakeGantry())
    s.import_order("8003", [
        {"kind": "POUCH", "variety": "Mobydick", "format_g": 100, "qty": 1},
        {"kind": "POUCH", "variety": "Gorilla", "format_g": 10, "qty": 1},
    ], carrier="Colissimo")
    s.compose_session()
    bin_id = s.conn.execute(
        "SELECT bin_id FROM bins WHERE order_no='8003'").fetchone()["bin_id"]
    parcel = s.open_bin(bin_id)
    assert parcel["counts"]["pouches_expected"] == 1
    assert parcel["xl_reminders"], "the 100 g bag must still be shown"
