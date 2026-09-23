"""Read-only check of a sheet the bench will read:

    python scripts/check_sheet_readonly.py label_button/private/config_live.json

Only get/get_many and a Drive metadata read. Never button.run(), clear() or write(): the robot's
key asks for read-write scope, so the Viewer share is what protects the real sheet.
Set PYTHONIOENCODING=utf-8 first (the sheet title has an emoji).
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

LB = Path(__file__).resolve().parents[1] / "label_button"
sys.path[:0] = [str(LB), str(LB.parent / "software")]
import button  # noqa: E402
from cbdoo import poste  # noqa: E402

cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
key = LB / cfg["credentials"]
assert not cfg.get("allow_live_sheet"), "a bench config must never allow writes"

s = button.GoogleSheet(cfg["spreadsheet_id"], key)
copie = bool(re.match(r"(?i)(copy of|copie de) ", s.title))
print(f"title: {s.title}  ->  {'COPY' if copie else 'REAL SHEET'}")

tabs = {k: button.resolve_tab(s.titles, n) for k, n in button.TABS.items()}
print("tabs resolved:", tabs)

# Viewer proof without a write: Drive reports what the robot is allowed to do.
try:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    cr = service_account.Credentials.from_service_account_file(
        str(key), scopes=["https://www.googleapis.com/auth/drive.metadata.readonly"])
    caps = build("drive", "v3", credentials=cr, cache_discovery=False).files().get(
        fileId=cfg["spreadsheet_id"], fields="capabilities(canEdit)", supportsAllDrives=True).execute()
    print("robot canEdit:", caps["capabilities"]["canEdit"])
except Exception as ex:  # Drive API may be off in the robot's project
    print("robot canEdit: not checked:", str(ex)[:160])

snap = button.read_results(s, tabs)
print("order_bins rows:", sum(1 for r in snap["order_bins"] if len(r) > 1 and r[0]))

cmds = poste.commandes_de_la_feuille(s, cfg.get("box_suffixes"))
print("orders for the bench:", len(cmds))
print("carriers:", dict(Counter(c["e2"] for c in cmds)))
vides = [c["e1"] for c in cmds if not c["lignes"]]
print("orders with no product lines:", len(vides), vides[:10])
bins = [c["e4"] for c in cmds]
print("bins:", bins[0] if bins else "-", "..", bins[-1] if bins else "-",
      "| duplicates:", [b for b, n in Counter(bins).items() if n > 1])
for c in cmds[:3]:
    print(f"  {c['e4']:5} {c['e1']:>8} {c['e2']:11} {len(c['lignes'])} line(s)")
