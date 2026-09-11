"""HTTP + WebSocket front door.

Stations POST, tablets subscribe. Run it:

    uvicorn cbdoo.api:app --host 0.0.0.0 --port 8000

The tablets load /fill and /ship from this same server, so there is no app to deploy and
no APK to sign — Fully Kiosk points at a URL and that is the whole deployment story.
"""

from __future__ import annotations

import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from . import carrier, woo
from .service import Config, LineService, StationError

# Two ways this module gets loaded: `python -m uvicorn cbdoo.api:app` on a dev
# machine, where __file__ is real and web/ sits next to the cbdoo/ package; or
# frozen into cbdoo-station.exe (see run_station.py), where PyInstaller unpacks
# bundled data under sys._MEIPASS instead and __file__ points into that temp copy.
if getattr(sys, "frozen", False):
    WEB = Path(sys._MEIPASS) / "web"           # type: ignore[attr-defined]
else:
    WEB = Path(__file__).resolve().parent.parent / "web"

_loop: asyncio.AbstractEventLoop | None = None
_sockets: set[WebSocket] = set()


#: Set by lifespan when the shop is configured. Exposed at /intake so "why has nothing
#: printed today" is answerable from the station rather than from a log file.
poller = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global _loop, poller
    _loop = asyncio.get_running_loop()
    if _fanout not in line.subscribers:
        line.subscribers.append(_fanout)

    # Scales. `attach_scales` existed since the first version and was called from
    # nowhere, so no bridge thread ever started: /scale/N answered -1 on every poll,
    # which station 17 reads as a reject, and the filling tablet's weights stayed
    # blank. It stays opt-in because the COM ports differ per bench.
    ports = _scale_ports_from_env()
    if ports:
        try:
            line.attach_scales(ports)
        except Exception as e:                          # noqa: BLE001
            # A missing pyserial or an unplugged adapter must not stop the expedition
            # bench, which needs no scales at all.
            print(f"[cbdoo] scales not attached: {type(e).__name__}: {e}")

    # WooCommerce intake. The PC pulls; see cbdoo/woo.py for why there is no webhook.
    poller = woo.from_env(line.import_order, already_known=_order_exists)
    if poller is not None:
        poller.start()

    # Carrier labels. The shop already books every parcel and already holds the label
    # (see cbdoo/carrier.py); this only reads it. When it is not configured the bench
    # prints its marked placeholder instead, which is the state today.
    labels = carrier.from_env()
    if labels is not None:
        line.carrier_label_source = labels.zpl_for

    yield

    if poller is not None:
        poller.stop()
    line.subscribers.remove(_fanout)


def _scale_ports_from_env() -> dict[str, tuple[str, str]]:
    """CBDOO_SCALES="1=COM3:kern,2=COM4:radwag" -> {"1": ("COM3", "kern"), ...}"""
    import os
    raw = os.getenv("CBDOO_SCALES", "").strip()
    ports: dict[str, tuple[str, str]] = {}
    for chunk in filter(None, (c.strip() for c in raw.split(","))):
        name, _, rest = chunk.partition("=")
        port, _, proto = rest.partition(":")
        if name and port:
            ports[name] = (port, proto or "generic")
    return ports


def _order_exists(order_no: str) -> bool:
    return line.conn.execute(
        "SELECT 1 FROM orders WHERE order_no=?", (order_no,)).fetchone() is not None


app = FastAPI(title="CBDOO line", version="0.1.0", lifespan=lifespan)

# Built at import so routes can close over it, but the DB file is only touched on first
# use — importing this module must not create a stray cbdoo.db in whatever directory a
# test or a script happened to run from.
line = LineService(Config.from_env(), connect_lazily=True)


def _fanout(msg: dict) -> None:
    """LineService publishes from whatever thread a station runs on; hop to the loop."""
    if _loop is None:
        return
    for ws in list(_sockets):
        asyncio.run_coroutine_threadsafe(_safe_send(ws, msg), _loop)


async def _safe_send(ws: WebSocket, msg: dict) -> None:
    try:
        await ws.send_json(msg)
    except Exception:
        _sockets.discard(ws)


@app.exception_handler(StationError)
async def _station_error(_, exc: StationError):
    # 409, not 500: the line is fine, the operator's action was refused. The tablets
    # show `detail` verbatim, so StationError messages are user-facing copy.
    return JSONResponse(status_code=409, content={"detail": str(exc)})


