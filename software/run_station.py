"""Entry point PyInstaller builds into cbdoo-station.exe.

Only reason this file exists: `uvicorn cbdoo.api:app` from the command line needs
a Python on PATH to run. This is the same call, frozen into one double-clickable
.exe, so the bench laptop needs neither. start-station.bat still owns opening the
browser in kiosk mode - this only serves the app, exactly like the dev command did.
"""
import os

import uvicorn

from cbdoo.api import app  # imported directly, not by string: PyInstaller has to
                            # see this at analysis time to bundle cbdoo.api at all


def main() -> None:
    port = int(os.environ.get("CBDOO_PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")


if __name__ == "__main__":
    main()
