# Minimal example (illustrative only)

**EXAMPLE - this is a synthetic illustration. It is not an official case, and
the snippet below is not a formal scored result.**

Input set (four files, written here inline so the example is self-contained):
`case.json`, `task.md`, `snapshot.json`, `current.json`. The snapshot holds one
arXiv-only preprint and one in-window work; the current import upgrades the
preprint, repeats the in-window work, adds one new DOI, and adds one record
dated before the window.

## Inputs

```json
// case.json
{"case_id": "EXAMPLE-minimal",
 "output_contract": ["检索结果", "证据记录", "状态说明"],
 "subscription": {"query": "retrieval augmented generation", "sources": ["snapshot.json", "current.json"]},
 "window": {"start": "2024-02-01T00:00:00Z", "end": "2024-03-01T00:00:00Z", "timezone": "UTC"},
 "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]}}

// task.md
Track the subscription over the window [2024-02-01, 2024-03-01).

// snapshot.json
{"items": [
 {"arxiv": "2401.00001", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}], "published": "2024-01-20"},
 {"DOI": "10.5555/inwin.2024", "title": "In Window Baseline", "author": [{"family": "Park"}], "issued": {"date-parts": [[2024, 2, 3]]}}]}

// current.json
{"items": [
 {"DOI": "10.5555/scale.2024", "title": "Scaling Laws for Retrieval", "author": [{"family": "Kaplan"}], "issued": {"date-parts": [[2024, 2, 10]]}, "container-title": "JMLR"},
 {"DOI": "10.5555/inwin.2024", "title": "In Window Baseline", "author": [{"family": "Park"}], "issued": {"date-parts": [[2024, 2, 3]]}},
 {"DOI": "10.5555/new.2024", "title": "New  Increment Paper", "author": [{"family": "Chen"}], "issued": {"date-parts": [[2024, 2, 15]]}},
 {"DOI": "10.5555/late.2023", "title": "Late Indexed Older Paper", "author": [{"family": "Zhao"}], "issued": {"date-parts": [[2023, 12, 20]]}}]}
```

## Call

```bash
INPUT_DIR=examples/minimal WORK_DIR=/tmp/lit-work OUTPUT_DIR=/tmp/lit-out \
  python3 scripts/run.py
INPUT_DIR=examples/minimal WORK_DIR=/tmp/lit-work OUTPUT_DIR=/tmp/lit-out \
  python3 scripts/run.py --verify      # -> PASS
```

## What this run produces (trimmed; values come from the inputs above)

```json
{
  "case_id": "EXAMPLE-minimal",
  "status": "success",
  "检索结果": {
    "window": {"start": "2024-02-01", "end": "2024-03-01", "source": "case.json", "rule": "[start, end)",
               "coverage": {"sources_seen": ["crossref", "other"], "sources_missing": [], "records": 6, "identities": 4}},
    "increments": {
      "new":      [{"key": "doi:10.5555/new.2024",
                    "novelty_basis": {
                      "window":   "date_used 2024-02-15 comes from issued (crossref); membership inside under [start, end) start=2024-02-01 end=2024-03-01",
                      "snapshot": "prior_slot.matched=False after searching 3 snapshot-side identity keys",
                      "identity": "key_rule doi produced doi:10.5555/new.2024 from 1 local record(s) merged into one identity"}}],
      "updates":  [{"key": "doi:10.5555/scale.2024",
                    "window_slot": {"date_used": "2024-02-10", "date_field": "issued", "date_source": "crossref", "in_window": "inside"},
                    "prior_slot":  {"matched": true, "snapshot_evidence": "snapshot.json:2"},
                    "decision_slot": {"class": "updates", "rule_id": "CHAIN-VENUE", "alert_kind": "venue_update"}}],
      "backfill": [{"key": "doi:10.5555/late.2023"}],
      "already_seen": [{"key": "doi:10.5555/inwin.2024"}],
      "excluded": []
    },
    "alerts": [
      {"kind": "backfill",     "key": "doi:10.5555/late.2023"},
      {"kind": "new_find",     "key": "doi:10.5555/new.2024"},
      {"kind": "venue_update", "key": "doi:10.5555/scale.2024"}
    ],
    "counts": {"snapshot_identities": 2, "current_identities": 4, "merged_duplicates": 2,
               "new": 1, "updates": 1, "backfill": 1, "already_seen": 1, "excluded": 0, "alerts": 3}
  },
  "证据记录": {
    "counts_identity": "new(1)+updates(1)+backfill(1)+already_seen(1)+excluded(0)=4=current_identities",
    "chains": [
      {"key": "doi:10.5555/scale.2024", "chain": ["preprint", "published"], "migration": "preprint_to_published",
       "rule_id": "CHAIN-VENUE", "evidence": ["current.json:2"], "previous_evidence": ["snapshot.json:2"]}
    ],
    "method": {"name": "local-increment-tracker-v3",
               "boundary": {"differences": [
                 {"object": "one-shot topic search", "difference": "records recognised against the previous snapshot instead of re-listed as hits", "count": 1},
                 {"object": "email alert subscription service", "difference": "out-of-window and notice records kept out of the alert stream", "count": 0},
                 {"object": "reference manager watch folder", "difference": "cross-identifier duplicate records collapsed into one identity instead of listed twice", "count": 2}]}}
  },
  "追踪摘要": {"window_source": "case.json", "identities": 4, "merged_duplicates": 2,
               "new": 1, "updates": 1, "backfill": 1, "already_seen": 1, "excluded": 0,
               "alerts": 3, "alerts_suppressed": 0, "review_items": 0, "candidates_scanned": 6},
  "delivery_log": [{"kind": "venue_update", "action": "deliver", "run_id": "run-97a224cd..."}]
}
```

A second run with the same work directory keeps `increments` and `alerts`
byte-identical but flips every `delivery_log[].action` to `already_delivered`
and sets `状态说明.repeat_of_run` - an already-delivered alert is never removed
from the artifact.
