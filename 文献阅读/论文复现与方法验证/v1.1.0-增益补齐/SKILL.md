---
name: method-run-compare
description: >
  Run the two candidate numerical methods shipped with a paper case,
  snapshot the actual Python environment, keep command logs, restore an
  executable parameter table, attribute metric gaps, and grade the
  reproduction. Write /app/output/result.json with case_id and every
  output_contract field. Use when /input holds case.json, candidate
  scripts, and data. Run python3 /skills/weekly-skill/scripts/run.py first.
---

# method-run-compare

Downstream execution for paper numerical-method verification. The skill
runs the scripts that are actually in the package, then writes the
parameter table, missing-material checklist, log-backed attribution, and
graded conclusion into the same `result.json`.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**` | Paper text or PDF, candidate methods, tabular data |
| `/app/work` | Run logs, PDF text, parsed outputs |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/environment.json` | Actual interpreter, packages, data hash, paper seed |
| `/app/output/comparison.json` | Measured vs claimed metrics |
| `/app/output/parameter_table.json` | Paper-explicit and code-default values |
| `/app/output/attribution.json` | Gap categories with log and locator |
| `/app/output/report.json` | Materials, environment, parameters, logs, comparison, grade |
| `/app/output/runs/*.log` | Copied command logs for independent rerun |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Prefer `method*.py` scripts, then other `.py` files, and run at most two.
2. Snapshot the actual Python version, present packages, data sha256, and any paper seed.
3. Invoke each method with `--data` / `--out`. If that invocation fails, retry the script as-is.
4. Parse JSON from the output file or stdout.
5. Extract pre-declared `value, tolerance` lines with `file:line` locators.
6. Build an executable parameter table. Paper-explicit and code-default values stay side by side.
7. Register missing original repositories or datasets instead of skipping them.
8. Compare absolute delta with the declared tolerance. Do not widen a tolerance after seeing the result.
9. Attribute remaining gaps to implementation, missing material, parameter conflict, or environment.
10. Grade `reproducible`, `partially_reproducible`, or `not_reproducible`.
11. Write `result.json` early. A timeout, crash, missing metric, conflict, or missing original material stays `partial`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Package methods are organizer-synthetic, not original-author code.
- Paper seed is recorded and not injected into candidate scripts.
- No network. Missing original data is not downloaded.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
