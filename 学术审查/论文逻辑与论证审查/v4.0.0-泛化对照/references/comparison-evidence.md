# Comparison evidence (增益可验证性)

The task scores 使用增益 (25) and part of 创新增益 (15) on whether the skill
*provably* improves on a base agent under the same conditions. A self-report is
not evidence. This skill therefore produces a machine-readable comparison from
two real review runs on byte-identical inputs.

## What is compared

`compare_runs.py` reads two `result.json` files — one from an agent without the
skill, one from an agent running this skill — and scores only fields both files
actually contain. It never invents a platform score and never reads a hidden
case.

| Dimension (task wording) | Counted field | Rule |
| --- | --- | --- |
| 实际效果 · 完整性 | `coverage.categories` covered / 6 | skill ≥ base |
| 实际效果 · 可核验 | findings with a line/page locator **and** a quote | skill ≥ base |
| 实际效果 · 衔接 | `coverage.linkage` covered / 4 | skill ≥ base |
| 实际效果 · 任务要求 | `requirements[].state` resolved | both sides resolved |
| 使用增益 · 质量 | number of findings | skill ≥ base |
| 使用增益 · 效率 | findings needing manual location (no line/page/table locator) | skill ≤ base |
| 创新增益 · 新能力 | `evidence.claim_alignment` present | skill true |

Efficiency counts a finding as a cost only when a human would still have to open
the paper to find the sentence — a section-only or missing locator. A verified
finding is cheaper to confirm, not costlier, so it is not counted.

## Fairness guards

1. **Same inputs.** The tool hashes every file under each arm's input directory
   and aborts with exit 2 unless the two hashes are identical. Two arms cannot be
   compared on altered material.
2. **No shared state.** Each arm writes its own `result.json`; the tool does not
   read any intermediate work directory, so one arm cannot borrow the other's
   findings.
3. **Recomputable.** Every number is a count of a field in the two files, so a
   second reviewer can recompute the table by hand.

## Honest limits

- This proves the *mechanism* is wired and the skill arm is not worse on these
  fields. It does **not** prove the platform will award the points — the platform
  runs its own hidden cases and rubric.
- A pass here is necessary, not sufficient. A failing dimension is a real signal:
  improve the skill, then rerun the same A/B.
- When no base result is supplied, `result["comparison"]` is `null` and a line is
  added to `limits`. The field is never filled with a guess.
