---
name: discussion-claim-ledger
description: >
  Draft an editable scientific discussion from research records and a
  source-tagged outline by first building a claim ledger that routes every
  outline item to established fact, design boundary, negative result,
  unverified question, or future recommendation. Use when Harbor mounts this
  package at /skills/weekly-skill and /input/case.json plus task.md require a
  discussion body and /app/output/result.json. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Never turn an unverified
  outline item into a stated defect, never add a caveat that is not in the
  materials, and never invent data.
---

# discussion-claim-ledger

Prevent redundant defensive wording at drafting time by deciding each
sentence's epistemic status **before** writing it. The route is recorded in a
ledger, so every sentence in the draft can be traced to a material line and a
routing rule.

Install path: `/skills/weekly-skill`. One command, no flags required on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths (local tests only):

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

The script always writes `/app/output/result.json` and an editable
`/app/output/discussion.md`. Stop only after `result.json` exists. Stdlib only
(Python 3.8+).

## What it does

1. **Read** `case.json` (or `input.json`), `task.md`, and every material file
   named by the case or found under `/input/materials`. No web access.
2. **Build a claim ledger** (`scripts/ledger.py`). Every outline item gets a
   status, a routing rule, and — when the wording comes from a material — a
   `file:line` locator:
   - *established fact* / 研究事实 → asserted directly;
   - *design boundary* / 设计边界/真实限制 → kept as a stated scope limit;
   - *negative result* / 阴性结果 → kept as a reported negative finding;
   - *unverified question* / 待核实 → written as an open question, explicitly
     **not** as a defect of the study;
   - *future recommendation* / 建议 → written as future work.
   An item with no declared status is a fact only when the same wording appears
   in the research record; otherwise it is unverified.
3. **Draft** the discussion from the ledger. Facts are assertive; unverified
   items are questions; nothing outside the materials is added. Guards reject
   unsupported caveats and defect-inflation (see `references/hedge-and-boundary.md`).
4. **Delivery check**: the body must not append a source or self-assessment
   table, and a requested word range is reported when given.
5. **Contract prefill**: every `output_contract` field from the case file is
   copied into `result.json`; unknown fields are marked `draft` with the
   observed fact. No dummy placeholders.

## Inputs

Harbor mounts original input at `/input/case.json` and `/input/task.md`;
materials sit under `/input/materials/` (markdown, text, csv, json). Work in
`/app/work`. Write finals under `/app/output`.

A case may declare the outline inline (`outline` as a list of strings or
objects) or ship it as a material file with `- [status] text` lines. Both are
supported. See `references/routing-rules.md` for the status vocabulary.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/discussion.md` | Editable discussion body; no attached source table |
| `/app/output/result.json` | `case_id`, `output_contract`, status, ledger, evidence, uncertainty |
| `/app/work/claim_ledger.json` | The routing decision for every outline item (scratch) |

`status` is `complete` when a full discussion was drafted within any requested
range, otherwise `partial` / `failed` with the reason stated. Limits are named;
scientific data is never fabricated.

## Limits and failures

- If the case or materials cannot be read, `result.json` is still written with
  `outcome=failed` and a reason; already-read material still produces a draft.
- The skill does not judge whether a claimed fact is true; it only keeps the
  draft inside what the materials state.
- `examples/` are synthetic illustrations, not official cases, and their sample
  output is not a formal result.

Execution budget (from the challenge content): 64 model requests, 900 seconds,
16384 tokens per response including reasoning. Write the outputs first.
