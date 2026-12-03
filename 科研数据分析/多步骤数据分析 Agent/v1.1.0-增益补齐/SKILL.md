---
name: multi-step-data-analysis
description: >
  Run a whole multi-step scientific data analysis in one deterministic command and
  leave the calculation basis on disk. Use when a task asks to go from raw research
  tables to a usable result: importing and aligning fields against a data
  dictionary, cleaning missing values / outliers / duplicates with a recorded
  row-impact ledger, descriptive statistics, group comparisons with normality and
  variance-homogeneity checks plus post-hoc multiple-comparison correction,
  linear regression for prediction tasks, correlations, figures drawn from the
  same cleaned table, and a structured conclusion bound to the primary effect
  size and confidence interval. Recognises integer-coded group factors (e.g. a
  class column of 1/2/3) instead of mistaking them for measures. Handles CSV,
  TSV, JSON, SQLite databases and SQL text dumps, and reports empty tables,
  missing columns, wrong types, undecodable bytes, division by zero, failed
  queries and permission errors instead of hiding them. First tool call: resolve
  $SKILL (prefer /skills/weekly-skill, else the directory of this SKILL.md) and
  run `python3 "$SKILL/scripts/run.py" --input /input --work /app/work
  --output /app/output`. Do not use it to design experiments, to write a
  manuscript, or to fabricate data a case does not contain.
---

# Multi-step data analysis

The skill directory name is `multi-step-data-analysis`, the same as `name` above.
The evaluator usually installs this skill at `/skills/weekly-skill`; `$SKILL`
means that directory, then `/app/submission`, then the directory of this file.

