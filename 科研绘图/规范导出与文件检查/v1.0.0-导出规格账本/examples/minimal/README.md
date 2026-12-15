# Synthetic minimal example (not an official contest case)

All data, labels and requirement values in this directory are invented for
demonstration. `make_figure.py` builds a small two-curve figure with a
legend, a translucent band, Greek/Latin labels and a "SYNTHETIC EXAMPLE"
watermark. The three JSON files request the same figure as TIFF, PDF and EPS.

| File | Purpose |
| --- | --- |
| `make_figure.py` | defines `make_figure()` returning a matplotlib Figure |
| `requirements_tiff.json` | 120 x 90 mm, 300 dpi, RGB, LZW, 1 pt minimum line width, 2 MB limit |
| `requirements_pdf.json` | 120 x 90 mm, embedded fonts, transparent background, vector required, Deflate, 500 KB limit |
| `requirements_eps.json` | 120 x 90 mm, embedded Type 3 fonts, opaque, vector required, uncompressed, 1 MB limit |
| `run_example.sh` | runs all three through the fixed CLI into an external output directory |

Run (binary outputs are written outside the skill bundle):

```bash
bash "$SKILL/examples/minimal/run_example.sh" /tmp/export-spec-ledger-example
# or one case:
python3 "$SKILL/export_artwork.py" \
  "$SKILL/examples/minimal/requirements_tiff.json" \
  "$SKILL/examples/minimal/make_figure.py" /tmp/export-spec-ledger-example/tiff
```

Each run writes the figure named by `file_name`, `preflight.json` and
`result.json`. The shipped checks were observed locally: all three cases exit
0 with `all_pass: true` and `status: success` on the synthetic inputs; the EPS
case records the PostScript limitation that the semi-transparent band is
flattened (the background is opaque in this example). The EPS/PDF cases do not
require Ghostscript for these three inputs, though Ghostscript is used for a
render-verified preflight when available.
