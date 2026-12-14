# discussion-claim-ledger

Draft a scientific discussion by routing every outline item to a source status
**before** writing, so unverified questions never become stated defects and no
caveat outside the materials is added.

- **Direction**: upstream — source-status routing / claim ledger.
- **Entry**: `SKILL.md`; pipeline is `scripts/run.py`.
- **Validate**: `python3 scripts/selfcheck.py` → PASS 8/8.

## Install and run

Copy this directory to `/skills/weekly-skill` (Harbor does this). Then:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local paths:

```bash
python3 scripts/run.py --input examples/example-c01 --work _work --output _out
```

## Inputs

`/input/case.json` (or `input.json`), `/input/task.md`, and materials under
`/input/materials/`. The outline may be inline in the case (`outline` as a list
of strings or `{id, source_status, text}` objects) or a material file with
`- [状态] 文本` lines.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/discussion.md` | Editable discussion body, no source table |
| `/app/output/result.json` | `case_id`, `output_contract`, ledger, evidence, status |
| `/app/work/claim_ledger.json` | Routing decision per outline item (scratch) |

Status is `complete` when every item routed and any word range is met, else
`partial`/`failed` with the reason. Python 3.8+, standard library only.

## Layout

```
SKILL.md                      entry, contract, failure handling
SUBMISSION.md                 task / design / results (required by the challenge)
references/routing-rules.md   status vocabulary and the two prevented failure modes
scripts/run.py                read -> route -> draft -> guard -> write
scripts/selfcheck.py          assert-based self-check (8 checks)
examples/example-c01/         SYNTHETIC demo case + materials + task
```

`examples/` is a synthetic illustration, not an official case.
