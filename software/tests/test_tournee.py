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


# -- each planning built is kept beside its export's dated copy (Lukas, 2026-10-14: "when the app is closed and
# the PC reboots it was not available anymore"): « Réimprimer une ancienne commande » prints or shows it from that
# file, with no sheet and no internet, and step 4 falls back on it when the sheet cannot be read.

ANCIEN = "2026-10-09 1334 EXPORT ETIQUETTE.xlsx"   # an export from before plannings were kept: none for it
ENTETE = ["Méthode", "N°", "", "Quantité", "Emplacement", "N° commande", "Produit"]
LIGNES = {"A": [button.pad(["GLS", "1", "A11-1", "1", "A11", "453615", "SEED WEED"], button.LISTING_WIDTH),
                button.pad(["GLS", "1", "A12-1", "1", "A12", "453614", "SUPREME 50%"], button.LISTING_WIDTH)]}


def _garde(tmp_path, copie):
    return tmp_path / "out" / "historique" / copie.replace(button.LABEL_FILE, "planning.json")


def _feuilles(monkeypatch):
    """The sheet's planning as read_listing and picking_list give it (13 cells a row: what listing_html
    reads), and planning.imprimer noting each job as it would print: (printer, header, postes, export, rank)."""
    jobs = []

    def imprimer(nom, header, postes, export, rang=0):
        jobs.append((nom, list(header), postes, export, rang))
        return 2
    monkeypatch.setattr(button, "read_listing", lambda sheet: ([ENTETE], {}))
    monkeypatch.setattr(button, "picking_list", lambda r, boxes: json.loads(json.dumps(LIGNES)))
    monkeypatch.setattr(planning, "imprimer", imprimer)
    return jobs


def test_each_planning_built_is_kept_beside_its_export_and_a_print_replaces_it(station, monkeypatch):
    from datetime import datetime
    c, _, _, tmp_path = station
    jobs = _feuilles(monkeypatch)
    assert c.post("/listing/imprimer", json={"export": "3"}).json()["ok"]   # nothing prepared: no export to keep it for
    assert c.get("/listing").status_code == 200
    assert not (tmp_path / "out" / "historique").exists()

    t = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["tournee"]
    (tmp_path / "out" / "historique" / ANCIEN).write_bytes(b"")
    # the screen first: its export has none yet, so it is kept, with the day's date on top
    vue = c.get("/listing")
    assert vue.status_code == 200 and "A12" in vue.text
    kept = json.loads(_garde(tmp_path, t["fichier"]).read_text(encoding="utf-8"))
    assert (kept["fichier"], kept["export"], kept["rang"]) == (t["fichier"], datetime.now().strftime("%d/%m"), 1)
    # the print replaces it: exactly what went to the printer, and the export it belongs to
    assert c.post("/listing/imprimer", json={"export": " 3 "}).json()["ok"]
    kept = json.loads(_garde(tmp_path, t["fichier"]).read_text(encoding="utf-8"))
    assert jobs[-1] == ("Imprimante Logistique", kept["entete"], kept["postes"], "3", kept["rang"])
    assert (kept["fichier"], kept["export"], kept["rang"]) == (t["fichier"], "3", 1)
    assert kept["entete"] == button.pad(ENTETE, button.LISTING_WIDTH) and kept["postes"] == LIGNES
    assert kept["quand"].startswith(f"{datetime.now():%Y-%m-%d} ")
    f = {x["nom"]: x["planning"] for x in c.get("/etiquettes/fichiers").json()["fichiers"]}
    assert f == {t["fichier"]: True, ANCIEN: False}

    # review of 5437ae0: the screen never replaces what was printed (a page left open overnight, a typed number)
    assert c.get("/listing").status_code == 200
    assert json.loads(_garde(tmp_path, t["fichier"]).read_text(encoding="utf-8")) == kept
    # an empty planning never replaces a kept one
    monkeypatch.setattr(button, "picking_list", lambda r, boxes: {})
    assert c.post("/listing/imprimer", json={}).json()["ok"] is False
    assert c.get("/listing").status_code == 200
    assert json.loads(_garde(tmp_path, t["fichier"]).read_text(encoding="utf-8")) == kept
    assert sorted(p.name for p in (tmp_path / "out" / "historique").iterdir()) == sorted(
        [t["fichier"], ANCIEN, _garde(tmp_path, t["fichier"]).name])   # written whole: no .tmp left behind


