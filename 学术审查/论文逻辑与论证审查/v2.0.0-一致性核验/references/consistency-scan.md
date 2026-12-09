# Claim–evidence alignment scan (deterministic)

`prepare_case.py` runs this scan before any model call and writes
`consistency_scan.json`. It is deterministic: the same manuscript produces the
same file. It produces **candidate rows only**; it never sets `issue_type`,
`severity` or a verdict. The adjudicator reads the rows and decides.

## What it computes

| Field | Meaning | Feeds |
| --- | --- | --- |
| `design` | design label from the methods/introduction: `rct`, `cohort`, `case_control`, `cross_sectional`, `observational`, `in_vitro`, `animal`, `unknown` | RSN-04 / MET-01 |
| `design_allows_causal` | true only for `rct` and `cohort` | RSN-04 guard |
| `temporal_order_present` | true only when **this study's** methods establish temporal order; a cited cohort elsewhere does not count, and a negated mention ("cannot establish temporal order") does not count | RSN-04 guard |
| `author_claims[]` | every `author_claim` sentence with `support` = `cited` / `number` / `none`, plus `strength` and `causal` | claim–evidence alignment |
| `unsupported_strong[]` | author claims at `confirm`/`indicate` with neither a citation nor a number | RSN-01 / evidence_gap |
| `direction_conflicts[]` | abstract conclusion vs a discussion/result sentence with opposite direction verbs and a `confirm`/`indicate` on either side | SEC-01 |
| `number_conflicts[]` | same trusted quantity signature with two different values in two sections | NUM-01 |

## Trusted quantity signatures (NUM-01)

To avoid manufacturing conflicts from incidental numbers, only two signatures are
trusted:

1. **Explicit physical unit**: `%`, `mmHg`, `mmol/L`, `mg/dL`, `kg/m2`, `mg`,
   `kg`, `ml`, `bpm`.
2. **Bare integer that names a sample size**: an integer whose context contains
   `enrol`/`analys`/`participant`/`patients`/`nurse`/`subject`/`纳入`/`入组` and is
   not a 4-digit year.

Everything else (id numbers, approval codes, page numbers, years, ORs, CIs) is
skipped. A differing value under the same signature is a *candidate*: the
adjudicator still checks denominator, subgroup and time point before calling it a
conflict (`references/section-linkage.md`, NUM-01).

## Design and causality guard (RSN-04)

```
design_allows_causal = design in {rct, cohort}
```

A causal verb under `cross_sectional` / `observational` / `case_control` with no
temporal order is a candidate `causality_confusion`. A causal verb inside a
limitations sentence ("a placebo effect cannot be excluded") is not a design
claim and is filtered by design scope, not reported.

## Why this is in the skill

The two failure modes the platform measures most directly are (a) missing a real
cross-section inconsistency and (b) reporting a control description, a hypothesis
or a cited view as an author contradiction. The scan raises recall for (a) by
handing the adjudicator the numeric and design candidates with verbatim locators,
and it protects against (b) by never emitting a `contradiction`: it labels stance
before judgement, so a group description, a hypothesis or a cited view stays out
of the finding set.
