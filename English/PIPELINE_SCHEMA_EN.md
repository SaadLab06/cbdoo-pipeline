# CBDOO — Complete schema of the order-preparation line

> Detailed version, consolidated from the 3 source documents (current-process DOCX, process-table XLSX, per-step schematics PDF) + integration plan.
> Automated scope: 1–4 g, 10 g, 20 g formats (95% of volumes). The 50/100/200 g formats remain manual.
> Objectives: 300+ pouches/day · Monday peak ~130 orders · 3 → 2 operators · existing sealer retained · no pre-production.

---

## 1. Overview — physical flow

```mermaid
flowchart LR
    subgraph B1["BLOCK 1 — Doypack preparation"]
        E1["1. Reception of reels<br/>front + back labels"] --> E2["2. Apply back labels<br/>(weekly session, off-production)"]
        E2 --> E3["3. Buffer shelf<br/>by format F1/F2/F3"]
        E3 --> E5["5. Labeller-printer<br/>front label + QR, on the fly"]
        E5 --> E6["6. Stack cutting<br/>1 stack / variety"]
    end
    subgraph B2["BLOCK 2 — Filling"]
        E7["7. Variety scan<br/>tablet: distribution"] --> E10["10. 4 connected scales<br/>0.01 g, LED indicators"]
        E10 --> E11["11. Pouring cup<br/>food-grade 3D print"]
        E11 --> E12["12. Zip closed by hand"]
        E12 --> E14["14. Lay flat on belt<br/>QR facing up"]
    end
    subgraph B3["BLOCK 3 — Double check + sealing"]
        E16["16. Accumulation buffer belt ~2 m<br/>+ metering gate (1 pouch/cycle)"] --> E17["17. Static weighing 0.01 g<br/>+ QR read + verdict"]
        E17 -->|NOK| E17b["17b. Ejection to reject bin<br/>return to filling"]
        E17 -->|OK| E18["18. Band sealer<br/>flat, in motion"]
        E18 --> E19["19. Drop into gantry bucket"]
    end
    subgraph B4["BLOCK 4 — Sorting + shipping"]
        E21["21. 2-axis gantry<br/>matrix ~130 bins"] --> E22["22. Remove green-LED bin"]
        E22 --> E24["24. Bin scan → screen<br/>+ printed delivery note + inserts"]
        E24 --> E25["25. Parcel photo<br/>foot pedal, auto-named"]
        E25 --> E27["27. Remote double check"]
        E27 --> E29["29. Carrier count<br/>tablet validation"]
        E29 --> E30["30. Shipping"]
    end
    E6 --> E7
    E14 --> E16
    E19 --> E21
```

---

## 2. Overview — data flow (QR backbone + n8n)

```mermaid
flowchart TD
    SHOP["Online store<br/>(paid orders)"] -->|"payment webhook"| N8N["n8n<br/>orchestrator"]
    N8N -->|"print queue<br/>sorted variety→weight"| PRINT["Labeller-printer<br/>(step 5) — direct job"]
    PRINT -->|"QR = order no. + ref"| QR[("QR on each pouch<br/>= unique identity")]
    N8N --> DB[("Order database<br/>+ weighing log")]
    QR --> S17["Double-check station (17)<br/>QR read → target weight"]
    QR --> S21["Sorting gantry (21)<br/>QR read → bin coordinates"]
    QR --> S24["Shipping table (24)<br/>bin scan → expected contents"]
    TAB1["Filling tablet (7)"] <-->|WebSocket| DB
    SCALES["4 serial scales (10)"] -->|"continuous weight stream"| BRIDGE["Bridge service<br/>(pyserial → MQTT/WS)"]
    BRIDGE --> TAB1
    BRIDGE --> LED["LED indicators per scale"]
    S17 -->|"verdict OK/NOK + log"| DB
    S21 -->|"bin x,y ↔ order"| DB
    S24 -->|"delivery note + carrier label"| SHIP["Shipping printers"]
    CAM["Boom-arm webcam (25)"] -->|"photo → order no."| DB
    DB --> CHECK["Remote double check (27)<br/>photo + expected detail"]
    CHECK -->|"if error: notification"| TAB2["Shipping tablet"]
```

**Key principle**: the QR (order no. + reference) is read **pouch by pouch** at every station — never a sequence count. A pouch removed along the way shifts nothing.

---

## 3. Detailed specification by station

### Station A — Labelling (steps 1–6, Block 1)

