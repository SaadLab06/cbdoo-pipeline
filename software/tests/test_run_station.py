"""The --service watchdog and --app (run_station.py, 2026-10-07), with no server, no process and no
clock: the probes, netstat, tasklist, taskkill, Popen and time are all faked, so nothing here
stops or starts a program. Each watchdog test drives the real veiller() loop through a small
pretend PC (Monde) and stops it after a number of tours.
"""
import ctypes
import fnmatch
import os
import re
import subprocess
import sys
import threading
import time
import types
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_station as rs  # noqa: E402

PORT = 8000
T0 = 1000.0   # the pretend clock starts here, never at 0

# what `netstat -ano` prints on the bench laptop: the station on 8000 (and its key port 8001),
# the tablet's connection, TIME_WAIT leftovers of the probes, other programs on other ports
NETSTAT = """
Active Connections

  Proto  Local Address          Foreign Address        State           PID
  TCP    0.0.0.0:135            0.0.0.0:0              LISTENING       1056
  TCP    0.0.0.0:445            0.0.0.0:0              LISTENING       4
  TCP    0.0.0.0:8000           0.0.0.0:0              LISTENING       4242
  TCP    0.0.0.0:18000          0.0.0.0:0              LISTENING       77
  TCP    127.0.0.1:8001         0.0.0.0:0              LISTENING       4242
  TCP    127.0.0.1:8000         127.0.0.1:52144        TIME_WAIT       0
  TCP    127.0.0.1:52144        127.0.0.1:8000         TIME_WAIT       0
  TCP    127.0.0.1:8000         127.0.0.1:52150        ESTABLISHED     4242
  TCP    192.168.1.11:8000      192.168.1.23:40112     ESTABLISHED     4242
  TCP    [::]:135               [::]:0                 LISTENING       1056
  TCP    [::]:8080              [::]:0                 LISTENING       91
  UDP    0.0.0.0:8000           *:*                                    66
"""


def test_netstat_finds_the_ipv4_listener_and_nothing_else():
    assert rs.pids_ecoute(NETSTAT, 8000) == [4242]
    assert rs.pids_ecoute(NETSTAT, 8001) == [4242]   # loopback-only, Catherine's door
    assert rs.pids_ecoute(NETSTAT, 18000) == [77]    # 18000 is not 8000
    assert rs.pids_ecoute(NETSTAT, 800) == []
    assert rs.pids_ecoute(NETSTAT, 52144) == []      # a TIME_WAIT end is no listener
    assert rs.pids_ecoute("", 8000) == []


def test_netstat_finds_an_ipv6_listener():
    texte = NETSTAT + "  TCP    [::]:8000              [::]:0                 LISTENING       5150\n"
    assert rs.pids_ecoute(texte, 8000) == [4242, 5150]
    assert rs.pids_ecoute("  TCP    [::1]:8000   [::]:0   LISTENING   6060\n", 8000) == [6060]


def test_only_time_wait_rows_mean_nobody_listens():
    texte = """
  Proto  Local Address          Foreign Address        State           PID
  TCP    127.0.0.1:8000         127.0.0.1:52144        TIME_WAIT       0
  TCP    127.0.0.1:8000         127.0.0.1:52146        TIME_WAIT       0
  TCP    0.0.0.0:8000           0.0.0.0:0              LISTENING       0
"""
    assert rs.pids_ecoute(texte, 8000) == []


def test_netstat_on_a_french_or_polish_windows():
    """The State column is translated there; the addresses are not."""
    fr = """
Connexions actives

  Proto  Adresse locale         Adresse distante       État
  TCP    0.0.0.0:8000           0.0.0.0:0              LISTENING       4242
  TCP    127.0.0.1:8000         127.0.0.1:52144        TIME_WAIT       0
"""
    pl = "  TCP    0.0.0.0:8000           0.0.0.0:0              NASŁUCHIWANIE   4243\n"
    assert rs.pids_ecoute(fr, 8000) == [4242]
    assert rs.pids_ecoute(pl, 8000) == [4243]


