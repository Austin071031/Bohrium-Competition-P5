# slr-integrity-audit

Audits an existing systematic-literature-review draft for evidence integrity and
reproducibility. It is **not** a review generator: it never searches, screens or
writes a synthesis. It decides whether a review that already exists can be
defended.

## What it checks

| Pass | Question |
| --- | --- |
| claims | does each claim's quote appear verbatim in the named source, on the cited page, and contain the number the claim states? |
| screening | does the declared inclusion set actually follow from the two screening rounds? |
| PRISMA | do the flow counts satisfy `identified ≥ after_duplicates ≥ screened` and `included = assessed − excluded_full_text`? |
| criteria | is the eligibility protocol decidable — no undeclared clause ids, no exclusion without a reason, priority order and conflict rule present? |

## Run

```bash
python3 scripts/run.py --input <input-dir> --work <work-dir> --output <output-dir>
```

Defaults map the platform contract: input `/input`, work `/app/work`, output
`/app/output`. Writes `result.json`, `audit_ledger.csv`, `audit_report.md`.

## Self-check

```bash
python3 scripts/selftest.py     # 28 assertions on the synthetic example
```

## Example

`examples/synthetic/` is a **synthetic** case with a deliberately defective
draft: one claim each of supported, locator_mismatch, quote_not_verbatim,
quantitative_mismatch, source_missing, unsupported_no_quote. It exists to show
the call shape and the verdicts. Every source and count in it is fabricated; it
is not a platform case and its numbers are not a result on any real paper.

## Reference

- `references/VERDICTS.md` — verdict rules, matching normalisation, rate and band definitions.
- `references/AUDIT_RULES.md` — inclusion recomputation, PRISMA identities, criteria decidability.

## Limits

- No network, no live databases, no model calls.
- It audits the draft against the material; it does not judge whether the study
  design suited the question.
- A source with no extractable text (scanned PDF, metadata JSON) cannot be
  audited and is reported as `source_not_quotable` / listed in
  `uncertainty.undecidable`, never silently skipped.
- Python standard library only; `pdftotext` (poppler-utils) preferred for PDFs,
  optional `pypdf` fallback.
