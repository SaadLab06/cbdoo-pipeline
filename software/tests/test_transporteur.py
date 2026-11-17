"""Carrier labels, Export 3 (cbdoo/transporteur.py, /transporteur/*, the shop plugin's zip).

The client is checked against a fake shop speaking the plugin's protocol over real HTTP; the
routes with a fake shop and a fake printer. What none of this proves: the real plugin booking a
real parcel (software/wordpress/localtest/run.sh proves it up to the carrier's door) and the
real ZDesigner EXPÉDITION print (one test print with the team)."""
import http.client
import io
import json
import re
import shutil
import socket
import subprocess
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageOps

from cbdoo import api, transporteur

TOKEN = "t" * 40
PDF = b"%PDF-1.4 label"


@pytest.fixture
def shop():
    """A fake WordPress: admin-post.php, the token header, status / pdf / make like the plugin."""
    calls, booked = [], {"100": "TRK100"}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json", headers=()):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            for k, v in headers:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

        def do_GET(self):
            self._send(405, {"error": "post_only", "message": "POST only"})

        def do_POST(self):
            form = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).items()}
            calls.append((self.path, form, self.headers.get("X-Cbdoo-Token")))
            if self.headers.get("X-Cbdoo-Token") != TOKEN:
                return self._send(403, {"error": "forbidden", "message": "Bad or missing token."})
            ids, do = form["order"].split(","), form["do"]
            if do == "status":
                return self._send(200, [{"id": int(i), "carrier": "gls", "booked": i in booked,
                                         "tracking": booked.get(i, "")} for i in ids])
            o = ids[0]
            if o == "999":
                return self._send(409, {"error": "not_en_cours", "message": "Order 999 is \"completed\""})
            if o not in booked and do == "pdf":
                return self._send(404, {"error": "not_booked", "message": f"Order {o} has no gls label yet."})
            new = o not in booked
            booked.setdefault(o, f"TRK{o}")
            self._send(200, PDF, "application/pdf", [("X-Cbdoo-Carrier", "gls"),
                       ("X-Cbdoo-Tracking", booked[o]), ("X-Cbdoo-New", "1" if new else "0")])

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/", calls, booked
    srv.shutdown()


def test_the_client_speaks_the_plugins_protocol(shop):
    url, calls, booked = shop
    b = transporteur.Boutique(url, TOKEN, timeout=5)
    assert b.etat(["100", "101"]) == {"100": {"id": 100, "carrier": "gls", "booked": True, "tracking": "TRK100"},
                                      "101": {"id": 101, "carrier": "gls", "booked": False, "tracking": ""}}
    path, form, token = calls[-1]
    assert path == "/wp-admin/admin-post.php" and token == TOKEN
    assert form == {"action": "cbdoo_label", "do": "status", "order": "100,101"}

    with pytest.raises(transporteur.EtiquetteRefusee, match="no gls label yet"):
        b.etiquette("101")                                   # pdf never books
    assert "101" not in booked
    e = b.etiquette("101", creer=True)
    assert e == {"pdf": PDF, "transporteur": "gls", "suivi": "TRK101", "nouvelle": True}
    assert calls[-1][1]["do"] == "make"
    assert b.etiquette("101", creer=True)["nouvelle"] is False   # asked again: the same label
    with pytest.raises(transporteur.EtiquetteRefusee, match="completed") as refus:
        b.etiquette("999", creer=True)
    assert (refus.value.code, refus.value.error) == (409, "not_en_cours")
    with pytest.raises(transporteur.EtiquetteRefusee, match="Bad or missing token"):
        transporteur.Boutique(url, "x" * 40, timeout=5).etat(["100"])


def test_a_dead_shop_is_an_oserror_not_a_refusal():
    with pytest.raises(OSError):
        transporteur.Boutique("http://127.0.0.1:1", TOKEN, timeout=2).etat(["1"])


def test_an_answer_cut_or_garbled_is_no_answer_never_a_crash():
    """Verify 2: a PDF cut before its Content-Length (PHP killed, a TLS cut without close_notify) raised
    http.client.IncompleteRead, a garbage status line BadStatusLine, a 200 "null" TypeError: none an OSError,
    so each escaped the station's catches as a bare 500. Now: no answer (OSError) or a bad one (ValueError)."""

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            form = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).items()}
            o = form["order"]
            self.close_connection = True
            if o == "1":   # booked, then the PDF stops halfway
                self.send_response(200)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Length", "3000")
                self.end_headers()
                self.wfile.write(PDF)
                self.wfile.flush()
                self.connection.shutdown(socket.SHUT_WR)
                return
            if o == "2":   # not HTTP at all
                self.wfile.write(b"HELLO I AM NOT HTTP\r\n\r\n")
                return
            body = {"3": b"null", "4": b'["x"]', "5": b'{"id": 5}'}[o]   # a 200 that is not the plugin's list
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        b = transporteur.Boutique(f"http://127.0.0.1:{srv.server_port}/", TOKEN, timeout=5)
        with pytest.raises(OSError, match="coupée ou illisible"):
            b.etiquette("1", creer=True)
        with pytest.raises(OSError):
            b.etat(["2"])
        for o in ("3", "4", "5"):
            with pytest.raises(ValueError, match="réponse inattendue"):
                b.etat([o])
    finally:
        srv.shutdown()


def test_woo_json_needs_the_url_and_a_real_token(tmp_path):
    p = tmp_path / "woo.json"
    assert transporteur.depuis_woo_json(p) is None
    p.write_text(json.dumps({"url": "https://cbdoo.fr", "key": "k", "secret": "s"}))
    assert transporteur.depuis_woo_json(p) is None              # no token yet: block hidden
    p.write_text(json.dumps({"url": "https://cbdoo.fr/", "etiquettes_token": "__CBDOO_TOKEN__"}))
    assert transporteur.depuis_woo_json(p) is None              # the placeholder is not a token
    p.write_text(json.dumps({"url": "https://cbdoo.fr/", "etiquettes_token": TOKEN}))
    assert transporteur.depuis_woo_json(p).url == "https://cbdoo.fr/wp-admin/admin-post.php"


def test_the_printer_is_found_by_its_name_or_the_config(monkeypatch):
    monkeypatch.setattr(transporteur.zpl, "windows_printers",
                        lambda: ["ZDesigner ETIQUETTE CBDOO", "ZDesigner EXPÉDITION", "PDF"])
    assert transporteur.imprimante_expedition() == "ZDesigner EXPÉDITION"
    assert transporteur.imprimante_expedition("Zebra 2") == "Zebra 2"
    monkeypatch.setattr(transporteur.zpl, "windows_printers", lambda: ["ZDesigner ETIQUETTE CBDOO"])
    assert transporteur.imprimante_expedition() is None


