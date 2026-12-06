---
name: latest-literature-tracking
description: >
  Run a literature subscription as an executable incremental tracking chain.
  Reads /input/case.json and task.md plus the local snapshot, current import
  and metadata responses, resolves a window with an explicit [start, end)
  rule and UTC normalisation, compares against the last snapshot, keeps a
  persistent watermark and identity registry, merges and suppresses alerts,
  classifies version-chain migrations (preprint, published, revised,
  correction, retraction), and writes /app/output/result.json with every
  output_contract field, case_id, an honest status, sources, uncertainty,
  change records and a replayable run record. Does not call live indexes and
  makes no global novelty claim. Use when the task is incremental literature
  discovery, snapshot replay, deduplication or alerting rather than a one-shot
  topic search or a full-text review.
---

# Latest literature tracking

**Fallback guarantee — read this first.**

> If the tracking stage fails for any reason, the script still writes the complete parent-shaped result.json with status partial and exit code 0.

## One command

```bash
python3 /skills/weekly-skill/scripts/run.py
```

If the skill is not installed at `/skills/weekly-skill`, run `python3 scripts/run.py` from the directory that contains this `SKILL.md`.

The script uses `/input`, `/app/work`, and `/app/output` when those paths exist. Override with `INPUT_DIR`, `WORK_DIR`, or `OUTPUT_DIR` only for local checks.

## Three steps

1. **Run the chain.** `python3 /skills/weekly-skill/scripts/run.py`. It writes a complete `status=partial` artifact first, then upgrades it in place once the tracking stage succeeds, so a killed process never leaves a missing or truncated file.
2. **Replay it when you need to check.** `python3 /skills/weekly-skill/scripts/recheck.py` re-derives every identity decision and every count from the raw inputs, checks the count identity and the delivery registry, and prints `PASS` or `FAIL` with a diff list.
3. **Read the artifact.** `/app/output/result.json` is already complete: `case_id`, every `output_contract` field, `status`, `sources`, `uncertainty`, `change_records`, plus `run_record`, `delivery_log`, `increments`, `chains`, `alerts` and `review_queue`. Fill any remaining gaps from the local materials only.

Do **not** run a free-form web search. Do not call live Crossref, EuropePMC, or publisher APIs. Do not invent papers, citation counts, or software state. Alerts are tracking notices, not scientific conclusions.

## What the chain does

The command is one process with these jobs:

1. **Classify.** Read `case.json` and `task.md`. Collect local material paths. Sort records into previous snapshot, current import, and local metadata responses. Unreadable files and drifted record shapes become `degraded_sources[]` and the run continues.
2. **Resolve the window.** `case.json` `window` → a parseable window in `task.md` → the previous watermark end → honest unknown. Offsets are normalised to UTC. The boundary rule is written into the artifact as `window_rule = "[start, end)"`: an entry exactly at `end` belongs to the next window.
3. **Compare against the snapshot.** Normalize DOI, arXiv and title typography; merge records that share an identity; classify each identity as new, updated, backfill (dated before the window start and absent from the snapshot), already seen, or excluded.
4. **Build the version chain.** Keep `preprint → published → revised → correction → retracted` per identity with an explicit migration and a rule id (`CHAIN-NEW`, `CHAIN-VENUE`, `CHAIN-VERSION`, `CHAIN-RETRACT`, `CHAIN-CORRECT`, `CHAIN-EXCLUDE`).
5. **Merge and suppress alerts.** One alert per identity per kind per window; multi-source members merge into it; anything already in the delivery registry becomes a suppressed duplicate instead of a second delivery.
6. **Persist and record.** Update `/app/work/tracker_state.json` (watermark, identity registry, delivery registry, run history) and write `run_record` plus `delivery_log` so any single increment can be recomputed offline.
7. **Contract prefill.** Copy every `output_contract` field into `result.json`. Known values are filled from the run; unknown fields are marked `draft`. There are no `FILL` placeholders.

## Identity keys

In order: lowercase DOI (`doi.org` / `doi:` prefixes stripped), then arXiv id, then normalized title plus first-author surname. Records that share any of these keys are one work. The full definition, including the gray-zone arbitration rules, is in `resources/dedup_rules.md`.

## Output

The main file is `/app/output/result.json`. It always includes `case_id`, `status`, `sources`, `uncertainty`, `change_records`, and the fields named in `output_contract`. When the contract uses this topic's names:

- `检索结果` — `subscription`, `window`, `window_rule`, `candidates`, `ranking`, `increments` (`new`, `updates`, `backfill`, `suppressed_duplicates`, `already_seen`, `exclusions`), `exclusions`, `alerts`, `alerts_by_kind`, `suppressed_duplicate_delivery`, `alerts_suppressed_count`, `review_queue`, `human_review_item_count`, `missing_fields`, `counts`, `delivery_log`, `run_record`.
- `证据记录` — `query`, source files, `dedup_rules`, `dedup_key_version`, per-item decisions with `file:line`, `chains[]`, and `method` (name plus `boundary.not`, `boundary.comparison_objects`, `boundary.limits`).
- `状态说明` — completed work, incomplete work, conflicts, `empty_window`, `degraded_sources`, `window_continuity`, `tracking_state`, parse errors. Status is `success`, `partial`, or `failed`.

Identity totals always satisfy `new + updates + backfill + already_seen + exclusions == current_identities`.

## Validation

`python3 /skills/weekly-skill/scripts/selftest.py` builds ten synthetic fixtures in a scratch directory, runs the real entry point and the replay tool over each, and checks the fallback path with the tracking module removed. It prints `PASS n/n` or exits 1. The fixtures are illustrative and synthetic; none of them is an official case.

## Limits

- Official evaluation uses hidden cases. This package contains no official answers.
- Local metadata files may be used when present. Live remote coverage and global "latest publication" claims are out of scope.
- The skill does not write reviews, does not parse a PDF into a substitute paper record, and does not schedule unauthorized crawls.
- `resources/subscription.template.json` and `resources/dedup_rules.md` are reusable configuration and rule definitions, not case inputs.
