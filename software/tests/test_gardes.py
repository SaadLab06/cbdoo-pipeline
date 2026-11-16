"""The guards against the team's own slips (Saad, 2026-11-16, PLAN_2026-11-16_gardes.md): « Vérifier les
appareils » left open under the bench, the bench not reopened after a camera change, nobody knowing which switch
is on, and then « l'appli est cassée ». One section per guard; each test fails if its guard breaks.

No camera, no scanner, no Chrome: the bench window is a socket that says "banc", the test page one that says
"test", the clock a number.
"""

import json
import threading
import time

import pytest

from cbdoo import db, douchette
from cbdoo.poste import Poste

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from cbdoo import api, distant  # noqa: E402

DAY = 86400


class Clock:
    def __init__(self, t=1_789_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def order(e1, e4, lignes, e2="GLS"):
    return {"e1": e1, "e2": e2, "e4": e4, "lignes": [[n, v, False] for n, v in lignes]}


SHEET = [order("453615", "A11", [("SEED WEED", "10 g")]), order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")])]


def attendre(ws, topic):
    """The next message of `topic` on a socket, past the "poste" pushes every socket gets."""
    for _ in range(100):
        m = ws.receive_json()
        if m.get("topic") == topic:
            return m
    raise AssertionError(f"no {topic!r}")


def jusqu_au_pong(ws) -> list[str]:
    """Every topic that reached the socket before the answer to a ping sent now."""
    ws.send_text("ping")
    vus = []
    while True:
        m = ws.receive_json()
        if m.get("topic") == "pong":
            return vus
        vus.append(m.get("topic"))


def bientot(cond, s=3.0) -> bool:
    fin = time.time() + s
    while time.time() < fin:
        if cond():
            return True
        time.sleep(0.02)
    return cond()


#: the Origin a page of this station sends (http://localhost:8000/devices, /poste?appareils=1): "test" and "banc"
#: are taken only with it, from 127.0.0.1 (review M3)
ORIGINE = {"origin": "http://localhost:8000"}


def prise(c, origine=ORIGINE):
    """A socket on /ws as the laptop's own Chrome opens it."""
    return c.websocket_connect("/ws", headers=origine)


def journal(c) -> list[str]:
    return c.get("/poste/appareils/journal?n=50").json()["lignes"]


@pytest.fixture
def station(tmp_path, monkeypatch):
    """The real api over HTTP, its Poste built as api._poste builds it, minus the morning check (its own tests)."""
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    monkeypatch.setattr(api, "line", LineService(Config(db_path=str(tmp_path / "api.db"),
                                                        photos_dir=str(tmp_path / "photos"), dry_run=True),
                                                 printer=lambda z: None, motion=FakeGantry()))
    clock = Clock(time.time())
    p = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos", source=lambda: SHEET, now=clock,
              options=api._options, fenetre=lambda: bool(api._bancs), noter=api.journal_appareils)
    p.charger()
    monkeypatch.setattr(api, "poste", p)
    monkeypatch.setattr(api, "GRACE_TEST_S", 0.05)
    monkeypatch.setattr(douchette, "port_lu", None)
    try:
        # this laptop's own Chrome: the test page's lease is only taken from 127.0.0.1
        with TestClient(api.app, client=("127.0.0.1", 50000)) as c:
            yield c, p, clock
    finally:
        time.sleep(api.GRACE_TEST_S + 0.1)   # a closed test page's timer (_test_moins) never fires into the next test
        api._tests.clear()
        api._bancs.clear()


# -- guard 1: one owner for the devices, the test page pauses the bench ------------------------------------

def test_the_test_page_pauses_the_bench_for_as_long_as_its_socket_lives(station):
    c, p, _ = station
    with prise(c) as test:
        test.send_text("test")
        jusqu_au_pong(test)
        e = c.get("/poste/etat").json()
        assert e["test_ouvert"] == p._hm() and api._tests
        assert any("« Vérifier les appareils » ouvert sur le portable" in l for l in journal(c))
    assert bientot(lambda: p.test_ouvert is None), "the window closed, the bench takes its devices back"
    assert c.get("/poste/etat").json()["test_ouvert"] is None
    assert any(l.endswith("fermé après 0 s : le poste reprend les appareils") for l in journal(c))


def test_a_reload_of_the_test_page_is_no_end_of_the_test(station, monkeypatch):
    """A camera chosen on the page reloads it: the bench window must not reload and grab the cameras between."""
    c, p, _ = station
    monkeypatch.setattr(api, "GRACE_TEST_S", 0.5)
    with prise(c) as test:
        test.send_text("test")
        jusqu_au_pong(test)
    with prise(c) as test:
        test.send_text("test")
        jusqu_au_pong(test)
        time.sleep(0.8)
        assert p.test_ouvert is not None
    lignes = journal(c)
    assert sum("ouvert sur le portable" in l for l in lignes) == 1 and not any("fermé après" in l for l in lignes)


def test_only_this_laptop_can_pause_the_bench(station):
    """The tablet's socket, and Catherine's through the outside door (her tunnel reaches 8001 from 127.0.0.1)."""
    c, p, _ = station
    with prise(TestClient(api.app)) as tablette:   # "testclient", not 127.0.0.1, even with our Origin
        tablette.send_text("test")
        jusqu_au_pong(tablette)
    porte = TestClient(distant.Porte(api.app, "cle"), base_url="http://127.0.0.1:8001", client=("127.0.0.1", 50001))
    with porte.websocket_connect("/ws?k=cle", headers=ORIGINE) as dehors:
        dehors.send_text("test")
        jusqu_au_pong(dehors)
        assert p.test_ouvert is None and not api._tests
    with prise(c) as test:
        test.send_text("test")
        jusqu_au_pong(test)
        assert p.test_ouvert is not None


def test_a_foreign_page_or_the_outside_door_can_neither_pause_the_bench_nor_pass_for_its_window(station):
    """Review M2, M3: any site open in the laptop's Chrome reaches ws://localhost:8000 from 127.0.0.1 (browsers
    apply no CORS to sockets), and Catherine's door does too through the tunnel."""
    c, p, _ = station
    for origine in ({"origin": "https://exemple.com"}, {"origin": "http://localhost.exemple.com:8000"}, {}):
        with prise(c, origine) as autre:
            autre.send_text("test")
            autre.send_text("banc")
            jusqu_au_pong(autre)
            assert p.test_ouvert is None and not api._tests and not api._bancs, origine
    porte = TestClient(distant.Porte(api.app, "cle"), base_url="http://127.0.0.1:8001", client=("127.0.0.1", 50001))
    with porte.websocket_connect("/ws?k=cle", headers=ORIGINE) as dehors:
        dehors.send_text("banc")
        jusqu_au_pong(dehors)
        assert not api._bancs and c.get("/poste/etat").json()["appareils"]["fenetre"] is False
        assert c.post("/poste/appareils/reparer", json={}).json() == {"ok": False}, "no window: said, never lost"
    for origine in ("http://127.0.0.1:8767", "http://[::1]:8000"):   # any port: the smoke and the tests use theirs
        with prise(c, {"origin": origine}) as banc:
            banc.send_text("banc")
            jusqu_au_pong(banc)
            assert api._bancs


def test_the_bench_screens_close_the_test_page(station):
    c, p, _ = station
    with prise(c) as test:
        test.send_text("test")
        jusqu_au_pong(test)
        assert c.post("/poste/test/fermer", json={"qui": "tablette"}).json() == {"ok": True}
        assert attendre(test, "fermer_test") == {"topic": "fermer_test"}
    assert any("« Fermer le test et reprendre le poste » touché sur la tablette" in l for l in journal(c))
    assert bientot(lambda: p.test_ouvert is None)


# -- guard 2: scans and pedal go to the test page while it is open ------------------------------------------

def test_while_the_test_page_is_open_a_scan_or_the_pedal_never_reaches_the_bench(station):
    c, p, _ = station
    with prise(c) as banc, prise(c) as test:
        banc.send_text("banc")
        jusqu_au_pong(banc)
        test.send_text("test")
        jusqu_au_pong(test)
        assert c.post("/poste/scan", json={"code": "A11"}).json() == {"ok": True, "test": True}
        assert attendre(test, "test_scan") == {"topic": "test_scan", "code": "A11", "mode": "clavier"}
        api._scan("A12", fond=True)   # the COM scanner's reader
        assert attendre(test, "test_scan")["mode"] == "COM"
        assert p.cur is None and c.get("/poste/etat").json()["mode"] == "scan", "no bin opened"
        api._appui_pedale()
        assert attendre(test, "test_pedale") == {"topic": "test_pedale"}
        assert "pedale" not in jusqu_au_pong(banc), "the bench window took no photo"
        lignes = journal(c)
        assert any(l.endswith("scan pendant le test : A11 (montré au test, aucun bac ouvert)") for l in lignes)
        assert any("pédale pendant le test" in l for l in lignes)
    assert bientot(lambda: p.test_ouvert is None)
    assert c.post("/poste/scan", json={"code": "A11"}).json()["mode"] == "ouverte"   # the test over: the bench again


def test_the_check_page_shows_what_the_station_caught_for_it():
    src = (api.WEB / "devices.html").read_text(encoding="utf-8")
    for texte in ['ws.send("test")', '"fermer_test"', '"test_scan"', '"test_pedale"', "window.close()",
                  "Le poste a repris les appareils : fermez cette fenêtre",
                  "Le poste d'expédition est en pause tant que cette page est ouverte",
                  "Fermer et reprendre le poste", "(mode USB COM : marche même fenêtre du poste derrière)",
                  "Pédale reçue (F13, captée par le poste même fenêtre derrière)"]:
        assert texte in src, f"devices.html lost {texte!r}"


# -- guard 3: the status bar ---------------------------------------------------------------------------------

def test_the_status_bar_says_every_device_in_one_block(station, monkeypatch):
    c, p, _ = station
    a = c.get("/poste/etat").json()["appareils"]
    assert set(a) == {"fenetre", "douchette", "cam1", "cam2", "qr", "au_scan", "pedale"}
    assert a["fenetre"] is False and a["douchette"] == {"etat": "clavier", "texte": "mode clavier"}
    assert a["cam1"]["etat"] == a["cam2"]["etat"] == "inconnue" and a["pedale"] == {"vu": None}
    assert a["qr"] == {"on": False, "modifie": None} and a["au_scan"] == {"on": False, "modifie": None}
    monkeypatch.setattr(douchette, "port_lu", "COM4")
    with prise(c) as banc:
        banc.send_text("banc")
        jusqu_au_pong(banc)
        api._appui_pedale()
        a = c.get("/poste/etat").json()["appareils"]
        assert a["fenetre"] is True and a["douchette"] == {"etat": "ok", "texte": "COM4"}
        assert a["pedale"] == {"vu": p._hm()}
    assert c.get("/poste/etat").json()["appareils"]["fenetre"] is False
    lignes = journal(c)
    assert any("fenêtre du poste ouverte sur le portable" in l for l in lignes)
    assert any("fenêtre du poste fermée sur le portable" in l for l in lignes)


def test_a_change_is_said_as_its_time_today_or_its_day_before(tmp_path):
    clock = Clock(1_789_000_000.0)
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=clock)
    jour = p._jour()
    assert p._quand(f"{jour} 14:32") == "14:32"
    assert p._quand("2026-09-08 07:05") == "08/09"
    assert p._quand(None) is None and p._quand("") is None


