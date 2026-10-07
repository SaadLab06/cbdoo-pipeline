"""The parcel journal: each finished parcel's photo goes into a Drive folder and one row into a
Google Sheet, CBDOO's record of what left and what it looked like (Lukas's E1 to E7 and E10, with
two columns for the check, E8 and E9,
filled by the control station: "Contrôle" is OK or Erreur and "Note d'erreur" says what).

It goes through a small Apps Script web app, software/google/journal_colis.gs, not the robot's
key: Google gives service accounts no Drive storage (tried 2026-09-15, "Service Accounts do not
have storage quota"), so the robot cannot upload a photo. The script runs as the Google account
that deployed it and stores with that account's quota.

The bench never waits for Google. An event is written to SQLite first and a thread sends what is
pending, again every 30 s after a failure (the Wi-Fi drops, Google has a bad minute). The ref
("<order>-expedie" or "<order>-nepart") makes a resend harmless: the script updates its row.
"""
from __future__ import annotations

import base64
import json
import threading
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import db

EXPEDIE, NEPART = "Expédié", "Ne part pas"
PAUSE_S = 30.0

SCHEMA = """
CREATE TABLE IF NOT EXISTS poste_journal (
    ref TEXT PRIMARY KEY,   -- <order>-expedie | <order>-nepart: one sheet row each
    charge TEXT NOT NULL,   -- JSON for the script; "photo" is a file name until it is sent
    envoye TEXT,            -- when the script answered ok
    erreur TEXT             -- the last failure, for the tablet's footer
);
"""


def charge(row, statut: str, quand: datetime, photos_prises: int = 0,
           photo: str | None = None, raison: str = "", photo_etiquette: str | None = None,
           etiquette_manque: bool = False) -> dict:
    """One sheet row from a poste_commandes row. The products read the way the packer ticked
    them: one line per product, the count in front."""
    lignes = json.loads(row["lignes"])
    n = Counter(("🎁 " if g else "") + f"{nom} {var}".strip() for nom, var, g in lignes)
    champs = set(row.keys())   # a bench database from before the control station has neither
    return {"ref": f"{row['e1']}-{'expedie' if statut == EXPEDIE else 'nepart'}", "statut": statut,
            "controle": row["e8"] if "e8" in champs else None,
            "note_erreur": (row["e9"] or "") if "e9" in champs else "",
            "date": quand.strftime("%Y-%m-%d"), "heure": quand.strftime("%H:%M:%S"),
            "commande": row["e1"], "bac": row["e4"], "transporteur": row["e2"],
            "produits": "\n".join(f"{q} × {p}" for p, q in n.items()),
            "articles": len(lignes), "cadeau": any(g for *_, g in lignes),
            "photos_prises": photos_prises, "raison": raison, "photo": photo,
            # the second camera's still of the shipping label (2026-10-05); manque = it gave none
            "photo_etiquette": photo_etiquette, "etiquette_manque": etiquette_manque}


def poster(url: str, jeton: str, timeout: float = 60.0) -> Callable[[dict], None]:
    """Google answers a web app's POST with a redirect to the result; urllib follows it as a GET,
    which is what Apps Script expects."""
    def envoyer(c: dict) -> None:
        req = urllib.request.Request(url, data=json.dumps(dict(c, jeton=jeton)).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            texte = r.read()
        try:
            rep = json.loads(texte)
        except ValueError:   # a Google sign-in page: the web app is not open to "Anyone"
            raise RuntimeError("réponse inattendue du journal (déployé pour « Tout le monde » ?)") from None
        if not rep.get("ok"):
            raise RuntimeError(rep.get("erreur") or "le journal a refusé la ligne")
    return envoyer


class Journal:
    def __init__(self, conn, photos_dir: str | Path, envoyer: Callable[[dict], None],
                 pause: float = PAUSE_S):
        self.conn, self.photos, self.envoyer, self.pause = conn, Path(photos_dir), envoyer, pause
        self.lock = threading.Lock()
        self.reveil = threading.Event()
        conn.executescript(SCHEMA)

    def noter(self, c: dict) -> None:
        with self.lock:   # REPLACE: validated again (a new photo) is sent again, still one row
            self.conn.execute("INSERT OR REPLACE INTO poste_journal (ref, charge) VALUES (?, ?)",
                              (c["ref"], json.dumps(c, ensure_ascii=False)))
            self.conn.commit()
        self.reveil.set()

    def envoyer_tout(self) -> int:
        """Oldest first, stopping at the first failure so the sheet keeps the packing order.
        Returns how many are still pending."""
        while True:
            with self.lock:
                row = self.conn.execute("SELECT rowid, charge FROM poste_journal WHERE envoye IS NULL"
                                        " ORDER BY rowid LIMIT 1").fetchone()
            if row is None:
                return 0
            c = json.loads(row["charge"])
            try:
                for k in ("photo", "photo_etiquette"):   # a photo deleted by hand never blocks later parcels
                    if c.get(k):
                        # the light copy the tablet shows (~1600 px), not the 4K original: two 4K stills
                        # resent every 30 s while Google refused slowed the bench (2026-10-07). The
                        # original stays on the laptop for Catherine's zoom; no copy, the original goes.
                        f = self.photos / (c[k][:-4] + ".apercu.jpg")
                        f = f if f.exists() else self.photos / c[k]
                        c[k] = base64.b64encode(f.read_bytes()).decode() if f.exists() else None
                self.envoyer(c)
            except Exception as e:  # noqa: BLE001  the bench keeps packing; retried in 30 s
                with self.lock:
                    self.conn.execute("UPDATE poste_journal SET erreur=? WHERE rowid=?",
                                      (f"{type(e).__name__}: {e}"[:300], row["rowid"]))
                    self.conn.commit()
                return self.statut()["attente"]
            with self.lock:   # charge=? : a REPLACE during the send may reuse the rowid
                self.conn.execute("UPDATE poste_journal SET envoye=?, erreur=NULL WHERE rowid=? AND charge=?",
                                  (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), row["rowid"], row["charge"]))
                self.conn.commit()

    def statut(self) -> dict:
        with self.lock:
            r = self.conn.execute(
                "SELECT COUNT(*) AS n, (SELECT erreur FROM poste_journal WHERE envoye IS NULL"
                " ORDER BY rowid LIMIT 1) AS erreur FROM poste_journal WHERE envoye IS NULL").fetchone()
        return {"attente": r["n"], "erreur": r["erreur"]}

    def run(self) -> None:
        while True:
            self.reveil.clear()
            reste = self.envoyer_tout()
            self.reveil.wait(self.pause if reste else None)


def journal_depuis_config(path: Path, db_path, photos_dir) -> Journal | None:
    """The same config.json as the sheet (label_button/config.json): journal_url and
    journal_jeton. None until the script is deployed: the bench packs as before."""
    if not path.exists():
        return None
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if not cfg.get("journal_url"):
        return None
    return Journal(db.connect(db_path), photos_dir, poster(cfg["journal_url"], cfg.get("journal_jeton", "")))
