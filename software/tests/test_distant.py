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
    the key, anyone with the address could finish parcels from the other side of the world."""
    assert dehors.get("/poste/valider").status_code == 403
    assert dehors.get(f"/poste/valider?{PARAM}={CLE}").status_code == 200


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


def test_catherines_key_still_opens_everything_and_a_strange_key_is_a_403(dehors_sav):
    r = dehors_sav.get(f"/sav?{PARAM}={CLE}")
    assert r.status_code == 200 and r.cookies[COOKIE] == CLE   # her own cookie, not Jay's
    dehors_sav.cookies.set(COOKIE, CLE)
    assert dehors_sav.get("/poste/valider").status_code == 200
    dehors_sav.cookies.clear()
    assert dehors_sav.get("/controle?k=%C3%A9").status_code == 403   # an accent: refused, not a crash


def test_jays_paths_never_climb_out_of_sav():
    from cbdoo.distant import pour_sav
    assert pour_sav("/sav") and pour_sav("/sav/etat")
    assert not pour_sav("/savx") and not pour_sav("/sav/../poste/valider") and not pour_sav("/")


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
