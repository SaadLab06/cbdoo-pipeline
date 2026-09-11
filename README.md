# cbdoo-pipeline

Design and control software for the CBDOO order-preparation line: a CBD pouch
fulfilment line that takes a WooCommerce order and returns a sealed, weighed,
photographed parcel.

Private working repository. It holds the machine design, the supplier research and the
software, in the state they are actually in.

## Start here

| If you want | Read |
|---|---|
| What the line does, station by station | [`English/PIPELINE_SCHEMA_EN.md`](English/PIPELINE_SCHEMA_EN.md) |
| The software: what exists, what does not, and why | [`software/SOFTWARE_PLAN.md`](software/SOFTWARE_PLAN.md) |
| To run the software | [`software/README.md`](software/README.md) |
| To install the expedition station | [`docs/EXPEDITION_SETUP_GUIDE.md`](docs/EXPEDITION_SETUP_GUIDE.md) |
| To hand a page to the packer | [`docs/EXPEDITION_OPERATOR_GUIDE_FR.md`](docs/EXPEDITION_OPERATOR_GUIDE_FR.md) |

## The idea the whole system rests on

A pouch is a row in a database with a QR code and a status. Every station is the same
three operations: read a QR, apply one rule, advance the status.

```
PRINTED -> PILED -> PRINT_VERIFIED -> FILLED -> WEIGHED_OK -> SEALED -> SORTED -> SHIPPED
                                            \-> WEIGHED_REJECT -> (back to FILLED)
                            \-> MISPRINT                        \-> REJECTED
```

There is no sequence counting anywhere, so a pouch pulled out of the flow shifts
nothing. The state machine is enforced rather than documented: a pouch cannot be sealed
without having been weighed, or shipped without having been sorted, whatever order the
stations happen to fire in.

## Layout

| Folder | What is in it |
|---|---|
| `software/` | The line service: domain rules, SQLite, scales, labels, gantry, HTTP/WebSocket API, the station screens, the ESP32 firmware, and a simulator that runs a synthetic production day |
| `docs/` | Station specs, setup and operator guides, supplier research, buy lists |
| `3d/` | OpenSCAD models and rendered build guides, per block |
| `blueprint/`, `svg/`, `png/`, `pdf/` | Generated drawings and their outputs |
| `scripts/` | The generators that produce everything in those four folders |
| `English/`, `Sources_FR/`, `Deliverables_FR/`, `Proposals/` | Client-facing documents |

Nothing is dumped at the root; see [`CLAUDE.md`](CLAUDE.md) for the folder rule.

## Running the software

```bash
cd software
pip install -r requirements.txt
python -m pytest tests -q          # 122 tests, no hardware needed
python -m cbdoo.sim --orders 130 --seed 7 -v
uvicorn cbdoo.api:app --host 0.0.0.0 --port 8000
```

Every guessed constant is marked `CALIBRATE` or `NOT FINAL` in the file it lives in.
Nothing that needs a measurement has been given a plausible-looking default.
