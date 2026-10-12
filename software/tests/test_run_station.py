"""The --service watchdog and --app (run_station.py, 2026-10-07), with no server, no process and no
clock: the probes, netstat, tasklist, taskkill, Popen and time are all faked, so nothing here
stops or starts a program. Each watchdog test drives the real veiller() loop through a small
pretend PC (Monde) and stops it after a number of tours.
"""
import ctypes
import fnmatch
import os
import re
import socket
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


class Reponse:
    """An answer of the pretend station. One closed with its body unread is noted: that is what
    ended the probe's socket on a reset and put a traceback in the day's log (verdict #24)."""

    def __init__(self, url, non_lues):
        self.url, self.non_lues, self.lue = url, non_lues, False

    def read(self):
        self.lue = True
        return b"{}"

    def close(self):
        if not self.lue:
            self.non_lues.append(self.url)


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
        self.non_lues = []           # the answers closed with their body unread
        self.tours = self.max_tours = 0
        self.erreurs = []            # what a tour raised: the loop survives it now, the test must not
        self.log = tmp_path / "logs"   # the folder of the day's files (2026-10-12)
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
        return Reponse(url, self.non_lues)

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
        self.popen_kw = kw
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


def test_the_server_it_starts_writes_the_days_file(monkeypatch, tmp_path):
    """2026-10-12: the child inherited a handle to one station.log and wrote it in cp1252 forever.
    Now it is told the logs folder (CBDOO_LOGS) and writes the day's file itself; the handle it is
    given only catches a crash at start-up, and is closed here so a start every 5 s leaks none."""
    m = Monde(monkeypatch, tmp_path)
    m.veiller(tours=3)
    kw = m.popen_kw
    assert kw["env"][rs.logs.ENV] == str(tmp_path / "logs")
    assert Path(kw["stdout"].name) == rs.logs.chemin_du_jour(tmp_path / "logs")
    assert kw["stderr"] is kw["stdout"] and kw["stdout"].closed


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


def test_every_probe_reads_its_answer_before_hanging_up(monkeypatch, tmp_path):
    """2026-10-12, verdict #24: the probes closed with the body unread, the socket then ended on a
    reset, and asyncio wrote a ConnectionResetError traceback into the day's log (2,160 of them in
    the old station.log). The start's /carriers, the bench built right after it, the 5 s probe:
    each one now reads its answer."""
    m = Monde(monkeypatch, tmp_path)
    m.veiller(tours=6)
    assert len(m.lances) == 1
    base = f"http://127.0.0.1:{PORT}"
    assert {(base + "/carriers", 1), (base + "/poste/etat", 30), (base + "/poste/etat", 4)} <= set(m.http)
    assert m.non_lues == []


def serveur_qui_ecoute(appels: int):
    """A real HTTP server on loopback for `appels` requests, which notes how each client hung up:
    "fin" (a clean close) or "reset" (WinError 10054, what asyncio's traceback was about). Its
    answer is bigger than what urllib reads along with the headers (128 KiB on Python 3.14), so a
    client that closes without reading it always leaves bytes unread, not only now and then."""
    corps = b"x" * (1 << 20)
    serveur, fins = socket.create_server(("127.0.0.1", 0)), []

    def servir():
        with serveur:
            for _ in range(appels):
                conn, _ = serveur.accept()
                with conn:
                    conn.settimeout(10)
                    demande = b""
                    while b"\r\n\r\n" not in demande:
                        demande += conn.recv(4096)
                    try:
                        conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n"
                                     b"Connection: close\r\n\r\n%s" % (len(corps), corps))
                        fins.append("fin" if conn.recv(1) == b"" else "encore")
                    except (ConnectionResetError, ConnectionAbortedError):
                        fins.append("reset")

    fil = threading.Thread(target=servir, daemon=True)
    fil.start()
    return serveur.getsockname()[1], fins, fil


def test_the_probes_hang_up_cleanly_on_a_real_socket():
    """The same, on a real connection: answering() and sonde() end it with a clean close, never the
    reset that made asyncio log a traceback on the station's side."""
    port, fins, fil = serveur_qui_ecoute(2)
    assert rs.answering(port) is True
    assert rs.sonde(port) is True
    fil.join(10)
    assert fins == ["fin", "fin"], fins


