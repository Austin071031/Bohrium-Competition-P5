---
name: defensive-wording-audit
description: >
  Audit a finished scientific discussion for redundant defensive wording after it
  is written, then repair each finding in place: drop an unfounded doubt, unwind a
  set-up-then-deny overclaim to its supported form, and delete an empty caveat,
  while proving every reported fact, negative result and stated limit survives.
  Reports a per-finding audit table with an invariant id and a material basis for
  each edit, and can also audit any existing draft standalone. Use when the
  evaluator mounts this package at /skills/weekly-skill and /input/case.json plus
  /input/materials/ must become /app/output/result.json and
  /app/output/discussion.md. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Never invent facts, never
  delete a necessary scientific limit, never fabricate data.
---

# defensive-wording-audit

A **quality gate** for a discussion that already exists. It reads the draft, runs
four invariants against the research record, repairs each violation in place, and
reports what it changed and why. The invariant id and the material basis of every
edit are recorded, so a reviewer can check each one.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Audit any existing draft against the same case materials:

```bash
python3 /skills/weekly-skill/scripts/run.py --audit /app/output/discussion.md --input /input --output /app/output
```

`--audit` exits `0` when the draft is clean, `1` when a violation is still
present, `2` when an input is missing. The script always writes
`/app/output/result.json`, `/app/output/discussion.md` and
`/app/output/audit_report.json`. Stdlib only (Python 3.8+).

## What it does

1. **Read** `case.json` (or `input.json`), `task.md`, and every material file the
   case names or that sits under `/input/materials/` (markdown, text, JSON, DOCX,
   PDF via `pdftotext -layout`). No network.
2. **Audit** each sentence of the draft against the record
   (`references/audit-invariants.md`). Four invariants:
   - **D1 unfounded doubt** — a doubt pinned on a factor the materials never
     report. Repair: drop the doubt sentence; the finding it hedged stands in its
     own sentence.
   - **D2 set-up-then-deny** — an over-broad claim followed by its denial.
     Repair: delete both halves; the supported finding stands alone.
   - **D3 empty caveat** — a generic caution with no material line behind it.
     Repair: delete it.
   - **D4 dropped boundary** — a limit or negative result in the record that the
     draft no longer states. Report only (needs a regeneration, not an edit) and
     mark the draft `partial`.
3. **Repair** D1–D3 in place; every action is appended to `audit_report.json`
   with the invariant, the locator and the basis.
4. **Delivery check** that `discussion.md` and `result.json` exist and parse, and
   that the body is a subsequence of the source draft (no invented sentences).
5. **Contract prefill** copies `case_id`, `result.text`, `evidence`, `status`,
   `uncertainties` and every `output_contract` field. Unknown fields are marked
   `draft` with the observed fact. No FILL placeholders.

## Inputs

Harbor mounts original input at `/input/case.json` and `/input/materials/`;
`/input/task.md` is read when present. Work in `/app/work`. Write finals under
`/app/output`.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, `result.text`, `evidence`, `status`, `uncertainties`, plus every `output_contract` field |
| `/app/output/discussion.md` | Repaired discussion (same text as `result.text`) |
| `/app/output/audit_report.json` | Per-finding invariant, locator, basis, repair action, and `passed` |
| `/app/work/source_discussion.txt` | Source dump used for `file:line` locators |

`status` is `完成` / `部分完成` / `失败` with `outcome` `success` / `partial` /
`failed`. `success` means D1–D3 are cleared and no D4 is outstanding.

## Rules

- Keep facts, numbers, comparison objects, negative results, author-reported
  limits and stated recommendations consistent with the study record.
- Do not turn an unreported factor into a specific claimed defect. Do not
  fabricate files, citations or scientific data.
- Deletion counts are not a quality target. An already clean draft passes with an
  empty finding list.
- Name any remaining uncertainty in `uncertainties`.

## Limits and failures

- If the draft is missing or unreadable, `result.json` is still written with
  `outcome=failed` and a reason.
- The audit checks wording scope, not factual truth: it proves an edit stayed in
  the materials, not that the study is correct.
- `examples/` are synthetic illustrations, not official cases; their sample
  output is not a formal result.

Execution budget (from the challenge content): 64 model requests, 900 seconds,
16384 tokens per response including reasoning. Write the outputs first, then
improve only if time remains.
