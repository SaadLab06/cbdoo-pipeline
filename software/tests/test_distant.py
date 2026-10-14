"""The outside door. Catherine's link works, everything else is refused.

These are the tests that matter most in the whole suite, because the port they guard is the
only one on the public internet. A hole here is not a bug on a screen, it is a stranger
validating parcels.
"""
import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI, WebSocket           # noqa: E402
from fastapi.testclient import TestClient        # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from cbdoo.distant import COOKIE, PARAM, Porte, cle   # noqa: E402

CLE = "une-cle-de-test"


@pytest.fixture
def dehors():
    """A tiny app behind the door, so these tests pin the door and not the station."""
    app = FastAPI()

    @app.get("/controle")
    def controle():
        return {"ok": True}

    @app.get("/poste/valider")
    def valider():
        return {"valide": True}

    @app.websocket("/ws")
    async def ws(sock: WebSocket):   # the annotation is load-bearing: without it FastAPI reads
        #                              `sock` as a query parameter and closes the handshake
        #                              itself, which looks exactly like the door refusing it
        await sock.accept()
        await sock.send_json({"topic": "poste"})
        try:
            await sock.receive_text()   # stay open like the real /ws: a handler that returns
        except WebSocketDisconnect:     # immediately closes the socket, and the test client
            pass                        # reports that close as a refused handshake

    # entered, not just built: outside the context manager Starlette's test client refuses
    # every websocket, which would make the "refused without the key" test below pass for
    # entirely the wrong reason.
    with TestClient(Porte(app, CLE)) as c:
        yield c


def test_the_key_in_the_link_opens_and_sets_the_cookie(dehors):
    r = dehors.get(f"/controle?{PARAM}={CLE}")
    assert r.status_code == 200
    assert r.cookies[COOKIE] == CLE, "sans le cookie elle devrait retaper la clé à chaque page"


def test_the_cookie_alone_opens_afterwards(dehors):
    dehors.cookies.set(COOKIE, CLE)
    assert dehors.get("/controle").status_code == 200


def test_no_key_is_refused(dehors):
    r = dehors.get("/controle")
    assert r.status_code == 403 and "invalide" in r.json()["detail"].lower()


def test_a_wrong_key_is_refused(dehors):
    assert dehors.get(f"/controle?{PARAM}=presque-la").status_code == 403
    assert dehors.get(f"/controle?{PARAM}={CLE}x").status_code == 403


def test_the_door_also_guards_the_bench_not_just_her_page(dehors):
    """The funnel publishes the port, not the page. If /poste/valider were reachable without
    the key, anyone with the address could finish parcels from the other side of the world.
    With her key too (verdict #10, 2026-10-13): her link opens her page, never the bench."""
    assert dehors.get("/poste/valider").status_code == 403
    r = dehors.get(f"/poste/valider?{PARAM}={CLE}")
    assert r.status_code == 403 and COOKIE not in r.cookies, "a refused path never sets her cookie"


def test_the_websocket_is_refused_without_the_key(dehors):
    """Her screen refreshes over /ws. A FastAPI middleware would never see this handshake,
    which is why the door is raw ASGI."""
    with pytest.raises(WebSocketDisconnect):
        with dehors.websocket_connect("/ws") as sock:
            sock.receive_json()


def test_the_websocket_opens_with_the_cookie(dehors):
    dehors.cookies.set(COOKIE, CLE)
    with dehors.websocket_connect("/ws") as sock:
        assert sock.receive_json()["topic"] == "poste"


def test_the_door_does_not_start_the_application_a_second_time():
    """Two servers share one app. If the door let the lifespan through, the journal thread and
    the sheet reader would run twice and every parcel would reach Google twice."""
    demarrages = []
    app = FastAPI()

    @app.on_event("startup")
    def _demarre():
        demarrages.append(1)

    with TestClient(Porte(app, CLE)):
        pass
    assert demarrages == [], "la porte doit avaler le lifespan, le port 8000 est déjà maître"

    with TestClient(app):
        pass
    assert demarrages == [1], "et l'application elle-même doit toujours démarrer normalement"


CLE_SAV = "la-cle-de-jay"


