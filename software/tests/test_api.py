"""Smoke test for the HTTP surface: the tablets talk to this and nothing else."""

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient      # noqa: E402

STUB_JPEG = bytes((0xFF, 0xD8, 0xFF))


@pytest.fixture
def client(tmp_path, monkeypatch):
    from cbdoo import api
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    api.line = LineService(
        Config(db_path=str(tmp_path / "api.db"),
               photos_dir=str(tmp_path / "photos"), dry_run=True),
        printer=lambda z: None, motion=FakeGantry(),
    )
    with TestClient(api.app) as c:
        yield c


def test_order_to_shipped_over_http(client):
    r = client.post("/orders", json={"order_no": "9001", "carrier": "GLS", "lines": [
        {"kind": "POUCH", "variety": "Gelato", "format_g": 10, "qty": 1}]})
    assert r.status_code == 200

    s = client.post("/session/compose").json()
    qr = s["queue"][0]["qr"]
    assert client.post("/print/queue").json()["printed"] == 1

    assert client.post("/station/verify", json={"qr": qr}).json()["target_g"] == 10
    client.post("/station/tare", json={"qr": qr, "tare_g": 6.08})
    client.post("/station/fill/confirm", json={"qr": qr, "grams": 10.0})
    assert client.post("/station/doublecheck", json={"qr": qr, "grams": 16.08}).json()["pass"]
    client.post("/station/seal", json={"qr": qr})
    bin_id = client.post("/station/sort", json={"qr": qr}).json()["bin_id"]

    assert client.get(f"/bin/{bin_id}").json()["order_no"] == "9001"

    # No photo yet, so the parcel is not shippable however complete it looks.
    gate = client.get("/ship/gate/9001").json()
    assert gate["can_ship"] is False and gate["missing"] == ["pas de photo du colis"]

    assert client.post("/ship/photo/9001", content=STUB_JPEG).status_code == 200
    assert client.get("/ship/gate/9001").json()["can_ship"] is True
    assert client.post("/ship/complete", json={"order_no": "9001"}).json()["status"] == "SHIPPED"
    assert client.get("/carriers").json() == {
        "done": 1, "total": 1, "carriers": {"GLS": {"done": 1, "total": 1}}}


def test_station_refusal_is_409_not_500(client):
    """Tablets show `detail` verbatim, so a refused action must not look like a crash."""
    r = client.post("/station/doublecheck", json={"qr": "CB-404-1", "grams": 10.0})
    assert r.status_code == 409
    assert "reject bin" in r.json()["detail"]


def test_unknown_pouch_is_404(client):
    assert client.get("/pouch/CB-404-1").status_code == 404


def test_event_log_is_queryable_per_pouch(client):
    client.post("/orders", json={"order_no": "9002", "lines": [
        {"kind": "POUCH", "variety": "X", "format_g": 4, "qty": 1}]})
    qr = client.post("/session/compose").json()["queue"][0]["qr"]
    client.post("/station/verify", json={"qr": qr})
    events = client.get("/events", params={"qr": qr}).json()
    assert {"PRINTED", "PRINT_VERIFIED"} <= {e["event"] for e in events}


def test_scale_endpoint_is_bare_text_for_the_esp32(client):
    from cbdoo import api
    assert client.get("/scale/check17").text == "-1"     # no reading yet -> reject
    api.line._settled["check17"] = 16.08
    assert client.get("/scale/check17").text == "16.08"


def test_tablet_pages_are_served(client):
    for path in ("/fill", "/ship", "/view", "/devices", "/check"):
        r = client.get(path)
        assert r.status_code == 200 and b"<!doctype html>" in r.content[:40].lower()


def test_websocket_receives_line_events(client):
    with client.websocket_connect("/ws") as ws:
        client.post("/orders", json={"order_no": "9003", "lines": [
            {"kind": "POUCH", "variety": "X", "format_g": 4, "qty": 1}]})
        assert ws.receive_json()["topic"] == "order.imported"


