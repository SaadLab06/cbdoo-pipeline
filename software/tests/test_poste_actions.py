"""The bench's flow, second verification round (2026-10-12): every tablet action names the parcel it was
made for, a sticker of Jay's never prints twice however slow Google is, the COM scanner's reader never
waits on a sheet reading, and a shop answer without its note never wipes Jay's note.

No Google, no shop, no scanner: the sheet is a dict, the clock a number, the serial port a byte buffer.
"""

import threading
import time
import types

import pytest

from cbdoo import db, douchette
from cbdoo.poste import IMPRIME_S, Poste

JPEG = bytes((0xFF, 0xD8, 0xFF))
JAY = "Ajouter 4 g WHITE WIDOW V3"


class Clock:
    def __init__(self, t=1_789_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def order(e1, e4, lignes, e2="GLS"):
    return {"e1": e1, "e2": e2, "e4": e4, "lignes": [[n, v, False] for n, v in lignes],
            "attendu": len(lignes), "note": ""}


def _poste(tmp_path, orders, **kw):
    clock = Clock()
    sheet = {"orders": orders}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: sheet["orders"], now=clock, **kw)
    p.charger()
    return p, clock, sheet


def _photographie(p, bac):
    """Every line ticked, the count, the pedal: photographed, « Valider la photo » not touched."""
    e = p.scan(bac)
    for i, ok in enumerate(e["commande"]["coches"]):
        if not ok:
            p.coche(i)
    p.compter(len(e["commande"]["coches"]))
    return p.pedale(JPEG)


def _attendre(cond, s=5.0):
    fin = time.time() + s
    while not cond() and time.time() < fin:
        time.sleep(0.01)
    return cond()


# -- bench-states#6: two tablets on one bench ------------------------------------------------------

DEUX = [order("459101", "C13", [("ORIGINAL AFGHAN", "2 g")]),
        order("459102", "A22", [("WHITE WIDOW V3", "1 g"), ("MOBYDICK", "1 g")])]
PLUS_OUVERT = "Le colis 459101 n'est plus ouvert : rien n'est fait, regardez l'écran"


def test_a_tap_from_a_screen_the_other_tablet_moved_on_is_refused_never_applied_to_the_next_parcel(tmp_path):
    """r10: both tablets show 459101's « PAS VALIDÉ » (vers A22). A taps « Valider puis passer au bac A22 »; B,
    a moment later on the same screen, confirms « Ne part pas ». Before: 459101 validated AND 459102, just
    opened, set aside by nobody's decision (no undo, its bin ignored all day); B's tick ticked 459102."""
    p, *_ = _poste(tmp_path, DEUX)
    _photographie(p, "C13")
    assert p.scan("A22")["avertir"] == {"vers": "A22", "valider": True}
    e = p.pour("459101", lambda: p.basculer(True, valider=True))        # tablet A
    assert e["commande"]["e1"] == "459102" and p._row("459101")["e7"]
    e = p.pour("459101", lambda: p.ne_part_pas("Autre"))                # tablet B, its screen still 459101
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "459102" and e["flash"]["texte"] == PLUS_OUVERT
    assert p._row("459102")["e10"] is None
    for faire in (lambda: p.coche(0), lambda: p.basculer(False), p.valider):   # nothing else lands on it
        assert p.pour("459101", faire)["flash"]["texte"] == PLUS_OUVERT
    assert p.etat()["commande"]["coches"] == [False, False]
    # the parcel on screen goes through; a page loaded before this version names none: as before
    assert p.pour("459102", lambda: p.coche(0))["commande"]["coches"] == [True, False]
    assert p.pour("", lambda: p.coche(1))["commande"]["coches"] == [True, True]
    assert p.pour("459101", lambda: p.compter(2))["commande"]["compte"]["fait"] is False
    assert p.pour("459102", lambda: p.compter(2))["commande"]["compte"]["fait"] is True