@pytest.fixture
def dehors_sav():
    """The same door with Jay's key too: his opens /sav and nothing else (2026-10-07)."""
    app = FastAPI()

    @app.get("/sav")
    def sav():
        return {"page": True}

    @app.get("/sav/etat")
    def sav_etat():
        return {"derniere": None}

    @app.get("/controle")
    def controle():
        return {"ok": True}

    @app.get("/poste/valider")
    def valider():
        return {"valide": True}

    @app.websocket("/ws")
    async def ws(sock: WebSocket):
        await sock.accept()
        await sock.send_json({"topic": "poste"})
        try:
            await sock.receive_text()
        except WebSocketDisconnect:
            pass

    with TestClient(Porte(app, CLE, CLE_SAV)) as c:
        yield c


def test_jays_key_opens_his_page_and_nothing_of_the_bench(dehors_sav):
    from cbdoo.distant import COOKIE_SAV
    r = dehors_sav.get(f"/sav?{PARAM}={CLE_SAV}")
    assert r.status_code == 200 and r.cookies[COOKIE_SAV] == CLE_SAV
    dehors_sav.cookies.clear()   # Secure: the http test client never sends it back by itself
    dehors_sav.cookies.set(COOKIE_SAV, CLE_SAV)
    assert dehors_sav.get("/sav/etat").status_code == 200   # by the cookie now
    assert dehors_sav.get("/controle").status_code == 403
    assert dehors_sav.get("/poste/valider").status_code == 403
    assert dehors_sav.get(f"/poste/valider?{PARAM}={CLE_SAV}").status_code == 403
    with pytest.raises(WebSocketDisconnect):
        with dehors_sav.websocket_connect("/ws") as sock:
            sock.receive_json()


def test_catherines_key_opens_her_page_not_jays_and_a_strange_key_is_a_403(dehors_sav):
    """Before 2026-10-13 her key opened every route, /sav and the bench included (verdict #10)."""
    r = dehors_sav.get(f"/controle?{PARAM}={CLE}")
    assert r.status_code == 200 and r.cookies[COOKIE] == CLE   # her own cookie, not Jay's
    dehors_sav.cookies.clear()   # Secure: the http test client never sends it back by itself
    dehors_sav.cookies.set(COOKIE, CLE)
    assert dehors_sav.get("/controle").status_code == 200
    assert dehors_sav.get("/sav").status_code == 403 and dehors_sav.get("/sav/etat").status_code == 403
    assert dehors_sav.get("/poste/valider").status_code == 403
    dehors_sav.cookies.clear()
    assert dehors_sav.get(f"/sav?{PARAM}={CLE}").status_code == 403
    assert dehors_sav.get("/controle?k=%C3%A9").status_code == 403   # an accent: refused, not a crash


def test_jays_paths_never_climb_out_of_sav():
    from cbdoo.distant import pour_sav
    assert pour_sav("/sav") and pour_sav("/sav/etat")
    assert not pour_sav("/savx") and not pour_sav("/sav/../poste/valider") and not pour_sav("/")


# -- what Catherine's key opens (verdict #10, 2026-10-13): what controle.html calls, nothing else

class Partout:
    """Answers every path, so a test sees only what the door lets through (and records it)."""

    def __init__(self):
        self.vus = []

    async def __call__(self, scope, receive, send):
        self.vus.append((scope["type"], scope["path"]))
        if scope["type"] == "websocket":
            await receive()   # websocket.connect
            await send({"type": "websocket.accept"})
            await send({"type": "websocket.send", "text": '{"topic": "poste"}'})
            while (await receive())["type"] != "websocket.disconnect":
                pass
            return
        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": b"{}"})


@pytest.fixture
def chez_elle():
    """The door with both keys in front of an app that answers everything, her cookie set."""
    app = Partout()
    with TestClient(Porte(app, CLE, CLE_SAV), base_url="http://127.0.0.1:8001") as c:
        c.cookies.set(COOKIE, CLE)
        c.vus = app.vus
        yield c


def _ouvre_ws(client, chemin) -> bool:
    try:
        with client.websocket_connect(chemin) as sock:
            sock.receive_json()
        return True
    except WebSocketDisconnect:
        return False


