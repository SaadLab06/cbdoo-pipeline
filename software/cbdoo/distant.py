"""The outside door: the same station, served on a second port, behind a key.

Catherine controls parcels from the Philippines (2026-09-20). Tailscale Funnel gives the bench
laptop a permanent public address and spares her installing anything: she opens a link, that is
the whole of her side. But public means public, and this API has no authentication at all, so
without a lock anyone holding the address could validate parcels or drive /poste/*.

Two ports, rather than a header to guess at:

    8000   the workshop LAN, the tablet and the laptop, untouched
    8001   127.0.0.1 only, behind the key, and this is the one Funnel publishes

So the outside is *always* shut. There is no configuration a tired evening can leave open, and
the packer's tablet does not change by one byte. The alternative, one port plus "is this request
proxied?", fails open the day the proxy stops setting the header it is sniffed by.

Her link:  https://controle.lume33.cloud/controle?k=<key>   (2026-10-16: the Cloudflare tunnel
poste-lumecav, Windows service "Cloudflared", publishes this same port 8001; the Funnel address
https://<laptop>.<tailnet>.ts.net/controle?k=<key> stays as the spare, api.lien)
She opens it once, the cookie is set, she bookmarks it and never thinks about it again.
Her key opens her page and nothing else (verdict #10, 2026-10-13, pour_controle): /controle and its
calls, /zoom.js, the bench photos, /ws and /version. Before, it opened every route of the station,
so whoever held her link could delete a packed parcel, book a carrier label or read Jay's key off
/lien.

Jay's link:  https://<laptop>.<tailnet>.ts.net/sav?k=<his key>   (2026-10-07)
A second key, cle_sav.txt, that opens his SAV page and nothing else: he types the last order he
checked, he has no business validating parcels or reaching the bench.

    tailscale funnel --bg 8001     # once, on the bench laptop; it survives reboots
"""
from __future__ import annotations

import json
import re
import secrets
import subprocess
import sys
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs

COOKIE = "cbdoo_cle"
COOKIE_SAV = "cbdoo_cle_sav"
DEHORS = "cbdoo_dehors"   # the scope key Porte sets on what it lets through (api._local)
PARAM = "k"
AN = 365 * 24 * 3600


def fichier_cle(nom: str = "cle_distante.txt") -> Path:
    """Beside the database, never in Program Files: an update replaces the program and leaves
    the data alone, so Catherine's link survives every new version (and Jay's, cle_sav.txt)."""
    import os
    return Path(os.environ.get("CBDOO_DB", "data/cbdoo.db")).parent / nom


#: her page and its calls: /controle, /controle/etat, /controle/choisir/3... (plain segments only)
_CONTROLE = re.compile(r"/controle(?:/[A-Za-z0-9_-]+)*")
#: the bench photos her page shows, named as Poste.pedale and pedale_etiquette name them (the same
#: rule as api._PHOTO_POSTE, which a test pins): never the old /ship flow's <order>.jpg
_PHOTO = re.compile(r"/photos/[A-Za-z0-9_-]*_\d+(?:_etiquette\d*)?(?:\.apercu|\.carte)?\.jpg")


def pour_controle(chemin: str, genre: str = "http") -> bool:
    """What Catherine's key opens (verdict #10, 2026-10-13): what controle.html calls and nothing
    else. Her page, its five actions and /controle/etat, the photo viewer, the parcel and label
    photos, her socket, and /version, whose `build` reloads her open page after a new Setup
    (read-only, no key in it). Whole paths of plain characters, so no « .. », %2e%2e, %2f or
    backslash ever matches (the router sees the same decoded path the door checks)."""
    if genre == "websocket":
        return chemin == "/ws"
    return (chemin in ("/zoom.js", "/version")
            or bool(_CONTROLE.fullmatch(chemin) or _PHOTO.fullmatch(chemin)))


def pour_sav(chemin: str) -> bool:
    """What Jay's key opens (Michal, 2026-10-06): his page and its two calls, nothing of the bench.
    No « .. »: a path that climbs out of /sav is refused before the router ever sees it."""
    return (chemin == "/sav" or chemin.startswith("/sav/")) and ".." not in chemin


def cle(chemin: Path) -> str:
    """Read if it exists, drawn once if not. Rotating it is deleting the file and restarting:
    her old link stops working, which is exactly what you want the day it leaks."""
    if chemin.exists():
        valeur = chemin.read_text(encoding="utf-8").strip()
        if valeur:
            return valeur
    chemin.parent.mkdir(parents=True, exist_ok=True)
    valeur = secrets.token_urlsafe(24)
    chemin.write_text(valeur, encoding="utf-8")
    return valeur


def _tailscale() -> str | None:
    """Where the command actually is.

    The Windows installer puts it in Program Files and does **not** add it to PATH, so a bare
    "tailscale" finds nothing on a machine where it is installed, signed in and serving. Seen
    2026-09-20 on Saad's laptop: Funnel was on and the install page still said it was missing.
    """
    import os
    import shutil
    sur_le_chemin = shutil.which("tailscale")
    if sur_le_chemin:
        return sur_le_chemin
    for motif in (r"%ProgramFiles%\Tailscale\tailscale.exe",
                  r"%ProgramFiles(x86)%\Tailscale\tailscale.exe"):
        chemin = os.path.expandvars(motif)
        if os.path.exists(chemin):
            return chemin
    return None


