# audit.json — E / S / R audit

`scripts/svg_audit.py` re-parses `figure.svg` with an XML parser. It never
looks at the extraction masks. It returns a JSON report and a final
`verdict` (`pass`/`fail`).

## E — editability

- `raster_free`: no `<image`, no `base64`, no `foreignObject`.
- `text_nodes`: real `<text>` elements, not text converted to paths.
- `tick_text_nodes` vs `tick_text_expected`.
- `axis_label_text`: x-label and y-label text elements are present and match.
- `legend_text_nodes`: legend entries are real text.
- `series_groups` / `expected_series` and `vector_series` /
  `all_series_vectors`: every series has a `<polyline>`, `<path>` or `<rect>`
  in its `data-series` group.
- `legend_group_match`: the legend group is present exactly when expected.

## S — style correspondence

`style` compares the rendered SVG against the render contract:

- tick values (`data-value`) and tick labels for both axes;
- axis label text;
- legend entries, in order;
- each series colour appears as a stroke/fill in its group;
- the number of frame lines equals 2 + top + right from `spines`;
- grid group presence equals the contract's grid flags;
- title text;
- legend group presence.

Any mismatch becomes an `issues` entry and makes the verdict fail.

## R — round-trip

For each series, the audit reads the SVG geometry:

- line: `<polyline class="curve">` points;
- bar: `<rect class="bar">` centre and top edge.

It inverts the contract's plot-area/axis transform (linear or log) to recover
data coordinates, then compares them, point by point, with `data.csv`. Per
series it reports `n_svg`, `n_csv`, `nrmse`, `max_abs` and `pass`; `nrmse` is
the RMS of normalised x and y errors (log10 for log axes). The round-trip
passes when `nrmse < 0.01` and the counts match. A point-count mismatch or
mapping failure is an issue.

## Verdict

`verdict` is `pass` only when the SVG is raster-free and there are no issues.
`digitize.py` (which forwards to `recover.py`) sets final `status` to `success` only if the measurement status
was success **and** the audit verdict is pass; otherwise `partial`, with the
audit issues in `uncertainty`.
