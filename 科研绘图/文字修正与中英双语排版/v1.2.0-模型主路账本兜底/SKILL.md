---
name: bilingual-label-ledger
description: >
  Correct spelling, scientific symbols, units, long labels and deletions on an
  existing scientific raster figure and produce Chinese / English / bilingual
  versions, by guiding the AI to call the platform image-edit / generation
  model with a precision prompt, then independently auditing the returned
  figure and repairing any wrong label with a deterministic text ledger.
  Preserves non-target graphics, colors and relationships; honors the locked
  language version, font rules and bilingual line order; writes figure.png,
  labels_check.json and result.json. Use for text-truth + language-version +
  model-guided figure editing. Do NOT use for redrawing a figure from scratch,
  choosing new scientific claims, or translating terms absent from the glossary.
---

# Bilingual label ledger — model-primary, ledger-fallback (G04)

This Skill guides the agent through a **five-step closed loop**: read inputs →
lock an edit ledger → call the declared image-edit / generation model with a
precision prompt → independently audit the returned figure → deliver, repairing
any wrong label with the deterministic ledger. The model is the **primary**
renderer (the task asks the Skill to guide AI to call the image model); the
deterministic ledger is the **text authority and the repair fallback**, never a
substitute for actually calling the model when one is declared.

Installed at `/skills/weekly-skill`; submission landing `/app/submission/SKILL.md`.
`$SKILL` below means that directory, falling back to this file's directory.

## Run contract

- Inputs `/input`: `original.png`, `task.md`, `case.json`, `capability_scope.json`,
  `font_rules.json`, optional `terms.json`.
- Read `environment/resources.yaml` (`/app/environment/resources.yaml` or
  `environment/resources.yaml`) to discover the declared image-edit /
  image-generation API or CLI and any VLM / OCR verification tool.
- Intermediates in `/app/work`; finals in `/app/output` at the paths named by
  `case.json` `output_contract` (normally `figure.png`, `labels_check.json`) plus
  `result.json` containing `case_id` and every contract key.
- `status=success` only when every requested edit was located, rendered and
  verified with no missing contract files; otherwise `partial` with the failures
  listed. No credentials, tokens, runtime images or traces in the bundle.

## Step 0 — read everything before deciding

1. `/input/task.md` — requested replacements / deletions / glossary use / language.
2. `/input/case.json` — `case_id`, `output_contract`, `output_root`.
3. `/input/capability_scope.json` — authoritative language version & scope.
4. `/input/font_rules.json` — families, minimum size, bilingual order.
5. `/input/terms.json` (if present) — the **only** approved translation source.
6. `environment/resources.yaml` — declared image-edit / generation + VLM/OCR tools.

**Language lock.** A Chinese prompt does not mean translate to Chinese. Priority:
capability_scope language field → case field → explicit task sentence → preserve.
Translate only when terms + task explicitly ask for Chinese / bilingual. An
English / preserve target is never translated just because terms exist.

## Step 1 — inventory

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/ledger.py" inventory --input /input --work /app/work
```

Review `inventory.json`: image size, `target_language`, `language_source`,
`font_rules`, `capability_scope`, `resources_yaml.raw` (the declared tools),
`ocr_languages_available`, `task_pairs`, `task_deletes`.

## Step 2 — lock the ledger and write the precision prompt

```bash
python3 "$SKILL/scripts/ledger.py" build --input /input --work /app/work \
  --terms /input/terms.json --language bilingual --style auto --plan-only
# or --pair "MAPs=>MMPs" / --rewrite "OLD=>NEW" / --delete "p < 0.05" / --auto-task
python3 "$SKILL/scripts/ledger.py" prompt --plan /app/work/edit_plan.json \
  --out /app/work/image_edit_prompt.txt --mode final
```

`build` locates labels with OCR (default English pass; add `--ocr-lang chi_sim+eng`
for a Chinese-source figure), splits merged rows, and locks `edit_plan.json`
(old → new, box, language, bilingual line stack). `prompt --mode final` turns the
locked plan into a numbered, box-precise instruction for the image model.
`--plan-only` lets you inspect / hand-fix boxes before rendering.

## Step 3 — call the declared image-edit / generation model (PRIMARY)

Use the tool named in `resources_yaml.raw` with `/input/original.png` and
`/app/work/image_edit_prompt.txt`. Save the returned same-size PNG to
`/app/work/figure.png`. Do not skip this step when a model is declared.

## Step 4 — independently audit the model figure

```bash
python3 "$SKILL/scripts/ledger.py" model-check --plan /app/work/edit_plan.json
```

`model-check` audits `/app/work/figure.png` against the original: canvas size,
changed pixels outside the target boxes (must be 0), per-label OCR read-back and
language version. If a VLM / vision tool is declared, also inspect the figure and
per-label crops against the plan.

- **Pass** (`all_verified=true`): go to Step 5.
- **Fail** (wrong / missing label, or moved graphics): repair with the
  deterministic ledger, which re-typesets the exact approved Unicode from the
  original (or from a model clean plate for complex backgrounds):

```bash
# optional clean plate for complex backgrounds:
python3 "$SKILL/scripts/ledger.py" prompt --plan /app/work/edit_plan.json \
  --out /app/work/clean_prompt.txt --mode clean
#   call the model with clean_prompt -> /app/work/model_plate.png
python3 "$SKILL/scripts/ledger.py" apply --plan /app/work/edit_plan.json \
  --base /app/work/model_plate.png     # omit --base to rebuild from the original
python3 "$SKILL/scripts/ledger.py" verify --plan /app/work/edit_plan.json
```

The ledger never deletes qualifiers, never re-translates, and keeps bilingual
line order / secondary scale from `font_rules`. Minimum font size and slot
overflow are recorded as advisories, not hard failures.

## Step 5 — deliver

```bash
python3 "$SKILL/scripts/ledger.py" finish --case /input/case.json \
  --work /app/work --output /app/output
```

Confirm `figure.png`, `labels_check.json`, `result.json` exist; `result.json` has
`case_id` + every `output_contract` key; `status` reflects the audit honestly.

## Guarantees

1. Exact approved copy, code point by code point; no qualifier deletion.
2. Atomic, box-precise edits; a whole-string rewrite/delete prefers a full-label
   hit and will not collateral-edit a shorter look-alike node; if only partial
   hits exist it falls back to the lenient locate so nothing is silently dropped.
3. Glossary is the only translation authority (zh / bilingual targets only).
4. Explicit language version; bilingual = ordered two-line stack with per-line
   font and secondary scale.
5. Non-target graphics / colors / canvas preserved; audited against the original.
6. Model output is accepted only after an independent audit; otherwise repaired
   deterministically. No fabricated success.

## Limits

Complex photo / heat-map backgrounds may need a clean plate or manual boxes;
rotated / vertical / heavily overlapped text may need manual boxes; missing
requested fonts fall back to the closest glyph-complete face (recorded). OCR is
advisory for Greek / sub-superscripts. No scientific data or unprovided
translation is invented.
