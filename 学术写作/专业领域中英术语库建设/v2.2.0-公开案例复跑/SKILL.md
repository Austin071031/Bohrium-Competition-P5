---
name: term-evidence-gate
description: >
  Build, audit and maintain a bilingual Chinese-English terminology library
  for a declared scientific domain or sub-field from local source materials,
  gating every entry on traceable evidence: complete pairing, a recorded
  short quote that occurs verbatim in the named source file, a file:line
  locator whose line contains that quote, a recorded read scope, a typed
  support (definition / bilingual_mapping / term_usage), and a mechanical
  concept check. Covers all three public modes: build a new table from source
  cards and a brief, audit an existing table row by row against its cited
  sources, and maintain an old table by applying recorded change requests
  with stable IDs, a changes ledger and every incoming row accounted for.
  Use when /input holds case.json (or input.json) plus source cards,
  existing-library.json / existing-evidence.json and optional
  change-requests.json, and the expected products are terms.json,
  pending.json, sources.json, evidence.json, changes.json, run-log.json,
  summary.md and result.json under /app/output. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Never invent a term, a
  quote, a locator, a definition or a change; rows that fail a gate go to
  pending.json with a typed reason; an access-limited source licenses nothing.
---

# term-evidence-gate

Evidence-first construction, audit and maintenance of a bilingual term
library. The evidence gates — not the extractor, not the quantity target —
decide what enters `terms.json`. Every rejected candidate is still reported,
in `pending.json`, with the gate that stopped it and why.

Install path on Harbor: `/skills/weekly-skill` (bundle root is the skill
root). One command, no flags on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Explicit paths for local runs and the synthetic examples:

```bash
python3 scripts/run.py \
  --input examples/synthetic/build --work /tmp/work --output /tmp/out
```

Defaults are `/input`, `/app/work`, `/app/output`. Standard library only
(Python 3.8+), offline. The script always writes all seven contract files
plus `result.json`, exits 0 for any input (including an empty or malformed
input directory), and records what it could not complete.

## Running contract (Harbor)

- **Input**: `/input/case.json` or `/input/input.json` (mode is read from
  `mode` / `task_type`; defaults to `build`). If the input root has no case
  file, every nested `cases/*/input.json` is run and written under
  `/app/output/<case_id>/`. `build` expects a brief plus `sources.json` and
  source-card files. If a card file is absent but `sources.json` carries
  excerpts, those excerpts are the readable text. `audit` additionally reads
  `existing_library` and `evidence_file`. `maintain` additionally reads
  `change_requests`. Relative paths are resolved against the directory of
  the case file, then `/input`. Control files never count as sources.
  Uncovered `concept_themes`, `themes` or `scope` entries go to pending.
- **Work**: `/app/work` is created if absent; nothing precious is stored
  there yet (reserved for scratch runs).
- **Output**: `/app/output/` receives `terms.json`, `pending.json`,
  `sources.json`, `evidence.json`, `changes.json`, `run-log.json`,
  `summary.md` and `result.json`. `result.json` contains `case_id`, the
  `output_contract` block copied from the case file with every key kept and
  `case_id` / `files_written` added, artifact paths, counts, `quantity_gap`,
  and honest `status` / `outcome` (`partial` whenever any uncertainty,
  pending item, unread source, gap or refused request is recorded).
- **Raw output and human revision**: after the eight artifacts are written, byte-identical copies are placed under `raw/` and `manual-revisions.json` records `actor: "none"` with empty `edits` (append entries with `actor: "human"` only when a person edits a row).
- **Controlled comparison**: `run-log.json` and `result.json` carry a `comparison` block produced on the same inputs, same Python runtime and same offline budget: a no-gate extraction arm vs the gated pipeline (pairs emitted, wrong-concept pairs, pairs from unlicensed sources, traceable share, duration). `scripts/compare.py` runs both arms across every example and writes `examples/comparison/results.json`.
- **Credentials**: no account, token, password or key is read or written.

