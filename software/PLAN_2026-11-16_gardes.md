# Gardes contre les erreurs d'utilisation (Saad, 2026-11-16)

The team keeps making the same mistakes and then says the app is broken: « Vérifier les appareils »
(web/devices.html) left open while the bench runs, the bench not reopened after a camera change, not
knowing which switches are on. Saad asked for all seven guards below, in one Setup.

Branch: `setup3/integration` (shipped code lives here, not main). Code comments in English, every UI
string in French. Never write the em dash character in any file. Follow the existing style of each
file (long explanatory comments with a date, `ponytail:` comments for deliberate shortcuts).

## Facts this plan rests on (checked in the code)

- Both windows run in ONE Chrome profile (`%LOCALAPPDATA%\cbdoo-station`, run_station.py:70), origin
  `http://localhost:8000`: they share localStorage and `navigator.locks`.
- The bench window is `/poste?appareils=1` (`APPAREILS` in poste.html). The tablet is `/poste`.
- The bench reads its camera ids from localStorage ONCE at start (poste.html ~1313). A camera changed on
  the test page is ignored until the bench is reopened.
- Only one camera streams at a time (poste.html ~1423): camera 1 (parcel) normally, camera 2 (label)
  between press 1 and press 2. Not streaming because the other one is on is NORMAL, never an error.
- The scanner is in USB COM mode: `douchette.demarrer(..., lambda code: _poste().scan(code, fond=True))`
  (api.py:101) sends every scan to the bench whatever window is in front. devices.html only listens to
  the keyboard, so on the test page a scan is never shown AND silently opens a bin on the bench.
- The pedal is a global F13 hot key (pedale_globale): `_appui_pedale` (api.py:182) sends
  `{"topic":"pedale"}` to the bench sockets (`_bancs`, registered by the text "banc" on /ws). The window
  never gets the keydown, so the pedal test on devices.html never passes either.
- Switches live in `poste_options.json` (`_options()`, `POST /poste/options`, api.py ~2820).
- Server state reaches both screens through `Poste.etat()` -> `_publier` -> `api._fanout` -> ws topic
  "poste". `Poste._change()` recomputes and pushes. `_noter(texte)` writes one dated line in station.log.
