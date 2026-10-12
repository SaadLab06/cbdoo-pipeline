"""The day's labels round kept by the station (report 2026-10-12, bug 6).

9 Oct 08:37 and 12 Oct 07:38: the laptop restarted in the middle of a round, and « Étiquettes du jour » came
back on step 1 saying « Cet export est déjà fait »: all progress lived in the page. The station now keeps
today's round beside the memo (tournee_du_jour.json): the export « Préparer » pasted and when, when the
stickers, the planning and the carrier labels printed, and the carrier refusals. GET /etiquettes/tournee
gives it to the page, which offers « Reprendre là où j'en étais ». Only « Préparer » starts a round, an
older export's order (« Réimprimer une ancienne commande ») is never part of it, and yesterday's is ignored.
"""

import json
import re

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient      # noqa: E402

from cbdoo import api, planning, transporteur  # noqa: E402
from cbdoo.poste import button                 # noqa: E402

HEADER_ETQ = ["Emplacement", "Produit report", "Quantité", "Batch", "Catégorie de produit", "VT",
              "Catégorie de produit", "Nom produit", "Poids", "DDM"]
LABELS = [["A11", "SEED WEED - 10 grammes", "1", "4400", "Fleur", "1", "CBD", "SEED WEED", "10", ""],
          ["A12", "SUPREME 50% - 2 grammes", "1", "4392", "Résine", "1", "CBD", "SUPREME 50%", "2", ""]]
EXPORT = "orders-2026-10-12-07-27-49.xlsx"
HEURE = re.compile(r"\d\d:\d\d")


class Boutique:
    """The carrier plugin's door: refused orders say why, a dead one times out, the rest is booked once."""

    def __init__(self):
        self.booked, self.refuse, self.dead, self.timeout = set(), {}, set(), 90.0

    def etat(self, orders):
        return {o: {"carrier": "gls", "booked": o in self.booked, "tracking": f"XT{o}" if o in self.booked else ""}
                for o in orders}

    def etiquette(self, o, creer=False):
        if o in self.dead:
            raise TimeoutError("timed out")
        if o in self.refuse:
            raise transporteur.EtiquetteRefusee(self.refuse[o], 502, "gls")
        if not creer and o not in self.booked:
            raise transporteur.EtiquetteRefusee("no label yet", 404, "not_booked")
        nouvelle = o not in self.booked
        self.booked.add(o)
        return {"pdf": b"%PDF-" + o.encode(), "transporteur": "gls", "suivi": f"XT{o}", "nouvelle": nouvelle}


@pytest.fixture
def station(tmp_path, monkeypatch):
    """Version A with a fake sheet, export and button.run, fake printers and a fake carrier plugin; the
    round, the memo and the label files in tmp_path."""

    class Sheet:
        titles = list(button.TABS.values())

        def get(self, tab, cells):
            return [["A11"], ["A12"], ["A13"]]

        def get_many(self, ranges):
            return [self.get(*r) for r in ranges]

    rows = [["Order Number"] + [""] * 43, ["453615"] + [""] * 43, ["453614"] + [""] * 43]

    def run(sheet, todo, first, suffixes=None):
        return {"orders": button.orders_in(todo), "header": HEADER_ETQ, "labels": [list(x) for x in LABELS],
                "warnings": [], "bins": {"453615": "A11", "453614": "A12"}, "active": ["A11", "A12", "A13"]}

    cfg = {"downloads": str(tmp_path), "etiquettes_dir": str(tmp_path / "out")}
    monkeypatch.setenv("CBDOO_DB", str(tmp_path / "api.db"))
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, cfg, Sheet(), True))
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    monkeypatch.setattr(api, "_boutique", lambda timeout=20.0: None)   # Jay's notes: no shop in a test
    monkeypatch.setattr(button, "find_export", lambda folder: tmp_path / EXPORT)
    monkeypatch.setattr(button, "read_export", lambda path: rows)
    monkeypatch.setattr(button, "run", run)
    (tmp_path / EXPORT).write_bytes(b"")
    sortis = {"zebra": [], "planning": 0}
    monkeypatch.setattr(api, "_stock_equipe", lambda c: ("windows:ZDesigner", (74, 58, 203, "ZebraDesigner")))

    def zebra(c, choix):
        sortis["zebra"].append(len(choix))
        return {"ok": True, "imprimees": len(choix), "imprimante": "windows:ZDesigner"}
    monkeypatch.setattr(api, "_imprimer_sachets", zebra)
    monkeypatch.setattr(button, "read_listing", lambda sheet: ([["Emplacement"]], {}))
    monkeypatch.setattr(button, "picking_list", lambda r, boxes: {"A": [["A11"], ["A12"]]})
    monkeypatch.setattr(planning, "imprimante_logistique", lambda voulue="": "Imprimante Logistique")

    def feuilles(nom, header, postes, export, rang=0):
        sortis["planning"] += 1
        return len(postes)
    monkeypatch.setattr(planning, "imprimer", feuilles)
    shop = Boutique()
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: shop)
    monkeypatch.setattr(api, "_commandes_du_jour", lambda: (cfg, [("453615", "A11"), ("453614", "A12")]))
    monkeypatch.setattr(api, "_reglages_path", lambda: tmp_path / "transporteur_reglages.json")
    monkeypatch.setattr(transporteur, "imprimante_expedition", lambda voulue="": "ZDesigner EXPÉDITION")
    monkeypatch.setattr(transporteur, "imprimer", lambda nom, pdfs, *a: (len(pdfs), "page du pilote"))
    with TestClient(api.app) as c:
        yield c, shop, sortis, tmp_path


