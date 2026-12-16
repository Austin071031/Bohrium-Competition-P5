# Failure modes and recorded fields

| Failure | Detection | Behaviour | Recorded field |
| --- | --- | --- | --- |
| `case.json` missing or malformed | `json.load` exception | pipeline continues with defaults | `run_status.status_breakdown.run_failure` (`case_json_unreadable:<Type>`) |
| Material unreadable | no `pdftotext`, no `pypdf`, empty text | file not parsed, never guessed | `status_breakdown.material_missing`, `limits` |
| PDF text layer missing | empty page text | same as above | `status_breakdown.material_missing` |
| No readable sources | resolved list empty | complete result with explicit nulls, status partial | `limits` ("no readable full-text source") |
| No agent annotations | `annotations.json` absent | verbatim-only auto fallback, limits stated | `run_status.annotation_mode = auto_fallback` |
| Annotations unreadable | `json.load` exception | auto fallback | `limits`, `annotation_mode = auto_fallback` |
| Quote not on cited page but unique on another page | page scan | accepted, locator repaired | `evidence_matrix[].repaired = true` |
| Quote not in source | page scan fails | claim rejected, not silently dropped | `uncertainty.rejected_claims[].reason = quote_not_verbatim` |
| Quote on multiple pages, none cited | page scan | rejected | `reason = locator_mismatch` |
| Unknown source reference | source lookup fails | rejected | `reason = source_not_found:<ref>` |
| Gap without range/exclusion | empty field | rejected | `reason = missing_retrieval_range_or_exclusion` |
| Year differs across bases | per-source year keys | all bases kept, resolved noted, conflict note added | `uncertainty.conflicts`, `time_trend.source_years[]` |
| Peak year moves with basis | compare peaks of all numeric bases | `basis_changes_conclusion = true` + conflict note | `time_trend.peaks_by_basis`, `uncertainty.conflicts` |
| Undated source | no venue/metadata/arXiv year | listed, still counted in evidence but not in year counts | `status_breakdown.undetermined`, `limits` |
| Citation counts unavailable | not in material | no citation-order ranking; method-first rule stated | `representative_works.selection_rule` |
