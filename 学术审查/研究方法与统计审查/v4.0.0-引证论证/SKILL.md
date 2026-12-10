---
name: methods-stats-audit
description: "Audit a full manuscript for research design, variable definitions, statistical methods, sample size and result reporting, with verbatim locators, deterministic arithmetic re-checks and executable revisions. Use when /input contains case.json and task.md plus a manuscript (PDF or text) and the task asks for a methods, statistics, sample-size or reporting review. First command: python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work. Output: /app/output/result.json with per-finding locator, quote, defect class, state, severity, basis, revision and recompute block, plus /app/output/audit_report.md."
---

# Methods and statistics audit

This skill turns a manuscript into a review sheet an author can answer item by
item. Every judgement points to a line, page or table cell. Every recomputable
number has already been recomputed by a script before the model looks at it, and
every "not reported" claim is backed by a whole-document search.

It does not write a literature review, a translation, a language polish, a
submission decision, or any discipline-specific factual ruling the manuscript
does not contain.

## One command

```bash
python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work
python3 /skills/weekly-skill/scripts/draft_batches.py --work /app/work
```

`prepare_case.py` is the mandatory first action. It reads `/input/case.json` and
`task.md`, extracts the manuscript, builds line and page maps, detects sections
and tables, cuts the text into claims with verbatim quotes, recomputes every
reported statistic it can (S1–S10), scans the whole document for the fifteen
absence elements (A1–A15), pairs the same named quantity reported with different
values across sections (`numeric_conflicts.json`), reconciles the analysed n
across flow, abstract and tables, runs the inference-consistency checks C1–C4
(significance word vs p, CI direction vs p, causal verb vs design, uncorrected
pairwise tests), resolves citation integrity and argument strength (CIT-04/05,
ARG-01/03) in `citation_argument.json`, computes model diagnostics (STA-15
events-per-variable, VAR-09 cut-point provenance) in `model_diagnostics.json`,
turns `task.md` into numbered requirements, and builds a layered queue whose
first tier is capped at 40 items. It writes no finding and no verdict,
and it prints a `NEXT ACTION:` line.

Doing the arithmetic and the cross-section pairing here rather than during
adjudication is deliberate: the model should spend its budget judging, not
computing t distributions or remember-checking whether 21% in the abstract matches
21% in Table 2.

## Four steps

1. **Prepare.** Run the command above. Read the printed summary and
   `input_inventory.json`. Check `degraded`, `text_completeness.truncated`,
   `design_type` and `section_confidence`. Correct `design_type` if the evidence
   in `design_evidence` points elsewhere — every absence claim depends on it.
2. **Adjudicate.** `draft_batches.py` has already written one candidate per
   mechanically determined item and one `checked_clean` for the rest into
   `/app/work/findings_draft/`. Your job is to judge the draft, not to recompute
   it: for each candidate confirm the defect class and severity, fix a wrong
   quote or locator, and turn any item the draft marked clean into a finding when
   the prose shows a defect the machines cannot see (an unsupported causal claim,
   a compatibility of design and question, an interpretive overreach). Copy the
   edited batches to `/app/work/findings/`.

   Walk the **tier-1 items only**. Tier 1 is the guaranteed walk
   (`tier1_ids` in `queue.json`, at most 40 items). Tier 2 and 3 are depth beyond
   the brief: adjudicate them only when tier 1 is complete and budget remains,
   because `status: success` and every facet are already satisfied by tier 1
   alone. A batch may not skip an item. Before `recompute` blocks, read them in
   `stat_checks.json` and carry the block into the finding unchanged. For a
   `conflict` item read `numeric_conflicts.json`; for an `inference` item read
   `inference_checks.json`; for a `citarg` item read `citation_argument.json`;
   for a `diag` item read `model_diagnostics.json`; for an `n_reconcile` item read
   the `n_reconciliation` block. In each case copy the machine values into the
   finding and add the rule from `rule-registry.md` (STA-13/14, REP-11/12).
3. **Gate.** After every batch:

   ```bash
   python3 /skills/weekly-skill/scripts/check_evidence.py --work /app/work --strict
   ```

   It exits 1 on a missing field, an unverified quote, an unparsable locator, a
   defect class that contradicts its recompute status, an unproved absence, an
   unexecutable revision, an unknown rule, or a severity above its registry cap.
   Fix only the field it names. If the same item fails twice, downgrade it to
   `needs_review` and record it in `uncertainties`.