def _sur_disque(tmp_path):
    return json.loads((tmp_path / "tournee_du_jour.json").read_text(encoding="utf-8"))


def test_a_prepare_starts_todays_round_and_each_print_writes_its_time(station):
    c, shop, sortis, tmp_path = station
    assert c.get("/etiquettes/tournee").json() == {"tournee": None}   # nothing prepared today yet
    assert c.post("/listing/imprimer", json={}).json()["ok"]          # a planning alone starts no round
    assert not (tmp_path / "tournee_du_jour.json").exists()

    r = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
    assert r["ok"] is True
    t = c.get("/etiquettes/tournee").json()["tournee"]
    assert t == r["tournee"] == _sur_disque(tmp_path)
    # the page's own keys for the export and the file: a resumed page recognises both
    info = c.get("/etiquettes/export").json()
    assert t["cle"] == f"{info['export']}|{info['heure']}" and t["export"] == EXPORT
    assert t["cree"] == c.get("/etiquettes/apercu").json()["cree"]
    assert (t["version"], t["commandes"], t["etiquettes"], t["premier_bac"], t["dernier_bac"]) == ("A", 2, 2, "A11", "A12")
    assert t["etapes"] == {} and t["transporteur"] == {} and t["fini"] == "" and t["non_note"] is False
    assert (tmp_path / "out" / "historique" / t["fichier"]).exists()   # the dated copy « Préparer » wrote

    # step 3 is the whole current file only: a selection or an older file's reprint is not the round's print
    assert c.post("/etiquettes/imprimer", json={"lignes": [1]}).json()["ok"]
    assert c.post("/etiquettes/imprimer", json={"fichier": t["fichier"]}).json()["ok"]
    assert _sur_disque(tmp_path)["etapes"] == {}
    assert c.post("/etiquettes/imprimer", json={}).json()["ok"]
    assert c.post("/listing/imprimer", json={"export": "12/10"}).json()["ok"]
    etapes = _sur_disque(tmp_path)["etapes"]
    assert set(etapes) == {"3", "4"} and all(HEURE.fullmatch(v) for v in etapes.values())

    # the carrier run: a refusal and why, in the words of the page's warning; what printed
    shop.refuse["453615"] = "CURL error: (400) 30312 : Aucune route n'est disponible"
    run = c.post("/transporteur/imprimer", json={"commandes": ["453615", "453614"], "creer": True}).json()
    assert run["ok"] is False and [f["commande"] for f in run["faites"]] == ["453614"]
    t = c.get("/etiquettes/tournee").json()["tournee"]
    c5 = t["transporteur"]
    assert c5["453614"]["tente"] and c5["453614"]["imprimee"] and c5["453614"]["raison"] == ""
    assert c5["453615"]["tente"] and not c5["453615"].get("imprimee")
    assert c5["453615"]["raison"] == run["refusees"][0]["raison"] and "rien de réservé" in c5["453615"]["raison"]
    assert c5["453615"]["doute"] is False and t["echec5"] is True and "5" not in t["etapes"]
    # an older export's order booked from « Réimprimer une ancienne commande »: never part of the round
    vieux = c.post("/transporteur/imprimer", json={"commandes": ["458883"], "creer": True, "hors_export": True}).json()
    assert vieux["ok"] is True and "458883" not in _sur_disque(tmp_path)["transporteur"]
    # fixed on the shop, retried: printed now, its reason gone, step 5 done
    del shop.refuse["453615"]
    assert c.post("/transporteur/imprimer", json={"commandes": ["453615"], "creer": True}).json()["ok"]
    t = _sur_disque(tmp_path)
    assert t["transporteur"]["453615"]["imprimee"] and t["transporteur"]["453615"]["raison"] == ""
    assert HEURE.fullmatch(t["etapes"]["5"])
    # a reprint that fails keeps what the round knew
    assert c.post("/transporteur/imprimer", json={"commandes": ["999"], "creer": False}).json()["ok"] is False
    assert _sur_disque(tmp_path)["transporteur"] == t["transporteur"]
    assert not list(tmp_path.glob("*.tmp"))   # written whole, through os.replace
    assert sortis == {"zebra": [1, 2, 2], "planning": 2}