def test_her_key_opens_what_her_page_calls(chez_elle):
    """controle.html: the page, /controle/etat every 5 s, her five actions, the photo viewer, the
    parcel and label photos (light copy and original), /ws, which refreshes her screen, and /version
    every 30 s, whose `build` reloads her open page after a new Setup (suivreVersion, 2026-10-12)."""
    for chemin in ("/controle", "/controle/etat", "/zoom.js", "/version", "/photos/453615_1.jpg",
                   "/photos/453615_1.apercu.jpg", "/photos/453615_1_etiquette.jpg",
                   "/photos/453615_1_etiquette2.jpg", "/photos/453615_5_etiquette.apercu.jpg",
                   "/photos/TEST-1001_3.jpg"):
        assert chez_elle.get(chemin).status_code == 200, chemin
    for chemin in ("/controle/cocher", "/controle/erreur?ouvrir=true", "/controle/erreur?ouvrir=false",
                   "/controle/choisir/0", "/controle/choisir/12", "/controle/note", "/controle/repondre"):
        assert chez_elle.post(chemin, json={}).status_code == 200, chemin
    assert _ouvre_ws(chez_elle, "/ws")


def test_every_path_her_page_names_is_one_her_key_opens():
    """controle.html read as it ships: each path it calls must pass her door, so the page and the
    allowlist cannot drift apart. 2026-10-13: the page started polling /version and every test still
    passed while the door answered it 403, so her page would never reload after a new Setup."""
    import re
    from cbdoo import api
    from cbdoo.distant import pour_controle
    page = (api.WEB / "controle.html").read_text(encoding="utf-8")
    chemins = set(re.findall(r"""["'](/[A-Za-z][^"'\s]*)["']""", page))
    assert {"/controle/etat", "/zoom.js", "/ws"} <= chemins, sorted(chemins)
    for chemin in chemins:
        nu = chemin.split("?")[0].rstrip("/")   # "/controle/choisir/" + i, "/controle/erreur?ouvrir=true"
        assert pour_controle(nu, "websocket" if nu == "/ws" else "http"), chemin


def test_her_key_opens_nothing_of_the_bench_the_labels_or_the_links(chez_elle):
    """Reproduced on the built exe (verdict #10): with her cookie on 8001, /lien gave Jay's key,
    POST /poste/supprimer deleted a packed parcel and its photos, /transporteur/imprimer booked."""
    for chemin in ("/lien", "/devices", "/poste", "/poste/etat", "/poste/termines",
                   "/etiquettes", "/etiquettes/fichiers", "/etiquettes/apercu", "/etiquettes/export",
                   "/transporteur/etat", "/printer", "/events", "/camera", "/listing", "/sav", "/net",
                   "/check", "/view", "/photos", "/", "/docs", "/openapi.json", "/favicon.ico"):
        assert chez_elle.get(chemin).status_code == 403, chemin
    for chemin in ("/poste/supprimer", "/poste/valider", "/poste/scan", "/poste/fin_journee",
                   "/transporteur/imprimer", "/poste/etiquette-transporteur",   # the tablet's reprint (2026-10-14)
                   "/etiquettes", "/etiquettes/imprimer", "/printer/test",
                   "/sav", "/listing/imprimer"):
        assert chez_elle.post(chemin, json={}).status_code == 403, chemin
    assert chez_elle.get("/ws").status_code == 403, "/ws is her socket, never an http route"
    assert not _ouvre_ws(chez_elle, "/poste/etat") and not _ouvre_ws(chez_elle, "/controle")
    assert chez_elle.vus == [], "the station must never see one of these"


