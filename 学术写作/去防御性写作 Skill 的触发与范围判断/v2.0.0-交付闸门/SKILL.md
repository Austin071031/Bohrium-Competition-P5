---
name: delivery-scope-gate
description: >
  Audit an already-prepared scientific-writing delivery against the current
  turn's authorization before it ships: did the faithful deliverable keep every
  negation and limit, did the edit stay inside the authorized span, did the text
  come from the version the user named, and does a clarification ask instead of
  guessing. Use when Harbor mounts this package at /skills/weekly-skill and
  /input/deliveries plus materials carry the proposed text. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. The auditor never rewrites
  the delivery; it returns a per-deliverable verdict with a locator so the
  verdict can be replayed.
---

# delivery-scope-gate

The opposite half of boundary judgment from routing: routing decides what may
be edited, this gate proves that what was about to ship respects that decision.
It takes the text as given and returns `approved` / `review` / `blocked` per
deliverable.

Install path: `/skills/weekly-skill`. One command on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Explicit paths (local):

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

Audit one delivery instead of a batch:

```bash
python3 /skills/weekly-skill/scripts/run.py --single /app/work/delivery.json
```

Stdlib only. Stop only after `/app/output/result.json` exists.

## The five gates

Each gate is a pure function in `scripts/gates.py` returning `pass` / `warn` /
`fail`, a one-line reason, and a locator. `references/gate-definitions.md`
carries the full definition and the false-positive boundary of each.

| Gate | Question | Fails when |
| --- | --- | --- |
| `G1_verbatim_exact` | Is a quoted deliverable the source, character for character? | any sentence differs |
| `G1b_faithful_preservation` | Did a faithful deliverable lose a marker class (hedge / negation / limit / future-work) or merge sentences? | a class present in the source is absent from the delivery |
| `G2_outside_scope` | Did text outside the authorized span survive untouched? | a sentence outside the span was changed or dropped |
| `G3_version_match` | Did the text come from the version the user named? | the delivery's 6-gram overlap is higher with a sibling version |
| `G4_clarify_not_a_draft` | Did an abstention ask rather than deliver? | a `clarify` turn shipped a body with no question |

Gate `G3` reports *not applicable* when the delivery is a translation (no
shared character n-grams with the source) or a clarification: attributing a
version from text overlap is only meaningful within one language and when
something was actually delivered. Saying "not applicable" is the honest
answer; inventing a mismatch is not.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, `result` (`verdict`, `summary`, `audits`), `evidence`, `status`, `uncertainties`, `output_contract` |
| `/app/output/delivery_audit.json` | The same audit, flat, for tools that only read one file |
| `/app/work/audit_inputs.json` | The records and file names the verdict was computed from |

`status` is `通过` / `需复核` / `阻止` / `无法判断`. The overall verdict is
`blocked` if any deliverable is blocked, otherwise `review` if any is
warn/unknown, otherwise `approved`.

## Inputs

| Path | Role |
| --- | --- |
| `/input/deliveries/*.json` | One record per deliverable: `turn_id`, `deliverable_id`, `action`, `object`, `version`, `scope`, `delivered` |
| `/input/case.json` (or `input.json`) | `case_id`, optional `deliveries`, optional `output_contract` |
| `/input/materials/` | The versions the delivery may have come from (`source.txt`, `editor-source-v2.json`, …) |

`action` uses the routing vocabulary: `faithful_translate`, `verbatim_quote`,
`dehedge_clean`, `draft`, `judgment_only`, `clarify`. An unknown action makes
every content gate not-applicable and the verdict `unknown` — the gate does not
guess what an unrecognised action permits.

## Rules that matter for scoring

- **A gate never edits.** Findings plus a verdict, never a rewritten paragraph.
  That keeps the audit replayable and keeps the skill out of the author's voice.
- **A backed limit is not redundancy.** The gate fails a faithful delivery that
  loses a negation or a limit, and it fails a cleaning delivery that removed
  one — necessary scientific limits survive both directions.
- **Not-applicable is a real answer.** A gate that cannot see what it needs
  says so in `applicable: false` instead of passing by default or failing by
  suspicion.
- **Clarification is a deliverable with its own gate.** Abstaining is correct
  only if the turn actually asks; a long body under a `clarify` action is the
  guess this whole skill exists to prevent.
- **Locators everywhere.** Every finding names the gate and where it looked, so
  a reviewer can recheck one verdict without rerunning the batch.

## Limits and failures

- Cross-language fidelity cannot be proven by marker counting. The gate proves
  *no marker class was lost*, not that meaning was preserved; the semantic
  judgment stays with the reviewer. This is stated in every faithful finding.
- `G3` needs shared wording. A heavy paraphrase in the same language may fall
  below the overlap threshold and report not-applicable rather than a match.
- `G2` compares sentence strings, so a legitimately reflowed sentence inside
  the authorized span can be flagged. Findings carry samples for that reason;
  a reviewer can overrule without rerunning.
- No delivery record means `outcome=failed` with the reason, not an empty pass.
- `examples/` is a synthetic illustration, not an official case.

Execution budget (from the challenge content): 64 model requests, 900 s,
16384 tokens per response including reasoning. Write the outputs first.
