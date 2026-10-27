"""The parcel journal (cbdoo/journal.py): what the station sends to CBDOO's sheet, and that a dead
network neither stops the packer nor loses a row. No Google: the script is a list."""

import base64
import json
import sqlite3
import urllib.request
from pathlib import Path

import pytest

from cbdoo import db
from cbdoo.journal import Journal, Refuse, poster, poster_crm
from cbdoo.poste import Poste

JPEG = bytes((0xFF, 0xD8, 0xFF))


def station(tmp_path, envoyer, deux_connexions=False):
    orders = [{"e1": "453615", "e2": "GLS", "e4": "A11",
               "lignes": [["SEED WEED", "10 g", False], ["SEED WEED", "10 g", False],
                          ["COOKIE KUSH", "3 g", True]]},
              {"e1": "453614", "e2": "Chronopost", "e4": "A12", "lignes": [["OLIVETTE AMNESIA", "6 g", False]]}]
    conn = db.connect(tmp_path / "p.db")
    # on the bench the journal has a connection of its own (journal_depuis_config)
    j = Journal(db.connect(tmp_path / "p.db") if deux_connexions else conn, tmp_path / "photos", envoyer)
    p = Poste(conn, tmp_path / "photos", source=lambda: orders, now=lambda: 1_789_000_000.0, journal=j)
    p.charger()
    return p, j


def emballer(p, bac, n):
    p.scan(bac)
    for i in range(n):
        p.coche(i)
    p.pedale(JPEG)
    return p.valider()


def test_rows_wait_out_an_outage_then_reach_the_sheet_in_packing_order(tmp_path):
    sent, reseau = [], {"ok": False}

    def envoyer(c):
        if not reseau["ok"]:
            raise OSError("pas de réseau")
        sent.append(c)

    p, j = station(tmp_path, envoyer)
    assert emballer(p, "A11", 3)["mode"] == "vert"        # the packer never waited for Google
    p.scan("A12")
    p.ne_part_pas("Produit manquant")

    assert j.envoyer_tout() == 2 and sent == []           # offline: both kept, nothing lost
    assert p.etat()["journal"] == {"attente": 2, "erreur": "OSError: pas de réseau"}
    reseau["ok"] = True
    assert j.envoyer_tout() == 0 and p.etat()["journal"] == {"attente": 0, "erreur": None}

    a, b = sent
    assert (a["ref"], a["statut"], a["bac"], a["transporteur"]) == ("453615-expedie", "Expédié", "A11", "GLS")
    assert a["produits"] == "2 × SEED WEED 10 g\n1 × 🎁 COOKIE KUSH 3 g" and a["articles"] == 3 and a["cadeau"]
    assert base64.b64decode(a["photo"]) == JPEG and a["photos_prises"] == 1
    # the bags not ticked are named (Michal, 2026-10-26: « Produit manquant » did not say which)
    assert (b["ref"], b["statut"], b["raison"], b["photo"]) == ("453614-nepart", "Ne part pas",
                                                                "Produit manquant : OLIVETTE AMNESIA 6 g", None)


def test_jays_changes_after_the_export_are_in_the_products_text(tmp_path):
    """2026-10-08: the parcel as packed, in the same "produits" text (the script is not redeployed)."""
    sent = []
    p, j = station(tmp_path, sent.append)
    p.notes_site = lambda e1s: {"453614": "Retirer 6 g OLIVETTE AMNESIA ; ajouter 4 g WHITE WIDOW V3."}
    p.relire_notes()
    emballer(p, "A12", 2)                                  # the removed line has no tick, Jay's bag has one
    j.envoyer_tout()
    assert sent[-1]["produits"] == "1 × WHITE WIDOW V3 4 g (ajouté par Jay)\nretiré par Jay : 1 × OLIVETTE AMNESIA 6 g"
    assert sent[-1]["articles"] == 1 and not sent[-1]["cadeau"]


def test_a_parcel_validated_again_is_resent_under_the_same_ref(tmp_path):
    sent = []
    p, j = station(tmp_path, sent.append)
    emballer(p, "A11", 3)
    j.envoyer_tout()
    p.pedale(JPEG)                                         # the pedal on the green screen: a new photo
    p.valider()
    assert j.envoyer_tout() == 0
    assert [c["ref"] for c in sent] == ["453615-expedie"] * 2 and sent[1]["photos_prises"] == 2


