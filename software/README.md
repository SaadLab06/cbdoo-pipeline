# CBDOO line software

Control software for the CBD pouch order-preparation line. Read
[SOFTWARE_PLAN.md](SOFTWARE_PLAN.md) first: it covers what exists, what does not, and why.

> **Status, 2026-09-11.** The expedition station is complete and packaged as
> `cbdoo-station.exe`. 221 tests pass and it has been driven end to end over real HTTP
> with the hardware absent. **It has never been run against the real scanner, pedal,
> camera or printer.** That acceptance run is section 8 of
> [docs/EXPEDITION_SETUP_GUIDE.md](../docs/EXPEDITION_SETUP_GUIDE.md) and it comes
> before anything else, including switching on the real carrier label (finished, two
> environment variables away, deliberately parked until the bench is proven).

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

### Connecting the shop

Set three variables and the service pulls new paid orders by itself, every minute:

```bash
set CBDOO_WOO_URL=https://cbdoo.fr
set CBDOO_WOO_KEY=ck_...
set CBDOO_WOO_SECRET=cs_...
```

A **read-scoped** key is all it should ever be given: nothing here writes back to the
shop. Leave them unset and the line still runs, fed by `POST /orders`.

`GET /intake` says whether the shop is connected and when it was last read;
`POST /intake/poll` pulls immediately instead of waiting out the interval;
`GET /held` lists pouches that came in but cannot run, with the reason for each.

Scales are opt-in the same way, because the ports differ per bench:

```bash
set CBDOO_SCALES=1=COM3:kern,2=COM4:radwag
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

On the expedition laptop there is nothing to type: run `CBDOO-Station-Setup.exe` once (see
Packaging below), then the desktop icon "Poste d'expédition" opens the station. The laptop
needs no Python at all. On a dev machine `desktop\start-expedition.bat` still works: it runs
`python -m uvicorn` when no `cbdoo-station.exe` sits next to it.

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
| `cbdoo/woo.py` | WooCommerce intake: order to pouch lines, and the poller that pulls new paid orders. |
| `cbdoo/sim.py` | A whole synthetic production day, with invariant checks. |
| `web/` | The four screens. Plain HTML, no build step, no framework. |
| `desktop/` | The app icon, and two `.bat` files for a dev machine (the bench uses the installer's icons). |
| `run_station.py` | Entry point PyInstaller builds into `cbdoo-station.exe`; `--app` is the installed station (see Packaging). |
| `cbdoo-station.iss`, `make_station_setup.py` | The bench installer, `CBDOO-Station-Setup.exe` (see Packaging). |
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

   Set the winner as `CBDOO_PRINTER`, or, on a packaged station, open `/devices` and
   set it there instead: same result, no terminal. Then confirm the QR reads off
   glossy pouch film at roughly 15 degrees off perpendicular, and adjust
   `QR_MAGNIFICATION` in `cbdoo/zpl.py` if it misses.

3. **Set the real tolerances** in `cbdoo/domain.py` (`Tolerance`) once the bench
   vibration on the Radwag is known. The defaults are conservative, not measured.

Every guessed constant is marked `CALIBRATE` or `NOT FINAL` in the file it lives in.

## Packaging for a non-technical bench

Whoever wires up the expedition laptop should never see a terminal, a `pip install`,
or a Python download. Build `cbdoo-station.exe` once and give them that instead:

```bash
pip install pyinstaller pywin32
python -m PyInstaller cbdoo-station.spec --noconfirm --clean
```

`cbdoo-station.spec` is the source of truth for the exe and is tracked in git (2026-10-12;
before, `.gitignore`'s `software/*.spec` kept it out, so no checkout could rebuild a Setup):
one folder, `../label_button` on the path for `button`, the uvicorn, Google and pyserial hidden
imports, no console window, the icon, only the pages of `web/` (`*.html`, `*.js`) and only the
discovery documents the code builds a client from (`DOCUMENTS`: Sheets v4). Edit the spec, never
regenerate it from a `pyinstaller` command line: the old long form that used to stand here
(`--onefile`, no `button`, a console) built an exe that no longer starts.

That produces `dist\cbdoo-station\` (`cbdoo-station.exe` plus `_internal\`): one folder, not
one file, since 2026-09-24, because the one-file exe unpacked 249 MB into `%TEMP%` at every start
(16-18 s before the window). Smoke it (`python tests/e2e_poste_exe.py`, every line
PASS), then wrap it in the installer with Inno Setup 6:

```bash
python make_station_setup.py --config ../label_button/private/config_live.json
```

Its line in `setups/versions.txt` names the commit, then `+ uncommitted changes` when a tracked
file of `software/` or `label_button/button.py` differs from it, and `+ not in git: ...` for any
file the build took that git does not have (a page in the built `web\`, a module in `cbdoo/`).

`CBDOO-Station-Setup.exe` installs the exe plus the label button's `config.json` and key into
Program Files (the station reads the day's orders from the same Google Sheet as the label
button: `cbdoo/poste.py`, SOFTWARE_PLAN.md §9), adds the desktop and Start-menu icons ("Poste
d'expédition", "Étiquettes du jour", "Vérifier les appareils", "Redémarrer le poste"), opens TCP
8000 to private networks for the tablet, and stops a running station before replacing it. The
icons run `cbdoo-station.exe --app`: no console window, and the database, photos, `printer.txt`
and the logs live in `%LOCALAPPDATA%\CBDOO Station`, so an update or an uninstall never touches
them. The logs are one file a day since 2026-10-12 (`cbdoo/logs.py`): `logs\station-YYYY-MM-DD.log`
(UTF-8, dated lines, Catherine's key masked, the station's probes of itself left out) and
`logs\evenements-YYYY-MM-DD.jsonl` (one JSON line per « Préparer les étiquettes » click); each
click's raw WooCommerce export is copied into `Étiquettes du jour\exports\`. "Redémarrer le
poste" (`--redemarrer`) stops only the server on port 8000 and lets the watchdog start a new
one: never Task Manager. An update is
the new Setup run over the old one. On the tablet: `http://<laptop>:8000/poste`. Printer setup
lives in the `/devices` page (`LineService.set_printer`): no config file to hand-edit.

The installer is not code-signed, so SmartScreen says "Windows protected your PC" on first
run: More info, Run anyway.

`pywin32` has to be installed on **this** machine (the one running `pyinstaller`), not
the bench laptop: PyInstaller bundles it into the exe at build time, which is what lets
a USB printer (`windows:<queue>`) work on a laptop that never runs `pip install`
anything. Skip it and USB printing still fails on the bench, just later and more
confusingly.

Rebuild whenever `cbdoo/` or `web/` changes; the exe is a snapshot, not a live link
to the source.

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
