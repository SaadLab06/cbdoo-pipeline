"""The bench's flow, second verification round (2026-10-12): every tablet action names the parcel it was
made for, a sticker of Jay's never prints twice however slow Google is, the COM scanner's reader never
waits on a sheet reading, and a shop answer without its note never wipes Jay's note.

No Google, no shop, no scanner: the sheet is a dict, the clock a number, the serial port a byte buffer.
"""

import threading
import time
import types
from datetime import datetime
from pathlib import Path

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


def _erreur(p, e1, texte):
    """Catherine's « Erreur » on a parcel, as ctrl_repondre writes it."""
    with p.conn:
        p.conn.execute("UPDATE poste_commandes SET e8='Erreur', e9=?, e8_a=? WHERE e1=?", (texte, p._heure(), e1))


def _garde(e):
    return [c["e1"] for s in e["garder"] for c in s["colis"]]


def test_cas_regle_closes_an_error_from_its_order_and_everywhere(tmp_path):
    """Michal, 2026-10-26: tap an error to open its order, close it from there, once for every list. « Cas
    réglé » only on a parcel opened from its error; then off the ⚠ list, « À garder » and Catherine's errors,
    counted « contrôlé », said as the team's OK, never hers. A new « Erreur » after a new photo is a new case."""
    p, _, _ = _poste(tmp_path, [order("459881", "B35", [("SMALL BUD OG", "2 g")]),
                                order("459622", "A01", [("AMNESIA HAZE", "6 g")])])
    for bac in ("B35", "A01"):
        _photographie(p, bac)
        p.valider()
    p.quitter()
    _erreur(p, "459881", "buyer name not visible")
    _erreur(p, "459622", "clear copy of items")
    e = p.etat()
    assert sorted(_garde(e)) == ["459622", "459881"] and sorted(b["e1"] for b in e["bandes"]) == ["459622", "459881"]
    assert {c["e1"]: c["corriger"] for s in e["garder"] for c in s["colis"]} == {"459881": True, "459622": True}
    p.regler()                                     # its green screen, nothing opened from an error: nothing
    assert p._row("459881")["e8"] == "Erreur" and p._row("459622")["e8"] == "Erreur"
    e = p.corriger("459881")                       # the touch on its line opens it
    assert e["mode"] == "correction" and e["commande"]["reglable"] is True
    e = p.regler()
    assert e["mode"] == "scan" and e["flash"]["texte"] == "Commande 459881 : cas réglé"
    r = p._row("459881")
    assert (r["e8"], r["equipe"], r["e9"]) == ("OK", "cas réglé par l'équipe", "buyer name not visible")
    assert _garde(e) == ["459622"] and [b["e1"] for b in e["bandes"]] == ["459622"]
    assert e["compteur"]["transporteurs"]["GLS"]["controle"] == 1
    c = p.controle_etat()
    assert [x["e1"] for x in c["en_erreur"]] == ["459622"], "off her error list too"
    assert [x["equipe"] for x in c["journal"] if x["e1"] == "459881"] == ["cas réglé par l'équipe"]
    from cbdoo.journal import charge      # the sheet: « Contrôle » OK (its dropdown's word), whose in the note
    c = charge(p._row("459881"), "Expédié", datetime(2026, 10, 27))
    assert (c["controle"], c["note_erreur"]) == ("OK", "cas réglé par l'équipe : buyer name not visible")
    c = charge(p._row("459622"), "Expédié", datetime(2026, 10, 27))
    assert (c["controle"], c["note_erreur"]) == ("Erreur", "clear copy of items")
    from cbdoo.recap import texte
    assert "459881 (réglé) : buyer name not visible" in texte(p.conn, datetime.fromtimestamp(p.now()).replace(hour=18))