# --------------------------------------------------------------------------------------
# Payloads
# --------------------------------------------------------------------------------------


class OrderIn(BaseModel):
    order_no: str
    lines: list[dict]
    source_id: str | None = None
    carrier: str | None = None


class ScanIn(BaseModel):
    qr: str


class TareIn(BaseModel):
    qr: str
    tare_g: float


class WeightIn(BaseModel):
    qr: str
    grams: float


class CompleteIn(BaseModel):
    order_no: str
    photo_path: str | None = None


class PrinterIn(BaseModel):
    target: str


# --------------------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------------------


@app.post("/orders")
def import_order(body: OrderIn):
    return line.import_order(body.order_no, body.lines,
                             source_id=body.source_id, carrier=body.carrier)


@app.post("/session/compose")
def compose():
    return line.compose_session()


@app.post("/print/queue")
def print_queue(limit: int | None = None):
    return line.print_queue(limit=limit)


@app.post("/station/verify")
def verify(body: ScanIn):
    return line.verify_print(body.qr)


@app.post("/station/misprint")
def misprint(body: ScanIn):
    return line.mark_misprint(body.qr)


@app.post("/station/tare")
def tare(body: TareIn):
    return line.record_tare(body.qr, body.tare_g)


@app.post("/station/fill/live")
def fill_live(body: WeightIn):
    return line.fill_verdict(body.qr, body.grams)


@app.post("/station/fill/confirm")
def fill_confirm(body: WeightIn):
    return line.confirm_fill(body.qr, body.grams)


@app.post("/station/doublecheck")
def doublecheck(body: WeightIn):
    return line.double_check(body.qr, body.grams)


@app.post("/station/seal")
def seal(body: ScanIn):
    return line.seal(body.qr)


@app.post("/station/sort")
def sort(body: ScanIn):
    return line.sort(body.qr)


@app.get("/bin/{bin_id}")
def open_bin(bin_id: str):
    return line.open_bin(bin_id)


@app.post("/ship/pick/{line_id}")
def pick(line_id: int):
    return line.pick_extra(line_id)


@app.get("/ship/gate/{order_no}")
def gate(order_no: str):
    ok, missing = line.can_ship(order_no)
    return {"order_no": order_no, "can_ship": ok, "missing": missing,
            "photo": line.photo_url(order_no)}


@app.get("/ship/current")
def ship_current():
    """What the bench is holding. The tablet asks for this on load and after a sleep,
    instead of trying to replay a WebSocket it was not connected for."""
    return {"parcel": line.current_parcel(), "carriers": line.carrier_counts()}


@app.post("/ship/photo/{order_no}")
async def ship_photo(order_no: str, request: Request):
    """Raw JPEG body, not multipart.

    The only client is our own canvas.toBlob(), so a form encoder on both ends would
    be ceremony around a byte string that is already exactly what we want to write.
    """
    return line.save_photo(order_no, await request.body())


@app.get("/photos/{name}")
def photo_file(name: str):
    # Path components are refused outright rather than sanitised: every legitimate name
    # here was generated by LineService.photo_path, so anything else is a probe.
    if name != Path(name).name or not name.endswith(".jpg"):
        raise HTTPException(400, "bad photo name")
    path = Path(line.cfg.photos_dir) / name
    if not path.exists():
        raise HTTPException(404, "no photo")
    return FileResponse(path, media_type="image/jpeg")


@app.post("/ship/complete")
def complete(body: CompleteIn):
    return line.complete_order(body.order_no, body.photo_path)


@app.get("/carriers")
def carriers():
    return line.carrier_counts()


@app.get("/intake")
def intake_status():
    """Is the shop connected, and is it working?

    The question this answers is "no labels came out this morning, is that the shop,
    the poller, or genuinely no orders". Without it the answer lives in a console
    window nobody has open.
    """
    if poller is None:
        return {"connected": False,
                "reason": "CBDOO_WOO_URL / _KEY / _SECRET not set, so no shop is "
                          "configured. Orders can still be pushed to POST /orders.",
                "imported": 0, "last_error": None, "last_seen": None}
    return {"connected": True, "imported": poller.imported,
            "last_error": poller.last_error, "last_seen": poller.last_seen,
            "poll_seconds": poller.interval}


