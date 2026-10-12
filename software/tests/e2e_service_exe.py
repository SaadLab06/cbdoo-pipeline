"""The built exe's --service watchdog (D-v13 col 2): it starts a server, a second one quits, and a
killed server comes back on its own. Runs on a spare port with its own data folder.

    python software/tests/e2e_service_exe.py
"""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from http.client import HTTPException
from pathlib import Path

EXE = Path(__file__).resolve().parents[1] / "dist" / "cbdoo-station" / "cbdoo-station.exe"
PORT = 8769
ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name, flush=True)


def up():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/carriers", timeout=1) as r:
            r.read()   # read before closing, as the watchdog does (a reset otherwise, verdict #24)
        return True
    except (OSError, HTTPException):   # HTTPException: a server killed in the middle of its answer
        return False


def wait(cond, s):
    t = time.time()
    while time.time() - t < s:
        if cond():
            return True
        time.sleep(0.5)
    return False


def pids():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq cbdoo-station.exe", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True).stdout
    return [ln.split('","')[1] for ln in out.splitlines() if "cbdoo-station" in ln]


work = Path(tempfile.mkdtemp(prefix="cbdoo_service_"))
env = dict(os.environ, CBDOO_PORT=str(PORT), CBDOO_PORT_DISTANT="0", LOCALAPPDATA=str(work),
           CBDOO_FEUILLE=str(work / "none.json"))
veille = subprocess.Popen([str(EXE), "--service"], env=env)
try:
    check("the watchdog starts a server", wait(up, 60))
    second = subprocess.Popen([str(EXE), "--service"], env=env)
    check("a second watchdog quits at once", wait(lambda: second.poll() is not None, 20))
    servers = [p for p in pids() if p != str(veille.pid)]
    check("one server child", len(servers) == 1)
    pid = servers[0]
    subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True)
    check("the server is gone", wait(lambda: not up(), 10))
    check("the watchdog starts it again", wait(up, 60))
    texte = "".join(f.read_text(encoding="utf-8") for f in (work / "CBDOO Station" / "logs").glob("station-*.log"))
    check("restart is in the day's log", "veille : démarrage du poste" in texte)
finally:
    subprocess.run(["taskkill", "/IM", "cbdoo-station.exe", "/T", "/F"], capture_output=True)
print("ALL PASS" if ok else "SOME FAILED", f"(work folder {work})")
sys.exit(0 if ok else 1)
