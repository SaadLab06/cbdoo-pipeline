# Zone E: installing the expedition station

*Written 2026-09-09, after the hardware arrived. For whoever sets the bench up, once.
The operator's one-page version is `EXPEDITION_OPERATOR_GUIDE_FR.md`.*

*Design and dimensions: `EXPEDITION_TABLE.md`. Code: `software/`.*

> **Scope, stated 2026-09-11: only this station is being built. No part of the
> automated filling line exists.** The bins arrive filled by hand from the Google Sheet,
> exactly as today, and the gantry does not touch them. The bench therefore checks each
> parcel against the ORDER: every bag the order calls for is a line on the screen, and
> the worker taps it as it goes into the box. Tapping and not scanning, because every
> doypack of one order carries the same QR.
>
> **Status, 2026-09-11. The software is packaged and fully tested against itself. It
> has never been run against the real equipment.** 215 automated tests pass and the
> station has been driven end to end over real HTTP, but a test suite cannot tell you
> that this scanner sends Enter, that this pedal sends F13, or that this printer
> accepts raw ZPL. **§8 is the next thing to do, and nothing else should be started
> before it passes.**
>
> The carrier label is **parked on purpose** until then. It is finished in the code and
> two environment variables away from printing the shop's real Colissimo label (§4),
> but wiring a live shop into a bench whose scanner has never been tested would mean
> debugging two unknowns at once. Get §8 green first, then spend ten minutes on §4.

---

## 1. What runs where, and why it is split in two

```
   LAPTOP  (on the bench, or on its shelf under it)      TABLET  (on the arm, eye level)
   ─────────────────────────────────────────────        ──────────────────────────────
   desktop\start-expedition.bat                          http://<laptop-ip>:8000/view
     ├── python -m uvicorn cbdoo.api:app  :8000            read-only mirror
     │     ├── data\cbdoo.db      the line                 no camera, no buttons
     │     └── data\photos\       parcel photos            says what to do next
     └── Chrome --app=localhost:8000/ship
           ├── scanner  → HID keyboard, types + Enter
           ├── pedal    → HID keyboard, sends F13
           └── camera   → getUserMedia
```

The split is not a preference. **`getUserMedia()` only runs in a browser "secure
context".** `http://localhost` counts as one by specification; `http://192.168.1.x:8000`
does not. So a tablet loading the bench page over the LAN gets everything except the
camera, silently. No error, just a black rectangle. The devices therefore have to live
on the machine that serves the page, and the tablet becomes a display.

That is the same reason the mini-PC-vs-tablet diagram exists
(`png/E_MiniPC_vs_Tablet.png`). The laptop replaced the mini PC; the argument is
unchanged.

**One consequence worth knowing:** the laptop is now the line's server. If the rest of
the line (filling tablet, station 17, gantry) runs against this same machine, it must
stay on and on the network during production. If the expedition bench is being
commissioned on its own, that is fine too (see §8).

---

## 2. Install, once, on the laptop

Two ways to do this, and the difference only matters to whoever is doing the install.

