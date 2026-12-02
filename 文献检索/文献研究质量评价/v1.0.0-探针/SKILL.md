---
name: literature-study-quality
description: >
  Prefill a contract-shaped result.json for literature study-quality review
  from local Harbor inputs only. Use when this package is installed at
  /skills/weekly-skill and /input/case.json plus task.md and local papers
  must become /app/output/result.json, or when a reviewable candidate list,
  evidence locators, and honest status notes are needed. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first (Harbor defaults need
  no flags). NOT for inventing missing papers, remote search hits, or
  quality grades without a locatable file:line span.
---

# literature-study-quality

Harbor install path: `/skills/weekly-skill`. Frontmatter `name` is
`literature-study-quality`. Use this tree from that install path.

This probe is a runnable skeleton. It writes the main deliverable early. It
does not add direction-specific quality checkers.

## One command

When `/input/case.json` exists, run this first. Do not invent answers in a
free-form write-up before the file exists.

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Equivalent explicit paths:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

The script always writes `/app/output/result.json`, including honest
`partial` or `refused` results. Finish only after that file exists.

## Runtime paths

| Role | Path |
|------|------|
| Skill install root | `/skills/weekly-skill` |
| Input | `/input/case.json`, `/input/task.md`, plus materials named in the case |
| Work | `/app/work` |
| Output | `/app/output/result.json` |

Budgets: at most 64 model requests, 900 seconds, 16384 tokens per response.
Resource caps: at most 50 UTF-8 text files, 500KB each, 2MB total, no symlinks.

## What the command does

1. **Classify** — record whether `case.json`, `task.md`, and named local files are present and readable.
2. **Bounded mechanical repair** — resolve paths, extract PDF text with `pdftotext` when present, and keep `file:line` locators. No pre-extracted answer layer is used.
3. **Delivery verification** — require `case_id`, an `output_contract` object, and the three content fields.
4. **Contract prefill** — copy every original `output_contract` field; fill what local files support; mark undetermined fields `draft`. Never write `FILL`.
5. **One run command** — the command above.

## Output

`result.json` includes `case_id`, Harbor honesty fields (`status`, `sources`,
`uncertainty`, `change_records`, `limits`), and `output_contract` with:

- `检索结果`: local candidates only, with metadata and source locators
- `证据记录`: scope from `task.md` plus locatable excerpts
- `状态说明`: empty results, conflicts, missing files, completed vs not completed

If the case names extra contract fields, they are copied or marked draft.
Remote literature and quality grades are not invented.

## Exceptions

- Missing `case.json` or invalid JSON: `status=refused`, result still written.
- Named file missing, PDF with no text, or only abstract-like empty input: `status=partial`, no fabricated papers.
- Conflicts and permission/tool failures are listed in `状态说明` and `limits`.

## Example (illustrative only)

`examples/minimal/` is a synthetic fixture, not an official case and not a
formal answer. From a layout that mirrors Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case examples/minimal/case.json \
  --input-root examples/minimal \
  --work /tmp/literature-study-quality-ex/work \
  --output /tmp/literature-study-quality-ex/output/result.json
```

See `examples/minimal/example_result.json` for a marked example output from
this fixture.

## Limits

This skeleton does not run live remote search, does not assign bias grades,
and does not replace peer review. Official cases must be read from the
actual mounted files.
