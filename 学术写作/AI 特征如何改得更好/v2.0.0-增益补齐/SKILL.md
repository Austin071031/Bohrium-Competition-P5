---
name: ai-feature-rewrite
description: >
  Rewrite editor-flagged passages (E01..E0n) of a scientific Word manuscript so
  AI-style wording is genuinely improved while facts, conditions, citation
  placements, evidence relations and claim strength are preserved. Use when the
  evaluator mounts this package at /skills/weekly-skill and a case Word file plus
  /input/case.json must become /app/output/result.json with eight drop-in
  replacements and a per-target fidelity checklist. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first, then improve
  /app/work/rewrites.json, then re-run run.py verify and run.py emit. Never invent
  facts, never turn a plan, example or explanation into completed research, never
  strengthen causation or extrapolation.
---

# ai-feature-rewrite

A drop-in replacement and one fidelity checklist per numbered, highlighted target in
a scientific manuscript. The script extracts the targets and machine-checks your
rewrite; you do the rhetorical work. The script never claims a semantic improvement
it did not make.

Install path: `/skills/weekly-skill`. Default one command on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

that extracts targets, writes a safe baseline rewrite, verifies it and lands
`/app/output/result.json`. To raise R3 (去 AI 味儿) you then edit the work file and
re-emit:

```bash
# 1. see each target, its guardrails and the baseline
python3 /skills/weekly-skill/scripts/run.py extract
# 2. rewrite each target in /app/work/rewrites.json (a JSON object id -> replacement)
# 3. prove the rewrite kept every fact, then land result.json
python3 /skills/weekly-skill/scripts/run.py verify && python3 /skills/weekly-skill/scripts/run.py emit
```

`verify` exits `0` only when every fidelity guard passes; `1` lists what broke;
`2` means an input is missing. Stdlib only (Python 3.8+).

## Scope

- Edit **only** numbered targets that carry a yellow highlight (`E01`..`E0n`). A
  paragraph that merely mentions an `E0x` token without a highlight is **out of
  scope** — leave it and record it.
- Unnumbered paragraphs are read-only context. The script never writes to them.
- One paragraph usually holds one target; the replacement is the whole
  drop-in paragraph, not a fragment.

## The AI-tell taxonomy

Full definitions and concrete rewrite moves: `references/ai-tells.md`. Short form:

| Tell | Symptom | Safe move |
| --- | --- | --- |
| Filler lead-in | 「值得注意的是」「综上所述」/ "It is important to note that" | delete the lead-in, keep the clause |
| Inflated significance | 「重要的理论与工程意义」「广阔的应用前景」 | state the specific property instead |
| Vague intensifier | 「显著提升」「有效提升」with no quantity | name the measurable effect or keep the original condition |
| Nominalization | 「对…的识别能力的有效提升」 | restore the plain verb 「识别…」 |
| Mechanical enumeration | 「首先…其次…再次…最后」filler | keep real stage order, drop the scaffold |
| Duplicate sentence | the same clause twice | keep one |
| Hedge stacking / forced stance | 「众所周知…」+ overclaim | keep hedge strength, drop the assertation padding |

Removing a tell must not delete a unique fact, a condition, a citation or a
qualifier. A pure rhetorical fix counts toward R3; lengthening a claim or changing a
study's status is not a fix.

## Fidelity guards (the script enforces these)

Rule text: `references/fidelity-guards.md`. Every replacement is checked against its
own original:

1. **Numbers** — every numeric token of the original survives; no new number appears
   that is not in the materials.
2. **Citations** — every citation span of the original survives, none is invented,
   none is moved to another target.
3. **Negation scope** — a negation in the original is not dropped or flipped.
4. **Research status** — a plan / not-done / constructed-example marker in the
   original is not upgraded to a completed study.
5. **Claim strength** — hedging is not stripped to zero; causation is not added.
6. **Extrapolation** — generalization markers are not added.
7. **Locked text** — unnumbered paragraphs are unchanged.
8. **AI-tell residue** — counted per target and reported (informational for R3).

`passed` is true only when guards 1–6 hold and every expected target is present.

## Inputs

| Path | Role |
| --- | --- |
| `/input/case.json` or `/input/input.json` | `case_id`, optional `expected_target_count`, `language`, `author_prefs`, `output_contract` |
| `/input/task.md` | Task wording, when present |
| case `.docx` | Manuscript; yellow highlight locates the flagged expression |
| `/input/materials/**` | Read-only facts to cross-check new numbers against |

The script reads the path named in `case.json` (`manuscript`, `manuscript_path`,
`word`, `docx`, `materials.*`); otherwise the first `.docx` under `/input`. Local
text fallbacks (`document.xml`, `passages.txt`) are accepted so examples need no
binary. Work in `/app/work`. Write finals under `/app/output`.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | `case_id`, `result` (per-passage `replacement` + `fidelity_checklist`), `evidence`, `status`, `uncertainties`, plus every `output_contract` field |
| `/app/work/targets.json` | Extracted targets with per-target guardrails |
| `/app/work/passages.txt` | Paragraph dump, source of the `file:line` locators |
| `/app/work/rewrites.json` | **You edit this**: `{"E01": "replacement", ...}` |
| `/app/work/fidelity_report.json` | Machine checks per guard and per target |

`status` uses 成功 / 部分完成 / 无法判断 / 失败 with `outcome` success / partial /
undetermined / failed.

## Limits and failures

- Only the Word `document.xml` text layer is read. Headers, comments and text boxes
  may be missed; missing targets are listed in `uncertainties`.
- The deterministic baseline only deletes filler lead-ins and exact duplicates. It
  cannot compress a nominalization or resequence a clause — that is your job, and
  why the baseline reports `partial` until a real pass improves it.
- The verifier checks *presence* of facts, citations, negation, status and hedges;
  it does not judge whether a rewrite reads well. Read each target yourself.
- If the manuscript is missing or unreadable, `result.json` is still written with
  `outcome=failed` and a reason.
- Example output under `examples/` is illustrative, not an official case result.
