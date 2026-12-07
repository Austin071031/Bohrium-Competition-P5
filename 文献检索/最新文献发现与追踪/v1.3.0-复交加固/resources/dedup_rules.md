# Dedup, window and chain rules (v3)

Reusable rule definitions for `latest-literature-tracking` v1.2.0. Every
decision in `result.json` carries the `rule_id` defined here.
Rules version: `v3:union-find(doi,arxiv,relation,title+author+year)`.

## 1. Identity: union-find over explicit edges

Records are nodes. Two records join one identity through any of these edges:

| Edge | Condition |
| --- | --- |
| `EDGE-DOI` | normalised DOIs equal (strip `doi.org` / `dx.doi.org` / `doi:` prefix, lowercase, strip trailing ` .)`) |
| `EDGE-ARXIV` | arXiv ids equal (`\d{4}\.\d{4,5}`, ignoring `arXiv:` and `vN`); a `10.48550/arxiv.<id>` DOI also yields the arXiv edge |
| `EDGE-RELATION` | one record's explicit relation / preprint field points at the other's DOI or arXiv (`is-preprint-of`, `has-preprint`, `is-revision-of`, `is-version-of`) |
| `EDGE-TITLE-AUTHOR-YEAR` | normalised titles equal, first-author surnames equal, and the years differ by at most 1 (a missing year does not block the edge) |

The connected component is one identity. `members[]` keeps every source
locator; `merged_duplicates = records - identities`.

### 1.1 Gray zone (never merged automatically)

- same DOI but clearly different normalised titles;
- same normalised title but different first-author surnames;
- same title and first author but years more than 1 apart.

Each such case is kept as separate identities and appended to
`review_queue[]` with `rule_id = IDENTITY-REVIEW`, carrying both sides.

## 2. Window

- Boundary rule `[start, end)`; a date exactly at `end` belongs to the next
  window (`WINDOW-AFTER`, into `increments.excluded[]`, reason
  `window_after`).
- Resolution order: `case.json` -> `task.md` body -> watermark -> unknown; the
  origin is written to `window.source`, and an unresolved window is an honest
  downgrade (`status=partial`), never a silent "no window".
- Offsets are converted to UTC first; date-only values cover the whole UTC
  day; year/month precision is marked unknown-precision and reported in
  `uncertainty` (`DATE-PRECISION`).
- Continuity: this window's `start` should equal the previous watermark end.
  A gap or overlap is written explicitly (`WINDOW-GAP` / `WINDOW-OVERLAP`)
  and never skipped.
- Backfill: a date before the window start and absent from the snapshot is
  `increments.backfill[]` (`WINDOW-BACKFILL`, alert kind `backfill`), not a
  new find.

## 3. Classification

| Situation | class | rule_id | alert_kind |
| --- | --- | --- | --- |
| not in snapshot, date in window, not retracted | `new` | `CHAIN-NEW` | `new_find` |
| not in snapshot and the record is itself a retraction/correction notice | `excluded` | `CHAIN-EXCLUDE` | none (`reason=notice_on_arrival`) |
| not in snapshot and flagged retracted | `excluded` | `CHAIN-EXCLUDE` | none (`reason=retracted_on_arrival`) |
| in snapshot, current adds a DOI or a venue | `updates` | `CHAIN-VENUE` | `venue_update` |
| in snapshot, version token advanced | `updates` | `CHAIN-VERSION` | `version_update` |
| in snapshot, current carries a retraction backlink | `updates` | `CHAIN-RETRACT` | `retraction_notice` |
| in snapshot, current carries a correction backlink | `updates` | `CHAIN-CORRECT` | `correction_notice` |
| date before window start, absent from snapshot | `backfill` | `WINDOW-BACKFILL` | `backfill` |
| in snapshot and no migration | `already_seen` | `CHAIN-SEEN` | none |
| date on or after `end` | `excluded` | `WINDOW-AFTER` | none (`reason=window_after`) |
| date unresolvable | by snapshot | `DATE-UNKNOWN` | into `uncertainty` |

Order: retraction > correction > preprint-to-published > version > already
seen. `excluded[].reason` takes exactly one of `retracted_on_arrival`,
`notice_on_arrival`, `window_after`, `duplicate_of_identity`, so "out of
window" and "retracted" are never conflated.

## 4. Alerts and delivery are separate

- `alerts[]` follows only from the input: one alert per identity per kind,
  with every source member merged into it. `alerts_suppressed` is the raw
  candidate count minus the merged alert count. Re-running the same input
  reproduces `alerts[]` byte for byte.
- `delivery_log[]` follows only from the state file. An alert already in the
  registry becomes `action=already_delivered` with the first run's id and
  window; otherwise `action=deliver`. State can **never** remove an increment
  or empty `alerts[]`.

## 5. Count identity

```
counts.new + counts.updates + counts.backfill + counts.already_seen + counts.excluded
    == counts.current_identities
```

`证据记录.counts_identity` carries the same equation as text; `--verify`
recomputes it. `counts.merged_duplicates == records - identities`.

## 6. Reuse

1. Copy this file, keep the rule ids, and if you change a rule bump
   `run_record.rules_version`.
2. The window/date field table is in `resources/source_fields.md`.
3. Replay: `python3 scripts/run.py --verify` re-derives every decision and
   count from `result.json` plus the raw inputs and prints `PASS` / `FAIL`.
