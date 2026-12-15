# Comparison and coverage rules

Every verdict in the dossier comes from these rules. They are written out so a
reviewer can re-derive the decision without reading the code.

## Axis profiling

Each axis is filled from the case, in this order:

1. **declared** - a field on the record whose name matches the axis
   (`task`/`problem`/`objective`, `method`/`approach`/`model`, `data`/`dataset`,
   `evaluation`/`metric`/`baseline`, `conclusion`/`finding`/`result`).
2. **mined** - the axis's own name appears in the record's free text, and the
   clause that follows it is taken as its value.
3. **unknown** - nothing states it.

An axis is `unknown` rather than inferred from the other axes. Inferring a data
regime from a method name is how an invented comparison gets made.

## Per-axis relation

Two axis values are compared by content-term similarity (Jaccard over stemmed
content words), with an exact canonical-form match counting as `same`:

| Relation | Condition |
| --- | --- |
| `same` | canonical forms equal, or similarity >= 0.60 |
| `differs` | both stated and similarity < 0.60 |
| `unknown` | either side is `unknown` |

## Work relation and delta score

`delta_score` is the number of axes on which the work `differs` from the idea.

| Relation | Condition |
| --- | --- |
| `duplicate` | no axis differs, and `task` is the same |
| `near_duplicate` | no axis differs, but not all axes are comparable |
| `thin_comparison` | differs on exactly one axis |
| `comparable_distinct` | differs on >= 1 axis with >= 2 axes stated on both sides |
| `not_directly_comparable` | no axis is stated on both sides |

`why_not_direct` names the axes unstated on one side - this is the field that
answers "and why is this comparison not direct?".

## Increment classification

A contribution's type is `declared` when the case labels it, otherwise inferred
from its wording (`we propose` → method, `we collect` → data, `we apply` →
scenario, `we show that` → conclusion). The default is `conclusion`, and the
`type_origin` field records which of these happened.

The claimed axis follows the type: method→`method`, data→`data`,
scenario→`task`, conclusion→`conclusion`.

## Coverage

Coverage is component-level: does a supplied work already state the thing this
claim asserts? It is measured by the fraction of the claim's **distinctive**
terms (content terms minus the verbs every claim uses) that appear anywhere in a
work's own stated axis values.

| Status | Condition |
| --- | --- |
| `covered_by` | >= 75% of the claim's distinctive terms already appear in one work |
| `partially_covered` | >= 25% appear in one work |
| `not_covered` | no work states any term of the claim |
| `unverifiable` | the claimed axis is unstated in every comparable work, or the claim has no distinctive term |

This is deliberately narrower than "the work is the same idea". It catches the
common case where a contribution is phrased as new but is a component that an
existing work already has.

## Decision

```
no contribution                                  -> undetermined
no prior work                                    -> undetermined
every claim unverifiable                         -> undetermined
every claim covered_by                           -> no_go
any claim covered_by                             -> revise
half or more claims partially_covered            -> revise
all claims not_covered and nearest delta >= 2    -> go
otherwise                                        -> revise
```

`go` requires that no supplied work covers any claim **and** that the nearest
work differs on at least two axes. A claim whose terms are half-held by an
existing work is a `revise`, not a `go`, and the decision names the claim and
the work.
