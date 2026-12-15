---
name: context-boundary-gate
description: >
  Adjudicate, for each candidate expression already marked by a deterministic
  script in a scientific Word manuscript, whether it is a real editing problem
  (应修改) or a functional academic expression that must be protected (应保留).
  Use when /input holds a case JSON (candidate_groups or candidate list) and a
  .docx with yellow highlights and comments. Runs
  python3 /skills/weekly-skill/scripts/gate.py and writes
  /app/output/result.json with case_id, result, evidence, status and
  uncertainties. Runs a fail-closed severe-misjudgment invariant check. Never
  rewrites the manuscript or adds candidates.
---

# context-boundary-gate

Downstream contextual-function adjudication and invariant boundary protection for
语境判别：AI 特征是否构成编辑问题.

This skill does **not** search for or rank candidates. The upstream deterministic script has
already fixed the candidate set (explicit list, `candidate_groups`, yellow highlights). For each
given candidate the skill reads the sentence plus its wider context (previous/next paragraph,
section comments), assigns one contextual function from a fixed boundary matrix, emits the
boundary that must not be lost, and runs a fail-closed invariant check before accepting any
`应修改`. A surface form trigger is never an automatic editing problem.

Install path: `/skills/weekly-skill`.

```bash
python3 /skills/weekly-skill/scripts/gate.py
```

Explicit paths:

```bash
python3 /skills/weekly-skill/scripts/gate.py \
  --input /input --work /app/work --output /app/output
```

Defaults are `/input`, `/app/work`, `/app/output`. Stdlib only (Python 3.8+). The script always
writes `/app/output/result.json` (honest `部分完成` / `无法判断` / `失败` when incomplete). Stop only
after that file exists.

## Run contract

| Path | Role |
| --- | --- |
| `/input/input.json` or `/input/case.json` | `case_id`, `material` path, `candidate_groups` or candidate list, optional `output_contract` |
| `/input/**/*.docx` | Word manuscript: body, tables, yellow highlights, native comments |
| `/app/work/verdict_trace.json` | Per-candidate role, verdict, rule and gate notes |
| `/app/output/result.json` | Required main file |

`/app/output/result.json` contains `case_id`, `result` (per-candidate `judgments`), `evidence`,
`status` (`成功` / `部分完成：…` / `无法判断：…` / `失败：…`), `uncertainties`, and every key of
`output_contract` from the case JSON. Each judgment carries: `candidate_id`, `expression_features`,
`anchor_text`, `verdict` (strictly `应修改` or `应保留`), `contextual_function`, `functional_role`,
`role_label`, `boundary_contract`, `evidence_quote`, `evidence_locator` (`word/document.xml#p<n>`),
`handling_direction`, `protected_content`, `revise_scope`, `context` (prev/current/next),
`comments`, `decision_basis`, `decision_rule`, `decision_source`, `anchor_verified`, `gate_notes`.

## Boundary matrix (contextual function -> verdict)

| Role (`functional_role`) | Verdict | What must be protected |
| --- | --- | --- |
| `empty_packaging` 句首空泛引导语（值得注意的是，/ 综上所述，） | 应修改 | 仅清理引导语本身；其后命题、数字、引证、限定全部保留 |
| `empty_emphasis` 无信息空泛评价（具有重要意义） | 应修改 | 保留被评价对象、事实与限定；只删/具体化评价 |
| `overextended_prescription` 观察性/相关性研究中的强处方 | 应修改 | 保留结果方向、数据范围与限定；仅把处方降为相称表述 |
| `definition_scope` 定义、适用条件、否定范围 | 应保留 | 定义对象、界定内容、适用/不适用条件 |
| `method_constraint` 方法步骤与操作顺序 | 应保留 | 步骤名称、顺序、操作对象与约束 |
| `evidence_boundary` 样本/设计/统计/外推边界 | 应保留 | 限定语不得删成强断言 |
| `measurement_support` 测量互证与比较基线 | 应保留 | 比较对象、基线与互证关系 |
| `logical_link` 因果/转折/让步衔接 | 应保留 | 论证链关系 |
| `navigation` 段内序数枚举（其一…其五 / 第一…第六） | 应保留 | 枚举项、顺序与实质内容；一组一个候选 |
| `plain_academic` 一般学术表述 | 应保留（保守默认） | 原句信息与限定 |

## Invariant gate (fail-closed)

- **INV-1** a candidate whose role matrix entry is `应保留` can never be accepted as `应修改`; an
  override proposing `应修改` is flipped back to `应保留`.
- **INV-2** `revise_scope` must stay inside the anchor span; a scope that is empty, broader than
  the anchor, or not equal to the lead-in is defaulted/narrowed to the `edit_scope` (e.g. only
  `值得注意的是，`).
- **INV-3** the remainder of a lead-in anchor after the lead-in text is added to `protected_content`.
- **INV-4** `handling_direction` must include an explicit preservation clause; a whole-document
  rewrite phrase (`改写全文` / `重写全文` / `整段重写`) is replaced with the bounded template.
- **INV-5** a `应保留` direction without an explicit `不删除`/`不改写`/`不得删` is normalised.

Unknown candidate ids in an override file are ignored and recorded in `uncertainties`; candidate
scope is never expanded. If the case JSON has no candidate list or `candidate_groups`, yellow
highlights become the candidate set; if neither exists the result is `无法判断`.

## Failure handling

| Situation | Behavior |
| --- | --- |
| Missing `.docx` | `status` `失败：missing Word manuscript`, exit code 1, `result.json` still written |
| Unparseable docx | parse error in `uncertainties`; no fabricated judgment |
| Candidate anchor not found | `anchor_verified=false`; conservative `应保留`; `status` `部分完成` |
| No candidates at all | `status` `无法判断` |
| Missing contract fields | gap listed in `uncertainties`; `status` `部分完成` |

## Example

`examples/synthetic/` is a synthetic example (not C01–C03, not P01). From the skill directory:

```bash
python3 scripts/selftest.py
```

Full matrix and invariants: `references/BOUNDARY_MATRIX.md`.
