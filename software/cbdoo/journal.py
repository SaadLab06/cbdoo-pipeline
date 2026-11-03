"""The parcel journal: each finished parcel's photo goes into a Drive folder and one row into a
Google Sheet, CBDOO's record of what left and what it looked like (Lukas's E1 to E7 and E10, with
two columns for the check, E8 and E9,
filled by the control station: "Contrôle" is OK or Erreur and "Note d'erreur" says what).

It goes through a small Apps Script web app, software/google/journal_colis.gs, not the robot's
key: Google gives service accounts no Drive storage (tried 2026-09-15, "Service Accounts do not
have storage quota"), so the robot cannot upload a photo. The script runs as the Google account
that deployed it and stores with that account's quota.

The bench never waits for Google. An event is written to SQLite first and a thread sends what is
pending, again 30 s after a failure (the Wi-Fi drops, Google has a bad minute), then 60, 120, up to
5 min while it keeps failing. The ref ("<order>-expedie" or "<order>-nepart") makes a resend
harmless: the script updates its row.
"""
from __future__ import annotations

import base64
import contextlib
import json
import threading
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import db

EXPEDIE, NEPART = "Expédié", "Ne part pas"
# a parcel packed and sent outside the station (a manual day), recorded as sent, never as « Ne part pas »
A_LA_MAIN = "Parti à la main"
PAUSE_S = 30.0
PAUSE_MAX_S = 300.0   # the longest wait between two tries while Google keeps refusing

SCHEMA = """
CREATE TABLE IF NOT EXISTS {table} (
    ref TEXT PRIMARY KEY,   -- <order>-expedie | <order>-nepart: one sheet row each
    charge TEXT NOT NULL,   -- JSON for the script; "photo" is a file name until it is sent
    envoye TEXT,            -- when the script answered ok
    erreur TEXT             -- the last failure, for the tablet's footer
);
-- statut() runs in every push: without it, two scans of every row ever sent (5-6 ms at 30 days, 2026-11-03)
CREATE INDEX IF NOT EXISTS ix_{table}_attente ON {table}(envoye) WHERE envoye IS NULL;
"""


def charge(row, statut: str, quand: datetime, photos_prises: int = 0,
           photo: str | None = None, raison: str = "", photo_etiquette: str | None = None,
           etiquette_manque: bool = False, lignes: list | None = None) -> dict:
    """One sheet row from a poste_commandes row. The products read the way the packer ticked
    them: one line per product, the count in front. `lignes` = the parcel as packed, [name, weight,
    gift, sav] (poste._emballe): a bag Jay added is said so, one he removed is listed apart, in the
    same "produits" text (no new column, the script stays as deployed)."""
    lignes = json.loads(row["lignes"]) if lignes is None else lignes
    nom = lambda l: (("🎁 " if l[2] else "") + f"{l[0]} {l[1]}".strip()       # noqa: E731
                     + (" (ajouté par Jay)" if l[3:4] == ["ajout"] else ""))
    retires = Counter(nom(l) for l in lignes if l[3:4] == ["retrait"])
    lignes = [l for l in lignes if l[3:4] != ["retrait"]]
    n = Counter(nom(l) for l in lignes)
    champs = set(row.keys())   # a bench database from before the control station has neither
    suffixe = {EXPEDIE: "expedie", A_LA_MAIN: "main"}.get(statut, "nepart")
    # the team's OK instead of Catherine's (poste.regler, controler_jour, 2026-10-26) says so in « Note d'erreur »:
    # « Contrôle » stays OK, the one word its dropdown and its green row know (journal_colis.gs)
    equipe = row["equipe"] if "equipe" in champs and row["e8"] else None
    return {"ref": f"{row['e1']}-{suffixe}", "statut": statut,
            "controle": row["e8"] if "e8" in champs else None,
            "note_erreur": " : ".join(filter(None, (equipe, row["e9"] if "e9" in champs else None))),
            "date": quand.strftime("%Y-%m-%d"), "heure": quand.strftime("%H:%M:%S"),
            "commande": row["e1"], "bac": row["e4"], "transporteur": row["e2"],
            "produits": "\n".join([f"{q} × {p}" for p, q in n.items()]
                                  + [f"retiré par Jay : {q} × {p}" for p, q in retires.items()]),
            "articles": len(lignes), "cadeau": any(l[2] for l in lignes),
            "photos_prises": photos_prises, "raison": raison, "photo": photo,
            # the second camera's still of the shipping label (2026-10-05); manque = it gave none
            "photo_etiquette": photo_etiquette, "etiquette_manque": etiquette_manque}


