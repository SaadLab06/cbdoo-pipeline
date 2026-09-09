"""Label and gantry output — string checks, because that is genuinely all these do."""

import pytest

from cbdoo import zpl
from cbdoo.gantry import FakeGantry, move_to_bin, park
from cbdoo.domain import DEFAULT_MATRIX, bin_position


def test_label_is_well_formed_zpl():
    z = zpl.build_label("CB-10042-1", "Mobydick", 10, "10042", location="A-14")
    assert z.startswith("^XA") and z.rstrip().endswith("^XZ")
    assert z.count("^XA") == 1 and z.count("^XZ") == 1


def test_label_carries_the_qr_and_the_human_text():
    z = zpl.build_label("CB-10042-1", "Mobydick", 10, "10042", location="A-14")
    assert "^BQN,2," in z
    assert "CB-10042-1" in z
    assert "Mobydick" in z and "10 g" in z and "A-14" in z


def test_qr_uses_high_error_correction_for_glossy_film():
    z = zpl.build_label("CB-1-1", "X", 4, "1")
    assert f"^FD{zpl.QR_ECC}A,CB-1-1^FS" in z


def test_caret_in_a_variety_name_cannot_break_the_field():
    z = zpl.build_label("CB-1-1", "Straw^berry~x", 4, "1")
    assert "Straw berry x" in z
    assert z.count("^FS") == z.count("^FO")


def test_utf8_is_enabled_so_accents_print():
    assert "^CI28" in zpl.build_label("CB-1-1", "Amnésia", 4, "1")


def test_batch_is_concatenated_labels():
    a = zpl.build_label("CB-1-1", "A", 4, "1")
    b = zpl.build_label("CB-1-2", "A", 4, "1")
    assert zpl.build_batch([a, b]).count("^XA") == 2


# -- gantry ----------------------------------------------------------------------------

def test_move_uses_absolute_coordinates():
    m = move_to_bin(2, 3, "C4")
    assert "G90" in m.gcode
    assert (m.x_mm, m.y_mm) == bin_position(2, 3)


def test_move_settles_before_tipping():
    lines = move_to_bin(0, 0, "A1").gcode.splitlines()
    assert lines.index("G4 P0.3") < lines.index("M62 P0")


def test_bucket_is_always_closed_again():
    g = move_to_bin(1, 1, "B2").gcode
    assert g.rstrip().endswith("M63 P0")


def test_fake_gantry_tracks_position():
    g = FakeGantry()
    g.send(move_to_bin(4, 5, "E6").gcode)
    assert g.position == pytest.approx(bin_position(4, 5))


def test_park_returns_to_the_drop_point():
    g = FakeGantry()
    g.send(move_to_bin(4, 5, "E6").gcode)
    g.send(park())
    assert g.position == (DEFAULT_MATRIX.origin_x_mm, DEFAULT_MATRIX.origin_y_mm)


# -- where the bytes go ----------------------------------------------------------------
#
# The printer is a network Zebra on one site and a USB queue on another, and getting it
# wrong is a station that silently prints nothing. These pin the dispatch, which is the
# only part that can be tested without a printer in the room.


def test_file_target_appends_so_a_batch_stays_readable(tmp_path):
    out = tmp_path / "labels.zpl"
    zpl.send_to(f"file:{out}", "^XA one ^XZ")
    zpl.send_to(f"file:{out}", "^XA two ^XZ")
    assert out.read_text(encoding="utf-8").count("^XZ") == 2


def test_tcp_target_defaults_to_port_9100(monkeypatch):
    seen = {}
    monkeypatch.setattr(zpl, "send", lambda z, h, p, t: seen.update(host=h, port=p))
    zpl.send_to("tcp://192.168.1.50", "^XA^XZ")
    assert seen == {"host": "192.168.1.50", "port": 9100}


def test_tcp_target_honours_an_explicit_port(monkeypatch):
    seen = {}
    monkeypatch.setattr(zpl, "send", lambda z, h, p, t: seen.update(host=h, port=p))
    zpl.send_to("tcp://printer.local:6101", "^XA^XZ")
    assert seen == {"host": "printer.local", "port": 6101}


def test_an_unknown_target_says_what_the_valid_ones_are():
    """A typo here must not look like a printer that is merely offline."""
    with pytest.raises(ValueError, match="windows:"):
        zpl.send_to("usb:ZD421", "^XA^XZ")


def test_the_test_label_is_a_real_label():
    assert zpl.TEST_LABEL.startswith("^XA") and "CB-TEST-1" in zpl.TEST_LABEL


def test_cli_preview_needs_no_printer(capsys):
    assert zpl._main(["preview"]) == 0
    assert "^XA" in capsys.readouterr().out
