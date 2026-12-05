# Layout rules

`scripts/adapt_deck.py` is the implementation. This note is the contract a reviewer can check without reading the whole script.

## Inheritance

The output deck is a copy of the template package. After filling slides, these parts must be byte-identical to the template:

- every `ppt/theme/*.xml`
- every `ppt/slideMasters/slideMaster*.xml`
- every `ppt/slideLayouts/slideLayout*.xml`
- `p:sldSz` on `ppt/presentation.xml`

`template_report.json` records `inherited`. Each shown slide's layout relationship must point at one of those layout parts. Sample slides are removed from `p:sldIdLst`; their layout parts stay.

## Text

Placeholder text is replaced inside the existing paragraph, so the template's bullet and font settings stay. Font size changes only when the measured box cannot hold the lines.

Line spacing is tightened before the font shrinks: the box is tried at the shape's own size with a line-height factor of 1.35, then 1.20, then 1.05. The chosen factor is written to the paragraph as `a:lnSpc` (a `spcPct` value). Only when all three spacings still do not fit does the font ladder run at 90%, then 80% of the shape's own size, back at 1.35 spacing. A title stops at 20pt (sz 2000). Body text stops at 14pt (sz 1400). Lines that still do not fit are removed from the slide and appended to the speaker notes. The first line of a shape is kept even when the box is shorter than one line, and that case is recorded as unresolved overflow. A shape that already fits keeps its original size and spacing.

Footer, date, and slide-number placeholders are not edited.

## Brief (record-only since v1.3.0)

The measured `brief` — `audience` (lay/expert/null), `minutes`, `slide_count_requested` — is written to `slides.json`, `result.json`, and `inventory.json`. It is a **design reference for the plan author, never a line cap**. The former `cap_page_lines` rule (`max(2, min(6, round(minutes / pages * 2)))`, lay −1) was deleted in v1.3.0: it moved lines that physically fit into notes and emptied pages. Only the physical overflow ladder above moves lines, and only when the measured box cannot hold them. Fields that cannot be read are `null`.

## Content compilation (v1.3.0)

`prepare` extracts every material (all PDF pages; scanned PDFs via full-page OCR under a 120 s budget, coverage recorded), writes `work/source_text.md`, `work/inventory.json`, `work/corpus.txt`, and lands the complete autopilot fallback deck early. The Agent writes `work/slide_plan.json`; `compile` validates it against `schemas/slide_plan.schema.json` plus seven guards:

1. `case_id` and language match the case.
2. Page count satisfies `bounds` (exact/max/min).
3. Role coverage: `title` and `close` required (error); question/method/result/limit missing → warning.
4. Every number token in titles/lines exists verbatim in the material corpus (`number_not_in_source`).
5. Every evidence `{quote,path,locator}` resolves to an inventory sentence by quote substring match (`evidence_unresolved`); non-title pages need ≥1 evidence (`evidence_missing`).
6. Each line's numbers appear in that page's evidence quotes (`number_not_grounded`).
7. `figure_refs` ⊆ registry ids; referenced figures are placed or recorded missing; placements only come from references (`figure_mismatch`).

Any error → `check_report.json` lists them, the fallback deck/result are untouched, exit code 2. All pass → the plan maps to engine plans (role/title/lines/notes/evidence/images/charts/tables), `apply_template` compiles byte-faithfully, and `result.json` carries `content_mode="model-plan"`, `plan_validation={passed,iterations,checks}`, and the `figure_registry` summary. `finalize` re-stamps honest status: `model-plan` only while the compiled deck stands, `autopilot-fallback` when a plan was attempted but the fallback deck is final.

## Figure registry

`inventory.figures` numbers every figure/table once, in material appearance order: 图1..图N (en Fig1..FigN). Text citations first (matched to image files by their filename number), then uncited material image files, then the starting deck's media/charts/tables (`path` like `draft.pptx#slide2`). `compile` resolves each `figure_refs` id to a placement (image contain-fit, chart/table transplant) or records the missing file; `check_report.json` carries `figure_registry={count,ids,referenced,placed,missing}`. This is the fix for 「图号与正文引用错位」: citations and placements share one registry.

## Missing placeholder

If a layout has no body placeholder, one fallback text box is added on that slide only. Its Latin face and East Asian face are the theme minor fonts (major fonts if minor is absent). Its color is the theme pair among dk1/lt1, dk2/lt1, lt1/dk1, and dk1/lt2 with the higher contrast. The theme part is not modified.

## Figures

Pictures use the placeholder rectangle and a contain fit: the image aspect ratio is preserved and centered. The picture lock is `noChangeAspect`. Two images in one box are split side by side, each contained. Charts are copied with their original aspect and placed in the same kind of box. Native tables (`a:tbl`) are transplanted whole, keeping their rows, columns, and cell numbers. A missing file, an incomplete chart part, or an SVG is cited in `limits` and is not redrawn.

## Batch

The same rules run on every slide, including slides after the third. Slide titles that share a layout are snapped to that layout's title-placeholder y when they differ by more than 20000 EMU; only the slide shape's `a:off` is edited, never the layout, master, or theme. A title that would land outside the page is left in place and recorded. No drift records `title_align: []`. `change_log.json` carries `spacing_steps` (shape, from-factor, to-factor) beside `font_steps`. `render_report.json` adds `pages[]` with `slide_index`, the share of slide-visible words found in that PDF page's text, at most 8 missing words, and whether the PNG exists. Slide count follows `case.json` and `task.md`. In autopilot mode extra claims merge into the last kept slide and a missing page becomes an explicit gap slide that says the material has no further sentence; in model-plan mode the page count is validated against the bounds instead (rejection, not silent merging).
