# battery-figure-forge

A render-and-verify skill for battery charge-discharge and cycling-performance
figures. The downstream figure layer is deliberately separate from measurement
reconstruction, and the produced SVG is checked by an independent read-back.

```bash
python3 scripts/plot_cycles.py <data.csv> <requirements.json> <output_dir>
python3 scripts/verify_figure.py <output_dir>
```

Synthetic example (invented rows):

```bash
python3 scripts/plot_cycles.py examples/synthetic/data.csv \
  examples/synthetic/requirements.json /tmp/battery-forge-out
python3 scripts/verify_figure.py /tmp/battery-forge-out
```

Expected example result: `status: partial`, 5 observed cycles (4 absent, 6
incomplete), cycle 1 charge 150 mAh g⁻¹ and discharge 146 mAh g⁻¹, CE
(charge/discharge) 102.74%, retention 100% at reference cycle 1 and 94.52% at
cycle 5, target width `170mm`, a 2x2 figure, and a read-back verification that
passes all 24 checks. All rows in `examples/synthetic/` are invented and
labelled SYNTHETIC.

## Files

| Path | Contents |
| --- | --- |
| `SKILL.md` | trigger/boundary frontmatter and the render/verify playbook |
| `plot_cycles.py` | root wrapper |
| `scripts/plot_cycles.py` | CSV/config → measurement table → render model → render → verify → result/contract |
| `scripts/svg_engine.py` | four-panel layout engine and SVG writer; returns a render manifest |
| `scripts/verify_figure.py` | independent read-back checker; reads SVG/result/manifest and writes verify_report.json |
| `scripts/selftest.py` | 6 offline regression tests, including a tamper test |
| `references/config-and-data.md` | columns, units, counters, phase evidence, missing data |
| `references/render-spec.md` | layout, panels, colors/dashes, annotations, width rules |
| `references/verification.md` | every read-back check and how to repair a failure |
| `examples/synthetic/` | invented CSV/requirements/case contract/task note/expected values |

## Outputs

`figure.svg`, `result.json`, `cycle_metrics.csv`, `summary.json`, `caption.txt`,
`render_spec.json`, `figure_manifest.json`, `verify_report.json`,
`data_notes.json`, `step_ledger.csv`, `notes.md`.

`result.json` carries `case_id`, `status`, the computed cycles and metrics, the
render spec, the manifest, the verification report, the missing-data report and
every contract field. A failed verification lowers the status and names the
failed checks.

## Limits

One cell per CSV; no proprietary binary formats, PDFs or images; no PNG export
by default; no scientific causal interpretation. See
`references/config-and-data.md` and `references/render-spec.md`.
