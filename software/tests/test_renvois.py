"""Renvois (Lukas through Karol, 2026-11-10): a parcel sent again, recorded by Jay in the CRM and nowhere
else. Bordeaux prepared it from a separate file. « Préparer les étiquettes » now reads the CRM's untreated
renvois, gives each the bin after the export's last one and its bag stickers, and the bench opens it by
its bin like any order. No CRM here: `renvois.lire` is faked.
"""

import json
from datetime import date

import pytest

from cbdoo import db, renvois
from cbdoo.poste import Poste, button

BASE = {button.product_key("WHITE WIDOW V3"): ["4400", "1", "Fleur", "CBD", "WHITE WIDOW V3", ""],
        button.product_key("GELATO"): ["4392", "1", "Résine", "CBD", "GELATO", ""]}
ACTIFS = ["A11", "A12", "A13", "A14"]


def rv(crm_id, lignes=None, **plus):
    return {"id": crm_id, "date_renvoi": "2026-11-10", "commande_numero": "459906", "client": "Marie Durand",
            "transporteur": "Colissimo", "produits": "texte", "cause": "colis perdu", "lignes": lignes, **plus}


def ligne(variete, grammage, quantite=1):
    return {"variete": variete, "grammage": grammage, "quantite": quantite, "libre": False}


def test_a_renvoi_gets_the_next_bin_its_stickers_and_its_bench_parcel():
    r = renvois.preparer(button, [rv(1437, [ligne("GELATO", 3), ligne("White Widow V3", 10, 2)])],
                         set(), ACTIFS, "A12", "A11", lambda: BASE)
    assert r["bins"] == {"RV1437": "A13"}
    # rows shaped as the sheet's own: bin, title, quantity, batch, type 1, VT, type 2, name, weight, DDM
    assert r["labels"] == [["A13.rv", "GELATO - 3 grammes", "1", "4392", "Résine", "1", "CBD", "GELATO", "3", ""],
                           ["A13.rv", "WHITE WIDOW V3 - 10 grammes", "2", "4400", "Fleur", "1", "CBD",
                            "WHITE WIDOW V3", "10", ""]]
    f, = r["fiches"]
    assert (f["e1"], f["e4"], f["e2"], f["client"], f["attendu"], f["note"]) == (
        "RV1437", "A13", "Colissimo", "Marie Durand", 3, "")
    # one line per bag, smallest first, named as the product base names it
    assert f["lignes"] == [["GELATO", "3 g", False], ["WHITE WIDOW V3", "10 g", False], ["WHITE WIDOW V3", "10 g", False]]
    assert r["dits"] == ["Renvoi RV1437 (Marie Durand) : bac A13, 3 étiquettes. "
                         "Étiquette transporteur : pas encore dans le CRM (Jay la dépose sur le renvoi), "
                         "elle sortira au scan du bac."]
    # Jay put the carrier PDF on it already: said so, it comes out at the bin scan
    r = renvois.preparer(button, [rv(1437, [ligne("GELATO", 3)], etiquette=True)], set(), ACTIFS, "A12", "A11",
                         lambda: BASE)
    assert r["dits"][0].endswith("Étiquette transporteur : dans le CRM, elle sort au scan du bac.")


def test_each_renvoi_takes_its_own_bin_and_one_already_prepared_is_left_alone():
    r = renvois.preparer(button, [rv(1, [ligne("GELATO", 3)]), rv(2, [ligne("GELATO", 3)]), rv(3, [ligne("GELATO", 3)]),
                                  rv(2, [ligne("GELATO", 3)])],
                         {"RV1"}, ACTIFS, "A12", "A11", lambda: BASE)
    assert r["bins"] == {"RV2": "A13", "RV3": "A14"}


def test_a_renvoi_with_no_bin_left_waits_for_the_next_export():
    r = renvois.preparer(button, [rv(1, [ligne("GELATO", 3)]), rv(2, [ligne("GELATO", 3)])],
                         set(), ACTIFS, "A13", "A11", lambda: BASE)
    assert r["bins"] == {"RV1": "A14"} and len(r["fiches"]) == 1
    assert any("RV2" in d and "prochain export" in d for d in r["dits"])


def test_an_export_that_took_no_bin_leaves_its_first_bin_to_the_renvois():
    r = renvois.preparer(button, [rv(1, [ligne("GELATO", 3)])], set(), ACTIFS, "", "A12", lambda: BASE)
    assert r["bins"] == {"RV1": "A12"}


def test_a_product_the_base_does_not_know_gets_no_sticker_but_stays_on_the_bench():
    r = renvois.preparer(button, [rv(1, [ligne("INCONNUE", 5), ligne("GELATO", 3)])], set(), ACTIFS, "A12", "A11",
                         lambda: BASE)
    assert [l[7] for l in r["labels"]] == ["GELATO"]
    assert r["fiches"][0]["lignes"] == [["GELATO", "3 g", False], ["INCONNUE", "5 g", False]]
    assert r["fiches"][0]["attendu"] == 2
    assert any("INCONNUE" in d and "produit absent de la base produit" in d and "à la main" in d for d in r["dits"])