def test_tasklist_names_the_program_or_nothing(monkeypatch):
    sorties = {4242: '"cbdoo-station.exe","4242","Console","1","150 000 K"\n',
               5150: '"python.exe","5150","Console","1","40 000 K"\n',
               7: "INFORMATION : aucune tâche en service ne correspond aux critères spécifiés.\n"}
    vus = []

    def run(cmd, **kw):
        vus.append(cmd)
        return types.SimpleNamespace(stdout=sorties[int(cmd[2].split()[-1])], returncode=0)

    monkeypatch.setattr(rs, "subprocess", types.SimpleNamespace(run=run, SubprocessError=subprocess.SubprocessError))
    assert rs.image(4242) == "cbdoo-station.exe"
    assert rs.image(5150) == "python.exe"
    assert rs.image(7) == ""
    assert vus[0] == ["tasklist", "/FI", "PID eq 4242", "/FO", "CSV", "/NH"]


# --------------------------------------------------------------------------------------------
# the watchdog loop, on a pretend PC


class Fin(Exception):
    """Ends veiller()'s endless loop after the tours a test asked for."""


class Enfant:
    def __init__(self, pid):
        self.pid, self.code = pid, None

    def poll(self):
        return self.code


class Monde:
    """The pretend PC: who listens on the port and how it answers, what tasklist says of each PID,
    every taskkill and every Popen, and a clock that only moves when the watchdog waits."""

    def __init__(self, monkeypatch, tmp_path):
        self.t = T0
        self.serveur = None          # who holds the port: {"pid", "carriers", "etat"}
        self.pendu_jusqu_a = 0.0     # the server answers nothing before this time
        self.neuf = {"carriers": True, "etat": True}   # how a server the watchdog starts behaves
        self.images = {}             # PID -> program name, what tasklist answers
        self.enfants, self.tues, self.lances, self.http = [], [], [], []
        self.tours = self.max_tours = 0
        self.erreurs = []            # what a tour raised: the loop survives it now, the test must not
        self.log = tmp_path / "station.log"
        tour = rs.Veille.tour

        def tour_vue(veille):
            try:
                tour(veille)
            except Exception as ex:
                self.erreurs.append(ex)
                raise

        monkeypatch.setattr(rs.Veille, "tour", tour_vue)
        k32 = types.SimpleNamespace(CreateMutexW=lambda *a: 1, GetLastError=lambda: 0)   # no real mutex
        monkeypatch.setattr(rs, "ctypes", types.SimpleNamespace(windll=types.SimpleNamespace(kernel32=k32)))
        monkeypatch.setattr(rs, "time", types.SimpleNamespace(monotonic=lambda: self.t, sleep=self.sleep,
                                                              strftime=time.strftime))
        monkeypatch.setattr(rs, "urllib", types.SimpleNamespace(request=types.SimpleNamespace(urlopen=self.urlopen)))
        monkeypatch.setattr(rs, "subprocess", types.SimpleNamespace(run=self.run, Popen=self.popen,
                                                                    SubprocessError=subprocess.SubprocessError))

    def poste(self, pid, image="cbdoo-station.exe", carriers=True, etat=True):
        self.serveur = {"pid": pid, "carriers": carriers, "etat": etat}
        self.images[pid] = image

    def sleep(self, s):
        self.t += s
        if s == 5:   # the watchdog's pause between two probes
            self.tours += 1
            if self.tours >= self.max_tours:
                raise Fin

    def urlopen(self, url, timeout):
        self.http.append((url, timeout))
        if self.serveur is None:
            raise ConnectionRefusedError(10061, "nothing listens")
        if self.t < self.pendu_jusqu_a or not self.serveur["carriers" if url.endswith("/carriers") else "etat"]:
            self.t += timeout   # a hung server lets the client wait its whole timeout
            raise TimeoutError("timed out")
        return types.SimpleNamespace(close=lambda: None)

    def run(self, cmd, **kw):
        if cmd[0] == "netstat":
            lignes = [NETSTAT.replace(":8000 ", ":7999 ").replace("4242", "1")]   # noise only
            if self.serveur:
                lignes.append(f"  TCP    0.0.0.0:{PORT}           0.0.0.0:0              LISTENING       "
                              f"{self.serveur['pid']}")
            return types.SimpleNamespace(stdout="\n".join(lignes), returncode=0)
        if cmd[0] == "tasklist":
            pid = int(cmd[2].split()[-1])
            nom = self.images.get(pid)
            out = (f'"{nom}","{pid}","Console","1","150,000 K"' if nom
                   else "INFO: No tasks are running which match the specified criteria.")
            return types.SimpleNamespace(stdout=out, returncode=0)
        if cmd[0] == "taskkill":
            pid = int(cmd[cmd.index("/PID") + 1])
            assert pid != os.getpid(), "the watchdog stopped itself"
            self.tues.append((self.t, cmd[1:]))
            if self.serveur and self.serveur["pid"] == pid:
                self.serveur = None
            for e in self.enfants:
                if e.pid == pid:
                    e.code = 1
            return types.SimpleNamespace(stdout="", returncode=0)
        raise AssertionError(f"unexpected command {cmd}")

    def popen(self, cmd, **kw):
        enfant = Enfant(9001 + len(self.enfants))
        self.enfants.append(enfant)
        self.lances.append(self.t)
        if self.serveur is None:
            self.poste(enfant.pid, **self.neuf)
        else:
            enfant.code = 1   # WinError 10048: the port is taken, the child exits at once
            self.images[enfant.pid] = "cbdoo-station.exe"
        return enfant

    def veiller(self, tours):
        self.max_tours = tours
        with pytest.raises(Fin):
            rs.veiller(PORT, self.log)
        # since 2026-10-07 the loop goes on after any error, so an assert of this pretend PC (the
        # watchdog stopping itself, an unexpected command) would pass unseen without this
        assert self.erreurs == [], self.erreurs


