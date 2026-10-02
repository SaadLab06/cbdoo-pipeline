"""The expedition station v1, against Lukas's mockup (html/poste-expedition-lot1-6.html).

No Google, no camera: the sheet is a dict, the clock is a number, the photo is 3 bytes.
"""

import pytest

from cbdoo import db
from cbdoo.poste import Poste, commandes_de_la_feuille, transporteur, button
from cbdoo.service import StationError

JPEG = bytes((0xFF, 0xD8, 0xFF))
DAY = 86400


class Clock:
    def __init__(self, t=1_789_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def order(e1, e4, lignes, e2="GLS"):
    return {"e1": e1, "e2": e2, "e4": e4, "lignes": [[n, v, False] for n, v in lignes]}


@pytest.fixture
def setup(tmp_path):
    clock = Clock()
    sheet = {"orders": [order("453615", "A11", [("SEED WEED", "10 g"), ("SEED WEED", "10 g")]),
                        order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")], e2="Chronopost")]}
    reads = []

    def source():
        reads.append(clock.t)
        return sheet["orders"]

    published = []
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=source,
              publish=published.append, now=clock)
    p.charger()
    return p, clock, sheet, reads, published, tmp_path


def test_a_parcel_from_scan_to_the_green_screen(setup):
    p, clock, *_ , tmp = setup
    assert p.etat()["mode"] == "scan"
    e = p.scan("a11\n")
    assert e["mode"] == "ouverte" and e["commande"]["e4"] == "A11"
    assert [l["nom"] for l in e["commande"]["lignes"]] == ["SEED WEED", "SEED WEED"]  # one per unit

    e = p.pedale(JPEG)                     # nothing ticked yet: refused, no photo taken
    assert e["flash"]["texte"] == "Validez les produits de la commande d'abord !"
    assert e["commande"]["photo"] is None and not (tmp / "photos").exists()

    p.coche(0)
    assert p.valider()["mode"] == "ouverte"          # no photo, not all ticked: nothing
    p.coche(1)
    e = p.pedale(JPEG)
    assert e["commande"]["photo"] == "/photos/453615_1.jpg"
    e = p.valider()
    assert e["mode"] == "vert" and e["commande"]["termine"] and e["commande"]["e2"] == "GLS"
    assert e["compteur"]["fait"] == 1 and e["compteur"]["transporteurs"]["GLS"] == {"fait": 1, "total": 1}


def test_a_us_scanner_on_a_french_azerty_pc_still_opens_the_bin(setup):
    p, *_ = setup
    # Seen at the local: "A11" scanned with the scanner in its US layout on AZERTY Windows. The
    # page's text is "Q&&" (only "Q" is a letter or digit), its physical keys are "A11".
    e = p.scan("Q", alt="A11")
    assert e["mode"] == "ouverte" and e["commande"]["e4"] == "A11"
    assert p.scan("Q", alt="A11")["flash"] is None           # its own bin again: no refusal
    # Typed by hand on the AZERTY keyboard the text is the bin and the keys are not ("Q12").
    assert p.scan("A12", alt="Q12")["bascule"] == "A12"


def test_a_second_touch_unticks(setup):
    p, *_ = setup
    p.scan("A11")
    p.coche(0)
    assert p.coche(0)["commande"]["coches"] == [False, False]
    with pytest.raises(StationError):
        p.coche(5)


def test_another_bin_while_a_parcel_is_open_asks_to_switch(setup):
    p, clock, *_ = setup
    p.scan("A11")
    e = p.scan("A12")
    assert e["commande"]["e4"] == "A11" and e["bascule"] == "A12" and e["flash"] is None
    e = p.basculer(False)                                     # "Non, je reste"
    assert e["commande"]["e4"] == "A11" and e["bascule"] is None
    p.coche(0)
    p.scan("A12")
    e = p.basculer(True)                                      # "Oui": A12 opens, A11 kept as it was
    assert e["mode"] == "ouverte" and e["commande"]["e4"] == "A12" and e["bascule"] is None
    assert p.quitter()["mode"] == "scan"
    assert p.scan("A11")["commande"]["coches"][0] is True


def test_its_own_bin_again_drops_the_question(setup):
    p, *_ = setup
    p.scan("A11")
    p.scan("A12")
    assert p.scan("A11")["bascule"] is None


def test_an_unknown_bin_is_still_refused(setup):
    p, *_ = setup
    p.scan("A11")
    e = p.scan("Z99")
    assert e["bascule"] is None and e["flash"]["texte"] == "Terminez le colis en cours"


def test_retour_au_scan_records_nothing(setup):
    p, *_ = setup
    p.scan("A11")
    e = p.quitter()
    assert e["mode"] == "scan" and e["commande"] is None and e["compteur"]["fait"] == 0
    assert p.scan("A11")["commande"]["e4"] == "A11"   # its bin again: the parcel reopens


def test_the_pedal_on_the_green_screen_retakes_and_keeps_the_first_time(setup):
    p, clock, *_ = setup
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()
    first = p._row("453615")["e7"]
    clock.t += 60
    e = p.pedale(JPEG)
    assert e["mode"] == "ouverte" and e["commande"]["photo"] == "/photos/453615_2.jpg"
    assert p.valider()["mode"] == "vert"
    assert p._row("453615")["e7"] == first
    shots = p.conn.execute("SELECT fichier, validee FROM poste_photos ORDER BY id").fetchall()
    assert [tuple(s) for s in shots] == [("453615_1.jpg", 0), ("453615_2.jpg", 1)]  # all kept
    assert p.scan("A12")["commande"]["e4"] == "A12"   # the next bin leaves the green screen


def test_ne_part_pas_frees_the_bin_for_today_only(setup):
    p, clock, sheet, *_ = setup
    p.scan("A12")
    with pytest.raises(StationError):
        p.ne_part_pas("Il pleut")
    e = p.ne_part_pas("Produit manquant")
    assert e["mode"] == "scan" and e["commande"] is None
    assert e["compteur"]["total"] == 1                # left today's count
    assert p.scan("A12")["mode"] == "scan"            # bin freed
    clock.t += DAY                                    # tomorrow's export has it again
    p.charger()
    assert p.scan("A12")["commande"]["e1"] == "453614"


def test_ne_part_pas_is_gone_once_the_parcel_is_validated(setup):
    p, *_ = setup
    p.scan("A12"); p.coche(0); p.pedale(JPEG); p.valider(); p.pedale(JPEG)
    assert p.ne_part_pas("Autre")["mode"] == "ouverte"
    assert p._row("453614")["e10"] is None


def test_an_unknown_bin_rereads_the_sheet_at_most_every_10_s(setup):
    p, clock, sheet, reads, *_ = setup
    assert p.scan("B31")["mode"] == "scan"
    assert len(reads) == 1                            # read at start-up, too recent to retry
    clock.t += 11
    sheet["orders"] = sheet["orders"] + [order("453672", "B31", [("GRINDER CBDOO 420", "")])]
    e = p.scan("B31")
    assert len(reads) == 2 and e["commande"]["e1"] == "453672"


def test_rescanning_a_finished_or_freed_bin_does_not_reread_the_sheet(setup):
    p, clock, sheet, reads, *_ = setup
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()
    p.scan("A12"); p.ne_part_pas("Autre")
    clock.t += 11
    assert p.scan("A11")["mode"] == "correction"       # packed today: reopens for a retake
    assert p.scan("A12")["commande"]["e1"] == "453615"  # freed (ne part pas): ignored
    assert len(reads) == 1                            # a reading takes ~16 s on the real sheet


def test_a_parcel_opened_while_the_sheet_is_read_still_blocks_the_other_bin(setup):
    p, clock, sheet, reads, *_ = setup
    clock.t += 11
    base = sheet["orders"]

    def slow_reading():
        p.scan("A12")                                 # another scan lands during the reading
        return base + [order("453672", "B31", [("GRINDER CBDOO 420", "")])]
    p.source = slow_reading
    e = p.scan("B31")
    assert e["commande"]["e4"] == "A12" and e["bascule"] == "B31"


def test_a_new_export_resets_ticks_but_never_under_the_open_parcel(setup):
    p, clock, sheet, *_ = setup
    p.scan("A12"); p.coche(0)
    sheet["orders"] = [order("453614", "A12", [("OLIVETTE AMNESIA", "6 g"), ("BIG BUDDHA", "2 g")])]
    clock.t += 11
    p.charger()
    assert p.etat()["commande"]["coches"] == [True]   # open parcel untouched
    p.ne_part_pas("Autre")
    clock.t += DAY
    p.charger()
    assert p._row("453614")["coches"] == "[false, false]"


def test_every_change_reaches_the_screens(setup):
    p, clock, sheet, reads, published, _ = setup
    n = len(published)
    p.scan("A11")
    assert len(published) == n + 1 and published[-1]["mode"] == "ouverte"


def test_a_sheet_that_cannot_be_read_says_why_and_the_bench_keeps_what_it_had(setup):
    p, clock, sheet, *_ = setup

    def broken():
        raise OSError("réseau coupé")
    p.source = broken
    e = p.charger()
    assert "réseau coupé" in e["chargement"]["erreur"]
    assert p.scan("A11")["mode"] == "ouverte"


@pytest.mark.parametrize("titre, attendu", [
    ("GLS Domicile (1 à 2 jours)", "GLS"),
    ("Colissimo Point relais (1 à 3 jours)", "Colissimo"),
    ("Chronopost Point relais", "Chronopost"),
    ("Point Relais (24h): Offert", "Chronopost"),
    ("Livraison Domicile (24h)", "Chronopost"),
    ("", "?"),
])
def test_carrier_from_the_shipping_method_title(titre, attendu):
    assert transporteur(titre) == attendu


def test_the_station_over_http(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    api.line = LineService(Config(db_path=str(tmp_path / "api.db"), photos_dir=str(tmp_path / "photos"),
                                  dry_run=True), printer=lambda z: None, motion=FakeGantry())
    api.poste = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos",
                      source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")])])
    api.poste.charger()
    try:
        with TestClient(api.app) as c:
            assert "/poste/etat" in c.get("/poste").text
            assert c.post("/poste/scan", json={"code": "A11"}).json()["mode"] == "ouverte"
            assert c.post("/poste/etiquette").json()["commande"]["etiquette"] is None  # v1: no source
            c.post("/poste/coche/0")
            shot = c.post("/poste/pedale", content=JPEG,
                          headers={"content-type": "image/jpeg"}).json()["commande"]["photo"]
            assert c.get(shot).status_code == 200            # the tablet can load the photo
            assert c.post("/poste/valider").json()["mode"] == "vert"
            assert c.post("/poste/nepart", json={"raison": "x"}).status_code == 409
    finally:
        api.poste = None


def test_the_screens_get_the_light_copy_and_the_original_stays_whole(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    original, petit = JPEG + b"4K" * 1000, JPEG + b"1600px"
    api.line = LineService(Config(db_path=str(tmp_path / "api.db"), photos_dir=str(tmp_path / "photos"),
                                  dry_run=True), printer=lambda z: None, motion=FakeGantry())
    api.poste = p = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos",
                          source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")]),
                                          order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")])])
    p.charger()
    try:
        with TestClient(api.app) as c:
            for bac in ("A11", "A12"):
                c.post("/poste/scan", json={"code": bac})
                c.post("/poste/coche/0")
                cmd = c.post(f"/poste/pedale?apercu={len(petit)}", content=petit + original,
                             headers={"content-type": "image/jpeg"}).json()["commande"]
                shot = cmd["photo"]
                assert shot.endswith(".apercu.jpg") and c.get(shot).content == petit   # the tablet
                assert c.get(cmd["photo_hd"]).content == original                     # its zoom
                c.post("/poste/valider")
            assert (tmp_path / "photos" / "453615_1.jpg").read_bytes() == original   # zoom + journal
            e = p.controle_etat()
            assert e["colis"]["photo"] == "/photos/453615_1.apercu.jpg"
            assert c.get(e["colis"]["photo_hd"]).content == original                 # her zoom
            assert e["suivante"] == "/photos/453614_1.apercu.jpg"                    # preloaded
            viewer = c.get("/zoom.js")                    # the viewer all the photo screens load
            assert viewer.status_code == 200 and "zoomPhoto" in viewer.text
            assert all('src="/zoom.js"' in c.get(p).text for p in ("/poste", "/controle", "/check"))
            # an old laptop page sends no copy: the screens fall back to the original
            c.post("/poste/scan", json={"code": "A11"})
            assert c.post("/poste/pedale", content=original).json()["commande"]["photo"] == "/photos/453615_2.jpg"
    finally:
        api.poste = None


def poste_imprimante(tmp_path, etiquette, imprimer=None):
    printed = []
    p = Poste(db.connect(tmp_path / "e.db"), tmp_path / "photos", now=Clock(),
              source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")], e2="Colissimo"),
                              order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")])],
              etiquette=etiquette, imprimer=imprimer or printed.append)
    p.charger()
    return p, printed


def test_no_label_source_prints_nothing_which_is_v1(tmp_path):
    p, printed = poste_imprimante(tmp_path, None)
    e = p.scan("A11")
    assert e["mode"] == "ouverte" and e["commande"]["etiquette"] is None
    assert p.reimprimer()["commande"]["etiquette"] is None and printed == []


def test_the_shops_label_prints_once_on_the_scan_and_again_on_demand(tmp_path):
    asked = []
    p, printed = poste_imprimante(tmp_path, lambda e1: asked.append(e1) or "^XA^FDCB585212228FR^XZ")
    e = p.scan("A11")
    assert printed == ["^XA^FDCB585212228FR^XZ"] and asked == ["453615"]
    assert e["commande"]["etiquette"] == {"kind": "carrier", "raison": None}
    p.scan("A11")                      # its own bin again: no second label
    p.scan("A12")                      # another bin while this one is open: refused, nothing printed
    assert len(printed) == 1
    p.reimprimer()                     # "Réimprimer" on the tablet
    assert len(printed) == 2 and asked == ["453615", "453615"]


def test_a_failed_fetch_prints_the_marked_placeholder_with_the_reason(tmp_path):
    def pdf(e1):
        raise RuntimeError("the label came back as PDF")
    p, printed = poste_imprimante(tmp_path, pdf)
    e = p.scan("A11")
    (z,) = printed
    assert "PAS D'ETIQUETTE" in z and "Cmd 453615" in z and "Bac A11" in z and "PDF" in z
    assert e["commande"]["etiquette"]["kind"] == "placeholder"


def test_a_dead_printer_does_not_stop_the_parcel(tmp_path):
    def off(z):
        raise OSError("printer unreachable")
    p, _ = poste_imprimante(tmp_path, lambda e1: "^XA^XZ", imprimer=off)
    e = p.scan("A11")
    assert e["mode"] == "ouverte"
    assert e["commande"]["etiquette"] == {"kind": "none", "raison": "imprimante : printer unreachable"}


class Feuille:
    """The sheet as the Sheets API answers it: tab -> rows (KDO from A6, bins from A2)."""

    def __init__(self, tabs):
        self.tabs = tabs
        self.titles = list(tabs)

    def get(self, tab, cells):
        return self.tabs.get(tab, [])

    def get_many(self, ranges):
        return [self.get(t, c) for t, c in ranges]


def test_the_list_is_the_labels_of_the_bin_one_line_per_bag():
    T = button.TABS
    head = ["Emplacement", "Produit report", "Quantité", "Batch", "Catégorie", "VT",
            "Catégorie", "Nom produit", "Poids", "DDM"]
    feuille = Feuille({
        T["paste"]: [["Order Number", "Shipping Method Title"],
                     ["453615", "GLS Domicile (1 à 2 jours)"], ["453614", "Point Relais (24h): Offert"]],
        T["first_bin"]: [],
        T["active_bins"]: [],
        T["report"]: [head, ["", "", "sum"],
                      ["A12🎁", "OLIVETTE AMNESIA - 6 grammes", "1", "2113", "Résine", "1", "CBD",
                       "OLIVETTE AMNESIA", "6"],
                      ["A11", "SEED WEED - 10 grammes", "2", "4429", "Fleur", "2", "CBD", "SEED WEED", "10"],
                      ["A12", "BOX PARTAGE", "1", "", "#N/A", "", "", "BOX PARTAGE", "10"],
                      ["A11", "GRINDER CBDOO 420", "1", "", "#N/A", "2", "#N/A", "GRINDER CBDOO 420", ""]],
        T["kdo"]: [["A11", "2g BIG BUDDHA CHEESE", "1", "4401", "Fleur", "1", "CBD", "BIG BUDDHA CHEESE", "2"]],
        T["boxes"]: [["", "Produit report"],
                     ["BOX PARTAGE", "BOX PARTAGE", "", "", "#N/A", "", "BOX PARTAGE", "10"],
                     ["", "2 grammes de SUPREME 50%", "", "2125", "Résine", "CBD", "SUPREME 50%", "2"],
                     ["", "2 grammes de CHEESY ICEOLATOR", "", "2124", "Résine", "CBD", "CHEESY ICEOLATOR", "2"]],
        T["order_bins"]: [["453615", "A11"], ["453614", "A12"]],
    })
    got = {c["e4"]: (c["e1"], c["e2"], sorted(map(tuple, c["lignes"]))) for c in commandes_de_la_feuille(feuille)}
    assert got["A11"] == ("453615", "GLS", sorted([
        ("SEED WEED", "10 g", False), ("SEED WEED", "10 g", False),     # quantity 2: two lines
        ("GRINDER CBDOO 420", "", False),                               # no weight, still packed
        ("BIG BUDDHA CHEESE", "2 g", False)]))                          # the gift note's bag
    assert got["A12"] == ("453614", "Chronopost", sorted([
        ("OLIVETTE AMNESIA", "6 g", True),                              # 🎁 in the bin
        ("BOX PARTAGE", "10 g", False),                                 # the box's own label
        ("SUPREME 50%", "2 g", False), ("CHEESY ICEOLATOR", "2 g", False)]))  # the box's bags
    # what the packer counts: A11 = 2 SEED WEED + grinder + gift, A12 = the 🎁 bag + the box as one
    assert {c["e4"]: c["attendu"] for c in commandes_de_la_feuille(feuille)} == {"A11": 4, "A12": 2}


def _compte(tmp_path, attendu=3):
    clock = Clock()
    o = order("453700", "A20", [("AK-47", "20 g"), ("TROPICAL LEMON", "20 g"), ("GORILLA GLUE", "4 g")])
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos",
              source=lambda: [{**o, "attendu": attendu}], now=clock)
    p.charger()
    return p


def test_nombre_de_produit_comes_last_after_the_ticks(tmp_path):
    p = _compte(tmp_path)
    e = p.scan("A20")
    assert e["commande"]["compte"] == {"fait": False, "ecart": None}
    assert p.compter(3)["commande"]["compte"]["fait"] is False    # no count before the ticks
    for i in range(3):
        e = p.coche(i)
    assert e["commande"]["coches"] == [True] * 3 and e["commande"]["compte"]["fait"] is False
    e = p.pedale(b"\xff\xd8\xff photo")                          # no photo before the count
    assert e["flash"]["texte"] == "Comptez les produits du bac d'abord !"
    assert e["commande"]["photo"] is None
    e = p.compter(3)
    assert e["commande"]["compte"] == {"fait": True, "ecart": None}
    assert p.pedale(b"\xff\xd8\xff photo")["commande"]["photo"]


def test_a_wrong_count_asks_again_then_lets_the_photo_through_with_the_gap(tmp_path):
    p = _compte(tmp_path)
    p.scan("A20")
    for i in range(3):
        p.coche(i)
    e = p.compter(2)
    assert e["flash"]["texte"] == "2 ne correspond pas : recomptez les produits du bac"
    assert e["commande"]["compte"]["fait"] is False
    e = p.compter(4)                                              # still wrong: a real gap
    assert e["commande"]["compte"] == {"fait": True, "ecart": {"compte": 4, "attendu": 3}}


def test_a_parcel_already_photographed_is_not_counted_again(tmp_path):
    p = _compte(tmp_path)
    p.scan("A20")
    for i in range(3):
        p.coche(i)
    p.compter(3)
    p.pedale(b"\xff\xd8\xff photo")
    p.cur, p.mode = None, "scan"                                  # a restart: parcel in memory lost
    assert p.scan("A20")["commande"]["compte"]["fait"] is True


def test_ticks_alone_do_not_skip_the_count_after_a_restart(tmp_path):
    p = _compte(tmp_path)
    p.scan("A20")
    p.coche(0)
    p.cur, p.mode = None, "scan"
    assert p.scan("A20")["commande"]["compte"]["fait"] is False


def test_an_order_read_before_the_count_existed_goes_straight_to_the_list(tmp_path):
    p = _compte(tmp_path, attendu=None)
    assert p.scan("A20")["commande"]["compte"]["fait"] is True


def test_an_order_survives_the_next_export_and_dies_with_the_day(setup):
    """The team exports 3-4 times a day, only the new orders each time (Lukas, 2026-09-18).
    A parcel not yet packed must still scan after the afternoon export."""
    p, clock, sheet, *_ = setup
    sheet["orders"] = [order("453999", "A16", [("SEED WEED", "1 g")])]   # the 2nd export: new only
    clock.t += 11
    p.charger()

    assert p.scan("A16")["commande"]["e1"] == "453999"   # the new order
    p.coche(0); p.pedale(JPEG); p.valider()
    assert p.scan("A11")["commande"]["e1"] == "453615"   # this morning's, still unpacked
    assert p._compteur()["total"] == 3                   # both exports counted
    p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()

    clock.t += DAY                          # tomorrow, and the shelf starts again at A11
    sheet["orders"] = [order("454100", "A11", [("BIG BUDDHA", "2 g")])]
    assert p.scan("A12")["mode"] == "vert"           # yesterday's unpacked bin: nothing opens
    assert p.scan("A11")["commande"]["e1"] == "454100"   # the bin is somebody else's now
    assert p._compteur()["total"] == 1


def test_a_paste_starting_again_at_a11_replaces_the_morning_paste(setup):
    """2026-09-24, live: 36 orders in A11..A46 packed by hand, then a second paste of 7 orders
    in A11..A17. A11 opened a morning order and the counter said 0 / 43."""
    p, clock, sheet, *_ = setup
    matin = [order(str(455000 + i), f"A{11 + i}", [("SEED WEED", "1 g")]) for i in range(36)]
    sheet["orders"] = matin
    clock.t += 11
    p.charger()
    p.scan("A20"); p.coche(0); p.pedale(JPEG); p.valider()   # one morning parcel packed on the bench
    assert p._compteur()["total"] == 36          # the setup's A11 and A12 were taken the same way

    sheet["orders"] = [order(str(457347 + i), f"A{11 + i}", [("BIG BUDDHA", "2 g")]) for i in range(7)]
    clock.t += 60
    p.charger()
    assert p.scan("A11")["commande"]["e1"] == "457347"       # the newer paste wins the bin
    assert p._compteur() == {"fait": 1, "total": 8, "transporteurs": {
        "Colissimo": {"fait": 0, "total": 0}, "Chronopost": {"fait": 0, "total": 0},
        "GLS": {"fait": 1, "total": 8}}}                      # 7 new + the one packed today
    p.coche(0); p.pedale(JPEG); p.valider()
    assert p.scan("A30")["mode"] == "vert"                    # the morning's bins: nothing opens
    assert p._row("455009")["e7"] and p._row("455009")["lot"] == p._lot()   # packed: untouched
    assert p._photo_validee("455009")["fichier"] == "455009_1.jpg"
    assert [r["e1"] for r in p._file()] == ["455009", "457347"]              # Catherine's queue


def test_a_paste_on_new_bins_keeps_the_waiting_ones_and_so_does_a_reused_free_bin(setup):
    p, clock, sheet, *_ = setup
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()   # A11 packed and freed
    sheet["orders"] = [order("453999", "A11", [("SEED WEED", "1 g")]),   # the freed bin again
                       order("454000", "A13", [("SEED WEED", "1 g")])]
    clock.t += 60
    p.charger()
    assert p.scan("A12")["commande"]["e1"] == "453614"     # still waiting, its bin not reused
    assert p._compteur()["total"] == 4


def test_a_new_paste_under_an_untouched_open_parcel_closes_it_and_a_ticked_one_stays(setup):
    p, clock, sheet, *_ = setup
    p.scan("A11")                                          # opened in the window before the reading
    sheet["orders"] = [order("457347", "A11", [("BIG BUDDHA", "2 g")])]
    clock.t += 60
    e = p.charger()
    assert e["mode"] == "scan" and "A11" in e["flash"]["texte"]
    assert p.scan("A11")["commande"]["e1"] == "457347"

    p.coche(0)                                             # ticked: the packer keeps his parcel
    sheet["orders"] = [order("457400", "A11", [("SEED WEED", "1 g")])]
    clock.t += 60
    e = p.charger()
    assert e["commande"]["e1"] == "457347" and e["commande"]["coches"] == [True]
    p.pedale(JPEG); p.valider()
    assert p.scan("A11")["commande"]["e1"] == "457400"


def test_the_bench_rereads_the_sheet_on_its_own_and_keeps_the_last_good_reading(setup):
    p, clock, sheet, reads, *_ = setup
    naps = []

    def dormir(s):
        naps.append(s)
        clock.t += s
        if len(naps) == 3:
            raise StopIteration

    sheet["orders"] = [order("457347", "A11", [("BIG BUDDHA", "2 g")])]
    with pytest.raises(StopIteration):
        p.suivre(dormir)
    assert naps == [30.0, 30.0, 30.0] and len(reads) == 3   # start-up, then every 30 s
    assert p.scan("A11")["commande"]["e1"] == "457347"      # a known bin, no scan-time reading

    def down():
        raise OSError("réseau coupé")
    p.source, naps[:] = down, []
    with pytest.raises(StopIteration):
        p.suivre(dormir)
    assert "réseau coupé" in p.etat()["chargement"]["erreur"]
    assert p.etat()["commande"]["e1"] == "457347" and p._compteur()["total"] == 1


def test_a_packed_bin_scanned_again_reopens_for_a_new_photo(setup):
    p, clock, *_ = setup
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()
    p.scan("A12")                                   # the packer moved on to the next bin
    p.ne_part_pas("Autre")
    e = p.scan("A11")                               # the photo was not good: back to A11
    assert e["mode"] == "correction" and e["commande"]["e1"] == "453615"
    assert p.coche(0)["commande"]["coches"] == [True, True]      # the list is read-only
    e = p.pedale(JPEG)
    assert e["commande"]["photo"] == "/photos/453615_2.jpg"
    assert p.valider()["mode"] == "scan"
    row = p._row("453615")
    assert row["corrige"] == 0 and row["prio"] == 0 and row["e8"] is None   # back in her queue
    shots = p.conn.execute("SELECT fichier FROM poste_photos WHERE validee=1").fetchall()
    assert [s["fichier"] for s in shots] == ["453615_2.jpg"]


def test_a_retake_opened_by_mistake_is_left_by_scanning_the_next_bin(setup):
    p, *_ = setup
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()
    assert p.scan("A11")["mode"] == "correction"
    e = p.scan("A12")
    assert e["mode"] == "ouverte" and e["commande"]["e4"] == "A12"
    assert p._photo_validee("453615")["fichier"] == "453615_1.jpg"          # untouched


def test_the_labels_print_straight_to_the_zebra(tmp_path, monkeypatch):
    """No ZDesigner (Saad, 2026-09-26): the page previews the file the click wrote and prints
    exactly it, all of it or the labels picked for a reprint."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api, zpl

    entete = ["Emplacement", "Produit report", "Quantité", "Batch", "Catégorie de produit", "VT",
              "Catégorie de produit", "Nom produit", "Poids", "DDM"]
    button.write_label_file(entete, [
        ["A13🎁", "OLIVETTE AMNESIA - 10 grammes", "1", "2113", "Résine", "1", "CBD", "OLIVETTE AMNESIA", "10", ""],
        ["A25.nt", "2g Lifter USA", "1", "4475", "Fleur", "", "CBD", "LIFTER USA", "2", ""]], tmp_path / "out")
    zebra = tmp_path / "zebra.zpl"
    cfg = {"etiquettes_dir": str(tmp_path / "out"), "etiquettes_imprimante": f"file:{zebra}",
           "etiquettes_dpi": 203}
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    with TestClient(api.app) as c:
        a = c.get("/etiquettes/apercu").json()
        assert [(e["bac"], e["nom"], e["categorie"], e["batch"], e["poids"]) for e in a["etiquettes"]] == [
            ("A13🎁", "OLIVETTE AMNESIA", "CBD", 2113, 10), ("A25.nt", "LIFTER USA", "CBD", 4475, 2)]
        assert a["stock"] == {"largeur": 74, "hauteur": 58, "dpi": 203, "source": "ZebraDesigner"}
        assert c.post("/etiquettes/imprimer", json={"lignes": None}).json() == {
            "ok": True, "imprimees": 2, "imprimante": f"file:{zebra}"}
        job = zebra.read_text(encoding="utf-8")
        assert job.count("^XA") == 2 and job.count("^PW591") == 2                 # 1 label per 74 x 58 sticker
        assert zpl._texte("A13🎁") == "A13" and "🎁" not in job                    # as ZDesigner shows it
        assert "^PR3" in job and "~SD30" in job                                   # the team's speed, contrast
        assert c.post("/etiquettes/imprimer", json={"lignes": [1, 7]}).json()["imprimees"] == 1   # a reprint
        assert zebra.read_text(encoding="utf-8").count("^XA") == 3   # 2, then 1 reprinted
        cfg["etiquettes_imprimante"] = ""
        monkeypatch.setattr(zpl, "windows_printers", lambda: ["Microsoft Print to PDF", "ZDesigner ZD421"])
        assert "introuvable" in c.post("/etiquettes/imprimer").json()["problems"][0]   # never the wrong Zebra
        monkeypatch.setattr(zpl, "windows_printers", lambda: ["ZDesigner Étiquettes CBDOO"])
        assert zpl.imprimante_equipe() == "windows:ZDesigner Étiquettes CBDOO"


def test_labels_version_a_pastes_once_and_remembers(tmp_path, monkeypatch):
    """Lukas's spec, phase B: the click takes the export, pastes it with the first bin; a
    second click on the same export makes nothing twice; a failed click marks nothing."""
    pytest.importorskip("fastapi")
    import os
    from fastapi.testclient import TestClient
    from cbdoo import api

    class Sheet:
        titles = list(button.TABS.values())

        def get(self, tab, cells):
            return [["A11"], ["A12"], ["A13"]]

        def get_many(self, ranges):
            return [self.get(*r) for r in ranges]

    export = [["Order Number"] + [""] * 43, ["453615"] + [""] * 43, ["453614"] + [""] * 43]
    runs, problems = [], []

    def run(sheet, rows, first, suffixes=None):
        runs.append((first, sorted(button.orders_in(rows))))
        return {"orders": button.orders_in(rows), "header": ["x"], "labels": [["A11"]],
                "problems": list(problems), "bins": {"453615": "A11", "453614": "A12🎁"},
                "active": ["A11", "A12", "A13"]}

    cfg = {"downloads": str(tmp_path), "etiquettes_dir": str(tmp_path / "out")}
    monkeypatch.setenv("CBDOO_DB", str(tmp_path / "api.db"))
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, cfg, Sheet(), True))
    monkeypatch.setattr(button, "find_export", lambda folder: tmp_path / "export.xlsx")
    monkeypatch.setattr(button, "read_export", lambda path: export)
    monkeypatch.setattr(button, "run", run)
    monkeypatch.setattr(os, "startfile", lambda p: None, raising=False)
    shop = {"statut": "processing"}

    class Shop:   # the website, read only: never the real one in a test
        def _get(self, path, **q):
            if "include" in q:
                return [{"number": n, "status": shop["statut"], "line_items": []}
                        for n in q["include"].split(",")]
            return [{"number": "453999", "date_created": "2000-01-01T00:00:00"}]

    monkeypatch.setattr(api, "_boutique", Shop)
    (tmp_path / "export.xlsx").write_bytes(b"")
    with TestClient(api.app) as c:
        shop["statut"] = "cancelled"   # the site says cancelled: nothing pasted, nothing marked
        refus = c.post("/etiquettes", json={"premier_bac": "a11"}).json()
        assert refus["ok"] is False and "annulée" in " ".join(refus["problems"]) and runs == []
        shop["statut"] = "processing"
        problems.append("Commande 453615 : pas de batch")
        assert c.post("/etiquettes", json={"premier_bac": "a11"}).json()["ok"] is False
        assert not (tmp_path / "etiquettes_imprimees.json").exists()   # failed click: nothing marked
        problems.clear()
        ok = c.post("/etiquettes", json={"premier_bac": "a11"}).json()
        assert ok["ok"] is True and ok["site"] == "à vérifier" and "453999" in ok["avertissements"][0]
        assert runs[-1] == ("A11", ["453614", "453615"])
        again = c.post("/etiquettes", json={"premier_bac": "A13"}).json()
        assert again["ok"] is False and "déjà" in again["problems"][0] and len(runs) == 2
        info = c.get("/etiquettes/export").json()
        assert (info["version"], info["deja"], info["premier_bac"]) == ("A", 2, "A13")
        assert 0 <= info["age_min"] < 5   # the export was written moments ago: the page does not lock
        old = os.path.getmtime(tmp_path / "export.xlsx") - 45 * 60
        os.utime(tmp_path / "export.xlsx", (old, old))
        assert c.get("/etiquettes/export").json()["age_min"] >= 45   # past 30: the page locks until « Actualiser »
    journal = (tmp_path / "out" / "journal.csv").read_text(encoding="utf-8-sig").splitlines()
    assert journal[0].startswith("date;export;commande") and len(journal) == 1 + 2 + 2 + 2
    assert "annulée" in journal[1] and journal[-1].endswith(";à vérifier;fichier écrit")


def test_the_camera_ticks_the_parcel_once_every_bag_is_seen(tmp_path):
    from cbdoo.qrcam import bilan
    a11 = {**order("453615", "A11", [("SEED WEED", "10 g"), ("SEED WEED", "10 g")]), "attendu": 2}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(),
              source=lambda: [a11, order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")])])
    p.charger()
    p.scan("A11")
    assert p.camera(bilan([])) is None                                # nothing read, no push
    e = p.camera(bilan(["453615-1/2", "453614-1/1"]))                 # bag 1, and a stranger
    assert e["commande"]["camera"] == {"vus": [1], "n": 2} and not any(e["commande"]["coches"])
    assert "453614" in e["flash"]["texte"]
    assert p.camera(bilan(["453615-1/2"])) is None                    # nothing new: no push
    e = p.camera(bilan(["453615-2/2"]))                               # bag 1 now covered, still counted
    assert all(e["commande"]["coches"]) and e["commande"]["compte"]["fait"]
    assert p.pedale(JPEG)["commande"]["photo"]                        # straight to the photo


def test_labels_that_disagree_with_the_order_tick_nothing(setup):
    from cbdoo.qrcam import bilan
    p, *_ = setup
    p.scan("A11")                                                     # 2 lines
    e = p.camera(bilan(["453615-1/3", "453615-2/3", "453615-3/3"]))
    assert "3 sachets" in e["flash"]["texte"] and not all(e["commande"]["coches"])


# -- Jay's SAV notes: before the export the bench's list follows them, after it a red band --

def test_the_benchs_list_follows_jays_note_in_the_export():
    T = button.TABS
    feuille = Feuille({
        T["paste"]: [["Order Number", "Order Status", "Order Date", "Customer Note", "Shipping Method Title"],
                     ["453615", "processing", "", "Ajouter 10 g WHITE WIDOW V3 ; retirer 10 g SEED WEED.",
                      "GLS Domicile"]],
        T["first_bin"]: [], T["active_bins"]: [], T["kdo"]: [], T["boxes"]: [],
        T["report"]: [["Emplacement"], ["", "", "sum"],
                      ["A11", "SEED WEED - 10 grammes", "2", "4429", "Fleur", "2", "CBD", "SEED WEED", "10"]],
        T["order_bins"]: [["453615", "A11"]],
        button.PRODUCT_DB_TAB: [["", "", "Type principal", "Type secondaire", "Nom produit", "DDM"],
                                ["4471", "2", "Fleur", "CBD", "WHITE WIDOW V3", "DDM: 03/2028"]],
    })
    [c] = commandes_de_la_feuille(feuille)
    assert sorted(map(tuple, c["lignes"])) == [("SEED WEED", "10 g", False), ("WHITE WIDOW V3", "10 g", False)]
    assert c["attendu"] == 2 and c["note"].startswith("Ajouter 10 g WHITE WIDOW V3")


def test_a_note_written_after_the_export_is_a_red_band_and_the_count_follows(tmp_path, monkeypatch):
    import types
    from cbdoo import poste as module
    # the shop is read beside the scan (a thread, the band reaches the tablet by the push); here at once
    monkeypatch.setattr(module.threading, "Thread",
                        lambda target, args, daemon: types.SimpleNamespace(start=lambda: target(*args)))
    site = {"453615": "Ajouter 10 g WHITE WIDOW V3.",
            "453614": "Ajouter 10 g WHITE WIDOW V3. Retirer 6 g OLIVETTE AMNESIA ; ajouter Grinder."}
    commandes = [dict(order("453615", "A11", [("SEED WEED", "10 g")]), attendu=1,
                      note="Ajouter 10 g WHITE WIDOW V3."),                     # already in the export
                 dict(order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")]), attendu=1, note="")]
    published = []
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes,
              publish=published.append, note_site=site.__getitem__)
    p.charger()
    p.scan("A11")
    assert p.etat()["commande"]["sav"] is None                    # the export had it: nothing new
    p.quitter()
    p.scan("A12")
    sav = {"lignes": ["Ajouter 10 g WHITE WIDOW V3", "Retirer 6 g OLIVETTE AMNESIA", "ajouter Grinder"],
           "delta": 1}                                            # +1 bag, -1 bag, +1 grinder (counted too)
    assert p.etat()["commande"]["sav"] == sav and published[-1]["commande"]["sav"] == sav
    p.coche(0)
    assert p.compter(2)["commande"]["compte"]["fait"] is True

    p.quitter()
    site["453614"] = "Ajouter 2 × 1 g GORILLA GLUE."
    p.scan("A12")                                                 # still ticked from before
    assert p.etat()["commande"]["sav"]["delta"] == 2
    assert p.compter(1)["commande"]["compte"]["fait"] is False    # the export's 1 bag is no longer right
    assert p.compter(3)["commande"]["compte"]["fait"] is True

    # a box removed after the export: one thing less in the bin; a thing the order never had: nothing
    site["453614"] = "Retirer BOX PARTAGE ; retirer Grinder."
    commandes[1]["lignes"] += [["BOX PARTAGE", "10 g", False]]
    p.quitter()
    p.charger()
    p.scan("A12")
    assert p.etat()["commande"]["sav"]["delta"] == -1

    p.quitter()
    p.note_site = lambda e1: (_ for _ in ()).throw(OSError("timeout"))
    p.scan("A12")
    assert p.etat()["commande"]["sav"] is None                    # a shop that does not answer: as exported


def test_the_zebra_prints_one_label_per_bag(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api

    entete = ["Emplacement", "Produit report", "Quantité", "Batch", "Catégorie de produit", "VT",
              "Catégorie de produit", "Nom produit", "Poids", "DDM"]
    button.write_label_file(entete, [
        ["A11", "SEED WEED - 10 grammes", "2", "4429", "Fleur", "2", "CBD", "SEED WEED", "10", ""],
        ["A12", "OLIVETTE AMNESIA - 6 grammes", "1", "2113", "Résine", "1", "CBD", "OLIVETTE AMNESIA", "6", ""]],
        tmp_path / "out")
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: {"etiquettes_dir": str(tmp_path / "out")})
    with TestClient(api.app) as c:
        a = c.get("/etiquettes/apercu").json()["etiquettes"]
    assert [(e["bac"], e["nom"]) for e in a] == [("A11", "SEED WEED"), ("A11", "SEED WEED"),
                                                 ("A12", "OLIVETTE AMNESIA")]
