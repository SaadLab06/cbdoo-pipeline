"""Two windows, one label file (second verification round, 2026-10-12).

EXPORT ETIQUETTE.xlsx is one path that every « Préparer » rewrites in place, and « Étiquettes du jour » may be
open twice (a second tab, the desktop icon clicked again, the page on another PC). Each window keeps to its own
labels: step 3 prints the file its page previewed (by its click's dated copy, named to the second now, so two
clicks never share one), a carrier run writes only into the round it started in, two prints at once reach the
Zebra once, a historique copy that fails never stops the click before its orders are noted, and step 1 says so
when the shop could not tell which « déjà faites » still lack their carrier label.
"""

import errno
import json
import shutil
import threading
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient      # noqa: E402

from cbdoo import api, transporteur            # noqa: E402
from cbdoo.poste import button                 # noqa: E402

HEADER_ETQ = ["Emplacement", "Produit report", "Quantité", "Batch", "Catégorie de produit", "VT",
              "Catégorie de produit", "Nom produit", "Poids", "DDM"]
ACTIF = [f"A{n:02d}" for n in range(1, 41)]
TOUR1 = {"459001": ("SEED WEED", 10), "459002": ("SUPREME 50%", 2), "459003": ("LE ROYAL", 4)}
TOUR2 = {"459004": ("WEDDING CAKE", 20), "459005": ("AMNESIA", 1)}
EXPORT1, EXPORT2 = "orders-2026-10-13-07-05-00.xlsx", "orders-2026-10-13-09-30-00.xlsx"


class Boutique:
    """The carrier plugin: every order books once; `pendant` runs while the carrier books an order."""

    def __init__(self):
        self.booked, self.timeout, self.pendant = set(), 90.0, None

    def etat(self, orders):
        return {o: {"carrier": "gls", "booked": o in self.booked, "tracking": ""} for o in orders}

    def etiquette(self, o, creer=False):
        if self.pendant:
            self.pendant(o)
        nouvelle = o not in self.booked
        self.booked.add(o)
        return {"pdf": b"%PDF-" + o.encode(), "transporteur": "gls", "suivi": f"XT{o}", "nouvelle": nouvelle}


@pytest.fixture
def poste(tmp_path, monkeypatch):
    """Version A with a fake sheet (each paste fills bins from the first one), fake exports in Downloads, a fake
    Zebra, EXPÉDITION printer and carrier plugin; the memo, the round and the label files in tmp_path."""
    st = {"exports": {}, "courant": "", "produits": {}, "zebra": [], "feuille": [],
          "out": tmp_path / "out", "tmp": tmp_path}

    def exporter(nom, produits):   # a new WooCommerce export lands in Downloads
        (tmp_path / "dl").mkdir(exist_ok=True)
        (tmp_path / "dl" / nom).write_bytes(b"x" * (100 + len(st["exports"])))
        st["exports"][nom] = sorted(produits)
        st["produits"].update(produits)
        st["courant"] = nom

    class Sheet:
        titles = list(button.TABS.values())

        def get(self, tab, cells):
            return [[b] for b in ACTIF]

        def get_many(self, ranges):
            return [self.get(*r) for r in ranges]

    def run(sheet, todo, first, suffixes=None):
        orders = sorted(button.orders_in(todo))
        i = ACTIF.index(first)
        bins = {o: ACTIF[i + k] for k, o in enumerate(orders)}
        st["feuille"] = sorted(bins.items(), key=lambda x: ACTIF.index(x[1]))   # what the sheet holds now
        labels = [[bins[o], f"{st['produits'][o][0]} - {st['produits'][o][1]} grammes", "1", "4400", "Fleur", "1",
                   "CBD", st["produits"][o][0], str(st["produits"][o][1]), ""] for o in orders]
        return {"orders": set(orders), "header": HEADER_ETQ, "labels": labels, "warnings": [], "bins": bins,
                "active": list(ACTIF)}

    cfg = {"downloads": str(tmp_path / "dl"), "etiquettes_dir": str(st["out"])}
    monkeypatch.setenv("CBDOO_DB", str(tmp_path / "api.db"))
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, cfg, Sheet(), True))
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    monkeypatch.setattr(api, "_boutique", lambda timeout=20.0: None)   # Jay's notes: no shop in a test
    monkeypatch.setattr(button, "find_export", lambda folder: tmp_path / "dl" / st["courant"])
    monkeypatch.setattr(button, "read_export", lambda path: [["Order Number"] + [""] * 43]
                        + [[o] + [""] * 43 for o in st["exports"][Path(path).name]])
    monkeypatch.setattr(button, "run", run)
    monkeypatch.setattr(api, "_stock_equipe", lambda c: ("windows:ZDesigner", (74, 58, 203, "ZebraDesigner")))

    def zebra(c, choix):
        st["zebra"].append([(e["bac"], e["nom"]) for e in choix])
        return {"ok": True, "imprimees": len(choix), "imprimante": "windows:ZDesigner"}
    monkeypatch.setattr(api, "_imprimer_sachets", zebra)
    st["shop"] = Boutique()
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: st["shop"])
    monkeypatch.setattr(api, "_commandes_du_jour", lambda: (cfg, list(st["feuille"])))
    monkeypatch.setattr(api, "_reglages_path", lambda: tmp_path / "transporteur_reglages.json")
    monkeypatch.setattr(transporteur, "imprimante_expedition", lambda voulue="": "ZDesigner EXPÉDITION")
    monkeypatch.setattr(transporteur, "imprimer", lambda nom, pdfs, *a: (len(pdfs), "page du pilote"))
    st["exporter"] = exporter
    with TestClient(api.app) as c:
        yield c, st