def test_a_base_that_cannot_be_read_stops_nothing():
    def illisible():
        raise button.LabelError("onglet introuvable")
    r = renvois.preparer(button, [rv(1, [ligne("GELATO", 3)])], set(), ACTIFS, "A12", "A11", illisible)
    assert r["labels"] == [] and r["bins"] == {"RV1": "A13"} and len(r["fiches"]) == 1
    assert any("base produit est illisible (onglet introuvable)" in d for d in r["dits"])


def test_a_renvoi_typed_as_text_is_listed_as_its_text_with_no_sticker_and_no_count():
    lue = []
    r = renvois.preparer(button, [rv(1438, None, produits="1 grinder +  2g Gelato", client=None)], set(), ACTIFS,
                         "A12", "A11", lambda: lue.append(1) or BASE)
    assert r["labels"] == [] and not lue   # the base is not even read
    f, = r["fiches"]
    assert f["lignes"] == [["1 grinder + 2g Gelato", "", False]] and f["attendu"] is None and f["client"] == ""
    assert r["dits"] == ["Renvoi RV1438, bac A13 : produits saisis en texte dans le CRM (« 1 grinder + 2g Gelato ») : "
                         "pas d'étiquettes, à préparer à la main. Étiquette transporteur : pas encore dans le CRM "
                         "(Jay la dépose sur le renvoi), elle sortira au scan du bac."]


def test_a_broken_line_from_the_crm_is_said_and_the_rest_goes_on():
    r = renvois.preparer(button, [rv(1, [{"variete": "GELATO", "grammage": "3"}, ligne("GELATO", 3)]), {"pas": "un renvoi"}],
                         set(), ACTIFS, "A12", "A11", lambda: BASE)
    assert len(r["labels"]) == 1 and r["fiches"][0]["attendu"] == 1
    assert any("illisible" in d for d in r["dits"])


def test_lines_the_crm_should_never_send_are_said_one_by_one_and_never_printed():
    mauvaises = ["texte", None, {"variete": "GELATO", "grammage": True}, {"variete": "GELATO", "grammage": 3, "quantite": True},
                 {"variete": "GELATO", "grammage": 3, "quantite": 500}, {"variete": "", "grammage": 3}]
    r = renvois.preparer(button, [rv(1, mauvaises + [ligne("GELATO", 3)]), rv(2, [ligne("GELATO", 3)])],
                         set(), ACTIFS, "A12", "A11", lambda: BASE)
    assert [(l[0], l[2], l[8]) for l in r["labels"]] == [("A13.rv", "1", "3"), ("A14.rv", "1", "3")]   # the other renvoi too
    assert sum("illisible" in d for d in r["dits"]) == len(mauvaises)


def test_a_renvoi_with_not_one_readable_line_is_its_text_never_an_empty_parcel():
    r = renvois.preparer(button, [rv(1, [{"variete": "GELATO"}], produits="3 g GELATO")], set(), ACTIFS, "A12", "A11",
                         lambda: BASE)
    f, = r["fiches"]
    assert f["lignes"] == [["3 g GELATO", "", False]] and f["attendu"] is None and r["labels"] == []
    r = renvois.preparer(button, [rv(2, [])], set(), ACTIFS, "A12", "A11", lambda: BASE)
    assert r["fiches"][0]["lignes"] == [["texte", "", False]]


def test_a_bag_qr_of_a_renvoi_fits_the_same_code_as_an_order():
    from cbdoo import zpl
    # 12 bags, CRM number in the thousands: what a busy renvoi looks like for the next years
    assert len(f"{renvois.numero(9999)}-10/12-K7Q") <= zpl.QR_MAX


def test_the_name_is_the_crm_number_and_only_that_is_a_renvoi():
    assert renvois.numero(1437) == renvois.numero("1437") == "RV1437"
    assert renvois.est_renvoi("RV1437")
    assert not any(renvois.est_renvoi(x) for x in ("459906", "RV", "RV-1", "X1", "", None))


def test_the_reading_route_sits_beside_the_export_route_and_the_window_is_bounded(monkeypatch):
    assert renvois.url_renvois("https://crm.test/api/expedition/exports") == "https://crm.test/api/expedition/renvois"
    vus = []

    class Rep:
        def __init__(self, corps): self.corps = corps
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return self.corps

    def ouvrir(req, timeout):
        vus.append((req.full_url, req.get_header("X-crm-secret"), req.get_method()))
        return Rep(json.dumps({"ok": True, "renvois": [{"id": 1}]}).encode())
    monkeypatch.setattr(renvois.urllib.request, "urlopen", ouvrir)
    # set long ago: never further back than the window; set yesterday: from that day
    assert renvois.lire("https://crm.test/api/expedition/exports", "cle", "2026-01-01", date(2026, 11, 10)) == [{"id": 1}]
    renvois.lire("https://crm.test/api/expedition/exports", "cle", "2026-11-09", date(2026, 11, 10))
    assert vus == [("https://crm.test/api/expedition/renvois?depuis=2026-10-27&jusqua=2026-11-10", "cle", "GET"),
                   ("https://crm.test/api/expedition/renvois?depuis=2026-11-09&jusqua=2026-11-10", "cle", "GET")]
    monkeypatch.setattr(renvois.urllib.request, "urlopen", lambda req, timeout: Rep(b'{"ok": false}'))
    with pytest.raises(RuntimeError):
        renvois.lire("https://crm.test/api/expedition/exports", "cle", "2026-11-09", date(2026, 11, 10))