**Packaged (recommended for a non-technical install).** I hand over a folder
containing `cbdoo-station.exe`, `desktop\`, and nothing else. No Python, no `pip`, no
terminal: unzip it anywhere and go straight to double-clicking
**`software\desktop\start-expedition.bat`** below. `start-expedition.bat` finds the
`.exe` next to itself and runs that instead of a `python` command.

**From source (for a dev machine).** Python 3.11 or newer, "Add python.exe to PATH"
ticked at install time:

```bat
cd software
pip install -r requirements.txt
python -m pytest tests -q
```

221 tests, about 15 seconds, no hardware needed. If they pass, the logic is intact and
anything that fails from here is wiring.

Either way, then double-click **`software\desktop\start-expedition.bat`**.

It starts the service, waits until it actually answers rather than sleeping and hoping,
and opens Chrome (or Edge) in `--app` mode: a window with no tabs and no address bar,
so there is nothing for the operator to navigate away into.

Windows Firewall asks once, on the first run. Answer **Private networks**, which is what
lets the tablet reach it. Answering "no" is the single most common reason the tablet
shows nothing later.

### Where the data lives

Everything the station produces goes in **`software\data\`**:

| | |
|---|---|
| `data\cbdoo.db` | orders, pouches, bins, and the append-only event log |
| `data\photos\7001.jpg` | one parcel photo per order, named after the order |

Back up that folder and you have backed up the station. Nothing else on the laptop
matters.

---

## 3. The three devices

Run **`software\desktop\check-devices.bat`** and work down the page. It prints the
value it actually saw for each device, because all three fail the same way from the
operator's side (nothing happens) while the fixes are completely different.

### Scanner (E3): must send an Enter suffix

The page reads keystrokes, so the scanner has to behave like a keyboard that finishes
each code with Enter. Out of the box many do not.

- Set it to **presentation / auto-sense mode** so it fires when a code enters its field
  and the operator never pulls a trigger.
- Set the suffix to **Enter (CR)**. Both settings are configuration barcodes in the
  scanner's own manual. Scan them once, they stick in the scanner.

The check page distinguishes the scanner from the keyboard by timing: a scanner types a
12-character code in under a tenth of a second, a person cannot. If it reports *"lu :
XYZ mais sans Entrée à la fin"*, the read is fine and only the suffix is missing.

### Pedal (E8): must send F13

PCsensor pedals ship with their own configuration utility. Open it, set the single
pedal to send **F13**, save to the pedal.

F13 and not, say, F5, because F13 is a key that exists in the HID tables but on no
keyboard anyone owns, so nothing else on the machine claims it. The check page names
whichever key it received, so a wrong mapping is readable rather than guessable.

### Camera (E5/E6/E7): mount, then permit

- Lens **650 mm above the bench top** (1550 AFL), pointing straight down at the mat.
- Prefer **fixed focus**. Autofocus hunts on a flat mat and costs about a second per
  shot, 130 times a day.
- LED bar on the same boom, 5000 K, diffused. A photo used as proof of contents needs
  even light.

Chrome asks for camera permission on the first shot. Allow it. The permission is
remembered in the station's own browser profile (`%LocalAppData%\cbdoo-station`), which
is why both `.bat` files use that same profile: the permission you grant on the check
page is the one the bench app will use.

Check the framing on the check page: a 65° 1080p webcam at that height frames about
828 × 466 mm, and still 637 × 358 mm when a 150 mm-tall parcel raises the subject. The
560 × 350 mat fits inside both, so the framing never needs re-tuning per parcel size.

---

## 4. The label printer

The printer was already on site, so this is a matter of pointing at it rather than
buying one. Which way it is wired decides one config string, and getting it wrong is a
station that silently prints nothing, so find out first.

**This is a `/devices` page setting now, not a terminal command.** Start the station
(§2), open `desktop\check-devices.bat`, and scroll to section 6, "Imprimante". It shows
the current target, lists every USB printer queue Windows knows about as clickable
buttons, and has a text box for a network address. Type or click, hit **Enregistrer**,
then **Imprimer une étiquette de test**. The CLI commands below still work and are
useful for a quick check from a dev machine, but nobody installing the bench needs them.

Ask the printer one question: **does it have an Ethernet port with an IP on it?**

| How it is wired | Type into the devices page | Or, from a terminal |
|---|---|---|
| Network (Ethernet / Wi-Fi) | `tcp://192.168.1.50:9100` | `python -m cbdoo.zpl test --to tcp://192.168.1.50:9100` |
| USB | click its name in the detected list, or type `windows:ZDesigner ZD421` | `python -m cbdoo.zpl test --to "windows:ZDesigner ZD421"` |
| No printer yet | `file:data\labels.zpl` | paste the file at labelary.com/viewer.html |

A test label comes out, or nothing does. **Nothing is acknowledged**: a printer does not
report a successful print, so the only confirmation that means anything is a label in
your hand. That is also why the line re-scans every pouch label at Block 2 instead of
trusting the print call.

