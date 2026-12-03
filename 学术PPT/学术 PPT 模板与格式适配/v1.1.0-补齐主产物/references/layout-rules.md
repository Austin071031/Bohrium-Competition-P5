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

The ladder is 100%, then 90%, then 80% of the shape's own size. A title stops at 20pt (sz 2000). Body text stops at 14pt (sz 1400). Lines that still do not fit are removed from the slide and appended to the speaker notes. The first line of a shape is kept even when the box is shorter than one line, and that case is recorded as unresolved overflow.

Footer, date, and slide-number placeholders are not edited.

## Missing placeholder

If a layout has no body placeholder, one fallback text box is added on that slide only. Its Latin face and East Asian face are the theme minor fonts (major fonts if minor is absent). Its color is the theme pair among dk1/lt1, dk2/lt1, lt1/dk1, and dk1/lt2 with the higher contrast. The theme part is not modified.

## Figures

Pictures use the placeholder rectangle and a contain fit: the image aspect ratio is preserved and centered. The picture lock is `noChangeAspect`. Two images in one box are split side by side, each contained. Charts are copied with their original aspect and placed in the same kind of box. Native tables (`a:tbl`) are transplanted whole, keeping their rows, columns, and cell numbers. A missing file, an incomplete chart part, or an SVG is cited in `limits` and is not redrawn.

## Batch

The same rules run on every slide, including slides after the third. Title vertical positions of slides that share a layout are compared; a difference above 20000 EMU is recorded. Slide count follows `case.json` and `task.md`. Extra claims merge into the last kept slide. A missing page is an explicit gap slide that says the material has no further sentence.
