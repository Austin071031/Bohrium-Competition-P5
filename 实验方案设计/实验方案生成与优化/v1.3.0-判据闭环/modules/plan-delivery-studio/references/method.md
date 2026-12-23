# Delivery method

## Single source of derived artifacts

`plan.json` is the editable source for all generated artifacts. `deliverable`
holds the original contract-defined response values; the canonical sections hold
the complete design used by tables and narrative. The renderer projects both into
`result.json` and derives every table from the same canonical records. Manual
changes to only one generated file are therefore invalid; revise `plan.json` and
rerender.

## Contract preservation

The original `case.output_contract` is authoritative. Supported shapes include a
list of field names, `{"fields": ...}`, JSON-Schema-style `{"properties": ...}`,
and a plain field-to-specification mapping. Every discovered field must appear
at the top level of `result.json`, even if a generic schema would call it
optional. The compiler does not require private contract keys such as
`required_files` and does not replace the original contract with its own schema.

## Scheduling semantics

Steps form a dependency DAG. For a step with no predecessors, earliest start is
zero. Otherwise it is the maximum earliest end of all declared predecessors.
Earliest end is start plus duration. These are relative elapsed minutes under an
unlimited-capacity topological model, not confirmed wall-calendar bookings or a
resource-constrained optimization. Missing dependencies, invalid durations, and
cycles remain explicit errors; downstream times are not guessed.

## Budget semantics

Each known line total is `quantity × unit_price`, evaluated with decimal
arithmetic. Totals are separated by currency and no exchange rate is inferred.
A missing or invalid price makes the affected subtotal incomplete and the result
partial. Known-item subtotals may be displayed but must not be represented as a
complete project budget. Zero is a valid supplied price; blank is unknown.

## Hypothesis decision linkage

Each hypothesis names its independent and dependent variables and at least one
control by stable ID. The linked variable roles must match, and the dependent
variable must define measurement and unit. Separate effect, null, inconclusive,
exclusion, and scope rules prevent a failed assay from being reported as a null
result and prevent an observed difference from being promoted beyond its stated
scope. Thresholds still require source or explicit proposal labels; linkage does
not certify their scientific adequacy.

## Verification layers

1. Renderer checks input JSON, canonical sections, hypothesis decision links,
   contract discovery, DAG, prices, and source-status normalization, then writes
   artifacts and a report.
2. Verifier independently rereads the artifacts, checks hypothesis links and
   decision fields, contract fields, source status fidelity, CSV shape, manifest
   hashes/sizes, and clean-room byte determinism.
3. Agent or user reads the Markdown and tables for semantic fidelity and actual
   usability. Mechanical checks do not perform this scientific review.

## Partial delivery

The renderer writes `result.json` and `validation-report.json` before returning
nonzero. Other valid tables are also retained. This is deliberate: a missing
price or dependency should not destroy a usable plan. `partial` identifies a
limit; it is not a second name for success. The verifier intentionally fails on
partial output because its zero exit certifies a complete structural delivery.