def test_the_bench_file_keeps_only_whole_renvois_and_a_broken_one_reads_as_none(tmp_path):
    p = tmp_path / "renvois_poste.json"
    assert renvois.du_poste(p) == []
    fiches = [{"e1": "RV1", "e2": "GLS", "e4": "A13", "lignes": []}, {"e1": "459906", "e4": "A14"},
              {"e1": "RV2", "e4": ""}, "rien"]
    renvois.noter(p, "2026-11-10 09:00:00", ["459906", "459907"], fiches)
    assert renvois.du_poste(p) == fiches[:1]
    # the sheet still holds one of the click's orders: its renvois are listed; it holds none: another
    # paste (by hand, a version B day), and the renvois leave the reading as that click's orders did
    assert renvois.du_poste(p, {"459907", "460001"}) == fiches[:1]
    assert renvois.du_poste(p, {"460001"}) == [] and renvois.du_poste(p, set()) == []
    p.write_text("{", encoding="utf-8")
    assert renvois.du_poste(p) == []
    p.write_text("[]", encoding="utf-8")
    assert renvois.du_poste(p) == []
    renvois.effacer(p)
    renvois.effacer(p)   # gone already: nothing raised
    assert not p.exists()


# -- the bench: a renvoi opens by its bin, is asked by its name, and says its carrier label is by hand

def test_a_renvoi_opens_at_the_bench_like_an_order(tmp_path):
    fiche = renvois.preparer(button, [rv(1437, [ligne("GELATO", 3, 2)])], set(), ACTIFS, "A12", "A11",
                             lambda: BASE)["fiches"][0]
    commande = {"e1": "459906", "e2": "GLS", "e4": "A11", "lignes": [["SEED WEED", "10 g", False]]}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: [commande, fiche],
              now=lambda: 1_789_000_000.0, au_scan=lambda e1: {"ok": False, "renvoi": True, "pas_faite": True})
    p.charger()
    e = p.scan("A13")
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "RV1437" and e["commande"]["e4"] == "A13"
    assert [l["nom"] for l in e["commande"]["lignes"]] == ["GELATO", "GELATO"]
    p._imprimer_au_scan("RV1437")
    assert p.etat()["flash"]["texte"] == ("RV1437 est un renvoi : son étiquette transporteur n'est pas encore dans le CRM"
                                          " (Jay la dépose sur le renvoi), puis touchez « Réimprimer l'étiquette transporteur »")


def test_a_renvoi_name_typed_on_the_laptop_says_its_bin(tmp_path):
    fiche = {"e1": "RV1437", "e2": "GLS", "e4": "A13", "lignes": [["GELATO", "3 g", False]]}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: [fiche], now=lambda: 1_789_000_000.0)
    p.charger()
    e = p.scan("rv1437")
    assert e["mode"] == "scan" and "A13" in e["flash"]["texte"]


# -- the click, through the API

fastapi = pytest.importorskip("fastapi")
from cbdoo import api   # noqa: E402


class Sheet:
    titles = list(button.TABS.values())


def clic(tmp_path, monkeypatch, cfg, lus):
    if api._renvois_path.__module__ == api.__name__:   # not faked by the test: never the developer's own file
        monkeypatch.setattr(api, "_renvois_path", lambda: tmp_path / "renvois_poste.json")
    r = {"orders": {"459906"}, "labels": [["A11", "SEED WEED - 10 grammes", "1", "4400", "Fleur", "1", "CBD", "SEED WEED",
                                           "10", ""]],
         "bins": {"459906": "A11"}, "active": list(ACTIFS)}
    monkeypatch.setattr(button, "read_products", lambda sheet: BASE)
    monkeypatch.setattr(api, "_noter", lambda texte: None)
    if isinstance(lus, Exception):
        def lire(*a, **k):
            raise lus
    else:
        lire = lambda url, cle, depuis, jour: lus   # noqa: E731
    monkeypatch.setattr(renvois, "lire", lire)
    warnings = []
    return r, api._ajouter_renvois(button, cfg, Sheet(), r, {"RV9"}, "A11", warnings), warnings


CFG = {"crm_url": "https://crm.test/api/expedition/exports", "crm_cle": "cle", "renvois_depuis": "2026-11-10"}


