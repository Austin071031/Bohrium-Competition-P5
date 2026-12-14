---
name: term-evidence-gate
description: >
  Build a bilingual Chinese-English terminology table for a declared
  scientific sub-field by gating every candidate row on local evidence:
  a short original quote that actually occurs in the named source file, a
  specific locator, a recorded read scope and a concept-correspondence
  check. Use when the task supplies case materials (sources.json plus
  source cards or brief.json) and asks for terms.json, pending.json,
  sources.json, evidence.json, changes.json, run-log.json and summary.md.
  ALWAYS run python3 /skills/weekly-skill/scripts/run.py first.
  Never invent a term, a quote or a locator to reach a quantity target;
  rows that fail a gate go to pending.json with a typed reason.
---

# term-evidence-gate

Evidence-first construction of a bilingual term table. The gate, not the
extractor, decides what enters `terms.json`. Everything that fails a gate is
still reported — in `pending.json`, with the gate name that rejected it.

Install path: `/skills/weekly-skill`. One command, no flags on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Explicit paths, used by local checks:

```bash
python3 /skills/term-evidence-gate/scripts/run.py \
  --input fixtures/synthetic-c02 --work _work --output _out
```

Defaults are `/input`, `/app/work`, `/app/output`. Stdlib only, Python 3.8+.
The script always writes all seven contract files plus `result.json`, even
when nothing passes a gate, and exits 0. Read `result.json` to learn whether
the run is `complete` or `partial`.

## The five gates

Each candidate pair must clear all five before it may be listed as
`collected`. Order matters: the first failure is the recorded reason.

| # | Gate | Fails when |
| --- | --- | --- |
| G1 | `pair_complete` | Chinese or English form is empty after trimming |
| G2 | `quote_verified` | The recorded quote is not a literal substring of the named source file |
| G3 | `locator_present` | No `file:line` locator, or the line does not contain the quote |
| G4 | `scope_recorded` | The source has no read scope, or its status is not `read` |
| G5 | `concept_match` | The pair is on the mismatch list in `references/gating-rules.md` |

G2 is the gate that separates this skill from a regex extractor: the quote is
re-read from disk and compared, so a paraphrase, a memory of a paper that was
never opened, or a quote carried over from another case is rejected rather
than silently accepted.

## Identity

Term IDs are content-derived (`TERM-` plus eight hex characters of
`sha1(zh|en)`), so the same pair keeps the same ID across reruns, cases and
table merges. Evidence IDs are `EV-` plus the source ID and line number.
Rows that fail a gate keep the ID they would have had, so a later reviewer can
trace a rejection without re-deriving it.

## What it will not do

- It does not search the web, and it does not claim a retrieval step it did
  not perform.
- It does not treat two entries of the same paper as two pieces of evidence;
  `sources.json` groups them under one `literature_id` and marks the extras.
- It does not pad toward `quantity_target`. A short table with every row
  traceable is the intended outcome; `summary.md` names the gap in words.
- It does not claim academic review. `review_status` stays `draft`.

## Outputs

`/app/output/` receives `terms.json`, `pending.json`, `sources.json`,
`evidence.json`, `changes.json`, `run-log.json`, `summary.md` and
`result.json`. Field meanings and the exact shapes are in
`references/output-contract.md`. `result.json` carries `case_id` and the
`output_contract` block copied from the case file, plus honest counts.
