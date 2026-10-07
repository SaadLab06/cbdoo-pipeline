r"""Entry point PyInstaller builds into cbdoo-station.exe.

    cbdoo-station.exe                 serve the app, nothing else (start-expedition.bat on a dev
                                      machine, tests/e2e_poste_exe.py)
    cbdoo-station.exe --app           what the installer's shortcuts run: data in
                                      %LOCALAPPDATA%\CBDOO Station, serve, open the bench window
    cbdoo-station.exe --app /devices  the same, opening the install check page instead
    cbdoo-station.exe --service       what Windows starts at log-on (the installer's Startup
                                      shortcut): no window, keeps a server running and starts
                                      it again if it stops or stops answering (D-v13 col 2)

--app on a station that already answers only opens the window: the server keeps serving the
tablet whether the laptop's window is open or not. While the --service watchdog runs, --app never
serves at all (2026-10-07): it waits for the watchdog's server and opens the window, so the one
server on the port is always one the watchdog may stop. Built with console=False (no black window),
so when nobody reads stdout the log goes to station.log next to the database.
CBDOO_BROWSER names the browser when Chrome and Edge are not in their usual places.
"""
import contextlib
import csv
import ctypes
import os
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from http.client import HTTPException
from pathlib import Path

BROWSERS = [r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
            r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
            r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
            r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
            r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"]


def answering(port: int) -> bool:
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/carriers", timeout=1).close()
        return True
    except OSError:
        return False


def open_window(url: str) -> None:
    exe = os.environ.get("CBDOO_BROWSER") or next(
        (p for p in map(os.path.expandvars, BROWSERS) if os.path.exists(p)), None)
    if not exe:
        webbrowser.open(url)
        return
    # its own profile: that is where Chrome remembers "localhost may use the camera"
    subprocess.Popen([exe, f"--app={url}",
                      "--user-data-dir=" + os.path.expandvars(r"%LOCALAPPDATA%\cbdoo-station"),
                      "--start-maximized", "--disable-features=TranslateUI",
                      # a cold start of this profile was the slow part of opening a window
                      # (2026-09-24: the station hands over in 0.4 s): skip Chrome's own extras
                      "--no-first-run", "--no-default-browser-check", "--disable-sync",
                      "--disable-component-update", "--disable-extensions"])


def when_up(port: int, url: str) -> bool:
    """Open the window once the station answers: up to a minute, a server's start-up."""
    for _ in range(120):
        if answering(port):
            open_window(url)
            return True
        time.sleep(0.5)
    return False


def porte_distante(uvicorn, api) -> None:
    """The second port, the one Tailscale Funnel publishes, behind Catherine's key.

    Loopback only: nothing on the workshop LAN can reach it, so the only way in from outside is
    through the funnel, and the only way through the funnel is with the key. CBDOO_PORT_DISTANT=0
    turns it off. See cbdoo/distant.py for why it is a second port and not a middleware on 8000.
    """
    port = int(os.environ.get("CBDOO_PORT_DISTANT", "8001"))
    if not port:
        return
    from cbdoo.distant import Porte, cle, fichier_cle

    secret = cle(fichier_cle())
    api.state.cle_distante = secret   # the install page prints the link to send her
    secret_sav = cle(fichier_cle("cle_sav.txt"))   # Jay's, which opens /sav only (2026-10-07)
    api.state.cle_sav = secret_sav

    def servir():
        config = uvicorn.Config(Porte(api, secret, secret_sav), host="127.0.0.1", port=port,
                                log_level="warning")
        serveur = uvicorn.Server(config)
        serveur.install_signal_handlers = lambda: None   # uvicorn only does that in the main thread
        serveur.run()

    threading.Thread(target=servir, daemon=True).start()


PANNE_S = 60   # a server that has not answered for this long is stopped and started again
PAUSE_MAX = 600   # the longest wait between two restarts that cure nothing (2026-10-07)
RATES = 3      # probes missed in a row before the station counts as silent (2026-10-07)
POSTE_EXE = "cbdoo-station.exe"   # the only program the watchdog may ever stop


def noter(texte: str) -> None:
    """A line of the watchdog's in station.log, and it never raises (2026-10-07): on a full disk
    print() raised, which ended the watchdog's loop while its process kept the mutex."""
    with contextlib.suppress(Exception):
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} veille : {texte}", flush=True)


def taskkill(*args: str) -> None:
    """taskkill ... /F with a time limit (2026-10-07). With no memory left to start a process
    (WinError 1455) its OSError ended the watchdog's loop; a stop that fails is tried again later."""
    try:
        subprocess.run(["taskkill", *args, "/F"], capture_output=True, timeout=30,
                       creationflags=0x08000000)   # CREATE_NO_WINDOW
    except (OSError, subprocess.SubprocessError) as ex:
        noter(f"taskkill {' '.join(args)} a échoué : {ex}")


