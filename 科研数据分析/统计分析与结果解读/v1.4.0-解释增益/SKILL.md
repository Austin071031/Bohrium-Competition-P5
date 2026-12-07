---
name: statistical-analysis-interpretation
description: "Deterministic statistical analysis and result interpretation for tabular research data. Use when /input/case.json and task.md ask to clean + describe + test + interpret a table: two-group or multi-group comparisons, paired designs, correlation, regression, categorical association, or plain descriptive statistics — including dirty data (missing values, outliers, duplicate rows, zero-variance columns) and CSV/JSON/SQLite sources. Shapiro-Wilk and Levene run first and the test is chosen from the data, then a fixed final-answer protocol reports p, df, effect size and 95% CI together, read from result.json. Do not use for experimental design, sample-size or power planning, or manuscript/paper writing."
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
- The design is a comparison (2 or ≥3 groups, paired), a relationship
  (correlation), a prediction (regression), a categorical association, or a
  pure descriptive request — with missing values, outliers, duplicates, or a
  database source present.

## When not to use

- Experimental design, randomisation or blocking schemes.
- Sample-size, power or detectable-effect planning.
- Manuscript, abstract or grant writing (this skill interprets numbers; it does
  not write papers).
- Anything that is not tabular data with a stated research question.

## Run it (one command)

```bash
python3 /skills/weekly-skill/scripts/reproduce.py \
  --input /input --work /app/work --output /app/output
```

There is exactly one entry point. The script is stdlib + numpy + scipy +
pandas + matplotlib only (no statsmodels, no network). It writes a `partial`
`result.json` immediately, then overwrites it with the final version, so a
timeout never leaves `/app/output` empty.

## Input (read these, do not assume from labels)

| Path | Content |
| --- | --- |
| `/input/case.json` | `case_id`, optional `output_contract` (dict or list of field names), optional embedded `data` or a `data_path`/`db_path` |
| `/input/task.md` | the research question, units, and any required fields; the authoritative statement of intent |
| `/input/*.csv, *.json, *.db, *.sqlite` | alternative data sources |

Units are not auto-converted. A field-level data dictionary (kind / role /
unit / unit-stated) is derived from column names and `task.md` and written to
`result.json.data_dictionary`. If a column name or `task.md` states a unit
(e.g. μg/mL vs mg/mL) and the values look inconsistent with it, the field is
kept as-is and the inconsistency is written to `uncertainty` and to the
conclusion's `needs_human_review` for a human to confirm — never silently
rescaled.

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
   effect size with CI, and plain-language interpretation are emitted.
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
| two numeric variables | Pearson r (normal) or Spearman rho (non-normal), with Fisher-z CI |
| one numeric predictor, one target | simple linear regression (slope/intercept CI, R²) |
| two categorical variables | chi-square, or Fisher exact for small 2×2 |

Normality uses Shapiro-Wilk (n between 3 and 5000; above that a seeded random
subsample). Effect sizes: Cohen's d + Hedges' g with CI (two groups), η²/ω²
(ANOVA), ε² on ranks (Kruskal-Wallis), Cramér's V (categorical). All CIs are
95%. Multiple comparisons are Holm-corrected. The choice is never
cherry-picked after looking at the p-value.

Full design → assumption → test → effect size → correction matrix, with the
`scripts/` function behind every row: `references/decision_matrix.md`.

## Output (`/app/output`)

| File | Content |
| --- | --- |
| `result.json` | `case_id`, `status` (`complete`/`partial`/`failed`), every `output_contract` field (filled with a computed value when the name matches a statistic, else an artifact path, else `null` + reason), `conclusion` (structured verdict + p + effect size + CI + practical significance + caveats + needs_human_review), `data_dictionary`, `analysis`, `cleaning`, `sources`, `uncertainty`, `change_records` |
| `cleaned_data.csv` | cleaned table (duplicates removed, types coerced; outliers and missing retained and reported) |
| `cleaning_report.json` | missing / duplicates / outliers / coercions / zero-variance, each with its rule |
| `stats_results.json` | descriptive stats, tests, effect sizes, CIs, rationale |
| `analysis_report.md` | human-readable report with interpretation |
| `figures/*.png` | boxplot (group comparison) or scatter (correlation/regression) |
| `run.log`, `change_records.jsonl` | execution log and six-element change records (time/action/object/evidence/result/note) |

