# Requirements schema (tolerant reader)

The task's JSON is the only source of requirements. `scripts/spec.py` accepts
top-level or nested objects and records the JSON pointer of every normalised
value in `preflight.json.requirements.sources` and
`result.json.spec.provenance`.

## Recognised fields and aliases

Keys are matched after lower-casing and removing non-alphanumerics, so
`max_file_size_kb`, `max file size (KB)` and `MaxFileSizeKB` are the same key.

| Concept | Typical aliases | Accepted values |
| --- | --- | --- |
| case id | `case_id`, `caseId`, `task_id`, `id` | string/number |
| file name | `file_name`, `output_filename`, `target_file`, `name` (only with a known extension) | relative path; `../` and absolute paths are sanitised |
| format | `format`, `file_format`, `output_format`, `type` | `TIFF`/`TIF`, `PDF`, `EPS` (from a value or extension) |
| width/height | `width_mm`, `width_cm`, `width_in`, `width_pt`, `width_px`, `width`, `fig_width`, nested `width`/`height` | number with optional unit; nested object may carry `unit` |
| size | `physical_size`, `size`, `figsize`, `dimensions`, `canvas` | `[w, h]` or `{width, height(, unit)}` |
| dpi | `dpi`, `resolution`, `resolution_dpi`, `min_dpi`, `ppi` | number, `[x, y]`, or a string such as `"300 dpi"` |
| colour | `color_mode`, `colorspace`, `colour_mode`, `mode` | RGB, RGBA, CMYK, Grayscale/L, Bitmap/1 |
| compression | `compression`, `compression_type`, `tiff_compression`, `pdf_compression` | LZW, Deflate/Zip/Flate, None/Raw, PackBits, JPEG, Group4/CCITT, JPEG2000 |
| font | `font`, `font_family`, `fonts`, `fontname` | string, list, or `{family, embed, type}` |
| font embedding | `font_embed`, `embed_fonts`, `fonts_embedded`, or `embed` inside the font object | boolean/truthy words |
| font type | `font_type`, `pdf_font_type`, `ps_font_type` | `3`/Type3, `42`/Type42/TrueType |
| transparency | `transparent`, `transparency`, `transparent_background`, `alpha` | boolean; `background: "transparent"` or a colour |
| line width | `line_width_pt`, `linewidth`, `min_line_width_pt`, `linewidth` | number or `{value, unit}`; treated as a minimum on visible strokes |
| size limit | `max_file_size`, `max_file_size_kb`, `max_file_size_mb`, `max_file_size_bytes`, `size_limit` | number with a key/value unit |
| vector | `vector`, `require_vector`, `preserve_vector`, `keep_vector` | boolean |
| output contract | `output_contract`, `outputContract`, `deliverables`, `contract` | object, name list, or list of `{name, file}` |

Any other top-level requirement-looking key is reported in
`result.json.spec.unknown_top_level_requirement_keys` and
`preflight.json.uncertainty`; it is not silently treated as a requirement.

## Units and defaults

- Explicit keys carry their unit: `_mm`, `_cm`, `_in`/`_inch`, `_pt`, `_px`.
- A nested object may carry `unit`/`units` (mm, cm, in, pt, px) or a string
  value such as `"180 mm"`.
- Unitless dimensions default to **mm**, except `figsize` (inches). If both
  unitless values match the figure's current figsize in inches within 3 %, they
  are reinterpreted as inches and the change is recorded as an assumption.
- Missing physical size keeps the figure's current size (disclosed). One
  missing dimension is derived from the figure's aspect ratio.
- Missing `file_name` is derived from `format`; a missing extension is appended.
- Missing `format` is inferred from the file extension.
- A unitless `max_file_size` is interpreted by magnitude (>=100000 bytes, >=32
  KB, otherwise MB) and the assumption is disclosed. Prefer an explicit unit.
- The parser is deliberately strict about contradictions: a file extension
  that disagrees with `format` is reported and the format check fails.

## Output contract

If a case declares an `output_contract`, every field is echoed in
`result.json.output_contract`. A field with a produced artifact gets its path;
a field that cannot be mapped gets `null` and a reason, and `status` becomes
`partial`. An explicitly named alternate figure/preflight/result path is
produced as an extra copy when it is a safe relative path. Without a declared
contract the default is `{"figure": <file_name>, "preflight":
"preflight.json"}`.

## Synthetic example

`examples/minimal/requirements_tiff.json` (and `_pdf`, `_eps`) are invented
examples, not official cases. They deliberately exercise TIFF LZW, PDF
transparency plus embedded fonts, EPS embedded Type 3 fonts, and an
`output_contract`.
