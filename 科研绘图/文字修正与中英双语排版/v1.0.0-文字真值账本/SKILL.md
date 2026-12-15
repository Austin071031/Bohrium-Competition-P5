---
name: bilingual-label-ledger
description: >
  Turn approved wording on an existing scientific raster figure into a checked
  label ledger. Corrects spelling, scientific symbols, units, long labels and
  deletions; converts labels only through the supplied glossary (Chinese,
  English or bilingual) without translating because the prompt happens to be
  Chinese. Locates labels with OCR, renders the approved Unicode literally,
  verifies every item and writes figure.png, labels_check.json and result.json.
  Use for text-truth and language-version work. Do NOT use for redrawing a
  figure, image generation, choosing new scientific claims, or translating
  terms that are not in the supplied glossary.
---

# Bilingual label ledger

This direction is about **what the label must say**. It makes the approved
copy explicit before touching pixels, then proves that every requested string
was rendered literally and that unchanged labels stayed unchanged.

The Skill is installed at `/skills/weekly-skill`; the submission landing path is
`/app/submission/SKILL.md`. `$SKILL` below means that directory, falling back to
the directory of this file.

## Run contract

- Read runtime input from `/input`: `original.png`, `task.md`, `case.json`,
  `capability_scope.json`, `font_rules.json`, and `terms.json` when present.
- Put intermediate files (plan, OCR cache, checks) in `/app/work`.
- Put final files in `/app/output`: the figure path and label-check path named by
  `case.json` `output_contract` (normally `figure.png` and `labels_check.json`),
  plus `result.json`.
- `result.json` must contain `case_id` and every key of `output_contract` with
  its declared value. This Skill sets `status` to `success` only when every
  requested edit was located, rendered and verified and there are no missing
  contract files; otherwise it writes `partial` and lists what failed.
- Do not put credentials, tokens, runtime images or traces in the skill bundle.

## Step 0 — read the sources before deciding anything

Open, in this order:

1. `/input/task.md` — the requested replacements, deletions, glossary use and
   target language.
2. `/input/case.json` — `case_id`, `output_contract`, `output_root`.
3. `/input/capability_scope.json` — allowed operations and the language
   version; this is authoritative over the prose prompt.
4. `/input/font_rules.json` — font families, minimum size and bilingual order.
5. `/input/terms.json` (if present) — the **only** approved translation source.
6. `environment/resources.yaml` if mounted — platform tools. This direction does
   not require a generative image model.

**Language lock.** A Chinese prompt does not mean the figure must become
Chinese. The priority is: explicit `capability_scope` language field, then the
case field, then an explicit sentence in `task.md`, then *preserve*. Translate
only when `terms.json` and the task explicitly ask for Chinese or bilingual
output. `terms.json` without such a request defaults to the language already in
the image.

## One-line inventory, then a scenario command

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/ledger.py" inventory --input /input --work /app/work
```

Choose the scenario from the input, do **not** guess a new translation:

| Case shape | Command after `build` |
| --- | --- |
| Spelling / abbreviation / symbol token | `build --pair "MAPs=>MMPs" [--pair ...] --language en` |
| Glossary translation, Chinese / bilingual | `build --terms /input/terms.json --language zh` (or `bilingual`) |
| Several formula / unit / Greek rewrites | `build --rewrite "β-SMA=>α-SMA" [--rewrite ...] --language en` |
| Longer title and/or remove a threshold | `build --rewrite "OLD TITLE=>NEW TITLE" --delete "p < 0.05" --language en` |
| Task quotes its edits in a table | `build --auto-task --language auto --plan-only`, inspect, then `apply` + `verify` |

Examples:

```bash
python3 "$SKILL/scripts/ledger.py" build --input /input --work /app/work \
  --terms /input/terms.json --language zh --style auto

python3 "$SKILL/scripts/ledger.py" build --input /input --work /app/work \
  --pair "MAPs=>MMPs" --language en --style sans

python3 "$SKILL/scripts/ledger.py" finish --case /input/case.json \
  --work /app/work --output /app/output