## Run it first (one command, no options needed)

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
python3 "$SKILL/scripts/run.py" --input /input --work /app/work --output /app/output
echo "EXIT=$?"
```

The script defaults to `--input /input --work /app/work --output /app/output`, so
a bare `python3 "$SKILL/scripts/run.py"` is the same call. It exits 0 in every
outcome, including the ones where it could only deliver a partial result, so the
chain never stops on a dirty input. It uses 0 model requests, so the whole
budget (64 requests, 900 s, 16384 tokens per response) stays available for the
judgement steps below.

Read `result.json` afterwards. Do not rewrite its numbers by hand.

## What it reads

- `/input/case.json` — `case_id`, `materials` (roles -> file paths), and the
  `output_contract` whose fields must all appear in the output.
- `/input/task.md` — the task statement; used to look for a declared grouping
  field and to name the case when `case.json` gives no `case_id`.
- Material files named by the case, plus any `csv`/`tsv`/`json`/`db`/`sqlite`/
  `.sql` file in the input tree that the case forgot to name (recorded as
  `undeclared_material`, never used silently).

Read the actual files. A field named in `task.md` but absent from the data is
reported as `missing_column`; a wrong domain label in the case is not used to
invent values.

## What it writes under `/app/output`

| file | content |
| --- | --- |
| `result.json` | `case_id`, `status`, `output_contract`, `contract_results` (every declared contract field), `results`, `sources` with `file:line`, `uncertainty`, `change_records`, `notes`, `draft_contract_fields` |
| `cleaned_table.csv` | the cleaned table, one `source_line` column pointing back at the raw file |
| `raw_snapshot.csv` | the untouched original text where the source is delimited |
| `quality_report.json` | rules applied, per-rule counters, original snapshot, notes |
| `change_log.json` | ordered action list: which source line which rule touched, with the raw value kept |
| `statistics.json` | descriptive stats, group comparisons (with normality, homogeneity and post-hoc), regressions, correlations |
| `figures/*.png` | group-mean bars (n annotated), histograms, scatter — aggregates recomputed from `cleaned_table.csv` |
| `report.md` | paste-ready group-meeting write-up |
| `verification.json` | the four self-checks below, re-read from the files on disk |

## The five stages

1. **Classify** — find `case.json` / `task.md`, resolve the materials they name,
   detect the format, read text with UTF-8-BOM / UTF-8 / GBK / latin-1 fallback
   and record which one was needed.
2. **Bounded mechanical repair** — align columns to the dictionary
   (`exact` / `alias` / `substring`, unmapped columns kept and reported);
   classify missing cells by column and leave them missing (never imputed);
   rescale a unit only when the dictionary declares a factor; flag an
   out-of-range value and keep it; drop an exact duplicate keeping the earliest
   source line; keep both rows of a primary-key conflict and flag it. Each rule
   writes its row/column impact into `quality_report.json -> rules.impact_ledger`.
3. **Analyze** — descriptive statistics from the cleaned table; a grouping field
   chosen from the dictionary, then `task.md`, then lowest-cardinality non-numeric
   column, then an integer-coded group factor (contiguous small-integer codes
   such as a class column of 1/2/3 — the basis is always recorded). Shapiro-Wilk
   normality and Levene homogeneity are reported before a test is chosen; Welch
   t for two groups, one-way ANOVA F for more, with Holm-corrected pairwise
   post-hoc for >2 groups, effect sizes (Cohen's d, eta squared), pairwise-complete
   correlations, and linear regression (per predictor + a multiple model) when
   the task asks to predict an outcome.
4. **Verify** — re-read `cleaned_table.csv` and recompute every reported mean;
   check figures exist and are non-trivial; check `result.json` parses and that
   every contract field is present; check none of the six unfilled-marker tokens
   (the list is assembled at run time inside `scripts/run.py`) survived.
5. **Contract prefill** — fill every `output_contract` key from the delivered
   products. A key with no deterministic counterpart is filled with the measured
   facts, marked `{"draft": true, ...}`, listed in `draft_contract_fields`, and
   keeps `status` at `partial` — write that field yourself from the evidence
   files rather than leaving it empty.

## Deciding what is honest

- `status = "success"` requires: rows survived cleaning, all four self-checks
  passed, no draft contract field, a dictionary was present and `case.json`
  parsed. Anything else is `partial`, with `status_reason` naming the cause.
- Missing software is stated, not faked. Without matplotlib no figures are made
  and a `missing_software` note says so; without scipy the p-values come from a
  normal approximation and every such field carries `p_method`.
- A single unparseable cell does not remove a row. Only an all-empty row or an
  exact duplicate is dropped, and both are logged with their source line.
- `outcome=partial` is a normal result. The deliverables must exist early:
  `result.json` is written right after stage 1 and overwritten as evidence grows.

## Judgement steps left to the agent

The script does not decide scientific meaning. After running it:

1. Check `contract_results` against the case's `output_contract` and finish any
   field listed in `draft_contract_fields`.
2. Confirm the grouping field and the comparison target the case actually asked
   for; `statistics.json -> group_basis` says how each was chosen.
3. Read the `unit_unresolved` and `type_error` notes before quoting any mean
   from those columns; unscaled magnitudes are kept, not converted.
4. Keep the uncertainty list in the report you hand back.

## Limits

- Tabular sources only: `csv`, `tsv`, `json`, SQLite `.db/.sqlite/.sqlite3`, SQL
  text dumps. A PDF, Office or image material is reported as `unsupported_format`
  and is not parsed by guesswork.
- For a SQLite case with several tables it analyses the largest table and lists
  the others under `query_results`; it does not guess join keys.
- Dictionary-declared units only: an undeclared conversion is reported, never
  invented. `kPa -> MPa` works only if the dictionary says so.
- Normality is not tested; the report says so and points at the histograms.
- No imputation, no population inference beyond the tests listed, no writing of
  a manuscript.

## Self-check on a machine of your own

```bash
python3 scripts/run.py --input examples/minimal --work ./work --output ./out
python3 - <<'PY'
import json; v=json.load(open('out/verification.json'))
print(v['all_passed'], [c['check'] for c in v['checks'] if not c['passed']])
PY
```

Expected on the shipped example fixture: exit 0, `all_passed true`, 31 cleaned
rows from 32 raw rows, and these counters — `missing_sentinel=3`,
`type_error=1`, `unit_converted=2`, `out_of_range=1`, `pk_conflict=1`,
`row_dropped_exact_duplicate=1`. The fixture is synthetic and illustrative; it is
not one of the three official cases and not a pre-made answer.

## Requirements

Python 3.10+, standard library (`csv`, `json`, `re`, `sqlite3`, `statistics`,
`math`). Optional: `matplotlib` for figures, `scipy` for exact p-value tails. No
network access, no installation step, no author-specific paths.
