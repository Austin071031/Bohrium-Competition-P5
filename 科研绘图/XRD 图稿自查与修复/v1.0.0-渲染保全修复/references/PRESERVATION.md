# Preservation proof protocol

The repair is only acceptable if it is provably minimal. Three proofs run
on every execution and land in `issues.json.preservation` /
`issues.json.reconciliation`:

## 1. Element-level byte proof

Before repair, the inventory hashes every element's raw bytes
(`manifest.elements`, keyed by id or stable ordinal) plus every curve's
geometry string (`manifest.curve_geometry`) and the whole file. After
repair the document is re-inventoried and:

- element count and order must be identical;
- every non-targeted element must be byte-identical;
- every targeted element must differ ONLY in the field its change order
  names: character content for a text order (attributes untouched), the
  named attribute(s) for an attribute order (content untouched). Any other
  attribute difference is a violation.

Curve `points`/`d` and transforms are never an editable field; any change
is a violation and forces `status=partial`.

## 2. Diff-hunk reconciliation

`difflib` extracts the real line-level hunks between input and output.
`reconciliation.ok` requires 1:1 coverage:

- every applied change order maps to at least one real hunk (nothing
  documented failed to change);
- every hunk maps to at least one applied order (nothing undocumented
  changed).

Unmatched hunks/orders are listed with their line ranges.

## 3. Curve fidelity metric (read-only)

For each bound curve the pattern is resampled in 2θ space and compared to
data.json: Pearson r and the max residual of the best affine y-fit are
reported in `verification_metrics.curve_fidelity`. This documents that the
experimental curve already agrees with the data; it never produces an edit
(`points_editable: false`).

## Edit grammar (the only allowed splices)

| Kind | Target | Constraint |
| --- | --- | --- |
| `text` | character data of one `<text>` | attributes, position, font, anchor byte-identical |
| `attr` | one `stroke`/`fill` value | legend swatch always; curve only with declared colour |
| `attr_pair` | `x1`+`x2` of one card stick | calibration residual < 0.5 px AND deviation > 0.5° |

Multiple orders on one element are grouped and spliced once (length-safe).
Splices apply rightmost-first so earlier offsets stay valid.