def test_cas_regle_also_closes_a_correction_waiting_for_her_second_look(tmp_path):
    """Review 2026-10-27: corrected and validated again, a parcel waits for Catherine's second look (e8 NULL,
    corrige 1). « Marquer contrôlés » never takes it; « Cas réglé » from its line does. A new photo taken in the
    correction is validated, never dropped: no « Cas réglé » then."""
    p, _, _ = _poste(tmp_path, [order("459001", "A01", [("SEED WEED", "1 g")])])
    _photographie(p, "A01")
    p.valider()
    _erreur(p, "459001", "il manque le grinder")
    p.corriger("459001")
    p.pedale(JPEG)
    assert p.etat()["commande"]["reglable"] is False, "a new photo: « Valider la photo »"
    assert p.regler()["flash"]["texte"] == "Nouvelle photo prise : « Valider la photo »"
    assert p._row("459001")["e8"] == "Erreur"
    p.valider()                                    # corrected: back in her queue as « Corrigé »
    ligne = [c for s in p.etat()["garder"] for c in s["colis"]][0]
    assert (ligne["raisons"], ligne["attente"], ligne["corriger"]) == (["corrigé, pas encore recontrôlé par Catherine"],
                                                                       False, True)
    p.controler_jour(p._jour(), ["459001"])       # even named: her second look is never swept up
    assert p._row("459001")["e8"] is None and p._row("459001")["corrige"] == 1
    assert p.corriger("459001")["commande"]["reglable"] is True
    p.regler()
    r = p._row("459001")
    assert (r["e8"], r["corrige"], r["equipe"]) == ("OK", 0, "cas réglé par l'équipe")
    assert p.controle_etat()["attente"] == 0


def test_cas_regle_on_jays_change_leaves_no_tick_for_his_next_bag(tmp_path):
    """Review 2026-10-27: « Cas réglé » after Jay's change, the correction's tick of his bag kept: his next bag of
    the same product came already ticked. Cleared as « Valider » clears it."""
    p, _, _ = _poste(tmp_path, [order("459500", "A05", [("SEED WEED", "1 g")])])
    _photographie(p, "A05")
    p.valider()
    p._noter_site("459500", "Ajouter 4 g WHITE WIDOW V3.")
    e = p.corriger("459500")
    assert e["commande"]["reglable"] is True and p._row("459500")["e8"] is None
    p.coche([l["sav"] for l in e["commande"]["lignes"]].index("ajout"))
    p.regler()
    r = p._row("459500")
    assert r["sav_coches"] is None and r["note_emballe"] == r["note_site"] and r["e8"] is None, "still hers to check"
    assert p.etat()["bandes"] == []
    p._noter_site("459500", "Ajouter 4 g WHITE WIDOW V3.\nAjouter 4 g WHITE WIDOW V3.")
    e = p.corriger("459500")
    ajout = [i for i, l in enumerate(e["commande"]["lignes"]) if l["sav"] == "ajout"]
    assert [e["commande"]["coches"][i] for i in ajout] == [False], "his new bag is to tick"


def test_marquer_controles_a_day_catherine_could_not_check(tmp_path):
    """Michal, 2026-10-26: Catherine was sick, Saturday's parcels were still listed on Monday. « Marquer
    contrôlés » takes that day's parcels she never answered out of her queue and « À garder », as the team's
    OK; her errors and another day's parcels stay."""
    p, clock, sheet = _poste(tmp_path, [order("459001", "A01", [("SEED WEED", "1 g")]),
                                        order("459002", "A02", [("SEED WEED", "1 g")]),
                                        order("459003", "A03", [("SEED WEED", "1 g")])])
    for bac in ("A01", "A02", "A03"):
        _photographie(p, bac)
        p.valider()
    p.quitter()
    _erreur(p, "459003", "photo floue")
    samedi = p._jour()
    clock.t += 2 * 86400                           # Monday: Saturday's unanswered ones are in today's lot
    sheet["orders"] = [order("459100", "B01", [("SEED WEED", "1 g")])]
    p.charger()
    _photographie(p, "B01")
    p.valider()
    p.quitter()
    e = p.etat()
    attente = {c["e1"]: (c["jour"], c["attente"]) for s in e["garder"] for c in s["colis"]}
    assert attente == {"459001": (samedi, True), "459002": (samedi, True), "459003": (samedi, False),
                       "459100": (p._jour(), True)}
    assert p.controle_etat()["attente"] == 3
    # the question named 459001 and 459002; 459003 (her error) is named by mistake, today's never
    e = p.controler_jour(samedi, ["459001", "459002", "459003"])
    assert e["flash"]["texte"] == f"2 colis du {samedi[8:10]}/{samedi[5:7]} marqués contrôlés"
    assert sorted(_garde(e)) == ["459003", "459100"], "her error and today's parcel stay"
    assert [p._row(x)["equipe"] for x in ("459001", "459002")] == ["marqué contrôlé par l'équipe, sans Catherine"] * 2
    assert p._row("459003")["e8"] == "Erreur" and p._row("459100")["e8"] is None
    assert p.controle_etat()["attente"] == 1
    p.controler_jour(p._jour(), [])               # validated after the question was drawn: not named, not marked
    assert p._row("459100")["e8"] is None
    from cbdoo.recap import texte                 # « Pas contrôlés »: she never saw them
    assert "459001" in [l for l in texte(p.conn, datetime.fromtimestamp(p.now())).splitlines()
                        if l.startswith("Pas contrôlés")][0]


