# Locator syntax

A locator is a promise that a second person can open the same place. A section
name alone is not a locator.

## The four accepted forms

| Form | Example | Use |
| --- | --- | --- |
| Line interval | `paper.md:L182-L184` | text with a line map |
| Page, paragraph, line | `paper.pdf:p6¶3:L182-L184` | PDF with page and paragraph structure |
| Table cell | `paper.md:表2:r3:c2` or `paper.md:Table 2:r3:c2` | a specific cell; row and column are 1-based |
| Figure caption | `paper.md:图3:caption` or `paper.md:Figure 3:caption` | caption plus the next up to three caption lines |

`paper.pdf:p7` is the page-level fallback for a scanned PDF or OCR output. The
paragraph part is optional when the page has no stable paragraph map.

## Rejected forms

- `paper.pdf:§Discussion` — section only.
- `paper.pdf:p6` when a line map exists and the quote is one sentence; the
  interval must be narrow enough to verify.
- `paper.md:L182-L184` where line 184 does not exist.
- A table cell whose row or column is outside the parsed table.

## Parsing and comparison

1. Split the document name from the locator at the first colon that matches a
   known input file.
2. Resolve the locator to a text interval. For a table, resolve the cell; for a
   figure, resolve caption lines.
3. Normalise only whitespace, curly/straight quotes and hyphen variants before
   testing whether `quote` is a substring. Case is preserved.
4. If `quote` is not in the interval, the finding is rejected. Correct the
   locator, never rewrite the quote from memory.

## Counter-anchors

A contradiction or a major finding that depends on a design detail should carry a
second anchor:

```json
{"locator": "paper.md:L61", "quote": "...", "counter_locator": "paper.md:L29",
 "counter_quote": "..."}
```

The counter-anchor is where the author already supplied the qualifier, the
control or the design fact. If no counter-anchor exists after a real search, say
so in `basis` and set `counter_evidence_checked: true`; the field records the
search, not the existence of a counter-example.

## Multiple places

If the same defect appears in several sections, use one finding with the primary
`locator`/`quote` and put the other verified pairs in `also_at`:

```json
{"also_at": [{"locator": "paper.md:L72", "quote": "..."}]}
```

Do not create one finding per repetition to inflate the count.
