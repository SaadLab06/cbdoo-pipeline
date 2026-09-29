"""The 18h recap to Lukasz (D-expedition-pipeline-v13, column 33).

At 18:00 the station posts the day to Slack, #expedition, through an incoming webhook
("recap_slack" in label_button/config.json). A station started after 18:00 sends it at start-up,
the same day only. Without a webhook the recap still goes to Desktop\\Étiquettes du jour, one
text file a day, so nothing is lost while the channel is being set up.

    [P] Expédition du 29/09/2026
    Colis terminés : 38 (Colissimo 24, Chronopost 9, GLS 5)
    En erreur / corrigés : 2 : 457730 (corrigé) : il manque l'huile ; 457744 (en erreur) : ...
    Pas contrôlés à 14h : 1 : 457751
    Pas expédiées : 1 : 457745 (Produit manquant)
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Callable

HEURE = 18        # D col 33
TRANSPORTEURS = ["Colissimo", "Chronopost", "GLS"]   # the tablet's footer order


def _ordre(t: str) -> tuple:
    return (TRANSPORTEURS.index(t) if t in TRANSPORTEURS else len(TRANSPORTEURS), t)
CONTROLE_AVANT = "14:00:00"   # D col 32: every parcel checked before the carriers come


def texte(conn: sqlite3.Connection, jour: datetime) -> str:
    """The recap of one day: the orders the sheet gave the station that day (its lot)."""
    lot, j = jour.toordinal(), jour.strftime("%Y-%m-%d")
    rows = conn.execute("SELECT * FROM poste_commandes WHERE lot=? ORDER BY e1", (lot,)).fetchall()
    finis = [r for r in rows if r["e7"]]
    par = Counter(r["e2"] for r in finis)
    erreurs = [r for r in rows if r["e9"]]
    limite = f"{j} {CONTROLE_AVANT}"
    # checked before 14h: an answer given before then; a parcel sent back and redone after 14h
    # counts as not checked in time, which is what the 14h rule is for
    pas_vus = [r for r in finis if not r["e8_a"] or r["e8_a"] > limite]
    npp = [r for r in rows if r["e10"] and r["e10_jour"] == j and not r["e7"]]

    def liste(rs, f):
        return f"{len(rs)} : " + " ; ".join(f(r) for r in rs) if rs else "0"

    etat = {"OK": "corrigé", "Erreur": "en erreur", None: "à revalider"}
    return "\n".join([
        f"[P] Expédition du {jour:%d/%m/%Y}",
        f"Colis terminés : {len(finis)}" + (" (" + ", ".join(f"{t} {par[t]}" for t in sorted(par, key=_ordre)) + ")"
                                            if par else ""),
        "En erreur / corrigés : " + liste(erreurs, lambda r: f"{r['e1']} ({etat.get(r['e8'], r['e8'])}) : {r['e9']}"),
        "Pas contrôlés à 14h : " + liste(pas_vus, lambda r: r["e1"]),
        "Pas expédiées : " + liste(npp, lambda r: f"{r['e1']} ({r['e10']})"),
    ])


def poster(url: str, message: str, timeout: float = 15) -> None:
    req = urllib.request.Request(url, data=json.dumps({"text": message}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=timeout).close()


class Recap:
    """Sends each day's recap once. `memo` holds the last day sent, next to the database."""

    def __init__(self, conn: sqlite3.Connection, lock: threading.RLock, config: Callable[[], dict],
                 memo: Path, dossier: Path, now: Callable[[], float] = time.time,
                 envoyer: Callable[[str, str], None] = poster):
        self.conn, self.lock, self.config = conn, lock, config
        self.memo, self.dossier, self.now, self.envoyer = memo, dossier, now, envoyer

    def a_faire(self) -> datetime | None:
        """Today, once it is 18h and today's recap is not sent yet."""
        maintenant = datetime.fromtimestamp(self.now())
        if maintenant.hour < HEURE:
            return None
        try:
            fait = self.memo.read_text(encoding="utf-8").strip()
        except OSError:
            fait = ""
        return None if fait == f"{maintenant:%Y-%m-%d}" else maintenant

    def tour(self) -> str | None:
        """One check: sends if due. Returns where it went, for the log and the tests."""
        jour = self.a_faire()
        if jour is None:
            return None
        with self.lock:
            message = texte(self.conn, jour)
        url = (self.config().get("recap_slack") or "").strip()
        if url:
            self.envoyer(url, message)   # raises on a network error: retried at the next tour
            ou = "slack"
        else:
            self.dossier.mkdir(parents=True, exist_ok=True)
            (self.dossier / f"recap-{jour:%Y-%m-%d}.txt").write_text(message + "\n", encoding="utf-8")
            ou = "fichier"
        self.memo.parent.mkdir(parents=True, exist_ok=True)
        self.memo.write_text(f"{jour:%Y-%m-%d}", encoding="utf-8")
        return ou

    def run(self, dormir: Callable[[float], None] = time.sleep) -> None:
        while True:
            try:
                ou = self.tour()
                if ou:
                    print(f"récap du jour envoyé ({ou})", flush=True)
            except Exception as err:  # noqa: BLE001  Slack down, no network: try again later
                print(f"récap du jour pas envoyé : {err}", flush=True)
            dormir(300)


