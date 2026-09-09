# 3d/ folder organization rule

Root holds only folders + this file. Never drop loose `.scad`/`.py`/`.png`
files back at root — everything has a home below.

```
3d/
  engine/       params.json, lineparams.py, params.scad (generated), cbdoo_lib.scad
  blocks/       current per-block .scad + its .png render, one file per block
  explainers/   standalone diagram .scad files (not part of the line assembly)
  line/         the current full-line assembly .scad + its renders
  block1/ .. block4/   one self-contained blueprint package per block
  sample/       original CV-100 reference template — don't edit, it's the pattern to copy
  _archive/     dead/superseded versions, kept for history only
  .omc/         tool state — leave alone
```

## engine/

- `params.json` → `lineparams.py` → generates `params.scad`. Never hand-edit
  `params.scad`, it's derived output. Run checks with:
  ```
  cd engine && python lineparams.py --report
  ```
- `cbdoo_lib.scad` is the shared OpenSCAD module library.
- `params.json`'s `canonical_sources` block holds each block's current file
  path **relative to `3d/`** (e.g. `"blocks/block1_labelling_v4.scad"`) —
  `lineparams.py`'s check #7 verifies these exist. Update this block whenever
  a block's canonical version changes.

## blocks/

One current file per block, unsuffixed or at its highest `_vN`:
`block1_labelling_v4.scad`, `block2_filling_v3.scad`,
`block3_doublecheck_sealing_v4.scad`, `block4_sorting_shipping_v4.scad` — each
paired with its same-name `.png` quick-render. Every file here `include`s
`../engine/params.scad` and `use <../engine/cbdoo_lib.scad>`.

## line/

The current full-line assembly (`cbdoo_full_line_v4.scad` + renders). Its
header comment lists exactly which block version it pulls in via
`use <../blocks/...>` — keep that comment in sync with `params.json`'s
`canonical_sources`.

## explainers/

Standalone one-off diagrams (`buffer_zone_explainer`,
`block1_pickplace_explainer`) — not versioned, just edited in place. Each
`use <../engine/cbdoo_lib.scad>`.

## Versioning rule (already in effect, keep following it)

**Never overwrite a file the current full-line assembly depends on.** When a
block needs a design change:
1. Copy `blocks/blockN_xxx_vK.scad` to `_v(K+1)`, edit the copy.
2. Update `line/cbdoo_full_line_vM.scad`'s `use <../blocks/...>` line and
   `engine/params.json`'s `canonical_sources` entry to point at the new file
   (bump the assembly's own version too if the change is significant).
3. Move the now-superseded block file + its `.png` into `_archive/`.
4. From `engine/`, run `python lineparams.py --report` and confirm it still
   passes (or fails for the same pre-existing reasons) before treating the
   new version as canonical.

## `_archive/`

Dead/superseded versions only, kept for history — never guaranteed to render
standalone (an archived assembly file may reference a block file that stayed
current and never got archived alongside it). Don't delete anything from
here without asking the user first.

## blockN/ — one blueprint package per block

All four are the same five files. Only `params.json` and the derivation block
inside `bNparams.py` differ; `drawing.py`, `guide.py`, `render_steps.py` and
`shot.mjs` are identical apart from the loader they import.

```
blockN/
  params.json           # block-specific params, cross-checked against engine/params.json
  bNparams.py           # loader + validator (imports ../engine/lineparams.py)
  drawing.py            # -> <assembly>_GA.svg      (A3 GA sheet, data-driven from params.json)
  guide.py              # -> <assembly>_Blueprint.html  (10 sections, the PDF source)
  render_steps.py       # OpenSCAD stage renders (model path comes from params.json meta.model)
  shot.mjs              # quick PNG preview of the sheet + blueprint
  renders/              # generated PNGs — regenerate, don't hand-edit
```

**Block 1 also has a `detail.py`** (`-> B1-200_Detail.html` + `.pdf` via
`shot_detail.mjs`). Where the GA sheet answers "where does it stand in the
room", B1-200 answers "how does one machine connect to the next and what
moves": eight A3 sheets of plan, elevation, three blow-up sections, a joint
schedule, a motion table and a services schematic, all dimensioned in mm.

It reads its shared numbers from `bNparams` like everything else — the
station geometry that only it needs (`tray_shelf_h`, `conv_riser`, the apron
and blade numbers) lives in `params.json`, not in the drawing code. Writing
this set for B1 found four things that could not be built as drawn; the fixes
are `block1_labelling_v6.scad` and checks 8b in `b1params.py`. If you write a
`detail.py` for another block, expect the same — a plan view hides height
relationships, and height relationships are where these blocks fail.

**Block 1 also has a `visual.py`** (`-> B1-300_Visual_Guide.html` + `.pdf` via
`shot_visual.mjs`). B1-200 is for whoever builds the block; B1-300 is for the
client, who does not read drawings. Ten A4 landscape pages that follow ONE
pouch through seven stations, each with a photograph of the real bought-in
machine and a QR to a video of it running.

It `import detail as B` and takes every station, speed, stroke and price from
there, so it cannot drift from the drawing set — if you change a number, change
it in `params.json` and both documents follow. Photographs live in `photos/`
and are fetched by `fetch_photos.mjs` (product pages + YouTube stills), with
`photos/sources.json` holding the credit that gets printed under each picture.
Anything shop-built is illustrated with our own render, never a stock photo of
a machine we are not buying. Both are base64-embedded so the PDF is portable.

`params.json` carries the prose the blueprint prints as well as the geometry:
`schematic`, `plan`, `flow`, `heights`, `install`, `open_items`, `interfaces`,
`operation`, `software`, `parts`, `build_steps`, `sign_off`. Placeholders like
`{env_x1}` are resolved against the derived dims by `bNparams.fmt()`, and a
check fails if any survive into the output.

The `.scad` files carry a `stage` variable (`-D stage=N`) so `render_steps.py`
can render one image per build step. A step image identical to the previous one
means a stage gate never fired, and `render_steps.py` raises on that.

## blueprint/ (outside 3d/)

`blueprint/master.py` builds the whole-line document from `engine/params.json`
plus each `blockN/params.json`; `blueprint/make_pdfs.mjs` prints all five HTML
files to `blueprint/pdf/`. `blueprint/changes.json` holds the rev E -> rev F
change list as prose only — every before/after number is computed from the
`superseded` block in `engine/params.json`.

## Housekeeping

- `.omc/`, `__pycache__/` are tool/build state — leave alone.
- `sample/` is the original CV-100 template the whole pattern was copied
  from — treat as read-only reference, don't fold it into a `blocks/`-style
  structure.
