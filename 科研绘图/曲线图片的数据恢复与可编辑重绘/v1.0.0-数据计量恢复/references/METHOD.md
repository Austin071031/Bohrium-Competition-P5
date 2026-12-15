# Measurement method (direction A)

## Why frame + range is the primary calibration

For a standard 2D plot the data box (the spines / frame) spans exactly the axis
limits: left edge = xlim[0], right edge = xlim[1], bottom edge = ylim[0],
top edge = ylim[1]. So once the frame is detected and meta declares `range`,
the pixel->value map is fixed without needing every tick:

- linear: `value = lo + (px - edge_lo) / (edge_hi - edge_lo) * (hi - lo)`
- log y: fit in log10 space, `value = 10 ** (a*px + b)`
- fraction y: `value = lo + (bottom - py) / (bottom - top) * (hi - lo)`

Detected tick marks are then a VERIFICATION: each tick centre is mapped to its
nearest declared value and the pixel residual measured; median > 3px downgrades
confidence to `medium` (source `frame_range_tick_mismatch`). Meta-provided tick
pixel positions, when complete, are authoritative (`meta_pixels`).

When meta has no `range`, fall back to fitting detected ticks (Theil–Sen +
iterative LS outlier rejection), anchoring a uniform tick grid on the frame.

## Frame / tick detection

`axis_mask` = dark AND low-saturation pixels (excludes coloured curves and light
gridlines). Frame edges = rows/columns with the longest dark runs. Ticks = short
dark marks in a band just outside (or inside) the bottom/left edge, clustered
into centres.

## Series separation & extraction

Pixels are assigned to the nearest declared colour (Euclidean RGB, threshold
115) with anti-alias weight `1 - dist/115`; near-gray declared colours also
claim dark ink. Without declared colours, k-means on coloured ink. Lines:
per-column intensity-weighted centroid (sub-pixel), spread recorded. Bars:
columns whose mask reaches the baseline, grouped into runs; top = median of
per-column topmost pixels; x = run centre.

## Uncertainty budget

`sigma_px = sqrt(0.5^2 + centroid_spread^2 + calibration_residual^2)`;
`sigma_y = |dvalue/dpixel| * sigma_px` (log: `a*ln10*value`; fraction:
`(hi-lo)/(bottom-top)`). Per-series mean/max stored in `metrology.json`.

## Re-projection truth check

Each recovered (x,y) is mapped back to pixels with the same calibration and
compared to the observed series mask within a small vertical window. Coverage
= fraction landing on series pixels; RMSE in pixels. High coverage + sub-pixel
RMSE is objective evidence the CSV reflects the picture (not a visual guess).
