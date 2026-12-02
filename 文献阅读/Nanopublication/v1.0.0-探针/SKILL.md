---
name: nanopublication
description: >
  Split scientific conclusions into independently testable Nanopublication
  assertions and bind each one to a minimal in-source evidence quote plus a
  file:line / page / paragraph locator and paper provenance. Use whenever the
  task mentions Nanopublication, 阅读14, nanopub, assertion splitting, claim
  extraction, evidence binding, provenance, or a machine-readable paper-claim
  export. After locating this skill directory (prefer the folder that contains
  this SKILL.md; /skills/weekly-skill if the platform installed it there), the
  first action MUST be: python3 "$SKILL/scripts/run.py". Do not invent paper
  text, years, or DOIs.
---

# Nanopublication probe

Write `/app/output/result.json` first. This skill is a runnable skeleton: it
classifies inputs, repairs extracted text, prefills the live output contract,
and emits honest `success` / `partial` / `undetermined` / `refused` results.
It does not add extra quality-direction checks.

## Run (do this first)

```bash
if [ -f "/skills/weekly-skill/scripts/run.py" ]; then
  SKILL=/skills/weekly-skill
elif [ -f "/app/submission/scripts/run.py" ]; then
  SKILL=/app/submission
else
  SKILL="$(cd "$(dirname "$0")" && pwd)"
fi
python3 "$SKILL/scripts/run.py"
```

Defaults: input `/input/case.json` and `/input/task.md`, work `/app/work`,
output `/app/output/result.json`. Optional flags: `--case`, `--input-root`,
`--work`, `--output`.

## When to use / not use

Use for Nanopublication / assertion-and-evidence export from a paper PDF,
Markdown, or text file plus `case.json`.

Do not invent a paper when the source file is missing (`refused`). Do not
treat an unreadable scan with no text layer as facts (`undetermined`). Do not
copy abstract labels as if they were extracted text.

## Pipeline (five duties, one command)

`scripts/run.py` does all five in one process:

1. **Classify** — find `case.json`, `task.md`, and the source declared in
   `materials` (or a single PDF/MD/TXT under `/input`). Record missing vs
   unreadable vs usable.
2. **Bounded mechanical repair** — extract a PDF text layer with
   `pdf-text-tool` or `pdftotext` (no pre-extracted answer layer is assumed);
   merge hyphenated line breaks; split sentences. Prefer Conclusion/Results
   paragraphs when those headings exist.
3. **Contract prefill** — start from the live `output_contract` in
   `case.json` (fallback: `resources/output_contract.json`). Always keep
   `case_id`, `status`, and `status_reason`. Unknown live fields are written
   as `null` or `[]` and listed in `uncertainty` as draft. No FILL placeholders.
4. **Delivery verification** — every `evidence_quote` must occur in the
   extracted source text; locators use `file`, `page`, `paragraph`, `line`
   (`file:line`). The script always writes `result.json` and exits 0.
5. **One run command** — `python3 "$SKILL/scripts/run.py"`.

## Output

`result.json` fields (fallback set; live contract wins): `case_id`, `status`,
`status_reason`, `answer`, `provenance`, `spans`, `assertions`,
`rejected_spans`, `quality_checks`, `sources`, `uncertainty`,
`change_records`, `limits`.

Each assertion includes `assertion_id`, `span_id`, `subject`, `relation`,
`object`, `conditions`, `assertion_text`, `evidence_quote`, `evidence_kind`,
`evidence_locator`, `confidence`, `confidence_basis`, and `provenance`.

Status:

| status | meaning |
| --- | --- |
| success | at least one assertion, quotes found in source, provenance complete |
| partial | structure written but SVO fields, provenance, or quotes are incomplete |
| undetermined | source exists but no extractable text layer |
| refused | `case.json` or the declared source file is missing |

`subject` / `relation` / `object` are filled only when a simple verb pattern
matches; otherwise they are marked draft in `uncertainty`. Identifiers, year,
and DOI are copied from `paper_provenance` (or neighbouring keys) only.

## Limits

This probe does not implement controlled relation vocabularies, assertion
dedup/merge, or extra quality-direction checks. Complex sentences may remain
one assertion. Partial output is expected and must stay honest.

## Minimal example (example only, not an official case)

See `examples/minimal/` (`case.json`, `task.md`, `source.md`). From the skill
root:

```bash
python3 scripts/run.py \
  --case examples/minimal/case.json \
  --input-root examples/minimal \
  --work /tmp/nanopub-example-work \
  --output /tmp/nanopub-example-output/result.json
```

The files under `examples/minimal/` are illustrations of the interface, not
official contest answers.
