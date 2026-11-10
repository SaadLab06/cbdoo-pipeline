"""The day turn (second verification, 2026-10-12). What an earlier day left unfinished stays on the bench,
listed and held, until someone finishes it: a parcel photographed and not validated (458910 C13 and 458922
C25 on the real database), one Catherine sent back or has not answered, one validated after midnight. A
parcel set aside can be taken back. Nothing is ever validated, answered or set aside by itself.

No Google, no camera: the sheet is a list, the clock is a number, the photo is 3 bytes.
"""

import json
from datetime import datetime, timedelta

from cbdoo import db
from cbdoo.journal import Journal
from cbdoo.poste import ERREUR, OK, REPORT_JOURS, Poste
from cbdoo.recap import texte

JPEG = bytes((0xFF, 0xD8, 0xFF))


class Clock:
    def __init__(self, dt):
        self.t = dt.timestamp()

    def __call__(self):
        return self.t

    def a(self, dt):
        self.t = dt.timestamp()


def order(e1, e4, n=1, e2="GLS"):
    return {"e1": e1, "e2": e2, "e4": e4, "lignes": [["SEED WEED", "1 g", False] for _ in range(n)],
            "attendu": n, "note": "", "client": ""}


def _poste(tmp_path, commandes, clock):
    conn = db.connect(tmp_path / "p.db")
    sheet = {"orders": commandes}
    p = Poste(conn, tmp_path / "photos", source=lambda: sheet["orders"], now=clock,
              journal=Journal(conn, tmp_path / "photos", envoyer=lambda c: None))
    p.charger()
    return p, sheet


def _redemarrer(p, sheet, clock):
    """The installer restarts the station: the open parcel lived in memory only."""
    q = Poste(p.conn, p.photos, source=lambda: sheet["orders"], now=clock, journal=p.journal)
    q.charger()
    return q


def _photographier(p, bac):
    e = p.scan(bac)
    for i, ok in enumerate(e["commande"]["coches"]):
        if not ok:
            p.coche(i)
    p.compter(len(e["commande"]["coches"]))
    return p.pedale(JPEG)


def _verdict(p, verdict, note=""):
    if verdict == OK:
        for _ in range(10):
            p.ctrl_cocher()
    else:
        p.ctrl_erreur(); p.ctrl_note(note)
    p.ctrl_repondre(verdict)


def _journal(p, ref):
    r = p.conn.execute("SELECT charge FROM poste_journal WHERE ref=?", (ref,)).fetchone()
    return json.loads(r[0]) if r else None


def _pas_valides(p):
    return {x["e1"]: x["etape"] for s in p.pas_valides()["transporteurs"] for x in s["colis"]}


def _garder(p):
    return {x["e1"]: x["raisons"] for s in p.etat()["garder"] for x in s["colis"]}


