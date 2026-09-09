# Gantry: EU suppliers + RFQ emails (2026-09-01)

## 1. Why we are looking

Jufeng (Shenzhen Jufeng Jingke, Yingmin Huang) quote CI2000255, 2026-08-05, DAP:

| Line | USD |
|---|---|
| Linear module WDT5050A, stroke 1800 + 3600, 3 modules + plates + flanges + couplings | 885 |
| Stepper NEMA23 (incl. driver) | 48 |
| Stepper NEMA34 (incl. driver) | 76 |
| **Support (the frame)** | **2,089** |
| Drag chain | 280 |
| Sea shipping, ~40 days | 1,600 |
| **Total** | **4,978** |

The support alone is **42 % of the goods** and 68 % of the mechanical hardware.
Yingmin's reason (2026-08-31) is honest and correct: the frame is 1550 mm tall and
free-standing, so the material has to be thick or it sways.

Shipping is the second problem: 1,600 USD and 40 days, driven by the 3.6 m module
length. That number does not go away by changing frame supplier.

## 2. What the gantry actually has to be (design of record)

Source: `3d/explainers/toproom_split.scad` rev 2026-09-01b, room 4.2 x 8 m.

| Item | Value |
|---|---|
| X rail, overall length between leg outer faces | 3830 mm |
| X usable stroke (column 0 at u 167 to column 21 at u 3547, plus park at 3680) | 3600 mm |
| X rail underside above floor | 1550 mm |
| Y axis, cantilevered off the X carriage | stroke 1500 mm, body max 1750 mm |
| Y arm height band | z 1450 to 1510 (must clear the FR-900 head at 1350) |
| Payload at the Y carriage | 3 kg, hung ~700 mm below the carriage on a rigid yoke |
| Speed | X 1000 mm/s, Y 500 mm/s |
| Repeatability needed | +/- 0.5 mm (bag drops into a 154 x 239 mm cell) |
| Duty | ~110 cycles per batch, a few batches a day. Not continuous. |
| **Support** | **free-standing, 4 legs minimum, NO wall fixing** |
| Clear space under the rail | full 3.6 m clear down to 1500 mm: people duck under, a 400 mm trolley rolls under |

Why no wall: Option D (2026-09-01) put the expedition bench and the trolley exit
corridor **behind** the gantry, so both faces of the rail have to stay open. Legs
are only allowed at the two ends, front and back (2 feet per end = 4 legs). A leg
anywhere in the middle lands on the cell table.

Access constraint, goes in every RFQ: the room is on the first floor, up a
staircase, through a **60 cm door**, and the room is only 4.2 m wide so a 3.9 m
crate cannot be turned. The X axis has to ship in **2 bolted segments**.

## 3. The five EU suppliers

| # | Supplier | Where | Contact | Why this one |
|---|---|---|---|---|
| 1 | **item Industrietechnik GmbH** | Friedenstr. 107-109, 42699 Solingen, DE | info@item24.com, +49 212 6580-0 | The only one that sells the linear axes **and** the profile frame as one order. The frame is the expensive line, and profile framing is item's core business. Best chance of killing the 2,089 USD. |
| 2 | **Rollon GmbH** | Bonner Str. 317-319, 40589 Düsseldorf, DE | info@rollon.de, +49 211 95747-0 | Best technical fit: their belt actuators run to 6 m stroke as standard and they build two-axis cantilever gantries as a catalogue product. Expect the most credible deflection numbers. |
| 3 | **igus SE & Co. KG** | Spicher Str. 1a, 51147 Köln, DE | info@igus.de, +49 2203 9649-0 | Cheapest engineered EU option, fast quotes, and their free robot control software could replace the FluidNC plan. Published max is 3000 x 3000 mm, so the 3600 mm axis is the question to ask. |
| 4 | **isel Germany GmbH** | Bürgermeister-Ebert-Str. 40, 36124 Eichenzell, DE | info@isel.com, +49 6659 981-0 | German, cheap, builds portal/gantry systems with frames, linear units to 6 m. The value pick. |
| 5 | **Robotunits GmbH** | Dr.-Walter-Zumtobel-Str. 2, 6850 Dornbirn, AT | info@robotunits.com, +43 5572 22000-200 | Their modular frame system **is** the product; linear motion units bolt straight into it. If anyone quotes a cheap stiff 4-leg portal, it is them. |

Note: Bahr Modultechnik was checked and dropped. It now redirects to Norgren (IMI),
so it is no longer the small independent shop it was.

## 4. The cheaper answer, worth reading before you send anything

The EU suppliers will almost certainly quote **more** than 4,978 USD for the
complete unit. A 3.6 m x 1.5 m engineered EU gantry with a frame normally lands at
5,000 to 12,000 EUR. So "find an EU supplier because the Chinese frame is
expensive" probably does not save money on its own.