def sonde(port: int) -> bool:
    """The watchdog's probe (2026-10-07): the bench's own state, the call both screens make, with
    4 s to answer. /carriers touches none of the bench (no Poste.lock, no push channel, no
    journal), so a station whose bench was stuck kept answering it and was never restarted."""
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/poste/etat", timeout=4).close()
        return True
    except (OSError, HTTPException):   # an HTTP 500 is an HTTPError, so an OSError too
        return False


def pids_ecoute(netstat: str, port: int) -> list[int]:
    """The PIDs listening on the port for 127.0.0.1, read from `netstat -ano` (2026-10-07).

    A listener is the row with no remote end (0.0.0.0:0, [::]:0): the State column is translated
    on a French or Polish Windows, the addresses never are. TIME_WAIT rows have a remote end and
    PID 0, connections to the tablet a remote end too, so neither counts."""
    locales = {f"0.0.0.0:{port}", f"127.0.0.1:{port}", f"[::]:{port}", f"[::1]:{port}"}
    pids = []
    for ligne in netstat.splitlines():
        c = ligne.split()
        if len(c) >= 4 and c[0].upper() == "TCP" and c[1] in locales and c[2].endswith(":0") \
                and c[-1].isdigit() and int(c[-1]) and int(c[-1]) not in pids:
            pids.append(int(c[-1]))
    return pids


def ecouteurs(port: int) -> list[int]:
    try:
        sortie = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, errors="replace",
                                timeout=30, creationflags=0x08000000).stdout   # CREATE_NO_WINDOW
    except (OSError, subprocess.SubprocessError):
        return []
    return pids_ecoute(sortie or "", port)


def image(pid: int) -> str:
    """The program behind a PID ("cbdoo-station.exe"), or "" when tasklist does not know it."""
    try:
        sortie = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                                capture_output=True, text=True, errors="replace", timeout=30,
                                creationflags=0x08000000).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    for champs in csv.reader((sortie or "").splitlines()):
        if len(champs) > 1 and champs[1] == str(pid):
            return champs[0]
    return ""


def nom_veille(port: int) -> str:
    """The watchdog's mutex, one per log-on. Port 8000 keeps the installed builds' name; a test
    station on a spare port gets its own (2026-10-07), so --app there never waits for the bench's."""
    return "CBDOO-Station-Veille" if port == 8000 else f"CBDOO-Station-Veille-{port}"