def test_the_click_adds_the_renvois_to_its_labels_bins_and_orders(tmp_path, monkeypatch):
    r, fiches, warnings = clic(tmp_path, monkeypatch, CFG, [rv(1437, [ligne("GELATO", 3)]), rv(9, [ligne("GELATO", 3)])])
    assert r["orders"] == {"459906", "RV1437"} and r["bins"] == {"459906": "A11", "RV1437": "A12"}
    # printed in their category with the day's other stickers (button._sort_bags), not in a pile apart
    assert sorted((l[0], l[7]) for l in r["labels"]) == [("A11", "SEED WEED"), ("A12.rv", "GELATO")]
    assert [f["e1"] for f in fiches] == ["RV1437"]   # RV9 is in the memo: prepared before
    assert warnings == ["Renvoi RV1437 (Marie Durand) : bac A12, 1 étiquette. Étiquette transporteur : pas encore dans le CRM (Jay la dépose sur le renvoi), elle sortira au scan du bac."]
    # the journal and the memo take them as orders: one line each, its stickers counted on its bin
    lignes = button.journal_rows("2026-11-10 09:00:00", "e.xlsx", r["orders"], r["bins"], r["labels"], "OK", "fichier écrit")
    assert [x[2:5] for x in lignes] == [["459906", "A11", 1], ["RV1437", "A12", 1]]
    assert button.last_bin(r["active"], r["bins"].values()) == "A12"   # the next export starts after the renvoi


def test_a_renvoi_the_bench_already_lists_is_not_prepared_again_even_out_of_the_memo(tmp_path, monkeypatch):
    # a click whose memo could not be written: its stickers are printed, the bench has it, the memo does not
    monkeypatch.setattr(api, "_renvois_path", lambda: tmp_path / "renvois_poste.json")
    renvois.noter(tmp_path / "renvois_poste.json", "t", ["459906"], [{"e1": "RV1437", "e4": "A12", "lignes": []}])
    r, fiches, warnings = clic(tmp_path, monkeypatch, CFG, [rv(1437, [ligne("GELATO", 3)]), rv(1500, [ligne("GELATO", 3)])])
    assert [f["e1"] for f in fiches] == ["RV1500"] and r["bins"] == {"459906": "A11", "RV1500": "A12"}


def test_the_feature_is_off_until_the_config_says_from_when(tmp_path, monkeypatch):
    for cfg in ({}, {"crm_url": CFG["crm_url"]}, {"renvois_depuis": "2026-11-10"}):
        r, fiches, warnings = clic(tmp_path, monkeypatch, cfg, AssertionError("the CRM must not be asked"))
        assert fiches is None and warnings == [] and r["orders"] == {"459906"}


def test_a_crm_that_does_not_answer_is_said_and_the_export_goes_on(tmp_path, monkeypatch):
    r, fiches, warnings = clic(tmp_path, monkeypatch, CFG, TimeoutError("timed out"))
    assert fiches == [] and r["orders"] == {"459906"} and len(r["labels"]) == 1
    assert len(warnings) == 1 and warnings[0].startswith("Renvois du CRM pas lus (timed out)")


def test_the_bench_reads_the_sheet_and_then_the_last_clicks_renvois(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "_renvois_path", lambda: tmp_path / "renvois_poste.json")
    assert api._source_poste(None) is None
    source = api._source_poste(lambda: [{"e1": "459906", "e4": "A11"}])
    assert source() == [{"e1": "459906", "e4": "A11"}]
    renvois.noter(tmp_path / "renvois_poste.json", "t", ["459906"],
                  [{"e1": "RV1437", "e2": "colissimo signature", "e4": "A12", "lignes": []}])
    assert [(c["e1"], c.get("e2")) for c in source()] == [("459906", None), ("RV1437", "Colissimo")]
    # another paste in the sheet: that click's renvoi is not listed under it
    autre = api._source_poste(lambda: [{"e1": "460001", "e4": "A12"}])
    assert [c["e1"] for c in autre()] == ["460001"]


def test_a_renvoi_never_asks_the_shop_for_a_note_or_a_carrier_label(monkeypatch):
    appels = []
    monkeypatch.setattr(api, "_boutique", lambda timeout=20.0: type("B", (), {"_get": lambda s, *a, **k: appels.append(a)})())
    with pytest.raises(ValueError):
        api._note_site()("RV1437")
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: pytest.fail("the plugin must not be asked"))
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: {})   # no CRM on this PC: said, nothing printed
    assert api._etiquette_au_scan("RV1437") == {"ok": False, "renvoi": True, "problems": ["CRM pas branché sur ce poste."]}
    assert appels == []


# -- the whole click: POST /etiquettes, then « Annuler »

