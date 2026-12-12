---
name: relation-diagram-arrow-corrector
description: >
  Correct the connections and arrow directions in an existing scientific
  relation diagram (flow chart, framework or mechanism figure) and re-lay it out
  for a required orientation, without losing any node, label or relation. Reads
  /input/case.json + task.md plus the figure material they reference (an existing
  diagram image, an SVG, pathway XML/KGML, node-link JSON, a node/edge table, or
  a text edge list); takes the node and relation list carried by the input as the
  single source of truth for what connects to what, in which direction and with
  which meaning; reconciles the edges the material actually draws against that
  truth (reversed, retyped, misconnected, missing, spurious); re-draws the graph
  with the arrowhead that matches each relation's meaning; re-lays it out
  horizontally or vertically with a bounded overlap-removal pass; re-reads the
  produced SVG to prove the directions, endpoints, node set, labels and relation
  count are intact; writes /app/output/result.json (case_id + output_contract),
  the SVG + PNG figure, and the modification notes. Use when the task is fixing a
  relation diagram: wrong/reversed arrows, wrong endpoints, or re-laying a
  horizontal/vertical figure. Do NOT use it for single-series style unification,
  statistical chart plotting, image retouching, or prose writing.
---

# Relation-diagram arrow corrector and re-layout

The skill directory is `relation-diagram-arrow-corrector`, the same as `name`
above. The evaluator installs it at `/skills/weekly-skill`; the submission
landing path is `/app/submission/SKILL.md`. `$SKILL` means that directory,
falling back to the directory of this file.

## Do this first (one command)

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/run.py"
```

That single run does the whole job: parse → reconcile → correct → re-layout →
render → verify → notes. Do not hand-edit the SVG afterwards; fix the input and
re-run.

Optional flags: `--input DIR --output DIR --work DIR`,
`--orientation horizontal|vertical`, `--no-png`.

## What it reads

`/input/case.json` and `/input/task.md`, plus every figure material referenced
from them or found under `/input`. Recognised material, all parsed by content
rather than by a single assumed shape:

| Material | Parsed as |
| --- | --- |
| relation-graph image (png/jpg/…) | recorded as the source; relations come from the declared spec |
| SVG | shapes paired to nearest text label; drawn lines → edges (endpoints snapped) |
| KGML / pathway XML | entries → nodes with role, `relation`/`subtype` → directed edges |
| node-link JSON | `nodes`/`edges` (also `objects`/`links`, `relations`/`arrows`) |
| CSV / TSV | edge table (`source`,`target`,label) or a node table |
| text / DOT-ish | `A -> B [label]` lines |

The declared truth is read under their aliases: node list under
`nodes`/`objects`/`entities`/`elements`/`items`/`node_list`; relation list under
`relations`/`edges`/`arrows`/`connections`/`links`/`interactions`/`relation_list`.
A relation may be `{"from","to","direction","meaning"}` (direction
`forward`/`reverse`/`both`), a `[from, to, label]` triple, or a `"A -> B [label]"`
line in `task.md`. An edge table under `edges` with `source`/`target`/`type` is
read the same way. The `output_contract` is read under `output_contract` /
`outputContract`.

## What it writes to `/app/output`

| File | Contents |
| --- | --- |
| `<figure_id>.svg` | corrected, re-laid editable figure (arrowhead per relation meaning) |
| `<figure_id>.png` | preview rendered from the same layout (needs a raster backend) |
| `relations_report.json` | declared vs drawn relations, every correction, the full check list |
| `modification_notes.json` / `.md` | the human-readable change list and what was preserved |
| `result.json` | `case_id`, status, artifact list, relation summary, prefilled contract |
| `run_log.jsonl` | what was resolved, corrected and rendered, one line per event |

## How the work is decided

1. **The declared relation list is the only truth.** The correct connections,
   directions and meanings are given by the input. The skill never decides what
   the biology means, and never invents a relation. The produced edge set is
   exactly the declared set, with `direction: reverse` applied by swapping
   `from`/`to`.
2. **Every difference from the drawing is named, not silently fixed.** For each
   edge the material drew, the reconciler records `confirmed` (already right),
   `reversed` (arrow pointed the wrong way), `retyped` (same pair, different
   meaning), `missing` (declared relation absent from the drawing) or `spurious`
   (drawn but not declared → dropped). All of it lands in
   `relations_report.json` and `modification_notes`.
3. **Meaning chooses the arrowhead.** `activation` → arrow head; `inhibition` →
   tee (bar) head; `plain` → dot; `both`/bidirectional → heads on both ends.
   A relation whose meaning says "inhibits" is never drawn as an arrow.
4. **Re-layout is orientation-aware and lossless.** The graph is layered by
   longest-path depth and placed so every forward edge advances along the flow
   axis (left→right for horizontal, top→bottom for vertical). Source geometry is
   scaled in when the material supplies it. A bounded, deterministic
   (no-RNG) separation pass removes overlaps; boxes shrink before the canvas is
   ever enlarged, and a canvas the case declares is never overridden. No node,
   label or relation is removed to make room.
5. **Verify by re-reading the output against the spec.** A separate reader
   parses the produced SVG and diffs it against the declared relations: node id
   set, label text verbatim, relation count, exact (source, target, kind)
   triples, arrowheads present on every directed edge, no overlapping nodes, no
   zero-length edges, every node inside the canvas, orientation matches the
   target, and forward edges advance along the flow axis. `status` is `success`
   only when every check passes.
6. **Contract is prefilled, not left to the agent.** Every field the case names
   in `output_contract` that has a measured value is filled (`case_id` always);
   a field with no measured value stays `null` with a stated reason in
   `uncertainty` — never a `<FILL>` placeholder.

## Honesty rules

- Nothing is invented. If no node/relation list and no parseable material exist,
  the run writes `status: partial` and says so; it never draws an invented graph.
- A missing raster backend is reported as `png_preview_unavailable` with the
  reason, and the SVG stays the deliverable. It is never faked.
- A relation whose endpoint is not among the declared nodes is logged in
  `run_log.jsonl`; it is not silently dropped.
- `status` is `success` only when every check passed, otherwise `partial`, with
  the failing check names in `exceptions`.

## Limits

- The raster source image is not OCR'd: node/edge text is not recovered from a
  bitmap. When the input provides the image plus the relation list (the normal
  case for this task), the relations come from the list and the image is only the
  before-reference; the corrected figure is produced from the declared spec. If a
  case supplied the image with no list at all, only a geometry-scale pass is
  possible and the run says so.
- SVG and raster inputs give approximate geometry. Drawn line endpoints are
  snapped to the nearest object centre; a line that cannot be matched is counted
  in `unresolved_lines` and fails the source-accounting check rather than
  silently disappearing.
- Parallel relations between the same ordered pair are drawn as parallel lines
  with distinct arrowheads; if two relations share both endpoints and meaning
  they collapse into one line.
- No scientific inference is performed: no pathway enrichment, no claim about
  what a relation means beyond the `meaning`/`type` the input supplies.
