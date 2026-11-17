"""Label and gantry output: string checks, because that is genuinely all these do."""

import os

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


# -- the doypack sticker CBDOO prints today ----------------------------------------
#
# Corrected 2026-09-11 against PROCESS CBDOO.docx and the real Google Sheet: the
# existing process prints one sticker per doypack from an order export, the sheet
# assigns each order a bin, and the QR being added carries the ORDER NUMBER.


def test_the_doypack_qr_is_the_order_number():
    """Every bag of one order carries the same code. That is the point: the sticker
    says which order the bag belongs to, so the bench can scan any bag in the bin."""
    a = zpl.build_doypack_label("453451", "MOBYDICK", 20, "A11", batch="4441")
    b = zpl.build_doypack_label("453451", "SEED WEED", 4, "A11", batch="4429")
    assert f"^FD{zpl.QR_ECC}A,453451^FS" in a
    assert f"^FD{zpl.QR_ECC}A,453451^FS" in b


def test_the_doypack_label_carries_what_the_picker_reads():
    z = zpl.build_doypack_label("453451", "MOBYDICK", 20, "A11", batch="4441",
                                ddm="03/2027")
    for expected in ("A11", "MOBYDICK", "20 g", "4441", "03/2027", "453451"):
        assert expected in z, f"{expected!r} missing from the sticker"
    assert z.startswith("^XA") and z.rstrip().endswith("^XZ")


def test_a_long_product_name_is_wrapped_by_the_printer_not_by_a_character_count():
    """A character limit cannot protect the QR: in this proportional font 20 "W"s are
    wider than 30 "I"s, and both were measured overrunning a 26-character cap. ^FB
    hands the fitting to the printer, bounded by the dots left before the QR."""
    z = zpl.build_doypack_label("453451", "WeNeed | DRIZZLE IN DAM EXTRA LONG NAME",
                                20, "A11")
    field = [l for l in z.splitlines() if "DRIZZLE" in l][0]
    assert "^FB" in field, "the name must be wrapped, not free-running"
    width = int(field.split("^FB")[1].split(",")[0])
    qr_x = zpl.mm(zpl.DEFAULT_STOCK.width_mm) - zpl.mm(22)
    assert zpl.mm(4) + width <= qr_x, "the text block may not reach the QR"
    # and the name is not silently cut short
    assert "EXTRA LONG NAME" in z


def test_the_name_is_never_truncated_away():
    z = zpl.build_doypack_label("453451", "WeNeed | BANGKOK BLAZE", 20, "A11")
    assert "WeNeed | BANGKOK BLAZE" in z


def test_a_doypack_with_no_weight_still_prints():
    """The free-gift lines carry no size. The sticker must still exist so the bag can
    be identified and put in the right bin."""
    z = zpl.build_doypack_label("453451", "SMALL BUD OG", None, "A11")
    assert "^XA" in z and "453451" in z


# -- the bin label ------------------------------------------------------------------
#
# Corrected 2026-09-11 from a photo of a real bin. The label is glued to a crate that
# is reused every day, so it carries the bin's own code and nothing else. Which order
# is in A14 today lives in the sheet, not on the plastic.


def test_the_bin_qr_is_the_bin_and_only_the_bin():
    z = zpl.build_bin_label("A14")
    assert f"^FD{zpl.QR_ECC}A,A14^FS" in z
    assert "A14" in z


def test_the_bin_label_carries_no_order_and_no_product():
    """The whole reason this design is trustworthy. A bin outlives any order, so
    printing one on it would be wrong by the next morning."""
    z = zpl.build_bin_label("A14")
    for forbidden in ("Cmd", "453451", "MOBYDICK", "g^FS"):
        assert forbidden not in z, f"{forbidden!r} must not appear on a bin label"


def test_the_same_bin_always_gives_the_same_label():
    """It is printed once and never reprinted, so it must be a pure function of the
    bin id: no date, no counter, nothing that drifts."""
    assert zpl.build_bin_label("A14") == zpl.build_bin_label("A14")