@pytest.fixture
def station(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from test_tournee import EXPORT, HEADER_ETQ

    class Feuille(Sheet):
        def get(self, tab, cells):
            return [[b] for b in ACTIFS]

        def get_many(self, ranges):
            return [self.get(*r) for r in ranges]

    rows = [["Order Number"] + [""] * 43, ["459906"] + [""] * 43]
    cfg = dict(CFG, downloads=str(tmp_path), etiquettes_dir=str(tmp_path / "out"))
    monkeypatch.setenv("CBDOO_DB", str(tmp_path / "api.db"))
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, cfg, Feuille(), True))
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    monkeypatch.setattr(api, "_boutique", lambda timeout=20.0: None)
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: None)
    monkeypatch.setattr(button, "find_export", lambda folder: tmp_path / EXPORT)
    monkeypatch.setattr(button, "read_export", lambda path: rows)
    monkeypatch.setattr(button, "read_products", lambda sheet: BASE)
    monkeypatch.setattr(button, "run", lambda sheet, todo, first, suffixes=None: {
        "orders": button.orders_in(todo), "header": HEADER_ETQ, "warnings": [], "active": list(ACTIFS),
        "labels": [["A11", "SEED WEED - 10 grammes", "1", "4400", "Fleur", "1", "CBD", "SEED WEED", "10", ""]],
        "bins": {"459906": "A11"}})
    (tmp_path / EXPORT).write_bytes(b"")
    lus = [rv(1437, [ligne("GELATO", 3, 2)])]
    monkeypatch.setattr(renvois, "lire", lambda url, cle, depuis, jour: lus)
    with TestClient(api.app) as c:
        yield c, tmp_path


def test_prepare_notes_the_renvoi_everywhere_an_order_is_noted_and_cancel_takes_it_back(station):
    c, tmp_path = station
    r = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
    assert r["ok"] is True and (r["commandes"], r["etiquettes"], r["premier_bac"], r["dernier_bac"]) == (2, 2, "A11", "A12")
    assert any(a.startswith("Renvoi RV1437 (Marie Durand) : bac A12, 2 étiquettes.") for a in r["avertissements"])
    memo = json.loads((tmp_path / "etiquettes_imprimees.json").read_text(encoding="utf-8"))
    assert set(memo["commandes"]) == {"459906", "RV1437"} and memo["dernier_bac"] == "A12"
    # the bench's file: the parcel it will open on bin A12
    assert [(f["e1"], f["e4"], f["attendu"]) for f in renvois.du_poste(tmp_path / "renvois_poste.json")] == [
        ("RV1437", "A12", 2)]
    journal = (tmp_path / "out" / "journal.csv").read_text(encoding="utf-8-sig")
    assert ";RV1437;A12;1;" in journal   # one sticker row (quantity 2) on its bin
    # the same export clicked again: the renvoi is in the memo, like its order: nothing twice
    assert c.post("/etiquettes", json={"premier_bac": "A13", "page": 2}).json()["ok"] is False

    assert c.post("/etiquettes/annuler", json={"id": r["tournee"]["id"]}).json() == {"ok": True}
    assert renvois.du_poste(tmp_path / "renvois_poste.json") == []
    assert not (tmp_path / "etiquettes_imprimees.json").exists()   # so the next « Préparer » takes it again
    r = c.post("/etiquettes", json={"premier_bac": "A12", "page": 2}).json()
    assert r["ok"] is True and r["dernier_bac"] == "A12"   # the fake sheet still says A11; the renvoi follows it


def test_a_memo_that_cannot_be_written_still_gives_the_bench_the_renvoi(station, monkeypatch):
    c, tmp_path = station

    def plein(*a, **k):
        raise OSError("disque plein")
    monkeypatch.setattr(button, "mark_printed", plein)
    r = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()
    assert r["ok"] is False and "NE PAS recliquer" in r["problems"][0]
    # its stickers are in the file the team prints: the bench opens its bin all the same
    assert [f["e1"] for f in renvois.du_poste(tmp_path / "renvois_poste.json")] == ["RV1437"]


def test_a_click_with_the_feature_off_takes_an_older_clicks_renvois_off_the_bench(station, monkeypatch):
    c, tmp_path = station
    assert c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["ok"] is True
    assert (tmp_path / "renvois_poste.json").exists()
    button_, cfg, feuille, colle = api._etiquettes_setup()
    sans = {k: v for k, v in cfg.items() if k != "renvois_depuis"}
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button_, sans, feuille, colle))
    (tmp_path / "etiquettes_imprimees.json").unlink()   # the same export, as new
    assert c.post("/etiquettes", json={"premier_bac": "A11", "page": 2}).json()["ok"] is True
    assert not (tmp_path / "renvois_poste.json").exists()


# -- the carrier label Jay puts on the renvoi in the CRM, printed by the bench (Lukas, 2026-11-17)

class _Rep:
    def __init__(self, corps):
        self.corps = corps

    def read(self):
        return self.corps

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_the_crm_gives_a_renvois_pdf_or_says_it_is_not_there_yet(monkeypatch):
    import io
    import urllib.error
    vus, reponses = [], []

    def urlopen(req, timeout):
        vus.append((req.full_url, req.get_header("X-crm-secret")))
        r = reponses.pop(0)
        if isinstance(r, Exception):
            raise r
        return _Rep(r)

    monkeypatch.setattr(renvois.urllib.request, "urlopen", urlopen)
    url = "https://crm.example/api/expedition/exports"
    reponses.append(b"%PDF-1.4 colissimo")
    assert renvois.etiquette(url, "k", "RV1437") == b"%PDF-1.4 colissimo"
    assert vus == [("https://crm.example/api/expedition/renvois/1437/etiquette", "k")]
    # the CRM's own 404: Jay has not put it there yet
    nf = lambda corps: urllib.error.HTTPError("u", 404, "nf", {}, io.BytesIO(corps))  # noqa: E731
    reponses.append(nf(b'{"ok": false, "absente": true}'))
    assert renvois.etiquette(url, "k", "RV1437") is None
    # Traefik's 404 while the CRM restarts is no "not there": an error, said, never "Jay has not"
    reponses.append(nf(b"404 page not found"))
    with pytest.raises(RuntimeError, match="HTTP 404"):
        renvois.etiquette(url, "k", "RV1437")
    reponses.append(b"<html>login</html>")
    with pytest.raises(RuntimeError, match="pas rendu un PDF"):
        renvois.etiquette(url, "k", "RV1437")