# -- the expedition bench --------------------------------------------------------------
#
# The bench (laptop) and the tablet are two clients of the same parcel. These pin the
# two things that would silently break that pairing: a photo that never reaches disk,
# and a tablet that joins late and sees nothing.


def _parcel_ready(client, order_no="9100"):
    """Run one order all the way to a bin, and return the bin id."""
    client.post("/orders", json={"order_no": order_no, "carrier": "GLS", "lines": [
        {"kind": "POUCH", "variety": "Gelato", "format_g": 10, "qty": 1}]})
    qr = client.post("/session/compose").json()["queue"][0]["qr"]
    client.post("/station/verify", json={"qr": qr})
    client.post("/station/tare", json={"qr": qr, "tare_g": 6.08})
    client.post("/station/fill/confirm", json={"qr": qr, "grams": 10.0})
    client.post("/station/doublecheck", json={"qr": qr, "grams": 16.08})
    client.post("/station/seal", json={"qr": qr})
    return client.post("/station/sort", json={"qr": qr}).json()["bin_id"]


def test_photo_is_stored_and_served_back(client):
    """The old page invented a filename and uploaded nothing, so 'photo taken' was a
    claim the server could not check. It has to be a file it can serve."""
    _parcel_ready(client, "9100")
    url = client.post("/ship/photo/9100", content=STUB_JPEG).json()["photo"]
    assert client.get(url).content == STUB_JPEG


def test_a_non_jpeg_is_refused_rather_than_stored(client):
    _parcel_ready(client, "9101")
    r = client.post("/ship/photo/9101", content=b"<html>camera denied</html>")
    assert r.status_code == 409 and "JPEG" in r.json()["detail"]


def test_photo_for_an_unknown_order_is_refused(client):
    assert client.post("/ship/photo/nope", content=STUB_JPEG).status_code == 409


def test_photo_name_cannot_escape_the_photos_directory(client):
    assert client.get("/photos/..%2F..%2Fcbdoo.db").status_code in (400, 404)


def test_tablet_joining_late_still_sees_the_open_parcel(client):
    """The tablet is asleep on its arm half the day. When it wakes it must be able to
    ask what the bench is holding, not wait for the next WebSocket message."""
    assert client.get("/ship/current").json()["parcel"] is None

    bin_id = _parcel_ready(client, "9102")
    client.get(f"/bin/{bin_id}")                       # the bench scans the bin
    cur = client.get("/ship/current").json()["parcel"]
    assert cur["order_no"] == "9102" and cur["can_ship"] is False

    client.post("/ship/photo/9102", content=STUB_JPEG)
    client.post("/ship/complete", json={"order_no": "9102"})
    assert client.get("/ship/current").json()["parcel"] is None


def test_catherines_erreur_reaches_the_tablet_and_corrige_clears_it(client):
    """Same building, same Wi-Fi: her page and the tablet are two clients of one row."""
    bin_id = _parcel_ready(client, "9103")
    client.get(f"/bin/{bin_id}")
    client.post("/ship/photo/9103", content=STUB_JPEG)
    client.post("/ship/complete", json={"order_no": "9103"})

    q = client.get("/check/queue").json()
    assert q["next"]["order_no"] == "9103" and q["remaining"] == 1
    assert client.get(q["next"]["photo"]).content == STUB_JPEG, "she must see the real photo"

    assert client.post("/check/9103", json={"verdict": "ERROR"}).status_code == 200
    assert client.get("/ship/current").json()["errors"] == [
        {"order_no": "9103", "carrier": "GLS"}]
    assert client.get("/check/queue").json()["next"] is None

    client.post("/check/9103", json={"verdict": "OK"})             # Corrigé
    assert client.get("/ship/current").json()["errors"] == []


