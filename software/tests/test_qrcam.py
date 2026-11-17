"""The camera's QR reading: what a frame says about an order, and a real decode of real codes."""

import segno

from cbdoo import qrcam


def test_a_frame_says_which_bags_of_which_order_are_there():
    b = qrcam.bilan(["T00001-1/2-AAA", "t00001-2/2-bbb", "T00001-2/2-BBB", "T00002-1/3-CCC", "A11", "X-3/2-AAA", "Y-1/2"])
    assert b["commandes"]["T00001"] == {"n": 2, "codes": {1: "AAA", 2: "BBB"}, "doublons": [2], "vus": [1, 2],
                                        "manque": [], "complet": True}   # bag 2 read twice: one sticker too many
    assert b["commandes"]["T00002"] == {"n": 3, "codes": {1: "CCC"}, "doublons": [], "vus": [1], "manque": [2, 3],
                                        "complet": False}
    assert b["etrangers"] == ["A11", "X-3/2-AAA", "Y-1/2"]   # a bin label, a bag over the total, no product


def test_the_new_code_reads_the_same_and_old_stickers_still_count():
    b = qrcam.bilan(["C453640X1X3K7Q", "453640-2/3-AAA", "CRV1437X10X12ABC", "C453640X3X3234", "C453640X4X3AAA"])
    assert b["commandes"]["453640"]["codes"] == {1: "K7Q", 2: "AAA", 3: "234"}   # a product of digits is still the last three
    assert b["commandes"]["RV1437"] == {"n": 12, "codes": {10: "ABC"}, "doublons": [], "vus": [10],
                                        "manque": [1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12], "complet": False}
    assert b["etrangers"] == ["C453640X4X3AAA"]   # bag 4 of 3


def test_a_product_code_is_the_same_from_a_label_and_from_a_bench_line():
    c = qrcam.code_produit
    assert c("WeNeed | TARMAC", 10.0) == c("WENEED - TARMAC", "10 g") == c("WeNeed – Tarmac", "10")
    assert c("GÉLATO", "2,5") == c("GELATO", "2.5 g")
    assert c("AMNESIA HAZE", 4) != c("AMNESIA HAZE", 10) != c("WHITE WIDOW", 10)
    assert c("GRINDER", None) is None and c("GRINDER", "") is None and c("", 10) is None


def test_the_usual_longest_code_stays_a_version_1_qr():
    t = "C458921X12X15" + qrcam.code_produit("AMNESIA HAZE", 4)
    assert qrcam.CODE.match(t) and len(t) == 16 and segno.make(t, error="q", micro=False).version == 1


def test_labels_are_numbered_per_order_over_the_whole_file():
    c, bacs = qrcam.code_produit, {"A11": "453640", "A12": "453641"}
    e = [{"bac": "A11", "nom": "X", "poids": 10}, {"bac": "A12", "nom": "Y", "poids": 4},
         {"bac": "A11", "nom": "Z", "poids": 2}, {"bac": "A11", "nom": "GRINDER", "poids": None},
         {"bac": "A99", "nom": "X", "poids": 10}]
    assert [l.get("qr") for l in qrcam.poser_qr(e, bacs.get)] == [
        f"C453640X1X2{c('X', 10)}", f"C453641X1X1{c('Y', 4)}", f"C453640X2X2{c('Z', 2)}", None, None]


def test_a_box_has_no_qr_of_its_own_unless_it_is_only_a_label():
    # as the file has them: the box's own label, which has no batch, sorted after its bags
    avec = [{"bac": "A13.BSD", "nom": "T", "poids": 2, "batch": 4471}, {"bac": "A13.BSD", "nom": "T", "poids": 2, "batch": 4471},
            {"bac": "A13.BSD", "nom": "BOX S", "poids": 5}, {"bac": "A13.BSD", "nom": "BOX S", "poids": 5, "batch": ""}]
    qr = [l.get("qr") for l in qrcam.poser_qr(avec, lambda b: "453640")]
    assert qr[2:] == [None, None] and qr[0].startswith("C453640X1X2") and qr[1].startswith("C453640X2X2")
    seule = [{"bac": "A14.BX", "nom": "BOX VIDE", "poids": 5}]
    assert qrcam.poser_qr(seule, lambda b: "453641")[0]["qr"].startswith("C453641X1X1")


