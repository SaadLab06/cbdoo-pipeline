# TOP ROOM — TO-GET LIST (handoff, 2026-08-17)

## ★ Session summary, 2026-08-17 evening — BUYING PHASE CLOSED

**Where we are:** every block has its links vetted (✓/✗/~) and filed in
`TOPROOM_PRODUCT_LIST.md`; EU shop pages verified with prices; the whole thing is
rendered into PDFs for Lukas. Nothing is left to search.

**The deliverables (all in `pdf/`, all rebuilt by `scripts/toproom_*.py`):**

| File | What | Pages |
|---|---|---|
| `CBDOO_TopRoom_Handbook_rev1.pdf` | everything in one: idea, room, full S1–S8 buy list with 46 links, seller texts, electrical guide, build order, running, open items | 21 |
| `CBDOO_TR_1_Belts_rev1.pdf` | block doc, bullets only (trimmed 2026-08-17): how it connects, TR-7 drawing, buy list, seller checks, belt enquiry (S1 + S2 without P1); buy list is a 3-column table + a parts-connection diagram | 2 |
| `CBDOO_TR_2_Check_Sealing_rev1.pdf` | block doc, bullets only: slope 1, balance, slope 2, sealer pan, printed L/R guides, pushers P3 P4 P5 (P2 dropped 2026-08-18), FR-900 add-ons (S3–S5); P1 in TR-1 | 3 |
| `CBDOO_TR_3_Gantry_rev1.pdf` | block doc, bullets only: gantry X 3600 / Y 1500 (3 sellers + email), DLC32, servo, bucket, cell table (S6) | 4 |
| `CBDOO_TopRoom_Electrical_rev1.pdf` | shared cabinet: schematic, power, E-stop, pins, plate, cables, bring-up | 7 |
| `CBDOO_TopRoom_Guide_rev1.pdf` | the first short guide — superseded by the handbook | 6 |

Rebuild: `python scripts/toproom_handbook_pdf.py && python scripts/toproom_block_docs.py && python scripts/toproom_electrical_pdf.py`
(handbook imports `toproom_guide_pdf.py` + `toproom_electrical_pdf.py`; block docs import the handbook).

**Decided today (Saad):** balance = XINGYUN XY-2C 0.01 g, ordered WITH RS232 (Kern dropped) ·
F1 weight dropped · FR-900 spares dropped · door switch dropped (no door — sketch fixed) ·
bucket = off-the-shelf 300×200×120 box · cell trays + table = Lukas local (bins dropped 2026-08-18: LF 221 is 191×128 inside; glued lattice → 110 loose trays 2026-08-28) · P1 belongs to TR-1 ·
gantry = Jufeng / RYK / FUYU, Part A email to all three.
**Added by the electrical guide:** 30 A relay ×3 (K1 + K2/K3), MCP23017, bucks 24→5 V and
24→6 V, cabinet 800×600×250; buffer belts share STEP/DIR with own ENA.
**EU prices (verified):** PSU €46, E-stop €36, cabinet €269 steel / €174 plastic (bins gone, trays + grid ~€150–250 local) →
S8 ≈ €650–850; line ≈ €4.0–6.0k first order, ~€4.6–6.9k with both buffer belts (3450 long, quote decides).

