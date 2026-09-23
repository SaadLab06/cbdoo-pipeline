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
    assert p.scan("A12", alt="Q12")["flash"]["texte"] == "Terminez le colis en cours"


def test_a_second_touch_unticks(setup):
    p, *_ = setup
    p.scan("A11")
    p.coche(0)
    assert p.coche(0)["commande"]["coches"] == [False, False]
    with pytest.raises(StationError):
        p.coche(5)


def test_another_bin_while_a_parcel_is_open_is_refused_for_3_seconds(setup):
    p, clock, *_ = setup
    p.scan("A11")
    e = p.scan("A12")
    assert e["commande"]["e4"] == "A11" and e["flash"]["texte"] == "Terminez le colis en cours"
    assert p.scan("A11")["commande"]["e4"] == "A11"   # the same bin again: nothing
    clock.t += 3.1
    assert p.etat()["flash"] is None


def test_the_pedal_on_the_green_screen_retakes_and_keeps_the_first_time(setup):
    p, clock, *_ = setup
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()
    first = p._row("453615")["e7"]
    clock.t += 60
    assert p.scan("A11")["mode"] == "vert"            # a finished bin is freed: ignored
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
    assert p.scan("A11")["mode"] == "scan" and p.scan("A12")["mode"] == "scan"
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
    assert e["commande"]["e4"] == "A12" and e["flash"]["texte"] == "Terminez le colis en cours"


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
