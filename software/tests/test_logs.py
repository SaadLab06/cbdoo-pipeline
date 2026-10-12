"""The station's own log files (cbdoo/logs.py, 2026-10-12): one file a day, UTF-8, a date on
every line, Catherine's key masked, the station's probes of itself left out, one JSON line per
business event and a copy of each raw export. Nothing here may ever raise into a click."""
import asyncio
import io
import json
import logging
import os
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import pytest

from cbdoo import logs

JOUR = date(2026, 10, 12)


def test_one_file_a_day_named_by_its_date():
    assert logs.chemin_du_jour(Path("x"), jour=JOUR) == Path("x") / "station-2026-10-12.log"
    assert logs.chemin_du_jour(Path("x"), "evenements", ".jsonl", JOUR) == Path("x") / "evenements-2026-10-12.jsonl"
    assert logs.chemin_du_jour(Path("x")).name == f"station-{date.today():%Y-%m-%d}.log"


def test_the_logs_folder_is_beside_the_database_unless_named(monkeypatch, tmp_path):
    monkeypatch.delenv(logs.ENV, raising=False)
    monkeypatch.setenv("CBDOO_DB", str(tmp_path / "CBDOO Station" / "cbdoo.db"))
    assert logs.dossier() == tmp_path / "CBDOO Station" / "logs"
    monkeypatch.delenv("CBDOO_DB")
    assert logs.dossier(str(tmp_path / "api.db")) == tmp_path / "logs"
    monkeypatch.setenv(logs.ENV, str(tmp_path / "ailleurs"))   # what the watchdog hands its server
    assert logs.dossier() == tmp_path / "ailleurs"


def test_the_key_is_masked_and_nothing_else():
    assert logs.masquer('41.107.5.144:0 - "GET /controle?k=Ab3_x-9QzLm HTTP/1.1" 200') == \
        '41.107.5.144:0 - "GET /controle?k=*** HTTP/1.1" 200'
    assert logs.masquer("/sav?k=secret&x=1 /ws?x=1&k=autre") == "/sav?k=***&x=1 /ws?x=1&k=***"
    assert logs.masquer("bank=1 ok=2 /poste/etat?k=") == "bank=1 ok=2 /poste/etat?k="
    assert logs.masquer("rien à cacher") == "rien à cacher"


class Jour:
    """A calendar that only moves when the test says so."""

    def __init__(self, jour):
        self.jour = jour

    def __call__(self):
        return self.jour


def lire(chemin: Path) -> list[str]:
    return chemin.read_text(encoding="utf-8").splitlines()


def test_the_days_file_changes_at_midnight_and_every_line_is_dated(tmp_path):
    jour = Jour(JOUR)
    f = logs.FichierDuJour(tmp_path / "logs", aujourdhui=jour)
    print("Uvicorn running on http://0.0.0.0:8000", file=f)
    print("2026-10-12 23:59:58 veille : démarrage du poste", file=f)   # already dated: kept as it is
    f.write("Traceback (most recent call last):\n  File \"x.py\"\nErreur Apps Script : Błąd\n")
    f.write('GET /controle?k=Ab3_x-9QzLm 200\n')
    jour.jour = date(2026, 10, 13)
    print("sante : memoire privee 183 Mo", file=f)
    f.flush()
    hier = lire(tmp_path / "logs" / "station-2026-10-12.log")
    assert len(hier) == 6
    assert all(logs.DATE.match(ligne) for ligne in hier), hier
    assert hier[1] == "2026-10-12 23:59:58 veille : démarrage du poste"
    assert hier[4].endswith("Erreur Apps Script : Błąd")   # UTF-8, never the ANSI code page
    assert hier[5].endswith("GET /controle?k=*** 200")
    aujourdhui = lire(tmp_path / "logs" / "station-2026-10-13.log")
    assert len(aujourdhui) == 1 and aujourdhui[0].endswith("sante : memoire privee 183 Mo")


def test_a_line_written_in_pieces_is_dated_once(tmp_path):
    f = logs.FichierDuJour(tmp_path, aujourdhui=Jour(JOUR))
    f.write("début ")
    f.write("et fin")
    f.write("\n")
    f.write("\n")   # an empty line stays empty
    (ligne, vide) = lire(tmp_path / "station-2026-10-12.log")
    assert logs.DATE.match(ligne) and ligne.endswith(" début et fin") and ligne.count("2026-") == 1
    assert vide == ""