# -- guard 4: the device journal ------------------------------------------------------------------------------

def test_the_device_journal_is_dated_newest_first_and_bounded(station, monkeypatch):
    c, _, _ = station
    monkeypatch.setattr(api, "JOURNAL_MAX", 6)
    monkeypatch.setattr(api, "JOURNAL_GARDE", 4)
    for i in range(7):
        api.journal_appareils(f"ligne {i}")
    lignes = c.get("/poste/appareils/journal?n=10").json()["lignes"]
    assert [l[20:] for l in lignes] == ["ligne 6", "ligne 5", "ligne 4", "ligne 3"]   # 7 > 6: the last 4 kept
    assert lignes[0][:4].isdigit() and lignes[0][10] == " "   # "2026-11-16 14:32:05 ligne 6"
    assert api._journal_appareils_path() == api._options_path().parent / "appareils_journal.txt"
    assert len(c.get("/poste/appareils/journal?n=2").json()["lignes"]) == 2
    assert not distant.pour_controle("/poste/appareils/journal")   # never the outside door


def test_a_journal_that_cannot_be_written_never_stops_anything(monkeypatch, tmp_path):
    (tmp_path / "bloque").write_text("un fichier, pas un dossier")
    monkeypatch.setattr(api, "_options_path", lambda: tmp_path / "bloque" / "poste_options.json")
    api.journal_appareils("rien ne casse")


