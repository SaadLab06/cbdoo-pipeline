import pytest

from cbdoo.scales import (
    PROTOCOLS,
    SAMPLES,
    FakeScale,
    StableLatch,
    Reading,
    parse,
    parse_generic,
)


@pytest.mark.parametrize("proto", sorted(SAMPLES))
def test_every_sample_line_parses(proto):
    for line in SAMPLES[proto]:
        r = parse(proto, line)
        assert r is not None, f"{proto} failed on {line!r}"


def test_kern_stability_flag():
    assert parse("kern", "S S      3.67 g").stable
    assert not parse("kern", "S D      3.71 g").stable
    assert parse("kern", "S S      3.67 g").grams == pytest.approx(3.67)


def test_radwag_question_mark_means_unstable():
    assert parse("radwag", "   8.228 g").stable
    assert not parse("radwag", "?  8.190 g").stable


def test_gg_csv():
    r = parse("gg", "ST,GS,+   6.079 g")
    assert r.stable and r.grams == pytest.approx(6.079)
    assert not parse("gg", "US,GS,+   6.010 g").stable


def test_kg_is_converted():
    assert parse("kern", "S S      1.2 kg").grams == pytest.approx(1200.0)


def test_non_weight_lines_are_ignored_not_fatal():
    for junk in ["", "\r\n", "KERN & Sohn GmbH", "ERR"]:
        assert parse("kern", junk) is None


def test_generic_fallback_reads_a_bare_number():
    assert parse_generic("  12.34 g\r\n").grams == pytest.approx(12.34)


# -- stability latch -------------------------------------------------------------------

def test_latch_needs_the_value_to_hold_not_just_the_flag():
    latch = StableLatch(window_g=0.02, hold_s=0.5)
    # flag is set but the value keeps moving — someone is leaning on the bench
    assert latch.feed(Reading(10.00, True, ""), now=0.0) is None
    assert latch.feed(Reading(10.30, True, ""), now=0.2) is None
    assert latch.feed(Reading(10.60, True, ""), now=0.4) is None


def test_latch_releases_once_settled():
    latch = StableLatch(window_g=0.02, hold_s=0.5)
    assert latch.feed(Reading(10.00, True, ""), now=0.0) is None
    assert latch.feed(Reading(10.01, True, ""), now=0.3) is None
    assert latch.feed(Reading(10.00, True, ""), now=0.6) == pytest.approx(10.00)


def test_unstable_reading_resets_the_latch():
    latch = StableLatch(hold_s=0.5)
    latch.feed(Reading(10.0, True, ""), now=0.0)
    latch.feed(Reading(10.0, False, ""), now=0.2)
    assert latch.feed(Reading(10.0, True, ""), now=0.6) is None


# -- fake scale ------------------------------------------------------------------------

def test_fake_scale_tare_then_fill_reads_net():
    s = FakeScale()
    s.place(3.67)
    for _ in range(10):
        s.read()
    s.do_tare()
    s.add(4.00)
    for _ in range(10):
        r = s.read()
    assert r.stable
    assert r.grams == pytest.approx(4.00, abs=0.02)


def test_fake_scale_wobbles_before_settling():
    s = FakeScale()
    s.place(10.0)
    assert not s.read().stable
    for _ in range(10):
        r = s.read()
    assert r.stable


def test_all_protocols_registered():
    assert set(PROTOCOLS) == {"kern", "radwag", "gg", "generic"}


# -- regression: the generic parser must not claim stability it cannot see -------------

def test_generic_defaults_to_unstable():
    """It previously reported stable for any line not starting with '?', which would
    let a pouch be weighed mid-wobble and passed."""
    assert not parse_generic("  12.34 g").stable
    assert parse_generic("ST,GS,+ 12.34 g").stable


def test_latch_can_settle_without_a_stability_flag():
    """Fallback for a scale whose protocol carries no stability marker at all."""
    latch = StableLatch(window_g=0.02, hold_s=0.5, require_flag=False)
    assert latch.feed(Reading(10.00, False, ""), now=0.0) is None
    # Releases the most recent reading, not the first of the window.
    assert latch.feed(Reading(10.01, False, ""), now=0.6) == pytest.approx(10.01)
