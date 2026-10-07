"""Smoke test for the HTTP surface — the tablets talk to this and nothing else."""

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