def test_the_label_photo_goes_to_the_journal_with_its_parcel_photo(tmp_path):
    """2026-10-05: the second camera's still reaches CBDOO's sheet beside the parcel photo, the one
    of the same press; a label camera that failed is said ("pas de photo"), never left blank."""
    sent = []
    p, j = station(tmp_path, sent.append)
    p.scan("A11")
    for i in range(3):
        p.coche(i)
    p.pedale(JPEG, suite_etiquette=True)
    p.pedale_etiquette(JPEG + b"ETQ")
    p.valider()
    j.envoyer_tout()
    c = sent[-1]
    assert base64.b64decode(c["photo"]) == JPEG and base64.b64decode(c["photo_etiquette"]) == JPEG + b"ETQ"
    assert c["etiquette_manque"] is False
    p.pedale(JPEG, suite_etiquette=True)                  # a retake from the green screen
    p.pedale_etiquette(b"", manque="NotReadableError")     # the label camera gave nothing
    p.valider()
    j.envoyer_tout()
    assert sent[-1]["photo_etiquette"] is None and sent[-1]["etiquette_manque"] is True


def test_the_journal_sends_the_light_copies_not_the_4k_originals(tmp_path):
    """2026-10-07: Google refusing for a while made the bench resend two 4K stills every 30 s and
    slowed both screens. Drive gets the light copy the tablet shows (~2560 px); the original stays here."""
    sent = []
    p, j = station(tmp_path, sent.append)
    p.scan("A11")
    for i in range(3):
        p.coche(i)
    p.pedale(JPEG + b"4K", JPEG + b"light", suite_etiquette=True)
    p.pedale_etiquette(JPEG + b"ETQ 4K", JPEG + b"ETQ light")
    p.valider()
    j.envoyer_tout()
    c = sent[-1]
    assert base64.b64decode(c["photo"]) == JPEG + b"light"
    assert base64.b64decode(c["photo_etiquette"]) == JPEG + b"ETQ light"


# -- 2026-10-07: the journal never dies, never hogs the database, never hammers Google ---------

class Fin(BaseException):
    """Ends Journal.run in a test: its loop catches Exception, never this."""


class Reveil:
    """Journal.reveil without the waiting: each wait() is one pass of the loop, seen by `tour`."""

    def __init__(self, tour):
        self.tour, self.attentes = tour, []

    def set(self):
        pass

    def clear(self):
        pass

    def wait(self, t=None):
        self.attentes.append(t)
        self.tour(len(self.attentes))


def test_a_photo_that_cannot_be_written_leaves_the_database_free_for_the_journal(tmp_path, monkeypatch):
    """A JPEG that could not be written (disk full, the antivirus holding it) left the pedal's INSERT
    open: the journal's next UPDATE waited on it, failed, and its thread died until a restart."""
    sent = []
    p, j = station(tmp_path, sent.append, deux_connexions=True)
    j.conn.execute("PRAGMA busy_timeout = 100")       # the bench waits 5 s; the test need not
    p.scan("A12")
    p.ne_part_pas("Produit manquant")                  # a row waiting for the journal
    p.scan("A11")
    for i in range(3):
        p.coche(i)
    ecrire = Path.write_bytes

    def disque_plein(self, data):
        if self.name.endswith(".apercu.jpg"):
            raise OSError(28, "No space left on device")
        return ecrire(self, data)

    monkeypatch.setattr(Path, "write_bytes", disque_plein)
    with pytest.raises(OSError):
        p.pedale(JPEG, JPEG + b"light")
    assert not p.conn.in_transaction                   # nothing left open by the failed press
    assert p.etat()["commande"]["photo"] is None       # and nothing half recorded
    assert j.envoyer_tout() == 0 and [c["ref"] for c in sent] == ["453614-nepart"]
    monkeypatch.undo()
    assert p.pedale(JPEG, JPEG + b"light")["commande"]["photo"] == "/photos/453615_1.apercu.jpg"
    p.valider()
    assert j.envoyer_tout() == 0 and sent[-1]["ref"] == "453615-expedie"