def test_the_check_page_shows_the_journal():
    src = (api.WEB / "devices.html").read_text(encoding="utf-8")
    assert "Journal des appareils" in src and "/poste/appareils/journal?n=100" in src


# -- guard 5: a camera down stops the bench -------------------------------------------------------------------

def test_each_camera_fall_and_return_is_said_once_with_why_and_how_long(tmp_path):
    clock, dits, pousses = Clock(), [], []
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=clock, noter=dits.append,
              publish=pousses.append)
    p.signaler({"cam1": {"etat": "ok", "texte": "UGREEN 4K", "nom": "UGREEN 4K"}})
    assert p.etat()["appareils"]["cam1"]["etat"] == "ok" and dits == []
    n = len(pousses)
    p.signaler({"cam1": {"etat": "ok", "texte": "UGREEN 4K", "nom": "UGREEN 4K"}})
    assert len(pousses) == n, "the 30 s report that changes nothing is not pushed"
    p.signaler({"cam1": {"etat": "bloquee", "texte": "caméra débranchée", "nom": "UGREEN 4K"}})
    assert len(pousses) == n + 1 and p.etat()["appareils"]["cam1"] == {"etat": "bloquee", "texte": "caméra débranchée",
                                                                       "modifie": None}
    clock.t += 30
    p.signaler({"cam1": {"etat": "bloquee", "texte": "caméra débranchée", "nom": "UGREEN 4K"}})
    clock.t += 100
    p.signaler({"cam1": {"etat": "ok", "texte": "UGREEN 4K", "nom": "UGREEN 4K",
                         "rebranchee": "caméra du colis retrouvée sur un autre port USB"}})
    assert dits == ["caméra du colis bloquée : caméra débranchée", "caméra du colis revenue après 2 min 10 s",
                    "caméra du colis retrouvée sur un autre port USB"]
    p.signaler({"cam2": {"etat": "bloquee", "texte": "NotReadableError", "nom": "UGREEN 4K"}})
    p.signaler({"cam2": {"etat": "aucune", "texte": "ignorée à 14:32 (« Continuer sans la caméra de l'étiquette »)",
                         "nom": "UGREEN 4K"}})
    assert dits[-1] == "caméra de l'étiquette : ignorée à 14:32 (« Continuer sans la caméra de l'étiquette »)"
    clock.t += 91
    assert p.etat()["appareils"]["cam1"]["etat"] == "inconnue", "no report for 90 s: not an old ok"


