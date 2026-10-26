"""Le contrôle des colis (Catherine), contre le dessin de Lukas
html/controle-des-colis-checklist-7.html.

Même décor que test_poste.py : la feuille est un dict, l'horloge un nombre, la photo 3 octets.
"""

import json

import pytest

from cbdoo import db
from cbdoo.poste import ERREUR, OK, Poste, _etapes

JPEG = bytes((0xFF, 0xD8, 0xFF))


class Clock:
    def __init__(self, t=1_789_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def order(e1, e4, lignes, e2="GLS", client=""):
    return {"e1": e1, "e2": e2, "e4": e4, "lignes": [[n, v, False] for n, v in lignes], "client": client}


@pytest.fixture
def setup(tmp_path):
    clock = Clock()
    sheet = {"orders": [order("453615", "A11", [("SEED WEED", "10 g"), ("SEED WEED", "10 g")], client="Marie Curie"),
                        order("453614", "A12", [("OLIVETTE AMNESIA", "6 g")], e2="Chronopost")]}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos",
              source=lambda: sheet["orders"], now=clock)
    p.charger()
    return p, clock, sheet


def emballer(p, bac):
    """Un colis complet au poste : scan, cases, photo, valider."""
    p.scan(bac)
    for i in range(len(p.etat()["commande"]["lignes"])):
        p.coche(i)
    p.pedale(JPEG)
    return p.valider()


def test_le_nom_du_client_pour_la_recherche(setup):
    """« Réimprimer une ancienne commande » shows the customer beside the bin (Saad, 2026-10-08)."""
    p, *_ = setup
    assert p.client("453615") == "Marie Curie" and p.client("453614") == "" and p.client("999999") == ""


def test_rien_a_controler_au_depart(setup):
    p, *_ = setup
    e = p.controle_etat()
    assert e["attente"] == 0 and e["colis"] is None and e["journal"] == []


def test_un_colis_valide_arrive_chez_elle_avec_sa_photo(setup):
    p, *_ = setup
    emballer(p, "A11")
    e = p.controle_etat()
    assert e["attente"] == 1
    assert e["colis"]["e1"] == "453615" and e["colis"]["e2"] == "GLS"
    assert e["colis"]["photo"].startswith("/photos/")
    # la commande, le transporteur, le nombre de sachets, puis un pas par produit, le total une fois
    assert [s["q"] for s in e["colis"]["etapes"]] == [
        "Commande 453615 Marie Curie ?", "Transporteur GLS ?", "2 produit(s) sur la photo ?",
        "2 × SEED WEED 10 g"]   # the name too: a blurred label still shows it (Michal)
    assert e["colis"]["etapes"][3]["n"] == "" and e["colis"]["etapes"][3]["i"] == [0, 1]
    assert e["colis"]["sav"] == []              # no shop on this bench: nothing from Jay


def test_sa_reponse_ne_compte_que_sur_le_colis_qu_elle_a_parcouru(setup):
    """Un clic en route quand le colis de tête change (un colis de test supprimé) : « Erreur » sans
    son panneau rouge, ou « Valider » avant le récapitulatif, ne marquent rien (revue 2026-10-04)."""
    p, *_ = setup
    emballer(p, "A11")
    p.ctrl_repondre(ERREUR)
    p.ctrl_repondre(OK)
    assert p._row("453615")["e8"] is None and p.controle_etat()["colis"]["e1"] == "453615"


def test_elle_coche_jusqu_au_bout_puis_valide(setup):
    p, *_ = setup
    emballer(p, "A11")
    for _ in range(4):
        p.ctrl_cocher()
    assert p.controle_etat()["etape"] == 4      # au récapitulatif, pas encore validé
    assert p._row("453615")["e8"] is None
    p.ctrl_cocher()                              # un clic de trop ne dépasse pas la fin
    assert p.controle_etat()["etape"] == 4

    e = p.ctrl_repondre(OK)
    assert p._row("453615")["e8"] == OK
    assert e["attente"] == 0 and e["colis"] is None
    assert [j["r"] for j in e["journal"]] == [OK]