def test_two_writers_append_to_the_same_days_file(tmp_path):
    """The watchdog and the server it started both write the day's file: no rename, no loss."""
    veille = logs.FichierDuJour(tmp_path, aujourdhui=Jour(JOUR))
    serveur = logs.FichierDuJour(tmp_path, aujourdhui=Jour(JOUR))
    print("2026-10-12 08:00:00 veille : démarrage du poste", file=veille)
    print("Started server process [4242]", file=serveur)
    print("2026-10-12 08:00:09 veille : poste bloqué, redémarrage", file=veille)
    veille.flush()
    serveur.flush()
    texte = (tmp_path / "station-2026-10-12.log").read_text(encoding="utf-8")
    assert texte.count("\n") == 3 and "Started server process [4242]" in texte


@pytest.mark.skipif(os.name != "nt", reason="Windows file handles")
def test_a_line_never_lands_on_another_writers_line(tmp_path):
    """verify2 files-concurrency#6: open("a") appends by seeking to the end, then writing. When the
    server's line comes in between, the watchdog's write lands where the end WAS, on the server's
    line. Here the watchdog's next line is written at a stale position (the very start of the file)
    straight through its handle: an append-only handle still puts it at the end."""
    import ctypes
    import msvcrt
    veille = logs.FichierDuJour(tmp_path, aujourdhui=Jour(JOUR))
    serveur = logs.FichierDuJour(tmp_path, aujourdhui=Jour(JOUR))
    print("2026-10-12 08:00:00 veille : démarrage du poste", file=veille)
    print("2026-10-12 08:00:01 Started server process [4242]", file=serveur)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.SetFilePointerEx.argtypes = (ctypes.c_void_p, ctypes.c_longlong, ctypes.c_void_p, ctypes.c_uint32)
    k32.WriteFile.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p)
    h = msvcrt.get_osfhandle(veille._f.fileno())
    assert k32.SetFilePointerEx(h, 0, None, 0)   # FILE_BEGIN: the stalest end there is
    ligne = "2026-10-12 08:00:09 veille : poste bloqué, redémarrage\r\n".encode("utf-8")
    ecrit = ctypes.c_uint32()
    assert k32.WriteFile(h, ligne, len(ligne), ctypes.byref(ecrit), None) and ecrit.value == len(ligne)
    veille.close()
    serveur.close()
    assert lire(tmp_path / "station-2026-10-12.log") == [
        "2026-10-12 08:00:00 veille : démarrage du poste",
        "2026-10-12 08:00:01 Started server process [4242]",
        "2026-10-12 08:00:09 veille : poste bloqué, redémarrage"]


ECRIVAIN = """
import sys, time
from pathlib import Path
from cbdoo import logs
dossier, qui, n = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
f = logs.FichierDuJour(dossier)
while not (dossier / "go").exists():
    time.sleep(0.001)
for i in range(n):
    f.write(f"2026-10-13 07:00:00 {qui} ligne {i:06d} " + "x" * 60 + "\\n")
f.close()
"""


def test_two_processes_writing_at_once_lose_no_line(tmp_path):
    """The watchdog and its server are two processes on one day's file: written as fast as they
    can, every line of both arrives whole (before: 4,317 torn lines out of 40,000)."""
    n = 4000
    enfants = [subprocess.Popen([sys.executable, "-c", ECRIVAIN, str(tmp_path), qui, str(n)],
                                cwd=Path(logs.__file__).resolve().parents[1]) for qui in ("veille", "serveur")]
    time.sleep(0.5)
    (tmp_path / "go").write_text("")
    for e in enfants:
        assert e.wait(timeout=120) == 0
    lignes = lire(logs.chemin_du_jour(tmp_path))
    bonne = re.compile(r"2026-10-13 07:00:00 (veille|serveur) ligne (\d{6}) x{60}")
    abimees = [ligne for ligne in lignes if not bonne.fullmatch(ligne)]
    assert abimees == [] and len(lignes) == 2 * n, (len(abimees), abimees[:3])
    for qui in ("veille", "serveur"):
        assert sorted(int(m[2]) for m in map(bonne.fullmatch, lignes) if m[1] == qui) == list(range(n))


