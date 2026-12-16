---
name: anchor-context-ledger
description: >
  Build a traceable candidate-anchor context ledger from a scientific Word
  manuscript, then judge each script-flagged expression as 应修改 or 应保留.
  Reads /input case JSON plus .docx highlights, tables, native comments and
  candidate_groups; tracks outline headings and a paragraph context window;
  honors author edit scope and locked paragraphs; fails closed on protected
  definitions, scope limits, negation, methods, ethics, theory, research
  design and evidence boundaries. Runs python3 /skills/weekly-skill/scripts/ledger.py
  and always writes /app/output/result.json with case_id, result, evidence,
  status and uncertainties plus every output_contract key. Never rewrites the
  manuscript or extends the candidate list.
---

# anchor-context-ledger

Upstream anchor discovery, context window and evidence truth ledger for
语境判别：AI 特征是否构成编辑问题 (`ai-53cb5f80`).

This skill settles *what the manuscript actually says, where each candidate is, which
sentence/paragraph/window is its verifiable context, and whether the candidate carries a
protected academic function or author lock* before any binary verdict is accepted. A surface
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

Optional configuration (flags or the same fields in the case JSON):

| Flag | Case JSON key | Meaning |
| --- | --- | --- |
| `--genre` | `genre` / `discipline` | Genre hint, e.g. `医学综述` / `生态学论文` / `社会学项目论证`; recorded, never used to add candidates |
| `--author-scope` | `author_scope` / `edit_scope` | Author edit scope or lock requirement; only the candidate/paragraph it names is marked read-only |
| `--context-note` | `context_note` / `terminology_note` | Case-specific terminology or research-design note; used only in overreach evidence checks |

Defaults are `/input`, `/app/work`, `/app/output`. Stdlib only (Python 3.8+). The script always
writes `/app/output/result.json` (honest `部分完成` / `无法判断` / `失败` when evidence or fields
are incomplete). Stop only after that file exists.

## Run contract

| Path | Role |
| --- | --- |
| `/input/input.json` or `/input/case.json` | `case_id`, `material` path, optional `candidate_groups`, optional `output_contract`, optional `genre` / `author_scope` / `context_note` |
| `/input/**/*.docx` | Word manuscript: body paragraphs, tables, yellow highlights, native comments, optional author scope note |
| `/input/task.md` | Task wording, when present |
| `/app/work/candidates.txt` | Paragraph dump; every locator is `candidates.txt:<line>` |
| `/app/work/evidence_ledger.json` | Full ledger (scratch + audit) |
| `/app/output/result.json` | Required main file |
| `/app/output/evidence_ledger.json` | Copy of the ledger delivered beside the result |
| `/app/output/run_record.json` | Reproducibility record: version, input hashes, config, outcome, status reason, uncertainties |

`/app/output/result.json` always contains `case_id`, `result` (per-candidate `judgments`),
`evidence`, `status` (`成功` / `部分完成` / `无法判断` / `失败`), `uncertainties`, and every key of
`output_contract` from the case JSON (unknown keys are filled after the five outer fields are
copied). Each judgment carries: `candidate_id`, `expression_features`, `verdict` (strictly
`应修改` or `应保留`), `contextual_function`, `evidence_quote`, `evidence_locator`,
`handling_direction`, plus `anchor_text`, `anchor_verified`, `protected_content`,
`protected_content_notes`, `revise_scope`, `task_role`, `decision_basis`, `decision_rule`,
`decision_source`, `context_quote`, `anchor_sentence`, `section_context`, `context_window`,
`comments`, `gate_notes`.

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
3. Candidate ids printed in highlighted Word text or native comments (`C01-3`, `C03-12`, `P01-2`).
   An id that appears only in an unhighlighted author-scope note refers to another paragraph and
   is never used as that candidate's anchor; an unhighlighted note is read as a scope/lock note.
