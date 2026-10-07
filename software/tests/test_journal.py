"""The parcel journal (cbdoo/journal.py): what the station sends to CBDOO's sheet, and that a dead
network neither stops the packer nor loses a row. No Google: the script is a list."""

import base64

from cbdoo import db
from cbdoo.journal import Journal
from cbdoo.poste import Poste

JPEG = bytes((0xFF, 0xD8, 0xFF))


def station(tmp_path, envoyer):
    orders = [{"e1": "453615", "e2": "GLS", "e4": "A11",
               "lignes": [["SEED WEED", "10 g", False], ["SEED WEED", "10 g", False],
                          ["COOKIE KUSH", "3 g", True]]},
              {"e1": "453614", "e2": "Chronopost", "e4": "A12", "lignes": [["OLIVETTE AMNESIA", "6 g", False]]}]
    conn = db.connect(tmp_path / "p.db")
    j = Journal(conn, tmp_path / "photos", envoyer)
    p = Poste(conn, tmp_path / "photos", source=lambda: orders, now=lambda: 1_789_000_000.0, journal=j)
    p.charger()
    return p, j


def emballer(p, bac, n):
    p.scan(bac)
    for i in range(n):
        p.coche(i)
    p.pedale(JPEG)
    return p.valider()


def test_rows_wait_out_an_outage_then_reach_the_sheet_in_packing_order(tmp_path):
    sent, reseau = [], {"ok": False}

    def envoyer(c):
        if not reseau["ok"]:
            raise OSError("pas de réseau")
        sent.append(c)

    p, j = station(tmp_path, envoyer)
    assert emballer(p, "A11", 3)["mode"] == "vert"        # the packer never waited for Google
    p.scan("A12")
    p.ne_part_pas("Produit manquant")

    assert j.envoyer_tout() == 2 and sent == []           # offline: both kept, nothing lost
    assert p.etat()["journal"] == {"attente": 2, "erreur": "OSError: pas de réseau"}
    reseau["ok"] = True
    assert j.envoyer_tout() == 0 and p.etat()["journal"] == {"attente": 0, "erreur": None}

    a, b = sent
    assert (a["ref"], a["statut"], a["bac"], a["transporteur"]) == ("453615-expedie", "Expédié", "A11", "GLS")
    assert a["produits"] == "2 × SEED WEED 10 g\n1 × 🎁 COOKIE KUSH 3 g" and a["articles"] == 3 and a["cadeau"]
    assert base64.b64decode(a["photo"]) == JPEG and a["photos_prises"] == 1
    assert (b["ref"], b["statut"], b["raison"], b["photo"]) == ("453614-nepart", "Ne part pas", "Produit manquant", None)


def test_a_parcel_validated_again_is_resent_under_the_same_ref(tmp_path):
    sent = []
    p, j = station(tmp_path, sent.append)
    emballer(p, "A11", 3)
    j.envoyer_tout()
    p.pedale(JPEG)                                         # the pedal on the green screen: a new photo
    p.valider()
    assert j.envoyer_tout() == 0
    assert [c["ref"] for c in sent] == ["453615-expedie"] * 2 and sent[1]["photos_prises"] == 2


def test_the_label_photo_goes_to_the_journal_with_its_parcel_photo(tmp_path):
    """2026-10-05: the second camera's still reaches CBDOO's sheet beside the parcel photo, the one
    of the same press; a label camera that failed is said ("pas de photo"), never left blank."""
    sent = []
    p, j = station(tmp_path, sent.append)
    p.scan("A11")
    for i in range(3):
        p.coche(i)
    p.pedale(JPEG, suite_etiquette=True)
    p.pedale_etiquette(JPEG + b"ETQ")
    p.valider()
    j.envoyer_tout()
    c = sent[-1]
    assert base64.b64decode(c["photo"]) == JPEG and base64.b64decode(c["photo_etiquette"]) == JPEG + b"ETQ"
    assert c["etiquette_manque"] is False
    p.pedale(JPEG, suite_etiquette=True)                  # a retake from the green screen
    p.pedale_etiquette(b"", manque="NotReadableError")     # the label camera gave nothing
    p.valider()
    j.envoyer_tout()
    assert sent[-1]["photo_etiquette"] is None and sent[-1]["etiquette_manque"] is True


def test_the_journal_sends_the_light_copies_not_the_4k_originals(tmp_path):
    """2026-10-07: Google refusing for a while made the bench resend two 4K stills every 30 s and
    slowed both screens. Drive gets the ~1600 px copy the tablet shows; the original stays here."""
    sent = []
    p, j = station(tmp_path, sent.append)
    p.scan("A11")
    for i in range(3):
        p.coche(i)
    p.pedale(JPEG + b"4K", JPEG + b"light", suite_etiquette=True)
    p.pedale_etiquette(JPEG + b"ETQ 4K", JPEG + b"ETQ light")
    p.valider()
    j.envoyer_tout()
    c = sent[-1]
    assert base64.b64decode(c["photo"]) == JPEG + b"light"
    assert base64.b64decode(c["photo_etiquette"]) == JPEG + b"ETQ light"
