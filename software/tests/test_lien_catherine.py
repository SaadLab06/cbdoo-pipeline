"""Catherine's link asked from the internet (2026-10-16).

That night the Tailscale Funnel's public name vanished while `tailscale status` said Running and online,
and the link opened fine on the laptop itself (it reaches itself without going out): only Catherine knew,
the next morning. Her link is now the Cloudflare tunnel controle.lume33.cloud; the station asks it once a
minute without the key and counts it alive only when its own gate (distant.Porte) is what refuses it.
"""

import io
import itertools
import json
import os
import threading
import urllib.error
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient   # noqa: E402

from cbdoo import api                        # noqa: E402

PORTE = b'{"detail":"Lien invalide ou expire"}'   # what distant.Porte._refuser sends


class Fin(BaseException):
    pass


def _ouvrir(code=None, corps=b"", leve=None, vus=None, entetes=None, corps_casse=False):
    """urlopen's stand-in: an HTTPError for a 4xx/5xx, as the real one raises, else a response."""
    def ouvrir(req, timeout):
        if vus is not None:
            vus.append((req, timeout))
        if leve is not None:
            raise leve
        if code >= 400:
            e = urllib.error.HTTPError(req.full_url, code, "x", entetes or {}, io.BytesIO(corps))
            if corps_casse:
                e.read = lambda n=-1: (_ for _ in ()).throw(ConnectionResetError("reset"))
            raise e
        r = SimpleNamespace(status=code, headers=entetes or {}, read=lambda n=-1: corps[:n])
        return type("Avec", (), {"__enter__": lambda s: r, "__exit__": lambda s, *a: False})()
    return ouvrir


def _version(pid):
    return json.dumps({"exe": "x", "pid": pid, "demarre": "2026-10-16 12:00:00"}).encode()


def test_alive_only_when_this_very_process_answers_her_key():
    vus = []
    lire = lambda o: api._lire_lien("controle.lume33.cloud", o, cle="CLE")   # noqa: E731
    assert lire(_ouvrir(200, _version(os.getpid()), vus=vus)) == ""
    (req, timeout), = vus
    # her key in the cookie, never in a URL Cloudflare logs; /version is one of the paths it opens
    assert req.full_url == "https://controle.lume33.cloud/version" and "CLE" not in req.full_url
    assert req.get_header("Cookie") == "cbdoo_cle=CLE" and timeout == api.LIEN_S
    # Cloudflare refuses Python's default User-Agent with its OWN 403 (error 1010, seen 2026-10-16)
    assert req.get_header("User-agent") == api.LIEN_UA and "Python" not in api.LIEN_UA
    # the link reaches A station but not this one: a test machine probing the bench, a second connector
    assert lire(_ouvrir(200, _version(os.getpid() + 1))) == f"un autre poste repond (pid {os.getpid() + 1})"
    assert lire(_ouvrir(403, PORTE)) == "cle refusee par le poste"
    assert lire(_ouvrir(200, b"<html>")) == "HTTP 200 sans le poste"
    assert lire(_ouvrir(403, b"error code: 1010\n")) == "HTTP 403"
    # the tunnel down (Cloudflare 530/502): dead for her, even when its body cannot be read
    assert lire(_ouvrir(530, b"error code: 1033")) == "HTTP 530"
    assert lire(_ouvrir(502, corps_casse=True)) == "HTTP 502"
    # no DNS, no internet: said, never raised
    dit = lire(_ouvrir(leve=urllib.error.URLError("[Errno 11001] getaddrinfo failed")))
    assert dit.startswith("URLError: ") and "11001" in dit
    assert lire(_ouvrir(leve=TimeoutError("timed out"))) == "TimeoutError: timed out"


def test_cannot_tell_is_not_cut():
    jamais = _ouvrir(leve=AssertionError("never asked"))
    # Cloudflare stopped the probe itself (a challenge her browser passes): unknown, not « coupé »
    assert api._lire_lien("h", _ouvrir(403, b"<html>", entetes={"cf-mitigated": "challenge"}), cle="CLE") is None
    assert api._lire_lien("", jamais, cle="CLE") is None     # no public address
    assert api._lire_lien("h", jamais, cle="") is None       # no remote door, so no key


def test_the_tunnel_service_is_named_when_the_link_is_down():
    def lancer(stdout="", code=0, leve=None):
        def f(args, **kw):
            assert args == ["sc", "query", "Cloudflared"] and kw["timeout"] <= 5
            if leve:
                raise leve
            return SimpleNamespace(stdout=stdout, returncode=code)
        return f
    tourne = ("SERVICE_NAME: Cloudflared\n        TYPE               : 10  WIN32_OWN_PROCESS\n"
              "        STATE              : 4  RUNNING\n")
    assert api._service_cloudflared(lancer(tourne)) == "RUNNING"
    assert api._service_cloudflared(lancer(tourne.replace("4  RUNNING", "1  STOPPED"))) == "STOPPED"
    # a French Windows translates the labels, never the state names
    francais = "NOM_SERVICE: Cloudflared\n        TYPE               : 10  WIN32_OWN_PROCESS\n" \
               "        ÉTAT               : 1  STOPPED\n"
    assert api._service_cloudflared(lancer(francais)) == "STOPPED"
    absent = "[SC] OpenService échec(s) 1060 :\n\nLe service spécifié n'existe pas en tant que service installé."
    assert api._service_cloudflared(lancer(absent, 1060)) == "absent"
    assert api._service_cloudflared(lancer(leve=FileNotFoundError())) == "? (FileNotFoundError)"


