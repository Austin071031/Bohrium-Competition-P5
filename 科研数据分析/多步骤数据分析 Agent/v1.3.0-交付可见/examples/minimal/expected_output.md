# Illustrative output for the shipped example fixture

**Synthetic example only.** This is what `python3 scripts/run.py --input
examples/minimal --work ./work --output ./out` produced with this version. It is
not one of the three official cases and is not a pre-made answer for any of
them. Paths are shown with forward slashes; the run itself reports whatever
separator the host uses.

## Command stdout

```json
{"status": "success", "case_id": "example-multistep-001", "rows_in": 32, "rows_out": 31, "figures": 8, "draft_contract_fields": [], "checkpoints": 7, "all_checks_passed": true}
```

## result.json — key fields

```json
{
  "case_id": "example-multistep-001",
  "status": "success",
  "skill": {
    "name": "multi-step-data-analysis",
    "version": "1.3.0"
  },
  "sources": [
    "materials/curing_strength_raw.csv:1 (header)",
    "materials/curing_strength_raw.csv:2-33 (raw rows)",
    "materials/dictionary.json:1 (dictionary)"
  ],
  "conclusion": {
    "verdict": "significant_difference",
    "primary_test": "one-way ANOVA F",
    "group_field": "curing_regime",
    "variable": "strength_28d_mpa",
    "p_value": 9e-06,
    "effect_size": {
      "name": "eta_squared",
      "value": 0.590575,
      "label": "large"
    },
    "ci95": null,
    "practical_significance": "large",
    "caveats": null,
    "needs_human_review": false
  },
  "draft_contract_fields": [],
  "change_records": {
    "counters": {
      "missing_empty": 0,
      "missing_sentinel": 3,
      "missing_nan": 0,
      "type_error": 1,
      "unit_converted": 2,
      "unit_unresolved": 0,
      "out_of_range": 1,
      "pk_conflict": 1,
      "row_dropped_exact_duplicate": 1,
      "row_dropped_all_empty": 0
    },
    "rows_in": 32,
    "rows_out": 31,
    "duplicates_removed": 1,
    "flagged": 6,
    "run_at": "2026-12-07T17:27:44Z",
    "skill_version": "1.3.0"
  },
  "uncertainty": [
    "1 cell(s) were not numeric at all and were treated as missing rather than coerced",
    "1 primary-key conflict(s) left both rows in the output; de-duplicating them needs a human call",
    "column(s) ['curing_age_d'] are constant after cleaning; they cannot support a group comparison or correlation and were reported but not tested"
  ]
}
```

`results.data_dictionary` is absent from this listing only because this fixture
supplies a real dictionary; `quality_report.json -> rules.dictionary_source` is
`material` here. A case that ships no dictionary gets
`results.data_dictionary` filled with per-column `kind` / `role` / `unit` /
observed range, `dictionary_source = "inferred_from_data"`, and a matching entry
in `uncertainty`.

## checkpoints — the seven the task statement names

