# Locator format

Every evidence location uses exactly one of four syntaxes. The first file
component is the path as it appears under `/input` (or the extracted text path
under `/app/work`). Line numbers are 1-based and inclusive.

## 1. Line range

```text
paper.md:L182-L184
sources/lee2021.txt:L88-L96
```

Use this for prose, Markdown, extracted PDF text and plain text. The checker
resolves the file, verifies that both bounds exist, and requires the verbatim
claim quote to occur inside the joined range after whitespace, quote and
hyphen normalisation.

## 2. Page, paragraph and line

```text
paper.pdf:p6¶3:L182-L184
paper.pdf:p7:L20-L24
```

Use the page component when the source is a PDF. `¶3` is optional and is kept
for human re-checking; the checker verifies the page and the line range. When
the PDF has no text layer and OCR is unavailable, drop the line component and
use a page-only locator in `claim_locator` prose plus the nearest heading; the
checker will treat pages as the resolution unit. Do not invent a line number
for a scanned page.

## 3. Table cell

```text
表2:r3:c"n"
Table 2:r3:c"n"
```

`r3` is the data-row index including the header as row 1. `c"n"` is the column
header text, not a column letter. Use the table caption plus this cell locator
when a number exists only in a table. The checker verifies that the table label
appears in the extracted text; the reviewer must still quote the row.

## 4. Figure caption

```text
图3:caption
Figure 3:caption
```

Use for a claim that depends on a caption or a visible figure element. State in
`recheck` what a human should compare. Image-level duplication (F6) is
`undetermined` unless the input contains both images.

## Reference entries

```text
refs.json:ref[12]
```

This points to a bibliography entry only. It is valid in `source.locator` for
an `access: not_in_input` source, and invalid as a location for the claim or
for an in-input source quote. A bibliography entry is not evidence that the
cited work supports the sentence.

## Source snapshot

When `source.access` is `in_input`, add a snapshot string:

```text
text/paper.md.txt:L38-L38 | sha256:<64 lowercase hex characters>
```

The path is relative to `/app/work`; the range must contain `source.quote`; the
hash must equal the input file's SHA-256 (or the extracted snapshot file's
SHA-256). Prepare writes material hashes into `input_inventory.json`. Do not
truncate or recompute the hash by hand.

## Parsing rules

- Do not use a colon inside a file name. Rename or use the extracted text path.
- `L182` means one line; `L182-L184` means three lines.
- A range may cross a page boundary only when the page component is omitted.
- Whitespace inside a quote is collapsed before comparison. Curly quotes and
  en/em dashes are normalised. Case is not changed.
- A quote longer than the located range is a hard failure. Split the finding or
  widen the locator.
- A page-only locator is accepted only for a scanned PDF; it is not a way to
  avoid line-level evidence for a text PDF.
- `recheck` should name the file, the line or page, and the exact comparison a
  second reviewer must perform.
