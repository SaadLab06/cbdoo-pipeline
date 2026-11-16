"""Shared by every test file."""
import pytest


@pytest.fixture(autouse=True)
def _pas_de_crm(monkeypatch):
    """No test ever sends fixture orders to the real CRM, whatever the developer's config.json says
    (2026-10-20): the CRM queue is off unless a test puts its own in api._crm_file."""
    try:
        from cbdoo import api
    except ImportError:   # no fastapi here: nothing to switch off
        return
    monkeypatch.setattr(api, "_crm_file", [None, True])


@pytest.fixture(autouse=True)
def _reglages_a_part(monkeypatch, tmp_path):
    """The bench's switches and the device journal (appareils_journal.txt, beside poste_options.json) in the test's
    own folder (2026-11-16): a test that opens a bench socket or flips a switch never writes into the checkout's
    data folder, nor reads the developer's own switches. A test wanting another place patches its own."""
    try:
        from cbdoo import api
    except ImportError:
        return
    monkeypatch.setattr(api, "_options_path", lambda: tmp_path / "poste_options.json")


@pytest.fixture(autouse=True)
def _pas_d_imprimantes(monkeypatch):
    """No test sees this PC's real printer queues (review 2026-11-13): on the station laptop a real
    "ZDesigner EXPÉDITION POSTE" would win the bench's lookup. A test wanting some patches its own."""
    from cbdoo import zpl
    monkeypatch.setattr(zpl, "windows_printers", lambda: [])
