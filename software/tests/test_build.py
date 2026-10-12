"""What builds the bench's exe and its Setup (cbdoo-station.spec, make_station_setup.py): the spec
is in git, so a checkout of a Setup's commit rebuilds that Setup (verify2 installer#0, 2026-10-12).
Nothing here runs PyInstaller or Inno Setup."""
import shutil
import subprocess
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
