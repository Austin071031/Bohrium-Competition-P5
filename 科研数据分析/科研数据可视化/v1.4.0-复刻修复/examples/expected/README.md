# Expected outputs for the bundled examples

These are **EXAMPLE** expectations, produced by running this skill on its own
two bundled fixtures. They are not official cases and not a formal answer.

The fixtures are also a self-check: they exercise the two material shapes the
task statement's cases use — a transcribed CSV with Chinese column names,
missing sentinels and duplicate rows, and a SQL text export standing in for the
real SQLite database the fixed cases ship.

## Run them

```bash
python3 scripts/run.py --input examples/minimal      --work /tmp/viz-work     --output /tmp/viz-out-minimal
python3 scripts/run.py --input examples/sqlite_case  --work /tmp/viz-work-sql --output /tmp/viz-out-sql

python3 scripts/verify_manifest.py --input examples/minimal     --output /tmp/viz-out-minimal
python3 scripts/verify_manifest.py --input examples/sqlite_case --output /tmp/viz-out-sql

cd /tmp/viz-out-minimal && python3 plot_script.py   # redraws the identical figure
```

## Files

| File | Fixture | What it pins down |
|---|---|---|
| `minimal_expected.json` | `examples/minimal` | status, chart/x/y/series, `plotted_series`, every quality-check result, manifest totals, the independent-recheck counts and the recompute checklist |
| `sqlite_case_expected.json` | `examples/sqlite_case` | same, for the SQL-text-export material |

## How to read them

- `expected.*` is the contract. A rerun on another machine must reproduce it.
- `reference_run_digests` is recorded for convenience only. Font resolution
  differs between machines, so the PNG digest is environment-dependent; the
  structural fields above are not.
- `recompute_checklist` is the list to walk when reviewing a run: it deliberately
  uses three independent routes (the structured result, the manifest recheck and
  a redraw) so no single artifact can hide an error.