def test_a_parcel_still_on_the_bench_cannot_be_checked(client):
    """A 409 sentence on her page, not a 500, and no verdict on an unfinished parcel."""
    _parcel_ready(client, "9104")
    r = client.post("/check/9104", json={"verdict": "OK"})
    assert r.status_code == 409 and "pas encore terminée" in r.json()["detail"]


# -- printer setup over HTTP, for the devices page --------------------------------


def test_devices_page_can_read_and_change_the_printer_target(client):
    got = client.get("/printer").json()
    assert "target" in got and isinstance(got["usb_printers"], list)

    saved = client.post("/printer", json={"target": "tcp://10.0.0.5:9100"}).json()
    assert saved["target"] == "tcp://10.0.0.5:9100"
    assert client.get("/printer").json()["target"] == "tcp://10.0.0.5:9100"


def test_an_invalid_printer_target_is_a_409_not_a_500(client):
    """StationError, same as every other station refusal - a sentence on the page,
    not a stack trace."""
    r = client.post("/printer", json={"target": "usb:ZD421"})
    assert r.status_code == 409
    assert "tcp://" in r.json()["detail"]


def test_print_test_label_over_http(client):
    # The fixture's printer is a no-op lambda, so this exercises the endpoint and the
    # response shape without needing real hardware.
    assert client.post("/printer/test").json()["ok"] is True


# -- startup wiring ----------------------------------------------------------------
#
# Both of these were dead code found by testing the running binary rather than the
# source: attach_scales() was called from nowhere, and nothing pulled from the shop.


@pytest.mark.parametrize("raw,expected", [
    ("1=COM3:kern", {"1": ("COM3", "kern")}),
    ("1=COM3:kern,2=COM4:radwag", {"1": ("COM3", "kern"), "2": ("COM4", "radwag")}),
    ("1=COM3", {"1": ("COM3", "generic")}),          # protocol optional
    ("  1=COM3:kern , 2=COM4:gg ", {"1": ("COM3", "kern"), "2": ("COM4", "gg")}),
    ("", {}),
    ("nonsense", {}),
])
def test_scale_ports_parse_from_one_env_string(raw, expected, monkeypatch):
    from cbdoo import api
    monkeypatch.setenv("CBDOO_SCALES", raw)
    assert api._scale_ports_from_env() == expected


def test_intake_reports_clearly_when_no_shop_is_configured(client):
    """'No labels came out this morning' has to be answerable at the bench. With no
    shop configured that is not an error, but it must not look like silence either."""
    from cbdoo import api
    api.poller = None
    d = client.get("/intake").json()
    assert d["connected"] is False and "CBDOO_WOO_URL" in d["reason"]


def test_polling_now_is_refused_when_no_shop_is_configured(client):
    from cbdoo import api
    api.poller = None
    assert client.post("/intake/poll").status_code == 409


def test_held_lists_the_orders_the_line_cannot_run(client):
    """A held pouch is an order that will not ship complete until somebody acts, so it
    needs somewhere visible to live, not just an event row."""
    client.post("/orders", json={"order_no": "H1", "carrier": "GLS", "lines": [
        {"kind": "POUCH", "variety": "SMALL BUD", "format_g": 2, "qty": 1}]})
    client.post("/session/compose")
    held = client.get("/held").json()
    assert held and held[0]["order_no"] == "H1"
    assert any("2 g" in r for r in held[0]["reasons"])


def test_a_slow_qr_frame_never_holds_up_the_screens(tmp_path, monkeypatch):
    """2026-10-07: both screens slow for minutes. The QR reading (4 frames a second) and the pedal
    photo ran on the loop that answers every screen: while one waited, nothing else moved."""
    import asyncio
    import time

    import httpx

    from cbdoo import api, db, qrcam
    from cbdoo.poste import Poste

    monkeypatch.setattr(api, "poste", Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos"))

    def lente(gris, w, h):   # a frame that takes zxing (or the bench's lock) a whole second
        time.sleep(1.0)
        return {"codes": []}
    monkeypatch.setattr(qrcam, "lire", lente)

    async def course():
        fini = []
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api.app), base_url="http://t") as c:
            async def qr():
                await c.post("/poste/qr?w=2&h=2", content=b"\0" * 4)
                fini.append("qr")

            async def etat():
                await c.get("/poste/etat")
                fini.append("etat")
            tache = asyncio.create_task(qr())
            await asyncio.sleep(0.1)          # the frame is being read
            await etat()
            await tache
        return fini
    assert asyncio.run(course()) == ["etat", "qr"]   # the screens got their answer during the frame


