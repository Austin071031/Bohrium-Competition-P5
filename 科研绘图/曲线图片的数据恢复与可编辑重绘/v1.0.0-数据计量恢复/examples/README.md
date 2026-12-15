# Examples — SYNTHETIC

This bundle ships NO binary images (platform rule: text-only). Synthetic
fixtures are generated at run time by `scripts/make_examples.py`:

```bash
python3 scripts/make_examples.py /app/work/fixtures
```

This writes, per case, `curve.png` + `meta.json` + `truth.csv` (ground truth):

| Case | What it exercises |
| --- | --- |
| `linear2` | two lines, linear x/y, colour separation |
| `logy` | logarithmic y axis (log10 calibration) |
| `bars` | grouped vertical bars, two series |
| `fraction` | y expressed as fraction of frame height |
| `meta_pixels` | meta.json supplies authoritative tick pixel positions |

All are clearly marked SYNTHETIC (meta title suffix). They are NOT official
contest cases. Run `scripts/selftest.py` to digitize each and check fidelity,
calibration, SVG editability, contract, degradation and determinism.