## The seven ordered gates

Each candidate or existing row is checked in this order; the first failure is
the recorded gate and reason. Passing a gate is not permission to skip the
next one.

| # | Gate | Fails when |
| --- | --- | --- |
| G1 | `pair_complete` | Chinese or English form is empty after trimming |
| G2 | `evidence_present` | No quote or locator recorded, or the named source is not in this case |
| G3 | `quote_verified` | The quote is not a literal substring of the named source file after whitespace folding |
| G4 | `locator_present` | Locator is not `file:line`, or that line does not contain the quote |
| G5 | `scope_recorded` | The source has no `read_scope`, or its status is not `read` (`access_failed` / `missing` / `unread` license nothing) |
| G6 | `support_typed` | The excerpt neither pairs the two forms nor states a definition (keyword occurrence alone is not a mapping); and the quote does not attest either form in context |
| G7 | `concept_match` | The pair hits the mechanical mismatch table in `references/gating-rules.md` (direction / quantity / object swaps) |

`support_type` is recorded on every evidence row: `definition` (the excerpt
pairs the forms and continues with a definitional clause), `bilingual_mapping`
(the excerpt pairs the forms, no definition stated) or `term_usage` (an
existing row whose excerpt attests one-language usage only; mapping carried
from the incoming table and flagged for human review).

## Three modes, one pipeline

1. **build** — candidates come from bilingual patterns in source cards
   (`中文（English）`, `中文（English，简称ABBR）`, `English (中文)`, `中文 [English]`, `中文 / English`, optional `英語：`/`English:` language labels, `又譯` Chinese variants folded into `aliases`), rejecting unit-like captures such as `m2/g`, plus any
   case-carried candidates. A definition is extracted only from a
   definitional clause in the same quote; if none is stated, `definition` is
   left empty and `definition_status` is `not_stated_in_excerpt` rather than
   invented. Identical forms, English plural forms and the single `积` variant
   (`孔容` / `孔容积`) are merged into one row with the folded form as an
   alias and a `merge` entry in `changes.json`.
2. **audit** — every row of `existing-library.json` is re-checked gate by gate
   against its cited evidence and source file. Clean rows keep their stable
   `term_id` and are marked `review_status: reverified`; failed rows move to
   `pending.json` with a `hold` change carrying before/after. A duplicate word
   form is folded into the kept row (alias + `merge` change) rather than kept
   twice or left pending. One `verify` change per clean row is recorded.
3. **maintain** — runs the audit pass, then applies each entry of
   `change-requests.json` and accounts for every result under `request_id`:
   - `check` — re-verifies the named row(s) and records `revise` (collected)
     or re-checks a pending row (kept pending, reason restated);
   - `merge` — folds the second row into the first, keeps the first ID, adds
     the folded form to `aliases` (also resolving synonym IDs from the
     library, e.g. `孔容积` → `孔容`), records `before` / `after`;
   - `add` — looks for local evidence for the requested term; if a verified
     local pair exists it is added with full gating; if the theme is already
     pending the existing pending row is linked; otherwise the request is
     `refused` with a reason and never invented;
   - `note` — records the effect of access-limited sources as a documented
     `note` change, listing unread sources;
   - `same_paper` — groups entries that share a `work_id` and records that
     they are not independent works; no second quote is invented;
   - unknown kinds are `refused` with the request text preserved.
   The new version number is `library_version_to` from the case or bumped
   minor (`1.0.0` → `1.1.0`). Every old row has exactly one disposition in
   `result.json` (`retain` / `merge` / `revise` / `hold`), reported in
   `run-log.json` as `disposition_coverage`; `ledger_balanced` is true only
   when the counts balance.

## Identity and provenance

- New-build term IDs are content-derived (`TERM-` + eight hex characters of
  `sha1(zh|en)`), stable across reruns and merges.
- Existing rows keep their `term_id`; a merge keeps the destination ID and
  records the folded ID under `merged_from`, so old citations still resolve.