def test_the_tablet_ping_gets_a_pong_and_a_deaf_socket_its_updates_back(client):
    """2026-10-07: the tablet showed a scan ~10 s late. A socket dropped from the update list by one
    failed send stayed open but deaf; the tablet's 5 s ping now puts it back and hears a pong."""
    from cbdoo import api
    with client.websocket_connect("/ws") as ws:
        ws.send_text("ping")
        assert ws.receive_json() == {"topic": "pong"}
        api._sockets.clear()                       # as after a failed send
        ws.send_text("ping")
        assert ws.receive_json() == {"topic": "pong"}
        assert len(api._sockets) == 1              # listening again


# -- the slowdowns of 2026-10-07: a health line, the Setup number, cached photos, Catherine's socket


def test_the_health_line_gives_memory_threads_sockets_journal_sheet_and_the_loop_lag(monkeypatch):
    """"Fine after a restart, then slow": no slowdown ever left a number in station.log. One dated
    line a minute now does, and a probe tick held up by a blocked loop shows as that loop's lag."""
    import asyncio
    import re
    import sqlite3
    import sys
    import time
    from types import SimpleNamespace

    from cbdoo import api

    class Journal:
        def statut(self):
            return {"attente": 3, "erreur": "RuntimeError: le journal a refusé\nla ligne " + "x" * 200}
    monkeypatch.setattr(api, "poste", SimpleNamespace(journal=Journal(), chargement={"a": "14:02"}))
    monkeypatch.setattr(api, "_sockets", {object(): None, object(): None})   # the tablet and the laptop
    monkeypatch.setattr(api, "_sonde", {"prevu": None, "max": 0.0, "poignee": None})
    monkeypatch.setattr(api, "SONDE_S", 0.05)

    boucle = asyncio.new_event_loop()
    try:
        api._sonder(boucle)
        boucle.call_later(0.02, time.sleep, 0.25)   # something blocking holds the loop for 250 ms
        boucle.run_until_complete(asyncio.sleep(0.4))
        ligne = api._ligne_sante()
    finally:
        api._arreter_sonde()
        boucle.close()

    assert re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d sante : memoire privee ", ligne), ligne
    if sys.platform == "win32":
        assert re.search(r"memoire privee \d+ Mo, ", ligne), ligne
    assert re.search(r"threads \d+, sockets 2, journal 3 en attente \(RuntimeError: le journal a refusé la "
                     r"ligne x+\), feuille lue 14:02, boucle \d+ ms au pire, internet .+$", ligne), ligne
    assert "\n" not in ligne and len(ligne) < 300
    assert int(re.search(r"boucle (\d+) ms", ligne).group(1)) >= 150

    class JournalBloque:
        def statut(self):
            raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(api, "poste", SimpleNamespace(journal=JournalBloque(), chargement={"a": None}))
    ligne = api._ligne_sante()   # one field that fails never costs the others
    assert "journal ? (OperationalError), feuille lue -, boucle - au pire" in ligne and "threads " in ligne


