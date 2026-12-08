# Failure modes and handling

Every row must produce a readable `result.json`. A failed audit is a stated
failure, not a stack trace and not a silent success.

| # | Condition | Detection | Action | `status` | What to write in `limits` |
| --- | --- | --- | --- | --- | --- |
| 1 | `/input` missing or empty | `input_inventory.json` has no materials; extraction notes `input_dir_missing` | Write an empty result with requirements and no findings; do not invent text | `failed` | `No input directory or no readable material.` |
| 2 | `case.json` missing or malformed | `degraded` contains `case_json_missing` or parse error | Continue with `case_id: unknown-case`; keep all fixed keys | `partial` | `case.json was missing or unreadable.` |
| 3 | `case.json` has no `output_contract` | `contract_keys` is empty | Emit the fixed keys and `output_contract: {}` | `partial` | `case.json did not name output_contract keys.` |
| 4 | `task.md` missing | `task_present` false | Read `review_facets`, `checks`, `requirements`, `focus` or `must_check`; else use six default A-F requirements | `partial` | `task.md missing; requirements were derived from case.json or defaults.` |
| 5 | PDF has no text layer | `text_layer_ratio < 200` and OCR unavailable/empty | Keep page markers, set `line_map: false`, use page-level locators; do not fabricate lines | `partial` | `Scanned PDF without OCR; evidence is page-level.` |
| 6 | PDF parser fails completely | `pdf_text_error`, `pypdf_error`, byte scan empty | Write inventory with zero chars; finalize as failed | `failed` | `PDF text extraction failed.` |
| 7 | OCR is available but slow or low quality | OCR note or timeout | Limit OCR to the first 20 pages, record `ocr_used`, keep the page-level fallback | `partial` | `OCR used; line mapping unavailable on scanned pages.` |
| 8 | Bibliographic entry exists but full text absent | `citations.json` resolves no local path | Verdict `undetermined`; `access: not_in_input`; `support_gap: source_not_in_input` | `partial` | `N cited sources were not present in the input.` |
| 9 | One marker binds to several references | `citations.json` status `ambiguous` | Report `citation_ambiguity`; do not pick a convenient source | `partial` | `Citation [n] is ambiguous.` |
| 10 | Citation marker has no entry | status `orphan` | Report `orphan_citation`, severity at least minor; stop support judgement | `partial` | `Orphan citation marker(s) found.` |
| 11 | Reference entry is never cited | `uncited_references` | Report `uncited_reference` only if the task asks for reference hygiene; otherwise note it in coverage | `success` or `partial` | `Uncited reference entries were listed.` |
| 12 | Retraction or correction notice in input | `source-status` signal | Set `version_status`, re-read the affected passage, and report critical/major as appropriate | `partial` | `Source status changed inside the input; external registry not checked.` |
| 13 | Two versions disagree | preprint and formal version both in input, or year/venue conflict | Keep both locators, set `superseded` or `version_conflict`, add an uncertainty | `partial` | `Version conflict in the input.` |
| 14 | Quote is not found inside its locator | `check_evidence.py` returns `quote_unverified` | Fix the locator or the quote; never edit the source text | unchanged | `None`; this is a hard gate, not a deliverable state. |
| 15 | DOI/URL/page appears only in the finding, not in input | `identifier_not_in_input` | Delete it or change to `access: not_in_input` and state the gap | unchanged | `Source identity not verified online.` |
| 16 | Queue is larger than the remaining budget | tier-1 items remain at finalize time | Adjudicate the first tier only; list skipped items with reason `budget` | `partial` | `N first-tier items were not adjudicated (budget).` |
| 17 | Repeated case in the same `/app/work` | Old `findings/` or `claims.json` present | `prepare_case.py` deletes its own intermediates before extraction; `check_evidence.py` compares `case_id` | unchanged | `Stale batch files are rejected by case_id or by prepare cleanup.` |
| 18 | Output key is unknown | `output_contract` key not in synonym table | Emit the key with `null` and list it in `limits` | `partial` | `Unknown contract key(s) set to null.` |

## Recovery order

1. Preserve whatever text was extracted; write `input_inventory.json`.
2. Write a result with the fixed keys even if `findings` is empty.
3. Put the concrete blocker in `status` and `limits`; never put a placeholder.
4. Re-run only the failed stage. `prepare` is idempotent for its own
   intermediates and never deletes `/app/output`.