| Aspect | Specification |
|---|---|
| **Mode 1 (weekly, off-production)** | Apply only the pre-printed back labels onto stacks of blank doypacks, 15–20 min/session, output to a buffer shelf arranged by format F1/F2/F3 |
| **Mode 2 (in flow)** | Thermal-transfer printing + on-the-fly application of the front label (variety, weight, location, then QR in phase 2), in the exact order of the n8n queue |
| **Feeding** | High-stack feeder, friction rollers pull the doypack from the bottom; 1 stack = 1 format; format change = tool-free setup (guides + door) |
| **Supplier requirements** | Standalone high-stack operation · integrated printing · PC connection (Ethernet/USB) drivable by jobs · multi-width 85–130 mm · **test video on our doypacks before purchase** |
| **Footprint** | Module 1 of the train: 2.4 × 0.8 m |
| **Output** | The preparer cuts the stack by variety (printed separator or colour tab between varieties) |
| **Owners** | Karol (labels, sizes) · Michal (machine) |

### Station B — Filling station (steps 7–15, Block 2)

| Aspect | Specification |
|---|---|
| **Guidance** | Tablet in 4 screens: ① variety confirmation on scan → ② distribution ("5 doypacks 1 g to the right of each scale") → ③ tare → ④ live weighing |
| **Scales** | 4 × 0.01 g connected (serial link, continuous emission), extensible; reach zone of a stationary operator |
| **Indicators** | LED per scale: green = correct weight · orange = top up with small buds (mini-pouch sewn to the bulk bag) · red = short · yellow = over. Thresholds defined in the application, not in the scale |
| **Validation** | Target reached (green) then scale returns to 0 (empty cup set down) = pouch validated + auto re-tare; tablet TARE button for all 4 at once |
| **Tool** | Pouring cup: handle on the left, conical spout on the right, 2 sizes (1–4 g / 10–20 g), food-contact 3D print or stainless steel scoop-funnel; cup weight known → wrong set detected automatically; round-tipped stainless rod to unclog |
| **Placement** | A single rule: flat on its back, QR facing up, mouth toward the sealer, one pouch per marker (~40 cm) marked at the belt edge — spacing is done at placement |
| **Logging** | Every weighing logged (traceability per pouch) |

### Buffer belt + metering gate (step 16) — decouples the bursty filler from the fixed-rate weigher

| Aspect | Specification |
|---|---|
| **Why it exists** | The filler (Block 2) works in bursts (~4–5 pouches, then a pause); the weigher runs at a fixed 3–4 s/pouch. Without a buffer the burst piles up at the weigher mouth — pouches touch, lose spacing, QR read starts to miss. The buffer makes the filler's speed irrelevant. |
| **Belt** | Plain low-friction / slip-top **accumulation belt, ~2 m usable** (holds ~10 flat pouches nose-to-tail). The belt keeps running under a stopped queue and simply slips beneath the pouches — no crush, no jam, no start/stop. 1.2 m (~6 pouches) is the tight-footprint fallback; bursts are only 4–5, so both are safe. |
| **Why flat wins** | Pouches arrive laid flat (step 14), so a stopped queue **cannot tip** — no lane guides needed. A stand-up-pouch queue would domino. |
| **Metering gate** | Single stop finger on a small pneumatic cylinder — **the same gate that opens the step-17 cycle, not extra hardware**. Releases exactly one pouch when the weigher signals ready (photocell → ESP32). |
| **Dwell time** | ~3–4 s typical (queue near-empty), **≤ ~35 s worst case** (2 m belt fully packed). Harmless: the zip is already closed (product enclosed the whole time) and the per-pouch QR means weighing order is irrelevant — nothing downstream counts sequence. |
| **Overflow safety** | Photocell at the filler end of the buffer; if the queue ever backs fully up, a small **amber "hold" lamp** at the fill station asks the operator to pause ~10 s. A graceful cap only — never reached at current volume. |
| **Sizing logic** | Line runs at ~3–4 % of weigher capacity (~0.6/min average vs 15–20/min). The buffer only ever holds a short burst; 2 m is generous. Higher *sustained* throughput (10× growth) is solved by a **2nd weigh lane, never a bigger buffer**. One operator, one weigher today. |
| **3D reference** | `3d/buffer_zone_explainer.scad` (perspective + top renders) |

### Station C — Weight double check + transfer (steps 17–17.1, Block 3) — *most complete spec in the PDF*

