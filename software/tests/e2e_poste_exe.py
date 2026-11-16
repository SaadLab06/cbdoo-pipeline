r"""Smoke the BUILT station exe over real HTTP: a fake WordPress, a file standing in for the
printer, and the sheet the label button's config points at. Run after a PyInstaller build and
before zipping:

    python software/tests/e2e_poste_exe.py

Needs label_button/config.json to point at a sheet with orders in bins A11 and A12 (Saad's copy
holds the 34 orders of 2026-09-15). Another copy: CBDOO_E2E_BACS="A17,A18" names its first two
bins. Not collected by pytest. Every line must say PASS.
"""
import base64
import http.server
import json
import os
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / "software" / "dist" / "cbdoo-station" / "cbdoo-station.exe"   # one-folder build
SCR = Path(tempfile.mkdtemp(prefix="cbdoo_e2e_"))
PORT = 8767
BASE = f"http://127.0.0.1:{PORT}"
state = {"pdf": False, "asked": [], "journal": [], "boutique": []}


class WP(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        state["asked"].append(self.path)
        if state["pdf"]:
            body, ctype = b"%PDF-1.4 fake", "application/pdf"
        else:
            body, ctype = b"^XA^FO50,50^A0N,40,40^FDSMOKE CB585212228FR^FS^XZ", "text/plain"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path.endswith("admin-post.php"):   # the shop's label plugin, read on the bin scan
            state["boutique"].append(self.rfile.read(int(self.headers["Content-Length"])).decode())
            body = b"%PDF-1.4 fake"
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        # the parcel journal's Apps Script (software/google/journal_colis.gs)
        state["journal"].append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        body = b'{"ok": true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return r.read()


def post(path, body=None):
    data = json.dumps(body).encode() if body is not None else b""
    req = urllib.request.Request(BASE + path, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)


def app_mode():
    """What the installer's shortcut runs: --app, detached (no console, nobody reading stdout),
    data under LOCALAPPDATA. A .cmd stands in for Chrome and writes down how it was opened."""
    home, opened = SCR / "home", SCR / "browser.txt"
    fake = SCR / "browser.cmd"
    fake.write_text(f'@echo %*>>"{opened}"\r\n')
    env = dict(os.environ, CBDOO_PORT=str(PORT), LOCALAPPDATA=str(home), CBDOO_BROWSER=str(fake),
               CBDOO_FEUILLE=str(SCR / "no_sheet.json"))
    for k in ("CBDOO_DB", "CBDOO_PHOTOS", "CBDOO_DRY_RUN"):
        env.pop(k, None)
    proc = subprocess.Popen([str(EXE), "--app"], env=env, creationflags=subprocess.DETACHED_PROCESS)
    try:
        t0 = time.time()
        while time.time() - t0 < 90 and not opened.exists():
            time.sleep(1)
        time.sleep(1)
        seen = opened.read_text() if opened.exists() else ""
        check("--app opens the bench window once it answers",
              f"--app=http://localhost:{PORT}/poste?appareils=1" in seen, seen.strip())
        data = home / "CBDOO Station"
        check("--app keeps its data in LOCALAPPDATA", (data / "cbdoo.db").exists())
        # one file a day in logs\ since 2026-10-12 (cbdoo/logs.py)
        text = "".join(f.read_text(encoding="utf-8", errors="replace")
                       for f in sorted((data / "logs").glob("station-*.log")))
        check("--app with no console logs to the day's file", "Uvicorn running" in text and "Traceback" not in text,
              text[-300:])
        again = subprocess.run([str(EXE), "--app", "/devices"], env=env, timeout=60,
                               creationflags=subprocess.DETACHED_PROCESS)
        time.sleep(2)
        check("a second --app only opens the window", again.returncode == 0
              and f"--app=http://localhost:{PORT}/devices" in opened.read_text())
    finally:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)


