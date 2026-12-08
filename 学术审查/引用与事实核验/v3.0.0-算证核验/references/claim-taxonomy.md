# Claim taxonomy, stance and strength

This file is the first ruler used by the adjudicator. A sentence is classified
before it is judged. The purpose is to stop the common false positive in which a
control description, a stated hypothesis or a cited view is reported as the
authors contradicting themselves.

## 1. The six stances

| Stance | What it is | Signal words (examples) | Allowed use in a finding |
| --- | --- | --- | --- |
| `author_claim` | The authors' own assertion, conclusion or interpretation | we show, we conclude, these results demonstrate, 本文认为, 由此可见 | can anchor any issue type |
| `result_report` | A statement of what was observed in the results section | was observed, occurred in, was 32%, 结果显示, 发生率为 | `fact_error`, `stats_inconsistency`, `evidence_gap`, `suggestion` |
| `cited_view` | A statement attributed to another source, with or without a citation marker | Smith et al. [3] reported, previous studies show, 已有研究指出 | `citation_overreach` only if the cited source is in the input; never `contradiction` |
| `hypothesis` | A prediction or research hypothesis stated before the result | we hypothesize, we predicted, 我们假设, 研究假设 | `evidence_gap` (untested), `linkage_break`; never `contradiction` |
| `stated_assumption` | A simplifying or modelling assumption, explicitly labelled | for simplicity, we assume, 为简化起见, 假定 | `reasoning_gap` if the assumption is load-bearing; never `contradiction` |
| `control_design` | A description of a control, comparator, sham or vehicle condition | control group received, sham-operated, 对照组给予, 阴性对照 | never `contradiction`; can support `method_design_gap` only when the design is inadequate |

### Discrimination order

1. Citation marker or reporting verb? -> `cited_view`.
2. Explicit hypothesis marker? -> `hypothesis`.
3. Explicit simplifying/assumption marker? -> `stated_assumption`.
4. Control/group description with an allocation or handling verb, in introduction
   or methods? -> `control_design`.
5. In the results section, an observation sentence? -> `result_report`.
6. Otherwise -> `author_claim`.

The order is deliberate. A results sentence such as "relapse occurred in 32% of
the intervention group and 40% of the control group" mentions a control group but
is a `result_report`, not a `control_design`. The classifier requires an
allocation/handling verb before assigning `control_design`.

### Traps from `examples/minimal`

- "The control group received vehicle only and was handled identically." is
  `control_design`. Reporting it as a contradiction with the intervention group is
  a false positive.
- "We hypothesized that the intervention would reduce relapse compared with
  control." is `hypothesis`. A hypothesis can be tested; it is not a result and
  cannot contradict one. If the results test it, the promise is delivered.
- "Smith et al. [3] reported that the intervention reduces relapse in adults." is
  `cited_view`. The authors are not claiming that finding as their own; a
  citation-support finding must check the cited source, not call the sentence an
  unsupported author claim.

## 2. Strength ladder

Use exactly one level per claim, taking the strongest marker present.

| Rank | Level | Chinese markers | English markers |
| --- | --- | --- | --- |
| 3 | `confirm` | 证明、证实、确立、确定 | prove, confirm, establish, demonstrate |
| 2 | `indicate` | 表明、显示、揭示 | indicate, show, reveal, find |
| 1 | `suggest` | 提示、支持、与…一致 | suggest, support, be consistent with |
| 0 | `may` | 可能、或许、也许 | may, might, could, perhaps |
| -1 | `none` | no strength marker | no strength marker |

A negative sentence can still contain a strength verb: "the survey cannot
establish temporal order" has `confirm` as a lexical marker but asserts the
absence of establishment. Do not compare strength without reading polarity.

## 3. Causal verbs

`causal: true` is set for 导致、引起、造成、促进、驱动、使得、决定、因为…所以 and
for cause, lead to, drive, promote, result in, induce. The flag is a prompt to
inspect the design, not a verdict. A randomised controlled design can support a
causal sentence; a cross-sectional survey cannot.

## 4. Extraction rules

- Work from the line-mapped text, never from memory.
- Split a sentence when it contains two independent claims with different
  evidence. The quote must still be verbatim from the located interval.
- Keep hedges and qualifiers inside the quote; do not shorten a quote in a way
  that changes its strength.
- A table cell is not a claim. Use a table locator only for a numeric check.
- Store `stance_signal` when a signal word was found; it makes the classification
  auditable.
