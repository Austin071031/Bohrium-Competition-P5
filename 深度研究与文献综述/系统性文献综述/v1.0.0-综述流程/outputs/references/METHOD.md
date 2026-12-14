# Method: the systematic-review chain

The skill implements the five links the task names, each landing as a field in
`result.json`.

## 1. Question -> concepts -> search expression

`protocol.build_review_protocol` splits the review question into concept blocks
(population / intervention / outcome / study design / limits). Every stated
question token is placed in a block and expanded through a small thesaurus, so
the expression cannot deteriorate into one flat keyword string. Three
expressions are written (`Q1` broad, `Q2` title-only, `Q3` abstract/full-text
supplement); each records database, field tags, boolean logic, the time and
language limits, and its intent.

On a fixed local corpus the "database" is the local file set; that is written
honestly. The design (blocks, boolean structure, limits) is what transfers to a
live database.

## 2. Eligibility criteria

`eligibility_criteria` gives clause-level inclusion (`I1`..`I4`) and exclusion
(`E1`..`E3`) rules, each with the test it encodes, plus a `priority_order` and a
`conflict_handling` rule. Clauses are decidable, not prose: a record that meets
both an inclusion and an exclusion clause is resolved by priority order and
flagged `clause_conflict`.

## 3. Two-round screening

Round 1 screens bibliographic records (title/abstract); round 2 screens the
survivors against the full text. Every record carries decision, clause id,
reason, screener and a basis locator, so the inclusion set is recomputable.
PRISMA-style counts are emitted. A second independent screener pass records an
agreement rate and marks its disagreements.

## 4. Quality appraisal

`SLR-MQ` is a 5-domain checklist (question clarity, data traceability,
method reproducibility, result completeness, limitation/bias discussion). A
domain is judged from the distinct cues the source's own text supports, with a
verbatim basis and locator. The overall level (high/moderate/low) states how the
study may be used in the conclusions.

## 5. Review process -> located synthesis

Evidence is extracted as sentence-grained passages with page+line locators, then
adjudicated (agent judgement plus a deterministic breadth pass), then gated
fail-closed. Conflicts are paired only when they answer the same proposition in
opposite directions. Gaps rest on an observable basis: a material-stated gap, an
empty retrieval, a single-source claim, or a screening exclusion.

## Reproducibility

The pipeline is deterministic: no clock dependence, no network, two runs agree
outside `generated_at`. `quality_metrics.screening_consistency` reports the
re-run agreement; a second person can recompute the inclusion set from
`screening.records` and every claim's support from `evidence_matrix`.