def test_a_past_exports_planning_prints_and_shows_from_its_file_without_the_sheet(station, monkeypatch):
    c, _, _, tmp_path = station
    jobs = _feuilles(monkeypatch)
    t = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["tournee"]
    (tmp_path / "out" / "historique" / ANCIEN).write_bytes(b"")
    assert c.get("/listing").status_code == 200 and jobs == []   # shown once: kept, and step 4 not done

    # the next export is in the sheet now, and Google cannot be reached: neither is ever read for an old planning
    monkeypatch.setattr(button, "picking_list", lambda r, boxes: {"C": [["C30"]]})
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (_ for _ in ()).throw(button.SansInternet("pas de DNS")))
    url = "/etiquettes/planning/imprimer?fichier=" + t["fichier"]
    r = c.post(url, json={}).json()
    assert r == {"ok": True, "imprimante": "Imprimante Logistique", "pages": 2, "postes": ["A"]}
    hier = _garde(tmp_path, t["fichier"])
    kept = json.loads(hier.read_text(encoding="utf-8"))
    assert jobs == [("Imprimante Logistique", kept["entete"], LIGNES, kept["export"], kept["rang"])]
    assert c.post(url).json()["ok"] and jobs[-1][3] == kept["export"]   # no body: its own number
    assert c.post(url, json={"export": " 7 "}).json()["ok"] and jobs[-1][3] == "7"   # typed on its screen: that one
    assert _sur_disque(tmp_path)["etapes"] == {}   # today's round is not touched by an old planning
    assert json.loads(hier.read_text(encoding="utf-8")) == kept   # a reprint keeps nothing new

    # « Voir le planning »: drawn from the file, and its own button prints that planning, never the sheet's
    vue = c.get("/etiquettes/planning", params={"fichier": t["fichier"]})
    assert vue.status_code == 200 and "A12" in vue.text and "C30" not in vue.text
    assert f'fetch("/etiquettes/planning/imprimer?fichier={t["fichier"].replace(" ", "%20")}"' in vue.text
    assert 'fetch("/listing/imprimer"' not in vue.text

    # same printer lookup and same words as /listing/imprimer
    monkeypatch.setattr(planning, "imprimante_logistique", lambda voulue="": None)
    absente = c.post(url, json={}).json()
    assert absente["ok"] is False and "planning_imprimante" in absente["problems"][0]
    monkeypatch.setattr(planning, "imprimante_logistique", lambda voulue="": "Imprimante Logistique")
    monkeypatch.setattr(planning, "imprimer", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("file d'attente hors ligne")))
    panne = c.post(url, json={}).json()
    assert panne["ok"] is False and panne["problems"] == ["L'imprimante n'a pas pris le travail (file d'attente hors ligne)."]

    # no planning kept: nothing printed, nothing shown; only a dated copy's name reaches a file
    for nom in (ANCIEN, "", "../journal.csv", hier.name, "2026-10-01 0900 EXPORT ETIQUETTE.xlsx"):
        r = c.post("/etiquettes/planning/imprimer", params={"fichier": nom}, json={}).json()
        assert r["ok"] is False and "Pas de planning gardé" in r["problems"][0], nom
        assert c.get("/etiquettes/planning", params={"fichier": nom}).status_code == 404, nom
    hier.write_text("{pas du json", encoding="utf-8")   # unreadable: none either, never a 500
    assert c.post(url, json={}).json()["ok"] is False
    assert c.get("/etiquettes/fichiers").json()["fichiers"][0]["planning"] is True   # the page offers, the station says


