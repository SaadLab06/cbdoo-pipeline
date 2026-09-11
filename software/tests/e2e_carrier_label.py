"""Prove the REAL carrier label reaches the printer, over real HTTP, end to end.

NOT collected by pytest (no test_ prefix), and deliberately so: it binds port 23 for
the gantry stub and spawns a uvicorn process. Run it by hand:

    cd software && python tests/e2e_carrier_label.py

The unit suite covers the same logic in-process. This covers the wiring the suite
cannot see: env vars read at startup, a real socket to the shop, real bytes reaching a
real printer target, and the payload the tablet actually receives.

Stands a fake WordPress in front of the station: same route, same token check, same
bytes shape as cbdoo-label-endpoint.php. Nothing is mocked inside Python, and the
station runs as its own process exactly as it does on the bench.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SOFT = Path(__file__).resolve().parent.parent
TMP = (Path(sys.argv[1]) / "e2e" if len(sys.argv) > 1
       else Path(tempfile.mkdtemp(prefix="cbdoo-e2e-")))
TMP.mkdir(parents=True, exist_ok=True)
TOKEN = "test-token-123"
REAL_ZPL = b"^XA^FO50,50^A0N,40,40^FDCOLISSIMO CB585212228FR^FS^XZ"
MODE = {"body": REAL_ZPL, "type": "text/plain"}


class WP(BaseHTTPRequestHandler):
    """Stands in for cbdoo-label-endpoint.php."""

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path != "/wp-json/cbdoo/v1/label":
            return self.send_error(404)
        if q.get("token", [""])[0] != TOKEN:
            return self.send_error(403)
        self.send_response(200)
        self.send_header("Content-Type", MODE["type"])
        self.send_header("Content-Length", str(len(MODE["body"])))
        self.end_headers()
        self.wfile.write(MODE["body"])


def fake_gantry():
    """FluidNC speaks telnet on 23 and the port is not configurable, so the stub sits
    there. Answering "ok" is the whole protocol the sort step waits for."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 23))
    srv.listen(8)

    def serve():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            try:
                c.recv(4096)
                c.sendall(b"ok\n")
            finally:
                c.close()

    threading.Thread(target=serve, daemon=True).start()
    return srv


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


wp_port = free_port()
wp = HTTPServer(("127.0.0.1", wp_port), WP)
threading.Thread(target=wp.serve_forever, daemon=True).start()
fake_gantry()

printed = TMP / "printed.zpl"
db = TMP / "cbdoo.db"
for f in (printed, db):
    if f.exists():
        f.unlink()

env = dict(
    os.environ,
    PYTHONPATH=str(SOFT),
    CBDOO_DB=str(db),
    CBDOO_PHOTOS=str(TMP / "photos"),
    CBDOO_PRINTER=f"file:{printed}",
    CBDOO_GANTRY_HOST="127.0.0.1",
    CBDOO_WOO_URL=f"http://127.0.0.1:{wp_port}",
    CBDOO_LABEL_TOKEN=TOKEN,
)
env.pop("CBDOO_DRY_RUN", None)
env.pop("CBDOO_WOO_KEY", None)
env.pop("CBDOO_WOO_SECRET", None)

port = free_port()
srv = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "cbdoo.api:app",
     "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
    cwd=str(SOFT), env=env,
    stdout=open(TMP / "server.log", "wb"), stderr=subprocess.STDOUT)

BASE = f"http://127.0.0.1:{port}"


def api(path, payload=None):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json"},
        method="POST" if payload is not None else "GET")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read() or b"null")


for _ in range(100):
    try:
        urllib.request.urlopen(BASE + "/carriers", timeout=1)
        break
    except Exception:
        time.sleep(0.2)
else:
    srv.kill()
    sys.exit("server never came up")

fails = []
try:
    api("/orders", {"order_no": "990001", "carrier": "Colissimo",
                    "lines": [{"kind": "POUCH", "variety": "Mobydick",
                               "format_g": 10, "qty": 1}]})
    session = api("/session/compose", {})
    qr = session["queue"][0]["qr"]
    api("/station/verify", {"qr": qr})
    api("/station/tare", {"qr": qr, "tare_g": 6.08})
    api("/station/fill/confirm", {"qr": qr, "grams": 10.0})
    api("/station/doublecheck", {"qr": qr, "grams": 16.08})
    api("/station/seal", {"qr": qr})
    bin_id = api("/station/sort", {"qr": qr})["bin_id"]

    # 1. the shop answers: the carrier's own bytes must reach the printer
    parcel = api(f"/bin/{bin_id}")
    got = printed.read_bytes()
    if b"COLISSIMO CB585212228FR" not in got:
        fails.append(f"real ZPL did not reach the printer: {got[:80]!r}")
    if b"PAS D'ETIQUETTE" in got:
        fails.append("placeholder printed even though the shop answered")
    if parcel.get("label") != {"kind": "carrier", "reason": None}:
        fails.append(f"payload label wrong: {parcel.get('label')}")
    if (api("/ship/current")["parcel"] or {}).get("label", {}).get("kind") != "carrier":
        fails.append("the tablet endpoint does not report the label kind")

    # 2. the plugin is still set to PDF: refuse it, print paper anyway, say why
    MODE["body"], MODE["type"] = b"%PDF-1.4 fake", "application/pdf"
    printed.unlink()
    parcel = api(f"/bin/{bin_id}")
    got = printed.read_text(encoding="utf-8", errors="replace")
    if "PAS D'ETIQUETTE" not in got:
        fails.append("a PDF answer printed nothing at all")
    if "ZPL" not in got:
        fails.append(f"the reason is not on the paper: {got[:200]!r}")
    if parcel["label"]["kind"] != "placeholder" or "PDF" not in (parcel["label"]["reason"] or ""):
        fails.append(f"payload did not flag the placeholder: {parcel['label']}")

    # 3. the shop is unreachable mid-shift: same guarantee
    wp.shutdown()
    wp.server_close()
    printed.unlink()
    parcel = api(f"/bin/{bin_id}")
    if "PAS D'ETIQUETTE" not in printed.read_text(encoding="utf-8", errors="replace"):
        fails.append("shop unreachable printed nothing")
    if parcel["label"]["kind"] != "placeholder":
        fails.append(f"shop unreachable not flagged: {parcel['label']}")
finally:
    srv.terminate()
    time.sleep(0.5)
    if fails:
        print("--- station log ---")
        print((TMP / "server.log").read_text(encoding="utf-8", errors="replace")[-3000:])

print("FAILURES:" if fails else "ALL CHECKS PASSED over real HTTP")
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
