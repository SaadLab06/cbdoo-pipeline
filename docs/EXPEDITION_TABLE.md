# Zone E — the expedition table

*Written 2026-08-28. The one station that was never designed.*

*Plan: `png/E_Expedition_Layout.png` from `scripts/expedition_layout.py`.
3D: `png/Expedition_3D_{Hero,Iso,Right,Photo,Plan}.png` from
`3d/explainers/expedition_showcase.scad` (render commands in its header).
Both files assert their own fit and cycle time — change the numbers there, not here.*

The software for this station already exists: `software/web/ship.html` has the bin scan,
the extras scan, the foot pedal, the webcam and the carrier-label gate. What was missing
is the furniture, the choreography and the pace. This document is that.

> **2026-09-13: three behavior changes agreed with Lukas.** No label prints at the
> bench in v1: the bin scan prints nothing and the worker sticks the carrier label on
> by hand, exactly as today; the real Colissimo / Chronopost / GLS label stays switched
> off until v2. The tablet's counter changed to day/carrier counts, something like
> `14 / 40 colis` with `Colissimo 9/25 · Chronopost 3/10 · GLS 2/5` underneath, counted
> from midnight rather than a rolling 24 h. Catherine's remote double check now exists
> at `/check`: she reviews finished parcels from her own computer on the same Wi-Fi,
> and an Erreur she flags shows a red strip on the tablet until she clicks Corrigé.
> Details: `EXPEDITION_SETUP_GUIDE.md` §4, §5, §5b.
>
> **2026-09-11: no automation exists, so the bags are put in by hand and ticked by
> hand.** The bin arrives filled by a human working from the Google Sheet, exactly as
> today. The bench therefore checks the parcel against the ORDER, not against what a
> line produced: every bag the order calls for is a line on the screen, and the worker
> taps it as it goes in the box. Tapping rather than scanning because every doypack of
> one order carries the same QR (it names the order, not the bag), so a scan cannot say
> which bag just went in. The gate refuses to close a parcel with a line untapped.
>
> **2026-09-09: the hardware landed and the software caught up.** Laptop, tablet,
> pedal, camera and scanner are bought; the three devices are on the laptop. The gate
> swap described in §2 below is now implemented, the photo is a real uploaded file, and
> the tablet became a read-only mirror at `/view` rather than a second operator
> position. Install: `EXPEDITION_SETUP_GUIDE.md`. Operator page:
> `EXPEDITION_OPERATOR_GUIDE_FR.md`.

---

## 1. Where it goes, and why there

Zone E is the free strip at the door: **v 0–1900, u 0–3750** (the right-hand 450 mm is the
WC notch, out of the room). It exists because the whole line was slid 1900 mm toward the
far wall.

It is the right place for one reason: **the long walk lands on the reusable item, not on
the parcel.** Bins travel ~4.5 m from the bin table to zone E — but they travel on a
trolley, 18 at a time. Parcels travel **zero** metres: they go from the bench straight
into a sack that stands next to the bench, and that sack rolls out the door on its own
castors.

Putting shipping downstairs would put a staircase in the middle of every parcel. Don't.

---

## 2. The process, as it actually runs

Work moves **right → left** along one bench, because the operator pivots off the trolley
that stands at his right elbow. He stands in one spot the whole time.

| # | Station | What happens |
|---|---|---|
| 1 | **SCAN BIN** (u 3300–3700) | Take the bin off the trolley's top shelf (it is already at bench height — no lifting). Present its QR to the fixed scanner. The tablet loads the order; the label printer fires immediately. |
| 2 | **MAILER** (u 2900–3300) | Pull a flat mailer from the dispenser slot under the bench, pop it open, put the bags in **one at a time, tapping each line on the screen as it goes in**. Grab any extras off the shelf above and scan them. |
| 3 | **PHOTO** (u 2300–2900) | Parcel open on the mat, press the **pedal**. Photo taken, filed against the order. The server refuses the shot if a pouch or an extra is missing — that is the gate. |
| 4 | **LABEL + SEAL** (u 1700–2300) | Peel the label off the printer, stick it on, pull the seal strip. |
| 5 | **DONE** (u 1400–1700) | Toss the parcel into the carrier sack (850 mm away, on the left). Drop the empty bin on the stack. |

Empties go back on the trolley as they accumulate. When the trolley is empty of full bins
and full of empty ones, one walk returns them to their **same slots** in the bin table and
brings back 18 more.

### The one change that makes it fast

The user's idea was a walk-past QR scanner so the label starts printing before he reaches
the table. Correct instinct, wrong lever — **the wait isn't the printing, it's the carrier
API call** (2–5 s for Colissimo/Chronopost/GLS to return a tracking number).

So move that off the critical path in software instead of in the room:

> When a bin goes **complete** (last pouch SORTED), the PC already knows it. Call the
> carrier there, in the background, and cache the ZPL. By the time anyone touches that
> bin, the label is a local file. The scan at station 1 then just spools it — under a
> second on a thermal printer.

