---
name: series-figure-style-unifier
description: >
  Turn a set of related scientific figures into one visual system and keep it
  that way. Reads the case materials for a figure series (pathway/pipeline
  node-link data, existing SVGs, node/edge tables), parses every figure into one
  scene-graph model, derives a single style-token set (role palette, type scale,
  stroke weights, per-role shape), renders each figure from that one token set as
  an editable SVG plus a PNG preview, re-reads the produced files to prove what
  was preserved, and writes /app/output/result.json, style.json and
  asset_map.json so an added or replaced figure reuses the confirmed rules
  instead of re-deriving them. Use when the task is figure-series consistency:
  asset reuse, object rendering, icons, palette, fonts, or style unification
  across several figures. Do NOT use it for single-figure chart plotting,
  statistical analysis, image retouching, or prose writing.
---

# Series figure style unifier

The skill directory is `series-figure-style-unifier`, the same as `name` above.
The evaluator installs it at `/skills/weekly-skill`; the submission landing path
is `/app/submission/SKILL.md`. `$SKILL` means that directory, falling back to the
directory of this file.

## Do this first (one command)

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/run.py"
```

That single run does the whole job: parse → tokens → layout → render → verify →
report. Do not hand-edit the figures afterwards; edit the tokens and re-run.

Optional flags: `--input DIR --output DIR --work DIR`, `--mode init|extend|replace`,
`--no-png`.

## Confirmed series inputs

Real cases place materials under an `inputs/...` subfolder and ship the series'
already-confirmed `style.json`, an `assets_map.json`, icon SVGs and a
`terms.csv` next to the figures. The pipeline:

- reuses a `style.json` found anywhere under `/input` in any mode (not only
  extend/replace), so the confirmed palette, type scale, stroke widths and
  canvas are kept rather than re-derived;
- reads an `assets_map.json` (`asset_library` + `objects` label → asset) and
  binds each object to its asset; the renderer and `asset_map.json` share one
  lookup (role, then label/id), so the marker on the SVG and the map agree;
- keeps object roles honest: a custom palette key is kept as its own role (never
  folded into `object`), and an SVG object's `fill` is matched back to a
  confirmed palette role when possible;
- accepts a figure SVG whose `<rect>` coordinates are top-left corners (SVG
  convention) by converting to centres, and ignores a full-canvas background
  plate instead of drawing it as an object;
- ignores non-artwork candidates when discovering figures: declared asset paths
  and names, JSON that is not a node-link graph, and CSV tables without a
  role/type or parent/source column.

## What it reads

`/input/case.json` and `/input/task.md`, plus every figure material referenced
from them or found under `/input`. Recognised material, all parsed by content
rather than by a single assumed shape:

| Material | Parsed as |
| --- | --- |
| KGML / pathway XML | entries → objects with role and source geometry, relations → edges |
| SVG | shapes paired to their nearest text label, line endpoints snapped to nearest object → edges |
| node-link JSON | `nodes`/`edges` (also `objects`/`links`, `entities`/`relations`) |
| CSV / TSV | one row per object, a label column, optional type and parent columns |
| text / DOT-ish | `A -> B [label]` lines |

Figure lists are accepted under `figures`, `figure_list`, `figs`, `panels` or
`targets`; style under `style`, `theme`, `style_rules`, `design_tokens` or
`reference_style`; the output contract under `output_contract` or
`outputContract`.

## What it writes to `/app/output`

| File | Contents |
| --- | --- |
| `<figure_id>.svg` | editable vector figure, one per case figure |
| `<figure_id>.png` | preview rendered from the same tokens (needs a raster backend) |
| `style.json` | the style tokens: palette per role, type scale, stroke weights, canvas, shapes |
| `asset_map.json` | object → role → shape → palette → which figures it appears in |
| `consistency_report.json` | every check with its measured detail and per-figure counts |
| `result.json` | `case_id`, status, artifact list, consistency summary, prefilled contract |
| `run_log.jsonl` | what was resolved and rendered, one line per event |

## Declared icons

Assets may come from the case (`assets` / `asset_library` / `icons` /
`materials`) or from a shipped `assets_map.json`. An object's asset is looked up
by role first, then by label/id, and the same lookup feeds both the corner
marker drawn on the object and `asset_map.json` under the real object labels.
An asset with no matching object is reported `declared_not_used` rather than
quietly counted. `content.assets_drawn_on_objects` re-reads the produced SVGs
and fails if a used asset never reached a figure.

## Declared object scope

A case may name which objects a figure must carry (`objects` / `object_ids` /
`required_objects` / `include` / `keep_objects` / `focus_objects` on that figure
declaration). A named object is **emphasised, not isolated**: it keeps its role
palette, takes the heavier stroke width from the same width family (never a new
number), and carries `data-in-scope="1"`. The rest of the material stays in the
figure — dropping it would be content loss, and a self-check that compares a
scene to its own render could not see it. `content.declared_objects_present`
re-reads the SVG and fails if a named object is missing, so the scope is checked
against the delivered file. A scope that matches nothing keeps the full material,
records a note, and fails the check. A case with no scope renders the whole
material with one uniform weight.

## How the work is decided

1. **One token set, one truth.** `style.json` is derived once, then every figure
   reads from it. No figure may carry a hard-coded color, font size or stroke
   width; the verifier fails the run if one does. This is what makes "unified"
   true by construction rather than by inspection. A number the case states
   (canvas size, node/edge stroke width, the font size ladder) replaces the
   default instead of being merged next to it — otherwise the figure quietly
   disagrees with the case's own specification.
2. **Role, not label, drives appearance.** Every object gets a role
   (gene/protein/enzyme/compound/cell/process/input/output/…). The same role
   always gets the same shape and the same palette entry, so an object kept in
   two figures cannot drift.
3. **Content is a restraint, not an input to style.** Labels are copied
   verbatim, node count and relation count are preserved, and source geometry is
   kept when the material provides it. Style changes the look, never the science.
4. **Layout keeps the source, then must be legible.** Source coordinates are
   scaled into the shared canvas; when they collide, a bounded deterministic
   separation pass runs (no randomness, so the same input gives the same output).
   A canvas is enlarged once for a dense series rather than stacking boxes — but
   only when the case did not declare a size, because a declared canvas is a rule.
   A declared canvas makes the boxes give way instead: bounded shrink passes until
   no overlap remains.
5. **Verify by re-reading the output.** The verifier parses the produced SVGs
   with a separate reader and diffs them against the scene graph: node ids,
   label text, edge count, roles, palette closure, single font family, font sizes
   inside the scale, stroke weights inside the set, one canvas, per-role shape
   consistency, boxes inside the canvas, no remaining overlaps.
6. **Reuse is a mode, not a rewrite.** With `style.json` present in the input and
   `--mode extend` or `--mode replace`, the tokens are reused and only the new or
   replaced figure is rendered. The reused token set already carries the series'
   confirmed canvas, so that canvas is treated as declared: the dense auto-scale
   is skipped and the new figure keeps the series canvas exactly. The same object
   therefore keeps the same appearance across versions of the series.

## Honesty rules

- Nothing is invented. If no parseable material exists, the run writes
  `status: partial` and says so; it never draws an invented figure.
- A missing raster backend is reported as `png_preview_unavailable` with the
  reason, and the SVG stays the deliverable. It is never faked.
- A contract field with no measured value stays `null` with a stated reason in
  `uncertainty`; no stand-in value is ever left behind.
- `status` is `success` only when every consistency check passed, otherwise
  `partial`, with the failing check names in `exceptions`.

## Limits

- Text is placed with approximate metrics. A KEGG entry name lists every alias
  (`RASGRF1, CDC25, ..., ras-GRF1`); when that list does not fit in two lines the
  box shows the leading symbol, as KEGG's own map does. The complete source
  string always stays on `data-label` and `<title>`, so nothing is dropped from
  the data, only from the printed box.
- SVG input is parsed approximately (label paired to nearest shape); each line
  segment's endpoints are snapped to the nearest object centre, so drawn
  connectors survive instead of being dropped. A line that cannot be matched is
  counted in `unresolved_lines`, which fails `content.source_edges_accounted`
  rather than silently passing.
- Parallel edges between the same pair of objects collapse into one visual line.
- Very dense series (hundreds of objects) stay inside the canvas but small labels
  become hard to read; the report states the overlap counts so the limit is
  visible.
- No scientific inference is performed: no statistics, no pathway enrichment, no
  claim about what the biology means.
