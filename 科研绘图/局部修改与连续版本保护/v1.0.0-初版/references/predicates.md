# Predicates a local edit must satisfy

Use this list when the script reports `partial`/`blocked` and you have to finish
an edit by hand. Each line is a check you can run by reading the two files.

## D1 — the named part was actually changed

| # | Check |
| --- | --- |
| 1 | every object named in the case carries the requested value (colour compares case-insensitively on the 6-digit hex, `#abc` expanded) |
| 2 | a shape change produces the requested primitive, not just a new `rx` on the old one, when the case names a primitive |
| 3 | a material change points at a `url(#…)` that exists in the document, or at a pattern the asset provided |
| 4 | a replacement asset is embedded at the target's own bounding box, aspect preserved, and the target's label still sits where it did |
| 5 | attributes the case did not name keep their old value on the same element (`stroke` must not drift because `fill` changed) |

## D2 — nothing else moved

| # | Check |
| --- | --- |
| 6 | every element outside the target set is byte-identical to the base, not value-equivalent: same quoting, same attribute order, same `70` vs `70.0`, same space before `/>` |
| 7 | every element in the protected set is byte-identical |
| 8 | `width`, `height` and `viewBox` on `<svg>` are unchanged |
| 9 | every `<text>` keeps its content, coordinates, anchor and font attributes |
| 10 | document order is unchanged; the target is replaced in place, not appended |
| 11 | no element was added or removed (except the children a declared asset swap introduces, which must be recorded) |
| 12 | the background element is untouched |

## D3 — the earlier confirmed rounds survived

| # | Check |
| --- | --- |
| 13 | the round's declared base resolves to exactly one ledger entry or one file |
| 14 | that base's `sha256` equals the ledger's `output_sha256` for that version |
| 15 | every earlier round's edits still hold in this round's output — replay them as assertions, do not eyeball |
| 16 | when a round names an older base than the newest one, the newer round's edits are **absent**, not carried over |
| 17 | the ledger chain has no cycle and no missing link |

## D4 — the delivery is usable

| # | Check |
| --- | --- |
| 18 | the edited figure file exists under the name the contract names |
| 19 | a before/after comparison exists and is readable without the log |
| 20 | the edit log names object, attribute, old value, new value and whether the change verified |
| 21 | `result.json` has `case_id` and every `output_contract` field; empty fields are `null` with a stated reason |
| 22 | nothing claims a check that was not run |

## Where these live in the script

`scripts/run.py` implements 1–22 as `verify()` plus the ledger step. `status` is
`success` only when all of them pass, so a `success` line in the run output is
the machine's answer to this whole page.
