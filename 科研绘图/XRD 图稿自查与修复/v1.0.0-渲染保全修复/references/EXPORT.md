# Export consistency gate protocol

`figure.png` must depict the repaired `figure.svg`. The package's own
`tools/svg2png.py` is the reference rasteriser: its CLI is probed from its
argparse declarations (positional pair first, then flag pairs), never
assumed. After export, five gates run on the DELIVERED png against the
FINAL svg, using a stdlib PNG decoder (8-bit, colour types 0/2/4/6, all
scanline filters):

| Gate | Check | Threshold |
| --- | --- | --- |
| g1 `png_valid` | decode succeeds, sane dimensions | hard |
| g2 `aspect_match` | png aspect == svg aspect | ≤ 2% relative |
| g3 `deterministic` | re-running the converter on the same svg reproduces the delivered png | byte-identical (sha256) |
| g4 `curve_trace` | sampled points along every curve have a pixel close to the curve's stroke colour within 3 svg-px | coverage ≥ 0.90 per curve |
| g5 `swatch_colour` | every legend swatch midpoint pixel matches the svg stroke/fill | ≤ 30 per channel |

`export_gate.pass` = all hard gates true and no soft gate false.
Measurements (png size, scale, per-curve coverage, per-swatch pixels) are
written to `issues.json.export_gate.measurements` — the gate is auditable,
not a boolean claim. `result.json.export_consistent` mirrors the gate.

Gate sensitivity is part of the selftest: a blank PNG of the correct size
must FAIL g4/g5. A gate that cannot fail is not a gate.

## Fallback

If the converter is absent or every CLI probe fails, a stdlib scanline
renderer rasterises rects/lines/polylines (no text) and the run:

- records `exporter=internal_fallback` with the reason;
- keeps g1/g2/g4/g5 measurements where computable, g3 = null;
- forces `status=partial` and discloses that text is not rasterised.

The fallback never pretends to be the provided tool, and a stale or
fabricated PNG is never delivered.