def _poste_renvoi(monkeypatch, pdf):
    imprime, notes = [], []
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: pytest.fail("the plugin must not be asked"))
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: {"crm_url": "https://crm/api/expedition/exports", "crm_cle": "k"})
    monkeypatch.setattr(api, "_imprimante_poste", lambda: "ZDesigner EXPÉDITION POSTE")
    monkeypatch.setattr(api, "_imprimer_pdf_poste", lambda cfg, nom, p: imprime.append((nom, p)))
    monkeypatch.setattr(api, "_noter_transporteur", lambda cfg, lignes: notes.extend(lignes))
    monkeypatch.setattr(renvois, "etiquette", lambda u, c, e1: pdf(e1) if callable(pdf) else pdf)
    from cbdoo import transporteur
    monkeypatch.setattr(transporteur, "hors_format", lambda p: None)   # a 10 x 15 label
    return imprime, notes


def _pdf(*pages_mm):
    import io
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument.new()
    for w, h in pages_mm:
        doc.new_page(w / 25.4 * 72, h / 25.4 * 72)
    out = io.BytesIO()
    doc.save(out)
    doc.close()
    return out.getvalue()


def test_only_a_10_by_15_label_fits_the_bench_zebra():
    from cbdoo import transporteur
    assert transporteur.hors_format(_pdf((100, 150))) is None
    assert transporteur.hors_format(_pdf((150, 100), (101.6, 152.4))) is None   # turned, and Chronopost's 4 x 6 in
    assert transporteur.hors_format(_pdf((210, 297))) == "page 1 de 210 × 297 mm"   # an A4 from a carrier's site
    assert transporteur.hors_format(_pdf((100, 150), (210, 297))) == "page 2 de 210 × 297 mm"


def test_an_a4_pdf_from_the_crm_is_refused_not_shrunk_onto_the_label(monkeypatch):
    imprime, notes = _poste_renvoi(monkeypatch, b"%PDF-a4")
    from cbdoo import transporteur
    monkeypatch.setattr(transporteur, "hors_format", lambda p: "page 1 de 210 × 297 mm")
    r = api._etiquette_au_scan("RV1437")
    assert r["ok"] is False and r["renvoi"] is True and imprime == []
    assert "pas une étiquette 10 × 15 (page 1 de 210 × 297 mm)" in r["problems"][0] and "Jay" in r["problems"][0]
    assert notes[0][3] == "pas imprimée au scan"


def test_the_tablet_offers_the_reprint_on_a_renvoi_even_without_the_shops_plugin(tmp_path):
    fiche = {"e1": "RV1437", "e2": "Colissimo", "e4": "A13", "lignes": [["GELATO", "3 g", False]]}
    commande = {"e1": "459906", "e2": "GLS", "e4": "A11", "lignes": [["SEED WEED", "10 g", False]]}
    for i, (bac, offert) in enumerate([("A11", False), ("A13", True)]):
        p = Poste(db.connect(tmp_path / f"t{i}.db"), tmp_path / f"ph{i}", source=lambda: [commande, fiche],
                  now=lambda: 1_789_000_000.0, transporteur_actif=False)
        p.charger()
        assert p.scan(bac)["commande"]["transporteur_actif"] is offert, bac


def test_the_bin_scan_prints_the_renvois_pdf_from_the_crm_on_the_bench_zebra(monkeypatch):
    imprime, notes = _poste_renvoi(monkeypatch, b"%PDF-jay")
    assert api._etiquette_au_scan("RV1437") == {"ok": True}
    assert imprime == [("ZDesigner EXPÉDITION POSTE", b"%PDF-jay")]
    assert notes == [("RV1437", "", "renvoi", "imprimée au scan", "", "")]


def test_a_renvoi_without_its_pdf_yet_prints_nothing_and_says_so(monkeypatch):
    imprime, notes = _poste_renvoi(monkeypatch, None)
    assert api._etiquette_au_scan("RV1437") == {"ok": False, "renvoi": True, "pas_faite": True}
    assert imprime == [] and notes == []


def test_a_crm_that_does_not_answer_is_said_and_journaled(monkeypatch):
    def panne(e1):
        raise OSError("timed out")
    imprime, notes = _poste_renvoi(monkeypatch, panne)
    r = api._etiquette_au_scan("RV1437")
    assert r == {"ok": False, "renvoi": True, "problems": ["timed out"]} and imprime == []
    assert notes == [("RV1437", "", "renvoi", "pas imprimée au scan", "", "timed out")]


