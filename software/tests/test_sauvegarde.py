"""The nightly backup (cbdoo/sauvegarde.py, 2026-10-27): a consistent copy of a database the bench is still
writing to, the last days of logs, journal.csv; once a day after HEURE, a missed evening caught up the next
morning; never to a script that does not take backups; never more than MAX, never a retry loop of it."""

import base64
import io
import sqlite3
import zipfile
from datetime import datetime

import pytest

from cbdoo import db, sauvegarde
from cbdoo.sauvegarde import HEURE, JOURS, Sauvegarde, sait_sauvegarder, sauvegarde_depuis_config, zipper


def _station(tmp_path):
    """A WAL database with rows still only in its -wal file (the bench's own connection open), its logs."""
    conn = db.connect(tmp_path / "cbdoo.db")
    conn.execute("CREATE TABLE t (x TEXT)")
    with conn:
        conn.executemany("INSERT INTO t VALUES (?)", [("459001",), ("459002",)])
    assert (tmp_path / "cbdoo.db-wal").stat().st_size > 0, "the rows are in the WAL, not checkpointed"
    logs = tmp_path / "logs"
    logs.mkdir()
    for jour in ("2026-10-27", "2026-10-21", "2026-10-20"):
        (logs / f"station-{jour}.log").write_text(f"log {jour}", encoding="utf-8")
    (logs / "lisez-moi.txt").write_text("pas daté", encoding="utf-8")
    csv = tmp_path / "journal.csv"
    csv.write_text("date;export;commande;bac\n", encoding="utf-8")
    return conn, logs, csv


def _noms(z: bytes) -> list[str]:
    return sorted(zipfile.ZipFile(io.BytesIO(z)).namelist())


def test_the_zip_holds_a_consistent_database_the_last_days_of_logs_and_journal_csv(tmp_path):
    conn, logs, csv = _station(tmp_path)
    z = zipper(tmp_path / "cbdoo.db", logs, csv, datetime(2026, 10, 27, 19))
    assert _noms(z) == ["cbdoo.db", "journal.csv", "logs/station-2026-10-21.log", "logs/station-2026-10-27.log"]
    assert JOURS == 7, "the 20th is the 8th day back"
    (tmp_path / "copie").mkdir()
    zipfile.ZipFile(io.BytesIO(z)).extract("cbdoo.db", tmp_path / "copie")
    copie = sqlite3.connect(tmp_path / "copie" / "cbdoo.db")
    assert [r[0] for r in copie.execute("SELECT x FROM t ORDER BY x")] == ["459001", "459002"], "the WAL's rows are in"
    copie.close()
    assert _noms(zipper(tmp_path / "cbdoo.db", None, None, datetime(2026, 10, 27, 19))) == ["cbdoo.db"]
    conn.close()


def test_a_file_that_cannot_be_read_is_left_out_never_the_database(tmp_path, monkeypatch):
    conn, logs, csv = _station(tmp_path)
    ecrire = zipfile.ZipFile.write

    def tenu(self, nom, arcname=None, *a, **k):   # journal.csv open in Excel, a log held by the antivirus
        if arcname in ("journal.csv", "logs/station-2026-10-27.log"):
            raise PermissionError(13, "fichier utilisé par un autre processus")
        return ecrire(self, nom, arcname, *a, **k)
    monkeypatch.setattr(zipfile.ZipFile, "write", tenu)
    assert _noms(zipper(tmp_path / "cbdoo.db", logs, csv, datetime(2026, 10, 27, 19))) == [
        "cbdoo.db", "logs/station-2026-10-21.log"]
    conn.close()


def _sauvegarde(tmp_path, t, envois, pret=lambda: True, envoyer=None):
    conn, logs, csv = _station(tmp_path)
    s = Sauvegarde(tmp_path / "cbdoo.db", logs, lambda: csv, tmp_path / "sauvegarde_envoyee.txt",
                   envoyer or envois.append, pret, now=lambda: t["now"], machine="LOGIS-PC")
    return s, conn