def test_the_bench_zebra_takes_the_scan_and_the_reprint_the_old_one_the_pile(monkeypatch):
    deux = ["ZDesigner EXPÉDITION POSTE", "ZDesigner EXPÉDITION", "ZDesigner ETIQUETTE CBDOO"]
    monkeypatch.setattr(transporteur.zpl, "windows_printers", lambda: deux)
    assert transporteur.imprimante_expedition() == "ZDesigner EXPÉDITION"   # listed second, still the pile's
    assert transporteur.imprimante_poste() == "ZDesigner EXPÉDITION POSTE"
    assert transporteur.imprimante_poste("Zebra 3") == "Zebra 3"
    # one Zebra alone prints everything, whichever it is
    monkeypatch.setattr(transporteur.zpl, "windows_printers", lambda: ["ZDesigner EXPÉDITION"])
    assert transporteur.imprimante_poste() == "ZDesigner EXPÉDITION"
    assert transporteur.imprimante_poste("", "Zebra 1") == "Zebra 1"
    monkeypatch.setattr(transporteur.zpl, "windows_printers", lambda: ["ZDesigner EXPEDITION POSTE"])
    assert transporteur.imprimante_expedition() == "ZDesigner EXPEDITION POSTE"


MM = 72 / 25.4   # points per mm
ROLL = (round(98 / 25.4 * 203), round(150 / 25.4 * 203))   # 98 x 150 mm at 203 dpi


