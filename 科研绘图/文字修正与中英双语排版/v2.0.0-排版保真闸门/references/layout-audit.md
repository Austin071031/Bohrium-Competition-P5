# Render and preservation contract

## 1. What this direction owns

The renderer owns geometry, backgrounds, fonts, line wrapping, bilingual
stacks, deletion and pixel audit. It does **not** own terminology. The map
(`labels_map.json`) is the approved-text boundary: every string in `new`,
`lines`, `zh` or `en` is copied from `task.md` / `terms.json` by the caller.

## 2. Map fields

Top level: `source`, `output`, `check`, `case_id`, `target_language`, `style`,
`min_font_size`, `font_rules`, `protect`, `labels`, optional `ocr_lang`.

Per label:

| Field | Meaning |
| --- | --- |
| `old` | old phrase used for OCR location; may be omitted if `box` is given |
| `box` | old-text removal box in source pixels, half-open |
| `mode` | `token` (no wrap) or `rewrite` (whole phrase); default inferred |
| `new` / `text` | approved replacement, copied literally |
| `lines` | explicit lines, each `{"text": "...", "scale": 1.0}` |
| `zh` / `en` | approved pair; order follows `font_rules.bilingual_order` |
| `slot` | allowed box for the new ink; optional, auto-derived from free background |
| `max_lines` | maximum wrapped lines (default 2 for rewrites) |
| `target_lines` | force exactly two/three balanced lines (e.g. a long title) |
| `min_scale` | shrink floor as a fraction of the fitted size (default 0.80) |
| `align` | `left`, `center` (default) or `right`, relative to the old ink |
| `lang` | per-label `en`, `zh`, `bilingual` or `custom` |
| `no_break` | phrases that must stay on one line (`p < 0.05`, `10 μm`) |
| `background` | `{"kind":"solid"}` or `{"kind":"patch","path":...,"context_box":[...]}` |
| `protect` (top level) | boxes that must remain byte-identical |

The old-text boxes should tightly contain the old glyphs, not an entire rounded
rectangle border. The `slot` may be the interior of the shape; this lets a
longer replacement extend into empty background while the audit stops it from
covering protected arrows or nearby labels.

## 3. Fitting rules

1. The initial size is measured from the old ink height and the approved text,
   using the real fonts for Latin and CJK runs.
2. If the approved text is wider than the slot, wrap at spaces, CJK boundaries
   or after punctuation, but never inside `no_break` phrases. Prefer balanced
   lines. `target_lines` forces a title into the requested line count.
3. Shrink uniformly only when the wrapped block still exceeds the slot and only
   down to `max(min_font_size, initial_size * min_scale)`. Never delete a word,
   unit, qualifier or symbol to make it fit. If it still cannot fit, render and
   report `fit: false`; the audit and final status are `partial`.
4. Place the block by centring on the old ink (or the declared alignment), then
   shift it into the slot if it merely grazes the border. Shifting does not
   change the text or the font size.
5. Mixed Chinese/Latin strings use separate faces per run and are measured as a
   single line. The actual font files and indices are recorded.

## 4. Bilingual and long-title rules

- A bilingual stack keeps the order in `font_rules.bilingual_order` (default
  `zh_then_en`). The secondary line is 0.86 of the primary size by default; the
  primary line keeps the fitted size. Do not drop the English or Chinese line to
  save space.
- A long title uses `target_lines: 2` (or `lines`) and keeps every qualifier.
  A title may use a significant part of the canvas but must stay inside its
  slot and outside protected graphics.
- A formula, unit or number that is not translated must be copied verbatim and
  may be marked `no_break` so it is not split across lines.

## 5. Background reconstruction

`render` estimates the local background from strips above/below/left/right and
continues a line of a different colour that enters from both sides. It erases
only pixels on the old-background-to-old-text-colour axis, so a differently
coloured arrow or grid line crossing behind the text survives. If a clean plate
is available, `--base` or `compose` provides it; the renderer uses that plate's
pixels inside the edit boxes, and the protected boxes are still restored from
the original.

`compose --mode masked` copies the candidate image only inside each label's
`roi` (or `box`) and then restores every `protect` box from the original.
`--mode full` starts from the candidate but still restores protected boxes, so
it is only appropriate when the candidate is known to be globally aligned. The
audit will reject any change outside the declared edit regions.

## 6. Audit gates

`audit` adds a `checks` object and rewrites `labels_check.json`:

| Gate | Pass condition |
| --- | --- |
| `size_unchanged` | output and original have the same dimensions |
| `changed_pixels_outside_edits` | 0 (edit boxes plus new ink boxes are allowed) |
| `protected_changed_pixels` | 0 for every protect box |
| `fit` | new ink box is inside the declared/auto slot |
| `protect_overlap` | no intersection with any protect box |
| `label_overlap` | no overlap with another new label's ink box |
| `glyph_coverage` | every run has all Unicode glyphs in its selected font |
| `min_font_size_ok` | primary size is at or above the rule minimum |
| `language_ok` | per-label / target language matches the actual text |
| `residual_old_ink_ratio` | low (0 for a clean deletion) |
| `verified` | all of the above and new ink present |

The OCR read-back is advisory and may misread Greek, sub/superscripts and
single CJK characters. `label_overlap` compares the actual ink rectangles, not
the original object boxes.

`all_verified` additionally requires no `problems`, no `unmatched` entries, and
either no kept labels or only intentionally kept labels (`text: null`,
reason `text_null_kept`).

## 7. Output contract

`finish` copies `figure.png` and `labels_check.json` to `/app/output`, resolves
every `output_contract` key, and writes `result.json` with `case_id`. A missing
path field makes the result `partial`; a path-type field is copied only when a
real file exists. Extra contract fields with a declared value are preserved.

## 8. Limits

- No terminology decisions, no free translation, no scientific inference.
- OCR skeleton may miss rotated/vertical/decorative labels; supply boxes.
- Local background interpolation is not a generative inpainter; strong textures
  need a clean plate. Model text is never used as final text.
- Fonts are whatever the runtime has. The exact files are recorded.
- A slot that is too tight cannot be solved by deleting words; the allowed
  response is a smaller font within the case floor or a reported `partial`.
