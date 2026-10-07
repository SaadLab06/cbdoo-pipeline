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
tablet whether the laptop's window is open or not. Built with console=False (no black window),
so when nobody reads stdout the log goes to station.log next to the database.
CBDOO_BROWSER names the browser when Chrome and Edge are not in their usual places.
"""
import ctypes
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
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


def veiller(port: int, log: Path) -> None:
    """The watchdog behind --service. One per log-on (a named mutex), so a second one quits.
    It never serves: the server is a child, `cbdoo-station.exe` with no argument, so a crash
    of the server is a restart, never the end of the station."""
    if not ctypes.windll.kernel32.CreateMutexW(None, False, "CBDOO-Station-Veille") or             ctypes.windll.kernel32.GetLastError() == 183:   # ERROR_ALREADY_EXISTS
        return
    cmd = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, __file__]
    enfant, muet_depuis = None, None
    while True:
        if answering(port):
            muet_depuis = None
            if enfant is None:
                enfant = "autre"   # an --app started by hand serves already: leave it be
                try:   # build the bench now, so the sheet readings and the 18h recap run
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/poste/etat", timeout=30).close()
                except OSError:
                    pass
        elif enfant is None or enfant == "autre" or enfant.poll() is not None:
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} veille : démarrage du poste", flush=True)
            sortie = open(log, "a", encoding="utf-8", buffering=1)
            enfant = subprocess.Popen(cmd, stdout=sortie, stderr=sortie,
                                      creationflags=0x08000000)   # CREATE_NO_WINDOW
            muet_depuis = time.monotonic()
            for _ in range(120):   # up to a minute to come up, then build the bench
                if answering(port):
                    try:
                        urllib.request.urlopen(f"http://127.0.0.1:{port}/poste/etat", timeout=30).close()
                    except OSError:
                        pass
                    break
                time.sleep(0.5)
        else:   # our server runs but does not answer: hung
            muet_depuis = muet_depuis or time.monotonic()
            if time.monotonic() - muet_depuis > PANNE_S:
                print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} veille : poste bloqué, redémarrage", flush=True)
                subprocess.run(["taskkill", "/PID", str(enfant.pid), "/T", "/F"],
                               capture_output=True, creationflags=0x08000000)
                enfant, muet_depuis = None, None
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

        def when_up():
            for _ in range(120):
                if answering(port):
                    open_window(url)
                    return
                time.sleep(0.5)
        threading.Thread(target=when_up, daemon=True).start()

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