def test_placement_is_92_percent_of_the_page_centred_and_turned_180():
    deg, (x, y, w, h) = transporteur.placement(ROLL, (203, 203), (100 * MM, 150 * MM))
    assert deg == 180
    assert abs(w / 203 * 25.4 - 98 * 0.92) < 0.2   # fitted to the 98 mm side, then 92 %
    assert (x, y) == ((ROLL[0] - w) // 2, (ROLL[1] - h) // 2)


BENCH = (round(150 / 25.4 * 203), round(100 / 25.4 * 203))   # what the EXPÉDITION driver gives


def test_the_benchs_landscape_page_every_size_shows_and_the_shift_goes_across_the_roll():
    """2026-10-03: a 150 x 100 landscape page; an A-size Chronopost PDF was fitted to 100 mm
    whatever the %, and "right" moved it lengthwise. Now both act across the roll."""
    a4 = (210 * MM, 297 * MM)
    sizes = {e: transporteur.placement(BENCH, (203, 203), a4, echelle=e)[1][3] for e in (0.92, 0.95, 1.0)}
    assert sizes[0.92] < sizes[0.95] < sizes[1.0] == BENCH[1]   # across the roll = the page's height
    deg, (x0, y0, _, _) = transporteur.placement(BENCH, (203, 203), a4)
    _, (x1, y1, _, _) = transporteur.placement(BENCH, (203, 203), a4, decalage_mm=(-3, 0))
    assert deg == 270 and x1 == x0 and y1 - y0 == -24          # 3 mm across, nothing lengthwise
    _, (x2, y2, _, _) = transporteur.placement(BENCH, (203, 203), a4, decalage_mm=(0, 2))
    assert y2 == y0 and x2 - x0 == 16                          # the second number runs lengthwise


def test_a_label_lying_the_other_way_gets_a_quarter_turn():
    deg, (x, y, w, h) = transporteur.placement(ROLL, (203, 203), (150 * MM, 100 * MM))
    assert deg == 270 and w < h and w <= ROLL[0] and h <= ROLL[1]


def label_pdf():
    """A 100 x 150 mm label, black square in its top-left corner."""
    W, H = round(100 / 25.4 * 200), round(150 / 25.4 * 200)
    img = Image.new("L", (W, H), 255)
    ImageDraw.Draw(img).rectangle((0, 0, W // 4, H // 4), fill=0)
    buf = io.BytesIO()
    img.save(buf, "PDF", resolution=200)
    return buf.getvalue()


def test_the_pdf_renders_black_and_white_upside_down_at_the_printers_resolution():
    [(img, (x, y, w, h))] = transporteur.rendre(label_pdf(), ROLL, (203, 203))
    assert img.mode == "1" and abs(img.size[0] - w) <= 1 and abs(img.size[1] - h) <= 1
    gris = img.convert("L")
    assert sum(gris.histogram()[1:255]) == 0                    # no grey pixel
    left, top, right, bottom = ImageOps.invert(gris).getbbox()
    assert right >= img.size[0] - 1 and bottom >= img.size[1] - 1 and left > img.size[0] / 2   # bottom-right now


# -- the routes, with a fake shop and a fake printer

class FakeShop:
    def __init__(self, booked=(), refuse=(), dead=(), booked_then_dead=(), proxy=(), busy=(), etat_dies=False,
                 raisons=None, carriers=None):
        self.booked, self.refuse, self.dead, self.made = set(booked), set(refuse), set(dead), []
        self.booked_then_dead = set(booked_then_dead)   # PHP books on after the station gave up
        self.proxy, self.busy, self.etat_dies, self.etats = set(proxy), set(busy), etat_dies, 0
        self.raisons, self.carriers = raisons or {}, carriers or {}   # the carrier's own words, per order

    def etat(self, orders):
        self.etats += 1
        if self.etat_dies and self.etats > 1:   # the re-check after the run
            raise TimeoutError("timed out")
        return {o: {"id": int(o), "carrier": "" if o == "300" else self.carriers.get(o, "chronopost"),
                    "booked": o in self.booked, "tracking": f"XT{o}" if o in self.booked else "",
                    "status": "processing"} for o in orders}

    def etiquette(self, o, creer=False):
        if creer and o in self.booked_then_dead:
            self.made.append(o)
            self.booked.add(o)
            raise TimeoutError("timed out")
        if o in self.dead:
            raise TimeoutError("timed out")
        if o in self.refuse:
            raise transporteur.EtiquetteRefusee(self.raisons.get(o, f"Order {o} refused"), 502, "chronopost")
        if o in self.proxy:
            raise transporteur.EtiquetteRefusee("HTTP 504 <html>Gateway Time-out", 504, None)
        if o in self.busy:
            raise transporteur.EtiquetteRefusee(f"Order {o} being booked", 409, "busy")
        if creer and o not in self.booked:
            self.made.append(o)
            self.booked.add(o)
            new = True
        elif o in self.booked:
            new = False
        else:
            raise transporteur.EtiquetteRefusee("no label yet", 404, "not_booked")
        return {"pdf": f"%PDF-{o}".encode(), "transporteur": "chronopost", "suivi": f"XT{o}", "nouvelle": new}


@pytest.fixture
def route(monkeypatch, tmp_path):
    state = {"shop": FakeShop(), "printer": "ZDesigner EXPÉDITION", "jobs": [], "print_fails": False,
             "orders": [("101", "A11"), ("102", "A12"), ("300", "A13"), ("103", "B11")]}
    cfg = {"etiquettes_dir": str(tmp_path / "out")}   # the run's journal: never the real Desktop
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: state["shop"])
    monkeypatch.setattr(api, "_commandes_du_jour", lambda: (cfg, state["orders"]))
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: cfg)
    monkeypatch.setattr(api, "_reglages_path", lambda: tmp_path / "transporteur_reglages.json")
    monkeypatch.setattr(transporteur, "imprimante_expedition", lambda voulue="": voulue or state["printer"])

    def imprimer(nom, pdfs, echelle, rotation, decalage):
        if state["print_fails"]:
            raise RuntimeError("printer offline")
        state["jobs"].append((nom, [p.decode() for p in pdfs], echelle, rotation, decalage))
        return len(pdfs), "page du pilote 98.0 × 150.0 mm, 203 dpi"

    monkeypatch.setattr(transporteur, "imprimer", imprimer)
    with TestClient(api.app) as c:
        yield c, state, cfg


def test_with_labels_on_the_scan_creer_books_without_a_pile_and_the_scan_never_books(route, monkeypatch):
    c, state, cfg = route
    monkeypatch.setattr(api, "_au_scan", lambda: True)
    assert c.get("/transporteur/etat").json()["au_scan"] is True
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102"], "creer": True}).json()
    assert r["ok"] and r["au_scan"] and r["imprimees"] == 2 and state["jobs"] == []
    assert state["shop"].made == ["101", "102"]

    assert api._etiquette_au_scan("101") == {"ok": True}
    assert [j[1] for j in state["jobs"]] == [["%PDF-101"]]
    assert api._etiquette_au_scan("103") == {"ok": False, "pas_faite": True}   # step 5 has not made it
    assert state["shop"].made == ["101", "102"] and len(state["jobs"]) == 1

    state["print_fails"] = True
    r = api._etiquette_au_scan("102")
    assert r["ok"] is False and "printer offline" in r["problems"][0]


@pytest.mark.parametrize("corps", [{"creer": False}, {"creer": False, "hors_export": True}])
def test_with_labels_on_the_scan_a_reprint_still_prints_at_once(route, monkeypatch, corps):
    c, state, _ = route
    monkeypatch.setattr(api, "_au_scan", lambda: True)
    state["shop"].booked.add("101")
    r = c.post("/transporteur/imprimer", json={"commandes": ["101"], **corps}).json()
    assert r["ok"] and not r["au_scan"] and len(state["jobs"]) == 1


def test_an_order_with_no_carrier_is_no_alarm_on_the_scan(route, monkeypatch):
    _, state, _ = route

    def etiquette(o, creer=False):
        raise transporteur.EtiquetteRefusee("Point retrait", 422, "no_carrier")

    monkeypatch.setattr(state["shop"], "etiquette", etiquette)
    assert api._etiquette_au_scan("101") == {"ok": True} and state["jobs"] == []


def test_the_switches_are_kept_on_the_station_and_hold_at_once_for_the_scan_and_step_5(route, tmp_path, monkeypatch):
    from cbdoo import distant

    c, _, _ = route
    monkeypatch.setattr(api, "_options_path", lambda: tmp_path / "poste_options.json")
    monkeypatch.setattr(api, "_noter", lambda *a: None)
    assert c.get("/poste/options").json() == {"au_scan": False, "camera_qr": False, "camera_confirmer": True,
                                              "matin_qr": False, "qr_rmqr": False, "modifie": {}, "matin_fait": None,
                                              "boutique": True}                                         # off to start, the camera asking
    assert c.post("/poste/options", json={"camera_confirmer": False}).json()["camera_confirmer"] is False
    assert api._options()["camera_confirmer"] is False and api._options()["camera_qr"] is False         # the switch saved, the others left
    c.post("/poste/options", json={"camera_confirmer": True})
    assert c.post("/poste/options", json={"au_scan": True}).json()["au_scan"] is True
    assert api._au_scan() is True and c.get("/transporteur/etat").json()["au_scan"] is True             # no restart
    r = c.post("/poste/options", json={"camera_qr": True}).json()
    assert r["au_scan"] is True and r["camera_qr"] is True                                              # one at a time
    c.post("/poste/options", json={"au_scan": False})
    assert api._au_scan() is False and api._options()["camera_qr"] is True
    assert c.post("/poste/options", content=b'{"au_scan": true}').json()["ok"] is False                 # a page elsewhere, no JSON header
    assert c.post("/poste/options", data={"au_scan": "true"}).status_code >= 400                        # a form from another site
    assert api._au_scan() is False and not distant.pour_controle("/poste/options")                      # never the outside door
    assert not list(tmp_path.glob("poste_options*.tmp"))                                                # the save left nothing behind
    (tmp_path / "poste_options.json").write_text("[1]")                                                 # a damaged file: off, and asking
    assert api._options() == {"au_scan": False, "camera_qr": False, "camera_confirmer": True, "matin_qr": False,
                              "qr_rmqr": False, "modifie": {}, "matin_fait": None}
    # the bag code switch (2026-11-17): rMQR on, the next stickers print it; off, the Micro QR again
    (tmp_path / "poste_options.json").unlink()
    assert c.post("/poste/options", json={"qr_rmqr": True}).json()["qr_rmqr"] is True
    assert api._forme_qr({}) == "rmqr" and api._forme_qr({"etiquettes_qr_micro": False}) == "rmqr"
    c.post("/poste/options", json={"qr_rmqr": False})
    assert api._forme_qr({}) == "micro" and api._forme_qr({"etiquettes_qr_micro": False}) == "qr"


def test_flipping_the_scan_print_during_a_round_says_what_to_do_about_its_labels(route, tmp_path, monkeypatch):
    c, _, _ = route
    monkeypatch.setattr(api, "_options_path", lambda: tmp_path / "poste_options.json")
    monkeypatch.setattr(api, "_noter", lambda *a: None)
    tournee = {"transporteur": {"101": {"tente": True}}, "fini": "", "au_scan": False}              # booked with a pile
    monkeypatch.setattr(api, "_tournee_lire", lambda: tournee)
    assert "en double" in c.post("/poste/options", json={"au_scan": True}).json()["problems"][0]
    assert c.post("/poste/options", json={"au_scan": True}).json()["problems"] == []                # nothing changed
    assert c.post("/poste/options", json={"camera_qr": True}).json()["problems"] == []              # the camera is no matter
    assert c.post("/poste/options", json={"au_scan": False}).json()["problems"] == []               # undone, as it told them to
    tournee["au_scan"] = True                                                                       # booked for the scan, no pile
    c.post("/poste/options", json={"au_scan": True})
    assert "Réimprimer" in c.post("/poste/options", json={"au_scan": False}).json()["problems"][0]
    assert c.post("/poste/options", json={"au_scan": True}).json()["problems"] == []                # back: the scan prints them
    tournee["fini"] = "17:02"
    assert c.post("/poste/options", json={"au_scan": False}).json()["problems"] == []               # the round is over
    monkeypatch.setattr(api, "_tournee_lire", lambda: None)
    assert c.post("/poste/options", json={"au_scan": True}).json()["problems"] == []                # no round today


def test_a_round_remembers_how_its_labels_came_out(route, monkeypatch):
    c, _, _ = route
    notes = {}
    monkeypatch.setattr(api, "_tournee_noter", lambda maj: maj(notes))
    monkeypatch.setattr(api, "_tournee_lire", lambda: {"id": None})
    notes["id"] = None
    monkeypatch.setattr(api, "_au_scan", lambda: True)
    c.post("/transporteur/imprimer", json={"commandes": ["101"], "creer": True})
    assert notes["au_scan"] is True
    c.post("/transporteur/imprimer", json={"commandes": ["101"], "creer": False})
    assert notes["au_scan"] is True                                                                 # a reprint changes nothing
    monkeypatch.setattr(api, "_au_scan", lambda: False)
    c.post("/transporteur/imprimer", json={"commandes": ["102"], "creer": True})
    assert notes["au_scan"] is False


def test_the_scan_print_cannot_be_turned_on_without_the_shops_plugin(route, tmp_path, monkeypatch):
    c, _, _ = route
    monkeypatch.setattr(api, "_options_path", lambda: tmp_path / "poste_options.json")
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: None)
    r = c.post("/poste/options", json={"au_scan": True}).json()
    assert r["ok"] is False and r["au_scan"] is False and r["boutique"] is False and "problems" in r
    assert not (tmp_path / "poste_options.json").exists()