def test_une_erreur_sur_un_produit_renvoie_le_colis_au_poste(setup):
    p, *_ = setup
    emballer(p, "A11")
    p.ctrl_cocher(); p.ctrl_cocher(); p.ctrl_cocher()   # arrêtée sur le 1er produit
    e = p.ctrl_erreur()
    assert e["erreur"] and e["sel"] == [0]              # le produit en cours est pré-coché
    p.ctrl_note("sachet abîmé")
    e = p.ctrl_repondre(ERREUR)

    row = p._row("453615")
    assert row["e8"] == ERREUR and row["e9"] == "SEED WEED 10 g : sachet abîmé"
    assert e["colis"] is None and [x["e1"] for x in e["en_erreur"]] == ["453615"]
    # la bande rouge est sur la tablette
    assert p.etat()["bandes"] == [{"e1": "453615", "e4": "A11", "client": "Marie Curie",
                                   "e9": "SEED WEED 10 g : sachet abîmé"}]


def test_annuler_l_erreur_laisse_la_checklist_ou_elle_etait(setup):
    p, *_ = setup
    emballer(p, "A11")
    p.ctrl_cocher(); p.ctrl_cocher()
    p.ctrl_erreur()
    e = p.ctrl_erreur(False)
    assert not e["erreur"] and e["etape"] == 2 and e["sel"] == []
    assert p._row("453615")["e8"] is None      # rien n'a été écrit


def test_une_erreur_sans_rien_dire_est_refusee_au_recapitulatif(setup):
    p, *_ = setup
    emballer(p, "A11")
    for _ in range(4):
        p.ctrl_cocher()
    p.ctrl_erreur()
    e = p.ctrl_repondre(ERREUR)                # ni produit coché, ni note
    assert p._row("453615")["e8"] is None
    assert e["colis"]["e1"] == "453615"        # le colis est toujours là


def test_le_colis_corrige_repasse_en_premier(setup):
    p, clock, _ = setup
    emballer(p, "A11")
    p.ctrl_cocher(); p.ctrl_cocher(); p.ctrl_cocher()
    p.ctrl_erreur(); p.ctrl_repondre(ERREUR)

    clock.t += 60
    emballer(p, "A12")                          # un autre colis entre dans la file
    assert p.controle_etat()["colis"]["e1"] == "453614"

    clock.t += 60
    e = p.corriger("453615")                    # le préparateur touche la bande
    assert e["mode"] == "correction" and e["commande"]["correction"] is True
    assert e["commande"]["e9"] == "il manque SEED WEED 10 g"
    p.pedale(JPEG)                              # une nouvelle photo, rien d'autre
    e = p.valider()
    assert e["mode"] == "scan"                  # le bac était déjà libéré

    e = p.controle_etat()
    assert e["attente"] == 2
    assert e["colis"]["e1"] == "453615" and e["colis"]["corrige"] is True
    assert p.etat()["bandes"] == []             # la bande a disparu


