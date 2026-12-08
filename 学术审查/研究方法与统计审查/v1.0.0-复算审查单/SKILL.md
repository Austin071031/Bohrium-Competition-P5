---
name: methods-stats-audit
description: Audit a full manuscript for research design, variable definitions, statistical methods, sample size and result reporting, with verbatim locators, arithmetic re-checks and revision text. Use when /input contains case.json and task.md plus a manuscript (PDF or text) and the task asks for a methods/statistics review. First command: python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work. Output: /app/output/result.json with per-finding locator, quote, defect class, state, severity, basis and revision, plus /app/output/audit_report.md.
---

# Methods and statistics audit

This skill produces a review sheet an author can answer item by item. Every
judgement points to a line, page or table cell; every "not reported" claim is
proved by a whole-document search; every recomputable number is rechecked by a
script. It does not write a literature review, a translation, a language polish
or a submission decision.

## One command

```bash
python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work
```

`prepare_case.py` is the mandatory first action. It reads `/input/case.json` and
`task.md`, extracts the manuscript, writes line maps, sections, numeric
candidates, requirements, a three-tier queue and a fact skeleton, then prints a
`NEXT ACTION:` line. It writes no finding and no verdict.

## Five steps

1. **Prepare.** Run the command above. Read `input_inventory.json`,
   `sections.json` and `queue.json`. Confirm or correct `design_type`; absence
   claims depend on it.
2. **Transcribe facts.** For queue items with numbers, copy the printed values
   and the verbatim sentence into `/app/work/stat_facts.json`. Never compute by
   hand and never borrow a missing value from a neighbouring paragraph.
3. **Recompute and prove absence.** Run
   `python3 /skills/weekly-skill/scripts/recompute.py --work /app/work`, then
   write `absence_claims.json` and run
   `python3 /skills/weekly-skill/scripts/verify_absence.py --work /app/work`.
   Keep only `verified: true` absence claims.
4. **Adjudicate.** Walk the queue in batches of eight and write
   `/app/work/findings/batch_NN.json`. Every queue item gets a finding or a
   `checked_clean` entry. Assign `facet`, `category`, `defect_class`, `state`,
   `severity`, `impact`, `basis`, `revision` and `recheck`. Run
   `python3 /skills/weekly-skill/scripts/check_evidence.py --work /app/work --strict`
   after each batch.
5. **Finalize.** Run
   `python3 /skills/weekly-skill/scripts/finalize_result.py --input /input --work /app/work --output /app/output`.
   It merges batches, passes the contract through, writes `result.json` and
   renders `audit_report.md`. Re-run it whenever a batch changes; it is
   deterministic.

## Inputs and outputs

| Path | Role |
| --- | --- |
| `/input/case.json` | case id, materials, `output_contract`, review facets |
| `/input/task.md` | the requirements that must each be answered |
| manuscript PDF/MD/TXT | the only source of quotes and numbers |
| `/app/work/*` | intermediates; safe to delete, rebuilt by prepare |
| `/app/output/result.json` | primary deliverable |
| `/app/output/audit_report.md` | rendering of the same data |

`result.json` keeps `case_id`, `status`, `requirements`, `findings`, `evidence`,
`coverage`, `changes`, `limits`, `output_contract` and every contract key at the
same level.

## Judgement rules

- One finding = one defect. The same defect at several places is one finding
  with `also_at`; different defects are not merged.
- `defect_class`: `error` (number/method conflict), `insufficient` (reported but
  a parameter is missing), `norms` (genuinely absent, proved by search),
  `suggestion` (acceptable practice that could improve).
- `severity` follows "does the conclusion change": `critical`, `major`, `minor`,
  `suggestion`. It is not assigned by defect type in bulk.
- `error` may be `minor`–`critical`; `insufficient` and `norms` are `minor` or
  `major`; `suggestion` class is only `suggestion` severity; `needs_review` is at
  most `major`.
- `critical` requires an `error` class, a non-empty `impact`, and an R-table
  conflict on the primary outcome or `design_fatal: true` with a stated reason.
- `recompute.status: inconsistent` is the only status that supports `error`.
  `indeterminate` supports `insufficient` + `needs_review`. `unspecified`
  supports `insufficient` or `suggestion`.
- A "not reported" sentence may only be written with an `absence` block whose
  `verified` is true and whose element applies to the design type.
- Before `major` or above, search the rest of the document for the missing step
  and set `counter_evidence_checked: true`.
- Every facet needs at least one `checked_clean` entry with a locator; a report
  with findings only is an incomplete walk.
- Post-hoc power never proves "sample too small". Rounding, unlabelled SD/SE and
  unit spelling are not errors.

## Failure handling

`prepare_case.py` records degradations instead of raising: no text layer, failed
PDF tools, missing headings, unsupported binary documents. A scanned PDF falls
back to page-level locators (`paper.pdf:p7`), and the gate checks the page range
rather than a line number. If material cannot support a judgement, write
`needs_review`; if no text can be read, write `status: failed`. Never invent a
DOI, page, software version, grant number or p value. A quote outside its
locator is fixed by correcting the locator, never by editing the number.

## Boundaries

- In scope: study design, variable definitions, statistical methods, sample size
  and power, result reporting, plus citation support, argument strength and
  normative omissions when they change a judgement.
- Out of scope: literature search and review, full translation, language
  polishing, ghost-writing a decision letter, submission decisions, and
  discipline-specific factual rulings that the manuscript does not contain.
- The output is a review sheet, not a score. It contains no self-rating and no
  comparison with another agent.