def test_the_bench_window_reports_its_cameras_and_the_tablet_asks_it_to_repair(station):
    c, p, _ = station
    rapport = {"cam1": {"etat": "bloquee", "texte": "caméra du colis débranchée", "nom": "UGREEN 4K"},
               "cam2": {"etat": "ok", "texte": "en marche", "nom": "UGREEN 4K"}}
    assert c.post("/poste/appareils", json=rapport).json() == {"ok": True}
    a = c.get("/poste/etat").json()["appareils"]
    assert a["cam1"]["etat"] == "bloquee" and a["cam2"]["etat"] == "ok"
    assert any(l.endswith("caméra du colis bloquée : caméra du colis débranchée") for l in journal(c))
    assert c.post("/poste/appareils", json={"cam1": {"etat": "aucune"}}).status_code == 422   # never for camera 1
    assert c.post("/poste/appareils/reparer", json={}).json() == {"ok": False}   # no window: said, not lost
    assert "fenêtre du poste est fermée" in c.get("/poste/etat").json()["flash"]["texte"]
    with prise(c) as banc:
        banc.send_text("banc")
        jusqu_au_pong(banc)
        assert c.post("/poste/appareils/reparer", json={"qui": "tablette"}).json() == {"ok": True}
        assert attendre(banc, "reparer") == {"topic": "reparer"}
        c.post("/poste/appareils/reparer", json={"sans_etiquette": True})
        assert attendre(banc, "reparer") == {"topic": "reparer", "sans_etiquette": True}
    assert any("« Continuer sans la caméra de l'étiquette » touché sur la tablette" in l for l in journal(c))