def test_le_meme_produit_est_une_seule_question_le_cadeau_reste_a_part(tmp_path):
    """Catherine, 2026-10-12: « 5 × NOM » once, not « 1 sur 5 » … « 5 sur 5 ». A gift of the same
    product is its own question; the count stays the bags on the photo; her « Erreur » still picks
    one bag, and two picked of five read « 2 × NOM »."""
    feuilles = ["FEUILLES KING SIZE SLIM CBDOO", "", False]
    lignes = [feuilles] * 5 + [["AMNESIA HAZE", "2 g", True], ["AMNESIA HAZE", "2 g", False]]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(),
              source=lambda: [{"e1": "458779", "e2": "GLS", "e4": "B12", "lignes": lignes}])
    p.charger()
    emballer(p, "B12")
    etapes = p.controle_etat()["colis"]["etapes"]
    assert [s["q"] for s in etapes] == ["Commande 458779 ?", "Transporteur GLS ?", "7 produit(s) sur la photo ?",
                                        "5 × FEUILLES KING SIZE SLIM CBDOO", "🎁 AMNESIA HAZE 2 g", "AMNESIA HAZE 2 g"]
    assert [s["i"] for s in etapes[3:]] == [[0, 1, 2, 3, 4], [5], [6]]
    for _ in range(3):
        p.ctrl_cocher()
    assert p.ctrl_erreur()["sel"] == [0]             # one bag of the five, as before
    p.ctrl_choisir(3)
    p.ctrl_repondre(ERREUR)
    assert p._row("458779")["e9"] == "il manque 2 × FEUILLES KING SIZE SLIM CBDOO"
    # kept by name, not by place (review 2026-10-12: Jay's changes move the lines)
    assert json.loads(p._row("458779")["e9_sel"]) == ["FEUILLES KING SIZE SLIM CBDOO"] * 2


def test_le_colis_corrige_montre_sa_note_et_le_produit_signale(setup):
    """Catherine, 2026-10-12 (M17): a « Corrigé » parcel says what she flagged and tags that product,
    so she checks the correction instead of re-ticking everything blind. Gone once she says OK."""
    p, clock, sheet = setup
    sheet["orders"].append(order("453616", "A13", [("SEED WEED", "10 g"), ("OG KUSH", "5 g")]))
    p.charger()
    emballer(p, "A13")
    for _ in range(4):
        p.ctrl_cocher()                               # stopped on OG KUSH
    p.ctrl_erreur()
    p.ctrl_note("pas sur la photo")
    p.ctrl_repondre(ERREUR)
    assert p.controle_etat()["colis"] is None

    clock.t += 60
    p.corriger("453616")
    p.pedale(JPEG)
    p.valider()
    c = p.controle_etat()["colis"]
    assert c["corrige"] is True and c["e9"] == "OG KUSH 5 g : pas sur la photo"
    tags = [(s["q"], s.get("signale", False), s["n"]) for s in c["etapes"][3:]]
    assert tags == [("SEED WEED 10 g", False, ""), ("OG KUSH 5 g", True, "vous l'aviez signalé")]

    for _ in range(5):
        p.ctrl_cocher()
    p.ctrl_repondre(OK)
    assert p._row("453616")["e9"] == "OG KUSH 5 g : pas sur la photo"   # kept for the 18h recap
    emballer(p, "A11")
    assert p.controle_etat()["colis"]["e9"] == ""     # a first check says nothing of the kind


def test_sa_checklist_repart_de_zero_quand_la_photo_du_colis_change(setup, tmp_path):
    """bench-states#3 (and pages-js#1): her cursor was kept by order only. Validated again while it waited
    at the head of her queue (a retake from the green screen, a correction of Jay's change), the parcel
    kept her answers of the old photo, and « Valider le colis » recorded OK on a photo she never saw."""
    p, *_ = setup
    emballer(p, "A11")
    for _ in range(4):
        p.ctrl_cocher()
    assert p.controle_etat()["etape"] == 4                       # at the recap, photo 1
    p.pedale(JPEG)                                               # the packer retakes it from the green screen
    p.valider()
    e = p.controle_etat()
    assert e["etape"] == 0 and e["colis"]["photo"] == "/photos/453615_2.jpg"
    p.ctrl_repondre(OK)                                          # a click of the old screen: nothing recorded
    assert p._row("453615")["e8"] is None
    for _ in range(3):
        p.ctrl_cocher()
    assert p.ctrl_erreur()["sel"] == [0]                         # her red panel open on a product
    p.pedale(JPEG)
    p.valider()
    e = p.controle_etat()
    assert (e["etape"], e["erreur"], e["sel"]) == (0, False, [])
    for _ in range(4):
        p.ctrl_cocher()
    assert p.ctrl_repondre(OK)["attente"] == 0 and p._row("453615")["e8"] == OK

    # Jay takes a bag out after the packing, she is on the 5th question of 6, the packer corrects it
    site = {"453700": ""}
    q = Poste(db.connect(tmp_path / "jay.db"), tmp_path / "photos_jay", now=Clock(),
              source=lambda: [dict(order("453700", "A20", [("SEED WEED", "10 g"), ("OG KUSH", "5 g"), ("STATIC", "2 g")]),
                                   note="")],
              notes_site=lambda e1s: dict(site))
    q.charger()
    q.relire_notes()
    emballer(q, "A20")
    for _ in range(4):
        q.ctrl_cocher()
    assert q.controle_etat()["etape"] == 4 and len(q.controle_etat()["colis"]["etapes"]) == 6
    site["453700"] = "Retirer 5 g OG KUSH."
    q.relire_notes()
    e = q.corriger("453700")
    q.coche([l["sav"] for l in e["commande"]["lignes"]].index("sortir"))   # taken out of the parcel
    q.pedale(JPEG)
    assert q.valider()["mode"] == "scan"
    e = q.controle_etat()
    assert e["etape"] == 0 and len(e["colis"]["etapes"]) == 5 and e["colis"]["e1"] == "453700"
    q.ctrl_repondre(OK)
    assert q._row("453700")["e8"] is None                        # the new photo's count was never asked


