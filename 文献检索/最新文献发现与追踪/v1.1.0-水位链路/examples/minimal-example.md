# Minimal example (illustrative only)

**This is an illustrative synthetic example. It is not an official case, and the
snippet below is not a formal scored result.**

Input set: [`examples/minimal/`](minimal/) — `case.json`, `task.md`,
`snapshot.json`, `current.json`. The snapshot has one arXiv-only preprint and
one already-published work; the current import upgrades the preprint, repeats
the published work, adds one new DOI, and adds one record dated before the
window.

## Call

```bash
INPUT_DIR=examples/minimal WORK_DIR=/tmp/lit-work OUTPUT_DIR=/tmp/lit-out \
  python3 scripts/run.py
python3 scripts/recheck.py   # with the same three environment variables
```

## What the run reports

```json
{
  "case_id": "EXAMPLE-minimal",
  "status": "success",
  "检索结果": {
    "window": {
      "start": "2024-02-01T00:00:00Z",
      "end": "2024-03-01T00:00:00Z",
      "timezone": "UTC",
      "source": "case.json:window",
      "rule": "[start, end)"
    },
    "window_rule": "[start, end)",
    "increments": {
      "new": ["New  Increment Paper. (doi:10.5555/new.2024)"],
      "updates": ["Scaling Laws for Retrieval (doi-added, version-changed, venue-added)"],
      "backfill": ["Late Indexed Older Paper (dated before the current window)"],
      "already_seen": ["In Window Baseline"],
      "exclusions": [],
      "suppressed_duplicates": []
    },
    "alerts": [
      { "kind": "new_find", "title": "New  Increment Paper." },
      { "kind": "venue_update", "title": "Scaling Laws for Retrieval" },
      { "kind": "backfill", "title": "Late Indexed Older Paper" }
    ],
    "alerts_suppressed_count": 0,
    "human_review_item_count": 0,
    "counts": {
      "snapshot": 2,
      "current_identities": 4,
      "new": 1,
      "updates": 1,
      "backfill": 1,
      "already_seen": 1,
      "exclusions": 0,
      "alerts": 3
    }
  },
  "证据记录": {
    "chains": [
      { "title": "Scaling Laws for Retrieval", "chain": ["preprint", "published"], "migration": "preprint_to_published", "rule_id": "CHAIN-VENUE", "evidence": "current.json:7", "previous_evidence": "snapshot.json:6" }
    ],
    "method": { "name": "local-increment-tracker-v2" }
  },
  "状态说明": { "status": "success", "empty_window": false, "degraded_sources": [] },
  "run_record": { "window_rule": "[start, end)", "dedup_key_version": "v2:doi>arxiv>title+first-author-surname" },
  "delivery_log": { "delivered_count": 3 }
}
```

The snippet is trimmed: the real artifact lists every candidate, ranking entry,
chain, source file digest and count. Values shown are what the example inputs
actually produce; they are not a claim about any official case.
