# Export rules and honest degradation

## Figure handling

`make_figure()` is imported with the Agg backend after a temporary chdir to the
script directory. The returned Figure is resized to the requirement (or keeps
its size when none is given). Fonts requested by the requirements are applied
to every visible Text artist with installed fallbacks for glyphs missing from
the primary font. Visible line widths and marker-edge widths below the
requested minimum are raised; zero-width (invisible) strokes are left alone.

Layout is measured before export. Every visible Text is compared with the
figure canvas. If anything overflows, the pipeline tries constrained layout,
wraps long horizontal labels, shrinks overflowing text (bounded at 5 pt), moves
figure-level text inside, and finally fits the tight bbox into the requested
page. The method is written to `preflight.json.export_context.layout`. Fitting
scales content as a whole; it never drops text. The tight EPS path wraps the
original Prolog and body in a PostScript scale; it does not rasterise.

## TIFF

- Pixel size is `round(width_mm / 25.4 * dpi)` by the same for height; the
  figure is sized at `pixel/dpi` so the physical size is the best attainable on
  the pixel grid.
- Colour conversions use Pillow: RGB/RGBA, CMYK, L (or LA when transparent),
  1 (bitmap). Transparent RGB is RGBA; opaque files are flattened on the
  background (white by default). Alpha is never invented or silently dropped
  for an explicitly transparent requirement (CMYK cannot carry alpha; that
  check fails).
- X/Y resolution tags and the compression tag are set explicitly. If the
  compression is not specified, the smallest lossless permitted algorithm that
  fits the size limit is chosen; if a compression is specified it is not
  silently changed, and an over-limit file is reported as a failure.
- Line width is enforced on the figure before rasterisation and reported with
  its method; a raster file cannot encode line widths as a vector property.

## PDF

- Matplotlib's PDF backend writes embedded TrueType subsets
  (`pdf.fonttype=42`) unless the requirements ask for Type 3. Stream
  compression follows the requested None/Flate setting.
- Page size is the exact MediaBox. Colour changes (CMYK or grayscale) and
  page fitting use Ghostscript (`pdfwrite`) when available, with image
  downsampling disabled. If Ghostscript is unavailable, the file is still
  written in RGB and the colour/fit checks fail honestly.
- Transparency is preserved as PDF alpha; partial-alpha ExtGState values are
  recorded. Embedded image ppi is measured from `pdfimages -list` or from the
  content `cm ... /Name Do` placement. Source images with native ppi below the
  requested dpi are disclosed; the file is not claimed to contain new native
  detail.
- Raster-only pages are not presented as vector; `vector_preserved` is only a
  gating check when the requirements ask for it.

## EPS

- Matplotlib EPS with `ps.fonttype=3` embeds Type 3 glyphs and preserves the
  exact `HiResBoundingBox`; no rasterisation and no full-page flattening.
- Colour changes replace `r g b setrgbcolor` with `setgray` or
  `setcmykcolor` using the standard monotonic RGB→process-CMYK formula. Page
  size, fonts and vectors are unchanged. 3-component `colorimage` data is not
  converted; if it remains, the colour check reports the mixed result instead
  of claiming success.
- Tight-bbox fitting wraps the original Prolog and body in `gsave scale
  translate ... grestore`, fills the target page with the opaque background
  when required, and keeps the exact target page box. The wrapper scale is
  recorded and applied when measuring line widths.
- EPS has no object-level alpha. A transparent background is produced by
  omitting the page background; semi-transparent artists are flattened. This is
  always listed in `limitations` and, for a transparent requirement, in
  `uncertainty`.

## What is never done

- DPI labels alone are never changed to satisfy a resolution requirement.
- A low-resolution image is never upscaled and described as recovered native
  detail. Resampling at the requested export DPI is legitimate and disclosed.
- No network, no model requests, no credentials are used.
- External software is never claimed to have been tested unless a render
  actually ran; `preflight.json` records the renderer, or says it was
  unavailable. Structural readability is reported separately from optional
  rendering.
