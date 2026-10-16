"""Tailscale in the station's health line (2026-10-12 report, plan item 14).

Catherine's link is the laptop's Tailscale Funnel: on 9 Oct her link was dead for at least half an
hour while the bench worked, and nothing on the laptop said whether Tailscale was even up. One
`tailscale status --json` a minute, in its own thread, and the line says what it found.
"""

import json
import subprocess
import threading
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient   # noqa: E402

from cbdoo import api                        # noqa: E402

# the keys `tailscale status --json` really gives (Tailscale 1.8x on Windows), trimmed to what is read
EN_LIGNE = json.dumps({"Version": "1.88.1", "BackendState": "Running", "TailscaleIPs": ["100.101.102.103"],
                       "Self": {"HostName": "LUMECAV", "DNSName": "lumecav.tail1234.ts.net.", "OS": "windows",
                                "Online": True, "Active": True},
                       "Peer": {"nodekey:abc": {"HostName": "Saad’s iPhone", "Online": False}}})


class Fin(BaseException):
    pass


def _lancer(stdout="", stderr="", returncode=0, leve=None, vus=None):
    def lancer(args, **kw):
        if vus is not None:
            vus.append((args, kw))
        if leve is not None:
            raise leve
        return SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)
    return lancer


def test_the_state_is_backendstate_and_self_online():
    assert api._etat_tailscale(EN_LIGNE) == "Running en ligne"
    assert api._etat_tailscale(json.dumps({"BackendState": "NeedsLogin", "Self": {"Online": False}})) == \
        "NeedsLogin hors ligne"
    # a stopped Tailscale (tailscale down) still answers, without a Self that is online
    assert api._etat_tailscale(json.dumps({"BackendState": "Stopped", "Self": None})) == "Stopped hors ligne"
    assert api._etat_tailscale("{}") == "? hors ligne"
    with pytest.raises(ValueError):
        api._etat_tailscale("failed to connect to local Tailscale service; is Tailscale running?")
    with pytest.raises(ValueError):
        api._etat_tailscale("[]")


def test_one_short_cli_call_never_a_raise():
    vus = []
    exe = r"C:\Program Files\Tailscale\tailscale.exe"
    assert api._lire_tailscale(_lancer(EN_LIGNE, vus=vus), lambda: exe) == "Running en ligne"
    (args, kw), = vus
    assert args == [exe, "status", "--json"] and kw["timeout"] == api.TAILSCALE_S <= 5
    assert kw["capture_output"] and kw["encoding"] == "utf-8" and kw["errors"] == "replace"
    # no Tailscale on this machine (Program Files and PATH both empty): said, nothing run
    assert api._lire_tailscale(_lancer(leve=AssertionError("never run")), lambda: None) == "absent"
    # its service stopped: the CLI writes why on stderr, exit 1, no JSON
    arrete = "failed to connect to local Tailscale service; is Tailscale running?\n"
    assert api._lire_tailscale(_lancer("", arrete, 1), lambda: exe) == f"KO ({arrete.strip()[:60]})"
    assert api._lire_tailscale(_lancer("", "", 3), lambda: exe) == "KO (code 3)"
    # a CLI that hangs is killed at the timeout, one that cannot start is said
    pendu = subprocess.TimeoutExpired([exe], api.TAILSCALE_S)
    assert api._lire_tailscale(_lancer(leve=pendu), lambda: exe) == "KO (pas de reponse en 5 s)"
    assert api._lire_tailscale(_lancer(leve=PermissionError(13, "Accès refusé")), lambda: exe).startswith(
        "KO (PermissionError: ")


def test_the_watch_marks_when_it_changes_and_survives_anything():
    def veille(reponses):
        etat, vus, suite = {"etat": None, "depuis": None}, [], iter(reponses)

        def lire():
            r = next(suite)
            if isinstance(r, Exception):
                raise r
            return r

        def dormir(s):
            assert s == 60.0
            vus.append(dict(etat))
            if len(vus) == len(reponses):
                raise Fin
        with pytest.raises(Fin):
            api._veiller_tailscale(dormir, lire, etat)
        return vus

    vus = veille(["Running en ligne", "NeedsLogin hors ligne", "NeedsLogin hors ligne", RuntimeError("x"),
                  "Running en ligne"])
    assert [v["etat"] for v in vus] == ["Running en ligne", "NeedsLogin hors ligne", "NeedsLogin hors ligne",
                                        "? (RuntimeError)", "Running en ligne"]
    assert vus[0]["depuis"] is None                                   # a healthy start: nothing to say
    assert vus[1]["depuis"] and vus[2]["depuis"] == vus[1]["depuis"]  # when it went, kept while it stays
    vus = veille(["absent"])                                          # not healthy from the start: said
    assert vus[0] == {"etat": "absent", "depuis": vus[0]["depuis"]} and vus[0]["depuis"]


def test_the_health_line_reads_the_last_state_and_never_runs_the_cli(monkeypatch):
    monkeypatch.setattr(api, "poste", None)
    monkeypatch.setattr(api, "_internet", {"ok": True, "depuis": None, "erreur": ""})
    monkeypatch.setattr(api, "_lire_tailscale", lambda *a, **k: pytest.fail("the line ran the CLI"))
    monkeypatch.setattr(api, "_lien_fil", None)   # Catherine's link comes after it (test_lien_catherine.py)
    for etat, dit in [({"etat": None, "depuis": None}, "tailscale ?"),
                      ({"etat": "Running en ligne", "depuis": None}, "tailscale Running en ligne"),
                      ({"etat": "NeedsLogin hors ligne", "depuis": "09:59:12"},
                       "tailscale NeedsLogin hors ligne depuis 09:59:12"),
                      ({"etat": "absent", "depuis": "07:40:01"}, "tailscale absent depuis 07:40:01")]:
        monkeypatch.setattr(api, "_tailscale", etat)
        ligne = api._ligne_sante()
        assert ligne.endswith(", internet ok, " + dit + ", lien -"), ligne
        assert "\n" not in ligne and len(ligne) < 300


def test_the_tailscale_watch_starts_once(tmp_path, monkeypatch):
    from cbdoo.service import Config, LineService

    monkeypatch.setattr(api, "line", LineService(Config(db_path=str(tmp_path / "api.db"),
                                                        photos_dir=str(tmp_path / "photos"), dry_run=True)))
    for _ in range(2):   # the app started twice (lifespan): one thread
        with TestClient(api.app):
            pass
    fils = [t for t in threading.enumerate() if t.name == "cbdoo-tailscale"]
    assert len(fils) == 1 and fils[0].daemon