def test_the_days_labels_get_their_qr_from_the_click_that_wrote_them_and_only_when_switched_on(monkeypatch):
    from pathlib import Path

    from cbdoo import api
    monkeypatch.setattr(api, "_nom_impression", lambda cfg, p: "2026-11-08 070512 EXPORT ETIQUETTE.xlsx")
    monkeypatch.setattr(api, "_clics", lambda cfg: {"2026-11-08 070512": ("x.xlsx", {"A11": "453640"})})
    e = [{"bac": "A11", "nom": "X", "poids": 10}, {"bac": "A11.nt", "nom": "Y", "poids": 2},
         {"bac": "A11\U0001F381", "nom": "Z", "poids": 4}]
    monkeypatch.setattr(api, "_options", lambda: {"au_scan": False, "camera_qr": False})
    assert api._avec_qr({}, Path("f"), e) == e                     # the switch off: nothing changes
    monkeypatch.setattr(api, "_options", lambda: {"au_scan": False, "camera_qr": True})
    qr = [l["qr"] for l in api._avec_qr({}, Path("f"), e)]
    assert [qrcam.CODE.match(q).group(2, 3) for q in qr] == [("1", "3"), ("2", "3"), ("3", "3")]
    notes = []
    monkeypatch.setattr(api, "_clics", lambda cfg: {})
    monkeypatch.setattr(api, "_noter", notes.append)
    assert api._avec_qr({}, Path("f"), e) == e and "pas de QR" in notes[0]   # printed all the same


def test_a_sticker_finds_its_order_through_the_real_journal_and_its_dated_copy(tmp_path, monkeypatch):
    """Nothing mocked between the file on disk and the order on the sticker: journal.csv and historique\\."""
    import shutil

    from cbdoo import api
    monkeypatch.setattr(api, "_options", lambda: {"au_scan": False, "camera_qr": True})
    cfg = {"etiquettes_dir": str(tmp_path)}
    (tmp_path / "journal.csv").write_text("2026-11-08 07:05:12;x.xlsx;453640;A11\n", encoding="utf-8")
    fichier = tmp_path / "EXPORT ETIQUETTE.xlsx"
    fichier.write_bytes(b"labels")
    (tmp_path / "historique").mkdir()
    shutil.copy2(fichier, tmp_path / "historique" / "2026-11-08 070512 EXPORT ETIQUETTE.xlsx")
    e = [{"bac": "A11", "nom": "X", "poids": 10}, {"bac": "A12", "nom": "Y", "poids": 4}]
    sortie = api._avec_qr(cfg, fichier, e)
    assert sortie[0]["qr"] == f"C453640X1X1{qrcam.code_produit('X', 10)}" and "qr" not in sortie[1]


def test_printing_with_the_switch_on_puts_the_qr_on_the_stickers(monkeypatch, tmp_path):
    from cbdoo import api
    envoye = []
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: {})
    monkeypatch.setattr(api, "_options", lambda: {"au_scan": False, "camera_qr": True})
    monkeypatch.setattr(api, "_fichier_etiquettes", lambda c, n: tmp_path / "f.xlsx")
    monkeypatch.setattr(api, "_etiquettes_du_fichier", lambda c, p: (p, [{"bac": "A11", "nom": "X", "poids": 10}]))
    monkeypatch.setattr(api, "_nom_impression", lambda c, p: "2026-11-08 070512 EXPORT ETIQUETTE.xlsx")
    monkeypatch.setattr(api, "_clics", lambda c: {"2026-11-08 070512": ("x.xlsx", {"A11": "453640"})})
    monkeypatch.setattr(api, "_imprimer_sachets", lambda c, choix: envoye.extend(choix) or {"ok": False})
    api.etiquettes_imprimer(None)
    assert envoye[0]["qr"].startswith("C453640X1X1")


def test_a_mistyped_qr_position_never_costs_the_print_job():
    from cbdoo import api, zpl
    assert api._qr_centre({"etiquettes_qr_centre_mm": [30, 40]}) == (30.0, 40.0)
    assert api._qr_centre({"etiquettes_qr_centre_mm": "37,47.5"}) == zpl.QR_CENTRE
    assert api._qr_centre({"etiquettes_qr_centre_mm": ["a", 1]}) == zpl.QR_CENTRE
    assert api._qr_centre({}) == zpl.QR_CENTRE
    # None = the default of the code printed: zpl.QR_MICRO_MM for the Micro QR (2026-11-17), zpl.QR_MM for the plain one
    assert api._qr_mm({"etiquettes_qr_mm": 20}) == 20.0 and api._qr_mm({}) is None and api._qr_mm({"etiquettes_qr_mm": "x"}) is None


def _gris(textes, module=4, marge=16):
    """The codes side by side as raw grey pixels, the way the laptop page sends a frame."""
    mats = [[list(r) for r in segno.make(t, error="q", micro=False).matrix_iter(border=4)] for t in textes]
    cote = len(mats[0]) * module
    w, h = len(mats) * (cote + marge), cote
    px = bytearray([255]) * (w * h)
    for i, m in enumerate(mats):
        for r, rang in enumerate(m):
            for c, v in enumerate(rang):
                if v:
                    for dy in range(module):
                        a = (r * module + dy) * w + i * (cote + marge) + c * module
                        px[a:a + module] = bytes(module)
    return bytes(px), w, h


def test_every_code_in_one_frame_is_read():
    textes = ["T00001-1/2-AAA", "T00001-2/2-BBB", "T00002-1/1-CCC"]
    gris, w, h = _gris(textes)
    lu = qrcam.lire(gris, w, h)
    assert sorted(c["texte"] for c in lu["codes"]) == textes
    assert all(len(c["coins"]) == 4 for c in lu["codes"])
