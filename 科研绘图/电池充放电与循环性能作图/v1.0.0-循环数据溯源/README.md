# battery-cycle-provenance

Battery charge-discharge and cycling-performance figure builder whose main
product is an auditable record of **how** the measurements were interpreted.

Slash command, standard library only:

```bash
python3 scripts/plot_cycles.py <data.csv> <requirements.json> <output_dir>
```

Example (synthetic, invented rows):

```bash
python3 scripts/plot_cycles.py examples/synthetic/data.csv \
  examples/synthetic/requirements.json /tmp/battery-prov-out
```

Expected example result: `status: partial`, 11 observed cycles (cycle 7 absent,
cycle 10 incomplete), cycle 1 charge 0.55 mAh = 171.875 mAh/g, discharge
0.495 mAh = 154.6875 mAh/g, CE 90.0%, retention 100% at the configured
reference cycle 2 and 94.945% at cycle 12, plus one missing-voltage row and one
missing-capacity row. All rows in `examples/synthetic/` are invented and are
labelled SYNTHETIC.

## Files

| Path | Contents |
| --- | --- |
| `SKILL.md` | trigger/boundary frontmatter and the runtime playbook |
| `plot_cycles.py` | root wrapper (forwards to `scripts/plot_cycles.py`) |
| `scripts/plot_cycles.py` | the whole pipeline: CSV/config → audit → metrics → SVG → result/contract |
| `scripts/selftest.py` | 6 offline regression tests in temporary directories |
| `references/data-contract.md` | runtime files, column roles, config keys, statuses, limits |
| `references/step-evidence.md` | phase evidence hierarchy and counter-mode reconstruction |
| `references/unit-and-metrics.md` | mass/capacity conversion, CE and retention formulas, width parsing |
| `examples/synthetic/` | invented CSV, requirements, case contract, task note and expected values |

## What is distinctive

- Every charge/discharge group has a row range, a phase, an evidence string and
  a counter mode in `step_ledger.csv` / `data_audit.json`.
- A missing capacity row, missing voltage row, absent cycle, incomplete branch,
  missing retention reference and missing mass are separate, counted facts.
- Any fallback (default current sign, step-order phase, inferred mass unit) is
  printed as an assumption, and `uncertainty` names counter detection when it is
  automatic.
- Contract fields are filled from measured values or real artifact names; an
  unknown field is `null` with a reason.

## Limits

One cell per CSV; no proprietary binary formats, PDFs or images; no PNG export
by default; no scientific interpretation beyond the measured quantities. See
`references/data-contract.md`.
