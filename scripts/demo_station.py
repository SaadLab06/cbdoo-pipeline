"""A throwaway station on THIS laptop for showing the bench safely: the built exe on port 8010, its own
database and photos in a temp folder, the copy sheet (label_button/config.json), a fake shop, journal
and printer (the smoke test's, tests/e2e_poste_exe.py). Nothing reaches the bench, the live sheet or
the shop. Camera check switched on. Ctrl+C (or kill the process) ends it.
    python scripts/demo_station.py
then http://localhost:8010/poste, type a bin of the copy sheet (A17...) + Enter, and
    python scripts/demo_station.py camera A17      # the fake camera shows that bin's bags"""
import http.server, json, os, subprocess, sys, threading, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "software" / "tests"))
sys.path.insert(0, str(ROOT / "software"))
import e2e_poste_exe as e2e  # noqa: E402

BASE = "http://127.0.0.1:8010"   # 8001 is the station's own keyed remote port


def post(path, data=None, body=None):
    r = urllib.request.Request(BASE + path, data=body if body is not None else json.dumps(data or {}).encode(),
                               headers={} if body is not None else {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=30).read())


def camera(bac, enlever=0):
    """One frame of the open parcel's bags, the way the bench camera would send it; `enlever` hides the last ones."""
    from io import BytesIO
    import segno
    from PIL import Image
    from cbdoo.poste import _code_ligne   # the bench's own line -> product code
    c = json.loads(urllib.request.urlopen(BASE + "/poste/etat", timeout=30).read())["commande"]
    assert c and c["e4"].upper() == bac.upper(), f"open {bac} on the page first (open now: {c and c['e4']})"
    codes = [_code_ligne([l["nom"], l["var"]]) for l in c["lignes"] if not l["titre"]]
    codes = [k for k in codes if k]
    textes = [f"{c['e1']}-{i}/{len(codes)}-{k}" for i, k in enumerate(codes, 1)][:len(codes) - enlever or None]
    tuiles = []
    for t in textes:
        b = BytesIO(); segno.make(t, error="q", micro=False).save(b, kind="png", scale=6, border=4)
        tuiles.append(Image.open(BytesIO(b.getvalue())).convert("L"))
    im = Image.new("L", (sum(t.width + 20 for t in tuiles) + 20, max(t.height for t in tuiles) + 20), 255)
    x = 10
    for t in tuiles:
        im.paste(t, (x, 10)); x += t.width + 20
    for _ in range(12):   # 3 s of frames: past the 2 s the bench waits before it asks
        r = post(f"/poste/qr?w={im.width}&h={im.height}", body=im.tobytes())
        time.sleep(0.25)
    print(textes, r["bilan"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["camera"]:
        camera(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 0)
        raise SystemExit
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), e2e.WP)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cfg = json.loads((ROOT / "label_button" / "config.json").read_text(encoding="utf-8"))
    cfg.update(credentials=str(ROOT / "label_button" / "private" / "service_account.json"),
               journal_url=f"http://127.0.0.1:{srv.server_port}/journal", journal_jeton="j", lien_public="")
    cfg.pop("recap_slack", None)   # never Lukasz's 18h recap from a demo
    # « Étiquettes du jour » on the copy sheet: --export <a WooCommerce export.xlsx> is its Downloads, and every
    # file it writes (label file, memo, stickers sent to "the Zebra") stays in the demo folder
    if sys.argv[1:2] == ["--export"]:
        import shutil
        (e2e.SCR / "downloads").mkdir()
        shutil.copy(sys.argv[2], e2e.SCR / "downloads" / Path(sys.argv[2]).name)
        cfg.update(downloads=str(e2e.SCR / "downloads"), out_dir=str(e2e.SCR / "etiquettes"),
                   etiquettes_dir=str(e2e.SCR / "etiquettes"),
                   etiquettes_imprimante=f"file:{e2e.SCR / 'sachets.zpl'}")
    (e2e.SCR / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    env = dict(os.environ, CBDOO_PORT="8010", CBDOO_PORT_DISTANT="8011", CBDOO_DB=str(e2e.SCR / "cbdoo.db"), CBDOO_PHOTOS=str(e2e.SCR / "photos"),
               CBDOO_WOO_URL=f"http://127.0.0.1:{srv.server_port}", CBDOO_LABEL_TOKEN="t",
               CBDOO_PRINTER=f"file:{e2e.SCR / 'printed.zpl'}", CBDOO_FEUILLE=str(e2e.SCR / "config.json"),
               LOCALAPPDATA=str(e2e.SCR / "home"))
    env.pop("CBDOO_DRY_RUN", None)
    proc = subprocess.Popen([str(e2e.EXE)], env=env, cwd=e2e.SCR, stdout=open(e2e.SCR / "exe.log", "w"),
                            stderr=subprocess.STDOUT)
    for _ in range(90):
        try:
            print(post("/poste/options", {"camera_qr": True, "camera_confirmer": True})); break
        except Exception:
            time.sleep(1)
    print("demo station up:", BASE + "/poste", "folder", e2e.SCR, flush=True)
    try:
        proc.wait()
    finally:
        proc.kill()