def test_sent_once_a_day_after_heure_never_to_a_script_without_backups_and_again_after_a_failure(tmp_path):
    t = {"now": datetime(2026, 10, 27, HEURE - 1, 59).timestamp()}
    envois, pret, panne = [], {"oui": False}, {"ko": False}

    def envoyer(c):
        if panne["ko"]:
            raise RuntimeError("Google ne répond pas")
        envois.append(c)
    s, conn = _sauvegarde(tmp_path, t, envois, pret=lambda: pret["oui"], envoyer=envoyer)
    s.memo.write_text("2026-10-26", encoding="utf-8")              # last night's went
    assert s.tour() is None                                         # 18:59: not yet
    t["now"] += 60
    with pytest.raises(RuntimeError, match="redéployez"):           # an older script would write it as a parcel row
        s.tour()
    assert envois == []
    pret["oui"], panne["ko"] = True, True
    with pytest.raises(RuntimeError):                               # no memo: the next tour tries again
        s.tour()
    panne["ko"] = False
    assert s.tour() > 0
    assert [e["nom"] for e in envois] == ["poste-2026-10-27-LOGIS-PC.zip"] and envois[0]["sauvegarde"] is True
    assert "cbdoo.db" in _noms(base64.b64decode(envois[0]["fichier"]))
    assert s.tour() is None, "once a day"
    t["now"] += 86400                                               # the next evening
    assert s.tour() > 0 and envois[-1]["nom"] == "poste-2026-10-28-LOGIS-PC.zip"
    conn.close()


def test_an_evening_the_station_was_off_is_sent_the_next_morning(tmp_path):
    """Review 2026-10-27: closed before 19:00, the day was never backed up, and the morning did nothing."""
    t = {"now": datetime(2026, 10, 28, 8, 30).timestamp()}
    envois = []
    s, conn = _sauvegarde(tmp_path, t, envois)
    s.memo.write_text("2026-10-26", encoding="utf-8")              # the 27th's evening was missed
    assert s.tour() > 0 and envois[-1]["nom"] == "poste-2026-10-27-LOGIS-PC.zip"
    assert s.tour() is None, "caught up once"
    t["now"] = datetime(2026, 10, 28, 19, 0).timestamp()            # the 28th's own, that evening
    assert s.tour() > 0 and envois[-1]["nom"] == "poste-2026-10-28-LOGIS-PC.zip"
    conn.close()


def test_too_big_drops_the_logs_then_lets_the_day_go_once(tmp_path, monkeypatch):
    """Review 2026-10-27: past Apps Script's ~50 MB, a zip was rebuilt and sent every 10 minutes all evening."""
    t = {"now": datetime(2026, 10, 27, 19, 30).timestamp()}
    envois = []
    s, conn = _sauvegarde(tmp_path, t, envois)
    taille = len(zipper(tmp_path / "cbdoo.db", None, tmp_path / "journal.csv", datetime(2026, 10, 27, 19)))
    monkeypatch.setattr(sauvegarde, "MAX", taille)                   # with the logs it is too big, without it fits
    assert s.tour() == taille and "logs/station-2026-10-27.log" not in _noms(base64.b64decode(envois[0]["fichier"]))
    s.memo.unlink()
    monkeypatch.setattr(sauvegarde, "MAX", 10)                       # too big even without: said, the day let go
    with pytest.raises(RuntimeError, match="trop lourde"):
        s.tour()
    assert len(envois) == 1 and s.tour() is None, "never a retry loop of a send that cannot go"
    conn.close()


def test_the_script_takes_backups_only_when_its_doget_says_so(monkeypatch):
    class Rep(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    for corps, attendu in ((b'{"ok": true, "version": 4}', False), (b'{"ok": true, "version": 4, "sauvegarde": 1}', True),
                           (b"<html>Se connecter</html>", False)):   # not deployed for « Anyone »: a sign-in page
        monkeypatch.setattr(sauvegarde.urllib.request, "urlopen", lambda url, timeout: Rep(corps))
        assert sait_sauvegarder("https://script.google.com/x") is attendu


def test_no_backup_without_the_journals_config(tmp_path):
    vide = lambda: None   # noqa: E731
    assert sauvegarde_depuis_config(tmp_path / "absent.json", tmp_path / "cbdoo.db", tmp_path, vide) is None
    (tmp_path / "config.json").write_text('{"sheet_id": "x"}', encoding="utf-8")
    assert sauvegarde_depuis_config(tmp_path / "config.json", tmp_path / "cbdoo.db", tmp_path, vide) is None
