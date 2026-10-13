r"""Entry point PyInstaller builds into cbdoo-station.exe.

    cbdoo-station.exe                 serve the app, nothing else (start-expedition.bat on a dev
                                      machine, tests/e2e_poste_exe.py)
    cbdoo-station.exe --app           what the installer's shortcuts run: data in
                                      %LOCALAPPDATA%\CBDOO Station, serve, open the bench window
    cbdoo-station.exe --app /devices  the same, opening the install check page instead
    cbdoo-station.exe --service       what Windows starts at log-on (the installer's Startup
                                      shortcut): no window, keeps a server running and starts
                                      it again if it stops or stops answering (D-v13 col 2)
    cbdoo-station.exe --redemarrer    the « Redémarrer le poste » desktop icon: stops the server
                                      that holds the port, and only it, then lets the watchdog
                                      start a new one (or starts --service when none runs)

--app on a station that already answers only opens the window: the server keeps serving the
tablet whether the laptop's window is open or not. While the --service watchdog runs, --app never
serves at all (2026-10-07): it waits for the watchdog's server and opens the window, so the one
server on the port is always one the watchdog may stop. Built with console=False (no black window),
so when nobody reads stdout the log goes to logs\station-YYYY-MM-DD.log next to the database, one
file a day (cbdoo/logs.py, 2026-10-12; the old single station.log is left where it was).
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

from cbdoo import logs

BROWSERS = [r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
            r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
            r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
            r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
            r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"]


def demander(port: int, chemin: str, timeout: float) -> None:
    """GET a page of the station itself, its whole answer read before hanging up (2026-10-12,
    verdict #24). Closed with the body still unread, the socket ended on a reset instead of a clean
    close, and asyncio on the server's side wrote a 6-line ConnectionResetError traceback into the
    day's log now and then (2,160 of them in the old station.log, 30 to 90 a day). Raises what
    urlopen and read raise: OSError (an HTTP 500 too), HTTPException (an answer cut short)."""
    with contextlib.closing(urllib.request.urlopen(f"http://127.0.0.1:{port}{chemin}", timeout=timeout)) as r:
        r.read()


def answering(port: int) -> bool:
    try:
        demander(port, "/carriers", 1)
        return True
    except (OSError, HTTPException):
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
                      "--disable-component-update", "--disable-extensions",
                      # the bench window behind another one, or minimised, keeps full speed: its
                      # cameras, the pedal and the QR loop work while someone uses the laptop (Lukas,
                      # 2026-10-13). Chrome otherwise slows a covered window's timers to 1 s, then 1 min
                      "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                      "--disable-background-timer-throttling"])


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
        # log_config=None: the process's one setup (logs.configurer), dated and with the key masked
        config = uvicorn.Config(Porte(api, secret, secret_sav), host="127.0.0.1", port=port,
                                log_config=None)
        serveur = uvicorn.Server(config)
        serveur.install_signal_handlers = lambda: None   # uvicorn only does that in the main thread
        serveur.run()

    threading.Thread(target=garder_ouverte, args=(servir, port), name="cbdoo-porte-distante",
                     daemon=True).start()


PAUSE_PORTE = 5       # the first wait before port 8001 is opened again (2026-10-12)
PAUSE_PORTE_MAX = 300


def garder_ouverte(servir, port: int) -> None:
    """Port 8001 kept open in its own thread (2026-10-12, REPORT plan item 11). Before, a server
    that stopped (the port taken at start-up: uvicorn's sys.exit(1), which ends a thread without a
    word) left Catherine's link dead until the next restart of the whole station. Now each stop is
    a dated line and a new try, waiting twice as long each time up to PAUSE_PORTE_MAX. It never
    touches port 8000: a healthy bench is never restarted for her door (the real 8001 failures were
    the internet or Tailscale, which no restart cures)."""
    pause = PAUSE_PORTE
    while True:
        debut = time.monotonic()
        try:
            servir()
            raison = "s'est arrêté"
        except (Exception, SystemExit) as ex:   # noqa: BLE001  SystemExit: the port could not be bound
            raison = f"a échoué ({type(ex).__name__}: {ex})"
        if time.monotonic() - debut > PAUSE_PORTE_MAX:
            pause = PAUSE_PORTE   # it served a good while: a new failure, not the same one again
        noter(f"le port {port} {raison}, nouvel essai dans {pause} s", qui="porte distante")
        time.sleep(pause)
        pause = min(pause * 2, PAUSE_PORTE_MAX)


PANNE_S = 60   # a server that has not answered for this long is stopped and started again
PAUSE_MAX = 600   # the longest wait between two restarts that cure nothing (2026-10-07)
RATES = 3      # probes missed in a row before the station counts as silent (2026-10-07)
POSTE_EXE = "cbdoo-station.exe"   # the only program the watchdog may ever stop


def noter(texte: str, qui: str = "veille") -> None:
    """A line of the watchdog's in the day's log, and it never raises (2026-10-07): on a full disk
    print() raised, which ended the watchdog's loop while its process kept the mutex. `qui` names
    another speaker: port 8001's thread, the restart icon (2026-10-12)."""
    with contextlib.suppress(Exception):
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {qui} : {texte}", flush=True)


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
        demander(port, "/poste/etat", 4)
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


ATTENTE_VEILLE_S = 30   # how long --app waits for the watchdog right after Windows or a log-on starts
DEMARRAGE_S = 600       # "right after": the first ten minutes


def age_session() -> float:
    """Seconds since this log-on: the age of the shell (explorer.exe), which Windows starts with
    the session and which runs the Startup folder. Raises when it cannot be read."""
    u32, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u32.GetShellWindow.restype = ctypes.c_void_p
    k32.OpenProcess.restype = ctypes.c_void_p
    pid = ctypes.c_ulong()
    u32.GetWindowThreadProcessId(ctypes.c_void_p(u32.GetShellWindow()), ctypes.byref(pid))
    h = k32.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        raise OSError("no shell process")
    try:
        temps = [ctypes.c_ulonglong() for _ in range(4)]   # FILETIMEs: creation, exit, kernel, user
        if not k32.GetProcessTimes(ctypes.c_void_p(h), *map(ctypes.byref, temps)):
            raise OSError("GetProcessTimes")
        maintenant = ctypes.c_ulonglong()
        k32.GetSystemTimeAsFileTime(ctypes.byref(maintenant))
        return (maintenant.value - temps[0].value) / 1e7
    finally:
        k32.CloseHandle(ctypes.c_void_p(h))


def juste_apres_ouverture() -> bool:
    """True in the first DEMARRAGE_S of Windows or of this log-on, the minutes when the Startup
    folder may not have run yet; False when neither can be read."""
    try:
        k32 = ctypes.WinDLL("kernel32")
        k32.GetTickCount64.restype = ctypes.c_ulonglong
        if k32.GetTickCount64() / 1000 < DEMARRAGE_S:
            return True
        return age_session() < DEMARRAGE_S
    except Exception:   # noqa: BLE001  not Windows, or the shell is gone: no wait, as before
        return False


def attendre_veille(port: int) -> bool:
    """True when a --service watchdog runs for this port, waiting for it right after a start.

    2026-10-12 (REPORT plan item 11): the desktop icon clicked before Windows ran the Startup
    folder (12 Oct, a reboot about 07:38, the icon at 07:41, the watchdog at 07:42) found no
    watchdog and served by itself. Windows starts the Startup folder some seconds, sometimes a
    minute, after log-on: in those first minutes --app waits up to ATTENTE_VEILLE_S for the
    watchdog's mutex before it decides none runs."""
    if veille_presente(port):
        return True
    if not juste_apres_ouverture():
        return False
    for _ in range(ATTENTE_VEILLE_S):
        time.sleep(1)
        if veille_presente(port):
            return True
    return False


def commande(*args: str) -> list[str]:
    """This program with `args`: the exe once built, run_station.py from source."""
    return [sys.executable, *args] if getattr(sys, "frozen", False) else [sys.executable, __file__, *args]


class Veille:
    """What the watchdog remembers between two probes, one probe per tour() (2026-10-07).

    Before, it probed /carriers with 1 s and stopped only its own child, so a stuck bench, or a
    hung server that an --app had started, waited for a PC restart. Now a station that holds the
    port is silent after RATES probes of /poste/etat missed in a row, and after PANNE_S of silence
    the watchdog stops whichever cbdoo-station.exe holds it, then starts its own. Nobody on the
    port starts one at the first miss, and a restart that cured nothing doubles the next wait."""

    def __init__(self, port: int, dossier: Path):
        self.port, self.dossier = port, dossier   # dossier: logs\, where the day's file is
        self.cmd = commande()
        self.enfant = None        # the server this watchdog started (a Popen)
        self.rates = 0            # probes missed in a row
        self.muet_depuis = None   # when the first of them was missed (monotonic)
        self.signale = False      # another program on the port, already in the log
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
        # the child gets its own handle; closed here, a start that fails every 5 s leaks none. It
        # only catches what Python cannot print (a crash at start-up): told CBDOO_LOGS, the server
        # writes its own lines into the day's file, in UTF-8 and onto the next day's at midnight
        # (2026-10-12; before, the inherited handle wrote cp1252 into one station.log forever)
        try:
            self.dossier.mkdir(parents=True, exist_ok=True)
            # append-only, like the lines (2026-10-12): a crash it catches never lands on another line
            sortie = logs.ouvrir_en_ajout(logs.chemin_du_jour(self.dossier))
        except OSError:
            sortie = None   # no file for a crash at start-up, a server all the same
        try:
            self.enfant = subprocess.Popen(self.cmd, stdout=sortie, stderr=sortie,
                                           env={**os.environ, logs.ENV: str(self.dossier)},
                                           creationflags=0x08000000)   # CREATE_NO_WINDOW
        finally:
            if sortie is not None:
                sortie.close()
        for _ in range(120):   # up to a minute to come up, then build the bench
            if answering(self.port):
                try:
                    demander(self.port, "/poste/etat", 30)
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


def veiller(port: int, dossier: Path) -> None:
    """The watchdog behind --service. One per log-on (a named mutex), so a second one quits.
    It never serves: the server is a child, `cbdoo-station.exe` with no argument, so a crash
    of the server is a restart, never the end of the station."""
    if not ctypes.windll.kernel32.CreateMutexW(None, False, nom_veille(port)) or \
            ctypes.windll.kernel32.GetLastError() == 183:   # ERROR_ALREADY_EXISTS
        return
    veille, vu = Veille(port, dossier), ""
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


REDEMARRAGE_S = 90   # how long « Redémarrer le poste » waits for the new server to answer


def redemarrer(port: int, log: Path) -> None:
    """« Redémarrer le poste », the desktop icon (2026-10-12, REPORT plan item 11): the restart that
    needs no Task Manager, where ending the wrong cbdoo-station.exe can end the watchdog too. It stops
    only the cbdoo-station.exe that holds the port (never the watchdog, which holds none, never
    another program); the watchdog then starts a new server within seconds. With no watchdog (an
    --app that served by itself after a boot) it starts --service, which starts the server and keeps
    it. As after any restart, the open parcel's ticks and photos are in the database: the packer
    scans its bin again (poste.py keeps the open parcel itself in memory)."""
    boite = ctypes.windll.user32.MessageBoxW
    if boite(None, "Redémarrer le poste d'expédition ?\n\nLes fenêtres se reconnectent seules. Sur la "
             "tablette, rescannez le bac du colis en cours : ses coches et ses photos sont gardées.\n\n"
             "Pas pendant « Préparer les étiquettes » ni pendant une impression.",
             "CBDOO Station", 0x21) != 1:   # MB_OKCANCEL | MB_ICONQUESTION, 1 = IDOK
        return
    noter("demandé depuis l'icône du bureau", qui="redémarrage")
    arretes, autres = [], []
    for pid in ecouteurs(port):
        nom = image(pid)
        if pid != os.getpid() and nom.lower() == POSTE_EXE:
            taskkill("/PID", str(pid))   # no /T: an --app's child is the bench window, it reconnects
            arretes.append(pid)
        else:
            autres.append(f"{nom or 'un programme inconnu'} (PID {pid})")
    if autres:
        noter(f"le port {port} est tenu par {', '.join(autres)}, on n'y touche pas", qui="redémarrage")
        boite(None, f"Le port {port} est tenu par {', '.join(autres)} : le poste ne peut pas "
              f"redémarrer.\n\nDétails : {log}", "CBDOO Station", 0x10)
        return
    if not arretes and answering(port):   # netstat found nobody, yet a station answers
        noter("rien trouvé sur le port, rien arrêté", qui="redémarrage")
        boite(None, "Le poste d'expédition répond : rien n'a été arrêté.\n\nS'il reste bloqué, "
              f"réessayez dans une minute.\n\nDétails : {log}", "CBDOO Station", 0x30)
        return
    if not veille_presente(port):
        noter("pas de veille, démarrage de --service", qui="redémarrage")
        subprocess.Popen(commande("--service"), creationflags=0x08000000)   # CREATE_NO_WINDOW
    fin = time.monotonic() + REDEMARRAGE_S
    while time.monotonic() < fin:
        # a new server: the stopped one may answer for a moment while Windows ends it
        if answering(port) and not set(ecouteurs(port)) & set(arretes):
            boite(None, "Le poste d'expédition a redémarré.\n\nLes fenêtres ouvertes se reconnectent "
                  "seules.", "CBDOO Station", 0x40)
            return
        time.sleep(1)
    boite(None, "Le poste d'expédition ne répond pas encore.\n\nAttendez une minute, puis rouvrez "
          f"« Poste d'expédition ».\n\nDétails : {log}", "CBDOO Station", 0x30)


def main() -> None:
    port = int(os.environ.get("CBDOO_PORT", "8000"))
    app = any(a in sys.argv for a in ("--app", "--service", "--redemarrer"))
    if app:   # an update or an uninstall replaces Program Files, never this folder
        data = Path(os.path.expandvars(r"%LOCALAPPDATA%\CBDOO Station"))
        os.environ.setdefault("CBDOO_DB", str(data / "cbdoo.db"))
        os.environ.setdefault("CBDOO_PHOTOS", str(data / "photos"))
    dossier = logs.dossier()
    if sys.stdout is None or os.environ.get(logs.ENV):
        # no console (the icons, the watchdog) or the watchdog's own server: the day's file, in
        # UTF-8 (2026-10-12). uvicorn needs a stdout all the same: its setup writes to it
        sys.stdout = sys.stderr = logs.FichierDuJour(dossier)
    else:
        logs.utf8(sys.stdout, sys.stderr)   # a console or a redirect: UTF-8 too, never cp1252
    log = logs.chemin_du_jour(dossier)   # what a message box names

    if "--redemarrer" in sys.argv:
        redemarrer(port, log)
        return

    if "--service" in sys.argv:
        veiller(port, dossier)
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
        # Right after a boot or a log-on it first gives the watchdog time to start (2026-10-12).
        if attendre_veille(port):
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

    # one logging setup for both servers, before either starts: dated lines, the key masked, the
    # station's probes of itself left out (2026-10-12). log_config=None: uvicorn keeps it
    logs.configurer()
    porte_distante(uvicorn, api)

    try:
        uvicorn.run(api, host="0.0.0.0", port=port, log_config=None)
    except SystemExit as ex:   # uvicorn exits on a port it cannot bind; say so, there is no console
        if app and ex.code:
            ctypes.windll.user32.MessageBoxW(
                None, f"Le poste d'expédition n'a pas démarré.\n\nDétails : {log}", "CBDOO Station", 0x10)
        raise


if __name__ == "__main__":
    main()