def test_manquant_keeps_the_order_in_its_bin_with_its_ticks(tmp_path):
    """Michal, 2026-10-26: the packer ticks every bag he has, « Manquant » says the one not ticked is missing.
    The order is not sent, stays in its bin and in the day's count; the list says « Objet manquant : <produit> »;
    its bin scanned later opens it with the ticks kept, and validating it ends the « manquant »."""
    p, _, _ = _poste(tmp_path, [order("459200", "C07", [("AMNESIA HAZE", "4 g"), ("MALANA CREAM", "20 g"),
                                                        ("MALANA CREAM", "20 g")])])
    e = p.scan("C07")
    assert e["commande"]["manquants"] == ["AMNESIA HAZE 4 g", "2 × MALANA CREAM 20 g"]
    p.coche(0)
    assert p.etat()["commande"]["manquants"] == ["2 × MALANA CREAM 20 g"]
    e = p.manquant()
    assert e["mode"] == "scan" and e["commande"] is None
    assert e["flash"]["texte"] == "Commande 459200 : 2 × MALANA CREAM 20 g manquant, la commande reste dans le bac C07"
    assert p._row("459200")["manquant"] == "2 × MALANA CREAM 20 g" and p._row("459200")["e10"] is None
    assert e["compteur"]["total"] == 1 and e["compteur"]["fait"] == 0, "still in the day's count"
    etape = p.pas_valides()["transporteurs"][0]["colis"][0]["etape"]
    assert etape == "Objet manquant : 2 × MALANA CREAM 20 g"
    e = p.scan("C07")                              # later in the day: the ticks are where they were
    assert e["commande"]["coches"] == [True, False, False]
    p.coche(1)
    p.manquant()                                   # one came, one still missing: it leaves again, saying so
    assert p._row("459200")["manquant"] == "MALANA CREAM 20 g"
    assert p.scan("C07")["commande"]["coches"] == [True, True, False]
    p.coche(2)
    assert p.manquant()["flash"]["texte"] == "Tout est coché : rien ne manque"
    p.compter(3)
    p.pedale(JPEG)
    p.valider()
    assert p._row("459200")["manquant"] is None and p._row("459200")["e7"]