@pytest.mark.parametrize("arret", ["sans internet pendant l'attente", "fichier ouvert dans Excel"])
def test_a_prepare_that_stops_after_its_paste_never_files_the_next_export_under_the_last_one(station, monkeypatch,
                                                                                            capsys, arret):
    # review of 5437ae0: button.run pastes the next export into the sheet FIRST, and the click can stop before
    # EXPORT ETIQUETTE.xlsx is written again. The sheet holds export B, the label file and its copy are still A's:
    # B's orders kept under A's name would reprint as A's planning
    c, _, _, tmp_path = station
    jobs = _feuilles(monkeypatch)
    t = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["tournee"]
    assert c.post("/listing/imprimer", json={"export": "3"}).json()["ok"]
    garde = _garde(tmp_path, t["fichier"])
    a = json.loads(garde.read_text(encoding="utf-8"))
    assert a["postes"] == LIGNES

    b = {"C": [button.pad(["GLS", "1", "C30-1", "1", "C30", "999999", "EXPORT B"], button.LISTING_WIDTH)]}

    def run_b(sheet, todo, first, suffixes=None):
        monkeypatch.setattr(button, "picking_list", lambda r, boxes: json.loads(json.dumps(b)))   # pasted
        if arret == "sans internet pendant l'attente":
            raise button.SansInternet("pas de DNS")
        return {"orders": {"999999"}, "header": HEADER_ETQ, "labels": [list(x) for x in LABELS], "warnings": [],
                "bins": {"999999": "C30"}, "active": ["C30", "C31"]}
    monkeypatch.setattr(button, "run", run_b)
    monkeypatch.setattr(button, "write_label_file",
                        lambda *a, **k: (_ for _ in ()).throw(PermissionError("ouvert dans Excel")))
    nouvel = tmp_path / "orders-2026-10-12-09-00-00.xlsx"
    nouvel.write_bytes(b"")
    monkeypatch.setattr(button, "find_export", lambda folder: nouvel)
    monkeypatch.setattr(button, "read_export", lambda path: [["Order Number"] + [""] * 43, ["999999"] + [""] * 43])
    capsys.readouterr()
    assert c.post("/etiquettes", json={"premier_bac": "C30", "page": 2}).json()["ok"] is False
    # round A still on step 4: its screen and its print show what the sheet holds, and A's planning stays A's
    assert c.get("/listing").status_code == 200
    assert c.post("/listing/imprimer", json={"export": "3"}).json()["ok"] and jobs[-1][2] == b
    assert json.loads(garde.read_text(encoding="utf-8")) == a
    assert f"planning : ses commandes ne sont pas celles que journal.csv note pour {t['fichier']}" in capsys.readouterr().out
    assert c.post("/etiquettes/planning/imprimer?fichier=" + t["fichier"], json={}).json()["ok"]
    assert jobs[-1][2] == LIGNES   # the reprint of A: A's orders, never B's


