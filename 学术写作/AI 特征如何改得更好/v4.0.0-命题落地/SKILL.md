---
name: proposition-land
description: >
  Rewrite editor-flagged passages (E01..E0n) by landing abstract stance on a
  proposition already present in the same numbered paragraph. Use when a
  scientific Word or Markdown manuscript must become drop-in replacements plus
  a fidelity checklist. Runs python3 /skills/weekly-skill/scripts/land.py.
  Does not invent facts, and does not turn a plan, example, or explanation
  into completed research.
---

# proposition-land

The replacement keeps the numbered paragraph and rewrites only the highlighted span. Abstract background, inflation, and overclaim are removed or compressed so the paragraph states the concrete proposition it already contains.

Install path: `/skills/weekly-skill`.

```bash
python3 /skills/weekly-skill/scripts/land.py
```

Explicit paths:

```bash
python3 /skills/weekly-skill/scripts/land.py \
  --input /input --work /app/work --output /app/output
```

Defaults are `/input`, `/app/work`, and `/app/output`. The script always writes `/app/output/result.json`. Stdlib only (Python 3.8+). Rules: `references/landing-rules.md`.

## Contract

`/input` holds `case.json` or `input.json`, plus the manuscript (`.docx`, `.md`, or `.txt`). A case may set `manuscript`, `material.path`, `expected_target_count`, and `output_contract`.

`/app/work/landing.json` is the same payload as the output, kept as the run record.

`/app/output/result.json` contains `case_id`, `result`, `evidence`, `status`, `uncertainties`, and every `output_contract` field. `result.passages[]` has `target_id`, `replacement`, and `fidelity_checklist`. The checklist lists `actions`: `locked_copy`, `retain`, `strip_lead`, `drop_background`, `compress_inflation`, `drop_overclaim`, `drop_overclaim_clause`, `compress_overclaim`, or `reverted_fidelity`. `status` is `成功`, `部分完成：…`, or `失败：…`. Missing inputs stay `失败` and still write the file.

## What the agent may change

Run the script. Do not add a number, citation, object, or completed-study verb. If a highlighted span is still only stance after the script, the only legal edit is one the script already knows: drop a background or overclaim span when the same paragraph still has a concrete sentence, strip a closed lead-in, or compress inflation modifiers that are already in the span. Then run the script again. A failed fidelity check restores the original paragraph.

Yellow-highlighted runs, and `[[...]]` spans in Markdown, are the editable text. Characters outside them are copied through. A numbered paragraph with no highlight is edited as a whole. Unnumbered paragraphs are locked. Word comments are recorded in `evidence` and are not applied as edits. A paragraph that already states its route, plan, example, or finding stays verbatim; that retention is a completed decision.

## Limits

The script uses a closed list of background, inflation, and overclaim phrases. A stance sentence outside that list is kept. Decimal points are not sentence breaks. Comparison direction, hedges, plan markers, and constructed-example markers must survive, or the original paragraph is restored. This does not claim a rubric score.