def test_the_watch_waits_for_two_misses_says_since_the_first_and_tells_the_bench(monkeypatch, capsys):
    heures = itertools.count(1)
    monkeypatch.setattr(api.time, "strftime", lambda fmt, *a: f"10:00:{next(heures):02d}")

    def veille(reponses, banc):
        etat = {"ok": None, "depuis": None, "erreur": "", "rates": 0, "rate_a": None}
        vus, suite = [], iter(reponses)

        def lire(hote):
            assert hote == "controle.lume33.cloud"
            r = next(suite)
            if isinstance(r, Exception):
                raise r
            return r

        def dormir(s):
            assert s == 60.0
            vus.append((dict(etat), banc.lien))
            if len(vus) == len(reponses):
                raise Fin
        with pytest.raises(Fin):
            api._veiller_lien(dormir, lire, lambda: "STOPPED", lambda: "controle.lume33.cloud", etat,
                              lambda: banc)
        return vus

    banc = SimpleNamespace(lien=None)
    vus = veille(["", "HTTP 530", "", "HTTP 530", "HTTP 530", RuntimeError("x"), ""], banc)
    ok = [v["ok"] for v, _ in vus]
    assert ok == [True, True, True, True, False, False, True]   # one miss alone paints nothing
    assert [b for _, b in vus][:4] == [None] * 4
    coupe, banc_coupe = vus[4]
    # since the FIRST of the two misses, cut to minutes for the bench; the service says which side
    assert coupe["depuis"] == vus[3][0]["rate_a"] and banc_coupe == {"depuis": coupe["depuis"][:5]}
    assert coupe["erreur"] == "HTTP 530, service Cloudflared STOPPED"
    assert vus[5][0]["depuis"] == coupe["depuis"] and vus[5][0]["erreur"].startswith("? (RuntimeError)")
    back, banc_back = vus[6]
    assert back["ok"] is True and back["erreur"] == "" and banc_back is None and back["depuis"] != coupe["depuis"]
    log = capsys.readouterr().out
    assert f"lien de Catherine : COUPE depuis {coupe['depuis']} (HTTP 530, service Cloudflared STOPPED)" in log
    assert log.count("lien de Catherine : ") == 2 and "lien de Catherine : OK" in log   # changes only

    # dead from the start: nothing on the first miss (could be a blip), said on the second
    vus = veille(["URLError: x", "URLError: x"], SimpleNamespace(lien=None))
    assert [v["ok"] for v, _ in vus] == [None, False] and vus[1][1] is not None

    # cut, then Cloudflare challenges the probe: not known any more, the band goes, said once
    capsys.readouterr()
    vus = veille(["HTTP 530", "HTTP 530", None, None, ""], SimpleNamespace(lien=None))
    assert [v["ok"] for v, _ in vus] == [None, False, None, None, True]
    assert vus[2] == ({"ok": None, "depuis": None, "erreur": "", "rates": 0, "rate_a": None}, None)
    log = capsys.readouterr().out
    assert log.count("impossible a verifier") == 1 and log.count("lien de Catherine : OK") == 0


def test_the_watch_goes_on_with_no_bench_built_yet():
    etat = {"ok": None, "depuis": None, "erreur": "", "rates": 0, "rate_a": None}
    tours = []

    def dormir(s):
        tours.append(dict(etat))
        if len(tours) == 3:
            raise Fin
    with pytest.raises(Fin):
        api._veiller_lien(dormir, lambda h: "HTTP 530", lambda: "RUNNING", lambda: "h", etat, lambda: None)
    assert [t["ok"] for t in tours] == [None, False, False]


def test_the_health_line_says_the_link(monkeypatch):
    monkeypatch.setattr(api, "poste", None)
    monkeypatch.setattr(api, "_internet", {"ok": True, "depuis": None, "erreur": ""})
    monkeypatch.setattr(api, "_tailscale", {"etat": "Running en ligne", "depuis": None})
    monkeypatch.setattr(api, "_lien_fil", None)
    assert api._ligne_sante().endswith(", tailscale Running en ligne, lien -")   # from source: not asked
    monkeypatch.setattr(api, "_lien_fil", object())
    for etat, dit in [({"ok": None, "depuis": None, "erreur": ""}, "lien ?"),
                      ({"ok": True, "depuis": None, "erreur": ""}, "lien ok"),
                      ({"ok": True, "depuis": "10:31:10", "erreur": ""}, "lien ok depuis 10:31:10"),
                      ({"ok": False, "depuis": "04:12:00", "erreur": "HTTP 530, service Cloudflared RUNNING"},
                       "lien COUPE depuis 04:12:00 (HTTP 530, service Cloudflared RUNNING)")]:
        monkeypatch.setattr(api, "_lien", etat)
        ligne = api._ligne_sante()
        assert ligne.endswith(", " + dit), ligne
        assert "\n" not in ligne