def interrupteurs(cfg, port):
    """Every switch of « Vérifier les appareils » on, as on the bench (2026-11-09). The shop is this file's
    fake and the printer a queue that does not exist: nothing is booked, nothing comes out."""
    from cbdoo.poste import _code_ligne
    from test_qrcam import _gris

    def etat():
        return json.loads(get("/poste/etat"))["commande"]

    def image(qrs):
        g, w, h = _gris(qrs)
        urllib.request.urlopen(urllib.request.Request(f"{BASE}/poste/qr?w={w}&h={h}", data=g, method="POST"), timeout=30).read()

    def sacs(c):
        return [x for l, x in zip(c["lignes"], c["coches"]) if not l.get("titre")]

    deja = set()

    def bac_lisible():
        """A bin of the sheet with a QR on every bag, of an order not used yet: the camera can finish it alone."""
        for bac in (f"{r}{n:02d}" for r in "ABCDEF" for n in range(13, 61)):
            c = post("/poste/scan", {"code": bac}).get("commande") or {}
            if c.get("e4") == bac and not c.get("correction"):
                codes = [_code_ligne([l["nom"], l["var"]]) for l in c["lignes"] if not l.get("titre")]
                if codes and all(codes) and len(codes) < 10 and not any(c["coches"]) and c["e1"] not in deja:
                    deja.add(c["e1"])
                    return c, [f"{c['e1']}-{k}/{len(codes)}-{x}" for k, x in enumerate(codes, 1)]
                post("/poste/nepart", {"raison": "Autre"})
        raise SystemExit("no bin with a QR on every bag in this sheet")

    (SCR / "private").mkdir(exist_ok=True)
    (SCR / "private" / "woo.json").write_text(json.dumps({"url": f"http://127.0.0.1:{port}", "etiquettes_token": "t" * 24}),
                                              encoding="utf-8")
    cfg.update(transporteur=True, transporteur_imprimante="CBDOO E2E AUCUNE FILE",
               transporteur_imprimante_poste="CBDOO E2E AUCUNE FILE",
               etiquettes_dir=str(SCR / "etiquettes"))   # its carrier log stays out of the team's folder
    (SCR / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    d = json.loads(get("/poste/options"))
    check("the double check by hand is on by default, the other switches off",
          d["camera_confirmer"] and not d["camera_qr"] and not d["au_scan"], str(d))
    page = get("/devices").decode("utf-8")
    check("the third switch is on the page", "opt-camera_confirmer" in page and "Double contrôle à la main" in page)
    post("/poste/options", {"au_scan": True})
    d = post("/poste/options", {"camera_qr": True})
    check("all switches saved", d["ok"] and d["au_scan"] and d["camera_qr"] and d["camera_confirmer"], str(d))

    c, qrs = bac_lisible()
    t0, dit = time.time(), ""
    while time.time() - t0 < 15 and "transporteur" not in dit:
        fl = json.loads(get("/poste/etat")).get("flash")
        dit = (fl or {}).get("texte", "")
        time.sleep(0.3)
    check("bin scan asks the shop for the label", any("do=pdf" in b for b in state["boutique"]), str(state["boutique"][:2]))
    check("bin scan never books", not any("do=make" in b for b in state["boutique"]))
    check("a label that cannot print is said on the tablet", "transporteur" in dit, dit)

    # Lukas, 2026-11-13: no question screen, the packer ticks on the same screen of crosses, the camera marks
    image(qrs)
    v = etat()
    check("double check on: a bag seen ticks nothing, its line is marked",
          not any(sacs(v)) and len(v["camera"]["lignes"]) == len(qrs), str(v["camera"]))
    time.sleep(2.3)
    image(qrs)
    v = etat()
    check("all seen: no question, nothing ticked, the count stays for the hand",
          "question" not in v["camera"] and not any(sacs(v)) and not v["compte"]["fait"], str(v["camera"]))
    r = v
    for i in v["camera"]["lignes"]:
        r = post(f"/poste/coche/{i}", {"e1": c["e1"]})["commande"]
    check("the packer ticks the marked lines by hand, the count is his", all(sacs(r)) and not r["compte"]["fait"],
          str(r["coches"]))
    post("/poste/nepart", {"raison": "Autre"})

    d = post("/poste/options", {"camera_confirmer": False})
    check("the double check switched off from the page", d["ok"] and not d["camera_confirmer"], str(d))
    c, qrs = bac_lisible()
    image(qrs)
    v = etat()
    check("switched off: the camera ticks alone at once", all(sacs(v)) and len(v["camera"]["lignes"]) == len(qrs),
          str(v["camera"]))
    time.sleep(2.3)
    image(qrs)
    check("switched off: it closes the count alone", etat()["compte"]["fait"])
    post("/poste/nepart", {"raison": "Autre"})


def main():
    b1, b2 = os.environ.get("CBDOO_E2E_BACS", "A11,A12").split(",")   # ponytail: the copy sheet changes
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), WP)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    printed = SCR / "printed.zpl"
    labels = lambda: printed.read_text(encoding="utf-8") if printed.exists() else ""   # noqa: E731
    cfg = json.loads((ROOT / "label_button" / "config.json").read_text(encoding="utf-8"))
    cfg.update(credentials=str(ROOT / "label_button" / "private" / "service_account.json"),
               journal_url=f"http://127.0.0.1:{srv.server_port}/journal", journal_jeton="j",
               # never ask the shop's real link from a test exe (its key is not the bench's)
               lien_public="")
    (SCR / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    env = dict(os.environ, CBDOO_PORT=str(PORT), CBDOO_DB=str(SCR / "cbdoo.db"),
               CBDOO_PHOTOS=str(SCR / "photos"), CBDOO_WOO_URL=f"http://127.0.0.1:{srv.server_port}",
               CBDOO_LABEL_TOKEN="t", CBDOO_PRINTER=f"file:{printed}",
               CBDOO_FEUILLE=str(SCR / "config.json"))
    env.pop("CBDOO_DRY_RUN", None)
    log = open(SCR / "exe.log", "w")
    proc = subprocess.Popen([str(EXE)], env=env, cwd=SCR, stdout=log, stderr=subprocess.STDOUT)
    try:
        t0 = time.time()
        while True:
            try:
                get("/carriers")
                break
            except Exception:
                if time.time() - t0 > 90:
                    raise SystemExit("the exe did not answer in 90 s")
                time.sleep(1)
        # PyInstaller bundles a snapshot: an exe serving yesterday's pages is silent otherwise
        check("served page is the new one", "b-reimprimer" in get("/poste").decode("utf-8")
              and "physique" in get("/poste").decode("utf-8"))
        check("check page knows the AZERTY scanner", "QWERTY" in get("/devices").decode("utf-8"))
        # which build answers: the bench can be asked instead of believed
        v = json.loads(get("/version"))
        check("version says which exe answers", v["installe"] and v["exe"].endswith("cbdoo-station.exe"),
              [v["exe"], v["construit"]])
        check("version lists the control page", v["controle"] and "controle.html" in v["pages"])
        # the control station must be inside the exe too, not only in the checkout
        controle = get("/controle").decode("utf-8")
        check("control page is bundled", "/controle/etat" in controle and "Tout est bon ?" in controle)
        # since 2026-09-20 card 6 builds her link from /lien (Tailscale + key), not a LAN address
        lien = json.loads(get("/lien"))
        check("control page sends Catherine to the right address",
              '"/lien"' in get("/devices").decode("utf-8")
              and (lien["url"] is None or lien["url"].startswith("https://") and "/controle?" in lien["url"]))
        # 2026-10-16: her link asked from outside, the bench told; lien_public "" above, so not asked here
        check("Catherine's link watch is in the exe",
              "verifie" in lien and lien["verifie"] is None and "secours" in lien
              and "ligneCatherine" in get("/poste").decode("utf-8")
              and "lien" in json.loads(get("/poste/etat")) and "btn-copier-secours" in get("/devices").decode("utf-8"),
              [sorted(lien)])
        # the step-by-step page of 2026-10-04: the old one-screen page also says "Étiquettes du jour"
        etq = get("/etiquettes").decode("utf-8")
        check("labels button page is bundled", "Étiquettes du jour" in etq and 'data-etape="6"' in etq)
        check("nothing to check before a parcel is packed",
              json.loads(get("/controle/etat"))["colis"] is None)
        check("pedal with no order says so", "Scannez un bac d'abord" in get("/poste").decode("utf-8"))

        t0 = time.time()
        while True:
            e = json.loads(get("/poste/etat"))
            if e["chargement"]["commandes"] is not None or e["chargement"]["erreur"] or time.time() - t0 > 120:
                break
            time.sleep(2)
        check("sheet read", bool(e["chargement"]["commandes"]), str(e["chargement"]))

        # the guards (2026-11-16): the day's first look made the morning check, and it takes the first scan
        # without opening the bin; « Passer » ends it, journaled. The status bar is in every state
        check("the status bar is in the state, no bench window in this smoke",
              set(e.get("appareils") or {}) >= {"fenetre", "douchette", "cam1", "cam2", "qr", "au_scan", "pedale"}
              and e["appareils"]["fenetre"] is False and e.get("test_ouvert") is None, str(e.get("appareils")))
        check("the morning check waits", (e.get("matin") or {}).get("etapes", {}).get("scan", "x") is None,
              str(e.get("matin")))
        e = post("/poste/scan", {"code": b1})
        check("a scan during the morning check opens no bin",
              e["mode"] == "scan" and e["matin"]["etapes"]["scan"] == "clavier", str(e.get("matin")))
        check("« Passer » ends the morning check", post("/poste/matin/passer", {})["matin"] is None)
        check("the device journal says it was skipped",
              any("contrôle du matin passé" in l for l in json.loads(get("/poste/appareils/journal?n=20"))["lignes"]))
        page = get("/devices").decode("utf-8")
        check("the check page holds the lease, the journal and the morning QR switch",
              'ws.send("test")' in page and "Journal des appareils" in page and "opt-matin_qr" in page)

        e = post("/poste/scan", {"code": "Q", "alt": b1})   # a US scanner on AZERTY: "Q&&"
        c = e.get("commande") or {}
        check("A11 opens from the AZERTY-mangled scan", e["mode"] == "ouverte" and c.get("e4") == b1,
              f"order {c.get('e1')}, {c.get('e2')}")
        check("the shop was asked for THAT order", any(f"order={c.get('e1')}" in a for a in state["asked"]),
              str(state["asked"]))
        check("real label printed", "SMOKE CB585212228FR" in labels())
        check("tablet says carrier", c.get("etiquette") == {"kind": "carrier", "raison": None},
              str(c.get("etiquette")))

        before = labels().count("^XA")
        post("/poste/scan", {"code": b1})
        check("same bin again prints nothing", labels().count("^XA") == before)

        check("ne part pas frees A11", post("/poste/nepart", {"raison": "Autre"})["mode"] == "scan")
        state["pdf"] = True
        e = post("/poste/scan", {"code": b2})
        lab = (e.get("commande") or {}).get("etiquette") or {}
        check("PDF refused: marked placeholder printed", "PAS D'ETIQUETTE" in labels() and "PDF" in labels(),
              str(lab))
        check("tablet says placeholder", lab.get("kind") == "placeholder")
        n = labels().count("^XA")
        post("/poste/etiquette")
        check("Reimprimer prints again", labels().count("^XA") == n + 1)

        a12 = e.get("commande") or {}
        # "Nombre de produit ?" comes last, after the ticks; a box makes the count differ from the
        # lines, and two answers always let the photo through (the second with the gap in red)
        check("count not done at the scan", (a12.get("compte") or {}).get("fait") is False, str(a12.get("compte")))
        for i in range(len(a12.get("lignes", []))):
            post(f"/poste/coche/{i}")
        for _ in range(2):
            if (post(f"/poste/compte/{len(a12.get('lignes', []))}")["commande"]["compte"]["fait"]):
                break
        photo = urllib.request.Request(BASE + "/poste/pedale", data=b"\xff\xd8\xff\xe0 smoke", method="POST",
                                       headers={"Content-Type": "image/jpeg"})
        urllib.request.urlopen(photo, timeout=30).read()
        check("A12 packed: green screen", post("/poste/valider")["mode"] == "vert")
        t0 = time.time()
        while len(state["journal"]) < 2 and time.time() - t0 < 30:
            time.sleep(0.5)
        rows = {j.get("ref"): j for j in state["journal"]}
        check("journal row: A11 ne part pas", rows.get(f"{c.get('e1')}-nepart", {}).get("raison") == "Autre",
              str(list(rows)))
        x = rows.get(f"{a12.get('e1')}-expedie", {})
        check("journal row: A12 with its photo and the secret", x.get("statut") == "Expédié"
              and x.get("jeton") == "j" and base64.b64decode(x.get("photo") or "").startswith(b"\xff\xd8\xff"))

        # the camera's doypack QRs: zxing-cpp is a compiled module, so the frozen exe must carry it
        import sys
        sys.path.insert(0, str(ROOT / "software"))   # test_qrcam imports cbdoo
        from test_qrcam import _gris
        g, w, h = _gris(["T00001-1/2-AAA", "T00001-2/2-BBB", "T00002-1/1-CCC"])
        req = urllib.request.Request(f"{BASE}/poste/qr?w={w}&h={h}", data=g, method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            lu = json.loads(r.read())
        check("camera reads 3 doypack QRs in one frame",
              sorted(q["texte"] for q in lu["codes"]) == ["T00001-1/2-AAA", "T00001-2/2-BBB", "T00002-1/1-CCC"],
              f"{lu.get('ms')} ms")
        interrupteurs(cfg, srv.server_port)
    finally:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        srv.shutdown()
        log.close()
    time.sleep(2)
    app_mode()
    time.sleep(2)
    # only THIS build counts: an installed station (Program Files) may well be running on this PC
    left = subprocess.run(["powershell", "-NoProfile", "-Command",
                           "Get-Process -Name cbdoo-station -ErrorAction SilentlyContinue | ForEach-Object Path"],
                          capture_output=True, text=True).stdout
    check("no exe left running", str(EXE).lower() not in left.lower(), left.strip())
    text = (SCR / "exe.log").read_text(encoding="utf-8", errors="replace")
    check("no traceback in the exe log", "Traceback" not in text, text[-400:] if "Traceback" in text else "")
    # ASCII only: the exe's stdout is cp1252, read here as UTF-8
    check("the double check switched off is in the log", "la main False" in text)
    print("ALL PASS" if all(results) else "SOMETHING FAILED", f"(work folder {SCR})")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
