---
name: label-render-preserve
description: >
  Typeset already-approved labels on an existing scientific raster figure and
  prove that non-target graphics were preserved. Handles long titles with
  balanced two-line wrapping, Chinese/English/bilingual label stacks, measured
  minimum font sizes, slot constraints, and clean deletion of threshold
  annotations. Accepts an approved label map (or an OCR skeleton for manual
  completion), optionally composites a clean plate from an image-editing model
  only inside target regions, then audits protected graphics, pixels outside
  edit regions, overlap, residual old ink and language. Use when the text is
  confirmed and the challenge is downstream rendering or preservation. Do NOT
  use it to decide translations, choose scientific claims, or redraw a figure.
---

# Label render and preserve

This direction is about **how the approved label is rendered**. The upstream
agent has already decided the exact copy. This Skill measures the actual
fonts, lays the copy into declared slots, reconstructs the old text background,
draws the approved Unicode, and audits the untouched pixels. It does not read
`terms.json` to invent a translation and it does not rewrite scientific prose.

The Skill is installed at `/skills/weekly-skill`; the submission landing path is
`/app/submission/SKILL.md`. `$SKILL` means that directory, falling back to the
directory of this file.

## Run contract

- Input at `/input`: `original.png`, `task.md`, `case.json`,
  `capability_scope.json`, `font_rules.json`, optional `terms.json` and
  `environment/resources.yaml`.
- Work in `/app/work`. Deliver in `/app/output` the paths declared by
  `case.json` `output_contract` (normally `figure.png` and `labels_check.json`)
  plus `result.json`.
- `result.json` includes `case_id` and every `output_contract` key. `status` is
  `success` only when the audit passed; otherwise it is `partial` with honest
  reasons.
- No credentials, runtime images or traces may be placed in the bundle.

## 1. Author the approved label map (the only semantic input)

`task.md` and `terms.json` are read by the calling agent, not by this Skill's
terminology logic. Copy the approved text literally into
`/app/work/labels_map.json`. The map may also carry paths, `case_id`, language,
font rules, protect boxes and slots:

```json
{
  "source": "/input/original.png",
  "output": "/app/work/figure.png",
  "check": "/app/work/labels_check.json",
  "case_id": "case-id",
  "target_language": "zh",
  "style": "sans",
  "font_rules": {"min_font_size": 16, "cjk_font": "Noto Sans CJK SC"},
  "protect": [[x0, y0, x1, y1]],
  "labels": [
    {
      "old": "MAPs", "new": "MMPs", "mode": "token", "lang": "en",
      "box": [x0, y0, x1, y1]
    },
    {
      "old": "Old title", "new": "Mechanism of ...: a long approved title",
      "mode": "rewrite", "target_lines": 2, "max_lines": 2,
      "slot": [x0, y0, x1, y1], "lang": "en"
    },
    {
      "old": "Data Input", "mode": "rewrite", "lang": "bilingual",
      "lines": [
        {"text": "数据输入", "scale": 1.0},
        {"text": "Data Input", "scale": 0.86}
      ]
    },
    {
      "old": "p < 0.05", "action": "delete", "lang": "en"
    }
  ]
}
```

- `mode: token` edits only the matched token and never wraps it.
- `mode: rewrite` (default when old contains a space or is long) replaces the
  whole matched phrase. Give `target_lines: 2` for a title that must become two
  lines even if the approved text technically fits on one; give `lines` or
  `zh`/`en` for a bilingual stack; give `slot` to bound the new text.
- `box` is the old-text removal box. If omitted, OCR locates the phrase using
  `old`. If OCR cannot locate it, `resolve` records the item in `unmatched` and
  leaves a placeholder with `box: null`; copy a box from `skeleton` into the
  map and re-run.
- `protect` lists non-target regions (arrows, icons, legend, panel borders) that
  must remain byte-identical. A protected region must not overlap the old text
  you intend to erase. `slot` should contain the new label but exclude protected
  objects and neighbouring labels.

## 2. Skeleton (optional, for coordinates)

```bash
python3 "$SKILL/scripts/layout.py" skeleton /input/original.png \
  --plan /app/work/skeleton_plan.json --case /input/case.json \
  --font-rules /input/font_rules.json --language preserve
```