Whichever it is, the bytes go out as **RAW**: the ZPL reaches the printer exactly as
written, with the Windows driver bypassed. This is not an optimisation. A label driver
left in the path will cheerfully rasterise your ZPL into a picture of the text
`^XA^FO50,50...` and print that.

Saved from the devices page, the target survives a reboot on its own (written to
`data\printer.txt`); nothing to add to `start-expedition.bat` by hand. `CBDOO_PRINTER`
still works as an environment variable too, for a dev machine, and wins over the saved
file if both are set.

### The carrier label: finished, and parked until §8 passes

> **Do not do this yet.** Nothing below is blocked or unknown: it is deliberately left
> until the bench has been proven against its own hardware, so that a problem at the
> table has one possible cause instead of two.



The printer serves the **pouch labels** (`/print/queue`) and, on every bin scan, the
**carrier label**. Which carrier label depends on two environment variables:

| Both set | What prints |
|---|---|
| no | a marked placeholder, the operator labels by hand as today |
| yes | the real Colissimo / Chronopost label the shop already made |

```
set CBDOO_WOO_URL=https://cbdoo.fr
set CBDOO_LABEL_TOKEN=<the same string as in wp-config.php>
```

Read once at startup, so restart the station after setting them.

**It never books a parcel.** The shop already booked it at checkout and the carrier
already billed it; asking again would produce a second tracking number and a second
shipment for one order. `cbdoo/carrier.py` only ever GETs, and a test keeps it that way.

**WordPress needs one snippet first.** The WooCommerce REST API does not expose the
stored label file, so `software/wordpress/cbdoo-label-endpoint.php` adds a read-only
route that does. Paste it into the Code Snippets plugin, define `CBDOO_LABEL_TOKEN` in
`wp-config.php`, and set the Colissimo plugin's label format to **ZPL**.

**Prove it before packing a single parcel:**

```
python -m cbdoo.carrier check 453451 --save label.zpl
```

It says exactly what came back: real ZPL, a PDF (one plugin setting away), or nothing
at all with the reason. If it answers nothing, add `&probe=1` to the WordPress URL and
it reports where it looked and what it found.

**If the fetch ever fails mid-shift** the bench does not go silent: it prints the
placeholder with the reason on it, and both screens show a red
"ÉTIQUETTE PROVISOIRE" block. A parcel never leaves with paper nobody questioned.

---

## 5. The tablet

The check page prints the exact address at step 5. It asks the server for its own LAN
IP, because a browser cannot see its host's address, and reading it off `ipconfig` over
the phone is a support call.

On the tablet, open **`http://<laptop-ip>:8000/view`** in Fully Kiosk (or any browser
in fullscreen). There is no app to install and no APK to sign.

Two settings worth turning on in Fully Kiosk:

- **Keep screen on.** The page redraws itself when the tablet wakes, but a screen that
  is off is a screen nobody glances at.
- **Restart on boot / relaunch on crash.** So a flat battery does not end with someone
  hunting for a URL.

The tablet has no buttons on purpose. Every action already has a physical trigger on the
bench (the scanner, the pedal) and the operator's hands are full of a parcel. A second
place to press things is a second place to press the wrong thing.

If the laptop's IP moves, the tablet stops updating and shows **hors ligne** in the
footer. Give the laptop a DHCP reservation on the router and it never moves again.

---

## 6. Start it automatically

Press `Win+R`, type `shell:startup`, put a shortcut to `start-expedition.bat` in the
folder that opens. The station then comes up on its own after a power cut, which is the
only failure mode where nobody is standing there to fix it.

---

## 7. What the software enforces, so you know what you cannot skip

The gate moved (`EXPEDITION_TABLE.md` §2, now implemented): the carrier label is a piece
of paper that commits nothing, so it is free to print early, but **nothing becomes
SHIPPED without a photo on disk.**