def test_manquant_survives_the_day_turn_and_a_later_paste_in_its_bin(tmp_path):
    """Review 2026-10-27: a « Manquant » order has no photo and is not set aside, so the next morning left it in
    yesterday's lot (out of the count, no bin, no number), and a later paste in its bin sent it to lot 0. It
    waits for its bag: carried to today, counted, opened by its bin, or by its number once the bin is reused."""
    p, clock, sheet = _poste(tmp_path, [order("459200", "C07", [("AMNESIA HAZE", "4 g"), ("MALANA CREAM", "20 g")])])
    p.scan("C07")
    p.coche(0)
    p.manquant()
    sheet["orders"] = [order("459301", "C07", [("SEED WEED", "1 g")])]   # a later paste reuses C07 the same day
    p.charger()
    assert p._row("459200")["lot"] == p._lot() and p._compteur()["total"] == 2
    assert p.scan("C07")["commande"]["e1"] == "459301", "the new order gets the bin"
    p.quitter()
    clock.t += 86400                               # the next morning, another paste
    sheet["orders"] = [order("459400", "A01", [("SEED WEED", "1 g")])]
    p.charger()
    assert p._row("459200")["lot"] == p._lot()
    etapes = {c["e1"]: c["etape"] for s in p.pas_valides()["transporteurs"] for c in s["colis"]}
    assert etapes["459200"] == "Objet manquant : MALANA CREAM 20 g"
    e = p.scan("459200")                           # typed on the laptop: it opens, its tick kept
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "459200" and e["commande"]["coches"] == [True, False]
    assert e["flash"]["texte"] == "Commande 459200 (bac C07) : objet manquant (MALANA CREAM 20 g) : reprise"


def test_ne_part_pas_produit_manquant_names_the_bags_not_ticked(tmp_path):
    """Michal, 2026-10-26: « Ne part pas aujourd'hui → Produit manquant » did not say which product."""
    p, _, _ = _poste(tmp_path, [order("459300", "C08", [("AMNESIA HAZE", "4 g"), ("SEED WEED", "1 g")])])
    p.scan("C08")
    p.coche(0)
    p.ne_part_pas("Produit manquant")
    assert p._row("459300")["e10"] == "Produit manquant : SEED WEED 1 g"


def test_rapport_lists_a_sacks_orders_with_bin_state_and_export(tmp_path, monkeypatch):
    """Michal, 2026-10-26: touching Colissimo / GLS / Chronopost opens a report, order, bin and export number
    of the day (1st, 2nd...). Every order its footer box counts, by export then bin."""
    from cbdoo import api
    p, _, _ = _poste(tmp_path, [order("459401", "A05", [("SEED WEED", "1 g")]),
                                order("459402", "A02", [("SEED WEED", "1 g")]),
                                order("459403", "A09", [("SEED WEED", "1 g")]),
                                order("459404", "A01", [("SEED WEED", "1 g")], e2="Colissimo")])
    for bac in ("A05", "A02"):
        _photographie(p, bac)
        p.valider()
    p.quitter()
    _erreur(p, "459401", "photo floue")
    j = p._jour()
    clics = {f"{j} 065900": ("orders-1.xlsx", {"A02": "459402"}),            # stopped on « à compléter »: no file
             f"{j} 070512": ("orders-1.xlsx", {"A02": "459402", "A05": "459401"}),
             f"{j} 113207": ("orders-2.xlsx", {"A09": "459403"}),
             "2026-01-02 0900": ("old.xlsx", {"Z99": "459401"})}   # another day's: numbered in its own day
    ecrits = [Path(f"{k} EXPORT ETIQUETTE.xlsx") for k in clics if not k.endswith("065900")]
    monkeypatch.setattr(api, "_poste", lambda: p)
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: {})
    monkeypatch.setattr(api, "_clics", lambda cfg: clics)
    monkeypatch.setattr(api, "_historique", lambda cfg: ecrits)
    r = api.poste_rapport("GLS")
    assert [(c["e4"], c["export"], c["etat"]) for c in r["colis"]] == [
        ("A02", "1er export (07:05)", "emballé, à garder : pas encore contrôlé par Catherine"),
        ("A05", "1er export (07:05)", "emballé, à garder : Erreur de Catherine : photo floue"),
        ("A09", "2e export (11:32)", "pas emballé")]
    assert [c["e1"] for c in api.poste_rapport("Colissimo")["colis"]] == ["459404"]
    monkeypatch.setattr(api, "_clics", lambda cfg: {})
    assert api.poste_rapport("Colissimo")["colis"][0]["export"] == "export inconnu"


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