That gets the same result with **no extra scanner, no extra post, no walk-past discipline,
and no labels printed for bins nobody picked up.** One scanner, at the table.

Keep the walk-past scanner on the shelf as a fallback for exactly one case: if the carrier
returns **PDF instead of ZPL** and you end up on a laser printer, first-page latency comes
back and pre-printing per trolley becomes worth it again. That's already flagged as an
open item in `software/SOFTWARE_PLAN.md` §4.

### Label before gate, on purpose

`LineService.can_print_carrier_label` used to block the label until every pouch and extra
was accounted for. That puts a physical wait in the middle of the cycle. Swapped
2026-09-09, and the method is now `can_ship`:

- The **label prints on the bin scan.** It is a piece of paper in a tray; it commits nothing.
- The **gate moves to the pedal.** No photo → no SHIPPED, no carrier count.
- The label only reaches the parcel *after* a successful photo, because that's the physical
  order of the bench. The sequence enforces it without the software having to.

Worst case is a printed label for a parcel that gets held. Unused carrier labels expire
unmanifested — that costs nothing.

**Implemented.** `can_ship()` refuses on three conditions: a pouch not in the bin, an
extra not scanned, or `data/photos/<order>.jpg` missing. The photo condition is a
`Path.exists()`, so it needs no column and survives a restart. It is checked server-side,
so a parcel cannot be closed unphotographed even if the page is bypassed entirely.

---

## 3. Does it keep up?

Numbers computed in `scripts/expedition_layout.py`:

| | |
|---|---|
| Per parcel at the bench | **29.4 s** |
| + trolley fetch (150 s over 18 bins) | 8.3 s |
| **Per parcel, all in** | **≈ 38 s** |
| A 78-bag batch (≈ 2.3 pouches/order) | ≈ 34 orders → **21 min of packing** |
| A full 130-order day | **82 min** of one person |

The batch itself runs ~30 min, so 21 min of packing fits inside it. But:

> **Do not interleave it.** 110 bins ÷ 34 orders per batch = three batches before the bins
> run out. So pack in **two blocks a day** — one flush after batch 3, one at the end —
> not one parcel at a time between line chores. The worker stops ping-ponging, and the
> 38 s cycle stops being a deadline he can miss.

