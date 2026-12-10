---
name: logic-argument-audit
description: "Review a full paper (any discipline) for argument and cross-section problems, with verbatim locators, stance labels, severity bases and executable revisions. Use when /input contains case.json and task.md plus a manuscript and the task asks for logic, evidence, reasoning-chain or section-linkage review. First command: python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work. Output: /app/output/result.json with per-finding locator, quote, stance, issue type, severity basis and revision, plus a base-vs-skill comparison block when a base result is supplied."
---

# Logic and argument audit

This skill turns a manuscript into an answerable review sheet. It does not
summarise the paper, polish prose, check reference formatting, re-run statistics
from raw data, or decide where to submit. Every judgement points to a line,
page, table cell or figure caption.

## One command

```bash
python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work
```

`prepare_case.py` is the mandatory first action. It reads `/input/case.json` and
`task.md`, extracts every manuscript, writes line/page maps, classifies claims by
stance and strength, lists promises and cross-section anchors, runs a
deterministic **claim–evidence alignment scan** (design label, per-claim support,
unsupported strong claims, abstract-vs-body direction conflicts), turns `task.md`
into numbered requirements, builds a layered queue, and prints a `NEXT ACTION:`
line. It writes no finding and no verdict.

Default paths are `/input`, `/app/work`, `/app/output`. For a local run:

```bash
python3 scripts/prepare_case.py --input examples/minimal --work /tmp/work
```

## Four steps

1. **Prepare.** Read `input_inventory.json`, `queue.json` and
   `consistency_scan.json`. Check `text_completeness.truncated`,
   `sections_missing`, `degraded`, the detected `design`, and the tier-1 count.
   The scan already lists every author claim with its support (`cited` /
   `number` / `none`), the strong claims with no support, and any abstract-vs-body
   direction conflict. Do not read the whole manuscript again; read the cited
   line intervals.
2. **Adjudicate.** Take queue items in order, eight per batch. For each item write
   one finding or one `checked_clean` entry in `/app/work/findings/batch_NN.json`.
   Copy `queue_ids` for the batch. A batch may not skip an item. For a finding,
   classify `stance` first, then `issue_type`, then `severity` from the three
   questions. Before `major` or `critical`, search the discussion, limitations,
   footnotes and the next sentence for a qualifier; set
   `counter_evidence_checked: true` only after that search. A contradiction needs
   two `author_claim` anchors. A hypothesis, a control description or a cited view
   is never reported as a contradiction.
3. **Gate.** After every batch:

   ```bash
   python3 /skills/weekly-skill/scripts/check_evidence.py --work /app/work --strict
   ```

   It exits 1 on a missing field, an unverified quote, an unparsable locator, a
   stance violation, an incomplete severity basis, an unexecutable revision, an
   unknown rule, duplicate ids, a `case_id` mismatch, or a change-count mismatch.
   Fix only the named field. If the same item fails twice, downgrade it to
   `to_recheck`.
4. **Finalize.** After each passing batch, and again when time is short:

   ```bash
   python3 /skills/weekly-skill/scripts/finalize_result.py --input /input --work /app/work --output /app/output
   ```

   It merges batches, passes the contract through, writes `result.json` and
   renders `review_report.md` from the same data. Repeated runs on the same work
   directory are byte-identical.

   When a base-agent result for the same manuscript is available in the input
   (for example `input/base_result.json`), finalize also fills
   `result["comparison"]` by scoring both deliverables on the task's five
   dimensions (see `references/comparison-evidence.md`). The standalone check is:

   ```bash
   python3 /skills/weekly-skill/scripts/compare_runs.py --base BASE.json --skill SKILL.json \
     --base-input BASE_INPUT --skill-input SKILL_INPUT --out /app/output/comparison.json
   ```

   It aborts (exit 2) if the two input directories are not byte-identical.

### Queue items are probes, not verdicts

Every tier-1 item names a line to look at, not a defect to report. A category or
alignment item exists so the category is covered — if the quoted line is sound,
answer it with `checked_clean` and say why. Reporting a finding for every queued
item is the most common way to lose points: the six category probes are the
largest single source of manufactured findings. Before writing a finding, apply
the three tests in `references/severity-rules.md`; if the answer to all three is
"no", it is `checked_clean`. A stated limitation, a background statement, and a
correct ethics or consent statement are all `checked_clean`, not findings.

## Inputs and outputs

