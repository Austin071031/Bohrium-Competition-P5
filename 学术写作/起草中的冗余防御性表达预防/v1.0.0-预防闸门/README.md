# discussion-prevention-guard

Prevent redundant defensive wording by drafting a discussion and then proving
it clean against the records: four named invariants (F1–F4), repaired in place
or reported.

- **Direction**: downstream — prevention gate / audit and in-place repair.
- **Entry**: `SKILL.md`; pipeline is `scripts/run.py`, checks are `scripts/guard.py`.
- **Validate**: `python3 scripts/selfcheck.py` → PASS 8/8, including rejection cases.

## Install and run

Copy this directory to `/skills/weekly-skill` (Harbor does this). Then:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Audit an existing draft against the same materials (exit 0 = pass):

```bash
python3 /skills/weekly-skill/scripts/run.py --audit /app/output/discussion.md
```

Local demo:

```bash
python3 scripts/run.py --input examples/example-c02 --work _work --output _out
```

## Inputs

`/input/case.json` (or `input.json`), `/input/task.md`, materials under
`/input/materials/`. The outline may be inline or a `- [status] text` file.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/discussion.md` | Editable discussion body, no source table |
| `/app/output/result.json` | `case_id`, `output_contract`, status, audit, evidence |
| `/app/output/prevention_report.json` | Findings, repairs applied, `passed` |

Status is `complete` when the audit passes and any word range is met, else
`partial`/`failed` with the reason. Python 3.8+, standard library only.

## Layout

```
SKILL.md                        entry, contract, failure handling
SUBMISSION.md                   task / design / results (required by the challenge)
references/prevention-guards.md the four invariants and what is not a violation
scripts/guard.py                F1-F4 detectors and repairs (pure functions)
scripts/run.py                  read -> draft -> audit -> repair -> write
scripts/selfcheck.py            assert-based self-check (8 checks, incl. rejections)
examples/example-c02/           SYNTHETIC demo case + materials + task
```

`examples/` is a synthetic illustration, not an official case.
