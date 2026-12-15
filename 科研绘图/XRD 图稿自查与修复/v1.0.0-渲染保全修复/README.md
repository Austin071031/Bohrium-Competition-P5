# xrd-render-guard-repair

Render-guarded self-check and repair of agreed two-panel XRD figure
packages: byte-level preservation proofs + PNG export consistency gate +
change-log/diff reconciliation.

- Entry: `SKILL.md` → `fix_figure.py <package_dir> <output_dir>`
- Pipeline: `scripts/inventory.py` (element inventory, role classification,
  robust axis calibration) → `scripts/verify.py` (role-wise verification
  against data.json, change orders) → `scripts/surgeon.py` (byte splices,
  preservation proof, diff hunks) → `scripts/export_gate.py` +
  `scripts/pngcodec.py` (provided-tool export, stdlib PNG decode, five
  gates) → `scripts/reconcile.py` (orders ↔ hunks) → `scripts/report.py`.
- References: `references/CONTRACT.md`, `references/PRESERVATION.md`,
  `references/EXPORT.md`.
- Examples: `examples/synthetic/` (single-column stacked panels,
  LiFePO4/FePO4, 5 injected defects + expected_issues.json),
  `examples/clean/` (zero-defect control). SYNTHETIC fixtures, clearly
  marked, not official contest cases.

## Quick start

```bash
python3 fix_figure.py examples/synthetic /tmp/xrd-out   # demo
python3 scripts/selftest.py                             # 33 checks
```

## Design centre

Downstream rendering engineering: the figure is a document to be operated
on with provably minimal invasiveness, and the raster is gated against the
vector. The companion direction `xrd-data-truth-audit` (separate
submission) centres on upstream data-truth adjudication instead; the two
bundles share no files.
