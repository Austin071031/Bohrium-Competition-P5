# CHANGELOG

## v1.1.0 — render contract + audit

- Independent B-direction skill tree (no shared files with direction A).
- New `render_contract.json`: canvas, plot area, axis labels/types/ranges/
  ticks, series names/colours/kinds/counts, legend entries/corner, spines,
  grid, title, editability expectations, resolved output_contract.
- New `scripts/svg_audit.py`: independent SVG parser checking E (no raster/
  base64/foreignObject, real text, vector series), S (tick values/labels,
  axis names, legend, colours, spines, grid, title) and R (geometry mapped
  back through the contract to data and compared with data.csv).
- `audit.json` verdict and per-series round-trip nrmse; a failed audit
  downgrades final status from success to partial with concrete issues.
- Same robust measurement foundation as the repaired A direction:
  neutral-ink frame detection with long-run extents; linear/log/fraction
  calibration; major/minor/edge tick handling; colour alpha+residual;
  black/gray separation; legend with text evidence; gridline removal;
  grouped/log/negative bars; JPG; markers/dashed.
- Output contract handling: case.json case_id/output_contract first; every
  contract field at the top level of result.json with its declared value.
- Added the contest-fixed `digitize.py` entry (forwards to `recover.py`), so both the fixed `digitize.py IMAGE META OUTDIR` call and the zero-argument form work.
- SKILL.md first command is directly runnable (weekly-skill fallback, zero
  arguments); fixed three-argument CLI kept.
- Added Pillow-only synthetic fixture generator and 163-check selftest.
- Local evidence: 22/22 Matplotlib-style regression, worst NRMSE 0.56%;
  22/22 audit pass, worst roundtrip nrmse 5.84e-6; 163/163 bundled checks.

## v1.0.0 — initial render-contract prototype

- Initial editable-SVG prototype. Replaced after real-plot failures
  (axis mask swallowed black data, legend swatches counted as data, open
  frames failed, contract fields nested/absolute, first command had
  placeholders).
