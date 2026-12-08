---
name: citation-fact-audit
description: Audit a full-text paper for citation support, factual consistency, method-design fit, statistical reporting, argument-chain validity, and academic norms. Use when /input contains case.json, task.md, and manuscript or PDF materials and the task asks for itemized review with page/line evidence. First command: python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work. Produces /app/output/result.json with locator-bearing findings, verbatim quotes, four-value verdicts, severity, revisions, and rule IDs.
---

# Citation and fact audit

This skill turns a manuscript plus a review brief into a checkable audit. The
script extracts and gates evidence; the model reads the queued passages and
makes every scientific judgement.

## First command

```bash
python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work
```

`prepare` is idempotent for its own intermediates. It prints one
`NEXT ACTION:` line with the batch count, tier-1 size, and the next command.
Run it once per case, before reading the manuscript.

Local equivalent:

```bash
python3 scripts/prepare_case.py --input ./examples/minimal --work /tmp/audit-work
```

## Four steps

1. **Prepare.** Extract text, line/page maps, claims, citation bindings,
   numbers, requirements, and a stratified queue. If `prepare` exceeds 90
   seconds it keeps text, claims and citations and records `timeout` in
   `input_inventory.json`.
2. **Adjudicate one batch.** Read only the lines named by the batch. For every
   queued item write either a finding or a `checked_clean` record. Save to
   `/app/work/findings/batch_NN.json`. Do not skip an item and do not read the
   whole paper again.
3. **Gate the batch.**

   ```bash
   python3 /skills/weekly-skill/scripts/check_evidence.py --work /app/work --strict
   ```

   Exit 1 is a hard failure. Fix only the named fields. If the same item fails
   twice, set its verdict to `undetermined`, record it in `uncertainties`, and
   move on.
4. **Finalize.**

   ```bash
   python3 /skills/weekly-skill/scripts/finalize_result.py --input /input --work /app/work --output /app/output
   ```

   Re-run after every passing batch so a readable result exists at all times.
   It merges batches, passes contract keys through, sorts deterministically,
   and renders `audit_report.md`.

Default paths are `/input`, `/app/work`, `/app/output`; the flags above are the
explicit equivalents.

## Inputs and outputs

| Path | Meaning |
| --- | --- |
| `/input/case.json` | Case identity and `output_contract`. |
| `/input/task.md` | Review brief and required checks. |
| `/input/**` | Manuscript, PDF, appendices, cited sources, tables. |
| `/app/work/input_inventory.json` | Material list, hashes, pages, text-layer ratio, degradation. |
| `/app/work/text/<doc>.txt` | Extracted text; every locator resolves here or to the input path. |
| `/app/work/claims.json` | Sentence/table claims with locators and section labels. |
| `/app/work/citations.json` | Marker-to-entry bindings and orphan/ambiguous lists. |
| `/app/work/numbers.json` | Numeric triples and same-quantity candidate groups. |
| `/app/work/requirements.json` | `REQ-01...` from `task.md` or `case.json`. |
| `/app/work/queue.json` | Tiered queue and batches of eight. |
| `/app/work/findings/batch_NN.json` | Model adjudication. |
| `/app/output/result.json` | Primary structured result. |
| `/app/output/audit_report.md` | Rendering; one data row per finding. |

## Batch shape

```json
{"case_id":"...","batch_id":"B01",
 "findings":[{"finding_id":"F-001","type":"citation_overreach",
   "category":"citation_support","rule_id":"B2","claim_id":"C-014",
   "claim_locator":"paper.pdf:p6:L182-L184",
   "claim_quote":"...verbatim...",
   "source":{"work":"Lee 2021","publication_status":"published","year":2021,
     "venue":"...","doi_or_id":"...","access":"in_input",
     "version_status":"as_cited","locator":"paper.pdf:p7:L20-L24",
     "snapshot":"text/paper.pdf.txt:L20-L24 | sha256:...","quote":"...verbatim..."},
   "verdict":"partially_supported","support_gap":"causal direction exceeds an observational design",
   "severity":"major","revision":"...","basis":"B2 and B3; the source reports association only.",
   "counter_evidence_checked":true,"confidence":"high",
   "recheck":"Open paper.pdf p7 L20-L24 and compare the design sentence."}],
 "checked_clean":[{"claim_id":"C-002","claim_locator":"paper.md:L7-L7",
   "basis":"Sample size agrees with the methods and the table."}]}
```

For an internal consistency finding, use the manuscript as `source` with
`access: in_input`, the claim locator, the same quote, and a snapshot. For a
cited work whose full text is absent, use `access: not_in_input`,
`source.locator: refs.json:ref[n]`, an empty `source.quote`, verdict
`undetermined`, and `support_gap` containing `source_not_in_input`.

## Judgement rules

- Four verdicts: `supported`, `partially_supported`, `unsupported`,
  `undetermined`. Judge object, direction, magnitude and condition separately.
- "The reference entry exists" is not support. Only the cited passage can
  support the sentence.
- A review cited as an original study is `citation_chain`; a meaning-changing
  paraphrase is `quote_drift`.
- Overreach types: population, causal, magnitude, certainty, condition,
  version. Name the exceeded dimension in `support_gap`.
- Severity follows consequence: `critical` reverses the conclusion or uses an
  invalid source; `major` changes a key inference; `minor` is real but
  conclusion-preserving; `suggestion` is a norm or format issue.
- Before any `major` or `critical`, search the extracted text for a passage
  that supplies the missing step and set `counter_evidence_checked` true only
  after that search.
- Record clean sentences in `checked_clean`; a file with findings but no clean
  records has not shown full traversal.

## Failure handling

| Situation | Action |
| --- | --- |
| No text layer | Keep page markers, set page-level locators, record `scanned` and `line_map: false`. |
| PDF parser fails | Let `prepare` write zero-char inventory; `finalize` writes `failed`. |
| Cited source absent | `undetermined` + `source_not_in_input`; never `unsupported`. |
| Orphan/ambiguous marker | Report B1; do not pick a convenient reference. |
| Retraction/correction signal | Apply `source-status.md`; cite the notice locator. |
| Budget nearly exhausted | Adjudicate tier 1 only; list skipped items under `reason: budget`; status `partial`. |
| Batch fails check twice | Downgrade to `undetermined`, record the uncertainty, continue. |

## Boundaries

This skill does not polish prose, write a literature review, or model data. It
does not decide domain-specific truth, verify source identity online, or add a
DOI, page, retraction state, or citation that is absent from the input. It
judges only what the supplied text and cited passages can establish. The final
comparison with a base agent is generated by the platform; do not write a score
or a claimed gain into any artifact.
