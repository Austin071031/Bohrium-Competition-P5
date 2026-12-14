# Changelog

## v1.0.0 — 2026-12-14

First version. Downstream direction: a prevention gate that drafts, then audits
a discussion against the record and repairs the four invariants F1–F4.

- `scripts/guard.py`: pure detectors and repairs for F1 defect inflation,
  F2 unsupported caveat, F3 dropped boundary, F4 strength inflation.
- `scripts/run.py`: read → draft → audit → repair → contract prefill; also
  supports `--audit <draft>` to check an existing body without regenerating.
- `scripts/selfcheck.py`: 8 checks, including planted-defect cases that prove
  the guard rejects (F1 and F2) rather than only accepting.
- `examples/example-c02`: synthetic English case (no official data available).

Fixed during development: F3 used a case-sensitive match and mis-flagged a
clean draft; the match is now case-insensitive. English question and next-step
templates were corrected (“A next step is repeating…”, “Whether … shaped …?”).
