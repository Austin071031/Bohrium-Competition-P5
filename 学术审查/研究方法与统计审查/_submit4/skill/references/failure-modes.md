# Failure modes

Each row names a condition, how to detect it, and what to write. The rule
underneath all of them: a partial answer that states its limit beats a complete
answer that invents one.

| # | Condition | Detect | Response |
| --- | --- | --- | --- |
| 1 | No manuscript in `/input` | `input_inventory.json` has `degraded: no_manuscript_found` | `status: failed`, `limits` names the missing input, no findings |
| 2 | PDF has no text layer | `docs[].scanned` true, `line_map` false | page-level locators, `needs_review` for anything needing a line, `status: partial` |
| 3 | OCR produced garbage | extracted text has a high ratio of non-word characters | say so in `limits`; do not report findings from unreadable text |
| 4 | Text ends mid-sentence | `text_completeness.truncated` true | never claim full coverage; uncovered queue items go to `not_checked` with reason `truncated`; `status: partial` |
| 5 | Section headings not found | `section_confidence: low` | locate by paragraph instead; do not assign a facet from a guessed section |
| 6 | Two-column layout merged | `degraded` contains `two_column_reflow` | spot-check that quotes read as whole sentences before quoting |
| 7 | Table split across pages | continuation rows appear after a blank line | treat the continuation as part of the same table; do not report a false row-sum defect |
| 8 | Figure content needed but only a caption exists | finding would need the plotted values | `needs_review`, name what would resolve it (source data or the figure itself) |
| 9 | Statistic present, df absent | `recompute` status `indeterminate`, `missing: df` | `insufficient` + `needs_review`; never guess df |
| 10 | p present but no test named | same | `insufficient`; say which test would make it checkable |
| 11 | Error bars unlabelled | `recompute` status `unspecified` | `insufficient` or `suggestion`; do not call it an error |
| 12 | Rounding difference only | `delta` inside the stated tolerance | `checked_clean`, not a finding |
| 13 | Same number appears twice with a different value | two locators | one finding, `locator` on the first, `also_at` on the second; do not split into two |
| 14 | Cited source not in the input | citation judged unsupported | `needs_review` with `to_recheck`; never call the citation wrong |
| 15 | Mixed Chinese and English | quotes and revisions in the manuscript's own language | normalisation handles the quotes; write `basis` in Chinese |
| 16 | Case has no `output_contract` | `inventory.output_contract` empty | deliver the standard keys, note it in `limits` |
| 17 | Work directory holds a previous case | `case_id` in batches differs from `/input/case.json` | the gate rejects it; re-run `prepare_case.py` first |
| 18 | Budget nearly exhausted | fewer than 300 s left | finish the current batch, run `finalize_result.py`, leave the rest `not_checked` with reason `budget` |

## Status mapping

| Situation | `status` |
| --- | --- |
| All tier-1 items adjudicated, all facets and requirements answered | `success` |
| Some items `not_checked`, or truncation, or `needs_review` gaps | `partial` |
| No readable text at all | `failed` |

## What never changes

The quote stays verbatim. If a quote fails verification, the locator was wrong,
or the extraction is degraded. Editing the quote to make the gate pass destroys
the only thing that makes the finding checkable.
