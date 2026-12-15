# preflight.json and result.json fields

## preflight.json (schema `artwork-preflight/v1`)

Top-level keys:

- `case_id`, `skill`, `skill_version`, `file` (`name`, `path`, `format`,
  `bytes`), `all_pass`, `passed_count`, `check_count`, `failed_checks`.
- `checks`: object keyed by check name; `checks_list`: the same records as a
  list. Every record has `name`, `required`, `measured`, `pass`, plus `method`
  and optional `source` (the requirement JSON pointer), `tolerance_mm`,
  `applicable`, `note`, `unit`, `required_bytes`, `measured_bytes`.
- `measured_file`: the raw measured summary (format, bytes, width/height px and
  mm, dpi, colour mode, compression, fonts, embedded flag, transparency,
  minimum line width, vector ops, embedded images, render result).
- `requirements`: the normalised requirements, their JSON-pointer provenance and
  the declared output contract.
- `export_context`: layout repair methods/shrink counts/fit, line-width
  enforcement, save method, font plan, source image native ppi and
  `source_has_color`.
- `measurement`: the full reader output (font list with embedded flags, image
  ppi, colour operators/spaces, ExtGState alpha values, optional render stats).
- `uncertainty`: reading assumptions, substitutions and unverified items.
- `limitations`: properties the format cannot carry (for example EPS object
  alpha, TIFF line-width metadata, tight-fit scaling).
- `unverified`: checks that could not be performed (for example no external
  renderer).
- `notes`: explicit statement that external compatibility is not claimed when
  no render ran.

### Check names

`file_name`, `file_exists`, `format`, `width_mm`, `height_mm`,
`physical_size_mm`, `dpi`, `color_mode`, `compression`, `font_family`,
`fonts_embedded`, `font_type` (only when requested), `transparent`,
`min_line_width_pt`, `max_file_size_kb|mb|bytes`, `vector_preserved` (only when
requested), `text_complete`, `no_clipped_text`, `readable`, `not_blank`.
Requirements that are absent are not invented. Checks a format cannot carry are
marked `applicable: false` with an explanation and `pass: true` only where the
absence is genuinely not applicable; impossible requirements fail.

`all_pass` is true only when every gating check passed. It does not include
optional renderer availability. The report states separately whether an actual
Ghostscript/poppler render ran; no external compatibility is claimed when it did
not.

## result.json (schema `contest-result/v1`)

- `case_id`: from the requirement (`case_id`/id) or, when absent, the
  requirement file stem; the fallback is recorded.
- `status`: `success` only when `preflight.all_pass` is true, the figure exists,
  and no declared output-contract field is unresolved; otherwise `partial`.
- `skill`, `skill_version`.
- `outputs`: absolute paths of the figure, preflight and result.
- `output_contract`: every declared field mapped to a produced artifact path or
  `null` with a reason. Without a declared contract: `figure` and `preflight`.
- `summary`: `all_pass`, counts, failed checks, figure size, fit method,
  warning count.
- `uncertainty`, `limitations`, `unverified`: copied/aggregated from the
  preflight and contract mapping.
- `spec`: the normalised requirement summary with assumption and pointer
  provenance.
- `preflight`: the complete preflight report (so the result is self-contained).
- `run`: script, format, file name, Python and matplotlib versions, exit code.
- `environment`: offline, no network, no model requests, no credentials.

Exit code is 0 when the figure was produced (even if some checks failed and the
status is `partial`); it is 1 when no figure could be produced (the two JSON
reports are still attempted); malformed command lines return 2.

## Observed local checks

The synthetic example and the local edge cases (CMYK/gray TIFF, PDF/EPS colour
conversion, transparency, CJK fallback, image ppi, alias/nested requirements,
layout overflow, size-limit failure, contract alternates) are summarised in
`SUBMISSION.md`. They are synthetic local fixtures; no official case or score
is claimed.