def test_458910_and_458922_photographed_on_the_12th_are_listed_and_open_on_the_13th(tmp_path):
    """upgrade-db#0 / bench-states#1 case A: photographed, never validated, the station restarted overnight
    and the morning paste holds only new orders. On the 13th they were in no list, their bins opened
    nothing and their numbers said « pas dans les bacs du jour »."""
    clock = Clock(datetime(2026, 10, 12, 14, 12, 33))
    p, sheet = _poste(tmp_path, [order("458910", "C13", 5), order("458922", "C25", 2), order("458883", "B47")], clock)
    _photographier(p, "C13")
    p = _redemarrer(p, sheet, clock)
    clock.t += 17 * 60
    _photographier(p, "C25")
    p = _redemarrer(p, sheet, clock)
    clock.a(datetime(2026, 10, 13, 7, 5))
    sheet["orders"] = [order("459001", "A01")]                 # this morning's paste: new orders only
    p = _redemarrer(p, sheet, clock)

    e = p.etat()
    assert [(o["e1"], o["e4"], o["prise"]) for o in e["oublies"]] == [
        ("458910", "C13", "12/10 14:12"), ("458922", "C25", "12/10 14:29")]
    assert _pas_valides(p) == {"459001": "pas commencé", "458910": "photo prise le 12/10, pas validée",
                               "458922": "photo prise le 12/10, pas validée"}   # 458883, never scanned: gone
    assert (e["compteur"]["fait"], e["compteur"]["total"]) == (0, 3)
    assert {x["e1"] for x in p.fin_journee()["fin_refus"]["restes"]} == {"459001", "458910", "458922"}
    assert "458910" in texte(p.conn, datetime(2026, 10, 13, 18, 0)).splitlines()[-1]   # the recap names it

    e = p.scan("C13")                                          # its bin opens it, photo and count kept
    assert e["commande"]["e1"] == "458910" and e["commande"]["photo"] and e["commande"]["compte"]["fait"]
    e = p.scan("458922")                                       # typed while 458910 is open: said, nothing opened
    assert e["commande"]["e1"] == "458910" and "C25" in e["flash"]["texte"]
    # nothing was validated by the day turn: no first time, no journal row, no photo for Drive
    assert p._row("458910")["e7"] is None and _journal(p, "458910-expedie") is None
    assert p.valider()["mode"] == "vert"                       # the packer's tap does it
    e = p.scan("458922")                                       # typed on the laptop: it opens
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "458922" and e["commande"]["photo"]
    assert "photo prise, pas validée" in e["flash"]["texte"]
    p.valider()
    assert [r["e1"] for r in p._file()] == ["458910", "458922"]   # Catherine gets both
    assert _journal(p, "458922-expedie")["statut"] == "Expédié"
    assert p.etat()["oublies"] == []


def test_unfinished_work_stays_for_report_jours_days_then_drops(tmp_path):
    clock = Clock(datetime(2026, 10, 9, 14, 0))                # a Friday
    p, sheet = _poste(tmp_path, [order("458642", "C12")], clock)
    _photographier(p, "C12")
    sheet["orders"] = []
    p = _redemarrer(p, sheet, clock)
    clock.a(datetime(2026, 10, 9, 7, 5) + timedelta(days=REPORT_JOURS))   # Tuesday after a long weekend
    assert [o["e1"] for o in p.etat()["oublies"]] == ["458642"]
    clock.t += 86400                                           # older: it left long ago
    assert p.etat()["oublies"] == [] and _pas_valides(p) == {}
    assert p.scan("458642")["flash"]["texte"] == "Commande 458642 : pas dans les bacs du jour"


def test_a_parcel_validated_after_midnight_reaches_catherine_and_the_hold_list(tmp_path):
    """bench-states#1 case B: the bench runs overnight with a parcel half packed; at 07:05 the packer
    finishes it. Its order was in yesterday's morning paste, not in the sheet's paste at midnight."""
    clock = Clock(datetime(2026, 10, 12, 7, 40))
    p, sheet = _poste(tmp_path, [order("458001", "A01"), order("458002", "A02", 2)], clock)
    clock.a(datetime(2026, 10, 12, 12, 10))
    sheet["orders"] = [order("458101", "C02")]                 # the afternoon paste: new orders only
    p.charger()
    clock.a(datetime(2026, 10, 12, 18, 30))
    e = p.scan("A02"); p.coche(0)                              # half packed, no photo, left on screen
    for h in (0, 3, 6):                                        # the background reading, overnight
        clock.a(datetime(2026, 10, 13, h, 0))
        p.charger()
    clock.a(datetime(2026, 10, 13, 7, 5))
    p.coche(1); p.compter(2); p.pedale(JPEG)
    assert p.valider()["mode"] == "vert"
    assert p.controle_etat()["colis"]["e1"] == "458002"        # Catherine gets it
    assert _garder(p) == {"458002": ["pas encore contrôlé par Catherine"]}
    assert p.etat()["compteur"]["fait"] == 1


