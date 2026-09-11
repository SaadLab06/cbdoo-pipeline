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


# -- printer setup from the browser, not a terminal --------------------------------
#
# devices.html has to let someone who has never opened a terminal point the line at
# their printer and have it stick across a restart. These pin the two moving parts:
# LineService picking up a change immediately, and Config.from_env() reading it back.


def test_setting_the_printer_takes_effect_without_a_restart(tmp_path):
    from cbdoo.service import Config, LineService
    from cbdoo.gantry import FakeGantry

    svc = LineService(Config(db_path=str(tmp_path / "t.db")), motion=FakeGantry())
    # No `printer=` override here: this is the real dispatch lambda from __init__,
    # which is the thing that has to notice cfg.printer changed.
    svc.set_printer(f"file:{tmp_path / 'out.zpl'}")
    svc.printer("^XA^FDprobe^FS^XZ")
    assert (tmp_path / "out.zpl").read_text(encoding="utf-8").count("^XZ") == 1


def test_an_invalid_printer_address_is_refused_in_french(tmp_path):
    from cbdoo.service import Config, LineService, StationError
    from cbdoo.gantry import FakeGantry

    svc = LineService(Config(db_path=str(tmp_path / "t.db")), motion=FakeGantry())
    with pytest.raises(StationError, match="tcp://"):
        svc.set_printer("usb:ZD421")


def test_saved_printer_survives_a_restart(tmp_path):
    """set_printer today, a fresh Config.from_env() tomorrow: same target."""
    from cbdoo.service import Config, LineService
    from cbdoo.gantry import FakeGantry
    import os

    db_path = str(tmp_path / "t.db")
    svc = LineService(Config(db_path=db_path), motion=FakeGantry())
    svc.set_printer("tcp://10.0.0.9:9100")

    os.environ.pop("CBDOO_PRINTER", None)
    os.environ["CBDOO_DB"] = db_path
    try:
        reloaded = Config.from_env()
    finally:
        del os.environ["CBDOO_DB"]
    assert reloaded.printer == "tcp://10.0.0.9:9100"


def test_an_explicit_env_var_still_wins_over_a_saved_file(tmp_path, monkeypatch):
    """A dev overriding CBDOO_PRINTER for one run should not be silently ignored
    just because someone saved a target from the devices page earlier."""
    from cbdoo.service import Config, LineService
    from cbdoo.gantry import FakeGantry

    db_path = str(tmp_path / "t.db")
    svc = LineService(Config(db_path=db_path), motion=FakeGantry())
    svc.set_printer("tcp://10.0.0.9:9100")

    monkeypatch.setenv("CBDOO_DB", db_path)
    monkeypatch.setenv("CBDOO_PRINTER", "tcp://192.168.9.9:9100")
    assert Config.from_env().printer == "tcp://192.168.9.9:9100"


def test_printer_status_reports_the_current_target(tmp_path):
    from cbdoo.service import Config, LineService
    from cbdoo.gantry import FakeGantry

    svc = LineService(Config(db_path=str(tmp_path / "t.db"), printer="tcp://1.2.3.4:9100"),
                       motion=FakeGantry())
    status = svc.printer_status()
    assert status["target"] == "tcp://1.2.3.4:9100"
    assert isinstance(status["usb_printers"], list)


def test_test_printer_reports_the_real_failure_not_a_stack_trace(tmp_path):
    """Pointed at a printer that does not exist, the devices page needs a sentence,
    not a Python traceback, to show the person standing at the bench."""
    from cbdoo.service import Config, LineService, StationError
    from cbdoo.gantry import FakeGantry

    svc = LineService(Config(db_path=str(tmp_path / "t.db")), motion=FakeGantry())
    svc.set_printer("windows:Not A Real Printer Queue")
    with pytest.raises(StationError, match="Échec de l'impression"):
        svc.test_printer()


def test_a_dead_printer_is_a_refusal_not_a_500(tmp_path):
    """Found by running the frozen exe against an address with no printer on it: the
    raw socket timeout escaped as an HTTP 500, whose HTML body then broke the page's
    `await r.json()`. The operator got a JSON parse error instead of "check the
    printer". The gantry path already did this correctly; printing did not."""
    from cbdoo.service import Config, LineService, StationError
    from cbdoo.gantry import FakeGantry

    def dead_printer(_zpl):
        raise TimeoutError("timed out")

    svc = LineService(Config(db_path=str(tmp_path / "t.db"), dry_run=False),
                      printer=dead_printer, motion=FakeGantry())
    svc.import_order("9001", [{"kind": "POUCH", "variety": "Gelato",
                               "format_g": 10, "qty": 1}], carrier="GLS")
    svc.compose_session()
    with pytest.raises(StationError, match="Printer did not respond"):
        svc.print_queue()


def test_a_failed_print_wastes_nothing(tmp_path):
    """The refusal must leave the queue exactly as it was, so pressing print again
    after fixing the address reprints the same labels rather than skipping them."""
    from cbdoo.service import Config, LineService, StationError
    from cbdoo.gantry import FakeGantry

    calls = []

    def flaky(zpl_text):
        calls.append(zpl_text)
        if len(calls) == 1:
            raise OSError("network unreachable")

    svc = LineService(Config(db_path=str(tmp_path / "t.db"), dry_run=False),
                      printer=flaky, motion=FakeGantry())
    svc.import_order("9002", [{"kind": "POUCH", "variety": "Gelato",
                               "format_g": 10, "qty": 3}], carrier="GLS")
    svc.compose_session()

    with pytest.raises(StationError):
        svc.print_queue()
    # second attempt, printer now fixed: the same three labels must still be queued
    assert svc.print_queue()["printed"] == 3
