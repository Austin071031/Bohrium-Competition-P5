# Evidence ledger schema

The ledger is a UTF-8 JSON object in `/app/work/evidence-ledger.json`. IDs are
local stable identifiers, not external identifiers invented for a source.

```json
{
  "case_id": "exact-original-case-id",
  "source_records": [
    {
      "id": "S1",
      "path": "task.md",
      "read": true,
      "locator": "section and line, or original PDF page/table",
      "anchor": "L3-L6",
      "verbatim": "Exact contiguous UTF-8 text at the declared anchor.",
      "version": "supplied version or null"
    }
  ],
  "claims": [
    {
      "id": "C1",
      "kind": "source_fact",
      "statement": "A statement no stronger than the cited content.",
      "evidence_ids": ["S1"]
    },
    {
      "id": "A1",
      "kind": "assumption",
      "statement": "An explicit unverified premise."
    }
  ],
  "parameters": [
    {
      "id": "P1",
      "name": "example parameter",
      "value": 20,
      "unit": "dimensionless",
      "min": 10,
      "max": 30,
      "allowed_values": [10, 20, 30],
      "sources": ["S1"],
      "basis": "Why this value and domain apply to this step."
    }
  ],
  "calculations": [
    {
      "id": "N1",
      "expression": "conditions * replicates",
      "variables": {"conditions": 3, "replicates": 3},
      "reported": 9,
      "tolerance": 0,
      "unit": "samples",
      "sources": ["S1"]
    }
  ],
  "candidate_revisions": [
    {
      "candidate_id": "actual-candidate-id",
      "disposition": "revise",
      "reason": "Specific evidence or constraint requiring the action.",
      "evidence_ids": ["S1"]
    }
  ],
  "open_questions": [
    {
      "id": "Q1",
      "question": "What exact decision or information remains unresolved?",
      "status": "open",
      "consequence": "What cannot be executed or concluded until resolution."
    }
  ]
}
```

## Field rules

- All six section lists and `case_id` are required. Use an empty list only when
  the corresponding category has genuinely been reviewed and none applies.
- `source_records[].read` is boolean. `read_status: "read"` is also accepted.
  A read source used for a `source_fact` needs a locator, `path` (or `file`),
  `anchor`, and `verbatim`. Relative paths resolve under the audit's `--input-dir`
  first and `--work-dir` second; absolute paths must remain inside those roots.
- For UTF-8 text, `anchor` is `L<n>` or `L<n>-L<m>` using 1-based inclusive lines.
  For JSON, it is an RFC 6901 JSON Pointer such as `/parameter_domains/temperature_c`.
  `verbatim` must be an exact substring of the anchored text or serialized JSON value.
  Missing, malformed, out-of-root, and mismatched excerpts are audit errors.
- For a PDF, read the actual PDF and retain its page/table in `locator`. If direct
  text anchoring is unavailable, extract text into `--work-dir` with the available
  PDF tool and cite that UTF-8 extraction by line anchor; record the original PDF
  path and extraction method in the source record. An extraction does not prove
  that unreadable figures or layout were recovered.
- Claim references may use `sources`, `source_ids`, `source_record_ids`, or
  `evidence_ids`; every referenced ID must exist.
- Parameter IDs may be `id`, `parameter_id`, or `name`. Every parameter needs a
  value and explicit unit; use `dimensionless` for counts or ratios. Bounds and
  `allowed_values` are both enforced when both are present.
- Calculation IDs may be `id` or `calculation_id`. `variables` must contain only
  finite numbers, and `reported` and non-negative `tolerance` are required.
- Candidate actions may be stored in exactly one of `disposition`, `action`, or
  `decision`, using `retain`, `revise`, or `reject`.
- `result.sources` must be a list of source IDs or objects containing
  `source_id`, `source_record_id`, or `id`.
- `result.uncertainty` must be non-empty text or a non-empty list of explicit
  statements. `result.change_records` is a list whose entries contain
  `change`/`description` and `reason`/`rationale`.

The validator does not execute arbitrary expressions, access the network, parse
PDFs, compare an extraction against original PDF bytes, or determine whether a
control is scientifically appropriate. Exact-excerpt checks cover the declared
UTF-8 input or work file only; source reading and research design remain Agent
responsibilities.
