# Failure modes and handling

Each row states how the condition is detected, what the skill does, and how the
result records it. "Never" means the skill must not fabricate a substitute.

| ID | Condition | Detection | Action | Result state |
| --- | --- | --- | --- | --- |
| FM-01 | No manuscript file in `/input` | `pick_manuscript` returns none; `degraded` has `no_manuscript_found` | write a `failed` result with the input inventory; no findings | `status: failed`, limit "no readable manuscript" |
| FM-02 | PDF has no text layer (scanned) | characters per page < 200; `pdftotext` empty | try `pypdf`, then byte-level extraction; if still empty, degrade to page-level locators; record `line_map: false` | `partial`; limit names the page-level fallback |
| FM-03 | `pdftotext` missing or crashes | tool check and subprocess return code | fall back to `pypdf`, then byte-level; never abort | `partial` if text quality is reduced; record the tool used |
| FM-04 | PDF is encrypted or damaged | reader raises or returns zero pages | record `pdf_unreadable`; if a text companion exists, use it and say so | `partial` or `failed` if nothing is readable |
| FM-05 | Two-column layout interleaves lines | column-gap heuristic or repeated short lines | reflow by column before line numbering; record `two_column_reflow` | `partial` only if reflow confidence is low |
| FM-06 | Table continues across pages | `(continued)`, repeated header, or table caption on the next page | merge into one table block; use `(cont.)` in the cell locator | no status change; record `table_merged` |
| FM-07 | Table is an image | no numeric cells under a table caption; caption present | do not invent cells; mark the table `needs_review` with the caption locator | `partial`; limit "table image not parsed" |
| FM-08 | Figure values cannot be read | figure caption exists but no data labels | report only what the caption states; do not estimate bars | `partial`; limit "figure values not recoverable" |
| FM-09 | Section headings absent | fewer than three headings found | paragraph clustering plus keyword scoring; set `section_confidence: low`; locators use page + paragraph | `partial`; limit "section detection degraded" |
| FM-10 | Mixed Chinese and English | both scripts exceed a threshold | headings accepted in both languages; quote normalisation folds width and punctuation | no status change |
| FM-11 | Only an abstract is provided | document shorter than ~1500 characters and no methods/results headings | mark methods/results/discussion `not_applicable` with reasons; audit the abstract only | `partial`; limit "abstract-only input" |
| FM-12 | Statistical output is missing | p or estimate present but no n, df, SE or test name | R-check becomes `indeterminate` with a named missing field; finding is `insufficient` + `needs_review` | `partial` if it affects the main claim |
| FM-13 | Language makes the claim ambiguous | a sentence can support two readings | record both locators, use `needs_review`, ask for the protocol or analysis output | `partial` |
| FM-14 | A quoted line moved after re-extraction | `quote_unverified` in `recompute.json` or `check_evidence.py` | fix the locator, not the number; if the line is gone, withdraw the finding | no silent pass |
| FM-15 | Previous case residue in `/app/work` | `prepare_case.py` clears `text/`, `findings/`, `stat_facts.json`, `recompute.json` first; check compares `case_id` | never merge batches from another case | `case_mismatch` rejection |
| FM-16 | Model cannot write files | file tool unavailable | write the same JSON with `python3 - <<'PY'`; do not leave results only in the reply | no status change |
| FM-17 | Budget is nearly exhausted | less than 300 seconds or fewer than 8 requests left | finish the current batch, run check and finalize; put unjudged queue items in `coverage.not_checked` with `budget` | `partial` |
| FM-18 | Output contract is absent | `case.json` has no `output_contract` | write `output_contract: {}` and the standard keys; add a limit sentence | `partial` only if a required key is unknown |
| FM-19 | Output contract has an unknown key | key has no synonym in the mapping table | keep the key at top level with `null` and a limit; never omit it | `partial`; limit names the key |
| FM-20 | Design type is ambiguous | two design keywords conflict | record both, let the model confirm in batch 1; absence claims wait for confirmation | `partial` if unresolved |
| FM-21 | Absence claim finds a hit | `verify_absence.py` returns `verified: false` | withdraw or convert to `insufficient` with `reported_where`; do not keep "not reported" | gate rejects the unrevised claim |
| FM-22 | Element not applicable to the design | `applies_to` excludes the confirmed design | record `not_applicable` with reason; no finding | no status change |
| FM-23 | Duplicate finding from two batches | same `(locator, rule_id)` or same `finding_id` | merge into one finding with `also_at`; keep the stronger evidence | gate rejects duplicates |
| FM-24 | Fabricated DOI, URL, version or grant number | identifier not found in the input corpus | remove it or write `not_in_input`; never "correct" it by guessing | `fabricated_identifier` rejection |
| FM-25 | All queue items are clean | no findings, every tier-1 item has `checked_clean` | write `success` with an empty findings array; do not invent a defect | `success` |

## Recording rule

Every degradation goes to `limits` and to `input_inventory.json` under
`degraded`. A limit is never hidden inside a finding. If the material cannot
support a judgement, the correct output is `needs_review` or `failed`, not a
confident sentence.