def test_a_planning_that_cannot_be_kept_never_stops_the_print_or_the_view(station, monkeypatch, capsys):
    c, _, _, tmp_path = station
    jobs = _feuilles(monkeypatch)
    t = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["tournee"]
    _garde(tmp_path, t["fichier"]).mkdir()   # os.replace onto a folder fails
    assert c.post("/listing/imprimer", json={}).json()["ok"]
    assert c.get("/listing").status_code == 200
    assert f"planning : planning de {t['fichier']} pas gardé" in capsys.readouterr().out
    assert len(jobs) == 1 and set(_sur_disque(tmp_path)["etapes"]) == {"4"}
    _garde(tmp_path, t["fichier"]).rmdir()
    # an antivirus holds the new file a moment on the laptop: tried again, as the round's file is
    vrai, refus = api.os.replace, []

    def replace(src, dst):
        if str(dst).endswith("planning.json") and len(refus) < 2:
            refus.append(dst)
            raise PermissionError("tenu par l'antivirus")
        vrai(src, dst)
    monkeypatch.setattr(api.os, "replace", replace)
    assert c.post("/listing/imprimer", json={}).json()["ok"]
    assert len(refus) == 2 and json.loads(_garde(tmp_path, t["fichier"]).read_text(encoding="utf-8"))["postes"] == LIGNES
    monkeypatch.setattr(api.os, "replace", vrai)
    # an odd memo: the title says no « 1er export du jour », the screen and the print still work
    memo = tmp_path / "etiquettes_imprimees.json"
    avant = memo.read_bytes()
    memo.write_text("[]", encoding="utf-8")
    assert c.get("/listing").status_code == 200
    assert c.post("/listing/imprimer", json={}).json()["ok"] and jobs[-1][4] == 0
    memo.write_bytes(avant)
    # the click's copy in historique failed: its planning is kept under no other export's name, and it is said
    _garde(tmp_path, t["fichier"]).unlink()
    (tmp_path / "out" / "historique" / t["fichier"]).unlink()
    (tmp_path / "out" / "historique" / ANCIEN).write_bytes(b"")
    capsys.readouterr()
    assert c.post("/listing/imprimer", json={}).json()["ok"]
    assert [p.name for p in (tmp_path / "out" / "historique").iterdir()] == [ANCIEN]
    assert "planning : aucune copie datée ne correspond à EXPORT ETIQUETTE.xlsx, pas gardé" in capsys.readouterr().out


def test_without_internet_step_4_prints_the_planning_kept_for_the_rounds_export(station, monkeypatch):
    c, _, _, tmp_path = station
    jobs = _feuilles(monkeypatch)
    t = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["tournee"]
    assert c.post("/listing/imprimer", json={"export": "12/10"}).json()["ok"]
    # the PC restarted with no DNS (12 Oct): the round is resumed, its step 4 still to print
    (tmp_path / "tournee_du_jour.json").write_text(json.dumps(dict(_sur_disque(tmp_path), etapes={})), encoding="utf-8")
    monkeypatch.setattr(button, "read_listing", lambda sheet: (_ for _ in ()).throw(button.SansInternet("pas de DNS")))
    r = c.post("/listing/imprimer", json={}).json()
    assert r["ok"] is True and r["postes"] == ["A"] and r["pages"] == 2
    assert re.fullmatch(r"Pas d'internet : c'est le planning gardé le \d\d/\d\d à \d\d:\d\d, tel qu'il était\.",
                        r["avertissements"][0]), r["avertissements"]
    assert jobs[-1][2:4] == (LIGNES, "12/10")   # as it was built, its own number
    # the page reopened after the restart fills in today's date by itself: the kept number still; a typed one wins
    assert c.post("/listing/imprimer", json={"export": "14/10"}).json()["ok"] and jobs[-1][3] == "12/10"
    assert c.post("/listing/imprimer", json={"export": "13/10", "tape": True}).json()["ok"] and jobs[-1][3] == "13/10"
    assert set(_sur_disque(tmp_path)["etapes"]) == {"4"}
    # no planning kept for this round's export, or no round today: as before, nothing printed, said as no internet
    _garde(tmp_path, t["fichier"]).unlink()
    for _ in range(2):
        r = c.post("/listing/imprimer", json={}).json()
        assert r["ok"] is False and r["sans_internet"] is True and r["problems"] == ["Planning impossible : pas de DNS"]
        (tmp_path / "tournee_du_jour.json").write_text(json.dumps(dict(_sur_disque(tmp_path), jour="2026-10-11")),
                                                      encoding="utf-8")
    assert len(jobs) == 4   # the online print, then the three kept ones


