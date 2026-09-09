# Handoff — CBDOO Rev G proposal (toilet-adapted layout)

**Status: DONE.** Final deliverable is
`Proposals/revG/CBDOO_revG_proposal.pdf` (13 pages: cover + 12 numbered).
Verified page-by-page via Playwright screenshots — no overflow, no clipped
text, all renders correct. Nothing further is required unless the user asks
for changes.

## What happened this session

1. User's collaborator (Lukas) revealed the warehouse has a **toilet block
   standing in one corner** — it can't move upstairs with everything else
   because plumbing doesn't relocate. Rev F (the prior layout) had put 1.9 m
   of the Check+Seal station and the whole cross-transfer conveyor *inside*
   that toilet's footprint.
2. First pass: built a plain WhatsApp-style 4-option HTML/PNG sheet
   (`Proposals/warehouse_options/`) — superseded, kept only as fallback.
3. User then asked for a **real fixed solution** using the actual 3D model,
   delivered as a PDF with real renders — not another mockup. That produced
   **Revision G**:
   - Engine (`3d/engine/lineparams.py`, `3d/engine/params.json`): added a
     first-class `building.obstacle` concept, obstacle-aware row-span packing
     (`_row_span`, `_row_band`), a 12th layout check that rejects any block
     overlapping the obstacle, and `obstacle_headroom()` which reports how
     large the toilet could actually grow before the layout breaks.
   - Mirrored the serpentine (`ROWS` anchors flipped N→east, S→west) so the
     U-turn lands at the free end instead of the toilet end.
   - New `3d/blocks/block4_sorting_shipping_v5.scad`: bin rack 22×5 → 13×9
     (117 bins, 113 usable after the XL-bag landing), ready row raised from
     tier 0 (850mm) to tier 4 (910mm), packing bench removed from the block.
   - New `3d/line/cbdoo_full_line_v5.scad`: full assembly with the toilet
     drawn as real geometry, a "RESERVE" callout showing the tolerance
     (1230mm spare → toilet may grow to 3230mm before bins drop below 110),
     and the packing bench drawn outside the room.
   - `3d/engine/params_revF_frozen.scad` + `3d/line/revF_clash.scad`: a
     frozen snapshot of rev F's numbers, used only to render the "before"
     picture (red clash markers) — never build from this file.
4. User then said the first PDF draft still had "a lot of not needed text"
   and to cover **all 5 stations**, not just Block 4 — rewrote the whole
   document plain/direct/boring, one page per station, all costs and specs
   in tables. That's the current final version.

## Key facts (if the user asks about the numbers again)

- Room: 10.0 × 3.0 × 3.0 m. Toilet assumed 2000×1200mm (never measured —
  client refused to measure it, said everything's moving upstairs except
  plumbing).
- Layout survives a toilet up to **3230mm** long before bin count drops
  below the 110 required (currently 113 usable of 117 built).
- Total equipment cost unchanged: **EUR 8,598** (envelope 7700–9300).
- All 5 stations, in order: 1 Labelling → 2 Filling → 3 Check+Seal →
  4 Sorting → 5 Packing (now **outside** the room, needs ~2m by the door).
- Verify anytime with: `cd 3d/engine && python lineparams.py --report`

## Files that matter going forward

- `Proposals/revG/CBDOO_revG_proposal.html` — source, edit this then
  `node topdf.cjs` from the same directory to regenerate the PDF + page PNGs.
- `Proposals/revG/CBDOO_revG_proposal.pdf` — the deliverable, already sent
  to the user via SendUserFile this session.
- `3d/engine/params.json` — canonical rev G params (rev field says "G").
  `canonical_sources.B4` points at the v5 scad file.
- Memory updated: `warehouse-constraint-3x10.md` now documents rev G as
  current and rev F as superseded — no action needed, just context if a
  future session asks "what's the current layout revision?"

## Open items — NOT blocking, but true open questions for the client

Three things the proposal asks Lukas for (page 12), none of which stop
current work:
1. Exact toilet length (currently assumed 2000mm, tolerant to 3230mm)
2. Which end of the room the door is on (assumed: far end, away from toilet)
3. Whether ~2m of floor exists outside the door for the packing table (if
   no, bins drop from 113 to 108, which is below the 110 required, and the
   layout needs a re-draw with packing back inside)

If the user comes back with answers to these, the fix is: update
`3d/engine/params.json` (`building.obstacle`, block equip dims as needed),
re-run `lineparams.py --report` to confirm it still passes 12/12 checks,
re-render via the OpenSCAD camera scripts (paths were in scratchpad, not
saved permanently — would need to be recreated, see "Rendering notes" below).

## Rendering notes (in case renders need to be redone)

OpenSCAD CLI is at `E:/OpenSCAD/openscad.exe` (memory: `openscad-cli-path`).
Render scripts used this session were written to the scratchpad directory
(session-specific, may not persist) — the pattern was:
```
subprocess.run([OS, "-o", png_path, "--camera", "x,y,z,rx,ry,rz,dist",
                "--imgsize", "W,H", "--projection", "p",
                "--colorscheme", "Tomorrow", "-D", "stage=N", scad_path])
```
Camera strings and stage numbers used for each image are visible in the
conversation history if they need reconstructing. `stage` gates how much
of each block draws (dimensions/placards appear at stage>=11 or 12
depending on the block file); stopping one stage early avoids placard
text overlapping the render in some blocks (B2, B3 needed stage=9 instead
of the full stage to avoid this).

PDF generation: `Proposals/revG/topdf.cjs` (Playwright, prints the HTML at
A4 landscape, also dumps per-page PNGs to `img/page_N.png` for review).