def veille_presente(port: int) -> bool:
    """True while a --service watchdog runs for this port (it holds the mutex until it ends)."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenMutexW.restype = ctypes.c_void_p
    h = k32.OpenMutexW(0x00100000, False, nom_veille(port))   # SYNCHRONIZE
    if h:
        k32.CloseHandle(ctypes.c_void_p(h))
        return True
    return ctypes.get_last_error() == 5   # ERROR_ACCESS_DENIED: it exists, another account's


class Veille:
    """What the watchdog remembers between two probes, one probe per tour() (2026-10-07).

    Before, it probed /carriers with 1 s and stopped only its own child, so a stuck bench, or a
    hung server that an --app had started, waited for a PC restart. Now a station that holds the
    port is silent after RATES probes of /poste/etat missed in a row, and after PANNE_S of silence
    the watchdog stops whichever cbdoo-station.exe holds it, then starts its own. Nobody on the
    port starts one at the first miss, and a restart that cured nothing doubles the next wait."""

    def __init__(self, port: int, log: Path):
        self.port, self.log = port, log
        self.cmd = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, __file__]
        self.enfant = None        # the server this watchdog started (a Popen)
        self.rates = 0            # probes missed in a row
        self.muet_depuis = None   # when the first of them was missed (monotonic)
        self.signale = False      # another program on the port, already in station.log
        self.pause = PANNE_S      # silence allowed before the next restart

    def tour(self) -> None:
        if sonde(self.port):
            self.rates, self.muet_depuis, self.signale, self.pause = 0, None, False, PANNE_S
            return
        self.rates += 1
        if self.muet_depuis is None:
            self.muet_depuis = time.monotonic()
        pids = ecouteurs(self.port)
        if not pids and (self.enfant is None or self.enfant.poll() is not None):
            # nobody listens (log-on, a crash): absent, not slow, so it starts on the first miss as
            # before. Three misses there cost about 15 s at every log-on (2026-10-07).
            self.demarrer()
        elif self.rates >= RATES and time.monotonic() - self.muet_depuis > self.pause:
            # RATES: one slow answer is a busy station, not a dead one
            self.muet_depuis = time.monotonic()   # the next try is a pause away, not 5 s
            if self.arreter(pids):
                # a restart cannot cure a bench that fails the same way every time (a 500 from a
                # bad config.json), and each one drops port 8001 and the open parcel: until a good
                # answer, each restart doubles the wait before the next one (2026-10-07)
                self.pause = min(self.pause * 2, PAUSE_MAX)
                noter(f"s'il reste muet, prochain redémarrage après {self.pause} s")

    def demarrer(self) -> None:
        noter("démarrage du poste")
        # the child gets its own handle; closed here, a start that fails every 5 s leaks none
        with open(self.log, "a", encoding="utf-8", buffering=1) as sortie:
            self.enfant = subprocess.Popen(self.cmd, stdout=sortie, stderr=sortie,
                                           creationflags=0x08000000)   # CREATE_NO_WINDOW
        for _ in range(120):   # up to a minute to come up, then build the bench
            if answering(self.port):
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{self.port}/poste/etat", timeout=30).close()
                except (OSError, HTTPException):
                    pass
                break
            time.sleep(0.5)
        # a new server gets its own streak and its own minute (2026-10-07): the old ones were the
        # dead server's, and a slow cold start that then missed one probe was stopped for them
        self.rates, self.muet_depuis = 0, None

    def arreter(self, pids: list[int]) -> bool:
        """Stop the station that holds the port, and nothing else: never the watchdog itself,
        never a program that is not cbdoo-station.exe. No /T on a station it did not start: an
        --app's children are the bench's Chrome window, which reconnects to the new server."""
        mien = self.enfant.pid if self.enfant is not None and self.enfant.poll() is None else None
        cibles = []
        for pid in pids:
            if pid == mien:
                continue   # stopped below, with its tree, as before
            nom = image(pid)
            if pid != os.getpid() and nom.lower() == POSTE_EXE:
                cibles.append(pid)
            elif not self.signale:
                self.signale = True
                noter(f"le port {self.port} est tenu par {nom or 'un programme inconnu'} (PID {pid}), "
                      "on n'y touche pas")
        if mien is None and not cibles:
            return False
        noter("poste bloqué, redémarrage")
        for pid in cibles:
            taskkill("/PID", str(pid))
        if mien is not None:
            taskkill("/PID", str(mien), "/T")
        self.enfant = None
        return True


def veiller(port: int, log: Path) -> None:
    """The watchdog behind --service. One per log-on (a named mutex), so a second one quits.
    It never serves: the server is a child, `cbdoo-station.exe` with no argument, so a crash
    of the server is a restart, never the end of the station."""
    if not ctypes.windll.kernel32.CreateMutexW(None, False, nom_veille(port)) or \
            ctypes.windll.kernel32.GetLastError() == 183:   # ERROR_ALREADY_EXISTS
        return
    veille, vu = Veille(port, log), ""
    while True:
        try:
            veille.tour()
            vu = ""
        except Exception:
            # 2026-10-07: a raise here ended the loop, and in the windowed build the process then
            # waited on a hidden "Unhandled exception" box, mutex held: --app trusted it and never
            # served, and nothing restarted the station. Now the loop always goes on.
            with contextlib.suppress(Exception):
                trace = traceback.format_exc()
                if trace != vu:   # the same failure every 5 s is one entry, not 17 000 a day
                    noter("erreur, la veille continue\n" + trace.rstrip())
                vu = trace
        time.sleep(5)


def main() -> None:
    port = int(os.environ.get("CBDOO_PORT", "8000"))
    app = "--app" in sys.argv or "--service" in sys.argv
    if app:   # an update or an uninstall replaces Program Files, never this folder
        data = Path(os.path.expandvars(r"%LOCALAPPDATA%\CBDOO Station"))
        os.environ.setdefault("CBDOO_DB", str(data / "cbdoo.db"))
        os.environ.setdefault("CBDOO_PHOTOS", str(data / "photos"))
    log = Path(os.environ.get("CBDOO_DB", "data/cbdoo.db")).parent / "station.log"
    if sys.stdout is None:   # no console: uvicorn's log formatter calls sys.stdout.isatty()
        log.parent.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(log, "a", encoding="utf-8", buffering=1)

    if "--service" in sys.argv:
        veiller(port, log)
        return

    if app:
        page = next((a for a in sys.argv[1:] if a.startswith("/")), "/poste?appareils=1")
        url = f"http://localhost:{port}{page}"
        if answering(port):
            open_window(url)
            return
        # 2026-10-07: while the --service watchdog runs, it alone starts servers. An --app that
        # served by itself was a server the old watchdog never stopped, so a hung one waited for
        # a PC restart. Here --app waits for the watchdog's server and opens the window, nothing else.
        if veille_presente(port):
            if not when_up(port, url):
                print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} --app : le poste ne répond pas, "
                      "la veille le redémarre", flush=True)
                ctypes.windll.user32.MessageBoxW(
                    None, "Le poste d'expédition redémarre.\n\nRouvrez-le dans une minute.\n\n"
                    f"Détails : {log}", "CBDOO Station", 0x30)
            return
        threading.Thread(target=when_up, args=(port, url), daemon=True).start()

    import uvicorn
    from cbdoo.api import app as api   # after the env above: the service reads it on import

    porte_distante(uvicorn, api)

    try:
        uvicorn.run(api, host="0.0.0.0", port=port, log_level="info")
    except SystemExit as ex:   # uvicorn exits on a port it cannot bind; say so, there is no console
        if app and ex.code:
            ctypes.windll.user32.MessageBoxW(
                None, f"Le poste d'expédition n'a pas démarré.\n\nDétails : {log}", "CBDOO Station", 0x10)
        raise


if __name__ == "__main__":
    main()