4. Remaining paragraphs with yellow highlight runs, numbered sequentially by document order.
5. If nothing is found, no candidate is invented; `status` becomes `无法判断` and the reason is in `uncertainties`.

Candidate scope is never expanded: ids in `decisions.json` that are not in the ledger are recorded in
`uncertainties` and ignored. The script never writes back to the `.docx`.

## Context resolution

For every candidate the ledger records:

- `context_quote`: previous, current and next paragraph text.
- `context_window`: up to 5 paragraphs (two before and two after) with highlight flags.
- `section_context`: the latest outline heading or short structural label before the candidate.
- `anchor_sentence`: the sentence covering the anchor, used for sentence-level protected-cue checks.
- `author_scope` (CLI/case field) and `word_scope_notes` (scope/lock sentences in the Word body).
  A candidate is `scope_locked=true` when the author scope names its id, its anchor/paragraph text,
  or `第 N 段`, or when a Word scope note carries its id or paragraph number. Locked candidates
  are always `应保留` (`scope_locked_keep`) and the gate blocks any proposed `应修改`.

## Judgment rules

- **packaging lead-in** — sentence-initial empty packaging such as 值得注意的是，/ 综上所述，/ 首先，
  alone (or without a protected proposition after it): `应修改`; only the lead-in is in
  `revise_scope`, the following proposition is protected. If the lead-in restates a protected
  proposition (definition, scope, methods, ethics, theory, research design), the candidate is
  `应保留` instead so deletion cannot weaken that function.
- **empty emphasis** — bare 具有重要意义 / 至关重要 / slogan-style value packaging with no object,
  evidence or number: `应修改`.
- **protected functions** — formal definition (定义为/是指), scope or condition limits
  (仅适用于/条件下/不推荐/禁忌证), negation/未完成 state (尚未/不能/未达到), method order
  (依次/第一步/采用…设计), ethics boundary (伦理审查/知情同意/匿名化), theory framework
  (理论框架/分析概念), research design (研究命题/抽样/编码/饱和), evidence boundary
  (样本量有限/尚未达统计学显著/置信区间), measurement cross-validation (相互印证),
  comparison baseline (与…相比), result interpretation with hedging: `应保留`.
  The gate flips any proposed `应修改` on these back to `应保留` (fail-closed).
- **enumeration navigation** — paragraph-internal ordinals (其一…其五, 第一…第六, 首先，…): `应保留`,
  one output per group; the gate also blocks revising a grouped enumeration.
- **over-extended prescription / causality** — prescriptive action (必须全面推行/严格管控) or causal
  claim (直接导致/必然导致) in an observational, correlational or limited design context without
  experimental support: `应修改`, downgraded to a hedged statement. The same wording already hedged
  nearby is `应保留`.
- A candidate that carries a protected cue (definition/condition/method/ethics/theory/design/evidence)
  is never revised, even if a connective or comparison word is also present.
- conservative default: a surface trigger alone is not an editing problem → `应保留`.

`expression_features` always notes: 形式触发不自动代表清单正式命中或应修改.

## Failure handling

| Situation | Behavior |
| --- | --- |
| No decision in `decisions.json` | baseline rules used; reason recorded |
| Extra/unknown candidate id | ignored; recorded in `uncertainties`; `status` becomes `部分完成` |
| Anchor not found in Word | `anchor_verified=false`; conservative `应保留`; `status` becomes `部分完成` |
| Missing `.docx` | `status` `失败：missing Word manuscript`, exit code 1, `result.json` still written |
| Unreadable/corrupt docx | parse error recorded; `status` `失败` or `部分完成`, never fabricated |
| Missing fields | gap listed in `uncertainties`; `status` `部分完成` |
| Agent keeps a baseline-revise candidate | rule label becomes `agent_conservative_keep`; no false revise claim |

## Example

`examples/synthetic/` is a synthetic example (not C01–C03, not P01). From the skill directory:

```bash
python3 scripts/selftest.py
```

Rules detail: `references/ANCHOR_RULES.md`.
