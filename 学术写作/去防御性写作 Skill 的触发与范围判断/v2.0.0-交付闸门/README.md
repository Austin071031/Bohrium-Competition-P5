# delivery-scope-gate

Prove that a delivery respects this turn's authorization before it ships: five
named gates, a per-deliverable verdict, no rewriting.

- **Direction**: downstream — audit a prepared delivery; the opposite half from
  `turn-boundary-router`, which decides what may be edited in the first place.
- **Entry**: `SKILL.md`; pipeline is `scripts/run.py`, gates are `scripts/gates.py`.
- **Validate**: `python3 scripts/selfcheck.py` → PASS, including rejection cases.

## Install and run

Copy this directory to `/skills/weekly-skill` (Harbor does this). Then:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Audit a single delivery:

```bash
python3 /skills/weekly-skill/scripts/run.py --single /app/work/delivery.json
```

Local demo:

```bash
python3 scripts/run.py --input examples/example-gate --work _work --output _out
```

## Inputs

`/input/deliveries/*.json` — one record per deliverable, with `action`,
`object`, `version`, `scope`, `delivered`. `/input/case.json` for `case_id`,
`deliveries`, `output_contract`. `/input/materials/` for the candidate versions.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, `result` (`verdict`, `summary`, `audits`), `evidence`, `status`, `uncertainties` |
| `/app/output/delivery_audit.json` | Flat copy of the audit |
| `/app/work/audit_inputs.json` | Records the verdict was computed from |

Verdict per deliverable: `approved` / `review` / `blocked`; batch verdict is the
worst of them. Python 3.8+, standard library only.

## Layout

```
SKILL.md                          entry, gates overview, failure handling
SUBMISSION.md                     task / design / results (required by the challenge)
references/gate-definitions.md    G1-G4 definitions and false-positive boundaries
scripts/gates.py                  the five gates as pure functions
scripts/run.py                    load -> gate -> verdict -> write
scripts/selfcheck.py              assert-based self-check (incl. rejection cases)
examples/example-gate/            SYNTHETIC case + materials + candidate deliveries
```

`examples/` is a synthetic illustration, not an official case.
