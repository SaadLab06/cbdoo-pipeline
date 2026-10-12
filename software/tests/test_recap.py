"""The 18h recap to Lukasz (cbdoo/recap.py, D-expedition-pipeline-v13 column 33)."""
import sqlite3
import threading
from datetime import datetime

from cbdoo import poste as poste_mod
from cbdoo.recap import Recap, controle_avant, texte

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


def test_the_recap_names_the_orders_not_validated_and_counts_only_the_days_packing():
    """upgrade-db#2 (12 Oct: 458883 never scanned, 458910 and 458922 photographed, never validated; the recap
    said « Pas expédiées : 0 » and nothing else). A parcel of yesterday still waiting for Catherine is in the
    day's lot (poste._reporter): not counted twice as packed, still not checked."""
    conn = _db()
    lot = JOUR.toordinal()
    for e1, e4, e7 in (("1006", "B47", None), ("1007", "C13", None), ("1008", "A12", "2026-09-28 16:00:00")):
        conn.execute("INSERT INTO poste_commandes (e1, e2, e4, lignes, coches, lot, e7) VALUES (?, 'GLS', ?, '[]', '[]', ?, ?)",
                     (e1, e4, lot, e7))
    conn.execute("INSERT INTO poste_photos (e1, fichier, prise) VALUES ('1007', '1007_1.jpg', '2026-09-29 14:12:33')")
    t = texte(conn, JOUR).splitlines()
    assert t[1] == "Colis terminés : 4 (Colissimo 2, Chronopost 1, GLS 1)"     # 1008 was packed yesterday
    assert t[3] == "Pas contrôlés à 14h : 3 : 1003 ; 1004 ; 1008"
    assert t[4] == "Pas expédiées : 1 : 1005 (Produit manquant)"             # set aside: not « pas validé »
    assert t[5] == "Pas validés : 2 : 1006 (B47) ; 1007 (C13, photo prise)"
    assert texte(_db(), JOUR).splitlines()[5] == "Pas validés : 0"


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


def test_the_pickup_cutoff_is_a_setting_beside_the_database(tmp_path):
    """KX4: 14:00 was never the real pickup (packing until 14:55, Colissimo left at 15:12 on 9 Oct). The
    time is read from recap_reglages.json beside the database (an update keeps it), else config.json,
    else 14:00 as before. Something that is not a time is ignored."""
    reglages = tmp_path / "recap_reglages.json"
    assert controle_avant({}, reglages) == "14:00"                              # nothing set: unchanged
    assert controle_avant({"recap_controle_avant": "15h10"}, reglages) == "15:10"
    reglages.write_text('{"controle_avant": "14:40"}', encoding="utf-8")
    assert controle_avant({"recap_controle_avant": "15:10"}, reglages) == "14:40"   # the file wins
    reglages.write_text('{"controle_avant": "14:50"}', encoding="utf-8-sig")    # PowerShell's Set-Content
    assert controle_avant({}, reglages) == "14:50"
    for faux in ('{"controle_avant": "25:00"}', '{"controle_avant": 14}', "pas du json", "[]"):
        reglages.write_text(faux, encoding="utf-8")
        assert controle_avant({}, reglages) == "14:00", faux
    assert texte(_db(), JOUR, "15:10").splitlines()[3] == "Pas contrôlés à 15h10 : 1 : 1003"   # 1004 at 15:00

    reglages.write_text('{"controle_avant": "9:30"}', encoding="utf-8")         # read at each send
    r = Recap(_db(), threading.RLock(), lambda: {}, tmp_path / "memo.txt", tmp_path / "bureau",
              now=lambda: JOUR.timestamp(), reglages=reglages)
    assert r.tour() == "fichier"
    assert "Pas contrôlés à 9h30 : 3 : 1002 ; 1003 ; 1004" in (
        tmp_path / "bureau" / "recap-2026-09-29.txt").read_text(encoding="utf-8")
