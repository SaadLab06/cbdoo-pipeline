"""The expedition station v1, against Lukas's mockup (html/poste-expedition-lot1-6.html).

No Google, no camera: the sheet is a dict, the clock is a number, the photo is 3 bytes.
"""

import json
import re
import sqlite3
import threading

import pytest

from cbdoo import db
from cbdoo.poste import ERREUR, OK, Poste, commandes_de_la_feuille, transporteur, button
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
    assert e["compteur"]["fait"] == 1 and e["compteur"]["transporteurs"]["GLS"] == {"fait": 1, "total": 1, "controle": 0}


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


# -- a parcel photographed and not validated is never dropped (bug 3, 2026-10-12) ------------------
# The real rows of 2026-10-12 (software/History/cbdoo.db): 458910 (C13) and 458922 (C25) ticked,
# counted and photographed twice, then left by another bin and « Oui » (station.log 360627-360675 and
# 362497-362518); A22 458810 and A34 458856 are the half-packed parcels the packer went back to.
DOUZE_OCT = [
    {"e1": "458910", "e2": "GLS", "e4": "C13", "attendu": 5, "client": "Marie Curie",
     "lignes": [["ORIGINAL AFGHAN", "2 g", False], ["ICE O LATOR HASH", "2 g", False], ["STATIC", "2 g", False],
                ["3X FILTRÉ 80%", "4 g", False], ["AMNESIA HAZE", "4 g", True]]},
    {"e1": "458922", "e2": "GLS", "e4": "C25", "attendu": 2,
     "lignes": [["AMNESIA HAZE", "2 g", True], ["AK-47 CBD", "20 g", False]]},
    {"e1": "458810", "e2": "Chronopost", "e4": "A22", "attendu": 6,
     "lignes": [["WHITE WIDOW V3", "1 g", False], ["MOBYDICK", "1 g", False], ["AMNESIA HAZE", "2 g", True],
                ["SMALL BUD EMERALD JACK", "4 g", False], ["SMALL BUD SHIVA HAZE", "4 g", False],
                ["TRIM SOLEIL", "20 g", False]]},
    {"e1": "458856", "e2": "Chronopost", "e4": "A34", "attendu": 3,
     "lignes": [["AMNESIA HAZE", "4 g", True], ["TROPICAL LEMON", "20 g", False], ["AK-47 CBD", "20 g", False]]},
]


def _douze_oct(tmp_path):
    """The bench at 14:12:33 on 2026-10-12 (458910's first photo), with the journal on."""
    from datetime import datetime
    from cbdoo.journal import Journal
    clock = Clock(datetime(2026, 10, 12, 14, 12, 33).timestamp())
    sheet = {"orders": [dict(o) for o in DOUZE_OCT]}
    conn = db.connect(tmp_path / "p.db")
    j = Journal(conn, tmp_path / "photos", envoyer=lambda c: None)
    p = Poste(conn, tmp_path / "photos", source=lambda: sheet["orders"], now=clock, journal=j)
    p.charger()
    return p, clock, sheet


def _photos(p, bac):
    """What the packer did on C13 and C25: every line ticked, the count, both pedal presses."""
    e = p.scan(bac)
    for i, ok in enumerate(e["commande"]["coches"]):
        if not ok:
            p.coche(i)
    p.compter(p._row(e["commande"]["e1"])["attendu"])
    p.pedale(JPEG, suite_etiquette=True)
    return p.pedale_etiquette(JPEG)


def _ligne_journal(p, ref):
    r = p.conn.execute("SELECT charge FROM poste_journal WHERE ref=?", (ref,)).fetchone()
    return json.loads(r[0]) if r else None


def test_the_458910_bin_switch_never_drops_a_photographed_parcel(tmp_path):
    p, *_ = _douze_oct(tmp_path)
    p.scan("A22")
    for i in range(5):                                        # 5 of 6, then C13: nothing photographed,
        p.coche(i)                                            # the plain question, as before
    e = p.scan("C13")
    assert e["bascule"] == "C13" and e["avertir"] is None
    assert p.basculer(True)["commande"]["e1"] == "458910"
    e = _photos(p, "C13")
    assert e["commande"]["photo"] and e["commande"]["photo_etiquette"]

    e = p.scan("A22")                                         # 14:13, the next bin on the laptop scanner
    assert e["commande"]["e1"] == "458910" and e["bascule"] == "A22"
    assert e["avertir"] == {"vers": "A22", "valider": True}
    e = p.basculer(True)                                      # « Oui » from a page of before: never a drop
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "458910" and e["bascule"] is None
    assert e["flash"]["texte"].startswith("Colis 458910 pas validé")
    row = p._row("458910")
    assert row["e7"] is None and row["lot"] == p._lot() and _ligne_journal(p, "458910-expedie") is None
    p.scan("A22")
    e = p.basculer(False)                                     # « Continuer ce colis »
    assert e["commande"]["e1"] == "458910" and e["bascule"] is None and e["avertir"] is None

    e = p.quitter()                                           # « Retour au scan » asks too
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "458910"
    assert e["avertir"] == {"vers": None, "valider": True}
    e = p.scan("C13")                                         # its own bin: he stays, the question goes
    assert e["avertir"] is None and e["mode"] == "ouverte"
    p.quitter()
    assert p.basculer(False)["avertir"] is None               # « Continuer ce colis » there too
    assert p.etat()["commande"]["e1"] == "458910"


def test_valider_puis_passer_records_the_parcel_as_valider_does_then_opens_the_next_bin(tmp_path):
    p, *_ = _douze_oct(tmp_path / "bascule")
    _photos(p, "C13")
    p.scan("A22")
    e = p.basculer(True, valider=True)                        # « Valider puis passer au bac A22 »
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "458810" and e["avertir"] is None
    # no green screen on the way: its sack is said on A22's screen
    assert e["flash"] == {"texte": "Colis 458910 validé : déposez-le dans le sac GLS", "ms": 8000, "info": True}
    assert e["compteur"]["fait"] == 1 and [r["e1"] for r in p._file()] == ["458910"]   # Catherine's queue

    twin, *_ = _douze_oct(tmp_path / "valider")               # the same parcel, « Valider la photo »
    _photos(twin, "C13")
    assert twin.valider()["mode"] == "vert"
    cols = ("e7", "e8", "e8_a", "file_t", "prio", "corrige", "note_emballe", "sav_coches", "e10")
    assert {k: p._row("458910")[k] for k in cols} == {k: twin._row("458910")[k] for k in cols}
    assert p._row("458910")["e7"] == "2026-10-12 14:12:33"
    photos = "SELECT fichier, validee FROM poste_photos WHERE e1='458910' ORDER BY id"
    assert [tuple(r) for r in p.conn.execute(photos)] == [tuple(r) for r in twin.conn.execute(photos)] \
        == [("458910_1.jpg", 1), ("458910_1_etiquette.jpg", 0)]
    ligne = _ligne_journal(p, "458910-expedie")                # queued for Drive and the sheet
    assert ligne == _ligne_journal(twin, "458910-expedie")
    assert ligne["statut"] == "Expédié" and ligne["photo"] == "458910_1.jpg"
    assert ligne["photo_etiquette"] == "458910_1_etiquette.jpg" and ligne["articles"] == 5


def test_valider_puis_passer_is_offered_only_when_valider_would_go_through(tmp_path):
    p, *_ = _douze_oct(tmp_path)
    p.scan("C13")
    for i in range(5):
        p.coche(i)
    p.compter(5)
    p.pedale(JPEG, suite_etiquette=True)                      # the label still not taken yet
    e = p.scan("A22")
    assert e["avertir"] == {"vers": "A22", "valider": False}
    e = p.basculer(True, valider=True)                        # sent anyway (a screen a moment old)
    assert e["commande"]["e1"] == "458910" and e["bascule"] == "A22"   # refused: the question stays
    assert e["flash"]["texte"] == "Appuyez encore sur la pédale : il manque la photo de l'étiquette"
    assert p._row("458910")["e7"] is None
    assert p.pedale_etiquette(JPEG)["avertir"] == {"vers": "A22", "valider": True}


def test_ne_part_pas_on_the_question_sets_it_aside_as_before(tmp_path):
    p, *_ = _douze_oct(tmp_path)
    _photos(p, "C13")
    p.scan("A22")
    e = p.ne_part_pas("Autre")                                # from « Passer au bac A22 ? »: A22 opens next
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "458810"
    row = p._row("458910")
    assert (row["e10"], row["e10_jour"], row["e7"]) == ("Autre", "2026-10-12", None)
    assert _ligne_journal(p, "458910-nepart")["raison"] == "Autre"
    assert _ligne_journal(p, "458910-expedie") is None
    assert e["compteur"]["total"] == 3 and e["oublies"] == []   # left today's count, held back on purpose
    p.quitter()                                               # A22 has no photo: closes, as before
    _photos(p, "C25")
    assert p.quitter()["avertir"] == {"vers": None, "valider": True}
    e = p.ne_part_pas("Produit manquant")                     # from « Retour au scan »: the scan screen
    assert e["mode"] == "scan" and e["commande"] is None and p._row("458922")["e10"] == "Produit manquant"


def test_the_oublies_list_names_todays_parcels_photographed_and_not_validated(tmp_path):
    """The 98 / 101 of 2026-10-12 named nobody: 458883, 458910 and 458922 had to be found in the DB."""
    p, clock, _ = _douze_oct(tmp_path)
    _photos(p, "C13")
    assert p.etat()["oublies"] == []                          # open on the bench: on screen, not forgotten
    p.cur, p.mode = None, "scan"                              # left (a restart, or a station of before)
    clock.t += 17 * 60
    _photos(p, "C25")
    p.cur, p.mode = None, "scan"
    assert p.etat()["oublies"] == [
        {"e1": "458910", "e4": "C13", "e2": "GLS", "client": "Marie Curie", "prise": "14:12", "bac_pris": False},
        {"e1": "458922", "e4": "C25", "e2": "GLS", "client": "", "prise": "14:29", "bac_pris": False}]
    assert p.scan("C13")["oublies"][0]["e1"] == "458922"     # scanned again: its photo and count are there
    assert p.valider()["mode"] == "vert"
    p.scan("C25")
    assert p.ne_part_pas("Autre")["oublies"] == []            # validated, or held back on purpose
    _photos(p, "A34")
    p.cur, p.mode = None, "scan"
    assert [o["e1"] for o in p.etat()["oublies"]] == ["458856"]
    clock.t += DAY                                            # the next day it is still listed, its day said
    assert [(o["e1"], o["prise"]) for o in p.etat()["oublies"]] == [("458856", "12/10 14:29")]


def test_a_later_paste_on_its_bin_keeps_a_photographed_parcel_and_its_number_opens_it(tmp_path):
    """458527 (A01, 2026-10-08): photographed, left by a bin switch, then a later paste took A01 and
    _remplacer sent it to lot 0: out of the count, and no scan could open it again. The bin is the new
    order's (458901 blocked 458950, 2026-10-12): the photographed one opens by its number."""
    p, clock, sheet = _douze_oct(tmp_path)
    _photos(p, "C13")
    p.cur, p.mode = None, "scan"
    sheet["orders"] = [order("459000", "C13", [("BIG BUDDHA", "2 g")]), order("459001", "C25", [("SEED WEED", "1 g")])]
    clock.t += 60
    p.charger()
    assert p._row("458910")["lot"] == p._lot()                # kept, photo and all
    assert p._row("458922")["lot"] == 0                       # not photographed: gone with its paste, as before
    assert p._compteur()["total"] == 3 and [o["e1"] for o in p.etat()["oublies"]] == ["458910"]
    assert p.scan("C13")["commande"]["e1"] == "459000"        # the bin holds the new order's bags
    p.quitter()
    e = p.scan("458910")                                      # typed on the laptop: photo and count kept
    assert e["commande"]["e1"] == "458910" and e["commande"]["photo"] and e["compteur"]["fait"] == 0
    assert p.valider()["mode"] == "vert"


def test_the_pas_valides_list_says_when_its_bin_now_opens_another_order(tmp_path):
    """T25 polish: the list said « Scannez le bac » for a parcel whose bin a later paste gave to another
    order, and that scan opened the new order. bac_pris: the bin's scan opens another order, the page then
    says to type the order number instead."""
    p, clock, sheet = _douze_oct(tmp_path)
    _photos(p, "C13")
    p.cur, p.mode = None, "scan"
    assert [(o["e1"], o["bac_pris"]) for o in p.etat()["oublies"]] == [("458910", False)]   # C13 opens it
    sheet["orders"] = [order("459000", "C13", [("BIG BUDDHA", "2 g")])]
    clock.t += 60
    p.charger()
    assert [(o["e1"], o["bac_pris"]) for o in p.etat()["oublies"]] == [("458910", True)]
    e = p.scan("C13")
    assert e["commande"]["e1"] == "459000"                    # the scan is the new order's, as the list says
    p.coche(0); p.pedale(JPEG); p.valider()
    p.quitter()
    assert [(o["e1"], o["bac_pris"]) for o in p.etat()["oublies"]] == [("458910", False)]   # packed: C13 is free
    assert p.scan("C13")["commande"]["e1"] == "458910"


def test_a_busy_database_never_fails_the_screens_reads(tmp_path, capsys):
    """T25 polish: etat() and controle_etat() carry an earlier day's unfinished work over through _reporter,
    an UPDATE. Another writer holding the database past the wait made it raise, and GET /poste/etat or
    /controle/etat answer 500. Skipped this time with one line in the log, done at the next look."""
    from datetime import datetime
    clock = Clock(datetime(2026, 10, 12, 14, 0).timestamp())
    sheet = {"orders": [order("458910", "C13", [("SEED WEED", "1 g")])]}
    conn = db.connect(tmp_path / "p.db")
    p = Poste(conn, tmp_path / "photos", source=lambda: sheet["orders"], now=clock)
    p.charger()
    p.scan("C13"); p.coche(0); p.pedale(JPEG)
    p.cur, p.mode = None, "scan"                              # photographed, never validated, left
    clock.t += DAY                                            # the next morning: carried over at the first look
    conn.execute("PRAGMA busy_timeout = 0")                   # the 5 s wait, run out at once
    capsys.readouterr()
    autre = sqlite3.connect(str(tmp_path / "p.db"), timeout=0)
    autre.execute("BEGIN IMMEDIATE")                          # another writer holds the database
    try:
        e = p.etat()
        assert e["mode"] == "scan" and e["oublies"] == []     # not carried over this time
        lignes = capsys.readouterr().out.splitlines()
        assert len(lignes) == 1 and lignes[0].startswith("[cbdoo]") and "locked" in lignes[0], lignes
        assert p.controle_etat()["attente"] == 0
        assert len(capsys.readouterr().out.splitlines()) == 1
    finally:
        autre.rollback()
        autre.close()
    assert [o["e1"] for o in p.etat()["oublies"]] == ["458910"]   # the next look does it
    assert p._row("458910")["lot"] == p._lot() and capsys.readouterr().out == ""


