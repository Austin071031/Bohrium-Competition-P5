# Novelty boundary dossier

Answers "what exactly is new here?" with a comparison matrix and a decision that
names what has to be dropped or sharpened.

## What it is for

Use it on a research idea that states claimed contributions together with a set
of prior works. It profiles the idea and each work on five axes (task, method,
data, evaluation, conclusion), scores the per-axis distance, classifies each
contribution as a method / data / scenario / conclusion increment, and decides
whether a named work already holds it.

Do not use it to judge feasibility, data availability, compute or timeline.
That is a different question with a different failure mode.

## What it needs

| Input | Required | Notes |
| --- | --- | --- |
| `/input/case.json` | yes | `idea`, `contributions`, `prior_works`. Field names are free; aliases resolve |
| `/input/task.md` | no | Read and recorded |

Prior works may be dicts with axis fields, or plain strings. A plain string is
profiled from its own words and its unstated axes are reported as `unknown`
rather than guessed.

## What it produces

`/app/output/result.json` plus `comparison_matrix.csv` and `dossier.md`. See
`references/CONTRACT.md` for the contract and `references/RULES.md` for the
comparison and coverage rules.

## How it stays honest

1. An axis nobody states is `unknown`, not inferred. Comparisons that depend on
   it come out `not_directly_comparable`, with the missing axis named.
2. Coverage is component-level: a contribution is only new if no supplied work
   already states what it claims. A claim that reuses a work's component is
   `partially_covered` or `covered_by`, never `not_covered`.
3. `go` needs no covered claim **and** a nearest work that differs on at least
   two axes. The output states in `uncertainty.scope` that novelty is relative to
   the supplied works only.

## Run

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
python3 "$SKILL/scripts/run.py"
python3 "$SKILL/scripts/selftest.py"      # PASS n/n, exit 0/1
```

## Files

| Path | Purpose |
| --- | --- |
| `scripts/run.py` | Orchestration and result writing |
| `scripts/library.py` | Case reading and five-axis profiling |
| `scripts/compare.py` | Per-axis delta, classification, coverage, decision |
| `scripts/selftest.py` | Shipped example plus five decision fixtures |
| `references/RULES.md` | Comparison, coverage and decision rules |
| `references/CONTRACT.md` | result.json contract and status values |
| `examples/synthetic/` | Runnable synthetic example (fabricated works) |

## Limits

- Reads only the prior works in the case. It does not search, and a `go` is
  relative novelty, not importance.
- Axis profiling is lexical; unusual wording may land on `unknown`, which lowers
  confidence instead of inflating it.
- Coverage measures reuse of stated terms. A genuinely new component that
  happens to share vocabulary is reported as `partially_covered` and asked to say
  what moved - the conservative direction.

## Version

1.0.0. Standard library only. No network, no model calls, deterministic output.