def test_a_maybe_booked_order_is_held_and_a_timeout_stops_the_run(station):
    c, shop, _, tmp_path = station
    c.post("/etiquettes", json={"premier_bac": "A11", "page": 2})
    shop.dead.add("453615")   # the shop stopped answering at A11: PHP may still be booking it
    run = c.post("/transporteur/imprimer", json={"commandes": ["453615", "453614"], "creer": True}).json()
    assert run["faites"] == [] and "PEUT-ÊTRE" in run["problems"][0]
    c5 = _sur_disque(tmp_path)["transporteur"]
    assert c5["453615"]["doute"] is True and "PEUT-ÊTRE" in c5["453615"]["raison"] and c5["453615"]["t"] > 0
    assert c5["453614"] == {"tente": True}   # never asked: the page says « pas encore créée »


def test_the_round_survives_a_restart_and_is_ignored_the_next_day(station):
    c, _, _, tmp_path = station
    t = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["tournee"]
    c.post("/etiquettes/imprimer", json={})
    t = c.get("/etiquettes/tournee").json()["tournee"]
    # the station started again: a new client, and the module keeps nothing of the round but its lock
    assert not any(isinstance(v, dict) and v.get("id") == t["id"] for v in vars(api).values())
    apres = TestClient(api.app)
    assert apres.get("/etiquettes/tournee").json()["tournee"] == t
    assert apres.post("/listing/imprimer", json={}).json()["ok"]
    assert set(apres.get("/etiquettes/tournee").json()["tournee"]["etapes"]) == {"3", "4"}

    # the next morning: yesterday's round is nothing to resume, and no print adds to it
    hier = dict(_sur_disque(tmp_path), jour="2026-10-11")
    (tmp_path / "tournee_du_jour.json").write_text(json.dumps(hier), encoding="utf-8")
    avant = (tmp_path / "tournee_du_jour.json").read_bytes()
    assert c.get("/etiquettes/tournee").json() == {"tournee": None}
    assert c.post("/listing/imprimer", json={}).json()["ok"]
    assert c.post("/etiquettes/imprimer", json={}).json()["ok"]
    assert c.post("/etiquettes/tournee", json={"id": hier["id"], "fini": True}).json()["tournee"] is None
    assert (tmp_path / "tournee_du_jour.json").read_bytes() == avant
    # an unreadable file is no round either, never a 500
    (tmp_path / "tournee_du_jour.json").write_text("{pas du json", encoding="utf-8")
    assert c.get("/etiquettes/tournee").json() == {"tournee": None}


def test_the_page_closes_only_the_round_it_names(station):
    c, _, _, tmp_path = station
    t = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["tournee"]
    assert c.post("/etiquettes/tournee", json={"id": "2026-10-12 07:00:00", "fini": True}).json()["tournee"]["fini"] == ""
    assert c.post("/etiquettes/tournee", json={"id": t["id"]}).json()["tournee"]["fini"] == ""   # fini not said
    fini = c.post("/etiquettes/tournee", json={"id": t["id"], "fini": True}).json()["tournee"]["fini"]
    assert HEURE.fullmatch(fini) and _sur_disque(tmp_path)["fini"] == fini
    # a newer « Préparer » starts a new round, unfinished
    c.post("/etiquettes", json={"premier_bac": "A11", "page": 2})   # the same export: refused, nothing changes
    assert _sur_disque(tmp_path)["fini"] == fini


def test_version_b_and_an_unnoted_file_are_rounds_too(station, monkeypatch, tmp_path):
    c, _, _, _ = station
    # the file is written but the memo cannot be: « NE PAS recliquer », the page treats it as prepared
    monkeypatch.setattr(button, "mark_printed", lambda *a, **k: (_ for _ in ()).throw(OSError("disque plein")))
    r = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
    assert r["ok"] is False and "NE PAS recliquer" in r["problems"][0]
    assert r["tournee"]["non_note"] is True and c.get("/etiquettes/tournee").json()["tournee"]["non_note"] is True
    # version B: the team's own paste, read only; no export key
    cfg = api._cfg_etiquettes()
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, cfg, None, False))
    monkeypatch.setattr(button, "from_sheet", lambda sheet, suffixes=None: button.run(None, [], ""))
    t = c.post("/etiquettes", json={"premier_bac": "", "page": 2}).json()["tournee"]
    assert (t["version"], t["export"], t["cle"]) == ("B", "", "")
    assert c.get("/etiquettes/tournee").json()["tournee"]["id"] == t["id"]


def test_a_round_that_cannot_be_written_never_fails_a_click(station, monkeypatch, capsys):
    c, _, sortis, tmp_path = station
    dossier = tmp_path / "pas_un_fichier"
    dossier.mkdir()
    monkeypatch.setattr(api, "_tournee_path", lambda: dossier)   # os.replace onto a folder fails
    r = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
    assert r["ok"] is True and r["tournee"]["commandes"] == 2   # the page still gets it, for its own copy
    assert c.post("/etiquettes/imprimer", json={}).json()["ok"]
    assert c.post("/listing/imprimer", json={}).json()["ok"]
    assert c.get("/etiquettes/tournee").json() == {"tournee": None}
    assert "tournee : tournee_du_jour.json pas écrit" in capsys.readouterr().out
    assert sortis["zebra"] == [2] and sortis["planning"] == 1
