# CHANGELOG

## 1.0.0 - 2026-12-15

- Initial release. Direction: **upstream data provenance** for battery
  charge-discharge and cycling-performance plotting.
- One standard-library pipeline reads heterogeneous cycler CSV files and a JSON
  requirements/case file, resolves columns and units, records phase evidence
  per charge/discharge group, reconstructs reset/global/incremental/integrated
  capacity counters, computes configured capacity type, CE and retention, and
  refuses to interpolate missing records.
- Outputs `figure.svg`, `result.json` (contract-filled), `cycle_metrics.csv`,
  `summary.json`, `caption.txt`, `data_audit.json`, `step_ledger.csv`,
  `figure_manifest.json` and `notes.md`.
- Offline self-test: 6/6 (synthetic example, dual capacity columns, Chinese
  cumulative specific capacity, order-based phase fallback, missing-input
  blocked result, lifetime summary counter).