def test_a_log_that_cannot_be_written_never_raises(tmp_path):
    bouche = tmp_path / "logs"
    bouche.write_text("un fichier là où le dossier devrait être")
    f = logs.FichierDuJour(bouche)
    assert f.write("une ligne\n") == len("une ligne\n")
    f.flush()
    print("encore une", file=f, flush=True)
    assert not f.isatty() and f.writable() and f.encoding == "utf-8"


def record(client, chemin, statut, methode="GET"):
    return logging.makeLogRecord({"name": "uvicorn.access", "msg": '%s - "%s %s HTTP/%s" %d',
                                  "args": (client, methode, chemin, "1.1", statut)})


def test_only_the_stations_own_good_probes_are_left_out():
    garde = logs.SansSondes().filter
    assert not garde(record("127.0.0.1:52237", "/poste/etat", 200))   # the watchdog, every 5 s
    assert not garde(record("127.0.0.1:52144", "/carriers", 200))
    assert not garde(record("::1:52144", "/carriers?x=1", 204))
    assert garde(record("127.0.0.1:52237", "/poste/etat", 500))       # a probe that failed shows
    assert garde(record("192.168.1.13:60830", "/poste/etat", 200))    # the tablet shows
    assert garde(record("112.200.12.14:0", "/controle/etat", 200))    # Catherine through the funnel
    assert garde(record("127.0.0.1:5000", "/controle/etat", 200))     # not a probe path
    assert garde(record("127.0.0.1:5000", "/etiquettes", 200, "POST"))
    assert garde(logging.makeLogRecord({"msg": "Started server process [%d]", "args": (4242,)}))
    assert garde(logging.makeLogRecord({"msg": "no args"}))


@pytest.fixture
def uvicorn_loggers():
    """dictConfig is global: the uvicorn loggers are put back as they were after the test."""
    noms = ["uvicorn", "uvicorn.error", "uvicorn.access", "asyncio"]
    avant = {n: (logging.getLogger(n).handlers[:], logging.getLogger(n).level, logging.getLogger(n).propagate,
                 logging.getLogger(n).disabled, logging.getLogger(n).filters[:]) for n in noms}
    yield
    for n, (h, niveau, propage, coupe, filtres) in avant.items():
        lg = logging.getLogger(n)
        lg.handlers[:], lg.level, lg.propagate, lg.disabled, lg.filters[:] = h, niveau, propage, coupe, filtres


def test_both_servers_lines_are_dated_masked_and_filtered(monkeypatch, uvicorn_loggers):
    out, err = io.StringIO(), io.StringIO()
    monkeypatch.setattr("sys.stdout", out)
    monkeypatch.setattr("sys.stderr", err)
    logs.configurer()
    acces = logging.getLogger("uvicorn.access")
    acces.info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:52237", "GET", "/poste/etat", "1.1", 200)
    acces.info('%s - "%s %s HTTP/%s" %d', "41.107.5.144:0", "GET", "/controle?k=Ab3_x-9QzLm", "1.1", 200)
    acces.info('%s - "%s %s HTTP/%s" %d', "192.168.1.13:60830", "GET", "/poste/etat", "1.1", 200)
    logging.getLogger("uvicorn.error").info('%s - "WebSocket %s" [accepted]', "41.107.5.144:0", "/ws?k=Ab3_x")
    lignes = out.getvalue().splitlines()
    assert len(lignes) == 2, lignes
    assert all(logs.DATE.match(ligne) for ligne in lignes)
    assert '"GET /controle?k=*** HTTP/1.1" 200' in lignes[0] and "Ab3" not in out.getvalue()
    assert "192.168.1.13:60830" in lignes[1]
    ws = err.getvalue()
    assert logs.DATE.match(ws) and "/ws?k=***" in ws and "Ab3" not in ws