def test_valider_puis_passer_over_http(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    api.line = LineService(Config(db_path=str(tmp_path / "api.db"), photos_dir=str(tmp_path / "photos"),
                                  dry_run=True), printer=lambda z: None, motion=FakeGantry())
    api.poste, *_ = _douze_oct(tmp_path)
    try:
        with TestClient(api.app) as c:
            _photos(api.poste, "C13")
            assert c.post("/poste/scan", json={"code": "A22"}).json()["avertir"]["vers"] == "A22"
            assert c.post("/poste/basculer", json={"oui": True}).json()["commande"]["e1"] == "458910"
            assert c.post("/poste/quitter").json()["avertir"] == {"vers": None, "valider": True}
            assert c.post("/poste/basculer", json={"oui": False}).json()["avertir"] is None
            c.post("/poste/scan", json={"code": "A22"})
            e = c.post("/poste/basculer", json={"oui": True, "valider": True}).json()
            assert e["commande"]["e1"] == "458810" and api.poste._row("458910")["e7"]
    finally:
        api.poste = None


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
    assert p.scan("A12")["commande"]["e1"] == "453614"   # scanned again: taken back (the missing bag came)
    p.quitter()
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
    assert p.scan("A12")["commande"]["e1"] == "453614"  # set aside: taken back, known without a reading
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


def test_a_reading_that_fails_halfway_is_rolled_back(setup):
    """2026-10-07: an order that raised halfway through a reading left the rows before it written
    but not committed, and the database locked for the journal until the next tick committed them."""
    p, clock, sheet, *_ = setup
    sheet["orders"] = [dict(sheet["orders"][0], e4="A20"), {"e1": "453999", "lignes": []}]   # no carrier, no bin
    with pytest.raises(KeyError):
        p.charger()
    assert not p.conn.in_transaction
    assert p.conn.execute("SELECT e4 FROM poste_commandes WHERE e1='453615'").fetchone()[0] == "A11"


def test_a_write_that_finds_the_database_locked_does_not_shut_the_bench_out(setup):
    """2026-10-07: a write that timed out left the connection inside its transaction; the screens'
    next read pinned an old snapshot and, once the journal had written anything, every later tick,
    photo or Valider failed at once with "database is locked" until a restart."""
    p, *_, tmp = setup
    p.conn.execute("PRAGMA busy_timeout = 50")         # the bench waits 5 s; the test need not
    p.scan("A11")
    autre = db.connect(tmp / "p.db")                    # the journal's own connection, say
    autre.execute("BEGIN IMMEDIATE")                    # holding the database
    with pytest.raises(sqlite3.OperationalError):
        p.coche(0)
    autre.rollback()
    assert not p.conn.in_transaction
    p.etat()                                            # both screens read
    with autre:                                         # and the journal writes a row
        autre.execute("UPDATE poste_commandes SET client='X' WHERE e1='453614'")
    assert p.coche(0)["commande"]["coches"] == [True, False]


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


def test_each_press_logs_its_times_and_the_station_pedal_reaches_the_screens(tmp_path, capsys):
    """2026-10-13, « images still slow »: each press leaves one line in station.log with the bench's
    own times, read instead of guessed; a forged ?ms never reaches the log. F13 caught by the station
    (pedale_globale) is logged and pushed, so the bench window takes the photo from behind any window."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    api.line = LineService(Config(db_path=str(tmp_path / "api.db"), photos_dir=str(tmp_path / "photos"),
                                  dry_run=True), printer=lambda z: None, motion=FakeGantry())
    api.poste = p = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos",
                          source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")])])
    p.charger()
    try:
        with TestClient(api.app) as c:
            c.post("/poste/scan", json={"code": "A11"})
            c.post("/poste/coche/0")
            jpeg = {"content": JPEG, "headers": {"content-type": "image/jpeg"}}
            assert c.post("/poste/pedale?ms=1840-310", **jpeg).json()["commande"]["photo"]
            c.post("/poste/pedale?etiquette_seule=1&ms=2600-290", **jpeg)
            c.post("/poste/pedale?ms=1%0A2026-01-01%20faux", **jpeg)
            api._appui_pedale()   # no bench window: said on the screens, never a press lost in silence
            assert "fenêtre du poste est fermée" in c.get("/poste/etat").json()["flash"]["texte"]
            with c.websocket_connect("/ws") as banc:
                banc.send_text("banc")
                banc.send_text("ping")
                assert banc.receive_json() == {"topic": "pong"}   # "banc" taken in before the press
                api._appui_pedale()
                assert banc.receive_json() == {"topic": "pedale"}
            assert not api._bancs, "a bench window gone is forgotten"
        out = capsys.readouterr().out
        assert re.search(r"pedale : colis photo 1840 ms, copie 310 ms, envoi\+poste \d+ ms", out)
        assert re.search(r"pedale : etiquette photo 2600 ms, copie 290 ms", out)
        assert "faux" not in out and out.count("pedale : colis") == 1
        assert re.search(r"\d\d:\d\d:\d\d pedale : appui, fenetre du poste fermee", out)
        assert re.search(r"\d\d:\d\d:\d\d pedale : appui$", out, re.MULTILINE)
    finally:
        api.poste = None


def test_one_pedal_press_keeps_both_cameras_and_catherine_sees_both(tmp_path):
    """2026-10-04: a second camera films the shipping label. One press sends both stills (parcel
    then label, each with its light copy); they stay paired, a retake replaces both, a bad label
    still never costs the parcel photo, and Catherine's parcel carries both."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    colis, petit, etq, petit2 = JPEG + b"COLIS" * 50, JPEG + b"c", JPEG + b"ETIQ" * 40, JPEG + b"e"
    api.line = LineService(Config(db_path=str(tmp_path / "api.db"), photos_dir=str(tmp_path / "photos"),
                                  dry_run=True), printer=lambda z: None, motion=FakeGantry())
    api.poste = p = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos",
                          source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")])])
    p.charger()
    try:
        with TestClient(api.app) as c:
            c.post("/poste/scan", json={"code": "A11"})
            c.post("/poste/coche/0")
            q = f"apercu={len(petit)}&etiquette_apercu={len(petit2)}&etiquette={len(etq)}"
            cmd = c.post("/poste/pedale?" + q, content=petit + colis + petit2 + etq,
                         headers={"content-type": "image/jpeg"}).json()["commande"]
            assert c.get(cmd["photo"]).content == petit and c.get(cmd["photo_hd"]).content == colis
            assert c.get(cmd["photo_etiquette"]).content == petit2
            assert c.get(cmd["photo_etiquette_hd"]).content == etq == (tmp_path / "photos" / "453615_1_etiquette.jpg").read_bytes()
            # sizes that do not add up: refused, nothing half-saved
            assert c.post("/poste/pedale?etiquette=999999", content=colis).status_code >= 400
            # a retake with the parcel camera only: the new photo has no label shot of its own
            cmd = c.post("/poste/pedale", content=colis).json()["commande"]
            assert cmd["photo"] == "/photos/453615_2.jpg" and cmd["photo_etiquette"] is None
            # a label still that is not a JPEG: the parcel photo is kept, the packer is told
            e = c.post(f"/poste/pedale?etiquette=5", content=colis + b"xxxxx").json()
            assert e["commande"]["photo"] == "/photos/453615_3.jpg" and e["commande"]["photo_etiquette"] is None
            assert "Pas de photo de l'étiquette" in e["flash"]["texte"] and e["commande"]["etiquette_manque"]
            # the label camera set up but gave nothing (unplugged): the laptop says so, the tablet shows it
            e = c.post("/poste/pedale?etiquette_manque=1", content=colis).json()
            assert e["commande"]["photo"] == "/photos/453615_4.jpg" and e["commande"]["etiquette_manque"] is True
            assert "Pas de photo de l'étiquette" in e["flash"]["texte"]
            cmd = c.post("/poste/pedale?" + q, content=petit + colis + petit2 + etq).json()["commande"]
            assert cmd["photo"] == "/photos/453615_5.apercu.jpg" and cmd["etiquette_manque"] is False
            assert cmd["photo_etiquette"] == "/photos/453615_5_etiquette.apercu.jpg"
            c.post("/poste/valider")
            e = p.controle_etat()["colis"]
            assert (e["photo"], e["photo_etiquette"]) == ("/photos/453615_5.apercu.jpg", "/photos/453615_5_etiquette.apercu.jpg")
            assert e["photo_etiquette_hd"] == "/photos/453615_5_etiquette.jpg"
            assert p._nom_photo("453615") == "453615_5.jpg"   # the journal's photo stays the parcel's
            ctrl = c.get("/controle").text
            assert 'id="photo-etq"' in ctrl and "photo_etiquette_hd" in ctrl
    finally:
        api.poste = None


def test_the_label_photo_is_its_own_pedal_press(tmp_path):
    """Saad, 2026-10-05: the two cameras never stream together, so press 1 = the parcel, press 2 =
    the label. « Valider » waits for the label (or for a label camera that said it failed)."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    colis, etq, petit = JPEG + b"COLIS", JPEG + b"ETIQ", JPEG + b"e"
    api.line = LineService(Config(db_path=str(tmp_path / "api.db"), photos_dir=str(tmp_path / "photos"),
                                  dry_run=True), printer=lambda z: None, motion=FakeGantry())
    api.poste = p = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos",
                          source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")])])
    p.charger()
    try:
        with TestClient(api.app) as c:
            c.post("/poste/scan", json={"code": "A11"})
            c.post("/poste/coche/0")
            cmd = c.post("/poste/pedale?suite=etiquette", content=colis).json()["commande"]
            assert cmd["photo"] == "/photos/453615_1.jpg" and cmd["etiquette_attendue"] is True
            e = c.post("/poste/valider").json()
            assert e["mode"] == "ouverte" and "étiquette" in e["flash"]["texte"]      # not before the label
            cmd = c.post(f"/poste/pedale?etiquette_seule=1&apercu={len(petit)}", content=petit + etq).json()["commande"]
            assert cmd["photo_etiquette"] == "/photos/453615_1_etiquette.apercu.jpg" and cmd["etiquette_attendue"] is False
            assert c.get(cmd["photo_etiquette_hd"]).content == etq
            # a label retake: a new name, never the old picture under the same URL
            cmd = c.post("/poste/pedale?etiquette_seule=1", content=etq + b"2").json()["commande"]
            assert cmd["photo_etiquette"] == "/photos/453615_1_etiquette2.jpg"
            assert c.post("/poste/valider").json()["mode"] == "vert"
            assert p.controle_etat()["colis"]["photo_etiquette_hd"] == "/photos/453615_1_etiquette2.jpg"
            # the next parcel photo (a retake from the green screen) waits for its own label again
            cmd = c.post("/poste/pedale?suite=etiquette", content=colis).json()["commande"]
            assert cmd["photo"] == "/photos/453615_2.jpg" and cmd["etiquette_attendue"] and cmd["photo_etiquette"] is None
            # the label camera gave nothing: said on the tablet, Catherine gets an empty frame, « Valider » allowed
            e = c.post("/poste/pedale?etiquette_seule=1&etiquette_manque=NotReadableError", json={}).json()
            assert e["commande"]["etiquette_manque"] and not e["commande"]["etiquette_attendue"]
            assert "port USB" in e["flash"]["texte"]
            assert c.post("/poste/valider").json()["mode"] == "vert"
            # no label camera chosen on the laptop (T57): said with what to do, never one photo in silence
            e = c.post("/poste/pedale?etiquette_manque=reglage", content=colis).json()
            assert e["commande"]["etiquette_manque"] and not e["commande"]["etiquette_attendue"]
            assert e["commande"]["etiquette_reglage"]   # the tablet's card names the setting, not « appuyez »
            assert "Vérifier les appareils" in e["flash"]["texte"]
            assert c.post("/poste/valider").json()["mode"] == "vert"
    finally:
        api.poste = None


def test_the_tablet_shows_the_orders_note(tmp_path):
    p = Poste(db.connect(tmp_path / "n.db"), tmp_path / "photos", now=Clock(),
              source=lambda: [dict(order("453615", "A11", [("SEED WEED", "10 g")]), note="  Merci de bien emballer  "),
                              order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")])])
    p.charger()
    assert p.scan("A11")["commande"]["note"] == "Merci de bien emballer"
    p.quitter()
    assert p.scan("A12")["commande"]["note"] is None   # no note: nothing drawn


def test_a_test_parcel_comes_off_the_bench(setup):
    """Saad, 2026-10-04: a finished test parcel taken off from « Test du poste », photos, files
    and unsent journal row included; still in the sheet, it comes back as an order to pack."""
    p, clock, sheet, reads, published, tmp = setup
    p.scan("A12")
    p.coche(0)
    p.pedale(JPEG, JPEG + b"c", JPEG + b"etq", JPEG + b"e")
    p.valider()
    p.conn.execute("CREATE TABLE IF NOT EXISTS poste_journal (ref TEXT PRIMARY KEY, charge TEXT NOT NULL,"
                   " envoye TEXT, erreur TEXT)")
    p.conn.execute("INSERT INTO poste_journal (ref, charge) VALUES ('453614-expedie', '{}')")
    assert [c["e1"] for c in p.termines()] == ["453614"]
    assert sorted(f.name for f in (tmp / "photos").iterdir()) == [
        "453614_1.apercu.jpg", "453614_1.jpg", "453614_1_etiquette.apercu.jpg", "453614_1_etiquette.jpg"]
    for nom in ("453614_1.carte.jpg", "453614_1_etiquette.carte.jpg"):   # the cards' copies a screen asked for
        (tmp / "photos" / nom).write_bytes(JPEG)
    r = p.supprimer("453614")
    assert r == {"ok": True, "e1": "453614", "journal_envoye": False}
    assert p.termines() == [] and list((tmp / "photos").iterdir()) == []
    assert p.conn.execute("SELECT COUNT(*) FROM poste_journal").fetchone()[0] == 0
    assert p.etat()["compteur"]["fait"] == 0
    assert p.supprimer("453614")["ok"] is False
    p.charger()                                       # still in the sheet: back as an order to pack
    assert p.scan("A12")["commande"]["termine"] is False
    p.coche(0)
    # packed for real: never the deleted test photo's name, or Catherine's open page would keep that picture
    assert p.pedale(JPEG)["commande"]["photo"] == "/photos/453614_2.jpg"
    assert p.supprimer("453614")["ok"] and p.etat()["mode"] == "scan"   # the open parcel closes


def poste_imprimante(tmp_path, etiquette, imprimer=None):
    printed = []
    p = Poste(db.connect(tmp_path / "e.db"), tmp_path / "photos", now=Clock(),
              source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")], e2="Colissimo"),
                              order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")])],
              etiquette=etiquette, imprimer=imprimer or printed.append)
    p.charger()
    return p, printed


def poste_au_scan(tmp_path, au_scan):
    p = Poste(db.connect(tmp_path / "e.db"), tmp_path / "photos", now=Clock(), au_scan=au_scan,
              source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")], e2="Colissimo"),
                              order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")])])
    p.charger()
    return p


def fini_au_scan(p):
    """The scan's print thread, finished: a thing that must NOT happen cannot be seen by waiting for it."""
    for t in threading.enumerate():
        if getattr(t, "_target", None) == p._imprimer_au_scan:
            t.join(5)


def test_the_bin_scan_prints_the_carrier_label_without_waiting_for_it_and_only_once(tmp_path):
    demande, libre, asked = threading.Event(), threading.Event(), []

    def au_scan(e1):
        asked.append(e1)
        demande.set()
        assert libre.wait(5)
        return {"ok": True}

    p = poste_au_scan(tmp_path, au_scan)
    assert p.scan("A11")["mode"] == "ouverte"                # back before the printer has answered
    assert demande.wait(5) and asked == ["453615"]
    libre.set()
    fini_au_scan(p)
    p._fermer()                                              # set aside, then the bin scanned again later
    assert p.scan("A11")["mode"] == "ouverte"
    fini_au_scan(p)
    assert asked == ["453615"] and p.etat().get("flash") is None   # a label out says nothing


def test_a_label_that_did_not_come_out_is_said_with_the_way_to_get_it(tmp_path):
    reponses = [{"ok": False, "pas_faite": True}, RuntimeError("printer offline"), {"ok": True}]
    asked = []

    def au_scan(e1):
        asked.append(e1)
        r = reponses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    p = poste_au_scan(tmp_path, au_scan)
    p.scan("A11")
    fini_au_scan(p)
    assert "Pas encore d'étiquette transporteur pour la commande 453615" in p.etat()["flash"]["texte"]
    p.scan("A11")                                            # its own open bin again: changes nothing
    fini_au_scan(p)
    assert asked == ["453615"]
    p._fermer()
    p.scan("A11")                                            # opened again later: tried again
    fini_au_scan(p)
    texte = p.etat()["flash"]["texte"]
    assert "non imprimée (RuntimeError: printer offline)" in texte and "« Réimprimer l'étiquette transporteur »" in texte
    p._fermer()
    p.scan("A11")
    fini_au_scan(p)
    p._fermer()
    p.scan("A11")                                            # out at last: never a fourth try
    fini_au_scan(p)
    assert asked == ["453615"] * 3


def test_a_failed_reprint_does_not_make_the_next_scan_print_the_label_again(tmp_path):
    asked = []
    p = poste_au_scan(tmp_path, lambda e1: asked.append(e1) or {"ok": True})
    p.scan("A11")
    fini_au_scan(p)
    p.now.t += 61
    p.reimprimer_transporteur(lambda e1: {"ok": False, "problems": ["shop down"]}, "453615")
    p._fermer()
    p.scan("A11")
    fini_au_scan(p)
    assert asked == ["453615"]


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
    # what the packer counts: A11 = 2 SEED WEED + grinder + gift, A12 = the 🎁 bag + the box's 2 bags, never
    # the box's own label (Lukas, 2026-10-13: a WeNeed box is loose bags, « Compté 9, attendu 4 » on A28)
    assert {c["e4"]: c["attendu"] for c in commandes_de_la_feuille(feuille)} == {"A11": 4, "A12": 3}
    # the tablet's order (2026-10-07): smallest bag first, a box as one block after, no weight last
    ordre = {c["e4"]: [l[0] for l in c["lignes"]] for c in commandes_de_la_feuille(feuille)}
    assert ordre["A11"] == ["BIG BUDDHA CHEESE", "SEED WEED", "SEED WEED", "GRINDER CBDOO 420"]
    assert ordre["A12"] == ["OLIVETTE AMNESIA", "BOX PARTAGE", "SUPREME 50%", "CHEESY ICEOLATOR"]
    # the box's label is its bags' heading: nothing to tick; [its place, its bags]
    assert {c["e4"]: c["titres"] for c in commandes_de_la_feuille(feuille)} == {"A11": [], "A12": [[1, 2]]}
    # ordered twice: one heading, its bags twice, each counted (review 2026-10-13)
    deux = Feuille({**feuille.tabs, T["report"]: [head, ["A12", "BOX PARTAGE", "2", "", "#N/A", "", "", "BOX PARTAGE", "10"]],
                    T["kdo"]: [], T["order_bins"]: [["453614", "A12"]]})
    (c,) = commandes_de_la_feuille(deux)
    assert [l[0] for l in c["lignes"]] == ["BOX PARTAGE", "SUPREME 50%", "SUPREME 50%", "CHEESY ICEOLATOR",
                                           "CHEESY ICEOLATOR"] and c["titres"] == [[0, 4]] and c["attendu"] == 4
    # a box the catalogue gives no bags: no heading, a line to tick and count, done by hand
    vide = Feuille({**deux.tabs, T["boxes"]: [["", "Produit report"],
                                              ["BOX PARTAGE", "BOX PARTAGE", "", "", "#N/A", "", "BOX PARTAGE", "10"]]})
    (c,) = commandes_de_la_feuille(vide)
    assert c["titres"] == [] and c["attendu"] == 2 and [l[0] for l in c["lignes"]] == ["BOX PARTAGE"] * 2


def test_the_tablet_lists_the_smallest_bag_first():
    """Saad, 2026-10-07: the labels come out by batch (Lukas's picking order), the tablet by grams."""
    T = button.TABS
    (c,) = commandes_de_la_feuille(Feuille({
        T["paste"]: [["Order Number"], ["453615"]], T["first_bin"]: [], T["active_bins"]: [],
        T["kdo"]: [], T["boxes"]: [["", "Produit report"]], T["order_bins"]: [["453615", "A11"]],
        T["report"]: [["Emplacement"],
                      ["A11", "AK-47 - 20 grammes", "1", "1000", "Fleur", "1", "CBD", "AK-47", "20"],
                      ["A11", "GORILLA - 4 grammes", "1", "3000", "Fleur", "1", "CBD", "GORILLA", "4"],
                      ["A11", "AMNESIA - 1 gramme", "1", "5000", "Fleur", "1", "CBD", "AMNESIA", "1"]]}))
    assert [l[1] for l in c["lignes"]] == ["1 g", "4 g", "20 g"]


def test_the_bench_keeps_what_the_labels_cannot_make():
    """2026-10-06: the labels no longer stop on a box missing from ContenuBox or a product missing
    from the base, so the bench must still list them: the packer and Catherine check them by hand.
    A name the base left at "#N/A" shows as "Produit report"."""
    T = button.TABS
    feuille = Feuille({
        T["paste"]: [["Order Number", "Shipping Method Title"], ["453615", "GLS Domicile (1 à 2 jours)"]],
        T["first_bin"]: [], T["active_bins"]: [], T["kdo"]: [], T["boxes"]: [["", "Produit report"]],
        T["report"]: [["Emplacement"], ["A11", "BOX HIVER", "1", "", "#N/A", "", "", "BOX HIVER", ""],
                      ["A11", "NOUVELLE FLEUR - 10 grammes", "1", "#N/A", "#N/A", "", "", "#N/A", "#N/A"]],
        T["order_bins"]: [["453615", "A11"]],
    })
    (c,) = commandes_de_la_feuille(feuille)
    assert sorted(l[0] for l in c["lignes"]) == ["BOX HIVER", "NOUVELLE FLEUR - 10 grammes"] and c["attendu"] == 2
    # a known box whose bags have no batch (missing from the base) still counts its bags, never its own
    # label (Lukas, 2026-10-13); a "#N/A" bin is no bin: that order is not on the bench, nothing is filed under "#N/A"
    T2 = dict(feuille.tabs)
    T2[T["boxes"]] = [["", "Produit report"], ["BOX MIXTE", "BOX MIXTE", "", "", "", "", "BOX MIXTE", "10"],
                      ["", "5 g de X", "", "", "#N/A", "", "X", "5"], ["", "5 g de Y", "", "", "#N/A", "", "Y", "5"]]
    T2[T["report"]] = [["Emplacement"], ["A11", "BOX MIXTE", "1", "", "", "", "", "BOX MIXTE", "10"],
                       ["#N/A", "AMNESIA - 4 grammes", "1", "4400", "Fleur", "1", "CBD", "AMNESIA", "4"]]
    T2[T["order_bins"]] = [["453615", "A11"], ["453616", "#N/A"]]
    cmds = commandes_de_la_feuille(Feuille(T2))
    assert [(c["e1"], c["e4"], c["attendu"]) for c in cmds] == [("453615", "A11", 2)]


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
    assert p.pedale(b"\xff\xd8\xff photo")["flash"]["texte"] == "Validez les produits de la commande d'abord !"
    for i in range(3):
        e = p.coche(i)
    assert e["commande"]["coches"] == [True] * 3 and e["commande"]["compte"]["fait"] is False
    # the pedal during « Nombre de produit ? » (Lukas, 2026-10-27: the worker never waits for the picture)
    e = p.pedale(b"\xff\xd8\xff photo")
    assert e["commande"]["photo"] and e["commande"]["compte"]["fait"] is False
    assert p.valider()["flash"]["texte"] == "Comptez les produits du bac d'abord !"   # still counted first
    e = p.compter(3)
    assert e["commande"]["compte"] == {"fait": True, "ecart": None} and e["commande"]["photo"]
    assert p.valider()["mode"] == "vert"


def test_a_wrong_count_after_an_early_photo_says_to_take_it_again(tmp_path):
    p = _compte(tmp_path)
    p.scan("A20")
    for i in range(3):
        p.coche(i)
    p.pedale(b"\xff\xd8\xff photo")
    assert p.compter(2)["flash"]["texte"] == "2 ne correspond pas : recomptez les produits du bac, puis reprenez la photo (pédale)"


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


def test_a_box_label_is_its_bags_heading_and_the_red_gap_counts_again(tmp_path):
    """Lukas, 2026-10-13 (A28, 458925): « BOX WENEED » was a line to tick and the box counted as one,
    « Compté 9, attendu 4 ». The box's own label is now its bags' heading (done, nothing to tick, its
    touch ignored) and the bags are counted; a touch on the red gap asks the count again, two tries
    again, and never once the photo is taken."""
    o = order("458925", "A28", [("CALIFORNIA DREAM", "1 g"), ("BOX WENEED", "5 g"), ("WENEED | TARMAC", "1 g"),
                                ("WENEED | TOAD VENOM", "1 g")])
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos",
              source=lambda: [{**o, "attendu": 3, "titres": [[1, 2]]}], now=Clock())
    p.charger()
    e = p.scan("A28")
    lignes = e["commande"]["lignes"]
    assert [l["titre"] for l in lignes] == [False, True, False, False]
    assert e["commande"]["coches"] == [False, True, False, False]   # the heading is done from the start
    assert p.coche(1)["commande"]["coches"][1] is True                # its touch changes nothing
    for i in (0, 2, 3):
        e = p.coche(i)
    assert e["commande"]["coches"] == [True] * 4
    p.compter(9)
    e = p.compter(9)                                                  # wrong twice: the red gap
    assert e["commande"]["compte"] == {"fait": True, "ecart": {"compte": 9, "attendu": 3}}
    e = p.recompter()                                                 # touched: counted again
    assert e["commande"]["compte"] == {"fait": False, "ecart": None}
    assert p.compter(3)["commande"]["compte"] == {"fait": True, "ecart": None}
    p.recompter()                                                     # no gap: nothing to do
    assert p.etat()["commande"]["compte"]["fait"] is True
    # after the photo the gap stays: the photo shows what is in
    p.compte = {"essais": 2, "fait": True, "ecart": {"compte": 2, "attendu": 3}}
    p.pedale(JPEG)
    assert p.recompter()["commande"]["compte"]["ecart"] == {"compte": 2, "attendu": 3}


def test_jay_removing_a_box_takes_out_its_bags_and_their_count(tmp_path):
    """Review 2026-10-13: « Retirer BOX WENEED » marked the heading alone (delta -1) while the count had
    become its bags: the bags stayed to tick and the count was off. Now the heading and every bag under it
    come out, the count loses its bags; an old heading with no bag count (Setup 1108) still reads."""
    site = {"453614": ""}
    p, commandes = _jay(tmp_path, site, [("CALIFORNIA DREAM", "1 g"), ("BOX WENEED", "5 g"),
                                         ("WENEED | TARMAC", "1 g"), ("WENEED | TOAD VENOM", "1 g")])
    commandes[0].update(attendu=3, titres=[[1, 2]])
    p.charger()
    site["453614"] = "Retirer BOX WENEED."
    p.relire_notes()
    e = p.scan("A12")["commande"]
    assert [l["sav"] for l in e["lignes"]] == [None, "retrait", "retrait", "retrait"]
    assert e["sav"]["delta"] == -2 and e["coches"] == [False, True, True, True]
    assert p.compter(1)["commande"]["compte"]["fait"] is False    # not before the one bag left is ticked
    p.coche(0)
    assert p.compter(1)["commande"]["compte"] == {"fait": True, "ecart": None}
    from cbdoo.poste import _etapes
    assert _etapes(p._row("453614"))[2]["q"] == "1 produit(s) sur la photo ?"
    # a heading stored by Setup 1108 (its place alone): read, its bags unknown, nothing breaks
    p.conn.execute("UPDATE poste_commandes SET titres='[1]' WHERE e1='453614'")
    assert p.etat()["commande"]["lignes"][1]["titre"] is True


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
    # 454100 only: yesterday's two parcels Catherine has not checked yet are held (_reporter, « À garder »),
    # not today's work (Lukas, 2026-11-09: 5 / 5 before anything was packed); 453614 died with the day
    assert p._compteur()["total"] == 1 and p._row("453614")["lot"] != p._lot()
    assert {c["e1"] for s in p._a_garder() for c in s["colis"]} == {"453999", "453615"}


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
    assert p._compteur() == {"fait": 1, "total": 8, "controle": 0, "transporteurs": {
        "Colissimo": {"fait": 0, "total": 0, "controle": 0}, "Chronopost": {"fait": 0, "total": 0, "controle": 0},
        "GLS": {"fait": 1, "total": 8, "controle": 0}}}       # 7 new + the one packed today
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


def _elle_repond(p, e1, verdict, note="photo floue"):
    """Catherine answers `verdict` on `e1`, saying OK to every parcel ahead of it in her queue."""
    while p.controle_etat()["colis"]["e1"] != e1:
        for _ in range(20):
            p.ctrl_cocher()
        p.ctrl_repondre(OK)
    for _ in range(20):
        p.ctrl_cocher()
    if verdict == ERREUR:
        p.ctrl_erreur()
        p.ctrl_note(note)
    p.ctrl_repondre(verdict)


def test_a_correction_needs_a_new_photo_and_a_packed_bin_says_so(setup):
    """bench-states#2: Catherine's « Erreur » reopened the parcel with the very photo she sent back and
    « Vérifiez la photo, puis validez »: one tap sent it back to her as « Corrigé ». A packed bin scanned
    again (a double read, a later paste moving the order) reopened it the same way, without a word, and
    one tap took back her OK."""
    p, clock, sheet, *_ = setup
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()
    _elle_repond(p, "453615", ERREUR)
    e = p.corriger("453615")
    assert e["mode"] == "correction" and e["commande"]["photo"] is None   # « Correction : prenez une nouvelle photo »
    e = p.valider()
    assert e["mode"] == "correction" and e["flash"]["texte"] == "Correction : prenez une nouvelle photo (pédale), puis validez"
    assert p._row("453615")["e8"] == ERREUR and [b["e1"] for b in e["bandes"]] == ["453615"]
    assert p.pedale_etiquette(JPEG)["flash"]["texte"] == "Prenez d'abord la photo du colis (pédale)"
    assert p.pedale(JPEG)["commande"]["photo"] == "/photos/453615_2.jpg"
    assert p.valider()["mode"] == "scan"
    row = p._row("453615")
    assert (row["e8"], row["corrige"]) == (None, 1) and p._photo_validee("453615")["fichier"] == "453615_2.jpg"

    p.scan("A12"); p.coche(0); p.pedale(JPEG); p.valider()
    _elle_repond(p, "453614", OK)
    clock.t += 60
    e = p.scan("A12")                                             # a double read, or the bin by mistake
    heure = p._row("453614")["e7"][11:16]
    assert e["mode"] == "correction" and e["commande"]["photo"] is None
    assert e["flash"] == {"texte": f"Commande 453614 déjà emballée à {heure} et contrôlée OK : « Retour au scan »,"
                                   " ou une nouvelle photo si elle n'était pas bonne", "ms": 8000, "info": True}
    assert p.valider()["mode"] == "correction" and p._row("453614")["e8"] == OK and p.etat()["garder"] == []
    assert p.quitter()["mode"] == "scan"

    clock.t += DAY                                                # a later paste lists it again, in B05
    sheet["orders"] = [order("453614", "B05", [("OLIVETTE AMNESIA", "6 g")], e2="Chronopost")]
    p.charger()
    e = p.scan("B05")
    jour = p._row("453614")["e7"]
    assert e["flash"]["texte"].startswith(f"Commande 453614 déjà emballée le {jour[8:10]}/{jour[5:7]} à {heure}")


def test_a_corrected_parcel_stays_corrige_when_it_is_retaken(setup):
    """bench-states#7: « Corrigé », her note and her flags were lost when the corrected parcel was retaken
    once more (its bin scanned again, a new photo), or retaken from its green screen after her « Erreur »:
    it went to the back of her queue as a first check."""
    p, clock, *_ = setup
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()
    _elle_repond(p, "453615", ERREUR, "pas sur la photo")         # while A11 is still on its green screen
    clock.t += 60
    p.pedale(JPEG)                                                # retaken from that green screen
    assert p.valider()["mode"] == "vert"
    assert {k: p._row("453615")[k] for k in ("corrige", "prio", "e8")} == {"corrige": 1, "prio": 1, "e8": None}

    p.scan("A12"); p.coche(0); p.pedale(JPEG); p.valider()
    clock.t += 60
    p.scan("A11"); p.pedale(JPEG)                                 # Corrigé, then retaken once more
    assert p.valider()["mode"] == "scan"
    assert {k: p._row("453615")[k] for k in ("corrige", "prio", "e8")} == {"corrige": 1, "prio": 1, "e8": None}
    c = p.controle_etat()["colis"]
    assert c["e1"] == "453615" and c["corrige"] is True and c["e9"] == "pas sur la photo"   # her note, shown again
    assert c["photo_hd"] == "/photos/453615_3.jpg"
    _elle_repond(p, "453615", OK)
    assert p._row("453615")["corrige"] == 0                       # her answer ends it, as before


