"""Le planning des commandes printed straight to "Imprimante Logistique" (cbdoo/planning.py,
POST /listing/imprimer). The layout is checked with a fake ruler (10 units per character); the
Windows print itself needs a real printer and is not run here."""
from fastapi.testclient import TestClient

from cbdoo import api, planning

HEADER = ["Titre", "N°", "Réf", "Qté", "Emplacement", "N° order", "Produit", "", "", "", "", "", ""]


def mesure(s):
    return 10 * len(s)


def row(bin_, order, produit="AMNESIA 10g"):
    return ["Chronopost", "1", f"{bin_}-1", "1", bin_, order, produit, "", "", "", "", "", ""]


def textes(page):
    return [op[3] for op in page if op[0] == "texte"]


def test_one_page_per_poste_with_its_title_and_every_cell():
    postes = {"A": [row("A11", "453640"), row("A12", "453641")], "B": [row("B11", "453650")]}
    pages = planning.mise_en_page(HEADER, postes, "2", mesure, 2000, 1000, 20)
    assert [p[0][3] for p in pages] == ["Export 2 - Poste A      2 commande(s)      Page 1/1",
                                        "Export 2 - Poste B      1 commande(s)      Page 1/1"]
    assert "453641" in textes(pages[0]) and "453650" in textes(pages[1])
    assert "453650" not in textes(pages[0])


def test_a_long_poste_goes_over_pages_with_the_header_on_each():
    rows = [row(f"A{n}", str(453600 + n)) for n in range(11, 41)]
    pages = planning.mise_en_page(HEADER, {"A": rows}, "3", mesure, 2000, 300, 20)
    assert len(pages) > 1
    assert all("Emplacement" in textes(p) for p in pages)
    orders = [t for p in pages for t in textes(p) if t.isdigit() and len(t) == 6]
    assert orders == [r[5] for r in rows]   # every order once, in order, none split or lost
    for p in pages:
        assert max(op[2] for op in p if op[0] == "texte") < 300
    n = len(pages)   # Lukas, 2026-10-04: « Il faut numéroter les pages »
    assert [p[0][3].rsplit("      ", 1)[1] for p in pages] == [f"Page {k}/{n}" for k in range(1, n + 1)]


def test_each_poste_numbers_its_own_pages_and_the_title_says_which_export_of_the_day():
    rows = [row(f"A{n}", str(453600 + n)) for n in range(11, 41)]
    pages = planning.mise_en_page(HEADER, {"A": rows, "B": [row("B11", "453650")]}, "04/10", mesure,
                                  2000, 300, 20, rang=1)
    titres = [p[0][3] for p in pages]
    assert all(t.startswith("Export 04/10 - 1er export du jour - Poste ") for t in titres)
    assert titres[-1].endswith("Poste B      1 commande(s)      Page 1/1")
    assert titres[0].endswith(f"Page 1/{len(pages) - 1}")
    assert planning.rang_du_jour(2) == "2e export du jour" and planning.rang_du_jour(0) == ""


def test_a_long_name_wraps_instead_of_being_cut():
    long = "WeNeed | SOLERO CREAM EDITION TRES LONGUE - 20 grammes"
    pages = planning.mise_en_page(HEADER, {"A": [row("A11", "1", long)]}, "1", mesure, 700, 1000, 20)
    cols = planning._colonnes(planning.largeurs_naturelles(HEADER, {"A": [row("A11", "1", long)]},
                                                           mesure, 4), 700)
    assert sum(cols) <= 700
    ops = [op for op in pages[0] if op[0] == "texte"]
    bits = [op[3] for op in ops if op[3] in long and len(op[3]) > 1 and op[3] != "1"]
    assert "".join(bits).replace(" ", "") == long.replace(" ", "")
    xs = sorted({op[1] for op in ops})
    for op in ops:   # nothing drawn past the next column's start
        nxt = next((x for x in xs if x > op[1]), 700)
        assert op[1] + mesure(op[3]) <= nxt


def test_looks_like_the_teams_print_bands_per_order_black_quantity_no_unnamed_column():
    header = ["Titre", "N°", "", "Quantité -", "Emplacement", "N° order", "Produit", "", "Quantité"]
    rows = [["Colissimo", "1", "A21-31", "1", "A21", "457883", "GORILLA GLUE", "", "1"],
            ["Colissimo", "", "A21-32", "2", "A21", "457883", "SMALL BUD", "", "2"],
            ["Colissimo", "1", "A22-33", "1", "A22", "457945", "ZUSHI", "", "1"]]
    ops = planning.mise_en_page(header, {"A": rows}, "2", mesure, 2000, 1000, 20)[0]
    assert "A21-31" not in textes(ops)                      # the unnamed column is left out
    fonds = [op for op in ops if op[0] == "fond"]
    ligne = [op[5] for op in fonds if op[1] == 0]           # full-width fills: header, then each row
    assert ligne == [planning.GRIS_ENTETE, planning.GRIS_BANDE, planning.GRIS_BANDE, 0xFFFFFF]
    noirs = [op for op in fonds if op[5] == planning.NOIR]
    assert len(noirs) == 2                                  # both "2" of SMALL BUD, nothing else
    assert [op[3] for op in ops if op[0] == "texte" and op[4] == "blanc"] == ["2", "2"]