def _tenu(p, j, presse):
    """One press while the journal holds the database: its files are written, its rows are not."""
    p.conn.execute("PRAGMA busy_timeout = 50")        # the bench waits 5 s; the test need not
    j.conn.execute("BEGIN IMMEDIATE")
    with pytest.raises(sqlite3.OperationalError):
        presse()
    j.conn.rollback()


def test_a_retry_sent_without_a_light_copy_shows_and_sends_its_own_photo(tmp_path):
    """2026-10-07: a press whose rows failed reuses its number on the retry. When the laptop's copy
    missed its 3 s on the retry, the failed press's copy was still on disk: both screens showed it and
    Drive got it as the parcel's photo. Now a press without a copy shows and sends its original."""
    sent = []
    p, j = station(tmp_path, sent.append, deux_connexions=True)
    p.scan("A11")
    for i in range(3):
        p.coche(i)
    _tenu(p, j, lambda: p.pedale(JPEG + b"1", JPEG + b"1 light", etiquette=JPEG + b"E1",
                                 etiquette_apercu=JPEG + b"E1 light"))
    cmd = p.pedale(JPEG + b"2", etiquette=JPEG + b"E2")["commande"]   # the retry, no copies
    assert (cmd["photo"], cmd["photo_etiquette"]) == ("/photos/453615_1.jpg", "/photos/453615_1_etiquette.jpg")
    p.valider()
    assert j.envoyer_tout() == 0
    assert base64.b64decode(sent[-1]["photo"]) == JPEG + b"2"
    assert base64.b64decode(sent[-1]["photo_etiquette"]) == JPEG + b"E2"


def test_a_label_press_retried_without_a_light_copy_shows_and_sends_its_own_photo(tmp_path):
    sent = []
    p, j = station(tmp_path, sent.append, deux_connexions=True)
    p.scan("A11")
    for i in range(3):
        p.coche(i)
    p.pedale(JPEG, JPEG + b"light", suite_etiquette=True)
    _tenu(p, j, lambda: p.pedale_etiquette(JPEG + b"E1", JPEG + b"E1 light"))
    assert p.pedale_etiquette(JPEG + b"E2")["commande"]["photo_etiquette"] == "/photos/453615_1_etiquette.jpg"
    p.valider()
    assert j.envoyer_tout() == 0 and base64.b64decode(sent[-1]["photo_etiquette"]) == JPEG + b"E2"


def test_a_big_journal_post_gets_the_time_a_slow_uplink_needs(monkeypatch):
    """2026-10-07: the timeout caps the whole send of one POST. Two ~2560 px copies over the shop's
    uplink, shared with Catherine's 4K pulls, took over 60 s: counted as a failure, resent whole, every
    later parcel waiting behind it. Now 40 KB/s at the least, never under 60 s, the same body."""
    vus = []

    class Reponse:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"ok": true}'

    def urlopen(req, timeout):
        vus.append((json.loads(req.data), timeout))
        return Reponse()

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    envoyer = poster("https://script.invalid/exec", "secret")   # never reached: urlopen is the list
    envoyer({"ref": "453615-expedie", "photo": None})
    envoyer({"ref": "453615-expedie", "photo": "A" * 4_000_000})
    (_, petit), (gros, grand) = vus
    assert petit == 60 and grand >= 4_000_000 / 40_000 + 30
    assert gros == {"ref": "453615-expedie", "photo": "A" * 4_000_000, "jeton": "secret"}