`can_ship()` refuses on any of three conditions, and it is checked on the server, so it
holds even if someone opens the page in a different browser and clicks around:

1. a bag the order calls for has not been ticked off,
2. an extra product has not been scanned,
3. **no parcel photo exists.**

Condition 1 is counted against the ORDER, not against anything a machine produced: no
part of the filling line exists, so the worker tapping each bag as it goes into the box
is the only evidence there is that it went in. That is also why bags are tapped and not
scanned: every doypack of one order carries the same QR, because it names the order and
not the bag, so a scan cannot say which of the three bags just went in.

The photo test is literally "does `data\photos\<order>.jpg` exist". No column, no
cache, which means it survives a service restart mid-batch and cannot drift out of step
with what is actually on disk.

Before this, the page invented a filename and uploaded nothing: "photo taken" was a
claim the server had no way to check. Now the pedal uploads the JPEG, the server writes
it, and the same file is what Catherine's remote double-check page will read later.

---

## 8. The acceptance run, before anything else

Everything up to here is install. This is the part that decides whether the station
works, and none of it can be checked from a keyboard somewhere else. Do it in order and
stop at the first thing that fails: each step assumes the one above it.

| # | Do this | It passes when |
|---|---|---|
| 1 | Open `/devices` on the laptop | All five checks are green. §5 of that page names the exact address for the tablet. |
| 2 | Scan any barcode into the bin field | Text appears **and submits on its own**. If it sits there, the scanner has no Enter suffix: rescan it from the scanner manual. |
| 3 | Press the pedal once | The photo fires. If nothing happens the pedal is not mapped to F13: remap it in its own utility. |
| 4 | Look at the camera panel | A live picture, and the resolution printed under it. A black rectangle means the page was opened on a network address instead of `localhost` (§1). |
| 5 | `python -m cbdoo.zpl printers`, then `... test --to <target>` | One test label comes out of the printer, with readable text and a crisp QR. **A picture of the ZPL text means the driver rasterised it**: use `windows:<queue>` RAW, not the driver's own port. |
| 5b | Seed a test order (below) | `/bin/TEST-1` opens and names a bin. |
| 6 | Make one dummy parcel, start to finish | A bin scan loads the order and prints **one** label; tapping each bag line ticks it; an extra scans; the pedal stores a photo; COLIS TERMINÉ enables only after all of it. |
| 6b | Count the labels in the tray | **Exactly one per bin scan.** More than one means the page is re-opening the bin instead of refreshing; that was a real bug and there is a test pinning the fix. |
| 7 | Try to finish a parcel with a bag left untapped | It **refuses**, and names what is missing. This is the whole point of the station, so confirm it with your own hands rather than trusting the tests. |
| 8 | Put the tablet to sleep, wake it | It catches up on its own within about 15 seconds. |

### Seeding a test order (step 5b)

Until WooCommerce is connected there are no orders at all, so there is nothing to scan.
Leave the station running, open PowerShell, and paste this. It invents one order with
two bags and one extra, then tells you which bin it landed in:

```powershell
$b = "http://localhost:8000"
Invoke-RestMethod "$b/orders" -Method Post -ContentType "application/json" -Body '{"order_no":"TEST-1","carrier":"Colissimo","lines":[{"kind":"POUCH","variety":"Test","format_g":10,"qty":2},{"kind":"EXTRA","sku":"TESTSKU"}]}'
Invoke-RestMethod "$b/session/compose" -Method Post -ContentType "application/json" -Body '{}'
(Invoke-RestMethod "$b/bin/TEST-1").bin_id
```

Type `TEST-1` into the bin field (or scan any barcode that reads `TEST-1`) and the
parcel opens. `TESTSKU` is the extra to scan. Delete `data\cbdoo.db` afterwards to
start the real day clean.

Write down what step 5 needed (the exact printer target string) and what resolution
step 4 reported. Those two are the only facts about this bench that are not in the
repo.

---

## 8b. Commissioning the bench on its own

