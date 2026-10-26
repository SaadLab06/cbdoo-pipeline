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
