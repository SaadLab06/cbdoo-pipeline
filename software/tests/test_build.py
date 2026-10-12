"""What builds the bench's exe and its Setup (cbdoo-station.spec, make_station_setup.py): the spec
is in git, so a checkout of a Setup's commit rebuilds that Setup (verify2 installer#0, 2026-10-12);
only the pages and the discovery documents the code uses go in (installer#1, #2). Nothing here runs
PyInstaller or Inno Setup: the spec runs against a pretend PyInstaller."""
import glob
import os
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

SW = Path(__file__).resolve().parents[1]
SPEC = SW / "cbdoo-station.spec"


def git(*args: str, cwd: Path = SW) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, encoding="utf-8")


@pytest.fixture
def depot():
    if shutil.which("git") is None or git("rev-parse", "--git-dir").returncode:
        pytest.skip("not a git checkout")


def test_the_spec_is_tracked_so_a_checkout_rebuilds_the_setup(depot):
    """.gitignore's software/*.spec kept the spec out of git: commit 9dc0679 built tonight's Setup
    and no checkout of it could build it again (the README's old long form built a one-file exe
    with a console and no `button`, which does not start)."""
    assert git("ls-files", "--error-unmatch", SPEC.name).returncode == 0, "cbdoo-station.spec is not in git"
    assert git("check-ignore", "-q", SPEC.name).returncode == 1, "cbdoo-station.spec is git-ignored"


def test_the_spec_is_the_one_folder_windowed_build_with_the_label_button():
    texte = SPEC.read_text(encoding="utf-8")
    assert "pathex=['../label_button']" in texte          # `import button` in cbdoo/poste.py
    assert "['button']" in texte and "collect_submodules('cbdoo')" in texte
    assert "'serial'" in texte                            # the scanner in USB COM mode
    assert "console=False" in texte and "icon='desktop/cbdoo.ico'" in texte
    assert "exclude_binaries=True" in texte and "COLLECT(" in texte   # one folder, not one file


# what pyinstaller-hooks-contrib's hook-googleapiclient.model adds to every build, whatever the spec
# asks: all 575 discovery documents in the real bundle, a few stand for them here
DOCUMENTS_DU_HOOK = ["sheets.v4.json", "drive.v3.json", "gmail.v1.json", "youtube.v3.json"]


def construire(monkeypatch, racine: Path) -> list[str]:
    """Runs the spec as PyInstaller does from `racine` (its folder), with PyInstaller faked, and
    returns what COLLECT puts in the bundle's _internal\\, as dest/paths."""
    vu = {}

    def toc(datas):   # PyInstaller's reading of `datas`: a folder whole (dotfiles too), a glob
        sortie = []   # as glob.glob expands it (no dotfiles, no subfolders), else the file
        for src, dest in datas:
            chemin = racine / src
            if chemin.is_dir():
                sortie += [(os.path.join(dest, str(p.relative_to(chemin))), str(p), "DATA")
                           for p in chemin.rglob("*") if p.is_file()]
            elif any(c in src for c in "*?["):
                sortie += [(os.path.join(dest, os.path.basename(p)), p, "DATA")
                           for p in glob.glob(str(chemin))]
            else:
                sortie.append((os.path.join(dest, os.path.basename(src)), src, "DATA"))
        return sortie

    class Analysis:
        def __init__(self, scripts, datas=(), **kw):
            documents = os.path.join("googleapiclient", "discovery_cache", "documents")
            self.datas = toc(datas) + [(os.path.join(documents, n), n, "DATA") for n in DOCUMENTS_DU_HOOK] \
                + [(os.path.join("certifi", "cacert.pem"), "cacert.pem", "DATA")]
            self.pure, self.scripts, self.binaries = [], [], []

    def collect(exe, binaries, datas, **kw):
        vu["bundle"] = [d[0].replace("\\", "/") for d in datas]

    hooks = types.ModuleType("PyInstaller.utils.hooks")
    hooks.collect_submodules = lambda paquet: []
    hooks.collect_data_files = lambda paquet, includes=(), **kw: [
        (f"site-packages/{paquet}/{i}", os.path.dirname(f"{paquet}/{i}")) for i in includes]
    for nom in ("PyInstaller", "PyInstaller.utils"):
        monkeypatch.setitem(sys.modules, nom, types.ModuleType(nom))
    monkeypatch.setitem(sys.modules, "PyInstaller.utils.hooks", hooks)
    rien = lambda *a, **kw: None   # noqa: E731
    exec(compile(SPEC.read_text(encoding="utf-8"), str(SPEC), "exec"),
         {"Analysis": Analysis, "PYZ": rien, "EXE": rien, "COLLECT": collect, "SPECPATH": str(racine)})
    return vu["bundle"]


def pages_servies() -> set[str]:
    """Every file of web\\ that api.py answers with."""
    return set(re.findall(r'WEB / "([^"]+)"', (SW / "cbdoo" / "api.py").read_text(encoding="utf-8")))


