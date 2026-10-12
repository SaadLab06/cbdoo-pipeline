"""A laptop without internet is a known state, never a bare 500 (report 2026-10-12, bug 4).

12 Oct, 07:41 to 09:31 France: the laptop had no DNS right after a restart. Every Google call raised
socket.gaierror, then httplib2's ServerNotFoundError, then google.auth's TransportError; google_call
mapped none of them, so /etiquettes/export and /transporteur/etat answered 424 bare 500s, the page
showed the paste-by-hand steps and hid the carrier step. These replay that chain through the real
_etiquettes_setup, GoogleSheet and google_call, only the Sheets client faked.
"""

import json
import socket

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient      # noqa: E402

from cbdoo import api                          # noqa: E402
from cbdoo.poste import button                 # noqa: E402

ROBOT = "label-button@cbdoo.iam.gserviceaccount.com"
HEADER = ["Emplacement", "Produit report", "Quantité", "Batch", "Catégorie de produit", "VT",
          "Catégorie de produit", "Nom produit", "Poids", "DDM"]
# one order with Jay's « Ajouter » line: its label needs the product base, read last
EXPORT = [button.pad(["Order Number", "Order Status", "Order Date", "Customer Note"], button.EXPORT_WIDTH),
          button.pad(["453615", "processing", "", "Ajouter 10 g WHITE WIDOW V3."], button.EXPORT_WIDTH)]
ETAT = {button.TABS["active_bins"]: [["A11"], ["A12"]],
        button.TABS["report"]: [HEADER, ["A11", "SEED WEED - 10 grammes", "1", "4400", "Fleur", "1", "CBD",
                                         "SEED WEED", "10", ""]],
        button.TABS["order_bins"]: [["453615", "A11"]],
        button.TABS["paste"]: EXPORT,
        button.PRODUCT_DB_TAB: [["4471", "2", "Fleur", "CBD", "WHITE WIDOW V3", ""]]}


def coupure():
    """The exception every Google call raised that morning (station.log lines 306676-306741)."""
    import httplib2
    from google.auth.exceptions import TransportError

    gai = socket.gaierror(11001, "getaddrinfo failed")
    introuvable = httplib2.ServerNotFoundError("Unable to find the server at oauth2.googleapis.com")
    introuvable.__context__ = gai
    err = TransportError("Unable to find the server at oauth2.googleapis.com")
    err.__cause__ = introuvable
    return err


class ClientCoupe:
    """The Sheets client on a laptop without DNS: whatever it is asked, execute() fails."""

    def __getattr__(self, nom):   # get, values, batchGet, update...
        return lambda *a, **k: self

    def execute(self):
        raise coupure()


class FeuilleQuiCoupe:
    """The sheet answers its tabs; with `coupe`, the network drops when the product base is read
    (Jay's « Ajouter » line needs it), through the real google_call."""
    writable = False   # read as it is: no paste, no wait
    titles = list(button.TABS.values()) + [button.PRODUCT_DB_TAB]

    def __init__(self, coupe=True):
        self.coupe = coupe

    def get_many(self, ranges):
        if self.coupe and any(t == button.PRODUCT_DB_TAB for t, _ in ranges):
            return button.google_call(ClientCoupe(), ROBOT)
        return [ETAT.get(t, []) for t, _ in ranges]

    def get(self, tab, cells):
        return self.get_many([(tab, cells)])[0]


class BoutiqueEspion:
    """The carrier plugin's door: every call noted, so a test sees nothing was asked, nothing booked."""

    def __init__(self):
        self.appels = []

    def etat(self, commandes):
        self.appels.append(("etat", list(commandes)))
        return {}

    def etiquette(self, o, creer=False):
        self.appels.append(("etiquette", o, creer))
        raise AssertionError("a parcel booked without the sheet")


@pytest.fixture
def hors_ligne(tmp_path, monkeypatch):
    """The station as installed tonight (version A, carrier labels on), every Google call failing."""
    from cbdoo.service import Config, LineService

    dossier = tmp_path / "label_button"
    (dossier / "private").mkdir(parents=True)
    (dossier / "private" / "service_account.json").write_text(json.dumps({"client_email": ROBOT}), encoding="utf-8")
    cfg = {"spreadsheet_id": "1AbC", "allow_live_sheet": True, "transporteur": True,
           "downloads": str(tmp_path), "etiquettes_dir": str(tmp_path / "out")}
    config = dossier / "config.json"
    config.write_text(json.dumps(cfg), encoding="utf-8")
    monkeypatch.setenv("CBDOO_FEUILLE", str(config))
    monkeypatch.setenv("CBDOO_DB", str(tmp_path / "api.db"))
    monkeypatch.setattr(api, "line", LineService(Config(db_path=str(tmp_path / "api.db"),
                                                        photos_dir=str(tmp_path / "photos"), dry_run=True)))
    monkeypatch.setattr(button, "sheets_api", lambda credentials: ClientCoupe())
    monkeypatch.setattr(api, "_version_vue", None)
    shop = BoutiqueEspion()
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: shop)
    with TestClient(api.app) as c:
        yield c, shop, config, cfg, tmp_path


