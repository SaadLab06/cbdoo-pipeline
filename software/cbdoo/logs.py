r"""The station's own log files (2026-10-12, REPORT bug 8 and cause 6).

Before, one station.log next to cbdoo.db grew forever: 364,607 lines in a month, 98.4% with no
date, 66% the station probing itself, cp1252 and UTF-8 mixed, Catherine's key in 79 of them. Now:

    logs\station-2026-10-12.log        what the servers and the watchdog print, one file a day,
                                       UTF-8, a date on every line, the key masked
    logs\evenements-2026-10-12.jsonl   one JSON line per business event (a « Préparer » click)

A day's file is picked when a line is written, never renamed: the watchdog and the server it
starts both append to the same file, and Windows cannot rename a file another process holds open
(the reason TimedRotatingFileHandler is no use here). Nothing in this module may raise into a
request or a print: a line that cannot be written is lost, the click is not.
"""
from __future__ import annotations

import json
import logging
import logging.config
import os
import re
import shutil
import threading
import time
from datetime import date, datetime
from pathlib import Path

#: the folder the watchdog hands its server (run_station.py), so both write the same day's file
ENV = "CBDOO_LOGS"
#: the paths a probe of the station itself asks for: the watchdog's, the install's, the laptop's window
SONDES = {"/carriers", "/poste/etat"}
BOUCLE = {"127.0.0.1", "::1"}
CLE = re.compile(r"([?&]k=)[^&\s\"'#]+")
DATE = re.compile(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d")
LIGNE = re.compile(r"[^\n]*\n|[^\n]+")


def dossier(db_defaut: str = "data/cbdoo.db") -> Path:
    """logs\\ beside the database, which an update never touches; CBDOO_LOGS names another."""
    return Path(os.environ.get(ENV) or Path(os.environ.get("CBDOO_DB", db_defaut)).parent / "logs")


def chemin_du_jour(dossier: Path, nom: str = "station", ext: str = ".log", jour: date | None = None) -> Path:
    """logs\\station-2026-10-12.log: the name sorts by date, and says which day it holds."""
    return Path(dossier) / f"{nom}-{(jour or date.today()):%Y-%m-%d}{ext}"


def masquer(texte: str) -> str:
    """?k=<Catherine's or Jay's key> -> ?k=*** : a log copied off the laptop opens no door."""
    return CLE.sub(r"\1***", texte)


class FichierDuJour:
    """sys.stdout and sys.stderr of a station nobody reads on a console: the day's file, opened
    again when the day changes. UTF-8 whatever the Windows code page, the key masked, and the date
    in front of every line that does not start with one (print() and tracebacks had none)."""

    encoding, errors = "utf-8", "replace"

    def __init__(self, dossier: Path, nom: str = "station", aujourdhui=date.today):
        self.dossier, self.nom, self._aujourdhui = Path(dossier), nom, aujourdhui
        self._jour, self._f, self._debut = None, None, True
        self._verrou = threading.Lock()

    def write(self, texte: str) -> int:
        try:
            with self._verrou:
                jour = self._aujourdhui()
                if jour != self._jour or self._f is None:
                    self._ouvrir(jour)
                self._f.write(self._dater(masquer(texte)))
        except Exception:   # noqa: BLE001  a full disk, a folder gone: the line is lost, never the caller
            pass
        return len(texte)

    def _ouvrir(self, jour: date) -> None:
        ancien, self._f, self._jour = self._f, None, jour
        if ancien is not None:
            try:
                ancien.close()
            except OSError:
                pass
        self.dossier.mkdir(parents=True, exist_ok=True)
        self._f = open(chemin_du_jour(self.dossier, self.nom, jour=jour), "a", encoding="utf-8",
                       errors="replace", buffering=1)

    def _dater(self, texte: str) -> str:
        sortie = []
        for ligne in LIGNE.findall(texte):
            if self._debut and ligne.strip() and not DATE.match(ligne):
                ligne = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {ligne}"
            sortie.append(ligne)
            self._debut = ligne.endswith("\n")
        return "".join(sortie)

    def flush(self) -> None:
        try:
            with self._verrou:
                if self._f is not None:
                    self._f.flush()
        except Exception:   # noqa: BLE001
            pass

    def close(self) -> None:
        with self._verrou:
            if self._f is not None:
                self._f.close()
            self._f, self._jour = None, None

    def isatty(self) -> bool:
        return False

    def writable(self) -> bool:
        return True


def utf8(*flux) -> None:
    """A console or a file someone redirected the station into: UTF-8 too, never the ANSI code
    page (cp1252 has no « ł », and an Apps Script error in Polish cost the whole line)."""
    for f in flux:
        try:
            f.reconfigure(encoding="utf-8", errors="replace")
        except Exception:   # noqa: BLE001  not a TextIOWrapper: left as it is
            pass


class Masque(logging.Formatter):
    """uvicorn's lines, dated, with the key masked: the 8001 server logs Catherine's link."""

    def format(self, record: logging.LogRecord) -> str:
        return masquer(super().format(record))


class SansSondes(logging.Filter):
    """Leaves out the station's answers to itself: /carriers and /poste/etat asked from this PC
    that went well (the watchdog every 5 s, the laptop's window). A tablet on the LAN or Catherine
    through the funnel still shows, and so does any probe that failed."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            client, _, chemin, _, statut = record.args[:5]
            hote = str(client).rsplit(":", 1)[0]
            return not (hote in BOUCLE and str(chemin).split("?")[0] in SONDES and 200 <= int(statut) < 300)
        except Exception:   # noqa: BLE001  not an access line: kept
            return True


class SansReset(logging.Filter):
    """Leaves out one asyncio traceback, and only that one (2026-10-12, verdict #24): a client that
    hung up first (a tablet off the Wi-Fi, a probe closed with the answer unread) makes the
    proactor's shutdown() of the socket raise ConnectionResetError (WinError 10054) in
    _call_connection_lost. The answer had already gone out; its 6 lines buried the real errors.
    Any other asyncio error, and a reset anywhere else, still shows."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            erreur = record.exc_info[1] if record.exc_info else None
            return not (isinstance(erreur, ConnectionResetError)
                        and "_ProactorBasePipeTransport._call_connection_lost" in record.getMessage())
        except Exception:   # noqa: BLE001  a record it cannot read: kept
            return True


def config_uvicorn() -> dict:
    """One logging setup for both uvicorn servers of the process (8000, and Catherine's 8001):
    applied once by run_station.py, both servers then get log_config=None so that neither puts
    uvicorn's own back (the two used to race, each Config running its own dictConfig)."""
    date_ = {"()": Masque, "fmt": "%(asctime)s %(levelname)s: %(message)s", "datefmt": "%Y-%m-%d %H:%M:%S"}
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {"sondes": {"()": SansSondes}, "reset": {"()": SansReset}},
        "formatters": {"date": date_},
        "handlers": {
            "default": {"formatter": "date", "class": "logging.StreamHandler", "stream": "ext://sys.stderr"},
            "access": {"formatter": "date", "class": "logging.StreamHandler", "stream": "ext://sys.stdout",
                       "filters": ["sondes"]},
        },
        "loggers": {
            "uvicorn": {"handlers": ["default"], "level": "INFO", "propagate": False},
            "uvicorn.error": {"level": "INFO"},
            "uvicorn.access": {"handlers": ["access"], "level": "INFO", "propagate": False},
            "asyncio": {"filters": ["reset"]},   # its lines still go where they went, minus that one
        },
    }


def configurer() -> None:
    logging.config.dictConfig(config_uvicorn())


_verrou_evenements = threading.Lock()


def evenement(dossier: Path, quoi: str, champs: dict | None = None) -> None:
    """One JSON line in logs\\evenements-<day>.jsonl: what a click did, readable by a person and
    by a script the day after, away from the page. Never raises: a full disk or a value JSON does
    not know costs the line, never the click."""
    try:
        ligne = {"quand": datetime.now().isoformat(timespec="seconds"), "quoi": quoi}
        ligne.update((k, v) for k, v in (champs or {}).items() if k not in ligne)
        texte = masquer(json.dumps(ligne, ensure_ascii=False, default=str))
        with _verrou_evenements:
            Path(dossier).mkdir(parents=True, exist_ok=True)
            with open(chemin_du_jour(dossier, "evenements", ".jsonl"), "a", encoding="utf-8") as f:
                f.write(texte + "\n")
    except Exception:   # noqa: BLE001
        pass


def archiver(fichier: Path, dossier: Path) -> Path | None:
    """A copy of `fichier` in `dossier`, once (same name and size: already there). None when it
    could not be made: the copy is for later questions, never a reason to stop the click."""
    try:
        fichier, dossier = Path(fichier), Path(dossier)
        copie = dossier / fichier.name
        taille = fichier.stat().st_size
        if copie.exists() and copie.stat().st_size != taille:   # another file under the same name
            copie = dossier / f"{fichier.stem} {int(fichier.stat().st_mtime)}{fichier.suffix}"
        if not (copie.exists() and copie.stat().st_size == taille):
            dossier.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fichier, copie)
        return copie
    except Exception:   # noqa: BLE001
        return None
