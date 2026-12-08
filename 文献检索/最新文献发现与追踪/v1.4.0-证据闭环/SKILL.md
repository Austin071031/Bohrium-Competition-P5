---
name: latest-literature-tracking
description: >
  Run a literature subscription as an executable incremental tracking chain.
  Reads /input/case.json and task.md plus the local snapshot, current import and
  metadata responses, resolves a [start, end) window whose origin is recorded,
  reads each source's own publication date field (never its index date), builds a
  union-find identity graph over DOI / arXiv / explicit relation /
  title+author+year edges, classifies every current identity into new, updates,
  backfill, already_seen or excluded, links retraction and correction notices
  back to the work they concern, merges alerts per identity per kind, and writes
  /app/output/result.json plus six evidence files under /app/output/evidence/.
  Does not query live indexes and makes no global novelty claim. Use for
  incremental literature discovery, snapshot diffing, deduplication or alerting
  rather than a one-shot topic search or a full-text review.
---

# Latest literature tracking

## Fallback guarantee - read this first

> If the tracking chain raises for any reason, the script still writes one
> complete, parent-shaped `result.json` with `status=partial` and exits 0, and
> never rewrites or upgrades a partial file afterwards.

## One command

```bash
python3 /skills/weekly-skill/scripts/run.py
```

When that command finishes, stop: do not hand-edit `result.json` afterwards.
If the skill is not installed at `/skills/weekly-skill`, run
`python3 scripts/run.py` from the directory that holds this `SKILL.md`.
Local checks may override the paths with `INPUT_DIR`, `WORK_DIR`, `OUTPUT_DIR`.

## Three steps

1. **Run the chain once.** It reads the local materials, resolves the window,
   diffs the snapshot, and writes `result.json` in one atomic write.
2. **Replay to check it.** Add `--verify`; it re-reads `result.json` plus the raw
   inputs, recomputes every decision and counter, and prints `PASS` or `FAIL`.
3. **Read the artifact.** `result.json` carries `case_id`, every
   `output_contract` field, `status`, `sources`, `uncertainty`, `追踪摘要`,
   `delivery_log`, `run_record`, `increments`, `alerts`, `chains` and
   `review_queue`; `evidence/` carries the manifest, window ledger, identity
   graph, change list, delivery log and replay steps.

## What it does

1. **Classify** snapshot / current / metadata files; drifted files go to
   `degraded_sources[]` and the run continues.
2. **Resolve the window**: `case.json` -> `task.md` -> watermark -> honest
   unknown, with `[start, end)` and a `continuity` object (prev_end,
   gap_seconds, status).
3. **Date each record** by source priority; index dates are a flagged last
   resort, never a publication date.
4. **Build identities** with union-find over DOI, arXiv, explicit relations and
   title+author+year; gray-zone pairs stay unmerged in `review_queue`.
5. **Classify and chain** into new / updates / backfill / already_seen /
   excluded, with `CHAIN-*` rule ids; notices link back to their work.
6. **Deliver** one alert per identity per kind; state only marks an alert
   `already_delivered`, it can never empty `alerts[]`.
7. **Record** `追踪摘要`, `provenance`, `baseline_gaps`, `date_policy`,
   `exceptions` and the six evidence files for replay.

## Limits

- Evaluation cases are hidden; this package contains no official answers.
- Local materials only: no HTTP, no model call, no subprocess, no live index
  coverage, no global "latest publication" claim.
- Alerts are tracking notices, not scientific conclusions.
