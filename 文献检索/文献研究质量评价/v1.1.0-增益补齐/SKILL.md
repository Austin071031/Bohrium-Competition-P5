---
name: literature-study-quality
description: >
  Appraise one local paper into a reviewable quality table and write
  /app/output/result.json. Use when this package is installed at
  /skills/weekly-skill and /input/case.json plus task.md and local papers
  must become a dimension-judgment-evidence-grade result. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first (Harbor defaults need
  no flags). A missing sentence stays 证据不足 or 不可评价. NOT for inventing
  papers, remote search hits, peer review, or a grade the text does not state.
---

# literature-study-quality

Harbor install path: `/skills/weekly-skill`. Frontmatter `name` is
`literature-study-quality`. Version 1.1.0.

## One command

When `/input/case.json` exists, run this first.

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

The script always writes `/app/output/result.json` and exits 0, including
honest `partial` or `refused` results.

## Runtime paths

| Role | Path |
|------|------|
| Skill install root | `/skills/weekly-skill` |
| Input | `/input/case.json`, `/input/task.md`, plus materials named in the case |
| Work | `/app/work` |
| Output | `/app/output/result.json` |

Budgets: at most 64 model requests, 900 seconds, 16384 tokens per response.
This command makes no model requests. Resource caps: at most 50 UTF-8 text
files, 500KB each, 2MB total, no symlinks.

## What the command writes

`result.json` keeps `case_id`, every original `output_contract` field, and
the three content fields `检索结果`, `证据记录`, `状态说明`.

`证据记录.appraisal[]` is the quality table. Each document has:

- `study_type` and the sentence that named it (`study_type_locator`, `study_type_quote`)
- `rows[]`: `family`, `item_id`, `judgment`, `grade`, `locator` (`file:line`), `quote`, `rule_id`, `threshold`
- `overall.level` computed only from applicable `bias_risk` grades, plus `overall.threshold` and `from_items`
- `review_queue` and `resolved_without_review`

Families always present: `study_design`, `evidence_sufficiency`, `bias_risk`,
`reporting_completeness`. Study-type checkpoints are added only for the
detected type (RCT, crossover, cohort, case-control, cross-sectional,
systematic review, case report). An unclear type gets `不可评价`, not a
borrowed checklist.

`证据记录.scale` is `local-study-quality-v1`: evidence priority
(methods, results, then body, abstract last), the overall thresholds, and
the boundary against a generic summary, a full CONSORT/PRISMA list, RoB 2,
and clinical or policy decisions.

`检索结果.quality_by_doc` repeats the study type, overall level, threshold,
and `human_review_item_count`. `状态说明.appraisal_exceptions` records
full text unavailable, abstract only, unparsed figure or table, preprint,
and items with no quote. Conflicts between a risk sentence and a protection
sentence keep the risk grade and are listed in `状态说明.conflicts`.

If the case names `评价表`, `质量评价`, `偏倚风险`, `分级`, or `质量维度`,
that contract field is filled from the same table instead of a draft null.

## Grade rules

- Methods and results outrank the abstract. The abstract cannot support
  `支持`, `未见迹象`, or `明确存在`.
- A bias grade needs a methods or results sentence. Silence stays `证据不足`.
- An absence sentence ("not reported", "未报告") is `未报告` / `证据不足`.
  It is not turned into `明确存在`.
- `低风险` only when every applicable bias item is `未见迹象`.
- `高风险` when any applicable bias item is `明确存在`.
- No extractable text: every core row is `不可评价`. No paper is invented.

`review_queue` is the list a person still opens (no quote, `可能存在`, or
`不可评价`). A quoted decisive row is in `resolved_without_review`.

## Exceptions

- Missing or invalid `case.json`: `status=refused`, result still written.
- Named file missing, PDF with no text, or abstract only: `status=partial`
  or the exception flag, and design or bias grades abstain.
- `pdftotext` is used when it exists. If it does not, the PDF is unread and
  the limit is recorded.

## Example (illustrative only)

`examples/minimal/` is a synthetic fixture, not an official case and not a
formal answer. `examples/minimal/example_result.json` is the output of this
command on that fixture.

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case examples/minimal/case.json \
  --input-root examples/minimal \
  --work /tmp/literature-study-quality-ex/work \
  --output /tmp/literature-study-quality-ex/output/result.json
```

## Limits

This is not peer review, not a full CONSORT or PRISMA checklist, and not
RoB 2 or ROBINS-I. It does not search remote databases and does not grade a
sentence that is not in the local file. Official cases must be read from the
mounted files.