| checkpoint | status | evidence |
| --- | --- | --- |
| `missing_values` | performed | quality_report.json:rules.impact_ledger; result.json:results.exceptions |
| `outliers` | performed | quality_report.json:rules.impact_ledger.out_of_range; result.json:results.exceptions |
| `duplicates` | performed | quality_report.json:rules.impact_ledger.row_dropped_exact_duplicate; change_log.json:actions |
| `statistical_assumptions` | performed | statistics.json:group_comparison[].assumption_checks; statistics.json:group_field |
| `chart_selection` | performed | result.json:results.figures; figures/*.png |
| `code_execution` | performed | scripts/run.py:main; verification.json:checks |
| `database_fields` | not_applicable | materials\curing_strength_raw.csv:1 (header) |

Every `performed` row carries a `detail`; `not_applicable` and `not_available`
rows carry a `reason` instead.

## contract_results — the fixture's `output_contract` filled

| declared key | filled with |
| --- | --- |
| `cleaned_table` | `cleaned_table.csv` |
| `statistics` | object with keys `descriptive`, `group_comparison`, `correlation`, `regression`, `group_field`, `group_field_basis` |
| `figures` | list of 8 entries |
| `query_results` | list of 1 entry |
| `quality_evidence` | list of 7 entries |
| `exceptions` | list of 6 entries |
| `uncertainty` | list of 3 entries |
| `status` | `success` |

## exceptions (first two)

```json
[
  {
    "source_line": 12,
    "field": "specimen_id",
    "kind": "duplicate_record",
    "detail": "primary key 'C-010' already seen with identical values; later copy dropped, first kept at line 11",
    "file": "materials/curing_strength_raw.csv"
  },
  {
    "source_line": 17,
    "field": "strength_28d_mpa",
    "kind": "unit_converted",
    "detail": "'32700 kPa' -> 32.7 MPa (rule kPa->MPa)",
    "file": "materials/curing_strength_raw.csv"
  }
]
```

## statistics.json — group comparison on `curing_regime`

```json
{
  "variable": "strength_28d_mpa",
  "test": "one-way ANOVA F",
  "groups": {
    "air": {
      "n": 11,
      "mean": 29.3,
      "sd": 3.924793
    },
    "moisture": {
      "n": 9,
      "mean": 36.888889,
      "sd": 4.428443
    },
    "steam": {
      "n": 9,
      "mean": 40.722222,
      "sd": 4.508264
    }
  },
  "anova": {
    "df": [
      2,
      26
    ],
    "F": 18.751856,
    "p": 9e-06,
    "p_method": "scipy.stats.f.sf",
    "eta_squared": 0.590575
  },
  "welch_t": null,
  "assumption_checks": {
    "min_group_n": 9,
    "equal_variance": {
      "method": "levene",
      "statistic": 0.065733,
      "p_value": 0.936536,
      "homogeneous": true
    }
  }
}
```

## answer.md — the pipeline-written body of the final answer

The run also writes `answer.md`, whose 120 lines carry the nine fixed
sections listed below; its section 5 quotes the same `primary_test` and
`p_value` as `result.json -> conclusion`, and `verification.json` checks that.

- `## 1. Task and design`
- `## 2. Data sources and fields`
- `## 3. Cleaning ledger`
- `## 4. Assumptions and consequences`
- `## 5. Main results`
- `## 6. Figures`
- `## 7. Conclusion`
- `## 8. Limits and items needing human confirmation`
- `## 9. Reproduce`

## verification.json

```json
[
 {"check": "report_numbers_match_cleaned_table", "passed": true,
  "detail": "max |mean delta| between result.json and cleaned_table.csv = 0.000e+00 (5 numeric columns re-read)"},
 {"check": "figures_present_and_non_trivial", "passed": true,
  "detail": "8 png file(s); smallest 17990 bytes"},
 {"check": "result_json_valid_and_contract_complete", "passed": true,
  "detail": "result.json parses with case_id: True; contract fields missing from contract_results: none"},
 {"check": "answer_md_numbers_match_result_json", "passed": true,
  "detail": "answer.md carries 9/9 expected section heading(s); result.json conclusion value(s) not found in answer.md: none (2 value(s) compared)"},
 {"check": "no_placeholder_tokens", "passed": true,
  "detail": "no unfilled placeholder tokens in delivered text"}
]
```

## cleaning ledger — never blank, zeros included

`report.md` and `answer.md` print every counter, including the zeros:

```
- cleaning counters: missing_sentinel=3, missing_empty=0, missing_nan=0, row_dropped_exact_duplicate=1, out_of_range=1, unit_converted=2, unit_unresolved=0, pk_conflict=1, type_error=1, row_dropped_all_empty=0 (every counter is listed; 0 means the rule ran and changed nothing)
- cleaning checks executed: 7 checks ran, 9 item(s) changed -- missing sentinel or blank cell: 3, exact duplicate row: 1, out-of-range value: 1, unit conversion: 2, primary-key conflict: 1, type error: 1, all-empty row: 0
```

## Honest degradation, still exit 0

The same command degrades honestly rather than crashing:

- A declared table with only a header row: `status = partial` with
  `status_reason` naming the missing rows, `answer.md` still written, exit 0.
- No dictionary material at all: the dictionary is inferred from the table and
  recorded as `inferred_from_data`; that is reported under `uncertainty` and in
  `answer.md`, and it is **not** a reason to return `partial`.
- No readable tabular material at all: `status = partial` with the reason, a
  nine-section `answer.md`, and seven checkpoints marked `not_available`;
  nothing is fabricated, exit 0.
- `case.json` that does not parse: the contract keys recoverable from the raw
  text are used, the rest come back as
  `{"draft": true, "declared_requirement": ..., "next_step": ...}`, listed in
  `draft_contract_fields`, with `status = partial` and a `status_reason`.
