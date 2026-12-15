# xrd-data-truth-audit

Expectation-first audit and minimal repair of agreed two-panel XRD figure
packages, grounded exclusively in the package's `data.json`.

- Entry: `SKILL.md` (agent instructions) → `fix_figure.py <package_dir> <output_dir>`
- Pipeline: `scripts/expect.py` (expectation compiler) → `scripts/svgread.py`
  (raw-span SVG reader + axis calibration) → `scripts/bind.py`
  (expected→found binding & adjudication) → `scripts/repair.py` (byte-range
  splices + preservation manifest) → `scripts/export.py` (provided-tool
  adapter + honest fallback) → `scripts/report.py` (issues.json/result.json).
- References: `references/CONTRACT.md`, `references/DATA_SCHEMA.md`,
  `references/EVIDENCE.md`.
- Examples: `examples/synthetic/` (5 injected defects + expected_issues.json),
  `examples/clean/` (zero-defect control). Both are SYNTHETIC self-check
  fixtures, clearly marked, not official contest cases.

## Quick start

```bash
python3 fix_figure.py examples/synthetic /tmp/xrd-out   # demo
python3 scripts/selftest.py                             # 23 checks
```

## Design centre

Upstream data truth: the figure is audited against a compiled expectation
ledger where every verdict cites a data.json JSON pointer. Repairs are a
consequence of adjudication, never of pattern-guessing. The companion
direction `xrd-render-guard-repair` (separate submission) centres on
downstream rendering/preservation engineering instead; the two bundles
share no files.