def test_the_health_thread_starts_once_and_survives_a_line_that_fails(tmp_path, monkeypatch, capsys):
    import threading

    from cbdoo import api
    from cbdoo.service import Config, LineService

    monkeypatch.setattr(api, "line", LineService(Config(db_path=str(tmp_path / "api.db"),
                                                        photos_dir=str(tmp_path / "photos"), dry_run=True)))
    for _ in range(2):   # the app started twice (lifespan): one thread
        with TestClient(api.app):
            pass
    sante = [t for t in threading.enumerate() if t.name == "cbdoo-sante"]
    assert len(sante) == 1 and sante[0].daemon

    lignes = iter([RuntimeError("base fermée"), "ligne 2", "ligne 3"])

    def ligne():
        x = next(lignes)
        if isinstance(x, Exception):
            raise x
        return x
    monkeypatch.setattr(api, "_ligne_sante", ligne)

    class Fin(BaseException):
        pass
    tours = []

    def dormir(s):
        tours.append(s)
        if len(tours) > 3:
            raise Fin
    with pytest.raises(Fin):
        api._veiller_sante(dormir)
    out = capsys.readouterr().out.splitlines()
    assert "sante : illisible (RuntimeError: base ferm\\xe9e)" in out[0]   # ASCII, see below
    assert out[1:] == ["ligne 2", "ligne 3"] and tours == [60.0] * 4


def test_the_health_line_survives_a_journal_error_the_log_cannot_encode(monkeypatch):
    """Under the watchdog the server's stdout is station.log in the ANSI code page (cp1252, errors
    surrogateescape). An Apps Script error in Polish raised in print: every minute gave « illisible »."""
    import io
    import sys
    from types import SimpleNamespace

    from cbdoo import api

    class Journal:
        def statut(self):
            return {"attente": 1, "erreur": "Exception: Błąd zapisu wiersza"}
    monkeypatch.setattr(api, "poste", SimpleNamespace(journal=Journal(), chargement={"a": "14:02"}))
    log = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(log, encoding="cp1252", errors="surrogateescape"))

    class Fin(BaseException):
        pass
    tours = []

    def dormir(s):
        tours.append(s)
        if len(tours) > 1:
            raise Fin
    with pytest.raises(Fin):
        api._veiller_sante(dormir)
    sys.stdout.flush()
    ligne = log.getvalue().decode("ascii")
    assert "sante : memoire privee " in ligne and "illisible" not in ligne, ligne
    assert "journal 1 en attente (Exception: B\\u0142\\u0105d zapisu wiersza), feuille lue 14:02" in ligne


def test_version_gives_the_setup_number_the_pid_and_the_start_time(client, monkeypatch):
    """The exe's date is its build, not its install: the Setup number is Inno's uninstall key."""
    import os
    import sys
    import types
    from datetime import datetime

    v = client.get("/version").json()
    assert {"exe", "construit", "installe", "pages", "controle"} <= set(v)   # nothing taken away
    assert v["pid"] == os.getpid()
    assert datetime.strptime(v["demarre"], "%Y-%m-%d %H:%M:%S") <= datetime.now()
    assert "setup" in v

    cle = r"Microsoft\Windows\CurrentVersion\Uninstall\{8F3C2A51-6D1E-4B7A-9C2F-CBD000057A71}_is1"
    registre = {"SOFTWARE\\WOW6432Node\\" + cle: "2026.10.07.1112"}   # only the 32-bit view has it

    class Cle:
        def __init__(self, valeur):
            self.valeur = valeur

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    def ouvrir(racine, chemin):
        assert racine == "HKLM"
        if chemin not in registre:
            raise FileNotFoundError(chemin)
        return Cle(registre[chemin])
    monkeypatch.setitem(sys.modules, "winreg", types.SimpleNamespace(
        HKEY_LOCAL_MACHINE="HKLM", OpenKey=ouvrir, QueryValueEx=lambda k, nom: (k.valeur, 1)))
    assert client.get("/version").json()["setup"] == "2026.10.07.1112"
    registre.clear()   # a dev machine, no Setup installed
    assert client.get("/version").json()["setup"] is None