# -- guard 6: switch changes leave a trace --------------------------------------------------------------------

def test_a_switch_keeps_when_it_really_changed_and_the_journal_says_from_what(station):
    c, p, _ = station
    chemin = api._options_path()
    chemin.write_text(json.dumps({"modifie": {"au_scan": "2026-11-15 09:00"}}), encoding="utf-8")
    r = c.post("/poste/options", json={"camera_qr": True}).json()
    assert r["camera_qr"] is True and r["modifie"]["au_scan"] == "2026-11-15 09:00"
    assert r["modifie"]["camera_qr"][:10] == time.strftime("%Y-%m-%d")
    o = json.loads(chemin.read_text(encoding="utf-8"))
    o["modifie"]["camera_qr"] = "2026-11-14 08:00"
    chemin.write_text(json.dumps(o), encoding="utf-8")
    assert c.post("/poste/options", json={"camera_qr": True}).json()["modifie"]["camera_qr"] == "2026-11-14 08:00"
    assert c.post("/poste/options", json={"matin_qr": True}).json()["matin_qr"] is True
    lignes = journal(c)
    assert sum(l.endswith("Lecture QR : non -> oui") for l in lignes) == 1, "the same value again is no change"
    assert any(l.endswith("Contrôle du matin : lecture d'un QR : non -> oui") for l in lignes)
    assert c.get("/poste/etat").json()["appareils"]["qr"]["on"] is True


def test_a_camera_chosen_on_the_check_page_leaves_its_time_and_its_names(station):
    c, p, _ = station
    c.post("/poste/appareils", json={"cam1": {"etat": "ok", "texte": "en marche", "nom": "UGREEN 4K"}})
    assert c.post("/poste/appareils/choix", json={"cam": 1, "nom": "HD Webcam"}).json() == {"ok": True}
    assert c.post("/poste/appareils/choix", json={"cam": 2, "nom": ""}).json() == {"ok": True}
    m = api._options()["modifie"]
    assert m["cam1"][:10] == m["cam2"][:10] == time.strftime("%Y-%m-%d")
    assert c.get("/poste/etat").json()["appareils"]["cam1"]["modifie"] is not None
    lignes = journal(c)
    assert any(l.endswith("caméra du colis changée sur « Vérifier les appareils » : UGREEN 4K -> HD Webcam")
               for l in lignes)
    assert any(l.endswith("caméra de l'étiquette changée sur « Vérifier les appareils » : ? -> aucune") for l in lignes)
    src = (api.WEB / "devices.html").read_text(encoding="utf-8")
    assert '"cbdoo.camera_nom"' in src and '"cbdoo.camera_etiquette_nom"' in src and "/poste/appareils/choix" in src
    assert 'id="opt-matin_qr"' in src and "Contrôle du matin : lecture d'un QR par la caméra" in src