4. **Finalize.** After each passing batch, and again when time is short:

   ```bash
   python3 /skills/weekly-skill/scripts/finalize_result.py --input /input --work /app/work --output /app/output
   ```

   It merges batches, maps the case's `output_contract` names, writes
   `result.json` and renders `audit_report.md` from the same data. Repeated runs
   on the same work directory are byte-identical. It always writes a complete
   `result.json`, even with zero batches.

## Inputs and outputs

| Path | Role |
| --- | --- |
| `/input/case.json` | case id, materials, `output_contract`, optional review facets |
| `/input/task.md` | requirements that must each receive a state |
| manuscript PDF/MD/TXT | the only source of quotes and numbers |
| `/app/work/queue.json` | layered queue, tier 1 first, 40-item cap |
| `/app/work/stat_checks.json` | S1–S10 arithmetic results, computed by S4-consistent code |
| `/app/work/absence_scan.json` | A1–A15 scan with state, hits and terms |
| `/app/work/numeric_conflicts.json` | same named quantity with two values across sections |
| `/app/work/inference_checks.json` | C1–C4 inference checks and the n-reconciliation groups |
| `/app/work/findings/batch_NN.json` | one adjudication batch |
| `/app/output/result.json` | primary deliverable |
| `/app/output/audit_report.md` | row-per-finding rendering |

`result.json` always keeps `case_id`, `status`, `requirements`, `findings`,
`evidence`, `coverage`, `changes`, `limits`, `output_contract`, and every key
named by the input contract at the same level.

## Judgement rules

- One finding is one defect. The same defect at several places is one finding
  with `also_at`; different defects are never merged.
- `defect_class` separates what the challenge says must be separated:
  `error` (the manuscript contradicts itself or misapplies a method, with a
  determinate right answer), `insufficient` (reported but a parameter is
  missing), `norms` (genuinely absent, proved by search), `suggestion`
  (acceptable practice that could improve).
- `severity` follows "does the main conclusion change", not the defect class and
  not the reading of the paragraph.
- `recompute.status: inconsistent` is the only status that supports `error`.
  `indeterminate` supports `insufficient` plus `needs_review`. `unspecified`
  supports `insufficient` or `suggestion`. A `consistent` result is never a
  finding.
- A "not reported" sentence requires an `absence` block with `verified: true`,
  `hits: 0`, and an element that is applicable to this `design_type`.
- Before `major` or above, search the discussion, limitations, footnotes and the
  next sentence for the missing step, and set `counter_evidence_checked: true`
  only after that search.
- Post-hoc power never proves "the sample was too small". Rounding differences
  inside tolerance, unlabelled error bars and unit spelling variants are not
  errors.
- A cross-section conflict (REP-11) is an `error` only when both values carry the
  same named quantity; the scanner already refuses pairs that share no content
  term. Use `also_at` for the second locator. An n conflict (REP-12) is `error`
  when no flow explains the difference, `insufficient` when a flow exists but does
  not reconcile.
- STA-13/STA-14 are `error` when the direction word and the number disagree at the
  stated alpha; record `assumed_alpha` and use `needs_review` when the manuscript
  states a non-standard level.
- Every facet needs at least one `checked_clean` entry with a locator. A report
  with findings only reads as an incomplete walk.

## Severity in one line

`impact` answers three questions: does it change the main conclusion; can it be
fixed by one sentence, by evidence the authors plausibly have, or not at all; does
it block reproduction. Then `critical`, `major`, `minor` or `suggestion`.
`references/severity-rules.md` carries calibration examples.

## Revision in one line

`revision` must be executable: quote the replacement sentence, name the evidence
to add after 补 (for example 补充分层剂量数据与剂量效应检验), or state a strength
replacement (`proves` → `suggests`, 证明 → 提示). "Strengthen the discussion" is
rejected by the gate.

## Failure handling

`prepare_case.py` records degradations instead of raising: no text layer, failed
PDF tools, missing headings, unsupported binary documents. A scanned PDF falls
back to page-level locators (`paper.pdf:p7`) and the gate checks the page range
instead of a line number. If the material cannot support a judgement, write
`needs_review` and name what would resolve it. If no text can be read, write
`status: failed`. Never invent a DOI, page, software version, grant number or p
value. A quote outside its locator is fixed by correcting the locator, never by
editing the quote.

See `references/failure-modes.md` for the full handling table.

## Boundaries

In scope: study design, variable definitions, statistical methods, sample size and
power, result reporting; plus citation support, argument strength and normative
omissions where they change a judgement.

Out of scope: literature search and review, full translation, language polishing,
ghost-writing a decision letter, submission strategy, plagiarism screening,
reference formatting, and reanalysis from raw data.

The output is a review sheet, not a score. It contains no self-rating and no
comparison with another agent.