That is also the answer to §5.1 of `SOFTWARE_PLAN.md` ("shipping has to keep pace, or the
line stalls waiting for a free bin"). It keeps pace, with room to spare, *because* it is
blocked rather than trickled.

### Where the seconds actually are

Two things worth cutting if the day ever gets tight:

1. **Pre-open the mailers.** Popping a flat mailer is 4 s and it is dead time; do 60 of
   them during a batch's dead window and stack them open in the slot. −4 s/parcel.
2. **No paper delivery note in the parcel. Decided 2026-09-09.** Printing, waiting,
   folding and inserting an A4 note is ~6 s/parcel (13 min a day at 130 orders) plus an
   A4 printer on a bench sized around one thermal printer. The shop already emails the
   invoice and the CBD legal text block lives on the pouch label, so the note would be a
   second copy of what the customer already has. **The one case to revisit:** a French
   B2B delivery may want a paper *bon de livraison*. If wholesale needs one, do not
   print per parcel: batch-print all 18 when the trolley is pulled, in trolley order,
   and 6 s becomes about 1 s.

Both applied: **≈ 28 s all in, 60 min** for a 130-order day.

---

## 4. The bench, in millimetres

All coordinates in the room frame (u across 0–4200, v along 0–8000), same as
`scripts/room_4x8_layout.py`.

| Item | Position (u0, v0, u1, v1) | Size | Height |
|---|---|---|---|
| Aisle (keep clear) | 300, 0, 1300, 1900 | 1000 wide | — |
| Bench | 1400, 0, 3700, 700 | 2300 × 700 | top **900** AFL |
| Extras shelf, on posts | 2900, 40, 3700, 340 | 800 × 300 | underside **1500** AFL |
| Photo mat | 2320, 150, 2880, 500 | 560 × 350 | on the bench |
| Scanner (gooseneck) | 3450, 60, 3570, 180 | — | head ~1150 AFL |
| Label printer | 1750, 30, 2070, 260 | — | on the bench |
| Tablet on a stand | 3060, 140 | — | screen ~1340 AFL |
| Camera / LED boom post | 2580, 50 | 40 × 40 | lens **1550** AFL |
| Trolley | 3100, 1000, 3700, 1900 | 600 × 900 | top shelf **900** |
| Carrier sack on castors | 1450, 900, 2050, 1500 | 600 × 600 | rim ~700 |

Standing depth between the bench front and the trolley: **300 mm** at the trolley, ~1200 mm
everywhere else. Toss distance from the seal station to the sack: **852 mm** — one arm's
length, no step.

The bench stops 500 mm clear of the door (door is u 300–900) and nothing intrudes into the
1000 mm aisle, so someone can walk door → line with a tote while packing is running.

### Camera

Lens **650 mm above the bench top** (= 1550 AFL), pointing straight down at the mat. With a
typical 65° HFOV 1080p webcam that frames **828 × 466 mm** — and still **637 × 358 mm** when
a 150 mm-tall parcel raises the subject. The 560 × 350 mat fills the frame at both extremes,
so the framing never has to be re-tuned per parcel size.

The shelf deliberately stops at u 2900 so the camera boom has clear air above the mat. LED
bar on the same boom, 5000 K, diffused, pointing down — a photo used as proof of contents
needs even light, and the shelf would otherwise shadow the mat.

### Nothing is drilled into the wall

The shelf and the camera boom stand on 40 × 40 posts off the bench itself, at the same
positions a wall bracket would have used. The whole station is then free-standing furniture:
it can be shoved aside, and it does not care what the entry wall is made of or where the
stair opening really falls. That was the one change made while building the 3D model.

`ship.html` used to note the framing/resolution was NOT FINAL until the real camera was
in hand. The camera is now in hand: open `/devices` on the laptop and it prints the
resolution the sensor actually delivers, against these numbers.

---

## 5. What to buy

> **2026-08-28 cost cut — `pdf/CBDOO_Expedition_Station.pdf` wins over this table.**
> Built by `scripts/expedition_station_pdf.py`, with the shop links, the install
> steps and the three code changes. Changed there: E9 tablet/mini-PC + monitor →
> **one used laptop** (nobody types at this station); E4 Zebra ZD421d → **any €100
> 4×6 USB thermal** — the raw-socket rule in `zpl.py` is about *unattended*
> machines, and this bench is manned; E5/E6/E7 → generic webcam + gooseneck clamp.
> **€343 for the whole station instead of €775.** The Zebra comes back only if the
> carrier turns out to be ZPL-over-network (open item 1 below).

Nothing here is long-lead. All of it can arrive in a week.

| # | Item | Note |
|---|---|---|
| E1 | Packing bench 2300 × 700, top 900 AFL | Any steel workbench. Height matters more than brand — this is standing work. |
| E2 | Shelf 800 × 300 + two 40×40 posts, underside 1500 | Stands **on the bench**, not on the wall — see the note below. Open-front bins on it. |
| E3 | **Presentation 2D scanner**, USB **HID keyboard-wedge**, on a gooseneck | Must be keyboard-wedge, not serial — `ship.html` reads keystrokes + Enter. Hands-free presentation mode, so no trigger pull. |
| E4 | **4×6 in thermal label printer, native ZPL** | ZPL native (Zebra ZD421d class) so `cbdoo/zpl.py` prints raw over TCP with no driver in the way. |
| E5 | 1080p UVC webcam, **fixed focus preferred** | Autofocus hunts on a flat mat and costs a second per shot. |
| E6 | Camera/LED boom, 40×40 post off the bench back edge | Reach to u 2600, lens 650 above the top. |
| E7 | LED bar, 5000 K, diffused, ~600 mm | On the same boom. |
| E8 | **Foot pedal, HID, mapped to F13** | PCsensor — already what the code expects. |
| E9 | Tablet + arm (or a small monitor) | Runs **`/view`**, not `/ship`. The bench app has to run on the laptop: `getUserMedia` needs a secure context, which `http://localhost` is and a LAN address is not. |
| E10 | 3-shelf trolley, 600 × 900, castors | Top shelf set to 900 so bins slide onto the bench, never lift. |
| E11 | Carrier sack frame on castors | So the full sack rolls out the door instead of being carried. |
| E12 | Mailer dispenser slot under the bench | A shelf and a lip. Can be built from the same profile as everything else. |

**Check before buying:** that a 600 × 900 trolley clears the **60 cm door** and the
staircase. If it doesn't, drop to a 450 × 750 trolley (12 bins instead of 18 — costs 4 s
per parcel, not a redesign).

---

## 6. Open questions

1. **Carrier account + output format** (already open in `SOFTWARE_PLAN.md`). ZPL or PDF
   decides E4 and whether the pre-scan idea comes back.
2. ~~**Paper delivery note: yes or no?**~~ **Decided 2026-09-09: no.**
3. ~~**Where the parcel photos live.**~~ **Answered 2026-09-09:** `software/data/photos/`,
   one JPEG per order, served back at `/photos/<order>.jpg`. Catherine's remote
   double-check page is now unblocked and is an afternoon whenever she needs it. If
   those photos should ever leave the laptop (NAS, bucket, retention limit) that is a
   decision, not a rewrite.
4. **Where the stair opening actually is** in zone E. The layout assumes the 60 cm door on
   the entry wall at u 300–900 and nothing else; if the stairwell eats floor, the bench
   moves along u, nothing else changes.

On the *"add them to a sheet"* part: no sheet is needed. The photo, the pouch weights, the
carrier and the timestamp all land in the pouch table already — the shipping log is a
`SELECT`. Export it to CSV when someone actually wants a spreadsheet.