def test_the_journal_thread_survives_a_locked_database_and_a_refusing_google(tmp_path):
    """Writing Google's refusal, or "sent", found the database locked: the error escaped Journal.run
    and the thread died, no row reached the sheet until a restart. Now it is rolled back, said on
    the footer, and the next pass sends the row."""
    sent, google = [], {"ok": False}

    def envoyer(c):
        if not google["ok"]:
            raise RuntimeError("Google 404")
        sent.append(c["ref"])

    p, j = station(tmp_path, envoyer, deux_connexions=True)
    j.conn.execute("PRAGMA busy_timeout = 50")
    p.scan("A12")
    p.ne_part_pas("Produit manquant")
    autre = db.connect(tmp_path / "p.db")
    autre.execute("BEGIN IMMEDIATE")                   # another writer holds the database
    vus = []

    def tour(n):
        vus.append((j.statut(), j.conn.in_transaction))
        if n == 1:      # Google refused, then writing its error found the database locked
            google["ok"] = True
        elif n == 2:    # Google took the row, then writing "sent" found the database locked
            autre.rollback()
        else:
            raise Fin

    j.reveil = Reveil(tour)
    with pytest.raises(Fin):
        j.run()
    verrou = {"attente": 1, "erreur": "OperationalError: database is locked"}
    assert j.reveil.attentes == [30.0, 30.0, None]
    assert vus == [(verrou, False), (verrou, False), ({"attente": 0, "erreur": None}, False)]
    assert sent == ["453614-nepart"] * 2               # sent again: harmless, the ref updates its row


def test_the_journal_waits_longer_while_google_refuses_and_starts_again_after_a_success(tmp_path):
    """Google refusing for hours had the bench resend every 30 s. Now 30 s, 60, 120, 240, then 5 min
    at most; one row through and the next failure waits 30 s again."""
    google = {"ok": False}

    def envoyer(c):
        if not google["ok"]:
            raise RuntimeError("Google 404")

    p, j = station(tmp_path, envoyer)
    p.scan("A12")
    p.ne_part_pas("Produit manquant")

    def tour(n):
        if n == 6:
            google["ok"] = True        # Google is back: the row goes, the thread waits for the next
        elif n == 7:
            google["ok"] = False       # and refuses the next parcel
            emballer(p, "A11", 3)
        elif n == 8:
            raise Fin

    j.reveil = Reveil(tour)
    with pytest.raises(Fin):
        j.run()
    assert j.reveil.attentes == [30, 60, 120, 240, 300, 300, None, 30]


def test_a_new_parcel_does_not_cut_short_the_pause_of_a_failing_row(tmp_path):
    """Every parcel packed woke the thread, which at once resent the row Google had just refused,
    both photos with it. With nothing failing, a parcel still goes at once."""
    google = {"ok": True}

    def envoyer(c):
        if not google["ok"]:
            raise RuntimeError("Google 404")

    p, j = station(tmp_path, envoyer)
    p.scan("A12")
    p.ne_part_pas("Produit manquant")
    assert j.reveil.is_set()                           # nothing failing: the row goes now
    j.reveil.clear()
    google["ok"] = False
    assert j.envoyer_tout() == 1                       # Google refuses it
    emballer(p, "A11", 3)
    assert not j.reveil.is_set()                       # the new parcel waits for the pause
    google["ok"] = True
    assert j.envoyer_tout() == 0
    p.pedale(JPEG)                                     # a retake once all is through
    p.valider()
    assert j.reveil.is_set()


@pytest.mark.parametrize("pendant", [False, True], ids=["between-two-tries", "during-the-send"])
def test_a_failing_row_deleted_with_test_du_poste_leaves_the_journal_awake(tmp_path, pendant):
    """2026-10-07 review: « Test du poste » deleting the row Google kept refusing left the failure
    count up, so the thread waited for a parcel that never woke it: every later parcel stayed on
    the laptop until a restart. Deleted between two tries, or while its failing send was out."""
    sent, google = [], {"ok": False}
    p = None

    def envoyer(c):
        if not google["ok"]:
            if pendant:
                p.supprimer("453614")
            raise RuntimeError("Google 404")
        sent.append(c["ref"])

    p, j = station(tmp_path, envoyer)
    p.scan("A12")
    p.ne_part_pas("Produit manquant")                  # the test parcel Google refuses
    assert j.envoyer_tout() == (0 if pendant else 1)
    if not pendant:
        p.supprimer("453614")
        assert j.envoyer_tout() == 0                   # the pause is over: nothing left to send
    google["ok"] = True
    j.reveil.clear()
    emballer(p, "A11", 3)
    assert j.reveil.is_set()                           # the next real parcel wakes the thread
    assert j.envoyer_tout() == 0 and sent == ["453615-expedie"]


