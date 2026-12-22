---
name: method-run-compare
description: >
  Run the two candidate numerical methods shipped with a paper case,
  snapshot the actual Python environment, keep command logs, and compare
  measured metrics with pre-declared tolerances. Write
  /app/output/result.json with case_id and every output_contract field.
  Use when /input holds case.json, candidate scripts, and data. Run
  python3 /skills/weekly-skill/scripts/run.py first.
---

# method-run-compare

Downstream execution for paper numerical-method verification. The skill
runs the scripts that are actually in the package. It records the real
interpreter, command, return code, and parsed metric, then compares each
measured value with a pre-declared tolerance.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**` | Paper text, candidate methods, tabular data |
| `/app/work` | Run logs and parsed outputs |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/environment.json` | Actual interpreter and present packages |
| `/app/output/comparison.json` | Measured vs claimed metrics |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Find up to two candidate `.py` methods and one tabular data file.
2. Snapshot the actual Python version and imported scientific packages.
3. Invoke each method with `--data` / `--out`. If that invocation fails, retry the script as-is.
4. Parse JSON from the output file or stdout.
5. Extract pre-declared `value, tolerance` lines from the paper text.
6. Compare absolute delta with the declared tolerance. Do not widen a tolerance after seeing the result.
7. Write `result.json` early. A timeout, crash, or missing metric stays `partial`.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- This skill does not restore paper-vs-code parameter conflicts.
- Package methods are organizer-synthetic, not original-author code.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