def test_two_slow_answers_are_a_busy_station_not_a_dead_one(monkeypatch, tmp_path):
    """An --app's server stalls for two probes, then answers: nothing is started or stopped.
    The old watchdog started a second server on the first miss (it could only fail to bind)."""
    m = Monde(monkeypatch, tmp_path)
    m.poste(4242)
    m.pendu_jusqu_a = T0 + 15
    m.veiller(tours=12)
    assert m.lances == [] and m.tues == []


def test_nothing_on_the_port_starts_a_server_at_the_first_miss(monkeypatch, tmp_path, capsys):
    """Nobody listens (log-on, a crash): the station is absent, not slow, so it starts at once, as
    before. Three misses there cost about 15 s at every log-on (a refused connect takes 2 s on
    Windows), while --app waits for the watchdog's server."""
    m = Monde(monkeypatch, tmp_path)
    m.veiller(tours=8)
    assert m.lances == [T0], m.lances
    assert "veille : démarrage du poste" in capsys.readouterr().out
    assert m.serveur["pid"] == 9001 and m.tues == []


def test_a_slow_new_server_gets_its_own_three_misses(monkeypatch, tmp_path):
    """The server the watchdog starts takes 55 s to come up (a cold start, the antivirus scanning
    _internal), then misses one probe: a busy new server, left alone. Before, it inherited the
    streak and the clock of the start, and that one miss stopped it with /T /F."""
    m = Monde(monkeypatch, tmp_path)
    popen, urlopen, rate = m.popen, m.urlopen, []

    def lent(cmd, **kw):
        m.pendu_jusqu_a = m.t + 55
        return popen(cmd, **kw)

    def une_fois(url, timeout):
        if m.lances and timeout == 4 and not rate:   # the first probe after the start misses
            rate.append(m.t)
            m.t += timeout
            raise TimeoutError("timed out")
        return urlopen(url, timeout)

    monkeypatch.setattr(rs.subprocess, "Popen", lent)
    monkeypatch.setattr(rs.urllib.request, "urlopen", une_fois)
    m.veiller(tours=20)
    assert len(m.lances) == 1 and rate, (m.lances, rate)
    assert m.tues == []


