# Chart-selection rule matrix

This file is a transcription of the rules that are **already implemented** in
`scripts/run.py`. It adds no rule. Every row names the branch that implements it
so the table can be checked against the code, and every row is followed by the
rejected alternative the code records in `analysis.chart_selection.rejected`.

Implementing function: `select_chart()` — evaluated top to bottom, first match
wins. `task_keyword_target()` picks the column named in `task.md` (falling back
to the last numeric column); `pick()` matches column names against keyword
lists; `ordinal_proxy` is a numeric column whose name contains
`age/day/week/month/year/cycle/epoch/dose/time/龄/天/周`, or a low-cardinality
(≤ 12 distinct) column whose name contains `age/day/week/month/cycle/龄/天`.

## 1. Decision table

| # | Data structure the code detects | Analysis purpose the code detects | Chart drawn | Rejected, with the reason written into the caption |
|---|---|---|---|---|
| 1 | a `datetime` column, **or** an ordinal proxy together with a versus/trend phrase | `trend`, `over time`, `time series`, `evolution`, `趋势`, `时间`; or `versus`, `vs`, `against`, `effect of`, `influence`, `impact of`, `relationship between`, `relationship of`, `随…变化/趋势`, `…对…的影响` | `line` — continuous x mapped to position, one line per series category, y is the mean per (series, x) cell | `parallel bars` — ordinal/time x-axis: lines encode continuity of change; bars imply unrelated discrete steps |
| 2 | at least one numeric column | `distribution`, `histogram`, `spread`, `分布` | `histogram` — Sturges bins, raw counts, no density scaling | `bar of bins` — a histogram keeps the sample raw; bars invite reading bin means as categories |
| 3 | at least two numeric columns | `correlation`, `relationship`, `scatter`, `相关`, `关系` | `scatter` — two continuous variables on position axes, category by colour and marker | `line` — no ordinal x claimed; connecting points would imply a sequence the data does not have |
| 4a | at least one categorical column and one numeric column, **and** the purpose is composition | `composition`, `share`, `proportion`, `构成` | `stacked_bar` — length encoding in stacked segments | `pie` — angle/area encoding is hard to decode for more than ~3 unordered categories; stacked bars keep length encoding |
| 4b | at least one categorical column and one numeric column, and `target.n / distinct(target.categories) >= 8` | any other comparison | `boxplot` — full distribution per group | `pie` — unordered category comparison: length (bar height) is the most accurate channel; pie angles are not |
| 4c | at least one categorical column and one numeric column, and fewer than 8 records per group | any other comparison | `bar` — group mean, sample SD error bars, baseline fixed at zero | `pie` — as above; **and** if the grouping column has more than 12 distinct values, a `color encoding` rejection is added: colours would be unreadable and top categories would be aggregated |
| 5 | at least one numeric column and nothing above matched | none of the keywords matched | `histogram` — the marginal distribution | `pie` — a continuous variable has no part-of-whole partition |
| 6 | nothing usable after classification | — | `unsupported` — nothing is drawn rather than an empty panel faked as a result | — |

## 2. Encoding channels

| Channel | Rule in the code |
|---|---|
| Position | x is time/ordinal or the grouping category; y is always the measured value. Bars start at zero (`axis.zero_baseline`), and the y-limit is extended to `min(0, min(mean) - max(sd))` — the baseline is never truncated. |
| Hue | Okabe–Ito palette `#0072B2 #E69F00 #009E73 #D55E00 #CC79A7 #56B4E9 #F0E442 #000000`, assigned in that fixed order by series index. |
| Redundant channels | `line` and `scatter` additionally vary line style (`-`, `--`, `-.`, `:`, …) and marker (`o`, `s`, `^`, `D`, …) so the figure survives grayscale printing. Bar/box/histogram/stacked bar use position + hue only, and the caption says so. |
| Shape/area | Never used to encode a magnitude: no bubble areas, no pie angles, no 3-D. |
| Facets | Not used. One figure, one panel. Multi-panel output is out of scope for this skill and the caption states that no panel number is drawn. |
| Cardinality limit | A grouping column with more than 12 distinct values is recorded as an explicit readability exception rather than smuggled into the colour channel. |

## 3. What this skill deliberately does not do

- No imputation, no winsorising, no outlier deletion (outliers are reported through descriptive statistics only).
- No regression line, no smoothing, no statistical test, no significance marker. A `scatter` never connects its points.
- No log or other axis transform: a value axis is linear and is labelled as the source column.
- No unit conversion, and no unit invented when the materials do not provide one.
- No second figure and no faceting: `figures/figure_01.*` is the deliverable.

## 4. How a chart decision is reported

`result.json` → `analysis.chart_selection` carries `chart`, `x`, `y`, `series`,
`reason` and `rejected[]`. The same reason and rejection list are written into
`figure_caption.md` so the choice travels with the figure.
