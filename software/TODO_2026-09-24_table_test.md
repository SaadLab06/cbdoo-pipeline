# To-do after the expedition table test (2026-09-24)

Installed on the laptop today: `CBDOO-Station-Setup.exe` 2026.09.24.1313 (one-folder build, starts in
~1.3 s, "Étiquettes du jour" icon, bench re-reads the sheet every 30 s and a newer paste wins a reused
bin, pedal takes a full 4K still). A new Setup installs over the old one: no uninstall.

## Tablet (Lukas asked, 2026-09-24)

- [x] **Fill the whole tablet screen.** (done 2026-09-24, build after 13:13) `web/poste.html` `fit()` scales a fixed 1024 x 768 layout, so
      the 16:10 tablet shows white bands on the sides. Stretch `#screen` to the window's shape
      (width = innerWidth / k, height = innerHeight / k) so the list and buttons use all the space.
- [x] **Full screen, free (option B chosen by Saad):** (done, Saad, 2026-09-26) Fully Kiosk Browser, FREE version: start URL
      `http://192.168.1.11:8000/poste`, fullscreen mode, keep screen on, start on boot; leave every
      PLUS option off (watermark). Lock = Android "Épingler l'application" with PIN, not Fully PLUS.
      A PWA "add to home screen" does not work: Chrome wants HTTPS, the tablet is on plain http.

- [x] **Count step (Lukas, 2026-09-24 13:24):** DONE in 2026.09.24.1345 (gift = 1, box = 1, max 20, wrong = recount, wrong twice = list opens with "Compté N, attendu M" in red). after the bin scan and BEFORE the checklist, a
      screen "Nombre de produit ?" with buttons 1 to 20; the worker counts the bags in the bin, taps
      the number, and moves on to the checklist automatically. Blind check (A11 today = 4: 3
      products + the gift). Waiting on Lukas: wrong number = block/recount or warn/continue; does a
      gift count, a box = 1 or its bags; ever more than 20; hide "N produit(s) à valider" until he
      has answered.

- [x] **More space between the checklist lines** (done: lines 68 -> 84 px) (Lukas, 2026-09-24): easier to read on the
      tablet. `web/poste.html` `.ligne` padding/gap; do it together with the fill fix above, since
      both change how many lines fit.

## Station

- [x] **Retake the photo of a packed parcel** (Saad, 2026-09-24): scanning a bin packed today reopens it
      for a new photo only (list read-only); scanning another open bin leaves it untouched. In 2026.09.24.1439.

- [ ] **"Vérifier les appareils" is slow to open** (Saad: the WINDOW is slow). Measured: the station
      hands over in 0.4 s; the rest is Chrome cold-starting the station's own profile when no station
      window is open. Chrome start-up flags added in run_station.py (not built yet, ship with the next
      build). Tip for the team: keep "Poste d'expédition" open all day, other windows then open fast.
- [x] **Remember the camera.** (done: picker on the check page card 4, bench asks by id, says when it is unplugged) The pages take Chrome's default camera: with the USB camera unplugged
      at start, the bench silently used the laptop's webcam (fixed today by disabling the built-in
      webcam in Device Manager). Store the chosen deviceId and ask for it by id.
- [x] **Photo shows slowly** (Saad, 2026-09-26): the tablet and the control page downloaded the
      3-12 MB 4K original to fill a small box. The laptop now makes a 1600 px copy of the same
      still in a Web Worker (~0.2 s, even with its screen asleep) and sends both in one request
      (`/poste/pedale?apercu=N`); screens show the copy (~150-300 KB), the control's zoom and the
      Drive journal keep the original. Control page preloads the original and the next parcel.
- [x] **Easy zoom on every photo** (Saad, 2026-09-26): `web/zoom.js`, one viewer for the tablet,
      the laptop, `/controle` and `/check`. Tap the photo: full screen, pinch / double-tap /
      wheel zoom where the finger or pointer is, drag to move, big + / − / Ajuster buttons, ✕,
      Échap or the phone's back button closes it. Opens on the light copy, swaps in the original.
- [x] Fix the stale smoke check "control page sends Catherine to the right address" in
      `tests/e2e_poste_exe.py` (card 6 builds the link from /lien since 2026-09-20).
- [ ] Commit today's work when Saad asks (never keys, config.json, private/, out/).

## Catherine

- [x] (done, Saad, confirmed 2026-09-30) Tailscale on the laptop (CBDOO account), `"C:\Program Files\Tailscale\tailscale.exe" funnel --bg 8001`,
      "Disable key expiry", copy her link from card 6 (never a screenshot), reboot test.

## Labels ("Étiquettes du jour", read only on the real sheet)

- [ ] Compare the button's file with the team's for the 7 orders of 2026-09-24 (22 labels):
      `python label_button\compare.py team.xlsx button.xlsx`.
- [ ] Lukas's answers: A31-style BOX DECOUVERTE (bags written in the product name, #N/A in the
      sheet), the grinder (no weight), gifts with no batch, box codes besides BSD / BWN.
- [ ] Rule for the team: the first bin is always set in the sheet (2026-09-24: bags went to B11 while
      the sheet said A11).

## Labels version A (2026-09-25)

- [x] Station page "Étiquettes du jour" does Lukas's phase B (export from Downloads, first bin
      proposed, paste, checks, file, printed orders remembered). Tests + live run on the copy pass.
- [ ] Lukas: OK to paste into the REAL sheet (he said on 09-15 "never paste into the real sheet").
      Robot is already EDITOR on the real sheet (Saad, 2026-09-26): the `allow_live_sheet` switch
      is now the only thing stopping a paste there. Saad had turned it on by hand on the laptop;
      Setup 2026.09.26.1603 carries it (`make_station_setup.py --version-a`) so installing no
      longer switches it off. Was: `"allow_live_sheet": true` in
      `label_button/private/config_live.json`, rebuild the Setup. Until then the laptop stays on version B.
- [ ] Lukas: is the production PC (export) the same PC as the bench laptop? The button reads the
      Downloads folder of the PC the station runs on.
- [ ] Still open from the spec: direct Zebra printing (phase C), reprint button, box codes list, grinder rule.