**The expedition bench needs none of this.** It never talks to the gantry: the bins
arrive filled by hand, and §8's test order reaches a bin without any of the filling
stations running. This section only matters the day the filling line exists.

The gantry lives at `CBDOO_GANTRY_HOST` and the printer at `CBDOO_PRINTER` (§4). If the
gantry is not on the network yet, the **sort** step refuses with *"Gantry did not
respond"*, which is correct and which is the only step that cares.

For a filling-station day with no gantry on the network, set dry run before starting:

```bat
set CBDOO_DRY_RUN=1
desktop\start-expedition.bat
```

Everything runs, nothing is sent to hardware that is not there. **Do not leave this set
in production**: it also silences the label printer.

---

## 9. When something is wrong

| Symptom | Cause | Fix |
|---|---|---|
| Scanning a bin does nothing | Scanner has no Enter suffix | Check page step 2. Rescan the suffix barcode from the scanner manual. |
| Scanning types into the wrong place | Focus left the hidden input | Click once anywhere on the page; it re-grabs focus every second anyway. |
| Pedal does nothing | Not mapped to F13 | Check page step 3 names the key it sent. Remap in the PCsensor utility. |
| Camera area is black, red warning | Page opened over the LAN, not localhost | Reopen with `start-expedition.bat`. The bench app only works on the laptop. |
| Camera black, no warning | Another app holds the camera | Close Teams/Zoom. Check page step 4 shows the real error name. |
| Tablet stuck on "hors ligne" | Firewall, or the laptop's IP moved | Allow Python on private networks; give the laptop a DHCP reservation. |
| Tablet shows an old parcel | Nothing. It refetches on wake and every 15 s | If it persists, the socket is down: see the row above. |
| "COLIS TERMINÉ" stays greyed out | One of the three gate conditions | The red line under the button names which one. |
| "Bin X is not assigned to an order" | The bin was already shipped, or never allocated | Correct refusal. Put it on the empty stack. |
| Service window closes immediately | Missing dependencies | `pip install -r requirements.txt` in `software\`. |

The `data\cbdoo.db` event log answers "what happened to order 7001" without guessing:

```bat
curl "http://localhost:8000/events?limit=50"
```

---

## 10. Still open, and what each one blocks

Unchanged from `EXPEDITION_TABLE.md` §6 except where noted.

1. **The WordPress side of the carrier label. PARKED until §8 passes.** Not blocked
   and not unknown: the accounts are already live, every parcel already has a tracking
   number, and nothing in this software books anything. What is left is three actions
   by whoever has WP admin: paste `software/wordpress/cbdoo-label-endpoint.php`, define
   `CBDOO_LABEL_TOKEN` in `wp-config.php`, set the Colissimo plugin's label format to
   ZPL. Then the two variables in §4 on the bench PC, and a restart. Ten minutes, once
   the bench itself is proven.
2. ~~**Paper delivery note: yes or no?**~~ **Decided 2026-09-09: no paper note.** It
   costs about 6 s per parcel (13 minutes a day at 130 orders), an A4 printer on a bench
   that was sized around one thermal printer, and the paper. The invoice already goes
   out by email from the shop, and the CBD legal text is on the pouch label, so the note
   would be a second copy of information the customer already has. **One exception to
   watch:** a French B2B delivery may want a paper *bon de livraison*. If wholesale
   orders turn out to need one, do not print it per parcel: batch-print all 18 when the
   trolley is pulled, in trolley order, and the 6 s becomes about 1 s.
3. **Where parcel photos live long term.** Answered for now: `data\photos\`, one file
   per order, served back at `/photos/<order>.jpg`. That is enough for the bench and it
   is what Catherine's remote double-check page will read. If those photos should leave
   the laptop (a NAS, a bucket, a retention limit), that is a decision, not a rewrite.
4. ~~**Label printer on the bench.**~~ **Answered 2026-09-09: it already exists.**
   Both wirings are supported now, network and USB, from one `CBDOO_PRINTER` string.
   See §4.
