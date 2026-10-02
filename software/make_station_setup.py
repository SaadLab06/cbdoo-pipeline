r"""Build the bench installer, CBDOO-Station-Setup.exe, around the smoke-tested build
(dist/cbdoo-station/, PyInstaller one-folder since 2026-09-24):

    python software/make_station_setup.py [--config label_button/private/config_live.json]

Inno Setup 6 compiles cbdoo-station.iss. --config picks the file installed as
label_button\config.json: the live sheet's config lives in label_button/private/, so Saad's own
config.json can stay on his copy for the label button's trial.
"""
import argparse
import json
import subprocess
from datetime import datetime
from pathlib import Path

SW = Path(__file__).resolve().parent
KEY = "private/service_account.json"
ISCC = Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe")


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
    print(f"setup OK, {out.stat().st_size / 1e6:.1f} MB, version {version}, sheet {cfg['spreadsheet_id']}, "
          + ("VERSION A (pastes into the sheet)" if args.version_a else "version B (reads only)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