class LogPlein:
    """station.log on a full disk: run_station.py points sys.stdout at it."""

    def write(self, s):
        raise OSError(28, "No space left on device")

    def flush(self):
        raise OSError(28, "No space left on device")


def test_the_journal_thread_survives_a_station_log_it_cannot_write(tmp_path, monkeypatch):
    """2026-10-07 review: the thread's error line itself raised on a full disk, out of the except
    branch, and the thread died anyway. The line is skipped; the footer still says the error."""
    _, j = station(tmp_path, lambda c: None)

    def base_pleine():
        raise sqlite3.OperationalError("database or disk is full")

    monkeypatch.setattr(j, "envoyer_tout", base_pleine)
    monkeypatch.setattr("sys.stdout", LogPlein())
    vus = []

    def tour(n):
        vus.append(j.statut()["erreur"])
        if n == 2:
            raise Fin

    j.reveil = Reveil(tour)
    with pytest.raises(Fin):
        j.run()
    assert j.reveil.attentes == [30.0, 30.0]           # two passes: the thread lived through both
    assert vus == ["OperationalError: database or disk is full"] * 2


def test_a_writer_waits_5_s_at_most_and_the_screens_read_meanwhile(tmp_path):
    """db.connect: longer and a stuck writer would freeze both screens, since the bench and the
    journal wait under the locks etat() takes. WAL lets every reader through a writer."""
    conn = db.connect(tmp_path / "x.db")
    assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_the_crm_queue_drops_an_export_the_crm_refuses_and_sends_the_next(tmp_path):
    """2026-10-20, label exports for the CRM: the parcels' queue with its own table. A 400 never holds back
    the exports behind it; a CRM that is down keeps them all, in order."""
    sent, panne = [], {"on": True}

    def envoyer(c):
        if c["ref"] == "export 1":
            raise Refuse("HTTP 400 bac")
        if panne["on"]:
            raise OSError("CRM redémarre")
        sent.append(c["ref"])

    conn = db.connect(tmp_path / "p.db")
    j = Journal(conn, tmp_path / "photos", envoyer, table="poste_crm")
    for ref in ("export 1", "export 2", "annulation 2"):
        j.noter({"ref": ref})
    assert j.envoyer_tout() == 2 and sent == []           # 1 dropped, 2 and its cancel wait for the CRM
    panne["on"] = False
    assert j.envoyer_tout() == 0 and sent == ["export 2", "annulation 2"]
    assert conn.execute("SELECT erreur FROM poste_crm WHERE ref='export 1'").fetchone()[0] == "refusé : HTTP 400 bac"
    assert not conn.execute("SELECT name FROM sqlite_master WHERE name='poste_journal'").fetchone()


def test_the_crm_post_carries_the_key_in_its_header_and_never_the_queue_ref(monkeypatch):
    import io
    import urllib.error
    vus, codes = [], [None, (400, b'{"ok": false, "erreur": "id"}'), (404, b"404 page not found"),
                       (400, b"<html>proxy</html>"), (401, b'{"erreur": "non autorise"}')]

    class Reponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(req, timeout):
        vus.append((req.get_header("X-crm-secret"), json.loads(req.data)))
        code = codes.pop(0)
        if code:
            raise urllib.error.HTTPError(req.full_url, code[0], "non", {}, io.BytesIO(code[1]))
        return Reponse(b'{"ok": true, "lignes": 1}')

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    envoyer = poster_crm("https://crm.invalid/api/expedition/exports", "cle")
    c = {"ref": "export 2026-10-20 09:31:07", "id": "2026-10-20 09:31:07", "type": "export",
         "commandes": [{"commande": "458679", "bac": "C41"}]}
    envoyer(c)
    assert vus[0] == ("cle", {k: v for k, v in c.items() if k != "ref"})
    with pytest.raises(Refuse):                           # the CRM's own 400: never taken, dropped
        envoyer(c)
    # kept and retried: Traefik's 404 while the CRM restarts, a 400 that is not the CRM's, a wrong key
    for _ in range(3):
        with pytest.raises(urllib.error.HTTPError):
            envoyer(c)

