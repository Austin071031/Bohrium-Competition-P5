# Severity and defect class

Two axes, assigned separately. `defect_class` says what kind of statement this is.
`severity` says how much it changes the paper. They are not the same axis: a
numerical conflict can be trivial, and a missing statement can be serious.

## Defect class

| Class | Means | Evidence needed |
| --- | --- | --- |
| `error` | The manuscript contradicts itself or misapplies a method. There is a determinate right answer. | A `recompute` block with `status: inconsistent`, or two verbatim quotes that cannot both be true, or a method/data-structure mismatch whose rule is in the registry. |
| `insufficient` | The authors report the thing but not enough to judge it. | The reporting locator plus the named missing parameter. |
| `norms` | The element is genuinely absent from the whole document. | An `absence` block with `verified: true`, `hits: 0`, and an element that applies to this `design_type`. |
| `suggestion` | The authors' practice is acceptable; this would improve it. | A locator and a concrete improvement. Never used to smuggle in an error. |

The distinction between `insufficient` and `norms` is the one the challenge names
explicitly. "The authors did not report a sample-size calculation" is `norms` and
needs a whole-document search. "The authors report a sample-size calculation but
do not state the assumed effect size" is `insufficient` and needs the locator of
the calculation. Writing the second as the first is the most common way to lose
correctness.

## Severity

Ask three questions in order, and record all three in `impact`.

1. Does it change the main conclusion, or only a secondary or descriptive claim?
2. Can it be fixed by rewriting one sentence, by adding evidence the authors could
   plausibly have, or not at all without new data?
3. Does it prevent another reader from reproducing the analysis?

| Severity | Use when |
| --- | --- |
| `critical` | The main conclusion does not survive. The primary comparison has no control; the groups are defined by the outcome; the same participants are counted twice in the primary test; the primary p value cannot be reproduced and the direction or significance of the result changes. |
| `major` | The claim survives but its strength is overstated. Uncorrected multiplicity supporting the main claim; an underpowered primary comparison; no randomisation or blinding for a subjective outcome; a variable defined two ways; a main effect whose interval contradicts its p. |
| `minor` | Local inconsistency, incomplete reporting, wording stronger than the evidence, a table total that is off. Does not move the conclusion. |
| `suggestion` | Optional improvement the authors may reasonably decline. |

Severity is not assigned by defect class in bulk. A cohort of `norms` findings is
not automatically all `major`, and a batch of `error` findings is not
automatically all `critical`.

## Combination gate

Enforced by `check_evidence.py`:

- `suggestion` class may only carry `suggestion` severity.
- `norms` may carry `minor` or `major`.
- `insufficient` may carry `minor` or `major`.
- `error` may carry anything from `minor` to `critical`.
- `needs_review` may not be `critical`.
- `critical` requires `defect_class: error` and a non-empty `impact`.
- A `rule_id` may not exceed its cap in `rule-registry.md`.

## Calibration examples

| Situation | Class | Severity | Why |
| --- | --- | --- | --- |
| Abstract says relapse fell 3.2 points, table shows 17 points | `error` | `major` | the headline number is wrong, but the direction and significance survive |
| `t(48)=2.60` reported with `p=0.048`; recomputation gives 0.012 | `error` | `major` | the p is not reproducible; significance at 0.05 survives in this case, so not critical |
| `t(48)=2.60` reported as `p=0.048` and the paper's only claim is `p<0.05` | `error` | `critical` | the sole basis of the claim is unreproducible |
| Three groups tested by three pairwise t-tests, main claim rests on the smallest p | `error` | `major` | the corrected p may not survive |
| Sample-size calculation reported with alpha and power but no effect size | `insufficient` | `major` | cannot check the calculation |
| No sample-size calculation anywhere in the document | `norms` | `major` | absence proved by search; changes how the precision is read |
| Registration number absent in a trial report | `norms` | `minor` | does not change the result |
| Error bars not labelled SD or SE | `insufficient` | `minor` | a reader cannot reconstruct the interval |
| `p = 0.000` printed | `error` | `minor` | format defect with a determinate fix |
| Median split used and reported as a clinical threshold | `error` | `major` | the grouping is data-driven but presented as a cut-point |
| Median split used and the continuous analysis is also reported | `suggestion` | `suggestion` | acceptable practice, could be clearer |
| Post-hoc power of 0.31 used to claim the study was underpowered | `insufficient` | `major` | the observed effect is biased; the claim does not follow |
| Single-centre cohort generalised to "all adults with psychosis" | `error` | `minor` | a wording fix; the estimate is unchanged |

## Impact, basis, revision, recheck

Each finding carries four text fields with distinct jobs.

- `impact` answers the three severity questions in one line, in the form
  `主结论受影响=是/否；可修正=改一句/补证据/无法补救；影响复现=是/否`.
- `basis` says why this is a defect: the rule number, the recompute status, the
  absence element, or the two quotes that conflict.
- `revision` must be executable. Either quote the replacement sentence, or name
  the evidence to add (for example `补充分层剂量数据与剂量效应检验`), or state the
  strength replacement (`proves` to `suggests`, `证明` to `提示`). "Strengthen the
  discussion" is rejected.
- `recheck` tells the next reader which file, which line and which command to
  open, and which number to compare.