| Aspect | Specification |
|---|---|
| **Scope** | Individual weighing of each closed doypack (zip closed, not yet sealed), QR read → target, OK/NOK verdict, transfer to sealing. 3 formats mixed in the flow |
| **Firm decision** | **Static weighing, no dynamic checkweigher** (0.01 g required; best dynamic on the market ≈ ±0.08 g) |
| **Why 0.01 g, not 0.001 g** (Lukas asked) | Finer resolution gives nothing usable here: (1) the smallest bud you can add is ~0.02–0.1 g, so a mg digit can't be dosed; (2) measured on 30 bags per format, the empty pouch tare varies by up to 0.310 g run-to-run on the 50 g/100 g bags (see table below) — that's up to 310× the 1 mg step — the real fix is **per-bag taring via QR**, not a finer scale; (3) 0.01 g is already ~10× inside the DGCCRF control tolerance; (4) a 1 mg balance settles in 8–15 s (vs 3–4 s), halving throughput; (5) 1 mg balances drift on shop-floor vibration/air currents; (6) higher cost at the needed ~600 g capacity. Exception: a single offline lab balance for one premium/audit SKU if ever needed. |
| **Measured empty-bag tare** (n=30 per format, 21 Jul sample) | 4 g bag: mean 3.667 g, std 0.021 g, range 0.084 g · 10 g bag: mean 6.079 g, std 0.014 g, range 0.059 g · 20 g bag: mean 8.228 g, std 0.033 g, range 0.123 g · 50 g bag: mean 13.610 g, std 0.069 g, range 0.310 g · 100 g bag: mean 16.855 g, std 0.072 g, range 0.268 g. **1 g bag not yet sampled** — needs the same 30-bag test before its tare constant goes into the lookup table. |
| **Cycle** (~3–4 s, 15–20 pouches/min) | ① metering gate releases a pouch → ② slides onto the dead plate (5 mm/side clearance, no belt contact during weighing) → ③ QR read, target loaded → ④ stabilization, weight read → ⑤ verdict, LED light → ⑥ Z cylinder lowers the lip behind the pouch, X cylinder sweeps 2–3 cm, Z rises, X returns |
| **Pusher** | 2 axes (Z cylinder + X cylinder), 140 mm soft silicone lip (the 1 g is almost flat — a rigid blade would ride over it); X travel 120 mm (or 300 mm belt slide); Z travel = 20 g thickness laid flat + 15 mm (~40–45 mm, to be measured) |
| **Belt 2 (output)** | Faster, rough-top belt, set 2–3 mm lower: catches the leading edge and pulls the pouch |
| **Scale** | On an independent column and dead plate + plexi wind shield (0.01 g ⇒ vibration decoupling + protection from air currents) |
| **Dimensions** | Dead plate 250 × 150 mm, PEHD 3 mm; belts ≥ 150 mm; sized on the 20 g (footprint 130 × 225 mm), small formats within the large one's footprint |
| **NOK / unreadable QR** | Ejection during the weighing stop, back side → reject bin → re-weighing at filling (return to step 10). Unreadable QR follows the same exit by default |
| **Interfaces** | Serial scale in continuous-emission mode (documented protocol required) · USB-HID QR reader · metering gate + 2 cylinders + tricolor LED light + 2 photocells driven by **ESP32** → reported to PC |
| **To be completed** | Exact upstream station · NOK evacuation (stop+resume vs dedicated ejection) · target throughput · logging per pouch · orchestrator/control PC |

### Station D — Sealing (steps 18–19)

| Aspect | Specification |
|---|---|
| **Machine** | **Existing** VEVOR band sealer, mounted horizontally: the pouch mouth overhangs the belt edge and passes flat through the side slot, speed matched |
| **Why it works flat** | Zip already closed ⇒ buds enclosed under the zip, the seal (above the zip) stays clean even flat |
| **To verify** | Horizontal/vertical swivel head on our exact model; variant if the flat test disappoints: gravity tilt righter at the belt end + vertical slot |
| **Output** | Direct drop into the gantry bucket (fixed point) |

### Station E — Sorting by order: 2-axis gantry (steps 21–22)

