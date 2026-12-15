# Config, columns, units and counters

The renderer is downstream of a single measurement table. This file records the
input vocabulary that table is built from.

## CSV roles

| Role | Typical headers |
| --- | --- |
| cycle | `Cycle`, `cycle_number`, `cycle_index`, `CYCLE`, `循环圈数`, `循环号`, `圈数` |
| phase / branch | `Step_Type`, `Mode`, `State`, `Branch`, `Phase`, `工步类型`, `充放电`, `状态` |
| step id | `Step`, `Step_Index`, `Step_No`, `工步`, `工步号` |
| voltage | `Voltage (V)`, `Voltage (mV)`, `Ewe/V`, `Potential`, `电压` |
| capacity | `Capacity (mAh)`, `Capacity (Ah)`, `Specific Capacity (mAh/g)`, `Q`, `比容量` |
| charge/discharge capacity | `Charge Capacity`, `Discharge Capacity`, `Q_chg`, `Q_dis`, `充电容量`, `放电容量` |
| current | `Current (mA)`, `I/A`, `电流` |
| time | `Time (s)`, `Test Time (min)`, `时间` |
| cell | `Cell`, `Sample`, `Cell_ID`, `样品` (one cell per run is supported) |
| sequence / complete / CE / retention | `Sequence`, `Status`/`Complete`, `CE`, `Retention` |

Headers are normalised (case, spaces, punctuation, Greek mu). A unit in
parentheses, after a slash, or in a units row directly below the header is
applied. A preamble before the header is skipped. Delimiters may be comma,
semicolon, tab or pipe; encodings may be UTF-8 or GB18030.

## Requirements JSON

The script accepts a requirements JSON, a `case.json`, or a file with a nested
`config` / `requirements` / `settings` / `plot` / `params` object. A sibling
`case.json` supplies `case_id` and `output_contract` when the requirements file
does not.

| Setting | Keys (examples) |
| --- | --- |
| active mass | `active_mass` + `active_mass_unit`, `active_mass_mg/g/ug`, `mass`, `mass_unit`, `{value,unit}` |
| capacity branch | `capacity_type` (`charge`/`discharge`), `performance_branch`, `容量类型` |
| capacity basis | `capacity_basis` (`specific`/`absolute`), `capacity_output` |
| counter | `capacity_mode` (`auto`/`reset`/`counter`/`lifetime`/`incremental`/`integrate`), `capacity_recording`, `counter_mode` |
| retention | `retention_basis`, `retention_reference_cycle`, `reference_cycle`, `retention`, `保持率基准` — cycle number, `first`, `initial`, `max`, `last`, `cycle 5`, `第5圈` |
| efficiency | `ce_definition`, `coulombic_efficiency_definition`, `ce_convention` — `discharge/charge`, `charge/discharge`, `Qdis/Qchg`, `放电/充电` |
| targets | `target_cycles`, `target_cycle`, `profile_cycles`, `selected_cycles`, `voltage_cycles`, `cycles_to_plot` |
| width | `figure_width`, `figure_width_px/mm/cm/in`, `width_mm`, `width_px`, `target_figure_width` |
| display | `title`, `sample_name`, `material`, `label`, `synthetic` |

Column roles may also be fixed explicitly with `columns` / `column_map`. A
`step_map` / `branch_map` maps raw step labels to `charge`, `discharge` or
`rest`. `positive_current_branch` or `charge_current_sign` declares the current
sign convention.

## Units

```
mass g   = g; mg x 1e-3; ug/µg/μg x 1e-6; kg x 1000
capacity = mAh; Ah x 1000; uAh x 0.001; C / 3.6
specific = Q_absolute (mAh) / m_active (g); mAh/g stays as recorded
voltage  = V; mV x 0.001
current  = mA; A x 1000; uA x 0.001
time     = s; min / 60; h x 1
```

An already-specific column (`mAh/g`, `mAh g-1`, `Ah/kg`) is never divided by
mass again. A generic capacity column with no direction is never used as both
charge and discharge. If a column has no unit, `mAh` is assumed and the
assumption is recorded.

## Phase evidence

For each contiguous step group the branch comes from, in order: explicit phase
text; a populated branch-capacity column while the other is empty; a declared
current-sign convention; the voltage trend (charge raises voltage, discharge
lowers it); the default positive-current-is-charge convention; then step order
(first non-rest branch charge, second discharge) as a low-confidence fallback.
The chosen evidence is stored in the result's `step_summary` and in
`step_ledger.csv`.

## Counter reconstruction

| Mode | Reading | Group capacity |
| --- | --- | --- |
| reset | counter resets every step/cycle | last reading (or last - first when the first sample is declared the origin) |
| counter / lifetime | one counter continues across groups | last - previous group's last (or last - first for the first group) |
| incremental | every row is an increment | sum of absolute increments |
| integrated_current | no capacity column | trapezoidal integral of absolute current over time |
| single | one summary row per cycle/step | the recorded value |

Automatic detection uses monotonicity, continuity with the previous group end,
the first-sample-to-step ratio and header hints. A one-row summary lifetime
counter is differenced against the previous cycle of the same column before
mass normalisation. Counter mode and assumptions are recorded in
`result.json` (`capacity_mode`, `assumptions`) and `render_spec.json`.

## Missing records

Missing capacity rows are omitted from the step; missing voltage rows are
omitted from the profile line; a cycle absent between the minimum and maximum is
listed and not bridged; a cycle with only one branch has `null` for the other
branch, CE and retention. The report is in `result.json` under `missing` /
`missing_data`, with counts for missing voltage, capacity and cycle rows, absent
cycles, incomplete cycles, target cycles missing and the reference reason.

## Status

- `success`: figure and all required metrics exist, no required measurement is
  missing, and the independent read-back passed.
- `partial`: the figure exists but a required value is missing/unavailable, or
  the read-back verification failed (the failed checks are named).
- `blocked`: inputs or essential roles could not be read. A minimal figure and a
  failed verification record are still written.

## Limits

One cell per CSV; no proprietary binary formats, PDFs or images; no PNG by
default. The figure reports measurements, not a causal explanation.