| Path | Role |
| --- | --- |
| `/input/case.json` | case id, materials, `output_contract`, optional review facets |
| `/input/task.md` | requirements that must each receive a state |
| manuscript PDF/MD/TXT | the only source of quotes and numbers |
| `/app/work/queue.json` | layered queue, tier 1 first |
| `/app/work/consistency_scan.json` | design label, per-claim support, unsupported strong claims, direction conflicts |
| `/app/work/findings/batch_NN.json` | one adjudication batch |
| `/app/output/result.json` | primary deliverable |
| `/app/output/review_report.md` | row-per-finding rendering |

`result.json` always keeps `case_id`, `status`, `requirements`, `findings`,
`evidence`, `coverage`, `changes`, `limits`, `output_contract`, and every key
named by the input contract at the same level. `evidence.claim_alignment` carries
the deterministic scan so the reader can see, per claim, what supported it and
which claims were flagged before adjudication.

## Stance first

The six stances are `author_claim`, `result_report`, `cited_view`, `hypothesis`,
`stated_assumption`, `control_design`. Apply the order in
`references/claim-taxonomy.md`: citation marker, hypothesis marker, assumption
marker, control description (with an allocation/handling verb), results
observation, otherwise author claim.

The common false positive is a sentence such as "the control group received
vehicle" being reported as contradicting the intervention group. It is a design
description. Another is "we hypothesized X" being reported as contradicting the
result; it is a testable prediction. A third is "Smith et al. reported X" being
called an unsupported author claim; it is a cited view, and the source may not be
in the input.

## Issue types and rules

`issue_type` is one of `fact_error`, `evidence_gap`, `citation_overreach`,
`method_design_gap`, `stats_inconsistency`, `causality_confusion`,
`reasoning_gap`, `contradiction`, `linkage_break`, `norms_issue`, `suggestion`.
Every finding carries a `rule_id` from `references/rule-registry.md`.

Use the rule, not the label:

- `RSN-01` conclusion jump; `RSN-02` undeclared assumption; `RSN-03`
  alternative explanation; `RSN-04` correlation as causation; `RSN-05`
  overgeneralisation; `RSN-06` circularity; `RSN-07` ignored counter-evidence.
- `LNK-01` promise not delivered; `SEC-01` abstract stronger than body;
  `SEC-02` methods metric missing from results; `FIG-01` text versus caption;
  `NUM-01` same quantity, different value.
- `FAC-01`, `CIT-01`, `MET-01`, `STA-01`, `CON-01`, `NRM-01` cover the other
  categories.

A causal verdict comes from the design, not the verb. A randomised controlled
design can support "causes"; a cross-sectional survey cannot. A citation verdict
requires the cited source in the input; otherwise write `to_recheck`.

## Severity in one line each

`severity_basis` must answer: does it affect the main conclusion; can it be
fixed by one sentence, by added evidence, or not at all; does it affect
reproducibility. Then choose `critical`, `major`, `minor` or `suggestion`.
Do not label a whole batch "medium". See `references/severity-rules.md`.

## Revision in one line

`revision` must be executable: quote the replacement sentence, name the evidence
type after 补 (for example 补充分层剂量数据与剂量效应检验), or state a strength
replacement such as “proves” -> “suggests”. "Strengthen the argument" is
rejected by the gate.

## Truncation and missing material

If `text_completeness.truncated` is true, do not claim a full review. Leave
uncovered sections `not_checked` with reason `truncated`; keep the status
`partial`. If the PDF has no text layer, use page-level locators
(`paper.pdf:p7`). If a cited source, table or figure is not in the input, write
`to_recheck` and name what would resolve it. Never invent a quote, number,
section or citation.

See `references/failure-modes.md` for the full handling table. The deterministic
claim–evidence alignment and cross-section consistency scan (design label, support
per claim, unsupported strong claims, direction and number conflicts) is specified
in `references/consistency-scan.md`; its output is `consistency_scan.json` and it
lands in `result.json` under `evidence.claim_alignment`.

## Boundaries

In scope: claims and evidence, citation support, method-to-question fit,
statistical reporting, reasoning chains, cross-section consistency, and norms
that affect interpretation. Out of scope: language polishing, plagiarism,
reference formatting, raw-data reanalysis, submission strategy, and
discipline-specific factual rulings that the input cannot support. The report is
not a score and contains no comparison with another agent.
