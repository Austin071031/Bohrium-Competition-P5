# Changelog

## v1.0.0 — 2026-12-14

First version. Upstream direction: build a claim ledger from the outline's
declared source status, route each item to fact / design boundary / negative
result / unverified question / future recommendation, then draft from the
ledger.

- `scripts/run.py`: read → route → draft → guard → contract prefill.
- `references/routing-rules.md`: bilingual status vocabulary; defect inflation
  and unsupported hedging named as the two prevented failure modes.
- Unverified items are forced into question form; a caveat phrase absent from
  every material line is reported and downgrades the result to `partial`.
- `scripts/selfcheck.py`: 8 assert-based checks, exit 0.
- `examples/example-c01`: synthetic Chinese case (no official data available).

Fixed during development: the open-question lead sentence contained the word
“缺陷” and tripped the skill's own guard; replaced with a plain statement.