def test_catherines_error_and_her_unanswered_parcel_are_still_there_the_next_day(tmp_path):
    """bench-states#1 r12: sent back and not corrected, or not answered, by the end of the day. The next
    morning both were out of her queue, the red band and « À garder »."""
    clock = Clock(datetime(2026, 10, 12, 9, 0))
    p, sheet = _poste(tmp_path, [order("459401", "A11"), order("459402", "A12")], clock)
    for bac in ("A11", "A12"):
        _photographier(p, bac)
        p.valider()
        clock.t += 60
    _verdict(p, ERREUR, "il manque le sachet")                 # 459401; 459402 not answered
    sheet["orders"] = [order("459500", "B01")]                 # the afternoon paste
    p.charger()
    clock.a(datetime(2026, 10, 13, 8, 0))
    sheet["orders"] = [order("459600", "A11")]                 # this morning's paste reuses A11
    p = _redemarrer(p, sheet, clock)

    e = p.etat()
    assert [b["e1"] for b in e["bandes"]] == ["459401"]
    c = p.controle_etat()
    assert [x["e1"] for x in c["en_erreur"]] == ["459401"] and c["colis"]["e1"] == "459402"
    garder = _garder(p)
    assert garder["459402"] == ["pas encore contrôlé par Catherine"]
    assert garder["459401"][0].startswith("Erreur de Catherine") and "il manque le sachet" in garder["459401"][0]
    assert [x["e1"] for x in p.fin_journee()["fin_refus"]["corriger"]] == ["459401"]
    assert p.scan("A11")["commande"]["e1"] == "459600"         # the bin is this morning's order
    p.quitter()
    assert p.corriger("459401")["mode"] == "correction"        # the band reopens it
    p.pedale(JPEG); p.valider()
    assert [r["e1"] for r in p._file()] == ["459401", "459402"]   # corrected: the front of her queue
    assert p._row("459401")["e8"] is None and p._row("459402")["e8"] is None   # nobody answered for her


def test_a_stale_photographed_parcel_never_blocks_the_new_order_in_its_bin(tmp_path):
    """bench-states#5: 458901 photographed then left by a restart; the next paste puts 458950 in C13.
    Every C13 scan opened 458901 and 458950 could only be reached by recording something false."""
    clock = Clock(datetime(2026, 10, 12, 10, 0))
    p, sheet = _poste(tmp_path, [order("458901", "C13", 2)], clock)
    _photographier(p, "C13")
    p = _redemarrer(p, sheet, clock)
    clock.t += 600
    sheet["orders"] = [order("458950", "C13")]
    p.charger()
    assert p.scan("C13")["commande"]["e1"] == "458950"         # the bags in the bin are the new order's
    assert [o["e1"] for o in p.etat()["oublies"]] == ["458901"]   # the old one stays listed
    p.quitter()
    e = p.scan("458901")                                       # and opens by its number
    assert e["commande"]["e1"] == "458901" and e["commande"]["photo"]
    assert p._row("458901")["e7"] is None


def test_ne_part_pas_is_taken_back_by_its_bin_or_its_number(tmp_path):
    """bench-states#4: « Ne part pas aujourd'hui » was the only way off a photographed parcel and nothing
    undid it: its bin was then ignored all day and its number said nothing more."""
    clock = Clock(datetime(2026, 10, 13, 9, 0))
    p, sheet = _poste(tmp_path, [order("458101", "A11"), order("458102", "A12"), order("458103", "A13")], clock)
    _photographier(p, "A11")
    p.scan("A12")                                              # « PAS VALIDÉ » question
    assert p.ne_part_pas("Produit manquant")["commande"]["e1"] == "458102"
    p.quitter()
    e = p.scan("A11")                                          # the missing bag came: its bin takes it back
    assert e["commande"]["e1"] == "458101" and e["commande"]["photo"]
    assert p.valider()["mode"] == "vert"
    assert "Pas expédiées : 0" in texte(p.conn, datetime(2026, 10, 13, 18, 0))
    assert p.etat()["compteur"]["fait"] == 1

    p.scan("A13"); p.ne_part_pas("Autre")                      # set aside, then its bin goes to a new order
    clock.t += 600
    sheet["orders"] = [order("458150", "A13")]
    p.charger()
    assert p.scan("A13")["commande"]["e1"] == "458150"
    p.quitter()
    e = p.scan("458103")                                       # its number takes it back
    assert e["commande"]["e1"] == "458103" and "mise de côté (Autre) : reprise" in e["flash"]["texte"]
    p.quitter()
    clock.a(datetime(2026, 10, 14, 9, 0))                      # the next day: it stayed aside, not listed
    assert "458103" not in _pas_valides(p) and p._row("458103")["e10"] == "Autre"
    e = p.scan("458103")                                       # its number still takes it back
    assert e["commande"]["e1"] == "458103"
    p.coche(0); p.compter(1); p.pedale(JPEG); p.valider()
    # validated: Catherine gets it, after yesterday's 458101 she has not answered yet
    assert [r["e1"] for r in p._file()] == ["458101", "458103"]


