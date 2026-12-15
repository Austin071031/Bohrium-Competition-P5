# Independent SVG read-back verification

`scripts/verify_figure.py <output_dir>` opens the produced files rather than
using the renderer's objects. It writes `verify_report.json` and exits 0 only
when every applicable check passes.

## Checks

| Check | Meaning |
| --- | --- |
| `figure_exists`, `result_exists`, `manifest_exists` | the three files were actually written |
| `svg_xml_valid` | `figure.svg` parses as XML |
| `width_matches_target` | SVG `width` equals the requested attribute (from the manifest/result or `--expected-width`) |
| `viewbox_valid` | `viewBox` has four finite numbers and positive width/height |
| `no_image_elements` | no `<image>` (no embedded raster) |
| `text_elements_present` | at least one real `<text>` element |
| `manifest_text_count_matches` | manifest text count equals actual SVG text elements |
| `no_placeholder_or_nonvalue_text` | no `nan`, `<fill>` or placeholder token in visible text |
| `expected_labels_present` | axis labels, branch keys, panel titles and the capacity unit label from the manifest are in the SVG text |
| `panel_titles_present` | all four `(a)`-`(d)` panel titles are present |
| `capacity_unit_label_matches_basis` | the unit label agrees with the resolved basis |
| `polylines_numeric_and_inside_canvas` | every polyline has finite, paired coordinates inside the viewBox |
| `capacity_series_count_matches_result` | the drawn capacity-point count equals the number of result cycles with a capacity value for the configured basis |
| `ce_series_count_matches_result` | the drawn CE-point count equals the number of result cycles with a CE value |
| `retention_series_count_matches_result` | the drawn retention-point count equals the number of result cycles with retention at/after the reference |
| `profile_series_match_cycles` | every drawn profile series has >=2 points and belongs to a cycle in the result table |
| `profile_polylines_present` | the SVG has at least as many polylines as profile series |
| `target_cycle_annotation` | when a target cycle is supplied, a `target N` text exists |
| `reference_cycle_annotation` | when retention is drawn, a `reference cycle N` text exists |
| `missing_cycle_guides_present` | missing cycles inside the plotted span get visible guides |
| `no_raw_python_none` | no literal `None` leaked into visible text |
| `result_status_known` | status is `success`, `partial` or `blocked` |
| `result_manifest_width_consistent` | result and manifest agree on the width attribute |

## Interpretation

- `passed: true` means all checks that apply to this figure passed. A `partial`
  data status can still have a verified figure: the figure exists, the missing
  measurements are still missing, and the drawn points match the result.
- A failed check is listed under `failed`. The main `plot_cycles.py` lowers its
  status to `partial` and names the failed checks in `status_reason`; it does
  not claim a success.
- A `blocked` result writes a minimal figure and a verification record with
  `passed: false` and a `blocked` note; there is no measured figure to verify.
- Tampering test (in the self-test): changing `width="170mm"` to another value
  in an otherwise good SVG makes `width_matches_target` fail. This demonstrates
  the verifier reads the file, not the renderer's memory.

## How to fix a failed check

1. Read `verify_report.json` → `failed` and the matching check `detail`.
2. If the failure is `width_matches_target`, inspect the spec's
   `figure_width*` key and `render_spec.json`; rerun, do not edit the SVG.
3. If it is a series-count failure, compare the result's `cycles` with
   `figure_manifest.json`; fix the input/basis/CE/retention setting that
   produced the disagreement.
4. If an annotation or label is missing, check that the corresponding input
   (target cycle, reference cycle, missing cycles) exists and that the chosen
   panel was rendered; rerun the whole pipeline.
5. Never edit `figure.svg` by hand to silence a check. Rerun
   `scripts/plot_cycles.py` and then `scripts/verify_figure.py`.

## Limits of the check

- It verifies the drawn file against the computed result and manifest; it does
  not independently remeasure the original CSV. The CSV→result table layer is
  covered by the skill's column/unit/counter rules and the self-test fixtures.
- It checks count and placement consistency, not aesthetic preference. Layout
  readability is governed by `references/render-spec.md`.
