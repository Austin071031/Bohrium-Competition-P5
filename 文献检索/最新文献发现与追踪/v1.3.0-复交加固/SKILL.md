---
name: latest-literature-tracking
description: >
  Run a literature subscription as an executable incremental tracking chain.
  Reads /input/case.json and task.md plus the local snapshot, current import and
  metadata responses, resolves a [start, end) window whose origin is recorded,
  reads each source's own publication date field (never its index date), builds
  a union-find identity graph over DOI / arXiv / explicit relation /
  title+author+year edges, classifies every current identity into new, updates,
  backfill, already_seen or excluded, links retraction and correction notices
  back to the work they concern, merges alerts per identity per kind, and writes
  /app/output/result.json with every output_contract field, case_id, an honest
  status, sources, uncertainty, change records and a replayable run record.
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

1. **Run the chain once.** `python3 /skills/weekly-skill/scripts/run.py`. It
   reads the local materials, resolves the window, diffs the snapshot, and
   writes `/app/output/result.json` in a single atomic write.
2. **Replay to check it.** `python3 /skills/weekly-skill/scripts/run.py --verify`
   re-reads `result.json` plus the raw inputs, recomputes every decision and
   counter, and prints `PASS` or `FAIL` with a diff list.
3. **Read the artifact.** It already contains `case_id`, every
   `output_contract` field, `status`, `sources`, `uncertainty`, `追踪摘要`,
   `delivery_log`, `run_record`, `increments`, `alerts` and `review_queue`.

## What it does

1. **Classify**: previous snapshot, current import, local metadata responses.
   Unreadable or drifted files become `degraded_sources[]`; the run continues.
2. **Resolve the window**: `case.json` -> `task.md` body -> watermark ->
   honest unknown. The origin is written to `window.source`; the rule is
   `[start, end)`.
3. **Date each record**: source-specific priority, with `date_used`,
   `date_field` and `date_source` on every candidate. Index dates are only a
   degraded last resort.
4. **Build identities**: union-find over DOI, arXiv, explicit preprint /
   revision relations, and title+author+year. Gray-zone pairs stay unmerged in
   `review_queue`.
5. **Classify and chain**: new / updates / backfill / already_seen / excluded,
   with `CHAIN-NEW/VENUE/VERSION/RETRACT/CORRECT/EXCLUDE`. Retraction and
   correction notices link back to the work and are never a new find.
6. **Merge and deliver**: one alert per identity per kind, input-determined.
   The state file only marks an alert `already_delivered`; it can never empty
   `alerts[]` or drop an increment.
7. **Record**: `追踪摘要` counters satisfy an explicit identity equation, and
   `run_record.source_digests` + `rules_version` make the run replayable.
8. **Restate, do not re-decide**: three read-only slots summarise counters the
   run already has - `检索结果.window.coverage` (declared vs parsed sources),
   `increments.new[].novelty_basis` (three lines restating the window slot, the
   failed prior match and the key rule), and
   `证据记录.method.boundary.differences` (one count per comparison object).
   They add fields only; no class, rule id or alert kind depends on them.

## Limits

- Evaluation cases are hidden; this package contains no official answers.
- Local materials only: no HTTP, no model call, no subprocess, no live index
  coverage, no global "latest publication" claim.
- Alerts are tracking notices, not scientific conclusions.