| Aspect | Specification |
|---|---|
| **Technology** | 2-axis Cartesian gantry above a bin matrix — 3D printer mechanics (the best documented there is), NEMA23 |
| **Footprint** | ~2.7 × 2.0 m on the ground, ~130 bins + 5 XL bins + rework bin, extensible by rows (sized on the Monday peak) |
| **Cycle** | Pouch drops into the bucket (fixed point under the sealer) → onboard QR read → the system returns the coordinates of ITS order's bin → move → bucket tilt |
| **Bin↔order association** | Dynamic, at session composition; each bin carries its position QR; full bin / multi-part order: neighbouring bins linked, allocation in points by format |
| **LED per bin** | red = missing pouches · orange = awaiting 50–100 g (manual top-up) · green = order complete |
| **Safety rule** | Removal of green/orange bins **from the west edge only** — matrix off-limits to hands |
| **Unreadable QR** | Placed in the rework bin without stopping the machine → handheld scanner + re-injection |

### Station F — Shipping table (steps 20, 23–30)

| Aspect | Specification |
|---|---|
| **Bin scan** | On scanning the bin's QR: expected contents on screen + **delivery note printed at the same moment** (nothing to prepare in advance in the bins anymore — removes the current step 20) |
| **Additional products** | Oils, gummies, accessories on a shelf behind: picked and scanned one by one, ticked on screen; **the carrier label only prints if everything is there** |
| **Photo** | Fixed webcam on a boom arm, framed once and for all; hands-free USB foot pedal; photo auto-named to the order no., archived in the order folder (replaces manual photo + Signal) |
| **Remote double check (Catherine)** | Photo + expected detail side by side → a single thing to check: the match. If error: 1 click → notification on the preparation tablet with the order no. |
| **Carrier count** | The tablet displays the expected count per carrier (GLS/Chronopost/Colissimo); the operator counts their stacks and validates; any discrepancy blocks before the carrier passes |

---

## 4. Conveyor chain — grouped decision

Steps **14, 16, 17, 17b, 17.1, 18, 19, 21** form a single physical system (the "train"): placement belt → buffer belt + metering gate → weighing station → fast belt → sealer → bucket → gantry. **To be quoted and decided together** (per the 3 docs). A single straight axis from placement to the sealer, no axis change.

## 5. Options not retained (orange — "to be validated")

| Option | Idea | Why on hold |
|---|---|---|
| **5a** Auto opening | Suction cups (2 underneath on a trapdoor + 2 on top) + air jet, tilting trapdoor, chute, drop mouth-up | Gain to be validated; require a video of 50 consecutive openings without failure, or an assembly of standard components (bellows suction cups, venturi, solenoid valves, mini-cylinders, ESP32). Does not exist as a standalone off-the-shelf machine |
| **6a** Sorting carousel | Rotating plate under the drop, 1 bin = 1 variety, IR cell counts the drops, NEMA23 notch on variety change | Risk of over-optimization: many varieties at 2–3 doypacks ⇒ losing back-and-forth |

## 6. Deployment phasing (based on the table's priorities)

```mermaid
flowchart LR
    subgraph P1["PHASE 1 — launch now (priority 1)"]
        direction TB
        A1["Labeller-printer (2+5)"]
        A2["Print automation n8n + QR (4)"]
        A3["4 connected scales + indicators (10)"]
        A4["3D cups (11) + auto tare (13)"]
        A5["Stack-cutting process (6)"]
        A6["Bin scan + delivery note at shipping (24)"]
        A7["Auto parcel photo (25)"]
        A8["Carrier count (29)"]
        A9["Double check: static scale 0.01g (17)"]
    end
    subgraph P2["PHASE 2 — depends on a priority 1"]
        direction TB
        B1x["Filling tablet (7)"]
        B2x["Complete conveyor chain (14,16,17b,17.1,18,19)"]
        B3x["Sorting gantry 130 bins (21,22)"]
        B4x["Delivery note/items at the table (20) + remote check (27)"]
    end
    subgraph P3["PHASE 3 — final optimization"]
        direction TB
        C1["Shelf locations (3, 8)"]
        C2["Doypack opening (9)"]
    end
    P1 --> P2 --> P3
```

**Pragmatic reading**: Phase 1 is almost entirely "station by station" and works **without any conveyor** (the threshold scale of station 17 is used as-is in semi-automatic mode while awaiting transfer). Phase 2 is the "train" + the gantry. Phase 3 is tidying up.

## 7. Gaps to fill (marked "to be completed" in the sources)

- Overall target budget — **absent from all 3 documents**
- Quantified target throughput of station 17 (beyond "15–20/min")
- Exact upstream station of belt 1; definitive NOK evacuation mode
- Logging per pouch: data schema; choice of orchestrator/PC
- Bin size (step 19/21); camera process step 6
- Exact VEVOR sealer model (swivel head?)
- Exact e-commerce platform (for the n8n connector)
