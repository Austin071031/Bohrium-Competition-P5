# Ledger rules and verification contract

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

## 2. Approved text and symbol fidelity

- Copy the exact replacement from the task or glossary, including case, digits,
  true minus `−`, Greek letters `α β γ μ`, inequalities `≤ ≥ ±`, subscripts and
  superscripts (`CO₂`, `R²`, `10⁻⁶`) and unit spacing.
- Preserve scientific qualifiers. If a label does not fit, wrap at phrase
  boundaries or shrink to the allowed floor; never delete a qualifier.
- A token edit (`--pair`) changes only the matched token; do not turn it into a
  whole-line rewrite. A whole-string rewrite (`--rewrite`) replaces the matched
  phrase. A deletion (`--delete`) removes only that phrase.
- Look-alike words that were not requested stay untouched and are listed under
  `untouched_labels`.
- Formula-only or number-only labels without a glossary entry stay as they are
  and are listed with reason `formula_or_number`.

## 3. Glossary extraction

`terms.json` is accepted in several shapes: a list of `{en, zh}` objects, a
mapping of English keys to Chinese values, nested `glossary` objects, or arrays
of `[en, zh]` pairs. `keep_english` lists are preserved. Longest terms are
applied first with word boundaries. Multi-word terms tolerate OCR misreads by
normalised fuzzy matching. A phrase with no glossary term is never replaced by
an invented translation; it is listed under `needs_confirmation`.

## 4. Scenario commands

```bash
# token correction in an English figure (Chinese prompt does not translate it)
ledger.py build --input /input --work /app/work --pair "MAPs=>MMPs" --language en

# confirmed glossary
ledger.py build --input /input --work /app/work --terms /input/terms.json --language zh
ledger.py build --input /input --work /app/work --terms /input/terms.json --language bilingual

# formulas, units, long labels
ledger.py build --input /input --work /app/work \
  --rewrite "β-SMA=>α-SMA" --rewrite "R2 >= 0.95=>R² ≥ 0.95" --language en

# longer title and a threshold deletion
ledger.py build --input /input --work /app/work \
  --rewrite "OLD TITLE=>Mechanism of Matrix Metalloproteinases (MMPs) in Rheumatoid Arthritis" \
  --delete "p < 0.05" --language en
```

`--auto-task` only extracts explicit quoted/table/arrow patterns and deletions;
it is a prefill, not a semantic parser. Review `/app/work/edit_plan.json` before
applying if the case is unusual.

## 5. OCR and manual fallback

`build` runs tesseract at native and 2x scale, multiple PSM modes and
overlapping tiles, then splits merged flow-chart rows at large gaps and drops
borders/arrows from label ends. If a target is still not found:

1. inspect `/app/work/ocr_lines.json` (box, text, confidence, words);
2. add an edit object to `/app/work/edit_plan.json` with the exact `box`;
3. run `apply` then `verify` then `finish`.

If tesseract is unavailable, write the plan manually. Required edit fields:
`id`, `action` (`replace` or `delete`), `original_text`, `text`, `box`,
`mode` (`token`, `rewrite`, `translate` or `delete`) and optional `style`,
`align`, `max_width`, `wrap`, `lines`, `language`. The renderer uses
`mode`/`wrap` to decide whether a token may wrap (it may not).

## 6. Verification semantics

`verify` compares the output with the original and adds:

- `size_unchanged`;
- `changed_pixels_outside_edits` (must be 0);
- per item: literal rendered text, new-ink presence, glyph coverage, language
  check, OCR advisory readback and similarity, and `verified`.

`all_verified` is true only when the canvas is unchanged in size, no changed
pixels fall outside the allowed edit/new-text areas, every requested edit was
located, no requested translation is missing, and every item passed. Deletions
pass when the old ink was replaced by reconstructed background.

OCR is advisory because tesseract commonly reads `η` as `n`, `θ` as `0/8`,
`β` as `B`, and loses sub/superscripts. The authoritative claim is the literal
Unicode render plus glyph coverage, new ink and the pixel audit.

## 7. Output contract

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

## 8. Honest limits

- No picture understanding beyond OCR/geometry: this direction does not choose
  a new layout, arrow direction or translation.
- Background reconstruction is local strip interpolation plus colour-axis text
  erasure. It preserves crossing lines of a different colour, but a complex
  photo, gradient or same-colour crossing may need a clean plate or manual
  patch.
- Rotated/vertical text and heavily overlapped labels may require manual boxes.
- Fonts are taken from installed resources; a missing requested family falls
  back to the closest glyph-complete face and is recorded.

## 9. Model-primary path (v1.2.0)

The task asks the Skill to guide the AI to call the image-edit / generation
model.  `inventory` surfaces `environment/resources.yaml`; `prompt --mode final`
writes a numbered, box-precise instruction; the agent calls the declared tool and
saves the same-size PNG to `/app/work/figure.png`; `model-check` audits it against
the original (canvas, changed pixels outside target boxes, per-label OCR and
language) with `edit_method=image_edit_model`.  Only an audited-pass model figure
is delivered.  On failure, `apply` (optionally `--base` a model clean plate from
`prompt --mode clean`) re-typesets the exact approved Unicode and `verify`
re-audits.  Minimum font size and slot overflow are advisories, never hard gates;
the verification gates are the parent's (new ink + glyph coverage + language +
pixel audit + no unmatched).
