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
| `unsupported_strong[]` | author claims in the **conclusion positions** (`abstract`/`discussion`/`conclusion`) with strength `confirm` and neither a citation nor a number | RSN-01 / evidence_gap |
| `direction_conflicts[]` | abstract conclusion vs a discussion/result sentence with opposite direction verbs and a `confirm`/`indicate` on either side | SEC-01 |
| `number_conflicts[]` | two different values under the **same quantity key** (time point + metric words + unit) in two sections | NUM-01 |
| `number_conflicts[].unexplained` | same as above where the quantity is a sample size and no exclusion is stated anywhere; this one gets a tier-1 slot | NUM-01 |
| `enrollment_flow[]` | enrol vs analysed where an exclusion (with a count) is stated; benign, not a conflict | — |

## Quantity keys (NUM-01)

v2 grouped by physical unit alone, so a 4 mmHg effect, a 148 mmHg baseline and a
130 mmHg target all landed in one bucket and were reported as a conflict. v3
groups by **quantity**:

```
key = <time point>:<unit>:<metric words>
```

1. **Time point**: `baseline`, `3mo`, `6mo`, `12mo` when the sentence names one;
   otherwise `unspecified`. Different time points never conflict with each other.
2. **Unit**, normalised (`mmhg`, `percent`, `mmol_per_l`, `sample_size`, …).
3. **Metric words** co-occurring with the number (`systolic`, `blood pressure`,
   `adverse event`, `hypertension`, …). `mean`/`median`/`rate`/`proportion` are
   excluded because they describe the statistic, not the quantity; including them
   hid a real conflict between "4 mmHg mean difference" and "12 mmHg rise".
   `serious`/`severe` adds a substratum, so serious adverse events and adverse
   events do not conflict with each other.

Values that are not quantities are skipped explicitly: the `95` of `95% CI`,
`p < 0.001`, approval/registration identifiers such as `2022-88`, and bare
4-digit years (unless the number carries a sample-size word).

A threshold sentence (`target`/`threshold`/`goal`/`cut-off`/`目标值`/`界值`) is not
a measured value of the outcome, so its number does not participate.

## Cross-discipline quantities (v4)

v3's metric vocabulary was biomedical. On a chemistry, physics or ML paper every
`%` therefore collapsed into one `unspecified` bucket: two genuinely different
quantities merged (a false candidate), or a real cross-section conflict stayed
buried. v4 falls back to the **head words next to the number** when no metric
word matches:

```
key = <time point>:<unit>:<metric words or last 3 content words before the number>
```

So "catalyst efficiency 92%" (abstract) and "catalyst efficiency 88%" (results)
share a bucket — a real conflict — while "conversion rate 61%" does not. A
`controlled_experiment` design label (ablation, held-out/benchmark, train-test
split) also lets a causal verb be judged on experimental papers.

## Enrollment flow vs sample-size conflict

Enrolling 320 and analysing 318 is normal CONSORT flow, not a contradiction. The
scan reports it as `enrollment_flow` — and only when some sentence states the
exclusion **with a count** (e.g. "86 were excluded", "12 withdrew"). A sentence
like "misclassification cannot be excluded" is a limitation, not an exclusion.

If an enrolment total changes across sections and **no** exclusion is stated
anywhere in the paper, that is a real unexplained discrepancy: it is reported in
`number_conflicts` with `unexplained: true` and takes a tier-1 slot so it cannot
be lost behind the category probes.

## Where the scan output goes

Every scan row is a **candidate**. Alignment rows (unsupported strong claims,
abstract direction conflicts, cross-section numbers) are queued at **tier 2** as
hints, never at tier 1 — v2 put them first and a false candidate displaced a real
category check. Tier 1 is reserved for the six categories, the four cross-section
representatives and the task requirements. The single exception is an
`unexplained` sample-size discrepancy, which is a reproducible fact conflict
rather than a hint.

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