def test_a_bench_that_always_fails_is_restarted_less_and_less_often(monkeypatch, tmp_path, capsys):
    """/poste/etat answers HTTP 500 every time (a bad config.json from a Setup) while /carriers
    answers. A restart cannot cure that, and each one drops port 8001 and the open parcel: the wait
    doubles after every restart that did not help. Before: a restart every 70 s, 25 in 30 min."""
    m = Monde(monkeypatch, tmp_path)
    urlopen = m.urlopen

    def erreur(url, timeout):
        if url.endswith("/poste/etat") and m.serveur is not None:
            raise urllib.error.HTTPError(url, 500, "Internal Server Error", None, None)
        return urlopen(url, timeout)

    monkeypatch.setattr(rs.urllib.request, "urlopen", erreur)
    m.veiller(tours=360)   # 30 minutes
    arrets = [t for t, _ in m.tues]
    assert 2 <= len(arrets) <= 6, arrets
    ecarts = [b - a for a, b in zip(arrets, arrets[1:])]
    assert ecarts == sorted(ecarts) and ecarts[-1] > 4 * ecarts[0], ecarts
    assert f"prochain redémarrage après {rs.PAUSE_MAX} s" in capsys.readouterr().out


def test_a_good_answer_brings_the_wait_back_to_a_minute(monkeypatch, tmp_path):
    """A restart that worked does not make the next stuck bench wait longer."""
    m = Monde(monkeypatch, tmp_path)
    m.poste(4242, etat=False)   # stuck: stopped after a minute, its replacement answers
    urlopen = m.urlopen

    def plus_tard(url, timeout):
        if m.t > T0 + 300 and m.serveur and m.serveur["pid"] == 9001:
            m.serveur["etat"] = False   # then the replacement sticks too
        return urlopen(url, timeout)

    monkeypatch.setattr(rs.urllib.request, "urlopen", plus_tard)
    m.veiller(tours=80)
    assert [c for _, c in m.tues][:2] == [["/PID", "4242", "/F"], ["/PID", "9001", "/T", "/F"]]
    assert m.tues[1][0] - (T0 + 300) < 90, m.tues   # a minute of silence, not two


def test_a_stuck_bench_is_restarted_even_when_carriers_answers(monkeypatch, tmp_path, capsys):
    """The bench hangs (/poste/etat never answers) while /carriers still does, and the server is an
    --app the watchdog did not start: after about a minute that station is stopped, with no /T so
    the bench's Chrome window survives, and the watchdog starts its own."""
    m = Monde(monkeypatch, tmp_path)
    m.poste(4242, etat=False)
    m.veiller(tours=12)
    assert [c for _, c in m.tues] == [["/PID", "4242", "/F"]]
    assert (f"http://127.0.0.1:{PORT}/poste/etat", 4) in m.http   # the probe: the bench, 4 s
    assert m.tues[0][0] - T0 > rs.PANNE_S
    assert len(m.lances) == 1 and m.lances[0] > m.tues[0][0]
    assert m.serveur["pid"] == 9001
    assert "veille : poste bloqué, redémarrage" in capsys.readouterr().out


