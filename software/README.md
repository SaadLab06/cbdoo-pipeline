# CBDOO line software

Control software for the CBD pouch order-preparation line. Read
[SOFTWARE_PLAN.md](SOFTWARE_PLAN.md) first: it covers what exists, what does not, and why.

## Quick start

```bash
pip install -r requirements.txt
```

Run the tests (no hardware needed):

```bash
python -m pytest tests -q
```

Simulate a Monday peak end to end:

```bash
python -m cbdoo.sim --orders 130 --seed 7 -v
```

Start the line service:

```bash
uvicorn cbdoo.api:app --host 0.0.0.0 --port 8000
```

| URL | Opened on | What it is |
|---|---|---|
| `/fill` | filling tablet | the filling station |
| `/ship` | **the expedition laptop, over `localhost` only** | the bench app: scanner, pedal, camera |
| `/view` | expedition tablet | read-only mirror of the bench |
| `/devices` | the expedition laptop | install check for the three devices |

`/ship` is not portable to a tablet: `getUserMedia` needs a secure context, which
`http://localhost` is and `http://192.168.x.x` is not. Full setup:
[docs/EXPEDITION_SETUP_GUIDE.md](../docs/EXPEDITION_SETUP_GUIDE.md).

On the expedition laptop there is nothing to type — double-click
`desktop\start-expedition.bat`.

## Layout

| File | What it is |
|---|---|
| `cbdoo/domain.py` | Pure rules. No I/O. Formats, tare, weight verdicts, pouch state machine, bin allocation. |
| `cbdoo/db.py` | SQLite schema and the append-only event log (per-pouch traceability). |
| `cbdoo/scales.py` | Serial protocol parsers, bridge threads, stability latch, fake scale. |
| `cbdoo/zpl.py` | Label rendering with QR, raw printing over TCP 9100. |
| `cbdoo/gantry.py` | Bin to G-code, FluidNC client, fake gantry. |
| `cbdoo/service.py` | `LineService`: one method per station. Hardware injected, so tests and the simulator use fakes. |
| `cbdoo/api.py` | FastAPI. REST for stations, WebSocket for tablets, plain-text scale reads for the ESP32. |
| `cbdoo/sim.py` | A whole synthetic production day, with invariant checks. |
| `web/` | The four screens. Plain HTML, no build step, no framework. |
| `desktop/` | Two `.bat` files: launch the expedition station, and check its devices. |
| `firmware/station17/` | ESP32 cycle controller for the double-check station. |

## Before going live

Three things must happen, in this order:

1. **Capture a real scale stream** and confirm the parser:
   ```bash
   python -m cbdoo.scales capture COM3 --seconds 30 --out kern_raw.txt
   ```
   Paste ten lines into `SAMPLES` in `cbdoo/scales.py` and re-run the tests.

2. **Point at the printer, then print one real label.** One string says where labels
   go, because a network printer and a USB one are not reached the same way:

   ```bash
   python -m cbdoo.zpl printers                    # USB queues on this PC
   python -m cbdoo.zpl test --to tcp://192.168.1.50:9100
   python -m cbdoo.zpl test --to "windows:ZDesigner ZD421"
   ```

   Set the winner as `CBDOO_PRINTER`. Then confirm the QR reads off glossy pouch film at
   roughly 15 degrees off perpendicular, and adjust `QR_MAGNIFICATION` in `cbdoo/zpl.py`
   if it misses.

3. **Set the real tolerances** in `cbdoo/domain.py` (`Tolerance`) once the bench
   vibration on the Radwag is known. The defaults are conservative, not measured.

Every guessed constant is marked `CALIBRATE` or `NOT FINAL` in the file it lives in.

## Design notes

- **No MQTT broker.** FastAPI's WebSocket carries the same messages at this scale. One
  fewer daemon to keep alive.
- **No ORM.** Five tables and hand-written SQL is less code than the configuration an
  ORM would need.
- **The verdict lives on the PC, not the ESP32.** Changing a tolerance is a config edit,
  not a reflash of a board bolted inside a cabinet.
- **Station 17 fails closed.** If the network drops, the pouch is rejected. A pouch that
  cannot be verified must not reach the sealer.
- **The state machine is enforced.** A pouch cannot be sealed without being weighed or
  shipped without being sorted, regardless of what order the stations fire in.
