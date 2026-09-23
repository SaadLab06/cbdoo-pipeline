r"""Write the paste-ready Apps Script, with the real secret in it:

    python software/make_a_coller.py [--config label_button/private/config_live.json]

Only the line that DECLARES the secret is rewritten. Replacing every "__JETON__" in the file
also rewrites the guard in ecrire(), `JETON === '__JETON__'`, which then compares the secret to
itself, is always true, and makes the script refuse every parcel with "jeton refusé" (broken
this way on 2026-09-18, found the same evening). The checks below are what stops that.
"""
import argparse
import json
from pathlib import Path

SW = Path(__file__).resolve().parent
SOURCE = SW / "google" / "journal_colis.gs"
DECLARATION = "const JETON = '__JETON__';"
GARDE = "if (JETON === '__JETON__' || d.jeton !== JETON)"


def rendre(source: str, jeton: str) -> str:
    if source.count(DECLARATION) != 1:
        raise SystemExit(f"{SOURCE}: expected exactly one {DECLARATION!r}")
    if GARDE not in source:
        raise SystemExit(f"{SOURCE}: the guard {GARDE!r} is gone, check the script")
    if not jeton or "'" in jeton or jeton == "__JETON__":
        raise SystemExit("journal_jeton missing or unusable")

    out = source.replace(DECLARATION, f"const JETON = '{jeton}';", 1)

    # the guard must still compare against the placeholder, or the script refuses everything
    if GARDE not in out:
        raise SystemExit("the guard lost its placeholder: the script would refuse every parcel")
    if out.count(jeton) != 1:
        raise SystemExit(f"the secret appears {out.count(jeton)} times, expected once")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Write journal_colis_A_COLLER.gs.")
    ap.add_argument("--config", type=Path,
                    default=SW.parent / "label_button" / "private" / "config_live.json")
    args = ap.parse_args(argv)
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    out = args.config.parent / "journal_colis_A_COLLER.gs"
    out.write_text(rendre(SOURCE.read_text(encoding="utf-8"), cfg.get("journal_jeton", "")),
                   encoding="utf-8")
    print(f"{out}: secret {cfg['journal_jeton'][:4]}..., guard intact")
    return 0


def demo() -> None:
    """The check this file exists for: a global replace breaks the guard, this does not."""
    src = SOURCE.read_text(encoding="utf-8")
    out = rendre(src, "SECRET-DE-TEST")
    assert "const JETON = 'SECRET-DE-TEST';" in out
    assert GARDE in out, "the guard must keep comparing against the placeholder"
    casse = src.replace("__JETON__", "SECRET-DE-TEST")     # ce qui avait ete fait
    assert GARDE not in casse and "JETON === 'SECRET-DE-TEST'" in casse
    for mauvais in ("", "__JETON__", "avec'apostrophe"):
        try:
            rendre(src, mauvais)
        except SystemExit:
            continue
        raise AssertionError(f"{mauvais!r} should have been refused")
    print("make_a_coller: ALL PASS")


if __name__ == "__main__":
    import sys
    raise SystemExit(demo() if "--demo" in sys.argv else main())
