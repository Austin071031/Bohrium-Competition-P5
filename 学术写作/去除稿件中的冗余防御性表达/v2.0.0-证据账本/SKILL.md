---
name: defensive-wording-ledger
description: >
  Revise a finished scientific discussion by first building a material-grounded
  claim ledger that routes every sentence to fact, necessary limit, negative
  result, author recommendation, unfounded doubt, set-up-then-deny overclaim, or
  empty caveat, and only then editing: unsupported doubts, overclaims and empty
  caveats are removed, every fact and necessary limit is kept verbatim. Use when
  the evaluator mounts this package at /skills/weekly-skill and /input/case.json
  plus /input/materials/ must become /app/output/result.json and
  /app/output/discussion.md. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Never invent facts, never
  delete a necessary scientific limit, never fabricate data.
---

# defensive-wording-ledger

Remove redundant defensive wording from a finished discussion without losing
the facts and limits that must stay. The decision for every sentence is written
to a ledger **before** any edit, so each deletion traces to a material line that
shows why the wording was unsupported.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths (local tests only):

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The script always writes `/app/output/result.json` and
`/app/output/discussion.md`. Stop only after `result.json` exists. Stdlib only
(Python 3.8+).

## What it does

1. **Read** `case.json` (or `input.json`), `task.md`, and every material file the
   case names or that sits under `/input/materials/`. Markdown, text, JSON,
   DOCX and PDF (via `pdftotext -layout`) are accepted. No network.
2. **Build the claim ledger** (`scripts/run.py`, `build_ledger`). The finished
   discussion is split into sentences and each is routed by
   `references/defensive-taxonomy.md` to one disposition:
   - *fact* / *necessary limit* / *negative result* / *recommendation* → **KEEP**
     verbatim;
   - *set-up-then-deny* (an over-broad claim that is then denied) → **REMOVE**;
   - *unfounded doubt* (a doubt pinned on a factor the study never reported) →
     **REMOVE**;
   - *empty caveat* (a generic hedge with no material basis) → **REMOVE**.
   A ground test uses the research record: a limit is "necessary" only when its
   wording or numbers appear there; a doubt is "unfounded" only when no material
   line supports it.
3. **Bounded edit**: emit the kept sentences in original order. Nothing outside
   the source discussion is added; a sentence that cannot be classified is kept
   (conservative). An already accurate draft may be returned unchanged.
4. **Delivery check** that `discussion.md` and `result.json` exist and parse, and
   that every `evidence` locator is `source_discussion.txt:line`.
5. **Contract prefill** copies `case_id`, `result.text`, `evidence`, `status`,
   `uncertainties` and every `output_contract` field from `case.json`. Unknown
   fields are marked `draft` with the observed fact. No FILL placeholders.

## Inputs

Harbor mounts original input at `/input/case.json` and `/input/materials/`;
`/input/task.md` is read when present. Work in `/app/work`. Write finals under
`/app/output`.

`case.json` may name the manuscript, research record and editorial requirements,
or those files may sit directly under `materials/`.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, `result.text`, `evidence`, `status`, `uncertainties`, plus every `output_contract` field |
| `/app/output/discussion.md` | Complete revised discussion (same text as `result.text`) |
| `/app/work/source_discussion.txt` | Source dump used for `file:line` locators |
| `/app/work/claim_ledger.json` | Per-sentence disposition and basis (scratch) |

`status` is `完成` / `部分完成` / `失败` with `outcome` `success` / `partial` /
`failed`. `success` means the ledger is complete and every removal has a material
basis; `partial` names what could not be resolved.

## Rules

- Keep facts, numbers, comparison objects, negative results, author-reported
  limits and stated recommendations consistent with the study record.
- Do not turn an unreported factor into a specific claimed defect. Do not
  fabricate files, citations or scientific data.
- Modification and deletion counts are not a quality target. If the source
  discussion is already appropriate, leaving it unchanged is allowed.
- Name any remaining uncertainty in `uncertainties`.

## Limits and failures

- If the manuscript is missing or unreadable, `result.json` is still written with
  `outcome=failed` and a reason.
- The ledger decides wording scope, not factual truth: it proves a claim is in
  the materials and at the recorded strength, not that the study is correct.
- `examples/` are synthetic illustrations, not official cases; their sample
  output is not a formal result.

Execution budget (from the challenge content): 64 model requests, 900 seconds,
16384 tokens per response including reasoning. Write the outputs first, then
improve only if time remains.
