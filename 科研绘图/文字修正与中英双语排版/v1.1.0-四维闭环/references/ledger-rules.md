# Ledger rules and verification contract (v1.1.0)

## 1. Language version priority

The target language is not inferred from the language of `task.md`. Use the
first source that states it:

1. `capability_scope.json` (`target_language`, `output_language`,
   `language_version`, `language`)
2. `case.json` fields of the same names
3. an explicit sentence in `task.md`:
   - bilingual: “中英双语”, “双语”, “bilingual”, “both Chinese and English”
   - Chinese: “转为中文”, “中文版”, “翻译成中文”, “translate to Chinese”
   - English: “保持英文”, “英文版”, “不要翻译”, “keep English”
4. default: preserve the language already in the figure

A Chinese prompt asking for `MAPs → MMPs` keeps the figure English. This is a
required failure mode to prevent, not a stylistic preference.

- `zh` / `bilingual` use `terms.json` as the en→zh authority.
- `en` / `preserve` do not translate merely because terms are present.
- Bilingual lines are explicit: order comes from `bilingual_order`
  (`zh_then_en` or `en_then_zh`); secondary scale from
  `bilingual_secondary_scale` (default 0.86); each line chooses a font covering
  its script.

## 2. Approved text and symbol fidelity

- Copy the exact replacement from the task or glossary, including case, digits,
  true minus `−`, Greek letters `α β γ μ`, inequalities `≤ ≥ ±`, subscripts and
  superscripts (`CO₂`, `R²`, `10⁻⁶`) and unit spacing.
- Never delete a scientific qualifier. Wrap at phrase boundaries or shrink to
  the allowed floor. `font_rules.min_font_size` is the floor; a label that cannot
  fit is recorded as overflow rather than silently shortened.
- `--pair` changes the matched token inside an atomic label. `--rewrite` replaces
  one label whose OCR coverage is at least 85% of the requested old string;
  `--delete` removes one phrase with the same coverage rule. This prevents a
  shorter similar node (`Feature Extraction`) from being rewritten by a longer
  title (`Feature Extraction Pipeline`).
- Look-alike words that were not requested stay untouched and are listed under
  `untouched_labels`. Formula-only or number-only labels without a glossary
  entry stay as they are and are listed with reason `formula_or_number`.

## 3. Glossary extraction

`terms.json` is accepted in several shapes: a list of `{en, zh}` objects, a
mapping of English keys to Chinese values, nested `glossary` objects, or arrays
of `[en, zh]` pairs. `keep_english` lists are preserved. Longest terms are
applied first with word boundaries. Multi-word terms tolerate OCR misreads by
normalised fuzzy matching. A phrase with no glossary term is never replaced by
an invented translation; it is listed under `needs_confirmation`.

For bilingual output, the English line is reconstructed in original order with
the approved English term spellings; it is not a concatenation of terms in
glossary order.

## 4. Scenario commands

```bash
# token correction in an English figure (Chinese prompt does not translate it)
ledger.py build --input /input --work /app/work --pair "MAPs=>MMPs" --language en

# confirmed glossary, Chinese or bilingual
ledger.py build --input /input --work /app/work --terms /input/terms.json --language zh
ledger.py build --input /input --work /app/work --terms /input/terms.json --language bilingual

# formulas, units, long labels
ledger.py build --input /input --work /app/work \
  --rewrite "β-SMA=>α-SMA" --rewrite "R2 >= 0.95=>R² ≥ 0.95" --language en

# longer title and a threshold deletion
ledger.py build --input /input --work /app/work \
  --rewrite "OLD TITLE=>Mechanism of Matrix Metalloproteinases (MMPs) in Rheumatoid Arthritis" \
  --delete "p < 0.05" --language en

# explicit bilingual title (actual newline or \n)
ledger.py build --input /input --work /app/work \
  --rewrite $'OLD=>中文主行\nEnglish subline' --language bilingual
```

`--auto-task` only extracts explicit quoted/table/arrow patterns and deletions;
it is a prefill, not a semantic parser. Review `/app/work/edit_plan.json` before
applying if the case is unusual. `--plan-only` writes the plan without applying.

## 5. OCR, atomic labels and manual fallback

`build` runs tesseract at native and 2x scale, multiple PSM modes and
overlapping tiles. With `--ocr-lang auto` (default) and installed `chi_sim`, it
also runs `chi_sim+eng`: Chinese lines are kept, pure-Latin lines from the CJK
pass are discarded when they overlap the English pass. OCR is then split into
**atomic label segments** at large horizontal gaps, trimming borders/arrows.
All token/rewrite/delete matching runs on those atomic segments, not on a merged
flow-chart row.