def test_bench_photos_are_cached_for_good_and_the_old_ship_photo_is_not(client):
    """The screens fetched the same 3-12 MB stills again. A bench photo's name is never reused, so it
    is sent immutable; the old /ship flow rewrites <order>.jpg, so that one is not."""
    from pathlib import Path

    from cbdoo import api, db
    from cbdoo.poste import Poste

    photos = Path(api.line.cfg.photos_dir)
    p = Poste(db.connect(photos.parent / "p.db"), photos,
              source=lambda: [{"e1": "453614", "e2": "GLS", "e4": "A12",
                               "lignes": [["OLIVETTE AMNESIA", "6 g", False]]}])
    p.charger()
    p.scan("A12")
    p.coche(0)
    p.pedale(STUB_JPEG, STUB_JPEG + b"c", STUB_JPEG + b"etq", STUB_JPEG + b"e")   # parcel + label, light copies
    p.pedale_etiquette(STUB_JPEG + b"2", STUB_JPEG + b"2c")                        # a label retake: a new name
    noms = sorted(f.name for f in photos.iterdir())
    assert len(noms) == 6
    for nom in noms:
        r = client.get(f"/photos/{nom}")
        assert r.status_code == 200
        assert r.headers.get("cache-control") == "private, max-age=31536000, immutable", nom

    _parcel_ready(client, "9100")
    client.post("/ship/photo/9100", content=STUB_JPEG)
    assert "immutable" not in client.get("/photos/9100.jpg").headers.get("cache-control", "")


def test_a_socket_of_the_second_server_gets_its_updates_on_its_own_loop(monkeypatch):
    """Port 8000 and Catherine's 8001 (behind the Funnel) are two uvicorn servers, two loops, one
    process. Every update went out on the 8000 loop, so her socket was written from the wrong
    thread (rare AssertionError tracebacks, then her socket dropped)."""
    import asyncio
    import threading

    from cbdoo import api

    boucles = []

    def boucle_en_fond():
        b = asyncio.new_event_loop()
        t = threading.Thread(target=b.run_forever, daemon=True)
        t.start()
        boucles.append((b, t))
        return b
    b8000, b8001 = boucle_en_fond(), boucle_en_fond()
    monkeypatch.setattr(api, "_loop", b8000)                      # what lifespan sets: 8000's loop
    monkeypatch.setattr(api, "_sockets", type(api._sockets)())
    accepte, arrive, recu, fin = threading.Event(), threading.Event(), [], {}

    async def servir():   # /ws served by the 8001 server, as uvicorn would drive it
        fin["evt"] = partir = asyncio.Event()
        entrees = [{"type": "websocket.connect"}]

        async def receive():
            if entrees:
                return entrees.pop(0)
            await partir.wait()
            return {"type": "websocket.disconnect", "code": 1000}

        async def send(m):
            if m["type"] == "websocket.accept":
                accepte.set()
            elif m["type"] == "websocket.send":
                recu.append((m.get("text"), asyncio.get_running_loop()))
                arrive.set()
        await api.app({"type": "websocket", "asgi": {"version": "3.0"}, "scheme": "ws", "path": "/ws",
                       "raw_path": b"/ws", "root_path": "", "query_string": b"", "headers": [],
                       "client": ("127.0.0.1", 50000), "server": ("127.0.0.1", 8001),
                       "subprotocols": []}, receive, send)

    fut = asyncio.run_coroutine_threadsafe(servir(), b8001)
    try:
        assert accepte.wait(5)
        api._fanout({"topic": "essai"})
        assert arrive.wait(5)
        assert recu[0][0] == '{"topic":"essai"}'
        assert recu[0][1] is b8001, "sent from the 8000 loop"
    finally:
        if "evt" in fin:
            b8001.call_soon_threadsafe(fin["evt"].set)
            fut.result(5)
        for b, t in boucles:
            b.call_soon_threadsafe(b.stop)
            t.join(5)
            b.close()
    assert len(api._sockets) == 0   # gone with its disconnect