@pytest.mark.parametrize("chemin, corps", [
    ("/poste/test/fermer", {"qui": "tablette"}),
    ("/poste/appareils", {"cam1": {"etat": "ok"}}),
    ("/poste/appareils/reparer", {}),
    ("/poste/appareils/choix", {"cam": 1, "nom": "X"}),
    ("/poste/matin/etape", {"cle": "pedale", "ok": True}),
    ("/poste/matin/passer", {}),
])
def test_every_guard_post_is_json_only_and_never_through_the_outside_door(station, chemin, corps):
    c, _, _ = station
    assert c.post(chemin, content=json.dumps(corps).encode()).status_code == 415   # no JSON header: another site
    assert not distant.pour_controle(chemin)


# -- guard 7: the morning check -------------------------------------------------------------------------------

JPEG = bytes((0xFF, 0xD8, 0xFF))


@pytest.fixture
def matin(tmp_path, monkeypatch):
    clock, dits, reglages = Clock(), [], {}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: SHEET, now=clock,
              matin=lambda: True, options=lambda: reglages, noter=dits.append,
              matin_fini=lambda jour: reglages.update(matin_fait=jour))
    p.charger()
    monkeypatch.setattr(douchette, "port_lu", None)
    return p, clock, dits, reglages


def test_no_morning_check_unless_the_station_asks_for_one(tmp_path):
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: SHEET, now=Clock())
    p.charger()
    assert p.etat()["matin"] is None and p.scan("A11")["mode"] == "ouverte"


def test_the_morning_check_takes_the_scans_and_ends_when_every_step_passed(matin, monkeypatch):
    p, clock, dits, reglages = matin
    m = p.etat()["matin"]
    assert m["jour"] == p._jour() and m["debut"] == p._hm()
    assert m["etapes"] == {"scan": None, "pedale": False, "cam1": False, "cam2": False, "qr": None}
    e = p.scan("A11")
    assert e["mode"] == "scan" and p.cur is None, "the check's scan never opens the bin"
    assert e["matin"]["etapes"]["scan"] == "clavier"
    monkeypatch.setattr(douchette, "port_lu", "COM4")
    assert p.scan("A11", fond=True)["matin"]["etapes"]["scan"] == "COM4"
    p.signaler({"cam2": {"etat": "aucune", "texte": "aucune caméra de l'étiquette choisie", "nom": ""}})
    assert p.etat()["matin"]["etapes"]["cam2"] is None, "no label camera: no step for it"
    e = p.matin_etape("cam1", False, "Caméra du colis : image noire")
    assert e["flash"]["texte"] == "Caméra du colis : image noire" and e["matin"]["etapes"]["cam1"] is False
    clock.t += 12
    p.matin_etape("pedale", True)
    e = p.matin_etape("cam1", True)
    assert e["matin"] is None and reglages["matin_fait"] == p._jour()
    assert dits == ["contrôle du matin OK en 12 s (douchette COM4, pédale, caméra colis)"]
    assert p.scan("A11")["mode"] == "ouverte", "done: the scans open bins again"
    p.quitter()
    clock.t += DAY
    assert p.etat()["matin"] is not None, "once a day"


def test_passer_says_what_was_missing(matin):
    p, clock, dits, reglages = matin
    p.scan("A11")
    e = p.matin_passer()
    assert e["matin"] is None and reglages["matin_fait"] == p._jour()
    assert dits == ["contrôle du matin passé (« Passer »), manquait : pédale, caméra colis, caméra étiquette"]
    assert p.scan("A11")["mode"] == "ouverte"


def test_a_restart_the_same_day_never_asks_the_check_again(tmp_path):
    """Review S1: done at 08:10, the station restarted at 14:00 (a Setup, the cure ladder): the first bin scanned
    after it opened nothing, taken by a new check."""
    clock, reglages = Clock(), {}

    def demarrer():
        p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: SHEET, now=clock,
                  matin=lambda: True, options=lambda: reglages,
                  matin_fini=lambda jour: reglages.update(matin_fait=jour))
        p.charger()
        return p

    p = demarrer()
    assert p.etat()["matin"] is not None
    p.matin_passer()
    clock.t += 6 * 3600
    p = demarrer()
    assert p.etat()["matin"] is None and p.scan("A11")["mode"] == "ouverte"
    p.quitter()
    clock.t += DAY
    assert p.etat()["matin"] is not None, "the next day it is asked"


