# Evidence and revision method

## Scope

This method controls the upstream transition from source material and candidate
plans to a defensible experiment design. It does not establish that the selected
scientific answer is correct; it makes premises, choices, calculations, and
remaining decisions inspectable.

## Evidence states

| State | Admission requirement | Permitted use |
|---|---|---|
| Read source fact | Actual content read; stable source ID and reopenable locator | Factual premise at the strength and scope of the source |
| Scenario constraint | Explicit case/task field, retained with its version | Planning constraint, not an external market quote or laboratory approval |
| Calculation | Declared operands, expression, unit, and tolerance | Recomputed count, duration, or cost |
| Assumption | Explicitly labeled and linked to the decision it affects | Conditional design; not a factual premise |
| Proposal | Design rationale and expected purpose | Candidate action, not an observed result |
| Unresolved | Missing/conflicting/illegible input and consequence named | Partial result or confirmation item |

A source can support a narrow statement while failing to support the proposed
parameter range, population, matrix, instrument, or causal claim. Record that
scope difference rather than upgrading the claim.

## Candidate reconciliation

The candidate list in the original case is authoritative. Discover its actual
IDs and preserve all three when three are supplied. Assign exactly one action:

- `retain`: the candidate can remain without substantive change;
- `revise`: identifiable content changes are required; enumerate them in change
  records;
- `reject`: the candidate is not a viable base under the stated constraints;
  retain the reason and any transferable element.

Comparison must address hypothesis/variable alignment, controls, parameter
limits, resources, schedule/cost, interpretation, and failure paths. Price or
duration alone cannot justify rejecting a candidate that answers a different
scientific question.

## Constraint conflicts

Use this precedence unless the task states another explicit order:

1. safety, ethics, legal, and task hard boundaries;
2. actual equipment/material/source limits;
3. booking, sample, time, and budget contracts;
4. candidate choices and user preferences.

Do not relax a higher-level constraint to resolve a lower-level conflict. Show
the conflicting quantities and their units, identify feasible subsets if any,
and state the scientific cost of each subset. Examples include fewer levels,
reduced replication, a delayed window, or a narrower conclusion. These are
proposals requiring approval, not silently applied fixes.

## Controls and causal exclusions

Every control must have a job. A blank estimates background; a negative control
tests whether an effect occurs without the putative intervention; a positive
control checks assay responsiveness; a baseline separates pre-existing
differences from change. The appropriate set depends on the actual hypothesis.
Randomization addresses allocation bias, blinding addresses measurement or
handling bias, and blocking addresses known structured heterogeneity; none is a
universal substitute for the others.

## Arithmetic and units

Store the expression separately from its reported value. Use variables with
finite numeric values and an absolute tolerance appropriate to the arithmetic.
The script intentionally permits only numeric literals, declared variables,
parentheses, unary signs, and `+`, `-`, `*`, `/`, `**`; function calls and other
Python syntax are rejected. Unit consistency remains an Agent responsibility:
the arithmetic checker cannot infer that two quantities are commensurable.

## Completion boundary

A local audit is a necessary mechanical check, not scientific certification.
Review all `warning` and `skipped` entries. Any missing source or unresolved
resource that changes feasibility or interpretation must remain visible in the
final result and its status.