def test_her_paths_never_climb_out(chez_elle):
    """Plain characters only, so no « .. », no %2e%2e, no %2f and no backslash ever matches."""
    for chemin in ("/controle/%2e%2e/poste/valider", "/controle/..%2Fposte%2Fvalider",
                   "/controle/%2E%2E%5Cposte", "/controle%2F..%2Flien", "/controle/etat/",
                   "/controle//etat", "/Controle", "/controlex", "/zoom.js%2F..%2Flien",
                   "/photos/..%2F..%2Fcbdoo.db", "/photos/..%5Ccbdoo.db", "/photos/%2e%2e%2fcle_sav.txt",
                   "/photos/453615_1.jpg%2F..%2F..%2Flien", "/photos/453615_1.png",
                   "/photos/9100.jpg", "/photos/a/453615_1.jpg", "/version/", "/versionx",
                   "/Version", "/version%2F..%2Flien", "/version/..%2Flien"):
        assert chez_elle.get(chemin).status_code == 403, chemin
    assert chez_elle.vus == []

    from cbdoo.distant import pour_controle
    for chemin in ("/controle/../poste/valider", "/controle/..\\poste", "/photos/../cbdoo.db",
                   "/photos/..\\cle_distante.txt", "/photos/453615_1.jpg/../../lien", "/zoom.js/../lien",
                   "/controle/etat\x00", "/controle/état"):
        assert not pour_controle(chemin), repr(chemin)
    assert pour_controle("/ws", "websocket") and not pour_controle("/ws")
    assert not pour_controle("/controle", "websocket") and not pour_controle("/ws/../poste", "websocket")
    assert pour_controle("/version") and not pour_controle("/version", "websocket")
    assert not pour_controle("/version/../lien") and not pour_controle("/version\\..\\lien")


def test_the_door_photos_are_the_bench_photos_the_station_serves():
    """One naming rule on both sides: if Poste ever names its photos differently, this fails here
    rather than her page showing broken pictures 10 000 km away."""
    from cbdoo import api
    from cbdoo.distant import _PHOTO
    assert _PHOTO.pattern == "/photos/" + api._PHOTO_POSTE.pattern


def _exemple(chemin: str) -> str:
    """A concrete path for a route: a bench photo name for /photos, 0 for any other parameter."""
    import re
    return re.sub(r"\{[^}]+\}", "0", chemin.replace("{name}", "453615_1.apercu.jpg")
                  if chemin.startswith("/photos/") else chemin)


def _ouverts(client, routes) -> set:
    from starlette.routing import WebSocketRoute
    ouverts = set()
    for r in routes:
        chemin = _exemple(r.path)
        if isinstance(r, WebSocketRoute):
            if _ouvre_ws(client, chemin):
                ouverts.add(("WS", r.path))
            continue
        for methode in sorted(r.methods - {"HEAD"}):
            if client.request(methode, chemin).status_code != 403:
                ouverts.add((methode, r.path))
    return ouverts


def test_every_route_of_the_station_but_hers_is_shut_to_her_key(chez_elle):
    """Every route the real application serves on 8000, walked through the 8001 door with her
    cookie: only her page's own get through. A route added tomorrow is shut to her by default."""
    from cbdoo import api
    assert _ouverts(chez_elle, api.app.routes) == {
        ("GET", "/controle"), ("GET", "/controle/etat"), ("POST", "/controle/cocher"),
        ("POST", "/controle/erreur"), ("POST", "/controle/choisir/{i}"), ("POST", "/controle/note"),
        ("POST", "/controle/repondre"), ("GET", "/zoom.js"), ("GET", "/photos/{name}"), ("WS", "/ws"),
        ("GET", "/version")}

    chez_elle.cookies.clear()
    chez_elle.cookies.set("cbdoo_cle_sav", CLE_SAV)   # Jay's: his page, nothing else (unchanged)
    assert _ouverts(chez_elle, api.app.routes) == {("GET", "/sav"), ("GET", "/sav/etat"), ("POST", "/sav")}

    chez_elle.cookies.clear()   # and no key: nothing at all
    assert _ouverts(chez_elle, api.app.routes) == set()