def test_the_station_asks_the_switches_each_time(route, monkeypatch):
    class Vu(Exception):
        pass

    seen = {}

    def poste(*a, **k):
        seen.update(k)
        raise Vu

    monkeypatch.setattr(api, "poste", None)
    monkeypatch.setattr(api, "Poste", poste)
    monkeypatch.setattr(api.db, "connect", lambda *a: None)
    for nom in ("journal_depuis_config", "source_depuis_config"):
        monkeypatch.setattr(api, nom, lambda *a: None)
    for nom in ("_note_site", "_notes_site"):
        monkeypatch.setattr(api, nom, lambda: None)
    with pytest.raises(Vu):
        api._poste()
    assert seen["au_scan"] is api._etiquette_au_scan and seen["au_scan_on"] is api._au_scan
    monkeypatch.setattr(api, "_options", lambda: {"au_scan": False, "camera_qr": True})
    assert seen["camera_on"]() is True


def test_a_stuck_printer_job_does_not_hold_every_later_scan_for_ever(monkeypatch):
    monkeypatch.setattr(transporteur, "ATTENTE_JOB", 0.01)
    with transporteur._UN_JOB:
        with pytest.raises(RuntimeError, match="occupée"):
            transporteur.imprimer("x", [])


def test_not_set_up_hides_the_block(route, monkeypatch):
    c, _, _ = route
    monkeypatch.setattr(api, "_boutique_etiquettes", lambda: None)
    assert c.get("/transporteur/etat").json() == {"ok": True, "actif": False}
    assert c.post("/transporteur/imprimer", json={}).json()["ok"] is False


def test_off_unless_the_config_switches_it_on_even_with_the_token(tmp_path, monkeypatch):
    (tmp_path / "private").mkdir()
    (tmp_path / "private" / "woo.json").write_text(json.dumps({"url": "https://cbdoo.fr", "etiquettes_token": TOKEN}))
    cfg = tmp_path / "config.json"
    monkeypatch.setattr(api, "_config_feuille", lambda: cfg)
    cfg.write_text(json.dumps({"spreadsheet_id": "x"}))
    assert api._boutique_etiquettes() is None                   # token alone: still off
    cfg.write_text(json.dumps({"spreadsheet_id": "x", "transporteur": True}))
    assert api._boutique_etiquettes().token == TOKEN


def test_the_setup_never_ships_the_button_by_accident(tmp_path):
    import make_station_setup as m

    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"spreadsheet_id": "x", "transporteur": True}))
    with pytest.raises(SystemExit, match="transporteur is True, --transporteur is False"):
        m.main(["--config", str(cfg)])


def test_every_setup_is_kept_in_setups_under_its_version(tmp_path, monkeypatch):
    """Saad, 2026-10-08: never on the Desktop, one folder keeps every version and its commit."""
    import make_station_setup as m

    monkeypatch.setattr(m, "SETUPS", tmp_path / "setups")
    setup = tmp_path / "CBDOO-Station-Setup.exe"
    setup.write_bytes(b"MZ")
    copie = m.archiver(setup, "2026.10.08.1200", "deja-faite", "version A, transporteur")
    assert copie.name == "CBDOO-Station-Setup 2026.10.08.1200 deja-faite.exe" and copie.read_bytes() == b"MZ"
    m.archiver(setup, "2026.10.08.1300", "", "version B")
    lignes = (tmp_path / "setups" / "versions.txt").read_text(encoding="utf-8").splitlines()
    assert [ligne.split()[:2] for ligne in lignes] == [["2026.10.08.1200", "deja-faite"], ["2026.10.08.1300", "-"]]
    assert "(version A, transporteur)" in lignes[0] and (tmp_path / "setups" / "CBDOO-Station-Setup 2026.10.08.1300.exe").exists()


def test_etat_lists_the_export_with_each_label_state(route):
    c, state, _ = route
    state["shop"].booked.add("101")
    r = c.get("/transporteur/etat").json()
    assert r["ok"] and r["actif"] and r["imprimante"] == "ZDesigner EXPÉDITION"
    assert [(x["bac"], x["commande"], x["creee"]) for x in r["commandes"]] == \
           [("A11", "101", True), ("A12", "102", False), ("A13", "300", False), ("B11", "103", False)]
    assert r["commandes"][0]["suivi"] == "XT101" and r["commandes"][2]["transporteur"] == ""


def test_creates_only_the_missing_ones_and_prints_them_in_one_job(route):
    c, state, cfg = route
    state["shop"].booked.add("101")
    cfg.update(transporteur_echelle=0.9, transporteur_decalage_mm=[1, 0])
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102", "300", "103"], "creer": True}).json()
    assert r["ok"] and r["imprimees"] == 2 and r["problems"] == []
    assert state["shop"].made == ["102", "103"]          # 101 already made, 300 has no carrier
    assert state["jobs"] == [("ZDesigner EXPÉDITION", ["%PDF-102", "%PDF-103"], 0.9, 180, (1, 0))]
    again = c.post("/transporteur/imprimer", json={"commandes": ["101", "102", "300", "103"], "creer": True}).json()
    assert again["ok"] is False and again["rien_reserve"] and "Aucune" in again["problems"][0]   # books nothing
    assert state["shop"].made == ["102", "103"] and len(state["jobs"]) == 1