def poster(url: str, jeton: str, timeout: float = 60.0) -> Callable[[dict], None]:
    """Google answers a web app's POST with a redirect to the result; urllib follows it as a GET,
    which is what Apps Script expects."""
    def envoyer(c: dict) -> None:
        corps = json.dumps(dict(c, jeton=jeton)).encode()
        req = urllib.request.Request(url, data=corps, headers={"Content-Type": "application/json"})
        # the timeout caps the whole send of the body (2026-10-07): two 2560 px copies on the shop's
        # uplink, shared with Catherine's 4K pulls, are slow, not dead. 40 KB/s at the least.
        with urllib.request.urlopen(req, timeout=max(timeout, len(corps) / 40_000 + 30)) as r:
            texte = r.read()
        try:
            rep = json.loads(texte)
        except ValueError:   # a Google sign-in page: the web app is not open to "Anyone"
            raise RuntimeError("réponse inattendue du journal (déployé pour « Tout le monde » ?)") from None
        if not rep.get("ok"):
            raise RuntimeError(rep.get("erreur") or "le journal a refusé la ligne")
    return envoyer


class Refuse(Exception):
    """The far end said this row will never be taken (a 400): it leaves the queue, written down,
    so it never holds back the rows behind it."""


class Journal:
    """`table`: poste_journal for the parcels; poste_crm (2026-10-20) for the label exports sent to
    the CRM, the same queue with no photo."""
    def __init__(self, conn, photos_dir: str | Path, envoyer: Callable[[dict], None],
                 pause: float = PAUSE_S, pause_max: float = PAUSE_MAX_S, table: str = "poste_journal"):
        self.conn, self.photos, self.envoyer, self.pause = conn, Path(photos_dir), envoyer, pause
        self.table = table
        self.pause_max = pause_max
        self.lock = threading.Lock()
        self.reveil = threading.Event()
        self.echecs = 0      # failed sends in a row: the wait doubles with each (attente)
        self.panne = None    # the thread's own last error (the database), for the footer
        conn.executescript(SCHEMA.format(table=table))

    def _ecrire(self, sql: str, args: tuple) -> None:
        """One write, committed or rolled back (2026-10-07). A write that failed used to leave
        the connection inside its transaction: the footer's next read pinned an old snapshot and
        every later write failed at once ("database is locked") until the station restarted."""
        with self.lock, self.conn:
            self.conn.execute(sql, args)

    def noter(self, c: dict) -> None:
        # REPLACE: validated again (a new photo) is sent again, still one row
        self._ecrire(f"INSERT OR REPLACE INTO {self.table} (ref, charge) VALUES (?, ?)",
                     (c["ref"], json.dumps(c, ensure_ascii=False)))
        # a head that just failed waits out its pause: a new parcel never forces a resend
        # (2026-10-07). Nothing failing, the parcel goes now.
        if not self.echecs:
            self.reveil.set()

    def envoyer_tout(self) -> int:
        """Oldest first, stopping at the first failure so the sheet keeps the packing order.
        Returns how many are still pending."""
        while True:
            with self.lock:
                row = self.conn.execute(f"SELECT rowid, charge FROM {self.table} WHERE envoye IS NULL"
                                        " ORDER BY rowid LIMIT 1").fetchone()
            if row is None:
                break
            c = json.loads(row["charge"])
            try:
                for k in ("photo", "photo_etiquette"):   # a photo deleted by hand never blocks later parcels
                    if c.get(k):
                        # the light copy the tablet shows (~2560 px since 2026-10-07), not the 4K original: two 4K stills
                        # resent every 30 s while Google refused slowed the bench (2026-10-07). The
                        # original stays on the laptop for Catherine's zoom; no copy, the original goes.
                        f = self.photos / (c[k][:-4] + ".apercu.jpg")
                        f = f if f.exists() else self.photos / c[k]
                        c[k] = base64.b64encode(f.read_bytes()).decode() if f.exists() else None
                self.envoyer(c)
            except Refuse as e:   # never accepted however often it is sent: noted, and the next row goes
                self._ecrire(f"UPDATE {self.table} SET envoye=?, erreur=? WHERE rowid=?",
                             (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), f"refusé : {e}"[:300], row["rowid"]))
                with contextlib.suppress(Exception):
                    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {self.table} : {c.get('ref')} refusé ({e})", flush=True)
                continue
            except Exception as e:  # noqa: BLE001  the bench keeps packing; retried after a pause
                self.echecs += 1
                self._ecrire(f"UPDATE {self.table} SET erreur=? WHERE rowid=?",
                             (f"{type(e).__name__}: {e}"[:300], row["rowid"]))
                break
            self.echecs = 0
            # charge=? : a REPLACE during the send may reuse the rowid
            self._ecrire(f"UPDATE {self.table} SET envoye=?, erreur=NULL WHERE rowid=? AND charge=?",
                         (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), row["rowid"], row["charge"]))
        with self.lock:
            reste = self.conn.execute(f"SELECT COUNT(*) FROM {self.table} WHERE envoye IS NULL").fetchone()[0]
            if not reste:
                # nothing pending is nothing failing (2026-10-07): a failing row deleted with « Test
                # du poste », between two tries or during its send, left the count up, and noter
                # never woke the thread again. Under the lock, so a parcel noted now sees 0.
                self.echecs = 0
        return reste

    def statut(self) -> dict:
        with self.lock:
            r = self.conn.execute(
                f"SELECT COUNT(*) AS n, (SELECT erreur FROM {self.table} WHERE envoye IS NULL"
                f" ORDER BY rowid LIMIT 1) AS erreur FROM {self.table} WHERE envoye IS NULL").fetchone()
        return {"attente": r["n"], "erreur": self.panne or r["erreur"]}

    def attente(self) -> float:
        """The wait after a failed send: 30 s, then 60, 120, 240, and 5 min at most (2026-10-07).
        Google refusing for hours had the bench resend both photos every 30 s."""
        k = min(max(self.echecs - 1, 0), 16)   # bounded: days of failures never overflow a float
        return min(self.pause * 2 ** k, self.pause_max)

    def run(self) -> None:
        """The sending thread, for as long as the station runs. It never dies (2026-10-07): an
        UPDATE that found the database locked escaped from here, the thread stopped, the footer
        froze and the parcels' rows piled up until a restart. Now the error is rolled back, said
        on the footer, written to station.log, and the thread tries again after its pause."""
        while True:
            self.reveil.clear()
            try:
                attente = self.attente() if self.envoyer_tout() else None
                self.panne = None
            except Exception as e:  # noqa: BLE001  a dead thread sends nothing more
                self.panne = f"{type(e).__name__}: {e}"[:300]
                with contextlib.suppress(Exception), self.lock:
                    self.conn.rollback()
                # station.log on a full disk: print itself raised and killed the thread (2026-10-07)
                with contextlib.suppress(Exception):
                    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} journal : {self.panne}", flush=True)
                attente = self.pause
            if attente is not None:
                self.reveil.clear()   # a parcel noted during a failed send does not cut the pause short
            self.reveil.wait(attente)