def _preparer(c, premier):
    r = c.post("/etiquettes", json={"premier_bac": premier, "page": 2}).json()
    assert r["ok"] is True, r
    return r


def _impressions(st):
    return [ligne.split(";") for ligne in (st["out"] / "impressions.csv").read_text(encoding="utf-8-sig").splitlines()[1:]]


def test_step_3_prints_the_file_its_page_previewed_after_another_window_prepared(poste):
    """Window A previews and prints round 1; window B prepares round 2; A's torn sticker n°2 came out as round 2's
    A05 AMNESIA, A's whole-roll reprint sent round 2's stickers and marked round 2's step 3 as printed."""
    c, st = poste
    st["exporter"](EXPORT1, TOUR1)
    t1 = _preparer(c, "A01")["tournee"]
    a = c.get("/etiquettes/apercu").json()          # window A's step 3
    assert a["copie"] == t1["fichier"] and (st["out"] / "historique" / a["copie"]).exists()
    assert c.post("/etiquettes/imprimer", json={"lignes": None, "copie": a["copie"]}).json()["ok"]
    assert set(c.get("/etiquettes/tournee").json()["tournee"]["etapes"]) == {"3"}

    st["exporter"](EXPORT2, TOUR2)                  # window B: the next export, while A is still on round 1
    t2 = _preparer(c, "A04")["tournee"]
    b = c.get("/etiquettes/apercu").json()
    assert b["copie"] == t2["fichier"] != a["copie"]

    # window A: sticker n°2 (A02 SUPREME 50% 2 g) came out torn, then the whole roll jammed
    assert c.post("/etiquettes/imprimer", json={"lignes": [1], "copie": a["copie"]}).json()["ok"]
    assert st["zebra"][-1] == [("A02", "SUPREME 50%")]
    assert c.post("/etiquettes/imprimer", json={"lignes": None, "copie": a["copie"]}).json()["imprimees"] == 3
    assert st["zebra"][-1] == [("A01", "SEED WEED"), ("A02", "SUPREME 50%"), ("A03", "LE ROYAL")]
    assert c.get("/etiquettes/tournee").json()["tournee"]["etapes"] == {}   # round 2 is not printed by A's reprint

    # window B prints its own round: its step 3
    assert c.post("/etiquettes/imprimer", json={"lignes": None, "copie": b["copie"]}).json()["ok"]
    assert st["zebra"][-1] == [("A04", "WEDDING CAKE"), ("A05", "AMNESIA")]
    assert set(c.get("/etiquettes/tournee").json()["tournee"]["etapes"]) == {"3"}

    # each print on record under its own round's file and orders
    assert [(r[1], r[2], r[3], r[6]) for r in _impressions(st)] == [
        (a["copie"], "A01", "459001", "impression (fichier entier)"),
        (a["copie"], "A02", "459002", "impression (fichier entier)"),
        (a["copie"], "A03", "459003", "impression (fichier entier)"),
        (a["copie"], "A02", "459002", "réimpression (sélection)"),
        (a["copie"], "A01", "459001", "réimpression (fichier entier)"),
        (a["copie"], "A02", "459002", "réimpression (fichier entier)"),
        (a["copie"], "A03", "459003", "réimpression (fichier entier)"),
        (b["copie"], "A04", "459004", "impression (fichier entier)"),
        (b["copie"], "A05", "459005", "impression (fichier entier)")]

    # a preview whose file is neither the current one nor a dated copy any more: nothing printed
    n = len(st["zebra"])
    r = c.post("/etiquettes/imprimer", json={"lignes": [0], "copie": f"{button.LABEL_FILE} du 2026-10-13 0705"}).json()
    assert r["ok"] is False and "changé depuis l'aperçu" in r["problems"][0] and len(st["zebra"]) == n
    # a page opened before this Setup sends no copie: the current file, as before
    assert c.post("/etiquettes/imprimer", json={"lignes": [0]}).json()["ok"]
    assert st["zebra"][-1] == [("A04", "WEDDING CAKE")]


