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
def _pas_d_imprimantes(monkeypatch):
    """No test sees this PC's real printer queues (review 2026-11-13): on the station laptop a real
    "ZDesigner EXPÉDITION POSTE" would win the bench's lookup. A test wanting some patches its own."""
    from cbdoo import zpl
    monkeypatch.setattr(zpl, "windows_printers", lambda: [])
