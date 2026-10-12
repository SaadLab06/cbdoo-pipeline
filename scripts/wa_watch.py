"""New WhatsApp messages from Michal / Lukas -> feedback/messages.log (+ media in feedback/images/).

Reads the local whatsapp-mcp bridge database (E:\\Saad\\whatsapp-mcp, the bridge must be running to sync).
Only works 06:00-19:00 Algeria time; the first check of a day picks up everything since the last
message it logged (feedback/.watch_state), so nothing sent overnight is missed.

  python -I -X utf8 scripts/wa_watch.py           # keep watching (prints each new message), sleeps outside hours
  python -I -X utf8 scripts/wa_watch.py --once    # one catch-up pass, for the scheduled task
"""
import json, shutil, sqlite3, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB = r"file:E:\Saad\whatsapp-mcp\whatsapp-bridge\store\messages.db?mode=ro"
OUT = Path(__file__).resolve().parent.parent / "feedback"
LOG, STATE, IMAGES = OUT / "messages.log", OUT / ".watch_state", OUT / "images"
# Each person can write from two chats: phone number and hidden LID (Lukas moved to his LID on 12 Oct 14:57)
CHATS = {"13516278865945@lid": "Michal", "33640124133@s.whatsapp.net": "Michal",
         "33648091511@s.whatsapp.net": "Lukas", "228380758778097@lid": "Lukas"}
DEFAULT_SINCE = "2026-10-12 13:49:24+01:00"
ALGIERS = timezone(timedelta(hours=1))   # ponytail: Algeria is UTC+1 all year (no DST), no tzdata needed
START, END = 6, 19


def download(msg_id, jid, who, ts):
    req = urllib.request.Request("http://127.0.0.1:8080/api/download", method="POST",
                                 data=json.dumps({"message_id": msg_id, "chat_jid": jid}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.load(r)
        if not res.get("success"):
            return f"DOWNLOAD FAILED: {res.get('message')}"
        src = Path(res["path"])
        dest = IMAGES / f"{who.lower()}_{ts[5:10]}_{ts[11:16].replace(':', '')}_{msg_id[:10]}{src.suffix}"
        IMAGES.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        return f"images/{dest.name}"
    except Exception as e:   # bridge down: keep the text, say the media is missing
        return f"DOWNLOAD FAILED: {e}"


def poll(state):
    """state = {chat_jid: last timestamp logged}; one cursor per chat so a chat that appears late is never skipped."""
    db = sqlite3.connect(DB, uri=True, timeout=10)
    try:
        rows = []
        for jid in CHATS:
            rows += db.execute("select id,chat_jid,timestamp,is_from_me,content,media_type from messages "
                               "where chat_jid=? and timestamp>?", (jid, state.get(jid, DEFAULT_SINCE))).fetchall()
    finally:
        db.close()
    lines = []
    for i, jid, ts, me, content, media in sorted(rows, key=lambda r: r[2]):
        who = CHATS[jid]
        text = (content or "").strip().replace("\n", "\n      ")
        line = f"[{ts[:16]}] [msg:{i[:10]}] {'Saad' if me else who} ({who} chat): {text}"
        if media:
            line += f"  [{media.upper()}: {download(i, jid, who, ts)}]"
        lines.append(line)
        state[jid] = max(state.get(jid, DEFAULT_SINCE), ts)
    return lines


def load_state():
    if not STATE.exists():
        return {}
    raw = STATE.read_text(encoding="utf-8").strip()
    if raw.startswith("{"):
        return json.loads(raw)
    # old single-cursor file: it only covered Michal's LID chat and Lukas's phone chat
    return {"13516278865945@lid": raw, "33648091511@s.whatsapp.net": raw}


def check(state):
    try:
        lines = poll(state)
    except sqlite3.Error as e:   # bridge mid-write or not started yet: retry next tick
        print(f"(whatsapp db not readable: {e})", flush=True)
        return
    if lines:
        with LOG.open("a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        STATE.write_text(json.dumps(state, indent=1), encoding="utf-8")
        print("\n".join(lines), flush=True)


state = load_state()
if "--once" in sys.argv:
    check(state)
    sys.exit()
while True:
    now = datetime.now(ALGIERS)
    if START <= now.hour < END:
        check(state)
        time.sleep(15)   # ponytail: polling the bridge's SQLite; a bridge webhook only if 15 s is too slow
    else:   # sleep until 06:00; the first check then catches up the whole night
        wake = now.replace(hour=START, minute=0, second=0, microsecond=0)
        if now.hour >= END:
            wake += timedelta(days=1)
        time.sleep(min((wake - now).total_seconds(), 600))