```

`--auto-task` is a
conservative prefill for quoted pairs, “将 A 改为 B” patterns and tables; it
never invents a translation. If OCR cannot locate a requested string, `build`
keeps it in `unmatched_requests`, records the failure, and the final status is
`partial`. Do not silently drop it. You can add the missing box to
`/app/work/edit_plan.json` and run `apply` + `verify` again.

Inspect the plan before it runs when the case is ambiguous:

```bash
python3 "$SKILL/scripts/ledger.py" build --input /input --work /app/work \
  --auto-task --language auto --plan-only
# edit /app/work/edit_plan.json if a box or an explicit replacement is missing
python3 "$SKILL/scripts/ledger.py" apply  --plan /app/work/edit_plan.json
python3 "$SKILL/scripts/ledger.py" verify --plan /app/work/edit_plan.json
python3 "$SKILL/scripts/ledger.py" finish --case /input/case.json \
  --work /app/work --output /app/output
```

## What the ledger promises

1. **Exact copy, code point by code point.** The replacement string is copied
   from the task or glossary; the renderer never rewrites case, digits, true
   minus, sub/superscripts, Greek letters, units or qualifiers. No
   "shorten to fit" deletion. Wrapping and bounded shrinking are the only
   layout tools.
2. **A token is a token.** `--pair OLD=>NEW` changes the old token wherever OCR
   finds it, including twice in one line, while leaving look-alike words
   untouched and reported. `--rewrite` replaces the whole matched phrase;
   `--delete` removes exactly that phrase.
3. **The glossary is the only translation authority.** Longest term first,
   tolerant of OCR misreads, keep-English entries preserved. A phrase with no
   approved translation stays as it is, is marked `needs_confirmation`, and
   makes the run partial. Every used term records its source.
4. **Language version is explicit.** Chinese, English, bilingual and preserve
   are separate states. The verifier checks the actual rendered strings; it
   does not infer the target from the language of `task.md`.
5. **The output is re-read.** Pixels outside the declared edit boxes must be
   unchanged, the canvas size must not change, and each rendered label must
   have new ink and complete glyph coverage. Tesseract is run as an advisory
   read-back and its text/similarity are recorded; Greek and sub/superscripts
   are often misread, so OCR is not the sole truth claim.
6. **No fabricated success.** Missing OCR hits, missing glossary terms, missing
   fonts and missing contract files are reported as such.

## Output files

| File | Contents |
| --- | --- |
| `figure.png` | the original canvas with only the approved label text replaced |
| `labels_check.json` | case, target language, every edit (old, new, term source, box, font, size, coverage, OCR advisory, verified), kept labels, unmatched requests and pixel audit |
| `result.json` | `case_id`, every contract field, status, target language and honest notes |
| `/app/work/edit_plan.json` | the locked ledger, safe to diff and re-run |
| `/app/work/ocr_lines.json` | OCR evidence cache for this image |

`labels_check.json` always has `all_verified`, `verified_count`,
`total_labels`, `untouched_labels` (formulas, look-alikes, keep-English) and
`unmatched_requests`. An item is verified only when its literal Unicode was
rendered, its font covers the characters, it has new ink and its language
version is correct. A deletion is verified when the old ink is replaced by
reconstructed background.

## When not to use this direction

- You need to re-draw nodes, arrows, curves, colours or layout geometry: that is
  a render/preservation job, not a text ledger.
- The case asks for a creative translation not present in `terms.json`, or for
  a scientific claim the inputs do not give you.
- The target label lies on a complex photographic/heat-map background where
  local interpolation cannot reconstruct the background cleanly: use an
  approved clean plate or the render-preservation sibling, not invented pixels.
- There is no OCR and no manual box list: the ledger cannot locate text by
  itself.

## Dependencies and limits

Python 3, Pillow and numpy are required. `tesseract` is used when present and
`fontTools` is used to prove glyph coverage when present. If OCR is absent, add
explicit `box` values to a plan and use `apply`/`verify`. Font fallback is
recorded in `labels_check.json`; when the requested family is missing, the
closest glyph-complete face is used rather than a tofu box. Complex backgrounds,
rotation, vertical text and heavily overlapping labels may need manual box
correction. No scientific data or unprovided translation is invented.
