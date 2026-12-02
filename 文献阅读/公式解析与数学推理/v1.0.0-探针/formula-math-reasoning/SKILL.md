---
name: formula-math-reasoning
description: >
  Parse scientific formulas from provided publisher XML / MathML, emit
  structured LaTeX with source IDs, a variable table that only uses
  definitions found in the source, derivation steps when the text has
  them, and numerical checks only when the source itself supplies a
  closed form and numbers. Use when /input/case.json and task.md ask
  for formula parsing, variable explanation, derivation, or
  recalculation under Harbor weekly-skill evaluation. Not for inventing
  missing formulas, filling unknown values with 0, or guessing symbol
  meanings from common knowledge.
---

# formula-math-reasoning

A runnable skeleton for formula parsing and modest mathematical checks.
Land `/app/output/result.json` first; a honest `partial` is expected when
the source does not support a full derivation or recalculation.

## When to use

- The case has `artifacts/source-formulas.xml` and/or `artifacts/publisher-source.xml` (MathML kept, with source IDs).
- The task asks for structured LaTeX, a variable table, derivation steps, or a numerical check tied back to the paper.
- A snapshot has **no** formula objects: report `insufficient_evidence` / `partial`. Do not reverse-engineer a formula or write 0 for a missing value.

## One command

Run this first, then inspect `/app/output/result.json` and `/app/work/classify.json`.

```bash
python3 /skills/weekly-skill/scripts/run_case.py \
  --input /input --work /app/work --output /app/output
```

If the skill is not at `/skills/weekly-skill`, run the same script from the skill root:

```bash
python3 scripts/run_case.py --input /input --work /app/work --output /app/output
```

Work directory is `/app/work`. Final files go under `/app/output`. Input is `/input/case.json` and `/input/task.md`. Read the real files; do not assume official case contents from labels.

## What the command does

1. **Classify** materials: formula XML present or missing (the C02-style missing-object branch), publisher XML, PDFs.
2. **Bounded extract**: walk MathML (`mfrac`, sub/superscripts, identifiers, fences, matrices). Convert structure to LaTeX. Keep source IDs. If a TeX annotation differs from the structural conversion, record the difference; do not silently overwrite.
3. **Variable table**: only definitions that appear in the source text (`X is ...`, `where X is ...`, `X 为/表示`). Mark `definition_kind=original` or `not_found`. Never fill a gap from common knowledge.
4. **Derivation and verification**: record derivation sentences when they exist in the source, with any stated assumptions. Recompute only a closed-form arithmetic expression whose numbers are written in the source. Otherwise leave `draft` / `insufficient_evidence`.
5. **Contract prefill and one write**: `result.json` includes `case_id`, every `output_contract` field, `status`, `sources`, `uncertainty`, and `change_records`. Evidence uses `file:line`. No `FILL` placeholders. Unknown contract keys get an honest draft object naming what was actually computed.

## Output

`/app/output/result.json` at least:

| Field | Meaning |
| --- | --- |
| `case_id` | From the case, never overwritten with an empty string |
| `formulas` | `source_id`, `latex`, evidence |
| `variable_table` | symbol, source definition, unit if written, `definition_kind` |
| `derivation_steps` | source sentences or an explicit insufficient-evidence row |
| `verification` | attempted or not; no fabricated 0 |
| `sources` / `uncertainty` / `status` / `change_records` | provenance and limits |

`status` is `success`, `partial`, or `insufficient_evidence`. If a contract uses other names (including Chinese aliases), the same values are copied onto those keys.

## Limits

- Official hidden cases are not pre-solved in this skill.
- PDFs, when present, are listed; this skeleton does not invent a pre-extracted PDF text layer. Prefer the provided XML formula nodes.
- Image blur, truncated formulas, ambiguous symbols, missing units, or a non-evaluable substitution are recorded in `uncertainty`, not patched with guesses.
- Standard library only. No network.

## Example (not an official case)

The bundled fixture under a local `input/` with `artifacts/source-formulas.xml` is **EXAMPLE ONLY**. Its output must not be treated as a hidden-case answer.
