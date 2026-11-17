"""HTTP + WebSocket front door.

Stations POST, tablets subscribe. Run it:

    uvicorn cbdoo.api:app --host 0.0.0.0 --port 8000

The tablets load /fill and /ship from this same server, so there is no app to deploy and
no APK to sign: Fully Kiosk points at a URL and that is the whole deployment story.
"""

from __future__ import annotations

import asyncio
import os
import re
import socket
import sys
import threading
import time
import contextlib
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import carrier, db, douchette, pedale_globale, woo, zpl
from .distant import DEHORS
from .journal import crm_depuis_config, journal_depuis_config
from .poste import CAMERAS, Poste, source_depuis_config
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
# each socket with the loop of the server that accepted it (2026-10-07): port 8000 and Catherine's
# 8001 (run_station.py porte_distante) are two uvicorn servers, two loops, in one process
_sockets: dict[WebSocket, asyncio.AbstractEventLoop] = {}


#: Set by lifespan when the shop is configured. Exposed at /intake so "why has nothing
#: printed today" is answerable from the station rather than from a log file.
poller = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global _loop, poller, _sante, _internet_fil, _tailscale_fil, _lien_fil
    _loop = asyncio.get_running_loop()
    if _fanout not in line.subscribers:
        line.subscribers.append(_fanout)
    # one health line a minute in station.log, and the probe of this loop it reports (2026-10-07)
    _sonder(_loop)
    if _sante is None:
        _sante = threading.Thread(target=_veiller_sante, name="cbdoo-sante", daemon=True)
        _sante.start()
    if _internet_fil is None:   # the internet flag that line gives (2026-10-12)
        _internet_fil = threading.Thread(target=_veiller_internet, name="cbdoo-internet", daemon=True)
        _internet_fil.start()
    if _tailscale_fil is None:   # and Catherine's way in, Tailscale (2026-10-12)
        _tailscale_fil = threading.Thread(target=_veiller_tailscale, name="cbdoo-tailscale", daemon=True)
        _tailscale_fil.start()
    try:   # the label exports for the CRM: what an offline day left in the queue goes at start-up
        _crm()
    except Exception as e:   # noqa: BLE001  a bad config.json never stops the station; the next click tries again
        _noter(f"crm : file pas ouverte ({type(e).__name__}: {e})")
    if _lien_fil is None and _hote_public():   # her link asked from outside (2026-10-16); none from source
        _lien_fil = threading.Thread(target=_veiller_lien, name="cbdoo-lien", daemon=True)
        _lien_fil.start()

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

    # The expedition scanner in USB COM mode (Lukas, 2026-10-08): read here, whichever window is
    # in front. Automatic only in the station exe: a test or a run from source opens no port.
    try:
        reglage = _cfg_etiquettes().get("douchette_port", "auto" if getattr(sys, "frozen", False) else "")
    except (OSError, ValueError) as e:
        reglage = ""
        print(f"[cbdoo] douchette : config.json illisible ({e}), seul le mode clavier marche")
    # fond: the reader thread never waits on a Google reading (network#4). _scan: shown on « Vérifier les appareils »
    # instead while it is open (guard 2); each port found or lost goes to the device journal (guard 4)
    douchette.demarrer(reglage, lambda code: _scan(code, fond=True), exclus={p for p, _ in ports.values()},
                       dire=_douchette_dit)
    # the pedal from any window too (Lukas, 2026-10-13): F13 caught here, the bench window told
    try:
        globale = _cfg_etiquettes().get("pedale_globale", getattr(sys, "frozen", False))
    except (OSError, ValueError):
        globale = getattr(sys, "frozen", False)
    pedale_globale.demarrer(globale, _appui_pedale)

    # WooCommerce intake. The PC pulls; see cbdoo/woo.py for why there is no webhook.
    poller = woo.from_env(line.import_order, already_known=_order_exists)
    if poller is not None:
        poller.start()

    # Carrier labels. The shop already books every parcel and already holds the label
    # (see cbdoo/carrier.py); this only reads it. When it is not configured the bench
    # prints nothing, which is v1; a marked placeholder only prints if a fetch fails.
    labels = carrier.from_env()
    if labels is not None:
        line.carrier_label_source = labels.zpl_for

    yield

    if poller is not None:
        poller.stop()
    line.subscribers.remove(_fanout)
    _arreter_sonde()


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


@app.middleware("http")
async def _pages_jamais_en_cache(request: Request, call_next):
    """A Setup replaces the pages under windows left open, and Chrome may serve a reopened page
    from its cache: the old script then meets a newer station (2026-10-06). no-cache makes every
    load ask the station, which answers 304 when nothing changed."""
    reponse = await call_next(request)
    if reponse.headers.get("content-type", "").startswith(("text/html", "text/javascript")):
        reponse.headers["Cache-Control"] = "no-cache"
    return reponse

# Built at import so routes can close over it, but the DB file is only touched on first
# use: importing this module must not create a stray cbdoo.db in whatever directory a
# test or a script happened to run from.
line = LineService(Config.from_env(), connect_lazily=True)


def _fanout(msg: dict) -> None:
    """LineService publishes from whatever thread a station runs on; hop to each socket's own
    loop. One global loop wrote Catherine's 8001 socket from the 8000 thread (2026-10-07: rare
    AssertionError tracebacks, then her socket dropped)."""
    for ws, boucle in list(_sockets.items()):
        try:
            asyncio.run_coroutine_threadsafe(_safe_send(ws, msg), boucle)
        except RuntimeError:   # that server's loop is closed: its socket is gone with it
            _sockets.pop(ws, None)


# the bench windows' sockets (the one that runs the cameras says "banc" on its line): the pedal goes to
# them only, Catherine's page reloads on any message
_bancs: dict = {}
# the « Vérifier les appareils » pages' sockets (guard 1, Saad 2026-11-16: the page left open under the bench, the
# bench then "broken"). One says "test" on its line, from this laptop only (_local): the socket IS the lease, the
# window closes, the socket closes, the bench takes its devices back. No heartbeat to forget
_tests: dict = {}
# the last test socket out, how long before the bench takes the devices back: a camera chosen on the page reloads
# it, and a reload must not make the bench window reload and grab the cameras between the two (_test_moins)
GRACE_TEST_S = 3.0


def _vers(socks: dict, msg: dict) -> int:
    """`msg` to every socket of `socks` (_bancs, _tests), each on its own server's loop. How many it went to."""
    n = 0
    for ws, boucle in list(socks.items()):
        try:
            asyncio.run_coroutine_threadsafe(_safe_send(ws, msg), boucle)
            n += 1
        except RuntimeError:   # that server's loop is closed: its socket is gone with it
            socks.pop(ws, None)
    return n


_LOCAUX = ("localhost", "127.0.0.1", "::1")


def _local(sock: WebSocket) -> bool:
    """A socket of this laptop's own Chrome, for "test" and "banc": 127.0.0.1 or ::1, not come through the outside
    door (distant.Porte marks what it lets in: the tunnel reaches port 8001 from 127.0.0.1 too), and opened by a
    page of this station (review M2, M3, 2026-11-16: a browser sends any site's page's Origin and applies no CORS to
    sockets, so a WordPress admin page in the laptop's Chrome could otherwise pause the bench, or pass for its
    window). Any port: a test or the smoke runs the station on its own. Neither the tablet nor Catherine's page can
    ever pause the bench or stand for its window."""
    from urllib.parse import urlsplit
    try:
        origine = urlsplit(sock.headers.get("origin") or "").hostname
    except ValueError:   # a malformed Origin is no page of ours
        return False
    return (getattr(sock.client, "host", None) in ("127.0.0.1", "::1") and not sock.scope.get(DEHORS)
            and origine in _LOCAUX)


def _test_moins() -> None:
    """The last test socket closed GRACE_TEST_S ago (a Timer thread): still none, the test is over (Poste.test, which
    asks again under its lock). No bench built for it: none built, none paused. Never raises: a Timer thread's
    traceback is all it would leave."""
    try:
        if not _tests and poste is not None:
            poste.test(False, encore=lambda: bool(_tests))
    except Exception as e:   # noqa: BLE001
        _noter(f"appareils : fin du test pas notée ({type(e).__name__}: {e})")


def _fenetre_dit(ouverte: bool) -> None:
    """The bench window's first socket in, its last one out (guard 4): one journal line, and the status bar's red
    « Fenêtre du poste fermée » pushed to the tablet."""
    journal_appareils("fenêtre du poste ouverte sur le portable" if ouverte else "fenêtre du poste fermée sur le portable")
    if poste is not None:
        with contextlib.suppress(Exception):   # journaled: the 15 s refresh catches the screens up
            poste._change()


def _douchette_dit(texte: str) -> None:
    """The COM scanner found or lost (douchette.port_lu): journaled, and the status bar's chip pushed."""
    journal_appareils(texte)
    if poste is not None:
        with contextlib.suppress(Exception):
            poste._change()


def _scan(code: str, alt: str = "", fond: bool = False) -> dict:
    """Every scan, the COM scanner's (douchette, `fond`) and the keyboard's (POST /poste/scan), through one door (guard 2,
    2026-11-16). While « Vérifier les appareils » is open the code is shown there and the bench is never touched:
    before, the scan made to test the scanner silently opened that bin on the bench behind, and the test page, which
    only listens to the keyboard, never saw a COM scan at all."""
    if _tests:
        lu = " ".join(code.split())[:60]
        _vers(_tests, {"topic": "test_scan", "code": lu, "mode": "COM" if fond else "clavier"})
        journal_appareils(f"scan pendant le test : {lu} (montré au test, aucun bac ouvert)")
        return {"ok": True, "test": True}
    return _poste().scan(code, alt, fond=fond)


def _appui_pedale() -> None:
    """F13 from any window (pedale_globale): the bench window takes the photo. With the hot key the
    window's own key path never fires, so no bench window listening is said on the tablet, never a press
    lost in silence (the window closed, or reloading). Logged, so the press and its photo line
    (/poste/pedale) give the whole wait in station.log. « Vérifier les appareils » open (guard 2): the press is
    shown there instead, no photo; its own keydown never sees F13 either, the station catches it."""
    if _tests:
        _vers(_tests, {"topic": "test_pedale"})
        journal_appareils("pédale pendant le test (montrée au test, pas de photo)")
    else:
        bancs = _vers(_bancs, {"topic": "pedale"})
        with contextlib.suppress(Exception):   # a log that cannot be written never costs the press
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} pedale : appui" + ("" if bancs else ", fenetre du poste fermee"),
                  flush=True)
        if not bancs:
            _poste().dire("Pédale : la fenêtre du poste est fermée sur le portable. Ouvrez « Poste d'expédition »")
    # the status bar's « Pédale » time (guard 3), once the press is on its way: it never delays the photo
    with contextlib.suppress(Exception):
        _poste().appui()


async def _safe_send(ws: WebSocket, msg: dict) -> None:
    try:
        await ws.send_json(msg)
    except Exception:
        _sockets.pop(ws, None)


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


class CheckIn(BaseModel):
    verdict: str


class PosteScanIn(BaseModel):
    code: str
    alt: str = ""   # the same keys read in the scanner's own US layout (poste.html)


class RaisonIn(BaseModel):
    raison: str
    e1: str = ""   # the parcel on the tablet that sent it (Poste.pour); "" = a page before 2026-10-13


class ColisIn(BaseModel):
    e1: str = ""   # the same, for the bench's other actions on the open parcel


class NoteIn(BaseModel):
    note: str = ""


class VerdictIn(BaseModel):
    verdict: str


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
    return line.pick_line(line_id)


@app.get("/ship/gate/{order_no}")
def gate(order_no: str):
    ok, missing = line.can_ship(order_no)
    return {"order_no": order_no, "can_ship": ok, "missing": missing,
            "photo": line.photo_url(order_no)}


@app.get("/ship/current")
def ship_current():
    """What the bench is holding. The tablet asks for this on load and after a sleep,
    instead of trying to replay a WebSocket it was not connected for. `errors` are
    Catherine's Erreur verdicts, shown as red strips until she clicks Corrigé."""
    return {"parcel": line.current_parcel(), "carriers": line.day_counts(),
            "errors": line.check_errors()}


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
    if not path.exists() and name.endswith(".carte.jpg") and _PHOTO_POSTE.fullmatch(name):
        source = _faire_carte(path)
        if source is None:
            raise HTTPException(404, "no photo")
        if source != path:   # Pillow could not read it: the photo as it is, asked again next time
            return FileResponse(source, media_type="image/jpeg", headers={"Cache-Control": "no-cache"})
    if not path.exists():
        raise HTTPException(404, "no photo")
    # A bench photo's name is never used twice (Poste.pedale: <order>_<n> from poste_numeros, kept
    # when a test parcel is deleted; a label retake gets _etiquette2, 3...): the screens keep it for
    # good instead of fetching 3-12 MB again (2026-10-07). The old /ship flow's <order>.jpg is
    # rewritten by its next photo (LineService.save_photo), so it does not get this header.
    entetes = {"Cache-Control": "private, max-age=31536000, immutable"} if _PHOTO_POSTE.fullmatch(name) else None
    return FileResponse(path, media_type="image/jpeg", headers=entetes)


#: the names Poste.pedale and Poste.pedale_etiquette write, light copies and the cards' copies included
_PHOTO_POSTE = re.compile(r"[A-Za-z0-9_-]*_\d+(?:_etiquette\d*)?(?:\.apercu|\.carte)?\.jpg")

#: The bench card's copy (2026-11-03, the tablet slow with time): the card draws a photo ~530 x 300 device px
#: (a 1920 x 1200 tablet), the 2560 px light copy cost it 0.5-0.8 MB of Wi-Fi and 15 MB decoded a photo, and
#: Android's 20 MB web cache held only the last 13-20 parcels. 960 px: ~60 KB, 2 MB decoded, still 1.8x its box
CARTE_PX = 960
_carte_verrou = threading.Lock()   # ponytail: one for every photo (a build is 30-60 ms); the tablet and the laptop ask at once


def _faire_carte(cible: Path) -> Path | None:
    """Writes <base>.carte.jpg from <base>.apercu.jpg (else the original), once: Poste._photos names it, the
    first screen to draw the card makes it. Returns the card, or the source when Pillow cannot read it (served
    as it is, as before), or None when the photo is not there at all."""
    base = cible.name[:-len(".carte.jpg")]
    source = next((s for s in (cible.with_name(base + ".apercu.jpg"), cible.with_name(base + ".jpg")) if s.exists()),
                  None)
    if source is None:
        return None
    with _carte_verrou:
        if cible.exists():   # the other screen made it while this one waited
            return cible
        tmp = cible.with_name(cible.name + ".tmp")
        try:
            from PIL import Image
            with Image.open(source) as im:
                k = CARTE_PX / max(im.size)
                if k < 1:   # libjpeg decodes at 1/2 or 1/4 straight away: a 4K original costs 60 ms, not 300
                    im.draft("RGB", (round(im.width * k), round(im.height * k)))
                petite = im.convert("RGB")
                petite.thumbnail((CARTE_PX, CARTE_PX))
                petite.save(tmp, "JPEG", quality=80)
            os.replace(tmp, cible)   # whole or not at all: a screen never gets half a file
        except Exception:   # noqa: BLE001  a photo Pillow cannot read still shows, as before
            with contextlib.suppress(OSError):   # held by another program: left for the next build to replace
                tmp.unlink(missing_ok=True)
            # deleted meanwhile (« Test du poste »): a 404, never a 500 for a file that is gone
            return source if source.exists() else None
    return cible


@app.post("/ship/complete")
def complete(body: CompleteIn):
    return line.complete_order(body.order_no, body.photo_path)


@app.get("/carriers")
def carriers():
    return line.day_counts()


@app.get("/check/queue")
def check_queue():
    """Catherine's page: the oldest unchecked finished parcel, and the open errors."""
    return line.check_queue()


@app.post("/check/{order_no}")
def check_verdict(order_no: str, body: CheckIn):
    """OK, ERROR, or OK again as Corrigé. ERROR puts a red strip on the tablet."""
    return line.record_check(order_no, body.verdict)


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
    These are workshop addresses only: Catherine's way in is /lien, not one of these.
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


@app.get("/lien")
def lien():
    """Catherine's link, assembled rather than dictated.

    She is in the Philippines: her way in is the laptop's Tailscale Funnel address plus the
    key, never a LAN address. A key retyped with one character missing fails in a way nobody
    can read over WhatsApp, so the install page prints the whole thing ready to copy.
    """
    import os

    from .distant import PARAM, adresse_funnel
    secret = getattr(app.state, "cle_distante", None)
    cle_sav = getattr(app.state, "cle_sav", None)   # Jay's: opens /sav only
    # her address is the Cloudflare tunnel (2026-10-16); the Funnel, when it is up, is the spare
    funnel = adresse_funnel(int(os.environ.get("CBDOO_PORT_DISTANT", "8001")))
    hote = _hote_public() or funnel
    return {"pret": bool(secret and hote), "hote": hote,
            "url": f"https://{hote}/controle?{PARAM}={secret}" if secret and hote else None,
            "url_sav": f"https://{hote}/sav?{PARAM}={cle_sav}" if cle_sav and hote else None,
            "secours": f"https://{funnel}/controle?{PARAM}={secret}" if secret and funnel and funnel != hote else None,
            # what _veiller_lien last saw from outside: None = not asked (yet) or not known, else ok and since
            "verifie": _verifie(dict(_lien)) if _lien_fil is not None else None}


def _verifie(s: dict) -> dict | None:
    return None if s["ok"] is None else {"ok": s["ok"], "depuis": s["depuis"], "erreur": s["erreur"]}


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
    boucle = asyncio.get_running_loop()   # 8000's or 8001's: _fanout sends on this one
    _sockets[sock] = boucle
    try:
        while True:
            # the bench's tablet pings every 5 s (2026-10-07): the answer tells it the line is alive,
            # and a socket dropped by one failed send gets its updates back instead of going deaf
            texte = await sock.receive_text()
            if texte == "ping":
                _sockets[sock] = boucle
                await sock.send_json({"topic": "pong"})
            elif texte == "banc" and _local(sock):   # the bench window that runs the cameras: the pedal goes to it
                if sock not in _bancs:   # said again by the same window (poste.html): no change
                    premiere = not _bancs
                    _bancs[sock] = boucle
                    if premiere:
                        await run_in_threadpool(_fenetre_dit, True)
            elif texte == "test" and _local(sock) and sock not in _tests:   # « Vérifier les appareils » (guard 1)
                _tests[sock] = boucle
                await run_in_threadpool(lambda: _poste().test(True))   # already open (a reload): nothing said
    except WebSocketDisconnect:
        pass
    finally:
        _sockets.pop(sock, None)
        if _bancs.pop(sock, None) is not None and not _bancs:
            await run_in_threadpool(_fenetre_dit, False)
        if _tests.pop(sock, None) is not None and not _tests:
            threading.Timer(GRACE_TEST_S, _test_moins).start()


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


@app.get("/check")
def check_page():
    """Catherine's remote double check, from her own computer on the same Wi-Fi."""
    return FileResponse(WEB / "check.html")


# --------------------------------------------------------------------------------------
# The expedition station v1 (Lukas's mockup): cbdoo/poste.py, web/poste.html
# --------------------------------------------------------------------------------------

poste: Poste | None = None
_poste_lock = threading.Lock()
_crm_file = [None, False]   # [the CRM queue or None, built yet]
_crm_lock = threading.Lock()


def _crm():
    """The queue of label exports for the CRM's « Commandes » (export number + bin per order, Karol
    2026-10-20). None while config.json has no crm_url. Same queue as the parcel journal, its own table:
    a click only writes a row, a thread sends it, retried while the CRM or the internet is down."""
    with _crm_lock:
        if not _crm_file[1]:
            # marked built only once it is: a database locked at start-up retries on the next click
            _crm_file[0] = crm_depuis_config(_config_feuille(), line.cfg.db_path, line.cfg.photos_dir)
            _crm_file[1] = True
            if _crm_file[0] is not None:
                threading.Thread(target=_crm_file[0].run, name="cbdoo-crm", daemon=True).start()
        return _crm_file[0]


def _crm_noter(c) -> None:
    """Never a stop for the labels: a queue that cannot be written is said in station.log only.
    `c`: the message, or a function that builds it (so building it is inside the guard too)."""
    try:
        c = c() if callable(c) else c
        q = _crm()
        if q is not None:
            q.noter(dict(c, ref=f"{c['type']} {c['id']}"))
    except Exception as e:   # noqa: BLE001
        _noter(f"crm : export {c.get('id')} pas mis en file ({type(e).__name__}: {e})")


def _config_feuille() -> Path:
    """The label button's config.json (which sheet, which key). CBDOO_FEUILLE overrides."""
    import os
    if os.getenv("CBDOO_FEUILLE"):
        return Path(os.environ["CBDOO_FEUILLE"])
    base = (Path(sys.executable).parent if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parents[2])
    return base / "label_button" / "config.json"


def _renvois_path() -> Path:
    """The last « Préparer »'s renvois, as the bench reads them (cbdoo/renvois.py), beside the memo."""
    return _memo_etiquettes().parent / "renvois_poste.json"


def _source_poste(feuille):
    """The bench's reading: the sheet's orders, then the renvois of the last « Préparer » (no sheet row:
    they come from the CRM). None stays None: a station with no sheet reads nothing."""
    if feuille is None:
        return None
    from . import renvois
    from .poste import transporteur

    def lire():
        commandes = feuille()
        return commandes + [dict(f, e2=transporteur(f.get("e2", "")))
                            for f in renvois.du_poste(_renvois_path(), {c["e1"] for c in commandes})]
    return lire


def _ajouter_renvois(button, cfg, sheet, r, deja, premier, warnings) -> list | None:
    """The CRM's renvois added to a version A click's result `r` (labels, bins, orders): the bench's parcels
    for them, [] when there is none, None when "renvois_depuis" is not set (the feature is off: the bench's
    file is left alone). Never raises: the day's labels never wait on the CRM."""
    from datetime import date
    from . import renvois

    if not (cfg.get("renvois_depuis") and cfg.get("crm_url")):
        return None
    try:
        lus = renvois.lire(cfg["crm_url"], cfg.get("crm_cle", ""), str(cfg["renvois_depuis"]), date.today())
        # no order got a bin (all done by hand): the renvois take the bins the export was given
        dernier = button.last_bin(r["active"], r["bins"].values())
        # on the bench already and not in the memo: a click whose memo could not be written (its stickers
        # are printed). ponytail: the file is replaced at the next click, so that covers one click only;
        # the memo is the lasting guard, and a disk that refuses it is said on the page
        deja = set(deja) | {f["e1"] for f in renvois.du_poste(_renvois_path())}
        plus = renvois.preparer(button, lus, deja, r["active"], dernier, premier if not dernier else "",
                                lambda: button.read_products(sheet))
    except Exception as err:  # noqa: BLE001  CRM down, a bad answer, the sheet's base unreadable mid-way
        _noter(f"renvois : pas lus ({type(err).__name__}: {err})")
        warnings.append(f"Renvois du CRM pas lus ({' '.join(str(err).split())[:100]}) : cet export part sans "
                        "eux, ils viendront au prochain « Préparer ». D'ici là, préparez-les à la main.")
        return []
    r["labels"] += plus["labels"]
    button._sort_bags(r["labels"])
    r["bins"].update(plus["bins"])
    r["orders"] = set(r["orders"]) | set(plus["bins"])
    warnings.extend(plus["dits"])
    return plus["fiches"]


