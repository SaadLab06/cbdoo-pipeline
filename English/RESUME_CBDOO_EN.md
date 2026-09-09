# CBDOO — Executive Summary: the 3 documents + the plan

*Written on 18/07/2026 — for Saad, quick update.*

---

## 1. What each document says

### 📄 `Process_traitement_commandes_CBDOO_actuel.docx` — the AS-IS (how we work today)

The current process, **100% manual**, documented with photos (19 photos):

- **Volumes**: 50–200 orders/day on weekdays, 10–30 on Saturday. ~130 products in stock (100–140 depending on stockouts/deliveries).
- **Sales mix**: flowers 60% · resins 30% · ancillary products 10% (oils, gummies, accessories — no doypack, no weighing).
- **Packaging**: doypacks in 6 formats for 7 variations (1/4/10/20/50/100/200 g); resins go out with anti-stick greaseproof paper.
- **The current flow**: weekly application of the back labels with a homemade tool → printing the day's labels → manual application of the front labels → weighing **one scale, one pouch at a time** → filling → sorting into bins by gram size → **re-weighing of ALL doypacks** at the double check → sealing one by one → manual dispatch into ~130 numbered bins (A11, A25…) → paper shipping sheet → **photo taken on the phone and sent to a Signal group** with the number typed by hand → envelope + foliopak → carrier label → manual counting per carrier.

This is the reference baseline: every step in this document has its mirror in the XLSX table.

### 📊 `abc_préparation_de_commande-final.xlsx` — the CONTROL TABLE (30 steps)

2 sheets:

- **"Process"**: the 30 steps (+ options 5a/6a), each with: today / problem / target / target's problem / gain / to implement / **priority (1-2-3)** / **who does it** / what to do / additional info.
- **"Key information"**: the framing constraints —
  - only 3 formats for automation (95% of volumes); the large formats stay manual *by choice, for simplicity*;
  - throughput 300+ pouches/day, Monday peak ~130 orders;
  - **3 → 2 operators**; no pre-production; sealer kept; resins = same process as flowers;
  - **target budget: "to be completed"** (the only major blank in the project);
  - steps 14-16-17-17b-17.1-18-19-21 = **conveying chain, to be decided together**.

**Role allocation**: Karol = labels, process, locations · Michal = labeling machines · Lucho = field process · **Saad (you) = all of the conveying, the double check, the automatic sorting, the shipping and the system** (steps 14, 16, 17, 17b, 17.1, 18, 19, 20, 21, 22, 24, 25, 27, 29).

### 📐 `Preparation_de_commande_schemas_par_etape.pdf` — the illustrated TO-BE (28 pages)

Covers the 30 steps **with a diagram for each** + a proposed engineering "Solution". The technical decisions already settled:

1. **QR = order number + reference**, printed on the front label, read **pouch by pouch** at each station (never any sequence counting → a pouch set aside shifts nothing).
2. **n8n** pulls the paid orders → builds the print queue sorted variety→gram size → job sent directly to the labeler.
3. **A single labeler-printer for both faces**: weekly "apply only" mode for the back label, print-and-apply in flow for the front label.
4. **4 scales at 0.01 g on serial link, continuous flow**, 4-color LED indicators (green/orange-small-buds/red/yellow), auto-tare on return to 0.
5. **Static weighing** at the double check — dynamic checkweighers are **ruled out** (best on the market ±0.08 g vs 0.01 g required). 2-cylinder pusher + silicone lip, scale decoupled from vibrations, ESP32 in control.
6. **Existing VEVOR sealer laid horizontal**: the mouth overhangs the belt and passes flat through the slot (zip already closed ⇒ clean weld).
7. **2-axis gantry, 3D-printer type** (~2.7 × 2.0 m) above a **matrix of ~130 bins** with a tipping bucket + onboard QR reader + LED per bin (red/orange/green).
8. **Shipping table**: scan bin → delivery note (BL) printed + contents on screen → ancillary items scanned one by one → the carrier label only comes out if everything is there → pedal-triggered auto-named photo → remote double check → blocking count per carrier.

---

## 2. What I did while you were away (the plan)

| # | Action | Status |
|---|---|---|
| 1 | **Install RAG-Anything**: `raganything 1.3.1` + `lightrag-hku 1.5.4` working on Python 3.14 | ✅ done |
| 2 | **Parsing backend** (docling) for document ingestion | ⏳ install in progress (Python 3.14 compatibility uncertain — non-blocking, the 3 docs are already read in full) |
| 3 | **Full reading of the 3 documents** (PDF 28 p., DOCX, XLSX 2 sheets) | ✅ done |
| 4 | **Hardware research**: 8 web research agents + 8 verification agents (price/existence), one per subsystem: labeler, scales, QR readers, conveyors+pneumatics, sorting gantry, weighing station, shipping station, software stack — 16/16 agents, verdicts 8/8 plausible | ✅ → [HARDWARE_BOM_EN.md](HARDWARE_BOM_EN.md) |
| 5 | **Detailed line diagram**: physical flow, data flow, station-by-station spec, phasing 1-2-3, gaps to fill | ✅ → [PIPELINE_SCHEMA_EN.md](PIPELINE_SCHEMA_EN.md) |
| 6 | **This summary** | ✅ → you're reading it |
| 7 | **Consolidated artifact page** (diagrams + BOM + summary) viewable on phone | ✅ link sent in the chat |

## 3. The 3 figures to remember

- **15–20 pouches/min**: throughput of the static weighing station (3–4 s cycle) — well above the 300 pouches/**day** required. The bottleneck is not the machine, it's the human filling.
- **~130 bins**: gantry sizing based on the Monday peak, extensible by rows.
- **≈ €7,700 – €9,300**: the first cost estimate for the project (the budget was "to be completed" in the 3 docs) — complete line, hardware verified, of which ~€5,300–6,000 for Phase 1. Details in [HARDWARE_BOM_EN.md](HARDWARE_BOM_EN.md).

## 4. Decisions still left for you to make (extracted from the "to be completed")

1. Validate the **labeler specification** and require the test video on your doypacks (with Michal).
2. Decide on the **NOK evacuation** at station 17: stop+manual recovery vs dedicated ejection.
3. Confirm the **pivoting head** of the VEVOR sealer (flat test).
4. Choose the **orchestrator/control PC** and the per-pouch logging scheme.
5. Validate the **target budget** — realistic floor established: ≈ €7,700–9,300 for the complete line (see BOM, recommended purchase order included).
6. Tell me which **e-commerce platform** (Woo/Presta/Shopify) it is, to lock down the n8n connector.
