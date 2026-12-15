---
name: curve-data-metrology
description: >
  Recover visually-recognisable data from a 2D line/bar curve image (PNG/JPG)
  plus a meta.json coordinate description, treating every number as a
  measurement: robust pixel->value calibration (linear x; linear/log/frame-
  fraction y), colour-based series separation, sub-pixel curve/bar extraction,
  a per-point uncertainty budget, and a re-projection fidelity check against
  the original pixels. Re-renders an editable figure.svg and writes data.csv
  (series,x,y) + result.json. Use when asked to digitize a curve picture,
  recover data from a plot image, run digitize.py <image> <meta.json> <outdir>,
  or rebuild an editable vector figure from a raster curve with traceable
  calibration evidence.
---

# Curve Data Metrology

Measurement-first digitization. The recovered CSV is an *estimate read off the
picture*, not the lost original record. Every value carries calibration
evidence and an uncertainty; gaps stay gaps (never interpolated into fake data).

## Runtime contract

- Input: `/input` holds the curve image (`*.png`/`*.jpg`) and `meta.json`.
  Work dir: `/app/work`. Output: `/app/output`.
- Required outputs in `/app/output`: `data.csv` (header `series,x,y`),
  `figure.svg` (editable `<text>` + real vector primitives, NO embedded raster),
  `result.json` (unified contract: `case_id`, all `output_contract` fields,
  honest `status`). Extra evidence: `metrology.json`, `run.log`.
- Entry point (contest-fixed CLI): `digitize.py <image> <meta.json> <output_dir>`.

## Run it (do this first)

```bash
SKILL_DIR="$(cd "$(dirname "<path to this SKILL.md>")" && pwd)"
mkdir -p /app/work /app/output
python3 "$SKILL_DIR/digitize.py" /input/<image> /input/meta.json /app/output
```

Then verify, in order:

1. `/app/output/result.json` parses; note `status` and `case_id`.
2. `data.csv` header is exactly `series,x,y`; every declared series appears.
3. `metrology.json` calibration `confidence` is `high`/`medium` for both axes
   and `reprojection_fidelity` coverage >= 0.6 with small `rmse_px`.
4. `figure.svg` has `<text>` labels and `<polyline>`/`<rect>` data objects,
   and contains no `<image>`/base64.
5. `status == "success"` only when both axes calibrate, every series yields
   data, and mean re-projection coverage >= 0.6. Otherwise report `partial`
   with the reasons in `uncertainty` — partial is honest, not a failure to hide.

If inputs are mounted elsewhere, pass those paths; the script is path-agnostic.
Never invent `case_id`: it comes from `meta.json` (`case_id`/`id`) else the
image/meta file stem.

## What the pipeline decides (rules you must not override)

1. Parse `meta.json` tolerantly (axis/series aliases): [references/META_SCHEMA.md](references/META_SCHEMA.md).
2. Detect the plot box. The box edges ARE the axis limits, so calibrate from
   frame + declared `range`; detected tick marks VERIFY the fit (mismatch > 3px
   downgrades confidence). Meta-provided tick pixel positions are authoritative.
   Log y fits in log10 space; fraction y uses frame height. See [references/METHOD.md](references/METHOD.md).
3. Separate series by nearest declared colour (anti-alias weighted); k-means
   fallback when colours are absent. Lines: per-column sub-pixel centroid.
   Bars: baseline-anchored column runs, top-edge median.
4. Propagate a pixel sigma (quantization + centroid spread + calibration
   residual) into a per-point `sigma_y`; record it in `metrology.json`.
5. Re-project recovered (x,y) back to pixels and compare with observed series
   pixels (coverage + RMSE). This is the truth check that the CSV reflects the image.
6. Re-render `figure.svg` from meta (ranges, ticks, axis names, series colours,
   legend) with real text and vector primitives. Never embed the source bitmap.
7. Honesty: unreadable inputs / failed calibration -> `status=partial` + reason,
   exit 0. No fabricated points, no fabricated calibration.

## If the script cannot run (fallback, still honest)

Read `meta.json`; locate the plot box edges in the image; map edge pixels to the
declared axis range (log10 for log y; frame height for fraction y); for each
series colour trace the curve column-by-column (centroid) or read bar tops;
write `data.csv` (`series,x,y`), an editable `figure.svg` (text + polyline/rect,
no raster), and `result.json` (`case_id`, `output_contract` fields,
`status: partial` if anything is unverified). Contract: [references/CONTRACT.md](references/CONTRACT.md).

## Self-check fixture (SYNTHETIC, not an official case)

```bash
python3 "$SKILL_DIR/scripts/make_examples.py" /app/work/fixtures
python3 "$SKILL_DIR/digitize.py" /app/work/fixtures/linear2/curve.png \
        /app/work/fixtures/linear2/meta.json /app/work/linear2-out
python3 "$SKILL_DIR/scripts/selftest.py" /app/work/selftest --preview-dir /app/work/preview
```

`selftest.py` runs 5 synthetic cases (linear 2-line, log-y, grouped bars,
frame-fraction y, meta-pixel ticks) + degradation + determinism: 74 checks.
Fixtures are generated by script (the bundle ships no binary images).

## Limits

2D line/bar plots only. Recovers visually-recognisable data, not lost原始 records.
No natural photos / illustrations / engineering drawings. Needs numpy + Pillow
(stdlib PNG fallback for PNG; JPG requires Pillow). See [references/LIMITS.md](references/LIMITS.md).