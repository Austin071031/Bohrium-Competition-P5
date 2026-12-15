# Evidence ledger semantics (issues.json)

Every audited expectation slot produces exactly one verdict:

| Verdict | Meaning | Action |
| --- | --- | --- |
| `ok` | figure matches data.json for this slot | none; counted in `summary.slots_ok`, not listed as an issue |
| `mismatch` | unambiguous binding + concrete difference | repaired by a minimal splice; `action: fixed` |
| `missing` | a required element is absent from the figure | reported only (`action: reported_only`); never fabricated |
| `ambiguous` | binding uncertain or no ground truth | reported only; never guessed |

Only `mismatch`/`missing`/`ambiguous` entries appear in `issues[]`. Each
entry carries:

- `element`: id/tag/x/y of the figure element (null when missing);
- `category`: `peak_label`, `sample_name`, `pdf_card_number`, `card_phase`,
  `legend_color`, `legend_text`, `curve_color`, `stick_position`,
  `axis_tick`, `axis_title`;
- `found` / `expected`: the actual figure value and the data.json value;
- `evidence.data_pointer`: JSON pointer into data.json (e.g.
  `/samples/0/peaks/0/hkl`) — the citation that grounds the repair;
- `evidence.binding`: how the element was bound (curve-end proximity,
  peak-apex nearest-pair, swatch-adjacent text, PDF-number text, tick
  position pairing, panel-b stick proximity, bottom-centre title, rotated
  y title);
- `action`: `fixed` or `reported_only`.

## Repair classes (the only edits allowed)

1. `<text>` character content replacement (peak labels, sample names, PDF
   numbers, phase names, tick labels, axis titles). Attributes, position,
   font, anchor stay byte-identical.
2. `stroke`/`fill` attribute replacement on legend swatches, and on a curve
   ONLY when data.json explicitly declares that sample's colour.
3. `x1`/`x2` attribute pair on a panel-b card stick, gated on calibration
   residual < 0.5 px and deviation > 0.5°. Below the gate: reported only.

Forbidden everywhere: curve `points`/`d`, transforms, viewBox, element
addition/removal/reordering, font changes, layout moves.

## Preservation proof

`issues.json.preservation` hashes curve geometry, transforms and all
element fields before and after repair (keyed by id or stable ordinal).
`violations` lists any field that changed without a targeted fix;
`curve_geometry_identical` must be true. A non-empty violation list forces
`status=partial` regardless of how many issues were fixed.

## Export evidence

`issues.json.export.exporter` is `provided_tool` (the package's own
`tools/svg2png.py`, CLI auto-detected from its argparse declarations) or
`internal_fallback` (Pillow approximation, disclosed with the reason).
`result.json.export_consistent` is true only for `provided_tool` with a
valid PNG written.
