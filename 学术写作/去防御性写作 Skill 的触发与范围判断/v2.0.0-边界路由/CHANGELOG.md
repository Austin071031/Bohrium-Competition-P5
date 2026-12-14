# Changelog

## v1.0.0 — 2026-12-14

First version. Upstream direction: decide this turn's action, object, version,
scope and abstention before any text is edited.

- `scripts/route.py`: cue precedence table, A/B deliverable splitting,
  object extraction (`P02` markers and JSON paragraph forms), version
  selection by request wording, scope detection, bounded de-hedging of the
  authorized span, clarification text.
- `scripts/run.py`: read case + materials → route each turn → deliver → contract
  prefill; carries object/version from earlier turns inside one case only.
- `scripts/selfcheck.py`: 27 assertions, including an end-to-end run on the
  bundled synthetic case.
- `examples/example-multiturn`: synthetic four-turn case (dual-purpose turn,
  ambiguous follow-up, faithful re-translation, editor-source switch).

Fixed during development:

- `detect_version` used `[\w.-]`, which in Python also matches CJK, so
  `刚发来editor-source-v2.json` produced the version `编辑刚发来editor-source-v2.json`.
  Filenames now use an ASCII character class.
- Cleaning on the authorized span removed the filler phrase but had no report.
  `dehedge_span` now returns a per-sentence decision (`keep` / `removed` /
  `left_for_model`) with a reason, and never silently drops a qualifier that
  carries information.
