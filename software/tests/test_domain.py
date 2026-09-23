import pytest

from cbdoo.domain import (
    DEFAULT_MATRIX,
    IllegalTransition,
    MatrixSpec,
    MissingTareSample,
    PouchSpec,
    Status,
    Verdict,
    allocate_bins,
    bin_id,
    bin_position,
    bin_state,
    BinState,
    build_print_queue,
    check_transition,
    double_check,
    make_qr,
    parse_qr,
    run_boundaries,
    tare_stats,
    verdict,
)


# -- weight verdicts -------------------------------------------------------------------

@pytest.mark.parametrize("net,expected", [
    (10.00, Verdict.OK),
    (10.02, Verdict.OK),
    (9.98,  Verdict.OK),      # inside measurement noise
    (9.90,  Verdict.TOPUP),   # short, but a bud will fix it
    (9.60,  Verdict.TOPUP),
    (9.20,  Verdict.UNDER),   # genuinely short
    (10.40, Verdict.OVER),
])
def test_verdict_bands(net, expected):
    assert verdict(net, 10.0) is expected


def test_customer_is_never_shorted_beyond_noise():
    """The band is asymmetric on purpose — 0.1 g under is not OK, 0.1 g over is."""
    assert verdict(9.90, 10.0) is not Verdict.OK
    assert verdict(10.10, 10.0) is Verdict.OK


def test_double_check_uses_this_pouchs_own_tare():
    """A pouch 0.31 g heavier than average (the measured 50 g worst case) still passes
    when checked against its own tare — the whole 0.01 g vs 0.001 g argument."""
    heavy_tare = 13.610 + 0.31
    v, net = double_check(gross_g=heavy_tare + 50.0, pouch_tare_g=heavy_tare,
                          target_g=50.0)
    assert v is Verdict.OK
    assert net == pytest.approx(50.0, abs=0.01)


def test_filling_against_the_average_tare_shorts_the_customer():
    """The failure per-bag taring removes.

    Fill a heavy bag while subtracting the format *average*: the operator stops when the
    display reads 50.00, but 0.31 g of that was bag, not product. Re-weighed honestly
    the pouch is short — the exact thing Lukas wanted a 0.001 g scale to fix, which a
    finer scale would not have caught, because the scale was never the error source.
    """
    heavy_tare = 13.610 + 0.31
    gross_when_display_reads_target = 13.610 + 50.0      # operator's stopping point
    v, real_net = double_check(gross_when_display_reads_target, heavy_tare, 50.0)
    assert real_net == pytest.approx(49.69, abs=0.01)
    assert v is Verdict.TOPUP                            # caught, but only downstream


# -- tare ------------------------------------------------------------------------------

def test_tare_stats_present_for_sampled_formats():
    assert tare_stats(20).mean_g == pytest.approx(8.228)


def test_missing_1g_tare_raises_instead_of_guessing():
    with pytest.raises(MissingTareSample):
        tare_stats(1)


def test_wrong_pouch_on_the_scale_is_implausible():
    assert tare_stats(4).plausible(3.67)
    assert not tare_stats(4).plausible(8.23)   # a 20 g pouch on the 4 g scale


# -- state machine ---------------------------------------------------------------------

def test_cannot_seal_without_weighing():
    with pytest.raises(IllegalTransition):
        check_transition(Status.FILLED, Status.SEALED)


def test_cannot_ship_without_sorting():
    with pytest.raises(IllegalTransition):
        check_transition(Status.SEALED, Status.SHIPPED)


def test_reject_can_go_back_to_filling():
    check_transition(Status.WEIGHED_REJECT, Status.FILLED)


def test_terminal_states_are_terminal():
    for s in (Status.SHIPPED, Status.MISPRINT, Status.REJECTED):
        with pytest.raises(IllegalTransition):
            check_transition(s, Status.FILLED)


# -- QR --------------------------------------------------------------------------------

def test_qr_roundtrip():
    assert parse_qr(make_qr("10042", 3)) == ("10042", 3)


def test_foreign_barcode_rejected():
    with pytest.raises(ValueError):
        parse_qr("3760123456789")


# -- print queue -----------------------------------------------------------------------

def test_queue_groups_by_variety_then_weight():
    specs = [
        PouchSpec("1", 1, "Mobydick", 20),
        PouchSpec("2", 1, "Amnesia", 10),
        PouchSpec("3", 1, "Mobydick", 4),
        PouchSpec("4", 1, "Amnesia", 4),
    ]
    q = build_print_queue(specs)
    assert [(p.variety, p.format_g) for p in q] == [
        ("Amnesia", 4), ("Amnesia", 10), ("Mobydick", 4), ("Mobydick", 20)]


def test_run_boundaries_are_where_block1_paddle_moves():
    q = build_print_queue([
        PouchSpec("1", 1, "Amnesia", 4), PouchSpec("2", 1, "Amnesia", 4),
        PouchSpec("3", 1, "Amnesia", 10), PouchSpec("4", 1, "Gelato", 10),
    ])
    assert run_boundaries(q) == [2, 3]


# -- bins ------------------------------------------------------------------------------

def test_bin_ids_and_positions():
    assert bin_id(0, 0) == "A01"
    assert bin_id(1, 0) == "A11"
    assert bin_id(4, 7) == "A48", "shelf A ends at A48, as written on the bins"
    assert bin_id(5, 2) == "B03"
    assert bin_position(1, 2) == (414.0, 200.0)


def test_small_orders_get_front_rows():
    orders = [("big", [20] * 12), ("small", [4])]
    allocs, _ = allocate_bins(orders)
    by = {a.order_no: a for a in allocs}
    assert by["small"].bins[0][0] <= by["big"].bins[0][0]


def test_multi_bin_order_stays_on_one_row():
    orders = [("huge", [20] * 24)]          # 6 bins: one level holds 8
    allocs, _ = allocate_bins(orders)
    rows = {r for r, _ in allocs[0].bins}
    assert len(rows) == 1


def test_occupied_bins_are_never_reassigned():
    occupied = frozenset({(0, 0), (0, 1)})
    allocs, _ = allocate_bins([("x", [4])], occupied=occupied)
    assert allocs[0].bins[0] not in occupied


def test_matrix_smaller_than_monday_peak_reports_a_backlog():
    """Shelf A holds 40 bins, 130 one-pouch orders: 90 must wait, not vanish."""
    orders = [(str(i), [4]) for i in range(130)]
    allocs, unplaced = allocate_bins(orders, MatrixSpec())
    assert len(unplaced) == 130 - DEFAULT_MATRIX.count
    assert len([a for a in allocs if a.bins]) == DEFAULT_MATRIX.count


def test_xl_only_order_takes_no_matrix_bin():
    allocs, _ = allocate_bins([("xl", [100])])
    assert allocs[0].bins == []
    assert allocs[0].xl_items == 1


def test_bin_state_waits_for_manual_xl_topup():
    assert bin_state(2, 2, xl_pending=1) is BinState.AWAITING_XL
    assert bin_state(2, 2, xl_pending=0) is BinState.COMPLETE
    assert bin_state(1, 2, xl_pending=0) is BinState.FILLING
