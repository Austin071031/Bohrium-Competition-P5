# Contract: input, output and runtime paths

## Runtime paths

| Role | Path |
| --- | --- |
| input | `/input/case.json`, `/input/task.md`, and the material files under `/input` |
| work | `/app/work` |
| output | `/app/output/result.json` (+ `evidence_matrix.csv`, `run_report.md`) |
| installed skill | `/skills/weekly-skill` (fallback `/app/submission`, then this file's directory) |

## Input

The case envelope is read schema-agnostically. Recognised aliases (any depth,
case-insensitive):

- id: `case_id`, `caseId`, `id`, `case`, `name`
- question: `research_question`, `question`, `topic`, `objective`, `aim`, `title`
- contract: `output_contract`, `contract`, `expected_outputs`, `required_fields`
- materials: `materials`, `records`, `sources`, `documents`, `files`, `candidates`
- constraints: `constraints`, `time_range`, `language`, `inclusion`, `exclusion`
- comparison fields: `comparison_fields` (top level or under `constraints`)

Material files may be PDFs (read with no pre-extracted answer layer), plain text,
metadata JSON, or office files with a `.txt` sidecar.

## Output

`result.json` carries:

1. every key named by the case `output_contract` (mapped where the skill can map
   it, otherwise an explicit `{"draft": true, "status": "unavailable", ...}`);
2. `case_id` and `research_question`;
3. the review sections listed in `SKILL.md`;
4. `contract_map`, which records for each contract key whether it was mapped or
   unavailable.

`results/` is never created by the skill. The skill itself is text-only.

## Non-negotiables

- No network, no live databases, no model calls inside the pipeline.
- No fabricated paper, quote or locator: the gate rejects a quote that is not
  verbatim in its named source or not on its recorded page.
- Metadata-only material is provenance, never quotable evidence.
- Missing material, undecidable items and run failures are reported separately
  in `run_status.status_breakdown`.
