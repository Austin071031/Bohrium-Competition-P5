# Sentence-level source admission gate

Focus: what is allowed to enter a sentence before the manuscript is written.
The gate does not recompute and present statistics as source facts, and it
never chooses between conflicting measurements.

One command:

```bash
python3 scripts/admit.py --input <case-dir> --work <work-dir> --output <output-dir>
```

On Harbor the paths are `/input`, `/app/work`, `/app/output`.
`scripts/run.py` forwards the same flags to `admit.py`.

Verify an agent-edited manuscript:

```bash
python3 scripts/admit.py --input <case-dir> --verify <manuscript.md> --output <output-dir>
```

Exit code `0` = pass, `1` = issues found, `2` = file missing.

`examples/synthetic/` is a synthetic revise/conflict example.
`examples/generate/` is a synthetic methods-and-results fixture.
`examples/output.sample/` is a labelled example output.
`python3 scripts/selftest.py` runs all regression checks.

Main outputs: `manuscript.md`, `result.json`, `admission_ledger.json`,
`fact_source_map.json`, `evidence_map.json`, `citation_map.json`,
`completeness.json`, `consistency_report.json`, `verify_report.json`.

Dependencies: Python 3.8+ standard library. `pdftotext` is optional for PDFs.
