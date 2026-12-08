# Failure modes and handling

Every row states what the skill writes into `status` and `limits`. A failure is
never hidden by a fluent report.

| # | Condition | Detection | Handling | Status / limit |
| --- | --- | --- | --- | --- |
| 1 | No manuscript file | `input_inventory.docs` empty or `none` | write a result with empty findings and the reason | `failed`; "没有可读的正文文本" |
| 2 | PDF without a text layer | chars per page < 200 and no OCR | page-level locators; mark every claim `line_map: false` | `partial`; `scanned_no_text_layer` |
| 3 | OCR unavailable or fails | OCR tool absent or returns empty | keep page locators; do not invent sentences | `partial`; `ocr_unavailable` |
| 4 | Truncated text | no terminal punctuation and no reference/conclusion marker, or explicit marker | stop claiming coverage; uncovered sections `not_checked` with reason `truncated` | `partial`; no full-text phrase |
| 5 | Section missing (e.g. no discussion) | section detector | record in `sections_missing`; do not write a discussion quote | `partial` if a required category depends on it |
| 6 | Only an abstract | sections present < 3 | audit what exists; link checks are `to_recheck` | `partial`; "缺少章节" |
| 7 | Reference list absent | no references section | citation support for external sources is `to_recheck`; own-text claims still auditable | `partial` only if citation support is required |
| 8 | Cited source not in input | citation marker but no source file | do not call the citation unsupported; write `to_recheck` with the missing source | `partial`; `to_recheck` |
| 9 | Table cannot be parsed | caption found but no rows or ambiguous columns | locate the caption, not a fabricated cell; table-cell claims become `to_recheck` | `partial` |
| 10 | Figure caption absent | figure reference without caption | use the reference sentence only; figure check `to_recheck` | `partial` |
| 11 | Two columns interleaved | reflow heuristic flags or text order is incoherent | keep line map; mark reading order uncertain | `partial`; `two_column_reflow` |
| 12 | Case id missing | `case.json` has no id | use `UNKNOWN` and state it | `failed`; case identity limit |
| 13 | Output contract absent | no `output_contract` | write the standard fields | `partial` if the task requires a contract; otherwise note only |
| 14 | Budget exhausted | remaining queue items > 0 | write `not_checked` with reason `budget`; keep findings already verified | `partial` |
| 15 | A quote fails verification | `check_evidence.py` code `quote_unverified` | correct the locator or change the finding to `to_recheck`; never edit the source | `partial` if unresolved |
| 16 | A locator is section-only | parser returns `section_only_locator` | replace with an interval or page; if impossible, `to_recheck` | `partial` |
| 17 | Two author claims appear to conflict but one is a hypothesis | stance gate | report `linkage_break`/`evidence_gap`, not `contradiction` | no false positive |
| 18 | Duplicate case residue | `case_id` mismatch in a batch or result | clear `<work>` and rebuild; never merge batches from another case | `failed` |

## Citation-specific rows

| # | Condition | Detection | Handling | Status / limit |
| --- | --- | --- | --- | --- |
| 19 | Citation marker with no reference entry | `bind_citations` returns `orphan_citations` | report `orphan_citation` (CIT-03) at the citing line; do not invent the source | no false positive; marker listed in `limits` |
| 20 | Reference entry never cited | `uncited_references` non-empty | report `citation_absence` (CIT-04) once, or record it as a limits note | suggestion; counted in `limits` |
| 21 | Author-year marker matches two entries | `ambiguous` non-empty | report `citation_ambiguity` (CIT-05); the intended entry is `to_recheck` | partial if unresolved |
| 22 | Cited source is retracted | `source_status_signals` has `retracted` | report `source_status` (SRC-01); support becomes `undetermined`, not `unsupported` | `to_recheck` when no replacement source |
| 23 | Cited source not in the input | marker bound but no source passage | `access: not_in_input`, empty quote, `support_gap` contains `source_not_in_input` | `to_recheck` |

## Rules that apply to every row

- `prepare_case.py` records degradation; it does not raise a stack trace.
- A `failed` run still writes a valid `result.json`; it does not leave a
  half-written file.
- A `partial` run must list every unchecked item and why.
- A missing source is not a contradiction. An unavailable figure is not a false
  number. A hypothesis is not a result.
