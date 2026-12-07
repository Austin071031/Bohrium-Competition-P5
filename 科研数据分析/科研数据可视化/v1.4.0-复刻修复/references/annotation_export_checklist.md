# Annotation, verification and export checklist

Two lists. The first is what a finished figure must answer; the second is how to
recheck it without trusting the pipeline's own summary. Both are keyed to the
task statement's delivery table.

## 1. Figure elements the statement names, one line each in the caption

`figure_caption.md` answers every element below. Elements the figure does not
use are written as *not used* **with the reason**, never omitted — a reader
checking the caption against the figure must not find a claim the figure does
not show, and must not find an element silently missing.

| Element | Where it is answered | When it is "not used" |
|---|---|---|
| Axis titles and ticks | caption `Axis titles and ticks`, and on the axes themselves | vertical-axis-only or count-axis charts |
| Units | caption `Units`, and in the axis label from the data dictionary or the parenthesised part of the column name | no numeric axis column |
| Legend | caption `Legend`, and in the axes whenever more than one series is drawn | a single series, or categories already labelled by the x ticks |
| Error bars and significance marks | caption `Error bars and significance marks` | a chart that encodes the distribution directly; no test is ever computed, so no significance mark is ever claimed |
| Colour-scale range | caption `Colour-scale range` | no continuous colour scale is used — always the case here, since categories use position plus discrete palette hue |
| Caption | `figure_caption.md` itself | — |
| Panel numbering | caption `Panel numbering` | single panel (always) |
| Scale bar | caption `Scale bar` | no physical length scale in the materials |
| Export format and resolution | caption `Export format and resolution` | never — the export always happened or the run is `partial` |

Caption-writing function: `caption_of()`. Deliberately **not** drawn on the
figure: sample-size text, `error bars: SD` text, per-bar `n`, box-plot `n` on the
ticks. Those are tabulated in the caption and in `element_manifest.json` instead,
so the drawn geometry stays the geometry the source produces.

## 2. Independent recheck, without trusting the pipeline

```bash
# 1. rerun the chain on the same case
python3 scripts/run.py --input /input --work /app/work --output /app/output

# 2. recompute every plotted element from the source table, with its own reader
python3 scripts/verify_manifest.py --input /input --output /app/output

# 3. redraw the figure from the embedded aggregates and diff it
cd /app/output && python3 plot_script.py
```

Exit codes: 0 = agreed, 1 = a value disagreed, 2 = the artifact or table was not
readable. Step 2 recomputes each element with its own CSV/SQLite reader and its
own implementation of the documented cleaning rule, so it is a genuine second
opinion rather than a second call into the same code.

### What `element_manifest.json` contains

| Key | Meaning |
|---|---|
| `inputs[]` | SHA-256 of `case.json`, `task.md` and the source table, plus byte sizes |
| `environment` | Python, executable, platform, matplotlib and numpy versions |
| `cleaning_rule` | The exact rule applied before any number was aggregated: the numeric parser (including the leading-dot limitation), the missing policy, the duplicate policy, the outlier policy |
| `source_table` | Path and rows remaining after preparation |
| `totals` | Element checks performed, observations used, not-applicable entries, mismatches |
| `sample_adequacy` | Observations that reached the figure, and whether that is ≥ 2 |
| `elements[]` | One row per plotted element |

Each `elements[]` row carries:

| Field | Meaning |
|---|---|
| `element` | Human-readable description of the mark |
| `kind` | Machine-readable recipe key consumed by `verify_manifest.py` |
| `source` | `file:line` of the first source row behind the value |
| `recompute` | The formula, in words, including the n it used |
| `value` | The value recomputed from the prepared source rows |
| `drawn` | The value handed to the renderer |
| `matches_drawn` | `true` / `false`, or `null` for a derived row (e.g. a bin-edge list) that has nothing to compare against |
| `drawn_source` | Set when the second opinion came from the renderer itself (`numpy.histogram`, `matplotlib.cbook.boxplot_stats`) |

### Renderer cross-checks

Where the libraries are importable the manifest does not merely re-derive its own
rule; it compares against the implementation that actually draws:

- histogram bin edges and per-bin counts against `numpy.histogram(vals, bins=Sturges)`;
- box quartiles, whiskers and outlier counts against
  `matplotlib.cbook.boxplot_stats(vals, whis=1.5)` — the same call `ax.boxplot`
  uses, so the box in the figure is checked by the renderer's own statistics.

A mismatch is never swallowed: it is counted in `totals.mismatches`, written to
`exceptions` as `element_manifest_mismatch`, and lowers `status` to `partial`.

## 3. Export checklist

| Check | Standard | How to verify |
|---|---|---|
| Raster resolution | PNG at 300 dpi, figure box 6.5 × 4.0 in | `quality_checks.json` → `export_png_nonempty`; open the PNG and read its DPI |
| Vector currency | PDF with `pdf.fonttype = 42` (TrueType embedded, text stays editable) and SVG with live text | `export_pdf_nonempty`, `export_svg_nonempty`; search the SVG for `<text>` |
| CJK glyphs | No tofu boxes: the font is chosen by measured glyph coverage over the actual strings to be drawn | open the SVG/PNG; the chosen family is recorded in `plot_script.py` as `_cjk_font` |
| Baseline | Bars never truncate the y baseline | caption `Axis titles and ticks`; manifest `zero_baseline` |
| Reproducibility | `plot_script.py` redraws the delivered figure byte for byte from the embedded aggregates | step 3 above; compare the PNG digest before and after |
| Honesty | No element is claimed that the figure does not draw | `element_manifest.json` → `elements[].matches_drawn`; caption element list |
| Degenerate input | Zero or one observation reaching the figure is reported as `partial`, not `success` | `sample_adequacy` and the `insufficient_observations` exception |
