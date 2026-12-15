---
name: clause-provenance
description: >
  Reassemble editor-flagged passages (E01..E0n) by copying clauses that already
  exist in the same passage. Use when a scientific Word or Markdown manuscript
  must become drop-in replacements plus a provenance checklist, and no new
  wording may be introduced. Runs python3 /skills/weekly-skill/scripts/assemble.py.
  Does not paraphrase, and does not turn a plan, example, or explanation into
  completed research.
---

# clause-provenance

Upstream provenance for a fidelity rewrite. The replacement is a reordering of clauses copied from the same numbered paragraph. Words that are not already in that paragraph are rejected and the original paragraph is kept.

Install path: `/skills/weekly-skill`.

```bash
python3 /skills/weekly-skill/scripts/assemble.py
```

Explicit paths:

```bash
python3 /skills/weekly-skill/scripts/assemble.py \
  --input /input --work /app/work --output /app/output
```

Defaults are `/input`, `/app/work`, and `/app/output`. The script always writes `/app/output/result.json`. Stdlib only (Python 3.8+). Rules: `references/provenance-rules.md`.

## Contract

`/input` holds `case.json` or `input.json`, plus the manuscript (`.docx`, `.md`, or `.txt`). A case may set `manuscript`, `expected_target_count`, and `output_contract`.

`/app/work/provenance.json` is the same payload as the output, kept as the run record.

`/app/output/result.json` contains `case_id`, `result`, `evidence`, `status`, `uncertainties`, and every `output_contract` field. `result.passages[]` has `target_id`, `replacement`, and `fidelity_checklist`. The checklist lists each source clause and one action: `locked_copy`, `keep`, `strip_lead`, `drop_leadin`, `drop_duplicate`, `move_front`, `retain`, or a `reverted_*` action. `status` is `成功`, `部分完成：…`, or `失败：…`. Missing inputs stay `失败` and still write the file.

## What the agent may change

Do not paraphrase. Do not add a number, citation, hedge, or status word. Run the script. If a highlighted span still reads badly, the only legal edit is one the script already knows: drop an exact duplicate clause, strip a closed lead-in, or move one number-bearing clause in front when that move does not cross a negation or a citation. Then run the script again. A failed proof restores the original paragraph.

Yellow-highlighted runs, and `[[...]]` spans in Markdown, are the only editable text. Characters outside them are copied through. Unnumbered paragraphs are locked. Word comments are recorded in `evidence` and are not applied as edits. C01 E01, or any paragraph with no safe copy-edit, stays verbatim; that retention is a completed decision, not a missing replacement.

## Limits

The script cannot invent a smoother synonym. A lead-in that contains a number or a negation is kept. A citation clause is not moved. Decimal points are not sentence breaks. This does not claim a rubric score.