def journal_depuis_config(path: Path, db_path, photos_dir) -> Journal | None:
    """The same config.json as the sheet (label_button/config.json): journal_url and
    journal_jeton. None until the script is deployed: the bench packs as before."""
    if not path.exists():
        return None
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if not cfg.get("journal_url"):
        return None
    return Journal(db.connect(db_path), photos_dir, poster(cfg["journal_url"], cfg.get("journal_jeton", "")))


def poster_crm(url: str, cle: str, timeout: float = 30.0) -> Callable[[dict], None]:
    """The CRM's route for the label exports (Karol, 2026-10-20): the key in x-crm-secret, as n8n
    sends it to /api/avis/ingerer. Only a 400 the CRM itself wrote ({"ok": false}) is a row it will
    never take (Refuse). Everything else is retried: a wrong key (401/403), no internet, and a 404,
    which is what Traefik answers while the CRM container restarts (review 2, 2026-10-20). A cancel of
    an export the CRM never got is a 200 « inconnu » there, never a stop."""
    import urllib.error

    def envoyer(c: dict) -> None:
        corps = json.dumps({k: v for k, v in c.items() if k != "ref"}, ensure_ascii=False).encode()
        req = urllib.request.Request(url, data=corps, headers={"Content-Type": "application/json",
                                                              "x-crm-secret": cle})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                rep = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code == 400:
                texte = e.read()[:2000]
                try:
                    du_crm = json.loads(texte).get("ok") is False
                except (ValueError, AttributeError):
                    du_crm = False
                if du_crm:
                    raise Refuse(f"HTTP 400 {texte[:200].decode(errors='replace')}") from None
            raise
        except json.JSONDecodeError:   # a malformed crm_url is urllib's own ValueError, said as it is
            raise RuntimeError("réponse du CRM illisible") from None
        if not rep.get("ok"):
            raise RuntimeError(rep.get("erreur") or "le CRM a refusé l'export")
    return envoyer


def crm_depuis_config(path: Path, db_path, photos_dir) -> Journal | None:
    """label_button/config.json's crm_url and crm_cle. None while crm_url is empty: no push."""
    if not path.exists():
        return None
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if not cfg.get("crm_url"):
        return None
    return Journal(db.connect(db_path), photos_dir, poster_crm(cfg["crm_url"], cfg.get("crm_cle", "")),
                   table="poste_crm")