def test_la_correction_ne_touche_ni_les_cases_ni_un_colis_ouvert(setup):
    p, *_ = setup
    emballer(p, "A11")
    p.ctrl_cocher(); p.ctrl_erreur(); p.ctrl_repondre(ERREUR)

    p.scan("A12")                                # un colis est ouvert
    e = p.corriger("453615")
    assert e["flash"]["texte"] == "Terminez le colis en cours"
    assert e["commande"]["e1"] == "453614"       # rien n'a bougé


def test_le_verdict_part_dans_le_journal(setup, tmp_path):
    envoyes = []

    class FauxJournal:
        def noter(self, c):
            envoyes.append(c)

        def statut(self):
            return {"attente": 0, "erreur": None}

    p, *_ = setup
    p.journal = FauxJournal()
    emballer(p, "A11")
    assert envoyes[-1]["controle"] is None       # le poste ne sait pas encore
    p.ctrl_cocher(); p.ctrl_erreur(); p.ctrl_repondre(ERREUR)

    dernier = envoyes[-1]
    assert dernier["ref"] == "453615-expedie"    # la même ligne, mise à jour
    assert dernier["controle"] == ERREUR
    assert dernier["note_erreur"].startswith("ce n'est pas le bon transporteur")


def test_un_verdict_inconnu_est_refuse(setup):
    p, *_ = setup
    emballer(p, "A11")
    with pytest.raises(Exception):
        p.ctrl_repondre("Peut-être")


def test_fin_de_journee_nomme_ce_qui_reste_puis_previent_catherine(setup):
    """Michal, 2026-10-12 (M20): the team taps « Fin de journée » after the last parcel and
    Catherine's page says no more parcels are coming. Orders not validated yet are named first."""
    p, clock, _ = setup
    emballer(p, "A11")
    e = p.fin_journee()
    assert e["fin_refus"] == {"restes": [{"e1": "453614", "e4": "A12"}], "corriger": [], "jay": []}
    assert p.controle_etat()["fin_journee"] is None and e["fin_journee"] is None   # nothing stored

    e = p.fin_journee(forcer=True)                   # « Oui, fin de journée »
    assert e["mode"] == "scan"                       # the last green screen goes
    heure = e["fin_journee"]
    assert heure and p.controle_etat()["fin_journee"] == heure
    assert p.rouvrir_journee()["fin_journee"] is None   # « Rouvrir la journée »