def test_a_bin_given_to_a_later_paste_retakes_its_packed_parcel_not_the_one_set_aside_before(tmp_path):
    """Day turn review (bench-states#5 edge): set aside today, then its bin given to a later paste whose
    order is packed. Scanning the bin again for a retake reopened the parcel set aside instead (its carrier
    label printed again), and the packed one could no longer be retaken by its bin."""
    clock = Clock(datetime(2026, 10, 13, 9, 0))
    p, sheet = _poste(tmp_path, [order("458103", "A13"), order("458104", "A14")], clock)
    p.scan("A13"); p.ne_part_pas("Autre")
    clock.t += 600
    sheet["orders"] = [order("458150", "A13")]
    p.charger()
    _photographier(p, "A13"); p.valider()
    clock.t += 60
    e = p.scan("A13")                                          # the photo was not good enough
    assert e["mode"] == "correction" and e["commande"]["e1"] == "458150"
    p.quitter()
    e = p.scan("458103")                                       # the one set aside opens by its number
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "458103"
    assert p._row("458103")["e7"] is None and p._row("458150")["e8"] is None


def test_a_parcel_set_aside_today_stays_in_the_recap_after_a_later_paste(tmp_path):
    """bench-states#9: a later paste reusing ANOTHER bin of its paste sent it to lot 0, out of « Pas
    expédiées »."""
    clock = Clock(datetime(2026, 10, 13, 9, 0))
    p, sheet = _poste(tmp_path, [order("459301", "A11"), order("459302", "A12")], clock)
    p.scan("A11"); p.ne_part_pas("Produit manquant")
    clock.t += 3600
    sheet["orders"] = [order("459350", "A12")]
    p.charger()
    assert p._row("459302")["lot"] == 0                        # its paste is gone, as before
    assert p._row("459301")["lot"] == p._lot()
    assert "Pas expédiées : 1 : 459301 (Produit manquant : SEED WEED 1 g)" in texte(p.conn, datetime(2026, 10, 13, 18, 0))


def test_yesterdays_bin_given_to_a_paste_not_read_yet_reads_the_sheet(tmp_path):
    """Yesterday's parcel still waiting for Catherine is in today's lot, but its bin is not its own any
    more: a scan of it reads the sheet and opens this morning's order, never yesterday's in correction."""
    clock = Clock(datetime(2026, 10, 12, 9, 0))
    p, sheet = _poste(tmp_path, [order("458001", "A11")], clock)
    _photographier(p, "A11"); p.valider()
    clock.a(datetime(2026, 10, 13, 7, 0))
    sheet["orders"] = []
    p = _redemarrer(p, sheet, clock)
    assert [r["e1"] for r in p._file()] == ["458001"]
    sheet["orders"] = [order("459001", "A11")]                 # pasted, not read yet
    clock.t += 11
    e = p.scan("A11")
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "459001"