def _renvois_noter(fiches, tour: str, commandes, warnings) -> None:
    """The bench's file after a click that wrote its labels. `fiches` None (version B, or the feature off):
    the file goes, so the renvois of an older click never stay listed under a paste that is not theirs."""
    from . import renvois
    if fiches is None:
        renvois.effacer(_renvois_path())
        return
    try:
        renvois.noter(_renvois_path(), tour, [o for o in commandes if not renvois.est_renvoi(o)], fiches)
    except OSError as err:
        _noter(f"renvois : pas notés pour le poste ({type(err).__name__}: {err})")
        if fiches:
            warnings.append(f"Renvois : le poste d'emballage n'a pas pu les noter ({err}) : leurs étiquettes sont "
                            "dans le fichier, mais leurs bacs ne s'ouvriront pas au scan. Préparez-les à la main.")


def _planning_avec_renvois(postes: dict) -> dict:
    """The sheet's planning plus the renvois of the click it belongs to (the bench's file: the last
    « Préparer »'s, and only while the sheet still lists one of that click's orders, as the bench reads
    it). Never a reason for the planning to fail: what cannot be read is one line of station.log, and
    the planning goes out as the sheet has it."""
    from . import renvois
    from .poste import button, transporteur
    try:
        commandes = {button.cell_text(r[5]) for lignes in postes.values() for r in lignes if len(r) > 5}
        fiches = renvois.du_poste(_renvois_path(), commandes)
        return renvois.au_planning(postes, fiches, button.LISTING_WIDTH, transporteur) if fiches else postes
    except Exception as err:  # noqa: BLE001
        _noter(f"renvois : pas ajoutés au planning ({type(err).__name__}: {err})")
        return postes


def _poste() -> Poste:
    """Built on first use, like `line`'s connection: importing this module must not read a
    Google Sheet. The first page to open (the laptop's, at start-up) starts the readings in
    the background (Poste.suivre, the first one at once), so that page answers at once."""
    global poste
    with _poste_lock:
        if poste is None:
            labels = carrier.from_env()   # the shop's own carrier label, printed on the scan (v2)
            # every finished parcel's row + photo for CBDOO's sheet, once the script is deployed
            journal = journal_depuis_config(_config_feuille(), line.cfg.db_path, line.cfg.photos_dir)
            poste = Poste(db.connect(line.cfg.db_path), line.cfg.photos_dir,
                          source=_source_poste(source_depuis_config(_config_feuille())),
                          publish=lambda etat: _fanout({"topic": "poste", "etat": etat}),
                          etiquette=labels.zpl_for if labels is not None else None,
                          imprimer=lambda z: line.printer(z),  # the devices page's printer
                          journal=journal,
                          note_site=_note_site(), notes_site=_notes_site(),
                          # the tablet's « Réimprimer l'étiquette transporteur » only where the plugin is on
                          transporteur_actif=_boutique_etiquettes() is not None,
                          au_scan=_etiquette_au_scan, au_scan_on=_au_scan,
                          camera_on=lambda: _options()["camera_qr"],
                          camera_demande=lambda: _options()["camera_confirmer"],
                          # the guards (2026-11-16): the morning check on the real station, never in a test
                          matin=lambda: True, options=_options, fenetre=lambda: bool(_bancs),
                          noter=journal_appareils, matin_fini=_matin_fini)
            if poste.source is not None:
                threading.Thread(target=poste.suivre, daemon=True).start()
            if poste.notes_site is not None:   # Jay's notes written after the export, every minute
                threading.Thread(target=poste.suivre_notes, daemon=True).start()
            if journal is not None:
                threading.Thread(target=journal.run, daemon=True).start()
            # the 18h recap to Lukasz (D col 33): Slack when "recap_slack" is set, else a file; its pickup
            # cutoff in recap_reglages.json beside the database ({"controle_avant": "14:40"}, 14:00 without)
            from .recap import Recap
            memo = Path(line.cfg.db_path).parent / "recap_envoye.txt"
            threading.Thread(target=Recap(poste.conn, poste.lock, _cfg_etiquettes, memo,
                                          _etiquettes_out(_cfg_etiquettes()),
                                          reglages=memo.parent / "recap_reglages.json").run,
                             daemon=True).start()
            # the nightly backup (2026-10-27): database, logs, journal.csv to Drive through the journal's script.
            # Never a reason for the bench not to open: said in station.log, tried again at the next start
            try:
                from . import logs
                from .sauvegarde import sauvegarde_depuis_config
                s = sauvegarde_depuis_config(_config_feuille(), line.cfg.db_path, logs.dossier(line.cfg.db_path),
                                             lambda: _etiquettes_out(_cfg_etiquettes()) / "journal.csv")
                if s is not None:
                    threading.Thread(target=s.run, name="cbdoo-sauvegarde", daemon=True).start()
            except Exception as e:   # noqa: BLE001
                _noter(f"sauvegarde : pas démarrée ({type(e).__name__}: {e})")
    return poste


@app.get("/poste")
def poste_page():
    """The station: the tablet opens /poste, the laptop /poste?appareils=1."""
    return FileResponse(WEB / "poste.html")


@app.get("/poste/etat")
def poste_etat():
    return _poste().etat()


@app.get("/poste/client/{e1}")
def poste_client(e1: str):
    """The customer's name of an order the station loaded, for the reprint screen's search."""
    return {"commande": e1, "client": _poste().client(e1.strip())}


@app.post("/poste/scan")
def poste_scan(body: PosteScanIn):
    return _scan(body.code, body.alt)


@app.post("/poste/compte/{n}")
def poste_compte(n: int, body: ColisIn = ColisIn()):
    """"Nombre de produit ?": the packer's count of the bags in the bin."""
    p = _poste()
    return p.pour(body.e1, lambda: p.compter(n))


class MainIn(BaseModel):
    e1: str


@app.post("/poste/parti-a-la-main")
def poste_parti_a_la_main(body: MainIn):
    """« Parti à la main » on a line of the « Pas validés » list (Saad, 2026-10-13)."""
    return _poste().parti_a_la_main(body.e1.strip())


@app.post("/poste/recompter")
def poste_recompter(body: ColisIn = ColisIn()):
    """A touch on the red « Compté X, attendu Y »: the count asked again (Lukas, 2026-10-13)."""
    p = _poste()
    return p.pour(body.e1, p.recompter)


@app.post("/poste/coche/{i}")
def poste_coche(i: int, body: ColisIn = ColisIn()):
    p = _poste()
    return p.pour(body.e1, lambda: p.coche(i))


@app.post("/poste/pedale")
async def poste_pedale(request: Request, apercu: int = 0, etiquette: int = 0, etiquette_apercu: int = 0,
                       etiquette_manque: str = "", suite: str = "", etiquette_seule: int = 0, ms: str = ""):
    """Raw JPEG body from the laptop's camera, like /ship/photo. With ?apercu=N the body starts
    with the N-byte light copy for the screens, then the original: one request, no multipart.
    The second camera (the shipping label, 2026-10-04) comes after, in the same press:
    ?etiquette_apercu=A&etiquette=J, its A-byte light copy then its J-byte original, last.
    ?ms=P-C: the bench's own times for this press (photo, light copy), logged with the station's."""
    debut = time.perf_counter()
    try:
        return await _poste_pedale(request, apercu, etiquette, etiquette_apercu, etiquette_manque, suite,
                                   etiquette_seule)
    finally:
        # "images still slow" (2026-10-13): one line a press, so the slow part is read, not guessed
        if re.fullmatch(r"\d{1,6}-\d{1,6}", ms):
            p, c = ms.split("-")
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} pedale : {'etiquette' if etiquette_seule else 'colis'} "
                  f"photo {p} ms, copie {c} ms, envoi+poste {round((time.perf_counter() - debut) * 1000)} ms",
                  flush=True)


async def _poste_pedale(request, apercu, etiquette, etiquette_apercu, etiquette_manque, suite, etiquette_seule):
    corps = await request.body()
    n, a2, j2 = max(apercu, 0), max(etiquette_apercu, 0), max(etiquette, 0)
    # the body is read here, the rest (files, the bench's lock) in a worker thread: the loop that
    # pushes both screens must never wait on them (2026-10-07, both screens slow for minutes)
    if etiquette_seule:   # the second press: the label camera's still alone (2026-10-05)
        if n > len(corps):
            raise StationError("Photo coupée en route : appuyez de nouveau sur la pédale")
        return await run_in_threadpool(_poste().pedale_etiquette, corps[n:], corps[:n] or None,
                                       etiquette_manque[:40])
    if n + a2 + j2 > len(corps):
        raise StationError("Photo coupée en route : appuyez de nouveau sur la pédale")
    fin = len(corps) - a2 - j2
    return await run_in_threadpool(_poste().pedale, corps[n:fin], corps[:n] or None,
                                   corps[fin + a2:] if j2 else None, corps[fin:fin + a2] or None,
                                   etiquette_manque="" if j2 else etiquette_manque[:40],
                                   suite_etiquette=suite == "etiquette")


@app.get("/poste/termines")
def poste_termines():
    """Today's finished parcels, for « Test du poste »: a test parcel can be taken off."""
    return {"colis": _poste().termines()}


@app.get("/poste/pas-valides")
def poste_pas_valides():
    """The day's orders never validated on the bench, by sack, with bin and stage: who is missing from
    « Aujourd'hui : 82 / 94 » (Michal, 2026-10-08). The tablet's « Pas validés » list, read only."""
    return _poste().pas_valides()


class SupprimerIn(BaseModel):
    e1: str


@app.post("/poste/supprimer")
def poste_supprimer(body: SupprimerIn):
    return _poste().supprimer(body.e1.strip())


class VitesseIn(BaseModel):
    qui: Literal["tablette", "portable"]
    depuis_min: int = Field(0, ge=0, le=10**6)
    rendus: int = Field(0, ge=0, le=10**7)
    rendu_moy_ms: int = Field(0, ge=0, le=10**7)
    rendu_max_ms: int = Field(0, ge=0, le=10**7)
    retard_max_ms: int = Field(0, ge=0, le=10**7)
    tas_mo: int | None = Field(None, ge=0, le=10**6)
    coupures: int = Field(0, ge=0, le=10**6)


@app.post("/poste/vitesse")
def poste_vitesse(body: VitesseIn, request: Request):
    """A bench screen's last 5 minutes (2026-11-03, the tablet slow with time): its redraws, how late its 1 s
    tick ran, its JS memory, its dropped lines. One line in station.log beside « sante », per screen (its IP)."""
    b = body
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} vitesse {b.qui} {request.client.host if request.client else '?'} : "
          f"ouverte depuis {b.depuis_min} min, {b.rendus} rendus (moy {b.rendu_moy_ms} ms, max {b.rendu_max_ms} ms), "
          f"retard {b.retard_max_ms} ms au pire, memoire JS {'?' if b.tas_mo is None else f'{b.tas_mo} Mo'}, "
          f"{b.coupures} coupures", flush=True)
    return {"ok": True}


@app.post("/poste/qr")
async def poste_qr(request: Request, w: int, h: int):
    """One camera frame from the laptop as raw grey pixels (w x h bytes): every doypack QR in
    it, and the open parcel ticked when all its bags are seen (Poste.camera)."""
    from . import qrcam
    gris = await request.body()

    def lire():   # 4 frames a second: zxing and the bench's lock in a worker, never on the loop
        try:
            lu = qrcam.lire(gris, w, h)
        except ValueError as e:
            raise StationError(f"Image caméra illisible : {e}") from e
        b = qrcam.bilan([c["texte"] for c in lu["codes"]])
        _poste().camera(b)
        return {**lu, "bilan": b}
    return await run_in_threadpool(lire)


@app.get("/camera")
def camera_page():
    """The camera test: what the bench camera reads, live, with no order open. Laptop only."""
    return FileResponse(WEB / "camera.html")


@app.post("/poste/quitter")
def poste_quitter():
    """"Retour au scan": the open parcel closes, nothing recorded; photographed and not validated,
    the tablet asks first."""
    return _poste().quitter()


@app.post("/poste/basculer")
def poste_basculer(body: dict):
    """The answer to "Passer au bac X ?": {"oui": true} opens X, anything else stays. A parcel
    photographed and not validated: {"oui": true, "valider": true} = « Valider puis passer au bac X ».
    "e1": the parcel the tablet showed (Poste.pour)."""
    p = _poste()
    return p.pour(body.get("e1"), lambda: p.basculer(body.get("oui") is True, body.get("valider") is True))


@app.post("/poste/valider")
def poste_valider(body: ColisIn = ColisIn()):
    p = _poste()
    return p.pour(body.e1, p.valider)


@app.post("/poste/nepart")
def poste_nepart(body: RaisonIn):
    p = _poste()
    return p.pour(body.e1, lambda: p.ne_part_pas(body.raison))


@app.post("/poste/etiquette")
def poste_etiquette():
    """Réimprimer: the open parcel's carrier label, again."""
    return _poste().reimprimer()


@app.post("/poste/corriger/{e1}")
def poste_corriger(e1: str):
    """The packer touches a red band: the parcel reopens for a new photo."""
    return _poste().corriger(e1)


@app.post("/poste/regler")
def poste_regler(body: ColisIn = ColisIn()):
    """« Cas réglé », confirmed, on a parcel opened from its error: closed everywhere, the team's OK."""
    p = _poste()
    return p.pour(body.e1, p.regler)


@app.post("/poste/manquant")
def poste_manquant(body: ColisIn = ColisIn()):
    """« Manquant », confirmed: the bags not ticked are missing, the order stays in its bin."""
    p = _poste()
    return p.pour(body.e1, p.manquant)


class JourIn(BaseModel):
    jour: str              # "YYYY-MM-DD", a packing day of « À garder »
    e1s: list[str] = []    # the parcels its question counted: none other is marked


@app.post("/poste/controler-jour")
def poste_controler_jour(body: JourIn):
    """« Marquer contrôlés », confirmed: a day's parcels Catherine could not check, OK by the team."""
    return _poste().controler_jour(body.jour.strip(), [e.strip() for e in body.e1s])


@app.get("/poste/rapport/{transporteur}")
def poste_rapport(transporteur: str):
    """A footer sack touched (Michal, 2026-10-26): its orders with bin, where each is, and the label export
    it came in (« 2e export (11:32) », numbered by day from journal.csv), by export then bin. « export
    inconnu » when no journal line names it (a version B click, journal.csv lost). Only clicks that wrote their
    labels count, the ones with a dated copy in historique\\: a click stopped on « à compléter » or Excel also
    leaves journal lines, and a cancelled one loses its copy (review 2026-10-27: « 2e » for the first export)."""
    from collections import Counter
    p = _poste()
    colis, aujourdhui = p.rapport(transporteur), p._jour()
    try:
        cfg = _cfg_etiquettes()
        ecrits = {_cle_clic(f.name) for f in _historique(cfg)}
        clics = {k: v for k, v in _clics(cfg).items() if k in ecrits}
    except Exception as e:   # noqa: BLE001  a bad config.json never hides the report: no export numbers
        _noter(f"rapport : exports pas lus ({type(e).__name__}: {e})")
        clics = {}
    export, rang = {}, Counter()
    for cle in sorted(clics):      # later clicks last: an order exported twice keeps its last export
        rang[cle[:10]] += 1
        n = rang[cle[:10]]
        jour = "" if cle[:10] == aujourdhui else f" du {cle[8:10]}/{cle[5:7]}"
        for e1 in clics[cle][1].values():
            export[e1] = (cle, f"{n}{'er' if n == 1 else 'e'} export{jour} ({cle[11:13]}:{cle[13:15]})")
    for c in colis:
        c["export"] = export.get(c["e1"], ("", "export inconnu"))[1]
    colis.sort(key=lambda c: export.get(c["e1"], ("~",))[0])   # stable: by bin within an export
    return {"transporteur": transporteur, "colis": colis}


@app.post("/poste/sav/etiquette/{i}")
def poste_sav_etiquette(i: int, body: ColisIn = ColisIn()):
    """« Imprimer l'étiquette » on line i of the open parcel, a bag Jay added after the export: one
    sticker on the doypack Zebra, as « Imprimer une étiquette produit » prints it. The tablet's state
    back, the result said in its flash."""
    return _poste().imprimer_sav(i, lambda nom, g, bac, commande: _imprimer_unique(nom, g, 1, bac, commande),
                                 body.e1)


@app.post("/poste/etiquette-transporteur")
def poste_etiquette_transporteur(request: Request, body: ColisIn = ColisIn()):
    """« Réimprimer l'étiquette transporteur » on the tablet (Lukas, 2026-10-14): the open parcel's carrier
    label, already made, printed again. Never a booking. The tablet's state back, the result in its flash.
    Catherine's key never opens it (distant.pour_controle): her link cannot print."""
    return _poste().reimprimer_transporteur(lambda e1: _reimprimer_transporteur(request, e1), body.e1)


class FinJourneeIn(BaseModel):
    forcer: bool = False


@app.post("/poste/fin_journee")
def poste_fin_journee(body: FinJourneeIn):
    """« Fin de journée »: Catherine's page says no more parcels today. Orders not validated yet
    come back as "fin_refus" first; {"forcer": true} is the team's « Oui, fin de journée »."""
    return _poste().fin_journee(body.forcer)


@app.post("/poste/rouvrir")
def poste_rouvrir():
    """« Rouvrir la journée »."""
    return _poste().rouvrir_journee()


# -- Étiquettes du jour: the label button, one click on the laptop (label_button/button.py)

_etiquettes_lock = threading.Lock()
#: the last « Préparer »'s time, to the second. Its dated copy in historique\ and its journal.csv lines are named by
#: it: two clicks in the same minute shared one name, and round 1's copy was overwritten by round 2's (verify 2)
_dernier_clic: list = [None]


def _heure_du_clic():
    """Now to the second, always after the previous click's: the lock runs one click at a time, so no two
    clicks of this process ever get the same dated name."""
    from datetime import datetime, timedelta
    now = datetime.now().replace(microsecond=0)
    if _dernier_clic[0] is not None and now <= _dernier_clic[0]:
        now = _dernier_clic[0] + timedelta(seconds=1)
    _dernier_clic[0] = now
    return now


def _nom_copie(now) -> str:
    """A click's dated copy of EXPORT ETIQUETTE.xlsx in historique\\: "2026-10-13 070512 EXPORT ETIQUETTE.xlsx"."""
    from .poste import button
    return f"{now:%Y-%m-%d %H%M%S} {button.LABEL_FILE}"


@app.get("/etiquettes")
def etiquettes_page():
    return FileResponse(WEB / "etiquettes.html")


class EtiquettesIn(BaseModel):
    premier_bac: str = ""   # given = version A (the button pastes); empty = version B (reads)
    # what the page asked and the worker typed, sent back with the same click (2026-10-06): the
    # fields the sheet left empty, {product: {field: value}} ("" = leave it blank) ...
    valeurs: dict[str, dict[str, str]] = {}
    sans: list[str] = []    # ... and the orders the shop disagrees with, left out of this export
    page: int = 0           # 2 = a page that can ask; 0 = a window opened before that Setup (F5)


def _etiquettes_setup():
    """(button module, config, sheet, may the button paste?) from label_button/config.json."""
    import json
    from .poste import button
    global _version_vue

    path = _config_feuille()
    if not path.exists():
        raise button.LabelError("feuille non configurée sur ce poste.")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if not cfg.get("spreadsheet_id"):
        raise button.LabelError(f"pas d'ID de feuille dans {path}.")
    sheet = button.GoogleSheet(cfg["spreadsheet_id"],
                               path.parent / cfg.get("credentials", "private/service_account.json"))
    try:
        button.guard_copy(sheet, bool(cfg.get("allow_live_sheet")))
        colle = True
    except button.LabelError:
        colle = False   # the real sheet without Lukas's OK: version B, the team pastes by hand
    _version_vue = "A" if colle else "B"
    return button, cfg, sheet, colle


#: what the last sheet read said, « A » or « B »: the version an answer gives while Google is out of reach
_version_vue: str | None = None


def _version_connue() -> str | None:
    """« A » or « B » without reading the sheet: a page reloaded during the 2026-10-12 outage showed the
    version B steps (« Collez l'export dans la feuille ») for want of an answer. A when config.json lets
    the button paste into the real sheet (guard_copy never refuses it then), else what the last read
    said; None = not known yet, and the page never takes that for B."""
    try:
        if _cfg_etiquettes().get("allow_live_sheet"):
            return "A"
    except (OSError, ValueError):   # an unreadable config.json: the click itself says so
        pass
    return _version_vue


def _hors_ligne(err) -> dict:
    """What an answer adds when Google cannot be reached (button.SansInternet): a 200 the page reads and
    says as it is, never a bare 500, and always the version, so the page keeps its own steps."""
    return {"sans_internet": True, "titre": err.titre, "version": _version_connue()}


@app.get("/listing")
def listing():
    """PROCESS CBDOO section 10 étape 1: the picking list per poste, read from the sheet's
    pivot (read only), ready for one Ctrl+P on "Imprimante Logistique"."""
    from datetime import datetime
    from .poste import button

    try:
        _, cfg, sheet, _ = _etiquettes_setup()
        rows, boxes = button.read_listing(sheet)
    except (button.LabelError, button.SansInternet) as err:
        return HTMLResponse(f"<p>Listing impossible : {err}</p>", status_code=503)
    # the header cut to A:M as the print takes it: the same visible columns, and one shape for the kept planning
    header = button.pad(rows[0] if rows else [], button.LISTING_WIDTH)[:button.LISTING_WIDTH]
    # kept only when its export has none yet: the screen never replaces what was printed (its number, its time)
    plan = _planning_garder(cfg, header, _planning_avec_renvois(button.picking_list(rows, boxes)),
                            datetime.now().strftime("%d/%m"), remplacer=False)
    return HTMLResponse(button.listing_html(plan["entete"], plan["postes"], plan["export"]))


class PlanningIn(BaseModel):
    export: str = ""   # the export number on top of each page; empty = today's date, as /listing
    tape: bool = False   # the page's number was typed by hand (not the day's date it fills in by itself)


