# Relation vocabulary and arrow semantics

The input states each relation's direction and meaning. This file records how the
skill maps them so two runs on the same input agree.

## Direction

| Declared value | Interpreted as |
| --- | --- |
| `forward`, `->`, `→`, `a_to_b`, `downstream`, `正` | `source -> target` as written |
| `reverse`, `<-`, `←`, `b_to_a`, `up`, `逆` | swap: `target -> source` |
| `both`, `bidirectional`, `<->`, `↔`, `双向` | heads on both ends |

`direction` is also read from `dir`, `sense`, `orientation`, `arrow_direction`.
The corrected edge always stores the true `from -> to`; the raw value is kept in
`relations_report.json` under `direction_raw`.

## Meaning -> arrowhead

| Meaning keywords | `kind` | SVG marker |
| --- | --- | --- |
| activate, stimulate, promote, positive, induce, 促进, 激活 | `activation` | solid arrow head (`#arrow`) |
| inhibit, repress, negative, block, suppress, 抑制, 阻 | `inhibition` | tee / bar head (`#tee`) |
| (nothing matched) | `plain` | small dot (`#dotm`) |

Meaning is read from `meaning`, `label`, `name`, `value`, `note`,
`description`, or an edge table's label column, and from `kind`/`type`/`effect`/
`sign`/`interaction`/`relation_type`.

A bidirectional relation gets the head at *both* ends. An inhibition that is
bidirectional gets a tee at both ends.

## What is never done

- A relation the input does not state is never drawn. A connection the material
  draws but the input omits is recorded `spurious` and dropped.
- The direction is never "guessed from geometry" (e.g. "arrows point down, so
  this is feedback"): only the declared direction decides.
- A node, label or relation is never deleted to reduce clutter. Overlap is fixed
  by moving/shrinking boxes, not by removing them.
