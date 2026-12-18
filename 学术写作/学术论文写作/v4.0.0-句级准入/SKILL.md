---
name: sentence-source-admission
description: >
  Build or audit an editable academic manuscript from supplied research
  materials with sentence-level source admission. Use when a case provides
  notes, tables, a bibliography, a draft, or PDF figure captions and requires
  that every number, citation, unit, sample size and causal claim trace back
  to the materials. Holds unsourced draft sentences, quotes conflicting values
  without choosing, derives missing sections only by reusing source sentences
  verbatim, renders references, and verifies an agent-written manuscript.
  Do not use for inventing missing data or choosing between conflicting values.
---

# Sentence-level source admission gate

Upstream gate for academic writing. A sentence enters the manuscript only after
an explicit `admit` or `hold` decision. The gate is deterministic (Python
standard library only); the agent may polish wording around it, but every
number, citation and causal claim must still pass the gate.

Installed at `/skills/weekly-skill`; `$SKILL` below means that directory.

## Run contract

- Inputs: `/input/case.json`, `/input/task.md`, and materials under
  `/input/materials/`, `/input/draft.md`, `/input/figure_caption.pdf`, or paths
  named by `case.json` (`materials`, `material_files`, `inputs`).
- Work: `/app/work`; finals: `/app/output`.
- Outputs:
  - `manuscript.md` — editable Markdown with required sections, tables, figure
    captions, rendered references, Evidence Map and Source & Change Notes.
  - `result.json` — `case_id`, every `output_contract` key, `status`,
    `source`/fact map, `change_records`, `uncertainty`, `version_boundary`,
    `citation_map`, `completeness`, `consistency_report`.
  - `admission_ledger.json`, `fact_source_map.json`, `evidence_map.json`,
    `citation_map.json`, `completeness.json`, `consistency_report.json`,
    `verify_report.json`.
- `status=success` only when all required sections have content and there are no
  unresolved material gaps or conflicts; otherwise `partial` with limits listed.
- Never call a submission tool, upload a bundle, or put credentials in outputs.

## Step 0 — read everything before deciding

1. `/input/task.md` — required sections, audience, genre, format, citation style,
   and explicit “do not fabricate” rules.
2. `/input/case.json` — `case_id`, `required_sections`/`sections`, `materials`,
   `format`, and `output_contract`.
3. Materials: Markdown/text, CSV/TSV, BibTeX/RIS, DOCX (headings + tables), PDF
   via `pdftotext -layout` (no pre-extracted answer layer).
4. Note any image or unsupported file; the script records it as a material gap
   instead of guessing.

## Step 1 — build the gated draft

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/admit.py" --input /input --work /app/work --output /app/output
```

The default run writes the manuscript and all reports. Inspect
`verify_report.json` and `result.json`:
- `admitted` sentences carry a visible source locator in the Evidence Map and
  an inline hidden sentence id (`<!-- S1 -->`).
- `held` sentences are absent from the body and listed with reasons in the
  Evidence Map and `change_records`.
- `[CONFLICT]` lines quote both values and their locators; the gate never picks
  one or reports an average.
- Missing sections are filled only by extractive reuse of admitted sentences
  (marked `derived_extractive`), or marked `[MISSING]` with a human-confirmation
  note.

## Step 2 — optional agent polish (no new facts)

You may make the prose read more naturally while keeping every factual claim.
When editing `manuscript.md`, do **not** add numbers, units, sample sizes,
citations, figure/table numbers, or causal wording that is not in the
materials. Keep section headings, table headers, figure captions, reference
entries, Evidence Map and source comments intact. Write the polished file to
`/app/output/manuscript.md` before verifying.

## Step 3 — verify the edited manuscript (required before delivery)

```bash
python3 "$SKILL/scripts/admit.py" --input /input --verify /app/output/manuscript.md --output /app/output
```

Exit code `0` = PASS, `1` = issues found, `2` = manuscript missing.
`verify_report.json` lists each issue with its sentence:
- `unsourced_number` — a number absent from materials/tables/recomputation;
- `dangling_citation` — an in-text citation with no bibliography entry;
- `causal_claim_not_in_source` — causal wording not present in a source sentence;
- `unmarked_conflict_use` — a conflicting value used without `[CONFLICT]`;
- `missing_section` / `missing_section_content`.

Fix every issue in the manuscript, rerun until PASS, then rerun the default
build if you want regenerated structured reports. Do not bypass a failure by
deleting the Evidence Map or weakening the source locators.

## Decision rules

| Decision | Rule |
| --- | --- |
| admit (source) | Sentence is from non-draft material, citations resolve to the local bibliography, and it does not use an unresolved conflicting value |
| admit (draft) | Numbers exist in source prose, table cells or recomputed table statistics; citations resolve; causal wording is already in a source sentence |
| hold | Draft number absent from sources; citation absent from local bibliography; causal wording not in source; value belongs to an unresolved conflict |
| conflict | Same table id and column has two numeric values: both quoted, neither selected (= `[CONFLICT]`) |
| derive | Missing required section is filled only with admitted material sentences reused verbatim, tagged `derived_extractive` |
| missing | Required section has no admitted/derived material: `[MISSING]` plus human-confirmation note |

## Inputs and exceptions

- Headings: Markdown `#`, numbered headings, plain-text section lines (even
  without a trailing blank line), and DOCX heading styles all start sections.
- Unheaded notes: sentences are assigned by conservative section cues; unknown
  material stays in Notes and is never silently inserted as a new claim.
- Tables: CSV/TSV delimiters `,`, `;`, tab are detected; multiple CSVs with
  different columns are kept as separate tables with stable `Table N` ids;
  DOCX tables are read from `word/document.xml`.
- Figures/captions: whole-line `Figure N`/`Fig. N`/`Table N`/`图 N` captions are
  captured with `file:line` or `file:pN:Ln` locators; body references to a
  missing figure/table are reported as dangling references.
- PDFs: text comes from `pdftotext`; if the tool is unavailable the PDF is
  recorded as unread and the rest of the case still produces a partial result.
- Images are not OCR-read; they are listed as gaps. Malformed `case.json`,
  missing `task.md`, empty tables and unsupported files never crash the run.

## Self-check and example

```bash
python3 "$SKILL/scripts/selftest.py"
```

`examples/synthetic/` is a synthetic revise/conflict example (not a hidden
case). `examples/generate/` is a synthetic methods-and-results fixture.
`examples/output.sample/` is a clearly labelled example output, not a formal
answer. `references/ADMISSION.md` records the rule details.
