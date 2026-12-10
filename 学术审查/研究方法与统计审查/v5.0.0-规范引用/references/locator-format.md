# Locator format

A locator names a file and a range inside it. It must resolve against
`/app/work/text/<doc>.lines.json`, which `prepare_case.py` writes.

## Grammar

```text
<doc>:L<start>
<doc>:L<start>-L<end>
<doc>:p<page>
<doc>:p<page>:L<start>-L<end>
<doc>:p<page>¶<para>
<doc>:Table <n>:r<row>:c<col>
<doc>:Table <n>:r<row>
<doc>:表 <n>:r<row>:c<col>
```

`<doc>` is the file name exactly as it appears in `/input` (`paper.pdf`,
`manuscript.md`). A locator without a doc prefix is accepted only when the case
has exactly one document.

## Choosing a range

- Use the smallest range that contains the quote **and** its evidence. If the
  defect is a conflict between a sentence and a table row, use the sentence as
  `locator` and the table row as `also_at`.
- One sentence is usually one line range. If a paragraph wraps, the range covers
  the wrapped lines; the quote is compared after whitespace folding, so a line
  break inside the quote is fine.
- For a table cell, use `Table 2:r3:c2`. For a whole row (a row-sum defect), use
  `Table 2:r3`. `c` counts every cell including the row label, starting at 1.
- For a figure caption, use the caption line's `L` range. There is no figure
  object in the extracted text, so never write `Figure 1` alone.

## Scanned documents

When `line_map` is false (no text layer), locators fall back to page level:
`paper.pdf:p7`. The gate then checks that the page exists and that the quote
appears somewhere on that page, and does not require a line number. Do not
invent line numbers for a scanned PDF.

## What the gate checks

1. The document exists in the work directory.
2. The line or page range is inside the document.
3. The row and column are inside the detected table.
4. The quote appears inside the resolved text after normalisation: NFKC,
   whitespace collapsed, soft hyphens and en/em dashes normalised, curly quotes
   straightened.

If a quote fails, the fix is to correct the locator, never to edit the quote.

## Examples

| Situation | Locator | also_at |
| --- | --- | --- |
| Abstract p value conflicts with the results sentence | `paper.md:L12` | `[{"locator": "paper.md:L39", "quote": "..."}]` |
| Table row total is wrong | `paper.md:Table 2:r5` | — |
| One cell contradicts the text | `paper.md:Table 1:r3:c4` | `[{"locator": "paper.md:L36", "quote": "..."}]` |
| Outcome definition is circular | `paper.md:L28-L29` | — |
| Scanned PDF page 7 | `paper.pdf:p7` | — |

## Anti-patterns

- `paper.md` alone: no range, nothing to verify.
- `paper.md:L10-L200`: a range so wide that any quote would match. The gate
  accepts it, but the reviewer cannot use it and completeness marks suffer.
- `Section 3.2` or `Methods`: section names are not locators. Convert them to the
  line range of the section heading.
- A locator pointing into `task.md` or `case.json`: those are not evidence about
  the manuscript.
