---
name: anchor-evidence-ledger
description: >
  Build a traceable candidate-anchor evidence ledger from a scientific Word
  manuscript before judging whether each script-flagged expression is an
  editing problem or a protected academic expression. Use when /input holds a
  case JSON (with candidate_groups or a candidate list) and a .docx with yellow
  highlights, native comments, tables, and candidate ids. Runs
  python3 /skills/weekly-skill/scripts/ledger.py and always writes
  /app/output/result.json with case_id, result, evidence, status, and
  uncertainties. Never rewrites the manuscript or extends the candidate list.
---

# anchor-evidence-ledger

Upstream anchor discovery and evidence truth ledger for 语境判别：AI 特征是否构成编辑问题.

This skill settles *what the manuscript actually says, where each candidate is, and which
sentence/paragraph is its verifiable context* before any binary verdict is accepted. A surface
pattern hit is recorded as an observation feature, never as an automatic 应修改.

Install path: `/skills/weekly-skill`.

```bash
python3 /skills/weekly-skill/scripts/ledger.py
```

Explicit paths:

```bash
python3 /skills/weekly-skill/scripts/ledger.py \
  --input /input --work /app/work --output /app/output
```

Defaults are `/input`, `/app/work`, `/app/output`. Stdlib only (Python 3.8+). The script always
writes `/app/output/result.json` (honest `部分完成` / `失败` when evidence or fields are incomplete).
Stop only after that file exists.

## Run contract

| Path | Role |
| --- | --- |
| `/input/input.json` or `/input/case.json` | `case_id`, `material` path, optional `candidate_groups` / candidate list, optional `output_contract` |
| `/input/**/*.docx` | Word manuscript: body paragraphs, tables, yellow highlights, native comments |
| `/input/task.md` | Task wording, when present |
| `/app/work/candidates.txt` | Paragraph dump; every locator is `candidates.txt:<line>` |
| `/app/work/evidence_ledger.json` | Full ledger (scratch + audit) |
| `/app/output/result.json` | Required main file |
| `/app/output/evidence_ledger.json` | Copy of the ledger delivered beside the result |

`/app/output/result.json` always contains `case_id`, `result` (per-candidate `judgments`),
`evidence`, `status` (`成功` / `部分完成` / `无法判断` / `失败`), `uncertainties`, and every key of
`output_contract` from the case JSON (unknown keys are filled after the five outer fields are
copied). Each judgment carries: `candidate_id`, `expression_features`, `verdict` (strictly
`应修改` or `应保留`), `contextual_function`, `evidence_quote`, `evidence_locator`,
`handling_direction`, plus `anchor_text`, `anchor_verified`, `protected_content`, `revise_scope`,
`decision_basis`, `decision_rule`, `decision_source`, `gate_notes`.

## Two-stage prepare/finalize

```bash
python3 /skills/weekly-skill/scripts/ledger.py --stage prepare \
  --input /input --work /app/work --output /app/output
# read /app/work/evidence_ledger.json and write /app/work/decisions.json
python3 /skills/weekly-skill/scripts/ledger.py --stage finalize \
  --input /input --work /app/work --output /app/output
```

`--stage all` (default) runs both. `--decisions PATH` overrides `/app/work/decisions.json`.
A decisions file is `{"decisions": [{"candidate_id": "...", "verdict": "应修改"|"应保留",
"contextual_function": "...", "handling_direction": "...", "revise_scope": "...",
"protected_content": [...]}]}` (object keyed by candidate id and bare list are also accepted).
Any candidate without a decision uses the deterministic baseline rule.

## Anchor discovery order

1. Explicit candidate list in the case JSON (`candidates`, `candidate_list`, `script_candidates`, `anchors`, `items`).
2. `candidate_groups`: one candidate id for all listed ordinal members in the same paragraph, one output row.
3. Candidate ids printed in Word text or comments (`C01-3`, `C03-12`, `P01-2`).
4. Remaining paragraphs with yellow highlight runs, numbered sequentially by document order.
5. If nothing is found, no candidate is invented; `status` becomes `无法判断` and the reason is in `uncertainties`.

Candidate scope is never expanded: ids in `decisions.json` that are not in the ledger are recorded in
`uncertainties` and ignored. The script never writes back to the `.docx`.

## Judgment rules

- **packaging lead-in** — sentence-initial empty packaging such as 值得注意的是，/ 综上所述，alone: `应修改`;
  only the lead-in is in `revise_scope`, the following proposition is protected.
- **empty emphasis** — bare 具有重要意义 / 至关重要 with no object, evidence or number: `应修改`.
- **protected functions** — formal definition (定义为/是指), scope or condition limits (仅适用于/条件下),
  negation/未完成 state (尚未/不能), method order (依次/第一步), evidence boundary (样本量有限/尚未达统计学显著),
  measurement cross-validation (相互印证), comparison baseline (与…相比), result interpretation with hedging:
  `应保留`. The gate flips any proposed `应修改` on these back to `应保留` (fail-closed).
- **enumeration navigation** — paragraph-internal ordinals (其一…其五, 第一…第六): `应保留`, one output per group.
- **over-extended prescription** — prescriptive action (必须全面推行/严格管控) in an observational or
  limited design context without experimental evidence: `应修改`, downgraded to a hedged statement.
- an expression that carries a protected cue (definition/condition/method boundary) is never revised, even
  if a connective or comparison word is also present.
- conservative default: a surface trigger alone is not an editing problem → `应保留`.

`expression_features` always notes: 形式触发不自动代表清单正式命中或应修改.

## Failure handling

| Situation | Behavior |
| --- | --- |
| No candidate in `decisions.json` | baseline rules used; reason recorded |
| Extra/unknown candidate id | ignored; recorded in `uncertainties`; `status` becomes `部分完成` |
| Anchor not found in Word | `anchor_verified=false`; conservative `应保留`; `status` becomes `部分完成` |
| Missing `.docx` | `status` `失败：missing Word manuscript`, exit code 1, `result.json` still written |
| Unreadable/corrupt docx | parse error recorded; `status` `失败` or `部分完成`, never fabricated |
| Missing fields | gap listed in `uncertainties`; `status` `部分完成` |

## Example

`examples/synthetic/` is a synthetic example (not C01–C03, not P01). From the skill directory:

```bash
python3 scripts/selftest.py
```

Rules detail: `references/ANCHOR_RULES.md`.
