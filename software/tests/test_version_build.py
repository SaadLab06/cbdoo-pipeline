"""/version names the pages it serves (verify2 upgrade-db#1, 2026-10-12).

After the install, the tablet (Fully Kiosk) and Catherine's open /controle kept the old pages, so the
evening's bench and control features stayed invisible until someone thought of reloading them. Each page
now compares /version's `build` with the one it opened with and reloads itself once when it changes:
`build` must stay the same while the pages do, and change with any page or zoom.js.
"""
import pytest

pytest.importorskip("fastapi")


def test_build_is_stable_and_follows_the_pages(tmp_path, monkeypatch):
    from cbdoo import api

    v = api.version()
    assert v["build"] and v["build"] == api.version()["build"], "the same pages: the same build"
    assert {"exe", "construit", "installe", "pages", "controle", "setup", "pid", "demarre"} <= set(v)

    web = tmp_path / "web"
    web.mkdir()
    (web / "poste.html").write_text("<p>v1</p>", encoding="utf-8")
    (web / "zoom.js").write_text("// v1", encoding="utf-8")
    (web / "notes.txt").write_text("not a page", encoding="utf-8")
    monkeypatch.setattr(api, "WEB", web)
    un = api.version()["build"]
    assert un and un != v["build"]
    (web / "notes.txt").write_text("changed, still not a page", encoding="utf-8")
    assert api.version()["build"] == un, "only what the pages load counts"
    (web / "zoom.js").write_text("// v2", encoding="utf-8")
    deux = api.version()["build"]
    assert deux != un, "the photo viewer the pages share"
    (web / "controle.html").write_text("<p>new</p>", encoding="utf-8")
    assert api.version()["build"] not in (un, deux), "a new page"


def test_no_build_rather_than_an_error(tmp_path, monkeypatch):
    """A web folder that cannot be read: /version still answers, the pages then never reload."""
    from cbdoo import api

    monkeypatch.setattr(api, "WEB", tmp_path / "absent")
    v = api.version()
    assert v["build"] is None
    assert v["controle"] is False