def test_the_station_keeps_the_day_the_check_ended_beside_its_switches(station):
    c, p, clock = station
    p.matin_voulu, p.matin_fini, p._matin_jour = (lambda: True), api._matin_fini, None
    assert c.post("/poste/matin/passer", json={}).json()["matin"] is None
    assert api._options()["matin_fait"] == p._jour()
    c.post("/poste/options", json={"camera_qr": True})              # a switch saved later carries it
    assert api._options()["matin_fait"] == p._jour()
    apres = Poste(db.connect(api.line.cfg.db_path), api.line.cfg.photos_dir, now=clock, matin=lambda: True,
                  options=api._options)
    assert apres.etat()["matin"] is None, "restarted the same day: not asked again"


def test_the_qr_step_only_with_its_switch_and_any_code_read_passes_it(matin):
    p, clock, dits, reglages = matin
    assert p.etat()["matin"]["etapes"]["qr"] is None
    reglages["matin_qr"] = True
    assert p.etat()["matin"]["etapes"]["qr"] is False
    p.camera({"commandes": {}, "etrangers": []})
    assert p.etat()["matin"]["etapes"]["qr"] is False
    p.camera({"commandes": {}, "etrangers": ["HELLO"]})
    assert p.etat()["matin"]["etapes"]["qr"] is True
    reglages["matin_qr"] = False
    assert p.etat()["matin"]["etapes"]["qr"] is True, "passed stays passed"


def test_a_bin_the_station_opens_itself_is_never_taken_by_the_check(matin):
    """Review S2: the check pending, « Passer au bac X ? » answered (Oui, or « Ne part pas » from it), or a COM
    scan's reading come in: the station opens X itself, and that is no scan of the scanner's."""
    p, clock, dits, _ = matin
    assert p.scan("A11", interne=True)["commande"]["e1"] == "453615"     # a parcel open under the check
    assert p.scan("A12")["bascule"] == "A12", "a parcel open keeps its scans"
    e = p.basculer(True)
    assert p.cur == "453614" and e["matin"]["etapes"]["scan"] is None
    assert p.scan("A11")["bascule"] == "A11"
    e = p.ne_part_pas("Autre")
    assert p.cur == "453615" and e["matin"]["etapes"]["scan"] is None
    p.quitter()
    p._relire_puis_scanner("A12", "")                                   # set aside today: its bin takes it back
    assert p.cur == "453614" and p.etat()["matin"]["etapes"]["scan"] is None
    p.quitter()
    assert p.scan("A11")["matin"]["etapes"]["scan"] == "clavier", "a scanner's code on the scan screen: the check's"


def test_yesterdays_green_screen_closes_when_the_check_is_made(tmp_path):
    """Review S2: left overnight on the last parcel's green screen, the check stayed hidden behind it and popped up
    mid-morning at the first « Retour au scan », taking the next bin."""
    clock, voulu = Clock(), [False]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: SHEET, now=clock,
              matin=lambda: voulu[0])
    p.charger()
    p.scan("A11")
    p.coche(0)
    p.pedale(JPEG)
    assert p.valider()["mode"] == "vert"
    voulu[0] = True
    clock.t += DAY
    e = p.etat()
    assert e["matin"] is not None and e["mode"] == "scan" and p.cur is None


def test_a_late_label_camera_step_never_makes_a_step_nobody_can_tick(matin):
    """Review M1: no label camera (cam2 None), a "cam2" step from the window raced the "aucune" report."""
    p, clock, dits, _ = matin
    p.signaler({"cam2": {"etat": "aucune", "texte": "aucune caméra de l'étiquette choisie", "nom": ""}})
    e = p.matin_etape("cam2", False, "Caméra de l'étiquette : image noire")
    assert e["matin"]["etapes"]["cam2"] is None and e["flash"] is None


