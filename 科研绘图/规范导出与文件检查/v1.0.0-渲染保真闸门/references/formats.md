# Format capabilities carried by this skill

| Property | TIFF | PDF | EPS |
| --- | --- | --- | --- |
| physical page | pixels + ppi tags (rounded) | MediaBox (exact) | HiResBoundingBox (exact) |
| raster output | yes | optional embedded images | optional embedded images |
| vector paths/text | no | yes | yes |
| embedded fonts | n/a | TrueType (default) or Type 3 | Type 3 (default) or 42 |
| RGB / RGBA | RGB / RGBA | RGB content | RGB operators |
| CMYK | Pillow conversion | Ghostscript `DeviceCMYK` | `setcmykcolor` substitution |
| grayscale | Pillow conversion | Ghostscript `DeviceGray` | `setgray` substitution |
| transparency | alpha channel | page/content transparency | page transparency; object alpha flattened |
| compression | LZW / Deflate / PackBits / JPEG / ... | Flate content streams, image filters | plain PostScript text |
| minimum line width | enforced in render, then fitted | effective CTM-aware value | `setlinewidth` × wrapper scale |
| page fitting | Pillow aspect-preserving fit | `pypdf` content transform (Ghostscript fallback) | PostScript wrapper |
| file-size limit | measured and reported | measured and reported | measured and reported |

## Honesty rules

- A requested property that cannot exist in a format is reported as
  `applicable: false`, not as a silent pass. Examples: vector preservation or
  font embedding on TIFF.
- A requested conversion that needs a missing external program is not faked.
  The raw export is kept and the failure is in the report.
- ppi tags are not an interpolation claim. If a source image is lower ppi, the
  report says the source native ppi is lower.
- Content is never redrawn, cropped or substituted. Layout may wrap labels,
  clamp figure-level text, fit the whole tight bbox, or (in the alternative
  candidate) shrink overflowing labels; those actions are recorded in
  `export_context.prepare.layout` and `preflight.json.gate.layout`.
- TIFF pixel dimensions are `round(mm / 25.4 × dpi)`; physical size measured
  back from those pixels is allowed a `max(0.25 mm, 12.7/dpi)` tolerance.
