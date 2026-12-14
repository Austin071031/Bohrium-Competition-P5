# Changelog

## v1.0.0 — 2026-12-14

First version. Downstream direction: audit a prepared delivery against the
turn's authorization; never rewrite it.

- `scripts/gates.py`: G1 verbatim exactness, G1b faithful preservation (marker
  classes, not counts), G2 outside-scope survival, G3 version attribution by
  6-gram overlap, G4 clarify-is-not-a-draft.
- `scripts/run.py`: load deliveries → gate → verdict → contract prefill; also
  `--single` for one delivery.
- `scripts/selfcheck.py`: assert-based, includes rejection cases.
- `examples/example-gate`: synthetic case with five candidate deliveries — two
  that pass, three that the gate must block.

Fixed during development:

- `G3` failed every translation, because a translated text shares no character
  n-grams with its source. It now reports `applicable: false` below a hit
  threshold instead of inventing a version mismatch, and skips `clarify` turns.
- `G1b` compared raw marker counts and warned on a correct Chinese→English
  translation (4 source sentences became 3 English sentences). It now compares
  marker *classes*, and only compares sentence counts within one script.