@app.post("/intake/poll")
def intake_poll_now():
    """Pull immediately instead of waiting out the interval. Used when someone places
    a test order and wants it on the line now."""
    if poller is None:
        raise HTTPException(409, "No shop configured (CBDOO_WOO_URL not set)")
    try:
        return {"imported": poller.poll_once()}
    except Exception as e:                              # noqa: BLE001
        raise HTTPException(502, f"Shop unreachable: {type(e).__name__}: {e}") from e


@app.get("/held")
def held_orders(limit: int = 50):
    """Pouches the line took in but cannot run, newest first.

    Every one of these is an order that will not ship complete until somebody acts, so
    it needs somewhere visible to live rather than only an event-log row.
    """
    rows = line.conn.execute(
        "SELECT ts, order_no, payload FROM events WHERE event='ORDER_HELD'"
        " ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
    import json as _json
    out = []
    for r in rows:
        payload = _json.loads(r["payload"]) if r["payload"] else {}
        out.append({"ts": r["ts"], "order_no": r["order_no"],
                    "reasons": payload.get("reasons", [])})
    return out


@app.get("/printer")
def printer_status():
    """Current target plus whatever USB printers Windows can see, for the devices
    page's settings form. No terminal, no editing a .bat file by hand."""
    return line.printer_status()


@app.post("/printer")
def printer_set(body: PrinterIn):
    return line.set_printer(body.target)


@app.post("/printer/test")
def printer_test():
    return line.test_printer()


@app.get("/net")
def net(port: int = 8000):
    """The URLs a tablet can use to reach this machine.

    The install check prints these. A browser cannot see its host's LAN address, and
    walking someone through ipconfig over the phone is the support call this replaces.
    """
    import socket
    urls = []
    for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
        ip = info[4][0]
        # 169.254.x is a link-local address from an unplugged NIC: never reachable
        # from the tablet, and offering it as a choice is how you pick the wrong one.
        if ip.startswith(("127.", "169.254.")):
            continue
        if f"http://{ip}:{port}" not in urls:
            urls.append(f"http://{ip}:{port}")
    return {"host": socket.gethostname(), "urls": urls}


@app.get("/scale/{name}", response_class=PlainTextResponse)
def scale(name: str):
    """Last settled weight in grams, as bare text.

    Plain text on purpose: the station-17 ESP32 calls this every cycle and parsing JSON
    on a microcontroller to extract one float is work for nothing. `-1` means no settled
    reading, which the firmware treats as a reject.
    """
    g = line.settled_weight(name)
    return f"{g:.2f}" if g is not None else "-1"


@app.get("/scales")
def scales():
    return {name: {"connected": b.connected,
                   "last": b.last.grams if b.last else None,
                   "settled": line.settled_weight(name)}
            for name, b in line.scales.items()}


@app.get("/pouch/{qr}")
def pouch(qr: str):
    from . import db
    row = db.get_pouch(line.conn, qr)
    if row is None:
        raise HTTPException(404, f"unknown pouch {qr}")
    return dict(row)


@app.get("/events")
def events(limit: int = 100, qr: str | None = None):
    sql = "SELECT * FROM events"
    args: tuple = ()
    if qr:
        sql += " WHERE qr=?"
        args = (qr,)
    sql += " ORDER BY id DESC LIMIT ?"
    rows = line.conn.execute(sql, (*args, limit)).fetchall()
    return [dict(r) for r in rows]


@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    _sockets.add(sock)
    try:
        while True:
            await sock.receive_text()  # tablets only listen; this keeps the socket open
    except WebSocketDisconnect:
        pass
    finally:
        _sockets.discard(sock)


@app.get("/fill")
def fill_page():
    return FileResponse(WEB / "fill.html")


@app.get("/ship")
def ship_page():
    """The bench. Runs on the laptop only: the camera, the pedal and the scanner are
    plugged into that machine, and getUserMedia needs the localhost secure context."""
    return FileResponse(WEB / "ship.html")


@app.get("/view")
def view_page():
    """The tablet. Read-only mirror of the bench: no devices, no buttons, no gate."""
    return FileResponse(WEB / "view.html")


@app.get("/devices")
def devices_page():
    """Install-time check: scanner, pedal and camera each prove themselves once."""
    return FileResponse(WEB / "devices.html")