def test_lien_gives_the_cloudflare_link_and_the_funnel_as_the_spare(monkeypatch):
    from cbdoo import distant
    monkeypatch.setattr(api.app.state, "cle_distante", "CLE", raising=False)
    monkeypatch.setattr(api.app.state, "cle_sav", "JAY", raising=False)
    monkeypatch.setattr(distant, "adresse_funnel", lambda port: "logistique.tailec6c3a.ts.net")
    monkeypatch.setattr(api, "_hote_public", lambda: "controle.lume33.cloud")
    monkeypatch.setattr(api, "_lien_fil", None)
    d = api.lien()
    assert d["pret"] and d["url"] == "https://controle.lume33.cloud/controle?k=CLE"
    assert d["url_sav"] == "https://controle.lume33.cloud/sav?k=JAY"
    assert d["secours"] == "https://logistique.tailec6c3a.ts.net/controle?k=CLE"
    assert d["verifie"] is None   # not asked from outside (yet)
    monkeypatch.setattr(api, "_lien_fil", object())
    monkeypatch.setattr(api, "_lien", {"ok": False, "depuis": "04:12:00", "erreur": "HTTP 530", "rates": 3})
    assert api.lien()["verifie"] == {"ok": False, "depuis": "04:12:00", "erreur": "HTTP 530"}
    # no public address set (a checkout): the Funnel is the link, as before, and no spare
    monkeypatch.setattr(api, "_hote_public", lambda: "")
    d = api.lien()
    assert d["url"] == "https://logistique.tailec6c3a.ts.net/controle?k=CLE" and d["secours"] is None
    # Funnel down too: no link printed at all rather than one that answers nothing
    monkeypatch.setattr(distant, "adresse_funnel", lambda port: None)
    d = api.lien()
    assert not d["pret"] and d["url"] is None and d["secours"] is None


def test_the_public_address_defaults_to_the_tunnel_in_the_exe_only(monkeypatch):
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: {})
    monkeypatch.delattr(api.sys, "frozen", raising=False)
    assert api._hote_public() == ""                      # a checkout: its key is not the shop's
    monkeypatch.setattr(api.sys, "frozen", True, raising=False)
    assert api._hote_public() == "controle.lume33.cloud"
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: {"lien_public": " autre.exemple.fr "})
    assert api._hote_public() == "autre.exemple.fr"
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: {"lien_public": "https://controle.lume33.cloud/"})
    assert api._hote_public() == "controle.lume33.cloud"   # typed as a link, still the host
    monkeypatch.setattr(api, "_cfg_etiquettes", lambda: {"lien_public": ""})
    assert api._hote_public() == ""                      # switched off by hand

    def illisible():
        raise ValueError("config.json illisible")
    monkeypatch.setattr(api, "_cfg_etiquettes", illisible)
    assert api._hote_public() == "controle.lume33.cloud"


def test_the_bench_state_carries_the_link(tmp_path):
    from cbdoo import db
    from cbdoo.poste import Poste
    p = Poste(db.connect(str(tmp_path / "p.db")), str(tmp_path / "photos"))
    assert p.etat()["lien"] is None
    p.lien = {"depuis": "04:12"}
    assert p.etat()["lien"] == {"depuis": "04:12"}


def test_the_watch_starts_once_and_only_with_a_public_address(tmp_path, monkeypatch):
    from cbdoo.service import Config, LineService

    monkeypatch.setattr(api, "line", LineService(Config(db_path=str(tmp_path / "api.db"),
                                                        photos_dir=str(tmp_path / "photos"), dry_run=True)))
    arret = threading.Event()
    monkeypatch.setattr(api, "_veiller_lien", lambda: arret.wait())   # no network in a test
    monkeypatch.setattr(api, "_lien_fil", None)
    try:
        monkeypatch.setattr(api, "_hote_public", lambda: "")
        with TestClient(api.app):
            pass
        assert api._lien_fil is None   # from source: nothing asked
        monkeypatch.setattr(api, "_hote_public", lambda: "controle.lume33.cloud")
        for _ in range(2):   # the app started twice (lifespan): one thread
            with TestClient(api.app):
                pass
        fils = [t for t in threading.enumerate() if t.name == "cbdoo-lien" and t.is_alive()]
        assert len(fils) == 1 and fils[0].daemon and fils[0] is api._lien_fil
    finally:
        arret.set()