def test_the_bin_code_cannot_reach_the_qr():
    z = zpl.build_bin_label("D48")
    w = zpl.mm(zpl.BIN_STOCK.width_mm)
    qr_x = w - zpl.mm(20) - zpl.mm(2)
    qr_field = [l for l in z.splitlines() if "^BQN" in l][0]
    assert f"^FO{qr_x}," in qr_field
    text_field = [l for l in z.splitlines() if "^A0N" in l and "BQN" not in l][0]
    assert int(text_field.split("^FO")[1].split(",")[0]) < qr_x


@pytest.mark.parametrize("bin_id", ["A11", "A14", "A31", "B18", "C22", "D48"])
def test_every_real_bin_id_renders(bin_id):
    """The live sheet has 121 active bins across shelves A to D."""
    z = zpl.build_bin_label(bin_id)
    assert z.startswith("^XA") and z.rstrip().endswith("^XZ")
    assert bin_id in z


def test_bins_command_reads_ids_from_stdin(monkeypatch, capsys):
    """How all 121 get printed in practice: paste the sheet's bin column in. The
    first version of this crashed on a missing import, and 192 tests passed over it
    because none of them ran the command that way."""
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO("A11\nA12\n\nA13\n"))
    assert zpl._main(["bins"]) == 0
    assert capsys.readouterr().out.count("^XA") == 3


def test_bins_command_takes_ids_as_arguments(capsys):
    assert zpl._main(["bins", "A11", "A12"]) == 0
    out = capsys.readouterr().out
    assert out.count("^XA") == 2 and "A12" in out


def test_bins_command_refuses_an_empty_list(monkeypatch, capsys):
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert zpl._main(["bins"]) == 1
    assert "No bin ids" in capsys.readouterr().out


@pytest.mark.skipif(not os.path.exists(r"C:\Windows\Fonts\mvboli.ttf"), reason="Windows fonts")
def test_doypack_fields_match_the_team_zebradesigner_file():
    """ZebraDesigner's sample label (2026-09-28): each field's text width in mm as its
    properties showed it, and its anchor. Drawn here, each must land within 0.3 mm."""
    zd = {"bac": ("F68", 6.76), "nom": ("DRY SIFT", 24.90), "categorie": ("10-OH-HHC + Muscimol", 37.79),
          "batch": ("4121", 10.01), "poids": ("2", 2.50), "ddm": ("DDM : 12/26", 19.90)}
    d = zpl.EQUIPE_DPI / 25.4
    for n, (texte, largeur) in zd.items():
        c = zpl.CHAMPS[n]
        f = zpl._police(c["police"], c["pt"], zpl.EQUIPE_DPI, c.get("variation"))
        gras = 2 if c.get("gras") else 0                               # 1-dot outline each side
        assert abs((f.getlength(texte) + gras) * c["largeur"] / d - largeur) < 0.3, n
        box = zpl.image_sachet({n: texte}).point(lambda v: 255 - v).getbbox()
        cx = (box[2] / d) if c["ancre"] == "droite" else (box[0] + box[2]) / 2 / d
        assert abs(cx - c["x"]) < 0.8 and abs((box[1] + box[3]) / 2 / d - c["y"]) < 0.6, n


@pytest.mark.skipif(not os.path.exists(r"C:\Windows\Fonts\mvboli.ttf"), reason="Windows fonts")
def test_a_long_name_fits_what_lands_on_the_label():
    # 2026-10-06, A35: "WENEED | DRIZZLE IN DAM" (76.7 mm) was squeezed to the 74 mm image, then the
    # bench's 3 mm shift to the right pushed its end off the label: "DRIZZLE IN DAI"
    d = zpl.EQUIPE_DPI / 25.4
    for decalage in ((3.0, 0.0), (0.0, 0.0), (-2.0, 0.0)):
        box = zpl.image_sachet({"nom": "WENEED | DRIZZLE IN DAM"}, decalage_mm=decalage).point(
            lambda v: 255 - v).getbbox()
        gauche, droite = box[0] / d + decalage[0], box[2] / d + decalage[0]   # in mm on the label itself
        assert gauche >= zpl.MARGE_MM - 0.2 and droite <= zpl.DOYPACK[0] - zpl.MARGE_MM + 0.2, (decalage, gauche, droite)
    court = zpl.image_sachet({"nom": "KETAMA 0% THC"}, decalage_mm=(3.0, 0.0)).point(lambda v: 255 - v).getbbox()
    assert abs((court[0] + court[2]) / 2 / d - zpl.CHAMPS["nom"]["x"]) < 0.8   # a short name does not move