- Port 8001 is the outside door (distant.py): only its own short list. `/ws` IS reachable there
  (Catherine's page), so anything a socket can ask must be refused unless it comes from localhost.

## The seven guards

### 1. One owner for the devices: the test page pauses the bench

- devices.html opens a socket on `/ws` and sends the text `"test"`. The server keeps `_tests: dict[ws, loop]`
  like `_bancs`. Accept `"test"` ONLY from `sock.client.host` in (`127.0.0.1`, `::1`), otherwise ignore.
  The socket itself is the lease: the window closes, the socket closes, the test is over. No heartbeat.
- First test socket in: `poste.test_ouvert = "HH:MM"`, journal line, push. Last test socket out:
  `poste.test_ouvert = None`, journal line with how long it stayed open, push.
- Bench window (`APPAREILS`), while `E.test_ouvert`: stop both cameras (`couper`), no reopen (accorder
  does nothing), no QR frames, pedal and keyboard scans ignored. Full screen grey pause:
  « En pause : « Vérifier les appareils » est ouvert sur le portable depuis HH:MM » and one big button
  « Fermer le test et reprendre le poste ».
- When `test_ouvert` goes from a value to null, the bench WINDOW reloads itself (`location.reload()`),
  which picks up the cameras chosen meanwhile. The tablet does not reload, it just re-renders.
- Tablet: the same pause screen and the same button (the button works remotely, through the server).
- The button: `POST /poste/test/fermer` (JSON body `{"qui": "tablette"|"portable"}`, content-type check
  like `/poste/options`). The server sends `{"topic":"fermer_test"}` to every test socket and journals it.
- devices.html on `fermer_test`: stop its cameras, close its socket, `window.close()`. If the window is
  still there 1 s later, cover the page with « Le poste a repris les appareils : fermez cette fenêtre ».
- devices.html top banner while open: « Le poste d'expédition est en pause tant que cette page est
  ouverte » + button « Fermer et reprendre le poste » (does the same as `fermer_test`, locally).

### 2. Scans and pedal go to the test page while it is open

- One entry for every scan: the douchette callback AND `POST /poste/scan` go through the same check.
  Test page open: send `{"topic":"test_scan","code":code,"mode":"COM"|"clavier"}` to the test sockets,
  journal « scan pendant le test : A12 (montré au test, aucun bac ouvert) », return without touching the
  bench. The HTTP path returns `{"ok": true, "test": true}` (no bin opened).
- `_appui_pedale`: test page open: send `{"topic":"test_pedale"}` to the test sockets instead of the bench.
- devices.html: `test_scan` -> card 2 OK « Lu : A12 (mode USB COM : marche même fenêtre du poste
  derrière) »; `test_pedale` -> card 3 OK « Pédale reçue (F13, captée par le poste même fenêtre derrière) ».
  Keep the existing keyboard checks for a scanner still in keyboard mode.

### 3. Status bar on the bench (tablet and laptop window)

`Poste.etat()` gains a top-level `"appareils"` block, rendered as one compact row of chips on every bench
screen, both devices. Chip colours: ok green, attention amber, bloqué red, off grey.

```
"appareils": {
  "fenetre":  true|false,                               # a "banc" socket is connected
  "douchette":{"etat": "ok"|"clavier", "texte": "COM4"|"mode clavier"},
  "cam1":     {"etat": "ok"|"bloquee"|"inconnue", "texte": str, "modifie": "14:32"|"15/11"|null},
  "cam2":     {"etat": "ok"|"bloquee"|"aucune"|"inconnue", "texte": str, "modifie": ...},
  "qr":       {"on": bool, "modifie": ...},             # switch camera_qr
  "au_scan":  {"on": bool, "modifie": ...},             # switch au_scan
  "pedale":   {"vu": "14:31"|null}                      # last press today (hot key or /poste/pedale)
}
```

- `douchette`: add a module variable `douchette.port_lu: str | None` (set while a port is being read,
  None otherwise). ok = « Douchette COM4 », clavier = amber « Douchette : mode clavier (fenêtre du poste
  devant) ».
- `cam1`/`cam2`: what the bench window last reported (guard 5); « inconnue » until a report arrives or
  when no report for 90 s.
- `fenetre` false: red chip « Fenêtre du poste fermée sur le portable ».
- `modifie`: « changé à 14:32 » today, « changé le 15/11 » before, nothing when never changed.
- Labels: « Douchette », « Caméra colis », « Caméra étiquette », « Lecture QR », « Impression au scan »,
  « Pédale ». Off switches read « Lecture QR : non ».

### 4. The device journal (to answer « l'appli a planté »)

- `journal_appareils(texte)`: one dated line appended to `appareils_journal.txt` next to
  `poste_options.json` (`_options_path().parent`), AND `_noter(texte)` for station.log. Never raises.
  Keep the file bounded: past 3000 lines, keep the last 2000.
- `GET /poste/appareils/journal?n=200`: the last n lines, newest first.
- devices.html: a new full-width card « Journal des appareils » with the last 100 lines.
- Journaled: test opened / closed (+ minutes open) / closed from the bench (qui); scan or pedal sent to the
  test; camera blocked (which, why) and back (after how long); camera re-bound to another USB port;
  switch changed (which, before -> after); camera choice changed on the test page (old name -> new name);
  morning check done (seconds, steps) or skipped (which steps were missing); douchette COM port lost /
  found (transitions of `port_lu`, said once each); bench window socket count 0 -> 1 and 1 -> 0.

### 5. Block instead of warn: a camera down stops the bench

- The bench window computes each camera's state and reports it: `POST /poste/appareils`
  `{"cam1": {"etat","texte","nom"}, "cam2": {...}}` on every change and every 30 s. The server stores it,
  journals transitions (ok -> bloquee with the reason, bloquee -> ok with the duration), pushes on change.
- Blocked = the camera failed to open (`cam.err` set) for more than 3 s while it is the one wanted, OR its
  saved deviceId is absent from `enumerateDevices()` (check at start, on `devicechange`, every 30 s).
  Camera 2 counts only when one is chosen (`voulue(1)`). Never blocked while the other camera is
  legitimately streaming, never while the bench is paused for the test.
- Blocked: full red stop screen on the laptop window AND the tablet: « STOP : caméra du colis
  indisponible » (or « caméra de l'étiquette »), the reason from `pourquoiCam`, « Le poste reprend tout
  seul dès qu'elle revient. », and a big button « Réparer ». Pedal presses are refused while blocked.
  Scans still reach the server (nothing is lost; the screen comes back on the parcel).
- Automatic fix, run on every `devicechange` and by « Réparer » (the « insist » path, tablet button goes
  through `POST /poste/appareils/reparer` -> `{"topic":"reparer"}` to the bench sockets):
  1. the test page is open -> close it (guard 1);
  2. saved id gone but exactly ONE device has the saved camera NAME and is not the other camera's id ->
     adopt it: write the new id to localStorage, journal « caméra du colis retrouvée sur un autre port
     USB ». The two cameras are the same UGREEN 4K model, so the "not the other camera's id" rule matters;
     ambiguous = do not guess, the stop screen says « choisissez-la sur « Vérifier les appareils » »;
  3. `reprendre()` and open the wanted camera now.
- Names: devices.html saves `cbdoo.camera_nom` and `cbdoo.camera_etiquette_nom` with the ids; the bench
  saves the track label when it first streams a camera (for installs that never had a name stored).
- Camera 2 only: after « Réparer » failed once, a second button « Continuer sans la caméra de l'étiquette »
  appears; it lifts the block until that camera works again or the window reloads, journaled. Camera 1
  never gets that button (no parcel photo = no control for Catherine).

### 6. Switch changes leave a trace

- `poste_options.json` keeps `"modifie": {"au_scan": "2026-11-16 14:32", ...}` per switch, written only
  when the value really changes. `_options()` returns it. Journal « Impression au scan : non -> oui ».
- Camera choices: devices.html posts `POST /poste/appareils/choix {"cam": 1|2, "nom": str}` on change;
  stored as `modifie.cam1` / `modifie.cam2`, journaled with the old and new names.
- The status bar shows these times (guard 3).

### 7. Morning check (about 20 s, once a day)

- New switch on devices.html, in « Automatismes »: « Contrôle du matin : lecture d'un QR par la caméra »,
  key `matin_qr`, OFF by default (Saad: the QR camera is not used yet). No master switch for the check
  itself: the « Passer » button is the escape.
- Server state on `Poste`: `self.matin` = None (done today, or not wanted) or
  `{"jour", "debut": "HH:MM", "t0", "etapes": {"scan": None|"COM4"|"clavier", "pedale": bool,
  "cam1": bool, "cam2": bool|None (None = no label camera chosen), "qr": bool|None (None = matin_qr off)}}`.
  Created on the first `etat()` of a new day (`_jour()`). `Poste(..., matin=lambda: False)` by default so
  existing tests are untouched; api.py passes `lambda: True`.
- Shown only on the scan screen (no parcel open), on both devices, as a full overlay « Contrôle du matin »
  with one line per step, ticked as they pass:
  1. « Scannez un bac » -> any scan (COM or keyboard) while the check is pending and no parcel is open is
     CONSUMED by the check (never opens the bin): « Douchette OK (COM4) ».
  2. « Appuyez sur la pédale » -> the bench window, seeing `E.matin` pending, does NOT take a parcel
     photo: it reports `pedale`, grabs a frame from camera 1 and checks it is a real image (downscaled
     canvas: mean luminance > 15/255 and standard deviation > 4), reports `cam1`; if a label camera is
     chosen it switches to camera 2 (one at a time, same `couper`/`ouvrirCam` path), checks a frame,
     reports `cam2`, then comes back to camera 1. Thumbnails shown on the overlay.
  3. only if `matin_qr`: « Montrez un QR de sachet à la caméra » -> frames go to `/poste/qr` during this
     step; `Poste.camera()` marks `qr` when any code is read.
  - Steps posted by the window: `POST /poste/matin/etape {"cle": "pedale"|"cam1"|"cam2", "ok": bool,
    "texte": str}` (JSON content-type check).
- All steps done -> journal « contrôle du matin OK en 18 s (douchette COM4, pédale, caméra colis, caméra
  étiquette) », `self.matin = None`, push.
- « Passer » appears 30 s after the overlay first showed: confirm « Passer le contrôle ? Ce sera noté au
  journal. » Oui -> `POST /poste/matin/passer` -> journal what was missing, `self.matin = None`.
- Bench window closed while the check waits for pedal/cameras: that line says « Ouvrez « Poste
  d'expédition » sur le portable ».

## Who builds what (two agents, same checkout, disjoint files)

- **Server agent**: `cbdoo/api.py`, `cbdoo/poste.py`, `cbdoo/douchette.py`, `web/devices.html`, Python
  tests (new `tests/test_gardes.py` preferred), `tests/e2e_poste_exe.py` (the smoke must pass the morning
  check first, e.g. `POST /poste/matin/passer`, or by scan + steps). Also every other place a test drives
  a real station.
- **Bench agent**: `web/poste.html` and its page tests (new `tests/test_gardes_page.js` preferred, plus
  fixes to `tests/test_poste_page.js` if the new overlays break it).
- The JSON shapes, endpoints, topics and French strings above are the contract. Do not change them
  without saying so in the final report.

## Done means

- `python -m pytest software/tests -q` (or the project's usual command) passes, every `tests/*_page.js`
  suite passes with node, no em dash added anywhere.
- Each guard has at least one test that fails if the guard breaks.
