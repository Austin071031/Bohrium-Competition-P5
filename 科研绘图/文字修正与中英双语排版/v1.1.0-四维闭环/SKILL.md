---
name: bilingual-label-ledger
description: >
  Turn approved wording on an existing scientific raster figure into a checked
  label ledger. Corrects spelling, scientific symbols, units, long labels and
  deletions; converts labels only through the supplied glossary (Chinese,
  English or bilingual) without translating because the prompt happens to be
  Chinese. Supports mixed Latin/CJK faces, explicit bilingual line stacks,
  minimum font sizes, balanced long-title wrapping, atomic-label matching and
  optional image-model clean plates. Locates labels with multilingual OCR,
  renders the approved Unicode literally, verifies every item and writes
  figure.png, labels_check.json and result.json. Use for text-truth and
  language-version work. Do NOT use for redrawing a figure, choosing new
  scientific claims, or translating terms that are not in the supplied
  glossary.
---

# Bilingual label ledger

This direction is about **what the label must say**, and then about proving that
the approved language version and layout actually landed. It makes the approved
copy explicit before touching pixels, then proves that every requested string
was rendered literally and that unchanged labels stayed unchanged.

The Skill is installed at `/skills/weekly-skill`; the submission landing path is
`/app/submission/SKILL.md`. `$SKILL` below means that directory, falling back to
the directory of this file.

## Run contract

- Read runtime input from `/input`: `original.png`, `task.md`, `case.json`,
  `capability_scope.json`, `font_rules.json`, and `terms.json` when present.
- Read `environment/resources.yaml` if mounted. It declares the image-edit and
  VLM/OCR tools available in this run.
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
6. `environment/resources.yaml` (check `/app/environment/resources.yaml` or
   `environment/resources.yaml`) — declared image-edit / image-generation APIs
   or CLIs and VLM / OCR verification tools.

**Language lock.** A Chinese prompt does not mean the figure must become
Chinese. The priority is: explicit `capability_scope` language field, then the
case field, then an explicit sentence in `task.md`, then *preserve*. Translate
only when `terms.json` and the task explicitly ask for Chinese, English or
bilingual output. `terms.json` without such a request defaults to the language
already in the image.

**Do not over-match.** The matcher works on **atomic label segments**, not on a
merged OCR row. A shorter node label must not be rewritten because it resembles
a longer title (`Feature Extraction` vs `Feature Extraction Pipeline`). The
coverage rule for whole-string rewrites/deletions prevents that; keep it.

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
| Explicit bilingual long title | `build --rewrite $'OLD=>中文主行\nEnglish subline' --language bilingual` |
| Task quotes its edits in a table | `build --auto-task --language auto --plan-only`, inspect, then `apply` + `verify` |

Examples:

```bash
python3 "$SKILL/scripts/ledger.py" build --input /input --work /app/work \
  --terms /input/terms.json --language bilingual --style auto

python3 "$SKILL/scripts/ledger.py" build --input /input --work /app/work \
  --pair "MAPs=>MMPs" --language en --style sans

python3 "$SKILL/scripts/ledger.py" finish --case /input/case.json \
  --work /app/work --output /app/output
```

`--auto-task` is a conservative prefill for quoted pairs, “将 A 改为 B” patterns
and tables; it never invents a translation. `--ocr-lang auto` uses both the
English and installed CJK Tesseract packs when the source may be Chinese, and
merges them; a pure-Latin line from the CJK pass is discarded when it overlaps
an English pass. If OCR cannot locate a requested string, `build` keeps it in
`unmatched_requests`, records the failure, and the final status is `partial`.
Do not silently drop it. You can add the missing box to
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

## Optional image-model clean plate (when a tool is declared)

The deterministic ledger remains the text authority. When
`environment/resources.yaml` declares an image-edit or image-generation tool and
the target text sits on a complex texture, use that tool to prepare a **clean
plate** rather than to decide the text:

```bash
# 1) write a precise clean-plate prompt from the locked plan
python3 "$SKILL/scripts/ledger.py" prompt --plan /app/work/edit_plan.json \
  --out /app/work/image_edit_prompt.txt --mode clean

# 2) call the declared tool with /input/original.png and the prompt;
#    save the returned same-size PNG to /app/work/model_plate.png

# 3) typeset the exact approved text on that plate and audit it
python3 "$SKILL/scripts/ledger.py" apply --plan /app/work/edit_plan.json \
  --base /app/work/model_plate.png
python3 "$SKILL/scripts/ledger.py" verify --plan /app/work/edit_plan.json
```

- The clean plate must have exactly the same canvas size. `apply --base` rejects
  a different size.