def test_an_action_that_opens_the_next_bin_never_reads_the_sheet_under_the_lock(tmp_path):
    """pour() holds the lock through basculer's scan of the next bin. That bin gone from the day meanwhile (a
    later paste took its paste), an inline reading there waited on the reading under way, which waited on
    the lock: the bench frozen for good. It is read in a thread of its own, and the bin opens after it."""
    p, clock, sheet = _poste(tmp_path, DEUX)
    p.scan("A22")
    assert p.scan("C13")["bascule"] == "C13"
    with p.lock, p.conn:
        p.conn.execute("UPDATE poste_commandes SET lot=0 WHERE e1='459101'")
    clock.t += 60
    lecture, fin = threading.Event(), threading.Event()

    def lente():
        lecture.set()
        assert fin.wait(5)
        return sheet["orders"]
    p.source = lente
    suivre = threading.Thread(target=p.charger, daemon=True)   # the background reading, under way
    suivre.start()
    assert lecture.wait(5)
    clock.t += 11                                               # a real reading takes ~16 s
    oui = threading.Thread(target=p.pour, args=("459102", lambda: p.basculer(True)), daemon=True)
    oui.start()
    oui.join(2)
    assert not oui.is_alive(), "« Oui, bac C13 » waited on the sheet"
    fin.set()
    suivre.join(5)
    assert not suivre.is_alive()
    assert _attendre(lambda: p.cur == "459101")                 # C13 back in the day: it opens