@pytest.mark.skipif(not os.path.exists(r"C:\Windows\Fonts\bahnschrift.ttf"), reason="Windows fonts")
def test_a_gift_bag_says_cadeau_left_of_its_bin():
    # Saad's photo, 2026-09-30: the sheet's "B11🎁" printed as a speck, or not at all.
    assert zpl._champ("bac", "B11🎁") == "CADEAU B11" and zpl._champ("bac", "B11") == "B11"
    d = zpl.EQUIPE_DPI / 25.4
    plain = zpl.image_sachet({"bac": "B11"}).point(lambda v: 255 - v).getbbox()
    gift = zpl.image_sachet({"bac": "B11🎁"}).point(lambda v: 255 - v).getbbox()
    assert gift[2] == plain[2] and gift[0] < plain[0] - 10 * d   # the bin where it was, the word left of it
    assert gift[3] / d < 8.0     # clear of the pre-printed CBDOO letters, about 9 mm down


@pytest.mark.skipif(not os.path.exists(r"C:\Windows\Fonts\bahnschrift.ttf"), reason="Windows fonts")
def test_a_note_bag_says_nt_left_of_its_bin():
    # Lukas, 2026-10-20: "It was always nt but it s not now" (459501, B12, « Ajouter 5 g AK-47 CBD »)
    assert zpl._champ("bac", "B12.nt") == "NT B12" and zpl._champ("bac", "B12.NT") == "NT B12"
    assert zpl._champ("bac", "B12.NT🎁") == "CADEAU NT B12" and zpl._champ("bac", "C26.BSD") == "C26"   # box initials dropped (Saad, 2026-11-13)
    d = zpl.EQUIPE_DPI / 25.4
    plain = zpl.image_sachet({"bac": "B12"}).point(lambda v: 255 - v).getbbox()
    note = zpl.image_sachet({"bac": "B12.nt"}).point(lambda v: 255 - v).getbbox()
    both = zpl.image_sachet({"bac": "B12.nt🎁"}).point(lambda v: 255 - v).getbbox()
    assert note[2] == plain[2] and note[0] < plain[0] - 3 * d   # the bin where it was, NT left of it
    assert both[2] == plain[2] and both[0] > 25 * d and both[3] / d < 8.0   # on the label, above the logo


@pytest.mark.skipif(not os.path.exists(r"C:\Windows\Fonts\arial.ttf"), reason="Windows fonts")
def test_a_reprinted_sticker_says_its_order_on_the_ddm_line():
    # Lukas, 2026-10-08: a sticker printed again showed the bin, not the order, and he wrote it by hand
    assert zpl._champ("commande", "458608") == "Commande 458608" and zpl._champ("commande", "") == ""
    d = zpl.EQUIPE_DPI / 25.4
    box = zpl.image_sachet({"commande": "458608"}).point(lambda v: 255 - v).getbbox()
    assert abs((box[0] + box[2]) / 2 / d - zpl.CHAMPS["ddm"]["x"]) < 0.8 and abs((box[1] + box[3]) / 2 / d - zpl.CHAMPS["ddm"]["y"]) < 0.8
    ddm = zpl.image_sachet({"ddm": "12/26"})
    assert zpl.image_sachet({"ddm": "12/26", "commande": "458608"}).tobytes() == ddm.tobytes()   # one line: a DDM keeps it