def test_two_prepares_in_the_same_minute_keep_their_own_dated_copy(poste):
    """Round 1 then round 2 in the same minute: one historique name, round 1's copy overwritten, and its order
    459002 found by « Réimprimer une ancienne commande » in a file holding only round 2's stickers."""
    c, st = poste
    st["exporter"](EXPORT1, TOUR1)
    f1 = _preparer(c, "A01")["tournee"]["fichier"]
    st["exporter"](EXPORT2, TOUR2)
    f2 = _preparer(c, "A04")["tournee"]["fichier"]
    assert f1 != f2 and f1 < f2
    assert sorted(p.name for p in (st["out"] / "historique").iterdir()) == [f1, f2]
    # a copy from before this Setup, named to the minute, with its journal lines: still listed and read
    vieux = f"2026-10-09 1334 {button.LABEL_FILE}"
    shutil.copy2(st["out"] / "historique" / f1, st["out"] / "historique" / vieux)
    button.write_journal(st["out"] / "journal.csv", button.journal_rows(
        "2026-10-09 13:34", "orders-2026-10-09-13-34-07.xlsx", ["458757"], {"458757": "B34"}, [], "OK", "fichier écrit"))
    f = c.get("/etiquettes/fichiers").json()["fichiers"]
    assert [(x["nom"], x["export"], x["bacs"]) for x in f] == [
        (f2, EXPORT2, {"A04": "459004", "A05": "459005"}),
        (f1, EXPORT1, {"A01": "459001", "A02": "459002", "A03": "459003"}),
        (vieux, "orders-2026-10-09-13-34-07.xlsx", {"B34": "458757"})]
    assert f[0]["quand"][-5:] == f"{f2[11:13]}:{f2[13:15]}"   # shown to the minute, as before
    ap = c.get("/etiquettes/apercu", params={"fichier": f1}).json()
    assert [(e["bac"], e["nom"], e["commande"]) for e in ap["etiquettes"]] == [
        ("A01", "SEED WEED", "459001"), ("A02", "SUPREME 50%", "459002"), ("A03", "LE ROYAL", "459003")]
    r = c.post("/etiquettes/imprimer", json={"lignes": [1], "fichier": f1}).json()
    assert r["ok"] and st["zebra"][-1] == [("A02", "SUPREME 50%")]


