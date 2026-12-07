# Illustrative output for the shipped example fixture

**Synthetic example only.** This is what `python3 scripts/run.py --input
examples/minimal --work ./work --output ./out` produced on the maintainer's
machine. It is not one of the three official cases and is not a pre-made answer
for any of them.

## Command stdout

```json
{"status": "success", "case_id": "example-multistep-001", "rows_in": 32,
 "rows_out": 31, "figures": 8, "draft_contract_fields": [],
 "all_checks_passed": true}
```

## result.json — key fields

```json
{
  "case_id": "example-multistep-001",
  "status": "success",
  "skill": {"name": "multi-step-data-analysis", "version": "1.2.0"},
  "sources": [
    "materials/curing_strength_raw.csv:1 (header)",
    "materials/curing_strength_raw.csv:2-33 (raw rows)",
    "materials/dictionary.json:1 (dictionary)"
  ],
  "draft_contract_fields": [],
  "change_records": {
    "counters": {"missing_empty": 0, "missing_sentinel": 3, "missing_nan": 0,
                 "type_error": 1, "unit_converted": 2, "unit_unresolved": 0,
                 "out_of_range": 1, "pk_conflict": 1,
                 "row_dropped_exact_duplicate": 1, "row_dropped_all_empty": 0},
    "rows_in": 32, "rows_out": 31, "duplicates_removed": 1, "flagged": 6
  },
  "uncertainty": [
    "1 cell(s) were not numeric at all and were treated as missing rather than coerced",
    "1 primary-key conflict(s) left both rows in the output; de-duplicating them needs a human call",
    "column(s) ['curing_age_d'] are constant after cleaning; they cannot support a group comparison or correlation and were reported but not tested"
  ]
}
```

## contract_results — the example `output_contract` filled

| declared key | filled with |
| --- | --- |
| `cleaned_table` | `cleaned_table.csv` |
| `statistics` | `statistics.json` content: descriptive + group comparison + correlation |
| `figures` | 8 entries, each with `values_source: cleaned_table.csv` |
| `query_results` | one entry per table read, with row counts |
| `quality_evidence` | `raw_snapshot.csv`, `quality_report.json`, `change_log.json`, `statistics.json`, `verification.json`, `materials/curing_strength_raw.csv:1 (header)` |
| `exceptions` | 6 flagged items (with recorded notes appended), each carrying `source_line` |
| `uncertainty` | the three items above |
| `status` | `success` |

## exceptions (first two of six)

```json
[
  {"source_line": 12, "field": "specimen_id", "kind": "duplicate_record",
   "detail": "primary key 'C-010' already seen with identical values; later copy dropped, first kept at line 11",
   "file": "materials/curing_strength_raw.csv"},
  {"source_line": 17, "field": "strength_28d_mpa", "kind": "unit_converted",
   "detail": "'32700 kPa' -> 32.7 MPa (rule kPa->MPa)",
   "file": "materials/curing_strength_raw.csv"}
]
```

## statistics.json — group comparison on `curing_regime`

```json
{
  "variable": "strength_28d_mpa",
  "test": "one-way ANOVA F",
  "groups": {
    "air":       {"n": 11, "mean": 29.3,      "sd": 3.924793},
    "moisture":  {"n": 9,  "mean": 36.888889, "sd": 4.428443},
    "steam":     {"n": 9,  "mean": 40.722222, "sd": 4.508264}
  },
  "anova": {"df": [2, 26], "F": 18.751856, "p": 9e-06,
            "p_method": "scipy.stats.f.sf", "eta_squared": 0.590575},
  "assumption_checks": {"min_group_n": 9,
                        "equal_variance": {"usable": true, "F": 0.066222,
                                           "p": 0.936081, "p_method": "scipy.stats.f.sf"}}
}
```

## result.json — the structured conclusion

The task compares the three curing regimes on `strength_28d_mpa`, so the
conclusion is the group test on that column, not a regression:

```json
{
  "verdict": "significant_difference",
  "primary_test": "one-way ANOVA F",
  "group_field": "curing_regime",
  "variable": "strength_28d_mpa",
  "p_value": 9e-06,
  "effect_size": {"name": "eta_squared", "value": 0.590575, "label": "large"},
  "ci95": null,
  "practical_significance": "large",
  "needs_human_review": false
}
```

`plot_script.py` and `reproduce.sh` are written beside the figures;
`python3 plot_script.py` redraws the same 8 png files from `cleaned_table.csv`
and `reproduce.sh` re-runs the whole chain.

## verification.json

```json
[
 {"check": "report_numbers_match_cleaned_table", "passed": true,
  "detail": "max |mean delta| between result.json and cleaned_table.csv = 0.000e+00 (5 numeric columns re-read)"},
 {"check": "figures_present_and_non_trivial", "passed": true,
  "detail": "8 png file(s); smallest 19494 bytes"},
 {"check": "result_json_valid_and_contract_complete", "passed": true,
  "detail": "result.json parses with case_id: True; contract fields missing from contract_results: none"},
 {"check": "no_placeholder_tokens", "passed": true,
  "detail": "no unfilled placeholder tokens in delivered text"}
]
```

## Partial outcomes are the point, not a defect

Two other synthetic checks show the same command degrading honestly, always
exit 0:

- A case whose only declared table is a header-only CSV next to a real SQLite
  database: the empty file is reported `empty_table`, the database is opened and
  its `iris` table analysed, `status = partial` because no dictionary was found.
- A case whose `case.json` does not parse and whose declared contract keys
  (`strength_test`, `figure_manifest`, `human_confirm`) match no pipeline
  product: the keys are recovered from the raw text, the unseen ones come back as
  `{"draft": true, "declared_requirement": ..., "next_step": ...}`, listed in
  `draft_contract_fields`, and `status = partial` with a `status_reason`.
