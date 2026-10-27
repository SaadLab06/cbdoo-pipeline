"""The station's nightly backup (2026-10-27: there was none, and the day's data was copied off the laptop
by hand to read it). Once a day after HEURE, one zip goes to Drive through the parcel journal's Apps
Script (software/google/journal_colis.gs, « sauvegarde »), into « CBDOO - Journal des colis/Sauvegardes »;
the script keeps the last ones. In it: the database as SQLite's own backup makes it (a consistent copy
while the bench writes, never the three WAL files copied as they are), the last JOURS days of logs, and
the labels' journal.csv (the export numbers). Never the photos (Drive has them), never git (the database
holds the customers' names and orders).

Sent only once the deployed script says it takes backups (doGet "sauvegarde"): an older one would write
the zip as a parcel row. A station off before HEURE sends the missed day's at its next start.
"""
from __future__ import annotations

import base64
import io
import json
import re
import socket
import sqlite3
import tempfile
import time
import urllib.request
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from .journal import poster

HEURE = 19             # after the 18h recap: the day's packing is done
JOURS = 7              # days of logs in each zip
MAX = 30_000_000       # bytes of zip: Apps Script takes ~50 MB of body, the zip goes as base64 (+33 %)
DATE = re.compile(r"\d{4}-\d\d-\d\d")


def zipper(db_path: Path, logs_dir: Path | None, journal_csv: Path | None, jour: datetime) -> bytes:
    """The zip: cbdoo.db, logs/<the dated files of the last JOURS days>, journal.csv when there is one.
    `logs_dir` None: the database and journal.csv only (too big with the logs). A log or journal.csv that
    cannot be read (held by an editor, the antivirus) is left out, never the database."""
    depuis = f"{jour - timedelta(days=JOURS - 1):%Y-%m-%d}"
    buf = io.BytesIO()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:   # the antivirus may hold the copy
        copie = Path(tmp) / "cbdoo.db"
        src, dst = sqlite3.connect(db_path, timeout=30), sqlite3.connect(copie)
        try:
            src.backup(dst)   # one read transaction, the WAL's rows in; the bench keeps writing meanwhile
        finally:
            dst.close()
            src.close()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(copie, "cbdoo.db")
            autres = [(p, f"logs/{p.name}") for p in (sorted(logs_dir.glob("*")) if logs_dir and logs_dir.is_dir() else [])
                      if p.is_file() and (m := DATE.search(p.name)) and m[0] >= depuis]
            if journal_csv is not None and journal_csv.is_file():
                autres.append((journal_csv, "journal.csv"))
            for p, nom in autres:
                try:
                    z.write(p, nom)
                except OSError as err:
                    print(f"sauvegarde : {p.name} laissé de côté ({err})", flush=True)
    return buf.getvalue()


def sait_sauvegarder(url: str, timeout: float = 30.0) -> bool:
    """The deployed journal script takes backups: its doGet says "sauvegarde". A sign-in page says no."""
    with urllib.request.urlopen(url, timeout=timeout) as r:
        try:
            return bool(json.loads(r.read()).get("sauvegarde"))
        except (ValueError, AttributeError):
            return False


def _machine() -> str:
    """In the file name: a second PC with the same config (a test laptop) never replaces the bench's day."""
    return re.sub(r"[^A-Za-z0-9-]", "", socket.gethostname())[:30] or "poste"


class Sauvegarde:
    """`journal_csv`: a function, the labels' folder is read from the config at each send."""

    def __init__(self, db_path: Path, logs_dir: Path, journal_csv: Callable[[], Path | None], memo: Path,
                 envoyer: Callable[[dict], None], pret: Callable[[], bool],
                 now: Callable[[], float] = time.time, machine: str | None = None):
        self.db_path, self.logs_dir, self.journal_csv, self.memo = Path(db_path), Path(logs_dir), journal_csv, memo
        self.envoyer, self.pret, self.now = envoyer, pret, now
        self.machine = machine or _machine()

    def a_faire(self) -> datetime | None:
        """The day whose backup is due: today from HEURE on; before HEURE, yesterday when it was never sent
        (the station was off that evening). None when it went already."""
        maintenant = datetime.fromtimestamp(self.now())
        jour = maintenant if maintenant.hour >= HEURE else maintenant - timedelta(days=1)
        try:
            fait = self.memo.read_text(encoding="utf-8").strip()
        except OSError:
            fait = ""
        return None if fait >= f"{jour:%Y-%m-%d}" else jour

    def _noter(self, jour: datetime) -> None:
        self.memo.parent.mkdir(parents=True, exist_ok=True)
        self.memo.write_text(f"{jour:%Y-%m-%d}", encoding="utf-8")

    def tour(self) -> int | None:
        """One check: sends if due. Returns the zip's size in bytes, None when nothing was sent. Raises on
        a refusal or a network error: no memo, so the next tour tries again. Too big even without the logs:
        said, and the day is let go (never a 30 MB upload every 10 minutes all evening)."""
        jour = self.a_faire()
        if jour is None:
            return None
        if not self.pret():
            raise RuntimeError("le script du journal ne prend pas encore les sauvegardes : redéployez journal_colis.gs")
        fichier = zipper(self.db_path, self.logs_dir, self.journal_csv(), jour)
        if len(fichier) > MAX:
            fichier = zipper(self.db_path, None, self.journal_csv(), jour)
        if len(fichier) > MAX:
            self._noter(jour)
            raise RuntimeError(f"sauvegarde trop lourde ({len(fichier) // 1_000_000} Mo) : base à alléger, rien envoyé")
        self.envoyer({"sauvegarde": True, "nom": f"poste-{jour:%Y-%m-%d}-{self.machine}.zip",
                      "fichier": base64.b64encode(fichier).decode("ascii")})
        self._noter(jour)
        return len(fichier)

    def run(self, dormir: Callable[[float], None] = time.sleep) -> None:
        dit = None   # a refusal is said once a day in station.log, not every 10 minutes
        while True:
            try:
                n = self.tour()
                if n:
                    print(f"sauvegarde envoyée sur Drive ({n // 1024} Ko)", flush=True)
            except Exception as err:  # noqa: BLE001  no network, Google down, old script: next tour
                cle = (str(err), f"{datetime.fromtimestamp(self.now()):%Y-%m-%d}")
                if dit != cle:
                    dit = cle
                    print(f"sauvegarde pas envoyée : {err}", flush=True)
            dormir(600)


def sauvegarde_depuis_config(path: Path, db_path, logs_dir: Path, journal_csv: Callable[[], Path | None],
                             ) -> Sauvegarde | None:
    """The journal's config (journal_url, journal_jeton): None while the journal is not deployed."""
    if not path.exists():
        return None
    cfg = json.loads(path.read_text(encoding="utf-8"))
    url = cfg.get("journal_url")
    if not url:
        return None
    return Sauvegarde(Path(db_path), logs_dir, journal_csv, Path(db_path).parent / "sauvegarde_envoyee.txt",
                      poster(url, cfg.get("journal_jeton", ""), timeout=120.0), lambda: sait_sauvegarder(url))