@pytest.mark.parametrize("cause", ["disque plein", "un fichier nommé historique"])
def test_a_historique_copy_that_fails_never_stops_the_click(poste, monkeypatch, capsys, cause):
    """The copy failed between the label file and the memo: HTTP 500, file written, orders not marked, journal
    line lost, and every reclick pasted the live sheet again (6 stickers for 3 orders once printed)."""
    c, st = poste
    st["exporter"](EXPORT1, TOUR1)
    if cause == "disque plein":
        vraie = shutil.copy2

        def pleine(src, dst, *a, **k):   # room to rewrite the 5 KB label file in place, not to add a copy
            if Path(dst).parent.name == "historique":
                Path(dst).write_bytes(b"PK")
                raise OSError(errno.ENOSPC, "There is not enough space on the disk")
            return vraie(src, dst, *a, **k)
        monkeypatch.setattr(shutil, "copy2", pleine)
    else:
        st["out"].mkdir(parents=True)
        (st["out"] / "historique").write_text("pas un dossier", encoding="utf-8")
    r = _preparer(c, "A01")
    assert any("Copie dans « historique » pas faite" in x for x in r["avertissements"])
    memo = json.loads((st["tmp"] / "etiquettes_imprimees.json").read_text(encoding="utf-8"))
    assert sorted(memo["commandes"]) == sorted(TOUR1)
    journal = (st["out"] / "journal.csv").read_text(encoding="utf-8-sig").splitlines()
    assert len(journal) == 1 + 3 and journal[-1].endswith(";fichier écrit")
    assert c.get("/etiquettes/tournee").json()["tournee"]["commandes"] == 3
    assert c.get("/etiquettes/fichiers").json()["fichiers"] == []   # never half a copy offered
    again = c.post("/etiquettes", json={"premier_bac": "A01", "page": 2}).json()
    assert again["ok"] is False and "déjà" in again["problems"][0]   # nothing pasted a second time
    # step 3 prints the written file, by the name its preview gave it, and it is the round's print
    a = c.get("/etiquettes/apercu").json()
    assert a["copie"].startswith(f"{button.LABEL_FILE} du ")
    assert c.post("/etiquettes/imprimer", json={"lignes": None, "copie": a["copie"]}).json()["imprimees"] == 3
    assert set(c.get("/etiquettes/tournee").json()["tournee"]["etapes"]) == {"3"}
    assert "etiquettes : copie dans historique pas faite" in capsys.readouterr().out


def test_a_label_file_that_cannot_be_written_says_so_and_marks_nothing(poste, monkeypatch):
    c, st = poste
    st["exporter"](EXPORT1, TOUR1)

    def plein(*a, **k):
        raise OSError(errno.ENOSPC, "There is not enough space on the disk")
    monkeypatch.setattr(button, "write_label_file", plein)
    r = c.post("/etiquettes", json={"premier_bac": "A01", "page": 2}).json()
    assert r["ok"] is False and "n'a pas pu être écrit" in r["problems"][0] and "recliquez" in r["problems"][0]
    assert not (st["tmp"] / "etiquettes_imprimees.json").exists()   # the same click works once there is room


def test_two_step_3_prints_at_once_reach_the_zebra_once(poste, monkeypatch):
    """Two whole-file prints (two windows, or a reload's « Reprendre » while the job is sent): both reached the
    Zebra, and simultaneous ones were both recorded as a first print."""
    c, st = poste
    st["exporter"](EXPORT1, TOUR1)
    _preparer(c, "A01")
    a = c.get("/etiquettes/apercu").json()
    dedans, lacher, vraie = threading.Event(), threading.Event(), api._imprimer_sachets

    def lente(cfg, choix):   # ~300 stickers take a while to render and spool
        dedans.set()
        lacher.wait(5)
        return vraie(cfg, choix)
    monkeypatch.setattr(api, "_imprimer_sachets", lente)
    premier = {}
    t = threading.Thread(target=lambda: premier.update(
        c.post("/etiquettes/imprimer", json={"lignes": None, "copie": a["copie"]}).json()))
    t.start()
    assert dedans.wait(5)
    second = c.post("/etiquettes/imprimer", json={"lignes": None, "copie": a["copie"]}).json()
    lacher.set()
    t.join(10)
    assert premier["ok"] and second == {"ok": False, "problems": ["Déjà en cours, patientez."]}
    assert len(st["zebra"]) == 1
    # one after the other: the second is on record as a reprint, so the preview shows both times
    assert c.post("/etiquettes/imprimer", json={"lignes": None, "copie": a["copie"]}).json()["ok"]
    assert [r[6] for r in _impressions(st)] == ["impression (fichier entier)"] * 3 + ["réimpression (fichier entier)"] * 3


