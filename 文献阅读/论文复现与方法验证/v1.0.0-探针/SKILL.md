---
name: paper-repro-verify
description: >
  Run up to two candidate numerical methods shipped with a paper-reproduction
  case, compare their measured metrics with paper-declared values and
  pre-declared tolerances, snapshot the actual runtime environment, and write
  result.json with every output_contract field plus case_id. Explicitly register
  missing original repositories or datasets instead of skipping them. Use when
  asked to reproduce a paper, verify a method, check metrics against a tolerance,
  or attribute differences between package code and paper tables.
---

# paper-repro-verify

Deterministic skeleton for the "parameter / code / metric check and difference attribution" sub-scene. It runs the methods that are actually in the case package. It does not invent missing author code, physical experiments, or a full PMLB reproduction.

## When to use

- The case asks to verify paper metrics, restore parameters, or attribute a mismatch.
- Input is `/input/case.json`, `/input/task.md`, and the materials that came with the case.
- Work in `/app/work`. Final files go under `/app/output`.

## One command

From the installed skill root (official install path is `/skills/weekly-skill`):

```bash
python3 /skills/weekly-skill/scripts/run.py
```

If the skill is loaded from another directory:

```bash
python3 scripts/run.py --input /input --work /app/work --output /app/output
```

The script exits 0 when it has written `/app/output/result.json`. A partial result is normal; do not replace measured numbers with guessed official answers.

## Pipeline (five responsibilities, one process)

1. **Classify.** Read `case.json` and `task.md`. Inventory input files. Recover paper claims (value + tolerance) with `file:line` locators. Identify up to two candidate `.py` methods and any tabular data.
2. **Bounded mechanical repair.** Snapshot the real environment. Pass a discovered data file with `--data` / `--out` when present. If a method rejects those flags, retry the script as-is. Do not fabricate software state or scientific values.
3. **Delivery check.** Require `/app/output/result.json`. Also write `environment.json`, `comparison.json`, and `reproduction_report.json` as supporting artifacts.
4. **Contract prefill.** Copy every field named in `case.json`'s `output_contract`, plus `case_id`, `status`, `sources`, `uncertainty`, and `changes`. Fill what was measured. If a field cannot be determined, write the measured fact and mark it `draft`. Never write `FILL` or `PLACEHOLDER`.
5. **One run command.** The command above is the whole pipeline.

## Inputs and outputs

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id`, `output_contract`, optional path hints |
| `/input/task.md` | Task wording for this case |
| other files under `/input` | Paper text or PDF (no pre-extracted answer layer), candidate methods, data |
| `/app/output/result.json` | Required. All original `output_contract` fields and `case_id` |
| `/app/output/environment.json` | Actual interpreter and present packages |
| `/app/output/comparison.json` | Measured vs claimed metrics |

`status.state` is `success`, `partial`, `cannot_judge`, or `refused`, with a reason. Missing original data or repository is listed under `uncertainty`, not treated as if it had been run. `reading_result.limits` states what the result does not cover.

## Exceptions

- Missing `case.json` or `task.md`: still write a partial `result.json` and record the gap.
- Fewer than two methods, a crash, a timeout (60s each), or no parseable number: compare what exists and mark limits.
- PDF with no pre-extracted text: try `pdftotext`; if that tool is missing, record the failure and continue with other files.
- Conflicting paper / code defaults: keep both, tag `paper_explicit` vs `inferred_from_code`. Do not silently pick a convenience value.

## Minimal example (illustrative only)

Example input (not an official case): `case_id=fixture-example-not-official`, two package methods, a short paper table with tolerances, and a reserved missing original repository.

Example `result.json` shape after the command (numbers and locators come from the actual run, not from this paragraph):

```json
{
  "case_id": "fixture-example-not-official",
  "reading_result": {"conclusion": {"grade": "partially_reproducible"}, "limits": ["..."]},
  "sources": [{"kind": "paper_claim", "locator": "paper.md:21"}],
  "status": {"state": "partial", "reason": "honest partial"},
  "uncertainty": [{"class": "missing_or_unreported"}],
  "changes": [{"what": "pass discovered data file to candidate methods via --data/--out"}]
}
```

This block is an example. Do not submit it as a formal case result.
