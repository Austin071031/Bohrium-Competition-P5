# Topic premise audit

Turns "can this research idea actually be done?" into a per-premise ledger in
which every "yes" has a verbatim quote with a page and line, and every "we don't
know yet" is labelled an assumption instead of being absorbed into a confident
verdict.

## What it is for

Use it on a research proposal or plan that states data, compute, time-window,
personnel, access or instrument conditions, together with whatever material is
available about those conditions. It answers one question: which premises are
admissible as stated, and which are still assumptions?

Do not use it to write a review, to argue novelty, or to rank ideas.

## What it needs

| Input | Required | Notes |
| --- | --- | --- |
| `/input/case.json` | yes | Proposal, declared premises, constraints. Field names are free; aliases are resolved |
| `/input/task.md` | no | Read and recorded; not required to run |
| `/input/**` material | no | `.txt`, `.md`, `.pdf`. PDF via `pdftotext`, then `pdftotext -layout`, then `pypdf` |

## What it produces

`/app/output/result.json` plus `premise_ledger.csv` and `audit_report.md`. See
`references/CONTRACT.md` for the field-by-field contract and
`references/RULES.md` for the admissibility rules.

## How it stays honest

Three design choices make the confident-but-empty answer impossible:

1. A premise with no admissible evidence is `assumption_unverified`. It is not
   dropped, and it is not counted as support.
2. An availability claim ("we can get access") is not supported by a passage
   that restates the need. It needs a passage that disposes of it.
3. `feasible` requires every premise to be supported. Any open assumption makes
   the verdict `conditional` and names the assumption.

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
| `scripts/common.py` | Case reading, material loading, folding, passage indexing |
| `scripts/premise.py` | Premise extraction from the proposal and constraints |
| `scripts/gate.py` | The admissibility gate and the verdict rule |
| `scripts/matrix.py` | Constraint matrix and gap reporting |
| `scripts/selftest.py` | Happy path and five degradation fixtures |
| `references/RULES.md` | Admissibility rules, refutation rule, verdict rule |
| `references/CONTRACT.md` | result.json contract and status values |
| `examples/synthetic/` | Runnable synthetic example (fabricated material) |

## Limits

- Local material only. It cannot fetch a dataset or verify a licence against a
  registry.
- Refutation is narrow by design: a figure conflict on a shared noun. It will
  leave a real contradiction unlabelled rather than guess.
- It judges admissibility, not merit.

## Version

1.0.0. Standard library only; `pdftotext` used when installed, `pypdf` optional.
No network, no model calls, deterministic output.
