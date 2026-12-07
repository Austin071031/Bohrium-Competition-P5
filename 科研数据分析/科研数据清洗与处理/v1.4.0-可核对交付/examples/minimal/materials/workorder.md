# EXAMPLE cleaning workorder

Explicit steps the skill must follow, in order. This file is the case's own
workorder; `scripts/run.py` reads it only for orientation and applies the same
steps mechanically from `dictionary.json`.

1. Read the data dictionary and field semantics before any edit.
2. Strip the UTF-8 BOM, normalize line endings, and unify the delimiter.
3. Trim and collapse whitespace in `record_id`, `site`.
4. Normalize `sampled_on` to `YYYY-MM-DD`.
5. Classify missing values (`-999`, blank, `未检测`, `<LOD`) into explicit
   missing types; keep them, never impute, never merge with a true zero.
6. Parse `value` (scientific notation, thousands separators, embedded unit),
   then convert to the analyte canonical unit; record the original value/unit.
7. Normalize unit aliases (`ug/L`, `µg/L`, mojibake `Î¼g/L` -> `μg/L`).
8. Flag `value` outside `physical_bounds`; keep the row.
9. Deduplicate on `record_id` + `site` + `sampled_on` + `analyte`; keep first.
10. Recompute quality-report numbers from the cleaned table and write all
    deliverables under `/app/output`.