@app.post("/listing/imprimer")
def listing_imprimer(body: PlanningIn | None = None):
    """Le planning des commandes straight to "Imprimante Logistique": one click, no print
    window (Lukas, Export 2, 2026-09-30). Same rows as /listing."""
    from datetime import datetime
    from .poste import button

    numero = ((body.export if body else "") or "").strip()
    try:
        _, cfg, sheet, _ = _etiquettes_setup()
        rows, boxes = button.read_listing(sheet)
    except button.LabelError as err:
        return {"ok": False, "problems": [f"Planning impossible : {err}"]}
    except button.SansInternet as err:   # never a planning without its box catalogue: nothing printed...
        # ...but the one kept for this round's export, as it was built (Lukas, 2026-10-14: the PC rebooted and the
        # planning was gone): no internet after a restart, and step 4 still prints it
        cfg = _cfg_etiquettes()
        plan = _planning_lire(cfg, (_tournee_lire() or {}).get("fichier", ""))
        if plan is None:
            return {"ok": False, "problems": [f"Planning impossible : {err}"], **_hors_ligne(err)}
        # its own number, unless one was typed: a page reopened after the restart fills in today's date by itself
        r = _planning_imprimer(cfg, plan, numero if body and body.tape else "")
        if r["ok"]:
            _tournee_etape("4")
            r["avertissements"] = [f"Pas d'internet : c'est le planning gardé le {plan['quand'][8:10]}/"
                                   f"{plan['quand'][5:7]} à {plan['quand'][11:16]}, tel qu'il était."]
        return r
    postes = _planning_avec_renvois(button.picking_list(rows, boxes))
    if not postes:
        return {"ok": False, "problems": ["Aucune commande dans le listing : rien n'est imprimé."]}
    header = button.pad(rows[0] if rows else [], button.LISTING_WIDTH)[:button.LISTING_WIDTH]
    plan = _planning_garder(cfg, header, postes, numero or datetime.now().strftime("%d/%m"), remplacer=True)
    r = _planning_imprimer(cfg, plan)
    if r["ok"]:
        _tournee_etape("4")   # step 4 of today's round, for a page reopened after a restart
    return r


# -- each planning built, kept beside its export's dated copy in historique\ (Lukas, 2026-10-14: "when the app
# is closed and the PC reboots it was not available anymore. It would be nice to have access to previous export
# view in general, so even if it bugs we come back to previous work"). The sheet holds only the last export, so
# an older one's planning could never be built again. « Réimprimer une ancienne commande » prints or shows it.

_planning_lock = threading.Lock()   # a view and a print of the same export at once: one write at a time


def _nom_planning(copie: str) -> str:
    """The kept planning of a click's dated copy: "2026-10-13 070512 EXPORT ETIQUETTE.xlsx" ->
    "2026-10-13 070512 planning.json", beside it in historique\\ (never a name _historique lists)."""
    return f"{_cle_clic(copie)} planning.json"


def _copie_du_planning(cfg) -> str:
    """The dated copy of the last export prepared: the one EXPORT ETIQUETTE.xlsx is, found as impressions.csv
    finds it (_nom_impression, same size and time). "" when there is none (nothing prepared on this PC, or that
    click's copy failed): no planning is kept then, rather than one under another export."""
    from .poste import button
    courant = _etiquettes_out(cfg) / button.LABEL_FILE
    if not courant.exists():
        return ""
    nom = _nom_impression(cfg, courant)
    if any(p.name == nom for p in _historique(cfg)):
        return nom
    _noter(f"planning : aucune copie datée ne correspond à {button.LABEL_FILE}, pas gardé")
    return ""


def _planning_garder(cfg, entete, postes, export: str, remplacer: bool) -> dict:
    """The planning as just built ({"fichier", "quand", "export", "rang", "entete", "postes"}), kept for its
    export: a print replaces the one kept (`remplacer`: it is what went on paper), the screen only keeps one where
    there is none. An empty one is never kept. Never a reason for the print or the view to fail: what is not kept
    is one line of station.log, and the planning goes out as built."""
    import json
    from datetime import datetime
    plan = {"fichier": "", "quand": f"{datetime.now():%Y-%m-%d %H:%M:%S}", "export": export, "rang": 0,
            "entete": list(entete), "postes": postes}
    try:
        plan["rang"] = _exports_du_jour()   # « 1er export du jour »: an odd memo leaves it out, never a 500
        copie = _copie_du_planning(cfg)
        if not copie or not postes:
            return plan
        # its orders must be that export's (review of 5437ae0): « Préparer » pastes the next export into the sheet
        # FIRST, and a click that stops before writing its label file (the sheet's wait, no internet, a missing
        # field, the file open in Excel) leaves export B in the sheet under A's label file. A planning whose orders
        # journal.csv does not note for that click is not A's, nor is one with none noted (version B, a locked csv)
        commandes = {re.sub(r"\D", "", str(r[5])) for lignes in postes.values() for r in lignes if len(r) > 5} - {""}
        notees = {re.sub(r"\D", "", str(o)) for o in _clics(cfg).get(_cle_clic(copie), ("", {}))[1].values()}
        if not commandes or not commandes <= notees:
            _noter(f"planning : ses commandes ne sont pas celles que journal.csv note pour {copie}, pas gardé")
            return plan
        plan["fichier"] = copie
        p = _etiquettes_out(cfg) / "historique" / _nom_planning(copie)
        with _planning_lock:
            if remplacer or not p.exists():
                _ecrire_entier(p, json.dumps(plan, ensure_ascii=False, default=str))
    except Exception as err:  # noqa: BLE001  a full disk, a locked file: the planning is printed all the same
        _noter(f"planning : planning de {plan['fichier'] or '?'} pas gardé ({type(err).__name__}: {err})")
    return plan


def _ecrire_entier(p: Path, texte: str) -> None:
    """`texte` as the whole of `p`: a tmp file beside it, then os.replace, so a page reading it never gets half a
    file. Tried 3 times: an antivirus or an indexer may hold a new file a moment on the laptop. Raises what the
    last try raised; a replace that failed leaves no .tmp behind."""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    try:
        tmp.write_text(texte, encoding="utf-8")
        for essai in range(3):
            try:
                os.replace(tmp, p)
                break
            except PermissionError:
                if essai == 2:
                    raise
                time.sleep(0.05)
    finally:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)