def test_narrow_columns_keep_their_width_when_the_table_is_too_wide():
    cols = planning._colonnes([30, 30, 900, 900], 1000)
    assert cols[:2] == [30, 30] and sum(cols) <= 1000
    assert planning._colonnes([100, 300], 800) == [200, 600]   # room to spare: filled in proportion


def test_the_printer_is_found_by_its_name_or_the_config(monkeypatch):
    monkeypatch.setattr(planning.zpl, "windows_printers",
                        lambda: ["ZDesigner ETIQUETTE CBDOO", "Imprimante Logistique", "PDF"])
    assert planning.imprimante_logistique() == "Imprimante Logistique"
    assert planning.imprimante_logistique("HP bureau") == "HP bureau"
    monkeypatch.setattr(planning.zpl, "windows_printers", lambda: ["PDF"])
    assert planning.imprimante_logistique() is None


def test_the_route_prints_the_sheets_listing_and_says_why_when_it_cannot(tmp_path, monkeypatch):
    from cbdoo.poste import button

    listing = [HEADER[:7], ["Total"] + [""] * 12, row("A11", "453640"), row("B11", "453650")]

    class Sheet:
        titles = [button.LISTING_TAB]

        def get(self, tab, cells):
            return listing

    # the labels folder in tmp_path: each planning built is kept there now (2026-10-14), never on this PC's Desktop
    cfg = {"etiquettes_dir": str(tmp_path)}
    jobs = []
    printer = {"nom": "Imprimante Logistique"}
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, cfg, Sheet(), True))
    monkeypatch.setattr(planning, "imprimante_logistique", lambda voulue="": voulue or printer["nom"])

    def imprimer(nom, header, postes, export, rang=0):
        if nom == "en panne":
            raise RuntimeError("file d'attente hors ligne")
        jobs.append((nom, len(header), sorted(postes), export, rang))
        return len(postes)

    monkeypatch.setattr(planning, "imprimer", imprimer)
    monkeypatch.setattr(api, "_exports_du_jour", lambda: 1)
    with TestClient(api.app) as c:
        ok = c.post("/listing/imprimer", json={"export": " 3 "}).json()
        assert ok == {"ok": True, "imprimante": "Imprimante Logistique", "pages": 2, "postes": ["A", "B"]}
        assert jobs[-1] == ("Imprimante Logistique", 13, ["A", "B"], "3", 1)
        assert c.post("/listing/imprimer").json()["ok"] is True
        assert "/" in jobs[-1][3]                      # no number typed: today's date, as /listing
        cfg["planning_imprimante"] = "en panne"
        panne = c.post("/listing/imprimer", json={}).json()
        assert panne["ok"] is False and "hors ligne" in panne["problems"][0]
        del cfg["planning_imprimante"]
        printer["nom"] = None
        absente = c.post("/listing/imprimer", json={}).json()
        assert absente["ok"] is False and "planning_imprimante" in absente["problems"][0]
        listing[2:] = []
        vide = c.post("/listing/imprimer", json={}).json()
        assert vide["ok"] is False and "Aucune commande" in vide["problems"][0]


def test_exports_of_the_day_are_counted_from_the_memo(tmp_path, monkeypatch):
    import json
    from datetime import datetime, timedelta
    today, hier = datetime.now(), datetime.now() - timedelta(days=1)
    memo = tmp_path / "etiquettes_imprimees.json"
    monkeypatch.setattr(api, "_memo_etiquettes", lambda: memo)
    assert api._exports_du_jour() == 0                                 # nothing pasted yet
    memo.write_text(json.dumps({"commandes": {
        "1": f"{hier:%Y-%m-%d} 16:00", "2": f"{today:%Y-%m-%d} 09:10", "3": f"{today:%Y-%m-%d} 09:10",
        "4": f"{today:%Y-%m-%d} 14:05"}, "dernier_bac": "A12"}))
    assert api._exports_du_jour() == 2                                 # two pastes today, yesterday's not counted


def test_the_doypack_offset_defaults_to_3_mm_right_and_the_page_changes_it(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "_reglages_sachets_path", lambda: tmp_path / "etiquettes_reglages.json")
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: {})
    with TestClient(api.app) as c:
        assert c.get("/etiquettes/reglages").json() == {"droite_mm": 3.0, "bas_mm": 0.0, "qr_droite_mm": 0.0}
        assert c.post("/etiquettes/reglages", json={"droite_mm": 11, "bas_mm": 0}).json()["ok"] is False
        assert c.post("/etiquettes/reglages", json={"droite_mm": 2.5, "bas_mm": -0.5}).json()["ok"] is True
        assert c.get("/etiquettes/reglages").json() == {"droite_mm": 2.5, "bas_mm": -0.5, "qr_droite_mm": 0.0}
        # the code alone (2026-11-17): kept when a page sends only the sticker's shift
        assert c.post("/etiquettes/reglages", json={"droite_mm": 2.5, "bas_mm": -0.5, "qr_droite_mm": -1.5}).json()["ok"]
        assert c.post("/etiquettes/reglages", json={"droite_mm": 2.5, "bas_mm": -0.5}).json()["qr_droite_mm"] == -1.5
        assert c.post("/etiquettes/reglages", json={"droite_mm": 2.5, "bas_mm": -0.5, "qr_droite_mm": 12}).json()["ok"] is False
    assert api._decalage_sachets({"etiquettes_decalage_mm": [1, 1]}) == (2.5, -0.5)   # the page wins over the config