def _dit_pas_internet(j, version="A"):
    assert j["ok"] is False and j["sans_internet"] is True, j
    assert j["titre"] == "Le PC n'a pas internet" and j["version"] == version, j
    assert "Wi-Fi" in j["problems"][0] and "« Chercher l'export à nouveau »" in j["problems"][0], j


def test_the_label_page_hears_no_internet_instead_of_a_bare_500(hors_ligne):
    c, *_ = hors_ligne
    r = c.get("/etiquettes/export")
    assert r.status_code == 200
    _dit_pas_internet(r.json())   # A: config.json lets the button paste, no sheet needed to know it


def test_the_carrier_step_stays_on_and_nothing_is_asked_nor_booked(hors_ligne):
    c, shop, *_ = hors_ligne
    r = c.get("/transporteur/etat")
    assert r.status_code == 200 and r.json()["actif"] is True   # the page keeps step 5 and asks again
    _dit_pas_internet(r.json())
    r = c.post("/transporteur/imprimer", json={"commandes": ["458910", "458922"], "creer": True})
    assert r.status_code == 200 and r.json()["rien_reserve"] is True
    _dit_pas_internet(r.json())
    assert shop.appels == []   # the shop was never asked: no parcel paid for blind


def test_a_click_that_loses_google_writes_nothing_and_marks_nothing(hors_ligne, monkeypatch):
    c, _, _, cfg, tmp_path = hors_ligne
    memo = tmp_path / "etiquettes_imprimees.json"
    button.mark_printed(memo, ["458700"], "B10", "2026-10-12 07:36")   # the morning's round, already noted
    avant = memo.read_bytes()
    out = tmp_path / "out"

    # no internet from the start: the sheet cannot even be opened
    r = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2})
    assert r.status_code == 200
    _dit_pas_internet(r.json())
    assert not (out / button.LABEL_FILE).exists() and not (out / "journal.csv").exists()
    assert memo.read_bytes() == avant

    # internet lost in the middle of the click, while the product base is read for Jay's bag (apply_sav):
    # a LabelError there only warns, and the labels would have printed without his bag
    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, cfg, FeuilleQuiCoupe(), True))
    monkeypatch.setattr(button, "find_export", lambda folder: tmp_path / "export.xlsx")
    monkeypatch.setattr(button, "read_export", lambda path: EXPORT)
    (tmp_path / "export.xlsx").write_bytes(b"")
    r = c.post("/etiquettes", json={"premier_bac": "A11", "page": 2})
    _dit_pas_internet(r.json())
    assert not (out / button.LABEL_FILE).exists() and not (out / "historique").exists()
    assert memo.read_bytes() == avant   # the same click works once it is back
    journal = (out / "journal.csv").read_text(encoding="utf-8-sig").splitlines()
    assert len(journal) == 2 and "453615" in journal[1]
    assert "bloqué : Le PC n'arrive pas à joindre Google" in journal[1]


def test_the_planning_and_the_product_base_say_it_too(hors_ligne):
    c, *_ = hors_ligne
    r = c.post("/listing/imprimer", json={"export": "12/10"}).json()
    _dit_pas_internet(r)
    assert r["problems"][0].startswith("Planning impossible : Le PC n'arrive pas")
    listing = c.get("/listing")
    assert listing.status_code == 503 and "Le PC n'arrive pas à joindre Google" in listing.text
    _dit_pas_internet(c.get("/etiquettes/produits").json())
    _dit_pas_internet(c.post("/etiquettes/unique", json={"nom": "BLUE SHERBET", "grammes": "4"}).json())


def test_the_version_is_in_every_answer_even_without_the_sheet(hors_ligne, monkeypatch):
    c, _, config, cfg, _ = hors_ligne
    config.write_text(json.dumps({**cfg, "allow_live_sheet": False}), encoding="utf-8")
    _dit_pas_internet(c.get("/etiquettes/export").json(), version=None)   # unknown: the page never takes it for B
    monkeypatch.setattr(api, "_version_vue", "B")   # what the last good read said
    _dit_pas_internet(c.get("/etiquettes/export").json(), version="B")
    # a LabelError carries it too: a key refused (a clock off) flipped the page to B with no 500 at all
    config.write_text(json.dumps({"allow_live_sheet": True}), encoding="utf-8")
    r = c.get("/etiquettes/export").json()
    assert r["ok"] is False and "pas d'ID de feuille" in r["problems"][0] and r["version"] == "A"
    assert "sans_internet" not in r