def test_annuler_puts_the_memo_back_so_the_same_export_prepares_again(station):
    """Lukas, 19 Oct: started at A15 by mistake and could not go back. « Annuler » restores the memo as it was
    before that click, so the same export is new again; refused once carrier labels are under way."""
    c, shop, sortis, tmp_path = station
    memo = tmp_path / "etiquettes_imprimees.json"
    memo.write_text(json.dumps({"commandes": {"1": "2026-10-19 08:00"}, "dernier_bac": "A10", "ecartees": {}}),
                    encoding="utf-8")
    avant = memo.read_text(encoding="utf-8")
    t = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["tournee"]
    assert c.get("/etiquettes/export").json()["deja"] == 2   # marked: a second « Préparer » would be refused
    assert c.post("/etiquettes/annuler", json={"id": "autre"}).json()["ok"] is False   # an older window's round

    assert c.post("/etiquettes/annuler", json={"id": t["id"]}).json() == {"ok": True}
    assert memo.read_text(encoding="utf-8") == avant
    assert c.get("/etiquettes/tournee").json() == {"tournee": None}
    assert not (tmp_path / "out" / "historique" / t["fichier"]).exists()
    assert not (tmp_path / "out" / button.LABEL_FILE).exists()
    assert "annulée" in (tmp_path / "out" / "journal.csv").read_text(encoding="utf-8-sig")
    assert c.get("/etiquettes/export").json()["deja"] == 0
    assert c.post("/etiquettes/annuler", json={"id": t["id"]}).json()["ok"] is False   # once only

    # prepared again, then a carrier run: too late to cancel
    t = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["tournee"]
    assert c.post("/transporteur/imprimer", json={"commandes": ["453615"], "creer": True}).json()["ok"]
    r = c.post("/etiquettes/annuler", json={"id": t["id"]}).json()
    assert r["ok"] is False and "transporteur" in r["problems"][0]
    assert c.get("/etiquettes/export").json()["deja"] == 2


def test_a_prepared_export_and_its_cancel_are_queued_for_the_crm(station, monkeypatch):
    """Karol, 2026-10-20: the CRM's « Commandes » shows each order's bin and the day's export number. The
    click queues them (it never waits for the CRM); « Annuler » queues the cancel of the same id after it."""
    from types import SimpleNamespace
    c, shop, sortis, tmp_path = station
    file = []
    monkeypatch.setattr(api, "_crm_file", [SimpleNamespace(noter=file.append), True])
    deja = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
    t = deja["tournee"]
    assert c.post("/etiquettes", json={"premier_bac": "A13", "page": 2}).json()["ok"] is False   # « déjà » queues nothing
    assert c.post("/etiquettes/annuler", json={"id": t["id"]}).json() == {"ok": True}
    e, a = file
    assert (e["ref"], e["id"], e["type"], e["fichier"]) == (f"export {t['id']}", t["id"], "export", EXPORT)
    assert e["commandes"] == [{"commande": "453614", "bac": "A12"}, {"commande": "453615", "bac": "A11"}]
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d", e["quand"])
    assert (a["ref"], a["id"], a["type"]) == (f"annulation {t['id']}", t["id"], "annulation")


def test_labels_written_but_not_noted_are_still_queued_for_the_crm(station, monkeypatch):
    """Review 2026-10-20: the memo could not be written (« NE PAS recliquer »), but the file is printed and the
    round can be cancelled: the CRM gets that export, or its cancel would name an export it never had."""
    from types import SimpleNamespace
    c, shop, sortis, tmp_path = station
    file = []
    monkeypatch.setattr(api, "_crm_file", [SimpleNamespace(noter=file.append), True])

    def plein(*a, **k):
        raise OSError("disque plein")

    monkeypatch.setattr(button, "mark_printed", plein)
    r = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
    assert r["ok"] is False and "NE PAS recliquer" in r["problems"][0]
    assert [(x["type"], len(x["commandes"])) for x in file] == [("export", 2)]