## Honest partial results

If no data loads, a zero-variance group appears, a test is inapplicable, or a
contract field has no matching artifact, the script writes `status=partial`
(or `failed`) with a specific `status_reason`, keeps the measured facts, and
lists exactly what is missing in `uncertainty`. It never fabricates software
state or scientific data.

## Final answer protocol (after the pipeline has run)

The run above already computed everything. **Read `/app/output/result.json`
(and `stats_results.json` for the per-test detail); do not re-run statistics,
do not call another script, do not estimate or remember a number.** Every
figure you write must be quotable from those two files. Then deliver the
answer in exactly this order:

1. **Question and design** — one sentence: how many groups / which variables /
   what is being estimated, and the `analysis.plan.task_type` + `group_col` /
   `measure_cols` (or `x_col`/`y_col`) it was read as.
2. **One paragraph per measure** — test name, statistic, `df`, `p_value`,
   effect size with its 95% CI, and the verdict
   (`significant` / `not significant` / `undetermined`, α=0.05), all from
   `analysis.tests.<measure>`. Never report `p` alone.
3. **Assumptions and their consequence** — read
   `analysis.tests.<measure>.normality` and `.homogeneity`; state which
   assumption held or failed and therefore which test was used. Translate
   `rationale` into conclusion language ("normality failed for the treatment
   group, so the non-parametric Mann-Whitney U was used instead of a t-test").
4. **Multiple comparisons** — how many tests ran, whether any post-hoc
   correction was applied, and at which level (`Holm-Bonferroni` on the
   pairwise layer; no correction across independent measures).
5. **Statistical vs practical significance** — report the effect-size grade
   (small/medium/large from `conclusion.effect_size.label` /
   `practical_significance`) and the remaining uncertainty (CI width,
   `uncertainty` entries); a small p with a tiny effect is not "important".
6. **Limitations and human review** — take every item of
   `conclusion.caveats` and `conclusion.needs_human_review` and give it to the
   user one by one, plus `uncertainty`; never drop them.
7. **Close with this statement** (wording may change, meaning may not):
   *"The 95% CI is the uncertainty of the estimate, not the range of
   individual observations."*

If `status` is `partial` or `failed`, say so first and repeat its
`status_reason` and the exact missing items; never present a partial run as
complete.

For SQLite sources, state which table was read and how many rows
(`result.json.data_provenance` / `sources`).

Per-design sentence templates (two_group / multi_group / regression /
correlation) with the `result.json` path for every placeholder, and the
forbidden phrasings next to each one: `references/interpretation_playbook.md`.

## Interpretation guardrails (never)

- **Never** report a bare `p` without the test name, df, effect size and CI.
- **Never** write "proves", "proven effective", or "confirms the hypothesis";
  a test fails to reject a null, it does not prove an alternative.
- **Never** silently impute missing values or silently drop rows; report the
  count and the policy (`cleaning.missing`).
- **Never** switch tests after seeing the p-value; the test follows the
  assumptions, not the result.
- **Never** write a number for a column whose `data_dictionary.*.unit` is
  `null` as if its unit were known — write "unit not stated". Units always come
  from `data_dictionary`, never from memory.
- **Never** treat "statistically significant" as "practically important":
  always give the effect-size grade and the remaining uncertainty.
- **Never** present `result.json` values not present in the file, and never
  invent a benchmark score, software state, or scientific data.
- **Never** read a CI as the range of individual observations.