What does save money: **keep the Jufeng modules and drop the support line.**

- Jufeng modules + motors + drag chain: 885 + 48 + 76 + 280 = **1,289 USD** (+ shipping)
- 4-leg portal built in Germany from aluminium profile:

| Part | Qty | Est. EUR |
|---|---|---|
| 80x80 profile, legs 1550 | 4 (6.2 m) | ~140 |
| 80x160 profile, top beam under the X module 3900 | 1 (3.9 m) | ~180 |
| 40x80 profile, end frames, feet, diagonals | ~10 m | ~130 |
| Brackets, gussets, fasteners, T-nuts | ~60 pcs | ~200 |
| Levelling feet + floor anchor plates | 4 | ~60 |
| Cutting and machining fees | | ~80 |
| **Total** | | **~700 to 900** |

Prices from motedis.com / dold-mechatronik.de, both cut to length and deliver in
Germany. That is roughly **1,000 to 1,200 EUR saved** against the 2,089 USD support
line, and it drops one long heavy crate off the sea freight.

The one thing you cannot buy from a profile shop is the **stiffness calculation**
for a 3.83 m span carrying a moving 3 kg at 1000 mm/s. So the play is: send the RFQ
below to all five anyway, and in the replies ask specifically for the **deflection
and sway numbers**. Even a quote you do not accept tells you the beam section and
the bracing pattern that works, which is exactly what you need to build it locally.

That is why point 2 in the email ("quote it again without the frame") is in there.
Do not drop it.

## 5. The RFQ email

**SENT 2026-09-01**, all five, from saadlabri123@gmail.com. Subject line:
`XY belt gantry 3600 x 1500, free-standing frame, quote for Germany`.

Text was run through the humanizer pass before sending: the ALL-CAPS outline
headers, the "(this is the important part)" flag and the clipped punchy fragments
came out, so it reads as one engineer writing to another. Same body to all five,
plus one tailored paragraph each (section 6). Sent copies are in Gmail.

## 6. Per-supplier extra paragraph

- **item:** "I would like the frame and the axes on one order. Please use your
  MotionDesigner to configure it and send me the profile list separately, so I can
  see the frame cost on its own line."
- **Rollon:** "I believe your Actuator Line / two-axis cantilever configuration
  covers this. Please confirm the belt actuator you would use for a 3600 mm stroke
  and its unsupported span rating."
- **igus:** "Your published maximum for a drylin gantry is 3000 x 3000 mm. Can the
  X axis be done at 3600 mm, or as two joined segments? Also please tell me whether
  the igus robot control / dryve controller can be commanded from a PC over
  Ethernet, since I will send the target position from my own software."
- **isel:** "Please quote from your portal / gantry unit range, with a floor frame."
- **Robotunits:** "The frame is the part I care most about. Please quote your
  modular frame as a free-standing 4-leg portal at 1550 mm clear height over a
  3830 mm span, with your linear motion units on it."

## 7. Buyer entity (found 2026-09-01 from the cbdoo.fr CGV)

Every supplier will ask for this before quoting. item already did (Sabine Schlecht,
Kundenaufträge, ref CRM:05641915, 2026-09-01).

| Field | Value |
|---|---|
| Legal name | GoElephant sp. z o.o. |
| Registered address | ul. Hoża 86, lok. 410, 00-682 Warszawa, Poland |
| KRS | 0000895538 |
| NIP | 6793215884 |
| REGON | 388719963 |
| Phone | +48 577 397 337 (also +33 6 70 73 89 02) |
| Email | cbdoo@cbdoo.fr |
| EU VAT ID | PL6793215884, confirmed active in VIES 2026-09-07 |

**The VAT trap.** The buyer is Polish, the delivery is to Germany. A German
supplier invoices reverse charge with no German VAT only if the goods leave
Germany. Delivered to a German address and staying there, item must add 19 %
German VAT unless GoElephant holds a German VAT registration. On a 4-6 k machine
that is roughly 800-1,100 EUR.

**2026-09-07:** company data sent to item in English (reply to Sabine Schlecht,
CRM:05641931, second chase). VAT checked in VIES the same day. Still owed to item:
the exact German delivery address, promised within the week.

**Still open with Lukas (asked 2026-09-01):** is GoElephant the buying entity or is
there a German one; the full delivery address of the room; German VAT number or
Polish only.

**Fit note on item:** the reply came from the order desk, not engineering, and they
asked for company data before touching a single number in the spec. Treat item as a
frame source (their profile framing is the expensive line we want solved) and not as
the likely winner of the complete machine. Rollon and isel are the ones more likely
to actually engineer it.