def test_another_program_on_the_port_is_never_stopped(monkeypatch, tmp_path, capsys):
    """Something that is not cbdoo-station.exe holds 8000 and answers nothing: the watchdog says so
    once in station.log and touches nothing. Starting a server there could only fail to bind."""
    m = Monde(monkeypatch, tmp_path)
    m.poste(5150, image="python.exe", carriers=False, etat=False)
    m.veiller(tours=40)
    assert m.tues == [] and m.lances == []
    out = capsys.readouterr().out
    assert out.count("est tenu par python.exe (PID 5150), on n'y touche pas") == 1, out


def test_a_pid_tasklist_does_not_know_is_never_stopped(monkeypatch, tmp_path):
    m = Monde(monkeypatch, tmp_path)
    m.poste(5151, carriers=False, etat=False)
    del m.images[5151]
    m.veiller(tours=20)
    assert m.tues == []


def test_the_watchdog_never_stops_itself(monkeypatch, tmp_path):
    m = Monde(monkeypatch, tmp_path)
    m.poste(os.getpid(), carriers=False, etat=False)   # tasklist calls it cbdoo-station.exe
    m.veiller(tours=20)
    assert m.tues == []


def test_its_own_hung_child_is_stopped_with_its_tree_as_before(monkeypatch, tmp_path):
    m = Monde(monkeypatch, tmp_path)
    m.neuf = {"carriers": False, "etat": False}   # every server it starts hangs
    m.veiller(tours=12)
    assert m.tues and m.tues[0][1] == ["/PID", "9001", "/T", "/F"]
    assert m.tues[0][0] - m.lances[0] > rs.PANNE_S


def test_an_error_in_a_tour_does_not_end_the_watchdog(monkeypatch, tmp_path, capsys):
    """2026-10-07: a raise in tour() ended the loop, and the windowed build's process then waited on
    a hidden traceback box with the mutex held: --app trusted it and never served, and nothing
    restarted the station. Now the loop goes on, and station.log gets the error once."""
    m = Monde(monkeypatch, tmp_path)
    tours = []

    def tour(veille):
        tours.append(m.t)
        if len(tours) <= 3:
            raise OSError(22, "The paging file is too small for this operation to complete", None, 1455)

    monkeypatch.setattr(rs.Veille, "tour", tour)
    m.veiller(tours=6)
    assert len(tours) == 6, tours
    out = capsys.readouterr().out
    assert out.count("veille : erreur, la veille continue") == 1, out
    assert "paging file is too small" in out


class Plein:
    """station.log on a full disk: every write raises."""

    def write(self, texte):
        raise OSError(28, "No space left on device")

    def flush(self):
        raise OSError(28, "No space left on device")


def test_a_full_disk_never_stops_the_watchdog(monkeypatch, tmp_path):
    """Nothing can be written to station.log: a stuck bench is still stopped and replaced. Before,
    the print of "poste bloqué" raised and ended the loop."""
    m = Monde(monkeypatch, tmp_path)
    m.poste(4242, etat=False)
    monkeypatch.setattr(sys, "stdout", Plein())
    m.veiller(tours=12)
    assert [c for _, c in m.tues] == [["/PID", "4242", "/F"]]
    assert len(m.lances) == 1 and m.serveur["pid"] == 9001


@pytest.mark.parametrize("panne", [subprocess.TimeoutExpired(["taskkill"], 30),
                                   OSError(22, "The paging file is too small", None, 1455)],
                         ids=["timeout", "no-memory"])
def test_a_taskkill_that_fails_is_tried_again_later(monkeypatch, tmp_path, panne):
    """taskkill outlives its time limit, or cannot even start (no memory left, WinError 1455): the
    loop goes on and the stuck bench is stopped at the next try. Every command has a time limit."""
    m = Monde(monkeypatch, tmp_path)
    m.poste(4242, etat=False)
    run, essais, sans_limite = m.run, [], []

    def run_vu(cmd, **kw):
        if not kw.get("timeout"):
            sans_limite.append(cmd[0])
        if cmd[0] == "taskkill":
            essais.append(m.t)
            if len(essais) == 1:
                raise panne
        return run(cmd, **kw)

    monkeypatch.setattr(rs.subprocess, "run", run_vu)
    m.veiller(tours=60)
    assert sans_limite == []
    assert len(essais) == 2, essais
    assert [c for _, c in m.tues] == [["/PID", "4242", "/F"]]
    assert len(m.lances) == 1 and m.lances[0] > essais[1] and m.serveur["pid"] == 9001