def _planning_lire(cfg, copie: str) -> dict | None:
    """The planning kept for the export whose dated copy is `copie`; None when there is none or it cannot be read.
    Only a name a click writes (_historique): nothing else on the disk is reached through the page's `fichier`."""
    import json
    if not copie or not any(p.name == copie for p in _historique(cfg)):
        return None
    try:
        with _planning_lock:   # never while it is being replaced: on Windows that read fails
            plan = json.loads((_etiquettes_out(cfg) / "historique" / _nom_planning(copie)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not (isinstance(plan, dict) and isinstance(plan.get("postes"), dict) and plan["postes"]):
        return None
    return plan


def _planning_imprimer(cfg, plan: dict, export: str = "") -> dict:
    """A planning to "Imprimante Logistique", the sheet's or a kept one: the printer found and the words said as
    /listing/imprimer always said them. `export` typed on the page wins over the planning's own number."""
    from . import planning
    nom = planning.imprimante_logistique(cfg.get("planning_imprimante", ""))
    if nom is None:
        return {"ok": False, "problems": [
            "Imprimante Logistique introuvable sur ce PC (un nom avec « Logistique »). "
            "Ajoutez \"planning_imprimante\": \"<nom exact>\" dans label_button\\config.json."]}
    try:
        pages = planning.imprimer(nom, plan.get("entete") or [], plan["postes"], export or str(plan.get("export", "")),
                                  rang=int(plan.get("rang") or 0))
    except Exception as err:  # noqa: BLE001  printer off, queue gone: said, never a 500
        return {"ok": False, "problems": [f"L'imprimante n'a pas pris le travail ({err})."]}
    return {"ok": True, "imprimante": nom, "pages": pages, "postes": list(plan["postes"])}


@app.post("/etiquettes/planning/imprimer")
def etiquettes_planning_imprimer(fichier: str = "", body: PlanningIn | None = None):
    """« Réimprimer le planning » of a past export (`fichier`: its dated copy, as /etiquettes/fichiers names it):
    the planning kept when it was built, on the same printer, in the same words as /listing/imprimer. A local
    file, no Google: it prints without internet. Today's round is not touched (its step 4 is its own export's)."""
    cfg = _cfg_etiquettes()
    plan = _planning_lire(cfg, fichier)
    if plan is None:
        return {"ok": False, "problems": ["Pas de planning gardé pour cet export : cliquez sur « ↻ Actualiser »."]}
    return _planning_imprimer(cfg, plan, ((body.export if body else "") or "").strip())


@app.get("/etiquettes/planning")
def etiquettes_planning(fichier: str = ""):
    """« Voir le planning » of a past export: the kept planning drawn as /listing draws it. Its own button prints
    that planning again, never the sheet's (which holds another export by now)."""
    from urllib.parse import quote
    from .poste import button
    plan = _planning_lire(_cfg_etiquettes(), fichier)
    if plan is None:
        return HTMLResponse("<p>Pas de planning gardé pour cet export.</p>", status_code=404)
    return HTMLResponse(button.listing_html(plan.get("entete") or [], plan["postes"], str(plan.get("export", "")),
                                            imprimer=f"/etiquettes/planning/imprimer?fichier={quote(fichier)}"))


def _memo_etiquettes() -> Path:
    """Commandes imprimées (B4): next to the station's database, which an update keeps."""
    import os
    return Path(os.getenv("CBDOO_DB", line.cfg.db_path)).parent / "etiquettes_imprimees.json"


def _exports_du_jour() -> int:
    """How many exports were pasted today: each paste stamps its orders with one time in the
    memo, so today's distinct times count them (the planning says « 1er export du jour », Lukas,
    2026-10-04). 0 when unknown (version B, nothing pasted today): the title then says nothing."""
    from datetime import datetime
    from .poste import button

    jour = datetime.now().strftime("%Y-%m-%d")
    try:
        quand = button.load_printed(_memo_etiquettes())["commandes"].values()
    except button.LabelError:
        return 0
    return len({q for q in quand if str(q).startswith(jour)})


def _downloads(cfg) -> Path:
    return Path(cfg.get("downloads") or Path.home() / "Downloads")


# -- what a click did, written down where it can be read the day after (2026-10-12, REPORT bug 8:
# the labels click left only journal.csv cut at 300 characters, carrier runs and reprints nothing,
# and none of the 8 raw exports of 9 and 12 Oct existed anywhere but in the laptop's Downloads).

_clic = threading.local()   # the export the click in this worker thread read, for its event line


def _evenement_route(quoi: str):
    """One JSON line in logs\\evenements-<day>.jsonl per call of the endpoint it wraps: what was
    asked, the answer (ok, problems, what was written) or the error that made it a 500, the export
    read and how long it took. POST /etiquettes for now; the carrier runs and the print jobs take the
    same decorator. Nothing here can fail the call or change its answer."""
    import functools

    def decorer(f):
        @functools.wraps(f)
        def appel(*args, **kwargs):
            t0, reponse, erreur = time.monotonic(), None, None
            _clic.export = None
            try:
                reponse = f(*args, **kwargs)
                return reponse
            except Exception as err:
                erreur = f"{type(err).__name__}: {err}"
                raise
            finally:
                _noter_evenement(quoi, t0, kwargs, reponse, erreur)
        return appel
    return decorer


def _noter_evenement(quoi, t0, kwargs, reponse, erreur) -> None:
    from . import logs
    try:
        champs = {"duree_s": round(time.monotonic() - t0, 1)}
        body = kwargs.get("body")
        if body is not None:
            champs["demande"] = body.model_dump() if hasattr(body, "model_dump") else body
        if getattr(_clic, "export", None):
            champs["export"] = _clic.export
        if erreur is not None:
            champs.update(ok=False, erreur=erreur)
        elif isinstance(reponse, dict):
            champs.update(reponse)
        logs.evenement(logs.dossier(line.cfg.db_path), quoi, champs)
    except Exception:  # noqa: BLE001  a line lost, never a click
        pass


def _archiver_export(export: Path, cfg) -> None:
    """The raw export this click reads, copied once into Étiquettes du jour\\exports\\: the file
    the day's labels came from, kept off Downloads (which people empty). Never stops the click."""
    from . import logs
    _clic.export = export.name
    logs.archiver(export, _etiquettes_out(cfg) / "exports")


# -- Jay's check before the export (Michal, 2026-10-06). Jay types the last order he checked (the
# gifts added in the notes), the step that prepares the labels says how many of ITS orders he has
# not seen yet. It informs Lukas, it never blocks him.

def _sav_path() -> Path:
    """Beside the database, as the memo: an update keeps it."""
    import os
    return Path(os.getenv("CBDOO_DB", line.cfg.db_path)).parent / "verification_sav.json"


def _sav_lire() -> list[dict]:
    """Jay's checks, oldest first, each {"numero", "quand"}; [] when he never typed one here."""
    import json
    from datetime import datetime
    try:
        brut = json.loads(_sav_path().read_text(encoding="utf-8"))["verifications"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    checks = []
    for r in brut if isinstance(brut, list) else []:
        try:
            checks.append({"numero": str(int(r["numero"])),
                           "quand": datetime.fromisoformat(r["quand"]).astimezone().isoformat()})
        except (ValueError, KeyError, TypeError):
            continue
    return checks


def _sav_avant(checks: list[dict], moment: float) -> dict | None:
    """The check that holds for an export file written at `moment`: the last one typed before it.
    One typed after the download cannot be in the file: the export read the notes before Jay's gifts."""
    from datetime import datetime
    avant = [c for c in checks if datetime.fromisoformat(c["quand"]).timestamp() <= moment]
    return avant[-1] if avant else None


def _sav_affiche(sav: dict | None) -> dict | None:
    """What the pages print: « commande #458360 à 09h42 », the day too when it is not today."""
    from datetime import datetime
    if sav is None:
        return None
    t = datetime.fromisoformat(sav["quand"]).astimezone()
    return {"numero": sav["numero"], "heure": f"{t:%H}h{t:%M}", "jour": f"{t:%d/%m}", "quand": sav["quand"],
            "aujourdhui": t.date() == datetime.now().date()}


#: order -> date_paid_gmt, read once from the shop: a paid order's payment date does not move
_payees: dict[str, str] = {}


def _noter_payees(commandes) -> None:
    for o in commandes:
        if o.get("date_paid_gmt"):
            _payees[str(o.get("number") or o["id"])] = o["date_paid_gmt"]


def _sav_non_verifiees(commandes, sav: dict | None) -> list[str]:
    """The orders Jay has not checked: above his number, or paid after he typed it. Woo numbers
    follow creation, not payment: an order on hold or waiting for a transfer is paid days later
    with a LOWER number, and Jay could not have seen it (the CRM only validates paid orders)."""
    from datetime import datetime, timezone
    rang = lambda c: c.zfill(12)  # noqa: E731
    if sav is None:
        return sorted(commandes, key=rang)
    n, quand = int(sav["numero"]), datetime.fromisoformat(sav["quand"])
    dessous = [c for c in commandes if c.isdigit() and int(c) <= n]
    manquent = [c for c in dessous if c not in _payees]
    if manquent:
        try:
            shop = _boutique(timeout=4.0)
            if shop is not None:
                for i in range(0, len(manquent), 100):   # three fields, not whole orders: 4 s is plenty
                    _noter_payees(shop._get("orders", include=",".join(manquent[i:i + 100]), per_page=100,
                                            _fields="id,number,date_paid_gmt"))
        except Exception:  # noqa: BLE001  ponytail: shop down, the number alone decides (Michal's rule)
            pass

    def payee_apres(c):
        p = _payees.get(c)
        return bool(p) and datetime.fromisoformat(p).replace(tzinfo=timezone.utc) > quand

    vues = {c for c in dessous if not payee_apres(c)}
    return sorted((c for c in commandes if c not in vues), key=rang)


@app.get("/etiquettes/export")
def etiquettes_export():
    """What the page shows before the click (spec steps 4 and 6): the newest WooCommerce export
    in Downloads, how many of its orders are new, and the proposed first bin."""
    from datetime import datetime
    from .poste import button

    try:
        _, cfg, sheet, colle = _etiquettes_setup()
        if not colle:
            return {"ok": True, "version": "B"}
        checks = _sav_lire()
        derniere = checks[-1] if checks else None
        try:
            export = button.find_export(_downloads(cfg))
            rows = button.read_export(export)
        except button.LabelError as err:
            # no export yet: Jay's last check already tells Lukas whether to export now or ask him first
            return {"ok": True, "version": "A", "export": None, "problems": [str(err)],
                    "sav": {"derniere": _sav_affiche(derniere), "apres_export": False, "non_verifiees": None}}
        memo = button.load_printed(_memo_etiquettes())
        tabs = {k: button.resolve_tab(sheet.titles, n) for k, n in button.TABS.items()}
        active_rows, order_bins = sheet.get_many([(tabs["active_bins"], "A1:A"),
                                                  (tabs["order_bins"], "A2:B")])
    except button.LabelError as err:   # its version too: a key refused (a clock off) once flipped the page to B
        return {"ok": False, "problems": [str(err)], "version": _version_connue()}
    except button.SansInternet as err:
        return {"ok": False, "problems": [str(err)], **_hors_ligne(err)}
    active = button.active_bins(active_rows)
    # after the last bin the button used; the first time, after the sheet's last run by hand
    last = memo["dernier_bac"] or button.last_bin(active, [r[1] for r in order_bins if len(r) > 1])
    toutes = button.orders_in(rows)
    # an order left out of THIS file (« Continuer sans ») is not to prepare again from it: it
    # comes back with a new export once the shop is corrected (2026-10-06, it looped otherwise)
    ecartees = toutes & set(memo["ecartees"].get(button.export_key(export), [])) - set(memo["commandes"])
    a_preparer = toutes - set(memo["commandes"]) - ecartees
    neuves = len(a_preparer)
    # which ones (Saad, 2026-10-08: « 1 déjà faite avant » did not say which): the click that
    # prepared each one, and its bin while the sheet still has it
    bac_de = {button.cell_text(r[0]): button.cell_text(r[1]).replace(button.GIFT, "")
              for r in order_bins if len(r) > 1}
    deja_liste = [{"commande": o, "quand": _quand_court(memo["commandes"].get(o, "")),
                   "bac": bac_de.get(o, ""), "ecartee": o in ecartees} for o in sorted(toutes - a_preparer)]
    # 458921, 458883 (12 Oct): refused at the carrier step, prepared all the same, then skipped by the next
    # export as « déjà faite » with nothing on screen. The shop says which ones still have no carrier label
    sans, non_verifie = _sans_etiquette([c["commande"] for c in deja_liste if not c["ecartee"]])
    for c in deja_liste:
        if c["commande"] in sans:   # in the sheet: the carrier step books it; out of it: the old-order screen
            c.update(sans_etiquette=True, transporteur=sans[c["commande"]], dans_feuille=c["commande"] in bac_de)
    quand = export.stat().st_mtime
    # « Préparer » reads Jay's notes on the shop when it is set up: then a check typed after the
    # download counts too, and nothing asks for a new export to wait for him (2026-10-08)
    relu = _site_lu()
    moment = datetime.now().timestamp() if relu else quand
    return {"ok": True, "version": "A", "export": export.name,
            "heure": datetime.fromtimestamp(quand).strftime("%d/%m %H:%M"),
            # minutes, on the same PC as the file: the page locks the button past 30 (Saad, 2026-09-30)
            "age_min": max(0, int((datetime.now().timestamp() - quand) // 60)),
            "commandes": len(toutes), "deja": len(toutes) - neuves, "deja_liste": deja_liste,
            # the shop did not answer that check: said on step 1, or a refused order passed as a plain « déjà
            # faite » again whenever the shop is slow (the 12 Oct symptom); "" = checked, or nothing to check
            "transporteur_non_verifie": non_verifie,
            "premier_bac": button.next_bin(active, last, max(neuves, 1)), "ecartees": sorted(ecartees),
            # shown beside « Premier bac » (asked 2026-10-06): why that bin is proposed
            "dernier_utilise": last,
            # only the orders this click would prepare count (Michal): not those done or left out before;
            # and, the shop not set up, only a check typed before the file was downloaded
            "sav": {"derniere": _sav_affiche(derniere),
                    "apres_export": derniere is not None and derniere is not _sav_avant(checks, moment),
                    "non_verifiees": _sav_non_verifiees(a_preparer, _sav_avant(checks, moment)), "relu": relu}}


def _quand_court(quand: str) -> str:
    """The label button's memo time "2026-10-07 14:32" -> "le 07/10 à 14:32"; anything else as it is."""
    from datetime import datetime
    try:
        return datetime.strptime(quand, "%Y-%m-%d %H:%M").strftime("le %d/%m à %H:%M")
    except ValueError:
        return quand


def _sans_etiquette(commandes) -> tuple[dict[str, str], str]:
    """({order: its carrier ("" = none on the order)} of these orders that have no carrier label yet, from
    one short status read of the shop's plugin; what step 1 says when that read failed, else ""). Nothing
    asked when the plugin is off or nothing is to check; a shop that does not answer in time never makes
    step 1 wait or stop, it is only said."""
    if not commandes:
        return {}, ""
    try:
        shop = _boutique_etiquettes()
        if shop is None:
            return {}, ""
        shop.timeout = 5.0   # a status read: never the 90 s a booking may wait on the carrier
        etat = shop.etat(list(commandes))
        return ({o: str(s.get("carrier") or "") for o in commandes for s in [etat.get(o)]
                 if isinstance(s, dict) and not s.get("booked")}, "")
    except Exception as err:  # noqa: BLE001  shop down or slow, a bad answer: said, nothing blocked
        _noter(f"etiquettes : étiquettes transporteur des commandes déjà faites pas vérifiées ({type(err).__name__}: {err})")
        return {}, (f"La boutique n'a pas répondu ({' '.join(str(err).split())[:100]}) : "
                    "le poste n'a pas pu vérifier si les commandes "
                    "déjà faites ont leur étiquette transporteur. Vérifiez-les à l'étape « Transporteur », "
                    "ou cliquez sur « ↻ Actualiser » dans une minute.")


def _noter(texte: str) -> None:
    """One dated line in station.log (2026-10-12). Under the watchdog stdout is station.log in the ANSI code
    page (cp1252): a character it lacks (« ł », 🎁) is written escaped rather than losing the line. Never
    raises: what it reports has already happened."""
    ligne = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(str(texte).split())}"[:500]
    for t in (ligne, ligne.encode("ascii", "backslashreplace").decode()):
        try:
            print(t, flush=True)
            return
        except Exception:  # noqa: BLE001  the escaped copy may still get through; a full disk says nothing
            continue


def _note_site():
    """Reads an order's customer note on the shop, for Jay's changes made after the export.
    4 s like the carrier label: it runs beside the scan, never in front of it."""
    shop = _boutique(timeout=4.0)
    if shop is None:
        return None
    def lire(e1):
        if not e1.isdigit():   # a renvoi (RV1437) is no shop order: nothing to ask, as _notes_site
            raise ValueError("pas une commande de la boutique")
        return _customer_note(shop._get(f"orders/{e1}", _fields="customer_note"))
    return lire


def _customer_note(o) -> str:
    """An order's customer note as the shop sent it. A 200 without it (a cache or security plugin's "{}",
    network#7) is no answer, never an empty note: taken for one, it wiped Jay's live note and his bag
    left the bench list. Raises: the scan's reading keeps the note it had (Poste._verifier_sav)."""
    if not isinstance(o, dict) or not isinstance(o.get("customer_note"), str):
        raise ValueError("réponse de la boutique sans customer_note")
    return o["customer_note"]


def _notes_site():
    """The customer notes of the day's lot, one shop call per 100 orders and only these fields:
    the bench's minute reading (Poste.suivre_notes), never in front of a scan."""
    shop = _boutique(timeout=10.0)
    if shop is None:
        return None

    def lire(e1s):
        e1s = [e for e in e1s if e.isdigit()]   # the shop's ids: a test parcel "X1" is none
        # an order sent without its note is left out, its note kept (_customer_note, network#7)
        return {str(o.get("number") or o["id"]): o["customer_note"]
                for i in range(0, len(e1s), 100)
                for o in shop._get("orders", include=",".join(e1s[i:i + 100]), per_page=100,
                                   _fields="id,number,customer_note")
                if isinstance(o, dict) and isinstance(o.get("customer_note"), str)}
    return lire


def _site_lu() -> bool:
    """Whether « Préparer » reads the shop (label_button/private/woo.json); nothing is asked of it."""
    try:
        return _boutique() is not None
    except Exception:  # noqa: BLE001  a broken woo.json: the click says it, not this page
        return False


def _boutique(timeout: float = 20.0):
    """The shop, read only, from label_button/private/woo.json; None when not set up."""
    import json
    from .woo import WooClient

    path = _config_feuille().parent / "private" / "woo.json"
    if not path.exists():
        return None
    c = json.loads(path.read_text(encoding="utf-8"))
    return WooClient(c["url"], c["key"], c["secret"], timeout=timeout)


def _verifier_site(button, todo, export, done):
    """(problems, warnings, what the journal says, the orders the problems are about, {order: its
    customer note on the shop now}, None when the shop was not read) of the export against the
    shop. A shop that does not answer only warns: the team must never be stuck because the site
    is slow."""
    from datetime import datetime

    shop = _boutique()
    if shop is None:
        return [], [], "non configuré", [], None
    try:
        # the shop answers 100 orders per call at most: past 100, valid orders came back « introuvable »
        # and the page would now offer to leave them out (2026-10-06)
        commandes = sorted(button.orders_in(todo))
        mine = [o for i in range(0, len(commandes), 100)
                for o in shop._get("orders", include=",".join(commandes[i:i + 100]), per_page=100)]
        _noter_payees(mine)   # the SAV count right after reads these instead of asking the shop again
        # ponytail: first 100 open orders only; enough for a day's export
        open_ = [o for o in shop._get("orders", status="processing", per_page=100)
                 if o["date_created"] <= f"{datetime.fromtimestamp(export.stat().st_mtime):%Y-%m-%dT%H:%M:%S}"]
    except Exception as err:  # noqa: BLE001  URLError, timeout, a 401 from a revoked key
        return [], [f"Site non vérifié ({err}) : les étiquettes suivent l'export seul."], "non vérifié", [], None
    problems, warnings, ecartees = button.check_website(todo, mine, open_, done)
    # whole orders already: Jay's note as it is at this click, not as the downloaded file had it
    notes = {str(o.get("number") or o["id"]): str(o.get("customer_note") or "") for o in mine}
    return problems, warnings, ("différent" if problems else "à vérifier" if warnings else "OK"), ecartees, notes


@app.post("/etiquettes")
@_evenement_route("etiquettes")
def etiquettes(body: EtiquettesIn | None = None):
    """Version A (spec html/table-export-etiquettes-lumecav-v1.html, phase B): takes the newest
    export in Downloads, drops the orders already produced, checks it against the shop, pastes
    it into the sheet with the first bin, waits for the sheet, adds boxes and gifts, checks,
    writes the team's EXPORT ETIQUETTE.xlsx for ZDesigner and remembers the orders. Every click
    leaves its lines in journal.csv (Lukas, 2026-09-25: tracking + double check with the site).
    Version B (no first bin, or the real sheet without allow_live_sheet): only reads what the
    team's own paste calculated."""
    import shutil
    from .poste import button

    if not _etiquettes_lock.acquire(blocking=False):
        return {"ok": False, "problems": ["Déjà en cours, patientez."]}
    try:
        now = _heure_du_clic()
        cfg, trace, warnings, tapes, notes_sav = {}, None, [], [], []
        fiches_renvois = None   # the CRM's renvois of this click, for the bench; None = feature off
        valeurs, sans = (body.valeurs, {s.strip() for s in body.sans}) if body else ({}, set())
        # a window left open over the Setup has no box to type in nor « Continuer sans »: it would loop
        f5 = [] if body and body.page >= 2 else [
            "Nouvelle version du poste installée : appuyez sur F5 (ou fermez et rouvrez « Étiquettes du jour »), "
            "puis recliquez sur « Préparer les étiquettes »."]

        def fin(ok, problems=(), r=None, **extra):
            """The page's answer, and the journal's lines for a version A click."""
            if trace is not None:
                out_ = _etiquettes_out(cfg)
                # what was typed on the page is in the journal: it is on the labels, not in the sheet
                result = (" | ".join(["fichier écrit"] + notes_sav + tapes) if ok else
                          ("à compléter : " if "completer" in extra else "bloqué : ") + " | ".join(problems))[:300]
                # to the second, as the click's dated copy: _clics finds each file's own orders by it
                rows = button.journal_rows(f"{now:%Y-%m-%d %H:%M:%S}", trace["export"],
                                           r["orders"] if r else trace["orders"],
                                           r["bins"] if r else {}, r["labels"] if r else [],
                                           trace["site"], result, r.get("par_commande") if r else None)
                # noted with the others but without labels: the journal says so once the page is closed
                rows = [x[:6] + ["pas de bac dans la feuille : préparée à la main"] if ok and x[2] and not x[3]
                        else x for x in rows]
                try:
                    button.write_journal(out_ / "journal.csv", rows)
                except OSError:
                    warnings.append("journal.csv est ouvert dans Excel : cette ligne n'y est pas.")
                # the labels are written (ok, or written but not noted: a round all the same, which can be
                # cancelled): the CRM gets each order's bin. Blocked clicks have none yet.
                if ok or extra.get("tournee"):
                    _crm_noter(lambda: {"id": f"{now:%Y-%m-%d %H:%M:%S}", "type": "export",
                                        "quand": now.astimezone().isoformat(timespec="seconds"),
                                        "fichier": trace["export"], "verification_site": trace["site"],
                                        "commandes": [{"commande": x[2], "bac": x[3] or None} for x in rows if x[2]]})
            return {"ok": ok, "problems": list(problems), "avertissements": warnings, **extra}

        try:
            _, cfg, sheet, colle = _etiquettes_setup()
            premier = (body.premier_bac if body else "").strip().upper()
            if premier and colle:
                memo_path = _memo_etiquettes()
                export = button.find_export(_downloads(cfg))
                _archiver_export(export, cfg)
                rows = button.read_export(export)
                memo = button.load_printed(memo_path)
                done, cle_export = memo["commandes"], button.export_key(export)
                sans |= set(memo["ecartees"].get(cle_export, []))   # left out of this file before
                todo = button.drop_printed(rows, done)
                # the orders left out on the page: never pasted, never noted, so a new export
                # once the shop is right makes them as any new order
                ecartees = sorted(button.orders_in(todo) & sans)
                todo = button.drop_printed(todo, sans)
                if not button.orders_in(todo):
                    return {"ok": False, "problems": [
                        f"Toutes les commandes de {export.name} qui restaient sont écartées : rien à préparer."
                        if ecartees else
                        f"Les {len(button.orders_in(rows))} commandes de {export.name} ont déjà leurs "
                        "étiquettes : faire d'abord un nouvel export dans WooCommerce."]}
                trace = {"export": export.name, "orders": button.orders_in(todo), "site": ""}
                # an order left out is no « En cours » order missing from the export
                problems, warnings[:], trace["site"], pas_bon, notes_site = _verifier_site(
                    button, todo, export, set(done) | sans)
                if problems:   # nothing pasted: the sheet keeps what it had; the page offers to go on
                    # without them, unless that leaves nothing (then: fix the site, redo the export)
                    reste = set(pas_bon) < button.orders_in(todo)
                    return fin(False, (f5 if reste else []) + ["Le site ne correspond pas à l'export :"] + problems,
                               ecarter=pas_bon if reste else [])
                # the journal keeps whether Lukas went on before Jay had checked (never a stop); a
                # station where Jay never typed a check says nothing, as before
                checks = _sav_lire()
                if checks:
                    # Jay's notes read on the shop at this click: a check typed after the download counts too
                    moment = now.timestamp() if notes_site is not None else export.stat().st_mtime
                    pas_vues = _sav_non_verifiees(button.orders_in(todo), _sav_avant(checks, moment))
                    notes_sav = [f"SAV : {len(pas_vues)} non vérifiée{'s' if len(pas_vues) > 1 else ''}"
                                 if pas_vues else "SAV : tout vérifié"]
                if notes_site is not None:   # pasted as the shop has it; a silent shop: the export's, as before
                    todo, relues = button.with_live_notes(todo, notes_site)
                    if relues:   # said, never a stop: those lines are on these labels
                        dit = f"Note SAV relue sur le site : commande{'s' if len(relues) > 1 else ''} {', '.join(relues)}"
                        notes_sav.append(dit)
                        warnings.append(f"{dit} (changée après l'export téléchargé : ces étiquettes suivent le site).")
                # the team's export only takes orders whose « État d'export » is « - »: this one is not any more
                warnings += [f"commande {o} écartée (le site ne correspond pas) : pas d'étiquettes. Une fois corrigée "
                             "sur le site, cochez-la dans WooCommerce même si son « État d'export » n'est plus « - », "
                             "et exportez-la." for o in ecartees]
                r = button.run(sheet, todo, premier, cfg.get("box_suffixes"))
                # the CRM's renvois: no WooCommerce order, so no sheet row; a bin after the export's last
                fiches_renvois = _ajouter_renvois(button, cfg, sheet, r, done, premier, warnings)
            else:
                memo_path = None
                # ponytail: version B reads the team's paste only, so a note Jay writes after THEIR
                # export is never on these labels (the bench shows it); if B ships again, read the
                # shop here and keep {order: note} beside the memo for the bench to prefer
                r = button.from_sheet(sheet, cfg.get("box_suffixes"))
        except button.LabelError as err:
            return fin(False, [str(err)])
        except button.SansInternet as err:   # no file written, nothing marked: the same click works once it is back
            return fin(False, [str(err)], **_hors_ligne(err))
        # a field the sheet left empty no longer stops the export: the page asks for it, and the
        # same click comes back with it (or with it left blank on purpose)
        warnings.extend(r["warnings"])   # Jay's notes, accessories, boxes the catalogue does not know
        reste, tapes = button.completer(r["labels"], valeurs)
        if reste:
            try:
                _derniers_imprimes(cfg, reste)
            except OSError:   # historique unreadable: the boxes stay empty, as before, never a stop
                pass
            return fin(False, f5 + [f"« {d['produit']} » : {', '.join(d['champs'])} manquant." for d in reste], r,
                       completer=reste)
        warnings.extend(tapes)
        out = _etiquettes_out(cfg)
        try:
            fichier = button.write_label_file(r["header"], r["labels"], out)
        except PermissionError:
            return fin(False, [f"{out / button.LABEL_FILE} est ouvert (Excel ou ZDesigner) : "
                               "fermez-le, puis recliquez."], r)
        except OSError as err:   # a full disk: nothing is marked, the same click works once there is room
            return fin(False, [f"{out / button.LABEL_FILE} n'a pas pu être écrit ({err}) : "
                               "libérez de la place sur le PC, puis recliquez."], r)
        # the single file is replaced at each click: a dated copy keeps every run printable. Only a convenience:
        # a copy that fails (a full disk, a FILE named « historique ») never stops the click before the memo,
        # or every reclick pasted the sheet again and the same stickers came out twice (verify 2)
        copie = out / "historique" / _nom_copie(now)
        try:
            copie.parent.mkdir(exist_ok=True)
            shutil.copy2(fichier, copie)
        except OSError as err:
            _noter(f"etiquettes : copie dans historique pas faite ({type(err).__name__}: {err})")
            try:
                copie.unlink(missing_ok=True)   # never half a copy listed in « Réimprimer une ancienne commande »
            except OSError:
                pass
            warnings.append(f"Copie dans « historique » pas faite ({err}) : « Réimprimer une ancienne commande » "
                            "ne proposera pas ce fichier. Les étiquettes sont prêtes : imprimez-les à l'étape suivante.")
        # no folder popping up any more: the page previews the file and prints it (2026-09-26)
        # the export's first and last bin, as the sheet gave them (Lukas, 2026-10-05: "add the last
        # bin here, it's just for me to know")
        pris = {button.cell_text(b).replace(button.GIFT, "").strip() for b in r["bins"].values()}
        rang = sorted(r["active"].index(b) for b in pris if b in r["active"])
        premier_bac, dernier_bac = (r["active"][rang[0]], r["active"][rang[-1]]) if rang else ("", "")
        # the file is written: a round starts, whatever the memo says (bug 6: a restart must not lose it)
        tournee = lambda non_note=False: _tournee_preparee(  # noqa: E731
            now, export if trace is not None else None, fichier, r, premier_bac, dernier_bac, non_note)
        # the renvois' stickers are in the file: the bench lists them from now on, memo written or not
        _renvois_noter(fiches_renvois, f"{now:%Y-%m-%d %H:%M:%S}", r["orders"], warnings)
        if memo_path is not None:   # only once the file exists: a failed click marks nothing
            try:   # no Google call here: nothing between the file and the memo can fail but the disk
                _avant_noter(f"{now:%Y-%m-%d %H:%M:%S}", memo_path)   # « Annuler » puts this back
                button.mark_printed(memo_path, r["orders"], button.last_bin(r["active"], r["bins"].values()),
                                    f"{now:%Y-%m-%d %H:%M}", ecartees={cle_export: ecartees})
            except OSError as err:
                return fin(False, [
                    f"Étiquettes écrites dans {fichier}, mais le poste n'a pas pu noter ces commandes "
                    f"({err}) : imprimer ce fichier, et NE PAS recliquer sur ce même export."], r,
                    tournee=tournee(non_note=True))
        return fin(True, [], r, etiquettes=len(r["labels"]), commandes=len(r["orders"]),
                   fichier=str(fichier), site=trace["site"] if trace else "",
                   premier_bac=premier_bac, dernier_bac=dernier_bac, tournee=tournee())
    finally:
        _etiquettes_lock.release()


def _etiquettes_out(cfg) -> Path:
    return Path(cfg.get("etiquettes_dir") or Path.home() / "Desktop" / "Étiquettes du jour")


# -- the day's labels round, kept beside the memo (bug 6, 2026-10-12). A restart or a reload lost
# « Étiquettes du jour » in the middle of a round: its progress lived in the page only, and a reloaded page
# said « Cet export est déjà fait ». Each step that prints writes its time here, with the carrier refusals;
# the page offers « Reprendre là où j'en étais » from it. Nothing here ever replays a click.

#: re-entrant: a write reads the round under it. Reads take it too: on Windows os.replace fails on a file
#: another thread holds open (both servers, 8000 and 8001, run in this one process)
_tournee_lock = threading.RLock()


def _tournee_path() -> Path:
    """Beside the memo and the database, which an update keeps."""
    return _memo_etiquettes().parent / "tournee_du_jour.json"


def _tournee_lire() -> dict | None:
    """Today's round as last written; None when there is none, it is another day's, or it cannot be read."""
    import json
    from datetime import datetime
    try:
        with _tournee_lock:
            t = json.loads(_tournee_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(t, dict) or t.get("jour") != f"{datetime.now():%Y-%m-%d}":
        return None
    return t


def _tournee_noter(maj, nouvelle: bool = False) -> None:
    """maj(round) on today's round, then the whole file written again (a tmp file and os.replace, under a
    lock: never half a file under the page that reads it). maj returning False writes nothing. Without
    `nouvelle` a day with no round stays without one: only « Préparer » starts a round. Never raises: what
    it records has already happened."""
    import json
    try:
        with _tournee_lock:
            t = {} if nouvelle else _tournee_lire()
            if t is None or maj(t) is False:
                return
            _ecrire_entier(_tournee_path(), json.dumps(t, ensure_ascii=False))
    except Exception as err:  # noqa: BLE001  a full disk, a locked file: the click is done all the same
        _noter(f"tournee : tournee_du_jour.json pas écrit ({type(err).__name__}: {err})")


def _tournee_preparee(now, export: Path | None, fichier: Path, r: dict, premier: str, dernier: str,
                      non_note: bool = False) -> dict:
    """A « Préparer » that wrote its file starts the day's round (a later one replaces it). `export` None =
    version B. `cle` and `cree` are written as the page reads them (/etiquettes/export, /etiquettes/apercu),
    so a resumed page recognises its export and its file."""
    from datetime import datetime

    def heure(p):   # a file's time as the pages print it; "" when it is gone already
        try:
            return f"{datetime.fromtimestamp(p.stat().st_mtime):%d/%m %H:%M}"
        except OSError:
            return ""
    h = heure(export) if export is not None else ""
    t = {"id": f"{now:%Y-%m-%d %H:%M:%S}", "jour": f"{now:%Y-%m-%d}", "version": "B" if export is None else "A",
         "export": export.name if export is not None else "", "heure": h,
         "cle": f"{export.name}|{h}" if export is not None else "",
         "preparee": f"{now:%H:%M}", "fichier": _nom_copie(now), "cree": heure(fichier),
         "etiquettes": len(r["labels"]), "commandes": len(r["orders"]), "premier_bac": premier, "dernier_bac": dernier,
         # the file is written but its orders are not noted (« NE PAS recliquer »): never prepared again
         "non_note": non_note,
         "etapes": {},          # "3" stickers, "4" planning, "5" carrier labels: the time each was printed
         "transporteur": {},    # order -> what this round's carrier runs did with it (_tournee_transporteur)
         "echec5": False, "fini": ""}
    _tournee_noter(lambda x: x.update(t), nouvelle=True)
    return t


def _tournee_etape(etape: str, cree: str | None = None, fichier: str | None = None) -> None:
    """A step of today's round printed now. With `cree`, only if the label file is still the round's; with
    `fichier` (a dated copy printed), only if it is the round's own copy."""
    from datetime import datetime
    quand = f"{datetime.now():%H:%M}"

    def maj(t):
        if cree is not None and t.get("cree") != cree:
            return False
        if fichier is not None and t.get("fichier") != fichier:
            return False
        t.setdefault("etapes", {})[etape] = quand
    _tournee_noter(maj)


def _tournee_transporteur(creer: bool, envoyees: list[str], faites: list[dict], imprimees: bool,
                          refusees: list[dict], ok: bool, tour: str | None, au_scan: bool = False) -> None:
    """A carrier run of the export in the sheet, per order: sent in a booking run, printed, or why not, in the
    words of the page's warning. A reloaded page gets its hole guard back from it. A reprint's failure keeps
    what an earlier run did; « Réimprimer une ancienne commande » never comes here. `tour`: the round saved when
    the run started; a « Préparer » from another window during the run started a new round, which this run's
    orders and « step 5 done » never go into (verify 2)."""
    from datetime import datetime
    quand, moment = f"{datetime.now():%H:%M}", time.time()

    def maj(t):
        if t.get("id") != tour:
            return False
        c5 = t.setdefault("transporteur", {})
        if creer:   # how this round's labels come out: on the bin scan, or in a pile (_avis_tournee)
            t["au_scan"] = au_scan
        for o in envoyees if creer else []:
            c5.setdefault(o, {})["tente"] = True
        for f in faites:
            s = c5.setdefault(f["commande"], {})
            if imprimees:
                s.update(imprimee=True, raison="", doute=False, quand=quand, t=moment)
        for x in refusees if creer else []:
            s = c5.setdefault(x["commande"], {})
            if not s.get("imprimee"):   # the shop may still be booking it: the page holds it 5 minutes
                s.update(raison=x["raison"], doute=bool(re.search("PEUT-ÊTRE|À VÉRIFIER", x["raison"])),
                         quand=quand, t=moment)
        if creer:
            if ok:
                t.setdefault("etapes", {})["5"] = quand
            else:
                t["echec5"] = True
    _tournee_noter(maj)


@app.get("/etiquettes/tournee")
def etiquettes_tournee():
    """Today's round as the station saved it, or None. A local file, no Google: it answers on a laptop
    without internet too (12 Oct, the 07:38 restart came with no DNS)."""
    return {"tournee": _tournee_lire()}


class TourneeIn(BaseModel):
    id: str = ""        # the round the page is on
    fini: bool = False  # the page reached « C'est fini » with no bin left without its carrier label


@app.post("/etiquettes/tournee")
def etiquettes_tournee_poser(body: TourneeIn):
    """The page reached the end of a round: it is not offered again. Only the round it names, so a window
    left open on an older round cannot close a newer one."""
    from datetime import datetime
    quand = f"{datetime.now():%H:%M}"

    def maj(t):
        if not body.fini or t.get("id") != body.id or t.get("fini"):
            return False
        t["fini"] = quand
    _tournee_noter(maj)
    return {"ok": True, "tournee": _tournee_lire()}


# -- « Annuler cette préparation » (Lukas, 2026-10-19: started at A15 by mistake, no way back). The memo as
# it was just before the last « Préparer » marked its orders: putting it back makes the export new again, and
# the next « Préparer » pastes the sheet over. Only the last round, and never once carrier labels are booked.

def _avant_path() -> Path:
    return _memo_etiquettes().parent / "etiquettes_avant.json"


def _avant_noter(tour: str, memo_path: Path) -> None:
    """The memo's text before round `tour` marks its orders (None: there was no memo yet)."""
    import json
    try:
        avant = memo_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        avant = None
    _ecrire_entier(_avant_path(), json.dumps({"id": tour, "memo": avant}, ensure_ascii=False))


class AnnulerIn(BaseModel):
    id: str   # the round the page shows: a window left open on an older round cancels nothing


@app.post("/etiquettes/annuler")
def etiquettes_annuler(body: AnnulerIn):
    import json
    from datetime import datetime
    from .poste import button

    if not _etiquettes_lock.acquire(blocking=False):
        return {"ok": False, "problems": ["Le poste prépare des étiquettes en ce moment : patientez, puis réessayez."]}
    try:
        t = _tournee_lire()
        if not t or t.get("id") != body.id or t.get("version") != "A":
            return {"ok": False, "problems": ["Cette préparation n'est plus la dernière : rien à annuler. "
                                              "Cliquez sur « ↻ Actualiser »."]}
        if t.get("etapes", {}).get("5") or t.get("transporteur"):
            return {"ok": False, "problems": ["Les étiquettes transporteur de cette préparation sont déjà lancées : "
                                              "on ne peut plus l'annuler."]}
        try:
            avant = json.loads(_avant_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            avant = {}
        if avant.get("id") != t["id"]:
            return {"ok": False, "problems": ["Le poste n'a pas gardé l'état d'avant cette préparation : "
                                              "impossible de l'annuler."]}
        memo_path = _memo_etiquettes()
        with button._memo_lock:
            if avant["memo"] is None:
                memo_path.unlink(missing_ok=True)
            else:
                _ecrire_entier(memo_path, avant["memo"])
        out = _etiquettes_out(_cfg_etiquettes())
        for p in (_tournee_path(), _avant_path(), _renvois_path(),
                  out / "historique" / t.get("fichier", "-"), out / button.LABEL_FILE):
            try:
                p.unlink(missing_ok=True)   # the cancelled stickers: never offered for printing again
            except OSError:
                pass
        bacs = f"bacs {t.get('premier_bac')} à {t.get('dernier_bac')}" if t.get("premier_bac") else "sans bac"
        try:
            button.write_journal(out / "journal.csv", [[f"{datetime.now():%Y-%m-%d %H:%M:%S}", t.get("export", ""),
                                                        "", "", "", "", f"annulée : préparation de {t.get('preparee')} "
                                                        f"({t.get('commandes')} commandes, {bacs})"]])
        except OSError:
            pass
        # its bins are free again: the CRM drops that export (queued after it, so never before it)
        _crm_noter({"id": t["id"], "type": "annulation", "quand": datetime.now().astimezone().isoformat(timespec="seconds")})
        return {"ok": True}
    finally:
        _etiquettes_lock.release()


# -- Jay's page: one box, one button. On the workshop network at :8000/sav, from outside through
# the funnel with his own key, which opens /sav and nothing else (cbdoo/distant.py).

@app.get("/sav")
def sav_page():
    return FileResponse(WEB / "sav.html")


@app.get("/sav/etat")
def sav_etat():
    checks = _sav_lire()
    return {"derniere": _sav_affiche(checks[-1] if checks else None)}


class SavIn(BaseModel):
    numero: str = ""


@app.post("/sav")
def sav_poser(body: SavIn):
    """Jay's « Valider »: the number, and the time the station stamps itself. An order the shop
    does not know is refused: a number typed too high would show every order as checked."""
    import json
    import os
    import urllib.error
    from datetime import datetime

    numero = "".join(body.numero.split()).lstrip("#")
    # ASCII digits only: « ² » (the AZERTY key left of 1) passes isdigit() and int() then fails
    if not (numero.isascii() and numero.isdecimal()) or len(numero) > 9 or not int(numero):
        return {"ok": False, "probleme": "Tapez le numéro de la commande en chiffres, par exemple 458360."}
    numero = str(int(numero))
    try:
        shop = _boutique(timeout=6.0)
        if shop is not None:
            shop._get(f"orders/{numero}")
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return {"ok": False, "probleme": f"La commande {numero} n'existe pas sur le site : vérifiez le numéro."}
    except Exception:  # noqa: BLE001  site slow or down: Jay's number is kept all the same
        pass
    sav = {"numero": numero, "quand": datetime.now().astimezone().isoformat()}
    p = _sav_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        # a short history: an export is judged by the check typed before its file, not the latest one
        tmp.write_text(json.dumps({"verifications": (_sav_lire() + [sav])[-50:]}), encoding="utf-8")
        os.replace(tmp, p)   # never half a file under the page that reads it
    except OSError as err:
        return {"ok": False, "probleme": f"Le poste n'a pas pu l'enregistrer ({err}). Réessayez dans une minute."}
    print(f"{sav['quand']} SAV : vérifié jusqu'à la commande {numero}", flush=True)   # station.log
    return {"ok": True, "derniere": _sav_affiche(sav)}


# -- the labels straight to the Zebra: preview, then one click (Saad, 2026-09-26). No more
# ZDesigner: the page reads back the file the click wrote, and prints exactly that file.

def _cfg_etiquettes() -> dict:
    """label_button/config.json without opening the sheet: printing needs no Google."""
    import json
    path = _config_feuille()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _etiquettes_du_fichier(cfg, fichier: Path | None = None) -> tuple[Path, list[dict]]:
    """The labels of EXPORT ETIQUETTE.xlsx (or of a dated copy in historique\\), by the team's
    own column names. Two columns are
    both called "Catégorie de produit", main type then sub-type: ZDesigner printed only the
    second ("CBD" on hash, flower and AAAA+ alike); the middle line is now Lukas's own wording
    from both, "AAAA+", "Hydroponique" or "CBD" (button.type_label, 2026-09-30)."""
    from openpyxl import load_workbook
    from .poste import button

    fichier = fichier or _etiquettes_out(cfg) / button.LABEL_FILE
    if not fichier.exists():
        return fichier, []
    wb = load_workbook(fichier, read_only=True, data_only=True)
    try:   # read whole, then closed: a read-only workbook keeps its file locked until it is
        lignes = list(wb.active.iter_rows(values_only=True))
    finally:
        wb.close()
    lignes = iter(lignes)
    entete = [str(v or "").strip() for v in next(lignes, [])]
    col = {n: i for i, n in enumerate(entete) if n}   # a repeated name keeps its LAST column
    pris = lambda r, n: r[col[n]] if n in col and col[n] < len(r) else None   # noqa: E731
    types = [i for i, n in enumerate(entete) if n == "Catégorie de produit"]

    def categorie(r):
        t = [r[i] if i < len(r) else None for i in types] + [None, None]
        return button.type_label(t[0], t[1])
    # one label per BAG: a row says "Quantité 2" when an order has two of the same bag (6 rows
    # in the team's 14/09 file), and the bench already counts it as two (2026-09-30)
    return fichier, [{"bac": pris(r, "Emplacement"), "nom": pris(r, "Nom produit"),
                      "categorie": categorie(r), "batch": pris(r, "Batch"),
                      "poids": pris(r, "Poids"), "ddm": pris(r, "DDM")}
                     for r in lignes if pris(r, "Emplacement")
                     for _ in range(max(1, button._qty(pris(r, "Quantité") or 1)))]


def _stock_equipe(cfg):
    """(printer target, (width, height, dpi, source)): the label is the team's ZebraDesigner
    one (zpl.DOYPACK); only the resolution comes from the driver, the config wins over it."""
    cible = zpl.imprimante_equipe(cfg.get("etiquettes_imprimante", ""))
    dpi = int(cfg.get("etiquettes_dpi") or zpl.dpi_du_pilote(cible))
    return cible, (*zpl.DOYPACK, dpi, "ZebraDesigner")


# -- any order of any past export, printed again (Saad, 2026-10-04: redo the tests without a new
# export). Every click already keeps a dated copy of its file in historique\ and its orders in
# journal.csv: nothing is pasted again, nothing is booked, only a file a click wrote is printed.

def _historique(cfg) -> list[Path]:
    """The dated copies the clicks wrote, newest first. Only names a click writes: the page
    names a file by one of these, so nothing else on the disk can be reached through it."""
    import re
    from .poste import button

    dossier = _etiquettes_out(cfg) / "historique"
    # to the minute before the verify-2 Setup, to the second since (_nom_copie)
    motif = re.compile(r"\d{4}-\d\d-\d\d \d{4}(\d\d)? " + re.escape(button.LABEL_FILE))
    if not dossier.is_dir():
        return []
    return sorted((p for p in dossier.iterdir() if motif.fullmatch(p.name)), reverse=True)


def _derniers_imprimes(cfg, demandes: list[dict]) -> None:
    """A batch (or category) the sheet left empty, pre-filled with the last one this station printed for that
    product, newest dated copy first. Lukasz 2026-10-15, A25: WeNeed | SOLERO CREAM (batch 4473) left the
    product base, the page asked, nobody knew it, the sticker came out blank. Only proposed: the operator
    still sees it and clicks « Continuer »; `indice` says where it comes from. Each field is looked for on
    its own, newest copy first; never from a box's bag ("A35.BW"): those carry the box catalogue's batch,
    not the product's (06/10: MILKA POP printed 4473 inside a WeNeed box, 4496 everywhere else)."""
    from .poste import button

    voulus = {}   # product key -> [(demand, the fields still empty)]
    for d in demandes:
        vides = {c for c in ("batch", "catégorie") if c in d["champs"] and not d["proposes"].get(c)}
        if vides:
            voulus.setdefault(button.product_key(button._titre(d["produit"])[0] or d["produit"]), []).append((d, vides))
    # ponytail: the 40 newest copies (about two weeks of clicks); an index file if historique ever gets slow
    for copie in _historique(cfg)[:40]:
        if not voulus:
            return
        try:
            _, etiquettes = _etiquettes_du_fichier(cfg, copie)
        except Exception:  # noqa: BLE001  a copy Excel holds or a broken file is skipped, never a stop
            continue
        jour = "/".join(reversed(copie.name[:10].split("-")[1:]))   # "2026-10-14 ..." -> "14/10"
        for e in etiquettes:
            k = button.product_key(e["nom"])
            if k not in voulus or button._boite([e["bac"]]):
                continue
            # a category only in the page's own words (as completer's _propose), else left to type
            trouve = {"batch": button.cell_text(e["batch"]), "catégorie": button.cell_text(e["categorie"])}
            ok = {c for c, v in trouve.items() if v not in button.MISSING
                  and (c == "batch" or button.norm(v) in button.CATEGORIES)}
            for d, vides in voulus[k]:
                for c in vides & ok:
                    d["proposes"][c] = trouve[c]
                    d.setdefault("indice", f"Pré-rempli d'après la dernière étiquette imprimée ({jour}) : "
                                           "vérifiez sur le pot.")
                vides -= ok
            voulus[k] = [(d, v) for d, v in voulus[k] if v]
            if not voulus[k]:
                del voulus[k]


def _bac_commande(bac) -> str:
    """The order's bin of a label or a journal line: "B25🎁" and "C26.BSD" are B25 and C26."""
    from .poste import button
    return button.cell_text(bac).replace(button.GIFT, "").strip().split(".")[0]


def _cle_clic(nom: str) -> str:
    """The click a dated copy's name stands for, as _clics keys it: "2026-10-13 070512 EXPORT ETIQUETTE.xlsx"
    -> "2026-10-13 070512" (an older copy, to the minute: "2026-09-30 1055")."""
    return " ".join(nom.split(" ")[:2])


def _clics(cfg) -> dict[str, tuple[str, dict[str, str]]]:
    """{"2026-09-30 1055": (export, {bin: order})} from journal.csv: a click's time is both its
    journal date and its historique name (to the second since verify 2: "2026-10-13 070512").
    Version B clicks write no journal: bins only then.
    Read by position (button.JOURNAL_HEAD: date, export, commande, bac) and tolerantly: a file
    saved over in Excel (ANSI, "," or a reformatted date) loses only its own rows, never the
    clicks the station appends after it."""
    import csv
    import re
    quand = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d(:\d\d)?")
    clics: dict[str, tuple[str, dict[str, str]]] = {}
    try:
        with (_etiquettes_out(cfg) / "journal.csv").open(encoding="utf-8-sig", errors="replace", newline="") as f:
            for r in csv.reader(f, delimiter=";"):
                if len(r) >= 4 and quand.fullmatch(r[0].strip()) and r[2].strip() and r[3].strip():
                    clic = clics.setdefault(r[0].strip().replace(":", ""), (r[1].strip(), {}))
                    clic[1][_bac_commande(r[3])] = r[2].strip()
    except (OSError, csv.Error):   # open in Excel: printed by bin
        pass
    return clics


def _fichier_etiquettes(cfg, nom: str) -> Path | None:
    """The file the page names: "" = the current one (step 3), else a copy in historique\\."""
    from .poste import button
    if not nom:
        return _etiquettes_out(cfg) / button.LABEL_FILE
    return next((p for p in _historique(cfg) if p.name == nom), None)


@app.get("/etiquettes/fichiers")
def etiquettes_fichiers():
    """Every past file, newest first, with its export and its orders {bin: order} when known
    (the page's « Chercher une commande » finds an order's file and bin in them), and whether its
    planning was kept (« Réimprimer le planning », « Voir le planning », 2026-10-14)."""
    cfg = _cfg_etiquettes()
    clics = _clics(cfg)
    # one listing of the folder, never a planning read per export: a year of exports stays quick to list
    gardes = {p.name for p in (_etiquettes_out(cfg) / "historique").glob("* planning.json")}
    out = []
    for p in _historique(cfg):
        export, bacs = clics.get(_cle_clic(p.name), ("", {}))
        out.append({"nom": p.name, "quand": f"{p.name[8:10]}/{p.name[5:7]} {p.name[11:13]}:{p.name[13:15]}",
                    "export": export, "commandes": len(bacs), "bacs": bacs,
                    "planning": _nom_planning(p.name) in gardes})
    return {"fichiers": out}


@app.get("/etiquettes/apercu")
def etiquettes_apercu(fichier: str = ""):
    """What the page draws before anyone prints: every label of the file, and the roll. The
    current file, or `fichier` from historique\\ (then each label says its order, from the journal)."""
    from datetime import datetime
    cfg = _cfg_etiquettes()
    chemin = _fichier_etiquettes(cfg, fichier)
    if chemin is None:
        raise HTTPException(404, "Ce fichier n'est plus dans « historique ».")
    _, etiquettes = _etiquettes_du_fichier(cfg, chemin)
    commandes = _clics(cfg).get(_cle_clic(chemin.name), ("", {}))[1] if fichier else {}
    # when each sticker went to the Zebra, first and last ("" = never on record): the page asks before a
    # reprint, with these times (2026-10-12)
    nom = _nom_impression(cfg, chemin)
    vus = _impressions(cfg, nom)
    fois = lambda e: vus.get(_cle_impression(e), ("", ""))  # noqa: E731
    etiquettes = [{**e, "cle": _bac_commande(e["bac"]), "commande": commandes.get(_bac_commande(e["bac"]), ""),
                   "imprimee": _quand_court(fois(e)[0][:16]), "derniere": _quand_court(fois(e)[1][:16])}
                  for e in etiquettes]
    cible, (w, h, dpi, source) = _stock_equipe(cfg)
    return {"etiquettes": etiquettes, "fichier": str(chemin),
            "cree": datetime.fromtimestamp(chemin.stat().st_mtime).strftime("%d/%m %H:%M")
                    if chemin.exists() else None,
            # which file this preview is (its click's dated copy): step 3 sends it back with each print, so a
            # « Préparer » from another window in between never puts another order's sticker under this one
            "copie": nom if chemin.exists() else "",
            "imprimante": cible[8:] if cible and cible.startswith("windows:") else cible,
            "stock": {"largeur": w, "hauteur": h, "dpi": dpi, "source": source}}


def _reglages_sachets_path() -> Path:
    """Next to the station's database, which a new Setup keeps (config.json it overwrites)."""
    return _memo_etiquettes().parent / "etiquettes_reglages.json"


def _decalage_sachets(cfg) -> tuple[float, float]:
    """Where the doypack print sits on the pre-printed stock, (right, down) in mm: the default,
    then label_button\\config.json, then what was set on the page (it wins)."""
    import json
    d = tuple(float(v) for v in (cfg.get("etiquettes_decalage_mm") or zpl.DECALAGE_SACHETS_MM))
    try:
        r = json.loads(_reglages_sachets_path().read_text(encoding="utf-8"))
        d = (float(r["droite_mm"]), float(r["bas_mm"]))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return d


def _qr_droite() -> float:
    """The bag code's own shift to the right, mm, after the sticker's (« QR » on step 3's settings, Saad and Lukas,
    2026-11-17: 37 sat right of the BATCH/g gap, 33.5 left of it). 0 until set."""
    import json
    try:
        return float(json.loads(_reglages_sachets_path().read_text(encoding="utf-8")).get("qr_droite_mm", 0))
    except (OSError, ValueError, TypeError, AttributeError):
        return 0.0


class ReglagesSachetsIn(BaseModel):
    droite_mm: float   # + right, - left
    bas_mm: float      # + down, - up
    qr_droite_mm: float | None = None   # the code alone, + right; None = left as it is


@app.get("/etiquettes/reglages")
def etiquettes_reglages():
    droite, bas = _decalage_sachets(_cfg_etiquettes())
    return {"droite_mm": droite, "bas_mm": bas, "qr_droite_mm": _qr_droite()}


@app.post("/etiquettes/reglages")
def etiquettes_reglages_poser(body: ReglagesSachetsIn):
    """Set on the page while test-printing one label (Saad, 2026-10-04: the print sat ~3 mm left).
    Bounded so a typo cannot push the text off the sticker."""
    import json
    r = {"droite_mm": body.droite_mm, "bas_mm": body.bas_mm,
         "qr_droite_mm": _qr_droite() if body.qr_droite_mm is None else body.qr_droite_mm}
    if not all(abs(v) <= 10 for v in r.values()):
        return {"ok": False, "problems": ["Décalage de -10 à 10 mm."]}
    p = _reglages_sachets_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(r), encoding="utf-8")
    return {"ok": True, **r}


class ImprimerIn(BaseModel):
    lignes: list[int] | None = None   # None = the whole file; else the chosen labels (reprint)
    fichier: str = ""                 # "" = the current file; else a dated copy in historique\
    # step 3: the file the page previewed, as /etiquettes/apercu named it (« copie »). "" = a page from before
    # the verify-2 Setup: the current file, as it was
    copie: str = ""


#: one step-3 print at a time: two windows' clicks both reached the Zebra and were both recorded as a first print
_imprimer_lock = threading.Lock()


def _fichier_vu(cfg, courant: Path, copie: str) -> Path | None:
    """The label file the page previewed at step 3, by the name /etiquettes/apercu gave it: the current file
    while it is still that one, else its dated copy in historique\\ (another window's « Préparer » replaced
    EXPORT ETIQUETTE.xlsx since: the stickers by position there are another export's). None: neither is left."""
    if courant.exists() and _nom_impression(cfg, courant) == copie:
        return courant
    return next((p for p in _historique(cfg) if p.name == copie), None)


def _avec_qr(cfg, chemin: Path, etiquettes: list[dict]) -> list[dict]:
    """The file's labels with their doypack QR (cbdoo/qrcam.py) when the camera's switch is on (_options). The
    orders are those of the click that wrote the file. None found (journal.csv open in Excel, a version B
    click): printed without, the packer ticks by hand."""
    from . import qrcam
    if not _options()["camera_qr"]:
        return etiquettes
    bacs = _clics(cfg).get(_cle_clic(_nom_impression(cfg, chemin)), ("", {}))[1]
    if not bacs:
        _noter(f"etiquettes : pas de QR pour {chemin.name}, ses commandes ne sont pas dans journal.csv")
    return qrcam.poser_qr(etiquettes, lambda bac: bacs.get(_bac_commande(bac)))


@app.post("/etiquettes/imprimer")
def etiquettes_imprimer(body: ImprimerIn | None = None):
    """One print job for the chosen labels, raw ZPL to the Zebra (zpl.send_to), in file order."""
    if not _imprimer_lock.acquire(blocking=False):
        return {"ok": False, "problems": ["Déjà en cours, patientez."]}
    try:
        cfg = _cfg_etiquettes()
        chemin = _fichier_etiquettes(cfg, body.fichier if body else "")
        if chemin is None:
            return {"ok": False, "problems": ["Ce fichier n'est plus dans « historique » : cliquez sur « ↻ Actualiser »."]}
        if body is not None and body.copie and not body.fichier:   # step 3: the labels the page shows, by identity
            chemin = _fichier_vu(cfg, chemin, body.copie)
            if chemin is None:
                return {"ok": False, "problems": [
                    "Les étiquettes ont changé depuis l'aperçu (un autre « Préparer ») : rien n'est imprimé. "
                    "Cliquez sur « ↻ Actualiser »."]}
        etiquettes = _avec_qr(cfg, chemin, _etiquettes_du_fichier(cfg, chemin)[1])
        tout = body is None or body.lignes is None
        rangs = range(len(etiquettes)) if tout else [i for i in sorted(set(body.lignes)) if 0 <= i < len(etiquettes)]
        choix = [etiquettes[i] for i in rangs]
        if not choix:
            return {"ok": False, "problems": ["Aucune étiquette à imprimer : cliquez d'abord sur « Étiquettes du jour »."]}
        if body is not None and body.fichier:   # a reprint of a named export: its order on each sticker (Lukas, 2026-10-08)
            commandes = _clics(cfg).get(_cle_clic(chemin.name), ("", {}))[1]
            choix = [{**e, "commande": commandes.get(_bac_commande(e["bac"]), "")} for e in choix]
        r = _imprimer_sachets(cfg, choix)
        if r["ok"]:   # at the Zebra now: written down after, never in its way
            _noter_impressions(cfg, chemin, choix, None if tout else list(rangs), bool(body and body.fichier))
            if tout and not (body and body.fichier):   # the whole file: step 3 of the round that wrote it
                from datetime import datetime
                try:
                    _tournee_etape("3", cree=f"{datetime.fromtimestamp(chemin.stat().st_mtime):%d/%m %H:%M}",
                                   # its dated copy: only the round that wrote that copy
                                   fichier=chemin.name if chemin.parent.name == "historique" else None)
                except OSError:   # the file went away after the print: nothing to say of the round
                    pass
        return r
    finally:
        _imprimer_lock.release()


# -- what went to the Zebra (2026-10-12). 458757: a reprint from « Réimprimer une ancienne commande » put a
# sixth bag in the parcel, and on 12 Oct nobody could see which stickers had come out. Every sticker this
# page prints is a line of impressions.csv beside journal.csv, and the page shows when each was first
# printed before it prints one again.

IMPRESSIONS_TETE = ["date", "fichier", "bac", "commande", "produit", "grammes", "motif"]


def _nom_impression(cfg, chemin: Path) -> str:
    """The name impressions.csv keeps for a label file: a dated copy's own; the current file by the copy its
    click wrote beside it (shutil.copy2: same size and time), so its step-3 print and a later « Réimprimer
    une ancienne commande » of the same labels are one file."""
    from datetime import datetime
    if chemin.parent.name == "historique":
        return chemin.name
    try:
        st = chemin.stat()
        for p in _historique(cfg):   # newest first: the current file's copy is the first one looked at
            s = p.stat()
            if s.st_size == st.st_size and int(s.st_mtime) == int(st.st_mtime):
                return p.name
        return f"{chemin.name} du {datetime.fromtimestamp(st.st_mtime):%Y-%m-%d %H%M}"
    except OSError:
        return chemin.name


def _cle_impression(e) -> tuple[str, str, str]:
    """A sticker as impressions.csv finds it again: its bin as the file writes it, its product, its grams."""
    from .poste import button
    return button.cell_text(e.get("bac")), button.cell_text(e.get("nom")), button.cell_text(e.get("poids"))


def _impressions(cfg, nom: str) -> dict[tuple[str, str, str], tuple[str, str]]:
    """{sticker: (first, last time it was printed)} of one label file. {} when none is on record, or when
    impressions.csv cannot be read (open in Excel): the page then goes by the file's own time."""
    import csv
    vus: dict[tuple[str, str, str], tuple[str, str]] = {}
    try:
        with (_etiquettes_out(cfg) / "impressions.csv").open(encoding="utf-8-sig", errors="replace", newline="") as f:
            # ponytail: ~300 lines an export; the plain test first keeps a year of them quick to read
            for r in csv.reader((ligne for ligne in f if nom in ligne), delimiter=";"):
                if len(r) >= 6 and r[1] == nom:
                    k = (r[2], r[4], r[5])
                    vus[k] = (vus.get(k, (r[0], ""))[0], r[0])
    except (OSError, csv.Error):
        pass
    return vus


def _noter_impressions(cfg, chemin: Path, choix: list[dict], rangs: list[int] | None, ancienne: bool) -> None:
    """Each sticker just sent, one line of impressions.csv (motif: first print or reprint, and from where),
    and the job one line of station.log. Never a reason for a print to fail: the labels are already out."""
    import csv
    from datetime import datetime
    try:
        nom = _nom_impression(cfg, chemin)
        vus = _impressions(cfg, nom)
        commandes = _clics(cfg).get(_cle_clic(nom), ("", {}))[1]   # the click that wrote the file names each bin's order
        source = "ancienne commande" if ancienne else "fichier entier" if rangs is None else "sélection"
        quand = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
        lignes = []
        for e in choix:
            bac, produit, grammes = k = _cle_impression(e)
            lignes.append([quand, nom, bac, e.get("commande") or commandes.get(_bac_commande(bac), ""), produit, grammes,
                           f"{'réimpression' if k in vus else 'impression'} ({source})"])
        _noter(f"etiquettes : {len(choix)} envoyée{'s' if len(choix) > 1 else ''} à la Zebra, {nom}, {source}"
               + ("" if rangs is None else f", n° {', '.join(str(i + 1) for i in rangs)}"))
        journal = _etiquettes_out(cfg) / "impressions.csv"
        neuf = not journal.exists()
        journal.parent.mkdir(parents=True, exist_ok=True)
        with journal.open("a", newline="", encoding="utf-8-sig" if neuf else "utf-8") as f:
            w = csv.writer(f, delimiter=";")
            if neuf:
                w.writerow(IMPRESSIONS_TETE)
            w.writerows(lignes)
    except Exception as err:  # noqa: BLE001  open in Excel, a full disk: the print is done all the same
        _noter(f"etiquettes : impressions.csv pas écrit ({type(err).__name__}: {err})")


def _qr_centre(cfg) -> tuple[float, float] | None:
    """"etiquettes_qr_centre_mm": [x, y], the knob for the real stock. A typo never costs the print job. None =
    the default place of the code printed (zpl.QR_CENTRES: the Micro QR and the rMQR do not sit at the same y)."""
    try:
        x, y = cfg["etiquettes_qr_centre_mm"]
        return float(x), float(y)
    except (KeyError, TypeError, ValueError):
        return None


def _forme_qr(cfg) -> str:
    """The bag stickers' code: the rMQR when « Vérifier les appareils » says so (Saad, 2026-11-17), else the Micro
    QR, or the plain QR when config.json says "etiquettes_qr_micro": false."""
    if _options()["qr_rmqr"]:
        return "rmqr"
    return "micro" if cfg.get("etiquettes_qr_micro", zpl.QR_MICRO) is not False else "qr"


def _qr_mm(cfg) -> float | None:
    """"etiquettes_qr_mm": the code's size on the sticker, the other knob for the camera's reach. None = the
    default of the code printed (zpl.QR_MICRO_MM for the Micro QR, zpl.QR_MM for the plain one)."""
    try:
        return float(cfg["etiquettes_qr_mm"]) if cfg.get("etiquettes_qr_mm") else None
    except (TypeError, ValueError):
        return None


def _imprimer_sachets(cfg, choix: list[dict]) -> dict:
    """The labels to the team's Zebra, one job, as the day's labels print (stock, shift, speed)."""
    cible, (w, h, dpi, _) = _stock_equipe(cfg)
    if cible is None:
        return {"ok": False, "problems": [
            "Imprimante Zebra introuvable sur ce PC (un nom avec « ETIQUETTE » et « CBDOO »). "
            "Ajoutez \"etiquettes_imprimante\": \"<nom exact>\" dans label_button\\config.json."]}
    try:
        # etiquettes_decalage_mm [right, down]: the knob if the print sits off the pre-printed stock
        job = zpl.build_etiquettes_sachets(choix, dpi, int(cfg.get("etiquettes_vitesse", 3)),
                                           int(cfg.get("etiquettes_contraste", 30)),
                                           _decalage_sachets(cfg),
                                           _qr_centre(cfg), _qr_mm(cfg), _forme_qr(cfg), _qr_droite())
    except ValueError as err:   # a font missing on this PC
        return {"ok": False, "problems": [str(err)]}
    try:
        zpl.send_to(cible, job)
    except Exception as err:  # noqa: BLE001  queue gone, printer off: said, never a 500
        return {"ok": False, "problems": [f"L'imprimante n'a pas pris le travail ({err})."]}
    return {"ok": True, "imprimees": len(choix), "imprimante": cible}


# -- one CBDOO sticker on demand (Lukas, 2026-10-06: "458185 remplacement des 10g Bubble Crunch par
# 4g Blue Sherbet": a sticker written by hand, name + batch + grams). The variety and the grams
# come from the page, the batch and the category from the sheet's product base, never the page.

def _base_produits():
    """(config, {product key: [batch, VT, type 1, type 2, name, DDM]}) from the sheet, read only."""
    from .poste import button
    _, cfg, sheet, _ = _etiquettes_setup()
    # a sheet error ("#N/A") is an empty field, never printed; a row without a real name is no product
    return cfg, {k: ["" if v in button.MISSING else v for v in r]
                 for k, r in button.read_products(sheet).items() if r[4] not in button.MISSING}


@app.get("/etiquettes/produits")
def etiquettes_produits():
    """The varieties the page offers, with what their sticker will say."""
    from .poste import button
    try:
        cfg, base = _base_produits()
    except button.LabelError as err:
        return {"ok": False, "problems": [str(err)]}
    except button.SansInternet as err:
        return {"ok": False, "problems": [str(err)], **_hors_ligne(err)}
    cible, (w, h, dpi, source) = _stock_equipe(cfg)
    produits = [{"nom": r[4], "batch": r[0], "categorie": button.type_label(r[2], r[3])} for r in base.values()]
    return {"ok": True, "produits": sorted(produits, key=lambda p: button.norm(p["nom"])),
            "imprimante": cible[8:] if cible and cible.startswith("windows:") else cible,
            "stock": {"largeur": w, "hauteur": h, "dpi": dpi, "source": source}}


class UniqueIn(BaseModel):
    nom: str
    grammes: str
    nombre: int = 1
    bac: str = ""        # printed top right, as on the day's labels; may stay empty
    commande: str = ""   # printed on the sticker (the DDM line) and written to etiquettes_a_la_main.csv


@app.post("/etiquettes/unique")
def etiquettes_unique(body: UniqueIn):
    """`nombre` stickers of one variety and weight, each print written to etiquettes_a_la_main.csv."""
    return _imprimer_unique(body.nom, body.grammes, body.nombre, body.bac, body.commande)


def _imprimer_unique(nom_page: str, grammes: str, nombre: int = 1, bac_page: str = "", commande_page: str = "") -> dict:
    """The page's sticker, and the bench's for a bag Jay added after the export (/poste/sav/etiquette).
    "inconnu": the product is not in the base (the bench says « à faire à la main »)."""
    import csv
    import re
    from datetime import datetime
    from .poste import button

    g = grammes.strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,4}(\.[0-9]{1,2})?", g) or float(g) <= 0:
        return {"ok": False, "problems": ["Grammes : un nombre, par exemple 4 ou 0,5."]}
    if not 1 <= nombre <= 20:
        return {"ok": False, "problems": ["De 1 à 20 étiquettes à la fois."]}
    try:
        cfg, base = _base_produits()
    except button.LabelError as err:
        return {"ok": False, "problems": [str(err)]}
    except button.SansInternet as err:   # the bench's flash says it too (Poste.imprimer_sav)
        return {"ok": False, "problems": [str(err)], **_hors_ligne(err)}
    # Jay's spelling may leave the brand out (458488 "Drizzle In Dam"): found when one product only matches
    p = base.get(button.same_product(nom_page, {k: r[4] for k, r in base.items()}))
    if p is None:
        return {"ok": False, "inconnu": True, "problems": [f"« {nom_page.strip()} » n'est pas dans la base produit : "
                                                           "choisissez la variété dans la liste."]}
    batch, _, t1, t2, nom, _ = p
    poids = f"{float(g):g}"   # "04", "4.0" print "4", as the page's preview shows it
    bac = "".join(c for c in re.sub(r"\s+", "", bac_page).upper() if ord(c) < 0x2000)[:8]   # what zpl prints
    # the bench's sticker of a gift Jay added: "B12🎁" prints « CADEAU B12 », as the day's (zpl._champ)
    cadeau = button.GIFT if button.GIFT in bac_page else ""
    nums = re.findall(r"[0-9]{4,}", commande_page)
    commande = " ".join(nums)   # "458185 / 458190" stays two orders
    etiquette = {"bac": bac + cadeau, "nom": nom, "categorie": button.type_label(t1, t2), "batch": batch,
                 "poids": poids, "ddm": "",   # no DDM: the day's labels print none either
                 "commande": " / ".join(nums)}   # printed on the sticker (Lukas, 2026-10-08)
    r = _imprimer_sachets(cfg, [etiquette] * nombre)
    if r["ok"]:
        journal = _etiquettes_out(cfg) / "etiquettes_a_la_main.csv"
        try:
            neuf = not journal.exists()
            journal.parent.mkdir(parents=True, exist_ok=True)
            with journal.open("a", newline="", encoding="utf-8-sig" if neuf else "utf-8") as f:
                w = csv.writer(f, delimiter=";")
                if neuf:
                    w.writerow(["date", "commande", "bac", "produit", "grammes", "batch", "étiquettes"])
                w.writerow([f"{datetime.now():%Y-%m-%d %H:%M}", commande, bac, nom, poids, batch, nombre])
        except OSError:
            r["avertissements"] = ["etiquettes_a_la_main.csv est ouvert dans Excel : cette impression n'y est pas notée."]
    return {**r, "etiquette": etiquette}


# -- carrier labels (Export 3): the shop's plugin books each order ONCE through its own carrier
# plugin, the PDF prints on "ZDesigner EXPÉDITION" in bin order (cbdoo/transporteur.py)

_transporteur_lock = threading.Lock()
#: a status read of the plugin (books nothing): one wc_get_order per order, seconds at most. A shop that hangs
#: answered step 5 after the 90 s a booking may wait on the carrier, and a timed-out booking took 3 minutes
ETAT_S = 15.0
#: a reprint's read of a label already made (creer False): Chronopost may read it back from its own service, but
#: nothing is booked, so no booking's 90 s. With the tablet's status read (ETAT_S) and the sheet it ends before
#: the tablet gives up at 60 s (review 2026-10-14)
REIMPRIME_S = 30.0


def _boutique_etiquettes():
    """The plugin's door, or None. Off unless label_button\\config.json says "transporteur": true:
    each click books paid parcels, so the Setup only carries it when built with --transporteur."""
    from . import transporteur
    if not _cfg_etiquettes().get("transporteur"):
        return None
    return transporteur.depuis_woo_json(_config_feuille().parent / "private" / "woo.json")


def _options_path() -> Path:
    """Next to the station's database, which a new Setup keeps (config.json it overwrites)."""
    return _memo_etiquettes().parent / "poste_options.json"


_options_lock = threading.RLock()   # re-entrant: a save reads under it. A read must not meet the file being replaced


def _options() -> dict:
    """The switches of « Vérifier les appareils ». Off until someone turns them on: the carrier label printed
    on the bin scan, and the doypack QR with its camera check. On until someone turns it off, the safe way
    round: the packer ticks, the camera only marks what it saw. Read each time, so a change holds at once for
    the scan, step 5 and the stickers alike, with no restart. matin_qr (2026-11-16): the morning check also asks
    for a QR shown to the camera, off (the QR camera is not used yet). "modifie": when each switch, and each
    camera choice of the page (cam1, cam2), last really changed, "YYYY-MM-DD HH:MM", for the bench's status bar."""
    import json
    try:
        with _options_lock:
            o = json.loads(_options_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        o = {}
    d = o if isinstance(o, dict) else {}
    m = d.get("modifie")
    return {"au_scan": d.get("au_scan") is True, "camera_qr": d.get("camera_qr") is True,
            "camera_confirmer": d.get("camera_confirmer") is not False, "matin_qr": d.get("matin_qr") is True,
            # the bag stickers' code (2026-11-17): the rectangular rMQR, else the Micro QR (zpl.QR_FORMES)
            "qr_rmqr": d.get("qr_rmqr") is True,
            "modifie": {k: v for k, v in m.items() if isinstance(v, str)} if isinstance(m, dict) else {},
            # the day the morning check ended, done or skipped (_matin_fini): kept here so every save carries it
            "matin_fait": d.get("matin_fait") if isinstance(d.get("matin_fait"), str) else None}


def _matin_fini(jour: str) -> None:
    """The morning check of `jour` ended (Poste._matin_fin): kept beside the switches, which a Setup keeps too, so a
    restart the same day never asks it again (review S1, 2026-11-16: the first bin scanned after a 14:00 restart
    opened nothing, taken by a new check)."""
    import json
    with _options_lock:
        o = {**_options(), "matin_fait": jour}
        _ecrire_entier(_options_path(), json.dumps(o))


class OptionsIn(BaseModel):
    au_scan: bool | None = None
    camera_qr: bool | None = None
    camera_confirmer: bool | None = None
    matin_qr: bool | None = None
    qr_rmqr: bool | None = None


#: each switch as the device journal and the bench's status bar name it (guard 6)
LIBELLES = {"au_scan": "Impression au scan", "camera_qr": "Lecture QR", "camera_confirmer": "Double contrôle à la main",
            "matin_qr": "Contrôle du matin : lecture d'un QR", "qr_rmqr": "Code des sachets rectangulaire (rMQR)"}


@app.get("/poste/options")
def poste_options():
    return {**_options(), "boutique": _boutique_etiquettes() is not None}


def _avis_tournee(avant: bool, apres: bool) -> list[str]:
    """What flipping the scan print does to a round already at its carrier step: its labels came out one
    way, and the rest of the round would now go the other. Said at the switch, in what to do. Flipped back
    to the way the round was booked (t["au_scan"], _tournee_transporteur), there is nothing to say."""
    t = _tournee_lire()
    if avant == apres or not t or not t.get("transporteur") or t.get("fini") or apres == t.get("au_scan", avant):
        return []
    if apres:
        return ["Tournée en cours : les étiquettes de la pile déjà imprimée ressortiront au scan, en double. "
                "Retirez la pile, ou éteignez ce réglage jusqu'à la fin de la tournée."]
    return ["Tournée en cours : les étiquettes déjà créées ne sortiront plus au scan et aucune pile n'a été imprimée. "
            "Ressortez-les avec « Réimprimer » à l'étape Transporteur, ou rallumez ce réglage."]


@app.post("/poste/options")
def poste_options_poser(request: Request, body: OptionsIn):
    """One switch at a time from the page; the other keeps its state. Port 8000 only: the outside door
    (distant.py) opens nothing but its own short list. The bin scan needs the shop's plugin to read from."""
    import json
    # only the station's page, which sends JSON: a form or a body-less POST from another site cannot
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return {"ok": False, **poste_options(), "problems": ["Requête refusée : seule la page du poste change ces réglages."]}
    if body.au_scan and _boutique_etiquettes() is None:
        return {"ok": False, **poste_options(),
                "problems": ["Étiquettes transporteur pas branchées sur ce poste : impression au scan impossible."]}
    with _options_lock:   # two clicks at once: neither lost
        avant = _options()
        voulu = {k: v for k, v in body.model_dump().items() if v is not None}
        # guard 6 (2026-11-16): "who turned that on?" answered by when, written only for a switch that really moved
        changes = {k: v for k, v in voulu.items() if avant[k] != v}
        quand = time.strftime("%Y-%m-%d %H:%M")
        o = {**avant, **voulu, "modifie": {**avant["modifie"], **{k: quand for k in changes}}}
        p = _options_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        _ecrire_entier(p, json.dumps(o))   # a tmp file and os.replace: a crash never leaves half a file
    _noter(f"réglages du poste : impression au scan {o['au_scan']}, contrôle caméra {o['camera_qr']},"
           f" double contrôle à la main {o['camera_confirmer']}, QR du matin {o['matin_qr']},"
           f" code des sachets {'rMQR' if o['qr_rmqr'] else 'Micro QR'}")
    for k, v in changes.items():
        journal_appareils(f"{LIBELLES[k]} : {'oui' if avant[k] else 'non'} -> {'oui' if v else 'non'}")
    if poste is not None:   # the screens at once: the camera reads again
        with contextlib.suppress(Exception):   # the switch is saved: the 15 s refresh catches up
            poste._change()
    return {"ok": True, **poste_options(), "problems": _avis_tournee(avant["au_scan"], o["au_scan"])}


def _au_scan() -> bool:
    """The bin scan prints the carrier label, and step 5 no longer prints its pile: one answer for both."""
    return _options()["au_scan"] and _boutique_etiquettes() is not None


# -- The guards against the team's own slips (Saad, 2026-11-16, PLAN_2026-11-16_gardes.md): the device journal, the
# test page's lease, the bench window's camera reports, the morning check. Every POST below is port 8000 only (the
# outside door, distant.py, opens nothing but its own short list) and JSON only (_json).

#: the device journal (guard 4): past JOURNAL_MAX lines it keeps the last JOURNAL_GARDE
JOURNAL_MAX, JOURNAL_GARDE = 3000, 2000
_journal_appareils_lock = threading.Lock()


def _journal_appareils_path() -> Path:
    """Beside poste_options.json, which a new Setup keeps."""
    return _options_path().parent / "appareils_journal.txt"


def journal_appareils(texte: str) -> None:
    """One dated line in appareils_journal.txt and in station.log (guard 4): to answer « l'appli a planté » with
    what really happened to the devices that morning (the test page left open, a camera down, a switch turned).
    Never raises: what it reports has already happened. ponytail: the file is read back after each line to bound
    it; a few hundred KB at most, and a line is an event of the team's, never a camera frame."""
    _noter(texte)
    try:
        ligne = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(str(texte).split())}"[:500]
        p = _journal_appareils_path()
        with _journal_appareils_lock:
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a", encoding="utf-8") as f:
                f.write(ligne + "\n")
            lignes = p.read_text(encoding="utf-8").splitlines()
            if len(lignes) > JOURNAL_MAX:
                _ecrire_entier(p, "\n".join(lignes[-JOURNAL_GARDE:]) + "\n")
    except Exception:  # noqa: BLE001  station.log has it already
        pass


@app.get("/poste/appareils/journal")
def poste_appareils_journal(n: int = 200):
    """The device journal's last `n` lines, newest first (the « Journal des appareils » card)."""
    try:
        with _journal_appareils_lock:
            lignes = _journal_appareils_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        lignes = []
    return {"lignes": lignes[::-1][:max(1, min(n, JOURNAL_MAX))]}


def _json(request: Request) -> None:
    """As POST /poste/options: only the station's own pages, which send JSON. A form or a body-less POST from another
    site is refused before anything moves."""
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "Requête refusée : seule la page du poste peut faire cela.")


def _ou(qui: str) -> str:
    return "la tablette" if qui == "tablette" else "le portable"


class QuiIn(BaseModel):
    qui: Literal["tablette", "portable"] = "tablette"


@app.post("/poste/test/fermer")
def poste_test_fermer(request: Request, body: QuiIn = QuiIn()):
    """« Fermer le test et reprendre le poste » on a bench screen (guard 1): every test page is told to close
    ("fermer_test"); the bench takes its devices back when their sockets are gone (_test_moins)."""
    _json(request)
    n = _vers(_tests, {"topic": "fermer_test"})
    journal_appareils(f"« Fermer le test et reprendre le poste » touché sur {_ou(body.qui)}"
                      + ("" if n else " (aucune page de test ouverte)"))
    return {"ok": True}


class CamIn(BaseModel):
    etat: Literal["ok", "bloquee", "aucune", "inconnue"]
    texte: str = ""
    nom: str = ""
    rebranchee: str | None = None   # "caméra du colis retrouvée sur un autre port USB", journaled as written


class Cam1In(CamIn):
    etat: Literal["ok", "bloquee", "inconnue"]   # the parcel camera is never "aucune": no parcel photo, no control


class AppareilsIn(BaseModel):
    cam1: Cam1In | None = None
    cam2: CamIn | None = None


@app.post("/poste/appareils")
def poste_appareils(request: Request, body: AppareilsIn):
    """The bench window's cameras, on every change and every 30 s (guard 5): the status bar and the stop screen on
    both devices, each fall and return journaled (Poste.signaler)."""
    _json(request)
    _poste().signaler({k: {**v.model_dump(), "texte": v.texte[:300], "nom": v.nom[:200]}
                       for k, v in (("cam1", body.cam1), ("cam2", body.cam2)) if v is not None})
    return {"ok": True}


class ReparerIn(QuiIn):
    sans_etiquette: bool = False   # « Continuer sans la caméra de l'étiquette », from the tablet


@app.post("/poste/appareils/reparer")
def poste_appareils_reparer(request: Request, body: ReparerIn = ReparerIn()):
    """« Réparer » (or « Continuer sans la caméra de l'étiquette ») touched on the tablet's stop screen: the laptop's
    bench window does it ("reparer"), it holds the cameras. No window: said on both screens, never a silent tap."""
    _json(request)
    n = _vers(_bancs, {"topic": "reparer", **({"sans_etiquette": True} if body.sans_etiquette else {})})
    journal_appareils(("« Continuer sans la caméra de l'étiquette »" if body.sans_etiquette else "« Réparer »")
                      + f" touché sur {_ou(body.qui)}" + ("" if n else " : fenêtre du poste fermée"))
    if not n:
        _poste().dire("Réparer : la fenêtre du poste est fermée sur le portable. Ouvrez « Poste d'expédition »")
    return {"ok": bool(n)}


class ChoixIn(BaseModel):
    cam: Literal[1, 2]
    nom: str = ""   # the camera's name as Chrome gives it, "" = none (the label camera only)


@app.post("/poste/appareils/choix")
def poste_appareils_choix(request: Request, body: ChoixIn):
    """A camera chosen on « Vérifier les appareils » (guard 6): when (modifie.cam1 / cam2, on the status bar) and from
    what to what in the journal. The old name is the one the bench window last reported: the camera it was using."""
    import json
    _json(request)
    k, nom = f"cam{body.cam}", " ".join(body.nom.split())[:200]
    p = _poste()
    with p.lock:
        avant = (p.cams.get(k) or {}).get("nom") or "?"
    with _options_lock:
        o = _options()
        o["modifie"] = {**o["modifie"], k: time.strftime("%Y-%m-%d %H:%M")}
        _ecrire_entier(_options_path(), json.dumps(o))
    journal_appareils(f"{CAMERAS[k]} changée sur « Vérifier les appareils » : {avant} -> {nom or 'aucune'}")
    with contextlib.suppress(Exception):   # saved: the 15 s refresh catches the screens up
        p._change()
    return {"ok": True}


class EtapeIn(BaseModel):
    cle: Literal["pedale", "cam1", "cam2"]
    ok: bool
    texte: str = ""


@app.post("/poste/matin/etape")
def poste_matin_etape(request: Request, body: EtapeIn):
    """A step of the morning check the bench window checked itself (guard 7). The state back."""
    _json(request)
    return _poste().matin_etape(body.cle, body.ok, body.texte[:300])


@app.post("/poste/matin/passer")
def poste_matin_passer(request: Request):
    """« Passer », confirmed: the morning check is gone for today, what it missed journaled. The state back."""
    _json(request)
    return _poste().matin_passer()


def _commandes_du_jour():
    """(config, [(order, bin)]) of the export the sheet holds now, in bin order: the sheet gives
    the bins Chronopost, Colissimo, GLS, oldest first, which is the order Lukas prints in."""
    button, cfg, sheet, _ = _etiquettes_setup()
    tabs = {k: button.resolve_tab(sheet.titles, button.TABS[k]) for k in ("active_bins", "order_bins")}
    active_rows, order_bins = sheet.get_many([(tabs["active_bins"], "A1:A"), (tabs["order_bins"], "A2:B")])
    active = button.active_bins(active_rows)
    bins = {button.cell_text(r[0]).strip(): button.cell_text(r[1]).replace(button.GIFT, "").strip()
            for r in order_bins if len(r) > 1 and button.cell_text(r[0]).strip()}
    rang = {b: i for i, b in enumerate(active)}
    return cfg, sorted(bins.items(), key=lambda ob: (rang.get(ob[1], len(rang)), ob[1]))


def _reglages_path() -> Path:
    """Next to the station's database, which a new Setup keeps (config.json it overwrites)."""
    return _memo_etiquettes().parent / "transporteur_reglages.json"


def _reglages() -> dict:
    """How the carrier label lands on the EXPÉDITION roll: size in %, mm to the right (minus =
    left). The defaults, then label_button\\config.json, then what was set on the page (it wins)."""
    import json
    from . import transporteur

    cfg = _cfg_etiquettes()
    r = {"taille": round(float(cfg.get("transporteur_echelle", transporteur.ECHELLE)) * 100, 1),
         "droite_mm": float((cfg.get("transporteur_decalage_mm") or (transporteur.DECALAGE_MM, 0))[0])}
    try:
        r.update(json.loads(_reglages_path().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    # the bench's own Zebra (EXPÉDITION POSTE, 2026-11-17: at 92 % it left space the main one does not): its own
    # size and shift, the main printer's until someone sets them
    r.setdefault("taille_poste", r["taille"])
    r.setdefault("droite_mm_poste", r["droite_mm"])
    return r


def _reglage(poste: bool = False) -> tuple[float, float]:
    """(size in %, mm to the right) for the main EXPÉDITION Zebra, or for the bench's one (poste)."""
    r = _reglages()
    return (r["taille_poste"], r["droite_mm_poste"]) if poste else (r["taille"], r["droite_mm"])


class ReglagesIn(BaseModel):
    taille: float      # % of the label's real size
    droite_mm: float   # + right, - left
    # the bench's Zebra (EXPÉDITION POSTE): None = left as it is
    taille_poste: float | None = None
    droite_mm_poste: float | None = None


@app.get("/transporteur/reglages")
def transporteur_reglages():
    return _reglages()


@app.post("/transporteur/reglages")
def transporteur_reglages_poser(body: ReglagesIn):
    """Set on the page while test-printing (Saad, 2026-10-03: cut on the right at 92 %).
    Bounded so a typo cannot print a stamp or a label off the roll."""
    import json
    p = _reglages_path()
    try:
        deja = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        deja = {}
    r = {"taille": body.taille, "droite_mm": body.droite_mm}
    # the bench Zebra's: kept once set, else not stored, so they follow the main printer's (_reglages)
    for k in ("taille_poste", "droite_mm_poste"):
        if getattr(body, k) is not None:
            r[k] = getattr(body, k)
        elif isinstance(deja, dict) and k in deja:
            r[k] = deja[k]
    if not all(50 <= r[k] <= 110 for k in ("taille", "taille_poste") if k in r) or \
            not all(abs(r[k]) <= 30 for k in ("droite_mm", "droite_mm_poste") if k in r):
        return {"ok": False, "problems": ["Taille de 50 à 110 %, décalage de -30 à 30 mm."]}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(r), encoding="utf-8")
    return {"ok": True, **_reglages()}


@app.get("/transporteur/etat")
def transporteur_etat(commandes: str | None = None):
    """The export's orders, each with its carrier and whether its label is made yet: one call to
    the shop, nothing booked. actif False = the plugin is not set up on this station.
    ?commandes=458527,... asks about orders of an OLDER export instead (« Réimprimer une ancienne
    commande »), without reading the sheet."""
    from . import transporteur
    from .poste import button

    shop = _boutique_etiquettes()
    if shop is None:
        return {"ok": True, "actif": False}
    shop.timeout = ETAT_S   # reads only: never a booking's 90 s
    if commandes is not None:   # even empty: never the whole export's sheet and shop read by accident
        voulues = [o for o in dict.fromkeys(x.strip() for x in commandes.split(",")) if o.isdigit()][:20]
        try:
            etat = shop.etat(voulues) if voulues else {}
        except Exception as err:  # noqa: BLE001  a timeout, an answer cut or garbled (verify 2): said, never a 500
            return {"ok": False, "actif": True, "problems": [f"La boutique ne répond pas ({err})."]}
        return {"ok": True, "actif": True,
                "commandes": [{"commande": o, "transporteur": s.get("carrier", ""), "creee": bool(s.get("booked")),
                               "suivi": s.get("tracking", ""), "statut": s.get("status", "")}
                              for o in voulues for s in [etat.get(o, {})]]}
    try:
        cfg, commandes = _commandes_du_jour()
        etat = shop.etat([o for o, _ in commandes]) if commandes else {}
    except button.LabelError as err:
        return {"ok": False, "actif": True, "problems": [str(err)]}
    except button.SansInternet as err:   # the step stays on the page, which asks again every 15 s
        return {"ok": False, "actif": True, "problems": [str(err)], **_hors_ligne(err)}
    except Exception as err:  # noqa: BLE001  a timeout, an answer cut or garbled (verify 2): said, never a 500
        return {"ok": False, "actif": True, "problems": [f"La boutique ne répond pas ({err})."]}
    return {"ok": True, "actif": True,
            "imprimante": transporteur.imprimante_expedition(cfg.get("transporteur_imprimante", "")),
            "imprimante_poste": transporteur.imprimante_poste(cfg.get("transporteur_imprimante_poste", ""),
                                                              cfg.get("transporteur_imprimante", "")),
            "au_scan": _au_scan(),
            "reglages": _reglages(),
            "commandes": [{"commande": o, "bac": b, "transporteur": s.get("carrier", ""),
                           "creee": bool(s.get("booked")), "suivi": s.get("tracking", ""),
                           "statut": s.get("status", "")}
                          for o, b in commandes for s in [etat.get(o, {})]]}


TRANSPORTEUR_TETE = ["date", "export", "commande", "bac", "transporteur", "résultat", "suivi", "raison"]
#: a failed order's place after the re-check (transporteur_imprimer's issue), in the journal's words
ISSUES = {"rien de réservé": "refusée", "PEUT-ÊTRE": "peut-être réservée", "RÉSERVÉE": "réservée",
          "À VÉRIFIER": "à vérifier", "": "pas réimprimée"}


def _noter_transporteur(cfg, lignes) -> None:
    """Each order of a carrier run, (order, bin, carrier, outcome, tracking, why): one dated line in
    station.log and one in transporteur_journal.csv beside journal.csv (2026-10-12: a refusal lived in the
    page's memory only, so 458921 and 458883 left no trace once it reloaded). An order the sheet no longer
    holds gets its export and bin from journal.csv. Never a reason for the run to fail: its parcels are
    booked already."""
    import csv
    from datetime import datetime
    try:
        lignes, ou = list(lignes), {}
        clics = _clics(cfg)
        for cle in sorted(clics):   # the newest click that prepared an order wins
            export, bacs = clics[cle]
            ou.update({o: (export, b) for b, o in bacs.items()})
        quand = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
        rows = []
        for o, bac, qui, resultat, suivi, raison in lignes:
            export, bac = ou.get(o, ("", ""))[0], bac or ou.get(o, ("", ""))[1]
            raison = " ".join(str(raison).split())   # a proxy's HTML page on one line
            _noter(f"transporteur : commande {o} bac {bac or '?'} {qui or '?'} : {resultat}"
                   + (f", suivi {suivi}" if suivi else "") + (f" ({raison})" if raison else ""))
            rows.append([quand, export, o, bac, qui, resultat, suivi, raison])
        chemin = _etiquettes_out(cfg) / "transporteur_journal.csv"
        neuf = not chemin.exists()
        chemin.parent.mkdir(parents=True, exist_ok=True)
        with chemin.open("a", newline="", encoding="utf-8-sig" if neuf else "utf-8") as f:
            w = csv.writer(f, delimiter=";")
            if neuf:
                w.writerow(TRANSPORTEUR_TETE)
            w.writerows(rows)
    except Exception as err:  # noqa: BLE001  open in Excel, a full disk: the run is done all the same
        _noter(f"transporteur : transporteur_journal.csv pas écrit ({type(err).__name__}: {err})")


class TransporteurIn(BaseModel):
    commandes: list[str] = []   # exactly the orders the page showed and the user confirmed
    creer: bool = False         # True books what has no label yet; False only reprints, never books
    # « Réimprimer une ancienne commande » (Lukas, 2026-10-08: A16's address fixed after its export):
    # ONE order that is not in the current export, booked only if it has no label yet
    hors_export: bool = False
    # a reprint out on the bench's Zebra instead (Lukas, 2026-11-17: "print some in both printers to compare");
    # a reprint only: a booking always prints where the round's pile is
    sur_poste: bool = False


@app.post("/transporteur/imprimer")
def transporteur_imprimer(request: Request, body: TransporteurIn | None = None):
    return _transporteur_imprimer(request, body, poste=bool(body and body.sur_poste and not body.creer))


def _transporteur_imprimer(request: Request, body: TransporteurIn | None = None, poste: bool = False):
    """`poste`: out on the bench's Zebra (transporteur.imprimante_poste): the tablet's reprint, and step 5's
    « Au poste » reprint (sur_poste, never with creer). Make the confirmed orders' missing labels (or reprint the chosen ones), then one print job
    in bin order. Books only what the user saw: an order that left the export since the page was
    read stops everything, and an empty or partial POST can only reprint. The printer is found
    BEFORE anything is booked: a parcel paid for and no paper is the one outcome to avoid. A shop
    that stops answering stops the run; one order refused does not."""
    from . import transporteur
    from .poste import button

    # only the station's page, which sends JSON: a form or a beacon from another site cannot
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return {"ok": False, "rien_reserve": True, "problems": ["Requête refusée : seule la page du poste imprime."]}
    body = body or TransporteurIn()
    shop = _boutique_etiquettes()
    if shop is None:
        return {"ok": False, "rien_reserve": True, "problems": ["Étiquettes transporteur pas branchées sur ce poste."]}
    if not body.creer:   # a label already made is read, never booked: no carrier's 90 s (the tablet gives up at 60 s)
        shop.timeout = REIMPRIME_S
    voulues = list(dict.fromkeys(str(o).strip() for o in body.commandes if str(o).strip()))
    if not voulues:
        return {"ok": False, "rien_reserve": True, "problems": ["Aucune commande choisie."]}
    if not _transporteur_lock.acquire(blocking=False):
        return {"ok": False, "rien_reserve": True, "problems": ["Déjà en cours, patientez."]}
    try:
        # the round this run is part of: a « Préparer » in another window during the run starts another one
        tour = (_tournee_lire() or {}).get("id")
        # a booking may wait on the carrier's own web service; a status read never needs that long
        attente = getattr(shop, "timeout", None)

        def lire_etat(orders):
            shop.timeout = ETAT_S
            try:
                return shop.etat(orders)
            finally:
                if attente is not None:
                    shop.timeout = attente

        def avant(probleme):   # refused before anything was booked
            if body.creer:   # a booking click that booked nothing: station.log says it too (2026-10-12)
                _noter(f"transporteur : rien de créé pour {', '.join(voulues)} : {probleme}")
            return {"ok": False, "rien_reserve": True, "problems": [probleme]}

        try:
            cfg, commandes = _commandes_du_jour()
        except button.LabelError as err:
            return avant(str(err))
        except button.SansInternet as err:   # before the shop is asked anything: nothing is booked
            return {**avant(str(err)), **_hors_ligne(err)}
        nom = (transporteur.imprimante_poste(cfg.get("transporteur_imprimante_poste", ""),
                                             cfg.get("transporteur_imprimante", "")) if poste
               else transporteur.imprimante_expedition(cfg.get("transporteur_imprimante", "")))
        if nom is None:
            return avant("Imprimante EXPÉDITION introuvable sur ce PC : rien n'est créé. Ajoutez "
                         "\"transporteur_imprimante\": \"<nom exact>\" dans label_button\\config.json.")
        bacs, etat = dict(commandes), {}
        if body.creer:
            partie = [o for o in voulues if o not in bacs]
            if body.hors_export:
                # one order at a time, and never one of the current export: those go through the step's list
                if len(voulues) != 1 or not partie:
                    return avant("Une seule commande à la fois, et pas une de l'export en cours "
                                 "(celles-là : étape « Étiquettes transporteur »). Rien n'est créé.")
            elif partie:
                return avant(f"L'export a changé depuis l'affichage ({', '.join(partie)} n'y est plus) : "
                             "« Actualiser », puis recliquer. Rien n'est créé.")
            try:
                etat = lire_etat(voulues)
            except Exception as err:  # noqa: BLE001  a timeout, an answer cut or garbled: nothing booked yet
                return avant(f"La boutique ne répond pas ({err}) : rien n'est créé.")
            if body.hors_export:
                o, s = voulues[0], etat.get(voulues[0], {})
                if s.get("booked"):
                    return avant(f"Commande {o} : son étiquette existe déjà, rien n'est recréé. "
                                 "« Réimprimer l'étiquette transporteur » la ressort.")
                if not s.get("carrier"):
                    return avant(f"Commande {o} : aucun transporteur (Chronopost, Colissimo, GLS) sur la commande.")
                choix = [o]
            else:
                choix = [o for o, _ in commandes if o in voulues
                         and etat.get(o, {}).get("carrier") and not etat[o].get("booked")]
        else:   # a reprint reads only: any order, the export's in bin order first
            choix = [o for o, _ in commandes if o in voulues] + [o for o in voulues if o not in bacs]
        if not choix:
            return avant("Aucune étiquette transporteur à créer : déjà faites entre-temps ? « Actualiser ».")

        faites, echecs, incertains = [], [], set()
        for o in choix:
            try:
                e = shop.etiquette(o, creer=body.creer)
            except transporteur.EtiquetteRefusee as err:
                echecs.append((o, str(err)))
                # not the plugin's own answer (a proxy's 504), "busy" or a crash: PHP may still be
                # booking it, and a status read right now would wrongly say "not booked"
                if err.error in (None, "busy", "crash"):
                    incertains.add(o)
                    if err.error is None and err.code >= 500:
                        echecs[-1] = (o, f"{err}. Arrêté ici")
                        break   # the shop is choking: queue nothing more behind it
                continue
            except OSError as err:   # timeout, no network: the next 30 would wait just as long
                echecs.append((o, f"la boutique ne répond plus ({err}). Arrêté ici"))
                incertains.add(o)
                break
            except Exception as err:  # noqa: BLE001  an answer cut mid-PDF or garbled (verify 2): PHP may have
                # booked it, and the parcels booked before it in this run must still print, never a bare 500
                echecs.append((o, f"la boutique a mal répondu ({type(err).__name__}: {err}). Arrêté ici"))
                incertains.add(o)
                break
            faites.append({"commande": o, "bac": bacs.get(o, ""), "transporteur": e["transporteur"],
                           "suivi": e["suivi"], "nouvelle": e["nouvelle"], "pdf": e["pdf"]})

        # A failure after the carrier's web service may still be a paid parcel (a timeout while
        # PHP books on): ask the shop, never guess, before telling the team anything.
        apres = {}
        if echecs and body.creer:
            try:
                apres = lire_etat([o for o, _ in echecs])
            except Exception:  # noqa: BLE001  a timeout, an answer cut or garbled: « À VÉRIFIER », and what was made prints
                apres = None

        def issue(o):   # where a failed order stands once the shop was asked again
            s = None if apres is None else apres.get(o, {})
            if not body.creer:
                return ""
            if s is not None and s.get("booked"):
                return "RÉSERVÉE"
            if o in incertains:
                return "PEUT-ÊTRE"
            return "À VÉRIFIER" if s is None else "rien de réservé"

        def dit(o, why):
            return why + {"": "", "RÉSERVÉE": " → RÉSERVÉE chez le transporteur : NE PAS la recréer",
                          "PEUT-ÊTRE": (" → PEUT-ÊTRE en cours de réservation : ne rien refaire (ni ici ni dans "
                                        "WordPress), « Actualiser » dans 5 minutes"),
                          "À VÉRIFIER": " → À VÉRIFIER (« Actualiser ») avant de recommencer",
                          "rien de réservé": " → rien de réservé"}[issue(o)]
        # each order the shop refused or did not answer for, and why, for the page's warning (Michal, 2026-10-08);
        # the page finds the other holes in the pile (never asked, no carrier, not printed) from its own state
        refusees = [{"commande": o, "bac": bacs.get(o, "?"), "raison": dit(o, why)} for o, why in echecs]
        refus = [f"{r['bac']} · {r['commande']} : {r['raison']}" for r in refusees]
        rien_reserve = not faites and (not body.creer or (apres is not None and not incertains
                                                          and not any(s.get("booked") for s in apres.values())))
        # the bin scan prints each one (_etiquette_au_scan): booked here as ever, no pile, and counted as
        # done so that the page and the round read as they do after a pile. An older order still prints now
        au_scan = body.creer and not body.hors_export and _au_scan()
        imprimees, rapport, pas_imprimees = len(faites) if au_scan else 0, "", False
        if faites and not au_scan:
            taille, droite = _reglage(poste)   # the bench's Zebra has its own (2026-11-17)
            try:
                imprimees, rapport = transporteur.imprimer(
                    nom, [f["pdf"] for f in faites],
                    taille / 100,
                    int(cfg.get("transporteur_rotation", transporteur.ROTATION)),
                    (droite, float((cfg.get("transporteur_decalage_mm") or (0, 0))[1])))
            except Exception as err:  # noqa: BLE001  queue gone, printer off: said, never a 500
                pas_imprimees = True
                if body.creer:
                    refus.insert(0, f"Étiquettes créées mais PAS imprimées ({err}) : rallumez "
                                    f"l'imprimante, puis « Réimprimer » (rien n'est recréé).")
                else:   # a reprint booked nothing: never « créées », which reads as a new paid label (review 2026-10-14)
                    quoi = "Étiquettes pas imprimées" if len(faites) > 1 else "Étiquette pas imprimée"
                    refus.insert(0, f"{quoi} ({err}) : rallumez l'imprimante, puis réimprimez.")
        if rapport:
            # which Zebra, with what (2026-11-17: the bench's one printed "the same" whatever its shift)
            rapport = f"{nom} : taille {taille} %, décalage {droite} mm · {rapport}"
        # every order of the run, its outcome dated in station.log and transporteur_journal.csv (2026-10-12)
        faite, echec = {f["commande"]: f for f in faites}, dict(echecs)

        def ligne(o):   # (order, bin, carrier, outcome, tracking, why)
            f, qui = faite.get(o), (etat.get(o) or {}).get("carrier", "")
            if f:
                fait = "créée" if f["nouvelle"] else "déjà créée" if body.creer else "réimprimée"
                return (o, f["bac"], f["transporteur"] or qui, fait + (", PAS imprimée" if pas_imprimees else ""),
                        f["suivi"], "")
            if o in echec:
                return (o, bacs.get(o, ""), qui, ISSUES[issue(o)], ((apres or {}).get(o) or {}).get("tracking", ""),
                        echec[o])
            return (o, bacs.get(o, ""), qui, "pas demandée", "", "la boutique ne répondait plus : arrêté avant elle")
        _noter_transporteur(cfg, (ligne(o) for o in choix))
        if not body.hors_export:   # an older export's order is no part of today's round (bug 6)
            _tournee_transporteur(body.creer, [o for o in voulues if o in bacs], faites, imprimees > 0,
                                  refusees, bool(faites) and not refus, tour, au_scan)
        return {"ok": bool(faites) and not refus, "rien_reserve": rien_reserve, "imprimante": nom, "rapport": rapport,
                "au_scan": au_scan, "imprimees": imprimees, "faites": [{k: v for k, v in f.items() if k != "pdf"} for f in faites],
                "refusees": refusees, "problems": refus}
    finally:
        _transporteur_lock.release()


def _reimprimer_transporteur(request: Request, e1: str) -> dict:
    """One order's carrier label printed again for the tablet (Poste.reimprimer_transporteur). The shop is
    asked first whether it has one (a status read, books nothing), so a label never made is said as such
    (« pas_faite »); then transporteur_imprimer's own reprint, creer False: its printer check, its lock and
    its journal lines. hors_export: the bench's reprint is no step of today's labels round, so « Étiquettes
    du jour » never counts it nor moves its pile on it (review 2026-10-14). An order with no carrier or
    unknown to the shop: its own words."""
    # its JSON-only guard first (review 2026-10-14): a body-less POST from another site never reaches the shop
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return {"ok": False, "problems": ["Requête refusée : seule la page du poste imprime."]}
    from . import renvois
    if renvois.est_renvoi(e1):   # no shop order: Jay's PDF from the CRM, never the plugin (as _etiquette_au_scan)
        return _etiquette_renvoi(e1, "réimprimée (tablette)")
    shop = _boutique_etiquettes()
    if shop is None:
        return {"ok": False, "problems": ["étiquettes transporteur pas branchées sur ce poste."]}
    shop.timeout = ETAT_S   # a read: never a booking's 90 s
    try:
        s = shop.etat([e1]).get(e1, {})
    except Exception as err:  # noqa: BLE001  a timeout, an answer cut or garbled: said, nothing printed
        return {"ok": False, "problems": [f"la boutique ne répond pas ({err})."]}
    if s.get("carrier") and not s.get("booked"):
        return {"ok": False, "pas_faite": True}
    return _transporteur_imprimer(request, TransporteurIn(commandes=[e1], creer=False, hors_export=True), poste=True)


def _etiquette_au_scan(e1: str) -> dict:
    """The bin scan's carrier label (Poste._imprimer_au_scan): the one step 5 booked, out on the EXPÉDITION
    queue. Reads, never books (creer False): a stray scan must not cost a parcel. Not transporteur_imprimer:
    that reads the Google Sheet and answers « Déjà en cours » beside a run, and a scan must do neither."""
    from . import renvois

    if renvois.est_renvoi(e1):   # no shop order: the plugin has no label for it, Jay's PDF is in the CRM
        return _etiquette_renvoi(e1, "imprimée au scan")
    cfg, shop, nom = _cfg_etiquettes(), _boutique_etiquettes(), _imprimante_poste()
    if shop is None or nom is None:
        return {"ok": False, "problems": ["imprimante EXPÉDITION introuvable sur ce PC." if shop
                                          else "étiquettes transporteur pas branchées sur ce poste."]}
    shop.timeout = REIMPRIME_S
    try:
        e = shop.etiquette(e1, creer=False)
        _imprimer_pdf_poste(cfg, nom, e["pdf"])
    except Exception as err:  # noqa: BLE001  shop or printer down: said on the tablet, the packer goes on
        if getattr(err, "error", None) == "no_carrier":   # « Point retrait »: no label to print, nothing wrong
            return {"ok": True}
        if getattr(err, "error", None) == "not_booked":
            return {"ok": False, "pas_faite": True}
        _noter_transporteur(cfg, [(e1, "", "", "pas imprimée au scan", "", str(err))])
        return {"ok": False, "problems": [str(err)]}
    _noter_transporteur(cfg, [(e1, "", e["transporteur"], "imprimée au scan", e["suivi"], "")])
    return {"ok": True}


def _imprimante_poste() -> str | None:
    """The bench's carrier queue (bin scan, tablet reprint): config.json's, else the EXPÉDITION POSTE Zebra."""
    from . import transporteur
    cfg = _cfg_etiquettes()
    return transporteur.imprimante_poste(cfg.get("transporteur_imprimante_poste", ""), cfg.get("transporteur_imprimante", ""))


def _imprimer_pdf_poste(cfg, nom: str, pdf: bytes) -> None:
    """One carrier PDF on the bench's queue, at the bench Zebra's own size and left/right (« Étiquettes du jour »)."""
    from . import transporteur
    taille, droite = _reglage(poste=True)
    transporteur.imprimer(nom, [pdf], taille / 100, int(cfg.get("transporteur_rotation", transporteur.ROTATION)),
                          (droite, float((cfg.get("transporteur_decalage_mm") or (0, 0))[1])))


def _etiquette_renvoi(e1: str, geste: str) -> dict:
    """A renvoi's carrier label on the bench's Zebra (Lukas, 2026-11-17: "print it directly on the logistics
    printer"): the PDF Jay put on it in the CRM, read now (he may add it after « Préparer »), printed as an
    order's. {"renvoi": True, "pas_faite": True} while he has not: the bench says so, nothing is printed.
    Never the shop's plugin: a renvoi is no shop order. `geste` is the journal's word for it."""
    from . import renvois, transporteur
    cfg, nom = _cfg_etiquettes(), _imprimante_poste()
    if not cfg.get("crm_url"):
        return {"ok": False, "renvoi": True, "problems": ["CRM pas branché sur ce poste."]}
    if nom is None:
        return {"ok": False, "renvoi": True, "problems": ["imprimante EXPÉDITION introuvable sur ce PC."]}
    try:
        pdf = renvois.etiquette(cfg["crm_url"], cfg.get("crm_cle", ""), e1)
        if pdf is None:
            return {"ok": False, "renvoi": True, "pas_faite": True}
        trop = transporteur.hors_format(pdf)
        if trop:   # an A4 shrunk onto the label: a barcode the depot may not read. Jay saves the 10 x 15 instead
            raise RuntimeError(f"le PDF du CRM n'est pas une étiquette 10 × 15 ({trop}) : "
                               "Jay doit déposer le format 10 × 15 sur le renvoi")
        _imprimer_pdf_poste(cfg, nom, pdf)
    except Exception as err:  # noqa: BLE001  CRM or printer down: said on the tablet, the packer goes on
        _noter_transporteur(cfg, [(e1, "", "renvoi", f"pas {geste}", "", str(err))])
        return {"ok": False, "renvoi": True, "problems": [str(err)]}
    _noter_transporteur(cfg, [(e1, "", "renvoi", geste, "", "")])
    return {"ok": True}


# -- the station's health in station.log (2026-10-07). "Fine after a restart, then the tablet slows
# down, then the laptop": the only dated lines were the watchdog's and Jay's SAV, so no slowdown ever
# left a number behind. One line a minute from a daemon thread, cheap reads only, never a raise.

SANTE_S = 60.0   # one health line a minute
SONDE_S = 0.5    # the event-loop probe's tick
_DEMARRE = time.time()   # when this process loaded the station, within seconds of its start: /version
_sante: threading.Thread | None = None
#: the probe on port 8000's loop: when its next tick is due, and its worst lateness since the last line
_sonde: dict = {"prevu": None, "max": 0.0, "poignee": None}
#: whether Google's address resolves (2026-10-12: two hours without DNS left only 424 tracebacks): ok is
#: None until the first try; depuis = the time of the last change (or of a start without internet)
_internet: dict = {"ok": None, "depuis": None, "erreur": ""}
_internet_fil: threading.Thread | None = None
INTERNET_HOTE = "oauth2.googleapis.com"   # where every sheet read starts: the key's token


def _veiller_internet(dormir=time.sleep, resoudre=socket.getaddrinfo, etat: dict | None = None) -> None:
    """getaddrinfo once a minute, in its own daemon thread: without a network it can hang far longer
    than the health line may wait, so the line only reads what this found. Nothing in it may end it."""
    etat = _internet if etat is None else etat
    while True:
        try:
            resoudre(INTERNET_HOTE, 443)
            ok, erreur = True, ""
        except Exception as e:   # noqa: BLE001  gaierror, a timeout: either way Google is out of reach
            ok, erreur = False, f"{type(e).__name__}: {e}"
        if ok != etat["ok"] and (etat["ok"] is not None or not ok):
            etat["depuis"] = time.strftime("%H:%M:%S")
        etat.update(ok=ok, erreur=erreur)
        dormir(SANTE_S)


# -- Tailscale in the health line (2026-10-12, plan item 14): Catherine's link is this laptop's Funnel,
# so a Tailscale logged out or offline is her dead link while the bench works fine. Read by its own
# daemon thread, as the internet flag: the CLI can hang when its service is stuck, the line never waits.

#: what the last `tailscale status --json` said ("Running en ligne", "absent", "KO (...)"), None until the
#: first try; depuis = the time it last changed (or of a start in any other state than TAILSCALE_OK)
_tailscale: dict = {"etat": None, "depuis": None}
_tailscale_fil: threading.Thread | None = None
TAILSCALE_OK = "Running en ligne"
TAILSCALE_S = 5.0   # the CLI answers in well under a second; past this it is killed and said


def _etat_tailscale(sortie: str) -> str:
    """`tailscale status --json` -> "BackendState en ligne|hors ligne" (Self.Online). Raises ValueError
    when it is no JSON (the service stopped: the CLI then writes its error, not JSON)."""
    import json
    etat = json.loads(sortie)
    if not isinstance(etat, dict):
        raise ValueError("pas un objet JSON")
    en_ligne = (etat.get("Self") or {}).get("Online") is True
    return f"{etat.get('BackendState') or '?'} {'en ligne' if en_ligne else 'hors ligne'}"


def _lire_tailscale(lancer=None, trouver=None) -> str:
    """One `tailscale status --json`, TAILSCALE_S at most. Never raises: no Tailscale on this machine is
    "absent", a CLI that hangs, fails or answers no JSON is "KO (why)"."""
    import subprocess

    from .distant import _tailscale as chemin_tailscale   # Program Files, off PATH (distant.py)
    exe = (trouver or chemin_tailscale)()
    if exe is None:
        return "absent"
    try:
        r = (lancer or subprocess.run)(
            [exe, "status", "--json"], capture_output=True, timeout=TAILSCALE_S,
            text=True, encoding="utf-8", errors="replace",   # peers' names: UTF-8, never the ANSI page
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0)
    except subprocess.TimeoutExpired:
        return f"KO (pas de reponse en {TAILSCALE_S:g} s)"
    except OSError as e:
        return f"KO ({type(e).__name__}: {' '.join(str(e).split())[:60]})"
    try:
        return _etat_tailscale(r.stdout or "")
    except ValueError:   # "failed to connect to local Tailscale service; is Tailscale running?"
        dit = " ".join(((r.stderr or "").strip() or (r.stdout or "").strip() or f"code {r.returncode}").split())
        return f"KO ({dit[:60]})"


def _veiller_tailscale(dormir=time.sleep, lire=None, etat: dict | None = None) -> None:
    """_lire_tailscale once a minute, in its own daemon thread. Nothing in it may end it."""
    etat = _tailscale if etat is None else etat
    while True:
        try:
            dit = (lire or _lire_tailscale)()
        except Exception as e:   # noqa: BLE001  never: _lire_tailscale says its own failures
            dit = f"? ({type(e).__name__})"
        if dit != etat["etat"] and (etat["etat"] is not None or dit != TAILSCALE_OK):
            etat["depuis"] = time.strftime("%H:%M:%S")
        etat["etat"] = dit
        dormir(SANTE_S)


# -- Catherine's link as she sees it (2026-10-16). That night the Funnel's public name vanished while
# `tailscale status` said Running and online and the link opened fine ON the laptop (it reaches itself
# without the internet): only Catherine knew, the next morning. Her link is now the Cloudflare tunnel
# poste-lumecav (Windows service "Cloudflared" -> 127.0.0.1:8001); this asks it over the internet once a
# minute WITH her key, and counts it alive only when this very process answers: a second install, or the
# real bench answering a test machine's probe, is not her link working.

LIEN_PUBLIC = "controle.lume33.cloud"
LIEN_S = 15.0
LIEN_RATES = 2   # this many misses in a row before the bench says it: one network blip paints nothing
#: Cloudflare refuses Python's own User-Agent with its OWN 403 (error 1010, seen 2026-10-16)
LIEN_UA = "cbdoo-station (lien de Catherine)"
LIEN_REFUS = b"Lien invalide"   # distant.Porte._refuser: a station answered, and refused this key
#: ok None until the first answer, and while it cannot be told; depuis = when it last changed (the first
#: miss when it went down)
_lien: dict = {"ok": None, "depuis": None, "erreur": "", "rates": 0, "rate_a": None}
_lien_fil: threading.Thread | None = None


def _hote_public() -> str:
    """Catherine's public address: config.json "lien_public", by default the tunnel in the station exe
    and none from source (a checkout has its own key: the shop's address does not open with it). Typed
    with its https:// or a last / it is still the host."""
    defaut = LIEN_PUBLIC if getattr(sys, "frozen", False) else ""
    try:
        valeur = str(_cfg_etiquettes().get("lien_public", defaut) or "")
    except (OSError, ValueError):
        valeur = defaut
    return re.sub(r"^\s*https?://", "", valeur.strip()).strip("/ ")


def _lire_lien(hote: str, ouvrir=None, cle: str | None = None) -> str | None:
    """One GET of https://<hote>/version with her key, in the cookie (never in a URL a proxy logs):
    "" when THIS process answered (its pid), None when it cannot be told (no address or key, or Cloudflare
    stopped the probe itself with a challenge her browser passes), else why not. Never raises."""
    import json
    import urllib.error
    import urllib.request

    from .distant import COOKIE
    cle = cle if cle is not None else getattr(app.state, "cle_distante", None)
    if not hote or not cle:
        return None
    req = urllib.request.Request(f"https://{hote}/version",
                                 headers={"User-Agent": LIEN_UA, "Cookie": f"{COOKIE}={cle}"})
    try:
        with (ouvrir or urllib.request.urlopen)(req, timeout=LIEN_S) as r:
            code, entetes, corps = r.status, r.headers, r.read(20_000)
    except urllib.error.HTTPError as e:   # Cloudflare's 530 when the tunnel is down comes this way
        code, entetes = e.code, e.headers
        try:
            corps = e.read(200)
        except Exception:   # noqa: BLE001  the code is the news, the body only a detail
            corps = b""
    except Exception as e:   # noqa: BLE001  no DNS, no internet, a timeout, a TLS failure
        return f"{type(e).__name__}: {' '.join(str(e).split())[:60]}"
    if code == 200:
        try:
            pid = json.loads(corps).get("pid")
        except (ValueError, AttributeError):
            pid = None
        return "" if pid == os.getpid() else f"un autre poste repond (pid {pid})" if pid else "HTTP 200 sans le poste"
    if entetes is not None and entetes.get("cf-mitigated"):
        return None
    return "cle refusee par le poste" if code == 403 and LIEN_REFUS in corps else f"HTTP {code}"


def _service_cloudflared(lancer=None) -> str:
    """The tunnel's Windows service, said when the link is down: RUNNING points at Cloudflare or the
    internet, STOPPED at this laptop (Start-Service Cloudflared), absent at a reinstall."""
    import subprocess
    if sys.platform != "win32" and lancer is None:
        return "-"
    try:
        r = (lancer or subprocess.run)(["sc", "query", "Cloudflared"], capture_output=True, timeout=5,
                                       text=True, errors="replace",
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:   # noqa: BLE001
        return f"? ({type(e).__name__})"
    # sc.exe translates its labels (« ÉTAT » on a French Windows) but never the state names
    m = re.search(r"\b(RUNNING|STOPPED|START_PENDING|STOP_PENDING|CONTINUE_PENDING|PAUSE_PENDING|PAUSED)\b",
                  r.stdout or "")
    return m.group(1) if m else ("absent" if r.returncode == 1060 else f"? (code {r.returncode})")


def _dire_lien(texte: str) -> None:
    try:   # station.log is cp1252 under the watchdog: ASCII, as the health line (2026-10-07)
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} lien de Catherine : {texte}"
              .encode("ascii", "backslashreplace").decode(), flush=True)
    except Exception:   # noqa: BLE001  the log gone must not end the watch
        pass


def _veiller_lien(dormir=time.sleep, lire=None, service=None, hote=None, etat: dict | None = None,
                  bench=lambda: poste) -> None:
    """_lire_lien once a minute in its own daemon thread, and the bench told (Poste.lien) when it is
    down. Nothing in it may end it. Each turn writes the state in one update: /lien and the health line
    read it from other threads."""
    etat = _lien if etat is None else etat
    while True:
        try:
            pourquoi = (lire or _lire_lien)((hote or _hote_public)())
        except Exception as e:   # noqa: BLE001  never: _lire_lien says its own failures
            pourquoi = f"? ({type(e).__name__})"
        if pourquoi is None:   # cannot be told: back to « not known », said once, never a band
            if etat["ok"] is not None:
                _dire_lien("impossible a verifier (pas d'adresse ou de cle, ou Cloudflare bloque la sonde)")
            etat.update(ok=None, depuis=None, erreur="", rates=0, rate_a=None)
        else:
            rates = 0 if not pourquoi else etat["rates"] + 1
            rate_a = time.strftime("%H:%M:%S") if rates == 1 else etat["rate_a"]
            ok = True if not pourquoi else False if rates >= LIEN_RATES else etat["ok"]
            if ok is False:
                try:
                    pourquoi += f", service Cloudflared {(service or _service_cloudflared)()}"
                except Exception as e:   # noqa: BLE001
                    pourquoi += f", service Cloudflared ? ({type(e).__name__})"
            depuis = etat["depuis"]
            if ok is not None and ok != etat["ok"] and (etat["ok"] is not None or not ok):
                depuis = rate_a if ok is False else time.strftime("%H:%M:%S")
                _dire_lien("OK" if ok else f"COUPE depuis {depuis} ({pourquoi})")
            etat.update(ok=ok, depuis=depuis, erreur=pourquoi if ok is False else "", rates=rates, rate_a=rate_a)
        p = bench()
        if p is not None:   # a bench built later is told on the next turn
            p.lien = {"depuis": etat["depuis"][:5]} if etat["ok"] is False else None
        dormir(SANTE_S)


def _sonder(boucle: asyncio.AbstractEventLoop) -> None:
    """A tick every SONDE_S on `boucle` (call_later, nothing awaits it): how late it fires is how long
    something held the loop that answers both screens."""
    def armer():
        _sonde["prevu"] = time.monotonic() + SONDE_S
        _sonde["poignee"] = boucle.call_later(SONDE_S, tic)

    def tic():
        _sonde["max"] = max(_sonde["max"], time.monotonic() - _sonde["prevu"])
        armer()
    armer()


def _arreter_sonde() -> None:
    if _sonde["poignee"] is not None:
        _sonde["poignee"].cancel()
    _sonde.update(prevu=None, max=0.0, poignee=None)


def _retard_boucle() -> str:
    """The worst lateness since the last line, then back to zero. A loop stuck right now never
    fires its tick: the time past it counts too."""
    prevu, pire = _sonde["prevu"], _sonde["max"]
    _sonde["max"] = 0.0
    if prevu is None:
        return "-"
    return f"{round(1000 * max(pire, time.monotonic() - prevu, 0.0))} ms"


def _octets_prives() -> int | None:
    """This process's private bytes (Windows: PrivateUsage, Task Manager's commit size); elsewhere
    the resident set, best effort; None when nothing answers."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Compteurs(ctypes.Structure):   # PROCESS_MEMORY_COUNTERS_EX
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (n, ctypes.c_size_t) for n in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage",
                    "PeakPagefileUsage", "PrivateUsage")]
        c = Compteurs(cb=ctypes.sizeof(Compteurs))
        psapi = ctypes.WinDLL("psapi")   # its own copy: the argtypes set here touch no other caller
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        # (HANDLE)-1 is GetCurrentProcess()'s documented pseudo-handle
        return c.PrivateUsage if psapi.GetProcessMemoryInfo(wintypes.HANDLE(-1), ctypes.byref(c), c.cb) else None
    try:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError, IndexError, AttributeError):
        return None


def _ligne_sante() -> str:
    """One dated line: memory, threads, sockets, journal, sheet, loop, internet. A field that cannot
    be read says « ? », the others still come."""
    def lire(f):
        try:
            return f()
        except Exception as e:   # noqa: BLE001  e.g. the journal's base locked: the memory still counts
            return f"? ({type(e).__name__})"

    def memoire():
        o = _octets_prives()
        return "?" if o is None else f"{o / 2**20:.0f} Mo"

    def journal():
        if poste is None:
            return "-"   # the bench is not built yet
        if poste.journal is None:
            return "off"
        s = poste.journal.statut()
        erreur = " ".join(str(s["erreur"] or "").split())[:60]   # one line, whatever the error said
        return f"{s['attente']} en attente" + (f" ({erreur})" if erreur else "")

    def feuille():
        if poste is None:
            return "-"
        # why the last reading failed (2026-10-12: the bench footer had it, the log only « - »)
        erreur = " ".join(str(poste.chargement.get("erreur") or "").split())[:60]
        return (poste.chargement.get("a") or "-") + (f" ({erreur})" if erreur else "")

    def internet():
        ok, depuis = _internet["ok"], _internet["depuis"]
        if ok is None:
            return "?"
        if ok:
            return "ok" + (f" depuis {depuis}" if depuis else "")
        return f"KO depuis {depuis} ({' '.join(_internet['erreur'].split())[:60]})"

    def tailscale():   # what its own thread last read (_veiller_tailscale): never a call from here
        dit, depuis = _tailscale["etat"], _tailscale["depuis"]
        return "?" if dit is None else dit + (f" depuis {depuis}" if depuis else "")

    def lien():   # Catherine's link from outside (_veiller_lien): "-" when no public address is set
        s = dict(_lien)   # one snapshot: its thread writes all of it at once
        if _lien_fil is None:
            return "-"
        if s["ok"] is None:
            return "?"
        if s["ok"]:
            return "ok" + (f" depuis {s['depuis']}" if s["depuis"] else "")
        return f"COUPE depuis {s['depuis']} ({' '.join(s['erreur'].split())[:80]})"

    return (f"{time.strftime('%Y-%m-%d %H:%M:%S')} sante : memoire privee {lire(memoire)}, "
            f"threads {lire(threading.active_count)}, sockets {len(_sockets)}, journal {lire(journal)}, "
            f"feuille lue {lire(feuille)}, boucle {lire(_retard_boucle)} au pire, internet {lire(internet)}, "
            f"tailscale {lire(tailscale)}, lien {lire(lien)}")


def _veiller_sante(dormir=time.sleep) -> None:
    """The daemon thread behind the health line. Nothing in it may end it: a dead thread writes no
    more lines, and the minute it stops is the minute that matters."""
    while True:
        dormir(SANTE_S)
        try:
            # station.log, like the watchdog's and the SAV lines. In ASCII (2026-10-07): under the
            # watchdog this stdout is station.log opened in the ANSI code page (cp1252), which has no
            # « ł »: one in an Apps Script error raised in print and cost the whole line, every minute.
            print(_ligne_sante().encode("ascii", "backslashreplace").decode(), flush=True)
        except Exception as e:   # noqa: BLE001
            try:
                print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} sante : illisible ({type(e).__name__}: {e})"
                      .encode("ascii", "backslashreplace").decode()[:300], flush=True)
            except Exception:   # noqa: BLE001  the log itself is gone
                pass


def _version_setup() -> str | None:
    """The installed Setup's number (Inno's uninstall key, DisplayVersion); None on a dev machine."""
    try:
        import winreg
    except ImportError:
        return None
    cle = r"Microsoft\Windows\CurrentVersion\Uninstall\{8F3C2A51-6D1E-4B7A-9C2F-CBD000057A71}_is1"
    for chemin in ("SOFTWARE\\" + cle, "SOFTWARE\\WOW6432Node\\" + cle):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, chemin) as k:
                return str(winreg.QueryValueEx(k, "DisplayVersion")[0])
        except OSError:
            continue
    return None


def _build_pages() -> str | None:
    """What the pages served are: a short hash of web/'s pages and scripts (verify2 upgrade-db#1, 2026-10-12).
    The tablet's and Catherine's open pages compare it with the one they opened with and reload themselves once
    when a new Setup changes it. None when web/ cannot be read: the pages then never reload."""
    import hashlib
    h = hashlib.sha1()
    try:
        for p in sorted(WEB.iterdir()):
            if p.suffix in (".html", ".js") and p.is_file():
                h.update(p.name.encode("utf-8") + b"\0" + p.read_bytes() + b"\0")
    except OSError:
        return None
    return h.hexdigest()[:12]


# -- le contrôle des colis: Catherine's own computer, same LAN, http://<ip>:8000/controle


@app.get("/version")
def version():
    """Quel programme répond, vraiment. « J'ai installé la nouvelle version » se vérifie ici
    plutôt que de se croire : le chemin dit laquelle des installations tourne, et la liste des
    pages dit ce qu'elle sait servir. `setup` is the Setup number (the exe's date is its build,
    not its install), `pid` and `demarre` say whether the server restarted (2026-10-07), `build`
    which pages it serves: an open page that sees it change reloads itself (2026-10-12)."""
    from datetime import datetime
    exe = Path(sys.executable if getattr(sys, "frozen", False) else __file__)
    return {"exe": str(exe),
            "construit": datetime.fromtimestamp(exe.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            "installe": bool(getattr(sys, "frozen", False)),
            "pages": sorted(p.name for p in WEB.glob("*.html")),
            "controle": (WEB / "controle.html").exists(),
            "setup": _version_setup(),
            "build": _build_pages(),
            "pid": os.getpid(),
            "demarre": datetime.fromtimestamp(_DEMARRE).strftime("%Y-%m-%d %H:%M:%S"),
            "douchette": douchette.etat}


@app.get("/controle")
def controle_page():
    return FileResponse(WEB / "controle.html")


@app.get("/zoom.js")
def zoom_js():
    """The photo viewer the tablet, the laptop and both control pages share."""
    return FileResponse(WEB / "zoom.js", media_type="text/javascript")


@app.get("/controle/etat")
def controle_etat(request: Request):
    p = _poste()
    etat = p.controle_etat()
    # her open page asks every 5 s: the bench says when it stops (Poste._veille). Only an answer through
    # her door (8001, distant.py) counts: a /controle tab left open on the workshop LAN never hides it
    if (request.scope.get("server") or ("", 0))[1] == int(os.environ.get("CBDOO_PORT_DISTANT", "8001")):
        p.controle_vu()
    return etat


@app.post("/controle/cocher")
def controle_cocher():
    return _poste().ctrl_cocher()


@app.post("/controle/erreur")
def controle_erreur(ouvrir: bool = True):
    return _poste().ctrl_erreur(ouvrir)


@app.post("/controle/choisir/{i}")
def controle_choisir(i: int):
    return _poste().ctrl_choisir(i)


@app.post("/controle/note")
def controle_note(body: NoteIn):
    return _poste().ctrl_note(body.note)


@app.post("/controle/repondre")
def controle_repondre(body: VerdictIn):
    """OK, or Erreur with the products she picked and her note."""
    return _poste().ctrl_repondre(body.verdict)