def test_la_journee_se_rouvre_seule(setup):
    """A parcel validated after the close (a late one, a correction), or an order the close did not
    know (a late export), reopens the day; the next day starts open whatever was tapped."""
    p, clock, sheet = setup
    emballer(p, "A11")
    p.ctrl_cocher(); p.ctrl_erreur(); p.ctrl_repondre(ERREUR)
    assert p.fin_journee()["fin_refus"]["corriger"] == [{"e1": "453615", "e4": "A11"}]
    assert p.fin_journee(forcer=True)["fin_journee"]

    clock.t += 60
    p.ctrl_cocher()                                  # Catherine answering changes nothing
    assert p.etat()["fin_journee"]
    p.corriger("453615"); p.pedale(JPEG); p.valider()
    assert p.etat()["fin_journee"] is None           # the correction comes back to her

    clock.t += 60
    assert p.fin_journee(forcer=True)["fin_journee"]
    clock.t += 60
    sheet["orders"].append(order("453620", "A20", [("OG KUSH", "5 g")]))
    p.charger()
    assert p.etat()["fin_journee"] is None           # a late export

    assert p.fin_journee(forcer=True)["fin_journee"]
    clock.t += 86400
    assert p.etat()["fin_journee"] is None and p.controle_etat()["fin_journee"] is None


def test_le_poste_dit_quand_catherine_ne_controle_plus(setup):
    """Plan item 14: her page asks every 5 s; silent 10 min while parcels wait for her, the bench says so."""
    p, clock, _ = setup
    clock.t += 15 * 60
    assert p.etat()["catherine"] is None             # nothing waits for her: nothing to say
    emballer(p, "A11")
    assert p.etat()["catherine"] == {"depuis": None, "attente": 1}   # not once since the start
    p.controle_vu()
    assert p.etat()["catherine"] is None
    clock.t += 9 * 60
    assert p.etat()["catherine"] is None
    clock.t += 3 * 60
    assert p.etat()["catherine"] == {"depuis": 12, "attente": 1}
    p.ctrl_cocher()                                  # her red panel open stops her page asking: a click counts
    assert p.etat()["catherine"] is None


def test_un_poste_qui_vient_de_demarrer_attend_dix_minutes(setup):
    p, clock, _ = setup
    emballer(p, "A11")
    assert p.etat()["catherine"] is None             # her page may simply not have asked yet
    clock.t += 10 * 60
    assert p.etat()["catherine"]["depuis"] is None