# --------------------------------------------------------------------------------------------
# --app: the desktop icon


class Fil(threading.Thread):
    tous = []

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        Fil.tous.append(self)


class Icone:
    """--app clicked: the station answers after `repond_apres` checks (None: never)."""

    def __init__(self, monkeypatch, tmp_path, veille, repond_apres):
        self.servi, self.fenetres, self.boites, self.checks = [], [], [], 0
        self.repond_apres = repond_apres
        Fil.tous = []
        monkeypatch.setattr(sys, "argv", ["cbdoo-station.exe", "--app"])
        monkeypatch.setenv("CBDOO_PORT", str(PORT))
        monkeypatch.setenv("CBDOO_PORT_DISTANT", "0")
        monkeypatch.setenv("CBDOO_DB", str(tmp_path / "cbdoo.db"))
        monkeypatch.setenv("CBDOO_PHOTOS", str(tmp_path / "photos"))
        monkeypatch.setattr(rs, "answering", self.answering)
        monkeypatch.setattr(rs, "open_window", self.fenetres.append)
        monkeypatch.setattr(rs, "veille_presente", lambda port: veille, raising=False)
        monkeypatch.setattr(rs, "time", types.SimpleNamespace(sleep=lambda s: None, strftime=time.strftime,
                                                              monotonic=time.monotonic))
        monkeypatch.setattr(rs, "threading", types.SimpleNamespace(Thread=Fil))
        user32 = types.SimpleNamespace(MessageBoxW=lambda *a: self.boites.append(a[1]))
        monkeypatch.setattr(rs, "ctypes", types.SimpleNamespace(windll=types.SimpleNamespace(user32=user32)))
        # a server that only records it was asked to serve, and an app that is not the real one
        monkeypatch.setitem(sys.modules, "uvicorn", types.SimpleNamespace(run=lambda *a, **kw: self.servi.append(kw)))
        monkeypatch.setitem(sys.modules, "cbdoo.api", types.SimpleNamespace(app="api"))

    def answering(self, port):
        self.checks += 1
        return self.repond_apres is not None and self.checks > self.repond_apres

    def main(self):
        rs.main()
        for f in Fil.tous:
            f.join(timeout=5)


def test_app_only_opens_the_window_while_the_watchdog_runs(monkeypatch, tmp_path):
    icone = Icone(monkeypatch, tmp_path, veille=True, repond_apres=3)
    icone.main()
    assert icone.servi == [], "--app served next to the watchdog"
    assert icone.fenetres == [f"http://localhost:{PORT}/poste?appareils=1"]
    assert icone.boites == []


def test_app_never_serves_next_to_the_watchdog_even_when_nothing_answers(monkeypatch, tmp_path, capsys):
    icone = Icone(monkeypatch, tmp_path, veille=True, repond_apres=None)
    icone.main()
    assert icone.servi == [] and icone.fenetres == []
    assert len(icone.boites) == 1 and "Rouvrez-le dans une minute" in icone.boites[0]
    assert "--app : le poste ne répond pas" in capsys.readouterr().out


def test_app_with_no_watchdog_serves_by_itself_as_before(monkeypatch, tmp_path):
    icone = Icone(monkeypatch, tmp_path, veille=False, repond_apres=2)
    icone.main()
    assert len(icone.servi) == 1 and icone.servi[0]["port"] == PORT
    assert icone.fenetres == [f"http://localhost:{PORT}/poste?appareils=1"]