def test_no_printer_means_nothing_is_booked(route):
    c, state, _ = route
    state["printer"] = None
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102", "300", "103"], "creer": True}).json()
    assert r["ok"] is False and r["rien_reserve"] and "rien n'est créé" in r["problems"][0]
    assert state["shop"].made == []


def test_books_only_what_the_page_showed(route):
    c, state, _ = route
    r = c.post("/transporteur/imprimer", json={"commandes": ["102", "999"], "creer": True}).json()
    assert r["ok"] is False and r["rien_reserve"] and "999 n'y est plus" in r["problems"][0]
    assert state["shop"].made == []                      # the export changed: nothing at all
    r = c.post("/transporteur/imprimer", json={"commandes": ["103", "102"], "creer": True}).json()
    assert r["ok"] and state["shop"].made == ["102", "103"]   # those two, in bin order, not 101


def test_a_post_without_creer_never_books(route):
    c, state, _ = route
    assert c.post("/transporteur/imprimer").json()["rien_reserve"] is True   # no JSON: refused
    assert c.post("/transporteur/imprimer", json={"creer": True}).json()["rien_reserve"] is True
    r = c.post("/transporteur/imprimer", json={"commandes": ["102"]}).json()   # creer left out
    assert r["ok"] is False and state["shop"].made == []
    form = c.post("/transporteur/imprimer", data={"commandes": "102", "creer": "true"})   # cross-site form
    assert form.status_code == 422 or "Requête refusée" in form.json()["problems"][0]
    beacon = c.post("/transporteur/imprimer", content=b'{"commandes": ["102"], "creer": true}',
                    headers={"Content-Type": ""}).json()                     # a beacon with no type
    assert "Requête refusée" in beacon["problems"][0]
    assert state["shop"].made == []


def test_one_refusal_goes_on_a_dead_shop_stops(route):
    c, state, _ = route
    state["shop"] = FakeShop(refuse={"102"}, dead={"103"})
    state["orders"].append(("104", "B12"))
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102", "103", "104"], "creer": True}).json()
    assert r["ok"] is False and not r["rien_reserve"] and [f["commande"] for f in r["faites"]] == ["101"]
    assert "102 refused" in r["problems"][0] and "rien de réservé" in r["problems"][0]
    assert "ne répond plus" in r["problems"][1] and "PEUT-ÊTRE" in r["problems"][1]   # may still be booking
    # the page's warning: each order with no label in the pile, its bin and why (Michal, 2026-10-08)
    assert [(x["commande"], x["bac"]) for x in r["refusees"]] == [("102", "A12"), ("103", "B11")]
    assert r["refusees"][0]["raison"].startswith("Order 102 refused") and "rien de réservé" in r["refusees"][0]["raison"]
    assert r["problems"][0] == f"A12 · 102 : {r['refusees'][0]['raison']}"
    assert state["shop"].made == ["101"]                 # 104 never asked after the shop went quiet
    assert state["jobs"][0][1] == ["%PDF-101"]           # what was made still prints


def test_a_timeout_that_still_booked_says_never_book_it_again(route):
    c, state, _ = route
    state["shop"] = FakeShop(booked_then_dead={"101"})
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102"], "creer": True}).json()
    assert r["ok"] is False and r["rien_reserve"] is False and r["faites"] == []
    assert "RÉSERVÉE" in r["problems"][0] and "NE PAS la recréer" in r["problems"][0]
    assert state["shop"].made == ["101"]                 # stopped there: 102 never asked


def test_a_proxy_504_stops_the_run_and_never_says_nothing_was_booked(route):
    c, state, _ = route
    state["shop"] = FakeShop(proxy={"101"})
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102"], "creer": True}).json()
    assert r["rien_reserve"] is False and len(r["problems"]) == 1
    assert "PEUT-ÊTRE" in r["problems"][0] and "rien de réservé" not in r["problems"][0]
    assert state["shop"].made == []                      # 102 never queued behind a choking shop


def test_busy_may_be_booking_but_the_others_go_on(route):
    c, state, _ = route
    state["shop"] = FakeShop(busy={"101"})
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102"], "creer": True}).json()
    assert r["rien_reserve"] is False and "PEUT-ÊTRE" in r["problems"][0]
    assert state["shop"].made == ["102"]


def test_a_recheck_that_fails_says_check_before_anything_else(route):
    c, state, _ = route
    state["shop"] = FakeShop(refuse={"101"}, etat_dies=True)
    r = c.post("/transporteur/imprimer", json={"commandes": ["101"], "creer": True}).json()
    assert r["rien_reserve"] is False and "À VÉRIFIER" in r["problems"][0]


def test_a_cut_answer_mid_run_still_prints_what_was_booked(route, tmp_path):
    """Verify 2 (network#0): 101 booked and its PDF back, 102 booked by PHP and its PDF cut on the way: a bare
    500, 101's label never printed, no line in transporteur_journal.csv. Whatever the shop's answer raises, the
    run stops there, prints what it made and says where each order stands."""
    c, state, _ = route

    class Coupee(FakeShop):
        def etiquette(self, o, creer=False):
            if o == "102":
                self.made.append(o)
                self.booked.add(o)
                raise http.client.IncompleteRead(b"%PDF-1.4", 3000)
            return super().etiquette(o, creer)

    state["shop"] = Coupee()
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102", "300", "103"], "creer": True}).json()
    assert [f["commande"] for f in r["faites"]] == ["101"] and state["jobs"][-1][1] == ["%PDF-101"]
    assert r["ok"] is False and r["rien_reserve"] is False
    assert "IncompleteRead" in r["problems"][0] and "RÉSERVÉE" in r["problems"][0]   # the re-check saw it booked
    assert state["shop"].made == ["101", "102"]   # 103 never queued behind a shop that answers badly
    assert [x[2:6] for x in journal_transporteur(tmp_path)[1]] == [
        ["101", "A11", "chronopost", "créée"], ["102", "A12", "chronopost", "réservée"],
        ["103", "B11", "chronopost", "pas demandée"]]

    # the re-check after a timeout answers cut too: what was made still prints, the doubt is said
    class RecheckCoupe(FakeShop):
        def etat(self, orders):
            if self.made:
                raise http.client.IncompleteRead(b"[", 100)
            return super().etat(orders)

    state["shop"] = RecheckCoupe(dead={"102"})
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102"], "creer": True}).json()
    assert [f["commande"] for f in r["faites"]] == ["101"] and state["jobs"][-1][1] == ["%PDF-101"]
    assert "PEUT-ÊTRE" in r["problems"][0] and r["rien_reserve"] is False

    # a reprint whose PDF is cut: said, never a 500
    state["shop"] = Coupee(booked={"101", "102"})
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102"], "creer": False}).json()
    assert [f["commande"] for f in r["faites"]] == ["101"] and "IncompleteRead" in r["problems"][0]