The skeleton lists OCR label candidates with IDs, boxes and confidences. Use it
to fill the map, especially when OCR misreads a formula or a Greek letter. It is
a locating aid, not an approved-text source.

## 3. Locate and render

```bash
python3 "$SKILL/scripts/layout.py" resolve --map /app/work/labels_map.json \
  --plan /app/work/plan.json

python3 "$SKILL/scripts/layout.py" render --plan /app/work/plan.json
```

`resolve` attaches the confirmed strings to OCR boxes. `render` erases only the
old text's colour-axis ink, reconstructs the local background, wraps at semantic
breaks, measures the real Latin and CJK fonts, enforces the minimum size and the
slot, then draws the approved Unicode. A token is never wrapped; a title uses
`target_lines`; a bilingual stack uses the declared order and line scales.

### Using an image-editing / generation model

This Skill does not let a generative model write the label text into the final
figure. A model is used only to prepare background, if the platform provides one:

1. Ask it for a clean plate with the old target text removed and all other
   graphics unchanged (or a whole edited candidate).
2. Put the candidate in `/app/work/candidate.png`.
3. Run masked composition; only edit boxes are taken from the candidate and
   protected regions are restored from the original:

```bash
python3 "$SKILL/scripts/layout.py" compose --plan /app/work/plan.json \
  --candidate /app/work/candidate.png --out /app/work/base.png --mode masked
python3 "$SKILL/scripts/layout.py" render --plan /app/work/plan.json \
  --base /app/work/base.png
```

Model-rendered text is not trusted. The Skill typesets the approved copy itself,
so 中文/English wording, symbols and language version cannot drift. If no image
model exists, local background reconstruction is used and recorded in
`labels_check.json`.

## 4. Audit before publishing

```bash
python3 "$SKILL/scripts/layout.py" audit --plan /app/work/plan.json \
  --out /app/work/audit_report.json
python3 "$SKILL/scripts/layout.py" finish --case /input/case.json \
  --plan /app/work/plan.json --output /app/output
```

The audit must show:

- `size_unchanged: true`;
- `changed_pixels_outside_edits: 0`;
- every protected box has `0` changed pixels;
- every label `fit: true` (its ink box is inside the slot);
- no label box intersects a protected box or another new label;
- `residual_old_ink_ratio` is small (0 for clean deletion);
- glyph coverage true, primary size at or above the rule minimum, language
  version correct.

If `fit` is false, increase `slot`, reduce `max_lines` by using a better line
break, set `target_lines`, or lower `min_scale` (never below the case minimum).
If a protected box changed, find the overlapping edit; do not delete the arrow
or icon. If `residual_old_ink_ratio` is high, the old text was not erased
cleanly; enlarge the old-text box or supply a clean plate. Stop and report
`partial` rather than silently clipping text.

## 5. Output semantics

`labels_check.json` records, per label: old text, approved lines with their
font runs and glyph coverage, slot, actual ink box, size, language, fit,
protected/label overlap, OCR advisory readback, residual old ink and `verified`.
It also records the pixel audit, kept labels, unmatched requests and problems.
`result.json` contains `case_id`, contract fields, status, target language and
`all_verified`.

A label with `text: null` in a hand-edited skeleton plan is intentionally kept
and appears under `kept`; it is not a failure only when its reason is
`text_null_kept`. Any unresolved map entry, missing contract file or failed
audit makes the result `partial`.

## Honest limits

- This Skill does not decide terminology, translate, or choose scientific
  claims. The map must be supplied.
- OCR skeleton is a locating aid. Rotated, vertical, overlapping or highly
  decorative labels may need manual boxes.
- Local background reconstruction can continue a line crossing the old text, but
  a complex photo/heat-map/gradient may need a model-prepared clean plate or
  manual patch. The audit will still check protected pixels.
- The requested font might be absent; the closest glyph-complete font is used
  and its file is recorded rather than drawing tofu.
- Glyph coverage is proven with fontTools when present; OCR readback is
  advisory, especially for Greek letters and sub/superscripts.
- Balance and line breaks are chosen by width. A very tight slot may require a
  smaller permitted size instead of the ideal balance.
