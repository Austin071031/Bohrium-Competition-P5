# Delivery checks

The pipeline runs these checks by re-reading the produced SVG and diffing it
against the declared spec. `status` is `success` only if all pass.

## relation_correct (matches dimension 1: connections and arrow direction)
- `content.node_set_preserved` — every declared node id is present, no extra.
- `content.relation_direction_correct` — the set of `(source, target, kind)`
  triples equals the declared set exactly. This catches a reversed arrow, a
  wrong endpoint and a wrong arrow type at once.
- `content.relation_endpoints_correct` — no `(source, target, kind)` in the
  output that the input does not declare.
- `content.arrowhead_matches_meaning` — every activation/inhibition line has a
  `marker-end`.
- `content.relation_count_preserved` — line count equals declared relation count.

## content_preserved (matches dimension 3: content completeness)
- `content.label_text_verbatim` — every node's `data-label` equals the source
  label byte-for-byte; a label is never truncated or rewritten.

## readable (matches dimension 2: nodes/labels/lines legible)
- `readability.nodes_not_overlapping` — 0 overlapping box pairs after the pass.
- `readability.edges_non_degenerate` — no edge whose two endpoints coincide.
- `readability.labels_nonempty` — no blank label.
- `readability.nodes_inside_canvas` — no box crosses the canvas border.

## layout_ok (matches dimension 3: layout meets the target)
- `layout.orientation_matches_target` — produced orientation equals target.
- `layout.canvas_matches_case` — when the case declares a canvas size, the output
  matches it exactly.
- `layout.every_declared_figure_has_one_file`.

## usable (matches dimension 4: the figure is directly usable)
- `delivery.svg_wellformed` — the file starts with `<?xml` and parses.
- `delivery.png_produced` — a PNG preview exists (or the reason it does not is
  recorded as `png_preview_unavailable`).