def test_over_http_the_steps_and_passer_answer_the_state(station):
    c, p, _ = station
    p.matin_voulu, p._matin_jour = (lambda: True), None
    assert c.get("/poste/etat").json()["matin"]["etapes"]["scan"] is None
    assert c.post("/poste/scan", json={"code": "A11"}).json()["matin"]["etapes"]["scan"] == "clavier"
    assert c.post("/poste/matin/etape", json={"cle": "pedale", "ok": True}).json()["matin"]["etapes"]["pedale"] is True
    assert c.post("/poste/matin/etape", json={"cle": "scan", "ok": True}).status_code == 422
    assert c.post("/poste/matin/passer", json={}).json()["matin"] is None
    assert any("contrôle du matin passé (« Passer »), manquait : caméra colis" in l for l in journal(c))


# -- the scanner's port, found and lost (guards 3 and 4) ------------------------------------------------------

TROUVE = "douchette lue sur COM9 (mode USB COM)"
PERDU = "douchette COM9 perdue : mode clavier, le poste ne lit les codes que si sa fenêtre est devant"


@pytest.mark.parametrize("lectures, pret_s, dit", [
    ([], 3.0, False),          # opens and fails at once, a USB-serial adapter in a bad state: never said (review M7)
    ([b"A03\r"], 3.0, True),   # a code came: found (the scan already sees the port), then lost
    ([b""], 0.0, True),        # open long enough with no error: found, then lost
])
def test_the_scanner_port_is_said_found_only_once_it_proved_itself(monkeypatch, lectures, pret_s, dit):
    serial = pytest.importorskip("serial")
    dits, lus, ouvertures, arret = [], [], [], threading.Event()

    class Port:
        in_waiting = 0

        def __init__(self, *a, **k):
            ouvertures.append(1)
            self.reste = list(lectures)
            if len(ouvertures) >= 3:
                arret.set()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n):
            if self.reste:
                return self.reste.pop(0)
            raise serial.SerialException("débranchée")

    monkeypatch.setattr(serial, "Serial", Port)
    monkeypatch.setattr(douchette, "ATTENTE_S", 0.01)
    monkeypatch.setattr(douchette, "PRET_S", pret_s)
    monkeypatch.setattr(douchette, "etat", douchette.etat)
    monkeypatch.setattr(douchette, "port_lu", None)
    fil = threading.Thread(target=douchette._boucle, daemon=True,
                           args=("COM9", lambda code: lus.append((code, douchette.port_lu)), set(), arret, dits.append))
    fil.start()
    fil.join(3)
    assert not fil.is_alive() and douchette.port_lu is None
    assert dits == ([TROUVE, PERDU] * 2 if dit else []), "a found/lost pair per real spell, none for a port that fails"
    assert lus == ([("A03", "COM9")] * 2 if lectures == [b"A03\r"] else [])


# -- review fixes on the test page's lease (M4, M5) ------------------------------------------------------------

def test_a_test_page_back_as_the_grace_timer_fires_keeps_the_pause(station, monkeypatch):
    """Review M4: the timer saw no test socket, a reloaded page registered, then the timer's close lifted the pause."""
    c, p, _ = station
    p.test(True)
    p.test(False, encore=lambda: True)
    assert p.test_ouvert is not None
    vrai = p.test

    def course(ouvert, encore=lambda: False):   # the page registers between the timer's look and its act
        api._tests[object()] = None
        return vrai(ouvert, encore)

    monkeypatch.setattr(p, "test", course)
    api._tests.clear()
    api._test_moins()
    assert p.test_ouvert is not None, "the pause stays: a page is there"
    api._tests.clear()


def test_the_label_camera_test_never_keeps_a_stream_once_the_page_is_closed():
    """Review M5: « Tester la caméra de l'étiquette », then closed while getUserMedia was pending: the stream must
    not land under the cover and hold camera 2 from the reloaded bench."""
    src = (api.WEB / "devices.html").read_text(encoding="utf-8")
    debut = src.index("essayer()\n      .then(s => {")
    assert "if (fini) { s.getTracks().forEach(t => t.stop()); return; }" in src[debut:debut + 300]