def test_a_status_read_that_answers_badly_is_said_never_a_500(route):
    c, state, _ = route
    for panne in (http.client.IncompleteRead(b"[", 100), http.client.BadStatusLine("HELLO"), TypeError("null")):
        def etat(orders, panne=panne):
            raise panne
        state["shop"].etat = etat
        for params in ({}, {"commandes": "101"}):
            r = c.get("/transporteur/etat", params=params).json()
            assert r["ok"] is False and r["actif"] and r["problems"][0].startswith("La boutique ne répond pas"), r
        r = c.post("/transporteur/imprimer", json={"commandes": ["101"], "creer": True}).json()
        assert r["rien_reserve"] and "rien n'est créé" in r["problems"][0]
    assert state["shop"].made == []


def test_status_reads_never_wait_a_bookings_90_s(route):
    """Verify 2 (network#5): a shop that hangs answered step 5's status read after 90 s (the booking timeout),
    and a timed-out booking took 3 minutes with its two status reads. Reads wait 15 s, bookings keep 90 s."""
    c, state, _ = route
    vus = []

    class Notee(FakeShop):
        timeout = 90.0   # transporteur.Boutique's

        def etat(self, orders):
            vus.append(("etat", self.timeout))
            return super().etat(orders)

        def etiquette(self, o, creer=False):
            vus.append(("etiquette", self.timeout))
            return super().etiquette(o, creer)

    state["shop"] = Notee(refuse={"102"})
    c.post("/transporteur/imprimer", json={"commandes": ["101", "102"], "creer": True})
    assert vus == [("etat", api.ETAT_S), ("etiquette", 90.0), ("etiquette", 90.0), ("etat", api.ETAT_S)]
    assert api.ETAT_S == 15.0
    vus.clear()
    state["shop"] = Notee()
    c.get("/transporteur/etat")
    state["shop"] = Notee()
    c.get("/transporteur/etat", params={"commandes": "101"})
    assert vus == [("etat", api.ETAT_S)] * 2


def test_rien_n_est_cree_only_when_the_shop_confirms_it(route):
    c, state, _ = route
    state["shop"] = FakeShop(refuse={"101", "102"})
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102"], "creer": True}).json()
    assert r["ok"] is False and r["rien_reserve"] is True


def test_a_print_failure_after_booking_says_reprint_never_rebook(route):
    c, state, _ = route
    state["print_fails"] = True
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102", "300", "103"], "creer": True}).json()
    assert r["ok"] is False and "PAS imprimées" in r["problems"][0] and "Réimprimer" in r["problems"][0]
    assert {f["commande"] for f in r["faites"]} == {"101", "102", "103"}
    # a reprint booked nothing: never « créées », which reads as a new paid label (review 2026-10-14)
    r = c.post("/transporteur/imprimer", json={"commandes": ["101"], "creer": False}).json()
    assert r["problems"][0] == "Étiquette pas imprimée (printer offline) : rallumez l'imprimante, puis réimprimez."


def test_reprint_reads_only_in_bin_order(route):
    c, state, _ = route
    state["shop"].booked |= {"101", "103"}
    r = c.post("/transporteur/imprimer", json={"commandes": ["103", "101"], "creer": False}).json()
    assert r["ok"] and state["shop"].made == []
    assert state["jobs"][-1][1] == ["%PDF-101", "%PDF-103"]   # A11 before B11, whatever the click order
    r = c.post("/transporteur/imprimer", json={"commandes": ["102"], "creer": False}).json()
    assert r["ok"] is False and state["shop"].made == []     # not made yet: a reprint never books
    # « Réimprimer une ancienne commande »: an order of an older export, after today's in bin order
    state["shop"].booked |= {"457745"}
    r = c.post("/transporteur/imprimer", json={"commandes": ["457745", "103", "101"], "creer": False}).json()
    assert r["ok"] and state["shop"].made == []
    assert state["jobs"][-1][1] == ["%PDF-101", "%PDF-103", "%PDF-457745"]
    r = c.post("/transporteur/imprimer", json={"commandes": ["457746"], "creer": False}).json()
    assert r["ok"] is False and state["shop"].made == []     # an old order never booked: still nothing booked


def test_an_older_exports_order_can_be_booked_alone_once_fixed(route):
    """Lukas, 2026-10-08: A16 (458527) was refused for its address, fixed later, and by then a newer
    export was on: « Réimprimer une ancienne commande » could only reprint. Now it can book ONE order
    that is not in the current export, only if it has a carrier and no label yet."""
    c, state, _ = route
    vu = c.get("/transporteur/etat", params={"commandes": "458527,abc,300"}).json()
    assert [(x["commande"], x["transporteur"], x["creee"]) for x in vu["commandes"]] == \
           [("458527", "chronopost", False), ("300", "", False)]   # digits only, the sheet never read
    assert c.get("/transporteur/etat", params={"commandes": ""}).json()["commandes"] == []   # never the whole export
    r = c.post("/transporteur/imprimer", json={"commandes": ["458527"], "creer": True, "hors_export": True}).json()
    assert r["ok"] and state["shop"].made == ["458527"] and state["jobs"][-1][1] == ["%PDF-458527"]
    again = c.post("/transporteur/imprimer", json={"commandes": ["458527"], "creer": True, "hors_export": True}).json()
    assert again["ok"] is False and again["rien_reserve"] and "existe déjà" in again["problems"][0]
    assert state["shop"].made == ["458527"]                    # never a second parcel
    for refus in ({"commandes": ["458528", "458529"]},          # two at once
                  {"commandes": ["102"]},                      # one of the current export: the step's own list
                  {"commandes": ["300"]}):                     # in the export AND no carrier
        r = c.post("/transporteur/imprimer", json=dict(refus, creer=True, hors_export=True)).json()
        assert r["ok"] is False and r["rien_reserve"]
    state["orders"] = [("101", "A11")]
    r = c.post("/transporteur/imprimer", json={"commandes": ["300"], "creer": True, "hors_export": True}).json()
    assert "aucun transporteur" in r["problems"][0] and state["shop"].made == ["458527"]
    r = c.post("/transporteur/imprimer", json={"commandes": ["458530"], "creer": True}).json()
    assert r["ok"] is False and "n'y est plus" in r["problems"][0]   # without the flag: as before


def test_two_clicks_at_once_book_once(route):
    c, state, _ = route
    assert api._transporteur_lock.acquire(blocking=False)
    try:
        r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102", "300", "103"], "creer": True}).json()
    finally:
        api._transporteur_lock.release()
    assert r["ok"] is False and "Déjà en cours" in r["problems"][0] and state["shop"].made == []


REFUS_30312 = ("CURL error: (400) 30312 : Aucune route n'est disponible, veuillez vérifier les données du "
               "destinataire et le code produit")   # 458921, the 12 Oct 13:36 run (WhatsApp L057)


