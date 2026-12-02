---
name: latest-literature-tracking
description: >
  Track a literature subscription against a previous local snapshot. Reads
  /input/case.json and task.md, compares organizer-local import or metadata
  files with the last snapshot, deduplicates by DOI, arXiv, or normalized
  title plus first author, and writes /app/output/result.json with every
  output_contract field, case_id, honest status, sources, uncertainty, and
  change records. Does not call live indexes or claim global novelty. Use
  when the task is incremental literature discovery, alerting, or snapshot
  replay rather than a one-shot topic search or a full-text review.
---

# Latest literature tracking

A minimal tracking chain: load the subscription and the previous snapshot, compare them with the current local import, emit an incremental list, and keep replayable evidence.

Do not treat an ordinary topic search as tracking. Do not call live Crossref, EuropePMC, or publisher APIs. Do not invent papers, citation counts, or software state. Alerts are tracking notices, not scientific conclusions.

## When to run

Run this skill whenever `/input/case.json` or `task.md` asks for new-literature discovery, a subscription update, incremental import comparison, deduplication of a window, or a replayable alert list.

Always run the command below first. Do not skip it in favor of a free-form web search.

## One command

```bash
python3 /skills/weekly-skill/scripts/run.py
```

If the skill is not installed at `/skills/weekly-skill`, run `python3 scripts/run.py` from the directory that contains this `SKILL.md`.

The script uses `/input`, `/app/work`, and `/app/output` when those paths exist. Override with `INPUT_DIR`, `WORK_DIR`, or `OUTPUT_DIR` only for local checks.

## Pipeline

The command is one process with five jobs:

1. **Classify.** Read `case.json` and `task.md`. Collect local material paths from the case and from files under `/input`. Sort records into previous snapshot, current import, and local metadata responses.
2. **Bounded mechanical repair.** Normalize DOI, arXiv, and title typography. Merge records that share a stable identity. Compare current identities with the snapshot. If the case states a window, record whether each date falls in, before, or after it; a missing date is left unknown.
3. **Delivery check.** Confirm `result.json` has `case_id`, the contract fields, and an honest status.
4. **Contract prefill.** Copy every `output_contract` field into `result.json`. Known values are filled from the run. Unknown fields are written as measured facts and marked `draft`. There are no `FILL` placeholders. Evidence uses `file:line` when the line can be found.
5. **One run command.** The command above is the only entry point.

## Identity keys

In order: lowercase DOI (with `doi.org` / `doi:` prefixes stripped), then arXiv id, then a normalized title plus first-author surname. Records that share any of these keys are one work. A typographic reprint in the same window is suppressed, not alerted again.

## Output

The main file is `/app/output/result.json`. It always includes `case_id`, `status`, `sources`, `uncertainty`, `change_records`, and the fields named in `output_contract`. When the contract uses this topic's names, those fields are:

- `检索结果`: candidates, ranking, increments (`new`, `updates`, suppressed duplicates, already seen), alerts, missing metadata, and counts.
- `证据记录`: query, source files, dedup rule, and a per-item decision with `file:line`.
- `状态说明`: completed work, incomplete work, conflicts, empty-window flag, parse errors. Status is `success`, `partial`, or `failed`.

A partial result is written as soon as the structured object can be built. It states what is missing.

## Limits

- Official evaluation uses hidden cases. This package contains no official answers.
- Local metadata files may be used when present. Live remote coverage and global "latest publication" claims are out of scope.
- The skill does not write reviews, does not parse a PDF into a substitute paper record, and does not schedule unauthorized crawls.
- Re-running the same local inputs is idempotent: the same increment list is produced, with no second alert stream.

## Example (illustrative only)

Example input, not an official case: `/input/case.json` names a previous snapshot and a current import; the current import repeats one already-seen DOI with different capitalization, upgrades one preprint to a version with a DOI, and adds one new DOI plus a typographic duplicate of that new DOI. The expected shape of `/app/output/result.json` is an increment list that keeps the new work, records the version update, and suppresses the typographic duplicates, each with a `file:line` locator. Do not treat this paragraph as a scored result.
