# Method (direction A: data-measurement recovery)

## 1. Frame

Convert the image to RGB on white; neutral dark ink is selected with a low
saturation threshold. Horizontal/vertical long runs are marked, and a spine
is a row/column with many long-run ink pixels spanning most of the plot.
Using long-run extents (rather than the full ink extent) prevents a title or
axis-label glyph in the same column from stretching the spine's end. A
coloured curve may overwrite a few pixels of a spine; the count/extent
approach still finds it. The bottom/top spine rows give the horizontal edges;
the left/right spine columns give the vertical edges. If the bottom spine is
partly covered by bars, its full ink extent still gives the right edge. Open
axes are accepted.

## 2. Axis calibration

Candidates come from outward and inward tick marks, gridlines and optional
pixel anchors in the meta. Tick clusters must be short and narrow: a long run
or a wide cluster is a bar edge/marker, not a tick. Pairs of position sets
and tick values are fitted by least squares in linear or log10 space. The
fit must (a) match as many declared ticks as possible, (b) map the box edges
to an axis range that contains every declared tick (5% span tolerance), and
(c) prefer longer major ticks over minor ticks on a tie. A general contiguous
subset search recovers a missing edge tick. When meta has a `range`, it is
used exactly; otherwise the range is inferred from the box and expanded (never
shrunk) to include the declared ticks. Confidence is high/medium/low from the
fit residual and matched count; status is partial unless both axes reach at
least medium.

## 3. Series separation

For each series colour, compute an alpha = 1 − distance/‖white−colour‖ and a
residual distance from the white→colour line. A pixel is a plausible blend
only when the residual is small; this rejects neutral text from coloured
series. Thresholds are 0.35 for chromatic colours and 0.50 for neutral
black/gray. For black and gray, tight cores are found and a lighter gray
mask is cleaned by removing pixels within three pixels of a darker gray
core (the darker line's anti-aliased edge is not part of the lighter line).

## 4. Legend and grid

Legend candidates are small horizontal line swatches or bar-shaped
rectangles in the plot interior with dark text to their right. Candidates
are grouped by series and aligned vertically/horizontally; a single-series
legend needs stronger text evidence. The chosen swatch is preferred by area
over its text glyphs, and a candidate without text-like glyphs is rejected —
this prevents a flat piece of a data curve from being called a legend. The
legend box (swatch group plus its text) is removed from the data mask before
tracking. Light-gray gridline ink is removed only when it is light; a
mid-gray series must not be erased where it crosses a gridline.

## 5. Line and bar recovery

Lines: for each pixel column, the selected mask is split into vertical
clusters; the tracker follows the cluster nearest the previous centre,
bridges gaps (dashed lines, legend holes) by interpolation, and converts the
centre to data units. Markers and thick lines are accepted with a tolerance
that admits their vertical extent. Bars: per-column vertical runs are found,
grouped into bars, and the top converted to a value; the baseline is the
calibrated y value at the bottom of the bar. Grouped bars of different
colours are separated by their masks.

## 6. Editable SVG

The renderer uses the calibrated x/y axes, declared tick labels (log labels
formatted as 10^n unless the meta supplies a label), axis names, title,
legend entries, detected gridlines and the spines actually present. Data are
emitted as `<polyline>` or `<rect>` inside `<g data-series="...">`; text is
real `<text>`, not paths or an image. Colours and legend names are preserved.
The SVG contains no `<image>`, base64, foreignObject or raster fallback.

## 7. Validation

Per-series validation compares the recovered centreline to the mask's
columns (coverage), checks x-span and bar support, and records residuals.
`status` is `success` only if both axes are high/medium confidence, each
series has enough points and coverage, and the data rows are non-empty.
Otherwise it is `partial` with explicit `uncertainty` reasons. This honest
status is part of the contract: a plausible-looking redraw with no data is
not reported as success.