- `verify` still compares the final figure with the original: changed pixels
  outside the allowed text boxes must be 0. If the model moved a node, arrow or
  colour outside those boxes, reject that plate and use the deterministic path.
- If a VLM/vision tool is declared, inspect the final figure and per-label crops
  against the plan. If it finds a wrong or missing label, repair that label or
  fall back to the deterministic path. Do not accept a model-rendered final
  figure without that independent check.
- A model is **optional**. If no image-edit tool is declared, or the plate fails
  the audit, run `apply` without `--base`; the exact Unicode ledger is already
  the source of truth.

## What the ledger promises

1. **Exact copy, code point by code point.** The replacement string is copied
   from the task or glossary; the renderer never rewrites case, digits, true
   minus, sub/superscripts, Greek letters, units or qualifiers. No
   "shorten to fit" deletion. Wrapping and bounded shrinking are the only
   layout tools.
2. **Atomic labels, not merged rows.** `--pair` changes the matched token,
   `--rewrite` replaces a matched label whose coverage is close to the full
   requested string, and `--delete` removes exactly that phrase. A shorter
   similar node is not collateral damage. Look-alikes are recorded under
   `untouched_labels`.
3. **The glossary is the only translation authority.** Longest term first,
   tolerant of OCR misreads, keep-English entries preserved. A phrase with no
   approved translation stays as it is, is marked `needs_confirmation`, and
   makes the run partial. Every used term records its source.
4. **Language version is explicit.** Chinese, English, bilingual and preserve
   are separate states. For bilingual, the two lines are explicit: order comes
   from `font_rules.json` (`zh_then_en` / `en_then_zh`), the secondary line
   uses the declared scale (default 0.86), and each line picks a font that
   covers its script. The verifier checks the actual rendered strings.
5. **Font rules are enforced.** `min_font_size` is a floor; `line_spacing` and
   `bilingual_order` are read when present. A long title that is clearly longer
   than the old one is wrapped to two balanced lines instead of becoming one
   edge-to-edge line. `labels_check.json` records the size, font and
   `min_font_size_ok`.
6. **The output is re-read.** Pixels outside the declared edit boxes must be
   unchanged, the canvas size must not change, and each rendered label must
   have new ink, complete glyph coverage, a correct language version and a
   minimum font size. Tesseract is run as an advisory read-back and its
   text/similarity are recorded; Greek and sub/superscripts are often
   misread, so OCR is not the sole truth claim.
7. **No fabricated success.** Missing OCR hits, missing glossary terms, missing
   fonts, overflow and missing contract files are reported as such.

## Output files

| File | Contents |
| --- | --- |
| `figure.png` | the original canvas with only the approved label text replaced |
| `labels_check.json` | case, target language, every edit (old, new, term source, box, per-line text/font/size/scale, coverage, OCR advisory, verified), kept labels, unmatched requests, pixel audit and `min_font_size_ok` |
| `result.json` | `case_id`, every contract field, status, target language and honest notes |
| `/app/work/edit_plan.json` | the locked ledger, safe to diff and re-run |
| `/app/work/ocr_lines.json` | OCR evidence cache for this image |
| `/app/work/image_edit_prompt.txt` | optional image-edit prompt (clean-plate or final) |

`labels_check.json` always has `all_verified`, `verified_count`,
`total_labels`, `untouched_labels` (formulas, look-alikes, keep-English),
`unmatched_requests`, `pixel_audit` and `checks`. An item is verified only when
its literal Unicode was rendered, its font covers the characters, it has new
ink, its language version is correct and its size meets the rule floor. A
deletion is verified when the old ink is replaced by reconstructed background.

## When not to use this direction

- You need to re-draw nodes, arrows, curves, colours or layout geometry: that is
  a render/preservation job, not a text ledger.
- The case asks for a creative translation not present in `terms.json`, or for
  a scientific claim the inputs do not give you.
- The target label lies on a complex photographic/heat-map background and no
  approved clean plate or image-edit tool is available: use manual boxes and
  the closest local reconstruction, and report the limit; do not invent pixels.
- There is no OCR and no manual box list: the ledger cannot locate text by
  itself.

## Dependencies and limits

Python 3, Pillow and numpy are required. `tesseract` is used when present and
`fontTools` is used to prove glyph coverage when present. Install `chi_sim` if
Chinese source figures are expected. If OCR is absent, add explicit `box` values
to a plan and use `apply`/`verify`. Font fallback is recorded in
`labels_check.json`; when the requested family is missing, the closest
glyph-complete face is used rather than a tofu box. Complex backgrounds,
rotation, vertical text and heavily overlapping labels may need manual box
correction or a clean plate. No scientific data or unprovided translation is
invented.
