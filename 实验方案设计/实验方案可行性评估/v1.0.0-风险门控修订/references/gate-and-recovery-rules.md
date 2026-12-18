# Gate, exception, and revision rules

## Gate algebra

Evaluate each plan independently. The engine uses these rules without semantic overrides:

1. Any blocking `fail` produces `no_go`.
2. Otherwise, a blocking `unknown`, a nonblocking `fail`, or any release condition produces `conditional_go`.
3. `go` requires at least one gate and all gates to be `pass` or `not_applicable`, without release conditions.
4. No gates produce `unknown`.

The reviewer-provided decision must equal the computed decision. Do not relabel a hard failure as conditional merely because a future fix is imaginable. A conditional release condition must be observable, assigned to an owner, and checked before the affected step.

## Parameter evidence

A parameter check binds the plan version, exact parameter name, value, unit, finite domain, and source citations. Numeric comparisons use `Decimal`; booleans and non-finite values are not numbers. Endpoint inclusion is explicit. Missing values and malformed domains remain unknown rather than passing by default. Every parameter-category gate names its `parameter_check_id`; plan version and gate observation must match the computed state.

A scientifically plausible value outside the organizer's finite domain is still a contract failure. If the source conflicts with the domain, report the conflict and require expert/organizer resolution; do not silently expand the domain.

## Exception route quality

A usable route answers all of the following:

- **Trigger:** what observed event or threshold opens the exception?
- **Consequence:** which measurement, batch, sample, schedule, or safety boundary is affected?
- **Immediate action:** what stops, isolates, or preserves the current state?
- **Fallback:** what separately supported route remains, or must the work stop for redesign?
- **Resume criterion:** what evidence closes the exception?
- **Human owner:** who has authority to decide?

“Repeat,” “optimize,” and “consult an expert” are not complete routes without trigger, bounded action, and resumption evidence. Do not invent fallback efficacy or approval.

## Revision lineage

For three versions, provide exactly two adjacent delta records, `v1→v2` and `v2→v3` (or their actual identifiers). Record changes at the most specific available path. `before` and `after` may be null when a field was genuinely absent, but the key must remain present. The effect identifies downstream gates and calculations requiring re-evaluation.

A new version requires a new gate decision. Source-supported facts may be cited again; decisions and approvals are not inherited automatically.

## Output completeness

The original `output_contract` takes precedence over convenience fields. `contract_results` supplies its values, while the engine adds run status, source citations, uncertainty, and change records. A `complete` run can conclude `no_go`; `partial` identifies missing sources, unreadable inputs, absent contract values, or validation failures. This boundary applies equally to synthetic examples and official cases.
