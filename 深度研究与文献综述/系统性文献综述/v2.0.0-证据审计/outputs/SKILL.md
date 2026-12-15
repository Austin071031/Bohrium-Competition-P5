---
name: slr-integrity-audit
description: >
  Audit the reproducibility and evidence integrity of an existing systematic
  literature review draft held in the local case at /input/case.json and
  /input/task.md. Use when the case supplies a review draft, a screening ledger
  or PRISMA counts and asks whether its claims really trace back to the
  material - not when it asks you to write the review. Produces an audit
  ledger, not a new review: every claim is classified supported /
  locator_mismatch / quote_not_verbatim / quantitative_mismatch /
  source_missing / unsupported_no_quote against the named source; the
  inclusion set is recomputed from the screening records and diffed against the
  declared set; PRISMA arithmetic is re-checked; eligibility-clause drift
  (unknown clause ids, missing reasons, incomplete criteria) is flagged. Works
  on full-text PDFs, plain text and metadata records. First tool call: resolve
  $SKILL (prefer /skills/weekly-skill, else the directory of this SKILL.md) and
  run python3 "$SKILL/scripts/run.py". Do not call live databases, do not use
  the network, and never invent a paper, a quote or a locator.
---

# SLR integrity audit

This skill answers a different question from a review generator. It does not
decompose a question, does not search, does not screen, and does not write a
synthesis. It takes the review that already exists in the case and decides
**whether that review can be defended**: does each claim trace to a verbatim,
correctly located passage of the named source; does the inclusion set actually
follow from the screening records; do the PRISMA counts add up; was the
eligibility protocol quietly relaxed.

Output is an audit. A claim that fails is reported with the reason and the
closest real locator; nothing is repaired into a nicer conclusion.

## Run it

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL=/app/submission
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
[ -f "$SKILL/scripts/run.py" ] || { echo "skill not found; expected /skills/weekly-skill or /app/submission" >&2; exit 2; }
python3 "$SKILL/scripts/run.py"
```

Explicit paths: `--input <dir> --work <dir> --output <dir>`. One command runs
`load -> index -> audit_claims -> audit_screening -> audit_prisma -> audit_criteria -> finalize`
and writes `/app/output/result.json`, `audit_ledger.csv` and
`audit_report.md`. Zero model calls, no network; it finishes in seconds on nine
full-text papers.

Runtime paths: input `/input/case.json`, `/input/task.md` and the material files
under `/input`; work `/app/work`; output `/app/output/result.json` (+
`audit_ledger.csv`, `audit_report.md`). Budget: 64 requests, 900 s,
16384 tokens per response.

## Input it looks for

Schema-agnostic; aliases at any depth, case-insensitive.

| Role | Aliases |
| --- | --- |
| case id | `case_id`, `caseId`, `id`, `case`, `name` |
| question | `research_question`, `question`, `topic`, `objective`, `title` |
| contract | `output_contract`, `contract`, `required_fields`, `expected_outputs` |
| draft | `draft`, `review`, `review_draft`, `manuscript`, `report`, `summary` |
| claims | `claims`, `statements`, `assertions`, `conclusions` |
| screening | `screening`, `screening_records`, `screening_log`, `records` |
| prisma | `prisma`, `prisma_counts`, `flow`, `counts` |
| criteria | `eligibility_criteria`, `criteria`, `inclusion`, `exclusion` |
| materials | `materials`, `sources`, `documents`, `files` |

A claim row may carry `text`/`claim`/`statement`, `quote`/`evidence`/`verbatim`,
`source`/`source_id`/`file`, `page`/`locator`, `line`, and `claim_id`/`id`.
A screening record may carry `id`/`record_id`, `decision`, `clause_id`,
`stage`, `reason`, `screener`. `page` may be an integer, a digit string, or a
locator string such as `informer.pdf p3` - the page number is read out of it.

When the case has **no draft** (only material), the skill writes
`audit_scope: "material_only"` and audits the claims it can derive from the
material plus the screening/PRISMA tables if present, and says so; it does not
invent a review to audit.

## The five verdicts on a claim

| Verdict | Meaning | Decidable rule |
| --- | --- | --- |
| `supported` | quote is verbatim in the named source and sits on the recorded page | normalised quote is a substring of that page's text |
| `locator_mismatch` | quote is verbatim in the source, but not on the page the claim cites | found on some page, not the recorded one |
| `quote_not_verbatim` | quote is not in the named source at all | not found on any page of that source |
| `quantitative_mismatch` | supported quote, but the claim states a percentage or decimal the quote does not contain | numeric token in claim absent from quote |
| `source_missing` | the named source is not in the material set | no such file under `/input` |
| `unsupported_no_quote` | the claim carries no quote | empty quote field |

`locator_recovered` is reported alongside: for `locator_mismatch` the audit
names the page where the quote really is, so a human can fix the citation
without re-reading the paper.

## What it recomputes rather than trusts

- **Inclusion set.** Rebuilt from the screening records (a record is included
  only if it is `include` at both the title/abstract and full-text stages) and
  diffed against whatever the draft declares. Any difference is
  `inclusion_set_mismatch` with the missing and extra ids listed.
- **PRISMA arithmetic.** `identified >= after_duplicates >= screened`,
  `included == full_text_assessed - excluded_full_text`, and
  `included == len(recomputed inclusion)`. Each failed identity is one check row.
- **Eligibility drift.** A record citing a `clause_id` that is not declared in
  the criteria is `unknown_clause`; an `exclude` with no reason is
  `reason_missing`; criteria with no priority order or conflict rule is
  `criteria_incomplete`. A protocol that moved mid-screening shows up here.

## Output

`result.json` carries `case_id`, `research_question`, every key named by the
case `output_contract`, and:

| Section | Content |
| --- | --- |
| `audit_scope` | `full_draft` / `claims_only` / `material_only`, with what was audited |
| `claim_audit` | per-claim verdict rows with quote, locator and reason, plus `support_rate`, `quote_veracity`, `locator_veracity` |
| `screening_audit` | recomputed vs declared inclusion set, per-issue rows, `consistency_rate` |
| `prisma_audit` | declared counts, each arithmetic check with pass/fail, `arithmetic_ok` |
| `criteria_audit` | declared clause ids, unknown clause references, incomplete-protocol issues |
| `integrity_scorecard` | the four rates above plus `criteria_decidable` and an `overall` band |
| `findings` | severity-ranked list (`blocking` / `major` / `minor`) that a reviewer reads first |
| `uncertainty` | what the audit could not decide, and why |
| `run_status` | `success` / `partial` with `status_breakdown` separating missing material, undecidable items and run failure |

`audit_ledger.csv` is the same claim rows in tabular form; `audit_report.md` is
the human-readable summary. A rejected quote never becomes a passing claim.

## Honesty rules

- No network, no live databases, no model calls in the pipeline.
- A quote that is not verbatim is reported, never silently trimmed or rewritten.
- Metadata-only records are provenance, never quotable evidence.
- Missing material, undecidable items and run failures are counted separately in
  `run_status.status_breakdown`; the run still writes `result.json`.
- If nothing is auditable, `run_status.status` is `partial` and `findings` says
  what was missing - an empty audit is never reported as a clean one.
