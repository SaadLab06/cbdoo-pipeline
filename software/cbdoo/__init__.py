"""CBDOO line software.

Layout:
    domain.py   pure rules — formats, tare, verdicts, state machine, bin allocation
    db.py       SQLite schema + the append-only event log
    scales.py   serial protocol parsers, bridge threads, fake scale
    zpl.py      label rendering + raw TCP printing
    gantry.py   bin -> G-code, FluidNC client, fake gantry
    service.py  LineService — one call per station, hardware injected
    api.py      FastAPI: REST for stations, WebSocket for tablets
    sim.py      runs a whole simulated day end to end, no hardware
"""

__version__ = "0.1.0"