def test_an_order_set_aside_yesterday_whose_paste_left_the_day_reaches_catherine_once_validated(tmp_path):
    """Day turn review: set aside on D, D's paste read again at 07:00 on D+1, the morning paste starts on its
    bin again and sends it to lot 0. Its number reopens it (the missing bag came); validated, it stayed in
    lot 0, out of Catherine's queue, « À garder » and the counter, while the journal sent it to Drive: it
    could ship unchecked and unheld."""
    clock = Clock(datetime(2026, 10, 13, 10, 0))
    p, sheet = _poste(tmp_path, [order("459501", "A11"), order("459502", "A12")], clock)
    p.scan("A11"); p.ne_part_pas("Produit manquant")
    _photographier(p, "A12"); p.valider()
    _verdict(p, OK)
    clock.a(datetime(2026, 10, 14, 7, 0))
    p = _redemarrer(p, sheet, clock)                           # the sheet still holds yesterday's paste
    clock.a(datetime(2026, 10, 14, 9, 30))
    sheet["orders"] = [order("459601", "A11")]                 # the morning paste starts at A11 again
    p.charger()
    assert p._row("459501")["lot"] == 0                        # its paste left the day, as before
    e = p.scan("459501")
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "459501"
    p.coche(0); p.compter(1); p.pedale(JPEG)
    assert p.valider()["mode"] == "vert"
    assert p._row("459501")["lot"] == p._lot() and p._row("459501")["e8"] is None
    assert [r["e1"] for r in p._file()] == ["459501"]          # Catherine gets it
    assert p.controle_etat()["colis"]["e1"] == "459501"
    assert _garder(p) == {"459501": ["pas encore contrôlé par Catherine"]}   # held out of the sack
    compteur = p.etat()["compteur"]
    assert compteur["fait"] - compteur["controle"] == 1        # packed, not cleared yet


def test_a_parcel_packed_yesterday_and_listed_again_says_so_by_its_bin(tmp_path):
    """Day turn review: a « packed today » filter on _fini_par_bac made the scan of a bin whose parcel was
    packed yesterday, listed again by a later paste, do nothing and say nothing. Since verdict #23 a parcel
    Catherine cleared keeps its day (charger): the scan says « déjà emballée le DD/MM : rien à refaire »
    and reopens nothing, it left that day (no retake of a shipped parcel, nothing counted today); nothing
    is answered or validated by the scan."""
    clock = Clock(datetime(2026, 10, 12, 9, 0))
    p, sheet = _poste(tmp_path, [order("453614", "A12")], clock)
    _photographier(p, "A12"); p.valider()
    _verdict(p, OK)
    clock.a(datetime(2026, 10, 13, 9, 0))
    sheet["orders"] = [order("453614", "B05")]                 # a later paste lists it again, in B05
    p = _redemarrer(p, sheet, clock)
    e = p.scan("B05")
    assert e["mode"] != "correction" and p.cur is None
    assert e["flash"]["texte"] == "Commande 453614 déjà emballée le 12/10 à 09:00 : rien à refaire"
    clock.t += 11
    e = p.scan("B05")                                          # and again, after a reading
    assert e["mode"] != "correction" and e["flash"]["texte"].startswith("Commande 453614 déjà emballée le 12/10")
    assert p._row("453614")["e8"] == OK and p._row("453614")["e7"].startswith("2026-10-12")
    assert p._row("453614")["lot"] < p._lot()                  # still yesterday's: not counted today


def test_a_parcel_sent_by_hand_leaves_the_list_and_is_journaled_as_sent_by_hand(tmp_path):
    """12-13 Oct (Saad): 458922 photographed and never validated, then packed and sent by hand on a manual
    day. « Ne part pas aujourd'hui » › « Parti à la main » clears it from the « pas validés » list and the
    red banner, writes « Parti à la main » to the parcel journal with its photo (never « Ne part pas »), and
    keeps it out of Catherine's queue."""
    clock = Clock(datetime(2026, 10, 12, 14, 29))
    p, sheet = _poste(tmp_path, [order("458922", "C25")], clock)
    _photographier(p, "C25")
    p.quitter()
    clock.a(datetime(2026, 10, 13, 8, 0))
    p = _redemarrer(p, sheet, clock)
    assert "458922" in _pas_valides(p) and [o["e1"] for o in p.etat()["oublies"]] == ["458922"]
    assert p.quel_bac("458922")["commande"]["e1"] == "458922"     # typed on the laptop: it opens
    e = p.ne_part_pas("Parti à la main")
    assert e["mode"] == "scan" and p.etat()["oublies"] == [] and _pas_valides(p) == {}
    j = _journal(p, "458922-main")
    assert j["statut"] == "Parti à la main" and j["raison"] == "" and j["photo"] == p._photo("458922")["fichier"]
    assert _journal(p, "458922-nepart") is None
    assert p._row("458922")["e7"] is None and p.controle_etat()["attente"] == 0