def test_a_retake_not_validated_is_asked_before_it_is_left(setup, tmp_path):
    """bench-states#8: (a) a pedal press on the green screen (a blurry photo), then the next bin and
    « Oui »: no « PAS VALIDÉ », Catherine kept the first photo. (b) a correction with its new photo taken,
    then another bin: left at once and the new photo never sent. Never a parcel with no way out."""
    p, clock, *_ = setup
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()
    p.pedale(JPEG)                                                # the retake on its green screen
    e = p.scan("A12")
    assert e["commande"]["e1"] == "453615" and e["avertir"] == {"vers": "A12", "valider": True}
    e = p.basculer(True)                                          # « Oui » from a page of before
    assert e["commande"]["e1"] == "453615" and e["flash"]["texte"] == (
        "Nouvelle photo du colis 453615 pas validée : validez-la, sinon Catherine garde la première")
    assert p.quitter()["avertir"] == {"vers": None, "valider": True}
    p.scan("A12")
    e = p.basculer(True, valider=True)                            # « Valider puis passer au bac A12 »
    assert e["commande"]["e1"] == "453614" and p._photo_validee("453615")["fichier"] == "453615_2.jpg"
    p.coche(0); p.pedale(JPEG); p.valider()

    _elle_repond(p, "453615", ERREUR)
    p.corriger("453615")
    assert p.scan("A12")["mode"] == "correction"                  # no new photo: A12 is packed, it reopens
    p.quitter()
    p.corriger("453615")
    p.pedale(JPEG)
    e = p.quitter()                                               # said once, then left
    assert e["mode"] == "correction" and e["flash"]["texte"].startswith("Nouvelle photo du colis 453615 pas validée")
    assert p.quitter()["mode"] == "scan" and p._row("453615")["e8"] == ERREUR
    e = p.corriger("453615")                                      # its band again: the new photo is there
    assert e["commande"]["photo"] == "/photos/453615_3.jpg"
    e = p.scan("A12")
    assert e["mode"] == "correction" and e["commande"]["e1"] == "453615" and e["bascule"] is None
    assert e["flash"]["texte"] == ("Nouvelle photo du colis 453615 pas validée : « Valider la photo »,"
                                   " ou scannez encore le bac A12 pour la laisser")
    e = p.scan("A12")                                             # the same bin again: left as it is
    assert e["commande"]["e1"] == "453614" and p._row("453615")["e8"] == ERREUR
    p.quitter()
    p.corriger("453615")
    assert p.valider()["mode"] == "scan" and p._photo_validee("453615")["fichier"] == "453615_3.jpg"

    # a retake Jay's change made stale cannot be validated: never asked, it leaves as before
    site = {"453614": ""}
    q, _ = _jay(tmp_path / "jay", site, [("OLIVETTE AMNESIA", "6 g")])
    q.scan("A12"); q.coche(0); q.compter(1); q.pedale(JPEG); q.valider()
    q.pedale(JPEG)
    site["453614"] = "Ajouter 4 g WHITE WIDOW V3."
    q.relire_notes()
    assert q.quitter()["mode"] == "scan" and q.etat()["bandes"][0]["e1"] == "453614"


def test_an_order_number_typed_on_a_correction_with_its_new_photo_not_validated_leaves_nothing(setup):
    """T25 polish (setup2 review): an order number typed on the laptop while a correction's new photo waited
    for « Valider » opened that order (quel_bac, a photographed one or one set aside) and left the
    correction without a word: Catherine kept the old photo. Its bin scan and « Retour au scan » ask first
    (bench-states#8); the number now says so and opens nothing."""
    p, clock, sheet, *_ = setup
    sheet["orders"].append(order("453616", "A13", [("SEED WEED", "1 g")]))
    p.charger()
    for bac in ("A12", "A13"):                                    # photographed, never validated, then left
        p.scan(bac); p.coche(0); p.pedale(JPEG)
        p.cur, p.mode = None, "scan"                              # (a restart): on the « pas validés » list
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()
    clock.t += 60
    assert p.scan("A11")["mode"] == "correction"                  # its photo was not good enough
    e = p.scan("453614")                                          # no new photo yet: nothing to lose, it opens
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "453614"
    p.cur, p.mode = None, "scan"
    p.scan("A11")
    p.pedale(JPEG)                                                # the correction's new photo
    for _ in range(2):                                            # typed, and typed again: said, nothing left
        e = p.scan("453616")
        assert e["mode"] == "correction" and e["commande"]["e1"] == "453615"
        assert e["commande"]["photo"] == "/photos/453615_2.jpg"
        assert e["flash"]["texte"] == ("Nouvelle photo du colis 453615 pas validée : « Valider la photo »,"
                                       " ou « Retour au scan »")
    assert p._photo_validee("453615")["fichier"] == "453615_1.jpg"
    assert p.valider()["mode"] == "scan" and p._photo_validee("453615")["fichier"] == "453615_2.jpg"
    e = p.scan("453616")                                          # validated: the number opens it now
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "453616"
    assert "photo prise, pas validée" in e["flash"]["texte"]


def test_a_packed_parcel_reopened_shows_its_validated_photos_to_look_at_only(setup):
    """Lukas, 2026-10-14: a packed parcel's photos looked up on the tablet by scanning its bin. In a correction
    with no new photo yet the photos validated last come with the parcel, with when they were validated; they
    are never its photo: « Valider » still wants a new one, Catherine's OK stays (bench-states#2), and a new
    photo takes their place. Catherine's red band opens the same look."""
    p, clock, *_ = setup
    p.scan("A11"); p.coche(0); p.coche(1); p.pedale(JPEG); p.valider()
    clock.t += 60
    assert p.scan("A12")["commande"]["envoyees"] is None              # a parcel being packed: none
    p.coche(0); p.pedale(JPEG, etiquette=JPEG); p.valider()
    hier, heure = p._row("453615")["file_t"], p._row("453614")["file_t"][11:16]
    _elle_repond(p, "453615", ERREUR)
    _elle_repond(p, "453614", OK)
    clock.t += 60
    e = p.scan("A12")                                                 # packed: looked up by its bin
    assert e["mode"] == "correction" and e["commande"]["photo"] is None
    assert e["commande"]["envoyees"] == {"photo": "/photos/453614_1.jpg", "photo_hd": "/photos/453614_1.jpg",
                                         "photo_carte": "/photos/453614_1.carte.jpg",
                                         "photo_etiquette": "/photos/453614_1_etiquette.jpg",
                                         "photo_etiquette_hd": "/photos/453614_1_etiquette.jpg",
                                         "photo_etiquette_carte": "/photos/453614_1_etiquette.carte.jpg",
                                         "etiquette_manque": False, "etiquette_attendue": False,
                                         "etiquette_reglage": False, "quand": f"à {heure}"}
    e = p.valider()                                                   # never sent back to her as « Corrigé »
    assert e["flash"]["texte"] == "Correction : prenez une nouvelle photo (pédale), puis validez"
    assert p._row("453614")["e8"] == OK and p._photo_validee("453614")["fichier"] == "453614_1.jpg"
    e = p.pedale(JPEG)                                                # a new photo takes their place
    assert e["commande"]["photo"] == "/photos/453614_2.jpg" and e["commande"]["envoyees"] is None
    p.quitter(); assert p.quitter()["mode"] == "scan"                 # its new photo asked about once, then left
    assert p._row("453614")["e8"] == OK

    clock.t += DAY                                                    # her red band, the next morning
    e = p.corriger("453615")
    assert e["mode"] == "correction" and e["commande"]["photo"] is None
    assert e["commande"]["envoyees"]["photo"] == "/photos/453615_1.jpg"
    assert e["commande"]["envoyees"]["photo_etiquette"] is None
    assert e["commande"]["envoyees"]["quand"] == f"le {hier[8:10]}/{hier[5:7]} à {hier[11:16]}"


def test_the_tablet_reprints_the_open_parcels_carrier_label_and_never_books_one(setup):
    """Lukas, 2026-10-14: « Réimprimer l'étiquette transporteur » on the tablet, a parcel open or in correction.
    The reprint itself is api._reimprimer_transporteur (« Étiquettes du jour »'s, creer False); here what the
    bench says of each answer, that a tablet still showing another parcel prints nothing (bench-states#6), and
    that a second tap prints nothing while the first is on its way nor for IMPRIME_S after it came out, as
    Jay's stickers (review 2026-10-14: a slow shop let the tablet give up and a second confirm print twice)."""
    from cbdoo.poste import IMPRIME_S
    p, clock, *_ = setup
    appels = []

    def imprimer(r):
        def f(e1):
            appels.append(e1)
            return r
        return f

    p.scan("A11")
    assert p.etat()["commande"]["transporteur_actif"] is False         # carrier labels off here: no button
    e = p.reimprimer_transporteur(imprimer({"ok": False, "pas_faite": True}), "453615")
    assert appels == ["453615"] and e["mode"] == "ouverte"
    assert e["flash"]["texte"] == ("Pas encore d'étiquette transporteur pour la commande 453615 : faites-la depuis"
                                   " « Étiquettes du jour »") and not e["flash"]["info"]
    e = p.reimprimer_transporteur(imprimer({"ok": False, "problems": ["Déjà en cours, patientez."]}))
    assert e["flash"]["texte"] == "Étiquette transporteur non réimprimée : Déjà en cours, patientez."

    def panne(e1):
        raise TimeoutError("timed out")

    assert p.reimprimer_transporteur(panne)["flash"]["texte"] == ("Étiquette transporteur non réimprimée :"
                                                                  " TimeoutError: timed out")
    pendant = []

    def lente(e1):   # a second tap (the other tablet, the laptop) while the shop still answers the first
        appels.append(e1)
        pendant.append(p.reimprimer_transporteur(imprimer({"ok": True}), "453615")["flash"]["texte"])
        return {"ok": True}

    n = len(appels)                                                    # a failed one is tried again at once
    e = p.reimprimer_transporteur(lente, "453615")
    assert e["flash"] == {"texte": "Étiquette transporteur de la commande 453615 réimprimée", "ms": 8000, "info": True}
    assert appels[n:] == ["453615"]
    assert pendant == ["Étiquette transporteur encore en route : attendez qu'elle sorte de l'imprimante"]
    clock.t += IMPRIME_S - 1
    e = p.reimprimer_transporteur(imprimer({"ok": True}), "453615")    # out a moment ago: look first
    assert e["flash"]["texte"] == "Étiquette transporteur déjà envoyée : regardez l'imprimante avant de réimprimer"
    assert len(appels) == n + 1
    clock.t += 1
    p.reimprimer_transporteur(imprimer({"ok": True}), "453615")        # its minute is over
    assert len(appels) == n + 2

    n = len(appels)
    e = p.reimprimer_transporteur(imprimer({"ok": True}), "453614")    # another parcel on that screen
    assert e["flash"]["texte"].startswith("Le colis 453614 n'est plus ouvert") and len(appels) == n
    p.coche(0); p.coche(1); p.pedale(JPEG)
    assert p.valider()["mode"] == "vert"
    p.reimprimer_transporteur(imprimer({"ok": True}))                  # its green screen: no parcel open, nothing printed
    assert len(appels) == n
    clock.t += IMPRIME_S
    assert p.scan("A11")["mode"] == "correction"                       # packed, reopened: it reprints too
    p.reimprimer_transporteur(imprimer({"ok": True}), "453615")
    assert appels[n:] == ["453615"]


def test_reimprimer_l_etiquette_transporteur_over_http(tmp_path, monkeypatch):
    """The tablet's button calls /poste/etiquette-transporteur: the shop asked first whether the label exists,
    then « Étiquettes du jour »'s reprint (creer False) on EXPÉDITION. Never a booking, never from a page that
    sends no JSON (the shop not even asked); never a step of today's labels round (hors_export); a reprint's
    read never waits a booking's 90 s; a dead printer never says « créées »; a label never made is said as
    such; carrier labels off, said too."""
    pytest.importorskip("fastapi")
    from datetime import datetime
    from fastapi.testclient import TestClient
    from cbdoo import api, transporteur as tr

    class Boutique:
        def __init__(self):
            self.booked, self.made, self.lus, self.etats, self.delais = {"453615"}, [], [], 0, []

        def etat(self, orders):
            self.etats += 1
            return {o: {"id": int(o), "carrier": "chronopost", "booked": o in self.booked} for o in orders}

        def etiquette(self, o, creer=False):
            self.delais.append(self.timeout)
            if creer:
                self.made.append(o)
            if o not in self.booked:
                raise tr.EtiquetteRefusee("no label yet", 404, "not_booked")
            self.lus.append(o)
            return {"pdf": f"%PDF-{o}".encode(), "transporteur": "chronopost", "suivi": f"XT{o}", "nouvelle": False}

    def imprimer(nom, pdfs, *a):
        if panne:
            raise RuntimeError("printer offline")
        jobs.append((nom, pdfs))
        return len(pdfs), ""

    shop, jobs, panne, cfg = Boutique(), [], [True], {"etiquettes_dir": str(tmp_path / "out")}
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: shop)
    monkeypatch.setattr(api, "_commandes_du_jour", lambda: (cfg, [("453615", "A11"), ("453614", "A12")]))
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    monkeypatch.setattr(api, "_reglages_path", lambda: tmp_path / "transporteur_reglages.json")
    monkeypatch.setattr(api, "_tournee_path", lambda: tmp_path / "tournee_du_jour.json")
    monkeypatch.setattr(tr, "imprimante_expedition", lambda voulue="": "ZDesigner EXPÉDITION")
    monkeypatch.setattr(tr, "imprimer", imprimer)
    tour = {"id": "x", "jour": f"{datetime.now():%Y-%m-%d}", "etapes": {}, "transporteur": {}}   # today's round
    (tmp_path / "tournee_du_jour.json").write_text(json.dumps(tour), encoding="utf-8")
    api.poste = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos", transporteur_actif=True,
                      source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")]),
                                      order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")])])
    api.poste.charger()
    try:
        with TestClient(api.app) as c:
            assert c.post("/poste/scan", json={"code": "A11"}).json()["commande"]["transporteur_actif"] is True
            # no JSON (a form or a beacon from another site): refused before the shop is asked anything
            e = c.post("/poste/etiquette-transporteur").json()
            assert e["flash"]["texte"] == ("Étiquette transporteur non réimprimée : Requête refusée : seule la page"
                                           " du poste imprime.") and shop.etats == 0
            e = c.post("/poste/etiquette-transporteur", json={"e1": "453615"}).json()   # the printer is off
            assert e["flash"]["texte"] == ("Étiquette transporteur non réimprimée : Étiquette pas imprimée"
                                           " (printer offline) : rallumez l'imprimante, puis réimprimez.")
            panne.clear()                                                # back on: tried again at once
            e = c.post("/poste/etiquette-transporteur", json={"e1": "453615"}).json()
            assert e["flash"]["texte"] == "Étiquette transporteur de la commande 453615 réimprimée" and e["flash"]["info"]
            assert jobs == [("ZDesigner EXPÉDITION", [b"%PDF-453615"])] and shop.made == []
            assert shop.delais == [api.REIMPRIME_S, api.REIMPRIME_S]     # never a booking's 90 s
            e = c.post("/poste/etiquette-transporteur", json={"e1": "453615"}).json()   # a second confirm, just after
            assert "déjà envoyée" in e["flash"]["texte"] and len(jobs) == 1
            assert json.loads((tmp_path / "tournee_du_jour.json").read_text(encoding="utf-8")) == tour
            c.post("/poste/quitter")
            c.post("/poste/scan", json={"code": "A12"})
            e = c.post("/poste/etiquette-transporteur", json={"e1": "453614"}).json()
            assert e["flash"]["texte"] == ("Pas encore d'étiquette transporteur pour la commande 453614 : faites-la"
                                           " depuis « Étiquettes du jour »")
            assert len(jobs) == 1 and shop.made == [] and "453614" not in shop.lus   # never asked to make it
            monkeypatch.setattr(api, "_boutique_etiquettes", lambda: None)
            e = c.post("/poste/etiquette-transporteur", json={"e1": "453614"}).json()
            assert e["flash"]["texte"] == ("Étiquette transporteur non réimprimée : étiquettes transporteur pas"
                                           " branchées sur ce poste.")
    finally:
        api.poste = None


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


def test_one_cbdoo_sticker_prints_on_demand_with_the_bases_batch(tmp_path, monkeypatch):
    """Lukas, 2026-10-06: "458185 remplacement des 10g Bubble Crunch par 4g Blue Sherbet", written
    by hand. The page names the variety and the grams; batch and category come from the base."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api, zpl

    class Base:   # the sheet's product base, read only
        titles = [button.PRODUCT_DB_TAB]

        def get(self, tab, cells):
            return [["4471", "2", "Fleur", "CBD hydro", "BLUE SHERBET", ""],
                    ["4470", "1", "Fleur", "AAAA+", "WENEED | TOAD VENOM", ""],
                    ["#N/A", "1", "Résine", "CBD", "SANS BATCH", ""],     # a sheet error is no batch
                    ["4400", "1", "Fleur", "CBD", "#N/A", ""]]            # nor a product

    zebra = tmp_path / "zebra.zpl"
    cfg = {"etiquettes_dir": str(tmp_path / "out"), "etiquettes_imprimante": f"file:{zebra}", "etiquettes_dpi": 203}
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, cfg, Base(), True))
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    imprimees = []
    monkeypatch.setattr(zpl, "build_etiquettes_sachets", lambda e, *a: imprimees.extend(e) or "^XA^XZ")
    with TestClient(api.app) as c:
        p = c.get("/etiquettes/produits").json()
        assert [(x["nom"], x["batch"], x["categorie"]) for x in p["produits"]] == [
            ("BLUE SHERBET", "4471", "Hydroponique"), ("SANS BATCH", "", "CBD"), ("WENEED | TOAD VENOM", "4470", "AAAA+")]
        # the page's spelling, the batch from the base whatever the page might send
        r = c.post("/etiquettes/unique", json={"nom": "blue sherbet", "grammes": "4,0", "nombre": 2,
                                               "bac": " a35 ", "commande": "#458185"}).json()
        assert r["ok"] and r["imprimees"] == 2 and imprimees == [
            {"bac": "A35", "nom": "BLUE SHERBET", "categorie": "Hydroponique", "batch": "4471", "poids": "4", "ddm": "",
             "commande": "458185"}] * 2   # the order printed on the sticker (Lukas, 2026-10-08)
        assert c.post("/etiquettes/unique", json={"nom": "WeNeed - Toad Venom", "grammes": "0.5"}).json()["etiquette"][
            "categorie"] == "AAAA+"
        deux = c.post("/etiquettes/unique", json={"nom": "BLUE SHERBET", "grammes": "04", "commande": "458185 / 458190"}
                      ).json()["etiquette"]
        assert deux["poids"] == "4" and deux["commande"] == "458185 / 458190"   # as the preview shows them
        for faux, mot in [({"nom": "BUBBLE GUM", "grammes": "4"}, "base produit"),
                          ({"nom": "BLUE SHERBET", "grammes": "quatre"}, "Grammes"),
                          ({"nom": "BLUE SHERBET", "grammes": "4", "nombre": 50}, "1 à 20")]:
            assert mot in c.post("/etiquettes/unique", json=faux).json()["problems"][0]
    assert len(imprimees) == 4   # nothing printed for the three refused
    journal = (tmp_path / "out" / "etiquettes_a_la_main.csv").read_text(encoding="utf-8-sig").splitlines()
    assert journal[0] == "date;commande;bac;produit;grammes;batch;étiquettes"
    assert journal[1].endswith(";458185;A35;BLUE SHERBET;4;4471;2") and len(journal) == 4
    assert ";458185 458190;" in journal[3]   # two orders stay two


def test_any_order_of_a_past_export_prints_again(tmp_path, monkeypatch):
    """Saad, 2026-10-04: redo the tests without a new export. historique\\ keeps each click's
    file and journal.csv its orders: the page lists the files, groups the labels by order, and
    prints the chosen lines of THAT file (never today's), reaching nothing outside historique\\."""
    pytest.importorskip("fastapi")
    import shutil
    from fastapi.testclient import TestClient
    from cbdoo import api, zpl

    out, hist = tmp_path / "out", tmp_path / "out" / "historique"
    entete = ["Emplacement", "Produit report", "Quantité", "Batch", "Catégorie de produit", "VT",
              "Catégorie de produit", "Nom produit", "Poids", "DDM"]
    button.write_label_file(entete, [
        ["B25", "SUPREME 50% - 2 grammes", "1", "2125", "Résine", "1", "CBD", "SUPREME 50%", "2", ""],
        ["B26🎁", "GORILLA GLUE - 4 grammes", "1", "4427", "Fleur", "1", "CBD", "GORILLA GLUE", "4", ""],
        ["B25.BSD", "BOX SMALL BUD DÉCOUVERTE", "1", "", "", "", "", "BOX SMALL BUD", "", ""],
        ["B26", "GELATO - 20 grammes", "2", "4426", "Fleur", "1", "CBD", "GELATO", "20", ""]], out)
    hist.mkdir()
    ancien = hist / f"2026-09-30 1055 {button.LABEL_FILE}"
    (out / button.LABEL_FILE).replace(ancien)
    button.write_label_file(entete, [   # today's file: another export
        ["A11", "SEED WEED - 10 grammes", "1", "4429", "Fleur", "2", "CBD", "SEED WEED", "10", ""]], out)
    shutil.copy2(out / button.LABEL_FILE, hist / f"2026-10-04 0912 {button.LABEL_FILE}")
    (hist / "notes.xlsx").write_bytes(b"")   # not a click's file: never listed, never printed
    button.write_journal(out / "journal.csv", button.journal_rows(
        "2026-09-30 10:55", "orders-2026-09-28.xlsx", ["457745", "457748"],
        {"457745": "B25", "457748": "B26🎁"}, [], "OK", "fichier écrit"))
    pris, ordres = [], []
    monkeypatch.setattr(zpl, "build_etiquettes_sachets",
                        lambda choix, *a: ordres.append([e.get("commande", "") for e in choix])
                        or pris.append([e["nom"] for e in choix]) or "^XA^XZ")
    cfg = {"etiquettes_dir": str(out), "etiquettes_imprimante": f"file:{tmp_path / 'zebra.zpl'}",
           "etiquettes_dpi": 203}
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    with TestClient(api.app) as c:
        f = c.get("/etiquettes/fichiers").json()["fichiers"]
        assert [(x["quand"], x["export"], x["commandes"]) for x in f] == [
            ("04/10 09:12", "", 0), ("30/09 10:55", "orders-2026-09-28.xlsx", 2)]   # newest first
        assert f[1]["bacs"] == {"B25": "457745", "B26": "457748"}   # the page's order search reads these
        a = c.get("/etiquettes/apercu", params={"fichier": ancien.name}).json()
        assert [(e["cle"], e["commande"]) for e in a["etiquettes"]] == [
            ("B25", "457745"), ("B26", "457748"), ("B25", "457745"), ("B26", "457748"), ("B26", "457748")]
        assert a["fichier"] == str(ancien)
        r = c.post("/etiquettes/imprimer", json={"lignes": [1, 3, 4], "fichier": ancien.name}).json()
        assert r["ok"] and r["imprimees"] == 3 and pris[-1] == ["GORILLA GLUE", "GELATO", "GELATO"]
        assert ordres[-1] == ["457748"] * 3   # a reprint says its order on each sticker (Lukas, 2026-10-08)
        assert c.post("/etiquettes/imprimer", json={"lignes": [0]}).json()["ok"] and pris[-1] == ["SEED WEED"]
        assert ordres[-1] == [""]   # step 3, the day's labels: unchanged
        assert c.get("/etiquettes/apercu").json()["etiquettes"][0]["commande"] == ""   # step 3: unchanged
        for faux in ["notes.xlsx", f"../{button.LABEL_FILE}", f"..\\{button.LABEL_FILE}", str(ancien)]:
            assert c.get("/etiquettes/apercu", params={"fichier": faux}).status_code == 404
            assert c.post("/etiquettes/imprimer", json={"lignes": [0], "fichier": faux}).json()["ok"] is False
        assert len(pris) == 2   # nothing printed from a name that is not a click's file
        (out / "journal.csv").write_bytes(b"date,export\r\n30/09/2026 10:55,\xe9t\xe9\r\n")   # saved over in Excel (ANSI, ","): printed by bin
        a = c.get("/etiquettes/apercu", params={"fichier": ancien.name}).json()["etiquettes"]
        assert a[0]["cle"] == "B25" and a[0]["commande"] == ""
        button.write_journal(out / "journal.csv", button.journal_rows(   # the station's next click still counts
            "2026-09-30 10:55", "orders-2026-09-28.xlsx", ["457745"], {"457745": "B25"}, [], "OK", "fichier écrit"))
        a = c.get("/etiquettes/apercu", params={"fichier": ancien.name}).json()["etiquettes"]
        assert a[0]["commande"] == "457745"


HEADER_ETQ = ["Emplacement", "Produit report", "Quantité", "Batch", "Catégorie de produit", "VT",
              "Catégorie de produit", "Nom produit", "Poids", "DDM"]
SEED = ["A11", "SEED WEED - 10 grammes", "1", "4400", "Fleur", "1", "CBD", "SEED WEED", "10", ""]


def _version_a(tmp_path, monkeypatch):
    """The station on version A with a fake sheet, export, shop and button.run: (api, what run
    was called with, the shop's statuses, the labels run returns)."""
    import os
    from cbdoo import api

    class Sheet:
        titles = list(button.TABS.values())

        def get(self, tab, cells):
            return [["A11"], ["A12"], ["A13"]]

        def get_many(self, ranges):
            return [self.get(*r) for r in ranges]

    export = [["Order Number"] + [""] * 43, ["453615"] + [""] * 43, ["453614"] + [""] * 43]
    runs, labels = [], [SEED]

    def run(sheet, rows, first, suffixes=None):
        runs.append((first, sorted(button.orders_in(rows))))
        return {"orders": button.orders_in(rows), "header": HEADER_ETQ, "labels": [list(l) for l in labels],
                "warnings": [], "bins": {"453615": "A11", "453614": "A12🎁"},
                "active": ["A11", "A12", "A13"]}

    cfg = {"downloads": str(tmp_path), "etiquettes_dir": str(tmp_path / "out")}
    monkeypatch.setenv("CBDOO_DB", str(tmp_path / "api.db"))
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, cfg, Sheet(), True))
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    monkeypatch.setattr(button, "find_export", lambda folder: tmp_path / "export.xlsx")
    monkeypatch.setattr(button, "read_export", lambda path: export)
    monkeypatch.setattr(button, "run", run)
    monkeypatch.setattr(os, "startfile", lambda p: None, raising=False)
    shop = {"statut": "processing", "annulees": set(), "notes": {}}

    class Shop:   # the website, read only: never the real one in a test
        def _get(self, path, **q):
            if "include" in q:
                return [{"number": n, "line_items": [], "customer_note": shop["notes"].get(n, ""),
                         "status": "cancelled" if n in shop["annulees"] else shop["statut"]}
                        for n in q["include"].split(",")]
            return [{"number": "453999", "date_created": "2000-01-01T00:00:00"}]

    monkeypatch.setattr(api, "_boutique", Shop)
    (tmp_path / "export.xlsx").write_bytes(b"")
    return api, runs, shop, labels