- Evidence IDs are `EV-<source>-L<line>` for new extraction and keep the
  existing `evidence_id` on audit/maintain. Each evidence row also carries
  `excerpt_id`, `source_id`, `quote`, `locator`, `read_scope`,
  `support_type`, `concept_note`, `verified`, and `term_ids`.
- `sources.json` groups entries sharing one `work_id` / `literature_id` via
  `same_paper_entries`; two entries of one paper are not counted twice. Each
  source carries `language`, `link`, `read_scope`, `status`, `sha256` and the
  limited `excerpts` actually cited.
- `run-log.json` records mode, versions, times, duration, model/tools,
  `network_used: false`, input file list, candidate count, per-gate block
  counts, request outcomes, dispositions, human revision (`none`), known
  limitations and incomplete items.

## What it will not do

- It does not search the web and does not claim a retrieval step it did not
  perform; `reading_condition` / `network_policy` are copied honestly.
- It does not pad toward `target_term_count`; `quantity_gap` and
  `summary.md` name the gap in words.
- It does not invent a quote, locator, definition or alias; does not place an
  editorial paraphrase in `quote`.
- It does not treat keyword occurrence alone as proof of a mapping.
- It does not claim academic review or third-party verification:
  `review_status` stays `draft` / `reverified`; `collected` is editor status.
- It does not split a semantic mismatch outside the small mechanical table;
  those pass and are marked as local usage only, for human review.

## Failure handling

- Missing or malformed `case.json`: runs with defaults, writes all files,
  records the error in `incomplete` / `uncertainties`, `status: partial`.
- Missing source file, declared `access_failed` / `missing` / `unread`:
  that source licenses nothing; dependent rows go to pending via G5.
- Empty input directory: all eight files written, `status: partial`,
  explicit note that no sources were found.
- Refused or partial change request: recorded in `changes.json`, counted in
  `request_outcomes`, listed in `incomplete`.
- Concept table hit: row to pending via G7 with the mismatch text.
- Output collisions: output directory is created if absent; previous files
  are overwritten atomically per file.

## Files in this bundle

| Path | Role |
| --- | --- |
| `SKILL.md` | This contract |
| `SUBMISSION.md` | Three-part review statement (好任务 / 好作品 / 好效果) |
| `README.md` | Quick start, layout, limits |
| `CHANGELOG.md` | Version history (v2.2.0 over v2.1.0) |
| `GITHUB_URL.txt` | Public link to this bundle |
| `scripts/run.py` | Single stdlib executor: input loading → verification gates → merge/ledger → contract outputs |
| `scripts/baseline.py` | Baseline arm for the controlled comparison: same loader and extractor, no evidence gates |
| `scripts/compare.py` | Runs both arms on all examples and writes `examples/comparison/results.json` |
| `scripts/selfcheck.py` | 121-assertion offline self-check over the examples, mutated copies, raw snapshots and comparison |
| `references/gating-rules.md` | Gate order, support types, mismatch table, merge rules, request decision order |
| `references/output-contract.md` | Exact field shapes for the eight artifacts |
| `examples/synthetic/build/` | Labeled synthetic build case (not an official case) |
| `examples/synthetic/audit/` | Labeled synthetic audit case with a 7-row old table |
| `examples/synthetic/maintain/` | Labeled synthetic maintain case with 6 change requests |
| `examples/synthetic/hypothesis/` | Labeled synthetic maintain case where a local quote promotes a pending row |
| `examples/domain-materials/` | Real Chinese Wikipedia excerpts (CC BY-SA 4.0) packaged offline: 8-term build example |
| `examples/comparison/results.json` | Recorded controlled comparison for both arms on all five examples |

Run the self-check:

```bash
python3 scripts/selfcheck.py
```

Reuse on a new case: point `--input` at the new case directory; provide
`case.json` and `sources.json` plus source files, and optionally
`existing-library.json`, `existing-evidence.json`,
`change-requests.json`. No code changes are required for a new declared
domain or sub-field.
