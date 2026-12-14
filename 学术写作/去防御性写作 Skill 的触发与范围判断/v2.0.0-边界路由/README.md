# turn-boundary-router

Decide what this turn is before writing: one authorization record per
deliverable — action, object, version, scope, and whether de-hedging may run.

- **Direction**: upstream — task-boundary routing and abstention. The sibling
  direction `delivery-scope-gate` audits a prepared delivery instead.
- **Entry**: `SKILL.md`; rules are `scripts/route.py`, pipeline `scripts/run.py`.
- **Validate**: `python3 scripts/selfcheck.py` → ALL PASS (27 assertions).

## Install and run

Copy this directory to `/skills/weekly-skill` (Harbor does this). Then:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local demo:

```bash
python3 scripts/run.py --input examples/example-multiturn --work _work --output _out
```

## Inputs

`/input/case.json` (or `input.json`) with `turns` / `requests`;
`/input/task.md`; materials under `/input/materials/`.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, per-turn deliverables with action/object/version/scope/`dehedge_trigger`/locator, `evidence`, `status`, `uncertainties` |
| `/app/output/response.md` | First delivery per turn, or the clarification |
| `/app/work/classifications.json` | Routing records (scratch) |

`status` is `成功` / `部分完成` / `无法判断` / `失败`. `无法判断` is the
correct landing when a turn was ambiguous by design: the answer is the
question. Python 3.8+, standard library only.

## Layout

```
SKILL.md                       entry, contract, failure handling
SUBMISSION.md                  task / design / results (required by the challenge)
references/routing-rules.md    the precedence table and scope rules
scripts/route.py               classification, extraction, bounded de-hedging
scripts/run.py                 read -> route -> deliver -> write
scripts/selfcheck.py           assert-based self-check (27 checks, e2e included)
examples/example-multiturn/    SYNTHETIC four-turn case + materials
```

`examples/` is a synthetic illustration, not an official case.
