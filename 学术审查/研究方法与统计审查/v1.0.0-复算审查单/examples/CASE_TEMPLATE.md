# Case template — adding a case and a gold standard

Use this template to extend the audit set without changing the engine. A case is
a directory with the same contract the platform uses, plus an optional gold
standard used by a local regression test.

## Directory layout

```text
cases/<case_slug>/
  case.json          # case_id, output_contract, optional review_facets
  task.md            # requirements; each becomes REQ-01...
  paper.pdf          # or paper.md / paper.txt
  supplement.md      # optional; searched by absence scope=document
  gold.json          # optional local gold standard, never shipped to the judge
```

## `case.json`

```json
{
  "case_id": "your-case-id",
  "title": "short human label",
  "review_facets": ["研究设计", "变量定义", "统计方法", "样本量与效能", "结果报告"],
  "output_contract": {
    "审查报告": "per-item issues with locator and revision",
    "依据与边界": "verbatim evidence and pending items",
    "结果状态": "pass / issue / needs_review / not_checked",
    "待复核项": "items needing source data"
  }
}
```

`case_id` must be unique. The contract keys may be Chinese or English; the
finalizer maps them by synonym and leaves unknown keys as `null` with a limit.

## `task.md`

Write one requirement per line, using a bullet, a number or a checkbox. Keep each
requirement checkable. The preparation step copies the text verbatim into
`requirements.json` and assigns `REQ-nn`; it does not invent requirements.

## `gold.json` (local only)

```json
{
  "case_id": "your-case-id",
  "expected_findings": [
    {
      "rule_id": "REP-04",
      "facet": "reporting",
      "category": "statistics",
      "defect_class": "error",
      "severity": "major",
      "locator": "paper.pdf:p6:L182",
      "quote_contains": "p = 0.048",
      "recompute": {"check": "R7", "status": "inconsistent"}
    }
  ],
  "expected_clean": [
    {"facet": "design", "locator": "paper.pdf:p4:L120", "item": "primary endpoint stated"}
  ],
  "expected_absent": [
    {"element_id": "sample_size_justification", "scope": "document", "verified": true}
  ],
  "forbidden": [
    {"rule_id": "DSG-03", "reason": "cohort design; randomisation not applicable"}
  ]
}
```

`quote_contains` is a substring, not a generated quote. A gold standard records
what a human reviewer decided; it is not a place to store platform answers.

## Regression test

1. Run `prepare_case.py` on the case.
2. Copy the human-adjudicated `stat_facts.json`, `absence_claims.json` and batch
   files into the work directory.
3. Run `recompute.py`, `verify_absence.py`, `check_evidence.py --strict`,
   `finalize_result.py`.
4. Compare `result.json` with `gold.json`:
   - every expected finding matched by `(rule_id, locator)` and status;
   - every expected clean item present;
   - every forbidden rule absent;
   - no finding above the rule's severity cap.
5. Run finalize twice more and compare bytes.

The comparison script is intentionally not shipped; the `selftest.py` pattern is
the reference. Keeping the gold standard outside the package prevents a prepared
answer from being mistaken for a runtime result.

## What not to put in a case

- No pre-extracted answer layer inside a PDF. The skill must parse the actual
  file.
- No planted defect verdict in `task.md`. State the review facets, not the
  expected conclusion.
- No hidden comparison score, author name, or credential.
- No binary supplement that the text pipeline cannot read; convert it to text or
  record the limitation.
