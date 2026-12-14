# Prevention guard — the four invariants

The guard is a set of deterministic checks run on a **draft** against the
**materials**. It is deliberately narrow: four named failure modes, each with a
repair. It does not score style, tone, or fluency.

## F1 — defect inflation

*Question written as a defect.* An outline item tagged unverified/hypothesis/
question, or a record line in question form, appears in the draft as an
assertion of a flaw (“本研究未控制…”, “the study failed to control…”).

- Detector: item status is unverified **and** the draft sentence is declarative
  and carries a defect verb (`未控制`, `未报告`, `failed to`, `did not control`).
- Repair: rewrite as an open question (`as_question`).

## F2 — unsupported caveat

*A hedge that no material supports.* A caveat phrase (e.g. “不排除…”, “有待进一步
研究”, “should be interpreted with caution”) is in the draft but in no material
line.

- Detector: phrase present in draft, absent from the joined material text.
- Repair: remove the clause.

## F3 — dropped boundary

*A design boundary or negative result was lost.* The outline declares a
boundary or negative result that has no counterpart in the draft.

- Detector: an outline boundary/negative item whose wording is not reflected in
  the draft.
- Repair: none in place — mark `partial`; the body needs regeneration. This is
  reported, never silently dropped.

## F4 — strength inflation

*A hedged record claim was asserted flat.* A record line carries a condition or
modal (`可能`, `may`, `might`, `could`, or a stated condition) and the draft
states the claim without it.

- Detector: `可能的`/`may`-form in record, missing from the matching draft
  sentence.
- Repair: restore the hedge from the record.

## What is not a violation

Design boundaries, negative results, faithful translations, and any text the
outline authorizes staying keep their strength. Do not flag them.
