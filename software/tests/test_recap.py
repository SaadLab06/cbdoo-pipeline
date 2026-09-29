"""The 18h recap to Lukasz (cbdoo/recap.py, D-expedition-pipeline-v13 column 33)."""
import sqlite3
import threading
from datetime import datetime

from cbdoo import poste as poste_mod
from cbdoo.recap import Recap, texte

JOUR = datetime(2026, 9, 29, 18, 5)


def _db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(poste_mod.SCHEMA)
    poste_mod._ajouter_colonnes(conn)
    lot = JOUR.toordinal()
    rows = [  # e1, e2, e7, e8, e9, e8_a, e10
        ("1001", "Colissimo", "2026-09-29 09:10:00", "OK", None, "2026-09-29 09:30:00", None),
        ("1002", "Colissimo", "2026-09-29 09:20:00", "OK", "il manque l'huile", "2026-09-29 11:00:00", None),
        ("1003", "GLS", "2026-09-29 13:50:00", None, None, None, None),
        ("1004", "Chronopost", "2026-09-29 10:00:00", "Erreur", "2 Gelato au lieu de 3", "2026-09-29 15:00:00", None),
        ("1005", "GLS", None, None, None, None, "Produit manquant"),
    ]
    for e1, e2, e7, e8, e9, e8_a, e10 in rows:
        conn.execute("INSERT INTO poste_commandes (e1, e2, e4, lignes, coches, lot, e7, e8, e9, e8_a, e10, e10_jour)"
                     " VALUES (?, ?, 'A11', '[]', '[]', ?, ?, ?, ?, ?, ?, ?)",
                     (e1, e2, lot, e7, e8, e9, e8_a, e10, "2026-09-29" if e10 else None))
    return conn


def test_the_recap_says_the_four_lines_of_the_spec():
    t = texte(_db(), JOUR).splitlines()
    assert t[0] == "[P] Expédition du 29/09/2026"
    assert t[1] == "Colis terminés : 4 (Colissimo 2, Chronopost 1, GLS 1)"
    assert t[2] == ("En erreur / corrigés : 2 : 1002 (corrigé) : il manque l'huile ; "
                    "1004 (en erreur) : 2 Gelato au lieu de 3")
    assert t[3] == "Pas contrôlés à 14h : 2 : 1003 ; 1004"      # no answer, answered at 15h
    assert t[4] == "Pas expédiées : 1 : 1005 (Produit manquant)"


def test_sent_once_at_18h_to_slack_else_to_a_file(tmp_path):
    conn, envois = _db(), []
    heure = [datetime(2026, 9, 29, 17, 59).timestamp()]
    cfg = {"recap_slack": "https://hooks.slack.test/x"}
    r = Recap(conn, threading.RLock(), lambda: cfg, tmp_path / "memo.txt", tmp_path / "bureau",
              now=lambda: heure[0], envoyer=lambda url, m: envois.append((url, m)))
    assert r.tour() is None                                        # not 18h yet
    heure[0] = JOUR.timestamp()
    assert r.tour() == "slack" and envois[0][0] == cfg["recap_slack"]
    assert r.tour() is None and len(envois) == 1                    # once a day
    heure[0] = datetime(2026, 9, 30, 18, 0).timestamp()
    cfg.clear()                                                    # no webhook: a file
    assert r.tour() == "fichier"
    assert (tmp_path / "bureau" / "recap-2026-09-30.txt").read_text(encoding="utf-8").startswith(
        "[P] Expédition du 30/09/2026")


def test_a_slack_failure_is_retried(tmp_path):
    def panne(url, m):
        raise OSError("réseau")
    r = Recap(_db(), threading.RLock(), lambda: {"recap_slack": "https://x"}, tmp_path / "memo.txt",
              tmp_path, now=lambda: JOUR.timestamp(), envoyer=panne)
    try:
        r.tour()
    except OSError:
        pass
    assert not (tmp_path / "memo.txt").exists()                   # not marked sent
