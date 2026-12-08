# Severity, defect class and combination gates

Severity answers one question: **if this is not fixed, does the conclusion
change?** It is not a readability score and it is not assigned in batches by
defect type.

## Four severity levels

| Severity | Test | Typical evidence | Consequence |
| --- | --- | --- | --- |
| `critical` | The main conclusion is overturned or the main test is invalid; re-analysis or a new conclusion is required | R-table conflict on the primary outcome; design fatal (no control, contaminated groups, outcome measured with exposure, duplicated subjects) | must change the conclusion or re-analyse |
| `major` | The strength of the main conclusion falls but the direction may survive | uncorrected multiplicity when the claim rests on one comparison; clear power shortfall; missing randomisation/blinding; inconsistent variable definition; effect and interval point in different directions | re-analysis or a substantially weaker claim |
| `minor` | A local inconsistency, an incomplete report or a claim stronger than the evidence; the direction does not change | table sum, percentage base, exact p, units, missing registration number | fix the sentence or table |
| `suggestion` | The authors' practice is acceptable in the field; an alternative would improve it | a different valid model, a nicer figure, an additional sensitivity analysis | optional |

## Four defect classes

| Class | Meaning | Required evidence |
| --- | --- | --- |
| `error` | A number conflicts, a method is misapplied, or the text contradicts itself | an R-table status `inconsistent`, a V-table (variable-model) rule, or two verbatim locators that conflict |
| `insufficient` | The authors reported the element but omitted a parameter needed to judge it | the reported sentence plus the named missing parameter; `state: needs_review` |
| `norms` | The element is genuinely absent from the whole document | a verified absence block with `hits: 0` |
| `suggestion` | Acceptable practice that could be improved | a locator and a concrete alternative; never a demand |

## Combination matrix

| | `suggestion` severity | `minor` | `major` | `critical` |
| --- | --- | --- | --- | --- |
| `error` | rejected | allowed | allowed | allowed with critical gate |
| `insufficient` | rejected | allowed | allowed | rejected |
| `norms` | rejected | allowed | allowed | rejected |
| `suggestion` class | required | rejected | rejected | rejected |

Additional gates:

- `state: needs_review` may not exceed `major`. An unresolved item is never
  `critical`.
- `critical` requires `defect_class: error`, a non-empty `impact`, and at least
  one of: an R-table `inconsistent` on the primary outcome, or
  `design_fatal: true` with a non-empty `why_main_claim_fails`.
- `insufficient` with `recompute.status: indeterminate` must be
  `needs_review`. `error` with `indeterminate` is rejected.
- A `suggestion` finding is never counted as a defect in the headline; it is
  still locatable and revisable.

## Decision procedure

1. Name the defect in one sentence.
2. Ask: does the main conclusion survive unchanged? If no → `critical` only when
   one of the two critical conditions holds; otherwise `major`.
3. Ask: is the problem a wrong number/method (`error`), a missing parameter
   (`insufficient`), a whole-document omission (`norms`), or an optional
   improvement (`suggestion`)?
4. Check the matrix. If the pair is not allowed, change the class or the
   severity, not the evidence.
5. For `major` and above, run the counter-evidence search and set
   `counter_evidence_checked`.
6. Write `impact` as "which sentence or conclusion changes, and what happens if
   it is not fixed". For `critical`, this field is mandatory and specific.

## Calibration examples

- Abstract p = 0.048, only statistic t(58) = 2.21 → recomputed 0.031. The primary
  number conflicts → `error`, at least `major`; `critical` only if that number
  alone carries the main claim.
- Enrolled 120, excluded 10, lost 8, analysed 100 → 102 expected. A flow
  inconsistency with no effect on the primary estimate → `error`, `minor` or
  `major` depending on whether the primary n is the one contradicted.
- No sample-size calculation anywhere → `norms`, usually `major` when the study
  is underpowered for its own endpoint, `minor` when the design is descriptive.
- Median split with no source but an exploratory aim → `insufficient` or
  `suggestion`, not `error`.
- Randomisation missing in a cohort study → not applicable.
- Post-hoc power 0.31 → `insufficient`/`minor` at most.

## Deduplication

One defect, one finding. If the same defect appears in abstract, text and table,
the main location is `locator`, the others go to `also_at` with verbatim quotes.
Different defects are not merged to look thorough. Repeated suggestions are
merged; a suggestion is never split into several rows to raise the count.

## Language

`quote` and `revision` stay in the manuscript language. `basis` is written in
Chinese for this competition, citing the rule id and, where relevant, the
reporting guideline item. `impact` states the consequence in the same language
as the manuscript.
