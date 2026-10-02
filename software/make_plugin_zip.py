r"""Build the shop plugin, ready for wp-admin > Extensions > Ajouter > Téléverser:

    python software/make_plugin_zip.py

The plugin and the station share one secret, `etiquettes_token` in label_button/private/woo.json
(gitignored, bundled by the station's Setup). It is made here the first time and reused after,
so rebuilding the zip never breaks a station that already has it. Writes
label_button/private/cbdoo-etiquettes-transporteur.zip: it holds the token, so it stays out of git.
"""
import json
import secrets
import zipfile
from pathlib import Path

SW = Path(__file__).resolve().parent
SLUG = "cbdoo-etiquettes-transporteur"
SRC = SW / "wordpress" / SLUG
CODE = "etiquettes.php"   # the label code; the main file is only the loader that gates it
WOO = SW.parent / "label_button" / "private" / "woo.json"
PLACEHOLDER = "__CBDOO_TOKEN__"


def main() -> int:
    woo = json.loads(WOO.read_text(encoding="utf-8"))
    if len(woo.get("etiquettes_token", "")) < 20:
        woo["etiquettes_token"] = secrets.token_hex(24)
        WOO.write_text(json.dumps(woo, indent=1), encoding="utf-8")
        print(f"new token written to {WOO}")
    code = (SRC / CODE).read_text(encoding="utf-8")
    if code.count(PLACEHOLDER) != 1:
        raise SystemExit(f"{SRC / CODE}: expected the token placeholder exactly once")
    out = WOO.parent / f"{SLUG}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{SLUG}/{SLUG}.php", (SRC / f"{SLUG}.php").read_text(encoding="utf-8"))
        z.writestr(f"{SLUG}/{CODE}", code.replace(PLACEHOLDER, woo["etiquettes_token"]))
    print(f"{out} ({out.stat().st_size} bytes): upload it in wp-admin > Extensions > Ajouter > Téléverser")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
