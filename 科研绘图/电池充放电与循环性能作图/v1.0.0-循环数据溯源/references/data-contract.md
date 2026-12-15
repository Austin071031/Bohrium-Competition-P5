# Data and runtime contract

## Runtime

| Item | Value |
| --- | --- |
| Skill install path | `/skills/weekly-skill` |
| Submission landing path | `/app/submission/SKILL.md` |
| Runtime input | `/input/case.json`, `/input/task.md`, the case's CSV and requirements JSON |
| Work directory | `/app/work` |
| Output directory | `/app/output` |
| Required outputs | `figure.svg`, `result.json` |
| Required metadata | `result.json` contains `case_id` and every field named by the case `output_contract` |

Canonical call:

```bash
python3 /skills/weekly-skill/scripts/plot_cycles.py <data.csv> <requirements.json> /app/output
```

The root wrapper `plot_cycles.py` forwards to the same implementation. If the
paths are not known, running the script with no arguments searches `/input` for a
CSV and a JSON requirements/case file. An explicitly named but missing input is
an error, not an invitation to use another file.

## Reference outputs

| File | Purpose |
| --- | --- |
| `figure.svg` | editable vector figure; widths/labels/text are real SVG elements, no embedded raster |
| `result.json` | `case_id`, status, full per-cycle table, metrics, contract fields, assumptions and limits |
| `cycle_metrics.csv` | one row per observed cycle: charge/discharge capacity, specific capacity, CE, retention |
| `summary.json` | compact machine-readable summary of the same values |
| `caption.txt` | standalone figure caption |
| `data_audit.json` | column map, unit transforms, step evidence, cycle table, missing report |
| `step_ledger.csv` | one row per charge/discharge step with phase evidence and counter mode |
| `figure_manifest.json` | SVG read-back check and series inventory |
| `notes.md` | assumptions, warnings and limitations in prose |

## Input CSV roles

Recognised roles (aliases are normalised, so units and punctuation do not
matter): `cycle`, `phase`/`branch`, `step_id`, `voltage`, `capacity`,
`charge_capacity`, `discharge_capacity`, `current`, `time`, `cell`, `sequence`,
`complete`, `ce`, `retention`, `mass`, `energy`.

Typical aliases include `Cycle`/`cycle_number`/`循环圈数`, `Step_Type`/`Mode`/
`工步类型`, `Capacity (mAh)`/`比容量(mAh/g)`/`Q_charge`, `Voltage (mV)`/`Ewe/V`,
`Time (s)`/`测试时间`, and `Current (mA)`/`电流`. Headers with `(mAh)`, `(Ah)`,
`(mAh/g)`, `(mV)`, `(s)`, `(min)` or `(h)` have their units applied; a units row
directly below the header is also read. Preamble metadata lines are skipped.

## Input requirements JSON

The script accepts a requirements JSON, a `case.json` that carries the same
fields, or a file with a nested `config` / `requirements` / `settings` / `plot`
object. A sibling `case.json` supplies `case_id` and `output_contract` when the
requirements file does not.

Recognised settings:

- active mass: `active_mass` (+ `active_mass_unit`), `active_mass_mg/g/ug`,
  `mass`, `mass_unit`, or a nested `{value, unit}` object;
- capacity branch: `capacity_type` (charge or discharge);
- capacity basis: `capacity_basis` (specific or absolute; inferred from the data
  when absent);
- counter semantics: `capacity_mode` (`auto`, `reset`, `counter`/`lifetime`,
  `incremental`, `integrate`);
- retention: `retention_basis` / `retention_reference_cycle` / `reference_cycle`
  (a cycle number, `first`, `first_cycle`, `max`, `last`, `cycle 5`, `第5圈`);
- efficiency: `ce_definition` (for example `discharge/charge` or
  `charge/discharge`, `Qdis/Qchg`, `放电/充电`);
- target/profile cycles: `target_cycles`, `target_cycle`, `profile_cycles`,
  `selected_cycles`, `voltage_cycles`, `cycles_to_plot`;
- figure width: `figure_width`, `figure_width_px/mm/cm/in`, `width_mm`, etc.
  A bare number is read as inches below 20, millimetres below 300, otherwise
  pixels, and the inferred unit is recorded;
- optional display fields: `title`, `sample_name`, `material`, `cell_label`,
  `label`, `synthetic`.

## Status

- `success` — the requested figure and all required metrics were produced and no
  required measurement was missing.
- `partial` — the figure and result exist, but at least one required quantity is
  unavailable or affected by a source gap (missing rows, absent cycles,
  incomplete charge/discharge branch, missing reference capacity, missing
  active mass where a specific-capacity conversion was required, or an
  explicitly requested profile cycle that is absent).
- `blocked` — the inputs could not be read or essential roles (cycle and
  capacity/current-time) could not be identified. A minimal `figure.svg`,
  `result.json` and `caption.txt` are still written.

A non-zero exit is used for `blocked` so a caller can see the failure; the
result file still records the reason.

## Contract fill rule

Every field named by `output_contract` (dict or list) appears at the top level
of `result.json` and inside `output_contract`. A field with a measured value is
filled from the computed result; an artifact field is filled with a real file
name produced by this run; an unknown field is left `null` with a reason in
`contract_map`. `<FILL>` placeholders are never written. Artifact paths are
relative to `/app/output`.

## Missing-data rule

No value is interpolated, extrapolated or invented. A missing capacity row is
omitted from its step; a missing voltage row is omitted from the profile line
(segments are split); an absent cycle is not bridged; an incomplete
charge/discharge pair leaves CE and the branch-specific capacity `null`; a
retention reference with no positive measured capacity leaves all retention
values `null`. Each gap is counted and listed in `missing` and `data_audit.json`.

## Limits

- The pipeline is designed for one cell per CSV. A `cell`/`sample` column is
  accepted in the data model, but the summary and figure are one cell; files
  containing several cells should be split per cell.
- Proprietary binary cycler files, PDFs and images are not parsed.
- No PNG is required or generated by default; `figure.svg` is the deliverable.
- Scientific interpretation (why a cell fades, whether a material is good) is
  out of scope. The skill reports measurements, not conclusions.