**Next (not Claude's to search):**
1. Lukas: gantry email → 3 sellers; belt enquiry → candidates A/B; XY-2C + YIDI + small-parts
   basket; EU basket (links in the handbook).
2. Saad: ~~room length~~ measured 2026-08-18, 4.2 × 8 m → 3450 belts; still the staircase + 60 cm door for a 3.9 m crate; one FR-900
   afternoon with a real flat bag.
3. When drawings/quotes come back → rev2 of the PDFs (same scripts, bump the rev in OUT names).

---

Start here in a new session. This is the checklist; the details live in
`docs/TOPROOM_PRODUCT_LIST.md` (Lukas's ordering sheet — specs, links, "Lukas must
confirm" points, gantry email, manual steps, commissioning).

## How we work (rules for the new session)

- Saad searches Alibaba/EU shops and pastes the links. Claude cannot open Alibaba.
- Claude files each link into `TOPROOM_PRODUCT_LIST.md` next to the spec + a short
  "Lukas must confirm" list.
- **Lukas contacts sellers and orders.** Saad never messages a seller.
- One block per message. Bullet keywords only. No PDFs. Slowly.
- Verdict format per link: ✓ keep / ✗ drop / ~ ask, one line why.

## What is READY (no link needed)

- Room layout: `png/TR-7_Room_Sketch.png` (bags flat, mouth toward the far wall)
- How the machines talk + software: `docs/TOPROOM_CONTROL_AND_SOFTWARE.md`
- Gantry supplier email, signed Saad Labri: `TOPROOM_PRODUCT_LIST.md` Part A
- Manual steps per batch / day / week + commissioning: `TOPROOM_PRODUCT_LIST.md` Parts C, D
- Sheet-metal parts (sealer pan; the reject tray is dropped with P2): local shop, no search. Slope 1, slope 2, L/R sealer guides: Saad prints them after belts + FR-900 are placed (2026-08-18)
- Owned: FR-900 sealer, NT-90 QR scanner, PC, tablets

## Blocks

| Block | What | Status | Links in hand | Still to find |
|---|---|---|---|---|
| **1** | Belts — buy 1 buffer (**600×3450**, 3 lanes) + 1 main (**300×3200**, was 3600) now, the 2nd buffer later, never a 3rd (DECIDED 2026-08-18) | ✅ DONE — enquiry text updated to 3450 | 2 seller candidates | crate ~3.9 m: staircase + 60 cm door |
| **2** | Pushers — **4** × 24 V rod actuators (review 2026-08-18): P1 300 (belt→slope 1), P3 300 (pan→slope 2), P4 100 (onto the FR-900 belt), P5 100 (mouth to the guide, stops on PE5b). P2 (reject) DROPPED — no room on the pan axis; fails are sealed and the gantry drops them in the reject cell. Order 6 = 3×300 + 3×100 | ✅ DONE, one order | Industrial High Linear Actuator (Alibaba); YIDI dropped | body positions: P3 behind the pan (u 30–480), P4 on the table side, P5 hanging over the main belt — confirm retracted lengths |
| **3** | Balance — **XINGYUN XY-2C 0.01 g** (Saad's choice, replaces Kern); weight dropped | ✅ DONE 2026-08-17 | XY-2C (Himmel) — **must be ordered WITH RS232** · FTDI cable: local | — |
| **4** | Sheet-metal (plate, rails) | ✅ local, nothing to search | — | — |
| **5** | Sealer add-ons — **nothing to buy.** Thermocouple + power relay both DROPPED 2026-08-18 (Saad): the FR-900 regulates itself and runs non-stop, so it stays a plain wall plug. Spare bands already dropped | ✅ CLOSED 2026-08-18 | — (cancel the Okystar MAX6675; Aizesion relay qty 3 → 2, K2 + K3 only) | — |
| **6** | Gantry (X 3600 / **Y 1500**, reach fix 2026-08-18) + cell trays + alu profile for table / floor legs 1550 | gantry ✅ 2026-08-17 · trays + table = Lukas local (bins dropped) · bucket ⬜ | A Jufeng WDT5050A · B RYK50M (Jiayi) · C FUYU — Lukas sends Part A to all three | bucket (off-the-shelf 300×200×120 box) |
| **7** | Pneumatics | ❌ deleted (all electric) | — | — |
| **8** | Electrics — DM542 drivers ×2 (+1; belts bring their own), BTS7960 ×4 (+1), Mean Well LRS-350-24 ×2, ESP32, MKS DLC32, photo-eyes ×12, servo, E-stop, stack light, enclosure | Alibaba part ✅ 2026-08-17 · EU part ⬜ | drivers, ESP32, DLC32 (fallback), photo-eyes, servo, opto boards, relay board, drag chain, tower light | Mean Well PSU, E-stop, cabinet, FTDI cable (EU) |

Money items still open: **block 6 (gantry ≈ €1,000–1,900)** and **block 3 (balance ≈ €350)**.
Everything else left is €5–30 parts.

## Keywords per remaining block (one block per message)

### Block 3 — balance — ✅ done 2026-08-17: XINGYUN XY-2C 0.01 g (3.1, order WITH RS232), weight dropped, FTDI cable local (3.8)

### Block 5 — sealer add-ons — ✅ done 2026-08-17 (links in TOPROOM_PRODUCT_LIST.md 5.1 / 5.2; spares 5.4 dropped)

### Block 6 — gantry + cell table + profile
Gantry — ✅ done 2026-08-17: three sellers filed in TOPROOM_PRODUCT_LIST.md 6.1 (Jufeng / RYK / FUYU), Lukas sends Part A to all three — **Y 1500, not 1200** (2026-08-18 review).
Cells: no bins, and **no glued lattice** (dropped 2026-08-28, Saad: the worker must lift the cell out and take it to the packing bench — the expedition trolley flow in `EXPEDITION_TABLE.md` depends on it). Instead **110 loose open trays** (3 mm HDF/PP, outer ~160 × 245 × 60, inner ~154 × 239 — a 130 × 225 bag lies flat) sitting in a low glued locating grid (~20 mm) on the table board, same 22 × 5 / 165 × 250 pitch, QR label on each tray front, trays go back to their same slots — local laser/CNC shop.
- ~~`Sichtlagerkasten LF 221`~~ — 191 × 128 inside, open front: a 225 mm bag does not lie flat. Dropped 2026-08-18.
Alu profile (EU, cut to length: motedis.com, dold-mechatronik.de)
- `Aluprofil 40x80 Nut 8` (table frame), `Aluprofil 80x80` (2 floor legs 1550), `Aluprofil 20x20 Nut 6` (guides, dividers 3.5 m)

### Block 8 — electrics (AliExpress unless marked EU)
- ✅ `DM542 stepper motor driver 4.2A` ×2 (+1 spare) — Jkongmotor (8.4) — gantry X, Y only: the belts come with the seller's drivers, the pushers are 24 V rod actuators on BTS7960 H-bridges ×4 (+1) (2026-08-18 review)
- `Mean Well LRS-350-24` ×2 — **EU** (reichelt.de / voelkner.de), genuine only
- ✅ `ESP32 DevKitC WROOM-32 38 pin` ×2 — Shengtaixin (8.1)
- ~ `MKS DLC32 V2.1` — Yiqi fallback filed (6.3); still try AliExpress "Makerbase Official Store"
- ✅ `E3F-DS30C4 NPN NO DC 6-36V` ×15 — Aotoro/Successpower (1.3)
- ✅ `RDS3225 25kg servo metal gear` — Keyongbang (6.5)
- ✅ `8 channel optocoupler isolation module 24V PLC` ×2 — Hualian (8.2)
- ✅ `4 channel relay module 24V optocoupler` — Southern Electronics (8.3)
- ~ `LED tower light 24V 3 color buzzer` — candidate filed (8.7), Lukas picks 3-layer / 24 V / buzzer
- ✗ ~~`magnetic door contact switch NC`~~ — dropped 2026-08-17, room has no door; stack light goes at the stair opening instead
- `Not-Aus Schalter 22mm 2 Öffner` — **EU**
- `Schaltschrank 800x600x250` — **EU** (size corrected by the electrical guide, was 600x400)
- Added by the electrical guide 2026-08-17 (pdf/CBDOO_TopRoom_Electrical_rev1.pdf): Aizesion 30 A relay → qty **3** (K1 sealer + K2/K3 E-stop power); `MCP23017 module I2C 16 bit` ×2 (the 2nd carries the 5 pusher ENA lines); `LM2596 buck 24V to 5V 3A` ×1; `DC-DC buck converter 24V to 6V 5A adjustable` ×1
- ✅ `drag chain 15x30 cable carrier` — Zhongde (6.11)

## Still to measure / test (no buying needed)
- ~~Room length~~ 4.2 × 8 m measured 2026-08-18 → 3450 belts; the staircase + 60 cm door for a 3.9 m crate
- Downstairs fill rate (real batch size)
- One afternoon with the FR-900 and a real flat bag: which angle does a flat bag slide at on PTFE tape (20/25/30°) — sets both slopes; then a side-seam push into the bands