def journal_transporteur(tmp_path):
    lignes = (tmp_path / "out" / "transporteur_journal.csv").read_text(encoding="utf-8-sig").splitlines()
    return lignes[0], [ligne.split(";") for ligne in lignes[1:]]


def test_every_order_of_a_run_is_dated_in_station_log_and_the_carrier_journal(route, tmp_path, capsys):
    """Bug 5 (12 Oct): 458921 (C23) was refused at 13:36 and the refusal lived in the page's memory only:
    station.log had no 30312, and once the page reloaded nothing said C23 had no label. Each order of a
    run is now one dated station.log line and one transporteur_journal.csv row, its export read back
    from journal.csv: made, refused with the carrier's reason, maybe booked, never asked."""
    from cbdoo.poste import button

    c, state, _ = route
    state["orders"] = [("458919", "C21"), ("458921", "C23"), ("458923", "C24"), ("458924", "C25")]
    button.write_journal(tmp_path / "out" / "journal.csv", button.journal_rows(
        "2026-10-12 13:36", "orders-2026-10-12-13-29-03.xlsx", [o for o, _ in state["orders"]],
        dict(state["orders"]), [], "OK", "fichier écrit"))
    state["shop"] = FakeShop(refuse={"458921"}, dead={"458923"}, raisons={"458921": REFUS_30312},
                             carriers={"458921": "colissimo"})
    r = c.post("/transporteur/imprimer", json={"commandes": [o for o, _ in state["orders"]], "creer": True}).json()
    assert [f["commande"] for f in r["faites"]] == ["458919"] and "30312" in r["problems"][0]   # the page: as before
    tete, rows = journal_transporteur(tmp_path)
    assert tete == "date;export;commande;bac;transporteur;résultat;suivi;raison"
    assert all(re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", x[0]) and x[1] == "orders-2026-10-12-13-29-03.xlsx"
               for x in rows)
    assert [x[2:] for x in rows] == [
        ["458919", "C21", "chronopost", "créée", "XT458919", ""],
        ["458921", "C23", "colissimo", "refusée", "", REFUS_30312],
        ["458923", "C24", "chronopost", "peut-être réservée", "", "la boutique ne répond plus (timed out). Arrêté ici"],
        ["458924", "C25", "chronopost", "pas demandée", "", "la boutique ne répondait plus : arrêté avant elle"]]
    log = [ligne for ligne in capsys.readouterr().out.splitlines() if " transporteur : " in ligne]
    assert len(log) == 4 and all(re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d transporteur : commande ", x) for x in log)
    assert log[1].endswith(f"commande 458921 bac C23 colissimo : refusée ({REFUS_30312})")
    assert "suivi XT458919" in log[0]

    # a reprint, and a booking whose label did not come out: each its own row
    state["shop"] = FakeShop(booked={"458919"})
    c.post("/transporteur/imprimer", json={"commandes": ["458919"], "creer": False})
    state["print_fails"] = True
    c.post("/transporteur/imprimer", json={"commandes": ["458924"], "creer": True})
    assert [x[2:6] for x in journal_transporteur(tmp_path)[1][4:]] == [
        ["458919", "C21", "chronopost", "réimprimée"], ["458924", "C25", "chronopost", "créée, PAS imprimée"]]


def test_an_order_out_of_the_sheet_gets_its_export_and_bin_from_journal_csv(route, tmp_path):
    """« Réimprimer une ancienne commande » books one order the sheet no longer holds: its row still says
    which export prepared it and its bin."""
    from cbdoo.poste import button

    c, state, _ = route
    button.write_journal(tmp_path / "out" / "journal.csv", button.journal_rows(
        "2026-10-12 07:36", "orders-2026-10-12-07-27-49.xlsx", ["458883"], {"458883": "B47"}, [], "OK", "fichier écrit"))
    state["shop"] = FakeShop(carriers={"458883": "gls"})
    r = c.post("/transporteur/imprimer", json={"commandes": ["458883"], "creer": True, "hors_export": True}).json()
    assert r["ok"]
    assert [x[1:6] for x in journal_transporteur(tmp_path)[1]] == [
        ["orders-2026-10-12-07-27-49.xlsx", "458883", "B47", "chronopost", "créée"]]


def test_a_journal_that_cannot_be_written_never_fails_the_booking(route, tmp_path, capsys):
    """transporteur_journal.csv open in Excel (here: a folder in its place): the parcels are booked and
    printed as before, station.log says the journal missed them."""
    c, state, _ = route
    (tmp_path / "out" / "transporteur_journal.csv").mkdir(parents=True)
    r = c.post("/transporteur/imprimer", json={"commandes": ["101", "102"], "creer": True}).json()
    assert r["ok"] and r["problems"] == [] and state["shop"].made == ["101", "102"] and len(state["jobs"]) == 1
    out = capsys.readouterr().out
    assert "commande 101 bac A11 chronopost : créée" in out and "transporteur_journal.csv pas écrit" in out
    state["printer"] = None   # refused before anything is booked: said in station.log too
    assert c.post("/transporteur/imprimer", json={"commandes": ["103"], "creer": True}).json()["rien_reserve"]
    assert "transporteur : rien de créé pour 103 : Imprimante EXPÉDITION introuvable" in capsys.readouterr().out


def test_orders_come_from_the_sheet_in_active_bin_order(monkeypatch):
    from cbdoo.poste import button

    class Sheet:
        titles = list(button.TABS.values())

        def get_many(self, ranges):
            return [[["A11"], ["A12"], ["B11"]],
                    [["453641", "B11"], ["453640", "A12" + button.GIFT], ["453639", "A11"], ["", "A13"]]]

    monkeypatch.setattr(api, "_etiquettes_setup", lambda: (button, {"x": 1}, Sheet(), False))
    cfg, commandes = api._commandes_du_jour()
    assert cfg == {"x": 1}
    assert commandes == [("453639", "A11"), ("453640", "A12"), ("453641", "B11")]


def test_every_id_the_page_reaches_for_exists():
    src = (Path(api.WEB) / "etiquettes.html").read_text(encoding="utf-8")
    have = set(re.findall(r'id="([^"]+)"', src))
    wanted = set(re.findall(r'\$\("([A-Za-z0-9_-]+)"\)', src))
    assert wanted and not wanted - have, sorted(wanted - have)
    assert "innerHTML" not in src


def test_the_plugin_zip_bakes_one_token_and_keeps_it(tmp_path, monkeypatch):
    import make_plugin_zip as m

    loader = (m.SRC / f"{m.SLUG}.php").read_text(encoding="utf-8")
    code = (m.SRC / m.CODE).read_text(encoding="utf-8")
    assert len(m.PLACEHOLDER) < 20 and "strlen($token) < 20" in code   # unbaked = refuses everything
    assert "Update URI: false" in loader and "Plugin Name:" in loader
    # the loader is all a shop request reads: no hook, and the code only behind the action test
    assert "add_action" not in loader and m.PLACEHOLDER not in loader
    assert loader.index("=== 'cbdoo_label'") < loader.index("require __DIR__ . '/etiquettes.php'")
    woo = tmp_path / "woo.json"
    woo.write_text(json.dumps({"url": "https://cbdoo.fr", "key": "k", "secret": "s"}))
    monkeypatch.setattr(m, "WOO", woo)
    assert m.main() == 0
    token = json.loads(woo.read_text())["etiquettes_token"]
    assert len(token) >= 40 and json.loads(woo.read_text())["key"] == "k"
    z = zipfile.ZipFile(tmp_path / "cbdoo-etiquettes-transporteur.zip")
    assert sorted(z.namelist()) == ["cbdoo-etiquettes-transporteur/cbdoo-etiquettes-transporteur.php",
                                    "cbdoo-etiquettes-transporteur/etiquettes.php"]
    php = z.read("cbdoo-etiquettes-transporteur/etiquettes.php").decode()
    assert f"$token = '{token}';" in php and m.PLACEHOLDER not in php
    assert z.read("cbdoo-etiquettes-transporteur/cbdoo-etiquettes-transporteur.php").decode() == loader
    m.main()
    assert json.loads(woo.read_text())["etiquettes_token"] == token   # rebuilt: same token


PHP = shutil.which("php")
WP = Path(__file__).resolve().parent.parent / "wordpress"
STUB = r"""<?php
define('ABSPATH', '/');
$hooks = [];
function add_action($h, $f) { global $hooks; $hooks[] = $h; }
$_POST = ['action' => $argv[1]];
include $argv[2];
echo json_encode(['hooks' => $hooks, 'files' => array_map('basename', array_slice(get_included_files(), 1))]);
"""


@pytest.mark.skipif(PHP is None, reason="no php on this PC")
def test_the_shop_reads_one_tiny_file_and_registers_nothing(tmp_path):
    """What a customer's page pays for the plugin: the loader, nothing else, no hook."""
    stub = tmp_path / "stub.php"
    stub.write_text(STUB)
    loader = str(WP / "cbdoo-etiquettes-transporteur" / "cbdoo-etiquettes-transporteur.php")

    def run(action):
        out = subprocess.run([PHP, str(stub), action, loader], capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    for action in ("", "heartbeat", "woocommerce_add_to_cart"):
        assert run(action) == {"hooks": [], "files": ["cbdoo-etiquettes-transporteur.php"]}
    awake = run("cbdoo_label")
    assert awake["hooks"] == ["admin_post_nopriv_cbdoo_label", "admin_post_cbdoo_label"]
    assert awake["files"] == ["cbdoo-etiquettes-transporteur.php", "etiquettes.php"]


@pytest.mark.skipif(PHP is None, reason="no php on this PC")
def test_a_gls_label_survives_glss_own_catch():
    """GLS answers by wp_die() inside its own try/catch (Exception): wordpress/localtest/gls_die.php."""
    r = subprocess.run([PHP, str(WP / "localtest" / "gls_die.php")], capture_output=True, text=True)
    assert r.returncode == 0 and "ALL PASS" in r.stdout, r.stdout + r.stderr


def test_size_and_shift_are_set_on_the_page_and_the_print_uses_them(route):
    c, state, _ = route
    # the bench Zebra's follow the main one's until set (2026-11-17)
    meme = {"taille": 92.0, "droite_mm": 3.0, "taille_poste": 92.0, "droite_mm_poste": 3.0}
    assert c.get("/transporteur/reglages").json() == meme
    assert c.get("/transporteur/etat").json()["reglages"] == meme
    r = c.post("/transporteur/reglages", json={"taille": 94, "droite_mm": -4.5}).json()
    assert r == {"ok": True, "taille": 94.0, "droite_mm": -4.5, "taille_poste": 94.0, "droite_mm_poste": -4.5}
    state["shop"].booked.add("101")
    c.post("/transporteur/imprimer", json={"commandes": ["101"], "creer": False})
    nom, pdfs, echelle, rotation, decalage = state["jobs"][-1]
    assert (round(echelle, 2), rotation, decalage) == (0.94, 180, (-4.5, 0.0))
    rep = c.post("/transporteur/imprimer", json={"commandes": ["101"], "creer": False}).json()["rapport"]
    # shown under the print, with the Zebra it went to (2026-11-17)
    assert rep.startswith(f"{nom} : taille 94.0 %, décalage -4.5 mm · page du pilote 98.0"), rep
    for bad in ({"taille": 9, "droite_mm": 0}, {"taille": 92, "droite_mm": -80}):
        assert c.post("/transporteur/reglages", json=bad).json()["ok"] is False
    assert c.get("/transporteur/reglages").json() == {"taille": 94.0, "droite_mm": -4.5, "taille_poste": 94.0,
                                                    "droite_mm_poste": -4.5}   # a refusal keeps the last


def test_the_bench_zebra_has_its_own_size_and_shift(route, tmp_path, monkeypatch):
    # Saad, 2026-11-17: at 92 % +3 mm the main EXPÉDITION is right and the bench's EXPÉDITION POSTE leaves space
    c, _, _ = route
    monkeypatch.setattr(api, "_reglages_path", lambda: tmp_path / "transporteur_reglages.json")
    r = c.get("/transporteur/reglages").json()
    assert (r["taille_poste"], r["droite_mm_poste"]) == (r["taille"], r["droite_mm"])   # the main one's until set
    r = c.post("/transporteur/reglages", json={"taille": 92, "droite_mm": 3, "taille_poste": 100, "droite_mm_poste": -2}).json()
    assert r["ok"] is True and api._reglage() == (92, 3) and api._reglage(poste=True) == (100, -2)
    # the main line alone (a station page without the bench's Zebra) leaves the bench's as it is
    c.post("/transporteur/reglages", json={"taille": 95, "droite_mm": 2})
    assert api._reglage() == (95, 2) and api._reglage(poste=True) == (100, -2)
    assert c.post("/transporteur/reglages", json={"taille": 95, "droite_mm": 2, "taille_poste": 200}).json()["ok"] is False
    assert api._reglage(poste=True) == (100, -2)   # refused: nothing changed
    # the bin scan, the tablet's reprint and « Au poste » print with the bench's
    vus = []
    monkeypatch.setattr(api.transporteur if hasattr(api, "transporteur") else __import__("cbdoo.transporteur").transporteur,
                        "imprimer", lambda nom, pdfs, echelle, rotation, decalage: vus.append((nom, echelle, decalage[0])))
    api._imprimer_pdf_poste({}, "ZDesigner EXPEDITION POSTE", b"%PDF-x")
    assert vus == [("ZDesigner EXPEDITION POSTE", 1.0, -2)]