def test_labels_version_a_pastes_once_and_remembers(tmp_path, monkeypatch):
    """Lukas's spec, phase B: the click takes the export, pastes it with the first bin; a
    second click on the same export makes nothing twice; a click that asks marks nothing."""
    pytest.importorskip("fastapi")
    import os
    from fastapi.testclient import TestClient

    api, runs, shop, labels = _version_a(tmp_path, monkeypatch)
    with TestClient(api.app) as c:
        shop["statut"] = "cancelled"   # the site says cancelled: nothing pasted, nothing marked
        refus = c.post("/etiquettes", json={"premier_bac": "a11"}).json()
        assert refus["ok"] is False and "annulée" in " ".join(refus["problems"]) and runs == []
        assert refus["ecarter"] == []   # every order refused: nothing to go on with, fix the site first
        shop["statut"] = "processing"
        labels[0] = SEED[:3] + ["#N/A"] + SEED[4:]   # a hole in the sheet: asked, never a stop
        demande = c.post("/etiquettes", json={"premier_bac": "a11"}).json()
        assert demande["ok"] is False and [d["champs"] for d in demande["completer"]] == [["batch"]]
        assert "F5" in demande["problems"][0]   # a window opened before the Setup cannot ask: it is told to reload
        assert "F5" not in " ".join(c.post("/etiquettes", json={"premier_bac": "a11", "page": 2}).json()["problems"])
        page = c.get("/etiquettes")
        assert page.headers["cache-control"] == "no-cache"   # a reopened window never runs yesterday's page
        assert not (tmp_path / "etiquettes_imprimees.json").exists()   # asked: nothing marked
        labels[0] = SEED
        ok = c.post("/etiquettes", json={"premier_bac": "a11"}).json()
        assert ok["ok"] is True and ok["site"] == "à vérifier" and "453999" in ok["avertissements"][0]
        assert (ok["premier_bac"], ok["dernier_bac"]) == ("A11", "A12")   # Lukas: the last bin, "just to know"
        assert runs[-1] == ("A11", ["453614", "453615"])
        # the click's dated copy and its journal lines meet: « Réimprimer une ancienne commande » sees it
        f = c.get("/etiquettes/fichiers").json()["fichiers"]
        assert [(x["export"], x["commandes"]) for x in f] == [("export.xlsx", 2)]
        again = c.post("/etiquettes", json={"premier_bac": "A13"}).json()
        assert again["ok"] is False and "déjà" in again["problems"][0] and len(runs) == 3
        info = c.get("/etiquettes/export").json()
        assert (info["version"], info["deja"], info["premier_bac"]) == ("A", 2, "A13")
        assert info["dernier_utilise"] == "A12"   # shown beside « Premier bac »
        # « déjà faite avant » says which, and the export that prepared it (Saad, 2026-10-08)
        assert [x["commande"] for x in info["deja_liste"]] == ["453614", "453615"]
        assert all(re.fullmatch(r"le \d\d/\d\d à \d\d:\d\d", x["quand"]) and not x["ecartee"] for x in info["deja_liste"])
        assert 0 <= info["age_min"] < 5   # the export was written moments ago: the page does not lock
        old = os.path.getmtime(tmp_path / "export.xlsx") - 45 * 60
        os.utime(tmp_path / "export.xlsx", (old, old))
        assert c.get("/etiquettes/export").json()["age_min"] >= 45   # past 30: the page locks until « Actualiser »
    journal = (tmp_path / "out" / "journal.csv").read_text(encoding="utf-8-sig").splitlines()
    assert journal[0].startswith("date;export;commande") and len(journal) == 1 + 2 + 2 + 2 + 2
    assert "annulée" in journal[1] and "à compléter" in journal[3]
    assert journal[-1].endswith(";à vérifier;fichier écrit")


def test_labels_go_on_without_the_orders_the_shop_refuses_and_print_what_was_typed(tmp_path, monkeypatch):
    """2026-10-06: nothing in the sheet or the shop stops the whole export any more. An order the
    shop refuses is left out (never pasted, never noted: a new export makes it once corrected),
    a field the sheet left empty is typed on the page and printed, and both are said and journaled."""
    pytest.importorskip("fastapi")
    import json
    from fastapi.testclient import TestClient
    from openpyxl import load_workbook

    api, runs, shop, labels = _version_a(tmp_path, monkeypatch)
    shop["annulees"] = {"453614"}
    labels[0] = SEED[:3] + ["#N/A", "#N/A"] + SEED[5:]
    cle = "SEED WEED - 10 GRAMMES"
    with TestClient(api.app) as c:
        refus = c.post("/etiquettes", json={"premier_bac": "A11"}).json()
        assert refus["ecarter"] == ["453614"] and runs == []
        sans = c.post("/etiquettes", json={"premier_bac": "A11", "sans": ["453614"]}).json()
        assert runs == [("A11", ["453615"])]   # pasted without it
        assert [(d["cle"], d["champs"]) for d in sans["completer"]] == [(cle, ["batch", "catégorie"])]
        tout = c.post("/etiquettes", json={"premier_bac": "A11", "sans": ["453614", "453615"]}).json()
        assert tout["ok"] is False and "écartées" in tout["problems"][0] and len(runs) == 1
        ok = c.post("/etiquettes", json={"premier_bac": "A11", "sans": ["453614"],
                                         "valeurs": {cle: {"batch": "4471", "catégorie": "Hydroponique"}}}).json()
        assert ok["ok"] is True and ok["commandes"] == 1
        dit = " ".join(ok["avertissements"])
        assert "453614 écartée" in dit and "complété ici" in dit and "batch « 4471 »" in dit
        etq = c.get("/etiquettes/apercu").json()["etiquettes"]
        assert [(e["batch"], e["categorie"]) for e in etq] == [(4471, "Hydroponique")]
        # « Recommencer » or a reload on the same file: the order left out is not « à préparer » again
        info = c.get("/etiquettes/export").json()
        assert (info["ecartees"], info["deja"], info["commandes"]) == (["453614"], 2, 2)
        assert [(x["commande"], x["ecartee"], bool(x["quand"])) for x in info["deja_liste"]] ==                [("453614", True, False), ("453615", False, True)]   # left out of this file / prepared
    memo = json.loads((tmp_path / "etiquettes_imprimees.json").read_text(encoding="utf-8"))
    assert set(memo["commandes"]) == {"453615"}   # the refused order comes back with a new export
    ws = load_workbook(tmp_path / "out" / "EXPORT ETIQUETTE.xlsx").active
    assert [c.value for c in ws[2]][3:7] == [4471, "Fleur", 1, "CBD hydro"]
    journal = (tmp_path / "out" / "journal.csv").read_text(encoding="utf-8-sig").splitlines()
    assert "batch « 4471 »" in journal[-1] and "fichier écrit" in journal[-1]


def test_step_1_says_which_orders_done_before_still_have_no_carrier_label(tmp_path, monkeypatch):
    """Bug 5 (12 Oct): 458921 (C23) was refused at the carrier step at 13:36, prepared all the same, then
    skipped by the 14:03 export as « déjà faite » with nothing on screen; 458883 (B47) the same after 12:09.
    Step 1 asks the shop's plugin, in one short status read, which « déjà faites » have no carrier label.
    A shop that does not answer only leaves that out: step 1 never waits on it, never stops."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    api, runs, shop, labels = _version_a(tmp_path, monkeypatch)

    class Plugin:   # its status read: 453615 booked, 453614 still without its Colissimo label
        timeout, appels, panne = 90.0, [], False

        def etat(self, orders):
            self.appels.append((list(orders), self.timeout))
            if self.panne:
                raise TimeoutError("timed out")
            return {o: {"carrier": "colissimo", "booked": o == "453615"} for o in orders}

    plugin = Plugin()
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: plugin)
    with TestClient(api.app) as c:
        assert c.get("/etiquettes/export").json()["deja_liste"] == [] and plugin.appels == []   # nothing done: no call
        assert c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["ok"]
        deja = c.get("/etiquettes/export").json()["deja_liste"]
        assert [(x["commande"], x.get("sans_etiquette"), x.get("transporteur"), x.get("dans_feuille")) for x in deja] == \
               [("453614", True, "colissimo", False), ("453615", None, None, None)]
        assert plugin.appels == [(["453614", "453615"], 5.0)]   # one call, 5 s at most: never a booking's 90 s

        class Feuille:   # the sheet still holds 453614's export: the carrier step can book it
            titles = list(button.TABS.values())

            def get_many(self, ranges):
                return [[["453614", "A12"]] if cells == "A2:B" else [["A11"], ["A12"], ["A13"]] for _, cells in ranges]

        monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, {"downloads": str(tmp_path)}, Feuille(), True))
        x = c.get("/etiquettes/export").json()["deja_liste"][0]
        assert (x["commande"], x["bac"], x["dans_feuille"]) == ("453614", "A12", True)

        plugin.panne = True   # the shop is down: the list as before, no warning invented, no error
        info = c.get("/etiquettes/export").json()
        assert info["ok"] and [x["commande"] for x in info["deja_liste"]] == ["453614", "453615"]
        assert not any("sans_etiquette" in x for x in info["deja_liste"])
        monkeypatch.setattr(api, "_boutique_etiquettes", lambda: None)   # carrier labels off: never asked
        assert c.get("/etiquettes/export").json()["ok"] and len(plugin.appels) == 3


def test_every_sticker_sent_is_written_down_and_a_reprint_knows_when_it_first_printed(tmp_path, monkeypatch, capsys):
    """Bug 7, 458757 (9 Oct): B34's labels printed at step 3 after the 13:34 click, and its gift sticker
    again at 14:14 from « Réimprimer une ancienne commande »: no question, no trace, a sixth bag. Every
    sticker /etiquettes/imprimer sends is now a line of impressions.csv, the step-3 print under the click's
    dated copy so the later reprint finds it; the preview says when each first printed. A journal that
    cannot be written never stops a print."""
    pytest.importorskip("fastapi")
    import shutil
    from fastapi.testclient import TestClient
    from cbdoo import api, zpl

    out, hist = tmp_path / "out", tmp_path / "out" / "historique"
    # B34 as the 13:34 click wrote it (History: historique\2026-10-09 1334, journal.csv line 651)
    button.write_label_file(HEADER_ETQ, [
        ["B34", "ICE O LATOR HASH - 4 grammes", "2", "2251", "Résine", "1", "CBD", "ICE O LATOR HASH", "4", ""],
        ["B34🎁", "AMNESIA HAZE - 8 grammes", "1", "4392", "Fleur", "2", "CBD", "AMNESIA HAZE", "8", ""],
        ["B34", "SUPER ROYAL HAZE - 10 grammes", "1", "4458", "Fleur", "1", "CBD", "SUPER ROYAL HAZE", "10", ""],
        ["B34", "SNOW WHITE - 10 grammes", "1", "4487", "Fleur", "2", "CBD", "SNOW WHITE", "10", ""]], out)
    hist.mkdir()
    copie = hist / f"2026-10-09 1334 {button.LABEL_FILE}"
    shutil.copy2(out / button.LABEL_FILE, copie)   # as POST /etiquettes keeps every click's file
    button.write_journal(out / "journal.csv", button.journal_rows(
        "2026-10-09 13:34", "orders-2026-10-09-13-34-07.xlsx", ["458757"], {"458757": "B34"}, [], "OK", "fichier écrit"))
    cfg = {"etiquettes_dir": str(out), "etiquettes_imprimante": f"file:{tmp_path / 'zebra.zpl'}", "etiquettes_dpi": 203}
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    monkeypatch.setattr(zpl, "build_etiquettes_sachets", lambda choix, *a: "^XA^XZ")
    quand = r"le \d\d/\d\d à \d\d:\d\d"
    with TestClient(api.app) as c:
        a = c.get("/etiquettes/apercu").json()["etiquettes"]
        assert {(e["imprimee"], e["derniere"]) for e in a} == {("", "")}   # nothing printed yet
        assert c.post("/etiquettes/imprimer", json={"lignes": None}).json()["imprimees"] == 5   # step 3: the roll
        a = c.get("/etiquettes/apercu", params={"fichier": copie.name}).json()["etiquettes"]
        assert all(re.fullmatch(quand, e["imprimee"]) and e["derniere"] == e["imprimee"] for e in a)
        assert a[2]["bac"] == "B34🎁" and a[2]["commande"] == "458757"
        assert c.post("/etiquettes/imprimer", json={"lignes": [2], "fichier": copie.name}).json()["ok"]   # 14:14
        assert c.post("/etiquettes/imprimer", json={"lignes": [4]}).json()["ok"]   # step 3: one torn label
        assert re.fullmatch(quand, c.get("/etiquettes/apercu").json()["etiquettes"][4]["imprimee"])
    lignes = (out / "impressions.csv").read_text(encoding="utf-8-sig").splitlines()
    assert lignes[0] == "date;fichier;bac;commande;produit;grammes;motif"
    rows = [ligne.split(";") for ligne in lignes[1:]]
    assert len(rows) == 7 and {r[1] for r in rows} == {copie.name}   # the current file is its click's copy
    assert all(re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", r[0]) for r in rows)
    assert [r[2:] for r in rows[:3]] == [["B34", "458757", "ICE O LATOR HASH", "4", "impression (fichier entier)"]] * 2 \
        + [["B34🎁", "458757", "AMNESIA HAZE", "8", "impression (fichier entier)"]]
    assert rows[5][2:] == ["B34🎁", "458757", "AMNESIA HAZE", "8", "réimpression (ancienne commande)"]
    assert rows[6][2:] == ["B34", "458757", "SNOW WHITE", "10", "réimpression (sélection)"]
    log = [ligne for ligne in capsys.readouterr().out.splitlines() if " etiquettes : " in ligne]
    assert len(log) == 3 and log[0].endswith(f"etiquettes : 5 envoyées à la Zebra, {copie.name}, fichier entier")
    assert log[1].endswith(f"etiquettes : 1 envoyée à la Zebra, {copie.name}, ancienne commande, n° 3")

    (out / "impressions.csv").unlink()
    (out / "impressions.csv").mkdir()   # open in Excel: unreadable and unwritable
    with TestClient(api.app) as c:
        assert c.get("/etiquettes/apercu").json()["etiquettes"][0]["imprimee"] == ""   # the page goes by the file's time
        assert c.post("/etiquettes/imprimer", json={"lignes": [0]}).json() == {
            "ok": True, "imprimees": 1, "imprimante": f"file:{tmp_path / 'zebra.zpl'}"}   # printed all the same
    assert "impressions.csv pas écrit" in capsys.readouterr().out


def _evenements(tmp_path) -> list[dict]:
    import json
    from cbdoo import logs
    chemin = logs.chemin_du_jour(tmp_path / "logs", "evenements", ".jsonl")
    return [json.loads(x) for x in chemin.read_text(encoding="utf-8").splitlines()]


def test_a_labels_click_leaves_one_event_line_and_keeps_its_raw_export(tmp_path, monkeypatch):
    """2026-10-12 (REPORT bug 8): a click left only journal.csv, cut at 300 characters, and the raw
    exports stayed in Downloads. Each click is now one JSON line in logs\\evenements-<day>.jsonl
    (what was asked, what was answered, the export read) and its export is copied once into
    Étiquettes du jour\\exports\\."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    api, runs, shop, labels = _version_a(tmp_path, monkeypatch)
    with TestClient(api.app) as c:
        shop["statut"] = "cancelled"
        assert c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["ok"] is False
        shop["statut"] = "processing"
        assert c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["ok"] is True
    refus, fait = _evenements(tmp_path)
    assert [(e["quoi"], e["ok"], e["export"]) for e in (refus, fait)] == [
        ("etiquettes", False, "export.xlsx"), ("etiquettes", True, "export.xlsx")]
    assert "annulée" in " ".join(refus["problems"]) and refus["demande"]["premier_bac"] == "A11"
    assert (fait["etiquettes"], fait["commandes"], fait["premier_bac"]) == (1, 2, "A11")
    assert fait["fichier"].endswith("EXPORT ETIQUETTE.xlsx") and fait["duree_s"] >= 0
    assert (tmp_path / "out" / "exports" / "export.xlsx").exists()


def test_a_click_that_crashes_is_noted_and_the_notes_never_stop_a_click(tmp_path, monkeypatch):
    """A 500 leaves its line with the error; an archive that cannot be written and an event writer
    that raises cost their own line, never the click."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import logs

    api, runs, shop, labels = _version_a(tmp_path, monkeypatch)
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "exports").write_text("un fichier là où le dossier devrait être")
    run = button.run

    def panne(*a, **kw):
        raise RuntimeError("Google a répondu 503")

    monkeypatch.setattr(button, "run", panne)
    with TestClient(api.app, raise_server_exceptions=False) as c:
        assert c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).status_code == 500
        (ligne,) = _evenements(tmp_path)
        assert (ligne["ok"], ligne["erreur"], ligne["export"]) == (False, "RuntimeError: Google a répondu 503",
                                                                  "export.xlsx")
        monkeypatch.setattr(button, "run", run)

        def disque_plein(*a, **kw):
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(logs, "evenement", disque_plein)
        ok = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
    assert ok["ok"] is True and (tmp_path / "out" / "EXPORT ETIQUETTE.xlsx").exists()


# -- Jay's check before the export (Michal, 2026-10-06): said to Lukas, never a stop --

def test_jays_number_and_the_payment_date_decide_which_orders_he_has_seen(monkeypatch):
    """Woo numbers follow creation, not payment: 458310 was paid after Jay typed 458320, so he
    cannot have seen it, lower number or not. The shop is asked once per order, then remembered."""
    import types
    from cbdoo import api

    monkeypatch.setattr(api, "_payees", {})
    paye = {"458300": "2026-10-07T07:00:00", "458310": "2026-10-07T09:30:00"}   # GMT
    appels = []

    def lire(path, **q):
        appels.append(q["include"])
        return [{"number": n, "date_paid_gmt": paye.get(n)} for n in q["include"].split(",")]

    monkeypatch.setattr(api, "_boutique", lambda **kw: types.SimpleNamespace(_get=lire))
    sav = {"numero": "458320", "quand": "2026-10-07T10:00:00+02:00"}   # 08:00 GMT
    commandes = {"458300", "458310", "458321", "X1"}
    assert api._sav_non_verifiees(commandes, sav) == ["X1", "458310", "458321"]
    assert api._sav_non_verifiees(commandes, sav) == ["X1", "458310", "458321"] and len(appels) == 1
    assert api._sav_non_verifiees(commandes, None) == ["X1", "458300", "458310", "458321"]   # never checked
    monkeypatch.setattr(api, "_payees", {})

    def en_panne(**kw):
        raise OSError("site injoignable")

    monkeypatch.setattr(api, "_boutique", en_panne)   # shop down: the number alone decides, never a crash
    assert api._sav_non_verifiees(commandes, sav) == ["X1", "458321"]


def test_an_export_is_judged_by_the_last_check_typed_before_its_file():
    """Jay's gifts reach an export only if he wrote them before Lukas downloaded it."""
    from datetime import datetime
    from cbdoo import api
    checks = [{"numero": "458300", "quand": "2026-10-07T09:00:00+02:00"},
              {"numero": "458350", "quand": "2026-10-07T09:20:00+02:00"},
              {"numero": "458320", "quand": "2026-10-07T09:40:00+02:00"}]   # a typo put right
    a = lambda h: datetime.fromisoformat(f"2026-10-07T{h}:00+02:00").timestamp()  # noqa: E731
    assert api._sav_avant(checks, a("08:59")) is None
    assert api._sav_avant(checks, a("09:30"))["numero"] == "458350"
    assert api._sav_avant(checks, a("10:00"))["numero"] == "458320"   # the latest, not the highest


