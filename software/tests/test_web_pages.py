"""Static integrity of the four station pages.

These files have no test framework and no build step, so nothing ever checked them.
That is how `mark("net", ...)` shipped while `#f-net` did not exist: the null deref
threw, the page's own `.catch()` swallowed it, and section 5 of the install check
reported "Serveur injoignable" on a check that had just succeeded. 102 backend tests
could not see it.

Nothing here renders a page. Every check is a question answerable from the file: does
the thing the JS reaches for exist in the markup it ships with.
"""

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "web"
PAGES = ["ship.html", "view.html", "fill.html", "devices.html", "check.html", "poste.html"]


def read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def ids_in(src: str) -> set[str]:
    # ids in the markup, plus any the JS creates at runtime (view.html rebuilds #sub)
    return set(re.findall(r'id="([^"]+)"', src)) | set(re.findall(r'\.id\s*=\s*"([^"]+)"', src))


@pytest.mark.parametrize("page", PAGES)
def test_every_id_the_js_reaches_for_exists(page):
    src = read(page)
    have = ids_in(src)
    missing = {sel for sel in re.findall(r'\$\("#([A-Za-z0-9_-]+)"\)', src) if sel not in have}
    assert not missing, f"{page}: JS selects ids that no element has: {sorted(missing)}"


def test_every_devices_check_has_the_elements_mark_touches():
    """mark(key, ...) writes to #c-<key>, #n-<key> and #f-<key>. A check missing any of
    them is a null deref that the promise chain turns into a false error message."""
    src = read("devices.html")
    have = ids_in(src)
    keys = set(re.findall(r'mark\("([a-z]+)"', src))
    assert keys, "no mark() calls found; did the check page change shape?"

    # c- and n- are mandatory: mark() writes them unconditionally
    for key in sorted(keys):
        assert f"c-{key}" in have, f'mark("{key}") writes #c-{key}, which does not exist'
        assert f"n-{key}" in have, f'mark("{key}") writes #n-{key}, which does not exist'

    # f- is optional, but ONLY because mark() guards on it. If that guard goes, every
    # check without a fix line breaks again, so pin the guard itself.
    optional_f = {k for k in keys if f"f-{k}" not in have}
    if optional_f:
        assert re.search(r'const f = \$\("#f-" \+ id\);\s*\n\s*if \(!f\) return;', src), (
            f"checks {sorted(optional_f)} have no #f- element, so mark() must guard "
            f"on it being null before writing .hidden"
        )


@pytest.mark.parametrize("page", PAGES)
def test_css_variables_are_all_defined(page):
    """A var() with no definition silently renders as nothing: white text on white,
    or an invisible status colour."""
    src = read(page)
    defined = set(re.findall(r'(--[a-z-]+)\s*:', src))
    used = set(re.findall(r'var\((--[a-z-]+)\)', src))
    assert not (used - defined), f"{page}: undefined CSS vars: {sorted(used - defined)}"


@pytest.mark.parametrize("page", PAGES)
def test_style_block_is_balanced(page):
    """The classic reskin typo: one dropped brace silently kills every rule after it."""
    body = re.search(r"<style>(.*?)</style>", read(page), re.S).group(1)
    assert body.count("{") == body.count("}"), (
        f"{page}: {body.count('{')} opening vs {body.count('}')} closing braces")
    assert "<!--" not in body, f"{page}: HTML comment inside <style>, CSS needs /* */"


@pytest.mark.parametrize("page", PAGES)
def test_pages_are_still_light_themed(page):
    """The four screens were reskinned together and must stay one product. A page that
    loses its light background reads as a different app bolted on."""
    src = read(page)
    assert "--bg:#f7f8fa" in src, f"{page}: not on the shared light background"
    assert "--fg:#1a1d29" in src, f"{page}: not on the shared text colour"


# Lukas's and Jay's pages wear the Lumecav CRM's look, not the bench's, and select by bare id
LUMECAV = ["etiquettes.html", "sav.html"]