def test_the_tablet_reprint_on_a_renvoi_prints_jays_pdf_and_never_asks_the_shop(monkeypatch):
    from starlette.requests import Request
    imprime, notes = _poste_renvoi(monkeypatch, b"%PDF-jay")
    req = Request({"type": "http", "headers": [(b"content-type", b"application/json")]})
    assert api._reimprimer_transporteur(req, "RV1437") == {"ok": True}
    assert imprime == [("ZDesigner EXPÉDITION POSTE", b"%PDF-jay")] and notes[0][3] == "réimprimée (tablette)"


def test_a_renvoi_prints_at_its_scan_even_with_the_scan_print_switch_off(tmp_path):
    # with the switch off the shop's labels come out as step 5's pile; a renvoi is in no pile: its scan prints it
    import time as _t
    fiche = {"e1": "RV1437", "e2": "Colissimo", "e4": "A13", "lignes": [["GELATO", "3 g", False]]}
    commande = {"e1": "459906", "e2": "GLS", "e4": "A11", "lignes": [["SEED WEED", "10 g", False]]}
    for i, (bac, attendu) in enumerate([("A11", []), ("A13", ["RV1437"])]):
        demandes = []
        p = Poste(db.connect(tmp_path / f"p{i}.db"), tmp_path / f"photos{i}", source=lambda: [commande, fiche],
                  now=lambda: 1_789_000_000.0, au_scan=lambda e1: demandes.append(e1) or {"ok": True},
                  au_scan_on=lambda: False)
        p.charger()
        assert p.scan(bac)["mode"] == "ouverte"
        for _ in range(50):
            if demandes:
                break
            _t.sleep(0.02)
        assert demandes == attendu, bac


# -- the bench over several readings (the review's untested path): the file and the sheet change under it

def lecteur(tmp_path, feuille):
    """A bench reading the fake sheet `feuille` (a list the test changes) and the renvoi file, as api wires it."""
    fichier = tmp_path / "renvois_poste.json"
    horloge = [1_789_000_000.0]

    def source():
        commandes = [dict(c) for c in feuille]
        return commandes + renvois.du_poste(fichier, {c["e1"] for c in commandes})
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=source, now=lambda: horloge[0])
    return p, fichier, horloge


def cmd(e1, e4):
    return {"e1": e1, "e2": "GLS", "e4": e4, "lignes": [["SEED WEED", "10 g", False]]}


RENVOI = {"e1": "RV1437", "e2": "GLS", "e4": "A12", "lignes": [["GELATO", "3 g", False]], "attendu": 1,
          "titres": [], "note": "", "client": "Marie Durand"}


def test_a_second_export_the_same_day_leaves_the_first_ones_unpacked_renvoi_in_its_bin(tmp_path):
    feuille = [cmd("459906", "A11")]
    p, fichier, _ = lecteur(tmp_path, feuille)
    renvois.noter(fichier, "t1", ["459906"], [RENVOI])
    p.charger()
    # export 2: new orders after the renvoi's bin, and its click found no renvoi (the file is emptied)
    feuille[:] = [cmd("459950", "A13")]
    renvois.noter(fichier, "t2", ["459950"], [])
    p.charger()
    e = p.scan("A12")
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "RV1437"


def test_a_stale_file_never_keeps_a_later_orders_bin(tmp_path):
    feuille = [cmd("459906", "A11")]
    p, fichier, horloge = lecteur(tmp_path, feuille)
    renvois.noter(fichier, "t1", ["459906"], [RENVOI])
    p.charger()
    # days later the file is still there (a hand paste, a version B day: no click replaced it), and the
    # sheet's new paste gives the renvoi's bin to an order
    horloge[0] += 2 * 86400
    feuille[:] = [cmd("460001", "A11"), cmd("460002", "A12")]
    p.charger()
    e = p.scan("A12")
    assert e["mode"] == "ouverte" and e["commande"]["e1"] == "460002"


# -- the printed planning (Karol, 2026-11-12): the pickers work from the paper, and a renvoi was not on it

def test_the_planning_lists_a_renvoi_after_its_postes_orders_as_an_orders_rows():
    from cbdoo.poste import transporteur
    commande = ["GLS", "459906", "A11-1", "1", "A11", "459906", "SEED WEED", "10 grammes"] + [""] * 5
    postes = {"A": [commande]}
    fiche = renvois.preparer(button, [rv(1478, [ligne("GELATO", 3), ligne("White Widow V3", 10, 2)],
                                         transporteur="colissimo point relais")],
                             set(), ACTIFS, "A11", "A11", lambda: BASE)["fiches"][0]
    plan = renvois.au_planning(postes, [fiche], button.LISTING_WIDTH, transporteur)
    assert plan["A"][0] is commande and postes == {"A": [commande]}   # the sheet's rows as they were
    # carrier, name on the first row only, hidden cell, bags counted, bin, name, product, weight as the sheet's
    assert plan["A"][1:] == [["Colissimo", "RV1478", "", "1", "A12", "RV1478", "GELATO", "3 grammes"] + [""] * 5,
                             ["Colissimo", "", "", "2", "A12", "RV1478", "WHITE WIDOW V3", "10 grammes"] + [""] * 5]
    assert all(len(r) == button.LISTING_WIDTH for r in plan["A"])
    # counted as an order on the page: « 2 commande(s) »
    assert "2 commande(s)" in button.listing_html(["Titre", "N°", "", "Q", "Emplacement", "N° order", "Nom", ""],
                                                  plan, "1")


