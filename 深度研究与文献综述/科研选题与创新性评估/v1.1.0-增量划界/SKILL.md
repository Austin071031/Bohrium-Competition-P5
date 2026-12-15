---
name: novelty-boundary-dossier
description: >
  Build a novelty boundary dossier for a research idea against the prior work
  supplied in the local case at /input/case.json and /input/task.md. Use when the
  case states an idea with claimed contributions plus a set of prior works and
  asks where the increment actually stops - not when it asks whether the idea is
  feasible in time, data or compute, and not when it asks for a literature
  review. It profiles the idea and every prior work on five axes (task, method,
  data, evaluation, conclusion), scores the per-axis delta of each work against
  the idea, classifies each claimed contribution as method / data / scenario /
  conclusion increment, and decides for each one whether a named prior work
  already covers it. Produces a go / revise / no-go decision that names the
  contributions to drop or sharpen. First tool call: resolve $SKILL (prefer
  /skills/weekly-skill, else the directory of this SKILL.md) and run
  python3 "$SKILL/scripts/run.py". Do not use the network, and never invent a
  prior work, a delta or a coverage verdict.
---

# Novelty boundary dossier

"Nobody has done this" is a claim about other people's work, and it is the claim
most often made with no one named. This skill makes that claim expensive: every
contribution must point at the nearest prior work, and the decision names what
has to be dropped or sharpened before the idea can be called new.

It answers one question: **where does the increment stop?**

## The five axes

| Axis | Question it answers |
| --- | --- |
| `task` | What prediction / explanation / control problem is being solved |
| `method` | What mechanism does the solving |
| `data` | What the evidence is drawn from |
| `evaluation` | How success is measured and against what comparison |
| `conclusion` | What is asserted at the end |

A contribution is new only if it moves at least one axis away from every named
work **while the other axes stay comparable enough for the comparison to mean
something**. Moving a method on a different data regime is not the same claim as
moving it on the same data.

## Why this beats a plain agent answer

A base agent writes "this work is novel because it combines X with Y". That
sentence survives any prior work, because it never named one. Here:

- the comparison matrix forces a per-axis cell for the idea and for every work;
- `not_directly_comparable` is a first-class verdict with the axis that broke it;
- each contribution gets a classification and a coverage verdict pointing at a
  named work id;
- the decision is a function of coverage counts, so a fully covered idea cannot
  come out `go`.

## Run it

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
python3 "$SKILL/scripts/run.py"
```

Overridable: `--input <dir> --work <dir> --output <dir>`.

| Path | Meaning |
| --- | --- |
| `/input/case.json` | Idea, claimed contributions, prior works |
| `/input/task.md` | The question being asked |
| `/app/work` | `profiles.json` - the axis profile of the idea and every work |
| `/app/output/result.json` | The answer; every `output_contract` key present |

Also written: `comparison_matrix.csv` and `dossier.md`.

## Input shape

`prior_works` (aliases: `related_work`, `baselines`, `comparisons`, `literature`)
is a list. Each entry may be a dict with any of `task`, `method`, `data`,
`evaluation`/`metric`, `conclusion`/`finding`, `year`, `title`; free text under
`abstract`/`summary`/`text` is also mined for these axes. A bare string is
treated as a title and profiled from its own words, with the missing axes marked
`unknown` rather than guessed.

`contributions` (aliases: `claims`, `innovations`, `increments`) is a list of
strings or `{id, text, type}`. A contribution without a declared `type` is
classified from its wording, and the classification is recorded.

## Pipeline

`profile -> delta -> classify -> coverage -> decide`

1. **profile** - put the idea and every work on the five axes. Missing axis is
   `unknown`, never filled in from context.
2. **delta** - for each work, per-axis relation: `same`, `differs`, `unknown`.
   The count of `differs` axes is the delta score. A work with delta 0 is
   `duplicate`.
3. **classify** - each contribution becomes increment type `method`, `data`,
   `scenario` (a scenario increment is a data/task move with the method held
   fixed) or `conclusion`, plus the axis it claims to move.
4. **coverage** - a contribution is `covered_by` a work when that work already
   holds the claimed value on the claimed axis and does not fall behind on the
   others; `partially_covered` when it holds it but is incomparable elsewhere;
   `not_covered` when no work holds it; `unverifiable` when the axis is
   `unknown` on both sides.
5. **decide** - see the rule below.

## Decision rule (no free parameters)

```
any contribution covered_by                      -> "revise"
no comparable prior work at all                  -> "undetermined"
every contribution not_covered and delta >= 2    -> "go"
otherwise                                        -> "revise"

"no_go" is emitted instead of "revise" when
  every contribution is covered_by or duplicate  -> the idea is already published
```

`revise` always names the contributions to drop or sharpen and the work that
covers them. `go` always names the nearest work and the axis distances that
remain. Nothing is reported as `go` while a contribution is still covered.

## Degradation

| Situation | Behaviour |
| --- | --- |
| No prior works | `run_status.status = "partial"`; every contribution `unverifiable`; decision `undetermined` |
| Works with no axis fields | Profiles are `unknown`; contributions stay `unverifiable`; `partial` |
| Idea with no contributions | `partial`; `contributions = []`; decision `undetermined` |
| All works identical to the idea | `no_go`, with the duplicate work named |
| Case lacks an `output_contract` | Contract derived from the fields this run produces |
| Any unexpected exception | `failed` with the traceback in `dossier.md`; a parseable `result.json` is still written |

## Limits

- Works only from the prior works in the case. It cannot search, and it will not
  claim global novelty - only novelty relative to what was supplied.
- Axis profiling is lexical. A work that states its method in unusual wording may
  land on `unknown`, which lowers coverage confidence rather than inflating it.
- A `go` is relative novelty, not importance.

## Self-check

```bash
python3 "$SKILL/scripts/selftest.py"   # prints PASS n/n, exit 0/1
```

Fixtures: a duplicate work forcing `no_go`, a genuine method+narrowing delta
forcing `go`, a covered method contribution forcing `revise`, no prior works,
string-only works, and a determinism re-run.