def test_fin_de_journee_et_veille_par_http(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    clock = Clock()
    api.line = LineService(Config(db_path=str(tmp_path / "api.db"),
                                  photos_dir=str(tmp_path / "photos"), dry_run=True),
                           printer=lambda z: None, motion=FakeGantry())
    api.poste = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos", now=clock,
                      source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")])])
    api.poste.charger()
    # her door: the second server, 127.0.0.1:8001 behind the key (distant.py), the same application
    # with no lifespan of its own (Porte swallows it)
    porte = TestClient(api.app, base_url="http://127.0.0.1:8001")
    with TestClient(api.app) as c:
        assert c.post("/poste/fin_journee", json={}).json()["fin_refus"]["restes"][0]["e4"] == "A11"
        c.post("/poste/scan", json={"code": "A11"})
        c.post("/poste/coche/0")
        c.post("/poste/pedale", content=JPEG, headers={"content-type": "image/jpeg"})
        c.post("/poste/valider")
        clock.t += 11 * 60
        assert c.get("/poste/etat").json()["catherine"] == {"depuis": None, "attente": 1}
        assert c.get("/controle/etat").json()["fin_journee"] is None   # a /controle tab on the workshop LAN
        assert c.get("/poste/etat").json()["catherine"] == {"depuis": None, "attente": 1}, "never counts as hers"
        assert porte.get("/controle/etat").json()["fin_journee"] is None   # her page asks
        assert c.get("/poste/etat").json()["catherine"] is None

        assert c.post("/poste/fin_journee", json={}).json()["fin_journee"]   # nothing left: closed at once
        assert c.get("/controle/etat").json()["fin_journee"]
        assert c.post("/poste/rouvrir").json()["fin_journee"] is None


def test_les_colonnes_du_controle_s_ajoutent_a_une_base_existante(tmp_path):
    """Un poste installé avant le contrôle : la table est déjà là, sans ses colonnes."""
    conn = db.connect(tmp_path / "vieux.db")
    conn.executescript("""
        CREATE TABLE poste_commandes (
            e1 TEXT PRIMARY KEY, e2 TEXT NOT NULL, e4 TEXT NOT NULL, lignes TEXT NOT NULL,
            coches TEXT NOT NULL, lot INTEGER NOT NULL, e7 TEXT, e10 TEXT, e10_jour TEXT);
    """)
    conn.execute("INSERT INTO poste_commandes VALUES ('1','GLS','A11','[]','[]',1,NULL,NULL,NULL)")
    conn.commit()

    p = Poste(conn, tmp_path / "photos", now=Clock())
    colonnes = {r["name"] for r in conn.execute("PRAGMA table_info(poste_commandes)")}
    assert {"e8", "e9", "e8_a", "file_t", "prio", "corrige"} <= colonnes
    assert {"note_site", "sav_coches", "note_emballe"} <= colonnes   # Jay's changes after the export
    assert p.controle_etat()["attente"] == 0     # et la vieille ligne ne gêne pas


def test_sa_liste_suit_les_changements_de_jay_apres_l_export(tmp_path):
    """2026-10-08 : un sachet ajouté par Jay après l'export est une étape « (ajouté par Jay) », un
    sachet retiré n'en est plus une ; ses choix pointent dans cette même liste."""
    commandes = [dict(order("453615", "A11", [("SEED WEED", "10 g"), ("OLIVETTE AMNESIA", "6 g")]), note="")]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes, now=Clock(),
              notes_site=lambda e1s: {"453615": "Retirer 6 g OLIVETTE AMNESIA ; ajouter 4 g WHITE WIDOW V3."})
    p.charger()
    p.relire_notes()
    emballer(p, "A11")
    e = p.controle_etat()["colis"]
    assert [s["q"] for s in e["etapes"]][2:] == ["2 produit(s) sur la photo ?", "SEED WEED 10 g",
                                                 "WHITE WIDOW V3 4 g (ajouté par Jay)"]
    assert [(l["nom"], l["sav"]) for l in e["lignes"]] == [("SEED WEED", None), ("WHITE WIDOW V3", "ajout")]
    # what Jay changed, in the tablet band's words: the bag he removed is off her list, this says why
    assert e["sav"] == ["Retirer 6 g OLIVETTE AMNESIA", "ajouter 4 g WHITE WIDOW V3"]
    for _ in range(4):
        p.ctrl_cocher()                          # arrêtée sur le sachet de Jay
    assert p.ctrl_erreur()["sel"] == [1]
    p.ctrl_repondre(ERREUR)
    assert p._row("453615")["e9"] == "il manque WHITE WIDOW V3 4 g (ajouté par Jay)"


def test_un_sachet_de_jay_reste_une_question_a_part(tmp_path):
    """REPORT 5.11: one question per line, so a bag Jay added after the export stays apart from the
    bought bags of the same product, and the count stays the bags on the photo."""
    commandes = [dict(order("453615", "A11", [("WHITE WIDOW V3", "4 g")] * 2), note="")]
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes, now=Clock(),
              notes_site=lambda e1s: {"453615": "Ajouter 4 g WHITE WIDOW V3."})
    p.charger()
    p.relire_notes()
    emballer(p, "A11")
    etapes = p.controle_etat()["colis"]["etapes"]
    assert [s["q"] for s in etapes][2:] == ["3 produit(s) sur la photo ?", "2 × WHITE WIDOW V3 4 g",
                                            "WHITE WIDOW V3 4 g (ajouté par Jay)"]
    assert [s["i"] for s in etapes[3:]] == [[0, 1], [2]]


