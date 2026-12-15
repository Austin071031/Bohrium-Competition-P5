# CHANGELOG

## 1.0.0 - 2026-12-15

- Initial release. Direction: **downstream figure rendering and read-back
  verification** for battery charge-discharge and cycling-performance plotting.
- Measurement reconstruction is separated from the render engine
  (`scripts/svg_engine.py`); the four-cell SVG is checked by
  `scripts/verify_figure.py`, which re-opens the produced files and compares
  series counts, labels, annotations, width, viewBox and raster-free structure.
- Outputs `figure.svg`, `result.json` (contract-filled), `cycle_metrics.csv`,
  `summary.json`, `caption.txt`, `render_spec.json`, `figure_manifest.json`,
  `verify_report.json`, `data_notes.json`, `step_ledger.csv` and `notes.md`.
- Offline self-test: 6/6 (synthetic 170 mm example, dual capacity columns,
  order-based phase fallback, lifetime summary counter, missing-input blocked
  result, tampered-width detection by the independent verifier).