If a target is still not found:

1. inspect `/app/work/ocr_lines.json` (box, text, confidence, words);
2. add an edit object to `/app/work/edit_plan.json` with the exact `box`;
3. run `apply` then `verify` then `finish`.

If tesseract is unavailable, write the plan manually. Required edit fields:
`id`, `action` (`replace` or `delete`), `original_text`, `text`, `box`,
`mode` (`token`, `rewrite`, `translate` or `delete`) and optional `style`,
`align`, `max_width`, `wrap`, `lines`, `language`, `target_lines`.
`fonts`, per-line `font`/`size_px`/`scale`, and `min_font_size_ok` are written
by `apply`.

## 6. Rendering, font rules and long titles

- `min_font_size` from `font_rules` is a hard floor; `min_font_size_ok` is
  recorded per item. `line_spacing` is read when it is a multiplier between
  0.8 and 2.5 (default 1.22).
- Explicit bilingual `lines` use per-line fonts and scales. The first line is
  the primary line; subsequent lines use the declared secondary scale.
- A rewrite whose new text is at least 1.35× the old length and at least 16
  characters is treated as a long title and targeted to two balanced lines.
  Chinese breaks prefer punctuation boundaries (colon, comma, etc.) over a
  mid-word character break.
- Token edits never wrap; their size is capped at the old ink height so they do
  not grow into neighbouring labels.

## 7. Optional image-model clean plate

When `environment/resources.yaml` declares an image-edit/image-generation tool:

1. `prompt --mode clean` writes `/app/work/image_edit_prompt.txt` listing old
   and new strings, target boxes, language and preservation rules.
2. Call the declared tool with `/input/original.png` and that prompt; save a
   same-size PNG clean plate as `/app/work/model_plate.png`.
3. `apply --base /app/work/model_plate.png` erases the old text ink using the
   plate's background and re-typesets the exact approved Unicode text.
4. `verify` compares the final figure with the original and reports
   `changed_pixels_outside_edits`. A plate that moved nodes, arrows or colours
   outside the target boxes must be rejected; use the deterministic path.

The model is optional and never the text authority. If a VLM/vision tool is
declared, use it to inspect the final figure and per-label crops; do not accept
a model-rendered final figure without an independent check.

## 8. Verification semantics

`verify` compares the output with the original and adds:

- `size_unchanged`;
- `changed_pixels_outside_edits` (must be 0);
- `pixel_audit` (same fields, top-level for quick reading);
- per item: literal rendered text, new-ink presence, glyph coverage, language
  check, minimum font size, OCR advisory readback/similarity, `verified` and
  `verification_method`.

`all_verified` is true only when the canvas is unchanged in size, no changed
pixels fall outside the allowed edit/new-text areas, every requested edit was
located, no requested translation is missing, every item passed and each item
meets the minimum font size. Deletions pass when the old ink was replaced by
reconstructed background.

OCR is advisory because tesseract commonly reads `η` as `n`, `θ` as `0/8`,
`β` as `B`, and loses sub/superscripts. The authoritative claim for the
deterministic path is the literal Unicode render plus glyph coverage, new ink,
language and pixel audit. For a model clean plate, the text is still rendered
by the deterministic path.

## 9. Output contract

The platform normally requires:

```json
{
  "figure": "figure.png",
  "labels_check": "labels_check.json"
}
```

`finish` copies the figure and check into `/app/output`, resolves every
`output_contract` key, and writes `result.json` with `case_id` and those keys.
Additional contract fields with a declared value are preserved. A path field
whose file is missing makes the run `partial`; a non-path field with no measured
value is left `null` and recorded in `missing`.

## 10. Honest limits

- No picture understanding beyond OCR/geometry in the deterministic path: the
  model clean plate is optional and is audited against the original.
- Chinese→English glossary translation is not the primary direction; the
  implemented glossary authority is English→Chinese and English-source
  bilingual. Chinese source figures are OCR-readable and their labels can be
  edited/deleted without translation.
- Background reconstruction is local strip interpolation plus colour-axis text
  erasure. It preserves crossing lines of a different colour, but a complex
  photo, gradient or same-colour crossing may need a clean plate or manual patch.
- Rotated/vertical text and heavily overlapped labels may require manual boxes.
- Fonts are taken from installed resources; a missing requested family falls
  back to the closest glyph-complete face and is recorded.