def test_le_sachet_de_jay_qu_elle_a_signale_reste_marque_apres_la_correction(tmp_path):
    """Review 2026-10-12: what she picked at « Erreur » is kept by name, never by place. Here she flags
    a bag Jay added after the export, then Jay takes another bag out before the correction is
    validated: the list moves (note_emballe), and the corrected parcel still tags his bag, only his."""
    site = {"453615": "Ajouter 4 g WHITE WIDOW V3."}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(),
              source=lambda: [dict(order("453615", "A11", [("SEED WEED", "10 g"), ("OLIVETTE AMNESIA", "6 g")]),
                                   note="")],
              notes_site=lambda e1s: dict(site))
    p.charger()
    p.relire_notes()
    emballer(p, "A11")
    for _ in range(5):
        p.ctrl_cocher()                          # arrêtée sur le sachet de Jay, le 3e de sa liste
    assert p.ctrl_erreur()["sel"] == [2]
    p.ctrl_note("pas sur la photo")
    p.ctrl_repondre(ERREUR)
    assert p._row("453615")["e9"] == "WHITE WIDOW V3 4 g (ajouté par Jay) : pas sur la photo"
    assert json.loads(p._row("453615")["e9_sel"]) == ["WHITE WIDOW V3 4 g (ajouté par Jay)"]

    site["453615"] = "Ajouter 4 g WHITE WIDOW V3 ; retirer 10 g SEED WEED."   # Jay, before the correction
    p.relire_notes()
    p.corriger("453615")
    for i, fait in enumerate(p.etat()["commande"]["coches"]):
        if not fait:
            p.coche(i)                           # the SEED WEED taken out of the parcel
    p.pedale(JPEG)
    assert p.valider()["mode"] == "scan"
    c = p.controle_etat()["colis"]
    assert c["corrige"] is True and c["e9"] == "WHITE WIDOW V3 4 g (ajouté par Jay) : pas sur la photo"
    # his bag is now the 2nd of her list: a place kept from her « Erreur » would tag nothing
    assert [(s["q"], s.get("signale", False)) for s in c["etapes"][3:]] == [
        ("OLIVETTE AMNESIA 6 g", False), ("WHITE WIDOW V3 4 g (ajouté par Jay)", True)]


def test_fin_de_journee_nomme_les_colis_changes_par_jay_apres_l_emballage(tmp_path):
    """REPORT 5.9: a parcel packed today then changed by Jay reopens in correction (the tablet's icon
    list): « Fin de journée » names it too, before closing."""
    site = {"453615": ""}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(),
              source=lambda: [dict(order("453615", "A11", [("SEED WEED", "10 g")]), note="")],
              notes_site=lambda e1s: dict(site))
    p.charger()
    p.relire_notes()
    emballer(p, "A11")
    p.ctrl_cocher(); p.ctrl_cocher(); p.ctrl_cocher(); p.ctrl_cocher()
    p.ctrl_repondre(OK)
    assert p.fin_journee(forcer=True)["fin_journee"]
    p.rouvrir_journee()
    site["453615"] = "Ajouter 4 g WHITE WIDOW V3."     # écrit après l'emballage
    p.relire_notes()
    assert p.fin_journee()["fin_refus"] == {"restes": [], "corriger": [], "jay": [{"e1": "453615", "e4": "A11"}]}


def test_un_colis_emballe_avant_la_mise_a_jour_garde_la_liste_de_l_export(tmp_path):
    """Revue 2026-10-08 : un colis validé par l'ancienne version (pas de note d'emballage) suivait la
    note du site lue depuis, et Catherine cherchait sur la photo un sachet de Jay jamais mis."""
    site = {"453615": ""}
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", now=Clock(),
              source=lambda: [dict(order("453615", "A11", [("SEED WEED", "10 g")]), note="")],
              notes_site=lambda e1s: dict(site))
    p.charger()
    emballer(p, "A11")
    with p.conn:   # ce que l'ancienne version laisse : ni note d'emballage, ni note du site, ni note de photo
        p.conn.execute("UPDATE poste_commandes SET note_emballe=NULL, note_site=NULL")
        p.conn.execute("UPDATE poste_photos SET note=NULL")
    site["453615"] = "Ajouter 4 g WHITE WIDOW V3."     # écrit après l'emballage
    p.relire_notes()
    e = p.controle_etat()["colis"]
    assert [l["nom"] for l in e["lignes"]] == ["SEED WEED"] and e["etapes"][2]["q"] == "1 produit(s) sur la photo ?"