# --------------------------------------------------------------------------------------------
# port 8001, Catherine's door, kept open in its own thread (2026-10-12)


class Horloge:
    """A clock that only moves when the code waits, and ends the loop after `fin_apres` waits."""

    def __init__(self, monkeypatch, fin_apres):
        self.t, self.pauses, self.fin_apres = T0, [], fin_apres
        monkeypatch.setattr(rs, "time", types.SimpleNamespace(monotonic=lambda: self.t, sleep=self.sleep,
                                                              strftime=time.strftime))

    def sleep(self, s):
        self.pauses.append(s)
        self.t += s
        if len(self.pauses) >= self.fin_apres:
            raise Fin


def ni_processus_ni_sonde(monkeypatch):
    """Port 8001's thread must never stop, start or probe anything: a healthy 8000 stays as it is."""
    def interdit(*a, **kw):
        raise AssertionError("port 8001's thread touched the bench")

    monkeypatch.setattr(rs, "subprocess", types.SimpleNamespace(run=interdit, Popen=interdit,
                                                                SubprocessError=subprocess.SubprocessError))
    monkeypatch.setattr(rs, "urllib", types.SimpleNamespace(request=types.SimpleNamespace(urlopen=interdit)))


def test_port_8001_is_opened_again_waiting_longer_each_time(monkeypatch, capsys):
    """uvicorn on a port it cannot bind calls sys.exit(1), which ended the thread without a word:
    Catherine's link stayed dead until the whole station restarted. Now each failure is a dated
    line and a new try, the wait doubling up to five minutes."""
    h = Horloge(monkeypatch, fin_apres=9)
    ni_processus_ni_sonde(monkeypatch)
    essais = []

    def servir():
        essais.append(h.t)
        raise SystemExit(1)

    with pytest.raises(Fin):
        rs.garder_ouverte(servir, 8001)
    assert h.pauses == [5, 10, 20, 40, 80, 160, 300, 300, 300]
    assert len(essais) == 9
    lignes = capsys.readouterr().out.splitlines()
    assert len(lignes) == 9 and all(re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d porte distante : ", x) for x in lignes)
    assert lignes[0].endswith("le port 8001 a échoué (SystemExit: 1), nouvel essai dans 5 s")


def test_port_8001_that_served_a_long_while_starts_its_wait_over(monkeypatch, capsys):
    h = Horloge(monkeypatch, fin_apres=4)
    ni_processus_ni_sonde(monkeypatch)
    tours = []

    def servir():
        tours.append(h.t)
        if len(tours) == 3:
            h.t += 3600   # served an hour, then stopped
            return
        raise OSError(10048, "only one usage of each socket address")

    with pytest.raises(Fin):
        rs.garder_ouverte(servir, 8001)
    assert h.pauses == [5, 10, 5, 10]
    assert "le port 8001 s'est arrêté, nouvel essai dans 5 s" in capsys.readouterr().out


def test_port_8001_takes_the_processs_logging_setup(monkeypatch, tmp_path):
    """log_config=None: uvicorn's own dictConfig no longer replaces the dated, masked setup, and no
    log_level of its own (its "warning" raced with 8000's "info" for the same loggers)."""
    configs = []

    class Serveur:
        def __init__(self, config):
            self.config = config

        def run(self):
            raise SystemExit(1)

    monkeypatch.setenv("CBDOO_PORT_DISTANT", "8001")
    monkeypatch.setenv("CBDOO_DB", str(tmp_path / "cbdoo.db"))
    monkeypatch.setattr(rs, "garder_ouverte", lambda servir, port: servir())
    monkeypatch.setattr(rs, "threading", types.SimpleNamespace(
        Thread=lambda target, args, **kw: types.SimpleNamespace(start=lambda: target(*args))))
    uvicorn = types.SimpleNamespace(Config=lambda app, **kw: configs.append(kw) or kw, Server=Serveur)
    with pytest.raises(SystemExit):
        rs.porte_distante(uvicorn, types.SimpleNamespace(state=types.SimpleNamespace()))
    assert configs == [{"host": "127.0.0.1", "port": 8001, "log_config": None}]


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
        monkeypatch.delenv(rs.logs.ENV, raising=False)
        monkeypatch.setattr(rs, "juste_apres_ouverture", lambda: False)   # not right after a boot
        monkeypatch.setattr(rs.logs, "configurer", lambda: None)   # logging is global: left alone here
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


def test_app_right_after_a_boot_waits_for_the_watchdog(monkeypatch, tmp_path):
    """12 Oct: a reboot about 07:38, the icon at 07:41, the watchdog at 07:42. The icon found no
    watchdog yet and served by itself. Right after a boot or a log-on, --app now waits for the
    watchdog's mutex, then opens the window on the watchdog's server."""
    icone = Icone(monkeypatch, tmp_path, veille=False, repond_apres=3)
    vus, attentes = [], []
    monkeypatch.setattr(rs, "juste_apres_ouverture", lambda: True)
    monkeypatch.setattr(rs, "veille_presente", lambda port: vus.append(port) or len(vus) > 8)
    monkeypatch.setattr(rs.time, "sleep", attentes.append)
    icone.main()
    assert icone.servi == [], "--app served before the watchdog had time to start"
    assert icone.fenetres == [f"http://localhost:{PORT}/poste?appareils=1"]
    assert attentes.count(1) == 8 and icone.boites == []


def test_app_right_after_a_boot_serves_alone_when_no_watchdog_comes(monkeypatch, tmp_path):
    """No watchdog after about 30 s (the Startup shortcut missing): --app serves, as before."""
    icone = Icone(monkeypatch, tmp_path, veille=False, repond_apres=2)
    attentes = []
    monkeypatch.setattr(rs, "juste_apres_ouverture", lambda: True)
    monkeypatch.setattr(rs.time, "sleep", attentes.append)
    icone.main()
    assert attentes.count(1) == rs.ATTENTE_VEILLE_S
    assert len(icone.servi) == 1 and icone.servi[0]["log_config"] is None
    assert icone.fenetres == [f"http://localhost:{PORT}/poste?appareils=1"]


def test_app_long_after_a_boot_does_not_wait(monkeypatch, tmp_path):
    icone = Icone(monkeypatch, tmp_path, veille=False, repond_apres=2)
    attentes = []
    monkeypatch.setattr(rs.time, "sleep", attentes.append)
    icone.main()
    assert 1 not in attentes and len(icone.servi) == 1


@pytest.mark.parametrize("tic_ms, session_s, attendu", [
    (120_000, 9_000.0, True),      # Windows started two minutes ago (auto-logon)
    (18_000_000, 60.0, True),      # up five hours (a night update), logged on a minute ago
    (18_000_000, 9_000.0, False),  # both long ago
    (18_000_000, OSError("no shell process"), False),
])
def test_right_after_a_start_is_the_first_minutes_of_windows_or_of_the_log_on(monkeypatch, tic_ms, session_s, attendu):
    def tic():
        return tic_ms

    monkeypatch.setattr(rs, "ctypes", types.SimpleNamespace(WinDLL=lambda nom: types.SimpleNamespace(GetTickCount64=tic),
                                                            c_ulonglong=ctypes.c_ulonglong))

    def age():
        if isinstance(session_s, Exception):
            raise session_s
        return session_s

    monkeypatch.setattr(rs, "age_session", age)
    assert rs.juste_apres_ouverture() is attendu


@pytest.mark.skipif(sys.platform != "win32", reason="the Windows shell")
def test_the_log_on_age_is_read_from_the_shell():
    try:
        age = rs.age_session()
    except OSError:
        pytest.skip("no shell window in this session")
    assert 0 < age < 10 * 365 * 24 * 3600
    assert rs.juste_apres_ouverture() in (True, False)


def test_the_watchdogs_server_writes_the_days_file(monkeypatch, tmp_path):
    """Started by the watchdog (CBDOO_LOGS), the server writes its own lines into the day's file in
    UTF-8, whatever handle it inherited, and both servers get the process's one logging setup."""
    servi, configure = [], []
    monkeypatch.setattr(sys, "argv", ["cbdoo-station.exe"])
    monkeypatch.setattr(sys, "stdout", sys.stdout)   # put back after the test
    monkeypatch.setattr(sys, "stderr", sys.stderr)
    monkeypatch.setenv("CBDOO_PORT", str(PORT))
    monkeypatch.setenv("CBDOO_PORT_DISTANT", "0")
    monkeypatch.setenv(rs.logs.ENV, str(tmp_path / "logs"))
    monkeypatch.setattr(rs.logs, "configurer", lambda: configure.append(1))
    monkeypatch.setitem(sys.modules, "uvicorn", types.SimpleNamespace(run=lambda *a, **kw: servi.append(kw)))
    monkeypatch.setitem(sys.modules, "cbdoo.api", types.SimpleNamespace(app="api"))
    rs.main()
    journal = sys.stdout
    try:
        assert isinstance(journal, rs.logs.FichierDuJour) and sys.stderr is journal
        print("Erreur Apps Script : Błąd")
        journal.flush()
    finally:
        journal.close()
    texte = rs.logs.chemin_du_jour(tmp_path / "logs").read_text(encoding="utf-8")
    assert "Erreur Apps Script : Błąd" in texte and rs.logs.DATE.match(texte)
    assert configure == [1] and servi[0]["log_config"] is None and servi[0]["port"] == PORT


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
# « Redémarrer le poste », the desktop icon (--redemarrer, 2026-10-12)


class Bureau:
    """The icon clicked: who holds the port and what tasklist calls it, the answer to the question
    box, every stop and start. A stopped server keeps the port one second more (Windows ending it),
    and a new one (PID 9001) answers `revient_apres` seconds after the click (None: never)."""

    def __init__(self, monkeypatch, ok=True, ecoute=(4242,), images=None, veille=True, revient_apres=6):
        self.t, self.ok, self.veille, self.revient_apres = T0, ok, veille, revient_apres
        self.ecoute = list(ecoute)
        self.images = {4242: "cbdoo-station.exe"} if images is None else images
        self.boites, self.tues, self.lances, self.arrets = [], [], [], {}
        user32 = types.SimpleNamespace(MessageBoxW=self.boite)
        monkeypatch.setattr(rs, "ctypes", types.SimpleNamespace(windll=types.SimpleNamespace(user32=user32)))
        monkeypatch.setattr(rs, "time", types.SimpleNamespace(monotonic=lambda: self.t, sleep=self.sleep,
                                                              strftime=time.strftime))
        monkeypatch.setattr(rs, "ecouteurs", self.ecouteurs)
        monkeypatch.setattr(rs, "image", lambda pid: self.images.get(pid, ""))
        monkeypatch.setattr(rs, "taskkill", self.taskkill)
        monkeypatch.setattr(rs, "veille_presente", lambda port: self.veille)
        monkeypatch.setattr(rs, "answering", lambda port: bool(self.ecouteurs(port)))
        monkeypatch.setattr(rs, "subprocess", types.SimpleNamespace(Popen=self.popen,
                                                                    SubprocessError=subprocess.SubprocessError))

    def boite(self, hwnd, texte, titre, style):
        self.boites.append((texte, style))
        return 1 if self.ok else 2   # IDOK, IDCANCEL

    def sleep(self, s):
        self.t += s

    def taskkill(self, *args):
        assert int(args[1]) != os.getpid(), "the icon stopped itself"
        self.tues.append(list(args))
        self.arrets[int(args[1])] = self.t

    def popen(self, cmd, **kw):
        self.lances.append(cmd)

    def ecouteurs(self, port):
        self.ecoute = [p for p in self.ecoute if not (p in self.arrets and self.t - self.arrets[p] >= 1)]
        if self.revient_apres is not None and self.t - T0 >= self.revient_apres and 9001 not in self.ecoute:
            self.ecoute.append(9001)
        return list(self.ecoute)


def test_the_restart_icon_asks_first_and_cancel_touches_nothing(monkeypatch, capsys):
    b = Bureau(monkeypatch, ok=False)
    rs.redemarrer(PORT, Path("station-2026-10-12.log"))
    assert b.tues == [] and b.lances == [] and len(b.boites) == 1
    assert "Pas pendant « Préparer les étiquettes »" in b.boites[0][0]
    assert "Task" not in b.boites[0][0] and capsys.readouterr().out == ""


def test_the_restart_icon_stops_only_the_server_and_the_watchdog_starts_the_next(monkeypatch, capsys):
    b = Bureau(monkeypatch)
    rs.redemarrer(PORT, Path("station-2026-10-12.log"))
    assert b.tues == [["/PID", "4242"]]   # no /T: an --app's child is the bench window
    assert b.lances == []                 # the watchdog runs: it starts the new server itself
    texte, style = b.boites[-1]
    assert "a redémarré" in texte and style == 0x40
    assert b.t - T0 >= 6   # the stopped server answering for a moment was not taken for the new one
    out = capsys.readouterr().out
    assert re.search(r"\d\d:\d\d:\d\d redémarrage : demandé depuis l'icône du bureau", out), out


def test_the_restart_icon_starts_the_watchdog_when_none_runs(monkeypatch):
    """An --app that served by itself after a boot: once stopped, nothing would start the next
    server, so the icon starts --service, which starts it and keeps it."""
    b = Bureau(monkeypatch, veille=False)
    rs.redemarrer(PORT, Path("station-2026-10-12.log"))
    assert b.tues == [["/PID", "4242"]]
    assert len(b.lances) == 1 and b.lances[0][-1] == "--service"
    assert "a redémarré" in b.boites[-1][0]


def test_the_restart_icon_never_stops_another_program(monkeypatch, capsys):
    b = Bureau(monkeypatch, ecoute=(5150, os.getpid()),
               images={5150: "python.exe", os.getpid(): "cbdoo-station.exe"})
    rs.redemarrer(PORT, Path("station-2026-10-12.log"))
    assert b.tues == [] and b.lances == []
    texte, style = b.boites[-1]
    assert "python.exe (PID 5150)" in texte and style == 0x10
    assert "on n'y touche pas" in capsys.readouterr().out


def test_the_restart_icon_says_so_when_nothing_comes_back(monkeypatch):
    b = Bureau(monkeypatch, revient_apres=None)
    rs.redemarrer(PORT, Path("station-2026-10-12.log"))
    texte, style = b.boites[-1]
    assert "ne répond pas encore" in texte and "station-2026-10-12.log" in texte and style == 0x30
    assert b.t - T0 >= rs.REDEMARRAGE_S


def test_the_restart_icon_with_nothing_on_the_port_waits_for_the_watchdog(monkeypatch):
    b = Bureau(monkeypatch, ecoute=())
    rs.redemarrer(PORT, Path("station-2026-10-12.log"))
    assert b.tues == [] and b.lances == [] and "a redémarré" in b.boites[-1][0]


def test_the_restart_icon_never_claims_a_restart_it_did_not_do(monkeypatch):
    """netstat found nobody (it failed) while a station answers: nothing was stopped, and the box
    says so rather than « a redémarré »."""
    b = Bureau(monkeypatch, ecoute=())
    monkeypatch.setattr(rs, "answering", lambda port: True)
    rs.redemarrer(PORT, Path("station-2026-10-12.log"))
    assert b.tues == [] and b.lances == []
    texte, style = b.boites[-1]
    assert "rien n'a été arrêté" in texte and style == 0x30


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


def test_the_desktop_has_the_restart_and_the_check_icons():
    """2026-10-12: « Redémarrer le poste » instead of Task Manager, « Vérifier les appareils » where
    the recovery card points, both on the desktop and in the Start menu."""
    texte = ISS.read_text(encoding="utf-8-sig")
    for dossier in ("{autodesktop}", "{autoprograms}\\CBDOO Station"):
        assert (f'Name: "{dossier}\\Redémarrer le poste"; Filename: "{{app}}\\cbdoo-station.exe"; '
                'Parameters: "--redemarrer"') in texte
        assert (f'Name: "{dossier}\\Vérifier les appareils"; Filename: "{{app}}\\cbdoo-station.exe"; '
                'Parameters: "--app /devices"') in texte


def test_the_crash_handle_the_server_inherits_is_append_only(monkeypatch, tmp_path):
    """2026-10-12 (verify2 files-concurrency#6): the handle the watchdog gives its server for a crash
    at start-up appends the way the day's lines do (logs.ouvrir_en_ajout), so a traceback written
    there never lands on a line the watchdog or a server wrote meanwhile."""
    ouverts = []
    vrai = rs.logs.ouvrir_en_ajout

    def ouvrir(chemin):
        ouverts.append(Path(chemin))
        return vrai(chemin)

    monkeypatch.setattr(rs.logs, "ouvrir_en_ajout", ouvrir)
    m = Monde(monkeypatch, tmp_path)
    m.veiller(tours=3)
    assert ouverts == [rs.logs.chemin_du_jour(tmp_path / "logs")]
    assert Path(m.popen_kw["stdout"].name) == ouverts[0] and m.popen_kw["stdout"].closed