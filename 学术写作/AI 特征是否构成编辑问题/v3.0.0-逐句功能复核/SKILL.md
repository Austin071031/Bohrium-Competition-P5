---
name: sentence-function-review
description: >
  Review each script-flagged candidate by the job its sentence does in a
  scientific Word manuscript, then decide 应修改 or 应保留. Use when /input
  holds a case JSON and a .docx with yellow highlights, comments, tables, or
  candidate groups. Runs python3 /skills/weekly-skill/scripts/review.py and
  always writes /app/output/result.json with case_id, result, evidence, status,
  and uncertainties. Never rewrites the manuscript or extends the candidate list.
---

# sentence-function-review

Sentence-function review for 语境判别：AI 特征是否构成编辑问题.

The question for each candidate is: what does this sentence do, and would
removing the highlighted span drop a definition, scope limit, method step,
evidence boundary, comparison, or navigation? A surface pattern is only an
observation. Install path: `/skills/weekly-skill`.

```bash
python3 /skills/weekly-skill/scripts/review.py
```

Explicit paths:

```bash
python3 /skills/weekly-skill/scripts/review.py \
  --input /input --work /app/work --output /app/output
```

Defaults are `/input`, `/app/work`, `/app/output`. Python 3.8+ standard library
only. The script always writes `/app/output/result.json`. Stop only after that
file exists.

## Run contract

| Path | Role |
| --- | --- |
| `/input/input.json` or `/input/case.json` | `case_id`, manuscript path, optional `candidate_groups`, author scope, `output_contract` |
| `/input/**/*.docx` | Word manuscript: paragraphs, tables, yellow highlights, native comments |
| `/app/work/sentences.txt` | Paragraph dump used by locators |
| `/app/work/sentence_review.json` | Per-candidate sentence, neighbours, comments, author scope |
| `/app/output/result.json` | Required judgment file |
| `/app/output/sentence_review.json` | Delivered copy of the review cards |

Each judgment carries `candidate_id`, `expression_features`, `verdict`
(`应修改` or `应保留`), `contextual_function`, `evidence_quote`,
`evidence_locator`, and `handling_direction`. Reasons quote the source sentence.

## Required review

```bash
python3 /skills/weekly-skill/scripts/review.py --stage prepare \
  --input /input --work /app/work --output /app/output
```

Read `/app/work/sentence_review.json` and the manuscript dump. For every
candidate, read the sentence, the previous and next sentence, comments, and
author-scope notes. Write `/app/work/decisions.json`:

```json
{"decisions": [{"candidate_id": "C01-1", "verdict": "应保留",
  "contextual_function": "该句给出随访完成率，引导语之外仍有数字命题。",
  "handling_direction": "应保留：保护完成率数字与限定。",
  "protected_content": ["entities"], "revise_scope": ""}]}
```

Then:

```bash
python3 /skills/weekly-skill/scripts/review.py --stage finalize \
  --input /input --work /app/work --output /app/output
```

`--stage all` runs both. A candidate without a decision uses the sentence-function
baseline. Unknown ids are ignored and recorded in `uncertainties`.

## Decision rules

Read the sentence before accepting a verdict.

- Keep the sentence when it defines a term, limits scope, records a negation,
  orders a method, states an evidence boundary, compares a baseline, cross-checks
  a measurement, or hedges an interpretation.
- Keep paragraph-internal ordinals (`其一`…, `第一`…) as one grouped candidate.
- Keep a sentence named by an author lock.
- Revise only a closed sentence-initial lead-in such as `值得注意的是，` when the
  rest of the sentence still carries the proposition. `revise_scope` is the
  lead-in only.
- Revise a bare importance claim that names no object, evidence, or number.
- Revise a strong management prescription only when neighbouring sentences show a
  limited or observational design and no experimental support.
- Otherwise keep. A connective, comparison word, or ordinal is not enough to revise.
- `首先` / `第一` / `其一` are navigation, not packaging.

The gate flips an unsafe `应修改` back to `应保留` when the sentence carries a
protected function, sits in an author lock, or belongs to a grouped enumeration.
A lead-in revision is narrowed to the lead-in.

## Failure handling

| Situation | Behavior |
| --- | --- |
| No decisions file | baseline used |
| Unknown candidate id | ignored; `部分完成` |
| Anchor not found | conservative `应保留`; `部分完成` |
| Missing or unreadable `.docx` | `result.json` written; status `失败`; exit 1 |
| Missing fields | listed in `uncertainties`; `部分完成` |

## Example

`examples/synthetic/` is a synthetic example, not C01–C03 and not P01.

```bash
python3 scripts/selftest.py
```

Rules: `references/SENTENCE_REVIEW.md`.