def test_a_blip_mid_reading_leaves_the_bench_on_its_last_reading(tmp_path):
    """The bench's 30 s reading: lines, Jay's bag and the packer's ticks stay as last read. Mapped to a
    LabelError, the blip would have given lines without Jay's bag, and new lines reset the ticks."""
    from cbdoo import db
    from cbdoo.poste import Poste, commandes_de_la_feuille

    feuille = FeuilleQuiCoupe(coupe=False)
    p = Poste(db.connect(tmp_path / "p.db"), tmp_path / "photos", source=lambda: commandes_de_la_feuille(feuille))
    p.charger()
    e = p.scan("A11")["commande"]
    assert [(l["nom"], l["var"]) for l in e["lignes"]] == [("SEED WEED", "10 g"), ("WHITE WIDOW V3", "10 g")]
    p.coche(1)   # Jay's bag is in the box
    avant = dict(p._row("453615"))
    feuille.coupe = True
    p.charger()
    apres = dict(p._row("453615"))
    assert (apres["lignes"], apres["coches"]) == (avant["lignes"], avant["coches"])
    assert p.chargement["erreur"].startswith("SansInternet: Le PC n'arrive pas à joindre Google")
    assert p.chargement["a"] is not None   # the last good reading's time stays


def test_the_health_line_says_internet_and_why_the_sheet_was_not_read(monkeypatch):
    from types import SimpleNamespace

    erreur = "TransportError: Unable to find the server at oauth2.googleapis.com"   # the footer's, that morning
    monkeypatch.setattr(api, "poste", SimpleNamespace(journal=None, chargement={"a": "07:37", "erreur": erreur}))
    monkeypatch.setattr(api, "_internet", {"ok": False, "depuis": "07:41:02",
                                           "erreur": "gaierror: [Errno 11001] getaddrinfo failed"})
    ligne = api._ligne_sante()
    assert f", feuille lue 07:37 ({erreur[:60]}), boucle " in ligne, ligne
    # Tailscale follows it (test_sante_tailscale.py)
    assert ", internet KO depuis 07:41:02 (gaierror: [Errno 11001] getaddrinfo failed), tailscale " in ligne, ligne
    for etat, dit in [({"ok": True, "depuis": None, "erreur": ""}, "internet ok"),
                      ({"ok": True, "depuis": "09:31:10", "erreur": ""}, "internet ok depuis 09:31:10"),
                      ({"ok": None, "depuis": None, "erreur": ""}, "internet ?")]:
        monkeypatch.setattr(api, "_internet", etat)
        assert f", {dit}, tailscale " in api._ligne_sante()
    monkeypatch.setattr(api, "poste", SimpleNamespace(journal=None, chargement={"a": "09:31", "erreur": None}))
    assert ", feuille lue 09:31, boucle " in api._ligne_sante()   # read again: no error left on the line


def test_the_internet_watch_marks_when_it_goes_and_comes_back():
    class Fin(BaseException):
        pass

    def veille(reponses, tours):
        etat, vus, suite = {"ok": None, "depuis": None, "erreur": ""}, [], iter(reponses)

        def resoudre(hote, port):
            assert (hote, port) == ("oauth2.googleapis.com", 443)
            r = next(suite)
            if isinstance(r, Exception):
                raise r

        def dormir(s):
            assert s == 60.0
            vus.append(dict(etat))
            if len(vus) == tours:
                raise Fin
        with pytest.raises(Fin):
            api._veiller_internet(dormir, resoudre, etat)
        return vus

    coupe = socket.gaierror(11001, "getaddrinfo failed")
    vus = veille([True, coupe, coupe, True], 4)
    assert [v["ok"] for v in vus] == [True, False, False, True]
    assert vus[0]["depuis"] is None   # a start with internet: nothing to say
    assert vus[1]["depuis"] and vus[2]["depuis"] == vus[1]["depuis"]   # when it went, kept while it stays down
    assert vus[1]["erreur"] == "gaierror: [Errno 11001] getaddrinfo failed" and vus[3]["erreur"] == ""
    vus = veille([coupe], 1)   # 12 Oct: down from the start, said from the first minute
    assert vus[0]["ok"] is False and vus[0]["depuis"]


def test_the_internet_watch_starts_once(tmp_path, monkeypatch):
    import threading

    from cbdoo.service import Config, LineService

    monkeypatch.setattr(api, "line", LineService(Config(db_path=str(tmp_path / "api.db"),
                                                        photos_dir=str(tmp_path / "photos"), dry_run=True)))
    for _ in range(2):   # the app started twice (lifespan): one thread
        with TestClient(api.app):
            pass
    fils = [t for t in threading.enumerate() if t.name == "cbdoo-internet"]
    assert len(fils) == 1 and fils[0].daemon
