# Limits and honest failure modes

- The skill does **not OCR** tick labels, legend text or axis labels. Those
  strings come from `meta.json`/`case.json`. If the meta is missing a label,
  the SVG cannot invent the correct text.
- Supported plots: 2-D Cartesian line or vertical-bar figures, with linear,
  log-y or frame-fraction-y axes; grouped bars; solid/dashed lines; markers;
  in-plot or outside legends; full or open frames; gridlines; PNG/JPG/WebP.
- Not supported: 3-D plots, polar plots, multiple y axes, horizontal bars,
  stacked-area charts, error bars as separate quantities, insets, or
  arbitrary annotations. A decorative line of the same colour as a series can
  be mistaken for data; the per-series coverage/validation will flag a weak
  result, but not every annotation can be removed automatically.
- Data hidden behind a legend, title, annotation or another opaque object is
  not visible. The line tracker bridges such gaps by interpolation; the CSV
  contains interpolated points there. This is stated in `uncertainty` when it
  is detected and is not a claim about the occluded original.
- If ticks are absent, meta has no range and no pixel anchors, calibration may
  fall back to the frame and a default range; confidence becomes low and the
  status is `partial`.
- Colour names are converted to RGB. A colour that is not a white→colour
  blend (e.g. a dark neutral annotation in a coloured series) is rejected by
  the residual test; a black/gray annotation inside the plot is handled only
  by geometry (frame, legend region), not by OCR.
- The output is an editable reconstruction, not a pixel-identical clone:
  fonts, marker glyphs and exact anti-aliasing may differ. Tick sets, labels,
  colours, legend entries, axis ranges and data values are the fidelity
  targets.
- The bundled selftest fixtures are synthetic and are not official hidden
  cases. Local errors are evidence of method, not a promise about a hidden
  case.