def test_app_on_a_station_that_answers_only_opens_the_window(monkeypatch, tmp_path):
    icone = Icone(monkeypatch, tmp_path, veille=False, repond_apres=0)
    icone.main()
    assert icone.servi == [] and icone.fenetres == [f"http://localhost:{PORT}/poste?appareils=1"]


@pytest.mark.skipif(sys.platform != "win32", reason="a Windows named mutex")
def test_app_sees_the_mutex_the_watchdog_holds():
    """The real kernel object, on a spare port's name, never the bench's."""
    assert rs.nom_veille(8000) == "CBDOO-Station-Veille"   # the name the installed builds use
    port = 65123
    assert not rs.veille_presente(port)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    h = k32.CreateMutexW(None, False, rs.nom_veille(port))
    assert h
    try:
        assert rs.veille_presente(port)
        assert not rs.veille_presente(port + 1)
    finally:
        k32.CloseHandle(ctypes.c_void_p(h))
    assert not rs.veille_presente(port)


# --------------------------------------------------------------------------------------------
# the Setup closes the station's own browser windows (cbdoo-station.iss, 2026-10-07)

ISS = Path(__file__).resolve().parents[1] / "cbdoo-station.iss"


def ligne_fenetre(monkeypatch, localappdata):
    """The command line open_window gives the bench's browser."""
    lances = []
    monkeypatch.setenv("CBDOO_BROWSER", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    monkeypatch.setenv("LOCALAPPDATA", localappdata)
    monkeypatch.setattr(rs, "subprocess", types.SimpleNamespace(Popen=lances.append))
    rs.open_window("http://localhost:8000/poste?appareils=1")
    return subprocess.list2cmdline(lances[0])


def test_the_setup_closes_the_bench_window_and_only_that_one(monkeypatch):
    """--app starts the browser and exits, so taskkill /T never reached the window and an update
    left the old bench page running its cameras next to the new one. The Setup now stops the
    chrome.exe and msedge.exe started with the station's profile, after the station, on an update
    and on an uninstall. Its pattern must match what open_window and the desktop .bat start, and
    never the person's own browser, even on a file of this project."""
    texte = ISS.read_text(encoding="utf-8-sig")
    assert "Name=''chrome.exe'' or Name=''msedge.exe''" in texte
    motif = re.search(r"-like ''([^']+)''", texte).group(1).lower()

    def stoppe(ligne):   # PowerShell's -like: * wildcards, case ignored
        return fnmatch.fnmatchcase(ligne.lower(), motif)

    assert stoppe(ligne_fenetre(monkeypatch, r"C:\Users\LENOVO\AppData\Local"))
    assert stoppe(ligne_fenetre(monkeypatch, r"C:\Users\Jan Kowalski\AppData\Local"))   # quoted
    assert stoppe(r'"C:\Program Files\Google\Chrome\Application\chrome.exe" --app=http://localhost:8000/poste '
                  r'--user-data-dir="C:\Users\LENOVO\AppData\Local\cbdoo-station" --start-maximized')
    assert not stoppe(r'"C:\Program Files\Google\Chrome\Application\chrome.exe"')
    assert not stoppe(r'"C:\Program Files\Google\Chrome\Application\chrome.exe" --type=renderer '
                      r'--user-data-dir="C:\Users\LENOVO\AppData\Local\Google\Chrome\User Data" --lang=fr')
    assert not stoppe(r'"C:\Program Files\Google\Chrome\Application\chrome.exe" --single-argument '
                      r'E:\Saad\cbdoo-pipeline\software\dist\cbdoo-station\notes.html')

    prepare = texte.split("function PrepareToInstall", 1)[1].split("end;", 1)[0]
    # the station first: no --app is left to open a window again
    assert prepare.index("taskkill.exe") < prepare.index("FermerFenetresPoste();")
    assert re.search(r"usPostUninstall then\s+FermerFenetresPoste\(\);", texte)