def test_parti_a_la_main_straight_from_the_pas_valides_list(tmp_path):
    """Saad, 2026-10-13: the reason inside « Ne part pas aujourd'hui » was not found. The list's own button
    records the same thing without opening the parcel; never one the list does not show."""
    clock = Clock(datetime(2026, 10, 12, 14, 29))
    p, sheet = _poste(tmp_path, [order("458922", "C25")], clock)
    _photographier(p, "C25")
    p.quitter()
    clock.a(datetime(2026, 10, 13, 8, 0))
    p = _redemarrer(p, sheet, clock)
    assert p.parti_a_la_main("999999")["flash"]["texte"] == "Commande 999999 : plus dans les pas validés"
    e = p.parti_a_la_main("458922")
    assert e["mode"] == "scan" and e["oublies"] == [] and _pas_valides(p) == {}
    j = _journal(p, "458922-main")
    assert j["statut"] == "Parti à la main" and j["photo"] == p._photo("458922")["fichier"]
    assert _journal(p, "458922-nepart") is None and p.controle_etat()["attente"] == 0
    assert p.parti_a_la_main("458922")["flash"]["texte"] == "Commande 458922 : plus dans les pas validés"


def test_saturdays_parcels_waiting_for_catherine_are_not_in_mondays_count(tmp_path):
    """Lukas, 2026-11-09: the bench started Monday at « 5 / 5 » before anything was packed. Saturday's parcels
    Catherine had not answered are carried into Monday's lot (her queue, « À garder »), and the footer
    counted them as Monday's work. Counted on the day they were packed, as the recap does; one sent back and
    corrected on Monday is Monday's work."""
    clock = Clock(datetime(2026, 11, 7, 16, 19))
    bacs = ["A11", "A12", "A13", "A14", "A15", "A16"]
    p, sheet = _poste(tmp_path, [order(f"4611{i}", b) for i, b in enumerate(bacs)], clock)
    for b in bacs:
        _photographier(p, b)
        p.valider()
        clock.t += 60
    _verdict(p, ERREUR, "il manque le sachet")                 # 46110 sent back, the other five not answered
    clock.a(datetime(2026, 11, 9, 7, 55))
    p = _redemarrer(p, sheet, clock)                           # the sheet still holds Saturday's paste

    e = p.etat()
    assert (e["compteur"]["fait"], e["compteur"]["total"]) == (0, 0)            # was 6 / 6
    assert e["compteur"]["transporteurs"]["GLS"] == {"fait": 0, "total": 0, "controle": 0}
    assert p.rapport("GLS") == []
    assert len(_garder(p)) == 6                                # still held out of the sack
    assert p.controle_etat()["colis"]["e1"] == "46111"         # still in Catherine's queue
    _verdict(p, OK)                                            # she clears one on Monday morning
    c = p.etat()["compteur"]
    assert (c["fait"], c["total"]) == (0, 0) and "46111" not in _garder(p)   # never Monday's work
    # but it goes into Monday's GLS sack: its box and report say so (Saad, 2026-11-10)
    assert c["transporteurs"]["GLS"] == {"fait": 1, "total": 1, "controle": 1}
    assert [(x["e1"], x["etat"]) for x in p.rapport("GLS")] == [("46111", "emballé le 07/11, contrôlé")]

    sheet["orders"] = [order("461200", "B01"), order("461201", "B02")]   # Monday's first paste
    clock.a(datetime(2026, 11, 9, 9, 6))
    p.charger()
    p.quitter()
    assert p.corriger("46110")["mode"] == "correction"         # Saturday's sent-back parcel, redone today
    p.pedale(JPEG); p.valider()
    _photographier(p, "B01"); p.valider()
    c = p.etat()["compteur"]
    assert (c["fait"], c["total"]) == (2, 3)                   # 46110 again, 461200; 461201 to do
    # the sack: those two, 461201 to do, and 46111 cleared this morning; only 46111 is checked yet
    assert c["transporteurs"]["GLS"] == {"fait": 3, "total": 4, "controle": 1}
    assert [x["e1"] for x in p.rapport("GLS")] == ["46110", "46111", "461200", "461201"]
    assert sum(len(s["colis"]) for s in p.pas_valides()["transporteurs"]) == c["total"] - c["fait"]