def test_a_bench_screen_s_speed_goes_to_the_log_on_one_line(client, capsys):
    # the tablet slow with time (2026-11-03): its last 5 minutes beside the « sante » line
    r = client.post("/poste/vitesse", json={"qui": "tablette", "depuis_min": 40, "rendus": 12, "rendu_moy_ms": 9,
                                            "rendu_max_ms": 85, "retard_max_ms": 310, "tas_mo": None, "coupures": 1})
    assert r.status_code == 200
    ligne = [l for l in capsys.readouterr().out.splitlines() if " vitesse " in l]
    assert len(ligne) == 1 and "vitesse tablette testclient : ouverte depuis 40 min, 12 rendus (moy 9 ms, max 85 ms)" in ligne[0]
    assert "memoire JS ?" in ligne[0] and "1 coupures" in ligne[0]
    # nothing but its own numbers reaches the log
    assert client.post("/poste/vitesse", json={"qui": "x\nfaux 00:00 sante"}).status_code == 422
    assert client.post("/poste/vitesse", json={"qui": "tablette", "rendus": -1}).status_code == 422


def test_the_card_copy_is_made_once_small_and_kept_for_good(client, tmp_path, monkeypatch):
    # the tablet slow with time (2026-11-03): its card drew the 2560 px light copy in a ~530 px box
    import io
    import PIL.Image
    from PIL import Image
    ouvertes, vraie = [], PIL.Image.open
    monkeypatch.setattr(PIL.Image, "open", lambda f, *a, **k: ouvertes.append(f) or vraie(f, *a, **k))
    photos = tmp_path / "photos"
    photos.mkdir(exist_ok=True)
    Image.new("RGB", (2560, 1440), (200, 30, 30)).save(photos / "453615_1.apercu.jpg", quality=90)
    Image.new("RGB", (3840, 2160)).save(photos / "453615_1.jpg", quality=95)
    r = client.get("/photos/453615_1.carte.jpg")
    assert r.status_code == 200 and "immutable" in r.headers["cache-control"]
    with Image.open(io.BytesIO(r.content)) as im:
        assert im.size == (960, 540) and im.getpixel((480, 270))[0] > 150, "from the light copy, not the original"
    n = len(ouvertes)
    assert client.get("/photos/453615_1.carte.jpg").content == r.content
    assert len(ouvertes) == n, "made once, then served as a file"
    assert not list(photos.glob("*.tmp"))
    Image.new("RGB", (3840, 2160), (30, 30, 200)).save(photos / "453616_1_etiquette.jpg", quality=95)
    with Image.open(io.BytesIO(client.get("/photos/453616_1_etiquette.carte.jpg").content)) as im:
        assert im.size == (960, 540), "no light copy: from the original"
    assert client.get("/photos/999_1.carte.jpg").status_code == 404
    (photos / "453617_1.apercu.jpg").write_bytes(b"\xff\xd8\xff pas une image")
    r = client.get("/photos/453617_1.carte.jpg")
    assert r.status_code == 200 and r.content.startswith(b"\xff\xd8\xff pas"), "unreadable: shown as it is"
    assert r.headers["cache-control"] == "no-cache" and not (photos / "453617_1.carte.jpg").exists()


def test_a_carrier_reprint_can_go_to_the_bench_zebra_but_a_booking_never_does(monkeypatch):
    # Lukas, 2026-11-17: « Au poste » on step 5 compares the two printers; only a reprint takes it
    from cbdoo import api
    vus = []
    monkeypatch.setattr(api, "_transporteur_imprimer", lambda request, body, poste=False: vus.append(poste) or {})
    api.transporteur_imprimer(None, api.TransporteurIn(commandes=["461919"], creer=False, sur_poste=True))
    api.transporteur_imprimer(None, api.TransporteurIn(commandes=["461919"], creer=True, sur_poste=True))
    api.transporteur_imprimer(None, api.TransporteurIn(commandes=["461919"]))
    api.transporteur_imprimer(None, None)
    assert vus == [True, False, False, False]
