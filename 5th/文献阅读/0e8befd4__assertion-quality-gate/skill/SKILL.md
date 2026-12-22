---
name: assertion-quality-gate
description: >
  Gate candidate paper claims before they become Nanopublication assertions.
  Keep a sentence only when it is one testable claim, the quote is in the
  source, a locator exists, the relation maps to the controlled vocabulary,
  and provenance is present. Failed candidates go to rejected_spans.
  Write /app/output/result.json with case_id and every output_contract field.
  Run python3 /skills/weekly-skill/scripts/run.py first.
---

# assertion-quality-gate

Process quality control for Nanopublication. Candidate sentences stay
unsplit. A failed gate stays visible in `rejected_spans` with a named rule.

Install path: `/skills/weekly-skill`.

## Runtime contract

| Path | Role |
| --- | --- |
| `/input/case.json` | `case_id` and optional `output_contract` |
| `/input/task.md` | Task wording |
| `/input/**` | Paper PDF, Markdown, or text |
| `/app/work` | Scratch extract |
| `/app/output/result.json` | `case_id` plus every `output_contract` field |
| `/app/output/quality_audit.json` | Per-candidate gate decision |

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Local override:

```bash
python3 scripts/run.py --case /input/case.json --input-root /input --work /app/work --output /app/output
```

## Method

1. Extract paper text from the actual file.
2. Collect Results/Conclusions sentences as candidates. Do not split compounds.
3. Apply fail-closed rules:
   - Q1 over-wide: two verbs joined by and/but/while/; 
   - Q2 quote missing from source
   - Q3 locator missing
   - Q4 subject missing
   - Q5 relation outside the controlled vocabulary
   - Q6 title or year missing from case metadata
4. Accept only candidates with zero failures. Others enter `rejected_spans`.
5. Write `result.json` early. Honest `partial` is required when any candidate is rejected.

This skill does not split compound sentences and does not export JSON-LD.

## Synthetic example

The bundled example is synthetic. It is not an official case.

```bash
python3 scripts/selfcheck.py
```

## Limits

- Over-wide sentences are rejected rather than repaired by splitting.
- Relation mapping is a closed table in `scripts/run.py`.
- Budget: 64 model requests, 900 seconds, 16384 tokens per response.