def test_doypacks_print_one_label_per_sticker_with_the_qr():
    # the plain QR the printer draws, still one setting away ("etiquettes_qr_micro": false)
    job = zpl.build_etiquettes_sachets(zpl.TEST_DOYPACKS[:3], forme="qr")   # 203 dpi, 74 x 58
    assert job.count("^XA") == job.count("^XZ") == job.count("^GFA,") == 3
    assert job.count("^PW591") == 3 and job.count("^LL464") == 3
    assert zpl.TEST_DOYPACKS[0]["qr"].startswith("CT00001X1X2")
    assert f"^BQN,2,6^FDQM,A{zpl.TEST_DOYPACKS[0]['qr']}^FS" in job     # 21 x 6 dots = 15.75 mm
    assert "^BQ" not in zpl.build_etiquettes_sachets([{"bac": "A11", "nom": "X"}])
    assert "^LS-16\n^LT8" in zpl.build_etiquettes_sachets([{"nom": "X"}], decalage_mm=(2, 1))
    une = {"nom": "X", "qr": "458921-2/3-K7Q"}
    assert "^FO177,257^BQN" in zpl.build_etiquettes_sachets([une], qr_centre_mm=(30, 40), forme="qr")   # the knob
    assert "^BQN,2,4^" in zpl.build_etiquettes_sachets([une], qr_mm=10, forme="qr")   # and its size, the camera's reach
    assert [zpl._champ("bac", b) for b in ("A11.BRD", "A14.nt", "A11")] == ["A11", "NT A14", "A11"]   # no box initials
    # the code takes the bottom line (2026-11-13): a reprint's order line goes above it, nothing printed under
    img = zpl.image_sachet({"nom": "X", "categorie": "HASH", "commande": "461623", "qr": "461623-1/7-K7Q"}, 203)
    from PIL import ImageOps   # the bitmap is white with black ink
    assert ImageOps.invert(img.convert("L")).getbbox()[3] < round((zpl.QR_CENTRE[1] - zpl.QR_MM / 2) * 203 / 25.4)
    # an order of 100 bags still prints: one size of code up, the same 18 mm
    assert "^BQN,2,5^FDQM,A458921-100/105-K7Q^FS" in zpl.build_etiquettes_sachets([{"nom": "X", "qr": "458921-100/105-K7Q"}],
                                                                                  forme="qr")
    # too long to stay readable: the sticker still prints, without its QR
    assert "^BQ" not in zpl.build_etiquettes_sachets([{"nom": "X", "qr": "1" * 30}])


def test_doypack_stickers_print_a_micro_qr_a_bit_smaller_that_the_camera_reads():
    # Saad, 2026-11-17: a Micro QR, a bit smaller. ZPL has none: drawn as an image, 6 dots a module like the plain QR
    job = zpl.build_etiquettes_sachets(zpl.TEST_DOYPACKS[:3])
    assert job.count("^XA") == job.count("^XZ") == 3 and job.count("^GFA,") == 6 and "^BQ" not in job
    img = zpl.micro_qr("C461837X2X3K7Q", 6)
    assert img.size == (21 * 6, 21 * 6)   # M4: 17 modules + 2 of quiet zone each side
    assert round(17 * 6 / (203 / 25.4), 1) == 12.8   # 12.75 mm of code, was 15.75
    # where the plain QR was: the same centre
    une = {"nom": "X", "qr": "C458921X2X3K7Q"}
    cx, cy = (round(v * 203 / 25.4) for v in zpl.QR_CENTRES["micro"])   # centred, at the bottom
    assert f"^FO{cx - 63},{cy - 63}^GFA," in zpl.build_etiquettes_sachets([une])
    # the code itself ends on the sticker's 58 mm, nothing of it cut: only its quiet zone goes past (2026-11-17)
    assert round(57.5 * 203 / 25.4) <= cy + 51 <= round(58 * 203 / 25.4) == 464   # dots: ^LL464 is the last row
    assert cx == round(35.25 * 203 / 25.4)   # between the pre-printed boxes (37 sat right, 33.5 left)
    # « Code QR seul » on step 3 moves the code alone (2026-11-17)
    assert f"^FO{round(37.25 * 203 / 25.4) - 63},{cy - 63}^GFA," in zpl.build_etiquettes_sachets([une], qr_droite_mm=2)
    assert "^BQ" not in zpl.build_etiquettes_sachets([{"nom": "X", "qr": "1" * 30}])   # too long: no code, as before
    # every code the station makes fits an M4, renvois and 99-bag orders included; old stickers' format too
    for t in ("C461837X2X3K7Q", "CRV1437X10X12K7Q", "C4618370X99X99K7Q", "458921-100/105-K7Q"):
        assert zpl.micro_qr(t, 6) is not None, t
    # the camera reads it, on a sticker-like grey background, at the bench's module size and a bit under
    pytest.importorskip("zxingcpp")
    from PIL import Image
    from cbdoo import qrcam
    for px in (6, 4):
        code = zpl.micro_qr("C461837X2X3K7Q", px)
        fond = Image.new("L", (code.width * 5, code.height * 4), 190)
        fond.paste(code, (code.width * 2, code.height))
        lu = qrcam.lire(fond.tobytes(), fond.width, fond.height)["codes"]
        assert [c["texte"] for c in lu] == ["C461837X2X3K7Q"], px
    # and the plain QR of the stickers already in the bags still reads
    import segno
    vieux = segno.make("C461837X1X3K7Q", micro=False, error="q")
    m = [[0 if v else 255 for v in ligne] for ligne in vieux.matrix_iter(scale=5, border=4)]
    vieille = Image.new("L", (len(m[0]), len(m)))
    vieille.putdata([v for ligne in m for v in ligne])
    assert [c["texte"] for c in qrcam.lire(vieille.tobytes(), vieille.width, vieille.height)["codes"]] == ["C461837X1X3K7Q"]


