# Examples — SYNTHETIC

No binary images are shipped (platform rule: text-only). Fixtures are generated
at run time:

```bash
python3 scripts/make_examples.py /app/work/fixtures
```

Per case writes `curve.png` + `meta.json` + `truth.csv`:

| Case | What it exercises |
| --- | --- |
| `twin_line` | two gaussian peaks, linear axes, colour separation |
| `log_decay` | logarithmic y (log10 mapping + round-trip) |
| `column_pair` | grouped vertical bars, two series |
| `ratio_axis` | y as fraction of frame height |
| `anchored` | meta.json supplies authoritative tick pixel positions |

All marked SYNTHETIC (meta title suffix); NOT official contest cases. Run
`scripts/selftest.py` to digitize each and check all audit gates, fidelity,
contract, degradation, determinism and gate sensitivity.
