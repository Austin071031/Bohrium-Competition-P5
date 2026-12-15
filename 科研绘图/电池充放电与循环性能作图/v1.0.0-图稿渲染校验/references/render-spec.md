# Render specification

## Layout

- **Wide canvas** (width px >= 560): a 2 x 2 grid —
  (a) charge-discharge profiles top-left, (b) cycling performance top-right,
  (c) capacity retention bottom-left, (d) key values bottom-right.
- **Narrow canvas** (< 560 px): one readable column of the same four cells.
- Height comes from `figure_height` when supplied; otherwise it is derived from
  the target width (wide: at least 430 px and 0.62 x width; narrow: at least
  600 px and 1.95 x width). Internal coordinates are CSS pixels at 96 dpi; the
  SVG `width` attribute preserves the requested value/unit (`640`, `170mm`,
  `7.2in`).
- A white background, a title and a data/status subtitle are always present.
- Four panel headings are always present: `(a) Charge-discharge profiles`,
  `(b) Cycling performance`, `(c) Capacity retention`, `(d) Key values`.

## Panels

**(a) Charge-discharge profiles**
- x: specific capacity (mAh g⁻¹) or absolute capacity (mAh), according to the
  resolved basis; y: voltage (V).
- Branch is encoded by colour: charge `#0072B2`, discharge `#D55E00`.
- Selected cycle is encoded by dash pattern: cycle 1 solid, then `7 3`,
  `1.6 2.8`, `9 2 2 2`, `3 2 1 2`, ...; each branch keeps its colour.
- The legend lists the selected cycles with their dash and shows a Charge /
  Discharge colour key.
- If no profile points exist, the panel contains an explicit message rather than
  an empty plot.

**(b) Cycling performance**
- x: cycle number; left y: configured capacity branch in the resolved basis;
  right y: Coulombic efficiency (%) when CE values exist.
- Capacity is a blue line with filled dots; CE is an orange dashed line with
  open squares. Both are broken at absent cycles.
- Missing cycles inside the plotted span get faint vertical guides.
- A target cycle, when supplied, gets a dashed vertical line and a `target N`
  label (with `(not reached)` when no such cycle exists in the result).

**(c) Capacity retention**
- x: cycle number; y: capacity retention (%) relative to the configured
  reference cycle and branch.
- Plotted from the reference cycle onward; a 100% reference line is drawn.
- Annotation `reference cycle N`; at the target cycle, the retention value is
  printed when available.
- If retention cannot be computed, the panel states the reason instead of
  drawing an empty axis.

**(d) Key values**
- A compact card listing data file, cycle count/range, missing cycles,
  incomplete cycles, active mass, capacity type/basis/counter, retention
  reference, CE definition, target/profile cycles, figure width and status.
- A synthetic example also says `SYNTHETIC EXAMPLE - invented data`.
- Values never include an invented number; unavailable values are shown as
  `null` or `unavailable`.

## Guards and typography

- Real `<text>` elements are used, never paths or a raster image. There are no
  `<image>` elements.
- Panel axis labels always state the unit; tick values are rounded to a readable
  number and are generated with a nice-step algorithm.
- Text is sized from the target width (clamped 7.3-14 px) so a 90 mm and a 760 px
  canvas both stay legible; the stacked layout is chosen for narrow canvases.
- The footer states that the file is editable vector output, that missing
  records are not interpolated and that `scripts/verify_figure.py` performs the
  read-back check.
- Colors are chosen to stay distinguishable in grayscale through line style,
  marker shape and the accompanying text legend.

## Render manifest

`svg_engine.render()` returns a manifest with:

- `width`, `viewBox`, `height_px`, title and panel labels;
- `profile_series` (cycle, branch, points), `capacity_series_points`,
  `ce_series_points`, `retention_series_points`;
- target, reference and missing-cycle annotations;
- `text_elements`, `image_elements`, `capacity_unit_label`, `expected_labels`;
- internal series-count checks.

`plot_cycles.py` adds `case_id`, status and the verification outcome, and writes
`figure_manifest.json`. The verifier reads that file and independently re-parses
the SVG; it does not trust the renderer's in-memory objects.

## Render model boundary

`svg_engine.py` receives only computed cycles, selected profile series, labels
and settings. It does not read the CSV or recompute capacities, CE or retention.
This boundary makes a series-count mismatch a rendering/verification failure
rather than a silent data-point invention.
