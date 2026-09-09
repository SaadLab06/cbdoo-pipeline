# cbdoo-pipeline — folder rule

Nothing gets dumped at project root. Root only holds `package.json` /
`package-lock.json` (npm needs them there), `node_modules/`, `.claude/`,
`.omc/`, and topic folders. Every loose file goes in the folder matching
its type:

| Folder | Holds |
|---|---|
| `pdf/` | `.pdf` |
| `html/` | `.html` |
| `svg/` | `.svg` |
| `png/` | `.png` (+ other raster images dropped ad hoc) |
| `scripts/` | `.cjs`, `.mjs`, any one-off Node/Playwright script |
| `docs/` | loose `.md` notes that aren't part of a topic folder below |
| `logs/` | tool/server logs |

Existing topic folders (`3d/`, `blueprint/`, `English/`, `Sources_FR/`,
`Deliverables_FR/`, `Proposals/`, `software/`, `images/`) keep their own
content self-contained — a file that belongs to one of those goes inside
it, not at root.

**Rule:** before writing a new file at root, ask which of the folders
above it belongs in. If none fit, create one named after the type/topic —
never leave it loose at root.

**Scripts note:** `scripts/render_summary.mjs`, `scripts/iso_b3.mjs`, and
the `scripts/shot_*.cjs` files write into `../html`, `../pdf`, `../png`,
`../svg` relative to their own location — keep that in mind if `scripts/`
ever moves.
