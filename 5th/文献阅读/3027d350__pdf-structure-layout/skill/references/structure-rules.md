# Structure rules

- Headings: `1 Title`, `1.2 Title`, or a named heading such as Abstract.
- A formula is checked before a heading so `E = m c^2 (1)` is not treated
  as a section.
- Table rows: pipe cells, a 2+ space gap, or three short tokens that include
  a number. The previous non-heading line may be taken as the header.
- Cell text is copied from layout tokens. Empty cells stay empty.
- Formula text is the extracted line, including the printed number.