@pytest.mark.parametrize("page", LUMECAV)
def test_lumecav_pages_hold_together(page):
    src = read(page)
    have = ids_in(src)
    missing = {i for i in re.findall(r'\$\("([A-Za-z0-9_-]+)"\)', src) if i not in have}
    assert not missing, f"{page}: JS selects ids that no element has: {sorted(missing)}"
    defined = set(re.findall(r'(--[a-z-]+)\s*:', src))
    assert not (set(re.findall(r'var\((--[a-z-]+)\)', src)) - defined), f"{page}: undefined CSS vars"
    body = re.search(r"<style>(.*?)</style>", src, re.S).group(1)
    assert body.count("{") == body.count("}"), f"{page}: unbalanced braces in <style>"


def test_catherines_page_holds_together_and_says_jays_changes_as_the_server_does():
    """controle.html selects by bare id. Her error note's preview is rebuilt on her page: a bag Jay
    added after the export must read as the server's _nom_ligne writes it (2026-10-08), and his
    changes in the tablet band's words."""
    from cbdoo.poste import _nom_ligne
    src = read("controle.html")
    have = ids_in(src)
    missing = {i for i in re.findall(r'\$\("([A-Za-z0-9_-]+)"\)', src) if i not in have}
    assert not missing, f"controle.html: JS selects ids that no element has: {sorted(missing)}"
    defined = set(re.findall(r'(--[a-z-]+)\s*:', src))
    assert not (set(re.findall(r'var\((--[a-z-]+)\)', src)) - defined), "controle.html: undefined CSS vars"
    body = re.search(r"<style>(.*?)</style>", src, re.S).group(1)
    assert body.count("{") == body.count("}"), "controle.html: unbalanced braces in <style>"
    suffixe = _nom_ligne(["X", "4 g", False, "ajout"])[len("X 4 g"):]
    assert f'"{suffixe}"' in src, f"controle.html no longer marks Jay's bags as the server does: {suffixe!r}"
    phrase = "Jay a modifié cette commande après l'export : "
    assert phrase in src and phrase in read("poste.html")


def test_jays_check_never_locks_the_export():
    """Michal, 2026-10-06: the SAV count only informs. Neither « Préparer » nor « Étape suivante »
    may ever wait on it."""
    src = read("etiquettes.html")
    lock = re.search(r"go\.disabled = (.*);", src).group(1)
    assert "sav" not in lock.lower()
    suivre = src[src.index("function peutSuivre()"):]
    assert "sav" not in suivre[:suivre.index("\n  }\n")].lower()
    for phrase in ["Toutes les commandes ont été vérifiées par le SAV.", "pas encore été vérifiées par le SAV.",
                   "Dernière vérification : commande #", "Préparer quand même les étiquettes"]:
        assert phrase in src, f"etiquettes.html lost {phrase!r}"


def test_the_bench_and_the_tablet_agree_on_what_to_do_next():
    """ship.html and view.html deliberately duplicate the same four-rule step logic.
    Duplication is the chosen tradeoff, so pin that they still say the same things:
    two screens disagreeing about the next move is worse than either being wrong."""
    bench, tablet = read("ship.html"), read("view.html")
    # "sachet(s) à mettre", not "manquant(s)": every bag is put in by hand, so a bag not
    # yet ticked is the normal state of a parcel being packed, not an alarm. It becomes
    # one only at COLIS TERMINÉ, which refuses.
    for phrase in ["sachet(s) à mettre", "PÉDALE", "annexe"]:
        assert phrase in bench, f"ship.html lost the {phrase!r} rule"
    for phrase in ["sachet(s) à mettre", "PÉDALE", "annexes"]:
        assert phrase in tablet, f"view.html lost the {phrase!r} rule"


def test_the_bench_refreshes_without_reopening_the_bin():
    """Opening a bin prints its carrier label. The page therefore must not re-open the
    bin just to refresh: ticking three bags off would have put four labels in the tray.
    /ship/current is the read-only view of the same parcel."""
    bench = read("ship.html")
    reload_fn = bench[bench.index("async function reload()"):]
    reload_fn = reload_fn[:reload_fn.index("\n}")]
    assert "/ship/current" in reload_fn
    assert 'api("/bin/' not in reload_fn,         "reload() re-opens the bin, which reprints the carrier label"


def test_bags_are_tapped_and_extras_are_scanned():
    """Every doypack of one order carries the SAME QR: it names the order, not the bag.
    So a scan cannot say which bag just went in the box, and pouches must be tapped."""
    bench = read("ship.html")
    assert '$("#pouches").addEventListener("click"' in bench
    assert '"/ship/pick/"' in bench
