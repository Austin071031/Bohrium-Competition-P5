# Audit protocol

Walk the five facets in this order. For each facet, read the queue items that
carry it and write one finding or one `checked_clean` per item. The order matters
because a design defect changes how a later statistical result should be read.

## Traversal order

1. **Orientation.** Read `input_inventory.json` (design type, degraded notes,
   `text_completeness`) and `sections.json`. Confirm or correct `design_type`:
   every absence claim depends on it. If `text_completeness.truncated` is true,
   never claim a full review.
2. **P1 design.** Read the design, participants and grouping sentences. Check
   the design against the claim: what the study can and cannot answer.
3. **P2 variables.** Read every definition sentence: exposure, outcome,
   covariates, grouping variable, derived variables, units, cut-points, coding.
4. **P3 statistics.** Read the analysis sentences against the data structure
   implied by P1 and P2.
5. **P4 sample size.** Read the estimation basis and reconcile enrolment,
   exclusion, loss and analysed n.
6. **P5 reporting.** Reconcile abstract, text, tables and figures; read the
   `recompute` blocks in `stat_checks.json` before writing.
7. **Cross-cutting.** Argument strength, citation support and normative
   omissions, only where they change a judgement.

## P1 design (DSG-01…08)

| Check | Judge when | Do not judge |
| --- | --- | --- |
| Question-design fit | a cross-sectional survey answers an incidence or effect question; a single arm answers an efficacy question | the design the authors meant but did not write |
| Control and grouping | no concurrent comparison; grouping defined by the outcome | an external historical control without its data |
| Randomisation and concealment | arms described with no sequence or concealment | what happened in the field |
| Blinding | a subjective outcome with no blinding statement | whether blinding held |
| Primary endpoint | several outcomes, no designated primary; endpoint switched between methods and results | protocol content absent from the input |
| Bias control | obvious selection or measurement bias; measured confounder never adjusted | residual confounding magnitude |
| Representativeness | single-centre convenience sample generalised to all patients | the target distribution |
| Temporality | exposure and outcome measured at one visit | unreported measurement dates |

## P2 variables (VAR-01…08)

Read the definition sentence, the table header and the model sentence for each
variable. The common defects: the outcome defined circularly (relapse defined by
the treatment that is supposed to prevent it), a continuous variable split at the
median and then reported as a clinical threshold, units that change between text
and table, a reference category that is never named, and a derived variable
(change score, ratio, adherence percentage) with no formula.

Median dichotomisation is not an error by itself. It becomes a finding when the
cut-point is presented as clinically meaningful, when the split discards a
reported continuous analysis, or when the two halves are then compared with a
test that assumes a designed grouping.

## P3 statistics (STA-01…12)

Match the test to the structure the design creates.

- Repeated measurements on the same participant are not independent samples.
- Paired or matched data need a paired method.
- Three or more groups compared by repeated pairwise tests need a correction and,
  usually, a global test first.
- A count outcome, an ordinal outcome or a censored time-to-event outcome is not
  a continuous normal outcome.
- A binary outcome analysed with a linear model needs the risk-difference
  interpretation stated.
- Clustered data (eyes, limbs, centres, repeated visits) need a method that
  accounts for the cluster.

Multiplicity is a finding when several comparisons support the main claim and
none is corrected. It is not a finding when a single prespecified comparison is
tested.

## P4 sample size (PWR-01…06)

Four separate things: the calculation basis, the assumed inputs, the enrolment
reconciliation, and post-hoc power.

Post-hoc power computed from the observed effect is descriptive only. It can
never establish that the study was underpowered, because the observed effect is
itself the noisy estimate under test. Write that as `insufficient` or
`suggestion`, never as `error`.

## P5 reporting (REP-01…10)

Use the `recompute` blocks. For each block:

- `inconsistent` with a stated tolerance supports an `error` finding.
- `indeterminate` supports `insufficient` + `needs_review`, and the finding must
  say which input was missing.
- `unspecified` (for example an unlabelled error bar) supports `insufficient` or
  `suggestion`.
- `consistent` means the number checks out; it is not a finding. Put it in
  `checked_clean` with the locator.

## Cross-section reconciliation (REP-11, REP-12, STA-13, STA-14)

Read `numeric_conflicts.json` before writing any reporting finding. Each entry
pairs the same named quantity reported with two values. Read both locations; if
the quantity is genuinely the same (the shared_terms prove it), it is one `error`
with `also_at` for the second location. The p conflicts use REP-04.

Read `n_reconciliation`. When the analysed n appears with several values and no
flow explains them, that is REP-12. Do not report it when a flow diagram
reconciles them; then write `checked_clean`.

Read `inference_checks.json`. C1 (significance word vs p) and C2 (CI direction vs
p) are `error` at the stated alpha; if the manuscript states a level other than
0.05, use the stated level and record `assumed_alpha`. C3 (causal verb with a
non-causal design) is ARG-02, not a design defect. C4 (enumerated pairwise tests
with no correction) is STA-06. C5 (median split used as a grouping threshold) is
VAR-03.

## Cross-cutting

- **Argument (ARG-01…03).** A causal verb needs a design that supports causation.
  Otherwise rewrite the verb. Do not report a discussion sentence as a design
  defect when the design section already states the limitation.
- **Citation support (CIT-01…03).** Only when the cited source is in the input.
  Otherwise `needs_review` naming what would resolve it.
- **Norms (NRM-01…05).** Requires an `absence` block with `verified: true` and
  `hits: 0` from `absence_scan.json`. If the element appears anywhere in the
  document, it is not absent.

## Absence is not error

`absence_scan.json` lists 15 elements with `state: absent`, `reported` or
`not_applicable`. Three rules:

1. `not_applicable` elements may never become a finding. Randomisation,
   concealment, blinding and registration do not apply to a cohort or
   cross-sectional study.
2. `absent` elements support `defect_class: norms` with `absence.verified: true`.
   Severity follows whether the omission changes how the result is read: a
   missing sample-size basis or missing multiplicity control on a primary claim is
   `major`; a missing registration number or data-availability statement is
   `minor`.
3. `reported` elements are not absences. Read the hit and decide whether it is
   sufficient. If it is, write `checked_clean`; if it names the element but omits
   the parameters that would make it judgeable, write `insufficient` and say
   which parameter is missing.
