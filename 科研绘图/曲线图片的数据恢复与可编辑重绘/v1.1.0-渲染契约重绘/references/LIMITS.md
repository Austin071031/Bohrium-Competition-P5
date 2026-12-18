# Limits and honest failure modes

- No OCR: tick labels, legend names and axis names come from the meta/case
  text. If the meta omits a label, the redraw cannot invent the correct text.
- Supported: 2-D Cartesian line or vertical-bar plots; linear, log-y or
  frame-fraction-y axes; grouped bars; solid/dashed lines; markers; in-plot
  or outside legends; full or open frames; gridlines; PNG/JPG/WebP.
- Not supported: 3-D, polar, multiple y axes, horizontal bars, stacked-area
  charts, error bars as separate quantities, insets, arbitrary annotations.
  A decorative line the same colour as a series may be mistaken for data; a
  weak result is flagged by validation, but not every annotation can be
  removed automatically.
- Data hidden behind a legend, title, annotation or opaque object is not
  visible. Line tracking bridges gaps by interpolation; this is not a claim
  about the occluded original.
- Without ticks, a meta range or pixel anchors, calibration may fall back to
  the frame and a default range; confidence becomes low and status partial.
- The SVG is an editable reconstruction, not a pixel-identical clone: fonts,
  marker glyphs and anti-aliasing may differ. Tick sets, labels, colours,
  legend entries, axis ranges and data values are the fidelity targets.
- The round-trip audit proves internal consistency between the CSV and the
  SVG through the contract; it does not prove that the measured data equal
  the unknown original. Data fidelity is checked separately by coverage and
  local synthetic truth tests.
- The selftest fixtures are synthetic, not official hidden cases. No
  leaderboard score is claimed here.
