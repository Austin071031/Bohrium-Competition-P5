---
name: topic-premise-audit
description: >
  Audit whether a research proposal's feasibility premises are actually
  admissible, using only the local case material at /input/case.json,
  /input/task.md and the files under /input. Use when the case states a
  research idea plus data, compute, time-window or personnel constraints and
  asks whether it can be done - not when it asks you to write a review or to
  argue novelty. Every premise is traced to a verbatim quote with a page+line
  locator, or is explicitly marked an unverified assumption; a premise that the
  material contradicts is reported as refuted, never softened into "feasible".
  The verdict is conditional by construction: it names which premises are still
  assumptions instead of returning a bare "technically feasible". Works on
  plain text, form-feed page breaks and PDF (pdftotext, optional pypdf).
  First tool call: resolve $SKILL (prefer /skills/weekly-skill, else the
  directory of this SKILL.md) and run python3 "$SKILL/scripts/run.py".
  Do not use the network, and never invent a source, a quote or a locator.
---

# Topic premise audit

A feasibility verdict is only worth what its weakest premise is worth. This
skill does not restate the proposal and does not praise the plan. It takes each
premise the plan silently depends on, and forces it into one of four states:

| State | Meaning |
| --- | --- |
| `supported` | The material states it; quote is verbatim and the locator resolves |
| `refuted` | The material states the opposite or a conflicting figure |
| `quote_not_verbatim` / `locator_mismatch` / `source_missing` | Someone quoted it, but it does not hold up |
| `assumption_unverified` | Nothing in the material speaks to it - it is an assumption, and it is labelled as one |

The plan's own words are the only source of premises. Nothing is added that the
proposal did not commit to.

## Why this beats a plain agent answer

A base agent reads the proposal, reads the material, and writes "the technical
route is feasible, though data availability should be confirmed". That sentence
is unfalsifiable: it does not say which premise was checked, against which
sentence, on which page, nor which premises remain assumptions. This skill
cannot produce that sentence, because the verdict is a function of premise
states, and every state carries its evidence or its explicit absence.

## Run it

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

Overridable: `--input <dir> --work <dir> --output <dir>`.

| Path | Meaning |
| --- | --- |
| `/input/case.json` | Proposal, constraints, and any declared premises |
| `/input/task.md` | The question being asked |
| `/input/**` | Material: `.txt`, `.md`, or `.pdf` full texts |
| `/app/work` | Intermediate artifacts: extracted pages, candidate passages |
| `/app/output/result.json` | The answer; every `output_contract` key is present |

Also written: `premise_ledger.csv` (one row per premise) and
`audit_report.md` (human-readable, same content).

## Input handling

`case.json` field names are not fixed. The loader accepts aliases and camelCase
and searches nested objects, so `proposal`, `idea`, `plan`, `hypothesis` and
`research_idea` all resolve. Premises are read from `premises` / `assumptions` /
`prerequisites` when declared; otherwise they are extracted from the proposal
text itself.

Constraints are read from `constraints`, `budget`, `resources`, `conditions`.
Recognised kinds: data, compute, time window, personnel, access/permission,
instrument. Unrecognised kinds are still kept and reported, not dropped.

## Pipeline

`prepare -> extract_premises -> verify -> matrix -> finalize`

1. **prepare** - read the envelope, read the task, load material. PDF goes
   through `pdftotext` then `pdftotext -layout` then `pypdf`; each rung is
   recorded with its real status. A source that cannot be read is kept as
   `readable: false` and is never used as support.
2. **extract_premises** - split the proposal into checkable premises. Each
   premise carries the cue that made it checkable (`requires`, `within`, `we
   will`, a quantity, a named dataset, a time window). Declared premises keep
   their declared id and kind.
3. **verify** - for each premise, retrieve candidate passages from readable
   sources, then apply the admissibility gate. A quote is accepted only if, after
   NFKC + ligature + de-hyphenation folding, it occurs in the named source on
   the recorded page; the recorded line must resolve to a real line in that
   page. Contradiction is decided by a small explicit rule set in
   `references/PRECEDENT_RULES.md` - never by vibes.
4. **matrix** - map what the proposal needs onto what the case grants, one row
   per constraint kind, and record the gap.
5. **finalize** - emit `result.json` with the contract keys, the premise ledger,
   the constraint matrix, the scorecard, findings, uncertainty and an honest
   `run_status`.

## Verdict rule (no free parameters)

```
if any premise refuted or unverifiable_quote  -> "blocked"
elif supported == 0                           -> "undetermined"
elif open_assumptions > 0                     -> "conditional"
else                                          -> "feasible"
```

`open_assumptions` counts `assumption_unverified` premises. `blocked` always
names the blocking premise ids. `conditional` always names the remaining
assumption ids. There is no path that returns `feasible` while any premise is
still an assumption.

## Degradation

| Situation | Behaviour |
| --- | --- |
| No material at all | `run_status.status = "partial"`; every premise `assumption_unverified`; verdict `undetermined` |
| Material off-topic | Premises stay unverified; no candidate is forced through the gate |
| Everything unreadable | `partial`; `sources[].readable = false`; verdict `undetermined` |
| Proposal with no checkable sentence | `partial`; `premises = []`; verdict `undetermined` |
| Case lacks an `output_contract` | Contract is derived from the fields this run actually produces |
| Any unexpected exception | `run_status.status = "failed"` with the traceback in `audit_report.md`; a parseable `result.json` is still written |

`partial` and `failed` are never dressed up as success.

## Limits

- Reads only local material. It cannot fetch a dataset, verify an enrolment
  count against a registry, or price a GPU.
- Contradiction detection is rule-based and conservative: it reports conflict it
  can point at. Silence is never treated as refutation.
- It does not decide whether the idea is *good*, only whether its premises are
  admissible as stated.
- A premise the proposal does not state is not invented.

## Self-check

```bash
python3 "$SKILL/scripts/selftest.py"    # prints PASS n/n, exit 0/1
```

Fixtures: a happy case with supported / refuted / assumption premises, no
material, an off-topic material, a fabricated quote, a misplaced locator, an
unreadable source, and a deterministic re-run that must be byte-identical.