def test_le_controle_par_http(tmp_path):
    """Les deux écrans sur la même machine : la tablette valide, sa page à elle répond."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from cbdoo import api
    from cbdoo.gantry import FakeGantry
    from cbdoo.service import Config, LineService

    api.line = LineService(Config(db_path=str(tmp_path / "api.db"),
                                  photos_dir=str(tmp_path / "photos"), dry_run=True),
                           printer=lambda z: None, motion=FakeGantry())
    api.poste = Poste(db.connect(tmp_path / "api.db"), tmp_path / "photos",
                      source=lambda: [order("453615", "A11", [("SEED WEED", "10 g")])])
    api.poste.charger()
    with TestClient(api.app) as c:
        v = c.get("/version").json()
        assert v["controle"] is True and "controle.html" in v["pages"]
        assert "/controle/etat" in c.get("/controle").text
        assert c.get("/controle/etat").json()["colis"] is None

        c.post("/poste/scan", json={"code": "A11"})
        c.post("/poste/coche/0")
        c.post("/poste/pedale", content=JPEG, headers={"content-type": "image/jpeg"})
        c.post("/poste/valider")

        e = c.get("/controle/etat").json()
        assert e["attente"] == 1 and e["colis"]["e1"] == "453615" and e["colis"]["e4"] == "A11"   # her bin
        assert c.get(e["colis"]["photo"]).status_code == 200   # elle charge la photo par le réseau

        assert c.post("/controle/cocher").json()["etape"] == 1
        assert c.post("/controle/erreur", params={"ouvrir": "true"}).json()["erreur"] is True
        c.post("/controle/note", json={"note": "carton ouvert"})
        e = c.post("/controle/repondre", json={"verdict": "Erreur"}).json()
        assert e["colis"] is None and len(e["en_erreur"]) == 1

        # la bande rouge, puis la correction, depuis la tablette
        assert c.get("/poste/etat").json()["bandes"][0]["e1"] == "453615"
        assert c.post("/poste/corriger/453615").json()["mode"] == "correction"
        c.post("/poste/pedale", content=JPEG, headers={"content-type": "image/jpeg"})
        assert c.post("/poste/valider").json()["mode"] == "scan"
        assert c.get("/controle/etat").json()["colis"]["corrige"] is True
        assert c.post("/controle/repondre", json={"verdict": "n'importe quoi"}).status_code == 409


def test_un_controle_le_lundi_garde_la_date_du_samedi(setup):
    """2026-10-26 (Michal): Catherine checked Saturday's parcels on Monday, and each verdict re-sent them dated
    Monday, so the journal refiled their photos under Monday's folder and moved them in the daily count. The
    resend keeps the packing date and time; only the « Contrôle » column changes."""
    envoyes = []

    class FauxJournal:
        def noter(self, c):
            envoyes.append(c)

        def statut(self):
            return {"attente": 0, "erreur": None}

    p, clock, _ = setup
    p.journal = FauxJournal()
    emballer(p, "A11")
    emballe = envoyes[-1]
    clock.t += 2 * 86400 + 3600                   # two days and an hour later: the check
    p.ctrl_cocher(); p.ctrl_erreur(); p.ctrl_repondre(ERREUR)
    verdict = envoyes[-1]
    assert verdict["ref"] == emballe["ref"] and verdict["controle"] == ERREUR
    assert (verdict["date"], verdict["heure"]) == (emballe["date"], emballe["heure"])

