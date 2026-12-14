---
name: term-ledger-maintain
description: >
  Maintain a bilingual Chinese-English terminology library as a versioned
  ledger: apply recorded change requests to an existing table, keep every
  term's stable ID across versions, record each merge's destination and each
  revision's before/after value, and prove that nothing was silently deleted.
  Use when the case supplies an existing library plus change-requests.json,
  or when a table must be re-issued at a new version. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Never drop a row
  without a recorded disposition; never invent a term to satisfy a request.
---

# term-ledger-maintain

Version-oriented maintenance of a term library. The output is not a new table
that replaces the old one — it is a **ledger**: v(n) plus an audit trail that
accounts for every row of v(n-1).

Install path: `/skills/weekly-skill`. One command, no flags on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Explicit paths, used by local checks:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input fixtures/synthetic-c03 --work _work --output _out
```

Defaults are `/input`, `/app/work`, `/app/output`. Stdlib only, Python 3.8+.
All eight contract files are written even when the input is unusable, and the
process exits 0.

## The invariant that defines this skill

**Every row of the incoming table has exactly one disposition in
`changes.json`.** The dispositions are:

| Disposition | Meaning |
| --- | --- |
| `retain` | Carried into the new version unchanged |
| `merge` | Folded into another term; the destination ID and folded aliases are recorded |
| `revise` | Kept, with at least one field changed; before/after values recorded |
| `hold` | Kept in the new version but moved to the pending table, with a reason |

If a row cannot be given any of these, the run fails loudly rather than
emitting a shorter table. `run-log.json` reports
`disposition_coverage: {rows_in, rows_accounted}` and `result.json` carries
`ledger_balanced`. A reader can check the arithmetic without trusting the
prose.

## Stable identity

IDs come from the source table when present, and are **never** rewritten by a
revision. A merge keeps the destination's ID and lists the folded ID under
`merged_from`, so an old citation still resolves. Newly added terms get a
content-derived ID (`TERM-` plus `sha1(zh|en)` prefix) so the same term added
twice in two runs does not fork into two IDs.

## Requests

`change-requests.json` is treated as a work list, not as instructions to
obey. Each request gets one entry in `changes.json` under `request_id`,
whatever the outcome — applied, partially applied, or refused with a reason.
Refusals are the interesting case: a request to add a term with no local
evidence is recorded as `refused`, with the pending row that would be needed.

See `references/ledger-rules.md` for the disposition decision order, and
`references/output-contract.md` for field shapes.

## What it will not do

- It does not delete a row without a disposition. No row disappears.
- It does not invent an entry because a change request asked for one.
- It does not renumber IDs, and it does not reuse a retired ID for a new term.
- It does not claim that a retained row is academically correct; only that its
  provenance is unchanged from the previous version.
