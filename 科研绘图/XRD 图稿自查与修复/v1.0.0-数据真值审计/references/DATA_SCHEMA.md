# data.json schema tolerance

The contest does not fix one data.json schema across cases. The expectation
compiler (`scripts/expect.py`) walks the whole JSON tree and recognises
records by key aliases + value shapes, recording a JSON pointer for every
fact. Supported aliases (case-insensitive):

| Concept | Recognised keys |
| --- | --- |
| case id | `case_id`, `caseid`, `id`, `task_id`, `case` |
| sample list | `samples`, `sample_list`, `specimens`, `curves`, `patterns`, `series` |
| sample name | `name`, `sample`, `sample_name`, `label`, `title`, `id` |
| sample colour | `color`, `colour`, `line_color`, `stroke`, `curve_color` (hex 3/6, `rgb()`, common names) |
| curve points | `points`/`pattern`/`data`/`curve`/`xy`/`profile` as `[[x,y],...]` or `{x:[...],y:[...]}` / `{two_theta:[...],intensity:[...]}` |
| peak list | `peaks`, `peak_list`, `reflections`, `labels`, `peak_labels` |
| peak angle | `two_theta`, `2theta`, `2θ`, `tth`, `position`, `angle`, `x`, `pos` |
| peak hkl | `hkl`, `miller`, `miller_index`, `plane`, `label`, `index` |
| peak intensity | `intensity`, `i`, `rel_intensity`, `relative_intensity`, `height`, `y`, `value` |
| card list | `standard_cards`, `cards`, `pdf_cards`, `reference_cards`, `standards`, `references` |
| card number | `pdf_number`, `pdf`, `card`, `card_number`, `pdf_id`, `pdf_card`, `jcpds`, `icdd`, `number` |
| card lines | `lines`, `peaks`, `sticks`, `reflections`, `data` |
| axes | `axes`, `axis`, `layout`, `figure`, `plot`, `settings`, `config` |
| x ticks | `x_ticks`, `xticks`, `ticks`, `x_tick_values`, `tick_values` |
| x range | `x_range`, `xrange`, `x_lim`, `xlim`, `range` |
| axis titles | `x_label`/`xlabel`/`x_title`, `y_label`/`ylabel`/`y_title` |
| output contract | `output_contract`, `outputContract`, `contract` |

Notes:

- A sample needs a name plus at least one of points/peaks/colour to be
  recognised; samples are de-duplicated by normalised name, keeping the
  richest record.
- `label_required` on a peak comes from explicit flags (`label`,
  `show_label`, `labelled`, `annotate`). Peaks without flags are audited
  when a label exists near the apex, but a missing label is only reported
  when the flag demands it — absence of an optional label is not an error.
- Colours are normalised (3-digit hex expanded, `rgb()` converted, named
  colours mapped) before comparison; comparison is case-insensitive.
- The selftest's alias fixture renames nearly every key
  (`specimens`/`sample`/`colour`/`pattern{x,y}`/`reflections{position,miller,value}`/
  `pdf_cards{card,sticks}`/`layout.ticks`) and must yield the same verdicts.

## What is NOT inferred

- No phase identification from peak positions.
- No intensity rescaling or curve regeneration: points are read-only truth.
- No guessing of undeclared colours: if neither data.json nor the bound
  curve provides a colour ground truth, the legend colour slot is
  `ambiguous` (reported, not repaired).