def test_the_bench_endpoints_carry_the_parcel_and_still_take_a_page_of_before(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    api.line = LineService(Config(db_path=str(tmp_path / "api.db"), photos_dir=str(tmp_path / "photos"),
                                  dry_run=True), printer=lambda z: None, motion=FakeGantry())
    api.poste, *_ = _poste(tmp_path, DEUX)
    try:
        with TestClient(api.app) as c:
            _photographie(api.poste, "C13")
            c.post("/poste/scan", json={"code": "A22"})
            e = c.post("/poste/basculer", json={"e1": "459101", "oui": True, "valider": True}).json()
            assert e["commande"]["e1"] == "459102"
            e = c.post("/poste/nepart", json={"e1": "459101", "raison": "Autre"}).json()
            assert e["flash"]["texte"] == PLUS_OUVERT and api.poste._row("459102")["e10"] is None
            assert c.post("/poste/basculer", json={"e1": "459101", "oui": False}).json()["flash"]["texte"] == PLUS_OUVERT
            assert c.post("/poste/coche/0", json={"e1": "459101"}).json()["commande"]["coches"] == [False, False]
            assert c.post("/poste/coche/0", json={"e1": "459102"}).json()["commande"]["coches"] == [True, False]
            assert c.post("/poste/coche/1").json()["commande"]["coches"] == [True, True]   # a page of before
            assert c.post("/poste/compte/2", json={"e1": "459101"}).json()["commande"]["compte"]["fait"] is False
            assert c.post("/poste/compte/2", json={"e1": "459102"}).json()["commande"]["compte"]["fait"] is True
            assert c.post("/poste/sav/etiquette/0", json={"e1": "459101"}).json()["flash"]["texte"] == PLUS_OUVERT
            c.post("/poste/pedale", content=JPEG, headers={"content-type": "image/jpeg"})
            assert c.post("/poste/valider", json={"e1": "459101"}).json()["mode"] == "ouverte"
            assert c.post("/poste/valider", json={"e1": "459102"}).json()["mode"] == "vert"
    finally:
        api.poste = None


# -- network#3: one sticker of Jay's bag, however slow Google is -----------------------------------

def test_a_second_tap_on_jays_sticker_is_refused_while_the_first_is_still_on_its_way(tmp_path):
    """r7: Google answering each Sheets request in 40 s, the first sticker came out at 80 s; the tablet gave
    up at 30 s and the guard, counted from the tap, let a tap at 62 s print a second one (458757's case)."""
    p, clock, _ = _poste(tmp_path, [order("453616", "A12", [("OG KUSH", "4 g")])],
                         notes_site=lambda e1s: {e: JAY for e in e1s})
    p.relire_notes()
    i = [l["sav"] for l in p.scan("A12")["commande"]["lignes"]].index("ajout")
    sortis, parti, libre = [], threading.Event(), threading.Event()

    def imprimer(nom, g, bac, e1):
        parti.set()
        assert libre.wait(5)                       # the product base, read on a slow Google
        sortis.append((nom, g, bac, e1))
        return {"ok": True}

    premier = threading.Thread(target=p.imprimer_sav, args=(i, imprimer))
    premier.start()
    assert parti.wait(5)
    clock.t += IMPRIME_S + 2                       # 62 s after the tap, nothing out yet
    e = p.imprimer_sav(i, imprimer)
    assert e["flash"]["texte"] == "Étiquette encore en route : attendez qu'elle sorte de l'imprimante"
    libre.set()
    premier.join(5)
    assert sortis == [("WHITE WIDOW V3", "4", "A12.nt", "453616")]
    assert p.etat()["flash"]["texte"] == "Étiquette imprimée : WHITE WIDOW V3 4 g"
    clock.t += IMPRIME_S - 1                       # the minute counts from the sticker out, not the tap
    assert "déjà envoyée" in p.imprimer_sav(i, imprimer)["flash"]["texte"]
    clock.t += 2
    p.imprimer_sav(i, imprimer)                    # a minute after it came out: a reprint is the packer's call
    assert len(sortis) == 2


def test_a_sticker_that_failed_on_its_way_can_be_tried_again_at_once(tmp_path):
    p, clock, _ = _poste(tmp_path, [order("453616", "A12", [("OG KUSH", "4 g")])],
                         notes_site=lambda e1s: {e: JAY for e in e1s})
    p.relire_notes()
    i = [l["sav"] for l in p.scan("A12")["commande"]["lignes"]].index("ajout")

    def panne(*a):
        raise OSError("Le PC n'arrive pas à joindre Google")
    assert "joindre Google" in p.imprimer_sav(i, panne)["flash"]["texte"]
    assert p.imprimer_sav(i, lambda *a: {"ok": True})["flash"]["texte"].startswith("Étiquette imprimée")


def test_a_bag_the_export_note_added_has_its_sticker_button(tmp_path):
    """Lukas, 2026-10-20 (459476 at A12): « Ajouter 2 g BIG SKUNK » was in the note at the export, the
    sheet made it a line, and the tablet had no way to print its sticker. The paid bags get no button."""
    o = order("459476", "A12", [("MOROCCAN POLLEN", "2 g"), ("BIG SKUNK", "2 g"), ("OLIVETTE AMNESIA", "4 g")])
    o["note"] = "Ajouter 2 g BIG SKUNK."
    p, _, _ = _poste(tmp_path, [o])
    lignes = p.scan("A12")["commande"]["lignes"]
    assert [l["imprimable"] for l in lignes] == [False, True, False]
    sortis = []
    e = p.imprimer_sav(1, lambda *a: sortis.append(a) or {"ok": True})
    assert sortis == [("BIG SKUNK", "2", "A12.nt", "459476")]   # « NT A12 »
    assert e["flash"]["texte"] == "Étiquette imprimée : BIG SKUNK 2 g"
    assert "déjà envoyée" in p.imprimer_sav(1, lambda *a: {"ok": True})["flash"]["texte"]
    with pytest.raises(Exception, match="pas un sachet de la note"):
        p.imprimer_sav(0, lambda *a: {"ok": True})


def test_a_note_bag_beside_a_gift_of_the_same_bag_prints_nt_not_cadeau(tmp_path):
    """458552 (B21): the gift SMALL BUD OG 30 g plus « Ajouter 30 g SMALL BUD OG ». The button goes on the
    note's bag, never on the gift: its sticker says « NT B21 », as the day's (review 2026-10-20)."""
    o = order("458552", "B21", [("WHITE RHINO", "50 g"), ("SMALL BUD OG", "30 g"), ("SMALL BUD OG", "30 g")])
    o["lignes"][1][2], o["note"] = True, "Ajouter 30 g SMALL BUD OG."
    p, _, _ = _poste(tmp_path, [o])
    lignes = p.scan("B21")["commande"]["lignes"]
    assert [(l["cadeau"], l["imprimable"]) for l in lignes if l["nom"] == "SMALL BUD OG"] == [(True, False), (False, True)]
    sortis = []
    p.imprimer_sav([l["imprimable"] for l in lignes].index(True), lambda *a: sortis.append(a) or {"ok": True})
    assert sortis == [("SMALL BUD OG", "30", "B21.nt", "458552")]


def test_enlever_takes_an_error_off_the_list_only(tmp_path):
    """Lukas, 2026-10-20: the ⚠ list's errors could not be removed by touching them. « Enlever » hides one,
    a parcel open or not; the parcel stays « Erreur » and held at pickup; a new problem brings it back."""
    p, _, _ = _poste(tmp_path, [order("459149", "A27", [("SMALL BUD OG", "2 g")]),
                                order("459430", "C34", [("AMNESIA HAZE", "6 g")])])
    for bac in ("A27", "C34"):
        _photographie(p, bac)
        p.valider()

    def erreur(e1, texte):
        with p.conn:
            p.conn.execute("UPDATE poste_commandes SET e8='Erreur', e9=?, e8_a=? WHERE e1=?", (texte, e1, e1))
    erreur("459149", "manque 2 g")
    erreur("459430", "photo floue")
    assert [b["e1"] for b in p.etat()["bandes"]] == ["459149", "459430"]
    p.scan("C34")                                  # a parcel open: the list still takes « Enlever »
    e = p.enlever_bande("459149")
    assert [b["e1"] for b in e["bandes"]] == ["459430"]
    assert "459149" in [c["e1"] for s in e["garder"] for c in s["colis"]], "still held out of the sack"
    assert p._row("459149")["e8"] == "Erreur"
    p.enlever_bande("000000")                      # not on the list: nothing
    erreur("459149", "manque 2 g ; mauvais sachet")   # her next « Erreur »: another text, back on the list
    assert [b["e1"] for b in p.etat()["bandes"]] == ["459149", "459430"]
    p.enlever_bande("459430")
    p.quitter()                                    # corrected and validated again, then sent back in the same words
    assert p.corriger("459430")["mode"] == "correction"
    p.pedale(JPEG)
    p.valider()
    erreur("459430", "photo floue")
    assert [b["e1"] for b in p.etat()["bandes"]] == ["459149", "459430"]


def test_x_on_a_garder_line_takes_it_off_both_lists(tmp_path):
    """Lukas, 2026-10-26: Saturday's errors were still in « À garder » on Monday. The X (then « Oui ») takes a
    line off « À garder » and off the ⚠ list; the parcel stays « Erreur »; a new reason brings it back."""
    p, _, _ = _poste(tmp_path, [order("459881", "B35", [("SMALL BUD OG", "2 g")]),
                                order("459622", "A01", [("AMNESIA HAZE", "6 g")])])
    for bac in ("B35", "A01"):
        _photographie(p, bac)
        p.valider()

    def erreur(e1, texte):
        with p.conn:
            p.conn.execute("UPDATE poste_commandes SET e8='Erreur', e9=?, e8_a=? WHERE e1=?", (texte, e1, e1))
    garde = lambda e: [c["e1"] for s in e["garder"] for c in s["colis"]]
    erreur("459881", "buyer name not visible")
    erreur("459622", "clear copy of items")
    assert sorted(garde(p.etat())) == ["459622", "459881"]
    e = p.enlever_garder("459881")
    assert garde(e) == ["459622"]
    assert [b["e1"] for b in e["bandes"]] == ["459622"], "off the ⚠ list too"
    assert p._row("459881")["e8"] == "Erreur"
    p.enlever_garder("000000")                     # not on the list: nothing
    erreur("459881", "buyer name not visible ; wrong bag")   # her next « Erreur »: back on both lists
    e = p.etat()
    assert "459881" in garde(e) and "459881" in [b["e1"] for b in e["bandes"]]


# -- network#4: the COM scanner's reader thread -----------------------------------------------------

class Port:
    """What serial.Serial gives douchette.lire: read(n) -> bytes, b'' after its 0.2 s timeout."""

    def __init__(self, data):
        self.buf = bytearray(data)

    @property
    def in_waiting(self):
        return len(self.buf)

    def read(self, n):
        if not self.buf:
            time.sleep(douchette.SILENCE_S)
            return b""
        out, self.buf[:] = bytes(self.buf[:n]), self.buf[n:]
        return out


def test_the_com_scanner_never_waits_on_a_sheet_reading(tmp_path):
    """r2: Google answering in 15 s, a carrier's tracking barcode then the known bin A11 on the COM port: the
    reader ran scan() inline, the stray code re-read the sheet (4 requests) and A11 opened only at 60 s."""
    p, clock, sheet = _poste(tmp_path, [order("453615", "A11", [("SEED WEED", "1 g")])])
    clock.t += 60                                  # the last reading a minute ago
    lecture, fin = threading.Event(), threading.Event()
    nouveaux = sheet["orders"] + [order("453701", "B32", [("BIG BUDDHA", "2 g")])]

    def lente():
        lecture.set()
        assert fin.wait(5)
        return nouveaux
    p.source = lente
    vus, arret = [], threading.Event()

    def lu(code):                                  # api.py: _poste().scan(code, fond=True)
        p.scan(code, fond=True)
        vus.append((code, p.cur))
    fil = threading.Thread(target=douchette.lire, args=(Port(b"XW123456789FR\rA11\r"), lu, arret), daemon=True)
    fil.start()
    try:
        assert _attendre(lambda: len(vus) == 2)
        assert vus == [("XW123456789FR", None), ("A11", "453615")]   # A11 open while the sheet is read
        assert lecture.is_set() and not fin.is_set()
        fin.set()
        assert _attendre(lambda: p.chargement["commandes"] == 2)
        time.sleep(0.05)
        e = p.etat()                               # the stray code, still unknown: nothing said, A11 kept
        assert e["commande"]["e1"] == "453615" and e["flash"] is None and e["bascule"] is None

        p.quitter()                                # a bin of a newer export, nothing open: it opens by itself
        clock.t += 60                              # once its reading is in, as a keyboard scan does
        lecture.clear(), fin.clear()
        nouveaux.append(order("453702", "B33", [("SEED WEED", "1 g")]))
        assert p.scan("B33", fond=True)["mode"] == "scan"            # answered at once
        assert lecture.wait(5)
        fin.set()
        assert _attendre(lambda: p.cur == "453702")
        assert p.etat()["commande"]["e4"] == "B33"
    finally:
        arret.set()
        fin.set()
        fil.join(2)


def test_a_bin_read_in_the_background_never_opens_over_a_parcel_opened_meanwhile(tmp_path):
    p, clock, sheet = _poste(tmp_path, [order("453615", "A11", [("SEED WEED", "1 g")])])
    clock.t += 60
    lecture, fin = threading.Event(), threading.Event()
    nouveaux = sheet["orders"] + [order("453701", "B32", [("BIG BUDDHA", "2 g")])]

    def lente():
        lecture.set()
        assert fin.wait(5)
        return nouveaux
    p.source = lente
    p.scan("B32", fond=True)
    assert lecture.wait(5)
    p.scan("A11", fond=True)                       # the packer moved on
    fin.set()
    assert _attendre(lambda: p.chargement["commandes"] == 2)
    time.sleep(0.05)
    e = p.etat()
    assert e["commande"]["e1"] == "453615" and e["bascule"] is None   # never « Passer au bac B32 ? » unasked


# -- network#7: a shop answer without its note -------------------------------------------------------

def test_a_shop_answer_without_its_note_keeps_jays_note(tmp_path, monkeypatch):
    """r6: a 200 « {} » to the scan's read (or an order without customer_note in the minute's) was taken for
    an empty note, and Jay's added bag left the bench list without a word."""
    from cbdoo import api
    rep = {"orders/453616": {"customer_note": JAY}, "orders": [{"id": 453616, "number": "453616", "customer_note": JAY}]}
    monkeypatch.setattr(api, "_boutique", lambda timeout=20.0: types.SimpleNamespace(_get=lambda chemin, **q: rep[chemin]))
    un, lot = api._note_site(), api._notes_site()
    p, *_ = _poste(tmp_path, [order("453616", "A12", [("OG KUSH", "4 g")])], notes_site=lot)
    assert p.relire_notes() == 1
    lignes = lambda: [(l["nom"], l["var"], l["sav"]) for l in p.etat()["commande"]["lignes"]]  # noqa: E731
    p.scan("A12")
    assert lignes() == [("OG KUSH", "4 g", None), ("WHITE WIDOW V3", "4 g", "ajout")]

    rep.update({"orders/453616": {}, "orders": [{"id": 453616}]})   # a cache or security plugin's 200
    with pytest.raises(ValueError):
        un("453616")
    assert lot(["453616"]) == {}
    p.note_site = un
    p._verifier_sav("453616")                      # the scan's read: the note it had stays
    assert p.relire_notes() == 0                   # the minute's read: the same
    assert lignes() == [("OG KUSH", "4 g", None), ("WHITE WIDOW V3", "4 g", "ajout")]

    rep.update({"orders/453616": {"customer_note": ""},           # Jay really emptied his note: it empties
                "orders": [{"id": 453616, "number": "453616", "customer_note": ""}]})
    assert un("453616") == "" and lot(["453616"]) == {"453616": ""}
    assert p.relire_notes() == 1
    assert lignes() == [("OG KUSH", "4 g", None)]
