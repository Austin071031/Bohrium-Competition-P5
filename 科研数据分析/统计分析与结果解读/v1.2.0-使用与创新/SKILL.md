---
name: statistical-analysis-interpretation
description: "Deterministic statistical analysis and result interpretation for tabular research data. Use when /input/case.json and task.md ask for descriptive statistics, hypothesis tests (two-group, multi-group, paired, correlation, regression, categorical), effect sizes, confidence intervals, and a readable interpretation — on dirty data with missing values, outliers, duplicates, or a SQLite database. Runs assumption checks first and chooses the test from the data, never guessing or silently dropping rows. Do not use for experimental design, sample-size planning, or manuscript writing."
---

# Statistical Analysis & Result Interpretation

Deterministic five-stage pipeline that turns a messy research table into an
auditable `result.json`: **classify → bounded repair → analyze → verify →
contract prefill**. Every statistic carries its method-selection rationale,
degrees of freedom, effect size with confidence interval, and an honest note
when a number cannot be computed.

## When to use

- The task asks to *clean + describe + test + interpret* tabular data
  (measurement records, clinical follow-up, questionnaires, database exports).
- `/input/case.json` declares an `output_contract`; `/input/task.md` states the
  question. Data may be embedded in `case.json`, in a CSV/JSON file, or in a
  SQLite database under `/input`.

## Run it (one command)

```bash
python3 /skills/weekly-skill/scripts/reproduce.py \
  --input /input --work /app/work --output /app/output
```

There is exactly one entry point. The script is stdlib + numpy + scipy +
pandas + matplotlib only (no statsmodels, no network). It writes a `partial`
`result.json` immediately, then overwrites it with the final version, so a
timeout never leaves `/app/output` empty.

**Hard rule (do not break this):** run the command above first, then copy every
statistical number in your answer verbatim from `/app/output/result.json`.
Never recompute a p-value or effect size inside the model. If the script fails,
submit the `result.json` it already wrote to disk — do not replace its numbers
with spoken figures.

## Input (read these, do not assume from labels)

| Path | Content |
| --- | --- |
| `/input/case.json` | `case_id`, optional `output_contract` (dict or list of field names), optional embedded `data` or a `data_path`/`db_path` |
| `/input/task.md` | the research question, units, and any required fields; the authoritative statement of intent |
| `/input/*.csv, *.json, *.db, *.sqlite` | alternative data sources |

Units are not auto-converted. A field-level data dictionary (kind / role /
unit / unit-stated) is written to `result.json.data_dictionary`, but a unit is
bound to a column only on **column-level evidence**: the column *name* carries
a unit pattern (e.g. `dose_mg` → `mg`), or the column name and a unit pattern
appear in the *same sentence* of `task.md`. A numeric column with no such
evidence gets `unit: null` and `unit_stated: false` — the unit of another
column is never copied onto it and values are never rescaled. Those unbound
columns are listed in `conclusion.needs_human_review` and in `uncertainty` with
reason `unit_unbound` for a human to confirm.

## The five stages

1. **classify** — read inputs; infer column kinds (numeric / categorical /
   id / datetime). Low-cardinality *integer* columns that look like level codes
   (e.g. `class`=1/2/3) and columns named group/class/species/label/category
   are treated as grouping factors, not numeric measures. The design comes from
   `task.md` keywords *and* the data shape: two-group, multi-group, paired,
   correlation, regression, or descriptive. For a prediction signal the target
   is taken from an explicit case field, column-name semantics (strength/
   target/outcome/…), or the last numeric column. The decision and its reasons
   are recorded in `plan.rationale`.
2. **bounded repair** — every change is logged with `file:line` evidence in
   `change_records.jsonl`. Rules (fixed, mechanical):
   - missing values → counted and reported; *pairwise-complete* analysis, never
     zero-filled, never silently row-dropped;
   - exact duplicate rows → removed keeping the first occurrence, count and
     indices reported;
   - outliers → flagged with the 1.5×IQR rule and *retained*; the
     interpretation warns that parametric estimates are outlier-sensitive;
   - type coercion → numeric-looking string columns coerced; unparseable
     values become `NaN` and are reported, not dropped;
   - zero-variance columns → excluded from tests needing variance, reported.
3. **analyze** — assumption checks run first, then the test is chosen from the
   data (see the rules below). Descriptive statistics, hypothesis test,
   effect size with CI, and plain-language interpretation are emitted. For a
   prediction design with ≥2 predictors the primary result is one joint
   multiple linear regression (intercept, per-coefficient SE and 95% t CI,
   R² / adjusted R², overall F and its p-value, residual Shapiro-Wilk); the
   per-predictor simple regressions are kept as `unadjusted_association`.
   For a group design with ≥2 measure columns the p-values are Holm-corrected
   across columns (`p_value_holm_family` / `survives_family_holm`) without
   overwriting the original p-value, and `chart_choice` records the single
   informative figure (boxplot of the surviving / largest-effect measure,
   residual plot for a joint model, or scatter-with-fit for one predictor).