def test_the_planning_gives_a_renvoi_its_own_poste_and_a_text_renvoi_one_row_of_its_text():
    texte = {"e1": "RV1438", "e2": "", "e4": "B01", "lignes": [["1 grinder + 2g Gelato", "", False]], "attendu": None}
    un = {"e1": "RV1500", "e2": "GLS", "e4": "A14", "lignes": [["GELATO", "1 g", False]]}
    plan = renvois.au_planning({"A": [["GLS", "1", "", "1", "A11", "1", "X"]]}, [texte, un], 13)
    assert list(plan) == ["A", "B"]   # the export ended on poste A, the renvoi's bin opens poste B
    assert plan["B"] == [["", "RV1438", "", "1", "B01", "RV1438", "1 grinder + 2g Gelato", ""] + [""] * 5]
    assert plan["A"][1][6:8] == ["GELATO", "1 gramme"]
    # what is no renvoi, or has no bin, is never printed
    assert renvois.au_planning({}, [{"e1": "459906", "e4": "A12", "lignes": [["X", "1 g", False]]},
                                    {"e1": "RV1", "e4": "", "lignes": [["X", "1 g", False]]}, "rien"], 13) == {}


def test_the_planning_route_prints_the_renvois_of_its_click_and_never_another_pastes(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from cbdoo import planning

    entete = ["Titre", "N°", "Réf", "Qté", "Emplacement", "N° order", "Produit"] + [""] * 6
    listing = [entete, ["Total"] + [""] * 12,
               ["Chronopost", "1", "A11-1", "1", "A11", "459906", "SEED WEED", "10 grammes"] + [""] * 5]

    class Feuille:
        titles = [button.LISTING_TAB]

        def get(self, tab, cells):
            return listing

    jobs = []
    monkeypatch.setattr(api, "_renvois_path", lambda: tmp_path / "renvois_poste.json")
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, {"etiquettes_dir": str(tmp_path)}, Feuille(), True))
    monkeypatch.setattr(planning, "imprimante_logistique", lambda voulue="": "Imprimante Logistique")
    monkeypatch.setattr(planning, "imprimer", lambda nom, header, postes, export, rang=0: jobs.append(postes) or 1)
    monkeypatch.setattr(api, "_exports_du_jour", lambda: 1)
    renvois.noter(tmp_path / "renvois_poste.json", "t", ["459906"],
                  [{"e1": "RV1478", "e2": "colissimo point relais", "e4": "A12",
                    "lignes": [["GELATO", "3 g", False], ["GELATO", "3 g", False]]}])
    with TestClient(api.app) as c:
        assert c.post("/listing/imprimer", json={"export": "1"}).json()["ok"] is True
        assert [(r[0], r[3], r[4], r[5], r[6], r[7]) for r in jobs[-1]["A"]] == [
            ("Chronopost", "1", "A11", "459906", "SEED WEED", "10 grammes"),
            ("Colissimo", "2", "A12", "RV1478", "GELATO", "3 grammes")]
        assert "RV1478" in c.get("/listing").text
        # another paste in the sheet (a hand paste, the next day): that click's renvoi is not on its planning
        listing[2] = ["Chronopost", "1", "A11-1", "1", "A11", "460001", "SEED WEED", "10 grammes"] + [""] * 5
        assert c.post("/listing/imprimer", json={"export": "2"}).json()["ok"] is True
        assert [r[5] for r in jobs[-1]["A"]] == ["460001"]
        # a file that cannot be read never stops the planning
        (tmp_path / "renvois_poste.json").write_text("{", encoding="utf-8")
        assert c.post("/listing/imprimer", json={"export": "3"}).json()["ok"] is True


def test_a_renvoi_sticker_prints_its_bin_with_an_r_and_keeps_its_qr():
    # « A01R » on the bag (Lukas through Michal, 2026-11-17); every lookup by bin still reads A13
    from cbdoo import qrcam, zpl
    assert zpl._champ("bac", "A13.rv") == "A13R" and zpl._champ("bac", "A13.nt") == "NT A13"
    assert not button._boite(["A13.rv"]) and button._boite(["A13.BSD"])
    e, = qrcam.poser_qr([{"bac": "A13.rv", "nom": "GELATO", "poids": "3", "batch": "4392"}],
                        lambda b: {"A13": "RV1437"}.get(api._bac_commande(b)))
    assert e["qr"].startswith("CRV1437X1X1") and len(e["qr"]) <= zpl.QR_MAX
