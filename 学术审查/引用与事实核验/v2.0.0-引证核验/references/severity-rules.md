# Severity: three questions, four levels

Severity is not a feeling and not a synonym for "important". Every finding must
answer the same three questions in `severity_basis`, in this order.

## The three questions

1. **Does it affect the main conclusion?** Name the main conclusion and say
   whether the defect changes its direction, its truth or only its precision.
2. **Can it be fixed?** Choose one: change one sentence, add a stated analysis or
   evidence type, or cannot be remedied from the available data.
3. **Does it affect reproducibility?** Would another team obtain a different
   result or be unable to repeat the analysis without the missing item?

`severity_basis` must contain an explicit answer to all three. A bare level word
("major") is a hard failure at the gate.

## The four levels

| Level | Test | Typical cases | Not for |
| --- | --- | --- | --- |
| `critical` | Main conclusion fails or reverses; the core analysis promised in the research question is absent; abstract contradicts the body result | causal verb carrying a main conclusion from a cross-sectional design; core dose analysis promised and absent; abstract says "proved" while results are null | a wording preference; a missing secondary table; a norms omission |
| `major` | A key claim lacks evidence; same-口径 numbers disagree; a reasoning jump changes a secondary conclusion; citation does not support the sentence | main table N differs from methods N; cited source says the opposite; conclusion jumps from association to recommendation | a one-step strength inflation; a missing limitation that does not change the claim |
| `minor` | Strength exceeds evidence by one step; a qualifier is missing; a norm is absent but the science is unaffected | "suggests" in results becomes "shows" in discussion; no data-availability statement | a reversed direction; a core missing analysis |
| `suggestion` | Readability, structure, ordering, or an optional robustness check | move a limitation earlier; add a sensitivity analysis that does not change the claim | anything that changes truth, direction or reproducibility |

## Allowed combinations

- `issue_type: suggestion` -> severity `suggestion` only.
- `issue_type: norms_issue` -> `minor` or `major`.
- `issue_type: contradiction` -> `major` or `critical`; both anchors must be
  `author_claim`, with `counter_stance: author_claim`.
- `issue_type: causality_confusion` -> `major` or `critical`. A causal verb in a
  limitations sentence is not a defect.
- `issue_type: linkage_break` -> `minor` to `critical`, depending on whether the
  undelivered promise is the core analysis.
- `issue_type: source_status` -> `minor` (preprint or correction) to `major`
  (retracted source carrying a main claim). A retracted source never supports
  `critical`, because the claim may still be true.
- `issue_type: orphan_citation`, `citation_ambiguity` -> `minor`. A dangling
  marker is a traceability defect, not a truth defect.
- `severity: critical` cannot be used for `evidence_gap`, `norms_issue` or
  `suggestion`. A core result can be missing, but that is usually a
  `linkage_break` or a `method_design_gap` with a named main conclusion.
- A citation verdict does not set severity by itself: `partially_supported` can
  be `minor` to `major`; only a direction reversal against the main result reaches
  `critical`.

## Anti-pattern: everything is "medium"

The former failure mode is to label every item "medium" so the author cannot
prioritise. This skill forbids a batch in which every finding has the same
severity unless the evidence genuinely makes them equivalent; the gate checks the
three-question text, not the distribution. If two items feel equal, compare their
answers to question 1: only one can change the main conclusion.

## Worked example

Finding: a cross-sectional survey says the intervention "drives" the difference.

- Main conclusion affected? Yes, the causal claim is the discussion's headline.
- Fixable? Change one sentence to an association, or add a longitudinal design.
- Reproducibility affected? No, the data are reported.

Answer: `major` if the causal sentence is an interpretation; `critical` if the
abstract or the policy recommendation depends on it. The same sentence cannot be
both. Record which one in `basis`.