4. **verify** — check that `result.json` has `case_id` and every
   `output_contract` key; missing artifacts are set to `null` with a reason.
5. **prefill** — write `/app/output/result.json`. Each `output_contract` field
   is first matched against the computed statistics (p_value, effect_size,
   cohens_d, ci95, r_squared, conclusion, …) and filled with the *actual value*
   when it matches; only otherwise is it mapped to an artifact path, and only
   with no match at all is it `null` + reason. No `FILL`/placeholder tokens ever.

## Test-selection rules (fixed, auditable)

| Situation | Chosen test |
| --- | --- |
| 2 groups, both normal (Shapiro-Wilk p>0.05) + equal variance (Levene p>0.05) | Student t-test |
| 2 groups, both normal, unequal variance | Welch t-test |
| 2 groups, at least one non-normal | Mann-Whitney U (effect size: rank-biserial r) |
| ≥3 groups, all normal + equal variance | one-way ANOVA + Tukey HSD post-hoc |
| ≥3 groups, otherwise | Kruskal-Wallis + pairwise Mann-Whitney U with Holm-Bonferroni |
| paired 2 groups, normal differences | paired t-test |
| paired 2 groups, otherwise | Wilcoxon signed-rank |
| two numeric variables | Pearson r (normal) or Spearman rho (non-normal), with Fisher-z CI (pairwise-complete, `n_dropped_pairwise` reported) |
| one numeric predictor, one target | simple linear regression (slope/intercept CI, R²) |
| ≥2 numeric predictors, one target | multiple linear regression (numpy lstsq; intercept + coefficient SE/CI, R² / adjusted R², overall F) as the primary result; per-predictor simple regressions kept as unadjusted association |
| two categorical variables | chi-square, or Fisher exact for small 2×2 |

Normality uses Shapiro-Wilk (n between 3 and 5000; above that a seeded random
subsample). Effect sizes: Cohen's d + Hedges' g with CI (two groups), η²/ω²
(ANOVA), ε² on ranks (Kruskal-Wallis), adjusted R² (multiple regression),
Cramér's V (categorical). All CIs are 95%. Pairwise post-hoc comparisons are
Holm-corrected and report both the raw and the corrected p-value; multiple
measure columns in one group design are also Holm-corrected across columns
(family-wise). The choice is never cherry-picked after looking at the p-value.
SQLite input reads the non-`sqlite_%` table with the most rows (ties by name),
recording the selected table in `data_provenance` and the rest in
`sqlite_tables_skipped`.

## Output (`/app/output`)

| File | Content |
| --- | --- |
| `result.json` | `case_id`, `status` (`complete`/`partial`/`failed`), every `output_contract` field (filled with a computed value when the name matches a statistic, else an artifact path, else `null` + reason), `conclusion` (structured verdict + p + effect size + CI + practical significance + caveats + needs_human_review), `chart_choice` (the single informative figure and what not to do), `data_dictionary`, `data_provenance` (selected SQLite table), `sqlite_tables_skipped`, `analysis`, `cleaning`, `sources`, `uncertainty`, `change_records` |
| `cleaned_data.csv` | cleaned table (duplicates removed, types coerced; outliers and missing retained and reported) |
| `cleaning_report.json` | missing / duplicates / outliers / coercions / zero-variance, each with its rule |
| `stats_results.json` | descriptive stats, tests, effect sizes, CIs, rationale |
| `analysis_report.md` | human-readable report with interpretation |
| `figures/*.png` | boxplot of the `chart_choice` measure (group comparison), residual-vs-fitted plot (multiple regression), or scatter-with-fit (single-predictor regression) |
| `run.log`, `change_records.jsonl` | execution log and six-element change records (time/action/object/evidence/result/note) |

## Honest partial results

If no data loads, a zero-variance group appears, a test is inapplicable, or a
contract field has no matching artifact, the script writes `status=partial`
(or `failed`) with a specific `status_reason`, keeps the measured facts, and
lists exactly what is missing in `uncertainty`. It never fabricates software
state or scientific data.

## Interpretation guardrails

- Report `p` with the test name, df, effect size, and CI together — never a
  bare `p`.
- "Statistically significant" is not "practically important": label the effect
  size (small/medium/large) and state the remaining uncertainty.
- An interpretation is conditional on assumptions: when normality or equal
  variance fails, say so and say which test was used instead.
- `result.json.conclusion` binds the primary test, effect size and CI to one
  verdict (significant_difference / significant_association / not significant),
  so the number, the direction and the uncertainty travel together instead of
  living only in free text.