def test_a_carrier_run_never_writes_into_a_round_prepared_during_it(poste):
    """While window A's run books round 1 (up to 90 s an order), window B prepares round 2: round 2 got round 1's
    orders and « step 5 done », and « Reprendre » then showed its carrier labels done with none booked."""
    c, st = poste
    st["exporter"](EXPORT1, TOUR1)
    t1 = _preparer(c, "A01")["tournee"]

    def ailleurs(o):   # window B clicks « Préparer » on the next export while the carrier books 459002
        if o == "459002" and len(st["exports"]) == 1:
            st["exporter"](EXPORT2, TOUR2)
            assert api.etiquettes(body=api.EtiquettesIn(premier_bac="A04", page=2))["ok"]
    st["shop"].pendant = ailleurs
    run = c.post("/transporteur/imprimer", json={"commandes": sorted(TOUR1), "creer": True}).json()
    assert run["ok"] and [f["commande"] for f in run["faites"]] == sorted(TOUR1)
    t = c.get("/etiquettes/tournee").json()["tournee"]
    assert t["id"] != t1["id"] and t["export"] == EXPORT2
    assert t["etapes"] == {} and t["transporteur"] == {} and t["echec5"] is False
    # round 2's own run is its own
    st["shop"].pendant = None
    assert c.post("/transporteur/imprimer", json={"commandes": sorted(TOUR2), "creer": True}).json()["ok"]
    t = c.get("/etiquettes/tournee").json()["tournee"]
    assert set(t["etapes"]) == {"5"} and set(t["transporteur"]) == set(TOUR2)


def test_step_1_says_when_the_shop_could_not_check_the_carrier_labels(poste, monkeypatch, capsys):
    """458921/458883 (12 Oct): a refused order skipped as « déjà faite » with nothing on screen. Tonight's warning
    vanished without a word whenever the plugin took over 5 s, answered 503 or hung."""
    c, st = poste
    st["exporter"](EXPORT1, TOUR1)
    assert c.get("/etiquettes/export").json()["transporteur_non_verifie"] == ""   # nothing done before: nothing asked
    _preparer(c, "A01")
    st["exporter"](EXPORT2, {**TOUR1, **TOUR2})   # the next export still holds round 1's orders
    info = c.get("/etiquettes/export").json()
    assert info["transporteur_non_verifie"] == ""
    assert {x["commande"] for x in info["deja_liste"] if x.get("sans_etiquette")} == set(TOUR1)

    def pendue(orders):
        raise TimeoutError("timed out")
    st["shop"].etat = pendue
    info = c.get("/etiquettes/export").json()
    assert info["ok"] and [x["commande"] for x in info["deja_liste"]] == sorted(TOUR1)
    assert not any("sans_etiquette" in x for x in info["deja_liste"])   # nothing invented
    assert "La boutique n'a pas répondu (timed out)" in info["transporteur_non_verifie"]
    assert "étape « Transporteur »" in info["transporteur_non_verifie"]
    assert "pas vérifiées (TimeoutError: timed out)" in capsys.readouterr().out
    st["shop"].etat = lambda orders: None   # a 200 that is not the plugin's answer: said the same way
    assert c.get("/etiquettes/export").json()["transporteur_non_verifie"]
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: None)   # carrier labels off: never asked, nothing said
    assert c.get("/etiquettes/export").json()["transporteur_non_verifie"] == ""