def adresse_funnel(port: int = 8001) -> str | None:
    """The laptop's public name, but only once Funnel is really on and aimed at our port.

    One call answers both questions: `serve status --json` lists AllowFunnel per host and what
    each path proxies to. Checking both matters, because printing a link while the funnel is
    down would hand Catherine an address that answers nothing, ten thousand kilometres away.
    """
    exe = _tailscale()
    if exe is None:
        return None
    try:
        sortie = subprocess.run([exe, "serve", "status", "--json"], capture_output=True,
                                timeout=10, text=True,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                                if sys.platform == "win32" else 0)
        etat = json.loads(sortie.stdout or "{}")
    except Exception:   # noqa: BLE001  not running, not signed in, nothing served: all the same here
        return None
    return hote_funnel(etat, port)


def hote_funnel(etat: dict, port: int) -> str | None:
    """The AllowFunnel host whose handlers proxy to our port. Split out so it can be tested
    without a Tailscale on the machine running the tests."""
    cible = f"http://127.0.0.1:{port}"
    for hote, ouvert in (etat.get("AllowFunnel") or {}).items():
        if not ouvert:
            continue
        poignees = ((etat.get("Web") or {}).get(hote) or {}).get("Handlers") or {}
        if any(h.get("Proxy") == cible for h in poignees.values()):
            return hote.rsplit(":", 1)[0]
    return None


class Porte:
    """Raw ASGI rather than a FastAPI middleware, for two reasons: it sees websockets too, and
    /ws is what refreshes her screen; and it can swallow the lifespan, which matters because the
    application is already started by the server on 8000 and must not be started twice."""

    def __init__(self, app, secret: str, secret_sav: str | None = None):
        self.app, self.secret, self.secret_sav = app, secret, secret_sav

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self._laisser_passer_lifespan(receive, send)
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)

        ouvre, cookie = self._valide(scope)
        if not ouvre:
            return await self._refuser(scope, receive, send)
        # marked as come through this door (guards, 2026-11-16): the tunnel reaches 8001 from 127.0.0.1, so
        # her socket looks local; api.ws only takes "test" (the devices page's lease) from a socket that is
        # local AND not marked, or her page could pause the bench
        scope = {**scope, DEHORS: True}
        if cookie is None or scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def avec_cookie(message):
            # she arrived with ?k=... : set the cookie so the link works once and the bookmark
            # keeps working without the key trailing in every address she copies afterwards
            if message["type"] == "http.response.start":
                message = dict(message)
                message["headers"] = list(message.get("headers", [])) + [
                    (b"set-cookie", f"{cookie[0]}={cookie[1]}; Path=/; Max-Age={AN};"
                                    " HttpOnly; Secure; SameSite=Lax".encode("latin-1"))]
            await send(message)

        await self.app(scope, receive, avec_cookie)

    def _valide(self, scope) -> tuple[bool, tuple[str, str] | None]:
        """(the key is good, the cookie to set when it came from the URL). Catherine's key opens
        her page only (pour_controle), Jay's only /sav (pour_sav), each under its own cookie so
        neither link logs the other out; a path neither opens is a 403 whatever the key.
        compare_digest, not ==: a plain comparison leaks the key one character at a time to anyone
        patient enough to time it; on bytes, so a stray accent in the URL is a 403, not a crash."""
        params = parse_qs(scope.get("query_string", b"").decode("latin-1"))
        depuis_url = params.get(PARAM, [None])[0]
        entetes = {k.decode("latin-1").lower(): v.decode("latin-1")
                   for k, v in scope.get("headers", [])}
        biscuits = SimpleCookie(entetes.get("cookie", ""))
        chemin = scope.get("path", "")
        cles = [(COOKIE, self.secret)] if pour_controle(chemin, scope["type"]) else []
        if self.secret_sav and scope["type"] == "http" and pour_sav(chemin):
            cles.append((COOKIE_SAV, self.secret_sav))
        egal = lambda a, b: secrets.compare_digest(a.encode("utf-8"), b.encode("utf-8"))  # noqa: E731
        for nom, secret in cles:
            if depuis_url is not None and egal(depuis_url, secret):
                return True, (nom, secret)
            morceau = biscuits.get(nom)
            if morceau is not None and egal(morceau.value, secret):
                return True, None
        return False, None

    async def _refuser(self, scope, receive, send):
        if scope["type"] == "websocket":
            await receive()   # websocket.connect, which we answer by refusing the handshake
            return await send({"type": "websocket.close", "code": 1008})
        corps = b'{"detail":"Lien invalide ou expire"}'
        await send({"type": "http.response.start", "status": 403,
                    "headers": [(b"content-type", b"application/json"),
                                (b"content-length", str(len(corps)).encode("latin-1"))]})
        await send({"type": "http.response.body", "body": corps})

    @staticmethod
    async def _laisser_passer_lifespan(receive, send):
        """Answer startup and shutdown without touching the application. The server on 8000 owns
        the journal thread, the sheet reader and the scales; running them twice would double every
        parcel sent to Google."""
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return
