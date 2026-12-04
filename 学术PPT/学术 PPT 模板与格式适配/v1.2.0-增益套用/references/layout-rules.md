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

## Brief

When the case and task give minutes and a page count, each slide keeps at most `max(2, min(6, round(minutes / pages * 2)))` body lines. A lay audience (科普, 非专业, public) lowers the cap by one with a floor of 2; an expert audience (组会, 同行, expert) keeps it. Lines past the cap move to that page's notes unchanged, never deleted or rewritten. With no minutes and no audience there is no cap and the output matches the previous version. The measured `brief` — `audience`, `minutes`, `slide_count_requested`, `lines_per_slide_cap` — is written to `slides.json` and `result.json`; fields that cannot be read are `null` and noted in `limits`.

## Missing placeholder

If a layout has no body placeholder, one fallback text box is added on that slide only. Its Latin face and East Asian face are the theme minor fonts (major fonts if minor is absent). Its color is the theme pair among dk1/lt1, dk2/lt1, lt1/dk1, and dk1/lt2 with the higher contrast. The theme part is not modified.

## Figures

Pictures use the placeholder rectangle and a contain fit: the image aspect ratio is preserved and centered. The picture lock is `noChangeAspect`. Two images in one box are split side by side, each contained. Charts are copied with their original aspect and placed in the same kind of box. Native tables (`a:tbl`) are transplanted whole, keeping their rows, columns, and cell numbers. A missing file, an incomplete chart part, or an SVG is cited in `limits` and is not redrawn.

## Batch

The same rules run on every slide, including slides after the third. Slide titles that share a layout are snapped to that layout's title-placeholder y when they differ by more than 20000 EMU; only the slide shape's `a:off` is edited, never the layout, master, or theme. A title that would land outside the page is left in place and recorded. No drift records `title_align: []`. `change_log.json` carries `spacing_steps` (shape, from-factor, to-factor) beside `font_steps`. `render_report.json` adds `pages[]` with `slide_index`, the share of slide-visible words found in that PDF page's text, at most 8 missing words, and whether the PNG exists. Slide count follows `case.json` and `task.md`. Extra claims merge into the last kept slide. A missing page is an explicit gap slide that says the material has no further sentence.