def test_jays_check_is_saved_and_the_export_counts_only_its_own_orders(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    import os
    import time

    api, runs, shop, labels = _version_a(tmp_path, monkeypatch)
    monkeypatch.setattr(api, "_payees", {})
    with TestClient(api.app) as c:
        assert c.get("/etiquettes/export").json()["sav"] == {
            "derniere": None, "apres_export": False, "non_verifiees": ["453614", "453615"], "relu": True}
        assert "Dernière commande vérifiée" in c.get("/sav").text
        for faux in ["45361x", "453614²", "", "0"]:   # « ² »: the AZERTY key, a digit to Python, not to int()
            assert c.post("/sav", json={"numero": faux}).json()["ok"] is False
        ok = c.post("/sav", json={"numero": " #453 614 "}).json()
        assert ok["ok"] and ok["derniere"]["numero"] == "453614" and ok["derniere"]["aujourdhui"]
        assert c.get("/sav/etat").json()["derniere"] == ok["derniere"]
        # typed after this file was downloaded: « Préparer » reads his notes on the shop (2026-10-08), so it counts
        sav = c.get("/etiquettes/export").json()["sav"]
        assert (sav["relu"], sav["apres_export"], sav["non_verifiees"]) == (True, False, ["453615"])   # above his number
        with monkeypatch.context() as m:   # no shop set up: only the file has his gifts, and it is older
            m.setattr(api, "_boutique", lambda **kw: None)
            sav = c.get("/etiquettes/export").json()["sav"]
            assert (sav["relu"], sav["apres_export"], sav["non_verifiees"]) == (False, True, ["453614", "453615"])
            plus_tard = time.time() + 60   # Lukas redoes the export once Jay is done
            os.utime(tmp_path / "export.xlsx", (plus_tard, plus_tard))
            sav = c.get("/etiquettes/export").json()["sav"]
            assert sav["apres_export"] is False and sav["non_verifiees"] == ["453615"]
        avant = time.time() - 3600   # a file from before his check: the click reads the shop, judged at the click
        os.utime(tmp_path / "export.xlsx", (avant, avant))
        assert c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["ok"] is True   # never a stop
        # both prepared: nothing of this file is left to count
        assert c.get("/etiquettes/export").json()["sav"]["non_verifiees"] == []
    journal = (tmp_path / "out" / "journal.csv").read_text(encoding="utf-8-sig").splitlines()
    assert journal[-1].endswith(";fichier écrit | SAV : 1 non vérifiée")


def test_the_click_pastes_jays_note_as_the_shop_has_it_now(tmp_path, monkeypatch):
    """458625 (2026-10-08): « Ajouter 4 g White Widow V3. » written 15 min after the download, its
    bag never printed. « Préparer » reads every order on the shop anyway: the note as it is at the
    click goes into the paste, on every row of the order, and the page and the journal say which
    orders it changed. A shop that does not answer leaves the export's note, as before."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    api, runs, shop, labels = _version_a(tmp_path, monkeypatch)
    vide = [""] * 40
    export = [["Order Number", "Order Status", "Order Date", "Customer Note"] + vide,
              ["453615", "processing", "", "Merci"] + vide, ["453615", "processing", "", "Merci"] + vide,
              ["453614", "processing", "", "'- KDO1: 2g Lifter USA;"] + vide]   # as read_export guards it
    monkeypatch.setattr(button, "read_export", lambda path: export)
    collees, faux = [], button.run
    monkeypatch.setattr(button, "run", lambda sheet, rows, *a: collees.append(rows) or faux(sheet, rows, *a))
    shop["notes"] = {"453615": "Merci\r\nAjouter 4 g White Widow V3.", "453614": "- KDO1: 2g Lifter USA;"}
    with TestClient(api.app) as c:
        ok = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
        assert ok["ok"] is True and export[1][3] == "Merci"   # the export itself is left as read
        assert [r[3] for r in collees[-1][1:]] == ["Merci\r\nAjouter 4 g White Widow V3."] * 2 + [
            "'- KDO1: 2g Lifter USA;"]   # the same gift note: unchanged, never a formula
        assert [a for a in ok["avertissements"] if "relue" in a] == [
            "Note SAV relue sur le site : commande 453615 (changée après l'export téléchargé : "
            "ces étiquettes suivent le site)."]
        (tmp_path / "etiquettes_imprimees.json").unlink()   # the same export once more, the shop down

        class EnPanne:
            def _get(self, path, **q):
                raise OSError("site injoignable")

        monkeypatch.setattr(api, "_boutique", EnPanne)
        ok = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
        assert ok["ok"] is True and "Site non vérifié" in ok["avertissements"][0]
        assert [r[3] for r in collees[-1][1:]] == ["Merci", "Merci", "'- KDO1: 2g Lifter USA;"]
    journal = (tmp_path / "out" / "journal.csv").read_text(encoding="utf-8-sig").splitlines()
    assert journal[2].endswith(";fichier écrit | Note SAV relue sur le site : commande 453615")
    assert journal[-1].endswith(";non vérifié;fichier écrit")


def test_a_dropped_sheet_echo_is_only_on_its_orders_journal_line(tmp_path, monkeypatch):
    """The guard's drop (button._doublons) changes nothing for the team: apply_sav keeps it off the page (Michal
    2026-10-15: "good to keep in the log", proved in test_button), and journal.csv keeps it on that order's line
    only, past the 300 characters the click's own result is cut to."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    api, runs, shop, labels = _version_a(tmp_path, monkeypatch)
    dit = ("commande 453615 (A11), note SAV « Ajouter 2 g QUEEN CALI HAZE » : 1 seule étiquette imprimée. La feuille "
           "en ajoutait une 2e pour ce sachet, au nom de « AMNESIA HAZE » (erreur de la feuille) : retirée. Rien à faire.")
    faux = button.run   # as apply_sav returns it: the order's journal line, no page warning
    monkeypatch.setattr(button, "run", lambda *a: {**faux(*a), "warnings": [], "par_commande": {"453615": [dit]}})
    with TestClient(api.app) as c:
        ok = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
    assert ok["ok"] is True and not any("Rien à faire" in a for a in ok["avertissements"])
    journal = (tmp_path / "out" / "journal.csv").read_text(encoding="utf-8-sig").splitlines()
    assert journal[1].split(";")[2] == "453614" and journal[1].endswith(";fichier écrit")
    assert journal[2].split(";")[2] == "453615" and journal[2].endswith(f";fichier écrit | {dit}")


def test_a_batch_the_product_base_lost_is_proposed_from_the_last_label_printed(tmp_path, monkeypatch):
    """Lukasz 2026-10-15, A25: WeNeed | SOLERO CREAM (4473) left the product base, the page asked its batch,
    nobody knew it and the sticker came out blank. The page now pre-fills the last batch this station printed
    for it (a blank one, like that A25 sticker, is skipped), and says where it comes from. Newest copy first,
    each field on its own, never from a box's bag (it carries the box catalogue's batch), a broken copy skipped."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    api, runs, shop, labels = _version_a(tmp_path, monkeypatch)
    hist = tmp_path / "out" / "historique"
    hist.mkdir(parents=True)
    solero = lambda bac, batch, t2: [bac, "WeNeed | SOLERO CREAM - 4 grammes", "1", batch, "Fleur", "2", t2,  # noqa: E731
                                     "WeNeed | SOLERO CREAM", "4", ""]
    copies = {"2026-10-13 090000": [solero("A20", "4470", "CBD hydro")],   # older lot: never over a newer one
              "2026-10-14 070512": [solero("A21", "4473", "")],             # a gift row: no sub-type, no category
              "2026-10-15 071003": [solero("A25", "", ""),                  # the blank A25 sticker
                                    solero("A35.BW", "4496", "CBD hydro")]}  # inside a WeNeed box: the box's lot
    for jour, rows in copies.items():
        button.write_label_file(HEADER_ETQ, [SEED] + rows, tmp_path / "out")
        (tmp_path / "out" / button.LABEL_FILE).replace(hist / f"{jour} {button.LABEL_FILE}")
    (hist / f"2026-10-16 060000 {button.LABEL_FILE}").write_bytes(b"not a workbook")   # broken: skipped
    labels[0] = ["A12", "WeNeed | SOLERO CREAM - 10 grammes", "1", "", "#N/A", "2", "#N/A",
                 "WeNeed | SOLERO CREAM", "10", ""]   # the live sheet of 2026-10-16
    with TestClient(api.app) as c:
        demande = c.post("/etiquettes", json={"premier_bac": "A11"}).json()
    [d] = demande["completer"]
    assert d["champs"] == ["batch", "catégorie"]
    # the batch from 14/10 (not the box's 4496, not 13/10's 4470), the category from 13/10 (14/10 had none)
    assert d["proposes"] == {"batch": "4473", "catégorie": "Hydroponique"} and "(14/10)" in d["indice"]
    # a product this station never printed: nothing guessed, the boxes stay empty as before
    labels[0] = ["A12", "NOUVEAUTE - 2 grammes", "1", "", "#N/A", "2", "#N/A", "NOUVEAUTE", "2", ""]
    with TestClient(api.app) as c:
        [d] = c.post("/etiquettes", json={"premier_bac": "A11"}).json()["completer"]
    assert d["proposes"].get("batch", "") == "" and "indice" not in d
    # only its category missing, and history only says "CBD" (fleur, résine or small bud): left to type, no hint
    labels[0] = SEED[:4] + ["#N/A", "1", "#N/A"] + SEED[7:]
    with TestClient(api.app) as c:
        [d] = c.post("/etiquettes", json={"premier_bac": "A11"}).json()["completer"]
    assert d["champs"] == ["catégorie"] and d["proposes"].get("catégorie", "") == "" and "indice" not in d


def test_an_order_number_the_shop_does_not_know_is_refused(tmp_path, monkeypatch):
    """A number typed too high would show every order as checked: the shop must know it. A shop
    that does not answer keeps Jay's number all the same."""
    pytest.importorskip("fastapi")
    import types
    import urllib.error
    from fastapi.testclient import TestClient
    from cbdoo import api

    def lire(path, **q):
        raise urllib.error.HTTPError(path, 404, "Not Found", {}, None)

    monkeypatch.setenv("CBDOO_DB", str(tmp_path / "api.db"))
    monkeypatch.setattr(api, "_boutique", lambda **kw: types.SimpleNamespace(_get=lire))
    with TestClient(api.app) as c:
        r = c.post("/sav", json={"numero": "458999"}).json()
        assert r["ok"] is False and "n'existe pas" in r["probleme"]
        assert c.get("/sav/etat").json()["derniere"] is None
        monkeypatch.setattr(api, "_boutique", lambda **kw: types.SimpleNamespace(
            _get=lambda path, **q: (_ for _ in ()).throw(TimeoutError("lent"))))
        assert c.post("/sav", json={"numero": "458999"}).json()["ok"] is True


def qr_sachet(commande, k, n, nom, poids):
    from cbdoo.qrcam import code_produit
    return f"{commande}-{k}/{n}-{code_produit(nom, poids)}"


