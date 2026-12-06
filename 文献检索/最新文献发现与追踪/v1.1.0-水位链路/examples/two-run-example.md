# Two consecutive runs (illustrative only)

**Illustrative synthetic illustration. Not an official case, not a formal
scored result.**

This shows why a re-run does not send a second alert stream. The inputs are the
same as [`examples/minimal/`](minimal/); the work directory is preserved
between the two runs.

## First run

```bash
INPUT_DIR=examples/minimal WORK_DIR=/tmp/lit-work OUTPUT_DIR=/tmp/lit-out \
  python3 scripts/run.py
```

Result: 3 alerts delivered, and `/tmp/lit-work/tracker_state.json` now records

```json
{
  "watermark": { "last_window_end": "2024-03-01T00:00:00Z" },
  "delivery_registry": {
    "doi:10.5555/new.2024:new_find": { "run_id": "run-0001-…", "window": "2024-02-01T00:00:00Z..2024-03-01T00:00:00Z" },
    "doi:10.5555/scale.2024:venue_update": { "run_id": "run-0001-…", "window": "…" },
    "doi:10.5555/late.2024:backfill": { "run_id": "run-0001-…", "window": "…" }
  },
  "identities": {
    "doi:10.5555/scale.2024": { "first_seen": "2024-03-01T00:00:00Z", "chain": ["preprint", "published"], "last_alert_run": "run-0001-…" }
  },
  "run_history": ["run-0001-…"]
}
```

## Second run (same inputs, same work directory)

```bash
INPUT_DIR=examples/minimal WORK_DIR=/tmp/lit-work OUTPUT_DIR=/tmp/lit-out \
  python3 scripts/run.py
python3 scripts/recheck.py
```

Result:

- `检索结果.increments` is byte-identical to the first run (same buckets, same members).
- `检索结果.alerts` is `[]` — nothing is delivered twice.
- `检索结果.suppressed_duplicate_delivery` lists all three candidates, each pointing at the first
  delivery's `run_id` and window with `rule_id_suppression = SUPPRESS-DUPLICATE-DELIVERY`.
- `counts.alerts` is `0` and `alerts_suppressed_count` is `3`.
- The identity chains in `tracker_state.json` do not grow on re-runs.
- Both runs exit 0 and `recheck.py` prints `PASS`.

`recheck.py` verifies this independently: it re-derives the increments from the
raw inputs, checks the count identity, and confirms that every suppressed alert
points at an earlier run than the one it was suppressed in.
