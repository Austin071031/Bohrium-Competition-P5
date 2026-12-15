# Render gate: method and interpretation

The gate is deliberately downstream of the exporter. It starts from the actual
finished file, not from the export settings that were requested.

## Reference render

Before it is trusted, the same prepared figure is rendered by matplotlib at the
**export dpi** used for the file. That render is called the *reference*. The
reference has the same layout, fonts, line-width compensation, background and
tight-fit policy as the export. Using the export dpi matters: a figure
re-laid-out at a small probe dpi can move labels and produce a false mismatch.

## File render

- **TIFF**: Pillow decodes the actual file. It is the finished picture.
- **PDF**: Ghostscript renders the page with `pngalpha`; poppler `pdftoppm` is
  the fallback.
- **EPS**: Ghostscript renders the page with `pngalpha` and `-dEPSCrop`.

The file render is made at 96 dpi. The reference is at the export dpi. Both are
brought directly to one common comparison grid (at most 256 pixels on the long
side); neither is compared through a second chain of resizes.

## Metrics

| Metric | Meaning |
| --- | --- |
| `mask_mismatch` | XOR/union of the reference and file ink masks; 0 is a perfect match |
| `mask_mismatch_dilated` | the same XOR/union after a one-pixel dilation, to tolerate anti-aliasing and subpixel placement |
| `ink_ratio` | file ink pixels / reference ink pixels |
| `bbox_iou` | intersection-over-union of the two ink bounding boxes |
| `mean_abs_luma` | mean absolute luminance difference after compositing both on white |
| `reference_size`, `file_size` | native render sizes before the common grid |

Ink is alpha above 8 for transparent renders; for opaque renders it is a
thresholded colour difference from the corner background (white by default).

The match rule is intentionally forgiving of renderer anti-aliasing but not of
a different picture:

```
match = min(mask_mismatch, mask_mismatch_dilated) <= 0.30
        and 0.5 <= ink_ratio <= 2.0
        and bbox_iou >= 0.75
```

A blank file has `ink_ratio` near zero and a zero bbox intersection. A file
that shows a different figure has a high mask mismatch. A missing small label
may stay below the mask threshold; text completeness and clipping are covered
separately by font-cmap/bbox checks, not by the pixel gate alone.

## What the gate is not

It is a visual-presence/fidelity screen, not a scientific proof and not an
OCR check. It does not establish that curve values are correct; that is the plot
script's input. It also does not replace the requirement checks for colour mode,
compression, embedding, ppi or line width, which are measured independently.

## Missing renderer

If neither Ghostscript nor poppler is present, the gate is `applicable: false`
and the report lists "render gate unavailable" under `unverified`. The file is
still structurally measured and the export may still be `success` on the
requirements that could be measured. This is honest partial verification, not
a claim that the file was visually inspected.

## Candidate selection

The default layout policy is `tight`: preserve relative typography and scale
the whole tight content into the page. If the gate reports a failure in
`render_match`, `no_clipped_text` or `not_blank`, a second candidate with the
`shrink` policy is exported and audited. It shrinks only overflowing labels
before falling back to a tight fit. Candidates are ranked by all-pass, then by
fewer failed checks, then by render-gate pass and mask mismatch. The chosen
candidate is copied to the final `file_name`; both candidates' summaries are
recorded in `preflight.json.gate.candidates` and `result.json.gate.candidates`.
