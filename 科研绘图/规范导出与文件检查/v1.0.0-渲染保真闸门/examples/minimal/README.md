# Synthetic minimal example (not an official contest case)

`make_figure.py` draws an invented two-panel figure with a translucent band in
each panel, Greek/Latin/Å/µ labels and a "SYNTHETIC EXAMPLE" note. The three
JSON files request that same figure as TIFF, PDF and EPS. Nothing here is an
official test case.

| File | Purpose |
| --- | --- |
| `make_figure.py` | defines `make_figure()` |
| `requirements_tiff.json` | 120 x 90 mm, 300 dpi, RGB, LZW, 1 pt minimum line width |
| `requirements_pdf.json` | embedded fonts, transparent background, vector required, Deflate |
| `requirements_eps.json` | embedded Type 3 fonts, opaque, vector required |

Run without writing binary files into the bundle:

```bash
bash "$SKILL/examples/minimal/run_example.sh" /tmp/render-gate-example
```

Each case writes the figure named by `file_name`, `preflight.json` and
`result.json`. The render-fidelity gate renders the finished file when
Ghostscript (or poppler for PDF) is available and compares it with the
reference render of the prepared figure; `preflight.json.gate` records the
mask mismatch, ink ratio, bbox IoU and luma error. If no renderer is present
the report says the render gate was unavailable instead of claiming a render
check. Local observed results are summarised in `SUBMISSION.md`.
