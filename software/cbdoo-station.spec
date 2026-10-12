# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

hiddenimports = ['uvicorn.logging', 'uvicorn.loops.auto', 'uvicorn.protocols.http.auto', 'uvicorn.protocols.websockets.auto', 'uvicorn.lifespan.on']
hiddenimports += collect_submodules('cbdoo')
# the station reads the client's sheet through the label button (cbdoo/poste.py)
hiddenimports += ['button'] + collect_submodules('googleapiclient') + collect_submodules('google.oauth2')
# the scanner in USB COM mode (cbdoo/douchette.py, 2026-10-08): imported lazily, named here so it is bundled
hiddenimports += ['serial', 'serial.tools.list_ports', 'serial.tools.list_ports_windows']

# Start-up speed (measured 2026-09-24: 16-18 s to answer, against 2.8 s from source). The
# one-file exe unpacked 8,208 files / 249 MB into %TEMP% on EVERY start (11.4 s of it), so:
# one folder (COLLECT below), only the Sheets discovery document out of googleapiclient's
# 575 (see DOCUMENTS below), and none of the optional packages the build PC happens to have,
# which openpyxl, pydantic and websockets only import when present (checked: the station runs
# with every one of them blocked).
EXCLUDES = ['numpy', 'lxml', 'matplotlib', 'matplotlib_inline', 'IPython', 'ipykernel',
            'jupyter_client', 'jedi', 'zmq', 'tkinter', '_pytest', 'pytest', 'bs4', 'nbformat',
            'jsonschema', 'lark', 'rich', 'pygments', 'werkzeug', 'pandas', 'trio']

# The discovery documents the code builds a client from: label_button/button.py's
# build("sheets", "v4") is the only googleapiclient client the station makes (the parcel
# photos reach Drive through the Apps Script, never the Drive API). A new build() call needs
# its document here, or it fails on the bench with UnknownApiNameOrVersion (tests/test_build.py).
DOCUMENTS = ['sheets.v4.json']


a = Analysis(
    ['run_station.py'],
    pathex=['../label_button'],
    binaries=[],
    # only the pages the station serves (2026-10-12, verify2 installer#1): ('web', 'web') took the
    # whole folder, git-ignored files too, and Claude's .omc\state went to the client's laptop
    datas=[('web/*.html', 'web'), ('web/*.js', 'web')] + collect_data_files(
        'googleapiclient', includes=['discovery_cache/documents/' + d for d in DOCUMENTS]),
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
# pyinstaller-hooks-contrib's hook-googleapiclient.model collects all 575 discovery documents
# whatever `includes` says above (91 MB of a 158 MB bundle, verify2 installer#2): the others go
a.datas = [d for d in a.datas
           if 'discovery_cache/documents/' not in d[0].replace('\\', '/')
           or d[0].replace('\\', '/').rsplit('/', 1)[-1] in DOCUMENTS]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='cbdoo-station',
    icon='desktop/cbdoo.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,       # a UPX-packed DLL is unpacked again at every load: slower, and antivirus-bait
    console=False,   # no black window; run_station.py logs to station.log when nobody reads stdout
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
# dist\cbdoo-station\: cbdoo-station.exe + _internal\ (Python, the packages, web\), installed
# as they are by cbdoo-station.iss. Nothing is unpacked at start-up any more.
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='cbdoo-station',
)
