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
    Pas validés : 2 : 457752 (B47) ; 457760 (C13, photo prise)

« 14h » is the setting controle_avant(): 14:00 until the real pickup time is set.
"""
from __future__ import annotations

import json
import re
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
# D col 32: every parcel checked before the carriers come. 14:00 was never the real pickup: packing ran
# to 14:55 and Colissimo left at 15:12 on 9 Oct (KX4), so it is a setting, this the default
CONTROLE_AVANT = "14:00"


def _hhmm(v) -> str | None:
    """"14:40", "9:30", "14h40" -> "14:40", "09:30", "14:40"; anything else None."""
    m = re.fullmatch(r"\s*(\d{1,2})[:hH](\d{2})\s*", v if isinstance(v, str) else "")
    return f"{int(m[1]):02d}:{m[2]}" if m and int(m[1]) < 24 and int(m[2]) < 60 else None


def controle_avant(config: dict, reglages: Path | None = None) -> str:
    """The time « Pas contrôlés à … » checks against, "HH:MM": the default, then label_button\\config.json's
    "recap_controle_avant", then {"controle_avant": "14:40"} in recap_reglages.json beside the database
    (it wins, and an update keeps it, config.json it overwrites). A value that is no time is ignored."""
    avant = _hhmm(config.get("recap_controle_avant")) or CONTROLE_AVANT
    if reglages is not None:
        try:
            # -sig: PowerShell 5.1 saves the file with a BOM, which plain utf-8 refuses
            avant = _hhmm(json.loads(reglages.read_text(encoding="utf-8-sig")).get("controle_avant")) or avant
        except (OSError, ValueError, AttributeError):   # no file, not JSON, not an object
            pass
    return avant


def texte(conn: sqlite3.Connection, jour: datetime, avant: str = CONTROLE_AVANT) -> str:
    """The recap of one day: the orders the sheet gave the station that day (its lot), an earlier day's
    unfinished work in it (poste._reporter). `avant` = the pickup cutoff "HH:MM" (controle_avant)."""
    lot, j = jour.toordinal(), jour.strftime("%Y-%m-%d")
    rows = conn.execute("SELECT * FROM poste_commandes WHERE lot=? ORDER BY e1", (lot,)).fetchall()
    finis = [r for r in rows if r["e7"]]
    # packed THAT day: a parcel of yesterday still waiting for Catherine is in the day's lot, and was
    # counted yesterday
    par = Counter(r["e2"] for r in finis if r["e7"][:10] == j)
    erreurs = [r for r in rows if r["e9"]]
    limite = f"{j} {avant}:00"
    # checked before the cutoff: an answer given before then; a parcel sent back and redone after it
    # counts as not checked in time, which is what the rule is for
    # a day the team marked checked (poste.MARQUE, « marqué… »): Catherine never saw those parcels
    pas_vus = [r for r in finis if not r["e8_a"] or r["e8_a"] > limite
               or (dict(r).get("equipe") or "").startswith("marqué")]
    h, mn = avant.split(":")
    heure = f"{int(h)}h" + ("" if mn == "00" else mn)   # 14h, 14h40
    npp = [r for r in rows if r["e10"] and r["e10_jour"] == j and not r["e7"]]
    # never validated on the bench (the tablet's « pas validés », REPORT bug 3): no journal row, no photo in
    # Drive, never seen by Catherine. Photographed ones are said: the parcel may be packed on a shelf
    photos = {e1 for (e1,) in conn.execute(
        "SELECT DISTINCT p.e1 FROM poste_photos p JOIN poste_commandes c ON c.e1 = p.e1"
        " WHERE c.lot=? AND c.e7 IS NULL AND p.de IS NULL", (lot,))}
    pas_valides = [r for r in rows if not r["e7"] and not (r["e10"] and r["e10_jour"] == j)]

    def liste(rs, f):
        return f"{len(rs)} : " + " ; ".join(f(r) for r in rs) if rs else "0"

    etat = {"OK": "corrigé", "Erreur": "en erreur", None: "à revalider"}
    return "\n".join([
        f"[P] Expédition du {jour:%d/%m/%Y}",
        f"Colis terminés : {sum(par.values())}" + (" (" + ", ".join(f"{t} {par[t]}" for t in sorted(par, key=_ordre))
                                                   + ")" if par else ""),
        # « réglé »: closed by the team from its order, no new photo (poste.REGLE, « cas réglé… », 2026-10-26)
        "En erreur / corrigés : " + liste(erreurs, lambda r: f"{r['e1']} ("
                                          + ("réglé" if (dict(r).get("equipe") or "").startswith("cas réglé")
                                             else etat.get(r["e8"], r["e8"])) + f") : {r['e9']}"),
        f"Pas contrôlés à {heure} : " + liste(pas_vus, lambda r: r["e1"]),
        "Pas expédiées : " + liste(npp, lambda r: f"{r['e1']} ({r['e10']})"),
        "Pas validés : " + liste(pas_valides, lambda r: f"{r['e1']} ({r['e4']}"
                                 + (", photo prise)" if r["e1"] in photos else ")")),
    ])


def poster(url: str, message: str, timeout: float = 15) -> None:
    req = urllib.request.Request(url, data=json.dumps({"text": message}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=timeout).close()


class Recap:
    """Sends each day's recap once. `memo` holds the last day sent, next to the database; `reglages`
    the pickup cutoff (controle_avant), read at each send so a new time needs no restart."""

    def __init__(self, conn: sqlite3.Connection, lock: threading.RLock, config: Callable[[], dict],
                 memo: Path, dossier: Path, now: Callable[[], float] = time.time,
                 envoyer: Callable[[str, str], None] = poster, reglages: Path | None = None):
        self.conn, self.lock, self.config = conn, lock, config
        self.memo, self.dossier, self.now, self.envoyer = memo, dossier, now, envoyer
        self.reglages = reglages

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
        cfg = self.config()
        with self.lock:
            message = texte(self.conn, jour, controle_avant(cfg, self.reglages))
        url = (cfg.get("recap_slack") or "").strip()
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