def test_her_real_page_works_through_the_door_and_the_bench_does_not(tmp_path, monkeypatch):
    """The real station behind the real door: what /controle/etat hands her page (the photo links)
    loads through the door, her socket opens, and a packed parcel cannot be deleted from outside."""
    from cbdoo import api, db
    from cbdoo.gantry import FakeGantry
    from cbdoo.poste import Poste
    from cbdoo.service import Config, LineService

    jpeg = bytes((0xFF, 0xD8, 0xFF))
    monkeypatch.setattr(api, "line", LineService(
        Config(db_path=str(tmp_path / "api.db"), photos_dir=str(tmp_path / "photos"), dry_run=True),
        printer=lambda z: None, motion=FakeGantry()))
    p = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos", now=lambda: 1_789_000_000.0,
              source=lambda: [{"e1": e1, "e2": "GLS", "e4": bac, "client": "",
                               "lignes": [["SEED WEED", "10 g", False]]}
                              for e1, bac in (("453615", "A11"), ("453614", "A12"))])
    p.charger()
    monkeypatch.setattr(api, "poste", p)
    for bac in ("A11", "A12"):
        p.scan(bac)
        p.coche(0)
        p.pedale(jpeg, jpeg + b"light")
        p.valider()

    with TestClient(Porte(api.app, CLE, CLE_SAV), base_url="http://127.0.0.1:8001") as porte:
        r = porte.get(f"/controle?{PARAM}={CLE}")
        assert r.status_code == 200 and "<html" in r.text.lower()
        porte.cookies.clear()
        porte.cookies.set(COOKIE, CLE)
        assert porte.get("/zoom.js").status_code == 200
        e = porte.get("/controle/etat").json()
        liens = [e["colis"]["photo"], e["colis"]["photo_hd"], e["suivante"]]
        assert all(liens) and liens[0].endswith(".apercu.jpg")
        for lien in liens:
            r = porte.get(lien)
            assert r.status_code == 200 and r.content.startswith(jpeg), lien
        assert porte.post("/controle/cocher").status_code != 403
        # her page polls /version for `build` and reloads after a new Setup: a 403 here and it never would
        assert porte.get("/version").status_code == 200
        with porte.websocket_connect("/ws") as sock:
            sock.send_text("ping")
            assert sock.receive_json() == {"topic": "pong"}

        e1 = e["colis"]["e1"]
        assert porte.post("/poste/supprimer", json={"e1": e1}).status_code == 403
        assert p.conn.execute("SELECT COUNT(*) FROM poste_commandes WHERE e1=?", (e1,)).fetchone()[0] == 1
        for chemin in ("/lien", "/poste/etat", "/etiquettes/fichiers"):
            assert porte.get(chemin).status_code == 403, chemin


def test_the_key_is_drawn_once_and_then_reread(tmp_path):
    """Her link must survive an update. Redrawing the key on every start would silently break
    the bookmark of someone 10 000 km away."""
    f = tmp_path / "sous" / "cle_distante.txt"
    premiere = cle(f)
    assert len(premiere) > 20 and cle(f) == premiere
    f.write_text("   \n", encoding="utf-8")
    assert cle(f) != premiere, "un fichier vide doit redonner une vraie clé, pas une chaîne vide"


# The real `tailscale serve status --json` from Saad's laptop, 2026-09-20, funnel on and
# aimed at 8001. Kept verbatim so a change in Tailscale's shape fails here and not in France.
ETAT_REEL = {
    "TCP": {"443": {"HTTPS": True}},
    "Web": {"laespanda.tailec3245.ts.net:443": {
        "Handlers": {"/": {"Proxy": "http://127.0.0.1:8001"}}}},
    "AllowFunnel": {"laespanda.tailec3245.ts.net:443": True},
}


def test_the_funnel_host_is_read_from_the_real_tailscale_output():
    from cbdoo.distant import hote_funnel
    assert hote_funnel(ETAT_REEL, 8001) == "laespanda.tailec3245.ts.net"


def test_no_link_when_the_funnel_points_at_another_port():
    """Serving something else on 443 must not be read as 'Catherine can work now'."""
    from cbdoo.distant import hote_funnel
    assert hote_funnel(ETAT_REEL, 9999) is None


def test_no_link_when_funnel_is_off():
    """serve without funnel is tailnet-only: she is not on the tailnet, so that is not a link."""
    from cbdoo.distant import hote_funnel
    etat = dict(ETAT_REEL, AllowFunnel={"laespanda.tailec3245.ts.net:443": False})
    assert hote_funnel(etat, 8001) is None


def test_no_link_when_nothing_is_served():
    from cbdoo.distant import hote_funnel
    assert hote_funnel({}, 8001) is None