def test_only_the_pages_go_into_the_exe(monkeypatch, tmp_path):
    """('web', 'web') bundled the whole folder: on the build PC, git-ignored agent state in
    web\\.omc\\state (session ids, dev paths, a failed command) went into Program Files on the
    client's laptop. Now only web\\*.html and web\\*.js, and every page the station serves."""
    web = tmp_path / "web"
    (web / ".omc" / "state").mkdir(parents=True)
    (web / "brouillon").mkdir()
    for p in (SW / "web").iterdir():
        if p.is_file():
            shutil.copy2(p, web / p.name)
    (web / ".omc" / "state" / "mission-state.json").write_text("{}")
    (web / "brouillon" / "essai.html").write_text("<p>")
    bundle = {d for d in construire(monkeypatch, tmp_path) if d.startswith("web/")}
    assert pages_servies() >= {"poste.html", "controle.html", "etiquettes.html", "zoom.js"}
    assert {f"web/{n}" for n in pages_servies()} <= bundle
    assert not [d for d in bundle if ".omc" in d or "brouillon" in d], bundle
    assert all(re.fullmatch(r"web/[\w.-]+\.(html|js)", d) for d in bundle), bundle


def documents_utilises() -> set[str]:
    """The discovery document of every googleapiclient client the bundled code builds."""
    sources = [*(SW / "cbdoo").glob("*.py"), SW / "run_station.py", SW.parent / "label_button" / "button.py"]
    appels = set()
    for f in sources:
        appels |= set(re.findall(r'\bbuild\(\s*"(\w+)",\s*"(\w+)"', f.read_text(encoding="utf-8")))
    return {f"{api}.{version}.json" for api, version in appels}


def test_only_the_discovery_documents_the_code_uses_go_into_the_exe(monkeypatch, tmp_path):
    """The contrib hook collected all 575 discovery documents (91 MB of a 158 MB bundle) although
    the spec asked for sheets.v4.json only. The station builds one client, button.py's Sheets v4:
    that document stays (without it build() fails on the bench), the others go."""
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "poste.html").write_text("<p>")
    (tmp_path / "web" / "zoom.js").write_text("")
    bundle = construire(monkeypatch, tmp_path)
    documents = {d.rsplit("/", 1)[1] for d in bundle if "discovery_cache/documents/" in d}
    assert "sheets.v4.json" in documents_utilises()
    assert documents == documents_utilises(), documents
    assert "certifi/cacert.pem" in bundle   # every other data file untouched


@pytest.fixture
def chantier(depot, monkeypatch, tmp_path):
    """A repo like this one with a built dist\\: software\\ with its pages, cbdoo\\ and the label
    button, committed; make_station_setup pointed at it."""
    sys.path.insert(0, str(SW))
    import make_station_setup as ms
    racine = tmp_path / "depot"
    sw = racine / "software"
    for d in ("web", "cbdoo", "setups"):
        (sw / d).mkdir(parents=True)
    (racine / "label_button").mkdir()
    (racine / ".gitignore").write_text(".omc/\n__pycache__/\nsoftware/dist/\nsoftware/setups/*.exe\n")
    (sw / "web" / "poste.html").write_text("<p>poste</p>")
    (sw / "cbdoo" / "__init__.py").write_text("")
    (sw / "cbdoo" / "api.py").write_text("WEB = None\n")
    (sw / "setups" / "versions.txt").write_text("")
    (racine / "label_button" / "button.py").write_text("print('bouton')\n")
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "Station 1"]):
        assert git(*args, cwd=racine).returncode == 0
    web = sw / "dist" / "cbdoo-station" / "_internal" / "web"
    web.mkdir(parents=True)
    (web / "poste.html").write_text("<p>poste</p>")
    monkeypatch.setattr(ms, "SW", sw)
    monkeypatch.setattr(ms, "SETUPS", sw / "setups")
    setup = tmp_path / "CBDOO-Station-Setup.exe"
    setup.write_bytes(b"MZ")

    def ligne() -> str:
        ms.archiver(setup, "2026.10.13.0100", "essai", "version B")
        return (sw / "setups" / "versions.txt").read_text(encoding="utf-8").splitlines()[-1]

    return types.SimpleNamespace(sw=sw, web=web, racine=racine, ligne=ligne)


def test_a_clean_build_is_logged_clean(chantier):
    ligne = chantier.ligne()
    assert ligne.endswith("Station 1 (version B)"), ligne


def test_files_git_does_not_have_are_named_in_versions_txt(chantier):
    """The 2026.10.12.2028 Setup carried web\\.omc\\state\\*.json (git-ignored, so the dirty test,
    which only looks at tracked files, said clean). What the build took that git does not have is
    now on the Setup's line: from the pages of the build, and every untracked module of cbdoo\\."""
    (chantier.web / ".omc" / "state").mkdir(parents=True)
    (chantier.web / ".omc" / "state" / "mission-state.json").write_text("{}")
    (chantier.web / "brouillon.html").write_text("<p>")
    (chantier.sw / "cbdoo" / "essai.py").write_text("")             # untracked
    (chantier.sw / "cbdoo" / "__pycache__").mkdir()
    (chantier.sw / "cbdoo" / "__pycache__" / "api.cpython-314.pyc").write_bytes(b"")   # never bundled as is
    (chantier.sw / "web" / ".omc").mkdir()
    (chantier.sw / "web" / ".omc" / "notes.json").write_text("{}")   # ignored, and not in the build
    ligne = chantier.ligne()
    assert ligne.endswith(" + not in git: cbdoo/essai.py, web/.omc/state/mission-state.json, "
                          "web/brouillon.html"), ligne
    assert "poste.html" not in ligne and "__pycache__" not in ligne and "notes.json" not in ligne


def test_a_changed_label_button_is_an_uncommitted_change(chantier):
    """The exe carries ../label_button/button.py (the spec's pathex): a change there that is not
    committed went in unseen."""
    (chantier.racine / "label_button" / "button.py").write_text("print('autre')\n")
    assert chantier.ligne().endswith("(version B) + uncommitted changes")