def test_only_the_proactors_reset_traceback_stays_out_of_the_days_file(monkeypatch, tmp_path, uvicorn_loggers):
    """2026-10-12, verdict #24: a client that hung up first (a probe, a tablet off the Wi-Fi) made
    asyncio log 6 lines of ConnectionResetError from _call_connection_lost, the most common traceback
    of the old station.log. That record goes; any other asyncio error, and a reset elsewhere, stays.
    Logged by asyncio's own exception handler into the day's file, as in the exe (no handler on the
    root logger: Python's last resort writes it to stderr)."""
    f = logs.FichierDuJour(tmp_path, aujourdhui=Jour(JOUR))
    monkeypatch.setattr("sys.stdout", f)
    monkeypatch.setattr("sys.stderr", f)
    logs.configurer()
    racine, boucle = logging.getLogger().handlers[:], asyncio.new_event_loop()
    logging.getLogger().handlers[:] = []   # pytest's own, put back below
    try:
        def rappel_rate(message, erreur):
            boucle.call_exception_handler({"message": message, "exception": erreur})

        perdu = "Exception in callback _ProactorBasePipeTransport._call_connection_lost()"
        rappel_rate(perdu, ConnectionResetError(10054, "An existing connection was forcibly closed"))
        rappel_rate(perdu, ConnectionAbortedError(10053, "connexion interrompue"))   # not a reset: shows
        rappel_rate("Exception in callback Poste.pousser()", ConnectionResetError(10054, "ailleurs"))
        rappel_rate("Task exception was never retrieved", ValueError("un vrai bug"))
    finally:
        logging.getLogger().handlers[:] = racine
        boucle.close()
    f.flush()
    texte = (tmp_path / "station-2026-10-12.log").read_text(encoding="utf-8")
    assert "forcibly closed" not in texte, texte
    assert texte.count("ConnectionResetError") == 1 and "ailleurs" in texte and "Poste.pousser()" in texte
    assert "ConnectionAbortedError" in texte and "ValueError: un vrai bug" in texte
    assert all(logs.DATE.match(ligne) for ligne in texte.splitlines())


def test_an_event_is_one_json_line_in_the_days_file(tmp_path):
    logs.evenement(tmp_path, "etiquettes", {"ok": True, "commandes": 2, "problems": [],
                                            "fichier": Path("C:/x/EXPORT ETIQUETTE.xlsx"), "lien": "/controle?k=abc"})
    logs.evenement(tmp_path, "etiquettes", {"ok": False, "quoi": "jamais par-dessus", "problems": ["annulée"]})
    lignes = lire(logs.chemin_du_jour(tmp_path, "evenements", ".jsonl"))
    assert len(lignes) == 2
    un, deux = map(json.loads, lignes)
    assert list(un)[:2] == ["quand", "quoi"] and un["quoi"] == "etiquettes" and un["commandes"] == 2
    assert un["fichier"].endswith("EXPORT ETIQUETTE.xlsx") and un["lien"] == "/controle?k=***"
    assert deux["quoi"] == "etiquettes" and deux["problems"] == ["annulée"]


def test_an_event_that_cannot_be_written_never_raises(tmp_path):
    class Bizarre:
        def __str__(self):
            raise RuntimeError("illisible")

    bouche = tmp_path / "logs"
    bouche.write_text("un fichier")
    assert logs.evenement(bouche, "etiquettes", {"ok": True}) is None
    assert logs.evenement(tmp_path, "etiquettes", {"x": Bizarre()}) is None
    assert logs.evenement(tmp_path, "etiquettes", None) is None
    assert len(lire(logs.chemin_du_jour(tmp_path, "evenements", ".jsonl"))) == 1


def test_the_raw_export_is_copied_once_and_never_stops_anything(tmp_path):
    export = tmp_path / "Downloads" / "orders-2026-10-12-07-27-49.xlsx"
    export.parent.mkdir()
    export.write_bytes(b"PK first export")
    os.utime(export, (1_760_000_000, 1_760_000_000))
    dossier = tmp_path / "Étiquettes du jour" / "exports"
    copie = logs.archiver(export, dossier)
    assert copie == dossier / export.name and copie.read_bytes() == b"PK first export"
    assert int(copie.stat().st_mtime) == 1_760_000_000   # the export's own time, kept
    assert logs.archiver(export, dossier) == copie and len(list(dossier.iterdir())) == 1   # once
    export.write_bytes(b"PK another file, same name")   # never written over: kept beside it
    autre = logs.archiver(export, dossier)
    assert autre != copie and autre.read_bytes() == b"PK another file, same name"
    assert copie.read_bytes() == b"PK first export"
    assert logs.archiver(tmp_path / "absent.xlsx", dossier) is None
    bouche = tmp_path / "bouche"
    bouche.write_text("un fichier")
    assert logs.archiver(export, bouche) is None


def test_utf8_for_a_console_or_a_redirect():
    flux = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    logs.utf8(flux, object())   # something that is not a TextIOWrapper is left alone
    flux.write("Błąd ł")
    flux.flush()
    assert flux.buffer.getvalue().decode("utf-8") == "Błąd ł"
