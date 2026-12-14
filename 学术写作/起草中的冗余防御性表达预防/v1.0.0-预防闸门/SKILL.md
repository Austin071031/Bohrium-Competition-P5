---
name: discussion-prevention-guard
description: >
  Prevent redundant defensive wording in a scientific discussion by auditing
  every claim unit against the research record after drafting, then repairing
  the three named failure modes in place: an unverified question turned into a
  stated defect, a caveat with no material support, and a claim strengthened
  past its evidence. Also runs standalone as /skills/weekly-skill/scripts/run.py
  --audit <discussion> on any existing draft. Use when Harbor mounts this
  package at /skills/weekly-skill and /input/case.json plus task.md require a
  discussion body and /app/output/result.json. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Never invent data.
---

# discussion-prevention-guard

A **prevention gate** for discussion drafts. Where a routing skill decides
status before writing, this skill writes, then proves the draft is clean: each
claim unit is checked against the record and any violation is repaired or the
draft is marked `partial`.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths (local tests only):

```bash
python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output

# Audit an existing discussion against the same materials; exit 1 if it fails.
python3 /skills/weekly-skill/scripts/run.py --audit /app/output/discussion.md \
  --input /input --output /app/output
```

The script always writes `/app/output/result.json` and an editable
`/app/output/discussion.md`, plus `/app/output/prevention_report.json`. Stop
only after `result.json` exists. Stdlib only (Python 3.8+).

## What it does

1. **Read** `case.json` (or `input.json`), `task.md`, and every material file.
2. **Draft** a discussion body by assembling claim units from the records and
   the outline (`scripts/run.py`).
3. **Audit** every claim unit against the record (`scripts/guard.py`). Four
   invariants are checked:
   - **F1 defect inflation** — an item that is a question (in the outline
     status, or a question form in the record) was written as a stated defect.
   - **F2 unsupported caveat** — a hedge phrase is in the draft but in no
     material line.
   - **F3 dropped boundary** — a design boundary or negative result in the
     outline has no counterpart in the draft.
   - **F4 strength inflation** — a hedged or conditional record claim was
     asserted without its condition.
4. **Repair** F1/F2/F4 in place (re-question, drop, restore hedge) and record
   each action; F3 is reported and the draft is marked `partial` because it
   needs a regeneration rather than an in-place edit.
5. **Contract prefill**: every `output_contract` field from the case file is
   copied into `result.json`; unknown fields are marked `draft`. No dummy
   placeholders.

`prevention_report.json` holds the findings, the repairs applied, and
`passed` (true only when no F1/F2/F4 survives and no F3 is outstanding).

## Inputs

Harbor mounts original input at `/input/case.json` and `/input/task.md`;
materials sit under `/input/materials/` (markdown, text, csv, json). Work in
`/app/work`. Write finals under `/app/output`.

`--audit PATH` reuses the same case and materials, so a draft can be checked
without regenerating it.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/discussion.md` | Editable discussion body; no attached source table |
| `/app/output/result.json` | `case_id`, `output_contract`, status, audit, evidence, uncertainty |
| `/app/output/prevention_report.json` | Findings, repairs, and `passed` |

`status` is `complete` when the audit passes and a requested word range is met,
otherwise `partial` / `failed` with the reason stated.

## Limits and failures

- If the case or materials cannot be read, `result.json` is still written with
  `outcome=failed` and a reason.
- The guard detects wording problems, not factual falsehoods: it proves a
  claim is in scope and at the recorded strength, not that it is true.
- `examples/` are synthetic illustrations, not official cases.

Execution budget (from the challenge content): 64 model requests, 900 seconds,
16384 tokens per response including reasoning. Write the outputs first.
