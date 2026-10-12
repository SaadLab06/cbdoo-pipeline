r"""Build the bench installer, CBDOO-Station-Setup.exe, around the smoke-tested build
(dist/cbdoo-station/, PyInstaller one-folder since 2026-09-24):

    python software/make_station_setup.py [--config label_button/private/config_live.json]

Inno Setup 6 compiles cbdoo-station.iss. --config picks the file installed as
label_button\config.json: the live sheet's config lives in label_button/private/, so Saad's own
config.json can stay on his copy for the label button's trial.
"""
import argparse
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

SW = Path(__file__).resolve().parent
KEY = "private/service_account.json"
ISCC = Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe")
SETUPS = SW / "setups"   # every version built, named by version, listed in versions.txt


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the bench installer.")
    ap.add_argument("--config", type=Path, default=SW.parent / "label_button" / "config.json")
    # version A pastes into the REAL sheet: never shipped by accident, only when asked for by name.
    # The installer overwrites config.json, so a switch set by hand on the laptop dies at the next
    # Setup unless the Setup carries it too (Saad, 2026-09-26).
    ap.add_argument("--version-a", action="store_true",
                    help="the config has allow_live_sheet: the button pastes into the real sheet")
    # the carrier-label button books real, paid parcels through the shop's plugin: same rule
    ap.add_argument("--transporteur", action="store_true",
                    help="the config has \"transporteur\": true: the bench creates carrier labels")
    ap.add_argument("--nom", default="", help="a short name for this version in setups/, e.g. deja-faite")
    args = ap.parse_args(argv)
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    if bool(cfg.get("transporteur")) != args.transporteur:
        raise SystemExit(f"{args.config}: transporteur is {bool(cfg.get('transporteur'))}, "
                         f"--transporteur is {args.transporteur}: they must agree")
    if cfg.get("credentials", KEY) != KEY or not cfg.get("spreadsheet_id"):
        raise SystemExit(f"{args.config}: needs a spreadsheet_id and credentials {KEY} "
                         "(read from label_button\\ once installed)")
    if bool(cfg.get("allow_live_sheet")) != args.version_a:
        raise SystemExit(f"{args.config}: allow_live_sheet is {bool(cfg.get('allow_live_sheet'))}, "
                         f"--version-a is {args.version_a}: they must agree")
    if not (SW / "dist" / "cbdoo-station" / "cbdoo-station.exe").exists():
        raise SystemExit("no dist/cbdoo-station/cbdoo-station.exe: build it first "
                         "(cd software; python -m PyInstaller cbdoo-station.spec --noconfirm --clean). "
                         "dist/cbdoo-station.exe alone is the old one-file build.")
    version = datetime.now().strftime("%Y.%m.%d.%H%M")
    subprocess.run([str(ISCC), "/Q", f"/DConfig={args.config.resolve()}", f"/DVersion={version}",
                    str(SW / "cbdoo-station.iss")], check=True)
    out = SW / "CBDOO-Station-Setup.exe"
    copie = archiver(out, version, args.nom, ", ".join(["version A" if args.version_a else "version B"]
                                                       + (["transporteur"] if args.transporteur else [])))
    print(f"setup OK, {out.stat().st_size / 1e6:.1f} MB, version {version}, sheet {cfg['spreadsheet_id']}, "
          + ("VERSION A (pastes into the sheet)" if args.version_a else "version B (reads only)")
          + f"\nkept as {copie}")
    return 0


def git(*a: str) -> str:
    return subprocess.run(["git", "-C", str(SW), *a], capture_output=True, text=True,
                          encoding="utf-8").stdout.strip()


def hors_git() -> list[str]:
    """What went into the exe without being in git (2026-10-12, verify2 installer#1): the dirty
    test only sees tracked files, so git-ignored agent state in web\\.omc rode along to the client
    while versions.txt said clean. The pages are read from the build itself (what the spec took
    into dist\\cbdoo-station\\_internal\\web), the modules from cbdoo\\, where collect_submodules
    takes every .py, tracked or not. [] when git cannot tell."""
    suivis = set(git("ls-files", "--", "web", "cbdoo").splitlines())
    if not suivis:
        return []
    web = SW / "dist" / "cbdoo-station" / "_internal" / "web"
    pages = [f"web/{p.relative_to(web).as_posix()}" for p in web.rglob("*") if p.is_file()] if web.is_dir() else []
    modules = [m for m in git("ls-files", "--others", "--", "cbdoo").splitlines()   # ignored ones too
               if m.endswith(".py") and "__pycache__" not in m]
    return sorted(f for f in pages + modules if f not in suivis)


def archiver(setup: Path, version: str, nom: str, reglages: str) -> Path:
    """Every Setup kept in setups/ under its version, with its line in setups/versions.txt: the
    commit it was built from, and whether uncommitted changes, or files git does not have, went
    in too. Never on the Desktop (Saad, 2026-10-08: one folder keeps track of the versions)."""
    SETUPS.mkdir(exist_ok=True)
    copie = SETUPS / f"CBDOO-Station-Setup {version}{' ' + nom if nom else ''}.exe"
    shutil.copy2(setup, copie)
    commit = git("log", "-1", "--format=%h") or "-"
    sujet = git("log", "-1", "--format=%s")[:70]
    # versions.txt itself changes at every build: it never counts as an uncommitted change.
    # ../label_button/button.py: the exe carries it too (the spec's pathex)
    sale = " + uncommitted changes" if git("status", "--porcelain", "--untracked-files=no", "--", ".",
                                           "../label_button/button.py",
                                           ":(exclude)setups/versions.txt") else ""
    extras = hors_git()
    if extras:
        sale += f" + not in git: {', '.join(extras[:5])}" + (f" and {len(extras) - 5} more" if len(extras) > 5 else "")
    with (SETUPS / "versions.txt").open("a", encoding="utf-8") as f:
        f.write(f"{version}  {nom or '-':<24}  {commit:<7}  {sujet} ({reglages}){sale}\n")
    return copie


if __name__ == "__main__":
    raise SystemExit(main())