def test_the_camera_ticks_the_parcel_bag_by_bag(tmp_path):
    from cbdoo.qrcam import bilan
    a11 = {**order("453615", "A11", [("SEED WEED", "10 g"), ("SEED WEED", "10 g")]), "attendu": 2}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(),
              source=lambda: [a11, order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")])])
    p.charger()
    p.scan("A11")
    un, deux = (qr_sachet("453615", k, 2, "SEED WEED", 10) for k in (1, 2))
    assert p.camera(bilan([])) is None                                # nothing read, no push
    e = p.camera(bilan([un]))
    assert e["commande"]["camera"] == {"vus": [1], "n": 2, "attente": False, "question": None} and e["commande"]["coches"] == [True, False]
    assert not e["commande"]["compte"]["fait"]
    assert p.camera(bilan([un])) is None                              # nothing new: no push
    e = p.camera(bilan([deux]))                                       # bag 1 now covered, still counted
    assert all(e["commande"]["coches"]) and not e["commande"]["compte"]["fait"]
    assert e["commande"]["camera"]["attente"] is True                 # the page keeps sending frames
    p.now.t += 1.9
    assert p.camera(bilan([un, deux])) is None                        # still within the two seconds
    p.now.t += 0.2
    e = p.camera(bilan([un, deux]))
    assert e["commande"]["compte"]["fait"] and e["commande"]["camera"]["attente"] is False
    assert p.camera(bilan([un, deux])) is None                        # done: the frames can stop
    assert p.pedale(JPEG)["commande"]["photo"]                        # straight to the photo


@pytest.mark.parametrize("arrive", ["doublon", "etranger"])
def test_a_bad_bag_laid_during_the_two_seconds_keeps_the_count_for_the_hand(tmp_path, arrive):
    from cbdoo.qrcam import bilan
    p = poste_camera(tmp_path, deux_produits(), {**order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")]), "attendu": 1})
    p.scan("A11")
    assert p.camera(bilan([QR_SEED, QR_AMNESIA]))["commande"]["camera"]["attente"] is True
    p.now.t += 1
    tard = QR_SEED if arrive == "doublon" else qr_sachet("453614", 1, 1, "OLIVETTE AMNESIA", 6)
    e = p.camera(bilan([QR_SEED, QR_AMNESIA, tard]))
    assert e["flash"] and e["commande"]["camera"]["attente"] is False
    p.now.t += 5
    assert p.camera(bilan([QR_SEED, QR_AMNESIA])) is None and not p.etat()["commande"]["compte"]["fait"]


def test_a_wait_left_half_way_never_finishes_on_a_later_opening(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_camera(tmp_path, deux_produits())
    p.scan("A11")
    assert p.camera(bilan([QR_SEED, QR_AMNESIA]))["commande"]["camera"]["attente"] is True
    p.quitter()
    p.now.t += 3600
    e = p.scan("A11")
    assert not (e["commande"]["camera"] or {}).get("attente")
    assert p.camera(bilan([])) is None and not p.etat()["commande"]["compte"]["fait"]


def test_a_sticker_with_another_total_during_the_wait_keeps_the_count_for_the_hand(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_camera(tmp_path, deux_produits())
    p.scan("A11")
    p.camera(bilan([QR_SEED, QR_AMNESIA]))
    assert "3 sachets" in p.camera(bilan([qr_sachet("453615", 3, 3, "SEED WEED", 10)]))["flash"]["texte"]
    p.now.t += 5
    p.camera(bilan([QR_SEED, QR_AMNESIA]))
    assert not p.etat()["commande"]["compte"]["fait"]


def test_the_keypad_comes_back_if_the_camera_goes_away_during_the_wait(tmp_path):
    from cbdoo.qrcam import bilan
    allumee = [True]
    p = poste_camera(tmp_path, deux_produits(), camera_on=lambda: allumee[0])
    p.scan("A11")
    assert p.camera(bilan([QR_SEED, QR_AMNESIA]))["commande"]["camera"]["attente"] is True
    allumee[0] = False                                                # switched off during the wait
    assert p.etat()["commande"]["camera"]["attente"] is False
    allumee[0] = True
    assert p.etat()["commande"]["camera"]["attente"] is True
    p.now.t += 8                                                      # still on, but no frame came: unplugged
    assert p.etat()["commande"]["camera"]["attente"] is False


def test_with_the_camera_switched_off_nothing_is_read(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_camera(tmp_path, deux_produits(), camera_on=lambda: False)
    e = p.scan("A11")
    assert e["commande"]["camera_on"] is False                        # the page stops sending frames
    assert p.camera(bilan([QR_SEED])) is None and p.etat()["commande"]["coches"] == [False, False]


def test_with_the_scan_print_switched_off_the_bin_scan_prints_nothing(tmp_path):
    asked = []
    p = Poste(db.connect(tmp_path / "e.db"), tmp_path / "photos", now=Clock(), au_scan=lambda e1: asked.append(e1) or {"ok": True},
              au_scan_on=lambda: False, source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")])])
    p.charger()
    assert p.scan("A11")["mode"] == "ouverte"
    fini_au_scan(p)
    assert asked == []


def test_the_camera_ticks_the_line_of_the_product_it_read_and_says_a_wrong_one(tmp_path):
    from cbdoo.qrcam import bilan
    a11 = {**order("453615", "A11", [("SEED WEED", "10 g"), ("AMNESIA HAZE", "4 g")]), "attendu": 2}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(), source=lambda: [a11])
    p.charger()
    p.scan("A11")
    e = p.camera(bilan([qr_sachet("453615", 2, 2, "AMNESIA HAZE", 4)]))
    assert e["commande"]["coches"] == [False, True]                   # the line still white is what is missing
    e = p.camera(bilan([qr_sachet("453615", 1, 2, "SEED WEED", 4)]))  # the right name at the wrong weight
    assert e["flash"]["texte"].startswith("Sachet 1/2 : ce produit n'est pas (ou plus) dans cette commande")
    assert e["commande"]["coches"] == [False, True] and not e["commande"]["compte"]["fait"]


def poste_camera(tmp_path, *commandes, **k):
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(), source=lambda: list(commandes), **k)
    p.charger()
    return p


def deux_produits(e1="453615", e4="A11", **k):
    return {**order(e1, e4, [("SEED WEED", "10 g"), ("AMNESIA HAZE", "4 g")]), "attendu": 2, **k}


QR_SEED, QR_AMNESIA = qr_sachet("453615", 1, 2, "SEED WEED", 10), qr_sachet("453615", 2, 2, "AMNESIA HAZE", 4)


def poste_qui_demande(tmp_path, *commandes):
    """The bench with « Demander avant de cocher » on; p.demande["on"] is the switch."""
    interrupteur = {"on": True}
    p = poste_camera(tmp_path, *commandes, camera_demande=lambda: interrupteur["on"])
    p.demande = interrupteur
    p.scan("A11")
    return p


def question_posee(p, codes):
    """All the bags seen, then the two seconds: the tablet asks."""
    from cbdoo.qrcam import bilan
    p.camera(bilan(codes))
    p.now.t += 2.1
    return p.camera(bilan(codes))["commande"]


def test_with_the_switch_on_the_camera_ticks_nothing_and_asks(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_qui_demande(tmp_path, deux_produits())
    e = p.camera(bilan([QR_SEED]))
    assert e["commande"]["coches"] == [False, False] and e["commande"]["camera"]["question"] is None   # one of two: no question
    assert p.camera(bilan([QR_SEED, QR_AMNESIA]))["commande"]["camera"]["question"] is None            # the two seconds
    p.now.t += 2.1
    c = p.camera(bilan([QR_SEED, QR_AMNESIA]))["commande"]
    assert c["coches"] == [False, False] and not c["compte"]["fait"]
    q = c["camera"]["question"]
    assert q["n"] == 2 and not q["autres"] and not q["douteux"]
    assert sorted((l["nom"], l["vus"], l["attendus"]) for l in q["lignes"]) == [("AMNESIA HAZE", 1, 1), ("SEED WEED", 1, 1)]
    assert p.camera(bilan([QR_SEED, QR_AMNESIA])) is None                                               # asked once, no flicker
    c = p.camera_reponse(True)["commande"]
    assert c["coches"] == [True, True] and c["compte"]["fait"] and c["camera"]["question"] is None      # straight to the photo
    assert p.pedale(JPEG)["commande"]["photo"]


def test_answering_no_ticks_nothing_and_leaves_the_parcel_to_the_hand(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_qui_demande(tmp_path, deux_produits())
    question_posee(p, [QR_SEED, QR_AMNESIA])
    c = p.camera_reponse(False)["commande"]
    assert c["coches"] == [False, False] and not c["compte"]["fait"] and c["camera"]["question"] is None
    p.now.t += 5
    assert p.camera(bilan([QR_SEED, QR_AMNESIA])) is None                                              # never asks again
    p.demande["on"] = False                                                                            # nor ticks if switched off now
    assert p.camera(bilan([QR_SEED, QR_AMNESIA])) is None and p.etat()["commande"]["coches"] == [False, False]
    assert p.camera_reponse(True)["commande"]["coches"] == [False, False]                              # a late second tap


def test_a_wrong_product_is_shown_and_oui_never_closes_the_count(tmp_path):
    p = poste_qui_demande(tmp_path, deux_produits())
    c = question_posee(p, [QR_SEED, qr_sachet("453615", 2, 2, "WHITE WIDOW", 4)])
    lignes = sorted((l["nom"] or "", l["vus"], l["attendus"]) for l in c["camera"]["question"]["lignes"])
    assert lignes == [("", 1, 0), ("AMNESIA HAZE", 0, 1), ("SEED WEED", 1, 1)]                         # no name: on no line of this order
    c = p.camera_reponse(True)["commande"]
    assert c["coches"] == [True, False] and not c["compte"]["fait"]                                    # only the right bag ticked


def test_a_late_bag_or_a_stranger_shows_on_the_question(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_qui_demande(tmp_path, deux_produits(), {**order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")]), "attendu": 1})
    p.camera(bilan([QR_SEED, QR_AMNESIA]))
    p.now.t += 1.5
    autre = qr_sachet("453614", 1, 1, "OLIVETTE AMNESIA", 6)
    assert p.camera(bilan([QR_SEED, QR_AMNESIA, autre]))["commande"]["camera"]["question"] is None     # it starts the seconds again
    p.now.t += 1.5
    assert p.camera(bilan([QR_SEED, QR_AMNESIA])) is None
    p.now.t += 0.6
    c = p.camera(bilan([QR_SEED, QR_AMNESIA]))["commande"]
    assert c["camera"]["question"]["autres"] == ["453614"]
    assert not p.camera_reponse(True)["commande"]["compte"]["fait"]                                    # a stranger: the count stays for the hand


def test_switching_the_question_off_lets_the_camera_tick_alone_at_once(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_qui_demande(tmp_path, deux_produits())
    assert question_posee(p, [QR_SEED, QR_AMNESIA])["camera"]["question"]
    p.demande["on"] = False
    assert p.etat()["commande"]["camera"]["question"] is None                                          # the tablet is freed at once
    c = p.camera(bilan([QR_SEED, QR_AMNESIA]))["commande"]
    assert c["coches"] == [True, True] and not c["compte"]["fait"]                                     # bags already seen tick now
    p.now.t += 2.1
    assert p.camera(bilan([QR_SEED, QR_AMNESIA]))["commande"]["compte"]["fait"]


def test_the_question_comes_back_on_a_parcel_left_and_reopened(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_qui_demande(tmp_path, deux_produits())
    p.camera(bilan([QR_SEED, QR_AMNESIA]))                                                             # all seen, left during the seconds
    p.quitter()
    p.scan("A11")
    assert p.etat()["commande"]["camera"]["question"] is None
    p.camera(bilan([QR_SEED, QR_AMNESIA]))
    p.now.t += 2.1
    assert p.camera(bilan([QR_SEED, QR_AMNESIA]))["commande"]["camera"]["question"]["n"] == 2


def test_a_stray_sticker_with_another_total_is_shown_and_does_not_cancel_the_question(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_qui_demande(tmp_path, deux_produits())
    assert "3 sachets" in p.camera(bilan([qr_sachet("453615", 3, 3, "SEED WEED", 10)]))["flash"]["texte"]
    q = question_posee(p, [QR_SEED, QR_AMNESIA])["camera"]["question"]
    assert q["n"] == 2 and q["ecart"] == 3
    c = p.camera_reponse(True)["commande"]
    assert c["coches"] == [True, True] and not c["compte"]["fait"]                                     # the count stays for the hand


def test_every_line_ticked_by_hand_in_the_two_seconds_asks_nothing(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_qui_demande(tmp_path, deux_produits())
    p.camera(bilan([QR_SEED, QR_AMNESIA]))
    p.coche(0), p.coche(1)
    p.now.t += 2.1
    p.camera(bilan([QR_SEED, QR_AMNESIA]))
    assert p.etat()["commande"]["camera"]["question"] is None


def test_a_busy_database_leaves_the_question_up_to_tap_again(tmp_path):
    class Occupee:
        def __init__(self, conn):
            self.conn = conn

        def __getattr__(self, k):                   # reads go through, the write is refused
            return getattr(self.conn, k)

        def __enter__(self):
            raise RuntimeError("database is locked")

        def __exit__(self, *a):
            return False

    p = poste_qui_demande(tmp_path, deux_produits())
    question_posee(p, [QR_SEED, QR_AMNESIA])
    vrai, p.conn = p.conn, Occupee(p.conn)
    with pytest.raises(RuntimeError):
        p.camera_reponse(True)
    p.conn = vrai
    assert p.etat()["commande"]["camera"]["question"]
    assert p.camera_reponse(True)["commande"]["coches"] == [True, True]


def test_a_bag_of_another_order_is_still_said_after_the_answer(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_qui_demande(tmp_path, deux_produits(), {**order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")]), "attendu": 1})
    question_posee(p, [QR_SEED, QR_AMNESIA])
    p.camera_reponse(False)
    autre = qr_sachet("453614", 1, 1, "OLIVETTE AMNESIA", 6)
    assert "453614" in p.camera(bilan([QR_SEED, QR_AMNESIA, autre]))["flash"]["texte"]


def test_only_a_real_answer_goes_in_the_log(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from cbdoo import api
    p, lignes = poste_qui_demande(tmp_path, deux_produits()), []
    question_posee(p, [QR_SEED, QR_AMNESIA])
    monkeypatch.setattr(api, "_poste", lambda: p)
    monkeypatch.setattr(api, "_noter", lignes.append)
    c = TestClient(api.app)
    for _ in range(2):                                                                                  # a double tap
        assert c.post("/poste/camera-reponse", json={"e1": "453615", "oui": False}).status_code == 200
    assert len(lignes) == 1 and "NON" in lignes[0] and "453615" in lignes[0]


def test_a_hand_tick_stands_for_its_bag_when_the_answer_is_yes(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_qui_demande(tmp_path, deux_produits())
    p.coche(0)
    p.camera(bilan([QR_SEED, QR_AMNESIA]))
    p.now.t += 2.1
    assert p.camera(bilan([QR_SEED, QR_AMNESIA]))["commande"]["camera"]["question"]
    c = p.camera_reponse(True)["commande"]
    assert c["coches"] == [True, True] and c["compte"]["fait"]


def test_a_bag_of_another_order_seen_keeps_the_count_for_the_hand(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_camera(tmp_path, deux_produits(), {**order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")]), "attendu": 1})
    p.scan("A11")
    e = p.camera(bilan([QR_SEED, qr_sachet("453614", 1, 1, "OLIVETTE AMNESIA", 6)]))
    assert "453614" in e["flash"]["texte"] and e["commande"]["coches"] == [True, False]
    e = p.camera(bilan([QR_SEED, QR_AMNESIA]))                              # the stranger out of the frame now
    assert all(e["commande"]["coches"]) and not e["commande"]["compte"]["fait"]


def test_a_wrong_bag_keeps_the_count_for_the_hand_even_when_the_line_was_ticked(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_camera(tmp_path, deux_produits())
    p.scan("A11")
    p.coche(1)
    e = p.camera(bilan([QR_SEED, qr_sachet("453615", 2, 2, "WHITE WIDOW", 4)]))
    assert "pas (ou plus)" in e["flash"]["texte"]
    assert all(e["commande"]["coches"]) and not e["commande"]["compte"]["fait"]


def test_one_sticker_seen_twice_is_said_and_keeps_the_count_for_the_hand(tmp_path):
    """458757: a sticker printed again carries the same code, and the extra bag went in the parcel."""
    from cbdoo.qrcam import bilan
    p = poste_camera(tmp_path, deux_produits())
    p.scan("A11")
    e = p.camera(bilan([QR_SEED, QR_SEED, QR_AMNESIA]))
    assert "vu deux fois" in e["flash"]["texte"]
    assert all(e["commande"]["coches"]) and not e["commande"]["compte"]["fait"]


@pytest.mark.parametrize("avant", ["a la main", "reouvert"])
def test_one_bag_never_ticks_two_lines_of_the_same_product(tmp_path, avant):
    from cbdoo.qrcam import bilan
    p = poste_camera(tmp_path, {**order("453615", "A11", [("X", "10 g"), ("X", "10 g")]), "attendu": 2},
                     {**order("453614", "A12", [("Z", "6 g")]), "attendu": 1})
    p.scan("A11")
    un = qr_sachet("453615", 1, 2, "X", 10)
    if avant == "a la main":
        p.coche(0)
    else:
        p.camera(bilan([un]))
        p.quitter()
        p.scan("A12")
        p.camera(bilan([]))                                           # the camera's memory is this parcel's now
        p.quitter()
        p.scan("A11")
    assert p.camera(bilan([un]))["commande"]["coches"] == [True, False]


def test_a_stray_sticker_with_another_total_is_said_once_and_uses_up_nothing(tmp_path):
    from cbdoo.qrcam import bilan
    p = poste_camera(tmp_path, deux_produits())
    p.scan("A11")
    vieux = qr_sachet("453615", 1, 3, "SEED WEED", 10)
    assert "3 sachets" in p.camera(bilan([vieux]))["flash"]["texte"]
    assert p.camera(bilan([vieux])) is None
    assert p.camera(bilan([QR_SEED]))["commande"]["coches"] == [True, False]


def jay(tmp_path, lignes, note):
    site = {"453615": ""}
    p = poste_camera(tmp_path, {**order("453615", "A11", lignes), "attendu": len(lignes), "note": ""},
                     notes_site=lambda e1s: dict(site))
    p.relire_notes()
    p.scan("A11")
    site["453615"] = note
    p.relire_notes()
    return p


def test_the_bag_laid_ticks_the_line_jay_left_not_the_one_he_removed(tmp_path):
    from cbdoo.qrcam import bilan
    p = jay(tmp_path, [("X", "10 g"), ("X", "10 g")], "Retirer 10 g X.")
    retiree = next(k for k, l in enumerate(p.etat()["commande"]["lignes"]) if l["sav"] == "retrait")
    p.camera(bilan([qr_sachet("453615", 1, 2, "X", 10)]))
    coches = json.loads(p._row("453615")["coches"])
    assert coches[1 - retiree] is True and coches[retiree] is False


def test_a_bag_jay_removed_still_on_the_table_is_said(tmp_path):
    from cbdoo.qrcam import bilan
    p = jay(tmp_path, [("SEED WEED", "10 g"), ("AMNESIA HAZE", "4 g")], "Retirer 4 g AMNESIA HAZE.")
    e = p.camera(bilan([QR_AMNESIA]))
    assert "pas (ou plus)" in e["flash"]["texte"]


def test_jays_added_bag_keeps_the_count_for_the_hand_even_with_every_line_ticked(tmp_path):
    from cbdoo.qrcam import bilan
    p = jay(tmp_path, [("SEED WEED", "10 g")], "Ajouter 4 g WHITE WIDOW V3.")
    p.coche(1)                                                        # his bag, which has no QR of the order
    e = p.camera(bilan([qr_sachet("453615", 1, 1, "SEED WEED", 10)]))
    assert all(e["commande"]["coches"]) and not e["commande"]["compte"]["fait"]


@pytest.mark.parametrize("main_dabord", [True, False])
def test_a_line_with_no_qr_keeps_the_count_for_the_hand_whatever_the_order(tmp_path, main_dabord):
    from cbdoo.qrcam import bilan
    p = poste_camera(tmp_path, {**order("453615", "A11", [("SEED WEED", "10 g"), ("GRINDER", "")]), "attendu": 2})
    p.scan("A11")
    if main_dabord:
        p.coche(1)
    p.camera(bilan([qr_sachet("453615", 1, 1, "SEED WEED", 10)]))
    if not main_dabord:
        p.coche(1)
    assert not p.etat()["commande"]["compte"]["fait"]


def test_a_line_with_no_weight_has_no_qr_and_stays_for_the_hand(tmp_path):
    from cbdoo.qrcam import bilan
    a11 = {**order("453615", "A11", [("SEED WEED", "10 g"), ("GRINDER", "")]), "attendu": 2}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(), source=lambda: [a11])
    p.charger()
    p.scan("A11")
    e = p.camera(bilan([qr_sachet("453615", 1, 1, "SEED WEED", 10)]))
    assert e["commande"]["coches"] == [True, False] and "flash" not in {k for k, v in e.items() if v}
    assert not e["commande"]["compte"]["fait"]


def test_a_line_in_the_reports_words_is_read_but_a_box_name_is_not():
    from cbdoo.poste import _code_ligne
    from cbdoo.qrcam import code_produit
    assert _code_ligne(["LE ROYAL - 4 grammes", ""]) == code_produit("LE ROYAL", 4)
    assert _code_ligne(["BOX SIGNATURE - 20 grammes", ""]) is None


def test_labels_that_disagree_with_the_order_tick_nothing(setup):
    from cbdoo.qrcam import bilan
    p, *_ = setup
    p.scan("A11")                                                     # 2 lines
    e = p.camera(bilan(["453615-1/3-AAA", "453615-2/3-AAA", "453615-3/3-AAA"]))
    assert "3 sachets" in e["flash"]["texte"] and not any(e["commande"]["coches"])


def test_real_labels_and_the_benchs_list_agree_bag_for_bag(tmp_path):
    """Both come from the sheet by different roads: the file the Zebra prints (button.run, completer) and
    the tablet's list. A gift note, a quantity of 2, a grinder, a product completed by hand and every kind
    of box are where they could drift apart: each order here must come out clean, with no alarm."""
    from cbdoo import api
    from cbdoo.qrcam import bilan, poser_qr
    T = button.TABS
    commandes_bacs = [("453615", "A11"), ("453616", "A12"), ("453617", "A13"), ("453618", "A14")]
    feuille = Feuille({
        T["paste"]: [["Order Number", "Order Status", "Order Date", "Customer Note", "Shipping Method Title",
                      "First Name (Billing)", "Last Name (Billing)", "First Name (Shipping)", "Last Name (Shipping)"]]
                    + [[o, "processing", "", "", "GLS Domicile", "Jean", "Dupont", "", ""] for o, _ in commandes_bacs],
        T["first_bin"]: [], T["active_bins"]: [[b] for _, b in commandes_bacs],
        T["report"]: [["Emplacement", "Produit", "Quantité", "Batch", "Catégorie de produit", "VT",
                       "Catégorie de produit", "Nom produit", "Poids"],
                      ["", "", "sum"],
                      ["A11", "SEED WEED - 10 grammes", "2", "4429", "Fleur", "2", "CBD", "SEED WEED", "10"],
                      ["A11", "AMNESIA HAZE - 4 grammes", "1", "4392", "Fleur", "2", "CBD", "AMNESIA HAZE", "4"],
                      ["A11", "Grinder", "1", "", "", "", "", "Grinder", ""],
                      ["A11", "LE ROYAL - 4 grammes", "1", "#N/A", "#N/A", "", "#N/A", "#N/A", "#N/A"],
                      ["A12", "BOX WENEED 5G", "2", "", "", "", "", "BOX WENEED", "5"],             # a box ordered twice
                      ["A12", "SEED WEED - 10 grammes", "1", "4429", "Fleur", "2", "CBD", "SEED WEED", "10"],
                      ["A13", "BOX WENEED 5G", "1", "", "", "", "", "BOX WENEED", "5"],             # two boxes, one code
                      ["A13", "BOX WENEED 20G", "1", "", "", "", "", "BOX WENEED", "20"],
                      ["A14", "BOX MONO", "1", "", "", "", "", "BOX MONO", "5"]],                   # two identical bags
        T["kdo"]: [["A11", "GREEN BOMB - 2 grammes", "1", "4478", "Fleur", "1", "CBD", "GREEN BOMB", "2"]],
        T["boxes"]: [["", "Produit report"],
                     ["BOX WENEED 5g", "BOX WENEED 5G", "", "", "", "", "BOX WENEED", "5"],
                     ["", "TARMAC - 2 grammes", "", "4471", "AAAA+", "1", "WeNeed | TARMAC", "2"],
                     ["", "SKUNK - 3 grammes", "", "4472", "AAAA+", "1", "WeNeed | SKUNK", "3"],
                     [],
                     ["BOX WENEED 20g", "BOX WENEED 20G", "", "", "", "", "BOX WENEED", "20"],
                     ["", "MILKA - 4 grammes", "", "4473", "AAAA+", "1", "WeNeed | MILKA", "4"],
                     ["", "TOAD - 4 grammes", "", "4474", "AAAA+", "1", "WeNeed | TOAD", "4"],
                     [],
                     ["BOX MONO", "BOX MONO", "", "", "", "", "BOX MONO", "5"],
                     ["", "TARMAC - 2 grammes", "", "4471", "AAAA+", "1", "WeNeed | TARMAC", "2"],
                     ["", "TARMAC - 2 grammes", "", "4471", "AAAA+", "1", "WeNeed | TARMAC", "2"]],
        T["order_bins"]: [list(x) for x in commandes_bacs],
        button.PRODUCT_DB_TAB: [["", "", "Type principal", "Type secondaire", "Nom produit", "DDM"]],
    })
    feuille.writable = False                                          # a copy: never written to
    commandes = commandes_de_la_feuille(feuille)
    r = button.run(feuille, feuille.tabs[T["paste"]], "A11", None, paste=False)
    reste, _ = button.completer(r["labels"], {"LE ROYAL - 4 grammes": {
        "batch": "4400", "catégorie": "CBD", "nom produit": "LE ROYAL", "poids": "4"}})
    assert not reste
    chemin = button.write_label_file(r["header"], r["labels"], tmp_path)
    bacs = {c["e4"]: c["e1"] for c in commandes}
    etiquettes = poser_qr(api._etiquettes_du_fichier({}, chemin)[1], lambda b: bacs.get(api._bac_commande(b)))
    qr = [e["qr"] for e in etiquettes if e.get("qr")]

    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(), source=lambda: commandes)
    p.charger()
    for commande, bac, sachets in (("453615", "A11", 5), ("453616", "A12", 5), ("453617", "A13", 4), ("453618", "A14", 2)):
        assert p.scan(bac)["mode"] == "ouverte"
        miens = [q for q in qr if q.startswith(commande + "-")]
        assert len(miens) == sachets and all(f"/{sachets}-" in q for q in miens)
        e = p.camera(bilan(miens))
        assert e.get("flash") is None, (bac, e["flash"])
        vues = [(l["nom"], c) for l, c in zip(e["commande"]["lignes"], e["commande"]["coches"])]
        if bac == "A11":                                              # the grinder: the hand's, and its count too
            assert [c for n, c in vues if n == "Grinder"] == [False] and all(c for n, c in vues if n != "Grinder")
            assert not e["commande"]["compte"]["fait"]
        else:
            assert all(c for _, c in vues), (bac, vues)
            p.now.t += 2.1
            assert p.camera(bilan(miens))["commande"]["compte"]["fait"], bac
        p.quitter()


# -- Jay's SAV notes: before the export the bench's list follows them, after it a red band --

def test_the_benchs_list_follows_jays_note_in_the_export():
    T = button.TABS
    feuille = Feuille({
        T["paste"]: [["Order Number", "Order Status", "Order Date", "Customer Note", "Shipping Method Title",
                      "First Name (Billing)", "Last Name (Billing)", "First Name (Shipping)", "Last Name (Shipping)"],
                     ["453615", "processing", "", "Ajouter 10 g WHITE WIDOW V3 ; retirer 10 g SEED WEED.",
                      "GLS Domicile", "Paul", "Payeur", "Marie", "Curie"],
                     ["453616", "processing", "", "", "GLS Domicile", "Jean", "Dupont", "", ""]],
        T["first_bin"]: [], T["active_bins"]: [], T["kdo"]: [], T["boxes"]: [],
        T["report"]: [["Emplacement"], ["", "", "sum"],
                      ["A11", "SEED WEED - 10 grammes", "2", "4429", "Fleur", "2", "CBD", "SEED WEED", "10"]],
        T["order_bins"]: [["453615", "A11"], ["453616", "A12"]],
        button.PRODUCT_DB_TAB: [["", "", "Type principal", "Type secondaire", "Nom produit", "DDM"],
                                ["4471", "2", "Fleur", "CBD", "WHITE WIDOW V3", "DDM: 03/2028"]],
    })
    c, d = commandes_de_la_feuille(feuille)
    assert sorted(map(tuple, c["lignes"])) == [("SEED WEED", "10 g", False), ("WHITE WIDOW V3", "10 g", False)]
    assert c["attendu"] == 2 and c["note"].startswith("Ajouter 10 g WHITE WIDOW V3")
    assert c["client"] == "Marie Curie"   # the name on the parcel: shipping before billing
    assert d["e1"] == "453616" and d["client"] == "Jean Dupont"   # no shipping name: the billing one


def test_the_benchs_list_has_one_bag_for_jays_line_when_the_sheet_echoes_it():
    """Feedback 9-12 Oct, bug 2: the sheet's own row for "Ajouter N g X" (gift batch and name) was a
    phantom bag on the tablet and on Catherine's checklist (458779: « AMNESIA HAZE 2 g : not included
    in the order »). Real rows of the laptop's files: A13 (9 Oct 08:16), A06 (12 Oct 07:36), and
    458787, a paste the team made by hand (bench reading 42305, bin A06 then, A07 here): the guard
    runs on the bench too."""
    T = button.TABS
    head = button.pad(["Order Number", "Order Status", "Order Date", "Customer Note"], button.EXPORT_WIDTH)
    head[24], head[button.ITEM], head[button.QTY] = "Shipping Method Title", "Item Name", "Quantity (- Refund)"
    commandes = {"458679": ("A13", "Ajouter 4 g WHITE WIDOW V3 ; ajouter 2 g QUEEN CALI HAZE ; retirer 4 g "
                                   "AMNESIA HAZE \u2014 remplacement de cadeau + geste co.", "AMNESIA HAZE - 4 grammes"),
                 "458779": ("A06", "Ajouter 2 g GREEN BOMB.", "AMNESIA HAZE - 4 grammes"),
                 "458787": ("A07", "Merci de bien enlever les branches svp\n Ajouter 2 g CALIFORNIA DREAM.",
                            "AMNESIA HAZE - 8 grammes"),
                 "458552": ("B21", "Ajouter 30 g SMALL BUD OG.",
                            "SMALL BUD OG (2 grammes achetés = 1 gramme offert ; 30 g max)"),
                 "458741": ("B23", "Ajouter 50 g SMALL BUD OG.",
                            "SMALL BUD OG (2 grammes achetés = 1 gramme offert ; 30 g max)")}
    paste = [head]
    for e1, (_, note, cadeau) in commandes.items():
        ligne = button.pad([e1, "processing", "", note], button.EXPORT_WIDTH)
        ligne[24], ligne[button.ITEM], ligne[button.QTY] = "GLS Domicile", f"&#x1f381; - {cadeau}", "1"
        paste.append(ligne)
    feuille = Feuille({
        T["paste"]: paste, T["first_bin"]: [], T["active_bins"]: [], T["boxes"]: [],
        T["report"]: [["Emplacement"], ["", "", "sum"],
                      ["A13", "BLUE SHERBET - 10 grammes", "1", "4390", "Fleur", "1", "CBD", "BLUE SHERBET", "10"],
                      ["A13🎁", "AMNESIA HAZE - 4 grammes", "1", "4392", "Fleur", "2", "CBD", "AMNESIA HAZE", "4"],
                      ["A13", "LIFTER USA - 10 grammes", "1", "4475", "Fleur", "2", "CBD hydro", "LIFTER USA", "10"],
                      ["A06🎁", "GREEN BOMB - 2 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "2"],
                      ["A06🎁", "AMNESIA HAZE - 4 grammes", "1", "4392", "Fleur", "2", "CBD", "AMNESIA HAZE", "4"],
                      ["A06", "ZUSHI - 4 grammes", "1", "4476", "Fleur", "1", "CBD hydro", "ZUSHI", "4"],
                      ["A07", "WeNeed | GOD FATHER OG - 4 grammes", "1", "4471", "AAAA+", "2", "CBD hydro",
                       "WeNeed | GOD FATHER OG", "4"],
                      ["A07🎁", "AMNESIA HAZE - 8 grammes", "1", "4392", "Fleur", "2", "CBD", "AMNESIA HAZE", "8"],
                      ["A07", "FRUITY JACK - 10 grammes", "1", "4479", "Fleur", "1", "CBD hydro", "FRUITY JACK", "10"],
                      ["A07", "GREEN BOMB - 20 grammes", "1", "4478", "Fleur", "1", "CBD", "GREEN BOMB", "20"],
                      ["A07", "LIFTER USA - 20 grammes", "1", "4475", "Fleur", "2", "CBD hydro", "LIFTER USA", "20"],
                      ["B21🎁", "SMALL BUD OG - 30 grammes grammes", "1", "4450", "Fleur", "2", "CBD Small",
                       "SMALL BUD OG", "30"],
                      ["B21", "WHITE RHINO - 50 grammes", "1", "4436", "Fleur", "1", "CBD", "WHITE RHINO", "50"],
                      ["B23🎁", "SMALL BUD OG - 22 grammes", "1", "4450", "Fleur", "2", "CBD Small", "SMALL BUD OG", "22"],
                      ["B23", "ZUSHI - 10 grammes", "1", "4476", "Fleur", "1", "CBD hydro", "ZUSHI", "10"]],
        T["kdo"]: [["A13", "QUEEN CALI HAZE - 2 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "2"],
                   ["A13", "WHITE WIDOW V3 - 4 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "4"],
                   ["A07", "CALIFORNIA DREAM - 2 grammes", "1", "4392", "Fleur", "1", "CBD", "AMNESIA HAZE", "2"],
                   ["B23", "SMALL BUD OG - 50 grammes", "1", "4450", "Fleur", "1", "CBD Small", "SMALL BUD OG", "50"]],
        T["order_bins"]: [[e1, b] for e1, (b, _, _) in commandes.items()],
        button.PRODUCT_DB_TAB: [["4399", "1", "Fleur", "CBD", "WHITE WIDOW V3", ""],
                                ["4388", "1", "Fleur", "CBD hydro", "QUEEN CALI HAZE", ""],
                                ["4478", "1", "Fleur", "CBD", "GREEN BOMB", ""],
                                ["4485", "", "Fleur", "CBD hydro", "CALIFORNIA DREAM", ""],
                                ["4450", "1", "Fleur", "CBD Small", "SMALL BUD OG", ""]],
    })
    got = {c["e1"]: (sorted(map(tuple, c["lignes"])), c["attendu"]) for c in commandes_de_la_feuille(feuille)}
    # Jay's two bags, the gift he took back gone, never a bag named after the gift
    assert got["458679"] == (sorted([("BLUE SHERBET", "10 g", False), ("LIFTER USA", "10 g", False),
                                     ("WHITE WIDOW V3", "4 g", False), ("QUEEN CALI HAZE", "2 g", False)]), 4)
    assert got["458779"] == (sorted([("AMNESIA HAZE", "4 g", True), ("ZUSHI", "4 g", False),
                                     ("GREEN BOMB", "2 g", False)]), 3)
    # the gift AMNESIA HAZE 8 g stays, its name on the echo did not take it with it
    assert got["458787"] == (sorted([("WeNeed | GOD FATHER OG", "4 g", False), ("AMNESIA HAZE", "8 g", True),
                                     ("FRUITY JACK", "10 g", False), ("GREEN BOMB", "20 g", False),
                                     ("LIFTER USA", "20 g", False), ("CALIFORNIA DREAM", "2 g", False)]), 6)
    # 458741 (9 Oct 11:35): the sheet's row had the right name, still one bag of 50 g, not two
    assert got["458741"] == (sorted([("SMALL BUD OG", "22 g", True), ("ZUSHI", "10 g", False),
                                     ("SMALL BUD OG", "50 g", False)]), 3)
    # 458552: the gift and Jay's bag of the same product, as the bench validated them on 8 Oct
    assert got["458552"] == (sorted([("SMALL BUD OG", "30 g", True), ("SMALL BUD OG", "30 g", False),
                                     ("WHITE RHINO", "50 g", False)]), 3)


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
    # +1 bag, -1 bag; an ajouter with no grams is Jay's comment, never a bag (the CRM refuses an ajout
    # without a weight, so "ajouter un mot pour son anniversaire" is no grinder): the band says it
    sav = {"lignes": ["Ajouter 10 g WHITE WIDOW V3", "Retirer 6 g OLIVETTE AMNESIA", "ajouter Grinder"],
           "delta": 0}
    e = p.etat()["commande"]
    assert e["sav"] == sav and published[-1]["commande"]["sav"] == sav
    # 2026-10-08: the list follows. The removed line is ticked with nothing to tick, the added one is to tick
    assert [(l["nom"], l["var"], l["sav"], l["imprimable"]) for l in e["lignes"]] == [
        ("OLIVETTE AMNESIA", "6 g", "retrait", False), ("WHITE WIDOW V3", "10 g", "ajout", True)]
    assert e["coches"] == [True, False] and e["lignes"][0]["texte"] == "Retirer 6 g OLIVETTE AMNESIA"
    assert p.coche(0)["commande"]["coches"] == [True, False]      # « ne pas mettre »: no tick
    assert p.compter(1)["commande"]["compte"]["fait"] is False    # Jay's bag is not ticked yet
    p.coche(1)
    assert p.compter(1)["commande"]["compte"]["fait"] is True

    p.quitter()
    site["453614"] = "Ajouter 2 × 1 g GORILLA GLUE."               # the pencil replaced the note
    p.scan("A12")
    e = p.etat()["commande"]
    # his WHITE WIDOW is in the bin and off his list now: to take out, not silently gone (2026-10-08)
    assert [(l["nom"], l["sav"]) for l in e["lignes"]] == [("OLIVETTE AMNESIA", None), ("GORILLA GLUE", "ajout"),
                                                            ("GORILLA GLUE", "ajout"), ("WHITE WIDOW V3", "sortir")]
    assert e["sav"]["delta"] == 2 and e["coches"] == [False, False, False, False]   # other bags: ticked again
    for i in range(3):
        p.coche(i)
    assert p.compter(3)["commande"]["compte"]["fait"] is False    # not before the bag is out
    assert [l["nom"] for l in p.coche(3)["commande"]["lignes"]] == ["OLIVETTE AMNESIA", "GORILLA GLUE", "GORILLA GLUE"]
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
    assert p.etat()["commande"]["sav"]["delta"] == -1             # a shop that does not answer: what it said last
    p.quitter()
    p.scan("A11")
    assert p.etat()["commande"]["sav"] is None                    # never another order's (it leaked, 2026-10-08)
    commandes.append(dict(order("453616", "A13", [("SEED WEED", "10 g")]), attendu=1, note=""))
    p.quitter()
    p.charger()
    e = p.scan("A13")["commande"]
    assert e["sav"] is None and e["sav_lu"] is False              # never read: as exported, and said so


def test_jays_change_is_kept_per_order_and_shows_the_live_note(tmp_path):
    """The shop's note is in the database (it was in memory, lost at a restart, 2026-10-08), and the
    « Note de commande » box shows it once read, Jay's comment after the CRM's dash included."""
    dash = "\u2014"
    site = {"453614": f"Ajouter 4 g White Widow V3. {dash} pas de feuilles"}
    commandes = [dict(order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")]), attendu=1, note="")]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes, notes_site=lambda e1s: {
        e: site[e] for e in e1s if e in site})
    p.charger()
    assert p.relire_notes() == 1 and p.relire_notes() == 0        # read, then nothing new
    e = p.scan("A12")["commande"]
    assert e["note"] == site["453614"] and e["sav"] == {"lignes": ["Ajouter 4 g White Widow V3"], "delta": 1}
    p.coche(1)
    p2 = Poste(p.conn, tmp_path / "photos", source=lambda: commandes, notes_site=lambda e1s: {})
    e = p2.scan("A12")["commande"]                                # a restart: the change and its tick stay
    assert e["sav"]["delta"] == 1 and e["coches"] == [False, True] and e["sav_lu"] is True


def test_sav_de_counts_totals_undoes_what_is_gone_and_adds_new_gifts():
    from cbdoo.poste import sav_de
    deux = [["SEED WEED", "10 g", False], ["SEED WEED", "10 g", False]]
    # the pencil's rewrite of a line the labels already have is no change (2 × 1 g -> 2 g)
    assert sav_de("Ajouter 2 × 1 g X.", "Ajouter 2 g X.\nSonner.", deux)["lignes"] == []
    assert sav_de("", None, deux)["lignes"] == []                 # the shop not read: nothing
    # a removal in total grams takes out the bags that make it (CRM 07/10: "Retirer 20 g" for 2 × 10 g)
    s = sav_de("", "Retirer 20 g SEED WEED.", deux)
    assert s["retraits"] == {0: "Retirer 20 g SEED WEED", 1: "Retirer 20 g SEED WEED"} and s["delta"] == -2
    assert sav_de("", "Retirer 30 g SEED WEED.", deux)["delta"] == 0   # more than the order has: said, nothing out
    # gone from the note (the pencil replaced it): an ajouter undone takes its bag out, a retirer puts it back
    s = sav_de("Ajouter 10 g SEED WEED ; retirer 6 g OLIVETTE AMNESIA.", "", deux)
    assert s["lignes"] == ["annulé : Ajouter 10 g SEED WEED", "annulé : retirer 6 g OLIVETTE AMNESIA"]
    assert [(a["nom"], a["var"]) for a in s["ajouts"]] == [("OLIVETTE AMNESIA", "6 g")] and s["delta"] == 0
    assert list(s["retraits"]) == [0]
    # another total: the difference, in one bag; a second line: as Jay wrote it
    assert sav_de("Ajouter 2 g X.", "Ajouter 6 g X.", [])["lignes"] == ["Ajouter 4 g X"]
    s = sav_de("Ajouter 2 g X.", "Ajouter 2 g X.\nAjouter 4 g X.", [])
    assert s["lignes"] == ["Ajouter 4 g X"] and s["delta"] == 1
    # a team gift written after the export is a gift bag more; one the export had is the sheet's
    s = sav_de("", "Ajouter KDO1: 2g Lifter USA;", deux)
    assert [(a["nom"], a["var"], a["cadeau"]) for a in s["ajouts"]] == [("Lifter USA", "2 g", True)]
    assert sav_de("Ajouter KDO1: 2g Lifter USA;", "Ajouter KDO1: 2g Lifter USA;", deux)["lignes"] == []
    # two bags of the same product: two ticks of their own
    s = sav_de("", "Ajouter 2 × 1 g GORILLA GLUE.", [])
    assert [a["id"] for a in s["ajouts"]] == ["GORILLAGLUE|1 g|0|0", "GORILLAGLUE|1 g|0|1"]
    # the pencil's CRM spelling of a line the labels have, brand added: the same bag, no change; and
    # the same id for one of his after the export, so its tick stays
    drizzle = [["WeNeed | DRIZZLE IN DAM", "4 g", False], ["SEED WEED", "10 g", False]]
    assert sav_de("Ajouter 4g Drizzle In Dam.", "Ajouter 4 g WENEED - DRIZZLE IN DAM.", drizzle)["lignes"] == []
    assert sav_de("", "Ajouter 4g Drizzle In Dam.", deux)["ajouts"][0]["id"] == \
        sav_de("", "Ajouter 4 g WENEED - DRIZZLE IN DAM.", deux)["ajouts"][0]["id"]
    # « Retirer 🎁 X »: the gift, never the paid bag of X
    s = sav_de("", "Retirer \U0001F381 SMALL BUD OG.", [["SMALL BUD OG", "4 g", False], ["SMALL BUD OG", "2 g", True]])
    assert list(s["retraits"]) == [1] and s["delta"] == -1
    # a bag he added after the export and took back with an appended « Retirer »: nothing to put in
    s = sav_de("", "Ajouter 4 g WHITE WIDOW V3.\nRetirer 4 g WHITE WIDOW V3.", deux)
    assert s["ajouts"] == [] and s["retraits"] == {} and s["delta"] == 0 and len(s["lignes"]) == 2
    # Jay's comment on a line of its own, a verb first and no grams: the band says it, no bag
    s = sav_de("", "Ajouter 4 g WHITE WIDOW V3 \u2014 client fidele\najouter un mot pour son anniversaire.", deux)
    assert [a["nom"] for a in s["ajouts"]] == ["WHITE WIDOW V3"] and s["delta"] == 1
    assert s["lignes"] == ["Ajouter 4 g WHITE WIDOW V3", "ajouter un mot pour son anniversaire"]


def test_a_weighed_retirer_beside_a_gift_bag_with_no_grams_is_read(monkeypatch):
    """bench-states#0: a bag of Jay's with no grams (a gift line, or a cancelled « Retirer 🎁 X ») and a
    weighed « Retirer 4 g X » in the same note diff: bags_to_remove sorted None against 4 and raised. The
    weighed removal takes only weighed bags, here the export's paid one."""
    from cbdoo import poste
    lignes = [["SMALL BUD OG", "4 g", False], ["SMALL BUD OG", "4 g", True]]
    s = poste.sav_de("Retirer \U0001F381 SMALL BUD OG", "Retirer 4 g SMALL BUD OG", lignes)
    assert s["lignes"] == ["Retirer 4 g SMALL BUD OG", "annulé : Retirer \U0001F381 SMALL BUD OG"]
    assert [(a["nom"], a["g"], a["cadeau"]) for a in s["ajouts"]] == [("SMALL BUD OG", None, True)]
    assert list(s["retraits"]) == [0] and s["delta"] == 0
    s = poste.sav_de("", "Ajouter \U0001F381 SMALL BUD OG ; Retirer 4 g SMALL BUD OG",
                     [["SMALL BUD OG", "4 g", False], ["STATIC", "2 g", False]])
    assert [a["g"] for a in s["ajouts"]] == [None] and list(s["retraits"]) == [0] and s["delta"] == 0
    # whatever else may go wrong in there: said on the band, nothing changed, never raised
    monkeypatch.setattr(poste.button, "bags_to_remove", lambda *a: 1 / 0)
    assert poste.sav_de("", "Retirer 4 g SMALL BUD OG", lignes) == {
        "ajouts": [], "retraits": {}, "delta": 0,
        "lignes": ["Note de Jay illisible par le poste (ZeroDivisionError) : lisez-la, faites à la main"]}


def test_one_odd_jay_note_never_takes_the_bench_down(tmp_path, monkeypatch):
    """bench-states#0: the TypeError raised in every etat() (À garder reads Jay's lines of every parcel
    packed today), so the tablets, the laptop and « Fin de journée » all got a 500 for the rest of the day,
    restart or not: _noter_site had stored the note before it raised. Now the bench keeps running."""
    from cbdoo import poste
    site = {}
    commandes = [dict(order("458801", "A11", [("SMALL BUD OG", "4 g")]), attendu=2, note="Retirer \U0001F381 SMALL BUD OG",
                      lignes=[["SMALL BUD OG", "4 g", False], ["SMALL BUD OG", "4 g", True]]),
                 dict(order("458802", "A12", [("STATIC", "2 g")]), attendu=1, note=""),
                 dict(order("458803", "A13", [("SMALL BUD OG", "4 g"), ("STATIC", "2 g")]), attendu=2, note="")]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes, now=Clock(),
              notes_site=lambda e1s: {e: site[e] for e in e1s if e in site})
    p.charger()
    site.update({"458801": "Retirer \U0001F381 SMALL BUD OG", "458802": "", "458803": ""})
    p.relire_notes()
    p.scan("A11"); p.coche(0); p.coche(1); p.compter(2); p.pedale(JPEG); p.valider()
    site["458801"] = "Retirer 4 g SMALL BUD OG"                   # Jay's swap, after the packing
    site["458803"] = "Ajouter \U0001F381 SMALL BUD OG ; Retirer 4 g SMALL BUD OG"   # the other trigger, not packed
    assert p.relire_notes() == 2
    e = p.etat()
    assert [b["e1"] for b in e["bandes"]] == ["458801"] and e["garder"][0]["colis"][0]["e1"] == "458801"
    assert p.fin_journee()["fin_refus"]["jay"] == [{"e1": "458801", "e4": "A11"}]
    assert p.controle_etat()["colis"]["e1"] == "458801"
    e = p.scan("A13")                                             # raised after self.cur was set
    assert e["commande"]["e1"] == "458803" and e["commande"]["sav"]["delta"] == 0
    assert p.quitter()["mode"] == "scan" and p.scan("A12")["commande"]["e1"] == "458802"
    p.quitter()

    # a note the bench cannot read at all: never kept while it raises, and the other notes still are
    vue = poste._vue
    monkeypatch.setattr(poste, "_vue", lambda row, note: 1 / 0 if note == "BOUM" else vue(row, note))
    site["458802"], site["458803"] = "BOUM", "Ajouter 1 g STATIC"
    assert p.relire_notes() == 1
    assert p._row("458802")["note_site"] == "" and p._row("458803")["note_site"] == "Ajouter 1 g STATIC"
    assert p.etat()["mode"] == "scan"


def test_jays_change_during_the_packing_asks_for_the_count_again_and_the_camera_never_closes_it(tmp_path):
    from cbdoo.qrcam import bilan
    site = {"453614": ""}
    commandes = [dict(order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")]), attendu=1, note="")]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes, now=Clock(),
              notes_site=lambda e1s: dict(site))
    p.charger()
    p.relire_notes()
    p.scan("A12")
    p.coche(0)
    assert p.compter(1)["commande"]["compte"]["fait"] is True
    site["453614"] = "Retirer 6 g OLIVETTE AMNESIA ; ajouter 4 g WHITE WIDOW V3."
    p.relire_notes()                                              # the minute's reading, the parcel open
    e = p.etat()
    assert e["flash"]["texte"] == "Jay a modifié cette commande : recomptez"
    assert e["commande"]["compte"]["fait"] is False and e["commande"]["coches"] == [True, False]
    e = p.camera(bilan([qr_sachet("453614", 1, 1, "OLIVETTE AMNESIA", 6)]))   # the export's bag seen: never the count
    assert e["commande"]["compte"]["fait"] is False
    p.coche(1)
    assert p.pedale(JPEG)["commande"]["photo"]                    # during the count (Lukas, 2026-10-27)
    assert p.compter(1)["commande"]["compte"]["fait"] is True     # -1 +1

    site["453614"] += " Ajouter 1 g GORILLA GLUE."                # once more, after the photo
    p.relire_notes()
    assert p.etat()["commande"]["photo"] is None                  # it shows no GORILLA GLUE: the tablet asks for one
    p.coche(2)
    assert p.valider()["flash"]["texte"] == "Comptez les produits du bac d'abord !"
    p.compter(2)
    assert p.valider()["flash"]["texte"] == "Reprenez la photo : Jay a modifié la commande"
    p.pedale(JPEG)
    assert p.valider()["mode"] == "vert" and p._photo_validee("453614")["fichier"] == "453614_2.jpg"


def test_a_parcel_jay_changes_after_its_packing_gets_a_band_that_reopens_it(tmp_path):
    """D7: the minute's reading reaches parcels already packed. Touching the band opens it in the
    correction mode; the bag he added is ticked there, and the new photo clears the band."""
    site = {"453614": ""}
    published = []
    commandes = [dict(order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")]), attendu=1, note="", client="Marie Curie")]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes, now=Clock(),
              publish=published.append, notes_site=lambda e1s: dict(site))
    p.charger()
    p.relire_notes()
    p.scan("A12"); p.coche(0); p.compter(1); p.pedale(JPEG); p.valider()
    assert p.etat()["bandes"] == [] and p._row("453614")["note_emballe"] == ""

    site["453614"] = "Ajouter 4 g WHITE WIDOW V3."
    assert p.relire_notes() == 1 and p.etat()["flash"] is None   # the green screen: the band says it
    texte = "Jay a modifié la commande après l'emballage : Ajouter 4 g WHITE WIDOW V3"
    assert published[-1]["bandes"] == [{"e1": "453614", "e4": "A12", "client": "Marie Curie", "e9": texte,
                                        "sav": ["Ajouter 4 g WHITE WIDOW V3"]}]
    assert p.corriger("999999")["mode"] == "vert"                 # no band, nothing opens
    p.quitter()
    e = p.corriger("453614")
    assert e["mode"] == "correction" and e["commande"]["e9"].startswith("Jay a modifié la commande après l'emballage")
    assert e["commande"]["coches"] == [True, False]
    assert p.coche(0)["commande"]["coches"] == [True, False]      # the packed list stays read-only
    assert p.pedale(JPEG)["flash"]["texte"] == "Validez les produits de la commande d'abord !"
    p.coche(1)                                                    # his bag, now in the parcel
    p.pedale(JPEG)
    assert p.valider()["mode"] == "scan"
    assert p.etat()["bandes"] == [] and p._row("453614")["e8"] is None   # back in Catherine's queue


def test_a_correction_starts_with_no_count_gap_and_no_camera_of_another_packing(tmp_path):
    """Review 2026-10-08 (the icon): touched on the green screen of a parcel counted wrong twice, Jay's
    change on the parcel before it reopened with « Compté 4, attendu 3 » and its own packing's
    « Caméra : 1 / 2 », in place of what to fix. A correction counts nothing and reads no QR."""
    from cbdoo.qrcam import bilan
    site = {"453614": "", "453700": ""}
    commandes = [dict(order("453614", "A12", [("OLIVETTE AMNESIA", "6 g"), ("SEED WEED", "10 g")]), attendu=2, note=""),
                 dict(order("453700", "A20", [("AK-47", "20 g"), ("TROPICAL LEMON", "20 g"), ("GORILLA GLUE", "4 g")]),
                      attendu=3, note="")]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes, now=Clock(),
              notes_site=lambda e1s: {e: site[e] for e in e1s if e in site})
    p.charger(); p.relire_notes()
    p.scan("A12")
    assert p.camera(bilan([qr_sachet("453614", 1, 2, "OLIVETTE AMNESIA", 6)]))["commande"]["camera"] == {"vus": [1], "n": 2, "attente": False, "question": None}
    p.coche(1); p.compter(2); p.pedale(JPEG); p.valider()         # line 0: the camera ticked it
    p.scan("A20")
    for i in range(3):
        p.coche(i)
    p.compter(2)
    assert p.compter(4)["commande"]["compte"]["ecart"] == {"compte": 4, "attendu": 3}
    p.pedale(JPEG)
    assert p.valider()["mode"] == "vert"
    site["453614"] = "Ajouter 4 g WHITE WIDOW V3."
    p.relire_notes()
    e = p.corriger("453614")["commande"]                          # touched on the green screen
    assert e["correction"] and e["photo"] is None
    assert e["compte"]["ecart"] is None and e["camera"] is None


def _jay(tmp_path, site, lignes, clock=None):
    """A bench whose shop's notes are `site`, one order 453614 in A12, its notes read once."""
    commandes = [dict(order("453614", "A12", lignes), attendu=len(lignes), note="", client="Marie Curie")]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes, now=clock or Clock(),
              notes_site=lambda e1s: {e: site[e] for e in e1s if e in site})
    p.charger()
    p.relire_notes()
    return p, commandes


def test_a_photo_taken_before_jays_change_is_never_the_one_validated(tmp_path):
    """Review 2026-10-08: « Valider » took the photo of before Jay's bag (and a rescan skipped the count),
    so Catherine checked a photo that cannot show it. A photo keeps the note it was taken under: Jay
    changing what goes in since hides it, a rescan counts again, « Valider » wants a new photo."""
    site = {"453614": ""}
    p, _ = _jay(tmp_path, site, [("OLIVETTE AMNESIA", "6 g")])
    p.scan("A12"); p.coche(0); p.compter(1); p.pedale(JPEG)
    p.quitter()                                                   # « Retour au scan », the photo taken
    site["453614"] = "Ajouter 4 g WHITE WIDOW V3."
    p.relire_notes()
    e = p.scan("A12")["commande"]
    assert e["compte"]["fait"] is False and e["photo"] is None    # count again; that photo shows no WHITE WIDOW
    p.coche(1)
    p.compter(2)
    assert p.valider()["flash"]["texte"] == "Reprenez la photo : Jay a modifié la commande"
    p.pedale(JPEG)
    assert p.valider()["mode"] == "vert"

    site["453614"] += " Ajouter 1 g GORILLA GLUE."               # once more, after the packing
    p.relire_notes()
    e = p.corriger("453614")
    assert e["mode"] == "correction" and e["commande"]["photo"] is None
    assert [(l["nom"], l["sav"]) for l in e["commande"]["lignes"]] == [
        ("OLIVETTE AMNESIA", None), ("WHITE WIDOW V3", None), ("GORILLA GLUE", "ajout")]   # packed, then his
    p.coche(2)
    assert p.valider()["flash"]["texte"] == "Reprenez la photo : Jay a modifié la commande"
    assert p.etat()["bandes"]                                     # the band stays until the new photo
    p.pedale(JPEG)
    assert p.valider()["mode"] == "scan" and p.etat()["bandes"] == []
    assert p.controle_etat()["colis"]["photo_hd"] == "/photos/453614_3.jpg"   # Catherine gets the new one


def test_a_correction_for_jays_change_lists_the_bags_to_take_out_and_to_put_in(tmp_path):
    """Review 2026-10-08: after the packing Jay's pencil made his 4 g an 8 g (the band said +4 g, the list
    an 8 g bag beside the 4 g: 12 g shipped) and removed a bag already in the parcel (« ne pas mettre »,
    counted done, Valider at once). The correction lists the parcel against what it must hold now."""
    site = {"453614": "Ajouter 4 g WHITE WIDOW V3."}
    p, _ = _jay(tmp_path, site, [("SEED WEED", "10 g"), ("SEED WEED", "10 g")])
    p.scan("A12")
    for i in range(3):
        p.coche(i)
    p.compter(3); p.pedale(JPEG); p.valider()
    site["453614"] = "Ajouter 8 g WHITE WIDOW V3. Retirer 10 g SEED WEED."
    p.relire_notes()
    e = p.corriger("453614")["commande"]
    assert [(l["nom"], l["var"], l["sav"]) for l in e["lignes"]] == [
        ("SEED WEED", "10 g", "sortir"), ("SEED WEED", "10 g", None),
        ("WHITE WIDOW V3", "4 g", "sortir"), ("WHITE WIDOW V3", "8 g", "ajout")]
    assert e["coches"] == [False, True, False, False] and e["lignes"][3]["imprimable"]   # nothing done by itself
    p.pedale(JPEG)
    assert p.valider()["mode"] == "correction"                    # the bags first
    for i in (0, 2, 3):
        p.coche(i)
    assert p.etat()["commande"]["coches"] == [True, True, True, True]
    p.pedale(JPEG)
    assert p.valider()["mode"] == "scan"
    c = p.controle_etat()["colis"]                                # what the new photo shows
    assert [(l["nom"], l["var"]) for l in c["lignes"]] == [("SEED WEED", "10 g"), ("WHITE WIDOW V3", "8 g")]
    assert json.loads(p._row("453614")["sav_coches"]) == {"WHITEWIDOWV3|4 g|0|0": ["WHITE WIDOW V3", "4 g", False]}


def test_catherines_error_and_jays_change_on_one_order_are_one_band(tmp_path):
    """Review 2026-10-08: two whole bands for one order pushed « Valider la photo » off the screen."""
    site = {"453614": ""}
    p, _ = _jay(tmp_path, site, [("OLIVETTE AMNESIA", "6 g")])
    p.scan("A12"); p.coche(0); p.compter(1); p.pedale(JPEG); p.valider()
    p.ctrl_erreur(); p.ctrl_note("photo floue"); p.ctrl_repondre(ERREUR)
    site["453614"] = "Ajouter 4 g WHITE WIDOW V3."
    p.relire_notes()
    jay = "Jay a modifié la commande après l'emballage : Ajouter 4 g WHITE WIDOW V3"
    assert p.etat()["bandes"] == [{"e1": "453614", "e4": "A12", "client": "Marie Curie",
                                   "e9": f"ce n'est pas la commande 453614 : photo floue ; {jay}"}]
    e = p.corriger("453614")
    assert len(e["bandes"]) == 1 and e["commande"]["e9"] == f"ce n'est pas la commande 453614 : photo floue ; {jay}"


def test_yesterdays_shipped_parcel_gets_no_band_from_jays_after_sales_note(tmp_path):
    """Review 2026-10-08: the sheet's paste of yesterday, read before the morning's, puts yesterday's
    shipped parcels in today's lot; Jay's after-sales note on one gave it a band, and reopening it erased
    Catherine's OK. Only parcels packed today are read and banded."""
    clock, site, lus = Clock(), {"453614": ""}, []
    sheet = {"orders": [dict(order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")]), attendu=1, note="")]}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: sheet["orders"], now=clock,
              notes_site=lambda e1s: lus.append(list(e1s)) or dict(site))
    p.charger(); p.relire_notes()
    p.scan("A12"); p.coche(0); p.compter(1); p.pedale(JPEG); p.valider()
    for _ in range(4):
        p.ctrl_cocher()
    p.ctrl_repondre(OK)
    clock.t += DAY                                                # the next morning, yesterday's paste still there
    p2 = Poste(p.conn, tmp_path / "photos", source=lambda: sheet["orders"], now=clock,
               notes_site=lambda e1s: lus.append(list(e1s)) or dict(site))
    p2.charger()
    sheet["orders"] = [dict(order("454100", "A11", [("BIG BUDDHA", "2 g")]), attendu=1, note="")]
    p2.charger()
    site.update({"453614": "Retirer 6 g OLIVETTE AMNESIA.", "454100": ""})
    p2.relire_notes()
    assert lus[-1] == ["454100"] and p2.etat()["bandes"] == []
    assert p2.corriger("453614")["mode"] == "scan" and p2._row("453614")["e8"] == OK


def test_a_new_paste_keeps_an_open_parcel_whose_only_ticks_are_jays_bags(tmp_path):
    """Review 2026-10-08: the packer ticked Jay's bag first, a new paste reusing the bin closed the
    parcel and dropped the order from the day."""
    clock = Clock()
    p, commandes = _jay(tmp_path, {"453614": "Ajouter 4 g WHITE WIDOW V3."}, [("OLIVETTE AMNESIA", "6 g")], clock)
    p.scan("A12")
    assert p.coche(1)["commande"]["coches"] == [False, True]
    commandes[:] = [dict(order("457347", "A12", [("BIG BUDDHA", "2 g")]), attendu=1, note="")]
    clock.t += 60
    e = p.charger()
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "453614" and p._row("453614")["lot"] != 0


def test_the_notes_are_read_again_every_minute_and_a_failing_shop_waits_for_the_next(tmp_path):
    naps, appels = [], []

    def lire(e1s):
        appels.append(list(e1s))
        if len(appels) == 1:
            raise OSError("site lent")
        return {"453614": "Ajouter 4 g WHITE WIDOW V3."}

    def dormir(s):
        naps.append(s)
        if len(naps) == 2:
            raise StopIteration

    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(), notes_site=lire,
              source=lambda: [dict(order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")]), attendu=1, note="")])
    p.charger()
    with pytest.raises(StopIteration):
        p.suivre_notes(dormir)
    assert naps == [60.0, 60.0] and appels == [["453614"], ["453614"]]   # one batched call a minute
    assert p._row("453614")["note_site"] == "Ajouter 4 g WHITE WIDOW V3."


def test_the_tablet_prints_the_sticker_of_a_bag_jay_added(tmp_path, monkeypatch):
    """D5: « Imprimer l'étiquette » on an added line prints through « Imprimer une étiquette produit »'s
    own code: the base's batch, the bin, the order on the sticker, the line in etiquettes_a_la_main.csv."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api, zpl

    class Base:
        titles = [button.PRODUCT_DB_TAB]

        def get(self, tab, cells):
            return [["4475", "1", "Fleur", "CBD", "WeNeed | DRIZZLE IN DAM", ""]]

    cfg = {"etiquettes_dir": str(tmp_path / "out"), "etiquettes_imprimante": f"file:{tmp_path / 'z.zpl'}",
           "etiquettes_dpi": 203}
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, cfg, Base(), True))
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    imprimees = []
    monkeypatch.setattr(zpl, "build_etiquettes_sachets", lambda e, *a: imprimees.extend(e) or "^XA^XZ")
    site = {"458488": "Ajouter 4g Drizzle In Dam ; ajouter 2 g BUBBLE GUM ; ajouter Grinder. "
                      "Ajouter KDO1: Lifter USA; Ajouter KDO1: 2g Drizzle In Dam;"}
    api.poste = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos", notes_site=lambda e1s: dict(site),
                      source=lambda: [dict(order("458488", "B12", [("SEED WEED", "10 g")]), attendu=1, note="")])
    api.poste.charger()
    api.poste.relire_notes()
    try:
        with TestClient(api.app) as c:
            assert [l["imprimable"] for l in c.post("/poste/scan", json={"code": "B12"}).json()["commande"]["lignes"]] \
                == [False, True, True, False, True]                # the grinder is a comment, the band's only
            e = c.post("/poste/sav/etiquette/1").json()
            assert e["flash"]["texte"] == "Étiquette imprimée : Drizzle In Dam 4 g" and e["flash"]["info"]
            assert imprimees == [{"bac": "B12.NT", "nom": "WeNeed | DRIZZLE IN DAM", "batch": "4475",
                                  "categorie": button.type_label("Fleur", "CBD"), "poids": "4", "ddm": "",
                                  "commande": "458488"}]
            assert zpl._champ("bac", imprimees[0]["bac"]) == "NT B12"   # a note's bag (Lukas, 2026-10-20)
            # a second tap (the tablet gave up at 30 s, the first was on its way): nothing more prints
            assert "déjà envoyée" in c.post("/poste/sav/etiquette/1").json()["flash"]["texte"]
            for _ in range(2):                                     # a failed one can be tried again at once
                assert "à faire à la main" in c.post("/poste/sav/etiquette/2").json()["flash"]["texte"]   # not in the base
            assert "sans grammage" in c.post("/poste/sav/etiquette/3").json()["flash"]["texte"]
            c.post("/poste/sav/etiquette/4")                       # a team gift: its sticker says CADEAU
            assert imprimees[-1]["bac"] == "B12.NT🎁" and zpl._champ("bac", imprimees[-1]["bac"]) == "CADEAU NT B12"
            assert c.post("/poste/sav/etiquette/0").status_code == 409     # the export's own line: its sticker exists
    finally:
        api.poste = None
    assert len(imprimees) == 2
    journal = (tmp_path / "out" / "etiquettes_a_la_main.csv").read_text(encoding="utf-8-sig").splitlines()
    assert journal[1].endswith(";458488;B12.NT;WeNeed | DRIZZLE IN DAM;4;4475;1")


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


def test_an_order_number_typed_on_the_laptop_says_its_bin(setup):
    """2026-10-05: Jay's notes name orders (« 458298 Ajouter KDO1 »), the team works by bin. Typing
    the order number + Entrée says its bin on both screens; nothing opens, nothing prints."""
    p, *_ = setup
    e = p.scan("453614")
    assert e["mode"] == "scan" and e["flash"]["texte"] == "Commande 453614 → bac A12" and e["flash"]["info"]
    assert p.scan("", alt="453615")["flash"]["texte"] == "Commande 453615 → bac A11"   # AZERTY number row
    p.scan("A11")
    e = p.scan("453614")                                    # a parcel open: it stays open
    assert e["mode"] == "ouverte" and e["commande"]["e4"] == "A11" and "bac A12" in e["flash"]["texte"]
    assert p.scan("999999")["flash"]["texte"] == "Commande 999999 : pas dans les bacs du jour"
    assert p.scan("999999")["flash"]["info"] is False       # not found: the usual red


# -- the dispatch hold and the counter's gap (KX4, M24, 2026-10-12) ----------------------------------

def _emballer(p, clock, bac):
    """A parcel packed and validated, the clock a minute on (Catherine's queue is by time)."""
    n = len(p.scan(bac)["commande"]["lignes"])
    for i in range(n):
        p.coche(i)
    p.compter(n); p.pedale(JPEG); p.valider()
    clock.t += 60


def _verdict(p, verdict, note=""):
    """Catherine answers the head of her queue."""
    if verdict == OK:
        for _ in range(10):
            p.ctrl_cocher()
    else:
        p.ctrl_erreur(); p.ctrl_note(note)
    p.ctrl_repondre(verdict)


def test_the_footer_says_per_sack_how_many_catherine_checked(setup):
    """KX4: « Colissimo 19/19 » counted validated parcels only, so a sack looked complete with parcels she
    had not seen or had sent back. « contrôlés » per carrier: packed AND answered OK."""
    p, clock, *_ = setup
    _emballer(p, clock, "A11")
    c = p._compteur()
    assert c["transporteurs"]["GLS"] == {"fait": 1, "total": 1, "controle": 0} and c["controle"] == 0
    _verdict(p, OK)
    assert p.etat()["compteur"]["transporteurs"]["GLS"] == {"fait": 1, "total": 1, "controle": 1}
    _emballer(p, clock, "A12")
    _verdict(p, ERREUR, "il manque le grinder")
    c = p.etat()["compteur"]
    assert c["transporteurs"]["Chronopost"] == {"fait": 1, "total": 1, "controle": 0}   # sent back: not ready
    assert (c["fait"], c["total"], c["controle"]) == (2, 2, 1)


def test_the_hold_list_keeps_out_of_the_sack_what_catherine_has_not_cleared(tmp_path):
    """KX4 (458757 left with Colissimo before her verdict): « À garder » = the parcels packed today that stay
    out of the sack at pickup, by sack and bin: sent back, changed by Jay after the packing (the red bands'
    two sources), not answered yet, and a carrier the station does not know (« ? »)."""
    clock = Clock()
    site = {e: "" for e in ("458001", "458002", "458003", "458004")}
    commandes = [dict(order("458001", "A2", [("SEED WEED", "1 g")], e2="Colissimo"), attendu=1, note="", client="Ana Lopes"),
                 dict(order("458002", "A11", [("SEED WEED", "1 g")], e2="Colissimo"), attendu=1, note="", client="Marc"),
                 dict(order("458003", "B5", [("SEED WEED", "1 g")], e2="?"), attendu=1, note=""),
                 dict(order("458004", "C1", [("SEED WEED", "1 g")], e2="GLS"), attendu=1, note="")]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes, now=clock,
              notes_site=lambda e1s: {e: site[e] for e in e1s if e in site})
    p.charger(); p.relire_notes()
    assert p.etat()["garder"] == []                              # nothing packed, nothing to hold
    for bac in ("A2", "A11", "B5", "C1"):
        _emballer(p, clock, bac)
    _verdict(p, OK)                                              # 458001
    _verdict(p, ERREUR, "il manque le grinder")                  # 458002
    _verdict(p, OK)                                              # 458003, OK but no sack for it
    assert p._compteur()["transporteurs"]["Colissimo"]["controle"] == 1
    site["458001"] = "Ajouter 4 g WHITE WIDOW V3."               # Jay, after the packing and her OK
    p.relire_notes()
    e = p.etat()
    # jour + attente: « Marquer contrôlés » per packing day; corriger: a touch opens it for « Cas réglé » (2026-10-26)
    j = p._jour()
    assert e["garder"] == [
        {"transporteur": "Colissimo", "colis": [
            {"e1": "458001", "e4": "A2", "e2": "Colissimo", "client": "Ana Lopes",
             "raisons": ["Jay a modifié la commande après l'emballage : Ajouter 4 g WHITE WIDOW V3"],
             "jour": j, "attente": False, "corriger": True},
            {"e1": "458002", "e4": "A11", "e2": "Colissimo", "client": "Marc",
             "raisons": ["Erreur de Catherine : ce n'est pas la commande 458002 : il manque le grinder"],
             "jour": j, "attente": False, "corriger": True}]},
        {"transporteur": "GLS", "colis": [
            {"e1": "458004", "e4": "C1", "e2": "GLS", "client": "", "raisons": ["pas encore contrôlé par Catherine"],
             "jour": j, "attente": True, "corriger": False}]},
        {"transporteur": "?", "colis": [
            {"e1": "458003", "e4": "B5", "e2": "?", "client": "", "raisons": ["transporteur inconnu"],
             "jour": j, "attente": False, "corriger": False}]}]
    c = e["compteur"]
    assert c["transporteurs"]["Colissimo"] == {"fait": 2, "total": 2, "controle": 0}   # Jay's change holds 458001
    assert c["controle"] == 0
    # the packer redoes 458002: back in her queue, held for that now
    p.corriger("458002"); p.pedale(JPEG); p.valider()
    raisons = {x["e1"]: x["raisons"] for s in p.etat()["garder"] for x in s["colis"]}
    assert raisons["458002"] == ["corrigé, pas encore recontrôlé par Catherine"]   # « Cas réglé » can close it (2026-10-27)
    # the next morning yesterday's paste is read again: those she cleared left yesterday and stay in their
    # day (verdict #23); the two she has not answered (458002 redone, 458004) come into today's lot, still
    # in her queue and held (r12, 2026-10-12)
    clock.t += DAY
    p2 = Poste(p.conn, tmp_path / "photos", source=lambda: commandes, now=clock)
    p2.charger()
    e = p2.etat()
    assert {x["e1"]: x["raisons"] for s in e["garder"] for x in s["colis"]} == {
        "458002": ["corrigé, pas encore recontrôlé par Catherine"], "458004": ["pas encore contrôlé par Catherine"]}
    # held and in her queue, but yesterday's work: not in today's count (Lukas, 2026-11-09, « 5 / 5 » at the start)
    assert (e["compteur"]["fait"], e["compteur"]["total"], e["compteur"]["controle"]) == (0, 0, 0)
    assert p2.controle_etat()["attente"] == 2
    assert {p2._row(x)["lot"] for x in ("458001", "458003")} == {p2._lot() - 1}


def test_a_parcel_packed_on_an_earlier_day_and_listed_again_stays_in_its_day(setup):
    """Verdict #23 (12-13 Oct): the first reading of a day can list orders packed the day before (the sheet
    still holds that paste at 07:00, a restore, a hand paste). Moved into the new day, 80 parcels of 12 Oct
    made the 13 Oct footer say 80 / 81 before anything was packed, « Test du poste » offered them for
    deletion, A01 reopened 458759 for a retake and the 18h recap counted them. A parcel packed before today
    keeps its day and its bin; an order of that paste never packed joins today, as before."""
    from datetime import datetime
    from cbdoo import recap
    p, clock, sheet, *_ = setup
    sheet["orders"] = sheet["orders"] + [order("453616", "A13", [("SEED WEED", "1 g")])]
    clock.t += 11
    p.charger()
    _emballer(p, clock, "A11"); _verdict(p, OK)
    _emballer(p, clock, "A12"); _verdict(p, OK)
    hier, lu = p._lot(), p._row("453614")["lu"]
    assert p._compteur()["fait"] == 2 and len(p.termines()) == 2

    clock.t += DAY                                   # the next morning, yesterday's paste still in the sheet,
    sheet["orders"][1] = order("453614", "B40", [("OLIVETTE AMNESIA", "6 g")], e2="Chronopost")  # one moved by hand
    p.charger()
    c = p._compteur()
    assert (c["fait"], c["total"], c["controle"]) == (0, 1, 0)          # was 2 / 3, contrôlés 2
    assert p.termines() == []                                           # « Test du poste » offers nothing
    assert p.scan("A11")["mode"] == p.scan("B40")["mode"] == "vert"   # nothing opens, no retake of yesterday's
    row = p._row("453614")
    assert (row["lot"], row["e4"], row["e8"]) == (hier, "B40", OK) and row["lu"] > lu   # the sheet's bin, as ever
    assert recap.texte(p.conn, datetime.fromtimestamp(clock.t)).splitlines()[1] == "Colis terminés : 0"
    assert recap.texte(p.conn, datetime.fromtimestamp(clock.t - DAY)).splitlines()[1] == \
        "Colis terminés : 2 (Chronopost 1, GLS 1)"                      # yesterday's recap keeps them

    sheet["orders"] = [order("454100", "A11", [("BIG BUDDHA", "2 g")])]   # the morning's paste
    clock.t += 60
    p.charger()
    _emballer(p, clock, "A11")
    c = p._compteur()
    assert (c["fait"], c["total"]) == (1, 2) and [t["e1"] for t in p.termines()] == ["454100"]


def test_an_earlier_days_parcel_catherine_has_not_cleared_still_joins_the_day_when_listed_again(setup):
    """Review of verdict #23: only finished business keeps its day. A parcel packed on an earlier day that
    Catherine has not answered, or sent back and nobody corrected, still joins today when the sheet lists it
    again: her queue, her « en erreur » list, the red band and the retake by bin all look at today's lot
    only (458169: packed 4 Oct at 20:53, read into 5 Oct, answered OK on 5 Oct at 07:43). Answered today,
    it stays today's at the next reading."""
    p, clock, sheet, *_ = setup
    sheet["orders"] = sheet["orders"] + [order("453616", "A13", [("SEED WEED", "1 g")])]
    clock.t += 11
    p.charger()
    for bac in ("A11", "A12", "A13"):
        _emballer(p, clock, bac)
    _verdict(p, OK)                                   # 453615
    _verdict(p, ERREUR, "il manque le grinder")       # 453614; 453616 not answered
    hier = p._lot()

    clock.t += DAY                                    # the next morning, yesterday's paste still in the sheet
    p.charger()
    assert p._row("453615")["lot"] == hier            # cleared: it left with its day
    ctrl = p.controle_etat()
    assert ctrl["attente"] == 1 and ctrl["colis"]["e1"] == "453616"       # her queue still has it
    assert [x["e1"] for x in ctrl["en_erreur"]] == ["453614"]
    assert [b["e1"] for b in p.etat()["bandes"]] == ["453614"]          # the red band too
    _verdict(p, OK)                                   # 453616, answered this morning
    clock.t += 60
    p.charger()
    assert p._row("453616")["lot"] == p._lot()        # stays today's
    e = p.scan("A12")
    assert e["mode"] == "correction" and e["commande"]["e1"] == "453614"   # its bin opens the correction


def test_a_parcel_cleared_on_an_earlier_day_that_an_older_build_moved_into_today_goes_back(setup):
    """Review of verdict #23: build 71344db reads the sheet all night (station.log, 00:00 to 06:59), so by
    the first reading of this build it may already have moved yesterday's finished parcels into today's lot
    (80 / 81 again at 07:00). A parcel Catherine cleared on an earlier day goes back to the day she cleared
    it: her queue only shows today's lot, so that was its lot then, and only a reading moves a lot after
    her answer. One she cleared today stays (previous test); one in an older lot is not touched."""
    from datetime import datetime
    from cbdoo import recap
    p, clock, sheet, *_ = setup
    sheet["orders"] = sheet["orders"] + [order("453616", "A13", [("SEED WEED", "1 g")])]
    clock.t += 11
    p.charger()
    _emballer(p, clock, "A11"); _verdict(p, OK)
    _emballer(p, clock, "A12"); _verdict(p, OK)
    hier = p._lot()

    clock.t += DAY
    with p.conn:                                      # what 71344db's reading after midnight did
        p.conn.execute("UPDATE poste_commandes SET lot=?", (p._lot(),))
    assert p._compteur()["fait"] == 0                 # was 2; packed yesterday is never today's count (_du_jour)
    p.charger()                                       # this build's first reading, the paste still there
    c = p._compteur()
    assert (c["fait"], c["total"], c["controle"]) == (0, 1, 0)          # was 2 / 3, contrôlés 2
    assert p.termines() == []
    assert [p._row(e)["lot"] for e in ("453615", "453614", "453616")] == [hier, hier, p._lot()]
    assert recap.texte(p.conn, datetime.fromtimestamp(clock.t)).splitlines()[1] == "Colis terminés : 0"
    assert recap.texte(p.conn, datetime.fromtimestamp(clock.t - DAY)).splitlines()[1] == \
        "Colis terminés : 2 (Chronopost 1, GLS 1)"                      # yesterday's recap has them back

    clock.t += DAY                                    # an older lot (9-10 Oct's carry-over): history, left alone
    with p.conn:
        p.conn.execute("UPDATE poste_commandes SET lot=? WHERE e1='453615'", (hier + 1,))
    lu = p._row("453615")["lu"]
    p.charger()
    assert (p._row("453615")["lot"], p._row("453614")["lot"]) == (hier + 1, hier) and p._row("453615")["lu"] > lu


def test_the_counters_gap_is_listed_by_name_with_bin_and_stage(setup, monkeypatch):
    """M24 (8 Oct, « 82 / 94 », never answered): the day's orders not validated, by sack, with how far each
    got, so "which ones were not counted" is read on screen. Exactly the counter's total minus its done."""
    p, clock, sheet, *_ = setup
    sheet["orders"] = sheet["orders"] + [order("453616", "A13", [("SEED WEED", "1 g")]),
                                         order("453617", "A9", [("SEED WEED", "1 g")], e2="Colissimo"),
                                         order("453618", "A15", [("SEED WEED", "1 g")]),
                                         order("453619", "A16", [("SEED WEED", "1 g")], e2="Point retrait")]
    clock.t += 11
    p.charger()
    p.scan("A12"); p.coche(0); p.pedale(JPEG); p.valider()       # 453614: counted, not listed
    p.scan("A15"); p.ne_part_pas("Autre")                        # 453618: set aside, out of the count
    p.scan("A13"); p.coche(0); p.pedale(JPEG)                    # 453616: photo taken, never validated,
    p.cur, p.mode = None, "scan"                                 # left (a restart, or a station of before)
    p.scan("A11"); p.coche(1)                                    # 453615: open, one of two ticked
    v = p.pas_valides()
    assert v == {"total": 4, "transporteurs": [
        {"transporteur": "Colissimo", "colis": [
            {"e1": "453617", "e4": "A9", "e2": "Colissimo", "client": "", "etape": "pas commencé"}]},
        {"transporteur": "GLS", "colis": [
            {"e1": "453615", "e4": "A11", "e2": "GLS", "client": "", "etape": "ouvert sur le poste"},
            {"e1": "453616", "e4": "A13", "e2": "GLS", "client": "", "etape": "photo prise, pas validée"}]},
        {"transporteur": "?", "colis": [
            {"e1": "453619", "e4": "A16", "e2": "Point retrait", "client": "", "etape": "pas commencé"}]}]}
    c = p._compteur()
    assert v["total"] == c["total"] - c["fait"]
    p.quitter()
    # « commencé : 1 / 2 coché(s) » was not clear (Michal, 2026-10-26)
    assert p.pas_valides()["transporteurs"][1]["colis"][0]["etape"] == "1 produit(s) coché(s) sur 2, pas de photo"

    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api
    monkeypatch.setattr(api, "poste", p)
    with TestClient(api.app) as client:
        assert client.get("/poste/pas-valides").json() == p.pas_valides()


def test_a_bin_cell_with_a_line_break_still_sorts_the_lists(setup):
    """The sheet's bin cell is typed by hand and kept as is: one with a line break made _cle_bac raise, so
    the « Pas validés » list answered 500 and, once packed, every push (« À garder ») would have failed."""
    p, clock, sheet, *_ = setup
    sheet["orders"] = sheet["orders"] + [order("453620", "A2\n", [("SEED WEED", "1 g")])]
    clock.t += 11
    p.charger()
    gls = {x["transporteur"]: x for x in p.pas_valides()["transporteurs"]}["GLS"]
    assert [c["e1"] for c in gls["colis"]] == ["453620", "453615"]      # A2 before A11, the break kept
    assert gls["colis"][0]["e4"] == "A2\n"
    p.scan("A11"); p.coche(0); p.coche(1); p.compter(2); p.pedale(JPEG); p.valider()
    p.conn.execute("UPDATE poste_commandes SET e4=? WHERE e1='453615'", ("A11\nbis",))   # a sheet re-read
    assert [c["e1"] for s in p.etat()["garder"] for c in s["colis"]] == ["453615"]


def test_a_push_that_changes_nothing_is_not_sent(setup):
    """2026-11-03, the tablet slow with time: 21 pushes a parcel, 11 that changed anything, and each cost both
    screens a parse and Catherine's page a fetch. The same message again still goes: its countdown restarts."""
    p, clock, sheet, reads, published, tmp = setup
    p.scan("A11")
    n = len(published)
    p._change()
    p._change()
    assert len(published) == n, "the same state twice: nothing sent"
    p.coche(0)
    assert len(published) == n + 1 and published[-1]["commande"]["coches"][0] is True
    p._flasher("Bac A99 inconnu")
    p._change()
    clock.t += 1
    p._flasher("Bac A99 inconnu")                     # scanned again: the same words, a new end
    p._change()
    assert len(published) == n + 3
    p.chargement["a"] = "12:34"                        # the reading's minute is on no screen
    p._change()
    assert len(published) == n + 3
    p.chargement["erreur"] = "feuille illisible"       # its error is, in the footer
    p._change()
    assert len(published) == n + 4


def test_a_late_state_never_lands_after_a_newer_one(setup):
    """Review 2026-11-03: the 30 s reading made its state, a tick went through and was sent, then the reading
    sent its older one. Both screens showed the bag unticked, and every later push of the right state was
    skipped as already sent. A state is now made and sent in one go, under the lock."""
    import threading
    p, clock, sheet, reads, published, tmp = setup
    p.scan("A11")
    envoyer, fils = p.publish, []

    def publish(etat):
        if not fils:   # the reading's push: the packer ticks a bag while it is on its way
            fils.append(threading.Thread(target=p.coche, args=(0,)))
            fils[0].start()
            fils[0].join(0.3)   # the tick waits for this push, it never overtakes it
        envoyer(etat)
    p.publish = publish
    p.chargement["erreur"] = "feuille illisible"   # something new: the reading's state is sent
    p._change()
    fils[0].join(5)
    assert published[-1]["commande"]["coches"][0] is True, "the newest state is the last one sent"