def test_the_bag_code_can_be_a_flat_rmqr_under_the_boxes_and_the_order_line_clears_the_thc_text():
    # Saad, 2026-11-17: a switch between the Micro QR and the rectangular rMQR, which phones do not read
    pytest.importorskip("zxingcpp")
    from PIL import Image, ImageOps
    from cbdoo import qrcam
    img = zpl.rmqr("C461919X1X2K7Q", 6)
    assert img.size == ((59 + 4) * 6, (7 + 4) * 6)   # R7x59 and its quiet zone, 7 modules high
    assert zpl.rmqr("C4618370X99X99K7Q", 6).size[0] == (77 + 4) * 6   # a longer code: R7x77, still 7 high
    une = {"nom": "X", "qr": "C461919X1X2K7Q"}
    job = zpl.build_etiquettes_sachets([une], forme="rmqr")
    cx, cy = (round(v * 203 / 25.4) for v in zpl.QR_CENTRES["rmqr"])
    assert f"^FO{cx - 189},{cy - 33}^GFA," in job and "^BQ" not in job
    # under the BATCH and g boxes (they end about 49.7 mm), its quiet zone within the 58 mm sticker
    haut, bas = (cy - 33) / (203 / 25.4), (cy + 33) / (203 / 25.4)
    assert 49.5 < haut and bas <= 58.1, (haut, bas)
    # too long for an R7x77: the Micro QR takes it, never a sticker without a code
    long = "C" + "X9" * 14   # 29 characters, the longest a sticker carries (zpl.QR_MAX_V2); an R7x77 holds 25
    assert zpl.rmqr(long, 6) is None and zpl.micro_qr(long, 6) is None
    assert job.count("^GFA,") == 2
    assert "^BQN" in zpl.build_etiquettes_sachets([{"nom": "X", "qr": long}], forme="rmqr")   # the plain QR then
    # the camera reads it, lying straight
    fond = Image.new("L", (img.width * 2, img.height * 4), 190)
    fond.paste(img, (img.width // 2, img.height))
    assert [c["texte"] for c in qrcam.lire(fond.tobytes(), fond.width, fond.height)["codes"]] == ["C461919X1X2K7Q"]
    # a reprint's order line: between the pre-printed « THC < 0,2% » (about 36 mm) and the code, never on it
    for forme in ("micro", "rmqr"):
        e = {"nom": "X", "commande": "461919", "qr": "C461919X1X2K7Q"}
        ligne = ImageOps.invert(zpl.image_sachet(e, 203, commande_y=zpl.COMMANDE_Y[forme]).convert("L")).crop(
            (0, round(37.6 * 203 / 25.4), 591, 464)).getbbox()
        assert ligne is not None, forme
        y0, y1 = (37.6 + v / (203 / 25.4) for v in (ligne[1], ligne[3]))
        code_haut = zpl.QR_CENTRES[forme][1] - (17 if forme == "micro" else 7) * 0.75 / 2 - 1.5
        assert y0 > 37.6 and y1 <= code_haut + 0.5, (forme, y0, y1, code_haut)

